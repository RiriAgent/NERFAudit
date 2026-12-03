# Contributing & Running Your Own NERFAudit Run

NERFAudit is designed so any engineering team, ML lab, or independent developer can audit their own local coding-agent logs and Git repositories—and optionally share anonymized aggregate metrics to build a broader cross-organization benchmark.

## 1. Run Locally on Your Own Logs & Repos

```bash
git clone https://github.com/nanogenomic/NERFAudit.git
cd NERFAudit
pip install -e ".[dev]"

# Verify all unmocked detector tests pass
pytest -v tests/test_detectors.py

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

# Render instant ready-to-share scorecard & monthly charts of your own logs
nerf-audit plot --audit-dir ./my_nerfaudit_out --out ./my_nerfaudit_out/charts

# Audit your own Git repository history and live working-tree HEAD
nerf-audit scan-git --repo /path/to/your/repo --since 2025-12-01 --out ./my_nerfaudit_out/git_audit.json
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

## 3. Fail-Closed Privacy Check Before Sharing Anything

**Never commit raw transcripts, `private_key.json`, API keys, internal paths, customer names, or proprietary code.** Before opening a PR or sharing summary tables publicly, run the built-in fail-closed privacy gate with your own organization/project blocklist:

```bash
nerf-audit privacy-check \
  --dir ./my_public_submission \
  --blocklist "MyCompany,MySecretProject,CustomerName"
```

Exit code `0` confirms zero hits.

## 4. Submitting Detectors, Parsers, or Anonymized Runs

Pull requests are welcome for:
- Additional transcript parsers (e.g., Cursor, Windsurf, Cline, Aider, OpenCode) using the exact same symmetric turn schema
- New AST silent-sabotage detectors for TypeScript, Rust, Go, or C++ (must include both positive and negative regression unit tests in `tests/`)
- Anonymized aggregate audit tables (`summary.json` + `monthly_usage_normalized.csv`) passing `nerf-audit privacy-check`
