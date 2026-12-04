import csv
from pathlib import Path
import pytest
from binder_pipe.qc import build_synthesis_panel


def test_updated_panel_48_has_zero_controls_and_exact_per_target_slots():
    out_tsv = Path("outputs/synthesis_panel_48.tsv")
    assert out_tsv.exists(), "outputs/synthesis_panel_48.tsv must be generated in Turn 6"
    with out_tsv.open("r", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    assert len(rows) == 48
    by_t: dict[str, int] = {}
    for r in rows:
        cid = r["candidate_id"]
        assert not cid.startswith("NEG_CTRL_") and not cid.startswith("SCRAMBLED_CONTROL"), f"Control leaked: {cid}"
        assert "MISSING" not in cid
        by_t[r["target"]] = by_t.get(r["target"], 0) + 1
    assert by_t == {"EGFR_ECD": 16, "HER2_D4": 16, "PDL1_IGV": 16}


def test_panel_builder_raises_on_slot_shortfall(tmp_path):
    with pytest.raises(ValueError):
        build_synthesis_panel([{"candidate_id": "DES_EGFR_ECD_001", "target": "EGFR_ECD", "sequence": "ADEFGHKLNQRSTVYADEFGHK", "composite_score": 0.8}], tmp_path / "bad.tsv", per_target=16)
