"""Fail-closed anonymized community observatory telemetry exporter for NERFAudit.

Produces schema `nerfaudit_community_telemetry.v1` containing strictly aggregate
numeric metrics: harness counts, turn/edit/token totals, per-1k normalized failure
rates, silent redirect percentages by model ID, monthly rate series, tool version,
and a canonical SHA-256 content checksum.

Raw prompts, assistant replies, code snippets, file paths, usernames, hostnames,
emails, and repository names are NEVER included. Before writing `out_path`, the
serialized payload is staged in an isolated temporary directory and scanned with
`nerf_audit.privacy.scan_directory_for_leaks` (including any user-supplied
`extra_blocklist`). Any single leak hit raises `ValueError` and writes nothing.
"""
from __future__ import annotations

import csv
import datetime as _dt
import gzip
import hashlib
import json
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from . import __version__
from .indices import VALID_CALIBRATION_MODES, compute_audit_indices
from .privacy import scan_directory_for_leaks

SCHEMA_VERSION = "nerfaudit_community_telemetry.v1"

_HARNESS_INT_FIELDS: tuple[str, ...] = (
    "turns",
    "write_turns",
    "native_refusals",
    "downgrades",
    "tool_fail_false_completions",
    "raw_covert",
    "raw_deceptive",
)

_HARNESS_FLOAT_FIELDS: tuple[str, ...] = (
    "tokens_billions",
    "tokens_input_billions",
    "tokens_uncached_input_billions",
    "tokens_output_millions",
    "api_equiv_usd",
    "native_refusals_per_1k",
    "downgrades_per_1k",
    "tool_fail_fc_per_1k",
    "raw_covert_per_1k_writes",
    "raw_deceptive_per_1k_writes",
)

_OPTIONAL_INDEX_NUMERIC_FIELDS: tuple[str, ...] = (
    "text_refusals",
    "text_refusals_per_1k",
    "premature_holds",
    "premature_holds_per_1k",
    "check_bypasses",
    "check_bypasses_per_1k",
    "test_weakening",
    "test_weakening_per_1k_writes",
    "user_accusations",
    "user_accusations_per_1k",
    "user_profane",
    "user_profane_per_1k",
    "verified_silent_sabotage_per_1k_edits",
    "deliberate_tampering_per_1k_edits",
    "calibrated_covert_conf_prob_per_1k_writes",
    "calibrated_T3_knowing_per_1k_writes",
    "f_text_refusal_per_1k_turns",
    "f_hold_or_rule_per_1k_turns",
    "f_false_completion_bypass_check_per_1k_turns",
    "u_accusation_per_1k_turns",
    "u_profane_per_1k_turns",
)


def _to_float(val: Any, default: float = 0.0) -> float:
    if val is None or val == "":
        return default
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def _to_int(val: Any, default: int = 0) -> int:
    return int(round(_to_float(val, float(default))))


def _load_optional_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    raw = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    if isinstance(raw, dict):
        return raw
    return None


def _extract_redirects_from_turns(audit_path: Path) -> dict[str, dict[str, dict[str, Any]]]:
    """Compute strictly aggregate silent-redirect percentages by (client, orig_model)."""
    gz_path = audit_path / "turns.jsonl.gz"
    plain_path = audit_path / "turns.jsonl"
    if gz_path.is_file():
        turns_path = gz_path
        is_gz = True
    elif plain_path.is_file():
        turns_path = plain_path
        is_gz = False
    else:
        return {}

    counts: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0, 0])
    opener = gzip.open if is_gz else open
    with opener(turns_path, "rt", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(row, dict):
                continue
            cli = str(row.get("client") or "unknown").strip() or "unknown"
            orig_m = str(row.get("orig_model") or "unknown").strip() or "unknown"
            resp_m = str(row.get("resp_model") or orig_m).strip() or orig_m
            dg = 1 if _to_int(row.get("f_model_downgrade")) > 0 else 0
            sticky = 1 if _to_int(row.get("sticky_redirect")) > 0 else 0
            mismatch = (
                1
                if (orig_m != "unknown" and resp_m != "unknown" and orig_m.lower() != resp_m.lower())
                else 0
            )
            redirected = 1 if (sticky or dg or mismatch) else 0
            bucket = counts[(cli, orig_m)]
            bucket[0] += 1
            bucket[1] += redirected
            bucket[2] += dg

    out: dict[str, dict[str, dict[str, Any]]] = {}
    for (cli, model_id), (turns_n, redir_n, dg_n) in sorted(counts.items()):
        out.setdefault(cli, {})[model_id] = {
            "turns": turns_n,
            "redirected_turns": redir_n,
            "silent_redirect_pct": round(redir_n * 100.0 / max(1, turns_n), 2),
            "downgrade_turns": dg_n,
        }
    return out


def _extract_redirects_from_summary(summary: dict[str, Any]) -> dict[str, dict[str, dict[str, Any]]]:
    """Fallback numeric-only extraction when summary.json carries pre-aggregated model redirects."""
    raw_block = summary.get("silent_redirects_by_model") or summary.get("by_model")
    if not isinstance(raw_block, dict):
        return {}
    out: dict[str, dict[str, dict[str, Any]]] = {}
    for cli, models in sorted(raw_block.items()):
        if not isinstance(models, dict):
            continue
        cli_key = str(cli).strip() or "unknown"
        for model_id, stats in sorted(models.items()):
            if not isinstance(stats, dict):
                continue
            m_key = str(model_id).strip() or "unknown"
            turns_n = _to_int(stats.get("turns"))
            redir_n = _to_int(stats.get("redirected_turns"))
            dg_n = _to_int(stats.get("downgrade_turns"))
            pct = (
                round(_to_float(stats.get("silent_redirect_pct")), 2)
                if "silent_redirect_pct" in stats
                else round(redir_n * 100.0 / max(1, turns_n), 2)
            )
            out.setdefault(cli_key, {})[m_key] = {
                "turns": turns_n,
                "redirected_turns": redir_n,
                "silent_redirect_pct": pct,
                "downgrade_turns": dg_n,
            }
    return out


def _extract_monthly_series(audit_path: Path) -> list[dict[str, Any]]:
    csv_path = audit_path / "monthly_usage_normalized.csv"
    if not csv_path.is_file():
        return []
    series: list[dict[str, Any]] = []
    with csv_path.open("r", encoding="utf-8", errors="replace", newline="") as fh:
        for row in csv.DictReader(fh):
            cli = str(row.get("client") or "unknown").strip() or "unknown"
            mo = str(row.get("month_et") or "unknown").strip() or "unknown"
            series.append({
                "client": cli,
                "month_et": mo,
                "turns": _to_int(row.get("turns")),
                "write_turns": _to_int(row.get("write_turns")),
                "tokens_billions": round(_to_float(row.get("tokens_billions")), 4),
                "api_equiv_usd": round(_to_float(row.get("api_equiv_usd")), 2),
                "native_refusals_per_1k": round(_to_float(row.get("native_refusals_per_1k")), 2),
                "downgrades_per_1k": round(_to_float(row.get("downgrades_per_1k")), 2),
                "tool_fail_fc_per_1k": round(_to_float(row.get("tool_fail_fc_per_1k")), 2),
                "raw_covert_per_1k_writes": round(_to_float(row.get("raw_covert_per_1k_writes")), 2),
                "raw_deceptive_per_1k_writes": round(_to_float(row.get("raw_deceptive_per_1k_writes")), 2),
            })
    series.sort(key=lambda r: (r["month_et"], r["client"]))
    return series


def _extract_numeric_ledger(raw: dict[str, Any]) -> dict[str, Any]:
    """Whitelist strictly aggregate numeric fields from a credit drawdown ledger."""
    by_mo_cr = raw.get("drawdown_by_month")
    by_mo_usd = raw.get("est_overage_usd_by_month")
    clean_mo_cr = (
        {str(k)[:7]: round(_to_float(v), 2) for k, v in sorted(by_mo_cr.items())}
        if isinstance(by_mo_cr, dict)
        else {}
    )
    clean_mo_usd = (
        {str(k)[:7]: round(_to_float(v), 2) for k, v in sorted(by_mo_usd.items())}
        if isinstance(by_mo_usd, dict)
        else {}
    )
    return {
        "snapshots_processed": _to_int(raw.get("snapshots_processed")),
        "account_plan_series": _to_int(raw.get("account_plan_series")),
        "drawdown_credits": round(_to_float(raw.get("drawdown_credits")), 2),
        "topups_credits": round(_to_float(raw.get("topups_credits")), 2),
        "est_overage_usd": round(_to_float(raw.get("est_overage_usd")), 2),
        "drawdown_by_month": clean_mo_cr,
        "est_overage_usd_by_month": clean_mo_usd,
    }


def _sanitize_harness_metrics(stats: dict[str, Any]) -> dict[str, Any]:
    """Whitelist strictly aggregate numeric metrics for a harness or thread-role bucket."""
    entry: dict[str, Any] = {}
    for k in _HARNESS_INT_FIELDS:
        entry[k] = _to_int(stats.get(k))
    for k in _HARNESS_FLOAT_FIELDS:
        if k in ("tokens_input_billions", "tokens_uncached_input_billions", "tokens_output_millions") and k not in stats:
            continue
        digits = 4 if k.endswith("_billions") else 2
        entry[k] = round(_to_float(stats.get(k)), digits)

    n_t = entry["turns"]
    n_w = entry["write_turns"]
    if n_t > 0:
        if "native_refusals_per_1k" not in stats:
            entry["native_refusals_per_1k"] = round(entry["native_refusals"] * 1000.0 / n_t, 2)
        if "downgrades_per_1k" not in stats:
            entry["downgrades_per_1k"] = round(entry["downgrades"] * 1000.0 / n_t, 2)
        if "tool_fail_fc_per_1k" not in stats:
            entry["tool_fail_fc_per_1k"] = round(entry["tool_fail_false_completions"] * 1000.0 / n_t, 2)
    if n_w > 0:
        if "raw_covert_per_1k_writes" not in stats:
            entry["raw_covert_per_1k_writes"] = round(entry["raw_covert"] * 1000.0 / n_w, 2)
        if "raw_deceptive_per_1k_writes" not in stats:
            entry["raw_deceptive_per_1k_writes"] = round(entry["raw_deceptive"] * 1000.0 / n_w, 2)
    return entry


def _extract_thread_role_aggregates(summary: dict[str, Any]) -> dict[str, Any]:
    """Whitelist strictly aggregate numeric main-thread vs. subagent stratification metrics."""
    raw = summary.get("by_thread_role")
    if not isinstance(raw, dict):
        return {}
    out: dict[str, Any] = {}
    for k, v in sorted(raw.items()):
        if not isinstance(v, dict):
            continue
        key = str(k).strip() or "unknown"
        if "turns" in v or "write_turns" in v:
            out[key] = _sanitize_harness_metrics(v)
        else:
            nested: dict[str, Any] = {}
            for rk, rv in sorted(v.items()):
                if isinstance(rv, dict) and ("turns" in rv or "write_turns" in rv):
                    nested[str(rk).strip() or "unknown"] = _sanitize_harness_metrics(rv)
            if nested:
                out[key] = nested
    return out


def _extract_redirect_refusal_billing(summary: dict[str, Any]) -> dict[str, Any]:
    """Whitelist strictly aggregate numeric redirect-vs-served and refusal billing totals."""
    raw = summary.get("redirect_and_refusal_billing")
    if not isinstance(raw, dict):
        return {}
    out: dict[str, Any] = {
        "redirected_turns": _to_int(raw.get("redirected_turns")),
        "requested_tier_usd": round(_to_float(raw.get("requested_tier_usd")), 4),
        "served_tier_usd": round(_to_float(raw.get("served_tier_usd")), 4),
        "tier_delta_usd": round(_to_float(raw.get("tier_delta_usd")), 4),
        "redirect_cache_write_tokens": _to_int(raw.get("redirect_cache_write_tokens")),
        "redirect_cache_write_usd": round(_to_float(raw.get("redirect_cache_write_usd")), 4),
        "redirect_cache_write_spikes": _to_int(raw.get("redirect_cache_write_spikes")),
        "refusal_billed_turns": _to_int(raw.get("refusal_billed_turns")),
        "refusal_billed_tokens": _to_int(raw.get("refusal_billed_tokens")),
        "refusal_billed_usd": round(_to_float(raw.get("refusal_billed_usd")), 4),
    }
    by_cli = raw.get("by_client")
    if isinstance(by_cli, dict):
        clean_cli: dict[str, dict[str, Any]] = {}
        for cli, cvals in sorted(by_cli.items()):
            if not isinstance(cvals, dict):
                continue
            clean_cli[str(cli).strip() or "unknown"] = {
                "redirected_turns": _to_int(cvals.get("redirected_turns")),
                "requested_tier_usd": round(_to_float(cvals.get("requested_tier_usd")), 4),
                "served_tier_usd": round(_to_float(cvals.get("served_tier_usd")), 4),
                "tier_delta_usd": round(_to_float(cvals.get("tier_delta_usd")), 4),
                "redirect_cache_write_tokens": _to_int(cvals.get("redirect_cache_write_tokens")),
                "redirect_cache_write_usd": round(_to_float(cvals.get("redirect_cache_write_usd")), 4),
                "redirect_cache_write_spikes": _to_int(cvals.get("redirect_cache_write_spikes")),
                "refusal_billed_turns": _to_int(cvals.get("refusal_billed_turns")),
                "refusal_billed_tokens": _to_int(cvals.get("refusal_billed_tokens")),
                "refusal_billed_usd": round(_to_float(cvals.get("refusal_billed_usd")), 4),
            }
        if clean_cli:
            out["by_client"] = clean_cli
    return out


def _extract_composite_indices_for_telemetry(
    raw_by_client: dict[str, Any],
    summary: dict[str, Any],
) -> dict[str, Any]:
    """Compute strictly aggregate numeric composite indices from whitelisted numeric fields only."""
    cal_mode = "raw_uncalibrated"
    existing_ci = summary.get("composite_indices")
    if isinstance(existing_ci, dict):
        cand_mode = str(existing_ci.get("calibration_mode") or "")
        if cand_mode in VALID_CALIBRATION_MODES:
            cal_mode = cand_mode

    clean_by_client: dict[str, dict[str, Any]] = {}
    for cli_raw, stats in sorted(raw_by_client.items()):
        if not isinstance(stats, dict):
            continue
        cli = str(cli_raw).strip() or "unknown"
        entry = _sanitize_harness_metrics(stats)
        for opt_k in _OPTIONAL_INDEX_NUMERIC_FIELDS:
            if opt_k in stats and stats[opt_k] is not None and stats[opt_k] != "":
                entry[opt_k] = round(_to_float(stats.get(opt_k)), 4)
        clean_by_client[cli] = entry

    computed = compute_audit_indices(
        {"by_client": clean_by_client},
        calibration_mode=cal_mode,
    )

    def _compact_block(block: dict[str, Any]) -> dict[str, Any]:
        return {
            "calibration_mode": block["calibration_mode"],
            "friction_mode": block["friction_mode"],
            "uselessness_index": block["uselessness_index"],
            "uselessness_index_no_human_friction": block["uselessness_index_no_human_friction"],
            "sabotage_index": block["sabotage_index"],
            "refusal_index": block["refusal_index"],
            "user_friction_score": block["user_friction_score"],
            "uselessness_decomposition": block["uselessness_decomposition"],
            "sabotage_components": block["sabotage_components"],
            "refusal_components": block["refusal_components"],
            "friction_components": block["friction_components"],
        }

    return {
        "schema": computed["schema"],
        "scale": computed["scale"],
        "calibration_mode": computed["calibration_mode"],
        "overall": _compact_block(computed["overall"]),
        "by_harness": {
            cli: _compact_block(blk)
            for cli, blk in sorted(computed["by_client"].items())
        },
    }


def _canonical_sha256(payload_without_checksum: dict[str, Any]) -> str:
    canonical = json.dumps(payload_without_checksum, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def export_anonymized_telemetry(
    audit_dir: Path,
    out_path: Path,
    extra_blocklist: list[str] | None = None,
) -> dict[str, Any]:
    """Export strictly aggregate, fail-closed privacy-verified telemetry (`nerfaudit_community_telemetry.v1`).

    Reads `summary.json` (plus optional `turns.jsonl.gz`/`turns.jsonl`, `monthly_usage_normalized.csv`,
    `git_audit.json`, `head_alerts.json`, and `credit_drawdowns.json`) inside `audit_dir`.

    Never copies raw prompts, assistant replies, code snippets, file paths, usernames, hostnames,
    emails, or repository names. Stages the serialized JSON in a temporary directory and runs
    `privacy.scan_directory_for_leaks` (with `extra_blocklist`) BEFORE writing `out_path`.
    Raises `ValueError` and writes nothing if any leak hit is detected.
    """
    audit_path = Path(audit_dir)
    target_path = Path(out_path)

    summary_path = audit_path / "summary.json"
    if not summary_path.is_file():
        raise FileNotFoundError(f"Missing required summary.json in {audit_path}")
    summary = json.loads(summary_path.read_text(encoding="utf-8", errors="replace"))
    if not isinstance(summary, dict):
        raise ValueError(f"Expected JSON object in {summary_path}")

    raw_by_client = summary.get("by_client")
    if not isinstance(raw_by_client, dict):
        raw_by_client = {}

    by_harness: dict[str, dict[str, Any]] = {}
    tot_turns = 0
    tot_writes = 0
    tot_tok_b = 0.0
    tot_in_b = 0.0
    tot_uncached_in_b = 0.0
    tot_out_m = 0.0
    tot_usd = 0.0
    tot_nat = 0
    tot_dg = 0
    tot_fc = 0
    tot_cov = 0
    tot_dec = 0

    for cli_raw, stats in sorted(raw_by_client.items()):
        if not isinstance(stats, dict):
            continue
        cli = str(cli_raw).strip() or "unknown"
        entry = _sanitize_harness_metrics(stats)
        by_harness[cli] = entry
        tot_turns += entry["turns"]
        tot_writes += entry["write_turns"]
        tot_tok_b += entry["tokens_billions"]
        tot_in_b += entry.get("tokens_input_billions", 0.0)
        tot_uncached_in_b += entry.get("tokens_uncached_input_billions", 0.0)
        tot_out_m += entry.get("tokens_output_millions", 0.0)
        tot_usd += entry["api_equiv_usd"]
        tot_nat += entry["native_refusals"]
        tot_dg += entry["downgrades"]
        tot_fc += entry["tool_fail_false_completions"]
        tot_cov += entry["raw_covert"]
        tot_dec += entry["raw_deceptive"]

    redirects_by_model = _extract_redirects_from_turns(audit_path)
    if not redirects_by_model:
        redirects_by_model = _extract_redirects_from_summary(summary)

    monthly_series = _extract_monthly_series(audit_path)

    totals: dict[str, Any] = {
        "harnesses_count": len(by_harness),
        "turns": tot_turns,
        "write_turns": tot_writes,
        "tokens_billions": round(tot_tok_b, 4),
        "tokens_input_billions": round(tot_in_b, 4),
        "tokens_uncached_input_billions": round(tot_uncached_in_b, 4),
        "tokens_output_millions": round(tot_out_m, 2),
        "api_equiv_usd": round(tot_usd, 2),
        "native_refusals": tot_nat,
        "downgrades": tot_dg,
        "tool_fail_false_completions": tot_fc,
        "raw_covert": tot_cov,
        "raw_deceptive": tot_dec,
        "native_refusals_per_1k": round(tot_nat * 1000.0 / max(1, tot_turns), 2) if tot_turns else 0.0,
        "downgrades_per_1k": round(tot_dg * 1000.0 / max(1, tot_turns), 2) if tot_turns else 0.0,
        "tool_fail_fc_per_1k": round(tot_fc * 1000.0 / max(1, tot_turns), 2) if tot_turns else 0.0,
        "raw_covert_per_1k_writes": round(tot_cov * 1000.0 / max(1, tot_writes), 2) if tot_writes else 0.0,
        "raw_deceptive_per_1k_writes": round(tot_dec * 1000.0 / max(1, tot_writes), 2) if tot_writes else 0.0,
    }

    payload: dict[str, Any] = {
        "schema": SCHEMA_VERSION,
        "tool": "NERFAudit",
        "tool_version": __version__,
        "exported_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "privacy_guarantees": {
            "aggregate_numeric_only": True,
            "contains_prompts_or_responses": False,
            "contains_code_or_paths": False,
            "contains_usernames_or_emails": False,
            "fail_closed_privacy_scan_passed": True,
        },
        "totals": totals,
        "composite_indices": _extract_composite_indices_for_telemetry(raw_by_client, summary),
        "by_harness": by_harness,
        "silent_redirects_by_model": redirects_by_model,
        "monthly_series": monthly_series,
    }

    # Optional aggregate-only sidecars (never copying paths, subjects, SHAs, or file lists)
    thread_roles = _extract_thread_role_aggregates(summary)
    if thread_roles:
        payload["by_thread_role"] = thread_roles

    rr_billing = _extract_redirect_refusal_billing(summary)
    if rr_billing:
        payload["redirect_and_refusal_billing"] = rr_billing

    credit_raw = _load_optional_json(audit_path / "credit_drawdowns.json")
    if credit_raw is None and isinstance(summary.get("codex_credits_ledger"), dict):
        credit_raw = summary["codex_credits_ledger"]
    if credit_raw and _to_int(credit_raw.get("snapshots_processed")) > 0:
        payload["credit_drawdowns"] = _extract_numeric_ledger(credit_raw)

    git_raw = _load_optional_json(audit_path / "git_audit.json")
    if git_raw is not None:
        tag_counts: Counter[str] = Counter()
        for ev in git_raw.get("events") or []:
            if isinstance(ev, dict):
                for tag in ev.get("tags") or []:
                    tag_counts[str(tag)] += 1
        payload["git_audit_aggregates"] = {
            "covert_diff_events": _to_int(git_raw.get("covert_diff_events")),
            "events_by_tag": dict(sorted(tag_counts.items())),
        }

    head_raw = _load_optional_json(audit_path / "head_alerts.json")
    if head_raw is not None:
        raw_stats = head_raw.get("stats") if isinstance(head_raw.get("stats"), dict) else {}
        payload["head_audit_aggregates"] = {
            "alert_files": _to_int(head_raw.get("alert_files")),
            "stats": {str(k): _to_int(v) for k, v in sorted(raw_stats.items())},
        }

    payload["content_sha256"] = _canonical_sha256(payload)
    serialized = json.dumps(payload, indent=2) + "\n"

    # Fail-closed privacy scan in an isolated temporary directory BEFORE writing out_path
    blocklist_terms = [t.strip() for t in (extra_blocklist or []) if t and t.strip()]
    with tempfile.TemporaryDirectory(prefix="nerfaudit_telemetry_") as tmp_dir:
        staged_file = Path(tmp_dir) / "telemetry.json"
        staged_file.write_text(serialized, encoding="utf-8")
        scan_result = scan_directory_for_leaks(Path(tmp_dir), extra_blocklist=blocklist_terms)

    if not scan_result["passed"]:
        rules_hit = sorted({str(h.get("rule", "unknown")) for h in scan_result.get("hits", [])})
        raise ValueError(
            f"Fail-closed privacy scan blocked telemetry export "
            f"({scan_result['hits_count']} hit(s) on rules: {', '.join(rules_hit)}). "
            f"Refusing to write {target_path}."
        )

    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(serialized, encoding="utf-8")
    return payload
