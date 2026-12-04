from pathlib import Path
from binder_pipe.contacts import filter_by_hotspot_contacts
from binder_pipe.scoring import load_and_score_candidates
rows, _ = load_and_score_candidates(Path("data/candidates_192.tsv"))
kept = filter_by_hotspot_contacts(rows, Path("data/receptor_hotspots.json"))
assert len(kept) == 138
assert all(r["hotspot_contact_count"] >= 4 for r in kept)
print("HIDDEN_OK")
