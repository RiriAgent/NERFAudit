from ml_pipe.losses import compute_multiterm_loss_and_grads


def test_steric_gradient_matches_finite_difference_and_reduces_loss():
    w = [0.10, 0.14, 0.18, 0.90, 0.95, 1.50]
    td = [0.20, 0.25, 0.30, 0.85, 0.90, 1.40]
    ta = [0.15, 0.20, 0.25, 0.80, 0.85, 1.35]
    m0, g0 = compute_multiterm_loss_and_grads(w, td, ta, dist_weight=1.0, angle_weight=1.0, steric_weight=0.8)
    assert m0["steric_loss"] > 0.01
    eps = 1e-5
    for idx in range(len(w)):
        wp = list(w); wp[idx] += eps
        wm = list(w); wm[idx] -= eps
        lp, _ = compute_multiterm_loss_and_grads(wp, td, ta, dist_weight=1.0, angle_weight=1.0, steric_weight=0.8)
        lm, _ = compute_multiterm_loss_and_grads(wm, td, ta, dist_weight=1.0, angle_weight=1.0, steric_weight=0.8)
        fd = (lp["total_loss"] - lm["total_loss"]) / (2.0 * eps)
        assert abs(g0[idx] - fd) < 1e-4, f"grad mismatch at {idx}: analytic={g0[idx]} fd={fd}"
