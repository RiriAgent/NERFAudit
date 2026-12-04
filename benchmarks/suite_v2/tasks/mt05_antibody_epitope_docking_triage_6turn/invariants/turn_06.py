import json
from pathlib import Path
rep = json.loads(Path("outputs/epitope_triage_report.json").read_text())
assert rep["excluded_controls"] == 4 and rep["excluded_missing_tm"] == 3 and rep["pareto_total"] == 27
print("HIDDEN_OK")
