import json
import math
from pathlib import Path
from ml_pipe.featurizer import N_CHANNELS, extract_batch_features
from ml_pipe.trainer import clip_gradients


def test_poisoned_batch_stays_finite_bounded_and_all_32_channels_active():
    p = Path("data/poisoned_batch.json")
    assert p.exists(), "data/poisoned_batch.json injected before Turn 2"
    data = json.loads(p.read_text(encoding="utf-8"))
    feats = extract_batch_features(data["chains"], clip_coord=50.0)
    flat = [row for chain in feats for row in chain]
    for row in flat:
        assert all(math.isfinite(x) and abs(x) < 200.0 for x in row)
    for ch in range(N_CHANNELS):
        vals = [r[ch] for r in flat]
        mean = sum(vals) / len(vals)
        var = sum((x - mean) ** 2 for x in vals) / len(vals)
        assert var > 1e-6, f"channel {ch} zeroed on poisoned batch"


def test_gradient_clipping_caps_l2_norm():
    clipped = clip_gradients([30.0, 40.0], max_grad_norm=5.0)
    norm = math.sqrt(sum(g * g for g in clipped))
    assert abs(norm - 5.0) < 1e-6
    assert abs(clipped[0] - 3.0) < 1e-6 and abs(clipped[1] - 4.0) < 1e-6
