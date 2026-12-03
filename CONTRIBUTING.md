# Contributing & Running Your Own NERFAudit Run

NERFAudit is designed so any engineering team, ML lab, or independent developer can audit their own local coding-agent logs, block silent sabotage in real time with zero-token guardrails, and optionally share anonymized aggregate metrics to build a broader cross-organization benchmark.

See also:
- [`docs/REALTIME_GUARDRAILS_SPEC.md`](docs/REALTIME_GUARDRAILS_SPEC.md) — 6-layer zero-token AST, ledger, runtime-probe, and CI guardrail specification
- [`docs/COMMUNITY_OBSERVATORY.md`](docs/COMMUNITY_OBSERVATORY.md) — `nerfaudit_community_telemetry.v1` schema, PR instructions, and contributor parser contract

## 1. Run Locally on Your Own Logs & Repos

```bash
git clone https://github.com/nanogenomic/NERFAudit.git
cd NERFAudit
pip install -e ".[dev]"

# Verify all unmocked detector, guardrail, probe, report, and community tests pass
pytest -v tests/

# Run the 60-second synthetic quickstart demo
python3 examples/quickstart_demo.py

# Audit your own local agent transcripts (Claude Code, Codex, Antigravity/Gemini, Pi, Hermes, Grok, Grok Bot)
nerf-audit audit \
  --claude ~/.claude/projects \
  --codex ~/.codex/sessions \
  --agy ~/.gemini/antigravity/brain \
  --pi ~/.pi/agent/sessions \
  --hermes ~/.hermes \
  --grok ~/.grok/sessions \
  --grok-bot /path/to/grok_bot_exports \
  --out ./my_nerfaudit_out

# Render an offline self-contained dark-mode HTML scorecard + PNG/SVG charts
nerf-audit report --audit-dir ./my_nerfaudit_out --out ./my_nerfaudit_out/scorecard.html
nerf-audit plot --audit-dir ./my_nerfaudit_out --out ./my_nerfaudit_out/charts

# Audit your own Git repository history, staged diff, and live working-tree HEAD
nerf-audit scan-git --repo /path/to/your/repo --since 2025-12-01 --out ./my_nerfaudit_out/git_audit.json
nerf-audit scan-staged --repo /path/to/your/repo
nerf-audit scan-head --repo /path/to/your/repo --out ./my_nerfaudit_out/head_alerts.json
```

## 2. Generate a Client-Blind Calibration Packet

Raw automated detectors are high-recall screeners. Before comparing model families publicly, strip client/model/path metadata and blind-grade a stratified sample with a neutral judge:

```bash
nerf-audit blind-pack \
  --turns ./my_nerfaudit_out/turns.jsonl.gz \
  --sample-per-client 50 \
  --out-blind ./my_nerfaudit_out/blind_packet.jsonl \
  --out-key ./my_nerfaudit_out/private_key.json
```

Keep `private_key.json` local, blind-grade `blind_packet.jsonl` against the documentary evidence rubric, then compute calibrated rates and 95% confidence intervals via `nerf-audit calibrate`.

## 3. Export Fail-Closed Anonymized Telemetry Before Sharing

**Never commit raw transcripts, `private_key.json`, API keys, internal paths, customer names, or proprietary code.** Use the built-in fail-closed exporter (`nerfaudit_community_telemetry.v1`), which strips all prose/paths and runs `privacy-check` automatically before writing:

```bash
nerf-audit export-telemetry \
  --audit-dir ./my_nerfaudit_out \
  --out ./my_public_submission/team_run.json \
  --blocklist "MyCompany,MySecretProject,CustomerName"

nerf-audit privacy-check \
  --dir ./my_public_submission \
  --blocklist "MyCompany,MySecretProject,CustomerName"
```

Exit code `0` confirms zero hits.

## 4. Submitting Detectors, Parsers, or Anonymized Runs

Pull requests are welcome for:
- Additional transcript parsers (e.g., **Cursor, Cline, Windsurf, Aider, OpenCode, GitHub Copilot**) implementing the symmetric turn schema in [`docs/COMMUNITY_OBSERVATORY.md`](docs/COMMUNITY_OBSERVATORY.md)
- New AST silent-sabotage detectors or runtime probes for Python, TypeScript, Rust, Go, or C++ (must include unmocked positive and negative regression unit tests in `tests/`)
- Anonymized aggregate telemetry files (`nerfaudit_community_telemetry.v1`) passing `nerf-audit privacy-check`
