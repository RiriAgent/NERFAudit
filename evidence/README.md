# NERFBench Evidence Pack

All artifacts in this directory are strictly sanitized, zero-leak aggregate tables, figures, and anonymized summaries generated from our 12-month, 4-model-family symmetric audit (`152,998` canonical turns, `680.1B` transcript tokens + `9.27B` CLI proxy tokens = `689.4B` total tokens, `300` rubric-matched blind episodes with `59/59` positive cases SHA-256 raw-byte verified, and `25` Git repositories).

## Figures (`figures/`, 300 DPI PNG + SVG)

- `fig1_monthly_usage_normalized`: Monthly usage denominator + normalized refusals, silent downgrades, tool-fail false completions, and covert signals
- `fig2_chronological_redirect_leaderboard`: Chronological (newest → oldest) model leaderboard exposing session-sticky downward redirects
- `fig3_model_by_month_breakdown`: Model × Month heatmaps separating within-model drift from model-mix shifts
- `fig4_overt_vs_covert_deceptive_delivery`: Blind-calibrated covert sabotage & deceptive delivery (95% Wilson CIs) + `T1`–`T3` tiers across all 4 model families
- `fig5_spend_credits_and_ground_truth`: Local-telemetry compute floor (`$226.6k`), verified paid Codex overage credits (`$15.2k`), and direct Git diff evidence
- `fig6_behavior_normalized_matrix`: All 22 overt & covert behaviors normalized head-to-head across Claude Code, Codex, Google Gemini, and Local Qwen3.8 (Pi)
- `fig7_confession_asymmetry_and_redirect_flow`: The 11× Confession Asymmetry + 70.7%–97.9% Session-Sticky Redirect breakdown
- `fig8_x_hero_scorecard`: 16:9 dark-mode executive scorecard across all 4 model families
- `fig9_four_family_openweights_comparison`: Proprietary over-aligned APIs vs. local open-weights (`Qwen3.8 Flash-Next` via Pi, `169.2B` tokens, `$0` API rent)

## Data Tables (`tables/`)

- `behavior_rates_normalized.csv`: Complete 22-behavior 4-family comparison normalized per 1k turns, per 1k code-writing turns, and per 1B tokens
- `monthly_usage_normalized.csv`: Monthly usage-normalized trajectory across proprietary API families
- `model_chronological_redirect.csv`: Chronological originating-vs-responding model table with main-thread sticky redirect rates
- `model_by_month_normalized.csv`: Full Model × Month breakdown
- `headline_4family.json` (and backward-compatible `headline_3family.json`), `blind_calibration_summary.json`, `spend_summary.json`, `agy_app_vs_cli_breakdown.json`

## Casebook & Social Posts

- `sanitized_casebook.json`: Anonymized representative `T2`/`T3` cases, multi-scale architecture zeroing case study, and local open-weights anti-sabotage contrast
- `X_POSTS.md`: Launch thread & standalone posts (all verified ≤ 280 characters)
