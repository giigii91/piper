"""Known-truth synthetic signals for the stage-C UNRESOLVED study."""
import numpy as np

SR = 16000


def tone(f, t, a=0.3, phase=0.0):
    return a * np.cos(2 * np.pi * f * t + phase)


def chirp(f0, f1, t0, t1, n, a=0.3):
    t = np.arange(n) / SR
    out = np.zeros(n)
    inside = (t >= t0) & (t < t1)
    tau = t[inside] - t0
    rate = (f1 - f0) / (t1 - t0)
    out[inside] = a * np.cos(2 * np.pi * (f0 * tau + 0.5 * rate * tau ** 2))
    return out


def gated(f, t0, t1, n, a=0.3, ramp=0.005):
    t = np.arange(n) / SR
    env = np.clip(np.minimum(t - t0, t1 - t) / ramp, 0, 1)
    return a * env * np.cos(2 * np.pi * f * t)


def signals(duration=0.6):
    n = int(duration * SR)
    t = np.arange(n) / SR
    out = {}
    out["stationary"] = tone(1000, t)
    out["glide_slow"] = chirp(800, 1600, 0.0, duration, n)                 # 1333 Hz/s
    out["glide_fast"] = chirp(1000, 2500, 0.0, duration, n)                # 2500 Hz/s
    out["glide_vfast"] = chirp(500, 4500, 0.0, duration, n)                # 6667 Hz/s
    phase = 2 * np.pi * 1200 * t + (80 / 6.0) * np.sin(2 * np.pi * 6.0 * t)
    out["vibrato"] = 0.3 * np.cos(phase)                                    # 1200 +-80 Hz, 6 Hz
    phase = 2 * np.pi * (1500 * t + 0.5 * 3000 * t ** 2 - (3000 / 3) * t ** 3 / duration)
    out["glide_nonlinear"] = 0.3 * np.cos(phase)
    out["am"] = 0.3 * (1 + 0.8 * np.cos(2 * np.pi * 20 * t)) * np.cos(2 * np.pi * 1000 * t)
    out["two_close_30"] = tone(1000, t) + tone(1030, t, 0.25)
    out["two_close_80"] = tone(1000, t) + tone(1080, t, 0.25)
    out["two_close_150"] = tone(1000, t) + tone(1150, t, 0.25)
    out["successive"] = gated(1000, 0.0, 0.28, n) + gated(1060, 0.32, duration, n)
    out["crossing"] = chirp(800, 1400, 0, duration, n) + chirp(1400, 800, 0, duration, n, 0.25)
    jump = np.where(t < 0.3, 0.0, np.pi / 2)
    out["phase_jump"] = 0.3 * np.cos(2 * np.pi * 1000 * t + jump)
    return out


def extra(duration=0.6):
    n = int(duration * SR)
    t = np.arange(n) / SR
    return {"beat_equal_60": tone(1000, t) + tone(1060, t)}
