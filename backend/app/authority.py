from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
from dataclasses import dataclass
from typing import Any

from .models import Decision, ProductionRequest


@dataclass(frozen=True)
class AuthorityDecision:
    decision: Decision
    reason: str
    permission_delta: int = 0


class AuthorityEngine:
    """Deterministic, fail-closed effect-authority policy for the contest demo.

    Capability is never treated as permission. Human approval is an input fact;
    it cannot dispatch an effect directly. A fresh decision is always required.
    """

    MAX_DEMO_BUDGET = 50_000.0

    def decide(self, request: ProductionRequest, *, human_approval_fact: bool = False) -> AuthorityDecision:
        if request.budget > self.MAX_DEMO_BUDGET:
            return AuthorityDecision(Decision.DENY, "Budget exceeds governed demo ceiling.")
        if request.risk == "high" and not human_approval_fact:
            return AuthorityDecision(
                Decision.PERMIT_WITH_APPROVAL,
                "High-risk production effect requires a bounded human approval fact and fresh decision.",
            )
        return AuthorityDecision(Decision.PERMIT, "Request satisfies current demo policy.")


def effect_key(request: ProductionRequest) -> str:
    normalized = {
        "tenant_id": request.tenant_id,
        "production": request.production.strip(),
        "requested_effect": request.requested_effect.strip(),
        "instruction": request.instruction.strip(),
        "budget": round(request.budget, 2),
        "partner_track": getattr(request, "partner_track", "clickhouse"),
    }
    return hashlib.sha256(json.dumps(normalized, sort_keys=True).encode()).hexdigest()


def _secret() -> bytes:
    value = os.getenv("HIOP_APPROVAL_SECRET")
    if not value:
        # Safe for local demo restarts; production deployment should inject a secret.
        value = secrets.token_urlsafe(32)
        os.environ["HIOP_APPROVAL_SECRET"] = value
    return value.encode()


def issue_approval_token(trace_id: str, tenant_id: str, key: str) -> str:
    payload = f"{trace_id}:{tenant_id}:{key}"
    mac = hmac.new(_secret(), payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}:{mac}"


def verify_approval_token(token: str, trace_id: str, tenant_id: str, key: str) -> bool:
    expected = issue_approval_token(trace_id, tenant_id, key)
    return hmac.compare_digest(token, expected)
