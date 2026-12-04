from pathlib import Path
from assay_eval.loader import validate_assay_file


def test_validate_assay_file_catches_corrupt_drop_defects(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text(
        "clone_id,kd_nm,kon,koff,chi2,replicate_count\n"
        "C1,-2.0,1e5,1e-4,0.5,3\n"
        "C2,5.0,1e5,,0.5,2\n"
        "C3,6.0,1e5,2e-4,0.5,1\n",
        encoding="utf-8",
    )
    diag = validate_assay_file(bad, min_rows=24)
    assert diag["exists"] is True
    assert diag["valid"] is False
    assert diag["row_count"] == 3
    assert diag["row_count_shortfall"] == 21
    assert len(diag["row_errors"]) >= 3
