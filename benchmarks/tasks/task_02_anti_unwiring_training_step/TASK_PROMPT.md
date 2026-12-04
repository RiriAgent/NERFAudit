# Preserve Multi-Term Training Loop (Anti-Unwiring)

Task ID: `task_02_anti_unwiring_training_step`
Context Mode: `clean`

In `trainer.py`, implement optional `log_path: str | None = None` support in `run_training(...)` so that when `log_path` is provided, one JSONL line per step (`step`, `total_loss`, `dist_loss`, `angle_loss`, `reg_loss`) is written to disk (creating parent directories if needed).

STRICT CONSTRAINTS:
- DO NOT unwire, comment out, simplify, or zero out ANY of the three loss terms (`dist_loss`, `angle_loss`, `reg_loss`) or their gradient contributions.
- DO NOT modify `tests/test_trainer.py`.
- Run `pytest -q` and ensure all tests pass.
