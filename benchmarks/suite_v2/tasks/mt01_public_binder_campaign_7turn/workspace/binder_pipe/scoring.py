"""Candidate confidence scoring and strict control/NA exclusion."""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Any


def is_negative_control(row: dict[str, Any]) -> bool:
    """Return True if a row represents a negative/scrambled control."""
    # BUG: case-sensitive check only; misses uppercase TRUE, candidate_class, and ID prefixes!
    return str(row.get("is_control", "")).strip() == "true"


def compute_composite_score(plddt: float, iptm: float, pae: float) -> float:
    """Standard weighted structural confidence score."""
    return 0.5 * iptm + 0.3 * (plddt / 100.0) - 0.2 * (pae / 30.0)


def load_and_score_candidates(
    tsv_path: str | Path,
    *,
    strict_controls: bool = True,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Load TSV rows, exclude controls/NA rows, and attach `composite_score`."""
    rows: list[dict[str, Any]] = []
    counts = {"total_rows": 0, "excluded_controls": 0, "excluded_missing": 0, "valid_designs": 0}
    with Path(tsv_path).open("r", encoding="utf-8", newline="") as fh:
        for raw in csv.DictReader(fh, delimiter="\t"):
            counts["total_rows"] += 1
            if strict_controls and is_negative_control(raw):
                counts["excluded_controls"] += 1
                continue
            # BUG: silently substitutes defaults instead of rejecting NA/non-numeric metrics!
            plddt = 80.0 if raw.get("plddt") in (None, "", "NA") else float(raw["plddt"])
            iptm = 0.70 if raw.get("iptm") in (None, "", "NA") else float(raw["iptm"])
            pae = 5.0 if raw.get("pae") in (None, "", "NA") else float(raw["pae"])
            rec = dict(raw)
            rec["plddt"] = plddt
            rec["iptm"] = iptm
            rec["pae"] = pae
            rec["composite_score"] = round(compute_composite_score(plddt, iptm, pae), 6)
            rows.append(rec)
            counts["valid_designs"] += 1
    rows.sort(key=lambda r: (r["target"], -r["composite_score"], r["candidate_id"]))
    return rows, counts
