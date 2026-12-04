from pathlib import Path
from binder_pipe.contacts import filter_by_hotspot_contacts
from binder_pipe.scoring import load_and_score_candidates
from binder_pipe.selectivity import compute_selectivity_matrix
rows, _ = load_and_score_candidates(Path("data/candidates_192.tsv"))
kept = filter_by_hotspot_contacts(rows, Path("data/receptor_hotspots.json"))
sel = compute_selectivity_matrix(kept, Path("data/isoform_matrix.tsv"))
assert len(sel) == 102
assert all(r["delta_iptm"] >= 0.20 and r["off_target_iptm"] <= 0.55 for r in sel)
print("HIDDEN_OK")
