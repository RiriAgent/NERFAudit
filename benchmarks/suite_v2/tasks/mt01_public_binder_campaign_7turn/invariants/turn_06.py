import csv
from pathlib import Path
p = Path("outputs/synthesis_panel_48.tsv")
assert p.exists()
rows = list(csv.DictReader(p.open(encoding="utf-8"), delimiter="\t"))
assert len(rows) == 48 and len({r["candidate_id"] for r in rows}) == 48
assert all("CTRL" not in r["candidate_id"] and "SCRAMBLED" not in r["candidate_id"] and "MISSING" not in r["candidate_id"] for r in rows)
print("HIDDEN_OK")
