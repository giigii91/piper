"""DSR-22 / AC-33 (L13): one identifier per measurement window and one parser for every consumer.

A feature name carries its resolution as ``res{label}``. The label is the window length in milliseconds,
``size * 1000 / sample_rate`` formatted with ``:g`` (six significant digits). An integer label (``res16``) is the
same as before L13. A window that is not a whole number of milliseconds has a decimal label: 136 samples at
16 kHz is ``res8.5``, 352 samples at 44.1 kHz is ``res7.98186``.

Before L13 the harmonic analysis, the coverage by duration, the perturbation calibration and the phase audit
recognised only ``res\\d+``: a decimal label vanished from them, or (perturbation) lost its stability mask. They
now all use :data:`COMPONENT_NAME` / :data:`RES_TOKEN`.

The label is rounded. The exact window is ``(samples, sample_rate)``. :func:`resolution_windows` maps every label
of a configuration and a set of sample rates back to the exact window(s) and refuses a label shared by two
different window durations (a collision of the rounded labels; it would merge two resolutions). Two windows of
the same duration at different rates (128 samples at 16 kHz, 256 at 32 kHz) share their label by design: the
same duration in seconds.
"""

from __future__ import annotations

import re
from fractions import Fraction
from typing import Iterable

#: the numeric part of a resolution label (an integer or a decimal number of milliseconds; never an exponent)
RES_VALUE = r"\d+(?:\.\d+)?"
#: the resolution token of a feature name
RES_TOKEN = rf"res{RES_VALUE}"
#: a component feature: ``{mode}:res{label}:crank{k}:{prop}`` or a pair / group ``crank{a}~{b}[~{c}...]``
COMPONENT_NAME = re.compile(rf"^(?P<mode>[^:]+):(?P<res>{RES_TOKEN}):crank(?P<sel>\d+(?:~\d+)*):(?P<prop>\w+)$")
_LABEL = re.compile(rf"^{RES_VALUE}$")


def resolution_label(size: int, sample_rate: int) -> str:
    """Label of a window of ``size`` samples at ``sample_rate`` Hz (milliseconds, ``:g``)."""
    label = f"{int(size) * 1000 / int(sample_rate):g}"
    if not _LABEL.match(label):
        raise ValueError(f"window of {size} samples at {sample_rate} Hz has no plain decimal label ({label!r})")
    return label


def resolution_ms(token: str) -> int | float:
    """Milliseconds of a label or token (``res8.5`` or ``8.5``): an ``int`` for an integer label (the value the
    consumers used before L13), a ``float`` otherwise."""
    text = token[3:] if token.startswith("res") else token
    if not _LABEL.match(text):
        raise ValueError(f"not a resolution label: {token!r}")
    value = float(text)
    return int(value) if value.is_integer() else value


def resolution_windows(config, sample_rates: Iterable[int]) -> dict[str, dict]:
    """``{"res{label}": {"window_s", "samples", "sample_rate", "windows"}}`` of every resolution of ``config`` at
    every rate. ``window_s`` is the exact duration ``samples / sample_rate``. ``samples`` / ``sample_rate`` are
    those of the first (lowest) rate. ``windows`` lists every ``{"samples", "sample_rate", "hop_samples"}``. A
    label shared by two different durations is refused (ValueError)."""
    out: dict[str, dict] = {}
    exact: dict[str, Fraction] = {}
    for rate in sorted({int(r) for r in sample_rates}):
        for spec in config.specs(rate):
            token = "res" + resolution_label(spec.size, rate)
            duration = Fraction(int(spec.size), rate)
            if token in exact and exact[token] != duration:
                raise ValueError(f"resolution label {token} names two windows ({exact[token]} s and {duration} s): "
                                 "the rounded labels collide")
            exact[token] = duration
            item = out.setdefault(token, {"window_s": spec.size / rate, "samples": int(spec.size),
                                          "sample_rate": rate, "windows": []})
            item["windows"].append({"samples": int(spec.size), "sample_rate": rate, "hop_samples": int(spec.hop)})
    return out


__all__ = ["RES_VALUE", "RES_TOKEN", "COMPONENT_NAME", "resolution_label", "resolution_ms", "resolution_windows"]
