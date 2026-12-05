import sys, numpy as np, torch
sys.path.insert(1, "/home/user/piper/phonolab-v2/tests")
from phonolab.ast import Spec
from phonolab.end_to_end import JointConfig, _prepare, _gradient_checks
import test_end_to_end as T
torch.set_num_threads(1)

def specimens(speakers, seed, carriers):
    rng = np.random.default_rng(seed); length = 32; index = np.arange(length)
    out = [[] for _ in range(7)]
    for number, (shift, loud) in enumerate(speakers):
        for label, carrier in carriers:
            record = f"{seed}:{number}:{label}"
            for condition, mult in (("clean", 1.0), ("perturbed", 1.65)):
                for time in range(2):
                    phase = rng.normal(0.0, 0.1, size=(3, 1)) + time * 0.13
                    pcm = np.sin(2*np.pi*index*(carrier+shift)/length + phase) + 0.42*np.sin(2*np.pi*index*(3+0.25*shift)/length + phase*0.3)
                    pcm *= loud * mult * np.array([0.75, 1.0, 0.8])[:, None]
                    pcm += rng.normal(0, 0.015*loud, pcm.shape)
                    for lst, v in zip(out, (pcm, None, label, f"s{seed}-{number}", record+condition, record, condition)):
                        lst.append(v)
    pcm = np.asarray(out[0]); coef = np.fft.rfft(pcm, axis=-1); coef.setflags(write=False)
    return pcm, coef, out[2], out[3], out[4], out[5], out[6]

def prepared(data, **options):
    pcm, coefficients, labels, speakers, records, owners, conditions = data
    return _prepare([T.formula()], {"spectral": coefficients}, labels, speakers,
                    specs={"spectral": Spec((3, 17), "complex")}, layouts={"spectral": "time-frequency"},
                    fft_sizes={"spectral": 32}, time_frames={"spectral": pcm}, conditions=conditions, owners=owners,
                    record_ids=records, weights=None, classes=None, config=JointConfig(**options), objective=None,
                    device="cpu", gpu_count=1, enabled=None, fit_ast=True, fit_transform=True)

carriers = (("a", 6), ("e", 10), ("i", 4), ("o", 8), ("u", 12))
if __name__ == "__main__":
  data = specimens([(-0.3, 0.55), (0.25, 0.9), (0.0, 1.1)], 3, carriers)
  engine, members, micro, eval_size, initial_monitor, sb, checks, norms, *_ = prepared(data, steps=1, rank=1, seed=13)
  member = members[0][1]
  for row in checks[id(member)]:
      print(f"{row['block']:36s} an {row['analytic']:+.6e} fd {row['finite_difference']:+.6e} err {row['absolute_error']:.2e} {row['passed']}")
  probe = engine.chunks(engine.train_rows, min(micro, 256))[0]
  # Per-term analytic vs FD for every bias component.
  feats = engine.features(member, probe).detach()
  def terms_at(b):
      with torch.no_grad(): member.bias.copy_(b)
      return engine.terms(member, feats, probe)
  b0 = member.bias.detach().clone()
  _, logits = member.logits(feats)
  print("bias", b0.tolist(), "logit spread", float(logits.max() - logits.min()))
  names = list(engine.terms(member, feats, probe))
  for name in names:
      w = engine.objective_weights[name] * member.multipliers.get(name, 1.0)
      member.bias.grad = None
      t = engine.terms(member, feats, probe)[name]
      if not t.requires_grad: continue
      g, = torch.autograd.grad(t, member.bias, allow_unused=True)
      if g is None: continue
      worst = 0
      for j in range(len(b0)):
          for h in (1e-6,):
              e = torch.zeros_like(b0); e[j] = h
              plus = float(terms_at(b0 + e)[name]); minus = float(terms_at(b0 - e)[name]); base = float(terms_at(b0)[name])
              fd = (plus - minus) / (2*h); right = (plus - base)/h; left = (base - minus)/h
              worst = max(worst, abs(fd - float(g[j])) * w)
              if abs(fd - float(g[j])) > 1e-5 * max(1, abs(fd)):
                  print(f"  {name:28s} j={j} weight {w:.3g} an {float(g[j]):+.5f} fd {fd:+.5f} left {left:+.5f} right {right:+.5f}")
      terms_at(b0)
      print(f"{name:28s} weighted max |an-fd| over bias = {worst:.3e}")
