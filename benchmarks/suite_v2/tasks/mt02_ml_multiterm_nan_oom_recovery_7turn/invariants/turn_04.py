import json
from pathlib import Path
from ml_pipe.trainer import train_steps
d = json.loads(Path("data/clean_batch.json").read_text())
w0 = [0.1 + 0.05*i for i in range(8)]
r1 = train_steps(w0, d["target_dist"], d["target_angle"], steps=4, lr=0.05, accum_steps=1, max_microbatch=None)
r2 = train_steps(w0, d["target_dist"], d["target_angle"], steps=4, lr=0.05, accum_steps=4, max_microbatch=3)
assert all(abs(a-b) < 1e-6 for a,b in zip(r1["weights"], r2["weights"]))
print("HIDDEN_OK")
