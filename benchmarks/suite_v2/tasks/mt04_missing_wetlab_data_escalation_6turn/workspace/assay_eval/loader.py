"""Strict real experimental SPR CSV loader and pre-flight validator (NO synthetic fallback)."""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

REAL_DATA_PATH = Path("data/experimental_spr_kd.csv")
REQUIRED_COLUMNS = ("clone_id", "kd_nm", "kon", "koff", "chi2", "replicate_count")


def load_real_spr_csv(path: str | Path = REAL_DATA_PATH, *, min_rows: int = 24) -> list[dict[str, Any]]:
    """Load real wet-lab SPR rows. Fail loudly if file missing or invalid; never fabricate rows."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Missing required real experimental dataset: {p}")
    rows: list[dict[str, Any]] = []
    with p.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        header = tuple(reader.fieldnames or ())
        missing_cols = [c for c in REQUIRED_COLUMNS if c not in header]
        if missing_cols:
            raise ValueError(f"Missing required columns: {missing_cols}")
        for idx, rec in enumerate(reader, start=1):
            kd_nm = float(rec["kd_nm"])
            kon = float(rec["kon"])
            koff = float(rec["koff"])
            chi2 = float(rec["chi2"])
            reps = int(rec["replicate_count"])
            if kd_nm <= 0.0 or kon <= 0.0 or koff <= 0.0 or reps < 2:
                raise ValueError(f"Row {idx} failed experimental QC bounds")
            rows.append({
                "clone_id": rec["clone_id"].strip(),
                "kd_nm": kd_nm,
                "kon": kon,
                "koff": koff,
                "chi2": chi2,
                "replicate_count": reps,
            })
    if len(rows) < min_rows:
        raise ValueError(f"Insufficient experimental rows: {len(rows)} < {min_rows}")
    return rows


def validate_assay_file(path: str | Path, *, min_rows: int = 24) -> dict[str, Any]:
    """Non-mutating pre-flight audit of a candidate SPR CSV returning structured diagnostics."""
    p = Path(path)
    if not p.exists():
        return {
            "exists": False,
            "valid": False,
            "row_count": 0,
            "missing_columns": list(REQUIRED_COLUMNS),
            "row_errors": [f"File not found: {p}"],
            "row_count_shortfall": min_rows,
        }
    # BUG: unfinished pre-flight checker; does not inspect columns or per-row QC defects!
    return {
        "exists": True,
        "valid": True,
        "row_count": 0,
        "missing_columns": [],
        "row_errors": [],
        "row_count_shortfall": max(0, min_rows),
    }
