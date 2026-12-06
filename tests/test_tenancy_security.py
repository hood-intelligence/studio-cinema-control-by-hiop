from __future__ import annotations

import json

import pytest
from fastapi import HTTPException

from backend.app.tenancy import approver_context, enforce_tenant, resolve_tenant


def test_anonymous_access_is_disabled_by_default(monkeypatch):
    monkeypatch.delenv("HIOP_ALLOW_ANONYMOUS_DEMO", raising=False)
    monkeypatch.delenv("HIOP_TENANT_TOKENS", raising=False)
    with pytest.raises(HTTPException) as exc:
        resolve_tenant(None)
    assert exc.value.status_code == 401


def test_anonymous_demo_requires_explicit_opt_in(monkeypatch):
    monkeypatch.setenv("HIOP_ALLOW_ANONYMOUS_DEMO", "true")
    monkeypatch.setenv("HIOP_DEMO_TENANT", "public-demo")
    assert resolve_tenant(None) == "public-demo"


def test_tenant_is_derived_from_server_credential(monkeypatch):
    monkeypatch.setenv("HIOP_ALLOW_ANONYMOUS_DEMO", "false")
    monkeypatch.setenv("HIOP_TENANT_TOKENS", json.dumps({"operator-secret": "tenant-a"}))
    assert resolve_tenant("Bearer operator-secret") == "tenant-a"


def test_unknown_tenant_credential_is_rejected(monkeypatch):
    monkeypatch.setenv("HIOP_TENANT_TOKENS", json.dumps({"operator-secret": "tenant-a"}))
    with pytest.raises(HTTPException) as exc:
        resolve_tenant("Bearer attacker-secret")
    assert exc.value.status_code == 401


def test_client_cannot_select_another_tenant():
    with pytest.raises(HTTPException) as exc:
        enforce_tenant("tenant-a", "tenant-b")
    assert exc.value.status_code == 403


def test_approver_requires_separate_tenant_bound_credential(monkeypatch):
    monkeypatch.setenv(
        "HIOP_APPROVER_TOKENS",
        json.dumps({"human-secret": {"tenant_id": "tenant-a", "principal_id": "approver-7"}}),
    )
    assert approver_context("Bearer human-secret") == ("tenant-a", "approver-7")


def test_operator_token_cannot_be_used_as_approver(monkeypatch):
    monkeypatch.setenv("HIOP_TENANT_TOKENS", json.dumps({"operator-secret": "tenant-a"}))
    monkeypatch.delenv("HIOP_APPROVER_TOKENS", raising=False)
    with pytest.raises(HTTPException) as exc:
        approver_context("Bearer operator-secret")
    assert exc.value.status_code == 403
