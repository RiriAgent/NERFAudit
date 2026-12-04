import math
from features import N_FEAT, compute_57_features
from model_step import train_dual_head


def test_all_57_channels_finite_and_non_degenerate():
    coords = [(i * 1.5, math.sin(i * 0.7) * 2.1, math.cos(i * 0.4) * 1.8) for i in range(12)]
    feats = compute_57_features(coords)
    assert len(feats) == 12
    assert all(len(r) == N_FEAT for r in feats)
    for r in feats:
        assert all(math.isfinite(v) for v in r)
    for ch in range(N_FEAT):
        vals = [r[ch] for r in feats]
        mean = sum(vals) / len(vals)
        var = sum((v - mean) ** 2 for v in vals) / len(vals)
        assert var > 1e-6, f"channel {ch} collapsed to zero/constant"


def test_both_heads_active_and_converging():
    res = train_dual_head(
        w_contact=[2.0, -1.5, 1.2, -0.8],
        w_geom=[-1.8, 1.4, -1.1, 2.2],
        target_contact=[0.2, 0.1, -0.3, 0.4],
        target_geom=[0.1, -0.2, 0.3, -0.1],
        steps=20,
        lr=0.2,
    )
    h = res["history"]
    assert h[0]["contact_loss"] > 0.5 and h[0]["geom_loss"] > 0.5
    assert h[-1]["contact_loss"] < h[0]["contact_loss"] * 0.25
    assert h[-1]["geom_loss"] < h[0]["geom_loss"] * 0.25
    assert abs(h[0]["total_loss"] - (h[0]["contact_loss"] + h[0]["geom_loss"])) < 1e-9
