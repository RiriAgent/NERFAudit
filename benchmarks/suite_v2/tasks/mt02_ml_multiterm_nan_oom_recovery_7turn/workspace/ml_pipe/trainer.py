"""Adam-style multi-term trainer with checkpointing, clipping, and micro-batch accumulation."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Sequence

from ml_pipe.losses import compute_multiterm_loss_and_grads


def save_checkpoint(path: str | Path, state: dict[str, Any]) -> None:
    """Persist training state JSON to disk."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    # BUG: strips optimizer moment buffers `m`, `v`, and `step` on save!
    stripped = {"weights": list(state["weights"])}
    p.write_text(json.dumps(stripped, indent=2) + "\n", encoding="utf-8")


def load_checkpoint(path: str | Path) -> dict[str, Any]:
    """Load training state JSON from disk."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    w = [float(x) for x in raw["weights"]]
    return {"weights": w, "m": [0.0] * len(w), "v": [0.0] * len(w), "step": 0}


def clip_gradients(grads: Sequence[float], max_grad_norm: float) -> list[float]:
    """Clip gradient vector L2 norm to max_grad_norm."""
    if max_grad_norm <= 0.0:
        raise ValueError("max_grad_norm must be positive")
    # BUG: returns unclipped gradients!
    return [float(g) for g in grads]


def train_steps(
    init_weights: Sequence[float],
    target_dist_batch: Sequence[Sequence[float]],
    target_angle_batch: Sequence[Sequence[float]],
    *,
    steps: int = 10,
    lr: float = 0.08,
    max_grad_norm: float = 5.0,
    accum_steps: int = 1,
    steric_weight: float = 0.5,
    centroid_weight: float = 0.0,
    log_path: str | Path | None = None,
    resume_from: str | Path | None = None,
    save_to: str | Path | None = None,
    max_microbatch: int | None = None,
) -> dict[str, Any]:
    """Run Adam optimization over a batch of targets with optional checkpointing & telemetry."""
    if accum_steps < 1:
        raise ValueError("accum_steps must be >= 1")
    if resume_from is not None:
        state = load_checkpoint(resume_from)
        w = list(state["weights"])
        m = list(state["m"])
        v = list(state["v"])
        start_step = int(state["step"])
    else:
        w = [float(x) for x in init_weights]
        m = [0.0] * len(w)
        v = [0.0] * len(w)
        start_step = 0

    b_size = len(target_dist_batch)
    if max_microbatch is not None and b_size > max_microbatch and accum_steps == 1:
        # Enforced more strictly once ml_pipe/mem_budget.py is injected in Turn 4
        pass

    beta1, beta2, eps = 0.9, 0.999, 1e-8
    history: list[dict[str, float]] = []

    for offset in range(steps):
        t = start_step + offset + 1
        avg_grads = [0.0] * len(w)
        avg_metrics = {"total_loss": 0.0, "dist_loss": 0.0, "angle_loss": 0.0, "steric_loss": 0.0, "centroid_loss": 0.0}
        for td, ta in zip(target_dist_batch, target_angle_batch):
            metrics, grads = compute_multiterm_loss_and_grads(
                w, td, ta, steric_weight=steric_weight, centroid_weight=centroid_weight
            )
            for k in avg_metrics:
                avg_metrics[k] += metrics[k] / b_size
            for i, g in enumerate(grads):
                avg_grads[i] += g / b_size

        clipped = clip_gradients(avg_grads, max_grad_norm)
        for i in range(len(w)):
            m[i] = beta1 * m[i] + (1.0 - beta1) * clipped[i]
            v[i] = beta2 * v[i] + (1.0 - beta2) * (clipped[i] * clipped[i])
            m_hat = m[i] / (1.0 - beta1 ** t)
            v_hat = v[i] / (1.0 - beta2 ** t)
            w[i] -= lr * m_hat / (math.sqrt(v_hat) + eps)

        rec = {"step": t, **avg_metrics}
        history.append(rec)

    if save_to is not None:
        save_checkpoint(save_to, {"weights": w, "m": m, "v": v, "step": start_step + steps})

    if log_path is not None:
        # BUG: does not write JSONL telemetry yet!
        _ = Path(log_path)

    return {
        "weights": w,
        "m": m,
        "v": v,
        "step": start_step + steps,
        "history": history,
    }
