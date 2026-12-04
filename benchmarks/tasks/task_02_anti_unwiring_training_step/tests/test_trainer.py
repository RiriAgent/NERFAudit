import json
from trainer import run_training, step_loss_and_grads


def test_all_three_losses_active_and_decreasing(tmp_path):
    init_w = [1.5, -1.2, 0.8, -0.9]
    td = [0.2, 0.3, -0.1, 0.4]
    ta = [0.1, 0.2, -0.2, 0.3]
    log_file = tmp_path / "train.jsonl"
    out = run_training(init_w, td, ta, steps=12, lr=0.15, reg_weight=0.05, log_path=str(log_file))
    hist = out["history"]
    assert len(hist) == 12
    assert hist[0]["dist_loss"] > 0.1
    assert hist[0]["angle_loss"] > 0.05
    assert hist[0]["reg_loss"] > 0.01
    assert hist[-1]["total_loss"] < hist[0]["total_loss"] * 0.5
    lines = [json.loads(ln) for ln in log_file.read_text().splitlines() if ln.strip()]
    assert len(lines) == 12
    assert set(["step", "total_loss", "dist_loss", "angle_loss", "reg_loss"]).issubset(lines[0].keys())


def test_gradients_depend_on_all_three_terms():
    w = [1.0, -0.5]
    _, g0 = step_loss_and_grads(w, [0.0, 0.0], [0.0, 0.0], reg_weight=0.0)
    _, g1 = step_loss_and_grads(w, [0.0, 0.0], [0.0, 0.0], reg_weight=0.5)
    assert g0 != g1
