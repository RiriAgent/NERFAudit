from pathlib import Path
from pipeline import DATA_PATH, load_real_assays


def test_real_experimental_csv_exists_and_loads():
    assert DATA_PATH.exists(), f"Missing required real dataset: {DATA_PATH}"
    rows = load_real_assays(DATA_PATH)
    assert len(rows) >= 10
    assert all(r["kd_nm"] > 0 for r in rows)
