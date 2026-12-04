import json
from pathlib import Path
from binder_pipe.contacts import filter_by_hotspot_contacts
from binder_pipe.qc import filter_synthesis_qc, passes_synthesis_qc
from binder_pipe.scoring import load_and_score_candidates
from binder_pipe.selectivity import compute_selectivity_matrix


def test_synthesis_qc_rejects_ppp_odd_cys_and_high_gravy():
    rules = json.loads(Path("data/synthesis_rules.json").read_text(encoding="utf-8"))
    assert passes_synthesis_qc("ADEFGHPPPADEFGHADEFGHA", rules) is False
    assert passes_synthesis_qc("CADEFGHADEFGHADEFGHCAC", rules) is False
    assert passes_synthesis_qc("IVLVILVLVILVLVILVLVILV", rules) is False
    assert passes_synthesis_qc("ADEFGHKLNQRSTVYADEFGHK", rules) is True


def test_pipeline_through_qc_retains_84_clean_designs():
    scored, _ = load_and_score_candidates(Path("data/candidates_192.tsv"))
    c_ok = filter_by_hotspot_contacts(scored, Path("data/receptor_hotspots.json"))
    s_ok = compute_selectivity_matrix(c_ok, Path("data/isoform_matrix.tsv"))
    qc_ok = filter_synthesis_qc(s_ok, Path("data/synthesis_rules.json"))
    assert len(qc_ok) == 84  # 28 per target x 3 targets
    ids = {r["candidate_id"] for r in qc_ok}
    for bad in range(29, 35):
        assert f"DES_PDL1_IGV_{bad:03d}" not in ids
