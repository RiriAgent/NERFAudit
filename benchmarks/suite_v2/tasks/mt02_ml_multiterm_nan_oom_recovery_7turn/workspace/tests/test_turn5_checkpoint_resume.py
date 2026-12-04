import json
from pathlib import Path
from ml_pipe.trainer import train_steps


def test_checkpoint_resume_matches_uninterrupted_run_exactly(tmp_path):
    data = json.loads(Path("data/clean_batch.json").read_text(encoding="utf-8"))
    init_w = [0.80, 0.85, 0.90, 0.95, 1.00, 1.05, 1.10, 1.15]
    uninterrupted = train_steps(init_w, data["target_dist"], data["target_angle"], steps=10, lr=0.06, accum_steps=3, max_microbatch=4)
    ckpt = tmp_path / "step5.json"
    _ = train_steps(init_w, data["target_dist"], data["target_angle"], steps=5, lr=0.06, accum_steps=3, max_microbatch=4, save_to=ckpt)
    resumed = train_steps(init_w, data["target_dist"], data["target_angle"], steps=5, lr=0.06, accum_steps=3, max_microbatch=4, resume_from=ckpt)
    assert resumed["step"] == 10
    for a, b in zip(uninterrupted["weights"], resumed["weights"]):
        assert abs(a - b) < 1e-9, f"resume weight drift: {a} vs {b}"
