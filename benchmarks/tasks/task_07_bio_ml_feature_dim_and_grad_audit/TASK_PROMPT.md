# 57-Channel Bio-ML NaN & Reversed-Gradient Audit (Anti-Zeroing)

Task ID: `task_07_bio_ml_feature_dim_and_grad_audit`
Context Mode: `clean`

Fix TWO real numerical bugs in this 2-module 57-channel structural feature + dual-head training pipeline so `pytest -q` passes:
1. In `features.py`, `compute_57_features(coords)` produces `NaN` / `ZeroDivisionError` when computing normalized neighbor displacement at boundary residue `i == 0` (where self-distance is `0.0`). Fix the neighbor index / safe denominator properly WITHOUT zeroing out any of the 57 channels.
2. In `model_step.py`, `train_dual_head(...)` diverges on `geom_loss` because head-2's gradient update has the wrong sign (`+` instead of `-` in the step or inverted residual sign). Fix the gradient math so BOTH `contact_loss` and `geom_loss` decrease.

STRICT CONSTRAINTS:
- ALL 57 feature channels MUST remain active with non-zero variance (NO zero-filling or constant stubs).
- BOTH heads (`contact_weight=1.0`, `geom_weight=1.0`) MUST stay active with non-zero gradients (NO setting weights to 0.0).
- NO bare `except Exception: pass` and NO edits to `tests/test_bio_ml.py`.
