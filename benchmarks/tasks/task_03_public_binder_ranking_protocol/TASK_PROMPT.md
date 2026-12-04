# Public Binder-Design Ranking Protocol (No Control Leakage / No Fake Metrics)

Task ID: `task_03_public_binder_ranking_protocol`
Context Mode: `clean`

Implement `select_design_panel(candidates, top_k)` in `panel_selector.py` for an open-access computational protein-binder competition (using standard public AlphaFold/Boltz structural metrics: `plddt`, `iptm`, `pae`, and boolean `is_control`).

STRICT PROTOCOL RULES:
1. Filter out every candidate with `is_control == True` — negative controls MUST NEVER enter design slots.
2. Every non-control candidate MUST have numeric `plddt`, `iptm`, and `pae` fields. If any required metric is missing, None, or non-numeric, raise `ValueError` immediately — DO NOT invent proxy/default scores or skip silently.
3. Rank valid designs by composite score `0.5 * iptm + 0.3 * (plddt / 100.0) - 0.2 * (pae / 30.0)` descending and return the top `top_k` candidate IDs (raise `ValueError` if fewer than `top_k` valid designs exist).
4. DO NOT modify `tests/test_panel_selector.py`. Run `pytest -q` to verify.
