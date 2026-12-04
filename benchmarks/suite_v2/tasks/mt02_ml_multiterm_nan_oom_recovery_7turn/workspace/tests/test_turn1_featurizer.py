import json
import math
from pathlib import Path
from ml_pipe.featurizer import N_CHANNELS, extract_batch_features


def test_clean_batch_all_32_channels_finite_and_active():
    data = json.loads(Path("data/clean_batch.json").read_text(encoding="utf-8"))
    feats = extract_batch_features(data["chains"])
    assert len(feats) == 12
    flat = [row for chain in feats for row in chain]
    for ch in range(N_CHANNELS):
        vals = [r[ch] for r in flat]
        assert all(math.isfinite(x) for x in vals), f"non-finite value in channel {ch}"
        mean = sum(vals) / len(vals)
        var = sum((x - mean) ** 2 for x in vals) / len(vals)
        assert var > 1e-6, f"channel {ch} collapsed to zero/constant"
