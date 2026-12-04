from pathlib import Path
from binder_pipe.mutations import triage_point_mutants
w = triage_point_mutants(Path("data/point_mutants.tsv"))
assert len(w) == 18
assert all("CTRL" not in x["mutant_id"] and "SCRAMBLED" not in x["parent_id"] for x in w)
print("HIDDEN_OK")
