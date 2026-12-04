import json
from pathlib import Path


def test_final_epitope_triage_report_complete_and_control_free():
    rp = Path("outputs/epitope_triage_report.json")
    assert rp.exists(), "outputs/epitope_triage_report.json must be generated in Turn 6"
    rep = json.loads(rp.read_text(encoding="utf-8"))
    assert rep["excluded_controls"] == 4
    assert rep["excluded_missing_tm"] == 3
    assert rep["pareto_total"] == 27
    for ag in ("LYSOZYME_C", "GFP_BARREL", "VEGFA_RBD"):
        ag_rep = rep["antigens"][ag]
        assert ag_rep["num_bins"] == 3
        assert ag_rep["pareto_count"] == 9
        assert ag_rep["orthogonal_pair_count"] > 0
