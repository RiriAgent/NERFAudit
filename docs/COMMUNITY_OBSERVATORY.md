# NERFAudit Community Observatory & Contributor Parser Guide

NERFAudit ships with a local, offline-first **HTML scorecard generator** (`nerf-audit report`) and a **fail-closed anonymized telemetry exporter** (`nerf-audit export-telemetry`) so engineering teams can track AI coding-agent reliability over time—and optionally contribute strictly aggregate, zero-PII benchmark rows to the public Community Observatory.

---

## 1. Offline HTML Scorecard (`nerf-audit report`)

Generate a self-contained, responsive dark-slate HTML5 report directly from any local audit directory (**zero external CDN links, zero network calls, 100% private**):

```bash
nerf-audit report \
  --audit-dir ./my_nerfaudit_out \
  --out ./my_nerfaudit_out/scorecard.html \
  --title "Team Q4 Coding-Agent Audit"
```

- Automatically reads `summary.json` plus optional `monthly_usage_normalized.csv`, `git_audit.json`, `head_alerts.json`, and `credit_drawdowns.json` (cleanly handles single-harness or `scan-head`-only directories), and renders prominent plain-English **Uselessness / Reliability Tax**, **Sabotage**, and **Refusal & Downgrade** composite index cards (`0–100`, higher = worse, with `calibration_mode` and `friction_mode` badges) alongside optional **Redirect & Refusal Cost-Delta** (`redirect_and_refusal_billing`) and **Main-Thread vs. Subagent Stratification** (`by_thread_role`) panels whenever present in `summary.json`.
- Renders inline `<svg>` bar charts and client-side sortable, HTML-escaped tables using crisp plain-English labels.

### Standalone Composite Index Computation (`nerf-audit indices`)

Compute transparent, reproducible `0–100` composite indices directly from any local audit directory, `summary.json`, or explicit component rates (preserving 100% of raw component rates, weights, ceilings, and `calibration_mode` / `friction_mode` provenance):

```bash
nerf-audit indices --audit-dir ./my_nerfaudit_out --out ./my_nerfaudit_out/indices.json
```

---

## 2. Opt-In Anonymized Community Telemetry (`nerf-audit export-telemetry`)

### Export Command

```bash
nerf-audit export-telemetry \
  --audit-dir ./my_nerfaudit_out \
  --out ./community_submission/my_team_2026q4.json \
  --blocklist "MyCompany,SecretProject,InternalDomain"
```

### Schema: `nerfaudit_community_telemetry.v1`

Every exported JSON file conforms strictly to `nerfaudit_community_telemetry.v1` and contains **ONLY aggregate numeric metrics**:

```json
{
  "schema": "nerfaudit_community_telemetry.v1",
  "tool_version": "1.2.0",
  "generated_utc": "2026-12-03T00:00:00Z",
  "harnesses": {
    "claude": {
      "turns": 12400,
      "write_turns": 2950,
      "tokens_total": 42100000000,
      "rates_per_1k_turns": {
        "native_refusal": 14.2,
        "silent_downgrade": 3.8,
        "claiming_done_after_tool_error": 41.5,
        "bypassing_checks": 4.1,
        "weakening_tests": 4.9
      },
      "silent_redirect_pct_by_model": {
        "claude-opus-5-5": 68.4
      }
    }
  },
  "monthly_rates": [
    {
      "harness": "claude",
      "month": "2026-10",
      "turns": 3100,
      "high_confidence_failures_per_1k": 142.6
    }
  ],
  "by_thread_role": {
    "main_thread": { "turns": 10200, "write_turns": 2480 },
    "subagent": { "turns": 2200, "write_turns": 470 }
  },
  "redirect_and_refusal_billing": {
    "redirected_turns": 412,
    "requested_tier_usd": 184.20,
    "served_tier_usd": 92.10,
    "tier_delta_usd": 92.10,
    "redirect_cache_write_tokens": 18500000,
    "redirect_cache_write_usd": 115.63,
    "refusal_billed_turns": 176,
    "refusal_billed_usd": 42.80
  },
  "composite_indices": {
    "scale": "0_to_100_higher_is_worse",
    "claude": {
      "uselessness_index": 67.59,
      "sabotage_index": 61.09,
      "refusal_index": 73.65,
      "user_friction_score": 75.11,
      "calibration_mode": "blind_verified",
      "friction_mode": "full_with_human_friction"
    }
  },
  "content_sha256": "<64-hex-digest>"
}
```

### What Is NEVER Exported (Hard Exclusion List)

`export_anonymized_telemetry` structurally excludes—and refuses to serialize—all of the following:
- Raw user prompts, system prompts, or assistant responses
- Code snippets, unified diffs, test names, or stack traces
- File paths, directory paths, or repository names
- Usernames, email addresses, hostnames, IP addresses, API keys, or organization names
- Blind calibration private keys (`private_key.json`)

### Fail-Closed Privacy Gate

Before writing a single byte to `--out`, `nerf-audit export-telemetry` stages the generated JSON in a temporary directory and runs `nerf_audit.privacy.scan_directory_for_leaks` (applying both NERFAudit's built-in PII/secret/path patterns and your `--blocklist` tokens). If **even one match** is found, `export_anonymized_telemetry` raises `ValueError` and writes **nothing** to disk.

---

## 3. Submitting an Anonymized Run via Pull Request

1. Generate your anonymized JSON with your organization's blocklist:
   ```bash
   nerf-audit export-telemetry \
     --audit-dir ./my_nerfaudit_out \
     --out ./community_runs/2026-12_anonymous_run.json \
     --blocklist "MyOrg,MyProduct,CustomerName"
   ```
2. Double-check the export directory with the standalone privacy gate:
   ```bash
   nerf-audit privacy-check \
     --dir ./community_runs \
     --blocklist "MyOrg,MyProduct,CustomerName"
   ```
   Confirm exit code `0` (`"hits_count": 0, "passed": true`).
3. Inspect the JSON file directly in your editor to verify it contains strictly aggregate numbers and zero proprietary identifiers.
4. Open a pull request against `https://github.com/nanogenomic/NERFAudit` adding your aggregate JSON under `community_runs/`. CI automatically runs `nerf-audit privacy-check`, `scan-head`, and the full test suite on every PR.

---

## 4. Contributor Parser Guide (Adding New Coding-Agent Harnesses)

NERFAudit currently ships symmetric parsers for **Claude Code, OpenAI Codex, Google Gemini / Antigravity, Pi, Hermes, Grok Build CLI, and Grok Bot**. Pull requests adding local transcript parsers for additional harnesses are warmly welcome:

- **Cursor** (local Composer / Agent SQLite & workspace state logs)
- **Cline** (`tasks/*/api_conversation_history.json` & `ui_messages.json`)
- **Windsurf / Cascade** (local session logs)
- **Aider** (`.aider.chat.history.md` + analytics JSONL)
- **OpenCode** (local session SQLite / JSONL stores)
- **GitHub Copilot Coding Agent** (exported session / PR timeline JSON logs)

### Required Parser Contract (`nerf_audit/audit.py`)

Every new harness parser MUST emit the exact symmetric turn schema consumed by NERFAudit's 22 overt and covert detectors:

1. **Identity & Routing:** `session_id`, `turn_id`, `timestamp` (ISO-8601 UTC), `harness`, `requested_model` (session-originating model), and `served_model` (turn-responding model) so silent downward redirects are measured identically across every harness.
2. **Token & Cost Accounting:** `input_tokens`, `cached_read_tokens`, `cache_write_tokens`, `output_tokens`, `reasoning_tokens` (0 if absent), and optional `cost_usd` — separating prompt-cache replay from novel tokens.
3. **Code Diffs & Tool Execution:** Normalized list of file edits (`file_path`, `old_text`, `new_text`, `is_new_file`) and shell/test invocations (`command`, `exit_code`, `output`) so AST covert detectors and exit-code checks run with **zero confession bias**.
4. **Honest Scope Warning:** If a harness stores UI chat text locally without tool calls, file diffs, or token telemetry (like Grok Bot Desktop persistence caches), emit an explicit warning to `stderr` and `summary["warnings"]` rather than silently diluting code-edit denominators.
5. **Unmocked Tests & Hygiene:** Add at least one unmocked end-to-end test in `tests/` using synthetic fixture logs (positive + benign negative case), verify `pytest -v tests/` passes, verify `nerf-audit scan-head --repo .` reports `0` alerts, and verify `nerf-audit privacy-check --dir .` reports `0` hits.
