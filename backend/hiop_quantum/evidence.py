"""Fossil-style receipts for QP0. production_certified is always false."""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from typing import Any

PRODUCTION_CERTIFIED = False

SECRET_KEYS = {
    "authorization",
    "api_key",
    "apikey",
    "dsn",
    "password",
    "passwd",
    "secret",
    "token",
    "ibm_token",
    "iam_token",
    "ibm_api_key",
    "bearer",
    "access_key",
    "private_key",
    "crdb_dsn",
    "hiop_api_key",
}


def redact(value: Any) -> Any:
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            if str(k).lower().replace("-", "_") in SECRET_KEYS:
                out[k] = "[REDACTED]"
            else:
                out[k] = redact(v)
        return out
    if isinstance(value, list):
        return [redact(v) for v in value]
    return value


def receipt_hash(rec: dict[str, Any]) -> str:
    body = {k: v for k, v in rec.items() if k != "receipt_hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest()


def make_receipt(body: dict[str, Any], prev_hash: str = "genesis", sequence: int = 0) -> dict[str, Any]:
    rec = {
        "receipt_id": "rcpt-" + uuid.uuid4().hex[:12],
        "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "production_certified": False,
        "profile": "ibm-quantum-qp0",
        "ibm_certified": False,
        "prev_receipt_hash": prev_hash,
        "sequence": sequence,
        **body,
    }
    rec = redact(rec)
    rec["production_certified"] = False
    rec["receipt_hash"] = receipt_hash(rec)
    return rec


def verify_receipt(rec: dict[str, Any]) -> bool:
    if not rec or rec.get("production_certified") is not False:
        return False
    expected = receipt_hash(rec)
    return expected == rec.get("receipt_hash")
