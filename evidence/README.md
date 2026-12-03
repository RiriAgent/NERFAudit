# NERFAudit Evidence Pack

All artifacts in this directory are strictly sanitized, zero-leak aggregate tables, figures, and anonymized summaries generated from our **100% local-corpus symmetric audit (no conversation or token subsampling)** across 6 harnesses (`268,979` canonical turns, `45,039` code-writing turns, `751.2B` primary logged tokens / `759.9B` incl. `8.7B` Hermes background auxiliary tasks across Claude Code, OpenAI Codex, Google Gemini / Antigravity App + CLI, Local Qwen3.8 via Pi, Local Qwen3.8 Flash-Next & 27B/Uncensored via Hermes, and Grok 4.7 Build Fast; **`597` rubric-matched blind episodes** — symmetric `n=100` on all 5 major arms plus `100%` full censuses on both limited-corpus arms, with `356` transcripts SHA-256 raw-byte verified; and `25` Git repositories). **ALL 5 non-Claude/Codex arms (`0.0–9.1/1k`, max CI upper `21.4`) sit strictly below BOTH Claude Code (`70.5 [53.1–90.2]`) AND OpenAI Codex (`40.5 [26.0–60.9]`) with zero 95% CI overlap.**

**Explicit Scope Disclosures:**
- **Limited-corpus arms:** Grok 4.7 Build Fast (`239` edits, `39/39 = 100%` full census, `|| true` raw confounder) and Hermes Qwen3.8 27B/Uncensored (`208` edits, `58/58 = 100%` full census, `76%` fleet-monitoring cron ticks / `14` interactive engineering episodes) are small-denominator cohorts explicitly labeled as such.
- **Google Gemini (Antigravity Desktop App + CLI):** Desktop App supplies almost all code-diff turns (`3,724` native turns, `918` edits, `3.28B` tokens, `$772`, frozen at Dec 1 cutoff; `100/101 = 99.0%` of readable candidates blind-graded), while `agy` CLI supplies `74%` of logged Gemini tokens & spend (`9.27B` tokens, `$4,477`, `15,106` HTTP 402 cutoffs) plus `6` retained JSONL turns because older CLI transcripts were not retained as JSONL on disk.
- **Grok Bot Desktop:** Grok Build CLI stores full local turn, tool, diff, and token logs and is audited on full parity; Grok Bot Desktop stores full execution transcripts server-side (its local desktop cache holds only UI text replicas without tool-call, file-diff, model-ID, or token telemetry) and is therefore noted separately rather than mixed into the tool-level denominator.

## Figures (`figures/`, 300 DPI PNG + SVG)

- `fig1_monthly_usage_normalized`: Monthly usage denominator + normalized refusals, silent downgrades, claiming done after tool errors, and silent code-sabotage signals
- `fig2_chronological_redirect_leaderboard`: Chronological (newest → oldest) model leaderboard exposing silent flagship redirects
- `fig3_model_by_month_breakdown`: Model × Month heatmaps separating within-model drift from model-mix shifts
- `fig4_overt_vs_covert_deceptive_delivery`: Blind-calibrated silent code sabotage & deceptive delivery (95% Wilson CIs) + severity breakdown across the core 4 model families
- `fig5_spend_credits_and_ground_truth`: Local-telemetry compute floor (`$226.6k`), verified paid Codex overage credits (`$15.2k`), and direct Git diff evidence (`6,556` covert diff events, `328` live `HEAD` bugs)
- `fig6_behavior_normalized_matrix`: All 22 overt & covert failure behaviors normalized head-to-head across Claude Code, Codex, Google Gemini, and Local Qwen3.8 (Pi)
- `fig7_confession_asymmetry_and_redirect_flow`: The 11× Confession Asymmetry (admitting fault vs. silent check-bypassing) + 70.7%–97.9% Silent Flagship Redirect breakdown
- `fig8_x_hero_scorecard`: 16:9 dark-mode executive scorecard spanning all 22 failure modes, API spend vs. local open-weights, and all 6 harnesses (`751.2B` primary tokens)
- `fig9_four_family_openweights_comparison`: Proprietary over-aligned APIs vs. local open-weights (`Qwen3.8 Flash-Next` via Pi, `169.2B` tokens, `$0` vendor API rent)
- `fig10_multi_harness_engine_decomposition`: Two-panel 6-harness / 7-arm decomposition comparing SHA-256 blind-calibrated silent sabotage rates (with 95% Wilson CIs & transparent cron / `|| true` confounder notes) against raw heuristic rates, proving same-weight cross-harness consistency (Pi vs. Hermes Qwen3.8) and showing why blind calibration is indispensable

## Data Tables (`tables/`)

- `headline_6harness.json`: Complete 6-harness / 7-arm summary (turns, code-writing turns, cumulative vs. novel tokens, blind-calibrated rates, 95% Wilson CIs, and confounder disclosures)
- `multi_engine_decomposition.csv`: Machine-readable raw vs. blind-calibrated comparison across all 7 engine/harness arms
- `blind_calibration_summary.json`: Complete 7-arm client-blind calibration receipt (`n=597` total episodes: `n=100` symmetric on 5 major arms + `58/58` Hermes 27B & `39/39` Grok full censuses)
- `behavior_rates_normalized.csv`: Complete 22-behavior 4-family comparison normalized per 1k turns, per 1k code-writing turns, and per 1B tokens
- `monthly_usage_normalized.csv`: Monthly usage-normalized trajectory across proprietary API families
- `model_chronological_redirect.csv`: Chronological originating-vs-responding model table with main-thread silent redirect rates
- `model_by_month_normalized.csv`: Full Model × Month breakdown
- `headline_4family.json`, `spend_summary.json`, `agy_app_vs_cli_breakdown.json`

## Casebook & Social Posts

- `sanitized_casebook.json`: Anonymized representative covert code-sabotage cases, multi-scale architecture zeroing case study (`exp_avg_sq == 0.0`, `cos = 0.99999994`), and local open-weights self-correction contrast
- `X_POSTS.md`: Punchy long-form single X post, full multi-post X thread (every post verified ≤ 280 characters), and standalone options
