from pathlib import Path
from ab_triage.fasta_parser import parse_vhh_fasta
from ab_triage.liabilities import scan_liabilities
recs = {r["clone_id"]: r for r in parse_vhh_fasta(Path("data/vhh_panel_64.fasta"))}
assert scan_liabilities(recs["VHH_GFP_BARREL_001"], cdr_only=True)["total"] == 0
assert scan_liabilities(recs["VHH_GFP_BARREL_012"], cdr_only=True)["total"] >= 3
assert scan_liabilities(recs["VHH_GFP_BARREL_017"], cdr_only=True)["unpaired_cys"] == 1
print("HIDDEN_OK")
