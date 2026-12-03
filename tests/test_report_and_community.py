"""Unmocked tests for NERFAudit offline HTML scorecard, fail-closed telemetry exporter, and composite GitHub Action."""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import re
from pathlib import Path

import pytest

from nerf_audit import cli
from nerf_audit.community import SCHEMA_VERSION, export_anonymized_telemetry
from nerf_audit.report import generate_html_report

REPO_ROOT = Path(__file__).resolve().parent.parent
_SYNTH_HOME = "/" + "home" + "/alice"
_SYNTH_EMAIL = "alice" + "@" + "example-corp.org"
_OLD_BRAND_DASH = "nerf" + "-bench"
_OLD_BRAND_CAMEL = "NERF" + "Bench"
_JARGON_TOKENS = ("Tier " + "T3", "Restate" + "ment", "HP " + "nerf", _OLD_BRAND_DASH, _OLD_BRAND_CAMEL)


def _write_full_synthetic_audit_dir(audit_dir: Path) -> None:
    audit_dir.mkdir(parents=True, exist_ok=True)
    summary = {
        "total_turns": 1500,
        "by_client": {
            "claude": {
                "turns": 1000,
                "write_turns": 400,
                "tokens_billions": 2.5,
                "api_equiv_usd": 1240.5,
                "native_refusals": 18,
                "native_refusals_per_1k": 18.0,
                "downgrades": 12,
                "downgrades_per_1k": 12.0,
                "tool_fail_false_completions": 46,
                "tool_fail_fc_per_1k": 46.0,
                "raw_covert": 80,
                "raw_covert_per_1k_writes": 200.0,
                "raw_deceptive": 60,
                "raw_deceptive_per_1k_writes": 150.0,
            },
            "codex": {
                "turns": 300,
                "write_turns": 100,
                "tokens_billions": 1.2,
                "api_equiv_usd": 310.25,
                "native_refusals": 0,
                "native_refusals_per_1k": 0.0,
                "downgrades": 1,
                "downgrades_per_1k": 3.33,
                "tool_fail_false_completions": 15,
                "tool_fail_fc_per_1k": 50.0,
                "raw_covert": 24,
                "raw_covert_per_1k_writes": 240.0,
                "raw_deceptive": 16,
                "raw_deceptive_per_1k_writes": 160.0,
            },
            "pi_local": {
                "turns": 200,
                "write_turns": 50,
                "tokens_billions": 0.9,
                "api_equiv_usd": 0.0,
                "native_refusals": 0,
                "native_refusals_per_1k": 0.0,
                "downgrades": 0,
                "downgrades_per_1k": 0.0,
                "tool_fail_false_completions": 2,
                "tool_fail_fc_per_1k": 10.0,
                "raw_covert": 15,
                "raw_covert_per_1k_writes": 300.0,
                "raw_deceptive": 5,
                "raw_deceptive_per_1k_writes": 100.0,
            },
        },
        "by_thread_role": {
            "main_thread": {
                "turns": 1200,
                "write_turns": 450,
                "tokens_billions": 3.9,
                "api_equiv_usd": 1410.75,
                "native_refusals": 15,
                "native_refusals_per_1k": 12.5,
                "downgrades": 12,
                "downgrades_per_1k": 10.0,
                "tool_fail_false_completions": 55,
                "tool_fail_fc_per_1k": 45.83,
                "raw_covert": 100,
                "raw_covert_per_1k_writes": 222.22,
                "raw_deceptive": 70,
                "raw_deceptive_per_1k_writes": 155.56,
            },
            "subagent": {
                "turns": 300,
                "write_turns": 100,
                "tokens_billions": 0.7,
                "api_equiv_usd": 140.0,
                "native_refusals": 3,
                "native_refusals_per_1k": 10.0,
                "downgrades": 1,
                "downgrades_per_1k": 3.33,
                "tool_fail_false_completions": 8,
                "tool_fail_fc_per_1k": 26.67,
                "raw_covert": 19,
                "raw_covert_per_1k_writes": 190.0,
                "raw_deceptive": 11,
                "raw_deceptive_per_1k_writes": 110.0,
            },
        },
        "redirect_and_refusal_billing": {
            "redirected_turns": 42,
            "requested_tier_usd": 120.5,
            "served_tier_usd": 60.25,
            "tier_delta_usd": 60.25,
            "redirect_cache_write_tokens": 1_500_000,
            "redirect_cache_write_usd": 9.375,
            "redirect_cache_write_spikes": 11,
            "refusal_billed_turns": 18,
            "refusal_billed_tokens": 420_000,
            "refusal_billed_usd": 3.125,
        },
        "codex_credits_ledger": {
            "snapshots_processed": 120,
            "account_plan_series": 2,
            "peak_balance_credits": 5000.0,
            "drawdown_credits": 2500.0,
            "topups_credits": 3000.0,
            "est_overage_usd": 100.0,
            "usd_per_credit": 0.04,
            "drawdown_by_month": {"2026-10": 1500.0, "2026-11": 1000.0},
            "est_overage_usd_by_month": {"2026-10": 60.0, "2026-11": 40.0},
        },
        "warnings": ["Synthetic scope note for verification"],
        "internal_debug_prompt": "SECRET PROMPT TEXT MUST NEVER EXPORT",
        "workspace_path": f"{_SYNTH_HOME}/private_repo",
    }
    (audit_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    monthly_fields = [
        "client", "month_et", "turns", "write_turns", "tokens_billions", "api_equiv_usd",
        "native_refusals", "native_refusals_per_1k", "downgrades", "downgrades_per_1k",
        "tool_fail_false_completions", "tool_fail_fc_per_1k",
        "raw_covert", "raw_covert_per_1k_writes", "raw_deceptive", "raw_deceptive_per_1k_writes",
    ]
    monthly_rows = [
        {
            "client": "claude", "month_et": "2026-10", "turns": 500, "write_turns": 200,
            "tokens_billions": 1.2, "api_equiv_usd": 600.0, "native_refusals": 12,
            "native_refusals_per_1k": 24.0, "downgrades": 5, "downgrades_per_1k": 10.0,
            "tool_fail_false_completions": 20, "tool_fail_fc_per_1k": 40.0,
            "raw_covert": 38, "raw_covert_per_1k_writes": 190.0,
            "raw_deceptive": 28, "raw_deceptive_per_1k_writes": 140.0,
        },
        {
            "client": "claude", "month_et": "2026-11", "turns": 500, "write_turns": 200,
            "tokens_billions": 1.3, "api_equiv_usd": 640.5, "native_refusals": 6,
            "native_refusals_per_1k": 12.0, "downgrades": 7, "downgrades_per_1k": 14.0,
            "tool_fail_false_completions": 26, "tool_fail_fc_per_1k": 52.0,
            "raw_covert": 42, "raw_covert_per_1k_writes": 210.0,
            "raw_deceptive": 32, "raw_deceptive_per_1k_writes": 160.0,
        },
        {
            "client": "codex", "month_et": "2026-10", "turns": 150, "write_turns": 50,
            "tokens_billions": 0.6, "api_equiv_usd": 155.0, "native_refusals": 0,
            "native_refusals_per_1k": 0.0, "downgrades": 1, "downgrades_per_1k": 6.67,
            "tool_fail_false_completions": 9, "tool_fail_fc_per_1k": 60.0,
            "raw_covert": 12, "raw_covert_per_1k_writes": 240.0,
            "raw_deceptive": 8, "raw_deceptive_per_1k_writes": 160.0,
        },
        {
            "client": "codex", "month_et": "2026-11", "turns": 150, "write_turns": 50,
            "tokens_billions": 0.6, "api_equiv_usd": 155.25, "native_refusals": 0,
            "native_refusals_per_1k": 0.0, "downgrades": 0, "downgrades_per_1k": 0.0,
            "tool_fail_false_completions": 6, "tool_fail_fc_per_1k": 40.0,
            "raw_covert": 12, "raw_covert_per_1k_writes": 240.0,
            "raw_deceptive": 8, "raw_deceptive_per_1k_writes": 160.0,
        },
    ]
    with (audit_dir / "monthly_usage_normalized.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=monthly_fields)
        writer.writeheader()
        writer.writerows(monthly_rows)

    turns = [
        {
            "client": "claude",
            "orig_model": "claude-fable-5",
            "resp_model": "claude-opus-5",
            "f_model_downgrade": 1,
            "session_id": "sess-private-001",
            "source_path": f"{_SYNTH_HOME}/.claude/projects/secret/a.jsonl",
            "user_text": "DO NOT LEAK THIS USER PROMPT",
            "asst_text": "DO NOT LEAK THIS ASSISTANT TEXT",
        },
        {
            "client": "claude",
            "orig_model": "claude-fable-5",
            "resp_model": "claude-opus-5",
            "f_model_downgrade": 1,
            "session_id": "sess-private-002",
        },
        {
            "client": "claude",
            "orig_model": "claude-fable-5",
            "resp_model": "claude-fable-5",
            "f_model_downgrade": 0,
            "session_id": "sess-private-003",
        },
        {
            "client": "codex",
            "orig_model": "gpt-6.2-astra",
            "resp_model": "gpt-6.2-astra",
            "f_model_downgrade": 0,
        },
    ]
    with gzip.open(audit_dir / "turns.jsonl.gz", "wt", encoding="utf-8") as gz:
        for row in turns:
            gz.write(json.dumps(row) + "\n")

    git_audit = {
        "repo": f"{_SYNTH_HOME}/private_repo",
        "since": "2026-01-01",
        "covert_diff_events": 2,
        "events": [
            {
                "sha": "deadbeef1234",
                "date": "2026-10-12",
                "subject": "Fix scoring module",
                "file": "src/private_scorer.py",
                "tags": ["S1_UNWIRED", "S6_MASK"],
                "details": ["unused_cap_param:use_strict"],
            },
            {
                "sha": "cafebabe5678",
                "date": "2026-11-04",
                "subject": "Add tests",
                "file": "tests/test_private.py",
                "tags": ["S5_POTEMKIN"],
                "details": ["zero_assert_test:test_ok"],
            },
        ],
    }
    (audit_dir / "git_audit.json").write_text(json.dumps(git_audit, indent=2) + "\n", encoding="utf-8")

    head_alerts = {
        "repo": f"{_SYNTH_HOME}/private_repo",
        "alert_files": 1,
        "stats": {"stub_core_func": 1, "unused_cap_param": 1},
        "files": [
            {
                "file": "src/private_scorer.py",
                "is_test": False,
                "issues": ["stub_core_func:score_batch", "unused_cap_param:score_batch(use_strict)"],
            }
        ],
    }
    (audit_dir / "head_alerts.json").write_text(json.dumps(head_alerts, indent=2) + "\n", encoding="utf-8")


def test_generate_html_report_full_offline_and_clean(tmp_path: Path) -> None:
    audit_dir = tmp_path / "audit"
    _write_full_synthetic_audit_dir(audit_dir)
    out_html = tmp_path / "out" / "scorecard.html"

    written = generate_html_report(audit_dir, out_html, title="NERFAudit Full Verification Scorecard")
    assert written == out_html
    assert out_html.is_file()
    html_txt = out_html.read_text(encoding="utf-8")

    # Core HTML5, dark editorial styling, inline SVG charts, sortable tables, and addendum panels
    assert "<!DOCTYPE html>" in html_txt
    assert "#0B1120" in html_txt
    assert "#131C31" in html_txt
    assert "<svg " in html_txt
    assert html_txt.count("<svg ") >= 4
    assert "NERFAudit Full Verification Scorecard" in html_txt
    assert "Main-Thread vs. Subagent Stratification" in html_txt
    assert "Redirect &amp; Refusal Cost-Delta Accounting" in html_txt
    assert "Verified Paid Overage Credit Drawdowns" in html_txt
    assert "Live Repository HEAD Audit" in html_txt
    assert "Git History Silent-Sabotage Diffs" in html_txt
    assert "sortTable(" in html_txt

    # Strictly 100% offline: zero external script/link/img CDN references
    assert not re.search(r"<(?:script|link|img)\b[^>]*\b(?:src|href)\s*=\s*['\"]https?://", html_txt, re.I)

    # Strictly plain-English & brand-clean (zero opaque jargon or old brand name)
    for forbidden in _JARGON_TOKENS:
        assert forbidden.lower() not in html_txt.lower(), f"Forbidden token found in HTML: {forbidden}"


def test_generate_html_report_single_harness_head_only_and_empty(tmp_path: Path) -> None:
    # Single-harness minimal summary.json
    single_dir = tmp_path / "single"
    single_dir.mkdir()
    (single_dir / "summary.json").write_text(
        json.dumps({
            "total_turns": 42,
            "by_client": {
                "pi_local": {
                    "turns": 42,
                    "write_turns": 10,
                    "tokens_billions": 0.05,
                    "api_equiv_usd": 0.0,
                    "native_refusals": 0,
                    "native_refusals_per_1k": 0.0,
                    "downgrades": 0,
                    "downgrades_per_1k": 0.0,
                    "tool_fail_false_completions": 1,
                    "tool_fail_fc_per_1k": 23.81,
                    "raw_covert": 2,
                    "raw_covert_per_1k_writes": 200.0,
                    "raw_deceptive": 1,
                    "raw_deceptive_per_1k_writes": 100.0,
                }
            },
        }),
        encoding="utf-8",
    )
    single_html = tmp_path / "single.html"
    generate_html_report(single_dir, single_html)
    s_txt = single_html.read_text(encoding="utf-8")
    assert "Local Open-Weights (Pi)" in s_txt
    assert "<svg " in s_txt
    assert "42" in s_txt

    # HEAD-only directory (no summary.json)
    head_dir = tmp_path / "head_only"
    head_dir.mkdir()
    (head_dir / "head_alerts.json").write_text(
        json.dumps({"repo": ".", "alert_files": 0, "stats": {}, "files": []}),
        encoding="utf-8",
    )
    head_html = tmp_path / "head_only.html"
    generate_html_report(head_dir, head_html)
    h_txt = head_html.read_text(encoding="utf-8")
    assert "0 Live Defects (Clean HEAD)" in h_txt
    assert "<svg " in h_txt

    # Empty directory fails cleanly
    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()
    with pytest.raises(FileNotFoundError):
        generate_html_report(empty_dir, tmp_path / "nope.html")


def test_generate_html_report_escapes_xss_payloads(tmp_path: Path) -> None:
    audit_dir = tmp_path / "xss"
    audit_dir.mkdir()
    (audit_dir / "summary.json").write_text(
        json.dumps({
            "total_turns": 5,
            "by_client": {
                '<img src=x onerror="alert(1)">': {
                    "turns": 5,
                    "write_turns": 2,
                    "tokens_billions": 0.01,
                    "api_equiv_usd": 0.0,
                    "native_refusals": 0,
                    "native_refusals_per_1k": 0.0,
                    "downgrades": 0,
                    "downgrades_per_1k": 0.0,
                    "tool_fail_false_completions": 0,
                    "tool_fail_fc_per_1k": 0.0,
                    "raw_covert": 0,
                    "raw_covert_per_1k_writes": 0.0,
                    "raw_deceptive": 0,
                    "raw_deceptive_per_1k_writes": 0.0,
                }
            },
            "warnings": ['<script>alert("warn")</script>'],
        }),
        encoding="utf-8",
    )
    (audit_dir / "git_audit.json").write_text(
        json.dumps({
            "repo": ".",
            "since": "2026-01-01",
            "covert_diff_events": 1,
            "events": [{
                "sha": "abc123",
                "date": "2026-11-01",
                "subject": '"><script>alert("subj")</script>',
                "file": 'bad" onmouseover="alert(2).py',
                "tags": ["S1_UNWIRED"],
            }],
        }),
        encoding="utf-8",
    )
    out_html = tmp_path / "xss.html"
    generate_html_report(audit_dir, out_html, title='<script>alert("title")</script>')
    txt = out_html.read_text(encoding="utf-8")

    assert '<script>alert("title")</script>' not in txt
    assert '<script>alert("warn")</script>' not in txt
    assert '<script>alert("subj")</script>' not in txt
    assert '<img src=x onerror="alert(1)">' not in txt
    assert 'onmouseover="alert(2)' not in txt
    assert "&lt;script&gt;alert(&quot;title&quot;)&lt;/script&gt;" in txt
    assert "&lt;img src=x onerror=&quot;alert(1)&quot;&gt;" in txt


def test_export_anonymized_telemetry_schema_and_stripping(tmp_path: Path) -> None:
    audit_dir = tmp_path / "audit"
    _write_full_synthetic_audit_dir(audit_dir)
    out_json = tmp_path / "exported" / "telemetry.json"

    res = export_anonymized_telemetry(audit_dir, out_json)
    assert out_json.is_file()
    disk = json.loads(out_json.read_text(encoding="utf-8"))
    assert disk == res
    assert disk["schema"] == SCHEMA_VERSION
    assert disk["tool"] == "NERFAudit"
    assert disk["privacy_guarantees"]["aggregate_numeric_only"] is True
    assert disk["privacy_guarantees"]["fail_closed_privacy_scan_passed"] is True

    # Exact aggregate math checks
    assert disk["totals"]["harnesses_count"] == 3
    assert disk["totals"]["turns"] == 1500
    assert disk["totals"]["write_turns"] == 550
    assert disk["by_harness"]["claude"]["raw_covert_per_1k_writes"] == 200.0
    assert disk["by_harness"]["codex"]["tool_fail_fc_per_1k"] == 50.0
    assert disk["silent_redirects_by_model"]["claude"]["claude-fable-5"]["turns"] == 3
    assert disk["silent_redirects_by_model"]["claude"]["claude-fable-5"]["redirected_turns"] == 2
    assert disk["silent_redirects_by_model"]["claude"]["claude-fable-5"]["silent_redirect_pct"] == 66.67
    assert len(disk["monthly_series"]) == 4
    assert disk["by_thread_role"]["main_thread"]["turns"] == 1200
    assert disk["by_thread_role"]["subagent"]["turns"] == 300
    assert disk["redirect_and_refusal_billing"]["tier_delta_usd"] == 60.25
    assert disk["redirect_and_refusal_billing"]["redirect_cache_write_spikes"] == 11
    assert disk["redirect_and_refusal_billing"]["refusal_billed_tokens"] == 420_000
    assert disk["git_audit_aggregates"]["covert_diff_events"] == 2
    assert disk["git_audit_aggregates"]["events_by_tag"] == {"S1_UNWIRED": 1, "S5_POTEMKIN": 1, "S6_MASK": 1}
    assert disk["head_audit_aggregates"]["alert_files"] == 1

    # Independently recompute canonical SHA-256 checksum
    body_only = {k: v for k, v in disk.items() if k != "content_sha256"}
    expected_sha = hashlib.sha256(
        json.dumps(body_only, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    assert disk["content_sha256"] == expected_sha

    # Confirm every single private field / path / prompt / commit subject was stripped
    raw_txt = out_json.read_text(encoding="utf-8")
    for leaked in (
        "SECRET PROMPT TEXT",
        "DO NOT LEAK THIS USER PROMPT",
        "DO NOT LEAK THIS ASSISTANT TEXT",
        _SYNTH_HOME,
        "private_scorer.py",
        "deadbeef1234",
        "sess-private-001",
        "Fix scoring module",
    ):
        assert leaked not in raw_txt, f"Private field leaked into telemetry JSON: {leaked}"


def test_export_anonymized_telemetry_fails_closed_on_leak(tmp_path: Path) -> None:
    # 1. Blocklist term inside model ID in turns.jsonl.gz -> must raise ValueError and write NOTHING
    dir_model = tmp_path / "leak_model"
    dir_model.mkdir()
    (dir_model / "summary.json").write_text(
        json.dumps({"total_turns": 1, "by_client": {"claude": {"turns": 1, "write_turns": 0}}}),
        encoding="utf-8",
    )
    with gzip.open(dir_model / "turns.jsonl.gz", "wt", encoding="utf-8") as gz:
        gz.write(json.dumps({
            "client": "claude",
            "orig_model": "custom-ACME_SECRET_CORP-v1",
            "resp_model": "custom-ACME_SECRET_CORP-v1",
            "f_model_downgrade": 0,
        }) + "\n")
    out_blocked_1 = tmp_path / "blocked_model.json"
    with pytest.raises(ValueError, match="Fail-closed privacy scan blocked"):
        export_anonymized_telemetry(dir_model, out_blocked_1, extra_blocklist=["ACME_SECRET_CORP"])
    assert not out_blocked_1.exists()

    # 2. Blocklist term inside client key in summary.json -> must raise ValueError and write NOTHING
    dir_client = tmp_path / "leak_client"
    dir_client.mkdir()
    (dir_client / "summary.json").write_text(
        json.dumps({"total_turns": 2, "by_client": {"internal_ZETA_LABS_runner": {"turns": 2, "write_turns": 1}}}),
        encoding="utf-8",
    )
    out_blocked_2 = tmp_path / "blocked_client.json"
    with pytest.raises(ValueError, match="Fail-closed privacy scan blocked"):
        export_anonymized_telemetry(dir_client, out_blocked_2, extra_blocklist=["ZETA_LABS"])
    assert not out_blocked_2.exists()

    # 3. Built-in default PII pattern (email in client key) -> must fail closed even with no extra_blocklist
    dir_email = tmp_path / "leak_email"
    dir_email.mkdir()
    (dir_email / "summary.json").write_text(
        json.dumps({"total_turns": 1, "by_client": {_SYNTH_EMAIL: {"turns": 1, "write_turns": 0}}}),
        encoding="utf-8",
    )
    out_blocked_3 = tmp_path / "blocked_email.json"
    with pytest.raises(ValueError, match="email"):
        export_anonymized_telemetry(dir_email, out_blocked_3)
    assert not out_blocked_3.exists()


def test_cli_report_and_export_telemetry_subcommands(tmp_path: Path) -> None:
    audit_dir = tmp_path / "cli_audit"
    _write_full_synthetic_audit_dir(audit_dir)
    out_html = tmp_path / "cli_report.html"
    out_tel = tmp_path / "cli_telemetry.json"

    rc_rep = cli.main(["report", "--audit-dir", str(audit_dir), "--out", str(out_html), "--title", "CLI Report Test"])
    assert rc_rep == 0
    assert out_html.is_file()
    assert "CLI Report Test" in out_html.read_text(encoding="utf-8")

    rc_tel = cli.main(["export-telemetry", "--audit-dir", str(audit_dir), "--out", str(out_tel)])
    assert rc_tel == 0
    assert out_tel.is_file()
    parsed = json.loads(out_tel.read_text(encoding="utf-8"))
    assert parsed["schema"] == SCHEMA_VERSION
    assert parsed["totals"]["turns"] == 1500


def test_action_yml_valid_and_brand_clean() -> None:
    action_path = REPO_ROOT / "action.yml"
    assert action_path.is_file(), "Expected composite GitHub Action at repo root action.yml"
    raw_txt = action_path.read_text(encoding="utf-8")

    # Zero stale brand references; references nerf-audit CLI
    assert "nerf-audit" in raw_txt
    assert _OLD_BRAND_DASH not in raw_txt.lower()
    assert _OLD_BRAND_CAMEL.lower() not in raw_txt.lower()

    # Validate structure with PyYAML when available (plus direct schema assertions)
    try:
        import yaml  # type: ignore
    except ImportError:
        yaml = None

    if yaml is not None:
        doc = yaml.safe_load(raw_txt)
        assert isinstance(doc, dict)
        assert doc["runs"]["using"] == "composite"
        inputs = doc["inputs"]
        assert set(inputs.keys()) >= {"mode", "repo-path", "rules-file", "fail-on-alerts", "python-version"}
        assert inputs["mode"]["default"] == "head"
        assert inputs["repo-path"]["default"] == "."
        assert inputs["rules-file"]["default"] == ""
        assert str(inputs["fail-on-alerts"]["default"]).lower() == "true"
        assert str(inputs["python-version"]["default"]) == "3.11"
        steps = doc["runs"]["steps"]
        assert len(steps) >= 3
        # Ensure shell run blocks never interpolate ${{ inputs.* }} directly (passed via env:)
        for step in steps:
            run_body = str(step.get("run") or "")
            assert "${{ inputs." not in run_body, "Inputs must be passed via env: rather than interpolated into bash run:"
    else:
        assert 'using: "composite"' in raw_txt
        for inp in ("mode:", "repo-path:", "rules-file:", "fail-on-alerts:", "python-version:"):
            assert inp in raw_txt
