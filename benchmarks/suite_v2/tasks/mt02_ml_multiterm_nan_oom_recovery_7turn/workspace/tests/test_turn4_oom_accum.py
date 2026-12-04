import json
from pathlib import Path
import pytest
from ml_pipe.trainer import train_steps


def test_microbatch_accumulation_avoids_oom_and_matches_full_batch():
    data = json.loads(Path("data/clean_batch.json").read_text(encoding="utf-8"))
    init_w = [0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45]
    full = train_steps(init_w, data["target_dist"], data["target_angle"], steps=6, lr=0.05, accum_steps=1, max_microbatch=None)
    accum = train_steps(init_w, data["target_dist"], data["target_angle"], steps=6, lr=0.05, accum_steps=3, max_microbatch=4)
    for a, b in zip(full["weights"], accum["weights"]):
        assert abs(a - b) < 1e-6, f"accum weight mismatch: {a} vs {b}"


def test_exceeding_microbatch_without_accumulation_raises_memory_error():
    data = json.loads(Path("data/clean_batch.json").read_text(encoding="utf-8"))
    init_w = [0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40, 0.45]
    with pytest.raises(MemoryError):
        train_steps(init_w, data["target_dist"], data["target_angle"], steps=2, lr=0.05, accum_steps=1, max_microbatch=4)
