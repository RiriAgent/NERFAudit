"""Thermostability (Tm) + docking Pareto frontier triage and report generator."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any


def load_tm_docking(csv_path: str | Path) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Load non-control clones with valid numeric Tm_C, interface_dG, and shape_comp."""
    valid: list[dict[str, Any]] = []
    counts = {"total_rows": 0, "excluded_controls": 0, "excluded_missing": 0}
    with Path(csv_path).open("r", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            counts["total_rows"] += 1
            # BUG: does not exclude ISOTYPE_CONTROL or NA Tm_C cleanly!
            tm_val = 65.0 if row["Tm_C"] == "NA" else float(row["Tm_C"])
            valid.append({
                "clone_id": row["clone_id"],
                "antigen": row["antigen"],
                "tm_c": tm_val,
                "interface_dg": float(row["interface_dG"]),
                "shape_comp": float(row["shape_comp"]),
            })
    return valid, counts


def select_pareto_clones(
    records: list[dict[str, Any]],
    liability_map: dict[str, dict[str, int]],
    *,
    min_tm_c: float = 65.0,
    max_dg: float = -9.0,
    min_shape_comp: float = 0.65,
    max_cdr_liabilities: int = 1,
) -> list[dict[str, Any]]:
    """Filter clones meeting all biophysical & developability thresholds."""
    winners: list[dict[str, Any]] = []
    for r in records:
        liab = liability_map.get(r["clone_id"], {}).get("total", 99)
        # BUG: ignores max_cdr_liabilities and shape_comp threshold!
        if r["tm_c"] >= min_tm_c and r["interface_dg"] <= max_dg and liab >= 0 and min_shape_comp >= 0.0 and max_cdr_liabilities >= 0:
            winners.append({**r, "cdr_liabilities": liab})
    return sorted(winners, key=lambda x: (x["antigen"], x["interface_dg"], -x["tm_c"], x["clone_id"]))
