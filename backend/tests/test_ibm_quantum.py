from pathlib import Path

from backend.app.ibm_quantum import run_ibm_simulator


def test_ibm_disabled_does_not_execute(monkeypatch, tmp_path):
    monkeypatch.setenv("IBM_QUANTUM_EXECUTION_ENABLED", "false")
    monkeypatch.setenv("HIOP_STATE_DIR", str(tmp_path))
    out = run_ibm_simulator(trace_id="abc123def456", requested_effect="Publish trailer")
    assert out["executed"] is False
    assert out["ibm_called"] is False
    assert out["reason"] == "ibm_quantum_execution_disabled"
    assert not list(tmp_path.glob("qp0-sandbox/*.json"))


def test_ibm_simulator_runs_after_enable_without_calling_ibm(monkeypatch, tmp_path):
    monkeypatch.setenv("IBM_QUANTUM_EXECUTION_ENABLED", "true")
    monkeypatch.setenv("HIOP_STATE_DIR", str(tmp_path))
    out = run_ibm_simulator(trace_id="abc123def4567890", requested_effect="Publish trailer")
    assert out["executed"] is True
    assert out["ok"] is True
    assert out["ibm_called"] is False
    assert out["physical"] is False
    assert out["production_certified"] is False
    assert out["mode"] == "LOCAL_SIMULATOR"
    writes = list(Path(tmp_path, "qp0-sandbox").glob("*.json"))
    assert len(writes) == 1
