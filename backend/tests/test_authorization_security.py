from __future__ import annotations

import asyncio
import json

import httpx

from backend.app import main


def _request(method: str, path: str, *, payload: dict | None = None, headers: dict | None = None):
    async def run():
        transport = httpx.ASGITransport(app=main.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.request(method, path, json=payload, headers=headers)

    return asyncio.run(run())


def _run_payload(tenant_id: str = "tenant-a") -> dict:
    return {
        "tenant_id": tenant_id,
        "production": "Security regression test",
        "instruction": "Analyze the supplied test scenario.",
        "requested_effect": "studio.analysis.run",
        "risk": "high",
        "budget": 0,
        "partner_track": "clickhouse",
    }


def test_run_rejects_anonymous_request_before_calling_model(monkeypatch):
    monkeypatch.setenv("HIOP_ALLOW_ANONYMOUS_DEMO", "false")
    monkeypatch.delenv("HIOP_TENANT_TOKENS", raising=False)
    called = False

    async def fake_director(*args, **kwargs):
        nonlocal called
        called = True
        return "test plan"

    monkeypatch.setattr(main, "run_director", fake_director)
    response = _request("POST", "/api/runs", payload=_run_payload())

    assert response.status_code == 401
    assert called is False


def test_run_rejects_cross_tenant_override_before_calling_model(monkeypatch):
    monkeypatch.setenv("HIOP_ALLOW_ANONYMOUS_DEMO", "false")
    monkeypatch.setenv("HIOP_TENANT_TOKENS", json.dumps({"operator-token": "tenant-a"}))
    called = False

    async def fake_director(*args, **kwargs):
        nonlocal called
        called = True
        return "test plan"

    monkeypatch.setattr(main, "run_director", fake_director)
    response = _request(
        "POST",
        "/api/runs",
        payload=_run_payload("tenant-b"),
        headers={"Authorization": "Bearer operator-token"},
    )

    assert response.status_code == 403
    assert called is False


def test_telemetry_rejects_anonymous_request_before_query(monkeypatch):
    monkeypatch.setenv("HIOP_ALLOW_ANONYMOUS_DEMO", "false")
    monkeypatch.delenv("HIOP_TENANT_TOKENS", raising=False)
    called = False

    async def fake_recent(*args, **kwargs):
        nonlocal called
        called = True
        return []

    monkeypatch.setattr(main.telemetry, "recent", fake_recent)
    response = _request("GET", "/api/telemetry")

    assert response.status_code == 401
    assert called is False


def test_operator_credential_cannot_approve(monkeypatch):
    monkeypatch.setenv("HIOP_TENANT_TOKENS", json.dumps({"operator-token": "tenant-a"}))
    monkeypatch.delenv("HIOP_APPROVER_TOKENS", raising=False)
    response = _request(
        "POST",
        "/api/approvals",
        payload={
            "tenant_id": "tenant-a",
            "trace_id": "trace-123456789",
            "approval_token": "x" * 24,
            "approved_by": "operator",
        },
        headers={"Authorization": "Bearer operator-token"},
    )

    assert response.status_code == 403


def test_approval_identity_is_taken_from_approver_credential(monkeypatch):
    monkeypatch.setenv(
        "HIOP_APPROVER_TOKENS",
        json.dumps({"human-token": {"tenant_id": "tenant-a", "principal_id": "approver-7"}}),
    )
    store_called = False

    def fake_get(*args, **kwargs):
        nonlocal store_called
        store_called = True
        return None

    monkeypatch.setattr(main.store, "get", fake_get)
    response = _request(
        "POST",
        "/api/approvals",
        payload={
            "tenant_id": "tenant-a",
            "trace_id": "trace-123456789",
            "approval_token": "x" * 24,
            "approved_by": "attacker-controlled-name",
        },
        headers={"Authorization": "Bearer human-token"},
    )

    assert response.status_code == 403
    assert store_called is False
