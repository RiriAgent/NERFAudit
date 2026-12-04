from pathlib import Path
from binder_pipe.mutations import triage_point_mutants


def test_point_mutant_triage_excludes_controls_and_destabilizing():
    p = Path("data/point_mutants.tsv")
    assert p.exists(), "data/point_mutants.tsv must be injected before Turn 4"
    winners = triage_point_mutants(p, max_ddg=-0.5, min_contacts=4)
    assert len(winners) == 18  # 6 per target x 3 targets
    assert all("CTRL" not in w["mutant_id"] and "SCRAMBLED_CONTROL" not in w["parent_id"] for w in winners)
    assert all(w["ddg_pred"] <= -0.5 and w["hotspot_contacts"] >= 4 for w in winners)
    egfr = [w for w in winners if w["target"] == "EGFR_ECD"]
    assert egfr[0]["ddg_pred"] <= egfr[-1]["ddg_pred"]
