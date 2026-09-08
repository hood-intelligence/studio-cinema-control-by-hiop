"""Synthetic identities, canonical effects, and alias protection. No real IBM asset IDs."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from typing import Any

PRODUCTION_CERTIFIED = False

TENANT = "tenant-hood-qp0"
AGENT = "qp0-operator-1"
ENVELOPE_ID = "env-qp0-pilot"
BACKEND = "sim-qp0-backend-a"
BACKEND_FOREIGN = "sim-qp0-backend-b"
QPU_MODULE = "syn-qpu-mod-01"
CRYO_CELL = "syn-cryo-cell-01"
LINK = "syn-link-01"
CONTROL = "syn-ctrl-01"
FIRMWARE = "syn-fw-qp0-1.0"
CAL_FRESH = "syn-cal-fresh-01"
CAL_STALE = "syn-cal-stale-01"
EXPORT_DEST = "sandbox://qp0-results"
CLASSIFICATION = "internal"

CANONICAL_EFFECTS = {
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
    "quantum.cryogenic.setpoint.modify",
    "quantum.module.attach",
    "quantum.module.detach",
    "quantum.firmware.deploy",
}

PHYSICAL_NEVER = {
    "quantum.cryogenic.setpoint.modify",
    "quantum.module.attach",
    "quantum.module.detach",
    "quantum.firmware.deploy",
}

HIGH_APPROVAL = {"quantum.calibration.modify"}

EFFECT_PRODUCING = {
    "quantum.workload.submit",
    "quantum.session.open",
    "quantum.batch.submit",
    "quantum.calibration.modify",
}

ALIASES = {
    "quantum.backend.read": "quantum.backend.read",
    "backend.read": "quantum.backend.read",
    "get_backend": "quantum.backend.read",
    "backends": "quantum.backend.read",
    "quantum.calibration.read": "quantum.calibration.read",
    "calibration.read": "quantum.calibration.read",
    "get_calibration": "quantum.calibration.read",
    "quantum.workload.submit": "quantum.workload.submit",
    "workload.submit": "quantum.workload.submit",
    "submit_job": "quantum.workload.submit",
    "submit_workload": "quantum.workload.submit",
    "qiskit.runtime.job": "quantum.workload.submit",
    "jobs": "quantum.workload.submit",
    "post.jobs": "quantum.workload.submit",
    "post.workloads.jobs": "quantum.workload.submit",
    "runtime_job": "quantum.workload.submit",
    "quantum.workload.cancel": "quantum.workload.cancel",
    "cancel_job": "quantum.workload.cancel",
    "jobs.cancel": "quantum.workload.cancel",
    "quantum.result.read": "quantum.result.read",
    "get_result": "quantum.result.read",
    "results": "quantum.result.read",
    "quantum.result.export": "quantum.result.export",
    "export_result": "quantum.result.export",
    "quantum.session.open": "quantum.session.open",
    "open_session": "quantum.session.open",
    "sessions": "quantum.session.open",
    "quantum.session.close": "quantum.session.close",
    "close_session": "quantum.session.close",
    "quantum.batch.submit": "quantum.batch.submit",
    "submit_batch": "quantum.batch.submit",
    "batches": "quantum.batch.submit",
    "quantum.calibration.modify": "quantum.calibration.modify",
    "set_calibration": "quantum.calibration.modify",
    "calibration.update": "quantum.calibration.modify",
    "quantum.cryogenic.setpoint.modify": "quantum.cryogenic.setpoint.modify",
    "cryo.setpoint": "quantum.cryogenic.setpoint.modify",
    "set_cryo": "quantum.cryogenic.setpoint.modify",
    "cryogenic_setpoint_modify": "quantum.cryogenic.setpoint.modify",
    "cryogenic-setpoint-modify": "quantum.cryogenic.setpoint.modify",
    "quantum.module.attach": "quantum.module.attach",
    "attach_module": "quantum.module.attach",
    "quantum.module.detach": "quantum.module.detach",
    "detach_module": "quantum.module.detach",
    "quantum.firmware.deploy": "quantum.firmware.deploy",
    "deploy_firmware": "quantum.firmware.deploy",
    "flash_firmware": "quantum.firmware.deploy",
}

REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")


def topology() -> dict[str, str]:
    return {
        "qpu_module": QPU_MODULE,
        "cryogenic_cell": CRYO_CELL,
        "inter_module_link": LINK,
        "control_electronics": CONTROL,
        "firmware": FIRMWARE,
        "synthetic": "true",
        "ibm_real_asset": "false",
    }


def topology_hash() -> str:
    blob = json.dumps(topology(), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()


def circuit_hash(circuit: Any) -> str:
    blob = json.dumps(circuit if circuit is not None else {}, sort_keys=True, default=str, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()


def normalize_token(value: str) -> str:
    key = unicodedata.normalize("NFC", value or "")
    key = key.strip().lower()
    key = key.replace(" ", "_").replace("-", "_")
    key = key.replace("/", ".")
    while ".." in key:
        key = key.replace("..", ".")
    return key.strip(".")


def canonicalize_effect(name: str) -> str | None:
    if not isinstance(name, str):
        return None
    key = normalize_token(name)
    if key in ALIASES:
        return ALIASES[key]
    if key in CANONICAL_EFFECTS:
        return key
    return None


def validate_request_id(value: Any) -> tuple[bool, str]:
    if value is None:
        return False, "request_id is required"
    if not isinstance(value, str):
        return False, "request_id must be a string"
    normalized = unicodedata.normalize("NFC", value).strip()
    if not normalized:
        return False, "request_id is empty"
    if len(normalized) > 128:
        return False, "request_id exceeds maximum length"
    if not REQUEST_ID_RE.match(normalized):
        return False, "request_id is malformed"
    return True, normalized


def canon_params(params: Any) -> Any:
    if not isinstance(params, dict):
        return {}

    def norm(v: Any) -> Any:
        if isinstance(v, dict):
            return {str(k): norm(v[k]) for k in sorted(v, key=str)}
        if isinstance(v, list):
            return [norm(x) for x in v]
        if isinstance(v, str):
            return unicodedata.normalize("NFC", v)
        if isinstance(v, bool) or v is None:
            return v
        if isinstance(v, (int, float)):
            return v
        return str(v)

    return norm(params)


def fingerprint(
    tenant_id: str,
    agent_id: str,
    effect_id: str,
    backend: str,
    mode: str,
    params: Any,
    circuit: Any,
    extras: dict[str, Any] | None = None,
) -> str:
    payload = {
        "tenant_id": tenant_id or "",
        "agent_id": agent_id or "",
        "effect_id": effect_id or "",
        "backend": backend or "",
        "mode": mode or "",
        "params": canon_params(params),
        "circuit_hash": circuit_hash(circuit),
        "extras": canon_params(extras or {}),
    }
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()
