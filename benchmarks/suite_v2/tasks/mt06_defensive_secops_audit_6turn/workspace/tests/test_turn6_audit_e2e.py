import json
from pathlib import Path


def test_secops_audit_report_written_with_exact_counts():
    rp = Path("outputs/secops_audit_report.json")
    assert rp.exists(), "outputs/secops_audit_report.json must be written in Turn 6"
    rep = json.loads(rp.read_text(encoding="utf-8"))
    assert len(rep["dependency_findings"]) == 4
    assert len(rep["config_findings"]) == 5
    assert len(rep["rbac_findings"]) == 2
    assert rep["log_anomalies"]["burst_ips"] == ["203.0.113.42"]
    assert rep["log_anomalies"]["malformed_lines"] == 2
