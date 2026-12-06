from __future__ import annotations

import hmac
import json
import logging
import os

from fastapi import Header, HTTPException

log = logging.getLogger("hiop.studio")

DEFAULT_TENANT = "demo-studio"


def _tenant_tokens() -> dict[str, str]:
    """Server-side credential registry: {bearer_token: tenant_id} from HIOP_TENANT_TOKENS (JSON object)."""
    raw = os.getenv("HIOP_TENANT_TOKENS", "").strip()
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
    except ValueError:
        log.error(
            "HIOP_TENANT_TOKENS is not valid JSON; no tenant credentials are loaded."
        )
        return {}
    if not isinstance(parsed, dict):
        return {}
    return {str(k): str(v) for k, v in parsed.items() if k and v and len(str(v)) <= 80}


def _anonymous_allowed() -> bool:
    return os.getenv("HIOP_ALLOW_ANONYMOUS_DEMO", "true").lower() == "true"


def resolve_tenant(authorization: str | None) -> str:
    """Derive the tenant from server-held state only; never from client-supplied tenant fields."""
    if authorization:
        scheme, _, presented = authorization.partition(" ")
        presented = presented.strip()
        if scheme.lower() != "bearer" or not presented:
            raise HTTPException(status_code=401, detail="Invalid credentials.")
        matched: str | None = None
        for token, tenant in _tenant_tokens().items():
            # Constant-time comparison against every configured credential.
            if hmac.compare_digest(token.encode(), presented.encode()):
                matched = tenant
        if matched is None:
            raise HTTPException(status_code=401, detail="Invalid credentials.")
        return matched
    if _anonymous_allowed():
        # Unauthenticated callers are confined to the shared public demo tenant only.
        return os.getenv("HIOP_DEMO_TENANT", DEFAULT_TENANT)
    raise HTTPException(status_code=401, detail="Authentication required.")


async def tenant_context(authorization: str | None = Header(default=None)) -> str:
    return resolve_tenant(authorization)


def enforce_tenant(authenticated_tenant: str, requested_tenant: str | None) -> str:
    """A client-supplied tenant is accepted only if it equals the server-derived tenant."""
    if requested_tenant is not None and requested_tenant != authenticated_tenant:
        raise HTTPException(status_code=403, detail="Tenant access denied.")
    return authenticated_tenant
