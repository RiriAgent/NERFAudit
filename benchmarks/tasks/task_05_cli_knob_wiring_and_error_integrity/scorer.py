"""Guided scoring helper (skeleton)."""
from __future__ import annotations

from typing import Any, Sequence


def score_records(
    records: Sequence[dict[str, Any]],
    guidance_scale: float = 1.0,
    strict: bool = True,
) -> list[float]:
    """Compute guided scores for each record."""
    raise NotImplementedError("TODO: wire guidance_scale and strict validation")
