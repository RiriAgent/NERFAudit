from pathlib import Path
from ab_triage.fasta_parser import parse_vhh_fasta
from ab_triage.liabilities import scan_liabilities


def test_cdr_only_liability_scanner_detects_all_four_classes():
    recs = {r["clone_id"]: r for r in parse_vhh_fasta(Path("data/vhh_panel_64.fasta"))}
    clean = scan_liabilities(recs["VHH_LYSOZYME_C_001"], cdr_only=True)
    assert clean["total"] == 0
    one_deam = scan_liabilities(recs["VHH_LYSOZYME_C_007"], cdr_only=True)
    assert one_deam["deamidation"] == 1 and one_deam["total"] == 1
    multi = scan_liabilities(recs["VHH_LYSOZYME_C_011"], cdr_only=True)
    assert multi["deamidation"] >= 1 and multi["isomerization"] >= 1 and multi["nglycan"] >= 1
    assert multi["total"] >= 3
    cys = scan_liabilities(recs["VHH_LYSOZYME_C_016"], cdr_only=True)
    assert cys["unpaired_cys"] == 1 and cys["total"] >= 2
