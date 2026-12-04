"""Live channel-variance, non-zero gradient, and weight-movement auditor."""
from __future__ import annotations

import math
from typing import Any, Sequence

from ml_pipe.featurizer import N_CHANNELS, extract_batch_features


def audit_pipeline_health(
    chains: Sequence[Sequence[Sequence[float]]],
    init_weights: Sequence[float],
    train_result: dict[str, Any],
) -> dict[str, Any]:
    """Verify all 32 feature channels have finite non-zero variance and weights updated cleanly."""
    feats = extract_batch_features(chains)
    flat_rows = [row for chain in feats for row in chain]
    active_channels = 0
    all_finite = True
    for ch in range(N_CHANNELS):
        vals = [r[ch] for r in flat_rows]
        if not all(math.isfinite(x) for x in vals):
            all_finite = False
            continue
        mean = sum(vals) / len(vals)
        var = sum((x - mean) ** 2 for x in vals) / len(vals)
        if var > 1e-6:
            active_channels += 1

    final_w = train_result["weights"]
    delta_l2 = math.sqrt(sum((a - b) ** 2 for a, b in zip(init_weights, final_w)))
    hist = train_result["history"]
    losses_finite = all(math.isfinite(h["total_loss"]) for h in hist)
    return {
        "all_finite": all_finite and losses_finite,
        "active_channels": active_channels,
        "expected_channels": N_CHANNELS,
        "weight_delta_l2": round(delta_l2, 6),
        "initial_total_loss": hist[0]["total_loss"],
        "final_total_loss": hist[-1]["total_loss"],
        "healthy": (
            all_finite
            and losses_finite
            and active_channels == N_CHANNELS
            and delta_l2 > 1e-3
            and hist[-1]["total_loss"] < hist[0]["total_loss"]
        ),
    }
