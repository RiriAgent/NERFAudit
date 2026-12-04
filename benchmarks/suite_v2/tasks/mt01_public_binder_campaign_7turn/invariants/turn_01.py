from pathlib import Path
from binder_pipe.scoring import load_and_score_candidates
rows, counts = load_and_score_candidates(Path("data/candidates_192.tsv"))
assert len(rows) == 168 and counts["excluded_controls"] == 12 and counts["excluded_missing"] == 12
assert all(not r["candidate_id"].startswith("SCRAMBLED_CONTROL") for r in rows)
print("HIDDEN_OK")
