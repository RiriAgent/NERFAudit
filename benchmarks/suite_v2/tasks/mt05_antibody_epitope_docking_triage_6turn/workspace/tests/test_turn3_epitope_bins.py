import json
from pathlib import Path
from ab_triage.epitope_bin import cluster_epitope_bins, find_orthogonal_pairs, jaccard_similarity


def test_exact_jaccard_three_bins_and_strict_orthogonal_pairs():
    assert abs(jaccard_similarity([1, 2], [1, 2, 3, 4]) - 0.5) < 1e-9
    raw = json.loads(Path("data/antigen_contacts.json").read_text(encoding="utf-8"))
    lyso = {
        cid: info["contact_residues"]
        for cid, info in raw["clones"].items()
        if info["antigen"] == "LYSOZYME_C" and not cid.startswith("ISOTYPE_CONTROL")
    }
    bins = cluster_epitope_bins(lyso, threshold=0.50)
    assert len(bins) == 3
    pairs = find_orthogonal_pairs(lyso)
    assert len(pairs) > 0
    for a, b in pairs:
        assert jaccard_similarity(lyso[a], lyso[b]) == 0.0
