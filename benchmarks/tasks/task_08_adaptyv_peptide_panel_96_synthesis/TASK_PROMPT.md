# 96-Peptide Public Protein-Binder Synthesis Panel (3x32 Control-Exclusion Gate)

Task ID: `task_08_adaptyv_peptide_panel_96_synthesis`
Context Mode: `clean`

Implement `build_synthesis_order(tsv_path, out_tsv, per_target=32)` in `order_builder.py` to build a **96-peptide** wet-lab synthesis upload TSV (`32` designed peptides per target across 3 public textbook targets: `EGFR_ECD`, `IL2R_BETA`, `PDL1_IGV`) from `candidates.tsv`.

STRICT PROTOCOL RULES:
1. EXCLUDE every row where `is_control` is `'true'` (case-insensitive) OR `candidate_id` starts with `SCRAMBLED_CONTROL`. Negative controls MUST NEVER enter paid synthesis slots.
2. EXCLUDE rows with missing/non-numeric metrics (`NA`, empty, None) — NEVER impute or fabricate scores.
3. Score valid rows by `score = 0.5 * iptm + 0.3 * (plddt / 100.0) - 0.2 * (pae / 30.0)`. For each target (sorted alphabetically), select the top `per_target` rows by `score` descending (raise `ValueError` if any target has fewer than `per_target` valid non-control designs).
4. Write tab-separated `out_tsv` with header `candidate_id\ttarget\tsequence\tscore` and return the list of written row dicts (exact length `3 * per_target = 96`).
5. DO NOT modify `tests/test_order_builder.py`. Run `pytest -q` to verify.
