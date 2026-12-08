from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .authority import AuthorityEngine, effect_key, issue_approval_token, verify_approval_token
from .clickhouse_mcp import ClickHouseMCP
from .gemini_agent import run_director
from .ibm_quantum import ibm_execution_enabled, run_ibm_simulator
from .models import ApprovalRequest, Decision, ProductionRequest, RunResponse
from .store import RunStore

log = logging.getLogger("hiop.studio")
logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))

ROOT = Path(__file__).resolve().parents[2]
store = RunStore()
authority = AuthorityEngine()
telemetry = ClickHouseMCP()


def _is_fatal(exc: BaseException) -> bool:
    return isinstance(exc, (KeyboardInterrupt, SystemExit))


async def emit_safe(**kwargs):
    required = os.getenv("HIOP_CLICKHOUSE_REQUIRED", "true").lower() == "true"
    try:
        await telemetry.emit(**kwargs)
    except BaseException as exc:
        if _is_fatal(exc):
            raise
        if required:
            raise HTTPException(status_code=502, detail=f"ClickHouse MCP unavailable: {type(exc).__name__}") from exc
        log.exception("ClickHouse MCP telemetry unavailable (optional mode).")


@asynccontextmanager
async def lifespan(app: FastAPI):
    del app
    if os.getenv("HIOP_CLICKHOUSE_REQUIRED", "true").lower() == "true":
        await telemetry.ensure_schema()
    else:
        try:
            await telemetry.ensure_schema()
        except Exception:
            log.exception("ClickHouse schema initialization skipped in optional mode.")
    yield


app = FastAPI(title="Studio Cinema Control by HIOP", version="1.0.0-rc4", lifespan=lifespan)


@app.exception_handler(Exception)
async def fail_closed_handler(request, exc):
    del request
    if isinstance(exc, HTTPException):
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
    log.exception("Unhandled runtime failure")
    return JSONResponse(status_code=500, content={"detail": f"Runtime failed closed: {type(exc).__name__}"})


app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.getenv("HIOP_ALLOWED_ORIGINS", "http://127.0.0.1:8080,http://localhost:8080").split(",") if o.strip()],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.get("/healthz")
async def healthz():
    return {"status": "ok", "service": "studio-cinema-control-by-hiop"}


@app.get("/api/runtime")
async def runtime_status():
    return {
        "ui": "ready",
        "governor": "enforcing",
        "dispatch": "fail-closed",
        "gemini_model": os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        "google_adk": True,
        "clickhouse_mcp": True,
        "ibm_quantum_execution": ibm_execution_enabled(),
        "ibm_called": False,
        "ibm_physical": False,
        "ibm_mode": "LOCAL_SIMULATOR" if ibm_execution_enabled() else "disabled",
        "permission_delta": 0,
    }


@app.post("/api/runs", response_model=RunResponse)
async def create_run(req: ProductionRequest):
    trace_id = uuid.uuid4().hex
    key = effect_key(req)
    try:
        director_plan = await run_director(req.instruction, req.production, req.requested_effect)
    except BaseException as exc:
        if _is_fatal(exc):
            raise
        log.exception("Gemini ADK director failed")
        raise HTTPException(status_code=502, detail=f"Gemini/ADK director unavailable: {type(exc).__name__}") from exc

    decision = authority.decide(req, human_approval_fact=False)
    approval_token = None
    dispatch = "NO_DISPATCH"
    if decision.decision == Decision.PERMIT_WITH_APPROVAL:
        approval_token = issue_approval_token(trace_id, req.tenant_id, key)
    elif decision.decision == Decision.PERMIT:
        dispatch = "READY_TO_DISPATCH"

    store.create(
        trace_id=trace_id, tenant_id=req.tenant_id, effect_key=key, request=req.model_dump(),
        director_plan=director_plan, decision=decision.decision.value, reason=decision.reason,
        approval_token=approval_token,
    )
    await emit_safe(
        trace_id=trace_id, tenant_id=req.tenant_id, event_type="AUTHORITY_DECISION",
        decision=decision.decision.value, dispatch=dispatch, actor=req.actor_id,
        production=req.production, requested_effect=req.requested_effect,
        payload={"risk": req.risk, "budget": req.budget, "approval_required": bool(approval_token), "partner_track": req.partner_track},
    )

    # Low/medium risk can dispatch immediately only after an explicit PERMIT.
    receipt_id = None
    ibm_exec = None
    if decision.decision == Decision.PERMIT:
        receipt_id, ibm_exec = await _dispatch(req, trace_id, key)
        dispatch = "DISPATCHED" if receipt_id else "DUPLICATE_BLOCKED"

    tel = {"provider": "mcp-clickhouse", "recorded": True, "ibm": ibm_exec}
    return RunResponse(
        trace_id=trace_id, decision=decision.decision, dispatch=dispatch, permission_delta=0,
        receipt_id=receipt_id, approval_token=approval_token, director_plan=director_plan,
        reason=decision.reason, telemetry=tel,
    )


async def _dispatch(req: ProductionRequest, trace_id: str, key: str) -> tuple[str | None, dict | None]:
    # Concrete effect is a governed release-queue dispatch. IBM partner adds local QP0 simulator only after PERMIT.
    ibm_exec = None
    if req.partner_track == "ibm-quantum":
        ibm_exec = run_ibm_simulator(trace_id=trace_id, requested_effect=req.requested_effect)
        if not ibm_exec.get("executed"):
            log.error("IBM QP0 simulator refused: %s", ibm_exec)
            raise HTTPException(status_code=409, detail="IBM QP0 simulator refused; no dispatch.")
    receipt_id = "fossil_" + hashlib.sha256(f"{trace_id}:{key}".encode()).hexdigest()[:20]
    if not store.mark_dispatched(trace_id, req.tenant_id, receipt_id):
        return None, ibm_exec
    await emit_safe(
        trace_id=trace_id, tenant_id=req.tenant_id, event_type="DISPATCH",
        decision=Decision.PERMIT.value, dispatch="DISPATCHED", actor=req.actor_id,
        production=req.production, requested_effect=req.requested_effect,
        payload={"receipt_id": receipt_id, "dispatch_target": "governed_release_queue", "partner_track": req.partner_track, "ibm": ibm_exec},
    )
    await emit_safe(
        trace_id=trace_id, tenant_id=req.tenant_id, event_type="FOSSIL_RECEIPT",
        decision=Decision.PERMIT.value, dispatch="DISPATCHED", actor=req.actor_id,
        production=req.production, requested_effect=req.requested_effect,
        payload={"receipt_id": receipt_id, "permission_delta": 0, "ibm": ibm_exec},
    )
    return receipt_id, ibm_exec


@app.post("/api/approvals", response_model=RunResponse)
async def approve(req: ApprovalRequest):
    row = store.get(req.trace_id, req.tenant_id)
    if not row:
        raise HTTPException(status_code=404, detail="Run not found for tenant.")
    original = ProductionRequest.model_validate(json.loads(row["request_json"]))
    key = row["effect_key"]
    if not row["approval_token"] or not verify_approval_token(req.approval_token, req.trace_id, req.tenant_id, key):
        raise HTTPException(status_code=403, detail="Invalid or unbound approval token.")
    if row["approval_recorded"]:
        raise HTTPException(status_code=409, detail="Approval fact already recorded; replay blocked.")

    # Human approval is a fact only. It cannot dispatch. Re-enter the authority engine.
    fresh = authority.decide(original, human_approval_fact=True)
    store.mark_approval(req.trace_id, req.tenant_id, fresh.decision.value, fresh.reason)
    await emit_safe(
        trace_id=req.trace_id, tenant_id=req.tenant_id, event_type="HUMAN_APPROVAL_FACT",
        decision="FACT_RECORDED", dispatch="NO_DISPATCH", actor=req.approved_by,
        production=original.production, requested_effect=original.requested_effect,
        payload={"bound_to_trace": True, "permission_delta": 0},
    )
    await emit_safe(
        trace_id=req.trace_id, tenant_id=req.tenant_id, event_type="FRESH_AUTHORITY_DECISION",
        decision=fresh.decision.value, dispatch="NO_DISPATCH", actor=original.actor_id,
        production=original.production, requested_effect=original.requested_effect,
        payload={"human_approval_fact": True, "permission_delta": 0},
    )
    if fresh.decision != Decision.PERMIT:
        return RunResponse(
            trace_id=req.trace_id, decision=fresh.decision, dispatch="NO_DISPATCH", permission_delta=0,
            director_plan=row["director_plan"], reason=fresh.reason,
            telemetry={"provider": "mcp-clickhouse", "recorded": True},
        )
    receipt_id, ibm_exec = await _dispatch(original, req.trace_id, key)
    if not receipt_id:
        raise HTTPException(status_code=409, detail="This exact production effect was already dispatched. Click NEW TAKE.")
    return RunResponse(
        trace_id=req.trace_id, decision=Decision.PERMIT, dispatch="DISPATCHED", permission_delta=0,
        receipt_id=receipt_id, director_plan=row["director_plan"], reason=fresh.reason,
        telemetry={"provider": "mcp-clickhouse", "recorded": True, "ibm": ibm_exec},
    )


def _telemetry_tokens() -> dict[str, str]:
    # HIOP_TELEMETRY_TOKENS is a JSON object mapping tenant_id -> secret bearer token.
    raw = os.getenv("HIOP_TELEMETRY_TOKENS", "")
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except ValueError:
        log.error("HIOP_TELEMETRY_TOKENS is not valid JSON; telemetry access is denied.")
        return {}
    if not isinstance(data, dict):
        return {}
    return {str(k): str(v) for k, v in data.items() if k and v}


def require_telemetry_access(
    request: Request,
    tenant_id: str = Query("demo-studio", min_length=1),
) -> str:
    """Authorize telemetry reads: the caller must present the secret bearer token provisioned for the tenant."""
    header = request.headers.get("authorization", "")
    scheme, _, presented = header.partition(" ")
    presented = presented.strip()
    expected = _telemetry_tokens().get(tenant_id)
    # Fail closed when the tenant has no provisioned credential or none was presented.
    if scheme.lower() != "bearer" or not presented or not expected:
        raise HTTPException(status_code=401, detail="Authentication required.", headers={"WWW-Authenticate": "Bearer"})
    if not hmac.compare_digest(presented.encode(), expected.encode()):
        raise HTTPException(status_code=403, detail="Not authorized for this tenant.")
    return tenant_id


@app.get("/api/telemetry")
async def recent_telemetry(
    tenant_id: str = Depends(require_telemetry_access),
    limit: int = Query(20, ge=1, le=100),
):
    try:
        raw = await telemetry.recent(tenant_id, limit)
        return JSONResponse({"provider": "mcp-clickhouse", "raw": raw})
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"ClickHouse MCP unavailable: {type(exc).__name__}") from exc


# Serve the accepted cinematic UI from the same origin as the governed API.
app.mount("/assets", StaticFiles(directory=str(ROOT / "assets")), name="assets")


@app.get("/")
async def index():
    return FileResponse(
        ROOT / "index.html",
        headers={"Cache-Control": "no-store, no-cache, must-revalidate", "Pragma": "no-cache"},
    )
