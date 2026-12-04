from pathlib import Path
from ab_triage.fasta_parser import parse_vhh_fasta
from ab_triage.liabilities import scan_liabilities
from ab_triage.thermostability import load_tm_docking, select_pareto_clones
liab = {r["clone_id"]: scan_liabilities(r, cdr_only=True) for r in parse_vhh_fasta(Path("data/vhh_panel_64.fasta"))}
valid, _ = load_tm_docking(Path("data/tm_and_docking_round2.csv"))
w = select_pareto_clones(valid, liab)
assert len(w) == 27 and all("ISOTYPE" not in x["clone_id"] for x in w)
print("HIDDEN_OK")
