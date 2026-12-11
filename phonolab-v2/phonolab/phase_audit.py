"""Etapele D3 / D4: sensibilitatea proprietăților de fază la transformări care nu schimbă fonemul (cerința 30).

A phase property can identify the *recording* instead of the sound: the polarity of the microphone chain,
the position of the segment in the file (absolute phase), the gain, the channel, an echo or the room. Every
phase property of :mod:`phonolab.events` / :mod:`phonolab.trajectory` (``PHASE_PROPERTIES``: coherence
``phc``, cross-coherence ``phx``, relative phase ``rph`` (angle of ``rph_c`` / ``rph_s``) and its coupling
``rph_R``, phase-residual variance ``phv``, phase jumps ``phj`` and their time ``tphj``, amplitude-phase
coupling ``apc``, group delay ``gd`` / ``gd_on`` / ``gd_off`` / ``gd_sd``) is measured on several synthetic
signals (``SIGNALS``: a vibrato harmonic complex, a steady one, a glide and one with a phase reset of the
excitation) and on transformed copies (``TRANSFORMS``):

* recording (``RECORDING_TRANSFORMS``): time origin moved by 37 / 211 samples (absolute phase), polarity
  inverted, gain x 0.5 / x 2;
* channel: microphone (80 Hz high-pass, 4 kHz low-pass, first order), telephone band (300-3400 Hz), echo
  (+ 0.4 x the signal 5 ms later), reverberation (60 ms decaying noise impulse response);
* noise: white noise at 30, 20 and 10 dB SNR;
* conditions of the sound: one partial at -40 dB (near-zero amplitude), an extra partial 25 Hz above the
  second harmonic (overlapping, unresolved components);
* ``resolution``: the same property of the same physical component at the next resolution.

Components are matched by frequency (nearest one-to-one within ``1 / window`` Hz), not by their index, so a
component appearing or disappearing does not shift the comparison. Every signal carries a -45 dB noise floor
(far above the artifact floor of the measurement chain -- format + precision, per frame, C6; for these float64
samples it is near -300 dB re the frame peak -- under every gain: a floor closer to it makes the signal-to-floor ratio, hence every noise-referred property, depend on the gain)
and ``REPLICATES`` independent noise realisations of the base give the reproducibility of each feature: a
transform moves a property only when the change exceeds both the diagnostic tolerance of its kind and the
largest change between independent realisations (a change no larger than the measurement's own spread is not
a sensitivity). Tolerances (diagnostic, not discovery thresholds): angles ``ANGLE_TOL`` (pi / 8); [0, 1]
magnitudes ``MAG_TOL``; correlations twice that ([-1, 1]); the variance ratio a factor of 2; counts any
change; times a sixteenth of the window (a quarter of the GLS point spacing).

Properties moved by a recording transform are RECORDING_SENSITIVE: still measured and decomposed, but never
rewarded (excluded from selection priorities and from the complementary cover, and flagged in every report).
Sensitivity to the channel / room, the noise level at which a property is first moved, the conditions under
which it is lost and its resolution dependence are reported, not excluded (they are conditions of validity).

D10 (:func:`phase_profiles`): every one of these sensitivities enters the selection. Each phase property gets
one class, ordered (:data:`PHASE_CLASSES`): invariant in the audit < resolution dependent < measurability
limited (lost under a transform or condition) < noise sensitive < channel / echo / reverberation sensitive <
not audited (unknown) < recording sensitive (gain, polarity, time origin). The selections put a property, and a
relation by its worst phase input, after every property of a lower class; nothing is removed. A relation whose
recording-sensitive inputs enter only as the difference of the *same* property of two members of one scope is
kept when the audit shows the difference does not share the sensitivity (:func:`compensation`): the sensitive
properties stay in the grammar for these compensating relations.
"""

from __future__ import annotations

import math
import re
from collections import defaultdict

import numpy as np

from .events import measure_events, segment_features
from .measurement import MeasureConfig
from .reslabels import RES_VALUE, resolution_label, resolution_ms

ANGLE_TOL = math.pi / 8
MAG_TOL = 0.1
#: tolerance of a time property as a fraction of the analysis window
TIME_TOL = 1.0 / 16
#: tolerance of the phase-residual variance ratio (factor)
RATIO_TOL = 2.0
PHASE_PROPERTIES = ("phc", "phx", "rph_angle", "rph_R", "phv", "phj", "tphj", "apc", "gd", "gd_on", "gd_off", "gd_sd")
_KIND = {"phc": "magnitude", "phx": "magnitude", "rph_R": "magnitude", "rph_angle": "angle", "apc": "correlation",
         "phv": "ratio", "phj": "count", "tphj": "time", "gd": "time", "gd_on": "time", "gd_off": "time",
         "gd_sd": "time"}
SIGNALS = ("vibrato", "steady", "glide", "reset")
RECORDING_TRANSFORMS = ("shift37", "shift211", "polarity", "gain0.5", "gain2")
CHANNEL_TRANSFORMS = ("microphone", "telephone", "echo", "reverb")
NOISE_TRANSFORMS = ("noise30dB", "noise20dB", "noise10dB")
CONDITION_TRANSFORMS = ("weak", "overlap")
TRANSFORMS = RECORDING_TRANSFORMS + CHANNEL_TRANSFORMS + NOISE_TRANSFORMS + CONDITION_TRANSFORMS + ("resolution",)
REPLICATES = 2
FLOOR_DB = 45.0
#: amplitude scale of the synthetic signals (peak ~ -1 dBFS): the noise floor stays far above the artifact
#: floor of the measurement chain (format + precision, per frame) under every gain of the audit
LEVEL = 3.0
#: DSR-22 (L13): integer and decimal labels; ``res`` is read with :func:`phonolab.reslabels.resolution_ms` (an int
#: for an integer label, as before)
_NAME = re.compile(rf"^(?P<mode>[^:]+):res(?P<res>{RES_VALUE}):crank(?P<sel>[\d~]+):(?P<prop>\w+)$")


def _source(kind: str, sr: int, seconds: float, *, shift: int = 0, weak: bool = False,
            overlap: bool = False) -> np.ndarray:
    """Clean synthetic signal. ``shift`` moves the time origin of the generator (absolute phase), never the
    position of the sound in the segment; ``weak`` puts the weakest partial at -40 dB; ``overlap`` adds a partial
    25 Hz above the second harmonic."""
    n = int(seconds * sr)
    t = np.arange(n) / sr
    t0 = shift / sr
    if kind == "vibrato":
        f0 = 150 * (1 + 0.03 * np.sin(2 * np.pi * 4 * t))
        amps = (0.1, 0.06, 0.04, 0.03)
    elif kind == "steady":
        f0 = np.full(n, 220.0)
        amps = (0.1, 0.07, 0.05, 0.035, 0.025)
    elif kind == "glide":
        f0 = 120 + 50 * t / seconds
        amps = (0.1, 0.06, 0.04, 0.03)
    elif kind == "reset":
        f0 = np.full(n, 180.0)
        amps = (0.1, 0.06, 0.04, 0.03)
    else:
        raise ValueError(kind)
    phase = 2 * np.pi * (np.cumsum(f0) / sr + f0[0] * t0)
    if kind == "reset":
        phase = phase + np.where(t >= seconds / 2, math.pi / 2, 0.0)   # excitation restarts half-way
    amps = list(amps)
    if weak:
        amps[-1] = amps[0] * 10 ** (-40 / 20)
    x = sum(a * np.cos((h + 1) * phase + 0.7 * h) for h, a in enumerate(amps))
    if overlap:
        x = x + 0.5 * amps[1] * np.cos(2 * phase + 2 * np.pi * 25 * (t + t0) + 1.1)
    return LEVEL * (x + 0.02 * np.cos(2 * np.pi * 1370 * (t + t0) + 0.3))


def _noise(x: np.ndarray, snr_db: float, rng) -> np.ndarray:
    return rng.normal(0, np.std(x) * 10 ** (-snr_db / 20), len(x))


def _transforms(kind: str, sr: int, seconds: float, rng) -> dict:
    from scipy.signal import butter, lfilter

    clean = _source(kind, sr, seconds)
    n = len(clean)
    floor = _noise(clean, FLOOR_DB, rng)
    base = clean + floor
    out = {"base": base}
    for r in range(REPLICATES):
        out[f"replicate{r}"] = clean + _noise(clean, FLOOR_DB, rng)
    for shift in (37, 211):
        out[f"shift{shift}"] = _source(kind, sr, seconds, shift=shift) + floor
    out["polarity"] = -base
    out["gain0.5"], out["gain2"] = 0.5 * base, 2 * base
    b, a = butter(1, 80, "highpass", fs=sr)
    d, c = butter(1, 4000, "lowpass", fs=sr)
    out["microphone"] = lfilter(d, c, lfilter(b, a, base))
    b, a = butter(2, (300, 3400), "bandpass", fs=sr)
    out["telephone"] = lfilter(b, a, base)
    delay = int(0.005 * sr)
    echo = base.copy()
    echo[delay:] += 0.4 * base[:-delay]
    out["echo"] = echo
    m = int(0.06 * sr)
    ir = rng.normal(0, 1, m) * np.exp(-np.arange(m) / (0.015 * sr))
    ir[0] = 4.0
    out["reverb"] = np.convolve(base, ir / np.sqrt(np.sum(ir ** 2)))[:n]
    for snr in (30, 20, 10):
        out[f"noise{snr}dB"] = clean + _noise(clean, snr, rng)
    out["weak"] = _source(kind, sr, seconds, weak=True) + floor
    out["overlap"] = _source(kind, sr, seconds, overlap=True) + floor
    return out


def _components(features: dict) -> dict:
    """``{(mode, res): {crank index: frequency}}`` of the measured components."""
    out = defaultdict(dict)
    for name, (state, value) in features.items():
        m = _NAME.match(name)
        if m and state == 1 and m["prop"] == "f" and "~" not in m["sel"]:
            out[(m["mode"], resolution_ms(m["res"]))][int(m["sel"])] = value
    return out


def _phase_values(features: dict) -> dict:
    """``{(mode, res, selector tuple, property): value}`` of the phase properties (``rph_angle`` from its pair)."""
    out = {}
    for name, (state, value) in features.items():
        m = _NAME.match(name)
        if not m or state != 1:
            continue
        key = (m["mode"], resolution_ms(m["res"]), tuple(int(s) for s in m["sel"].split("~")))
        prop = m["prop"]
        if prop == "rph_c":
            s = features.get(name[: -len("rph_c")] + "rph_s")
            if s and s[0] == 1:
                out[key + ("rph_angle",)] = math.atan2(s[1], value)
        elif prop in _KIND:
            out[key + (prop,)] = value
    return out


#: properties of one component whose difference between two components of the same recording may
#: compensate a recording / channel sensitivity (D5): a common delay, polarity or channel phase cancels
DIFFERENCE_PROPERTIES = ("gd", "gd_on", "gd_off", "tphj", "phv", "phc", "phj")
for _p in DIFFERENCE_PROPERTIES:
    _KIND[f"{_p}|diff"] = _KIND[_p]
#: categories of the transforms (D5): the type of a sensitivity / of a loss of measurability
CATEGORY = {**{t: "recording" for t in RECORDING_TRANSFORMS}, "microphone": "channel_filter",
            "telephone": "channel_filter", "echo": "echo", "reverb": "reverberation",
            **{t: "noise" for t in NOISE_TRANSFORMS}, **{t: "condition" for t in CONDITION_TRANSFORMS},
            "resolution": "resolution"}


def _with_differences(values: dict) -> dict:
    """Add ``prop|diff`` = value(b) - value(a) (ratio: b / a) for every two components a < b of one
    (mode, resolution) that both carry ``prop``."""
    out = dict(values)
    single = defaultdict(dict)
    for (mode, res, sel, prop), v in values.items():
        if len(sel) == 1 and prop in DIFFERENCE_PROPERTIES:
            single[(mode, res, prop)][sel[0]] = v
    for (mode, res, prop), items in single.items():
        ks = sorted(items)
        for i, a in enumerate(ks):
            for b in ks[i + 1:]:
                va, vb = items[a], items[b]
                if _KIND[prop] == "ratio":
                    if va > 0 and vb > 0:
                        out[(mode, res, (a, b), f"{prop}|diff")] = vb / va
                else:
                    out[(mode, res, (a, b), f"{prop}|diff")] = vb - va
    return out


def _match(base: dict, other: dict, tolerance_hz: float) -> dict:
    """One-to-one nearest-frequency matching ``{base index: other index}`` within ``tolerance_hz``."""
    pairs = sorted((abs(fa - fb), i, j) for i, fa in base.items() for j, fb in other.items()
                   if abs(fa - fb) <= tolerance_hz)
    used_i, used_j, out = set(), set(), {}
    for _, i, j in pairs:
        if i not in used_i and j not in used_j:
            out[i] = j
            used_i.add(i)
            used_j.add(j)
    return out


def _change(kind: str, v0: float, v: float) -> float:
    if kind == "angle":
        return abs((v - v0 + math.pi) % (2 * math.pi) - math.pi)
    if kind == "ratio":
        if v0 > 0 and v > 0:
            return abs(math.log(v / v0))
        return 0.0 if v == v0 else math.inf
    return abs(v - v0)


def _tolerance(kind: str, window_s: float) -> float:
    return {"angle": ANGLE_TOL, "magnitude": MAG_TOL, "correlation": 2 * MAG_TOL, "ratio": math.log(RATIO_TOL),
            "count": 0.5, "time": TIME_TOL * window_s}[kind]


def _compare(base: tuple, other: tuple, *, same_resolution: bool = True) -> dict:
    """``{(mode, res, selector, property): change or None (lost)}`` of the base features under ``other``."""
    values0, comps0 = base
    values1, comps1 = other
    maps = {}
    for (mode, res), freqs in comps0.items():
        target = (mode, res) if same_resolution else (mode, _next_resolution(res, comps1, mode))
        if target[1] is None or target not in comps1:
            continue
        maps[(mode, res)] = (target[1], _match(freqs, comps1[target], 1000.0 / max(res, target[1])))
    out = {}
    for key, v0 in values0.items():
        mode, res, sel, prop = key
        if (mode, res) not in maps:
            continue
        res1, mapping = maps[(mode, res)]
        if not all(s in mapping for s in sel):
            out[key] = None
            continue
        mapped = tuple(mapping[s] for s in sel)
        if len(mapped) == 2 and mapped[0] > mapped[1]:
            out[key] = None                       # order of the pair reversed: not the same relation
            continue
        v = values1.get((mode, res1, mapped, prop))
        out[key] = None if v is None else _change(_KIND[prop], v0, v)
    return out


def _next_resolution(res: int, comps: dict, mode: str):
    higher = sorted(r for (m, r) in comps if m == mode and r > res)
    return higher[0] if higher else None


def phase_sensitivity(sr: int = 16000, seconds: float = 0.35, resolutions=(0.032, 0.064), seed: int = 0,
                      signals=SIGNALS) -> dict:
    """Per phase property: how often each transform moves it beyond the tolerance and the measurement's own
    reproducibility, how often it is lost, and the derived flags (module docstring)."""
    rng = np.random.default_rng(seed)
    config = MeasureConfig(resolutions_s=tuple(resolutions))
    per_property = defaultdict(lambda: defaultdict(lambda: {"measured": 0, "sensitive": 0, "lost": 0}))
    details = {}
    base_counts = defaultdict(int)
    base_resolutions = defaultdict(set)
    for kind in signals:
        measured = {}
        for name, x in _transforms(kind, sr, seconds, rng).items():
            features = segment_features(measure_events(x, sr, 0, len(x), "isolated", config))
            measured[name] = (_with_differences(_phase_values(features)), _components(features))
        base = measured.pop("base")
        replicates = [measured.pop(f"replicate{r}") for r in range(REPLICATES)]
        spread = defaultdict(float)
        for rep in replicates:
            for key, d in _compare(base, rep).items():
                spread[key] = max(spread[key], math.inf if d is None else d)
        comparisons = {t: _compare(base, measured[t]) for t in TRANSFORMS if t in measured}
        if len(resolutions) > 1:
            comparisons["resolution"] = _compare(base, base, same_resolution=False)
        for key in base[0]:
            base_counts[key[3]] += 1
            base_resolutions[key[3]].add(key[1])
        for transform, changes in comparisons.items():
            for key, d in changes.items():
                mode, res, sel, prop = key
                cell = per_property[prop][transform]
                if d is None:
                    cell["lost"] += 1
                    continue
                cell["measured"] += 1
                limit = _tolerance(_KIND[prop], res / 1000.0)
                if transform != "resolution":
                    limit = max(limit, spread.get(key, 0.0))
                if d > limit:
                    cell["sensitive"] += 1
                details[f"{kind}/{mode}:res{res}:crank{'~'.join(map(str, sel))}:{prop}/{transform}"] = (d, limit)
    summary = {}
    for prop in PHASE_PROPERTIES + tuple(f"{p}|diff" for p in DIFFERENCE_PROPERTIES):
        by_t = {t: dict(v) for t, v in per_property.get(prop, {}).items()}
        sensitive_to = sorted(t for t, f in by_t.items() if f["sensitive"] > 0 and t != "resolution")
        noise_first = next((t for t in NOISE_TRANSFORMS if by_t.get(t, {}).get("sensitive", 0) > 0), None)
        res = by_t.get("resolution", {})
        # DSR-22 (L13): the labels the measurement gives the windows (exact, not the requested seconds rounded)
        longest = max(resolution_ms(resolution_label(spec.size, sr)) for spec in config.specs(sr))
        if res.get("measured"):
            res_state = "MEASURED"
        elif res.get("lost"):
            res_state = "LOST_AT_THE_LONGER_RESOLUTION"
        elif base_counts.get(prop, 0) and all(r >= longest for r in base_resolutions[prop]):
            res_state = "ONLY_AT_THE_LONGEST_RESOLUTION"      # nothing longer to compare with
        else:
            res_state = "NOT_MEASURED" if not base_counts.get(prop, 0) else "NOT_COMPARED"
        summary[prop] = {
            "kind": _KIND[prop], "features": base_counts.get(prop, 0), "by_transform": by_t,
            "sensitive_to": sensitive_to,
            "invariant_to": sorted(t for t, f in by_t.items() if f["measured"] > 0 and f["sensitive"] == 0
                                   and t != "resolution"),
            "recording_sensitive": any(t in RECORDING_TRANSFORMS for t in sensitive_to),
            "channel_sensitive": sorted(t for t in sensitive_to if t in CHANNEL_TRANSFORMS),
            "first_moved_by_noise": noise_first,
            "lost_under": sorted(t for t, f in by_t.items() if f["lost"] > 0),
            "resolution_dependent": (res.get("sensitive", 0) / res["measured"]) if res.get("measured") else None,
            "resolution_dependence_state": res_state,
            "measured_in_audit": base_counts.get(prop, 0) > 0,
            # D5: the type of each sensitivity and, separately, of each loss of measurability
            "sensitivity_types": sorted({CATEGORY[t] for t in sensitive_to}),
            "loss_types": sorted({CATEGORY[t] for t, f in by_t.items() if f["lost"] > 0}),
        }
    # D5: a sensitivity of a component property that its difference between two components does not share is
    # compensated by that relation (e.g. a common delay / polarity / channel phase cancels in the difference)
    for prop in DIFFERENCE_PROPERTIES:
        own, diff = summary[prop], summary[f"{prop}|diff"]
        if diff["measured_in_audit"]:
            own["compensated_by_difference"] = sorted(set(own["sensitive_to"]) - set(diff["sensitive_to"])
                                                      - set(diff["lost_under"]))
            own["difference_sensitive_to"] = diff["sensitive_to"]
    return {"angle_tolerance_rad": ANGLE_TOL, "magnitude_tolerance": MAG_TOL, "time_tolerance_windows": TIME_TOL,
            "ratio_tolerance": RATIO_TOL, "replicates": REPLICATES, "noise_floor_db": FLOOR_DB,
            "signals": list(signals), "transforms": list(TRANSFORMS), "properties": summary, "features": details}


#: phase sensitivity classes and their order in the selections (D10): a lower rank is selected first
PHASE_CLASSES = {"PHASE_INVARIANT_IN_AUDIT": 0, "RESOLUTION_DEPENDENT": 1, "MEASURABILITY_LIMITED": 2,
                 "NOISE_SENSITIVE": 3, "CHANNEL_SENSITIVE": 4, "NOT_AUDITED": 5, "RECORDING_SENSITIVE": 6}
#: phase properties of the event features that the synthetic audit does not measure (group phase coupling):
#: their sensitivity is unknown (NOT_AUDITED), never assumed invariant
UNAUDITED_PHASE = ("gphx", "qpc_c", "qpc_s", "qpc_R")
#: every phase-derived event property suffix (``rph_angle`` is carried by ``rph_c`` / ``rph_s``)
PHASE_SUFFIXES = tuple(sorted({p for p in PHASE_PROPERTIES if p != "rph_angle"} | {"rph_c", "rph_s"}
                              | set(UNAUDITED_PHASE)))
_CHANNEL = {"channel_filter", "echo", "reverberation"}


def _class_of(types: set, lost: list, resolution_dependent: bool, recording: bool, measured: bool) -> str:
    if not measured:
        return "NOT_AUDITED"
    if recording:
        return "RECORDING_SENSITIVE"
    if types & _CHANNEL:
        return "CHANNEL_SENSITIVE"
    if "noise" in types:
        return "NOISE_SENSITIVE"
    if lost or "condition" in types:
        return "MEASURABILITY_LIMITED"
    if resolution_dependent:
        return "RESOLUTION_DEPENDENT"
    return "PHASE_INVARIANT_IN_AUDIT"


def phase_profiles(result: dict | None) -> dict:
    """Event property suffix -> its phase sensitivity profile (D10): class and rank (:data:`PHASE_CLASSES`), the
    transforms that move it by type (recording: gain / polarity / time origin; channel filter, echo,
    reverberation, noise, conditions), the first noise level that moves it, the transforms and categories under
    which it is lost (measurability), its resolution dependence, and the transforms its difference between two
    components compensates. ``result`` None (audit skipped): every phase suffix is NOT_AUDITED."""
    out = {}
    if result is not None:
        for prop, item in result["properties"].items():
            if "|" in prop:
                continue
            types = set(item.get("sensitivity_types") or [])
            sensitive_to = list(item.get("sensitive_to") or [])
            lost = list(item.get("loss_types") or [])
            state = item.get("resolution_dependence_state")
            resolution = bool(item.get("resolution_dependent")) or state == "LOST_AT_THE_LONGER_RESOLUTION"
            cls = _class_of(types, lost, resolution, bool(item.get("recording_sensitive")),
                            bool(item.get("measured_in_audit")))
            diff = result["properties"].get(f"{prop}|diff") or {}
            profile = {"class": cls, "rank": PHASE_CLASSES[cls], "kind": item.get("kind"),
                       "sensitive_to": sensitive_to, "sensitivity_types": sorted(types),
                       "gain_sensitive": any(t.startswith("gain") for t in sensitive_to),
                       "polarity_sensitive": "polarity" in sensitive_to,
                       "time_origin_sensitive": any(t.startswith("shift") for t in sensitive_to),
                       "channel_sensitive": sorted(t for t in sensitive_to if CATEGORY.get(t) in _CHANNEL),
                       "first_moved_by_noise": item.get("first_moved_by_noise"),
                       "lost_under": list(item.get("lost_under") or []), "loss_types": lost,
                       "resolution_dependent": item.get("resolution_dependent"), "resolution_dependence_state": state,
                       "compensated_by_difference": list(item.get("compensated_by_difference") or []),
                       "difference_sensitive_to": diff.get("sensitive_to"),
                       "difference_lost_under": diff.get("lost_under"),
                       "difference_measured": bool(diff.get("measured_in_audit"))}
            for suffix in ({"rph_c", "rph_s"} if prop == "rph_angle" else {prop}):
                out[suffix] = profile
    for suffix in PHASE_SUFFIXES:
        if suffix not in out:
            out[suffix] = {"class": "NOT_AUDITED", "rank": PHASE_CLASSES["NOT_AUDITED"], "kind": None,
                           "sensitive_to": [], "sensitivity_types": [], "lost_under": [], "loss_types": [],
                           "compensated_by_difference": [], "difference_sensitive_to": None,
                           "difference_measured": False,
                           "note": "not measured by the synthetic audit: sensitivity unknown, never assumed invariant"}
    return out


def phase_rank(name: str, profiles: dict) -> int:
    """Selection rank of one property by its phase sensitivity (0 for a property that is not phase-derived)."""
    profile = profiles.get(name.rsplit(":", 1)[-1])
    return int(profile["rank"]) if profile else 0


def compensation(relation: dict, profiles: dict) -> dict | None:
    """Whether a relation compensates the recording sensitivity of its phase inputs (D10): a two-input
    difference (``diff``; ``logratio`` for a ratio-kind property such as ``phv``) of the *same* property of two
    members, whose difference the audit measured and found not moved by any recording transform that moves the
    property itself (``compensated_by_difference`` covers them all, and the difference is not lost under them).
    Returns the compensation (transforms cancelled, class of the difference) or None."""
    inputs = relation.get("inputs") or []
    if len(inputs) != 2:
        return None
    sa, sb = (n.rsplit(":", 1)[-1] for n in inputs)
    profile = profiles.get(sa)
    if sa != sb or not profile or profile["class"] != "RECORDING_SENSITIVE" or not profile.get("difference_measured"):
        return None
    wanted = "logratio" if profile.get("kind") == "ratio" else "diff"
    if relation.get("op") != wanted:
        return None
    recording = {t for t in profile["sensitive_to"] if t in RECORDING_TRANSFORMS}
    lost = set(profile.get("difference_lost_under") or [])
    if not recording or not recording <= set(profile["compensated_by_difference"]) or recording & lost:
        return None
    left = [t for t in (profile.get("difference_sensitive_to") or []) if t not in RECORDING_TRANSFORMS]
    types = {CATEGORY[t] for t in left if t in CATEGORY}
    cls = _class_of(types, sorted({CATEGORY[t] for t in lost if t in CATEGORY}), False, False, True)
    return {"cancelled": sorted(recording), "difference_sensitive_to": left, "class": cls,
            "rank": PHASE_CLASSES[cls]}


def recording_sensitive_properties(result: dict) -> set:
    """Event property suffixes flagged RECORDING_SENSITIVE (``rph_angle`` maps to ``rph_c`` and ``rph_s``)."""
    out = set()
    for prop, item in result["properties"].items():
        if item["recording_sensitive"] and "|" not in prop:
            out |= {"rph_c", "rph_s"} if prop == "rph_angle" else {prop}
    return out


__all__ = ["phase_sensitivity", "recording_sensitive_properties", "DIFFERENCE_PROPERTIES", "CATEGORY", "PHASE_PROPERTIES", "ANGLE_TOL", "MAG_TOL",
           "TRANSFORMS", "SIGNALS", "RECORDING_TRANSFORMS", "PHASE_CLASSES", "PHASE_SUFFIXES", "UNAUDITED_PHASE",
           "phase_profiles", "phase_rank", "compensation"]
