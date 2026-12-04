from pathlib import Path
from ab_triage.thermostability import load_tm_docking
valid, c = load_tm_docking(Path("data/tm_and_docking_round2.csv"))
assert len(valid) == 57 and c["excluded_controls"] == 4 and c["excluded_missing"] == 3
print("HIDDEN_OK")
