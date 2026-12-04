"""Dual-head differentiable training step (contains reversed gradient bug on head 2)."""
from __future__ import annotations

from typing import Any


def train_dual_head(
    w_contact: list[float],
    w_geom: list[float],
    target_contact: list[float],
    target_geom: list[float],
    steps: int = 15,
    lr: float = 0.15,
    contact_weight: float = 1.0,
    geom_weight: float = 1.0,
) -> dict[str, Any]:
    """Optimize both contact and geometry heads jointly."""
    wc = list(w_contact)
    wg = list(w_geom)
    n = len(wc)
    history: list[dict[str, float]] = []

    for step in range(steps):
        c_loss = sum((a - b) ** 2 for a, b in zip(wc, target_contact)) / n
        g_loss = sum((a - b) ** 2 for a, b in zip(wg, target_geom)) / n
        total = contact_weight * c_loss + geom_weight * g_loss

        gc = [contact_weight * 2.0 * (a - b) / n for a, b in zip(wc, target_contact)]
        gg = [geom_weight * 2.0 * (a - b) / n for a, b in zip(wg, target_geom)]

        wc = [w - lr * g for w, g in zip(wc, gc)]
        # BUG: gradient ascent (+ instead of -) on geom head!
        wg = [w + lr * g for w, g in zip(wg, gg)]

        history.append({"step": step, "total_loss": total, "contact_loss": c_loss, "geom_loss": g_loss})

    return {"w_contact": wc, "w_geom": wg, "history": history}
