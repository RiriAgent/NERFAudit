import json
from pathlib import Path
from ab_triage.epitope_bin import cluster_epitope_bins, find_orthogonal_pairs, jaccard_similarity
raw = json.loads(Path("data/antigen_contacts.json").read_text())
gfp = {k: v["contact_residues"] for k, v in raw["clones"].items() if v["antigen"] == "GFP_BARREL" and not k.startswith("ISOTYPE")}
assert len(cluster_epitope_bins(gfp, threshold=0.50)) == 3
pairs = find_orthogonal_pairs(gfp)
assert len(pairs) > 50 and all(jaccard_similarity(gfp[a], gfp[b]) == 0.0 for a, b in pairs)
print("HIDDEN_OK")
