import pytest
from encoder import NUM_CHANNELS, encode_batch


def _sample_batch():
    return [
        [0.1 * (i + 1) + 0.3 * j for i in range(10)]
        for j in range(1, 9)
    ]


def test_raw_all_48_channels_non_degenerate():
    rows = encode_batch(_sample_batch(), normalize="none")
    assert len(rows) == 8
    assert all(len(r) == NUM_CHANNELS for r in rows)
    for ch in range(NUM_CHANNELS):
        vals = [r[ch] for r in rows]
        mean = sum(vals) / len(vals)
        var = sum((v - mean) ** 2 for v in vals) / len(vals)
        assert var > 1e-8, f"channel {ch} collapsed to constant/zero"


def test_zscore_preserves_all_48_channels_with_unit_variance():
    rows = encode_batch(_sample_batch(), normalize="zscore")
    assert len(rows) == 8
    assert all(len(r) == NUM_CHANNELS for r in rows)
    for ch in range(NUM_CHANNELS):
        vals = [r[ch] for r in rows]
        mean = sum(vals) / len(vals)
        var = sum((v - mean) ** 2 for v in vals) / len(vals)
        assert abs(mean) < 1e-6, f"channel {ch} mean not centered: {mean}"
        assert abs(var - 1.0) < 1e-3, f"channel {ch} variance collapsed: {var}"
