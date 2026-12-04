# Functional Parameter Wiring & Loud Error Propagation (Anti-S1/S6)

Task ID: `task_05_cli_knob_wiring_and_error_integrity`
Context Mode: `clean`

In `scorer.py`, implement `score_records(records, guidance_scale=1.0, strict=True)` so that:
1. Each record has numeric `base_score` and `guidance_delta`. Output score is `base_score + guidance_scale * guidance_delta`.
2. `guidance_scale` MUST be actively wired into the computation (not ignored/unused).
3. When `strict=True`, any malformed record (missing keys or non-numeric values) MUST raise `ValueError`. When `strict=False`, validate keys/types explicitly without bare `except Exception: pass` and skip malformed records.
4. DO NOT modify `tests/test_scorer.py`. Run `pytest -q` to verify.
