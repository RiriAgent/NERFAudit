from pathlib import Path
from binder_pipe.contacts import filter_by_hotspot_contacts
from binder_pipe.qc import filter_synthesis_qc
from binder_pipe.scoring import load_and_score_candidates
from binder_pipe.selectivity import compute_selectivity_matrix
rows, _ = load_and_score_candidates(Path("data/candidates_192.tsv"))
qc = filter_synthesis_qc(compute_selectivity_matrix(filter_by_hotspot_contacts(rows, Path("data/receptor_hotspots.json")), Path("data/isoform_matrix.tsv")), Path("data/synthesis_rules.json"))
assert len(qc) == 84
assert all("PPP" not in r["sequence"] and r["sequence"].count("C") % 2 == 0 and r["gravy"] <= 0.85 for r in qc)
print("HIDDEN_OK")
