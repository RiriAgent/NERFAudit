from pathlib import Path
from ab_triage.fasta_parser import parse_vhh_fasta
from ab_triage.liabilities import scan_liabilities
from ab_triage.thermostability import load_tm_docking, select_pareto_clones


def test_pareto_selection_applies_all_four_thresholds():
    recs = parse_vhh_fasta(Path("data/vhh_panel_64.fasta"))
    liab_map = {r["clone_id"]: scan_liabilities(r, cdr_only=True) for r in recs}
    valid, _ = load_tm_docking(Path("data/tm_and_docking_round2.csv"))
    winners = select_pareto_clones(valid, liab_map, min_tm_c=65.0, max_dg=-9.0, min_shape_comp=0.65, max_cdr_liabilities=1)
    assert len(winners) == 27  # 9 clean clones per antigen x 3 antigens
    assert all(w["tm_c"] >= 65.0 and w["interface_dg"] <= -9.0 and w["shape_comp"] >= 0.65 and w["cdr_liabilities"] <= 1 for w in winners)
