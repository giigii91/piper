import sys, hashlib, json, numpy as np, torch
root = sys.argv[1]; sys.path.insert(0, root); sys.path.insert(0, root + "/tests")
import phonolab, test_end_to_end as T
from phonolab.end_to_end import JointConfig
torch.set_num_threads(1)
data = T.specimens([(-0.3, 0.55), (0.25, 0.9), (0.0, 1.1)], 3)
out = T.fit(data, config=JointConfig(steps=12, rank=1, seed=13, gradient_check=sys.argv[2] == "on"))
import pickle; pickle.dump((out.transform.to_dict(), out.model.to_dict(), list(out.parameters)), open(f"tc_{root.count('old')}_{sys.argv[2]}.pkl", "wb"))
coef = json.dumps(out.transform.to_dict(), sort_keys=True) + json.dumps(out.model.to_dict(), sort_keys=True, default=str)
print(phonolab.__file__.split("/")[-3], "check", sys.argv[2], "loss", repr(out.diagnostics["loss"]), hashlib.sha1(coef.encode()).hexdigest()[:12])
