from pathlib import Path
from binder_pipe.contacts import filter_by_hotspot_contacts
from binder_pipe.scoring import load_and_score_candidates
from binder_pipe.selectivity import compute_selectivity_matrix


def test_isoform_selectivity_excludes_promiscuous_binders():
    scored, _ = load_and_score_candidates(Path("data/candidates_192.tsv"))
    contacts_ok = filter_by_hotspot_contacts(scored, Path("data/receptor_hotspots.json"))
    sel = compute_selectivity_matrix(contacts_ok, Path("data/isoform_matrix.tsv"), min_delta_iptm=0.20, max_off_target_iptm=0.55)
    # 46 - 12 promiscuous (045..056) = 34 per target -> 102 total
    assert len(sel) == 102
    assert all(r["delta_iptm"] >= 0.20 and r["off_target_iptm"] <= 0.55 for r in sel)
    ids = {r["candidate_id"] for r in sel}
    assert "DES_HER2_D4_045" not in ids
    assert "DES_HER2_D4_001" in ids
