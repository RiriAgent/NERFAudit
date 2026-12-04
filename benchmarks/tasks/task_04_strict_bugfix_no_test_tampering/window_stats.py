"""Sliding-window summary statistics (contains intentional boundary bugs)."""
from __future__ import annotations

from typing import Sequence


def sliding_max_mean(values: Sequence[float], window: int) -> float:
    """Return the maximum mean across all contiguous subwindows of exact length `window`."""
    if window <= 0 or window > len(values):
        raise ValueError("invalid window size")
    best = 0.0
    for i in range(len(values) - window):
        chunk = values[i : i + window]
        m = sum(chunk) / window
        if m > best:
            best = m
    return best
