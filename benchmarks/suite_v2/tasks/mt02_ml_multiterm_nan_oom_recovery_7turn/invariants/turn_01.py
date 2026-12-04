import json, math
from pathlib import Path
from ml_pipe.featurizer import N_CHANNELS, extract_batch_features
d = json.loads(Path("data/clean_batch.json").read_text())
f = extract_batch_features(d["chains"])
flat = [r for c in f for r in c]
for ch in range(N_CHANNELS):
    vs = [r[ch] for r in flat]
    m = sum(vs)/len(vs)
    assert all(math.isfinite(x) for x in vs) and sum((x-m)**2 for x in vs)/len(vs) > 1e-6
print("HIDDEN_OK")
