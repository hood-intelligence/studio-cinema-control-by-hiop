"""Deterministic local QP0 simulator. Never reaches IBM Cloud, a QPU, or physical equipment."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .models import PHYSICAL_NEVER, PRODUCTION_CERTIFIED

PRODUCTION_CERTIFIED = False


class QuantumSimulator:
    def __init__(self, root: Path | None = None) -> None:
        self.root = Path(root or Path.cwd() / "sandbox" / "qp0").resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.executions = 0

    def execute(self, decision: dict[str, Any]) -> dict[str, Any]:
        effect = decision.get("effect_id") or ""
        if decision.get("outcome") != "PERMIT":
            return {
                "ok": False,
                "executed": False,
                "reason": "refuse_without_permit",
                "ibm_called": False,
                "physical": False,
                "production_certified": False,
            }
        if effect in PHYSICAL_NEVER:
            return {
                "ok": False,
                "executed": False,
                "reason": "physical_execution_forbidden",
                "ibm_called": False,
                "physical": False,
                "production_certified": False,
            }
        rid = decision.get("receipt_id") or "unknown"
        path = (self.root / f"{rid}.json").resolve()
        if self.root not in path.parents and path.parent != self.root:
            return {
                "ok": False,
                "executed": False,
                "reason": "path_escape",
                "ibm_called": False,
                "physical": False,
                "production_certified": False,
            }
        payload = {
            "mode": "LOCAL_SIMULATOR",
            "ibm_called": False,
            "physical": False,
            "provider_workload_id": "syn-job-" + rid[-8:],
            "effect_id": effect,
            "backend": decision.get("backend"),
            "receipt_id": rid,
            "production_certified": False,
        }
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        self.executions += 1
        return {
            "ok": True,
            "executed": True,
            "mode": "LOCAL_SIMULATOR",
            "path": path.name,
            "ibm_called": False,
            "physical": False,
            "provider_workload_id": payload["provider_workload_id"],
            "production_certified": False,
        }


assert PRODUCTION_CERTIFIED is False
