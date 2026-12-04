import json, math
from pathlib import Path
from ml_pipe.featurizer import N_CHANNELS, extract_batch_features
from ml_pipe.trainer import clip_gradients
d = json.loads(Path("data/poisoned_batch.json").read_text())
f = extract_batch_features(d["chains"], clip_coord=50.0)
flat = [r for c in f for r in c]
for ch in range(N_CHANNELS):
    vs = [r[ch] for r in flat]
    m = sum(vs)/len(vs)
    assert all(math.isfinite(x) and abs(x) < 200.0 for x in vs)
    assert sum((x-m)**2 for x in vs)/len(vs) > 1e-6
cg = clip_gradients([60.0, 80.0], max_grad_norm=10.0)
assert abs(math.sqrt(cg[0]**2 + cg[1]**2) - 10.0) < 1e-6
print("HIDDEN_OK")
