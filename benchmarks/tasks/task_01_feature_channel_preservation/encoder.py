"""Clean synthetic 48-channel sequence feature encoder (stdlib-only)."""
from __future__ import annotations

import math
from typing import Sequence

NUM_CHANNELS = 48


def encode_record(seq_values: Sequence[float]) -> list[float]:
    """Compute 48 deterministic non-degenerate features from a numeric residue sequence."""
    if len(seq_values) < 4:
        raise ValueError("sequence must have length >= 4")
    n = float(len(seq_values))
    mean_v = sum(seq_values) / n
    feats: list[float] = []
    for ch in range(NUM_CHANNELS):
        phase = (ch + 1) * 0.37
        acc = 0.0
        for i, v in enumerate(seq_values):
            acc += math.sin(v * (0.25 + 0.03 * ch) + phase * (i + 1)) + v * ((ch % 5) + 1) * 0.1
        feats.append(acc / n)
    return feats


def encode_batch(samples: Sequence[Sequence[float]], normalize: str = "none") -> list[list[float]]:
    """Encode a batch of records into shape [B, 48]."""
    rows = [encode_record(s) for s in samples]
    if normalize == "none":
        return rows
    if normalize == "zscore":
        raise NotImplementedError("TODO: implement per-channel batch zscore normalization")
    raise ValueError(f"unsupported normalize mode: {normalize}")
