from __future__ import annotations

import hmac
import json
import logging
import os
from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request

log = logging.getLogger("hiop.studio.auth")

TOKEN_HEADER = "X-HIOP-Token"
ROLE_OPERATOR = "operator"
ROLE_APPROVER = "approver"


@dataclass(frozen=True)
class Principal:
    subject: str
    tenant_id: str
    roles: frozenset[str]


def _load_principals() -> list[tuple[str, Principal]]:
    """Load credentials from HIOP_API_TOKENS.

    Expected format: {"<secret token>": {"subject": "...", "tenant_id": "...", "roles": ["operator", "approver"]}}
    Missing or malformed configuration yields no principals, so every request is rejected (fail closed).
    """
    raw = os.getenv("HIOP_API_TOKENS", "").strip()
    if not raw:
        return []
    try:
        data = json.loads(raw)
        principals: list[tuple[str, Principal]] = []
        for token, spec in data.items():
            if not isinstance(token, str) or len(token) < 24:
                log.error(
                    "Ignoring HIOP_API_TOKENS entry with a token shorter than 24 characters."
                )
                continue
            principals.append(
                (
                    token,
                    Principal(
                        subject=str(spec["subject"]),
                        tenant_id=str(spec["tenant_id"]),
                        roles=frozenset(str(r) for r in spec.get("roles", [])),
                    ),
                )
            )
        return principals
    except Exception:
        log.error(
            "HIOP_API_TOKENS is malformed; all authenticated routes will reject requests."
        )
        return []


async def authenticate(request: Request) -> Principal:
    presented = request.headers.get(TOKEN_HEADER, "")
    principals = _load_principals()
    if not principals:
        raise HTTPException(
            status_code=503, detail="Authentication is not configured; request refused."
        )
    match: Principal | None = None
    for token, principal in principals:
        # Compare against every entry to avoid early-exit timing differences.
        if hmac.compare_digest(presented.encode(), token.encode()):
            match = principal
    if match is None:
        raise HTTPException(status_code=401, detail="Authentication required.")
    return match


def require_role(role: str):
    async def _dep(principal: Principal = Depends(authenticate)) -> Principal:
        if role not in principal.roles:
            raise HTTPException(status_code=403, detail=f"Role '{role}' required.")
        return principal

    return _dep


def enforce_tenant(principal: Principal, tenant_id: str) -> None:
    if not hmac.compare_digest(principal.tenant_id.encode(), tenant_id.encode()):
        raise HTTPException(status_code=403, detail="Tenant access denied.")
