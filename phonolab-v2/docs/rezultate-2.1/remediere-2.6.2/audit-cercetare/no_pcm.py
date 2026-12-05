import sys; sys.path.insert(0, sys.argv[1]); sys.path.insert(0, sys.argv[1] + "/tests")
from test_end_to_end import specimens, formula
from phonolab.ast import Spec
from phonolab.end_to_end import JointConfig, fit_joint
pcm, coefficients, labels, speakers, records, owners, conditions = specimens([(-0.4, 0.55), (0.3, 0.95), (0.0, 1.15)], 10)
try:
    out = fit_joint(formula(), {"spectral": coefficients}, labels, speakers, specs={"spectral": Spec((3, 17), "complex")},
                    layouts={"spectral": "time-frequency"}, conditions=conditions, owners=owners, record_ids=records,
                    config=JointConfig(steps=5, rank=1, gradient_check=True))
    print("ok", out.diagnostics["gradient_verification"])
except Exception as e:
    print("ERROR", type(e).__name__, e)
