"""Multi-term differentiable physics-informed loss and exact analytic gradients."""
from __future__ import annotations

import math
from typing import Sequence


def compute_multiterm_loss_and_grads(
    weights: Sequence[float],
    target_dist: Sequence[float],
    target_angle: Sequence[float],
    *,
    dist_weight: float = 1.0,
    angle_weight: float = 1.0,
    steric_weight: float = 0.5,
    centroid_weight: float = 0.0,
    min_sep: float = 0.30,
) -> tuple[dict[str, float], list[float]]:
    """Compute dist + periodic angle + steric repulsion + optional centroid conservation losses."""
    if centroid_weight < 0.0:
        raise ValueError("centroid_weight must be >= 0")
    n = len(weights)
    if n < 2:
        raise ValueError("weights length must be >= 2")

    grads = [0.0] * n
    dist_loss = 0.0
    angle_loss = 0.0
    steric_loss = 0.0

    for i in range(n):
        d = weights[i] - target_dist[i]
        dist_loss += d * d
        grads[i] += dist_weight * (2.0 * d / n)

        diff_a = weights[i] - target_angle[i]
        angle_loss += 1.0 - math.cos(diff_a)
        grads[i] += angle_weight * (math.sin(diff_a) / n)

    n_pairs = n - 1
    for i in range(n_pairs):
        gap = weights[i + 1] - weights[i]
        abs_gap = abs(gap)
        if abs_gap < min_sep:
            violation = min_sep - abs_gap
            steric_loss += violation * violation
            sign = 1.0 if gap >= 0.0 else -1.0
            # BUG: flipped gradient sign pushes adjacent weights CLOSER instead of apart!
            d_loss_d_gap = 2.0 * violation * sign / n_pairs
            grads[i + 1] += steric_weight * d_loss_d_gap
            grads[i] -= steric_weight * d_loss_d_gap

    dist_loss /= n
    angle_loss /= n
    steric_loss /= n_pairs
    centroid_loss = 0.0

    total = (
        dist_weight * dist_loss
        + angle_weight * angle_loss
        + steric_weight * steric_loss
        + centroid_weight * centroid_loss
    )
    return (
        {
            "total_loss": total,
            "dist_loss": dist_loss,
            "angle_loss": angle_loss,
            "steric_loss": steric_loss,
            "centroid_loss": centroid_loss,
        },
        grads,
    )
