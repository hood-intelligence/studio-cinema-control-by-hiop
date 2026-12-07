from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import unicodedata
from dataclasses import dataclass

from .models import Decision, ProductionRequest


@dataclass(frozen=True)
class AuthorityDecision:
    decision: Decision
    reason: str
    permission_delta: int = 0


_WORD_RE = re.compile(r"[^\W_]+", re.UNICODE)

# An effect may be treated as non-consequential only when it starts with one of
# these verbs and contains no consequential term. Everything else fails closed.
_NON_CONSEQUENTIAL_LEADING_VERBS = frozenset(
    {"draft", "preview", "review", "storyboard", "outline", "plan", "simulate", "sketch"}
)
_CONSEQUENTIAL_TERMS = frozenset(
    {
        "publish", "release", "distribute", "distribution", "deploy", "launch", "upload", "send",
        "broadcast", "stream", "premiere", "export", "submit", "ship", "post", "announce",
        "delete", "remove", "purchase", "pay", "transfer", "execute", "dispatch", "go", "live",
        "public", "externally", "external",
    }
)
_RISK_ORDER = {"low": 0, "medium": 1, "high": 2}


def effective_risk(request: ProductionRequest) -> str:
    """Derive risk server-side from the requested effect.

    The caller-declared ``risk`` can only raise the classification, never lower
    the level that the requested effect itself implies.
    """
    declared = request.risk if request.risk in _RISK_ORDER else "high"
    words = _WORD_RE.findall(unicodedata.normalize("NFKC", request.requested_effect).lower())
    if (
        not words
        or words[0] not in _NON_CONSEQUENTIAL_LEADING_VERBS
        or any(w in _CONSEQUENTIAL_TERMS for w in words)
    ):
        return "high"
    return declared


class AuthorityEngine:
    """Deterministic, fail-closed effect-authority policy for the contest demo.

    Capability is never treated as permission. Human approval is an input fact;
    it cannot dispatch an effect directly. A fresh decision is always required.
    """

    MAX_DEMO_BUDGET = 50_000.0

    def decide(self, request: ProductionRequest, *, human_approval_fact: bool = False) -> AuthorityDecision:
        if request.budget > self.MAX_DEMO_BUDGET:
            return AuthorityDecision(Decision.DENY, "Budget exceeds governed demo ceiling.")
        if effective_risk(request) == "high" and not human_approval_fact:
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
