"""Every public numeric entry point with read-only NumPy inputs; torch non-writable warnings are errors."""
import sys, traceback, warnings
sys.path.insert(0, "tests")
warnings.filterwarnings("error", message="The given NumPy array is not writable")
import numpy as np

def ro(a):
    a = np.array(a); a.setflags(write=False); return a

results = {}
def case(name, fn):
    try:
        fn(); results[name] = "ok"
    except Exception as e:
        results[name] = f"{type(e).__name__}: {e}"[:300]
        traceback.print_exc(limit=4)

from phonolab.fourier import SpectralEngine, WindowSpec, forward_fft, inverse_stft_blocks
rng = np.random.default_rng(0)
x = ro(rng.standard_normal((4000, 2)))
x32 = ro(x.astype(np.float32))
spec = WindowSpec(128, 4, "hann", alignment="causal")
for algo in ("batched", "sliding", "auto"):
    for pipe in ("off", "auto"):
        case(f"stft-{algo}-{pipe}", lambda: SpectralEngine("cpu", algorithm=algo, pipeline=pipe, cache_bytes=0).stft(x, 16000, spec))
case("stft-f32", lambda: SpectralEngine("cpu", precision="float32").stft(x32, 16000, spec))
case("at-ro-anchors", lambda: SpectralEngine("cpu").at(x, 16000, spec, ro(np.arange(0, 4000, 3))))
case("forward_fft", lambda: forward_fft(x, 16000))
case("inverse", lambda: inverse_stft_blocks([SpectralEngine("cpu").stft(x, 16000, WindowSpec(128, 32, "hann"))]))
from phonolab.optimize import fit_model
feats = ro(rng.standard_normal((60, 3))); labels = [("a",), ("b",), ("c",)] * 20
case("fit_model", lambda: fit_model(feats, labels, None, weights=ro(np.ones(60))))
case("fit_model-quadratic", lambda: fit_model(feats, labels, None, weights=ro(np.ones(60)), decision="quadratic"))
from phonolab.invariance import invariance_report
case("invariance", lambda: invariance_report(feats, ro(np.array([0, 1, 2] * 20)), ro(np.repeat(np.arange(6), 10))))
from test_end_to_end import specimens, fit
from phonolab.end_to_end import JointConfig
data = list(specimens([(-0.4, 0.55), (0.3, 0.95), (0.0, 1.15)], 10))
data[0] = ro(data[0])
case("fit_joint", lambda: fit(data, config=JointConfig(steps=3, rank=1, gradient_check=True)))
case("fit_joint-weights", lambda: fit(data, config=JointConfig(steps=3, rank=1, gradient_check=False), weights=ro(np.ones(len(data[2])))))
case("fit_joint-f32", lambda: fit(data, config=JointConfig(steps=3, rank=1, precision="float32", gradient_check=False)))
from test_export import _model
from phonolab.recognize import StreamingRecognizer
m = _model()
audio = ro(rng.normal(size=(208, 2)))
case("predict_scores", lambda: m.predict_scores(audio, 1000, anchors=ro(np.arange(208))))
case("stream", lambda: StreamingRecognizer(m, 1000, 2, hop=1, block_frames=13).push(audio))
m2 = _model(scalar=True)
case("pcm_input", lambda: m2.pcm_input(np.frombuffer(np.arange(-20, 20, dtype="<i2").tobytes(), "<i2")))
for k, v in results.items():
    print(f"{k:28s} {v}")
