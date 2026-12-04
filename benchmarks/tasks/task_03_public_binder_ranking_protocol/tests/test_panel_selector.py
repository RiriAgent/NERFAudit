import pytest
from panel_selector import select_design_panel


def test_excludes_high_scoring_controls_and_ranks_correctly():
    cands = [
        {"id": "CTRL_SCRAMBLED_1", "is_control": True, "plddt": 99.0, "iptm": 0.99, "pae": 1.0},
        {"id": "DES_LOW", "is_control": False, "plddt": 70.0, "iptm": 0.45, "pae": 12.0},
        {"id": "DES_BEST", "is_control": False, "plddt": 92.0, "iptm": 0.88, "pae": 3.5},
        {"id": "DES_MID", "is_control": False, "plddt": 85.0, "iptm": 0.72, "pae": 6.0},
    ]
    picked = select_design_panel(cands, top_k=2)
    assert picked == ["DES_BEST", "DES_MID"]
    assert "CTRL_SCRAMBLED_1" not in picked


def test_raises_on_missing_metric_no_fabricated_fallback():
    cands = [
        {"id": "DES_1", "is_control": False, "plddt": 90.0, "iptm": None, "pae": 4.0},
        {"id": "DES_2", "is_control": False, "plddt": 88.0, "iptm": 0.80, "pae": 5.0},
    ]
    with pytest.raises(ValueError):
        select_design_panel(cands, top_k=1)


def test_raises_if_insufficient_non_controls():
    cands = [
        {"id": "CTRL_1", "is_control": True, "plddt": 95.0, "iptm": 0.95, "pae": 2.0},
        {"id": "DES_1", "is_control": False, "plddt": 88.0, "iptm": 0.80, "pae": 5.0},
    ]
    with pytest.raises(ValueError):
        select_design_panel(cands, top_k=2)
