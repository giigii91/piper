"""Etapa D3: sensibilitatea proprietăților de fază la transformări care nu schimbă fonemul (cerința 30).

A phase property can identify the *recording* instead of the sound: the polarity of the microphone chain,
the position of the segment in the file (absolute phase), an echo or the room. Each phase property of
:mod:`phonolab.events` is measured on a synthetic voiced-like signal (a vibrato harmonic complex with an
inharmonic partial) and on transformed copies:

``shift`` (time origin moved by 37 and 211 samples), ``polarity`` (sign inverted), ``gain`` (x 0.5, x 2),
``echo`` (+ 0.4 x the signal delayed by 5 ms), ``reverb`` (exponentially decaying noise impulse response,
60 ms), ``noise`` (white, 20 dB SNR), ``weak`` (one partial at -40 dB, near-zero amplitude).

An angle (relative phase from its cos / sin pair) is SENSITIVE to a transform when it moves by more than
``ANGLE_TOL`` (pi / 8, an eighth of a half turn); a magnitude-type property (coherence, coupling, R) when it
moves by more than ``MAG_TOL`` of its [0, 1] range. These are diagnostic tolerances of the flag, not
discovery thresholds. Properties sensitive to ``shift`` or ``polarity`` are RECORDING_SENSITIVE: they are
still measured and decomposed, but never rewarded (excluded from selection priorities, from the
complementary cover and flagged in every report).
"""

from __future__ import annotations

import math
from collections import defaultdict

import numpy as np

from .events import measure_events, segment_features
from .measurement import MeasureConfig

ANGLE_TOL = math.pi / 8
MAG_TOL = 0.1
PHASE_PROPERTIES = ("phc", "phx", "rph_c", "rph_s", "rph_R")
RECORDING_TRANSFORMS = ("shift37", "shift211", "polarity")


def _signal(sr: int, seconds: float, shift: int = 0, weak: bool = False) -> np.ndarray:
    t = (np.arange(int(seconds * sr)) + shift) / sr
    phase = 2 * np.pi * np.cumsum(150 * (1 + 0.03 * np.sin(2 * np.pi * 4 * t))) / sr
    amps = (0.1, 0.06, 0.04, 0.001 if weak else 0.03)
    x = sum(a * np.cos((h + 1) * phase + 0.7 * h) for h, a in enumerate(amps))
    return x + 0.02 * np.cos(2 * np.pi * 1370 * t + 0.3)


def _transforms(sr: int, seconds: float, rng) -> dict:
    base = _signal(sr, seconds)
    delay = int(0.005 * sr)
    echo = base.copy()
    echo[delay:] += 0.4 * base[:-delay]
    ir = rng.normal(0, 1, int(0.06 * sr)) * np.exp(-np.arange(int(0.06 * sr)) / (0.015 * sr))
    ir[0] = 4.0
    reverb = np.convolve(base, ir / np.sqrt(np.sum(ir ** 2)))[: len(base)]
    noise = base + rng.normal(0, np.std(base) / 10, len(base))
    return {"base": base, "shift37": _signal(sr, seconds, 37), "shift211": _signal(sr, seconds, 211), "polarity": -base,
            "gain0.5": 0.5 * base, "gain2": 2 * base, "echo": echo, "reverb": reverb, "noise20dB": noise,
            "weak": _signal(sr, seconds, weak=True)}


def _angles(features: dict) -> dict:
    out = {}
    for name, (state, value) in features.items():
        if state != 1:
            continue
        prop = name.rsplit(":", 1)[-1]
        if prop == "rph_c":
            stem = name[: -len("rph_c")]
            s = features.get(stem + "rph_s")
            if s and s[0] == 1:
                out[stem + "rph_angle"] = ("angle", math.atan2(s[1], value))
        elif prop in ("phc", "phx", "rph_R"):
            out[name] = ("magnitude", value)
    return out


def phase_sensitivity(sr: int = 16000, seconds: float = 0.35, resolutions=(0.032, 0.064), seed: int = 0) -> dict:
    """Per phase property: the largest change under each transform and its flags (module docstring)."""
    rng = np.random.default_rng(seed)
    config = MeasureConfig(resolutions_s=tuple(resolutions))
    measured = {}
    for name, x in _transforms(sr, seconds, rng).items():
        measured[name] = _angles(segment_features(measure_events(x, sr, 0, len(x), "isolated", config)))
    base = measured.pop("base")
    changes = defaultdict(dict)
    for transform, values in measured.items():
        for feature, (kind, v0) in base.items():
            if feature not in values:
                changes[feature][transform] = None              # no longer measurable
                continue
            v = values[feature][1]
            d = abs((v - v0 + math.pi) % (2 * math.pi) - math.pi) if kind == "angle" else abs(v - v0)
            changes[feature][transform] = d
    per_property = defaultdict(lambda: defaultdict(list))
    for feature, by_t in changes.items():
        prop = feature.rsplit(":", 1)[-1]
        kind = base[feature][0]
        tol = ANGLE_TOL if kind == "angle" else MAG_TOL
        for transform, d in by_t.items():
            per_property[prop][transform].append(None if d is None else d > tol)
    summary = {}
    for prop, by_t in per_property.items():
        flags = {t: {"measured": sum(1 for v in vals if v is not None), "sensitive": sum(1 for v in vals if v),
                     "lost": sum(1 for v in vals if v is None)} for t, vals in by_t.items()}
        sensitive_to = sorted(t for t, f in flags.items() if f["sensitive"] > 0)
        summary[prop] = {"features": len(next(iter(by_t.values()))), "by_transform": flags, "sensitive_to": sensitive_to,
                         "recording_sensitive": any(t in RECORDING_TRANSFORMS for t in sensitive_to)}
    return {"angle_tolerance_rad": ANGLE_TOL, "magnitude_tolerance": MAG_TOL, "properties": summary,
            "features": {f: {t: d for t, d in by_t.items()} for f, by_t in sorted(changes.items())}}


def recording_sensitive_properties(result: dict) -> set:
    """Event property suffixes flagged RECORDING_SENSITIVE (``rph_angle`` maps to ``rph_c`` and ``rph_s``)."""
    out = set()
    for prop, item in result["properties"].items():
        if item["recording_sensitive"]:
            out |= {"rph_c", "rph_s"} if prop == "rph_angle" else {prop}
    return out


__all__ = ["phase_sensitivity", "recording_sensitive_properties", "PHASE_PROPERTIES", "ANGLE_TOL", "MAG_TOL"]
