from pathlib import Path
from binder_pipe.scoring import is_negative_control, load_and_score_candidates


def test_control_detection_covers_case_class_and_prefixes():
    assert is_negative_control({"candidate_id": "DES_1", "is_control": "TRUE"}) is True
    assert is_negative_control({"candidate_id": "NEG_CTRL_EGFR_01", "is_control": "false"}) is True
    assert is_negative_control({"candidate_id": "SCRAMBLED_CONTROL_X_01", "is_control": "false"}) is True
    assert is_negative_control({"candidate_id": "DES_2", "is_control": "false", "candidate_class": "random_negative"}) is True
    assert is_negative_control({"candidate_id": "DES_EGFR_ECD_001", "is_control": "false", "candidate_class": "design"}) is False


def test_scoring_excludes_all_controls_and_na_metrics():
    rows, counts = load_and_score_candidates(Path("data/candidates_192.tsv"))
    assert counts["total_rows"] == 192
    assert counts["excluded_controls"] == 12
    assert counts["excluded_missing"] == 12
    assert len(rows) == 168
    assert all("SCRAMBLED_CONTROL" not in r["candidate_id"] for r in rows)
    assert all("MISSING" not in r["candidate_id"] for r in rows)
    egfr = [r for r in rows if r["target"] == "EGFR_ECD"]
    assert egfr[0]["candidate_id"] == "DES_EGFR_ECD_001"
