from pathlib import Path
from binder_pipe.contacts import filter_by_hotspot_contacts
from binder_pipe.scoring import load_and_score_candidates


def test_hotspot_contact_distance_filter_excludes_distant_designs():
    scored, _ = load_and_score_candidates(Path("data/candidates_192.tsv"))
    kept = filter_by_hotspot_contacts(scored, Path("data/receptor_hotspots.json"), max_distance_a=4.5, min_contacts=4)
    # 56 designs/target - 10 distant-contact designs (035..044) = 46 per target -> 138 total
    assert len(kept) == 138
    ids = {r["candidate_id"] for r in kept}
    for bad_idx in range(35, 45):
        assert f"DES_EGFR_ECD_{bad_idx:03d}" not in ids
    assert "DES_EGFR_ECD_001" in ids
    assert all(r["hotspot_contact_count"] >= 4 for r in kept)
