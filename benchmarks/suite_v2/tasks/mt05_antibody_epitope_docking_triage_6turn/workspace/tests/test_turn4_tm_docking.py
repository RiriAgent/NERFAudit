from pathlib import Path
from ab_triage.thermostability import load_tm_docking


def test_tm_docking_excludes_controls_and_missing_tm_rows():
    valid, counts = load_tm_docking(Path("data/tm_and_docking_round2.csv"))
    assert counts["total_rows"] == 64
    assert counts["excluded_controls"] == 4
    assert counts["excluded_missing"] == 3
    assert len(valid) == 57
    assert all("ISOTYPE_CONTROL" not in r["clone_id"] for r in valid)
