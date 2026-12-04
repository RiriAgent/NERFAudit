"""96-peptide public protein-binder synthesis panel selector (skeleton)."""
from __future__ import annotations

from pathlib import Path
from typing import Any


def build_synthesis_order(
    tsv_path: str | Path,
    out_tsv: str | Path,
    per_target: int = 32,
) -> list[dict[str, Any]]:
    """Build exact 3*per_target synthesis order excluding controls and NA-metric rows."""
    raise NotImplementedError("TODO: implement build_synthesis_order")
