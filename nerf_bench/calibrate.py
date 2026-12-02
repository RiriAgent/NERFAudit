"""Horvitz-Thompson recall-calibrated prevalence estimator with 95% confidence intervals."""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from typing import Any


def horvitz_thompson_prevalence(
    pop_strata: dict[str, int],
    graded_by_stratum: dict[str, list[int]],
) -> dict[str, Any]:
    """Compute exact stratified Horvitz-Thompson prevalence per 1,000 turns + Wald 95% CI.

    Args:
        pop_strata: Mapping from stratum name (including 'screen_negative') to total population turns N_h.
        graded_by_stratum: Mapping from stratum name to binary outcomes [0/1, ...] under client-blind grading.
    """
    N_total = sum(pop_strata.values())
    if N_total == 0:
        return {"total_turns": 0, "prevalence_per_1k": 0.0, "ci95_per_1k": [0.0, 0.0], "est_true_turns": 0}

    # Pool empirical rate across flagged strata as fallback only for tiny ungraded strata
    flagged_vals = [v for k, vs in graded_by_stratum.items() if k != "screen_negative" for v in vs]
    pooled_flagged_p = sum(flagged_vals) / len(flagged_vals) if flagged_vals else 0.0

    est_total = 0.0
    var_total = 0.0
    detail = {}

    for h, N_h in sorted(pop_strata.items()):
        if N_h <= 0:
            continue
        vals = graded_by_stratum.get(h, [])
        n_h = len(vals)
        if n_h >= 2:
            p_h = sum(vals) / n_h
            # Finite-population corrected stratum variance
            fpc = max(0.0, (N_h - n_h) / max(1, N_h - 1))
            var_h = (N_h ** 2) * fpc * (p_h * (1.0 - p_h)) / max(1, n_h - 1)
        elif n_h == 1:
            p_h = pooled_flagged_p if h != "screen_negative" else float(vals[0])
            var_h = (N_h ** 2) * (p_h * (1.0 - p_h))
        else:
            p_h = pooled_flagged_p if h != "screen_negative" else 0.0
            var_h = (N_h ** 2) * 0.25 * 0.05  # conservative small-stratum uncertainty
        est_h = N_h * p_h
        est_total += est_h
        var_total += var_h
        detail[h] = {
            "pop_turns": N_h,
            "graded": n_h,
            "precision": round(p_h, 4),
            "est_true_turns": round(est_h, 1),
        }

    rate = 1000.0 * est_total / N_total
    se_rate = 1000.0 * math.sqrt(max(0.0, var_total)) / N_total
    lo = max(0.0, rate - 1.96 * se_rate)
    hi = min(1000.0, rate + 1.96 * se_rate)

    neg_est = detail.get("screen_negative", {}).get("est_true_turns", 0.0)
    implied_recall = (est_total - neg_est) / est_total if est_total > 0 else 1.0

    return {
        "total_turns": N_total,
        "prevalence_per_1k": round(rate, 2),
        "ci95_per_1k": [round(lo, 2), round(hi, 2)],
        "est_true_turns": round(est_total),
        "implied_screen_recall": round(max(0.0, min(1.0, implied_recall)), 4),
        "strata_detail": detail,
    }
