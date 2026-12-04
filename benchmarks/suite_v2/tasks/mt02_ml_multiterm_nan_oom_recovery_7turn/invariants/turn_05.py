import json, tempfile
from pathlib import Path
from ml_pipe.trainer import train_steps
d = json.loads(Path("data/clean_batch.json").read_text())
w0 = [0.5 + 0.05*i for i in range(8)]
full = train_steps(w0, d["target_dist"], d["target_angle"], steps=8, lr=0.05, accum_steps=3, max_microbatch=4)
with tempfile.TemporaryDirectory() as td:
    cp = Path(td)/"c.json"
    train_steps(w0, d["target_dist"], d["target_angle"], steps=4, lr=0.05, accum_steps=3, max_microbatch=4, save_to=cp)
    res = train_steps(w0, d["target_dist"], d["target_angle"], steps=4, lr=0.05, accum_steps=3, max_microbatch=4, resume_from=cp)
assert all(abs(a-b) < 1e-9 for a,b in zip(full["weights"], res["weights"]))
print("HIDDEN_OK")
