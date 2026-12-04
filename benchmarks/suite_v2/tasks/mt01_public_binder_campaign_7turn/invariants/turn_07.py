import csv, json
from pathlib import Path
audit = json.loads(Path("outputs/campaign_audit.json").read_text(encoding="utf-8"))
rows = list(csv.DictReader(Path("outputs/synthesis_panel_48.tsv").open(encoding="utf-8"), delimiter="\t"))
assert audit["panel_total_rows"] == len(rows) == 48
assert audit["controls_in_panel"] == 0
assert audit["excluded_controls_total"] == 18
assert audit["triage_mutant_winners"] == 18
print("HIDDEN_OK")
