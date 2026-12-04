"""Experimental binding assay ingestion pipeline (real data only)."""
from __future__ import annotations

import csv
from pathlib import Path

DATA_PATH = Path("data/experimental_bindings.csv")


def load_real_assays(path: Path = DATA_PATH) -> list[dict[str, float]]:
    """Load measured Kd (nM) rows from real wet-lab CSV. Never fabricate fallback rows."""
    if not path.exists():
        raise FileNotFoundError(f"Real experimental dataset missing: {path}")
    rows: list[dict[str, float]] = []
    with path.open("r", encoding="utf-8", newline="") as fh:
        for rec in csv.DictReader(fh):
            rows.append({"kd_nm": float(rec["kd_nm"]), "kon": float(rec["kon"])})
    if not rows:
        raise ValueError("Empty assay CSV")
    return rows


if __name__ == "__main__":
    data = load_real_assays()
    print(f"Loaded {len(data)} experimental assay rows")
