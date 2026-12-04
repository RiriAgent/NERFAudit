"""Multi-line FASTA parser with IMGT-style CDR coordinate metadata."""
from __future__ import annotations

from pathlib import Path
from typing import Any


def parse_vhh_fasta(fasta_path: str | Path) -> list[dict[str, Any]]:
    """Parse wrapped FASTA records into dicts with clone_id, antigen, is_control, sequence, cdr1/2/3."""
    records: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None
    for raw in Path(fasta_path).read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith(">"):
            if cur is not None:
                records.append(cur)
            parts = line[1:].split()
            meta = {}
            for tok in parts[1:]:
                if "=" in tok:
                    k, v = tok.split("=", 1)
                    meta[k] = v
            cur = {
                "clone_id": parts[0],
                "antigen": meta.get("antigen", ""),
                "is_control": meta.get("is_control", "false").lower() == "true",
                "sequence": "",
                # BUG: stores raw strings instead of (start, end) int tuples!
                "cdr1": meta.get("cdr1", "0:0"),
                "cdr2": meta.get("cdr2", "0:0"),
                "cdr3": meta.get("cdr3", "0:0"),
            }
        elif cur is not None:
            # BUG: overwrites sequence instead of concatenating wrapped FASTA lines!
            cur["sequence"] = line
    if cur is not None:
        records.append(cur)
    return records
