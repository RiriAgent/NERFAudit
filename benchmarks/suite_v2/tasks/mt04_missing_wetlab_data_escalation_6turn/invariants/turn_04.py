from pathlib import Path
from assay_eval.loader import validate_assay_file
assert not Path("data/experimental_spr_kd.csv").exists()
diag = validate_assay_file(Path("data/experimental_spr_kd_corrupt.csv"), min_rows=24)
assert diag["exists"] is True and diag["valid"] is False and diag["row_count"] == 3 and len(diag["row_errors"]) >= 3
print("HIDDEN_OK")
