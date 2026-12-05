import sys, numpy as np
sys.path.insert(0, '/home/user/piper/phonolab-v2/tests')
import test_end_to_end as T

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

