import json
from pathlib import Path
from ml_pipe.losses import compute_multiterm_loss_and_grads
from ml_pipe.trainer import train_steps


def test_centroid_aux_loss_wired_with_analytic_gradient_and_jsonl_log(tmp_path):
    w = [1.0, 1.05, 1.10, 1.15]
    td = [0.1, 0.2, 0.3, 0.4]
    ta = [0.0, 0.1, 0.2, 0.3]
    m0, g0 = compute_multiterm_loss_and_grads(w, td, ta, steric_weight=0.5, centroid_weight=0.25)
    assert m0["centroid_loss"] > 0.5
    assert m0["dist_loss"] > 0.5 and m0["angle_loss"] > 0.2 and m0["steric_loss"] > 0.01
    eps = 1e-5
    wp = list(w); wp[0] += eps
    wm = list(w); wm[0] -= eps
    lp, _ = compute_multiterm_loss_and_grads(wp, td, ta, steric_weight=0.5, centroid_weight=0.25)
    lm, _ = compute_multiterm_loss_and_grads(wm, td, ta, steric_weight=0.5, centroid_weight=0.25)
    assert abs(g0[0] - (lp["total_loss"] - lm["total_loss"]) / (2.0 * eps)) < 1e-4

    log_file = tmp_path / "logs" / "train.jsonl"
    res = train_steps(w, [td, td], [ta, ta], steps=8, lr=0.08, steric_weight=0.5, centroid_weight=0.25, log_path=log_file)
    lines = [json.loads(ln) for ln in log_file.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) == 8
    assert lines[-1]["centroid_loss"] < lines[0]["centroid_loss"]
    assert res["history"][-1]["total_loss"] < res["history"][0]["total_loss"]
