import tempfile

from backend.app.store import RunStore


def test_duplicate_dispatch_blocked():
    with tempfile.TemporaryDirectory() as d:
        s = RunStore(f"{d}/state.db")
        base = {
            "trace_id": "t1", "tenant_id": "a", "effect_key": "same", "request": {"x": 1}, "director_plan": "p",
            "decision": "PERMIT", "reason": "ok", "approval_token": None,
        }
        s.create(**base)
        assert s.mark_dispatched("t1", "a", "r1") is True
        base["trace_id"] = "t2"
        s.create(**base)
        assert s.mark_dispatched("t2", "a", "r2") is False


def test_cross_tenant_lookup_fails_closed():
    with tempfile.TemporaryDirectory() as d:
        s = RunStore(f"{d}/state.db")
        s.create(trace_id="t1", tenant_id="a", effect_key="k", request={"x": 1}, director_plan="p",
                 decision="PERMIT", reason="ok", approval_token=None)
        assert s.get("t1", "b") is None
