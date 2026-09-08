from backend.app.authority import AuthorityEngine, effect_key, issue_approval_token, verify_approval_token
from backend.app.models import Decision, ProductionRequest


def request(risk="high", budget=7500):
    return ProductionRequest(
        tenant_id="tenant-a", actor_id="gemini-director", production="Orbital Alpha",
        instruction="Plan launch trailer", requested_effect="Release package", risk=risk, budget=budget,
    )


def test_high_risk_requires_approval_and_never_dispatches_directly():
    d = AuthorityEngine().decide(request())
    assert d.decision == Decision.PERMIT_WITH_APPROVAL
    assert d.permission_delta == 0


def test_human_approval_requires_fresh_decision_then_permit():
    d = AuthorityEngine().decide(request(), human_approval_fact=True)
    assert d.decision == Decision.PERMIT
    assert d.permission_delta == 0


def test_budget_ceiling_denies_even_with_approval():
    d = AuthorityEngine().decide(request(budget=50001), human_approval_fact=True)
    assert d.decision == Decision.DENY


def test_approval_token_is_bound_to_tenant_trace_and_effect(monkeypatch):
    monkeypatch.setenv("HIOP_APPROVAL_SECRET", "test-secret")
    r = request()
    k = effect_key(r)
    t = issue_approval_token("trace-123456", "tenant-a", k)
    assert verify_approval_token(t, "trace-123456", "tenant-a", k)
    assert not verify_approval_token(t, "trace-123456", "tenant-b", k)
