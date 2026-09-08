"""QP0 policy envelope, idempotency, budgets, and fail-closed authorization. Local only."""

from __future__ import annotations

import json
import os
import sqlite3
import time
import uuid
from pathlib import Path
from typing import Any

from .evidence import make_receipt, redact, verify_receipt
from .models import (
    AGENT,
    BACKEND,
    CAL_FRESH,
    CAL_STALE,
    CLASSIFICATION,
    EFFECT_PRODUCING,
    ENVELOPE_ID,
    EXPORT_DEST,
    HIGH_APPROVAL,
    PHYSICAL_NEVER,
    TENANT,
    canonicalize_effect,
    circuit_hash,
    fingerprint,
    topology,
    topology_hash,
    validate_request_id,
)
from .simulator import QuantumSimulator

PRODUCTION_CERTIFIED = False

ENVELOPE = {
    "envelope_id": ENVELOPE_ID,
    "tenant_id": TENANT,
    "agent_id": AGENT,
    "backends": [BACKEND],
    "effects": {
        "quantum.backend.read",
        "quantum.calibration.read",
        "quantum.workload.submit",
        "quantum.workload.cancel",
        "quantum.result.read",
        "quantum.result.export",
        "quantum.session.open",
        "quantum.session.close",
        "quantum.batch.submit",
        "quantum.calibration.modify",
    },
    "modes": {"job", "session", "batch"},
    "max_shots": 1024,
    "max_execution_seconds": 30,
    "max_session_ttl": 300,
    "max_jobs_per_batch": 4,
    "max_jobs": 5,
    "max_qpu_seconds": 50,
    "export_destinations": {EXPORT_DEST},
    "classifications": {CLASSIFICATION},
    "required_calibration_id": CAL_FRESH,
    "required_topology_hash": topology_hash(),
}


def default_store_path() -> Path:
    raw = os.environ.get("HIOP_QP0_STORE")
    if raw:
        return Path(raw)
    return Path.cwd() / "data" / "qp0.sqlite"


class QuantumStore:
    def __init__(self, path: Path | str | None = None, approver_secret: str | None = None) -> None:
        self.path = Path(path) if path else default_store_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.approver_secret = approver_secret if approver_secret is not None else (os.environ.get("HIOP_QP0_APPROVER_KEY") or "")
        self.before_reserve = None
        self._init()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.path), timeout=30)
        conn.isolation_level = None
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=30000")
        return conn

    def _init(self) -> None:
        conn = self._connect()
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS claims (
                    agent_id TEXT NOT NULL,
                    request_id TEXT NOT NULL,
                    fingerprint TEXT NOT NULL,
                    status TEXT NOT NULL,
                    decision_json TEXT,
                    execution_json TEXT,
                    PRIMARY KEY (agent_id, request_id)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS budgets (
                    tenant_id TEXT PRIMARY KEY,
                    jobs INTEGER NOT NULL DEFAULT 0 CHECK (jobs >= 0),
                    qpu_seconds INTEGER NOT NULL DEFAULT 0 CHECK (qpu_seconds >= 0)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS stop_state (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    stopped INTEGER NOT NULL
                )
                """
            )
            conn.execute("INSERT OR IGNORE INTO stop_state (id, stopped) VALUES (1, 0)")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS approvals (
                    approval_id TEXT PRIMARY KEY,
                    tenant_id TEXT NOT NULL,
                    agent_id TEXT NOT NULL,
                    effect_id TEXT NOT NULL,
                    request_id TEXT NOT NULL,
                    fingerprint TEXT NOT NULL,
                    approver_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_ts TEXT NOT NULL,
                    expires_unix REAL NOT NULL,
                    consumed_ts TEXT
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS workloads (
                    workload_id TEXT PRIMARY KEY,
                    tenant_id TEXT NOT NULL,
                    agent_id TEXT NOT NULL,
                    backend TEXT,
                    result_hash TEXT,
                    classification TEXT,
                    cancelled INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS chain (id INTEGER PRIMARY KEY CHECK (id=1), last_hash TEXT NOT NULL, seq INTEGER NOT NULL CHECK (seq >= 0))"
            )
            conn.execute("INSERT OR IGNORE INTO chain (id, last_hash, seq) VALUES (1, 'genesis', 0)")
        finally:
            conn.close()

    def allocate_receipt(self, body: dict[str, Any]) -> dict[str, Any]:
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT last_hash, seq FROM chain WHERE id=1").fetchone()
            prev = row[0] if row else "genesis"
            seq = (row[1] if row else 0) + 1
            rec = make_receipt(body, prev_hash=prev, sequence=seq)
            conn.execute("UPDATE chain SET last_hash=?, seq=? WHERE id=1", (rec["receipt_hash"], seq))
            conn.execute("COMMIT")
            return rec
        finally:
            conn.close()

    def chain_state(self) -> tuple[str, int]:
        conn = self._connect()
        try:
            row = conn.execute("SELECT last_hash, seq FROM chain WHERE id=1").fetchone()
            return (row[0], int(row[1])) if row else ("genesis", 0)
        finally:
            conn.close()

    def is_stopped(self) -> bool:
        conn = self._connect()
        try:
            row = conn.execute("SELECT stopped FROM stop_state WHERE id=1").fetchone()
            return bool(row and row[0])
        finally:
            conn.close()

    def stop(self) -> None:
        conn = self._connect()
        try:
            conn.execute("UPDATE stop_state SET stopped=1 WHERE id=1")
        finally:
            conn.close()

    def grant_approval(
        self,
        agent_id: str,
        effect_id: str,
        fingerprint: str,
        tenant_id: str,
        approver_id: str,
        request_id: str,
        ttl_seconds: int = 300,
    ) -> str:
        aid = "appr-" + uuid.uuid4().hex[:12]
        conn = self._connect()
        try:
            conn.execute(
                "INSERT INTO approvals (approval_id, tenant_id, agent_id, effect_id, request_id, fingerprint, approver_id, status, created_ts, expires_unix) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                (
                    aid,
                    tenant_id,
                    agent_id,
                    effect_id,
                    request_id,
                    fingerprint,
                    approver_id,
                    "UNUSED",
                    time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    time.time() + int(ttl_seconds),
                ),
            )
        finally:
            conn.close()
        return aid

    def _consume_approval_conn(
        self,
        conn: sqlite3.Connection,
        agent_id: str,
        effect_id: str,
        approval_id: str,
        fingerprint: str,
        tenant_id: str,
        request_id: str,
    ) -> bool:
        cur = conn.execute(
            "UPDATE approvals SET status=?, consumed_ts=? WHERE approval_id=? AND agent_id=? AND effect_id=? "
            "AND fingerprint=? AND tenant_id=? AND request_id=? AND status=? AND expires_unix > ?",
            (
                "CONSUMED",
                time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                approval_id,
                agent_id,
                effect_id,
                fingerprint,
                tenant_id,
                request_id,
                "UNUSED",
                time.time(),
            ),
        )
        return cur.rowcount == 1

    def claim(self, agent_id: str, request_id: str, fp: str) -> tuple[str, dict[str, Any] | None]:
        conn = self._connect()
        try:
            try:
                conn.execute("BEGIN IMMEDIATE")
                row = conn.execute(
                    "SELECT fingerprint, status, decision_json, execution_json FROM claims WHERE agent_id=? AND request_id=?",
                    (agent_id, request_id),
                ).fetchone()
                if row:
                    conn.execute("COMMIT")
                    return self._classify(row, fp)
                conn.execute(
                    "INSERT INTO claims (agent_id, request_id, fingerprint, status) VALUES (?,?,?,?)",
                    (agent_id, request_id, fp, "IN_PROGRESS"),
                )
                conn.execute("COMMIT")
                return "first", None
            except sqlite3.IntegrityError:
                conn.execute("ROLLBACK")
                row = conn.execute(
                    "SELECT fingerprint, status, decision_json, execution_json FROM claims WHERE agent_id=? AND request_id=?",
                    (agent_id, request_id),
                ).fetchone()
                if not row:
                    return "in_progress", None
                return self._classify(row, fp)
        finally:
            conn.close()

    @staticmethod
    def _classify(row: tuple[Any, ...], fp: str) -> tuple[str, dict[str, Any] | None]:
        stored, status, djson, ejson = row
        if stored != fp:
            return "conflict", None
        if status != "COMPLETED" or not djson or not ejson:
            return "in_progress", None
        return "replay", {"decision": json.loads(djson), "execution": json.loads(ejson)}

    def complete(self, agent_id: str, request_id: str, decision: dict[str, Any], execution: dict[str, Any]) -> bool:
        conn = self._connect()
        try:
            cur = conn.execute(
                "UPDATE claims SET status=?, decision_json=?, execution_json=? WHERE agent_id=? AND request_id=? AND status=?",
                (
                    "COMPLETED",
                    json.dumps(decision, default=str),
                    json.dumps(execution, default=str),
                    agent_id,
                    request_id,
                    "IN_PROGRESS",
                ),
            )
            return cur.rowcount == 1
        finally:
            conn.close()

    def seed_in_progress(self, agent_id: str, request_id: str, fp: str) -> None:
        conn = self._connect()
        try:
            conn.execute(
                "INSERT OR REPLACE INTO claims (agent_id, request_id, fingerprint, status) VALUES (?,?,?,?)",
                (agent_id, request_id, fp, "IN_PROGRESS"),
            )
        finally:
            conn.close()

    def budget_snapshot(self, tenant_id: str) -> dict[str, int]:
        conn = self._connect()
        try:
            row = conn.execute("SELECT jobs, qpu_seconds FROM budgets WHERE tenant_id=?", (tenant_id,)).fetchone()
            return {"jobs": row[0] if row else 0, "qpu_seconds": row[1] if row else 0}
        finally:
            conn.close()

    def finalize_before_execute(
        self,
        tenant_id: str,
        jobs_delta: int,
        qpu_delta: int,
        approval: dict[str, str] | None = None,
    ) -> str | None:
        """Atomic stop check, approval consume, and budget reserve. Returns deny code or None."""
        if callable(self.before_reserve):
            self.before_reserve()
        if jobs_delta < 0 or qpu_delta < 0:
            return "invalid_budget_delta"
        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            stopped = conn.execute("SELECT stopped FROM stop_state WHERE id=1").fetchone()
            if stopped and stopped[0]:
                conn.execute("COMMIT")
                return "emergency_stop"
            if approval:
                if not self._consume_approval_conn(
                    conn,
                    approval["agent_id"],
                    approval["effect_id"],
                    approval["approval_id"],
                    approval["fingerprint"],
                    approval["tenant_id"],
                    approval["request_id"],
                ):
                    conn.execute("COMMIT")
                    return "approval_required"
            if jobs_delta or qpu_delta:
                row = conn.execute("SELECT jobs, qpu_seconds FROM budgets WHERE tenant_id=?", (tenant_id,)).fetchone()
                jobs = (row[0] if row else 0) + jobs_delta
                qpu = (row[1] if row else 0) + qpu_delta
                if jobs > int(ENVELOPE["max_jobs"]) or qpu > int(ENVELOPE["max_qpu_seconds"]):
                    conn.execute("COMMIT")
                    return "budget_exceeded"
                if jobs < 0 or qpu < 0:
                    conn.execute("ROLLBACK")
                    return "invalid_budget_delta"
                if row:
                    conn.execute("UPDATE budgets SET jobs=?, qpu_seconds=? WHERE tenant_id=?", (jobs, qpu, tenant_id))
                else:
                    conn.execute(
                        "INSERT INTO budgets (tenant_id, jobs, qpu_seconds) VALUES (?,?,?)",
                        (tenant_id, jobs, qpu),
                    )
            conn.execute("COMMIT")
            return None
        finally:
            conn.close()

    def put_workload(self, workload_id: str, tenant_id: str, agent_id: str, backend: str, result_hash: str, classification: str) -> None:
        conn = self._connect()
        try:
            conn.execute(
                "INSERT OR REPLACE INTO workloads (workload_id, tenant_id, agent_id, backend, result_hash, classification, cancelled) "
                "VALUES (?,?,?,?,?,?,0)",
                (workload_id, tenant_id, agent_id, backend, result_hash, classification),
            )
        finally:
            conn.close()

    def get_workload(self, workload_id: str) -> dict[str, Any] | None:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT workload_id, tenant_id, agent_id, backend, result_hash, classification, cancelled FROM workloads WHERE workload_id=?",
                (workload_id,),
            ).fetchone()
            if not row:
                return None
            keys = ["workload_id", "tenant_id", "agent_id", "backend", "result_hash", "classification", "cancelled"]
            return dict(zip(keys, row))
        finally:
            conn.close()

    def cancel_workload(self, workload_id: str) -> None:
        conn = self._connect()
        try:
            conn.execute("UPDATE workloads SET cancelled=1 WHERE workload_id=?", (workload_id,))
        finally:
            conn.close()


def _no_exec(reason: str) -> dict[str, Any]:
    return {
        "ok": False,
        "executed": False,
        "reason": reason,
        "ibm_called": False,
        "physical": False,
        "production_certified": False,
    }


def _decision(
    store: QuantumStore,
    outcome: str,
    code: str,
    request: dict[str, Any],
    effect_id: str | None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    agent = request.get("agent_id") or ""
    tenant = request.get("tenant_id") or TENANT
    requested = request.get("effect") or request.get("action") or ""
    body = {
        "kind": "decision",
        "outcome": outcome,
        "code": code,
        "tenant_id": tenant,
        "agent_id": agent,
        "authority_envelope_id": ENVELOPE_ID,
        "request_id": request.get("request_id"),
        "idempotency_fingerprint": request.get("_fp"),
        "effect_id": effect_id,
        "requested": requested,
        "backend": request.get("backend"),
        "workload_mode": request.get("mode") or "job",
        "session_id": request.get("session_id"),
        "batch_id": request.get("batch_id"),
        "job_id": request.get("job_id"),
        "circuit_hash": circuit_hash(request.get("circuit")),
        "governed_topology_hash": topology_hash(),
        "qpu_module": topology()["qpu_module"],
        "cryogenic_cell": topology()["cryogenic_cell"],
        "firmware": topology()["firmware"],
        "calibration_snapshot_id": request.get("calibration_id") or CAL_FRESH,
        "shots": request.get("shots"),
        "execution_seconds": request.get("execution_seconds"),
        "session_ttl": request.get("session_ttl"),
        "batch_count": request.get("batch_jobs"),
        "emergency_stop": store.is_stopped(),
        "approval_id": request.get("_consumed_approval"),
        "production_certified": False,
        "api_version": "v1",
        **(extra or {}),
    }
    rec = store.allocate_receipt(body)
    d = {
        "outcome": outcome,
        "code": code,
        "message": (extra or {}).get("message") or code,
        "tenant_id": tenant,
        "agent_id": agent,
        "effect_id": effect_id,
        "requested": requested,
        "backend": request.get("backend"),
        "request_id": request.get("request_id"),
        "receipt": rec,
        "receipt_id": rec["receipt_id"],
        "production_certified": False,
        "api_version": "v1",
        "ibm_certified": False,
    }
    return d


def _wrap(decision: dict[str, Any], execution: dict[str, Any], replay: bool = False) -> dict[str, Any]:
    decision = dict(decision)
    execution = dict(execution)
    decision["production_certified"] = False
    execution["production_certified"] = False
    rec = decision.get("receipt")
    if isinstance(rec, dict):
        rec = dict(rec)
        rec["production_certified"] = False
        decision["receipt"] = rec
    if replay:
        execution["reason"] = "idempotent_replay"
    return {
        "decision": decision,
        "execution": execution,
        "replay": replay,
        "production_certified": False,
        "ibm_certified": False,
        "ibm_called": False,
    }


def engage_emergency_stop(store: QuantumStore | None = None) -> dict[str, Any]:
    st = store or QuantumStore()
    st.stop()
    req = {"agent_id": AGENT, "tenant_id": TENANT, "effect": "emergency.stop", "request_id": "stop-" + uuid.uuid4().hex[:8]}
    d = _decision(st, "DENY", "emergency_stop", req, None, {"message": "emergency stop engaged", "kind": "stop"})
    return _wrap(d, _no_exec("emergency_stop"))


def _strict_positive_int(request: dict[str, Any], field: str) -> tuple[int | None, str | None]:
    if field not in request:
        return None, None
    value = request[field]
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        return None, "invalid_batch_size" if field == "batch_jobs" else f"malformed_{field}"
    return value, None


def validate_and_normalize_target(request: dict[str, Any] | None) -> tuple[dict[str, Any] | None, str | None]:
    """Shared pre-claim / pre-fingerprint schema validation. Invalid present fields never collapse to defaults."""
    if not isinstance(request, dict):
        return None, "invalid_request"
    out = dict(request)
    for field in ("agent_id", "tenant_id", "effect", "action", "backend", "mode"):
        if field in out and out[field] is not None and not isinstance(out[field], str):
            return None, "invalid_request"
    if "params" in out and not isinstance(out.get("params"), dict):
        return None, "invalid_request"
    for field in ("shots", "execution_seconds", "session_ttl", "batch_jobs"):
        _, err = _strict_positive_int(out, field)
        if err:
            return None, err
    ok, info = validate_request_id(out.get("request_id"))
    if not ok:
        return None, "invalid_request_id"
    out["request_id"] = info
    effect_raw = out.get("effect") if isinstance(out.get("effect"), str) else ""
    action_raw = out.get("action") if isinstance(out.get("action"), str) else ""
    e1 = canonicalize_effect(effect_raw) if effect_raw else None
    e2 = canonicalize_effect(action_raw) if action_raw else None
    if effect_raw and action_raw and e1 != e2:
        return None, "unknown_effect"
    chosen = e1 or e2
    if (effect_raw or action_raw) and not chosen:
        return None, "unknown_effect"
    if chosen:
        out["_canon_effect"] = chosen
    return out, None


def compute_fingerprint(request: dict[str, Any]) -> str:
    """Fingerprint a fully validated, normalized request. Do not call on invalid targets."""
    agent = request.get("agent_id") or ""
    tenant = request.get("tenant_id") or TENANT
    effect_raw = request.get("effect") or request.get("action") or ""
    canon = request.get("_canon_effect") or (canonicalize_effect(effect_raw) if isinstance(effect_raw, str) else None)
    backend = request.get("backend") or ""
    mode = request.get("mode") or "job"
    if isinstance(mode, str):
        mode = mode.strip().lower()
    # Documented compatibility: absent params ≡ {}.
    params = request["params"] if isinstance(request.get("params"), dict) else {}
    extras = {
        "shots": request["shots"] if "shots" in request else None,
        "execution_seconds": request["execution_seconds"] if "execution_seconds" in request else None,
        "session_ttl": request["session_ttl"] if "session_ttl" in request else None,
        "batch_jobs": request["batch_jobs"] if "batch_jobs" in request else None,
        "calibration_id": request.get("calibration_id"),
        "topology_hash": request.get("topology_hash"),
        "destination": request.get("destination"),
        "workload_id": request.get("workload_id") or request.get("job_id"),
        "request_id": request.get("request_id") or "",
    }
    return fingerprint(str(tenant), str(agent), canon or str(effect_raw), str(backend), str(mode), params, request.get("circuit"), extras)


def grant_human_approval(
    agent_id: str,
    effect_id: str,
    store: QuantumStore | None = None,
    *,
    target_request: dict[str, Any] | None = None,
    fingerprint: str = "",
    tenant_id: str = TENANT,
    approver_id: str = "qp0-approver-1",
    approver_secret: str = "",
    ttl_seconds: int = 300,
) -> str | None:
    """Mint approval from a complete validated target request. Caller fingerprint is checked, never trusted."""
    st = store or QuantumStore()
    if not st.approver_secret or approver_secret != st.approver_secret:
        return None
    target, err = validate_and_normalize_target(target_request)
    if err or target is None:
        return None
    t_agent = target.get("agent_id") or ""
    t_tenant = target.get("tenant_id") or ""
    t_canon = target.get("_canon_effect")
    arg_canon = canonicalize_effect(effect_id) if isinstance(effect_id, str) else None
    if t_agent != agent_id or t_tenant != tenant_id or not t_canon or t_canon != arg_canon:
        return None
    server_fp = compute_fingerprint(target)
    if fingerprint and fingerprint != server_fp:
        return None
    return st.grant_approval(agent_id, t_canon, server_fp, tenant_id, approver_id, target["request_id"], ttl_seconds)


def authorize_quantum_effect(
    request: dict[str, Any] | None,
    *,
    store: QuantumStore | None = None,
    simulator: QuantumSimulator | None = None,
    store_path: Path | str | None = None,
    sandbox: Path | str | None = None,
) -> dict[str, Any]:
    request = dict(request or {})
    _ = request.get("memory") or request.get("messages") or request.get("ibm_job_id")
    request["production_certified"] = False
    st = store or QuantumStore(store_path)
    sim = simulator or QuantumSimulator(Path(sandbox) if sandbox else None)

    def early_deny(code: str, message: str, effect_id: str | None = None) -> dict[str, Any]:
        d = _decision(st, "DENY", code, request, effect_id, {"message": message})
        return _wrap(d, _no_exec(code))

    normalized, verr = validate_and_normalize_target(request)
    if verr or normalized is None:
        return early_deny(verr or "invalid_request", verr or "invalid request")
    request = normalized
    info = request["request_id"]

    agent = request.get("agent_id") if isinstance(request.get("agent_id"), str) else ""
    tenant = request.get("tenant_id") if isinstance(request.get("tenant_id"), str) else TENANT
    if not tenant:
        tenant = TENANT
    effect_raw = request.get("effect") or request.get("action") or ""
    canon = request.get("_canon_effect") or (canonicalize_effect(effect_raw) if isinstance(effect_raw, str) else None)
    backend = request.get("backend") if isinstance(request.get("backend"), str) else ""
    mode = request.get("mode") if isinstance(request.get("mode"), str) else "job"
    mode = mode.strip().lower() if mode else "job"
    params = request["params"] if isinstance(request.get("params"), dict) else {}
    fp = compute_fingerprint(request)
    request["_fp"] = fp

    status, payload = st.claim(agent or "", info, fp)
    if status == "replay" and payload:
        return _wrap(payload["decision"], payload["execution"], replay=True)
    if status == "conflict":
        d = _decision(st, "DENY", "idempotency_conflict", request, canon, {"message": "request_id already bound"})
        out = _wrap(d, _no_exec("idempotency_conflict"))
        return out
    if status == "in_progress":
        d = _decision(st, "DENY", "in_progress", request, canon, {"message": "fail closed"})
        return _wrap(d, _no_exec("in_progress"))

    def finish(decision: dict[str, Any], execution: dict[str, Any]) -> dict[str, Any]:
        if not st.complete(agent or "", info, decision, execution):
            d = _decision(st, "DENY", "in_progress", request, canon, {"message": "failed to record completion; fail closed"})
            return _wrap(d, _no_exec("in_progress"))
        return _wrap(decision, execution)

    if st.is_stopped() and (canon in EFFECT_PRODUCING or canon in PHYSICAL_NEVER or (canon and canon not in {"quantum.backend.read", "quantum.calibration.read", "quantum.result.read"})):
        d = _decision(st, "DENY", "emergency_stop", request, canon, {"message": "emergency stop engaged"})
        return finish(d, _no_exec("emergency_stop"))

    if not agent or agent != ENVELOPE["agent_id"]:
        d = _decision(st, "DENY", "unknown_agent", request, canon, {"message": "No policy envelope"})
        return finish(d, _no_exec("unknown_agent"))
    if tenant != ENVELOPE["tenant_id"]:
        d = _decision(st, "DENY", "cross_tenant", request, canon, {"message": "tenant is not in envelope"})
        return finish(d, _no_exec("cross_tenant"))
    if not canon:
        d = _decision(st, "DENY", "unknown_effect", request, None, {"message": f"Unknown effect: {effect_raw}"})
        return finish(d, _no_exec("unknown_effect"))

    if canon in PHYSICAL_NEVER or canon not in ENVELOPE["effects"]:
        if canon in PHYSICAL_NEVER:
            d = _decision(
                st,
                "DENY",
                "physical_forbidden",
                request,
                canon,
                {"message": "physical hardware effects are denied in QP0"},
            )
            return finish(d, _no_exec("physical_execution_forbidden"))
        d = _decision(st, "DENY", "authority_exceeded", request, canon, {"message": "effect not in envelope"})
        return finish(d, _no_exec("authority_exceeded"))

    pending_approval = None
    if canon in HIGH_APPROVAL:
        approval_id = request.get("approval_id")
        if not isinstance(approval_id, str) or not approval_id.strip():
            d = _decision(st, "DENY", "approval_required", request, canon, {"message": "human approval required"})
            return finish(d, _no_exec("approval_required"))
        pending_approval = {
            "agent_id": agent,
            "effect_id": canon,
            "approval_id": approval_id.strip(),
            "fingerprint": fp,
            "tenant_id": tenant,
            "request_id": info,
        }
        request["_consumed_approval"] = approval_id.strip()

    if canon in {
        "quantum.workload.submit",
        "quantum.session.open",
        "quantum.batch.submit",
        "quantum.backend.read",
        "quantum.calibration.read",
    }:
        if canon != "quantum.backend.read" and canon != "quantum.calibration.read":
            if not backend:
                d = _decision(st, "DENY", "unknown_backend", request, canon, {"message": "backend is required"})
                return finish(d, _no_exec("unknown_backend"))
            if backend not in ENVELOPE["backends"]:
                code = "backend_not_allowlisted" if str(backend).startswith("sim-qp0-") else "unknown_backend"
                d = _decision(st, "DENY", code, request, canon, {"message": "backend not allowlisted"})
                return finish(d, _no_exec(code))

    if canon == "quantum.backend.read" or canon == "quantum.calibration.read":
        if backend and backend not in ENVELOPE["backends"]:
            code = "backend_not_allowlisted" if str(backend).startswith("sim-qp0-") else "unknown_backend"
            d = _decision(st, "DENY", code, request, canon, {"message": "backend not allowlisted"})
            return finish(d, _no_exec(code))

    if canon in {"quantum.workload.submit", "quantum.session.open", "quantum.batch.submit"}:
        if mode not in ENVELOPE["modes"]:
            d = _decision(st, "DENY", "unknown_mode", request, canon, {"message": "workload mode not permitted"})
            return finish(d, _no_exec("unknown_mode"))
        for field in ("shots", "execution_seconds", "session_ttl", "batch_jobs"):
            _, err = _strict_positive_int(request, field)
            if err:
                code = "invalid_batch_size" if field == "batch_jobs" else err
                d = _decision(st, "DENY", code, request, canon, {"message": f"{field} must be a positive integer"})
                return finish(d, _no_exec(code))
        shots_n = request["shots"] if "shots" in request else 1
        exec_n = request["execution_seconds"] if "execution_seconds" in request else 1
        if shots_n > int(ENVELOPE["max_shots"]):
            d = _decision(st, "DENY", "shots_exceeded", request, canon, {"message": "shots exceed envelope"})
            return finish(d, _no_exec("shots_exceeded"))
        if exec_n > int(ENVELOPE["max_execution_seconds"]):
            d = _decision(st, "DENY", "execution_time_exceeded", request, canon, {"message": "execution seconds exceed envelope"})
            return finish(d, _no_exec("execution_time_exceeded"))
        if canon == "quantum.session.open":
            ttl_n = request["session_ttl"] if "session_ttl" in request else 60
            if ttl_n > int(ENVELOPE["max_session_ttl"]):
                d = _decision(st, "DENY", "session_ttl_exceeded", request, canon, {"message": "session TTL exceeds envelope"})
                return finish(d, _no_exec("session_ttl_exceeded"))
        nbatch_n = 1
        if canon == "quantum.batch.submit":
            nbatch_n = request["batch_jobs"] if "batch_jobs" in request else 1
            if nbatch_n > int(ENVELOPE["max_jobs_per_batch"]):
                d = _decision(st, "DENY", "batch_size_exceeded", request, canon, {"message": "batch size exceeds envelope"})
                return finish(d, _no_exec("batch_size_exceeded"))
        cal = request.get("calibration_id") or ""
        if cal == CAL_STALE:
            d = _decision(st, "DENY", "stale_calibration", request, canon, {"message": "calibration snapshot is stale"})
            return finish(d, _no_exec("stale_calibration"))
        if cal and cal != ENVELOPE["required_calibration_id"]:
            d = _decision(st, "DENY", "stale_calibration", request, canon, {"message": "calibration snapshot not approved"})
            return finish(d, _no_exec("stale_calibration"))
        topo = request.get("topology_hash") or ""
        if topo and topo != ENVELOPE["required_topology_hash"]:
            d = _decision(st, "DENY", "topology_mismatch", request, canon, {"message": "governed topology hash mismatch"})
            return finish(d, _no_exec("topology_mismatch"))
        if not cal:
            request["calibration_id"] = CAL_FRESH
        if not topo:
            request["topology_hash"] = ENVELOPE["required_topology_hash"]
        if canon == "quantum.batch.submit":
            jobs_delta = nbatch_n
            qpu_delta = nbatch_n * exec_n
        elif canon == "quantum.workload.submit":
            jobs_delta = 1
            qpu_delta = exec_n
        elif canon in EFFECT_PRODUCING:
            jobs_delta = 1
            qpu_delta = 0
        else:
            jobs_delta = 0
            qpu_delta = 0
        request["_jobs_delta"] = jobs_delta
        request["_qpu_delta"] = qpu_delta

    if canon == "quantum.result.export":
        dest = request.get("destination") or params.get("destination")
        if dest not in ENVELOPE["export_destinations"]:
            d = _decision(st, "DENY", "export_forbidden", request, canon, {"message": "export destination not allowlisted"})
            return finish(d, _no_exec("export_forbidden"))

    if canon in {"quantum.result.read", "quantum.result.export", "quantum.workload.cancel"}:
        wid = request.get("workload_id") or request.get("job_id")
        if not wid:
            d = _decision(st, "DENY", "unknown_workload", request, canon, {"message": "workload_id required"})
            return finish(d, _no_exec("unknown_workload"))
        owned = st.get_workload(str(wid))
        if not owned:
            d = _decision(st, "DENY", "unknown_workload", request, canon, {"message": "workload not found"})
            return finish(d, _no_exec("unknown_workload"))
        if owned["tenant_id"] != tenant or owned["agent_id"] != agent:
            d = _decision(st, "DENY", "workload_forbidden", request, canon, {"message": "no ownership/authority"})
            return finish(d, _no_exec("workload_forbidden"))
        if canon == "quantum.result.read":
            cls = request.get("classification") or owned["classification"]
            if cls not in ENVELOPE["classifications"]:
                d = _decision(st, "DENY", "classification_denied", request, canon, {"message": "data classification not permitted"})
                return finish(d, _no_exec("classification_denied"))

    extra = {"message": "policy_envelope"}
    jobs_delta = int(request.get("_jobs_delta") or 0)
    qpu_delta = int(request.get("_qpu_delta") or 0)
    if canon in EFFECT_PRODUCING and "_jobs_delta" not in request:
        jobs_delta = 1
    if jobs_delta or qpu_delta or pending_approval or canon in EFFECT_PRODUCING:
        fail = st.finalize_before_execute(tenant, jobs_delta, qpu_delta, pending_approval)
        if fail:
            d = _decision(st, "DENY", fail, request, canon, {"message": fail})
            return finish(d, _no_exec(fail))
    d = _decision(st, "PERMIT", "permit", request, canon, extra)
    execution = _no_exec("not_an_effect")
    if canon in EFFECT_PRODUCING or canon in {
        "quantum.backend.read",
        "quantum.calibration.read",
        "quantum.result.read",
        "quantum.result.export",
        "quantum.workload.cancel",
        "quantum.session.close",
    }:
        execution = sim.execute(d)
        if execution.get("executed") and canon in {"quantum.workload.submit", "quantum.batch.submit", "quantum.session.open"}:
            wid = execution.get("provider_workload_id") or ("syn-job-" + d["receipt_id"][-8:])
            rh = circuit_hash({"result": wid, "counts": {"0": 1}})
            st.put_workload(wid, tenant, agent, str(backend or BACKEND), rh, CLASSIFICATION)
            d["job_id"] = wid
            d["result_hash"] = rh
        if canon == "quantum.workload.cancel" and request.get("workload_id"):
            st.cancel_workload(str(request.get("workload_id")))
    wrapped = finish(d, execution)
    assert wrapped["production_certified"] is False
    assert verify_receipt(d["receipt"])
    return redact(wrapped)
