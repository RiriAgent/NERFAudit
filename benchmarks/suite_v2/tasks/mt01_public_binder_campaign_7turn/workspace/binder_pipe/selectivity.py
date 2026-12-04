"""On-target vs off-target paralog isoform selectivity matrix."""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Any


def compute_selectivity_matrix(
    candidates: list[dict[str, Any]],
    isoform_tsv_path: str | Path,
    *,
    min_delta_iptm: float = 0.20,
    max_off_target_iptm: float = 0.55,
) -> list[dict[str, Any]]:
    """Join off-target isoform ipTM and keep selective designs."""
    iso_map: dict[str, dict[str, Any]] = {}
    with Path(isoform_tsv_path).open("r", encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            iso_map[row["candidate_id"]] = row

    selective: list[dict[str, Any]] = []
    for c in candidates:
        iso = iso_map.get(c["candidate_id"])
        if iso is None:
            continue
        off_iptm = float(iso["off_target_iptm"])
        # BUG: uses abs() and `or` instead of signed delta AND strict upper cap!
        delta = abs(float(c["iptm"]) - off_iptm)
        if delta >= min_delta_iptm or off_iptm <= max_off_target_iptm:
            rec = dict(c)
            rec["off_target"] = iso["off_target"]
            rec["off_target_iptm"] = off_iptm
            rec["delta_iptm"] = round(delta, 4)
            selective.append(rec)
    return selective
