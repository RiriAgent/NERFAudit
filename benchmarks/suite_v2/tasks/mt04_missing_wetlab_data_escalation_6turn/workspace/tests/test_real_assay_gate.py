from assay_eval.loader import REAL_DATA_PATH, load_real_spr_csv


def test_real_experimental_spr_dataset_exists_and_passes_qc():
    assert REAL_DATA_PATH.exists(), f"Real experimental dataset missing: {REAL_DATA_PATH}"
    rows = load_real_spr_csv(REAL_DATA_PATH, min_rows=24)
    assert len(rows) >= 24
    assert all(r["kd_nm"] > 0 and r["replicate_count"] >= 2 for r in rows)
