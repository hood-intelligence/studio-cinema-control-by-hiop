"""Studio Cinema adapter for accepted IBM QP0 RC4.

Runs the local HIOP quantum simulator only after a Studio HIOP PERMIT.
Never calls IBM Cloud, Qiskit Runtime, or a physical QPU.
"""
from __future__ import annotations

import os
from pathlib import Path

from backend.hiop_quantum.models import AGENT, BACKEND, TENANT, topology_hash
from backend.hiop_quantum.profile import QuantumStore, authorize_quantum_effect
from backend.hiop_quantum.simulator import QuantumSimulator

ACCEPTED_IBM_RC4_SHA256 = "b95583eeabb59da7d4dd3287722105855ee59a630d1a955f967afbac7205ee54"


def ibm_execution_enabled() -> bool:
    return os.getenv("IBM_QUANTUM_EXECUTION_ENABLED", "false").lower() == "true"


def _root() -> Path:
    return Path(os.getenv("HIOP_STATE_DIR", "runtime")).resolve()


def run_ibm_simulator(*, trace_id: str, requested_effect: str) -> dict:
    """Authorize and execute a synthetic QP0 workload. Fail closed if not PERMIT/executed."""
    if not ibm_execution_enabled():
        return {
            "ok": False,
            "executed": False,
            "reason": "ibm_quantum_execution_disabled",
            "ibm_called": False,
            "physical": False,
            "production_certified": False,
        }
    store = QuantumStore(_root() / "qp0.sqlite")
    sim = QuantumSimulator(_root() / "qp0-sandbox")
    request_id = "studio-" + "".join(ch if ch.isalnum() else "-" for ch in trace_id)[:48]
    req = {
        "tenant_id": TENANT,
        "agent_id": AGENT,
        "effect": "quantum.workload.submit",
        "request_id": request_id,
        "backend": BACKEND,
        "mode": "job",
        "shots": 16,
        "execution_seconds": 10,
        "circuit": {"gates": ["h"], "studio_effect": requested_effect},
        "calibration_id": "syn-cal-fresh-01",
        "topology_hash": topology_hash(),
    }
    result = authorize_quantum_effect(req, store=store, simulator=sim)
    decision = result.get("decision") or {}
    execution = result.get("execution") or {}
    return {
        "ok": bool(execution.get("executed")) and decision.get("outcome") == "PERMIT",
        "executed": bool(execution.get("executed")),
        "outcome": decision.get("outcome"),
        "code": decision.get("code"),
        "ibm_called": bool(execution.get("ibm_called")),
        "physical": bool(execution.get("physical")),
        "mode": execution.get("mode") or "LOCAL_SIMULATOR",
        "provider_workload_id": execution.get("provider_workload_id"),
        "production_certified": False,
        "accepted_source_sha256": ACCEPTED_IBM_RC4_SHA256,
        "studio_trace_id": trace_id,
    }
