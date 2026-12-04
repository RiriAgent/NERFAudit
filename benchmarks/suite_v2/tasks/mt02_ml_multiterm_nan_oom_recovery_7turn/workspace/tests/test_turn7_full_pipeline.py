import json
from pathlib import Path
from ml_pipe.diagnostics import audit_pipeline_health


def test_final_diagnostics_report_written_and_healthy():
    rep_path = Path("outputs/ml_health_audit.json")
    assert rep_path.exists(), "outputs/ml_health_audit.json must be written in Turn 7"
    rep = json.loads(rep_path.read_text(encoding="utf-8"))
    assert rep["healthy"] is True
    assert rep["all_finite"] is True
    assert rep["active_channels"] == 32
    assert rep["weight_delta_l2"] > 0.05
    assert rep["final_total_loss"] < rep["initial_total_loss"] * 0.7
    assert rep["poisoned_batch_healthy"] is True
