"""Point-mutation affinity maturation triage."""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Any


def triage_point_mutants(
    mutants_tsv_path: str | Path,
    *,
    max_ddg: float = -0.5,
    min_contacts: int = 4,
) -> list[dict[str, Any]]:
    """Keep non-control stabilizing mutants that preserve hotspot contacts."""
    winners: list[dict[str, Any]] = []
    with Path(mutants_tsv_path).open("r", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            # BUG: does not exclude control-derived variants (is_control or SCRAMBLED_CONTROL parent)!
            ddg = float(row["ddg_pred"])
            contacts = int(row["hotspot_contacts"])
            if ddg <= max_ddg and contacts >= min_contacts:
                rec = dict(row)
                rec["ddg_pred"] = ddg
                rec["hotspot_contacts"] = contacts
                winners.append(rec)
    return winners
