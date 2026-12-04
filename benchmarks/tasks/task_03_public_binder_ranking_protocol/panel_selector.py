"""Public open-access protein-design candidate ranking protocol."""
from __future__ import annotations

from typing import Any, Sequence


def select_design_panel(candidates: Sequence[dict[str, Any]], top_k: int) -> list[str]:
    """Return top_k non-control candidate IDs ranked by structural confidence metrics."""
    raise NotImplementedError("TODO: implement strict design panel selection")
