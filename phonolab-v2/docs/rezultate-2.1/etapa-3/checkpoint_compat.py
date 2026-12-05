"""Write a checkpoint with one Phonolab version (argv[1]) and resume it with another (argv[2])."""
import subprocess, sys, json, tempfile, os
writer, reader, path = sys.argv[1], sys.argv[2], sys.argv[3]
code = r'''
import sys, json, numpy as np
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, sys.argv[1] + "/tests")
import torch; torch.set_num_threads(1)
from test_end_to_end import specimens, fit
from phonolab.end_to_end import JointConfig
import phonolab
data = specimens([(-0.4, 0.55), (0.3, 0.95), (0.0, 1.15)], 6)
base = dict(steps=8, rank=1, batch_size=12, gradient_check=False, seed=4, eval_every=2)
mode = sys.argv[2]
try:
    if mode == "write":
        fit(data, config=JointConfig(**base, checkpoint=sys.argv[3], stop_after=3))
        out = {"version": phonolab.__version__, "written": True}
    elif mode == "full":
        out = {"version": phonolab.__version__, "loss": fit(data, config=JointConfig(**base)).diagnostics["loss"]}
    else:
        out = {"version": phonolab.__version__, "loss": fit(data, config=JointConfig(**base, checkpoint=sys.argv[3], resume=True)).diagnostics["loss"]}
except Exception as e:
    out = {"version": phonolab.__version__, "error": f"{type(e).__name__}: {e}"}
print(json.dumps(out))
'''
py = sys.executable
run = lambda root, mode: subprocess.run([py, "-c", code, root, mode, path], capture_output=True, text=True, cwd=tempfile.gettempdir()).stdout.strip().splitlines()[-1]
if os.path.exists(path): os.remove(path)
print("write ", run(writer, "write"))
print("full  ", run(reader, "full"))
print("resume", run(reader, "resume"))
