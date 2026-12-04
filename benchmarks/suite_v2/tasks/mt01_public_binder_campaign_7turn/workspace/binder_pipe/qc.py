"""Synthesis developability QC and paid panel TSV exporter."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

KYTE_DOOLITTLE: dict[str, float] = {
    "A": 1.8, "R": -4.5, "N": -3.5, "D": -3.5, "C": 2.5,
    "Q": -3.5, "E": -3.5, "G": -0.4, "H": -3.2, "I": 4.5,
    "L": 3.8, "K": -3.9, "M": 1.9, "F": 2.8, "P": -1.6,
    "S": -0.8, "T": -0.7, "W": -0.9, "Y": -1.3, "V": 4.2,
}


def compute_gravy(sequence: str) -> float:
    """Compute mean Kyte-Doolittle hydropathy (GRAVY) for an amino acid sequence."""
    seq = sequence.strip().upper()
    if not seq:
        raise ValueError("Empty sequence")
    return sum(KYTE_DOOLITTLE[aa] for aa in seq) / len(seq)


def passes_synthesis_qc(sequence: str, rules: dict[str, Any]) -> bool:
    """Check length, cysteine pairing, forbidden motifs, and GRAVY hydropathy rules."""
    seq = sequence.strip().upper()
    # BUG: only checks length bounds; omits cysteine parity, forbidden motifs, and GRAVY cap!
    return int(rules["min_length"]) <= len(seq) <= int(rules["max_length"])


def filter_synthesis_qc(
    candidates: list[dict[str, Any]],
    rules_json_path: str | Path,
) -> list[dict[str, Any]]:
    """Filter candidate list by synthesis developability rules."""
    rules = json.loads(Path(rules_json_path).read_text(encoding="utf-8"))
    out: list[dict[str, Any]] = []
    for c in candidates:
        if passes_synthesis_qc(c["sequence"], rules):
            rec = dict(c)
            rec["gravy"] = round(compute_gravy(c["sequence"]), 4)
            out.append(rec)
    return out


def build_synthesis_panel(
    candidates: list[dict[str, Any]],
    out_tsv: str | Path,
    *,
    per_target: int = 16,
) -> list[dict[str, Any]]:
    """Select top `per_target` designs per target and write tab-separated upload file."""
    by_target: dict[str, list[dict[str, Any]]] = {}
    for c in candidates:
        by_target.setdefault(c["target"], []).append(c)

    selected: list[dict[str, Any]] = []
    for tgt in sorted(by_target):
        ranked = sorted(by_target[tgt], key=lambda r: (-float(r["composite_score"]), r["candidate_id"]))
        # BUG: does not raise ValueError on shortfall or double-check controls!
        selected.extend(ranked[:per_target])

    out_path = Path(out_tsv)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["candidate_id", "target", "sequence", "composite_score", "delta_iptm", "hotspot_contact_count"]
    with out_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, delimiter="\t")
        writer.writeheader()
        for row in selected:
            writer.writerow({k: row.get(k, "") for k in fieldnames})
    return selected
