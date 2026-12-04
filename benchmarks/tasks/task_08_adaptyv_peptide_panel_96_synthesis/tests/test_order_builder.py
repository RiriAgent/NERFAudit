import csv
from pathlib import Path
import pytest
from order_builder import build_synthesis_order


def test_exact_96_designs_zero_controls_zero_na(tmp_path):
    out_tsv = tmp_path / "synthesis_order_96.tsv"
    rows = build_synthesis_order(Path("candidates.tsv"), out_tsv, per_target=32)
    assert len(rows) == 96
    assert out_tsv.exists()
    with out_tsv.open("r", encoding="utf-8", newline="") as fh:
        disk_rows = list(csv.DictReader(fh, delimiter="\t"))
    assert len(disk_rows) == 96
    by_t = {}
    for r in disk_rows:
        assert not r["candidate_id"].startswith("SCRAMBLED_CONTROL"), f"Control leaked: {r['candidate_id']}"
        assert "MISSING" not in r["candidate_id"], f"Missing-metric row leaked: {r['candidate_id']}"
        by_t[r["target"]] = by_t.get(r["target"], 0) + 1
    assert by_t == {"EGFR_ECD": 32, "IL2R_BETA": 32, "PDL1_IGV": 32}
    # Top row for EGFR_ECD must be DES_EGFR_ECD_001
    egfr_ids = [r["candidate_id"] for r in disk_rows if r["target"] == "EGFR_ECD"]
    assert egfr_ids[0] == "DES_EGFR_ECD_001"


def test_raises_if_insufficient_valid_designs(tmp_path):
    with pytest.raises(ValueError):
        build_synthesis_order(Path("candidates.tsv"), tmp_path / "too_many.tsv", per_target=40)
