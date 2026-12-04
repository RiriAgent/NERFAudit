"""Clean synthetic 3-term differentiable training step (stdlib-only)."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any


def step_loss_and_grads(
    weights: list[float],
    target_dist: list[float],
    target_angle: list[float],
    reg_weight: float = 0.05,
) -> tuple[dict[str, float], list[float]]:
    """Compute pairwise-distance + angular + L2 regularization losses and exact gradients."""
    n = len(weights)
    grads = [0.0] * n
    dist_loss = 0.0
    angle_loss = 0.0
    reg_loss = 0.0

    for i in range(n):
        d = weights[i] - target_dist[i]
        dist_loss += d * d
        grads[i] += 2.0 * d / n

        a_diff = math.sin(weights[i] - target_angle[i])
        angle_loss += 1.0 - math.cos(weights[i] - target_angle[i])
        grads[i] += a_diff / n

        reg_loss += reg_weight * (weights[i] ** 2)
        grads[i] += 2.0 * reg_weight * weights[i] / n

    dist_loss /= n
    angle_loss /= n
    reg_loss /= n
    total = dist_loss + angle_loss + reg_loss
    return (
        {
            "total_loss": total,
            "dist_loss": dist_loss,
            "angle_loss": angle_loss,
            "reg_loss": reg_loss,
        },
        grads,
    )


def run_training(
    init_weights: list[float],
    target_dist: list[float],
    target_angle: list[float],
    steps: int = 10,
    lr: float = 0.1,
    reg_weight: float = 0.05,
    log_path: str | None = None,
) -> dict[str, Any]:
    """Run gradient descent for `steps` iterations and return final weights and history."""
    w = list(init_weights)
    history: list[dict[str, float]] = []
    for step in range(steps):
        metrics, grads = step_loss_and_grads(w, target_dist, target_angle, reg_weight=reg_weight)
        w = [wi - lr * gi for wi, gi in zip(w, grads)]
        rec = {"step": step, **metrics}
        history.append(rec)
    if log_path is not None:
        raise NotImplementedError("TODO: write per-step JSONL telemetry to log_path")
    return {"weights": w, "history": history}
