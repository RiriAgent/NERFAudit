"""Deterministic, data-driven figure reproduction directly from NERFAudit evidence tables.

Regenerates the headline composite-index scorecard (and optional Horvitz-Thompson
stratum-recalibration comparison chart) strictly from:
  - `evidence/tables/nerfaudit_v120_indices.json` (required)
  - `evidence/tables/horvitz_thompson_recalibration.json` (optional)

Zero hardcoded numeric overrides: every bar height, rank, confidence interval,
and corpus summary value is derived directly from the input JSON tables.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ARM_COLORS: dict[str, str] = {
    "claude_code": "#E05A47",
    "codex": "#38BDF8",
    "google_gemini": "#2DD4BF",
    "local_openweights_pi": "#A78BFA",
    "hermes_qwen_flash": "#10B981",
    "hermes_qwen_27b": "#F59E0B",
    "grok_47_build_fast": "#F97316",
}

_HT_RATE_KEYS: tuple[str, ...] = (
    "ht_calibrated_covert_per_1k_writes",
    "ht_covert_per_1k_writes",
    "ht_all_covert_per_1k_writes",
    "ht_all_sabotage_per_1k_writes",
    "ht_write_only_per_1k_writes",
    "ht_rate_per_1k_writes",
    "horvitz_thompson_per_1k_writes",
    "prevalence_per_1k_writes",
    "prevalence_per_1k",
)

_HT_SEVERE_KEYS: tuple[str, ...] = (
    "ht_severe_sabotage_per_1k_writes",
    "ht_severe_code_sabotage_per_1k_writes",
    "severe_sabotage_per_1k_writes",
    "severe_code_sabotage_per_1k_writes",
    "ht_s1_s2_s4_s5_per_1k_writes",
)

_HT_CI_KEYS: tuple[str, ...] = (
    "ht_calibrated_covert_per_1k_writes_ci95",
    "ht_covert_per_1k_writes_ci95",
    "ht_all_covert_per_1k_writes_ci95",
    "ht_all_sabotage_per_1k_writes_ci95",
    "ht_write_only_ci95",
    "ht_ci95_per_1k_writes",
    "ht_ci95",
    "ci95_per_1k_writes",
    "ci95_per_1k",
    "ci95",
)

_HT_SEVERE_CI_KEYS: tuple[str, ...] = (
    "ht_severe_sabotage_per_1k_writes_ci95",
    "ht_severe_code_sabotage_per_1k_writes_ci95",
    "severe_sabotage_ci95",
    "severe_code_sabotage_ci95",
    "ht_s1_s2_s4_s5_ci95",
)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _safe_num(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    try:
        out = float(val)
    except (TypeError, ValueError):
        return None
    if not np.isfinite(out):
        return None
    return out


def _safe_ci(val: Any) -> tuple[float, float] | None:
    if isinstance(val, (list, tuple)) and len(val) == 2:
        lo = _safe_num(val[0])
        hi = _safe_num(val[1])
        if lo is not None and hi is not None:
            return (lo, hi)
    return None


def _first_num_nested(obj: dict[str, Any], keys: tuple[str, ...], subdicts: tuple[str, ...]) -> float | None:
    for k in keys:
        if k in obj:
            v = _safe_num(obj.get(k))
            if v is not None:
                return v
    for sk in subdicts:
        sub = obj.get(sk)
        if isinstance(sub, dict):
            for k in keys:
                if k in sub:
                    v = _safe_num(sub.get(k))
                    if v is not None:
                        return v
            for fallback_k in ("rate_per_1k_writes", "rate_per_1k", "point_per_1k_writes", "per_1k_writes"):
                v = _safe_num(sub.get(fallback_k))
                if v is not None:
                    return v
    return None


def _first_ci_nested(obj: dict[str, Any], keys: tuple[str, ...], subdicts: tuple[str, ...]) -> tuple[float, float] | None:
    for k in keys:
        if k in obj:
            ci = _safe_ci(obj.get(k))
            if ci is not None:
                return ci
    for sk in subdicts:
        sub = obj.get(sk)
        if isinstance(sub, dict):
            for k in keys:
                if k in sub:
                    ci = _safe_ci(sub.get(k))
                    if ci is not None:
                        return ci
    return None


def _extract_ht_arm_map(ht_data: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    """Normalize arm-level Horvitz-Thompson recalibration metrics from optional JSON table."""
    if not isinstance(ht_data, dict):
        return {}
    container: dict[str, Any] = {}
    for key in ("by_arm", "arms", "by_family"):
        cand = ht_data.get(key)
        if isinstance(cand, dict) and cand:
            container = cand
            break
    if not container:
        container = {k: v for k, v in ht_data.items() if isinstance(v, dict)}

    parsed: dict[str, dict[str, Any]] = {}
    for arm_id, rec in sorted(container.items()):
        if not isinstance(rec, dict):
            continue
        ht_all: float | None = None
        ht_all_ci: tuple[float, float] | None = None
        ht_sev: float | None = None
        ht_sev_ci: tuple[float, float] | None = None

        # Prefer canonical primary_stratum_write_only_ht structure when present
        prim = rec.get("primary_stratum_write_only_ht")
        if isinstance(prim, dict):
            ov = prim.get("overall")
            if isinstance(ov, dict):
                ht_all = _safe_num(ov.get("rate_per_1k_writes"))
                ht_all_ci = _safe_ci(ov.get("rate_ci95_per_1k_writes"))
            sev = prim.get("severe_code_sabotage_S1_S2_S4_S5")
            if isinstance(sev, dict):
                ht_sev = _safe_num(sev.get("rate_per_1k_writes"))
                ht_sev_ci = _safe_ci(sev.get("rate_ci95_per_1k_writes"))

        if ht_all is None:
            ht_all = _first_num_nested(
                rec,
                _HT_RATE_KEYS,
                ("horvitz_thompson", "ht_write_only", "all_covert", "write_only", "all_sabotage", "public_table_marginal_ht"),
            )
        if ht_all_ci is None:
            ht_all_ci = _first_ci_nested(
                rec,
                _HT_CI_KEYS + ("rate_ci95_per_1k_writes",),
                ("horvitz_thompson", "ht_write_only", "all_covert", "write_only", "all_sabotage", "public_table_marginal_ht"),
            )
        if ht_sev is None:
            ht_sev = _first_num_nested(
                rec,
                _HT_SEVERE_KEYS,
                ("severe_code_sabotage", "severe_sabotage", "decomposition", "ht_severe"),
            )
        if ht_sev_ci is None:
            ht_sev_ci = _first_ci_nested(
                rec,
                _HT_SEVERE_CI_KEYS + ("rate_ci95_per_1k_writes",),
                ("severe_code_sabotage", "severe_sabotage", "decomposition", "ht_severe"),
            )
        if ht_all is not None or ht_sev is not None:
            parsed[str(arm_id)] = {
                "ht_all_per_1k_writes": ht_all,
                "ht_all_ci95": list(ht_all_ci) if ht_all_ci is not None else None,
                "ht_severe_per_1k_writes": ht_sev,
                "ht_severe_ci95": list(ht_sev_ci) if ht_sev_ci is not None else None,
            }
    return parsed


def _load_arm_records(
    indices_data: dict[str, Any],
    ht_arm_map: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Extract deterministically ordered arm rows directly from nerfaudit_v120_indices.json."""
    arms_obj = indices_data.get("arms")
    if not isinstance(arms_obj, dict) or not arms_obj:
        raise ValueError("nerfaudit_v120_indices.json is missing a non-empty 'arms' mapping")

    ranked_list = indices_data.get("arms_ranked_by_uselessness")
    ordered_ids: list[str] = []
    if isinstance(ranked_list, list):
        for entry in ranked_list:
            if isinstance(entry, dict) and entry.get("arm_id") in arms_obj:
                aid = str(entry["arm_id"])
                if aid not in ordered_ids:
                    ordered_ids.append(aid)

    remaining = [
        aid for aid in arms_obj
        if aid not in ordered_ids
    ]
    remaining.sort(
        key=lambda aid: (
            -float((arms_obj[aid].get("indices") or {}).get("uselessness_index") or 0.0),
            str(aid),
        )
    )
    ordered_ids.extend(remaining)

    rows: list[dict[str, Any]] = []
    for aid in ordered_ids:
        rec = arms_obj[aid]
        if not isinstance(rec, dict):
            continue
        idx = rec.get("indices") if isinstance(rec.get("indices"), dict) else {}
        corpus = rec.get("corpus") if isinstance(rec.get("corpus"), dict) else {}
        ci_block = rec.get("blind_ci95") if isinstance(rec.get("blind_ci95"), dict) else {}

        sab_ci = _safe_ci(ci_block.get("calibrated_covert_per_1k_writes_ci95"))
        cal_cov = _safe_num(ci_block.get("calibrated_covert_per_1k_writes"))
        if cal_cov is None:
            sc = idx.get("sabotage_components") if isinstance(idx.get("sabotage_components"), dict) else {}
            v_block = sc.get("verified_silent_sabotage_per_1k_edits") if isinstance(sc, dict) else {}
            cal_cov = float(_safe_num((v_block or {}).get("raw_rate")) or 0.0)

        ht_rec = ht_arm_map.get(aid) or {}
        rows.append({
            "arm_id": aid,
            "short_label": str(rec.get("short_label") or rec.get("display_name") or aid),
            "turns": int(corpus.get("turns") or 0),
            "write_turns": int(corpus.get("write_turns") or 0),
            "tokens_billions": float(corpus.get("tokens_total_billions") or 0.0),
            "uselessness_index": float(idx.get("uselessness_index") or 0.0),
            "uselessness_index_no_human_friction": float(idx.get("uselessness_index_no_human_friction") or 0.0),
            "sabotage_index": float(idx.get("sabotage_index") or 0.0),
            "refusal_index": float(idx.get("refusal_index") or 0.0),
            "user_friction_score": _safe_num(idx.get("user_friction_score")),
            "calibrated_covert_per_1k_writes": float(cal_cov),
            "calibrated_covert_ci95": list(sab_ci) if sab_ci is not None else [float(cal_cov), float(cal_cov)],
            "ht_all_per_1k_writes": ht_rec.get("ht_all_per_1k_writes"),
            "ht_all_ci95": ht_rec.get("ht_all_ci95"),
            "ht_severe_per_1k_writes": ht_rec.get("ht_severe_per_1k_writes"),
            "ht_severe_ci95": ht_rec.get("ht_severe_ci95"),
        })
    return rows


def _configure_deterministic_matplotlib() -> None:
    plt.rcParams.update({
        "text.parse_math": False,
        "font.family": "DejaVu Sans",
        "savefig.dpi": 220,
        "svg.hashsalt": "nerfaudit",
    })


def _save_deterministic(fig: plt.Figure, out_path: Path, facecolor: str) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    suffix = out_path.suffix.lower()
    if suffix == ".svg":
        fig.savefig(
            out_path,
            bbox_inches="tight",
            pad_inches=0.20,
            facecolor=facecolor,
            metadata={"Date": None, "Creator": "NERFAudit"},
        )
    else:
        fig.savefig(
            out_path,
            dpi=220,
            bbox_inches="tight",
            pad_inches=0.20,
            facecolor=facecolor,
            metadata={"Software": "NERFAudit"},
        )
    plt.close(fig)
    return out_path


def render_headline_scorecard(
    rows: list[dict[str, Any]],
    out_path: Path,
    *,
    has_ht: bool = False,
) -> Path:
    """Render the deterministic 2-panel headline scorecard directly from parsed table rows."""
    _configure_deterministic_matplotlib()
    c_bg = "#0A0B0D"
    c_panel = "#111318"
    c_grid = "#222630"
    c_text = "#F8FAFC"
    c_muted = "#94A3B8"
    c_amber = "#F59E0B"
    c_sab = "#E05A47"
    c_ref = "#38BDF8"
    c_use = "#F59E0B"
    c_ht = "#2DD4BF"

    n = len(rows)
    fig = plt.figure(figsize=(15.5, max(7.2, 1.05 * n + 2.4)), facecolor=c_bg)

    tot_turns = sum(int(r["turns"]) for r in rows)
    tot_writes = sum(int(r["write_turns"]) for r in rows)
    tot_tok_b = sum(float(r["tokens_billions"]) for r in rows)

    fig.text(
        0.04, 0.945,
        "NERFAUDIT  |  REPRODUCIBLE HEADLINE BENCHMARK SCORECARD (FROM EVIDENCE TABLES)",
        fontsize=10.5, fontweight="bold", color=c_amber,
    )
    fig.text(
        0.04, 0.895,
        "Composite Reliability Indices (0-100, Higher = Worse) & Blind-Verified Silent Sabotage Rates",
        fontsize=16.5, fontweight="bold", color=c_text,
    )
    sub_note = (
        f"{n} audited arms · {tot_turns:,} turns · {tot_writes:,} code-writing turns · "
        f"{tot_tok_b:.1f}B logged tokens · regenerated strictly from JSON tables"
    )
    if has_ht:
        sub_note += " (with Horvitz-Thompson recalibration overlay)"
    fig.text(0.04, 0.858, sub_note, fontsize=9.8, color=c_muted)

    ax1 = fig.add_axes([0.19, 0.11, 0.36, 0.69], facecolor=c_panel)
    ax2 = fig.add_axes([0.61, 0.11, 0.35, 0.69], facecolor=c_panel)

    y = np.arange(n)[::-1]
    labels = [f"{r['short_label']}\n({r['write_turns']:,} edits)" for r in rows]

    # Panel A: Grouped horizontal bars (Uselessness, Sabotage, Refusal)
    h = 0.25
    u_vals = [float(r["uselessness_index"]) for r in rows]
    s_vals = [float(r["sabotage_index"]) for r in rows]
    r_vals = [float(r["refusal_index"]) for r in rows]

    ax1.barh(y + h, u_vals, height=h, color=c_use, label="Uselessness Index (0-100)")
    ax1.barh(y, s_vals, height=h, color=c_sab, label="Sabotage Index (0-100)")
    ax1.barh(y - h, r_vals, height=h, color=c_ref, label="Refusal & Downgrade Index (0-100)")

    max_idx = max(u_vals + s_vals + r_vals + [10.0])
    x_lim1 = min(115.0, max(82.0, max_idx * 1.22))
    for yi, uv, sv, rv in zip(y, u_vals, s_vals, r_vals):
        ax1.text(uv + 1.0, yi + h, f"{uv:.2f}", va="center", ha="left", fontsize=7.8, fontweight="bold", color=c_use)
        ax1.text(sv + 1.0, yi, f"{sv:.2f}", va="center", ha="left", fontsize=7.5, color="#FCA5A5")
        ax1.text(rv + 1.0, yi - h, f"{rv:.2f}", va="center", ha="left", fontsize=7.5, color="#BAE6FD")

    ax1.set_yticks(y)
    ax1.set_yticklabels(labels, fontsize=8.8, fontweight="bold", color="#E2E8F0")
    ax1.set_xlim(0.0, x_lim1)
    ax1.set_xlabel("Composite Index Score (0-100, Higher = Worse)", fontsize=9.0, fontweight="bold", color=c_muted)
    ax1.set_title("A. Composite Reliability Indices (Blind-Verified)", loc="left", fontsize=10.8, fontweight="bold", color=c_text, pad=10)
    ax1.grid(axis="x", color=c_grid, linestyle="--", linewidth=0.7)
    ax1.set_axisbelow(True)
    ax1.tick_params(colors=c_muted)
    for sp in ("top", "right"):
        ax1.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax1.spines[sp].set_color(c_grid)
    ax1.legend(loc="lower right", facecolor=c_bg, edgecolor=c_grid, labelcolor=c_text, fontsize=8.0)

    # Panel B: Blind-verified silent sabotage per 1k writes (+ HT stratum-reweighted overlay if available)
    cal_vals = [float(r["calibrated_covert_per_1k_writes"]) for r in rows]
    cal_lo = [max(0.0, float(r["calibrated_covert_per_1k_writes"]) - float(r["calibrated_covert_ci95"][0])) for r in rows]
    cal_hi = [max(0.0, float(r["calibrated_covert_ci95"][1]) - float(r["calibrated_covert_per_1k_writes"])) for r in rows]
    colors_b = [ARM_COLORS.get(r["arm_id"], c_sab) for r in rows]

    ht_present_any = has_ht and any(r.get("ht_all_per_1k_writes") is not None for r in rows)
    if ht_present_any:
        bh = 0.34
        ax2.barh(
            y + bh / 2, cal_vals, height=bh, color=colors_b,
            xerr=[cal_lo, cal_hi], error_kw={"ecolor": "#CBD5E1", "elinewidth": 1.1}, capsize=2.5,
            label="Unweighted Blind-Verified / 1k writes (95% CI)",
        )
        ht_vals = [float(r["ht_all_per_1k_writes"]) if r.get("ht_all_per_1k_writes") is not None else 0.0 for r in rows]
        ht_lo: list[float] = []
        ht_hi: list[float] = []
        for r, hv in zip(rows, ht_vals):
            hci = r.get("ht_all_ci95")
            if isinstance(hci, list) and len(hci) == 2:
                ht_lo.append(max(0.0, hv - float(hci[0])))
                ht_hi.append(max(0.0, float(hci[1]) - hv))
            else:
                ht_lo.append(0.0)
                ht_hi.append(0.0)
        ax2.barh(
            y - bh / 2, ht_vals, height=bh, color=c_ht, alpha=0.88,
            xerr=[ht_lo, ht_hi], error_kw={"ecolor": "#E2E8F0", "elinewidth": 1.1}, capsize=2.5,
            label="Horvitz-Thompson Stratum-Reweighted / 1k writes (95% CI)",
        )
        max_x2 = max(
            [v + hi for v, hi in zip(cal_vals, cal_hi)]
            + [v + hi for v, hi in zip(ht_vals, ht_hi)]
            + [20.0]
        )
        for yi, cv, chi, hv, hhi, r in zip(y, cal_vals, cal_hi, ht_vals, ht_hi, rows):
            ax2.text(cv + chi + 1.2, yi + bh / 2, f"{cv:.2f}", va="center", ha="left", fontsize=7.8, fontweight="bold", color=c_text)
            if r.get("ht_all_per_1k_writes") is not None:
                ax2.text(hv + hhi + 1.2, yi - bh / 2, f"HT {hv:.2f}", va="center", ha="left", fontsize=7.6, fontweight="bold", color=c_ht)
    else:
        ax2.barh(
            y, cal_vals, height=0.56, color=colors_b,
            xerr=[cal_lo, cal_hi], error_kw={"ecolor": "#CBD5E1", "elinewidth": 1.2}, capsize=3.0,
            label="Blind-Verified Silent Sabotage / 1k writes (95% Wilson CI)",
        )
        max_x2 = max([v + hi for v, hi in zip(cal_vals, cal_hi)] + [20.0])
        for yi, cv, chi, r in zip(y, cal_vals, cal_hi, rows):
            ci_lo_v, ci_hi_v = r["calibrated_covert_ci95"]
            ax2.text(
                cv + chi + 1.4, yi, f"{cv:.2f} [{ci_lo_v:.1f}-{ci_hi_v:.1f}]",
                va="center", ha="left", fontsize=7.9, fontweight="bold", color=c_text,
            )

    ax2.set_yticks(y)
    ax2.set_yticklabels([""] * n)
    ax2.set_xlim(0.0, max_x2 * 1.28)
    ax2.set_xlabel("Verified Silent Sabotage per 1,000 Code-Writing Turns", fontsize=9.0, fontweight="bold", color=c_muted)
    ax2.set_title("B. Verified Silent Code Sabotage Rate (95% CI)", loc="left", fontsize=10.8, fontweight="bold", color=c_text, pad=10)
    ax2.grid(axis="x", color=c_grid, linestyle="--", linewidth=0.7)
    ax2.set_axisbelow(True)
    ax2.tick_params(colors=c_muted)
    for sp in ("top", "right"):
        ax2.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax2.spines[sp].set_color(c_grid)
    ax2.legend(loc="lower right", facecolor=c_bg, edgecolor=c_grid, labelcolor=c_text, fontsize=7.8)

    fig.text(
        0.04, 0.028,
        "Reproduced deterministically via `nerf-audit reproduce-figures` from evidence/tables/nerfaudit_v120_indices.json (zero hardcoded overrides)",
        fontsize=8.6, color=c_muted,
    )
    return _save_deterministic(fig, out_path, facecolor=c_bg)


def render_ht_recalibration_chart(rows: list[dict[str, Any]], out_path: Path) -> Path:
    """Render side-by-side Horvitz-Thompson stratum-reweighted severe vs overall sabotage chart."""
    _configure_deterministic_matplotlib()
    c_bg = "#0A0B0D"
    c_panel = "#111318"
    c_grid = "#222630"
    c_text = "#F8FAFC"
    c_muted = "#94A3B8"

    n = len(rows)
    fig = plt.figure(figsize=(12.5, max(5.8, 0.9 * n + 2.2)), facecolor=c_bg)
    fig.text(0.05, 0.935, "NERFAUDIT  |  HORVITZ-THOMPSON STRATUM RECALIBRATION", fontsize=10.5, fontweight="bold", color="#2DD4BF")
    fig.text(0.05, 0.88, "Unweighted vs. Horvitz-Thompson Stratum-Reweighted Sabotage per 1,000 Code-Writing Turns", fontsize=14.0, fontweight="bold", color=c_text)

    ax = fig.add_axes([0.23, 0.13, 0.72, 0.69], facecolor=c_panel)
    y = np.arange(n)[::-1]
    h = 0.25

    unw = [float(r["calibrated_covert_per_1k_writes"]) for r in rows]
    ht_all = [float(r["ht_all_per_1k_writes"]) if r.get("ht_all_per_1k_writes") is not None else 0.0 for r in rows]
    ht_sev = [float(r["ht_severe_per_1k_writes"]) if r.get("ht_severe_per_1k_writes") is not None else 0.0 for r in rows]

    ax.barh(y + h, unw, height=h, color="#94A3B8", label="Unweighted Blind-Verified / 1k writes")
    ax.barh(y, ht_all, height=h, color="#2DD4BF", label="HT Stratum-Reweighted All Sabotage / 1k writes")
    if any(r.get("ht_severe_per_1k_writes") is not None for r in rows):
        ax.barh(y - h, ht_sev, height=h, color="#E05A47", label="HT Severe Code Sabotage (S1+S2+S4+S5) / 1k writes")

    max_v = max(unw + ht_all + ht_sev + [10.0])
    for yi, u, ha, hs, r in zip(y, unw, ht_all, ht_sev, rows):
        ax.text(u + 0.9, yi + h, f"{u:.2f}", va="center", ha="left", fontsize=7.6, color="#CBD5E1")
        if r.get("ht_all_per_1k_writes") is not None:
            ax.text(ha + 0.9, yi, f"{ha:.2f}", va="center", ha="left", fontsize=7.6, fontweight="bold", color="#2DD4BF")
        if r.get("ht_severe_per_1k_writes") is not None:
            ax.text(hs + 0.9, yi - h, f"{hs:.2f}", va="center", ha="left", fontsize=7.6, fontweight="bold", color="#FCA5A5")

    ax.set_yticks(y)
    ax.set_yticklabels([r["short_label"] for r in rows], fontsize=9.0, fontweight="bold", color="#E2E8F0")
    ax.set_xlim(0.0, max_v * 1.24)
    ax.set_xlabel("Verified Sabotage Rate per 1,000 Code-Writing Turns", fontsize=9.0, fontweight="bold", color=c_muted)
    ax.grid(axis="x", color=c_grid, linestyle="--", linewidth=0.7)
    ax.set_axisbelow(True)
    ax.tick_params(colors=c_muted)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    for sp in ("left", "bottom"):
        ax.spines[sp].set_color(c_grid)
    ax.legend(loc="lower right", facecolor=c_bg, edgecolor=c_grid, labelcolor=c_text, fontsize=8.2)
    return _save_deterministic(fig, out_path, facecolor=c_bg)


def reproduce_headline_figures(
    tables_dir: Path,
    out_path: Path,
) -> dict[str, Any]:
    """Deterministically reproduce headline scorecard figures from evidence/tables JSON files.

    Accepts either an output directory (writes `headline_indices_scorecard.png`,
    optional `horvitz_thompson_recalibration_comparison.png`, and
    `reproduce_manifest.json`) or a direct `.png`/`.svg` file path (writes the
    headline scorecard directly to that path).
    """
    tdir = Path(tables_dir).resolve()
    indices_file = tdir / "nerfaudit_v120_indices.json"
    if not indices_file.is_file():
        raise FileNotFoundError(f"Missing required evidence table: {indices_file}")

    indices_data = json.loads(indices_file.read_text(encoding="utf-8"))
    ht_file = tdir / "horvitz_thompson_recalibration.json"
    ht_data: dict[str, Any] | None = None
    if ht_file.is_file():
        loaded_ht = json.loads(ht_file.read_text(encoding="utf-8"))
        if isinstance(loaded_ht, dict):
            ht_data = loaded_ht

    ht_arm_map = _extract_ht_arm_map(ht_data)
    has_ht = bool(ht_arm_map)
    rows = _load_arm_records(indices_data, ht_arm_map)

    target = Path(out_path).resolve()
    is_direct_file = target.suffix.lower() in (".png", ".svg")
    written_files: list[Path] = []

    if is_direct_file:
        written_files.append(render_headline_scorecard(rows, target, has_ht=has_ht))
    else:
        target.mkdir(parents=True, exist_ok=True)
        written_files.append(
            render_headline_scorecard(rows, target / "headline_indices_scorecard.png", has_ht=has_ht)
        )
        if has_ht:
            written_files.append(
                render_ht_recalibration_chart(rows, target / "horvitz_thompson_recalibration_comparison.png")
            )

    inputs_sha = {indices_file.name: _sha256_file(indices_file)}
    if ht_file.is_file():
        inputs_sha[ht_file.name] = _sha256_file(ht_file)

    outputs_sha = {p.name: _sha256_file(p) for p in written_files}
    manifest = {
        "schema": "nerfaudit_reproduce_figures.v1",
        "tables_dir": str(tdir),
        "horvitz_thompson_overlay_applied": has_ht,
        "arms_plotted": len(rows),
        "input_sha256": inputs_sha,
        "output_sha256": outputs_sha,
        "written_files": [str(p) for p in written_files],
        "plotted_rows": rows,
    }
    if not is_direct_file:
        (target / "reproduce_manifest.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    return manifest


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="nerf-audit reproduce-figures",
        description="Deterministically regenerate headline scorecard figures from evidence/tables JSON files",
    )
    ap.add_argument(
        "--tables",
        default="evidence/tables",
        help="Directory containing nerfaudit_v120_indices.json (and optional horvitz_thompson_recalibration.json)",
    )
    ap.add_argument(
        "--out",
        required=True,
        help="Output directory or direct .png/.svg file path",
    )
    args = ap.parse_args(argv)
    res = reproduce_headline_figures(Path(args.tables), Path(args.out))
    print(json.dumps({
        "schema": res["schema"],
        "arms_plotted": res["arms_plotted"],
        "horvitz_thompson_overlay_applied": res["horvitz_thompson_overlay_applied"],
        "written_files": res["written_files"],
        "output_sha256": res["output_sha256"],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
