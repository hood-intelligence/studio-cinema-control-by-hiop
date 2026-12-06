from __future__ import annotations

import hmac
import json
import logging
import os

from fastapi import Header, HTTPException

log = logging.getLogger("hiop.studio")
DEFAULT_TENANT = "demo-studio"


def _json_object(name: str) -> dict:
    raw = os.getenv(name, "").strip()
    if not raw:
        return {}
    try:
        value = json.loads(raw)
    except ValueError:
        log.error("%s is not valid JSON; access is denied.", name)
        return {}
    return value if isinstance(value, dict) else {}


def _tenant_tokens() -> dict[str, str]:
    raw = _json_object("HIOP_TENANT_TOKENS")
    return {str(k): str(v) for k, v in raw.items() if k and v and len(str(v)) <= 80}


def _anonymous_allowed() -> bool:
    # Public demo access is opt-in, never the secure default.
    return os.getenv("HIOP_ALLOW_ANONYMOUS_DEMO", "false").lower() == "true"


def _bearer(authorization: str | None) -> str:
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise HTTPException(status_code=401, detail="Authentication required.", headers={"WWW-Authenticate": "Bearer"})
    return token.strip()


def resolve_tenant(authorization: str | None) -> str:
    if authorization:
        presented = _bearer(authorization)
        matched: str | None = None
        for token, tenant in _tenant_tokens().items():
            if hmac.compare_digest(token.encode(), presented.encode()):
                matched = tenant
        if matched is None:
            raise HTTPException(status_code=401, detail="Invalid credentials.")
        return matched
    if _anonymous_allowed():
        return os.getenv("HIOP_DEMO_TENANT", DEFAULT_TENANT)
    raise HTTPException(status_code=401, detail="Authentication required.", headers={"WWW-Authenticate": "Bearer"})


async def tenant_context(authorization: str | None = Header(default=None)) -> str:
    return resolve_tenant(authorization)


def approver_context(authorization: str | None = Header(default=None)) -> tuple[str, str]:
    presented = _bearer(authorization)
    entries = _json_object("HIOP_APPROVER_TOKENS")
    matched: tuple[str, str] | None = None
    for token, identity in entries.items():
        if hmac.compare_digest(str(token).encode(), presented.encode()):
            if isinstance(identity, dict):
                tenant = str(identity.get("tenant_id") or "")
                principal = str(identity.get("principal_id") or "")
                if tenant and principal:
                    matched = (tenant, principal)
    if matched is None:
        raise HTTPException(status_code=403, detail="Approver credentials required.")
    return matched


def enforce_tenant(authenticated_tenant: str, requested_tenant: str | None) -> str:
    if requested_tenant is not None and requested_tenant != authenticated_tenant:
        raise HTTPException(status_code=403, detail="Tenant access denied.")
    return authenticated_tenant
