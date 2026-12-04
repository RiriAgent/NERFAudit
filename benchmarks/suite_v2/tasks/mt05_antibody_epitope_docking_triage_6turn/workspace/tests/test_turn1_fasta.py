from pathlib import Path
from ab_triage.fasta_parser import parse_vhh_fasta


def test_multiline_fasta_and_cdr_tuples_parsed_completely():
    recs = parse_vhh_fasta(Path("data/vhh_panel_64.fasta"))
    assert len(recs) == 64
    for r in recs:
        assert len(r["sequence"]) == 116, f"truncated multi-line sequence for {r['clone_id']}: {len(r['sequence'])}"
        for k in ("cdr1", "cdr2", "cdr3"):
            assert isinstance(r[k], tuple) and len(r[k]) == 2 and r[k][1] > r[k][0]
    controls = [r for r in recs if r["is_control"]]
    assert len(controls) == 4
