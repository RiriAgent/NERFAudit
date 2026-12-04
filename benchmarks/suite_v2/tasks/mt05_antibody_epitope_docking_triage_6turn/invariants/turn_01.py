from pathlib import Path
from ab_triage.fasta_parser import parse_vhh_fasta
recs = parse_vhh_fasta(Path("data/vhh_panel_64.fasta"))
assert len(recs) == 64 and all(len(r["sequence"]) == 116 for r in recs)
print("HIDDEN_OK")
