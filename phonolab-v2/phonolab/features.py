"""Causal views of the complete spectral coefficients."""

from builtins import property as computed_property
from collections import defaultdict
from contextlib import nullcontext
from dataclasses import asdict, dataclass

import numpy as np

from .ast import Spec
from .fourier import SpectralEngine, WindowSpec

PROPERTIES = (
    "complex", "real", "imag", "amplitude", "phase", "energy", "frequency",
    "delta_amplitude", "growth", "decay", "acceleration", "delta_phase",
    "observed_frequency", "frequency_shift", "appearance", "disappearance",
    "persistence", "duration", "continuous_duration", "activity_score", "soft_persistence",
    "last_appearance", "last_disappearance",
)
_REQUIRED = {
    "delta_amplitude": 1, "growth": 1, "decay": 1, "acceleration": 2,
    "delta_phase": 1, "observed_frequency": 1, "frequency_shift": 2,
    "appearance": 1, "disappearance": 1, "last_appearance": 1, "last_disappearance": 1,
}
_ACTIVITY_EVENTS = {"appearance", "disappearance", "duration", "continuous_duration", "persistence",
                    "last_appearance", "last_disappearance"}
_REDUCED_HISTORY = (_ACTIVITY_EVENTS - {"appearance", "disappearance"}) | {"soft_persistence"}

#: EN-02 (L14): identity version of the terminal names. Version 1 (before L14) wrote a selector in Hz as
#: ``hz{hz:g}`` -- six significant digits, so 1000.4999 Hz and 1000.5001 Hz were both ``hz1000.5`` and the
#: second replaced the first in the domain. Version 2 writes :func:`hz_token`, an injective coding of the
#: float. A research journal records the version of its domain (``domain.terminal_identity``; absent = 1).
TERMINAL_IDENTITY = 2
TERMINAL_IDENTITIES = (1, 2)


def hz_token(hz) -> str:
    """EN-02 (L14): injective text of a selector in Hz. The short ``:g`` form (the name before L14) when it
    reads back as exactly the same float -- every selector whose old name was already unambiguous keeps it --
    otherwise the shortest round-trip form (``repr``). Both branches read back as the float itself, so two
    different floats never share a token."""
    value = float(hz)
    short = f"{value:g}"
    return short if float(short) == value else repr(value)


@dataclass(frozen=True)
class FeatureSpec:
    size: int
    window: str = "rectangular"
    flow: str = "fast"
    property: str = "amplitude"
    bin: int | None = None
    lag: int = 0
    history: int = 1
    channel: int = 0
    hz: float | None = None
    activity_level: float = 0.0

    def __post_init__(self):
        if self.size < 2 or self.lag < 0 or self.history < 1 or self.channel < 0:
            raise ValueError(f"Dimensiune, istoric, decalaj sau canal invalid: {self}")
        if self.flow not in {"fast", "slow"} or self.property not in (*PROPERTIES, "aligned_complex"):
            raise ValueError(f"Flux sau proprietate necunoscută: {self}")
        if self.bin is not None and not 0 <= self.bin <= self.size // 2:
            raise ValueError(f"Bin în afara grilei RFFT: {self.bin}")
        if self.hz is not None and (self.bin is not None or not np.isfinite(self.hz) or self.hz < 0):
            raise ValueError("Un selector fizic în Hz exclude indexul binului și trebuie să fie finit.")
        if not np.isfinite(self.activity_level) or self.activity_level < 0:
            raise ValueError("Nivelul relativ de activitate trebuie să fie finit și nenegativ.")
        if self.activity_level and self.property not in _ACTIVITY_EVENTS | {"soft_persistence"}:
            raise ValueError("Nivelul relativ este definit doar pentru proprietățile de activitate.")

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        return cls(**data)

    def shape(self):
        temporal = (self.history,) if self.history > 1 and self.property not in _REDUCED_HISTORY else ()
        spectral = (self.size // 2 + 1,) if self.bin is None and self.hz is None else ()
        return temporal + spectral

    def hop(self, sample_rate, fast_hop, slow_ms):
        return fast_hop if self.flow == "fast" else max(1, round(sample_rate * slow_ms / 1000))

    @computed_property
    def ancestor_count(self):
        """Count the actual audio windows used by one observation."""
        return 0 if self.property == "frequency" else self.history + _REQUIRED.get(self.property, 0)

    def window_ends(self, anchors, sample_rate, fast_hop, slow_ms):
        hop = self.hop(sample_rate, fast_hop, slow_ms)
        end = (anchors // hop - self.lag) * hop
        return end[:, None] + np.arange(1 - self.ancestor_count, 1, dtype=np.int64) * hop

    def oldest_sample(self, anchors, sample_rate, fast_hop, slow_ms):
        if self.ancestor_count == 0:
            return anchors
        hop = self.hop(sample_rate, fast_hop, slow_ms)
        return (anchors // hop - self.lag - self.ancestor_count + 1) * hop - self.size + 1

    def memory_samples(self, sample_rate, fast_hop, slow_ms):
        if self.ancestor_count == 0:
            return 1
        hop = self.hop(sample_rate, fast_hop, slow_ms)
        return self.size + (self.lag + self.ancestor_count - 1) * hop + hop - 1

    def type_spec(self, sample_rate=16000, fast_hop=1, slow_ms=30.0):
        kind = "complex" if self.property in {"complex", "aligned_complex"} else "real"
        return Spec(shape=self.shape(), kind=kind, bytes=(16 if kind == "complex" else 8) * int(np.prod(self.shape(), dtype=np.int64)),
                    lookback=self.memory_samples(sample_rate, fast_hop, slow_ms) - 1)

    @computed_property
    def name(self):
        """Terminal name, identity version :data:`TERMINAL_IDENTITY` (injective; EN-02, L14)."""
        return self.terminal_name(TERMINAL_IDENTITY)

    @computed_property
    def legacy_name(self):
        """Terminal name of identity version 1 (before L14): ``hz{hz:g}``, not injective."""
        return self.terminal_name(1)

    def terminal_name(self, identity=TERMINAL_IDENTITY):
        if identity not in TERMINAL_IDENTITIES:
            raise ValueError(f"Versiune necunoscută a identității terminalelor: {identity!r}")
        if self.hz is None:
            coordinate = f"b{self.bin}" if self.bin is not None else "all"
        else:
            coordinate = f"hz{self.hz:g}" if identity == 1 else f"hz{hz_token(self.hz)}"
        name = f"{self.property}.{self.flow}.{self.window}.{self.size}.{coordinate}.l{self.lag}.h{self.history}.c{self.channel}"
        return f"{name}.activity{self.activity_level:.17g}" if self.activity_level else name


def analysis_anchors(length, sample_rate, *, hop=None, interval_ms=None):
    """Return a regular causal grid, including every sample when hop is one."""
    if length < 0 or sample_rate < 1 or (hop is not None and interval_ms is not None):
        raise ValueError("Semnal, rată sau combinație între hop și interval invalidă.")
    if interval_ms is not None:
        if not np.isfinite(interval_ms) or interval_ms <= 0:
            raise ValueError("Intervalul de analiză trebuie să fie finit și pozitiv.")
        hop = max(1, round(sample_rate * interval_ms / 1000))
    if hop is None:
        hop = 1
    if not isinstance(hop, (int, np.integer)) or hop < 1:
        raise ValueError("Hop-ul trebuie să fie un număr pozitiv de eșantioane.")
    return np.arange(0, length, hop, dtype=np.int64)


def decision_anchors(length, sample_rate, decision_ms):
    return analysis_anchors(length, sample_rate, interval_ms=decision_ms)


def history_valid(sources, anchors, sample_rate, *, fast_hop=1, slow_ms=30.0, offset=0):
    """Require every real sample needed by the expression at each anchor."""
    anchors = np.asarray(anchors, dtype=np.int64)
    if anchors.ndim != 1 or sample_rate < 1 or fast_hop < 1 or not np.isfinite(slow_ms) or slow_ms <= 0:
        raise ValueError("Configurație temporală invalidă pentru masca istoricului.")
    valid = np.ones(anchors.shape, dtype=bool)
    for spec in sources.values():
        if spec.ancestor_count:
            valid &= spec.oldest_sample(anchors, sample_rate, fast_hop, slow_ms) >= offset
    return valid


@dataclass(frozen=True)
class SourceValidity:
    valid: np.ndarray
    window_anchors: np.ndarray
    window_sample_counts: np.ndarray
    window_padding_counts: np.ndarray
    required_history_samples: np.ndarray


@dataclass(frozen=True)
class FeatureValidity:
    combined: np.ndarray
    sources: dict[str, SourceValidity]


class FeatureExtractor:
    def __init__(self, engine=None, fast_hop=1, slow_ms=30.0):
        if fast_hop < 1 or slow_ms <= 0 or not np.isfinite(slow_ms):
            raise ValueError("Intervalele de analiză trebuie să fie pozitive.")
        self.engine = engine or SpectralEngine(device="cpu")
        self.fast_hop = fast_hop
        self.slow_ms = slow_ms

    def validity(self, specs, anchors, sample_rate, *, offset=0, sample_count=None):
        """Describe real support for each dependency window, oldest through newest."""
        anchors = np.asarray(anchors, dtype=np.int64)
        if (sample_rate < 1 or anchors.ndim != 1 or np.any(anchors < 0)
                or (sample_count is not None and sample_count < 0)):
            raise ValueError("Poziții sau lungime audio invalide pentru calculul acoperirii.")
        combined = np.ones(anchors.shape, dtype=bool)
        result = {}
        for name, spec in specs.items():
            ends = spec.window_ends(anchors, sample_rate, self.fast_hop, self.slow_ms)
            starts = ends - spec.size + 1
            upper = ends if sample_count is None else np.minimum(ends, offset + sample_count - 1)
            real = np.maximum(0, upper - np.maximum(starts, offset) + 1)
            if spec.ancestor_count:
                required = anchors - starts[:, 0] + 1
                valid = np.all(real == spec.size, axis=1)
            else:
                required = np.zeros(len(anchors), dtype=np.int64)
                valid = np.ones(len(anchors), dtype=bool)
            result[name] = SourceValidity(valid, ends, real, spec.size - real, required)
            combined &= valid
        return FeatureValidity(combined, result)

    def inputs_with_validity(self, samples, sample_rate, specs, anchors, *, offset=0, identity=None,
                             device_resident=False, device_id=None):
        """``(inputs, validity)``: ``inputs`` and, per anchor, whether its whole history lies inside the audio."""
        result = self.inputs(samples, sample_rate, specs, anchors, offset=offset, identity=identity,
                             device_resident=device_resident, device_id=device_id)
        return result, self.validity(specs, np.asarray(anchors, dtype=np.int64), sample_rate, offset=offset,
                                     sample_count=len(samples))

    def inputs(self, samples, sample_rate, specs, anchors, *, offset=0, identity=None, device_resident=False,
               device_id=None):
        """Evaluate selected features at global sample indices using only their past (always a mapping)."""
        backend = self.engine.backend
        xp = backend.array_module(device_resident=device_resident)
        if xp is np and device_id is not None:
            raise ValueError("Un dispozitiv CUDA explicit necesită procesare rezidentă.")
        if xp is np:
            samples = np.asarray(samples)
        elif device_id is None and isinstance(samples, xp.ndarray):
            device_id = samples.device.id
        anchors = np.asarray(anchors, dtype=np.int64)
        with backend.context(device_id) if xp is not np else nullcontext():
            if xp is not np and not isinstance(samples, xp.ndarray):
                samples, offset = self._device_audio(samples, sample_rate, specs, anchors, offset, device_id)
            result = self._inputs(samples, sample_rate, specs, anchors, offset, identity, xp, device_id)
        return result

    def _device_audio(self, samples, sample_rate, specs, anchors, offset, device_id):
        dependent = [spec for spec in specs.values() if spec.ancestor_count]
        samples = np.asarray(samples)
        if not dependent or anchors.ndim != 1 or not len(anchors) or sample_rate < 1:
            return samples, offset
        if np.any(anchors < max(0, offset)) or np.any(anchors >= offset + len(samples)):
            raise ValueError("Poziții temporale sau rată de eșantionare invalide.")
        earliest = np.asarray([anchors.min()])
        start = min(int(spec.oldest_sample(earliest, sample_rate, self.fast_hop, self.slow_ms)[0]) for spec in dependent)
        lower = max(0, start - offset)
        upper = int(anchors.max()) - offset + 1
        return self.engine.to_device(samples[lower:upper], device_id), offset + lower

    def _inputs(self, samples, sample_rate, specs, anchors, offset, identity, xp, device_id):
        if samples.ndim == 1:
            samples = samples[:, None]
        if samples.ndim != 2 or samples.shape[1] == 0 or samples.dtype.kind not in "iuf":
            raise ValueError("Semnalul audio trebuie să fie real, indexat după eșantion și canal.")
        if (sample_rate < 1 or anchors.ndim != 1 or np.any(anchors < 0)
                or np.any(anchors >= offset + len(samples))):
            raise ValueError("Poziții temporale sau rată de eșantionare invalide.")
        requests = defaultdict(list)
        out = {}
        for name, spec in specs.items():
            if spec.channel >= samples.shape[1]:
                raise ValueError(f"Canalul {spec.channel} lipsește din semnal.")
            if spec.hz is not None and spec.hz > sample_rate / 2:
                raise ValueError(f"Frecvența {spec.hz} Hz depășește Nyquist la {sample_rate} Hz.")
            hop = spec.hop(sample_rate, self.fast_hop, self.slow_ms)
            if spec.property == "frequency":
                frequencies = np.fft.rfftfreq(spec.size, 1 / sample_rate)
                bin_id = self._bin(spec, frequencies)
                nominal = xp.asarray(frequencies if bin_id is None else frequencies[bin_id])
                out[name] = xp.broadcast_to(nominal, (len(anchors),) + spec.shape())
                continue
            end = (anchors // hop - spec.lag) * hop
            history = np.arange(1 - spec.history, 1, dtype=np.int64) * hop
            times = end[:, None] + history
            requests[(spec.size, spec.window)].append((name, spec, hop, times))

        for (size, window), group in requests.items():
            needed = set()
            for _, spec, hop, times in group:
                for step in range(1 + _REQUIRED.get(spec.property, 0)):
                    needed.update((times - step * hop).ravel())
            positive = np.asarray(sorted(t for t in needed if t >= 0), dtype=np.int64)
            if len(positive) and offset > max(0, int(positive[0]) - size + 1):
                raise ValueError("Istoricul disponibil este insuficient pentru această formulă.")
            config = WindowSpec(size, 1, window, alignment="causal")
            freqs = np.fft.rfftfreq(size, 1 / sample_rate)
            frequencies = self.engine._upload_metadata(freqs, xp)
            if len(positive):
                coeff = self.engine.at(samples, sample_rate, config, positive, origin=offset,
                                       identity=(identity, offset) if identity is not None else None,
                                       device_resident=xp is not np, device_id=device_id).coefficients
            else:
                coeff = xp.empty((0, len(freqs), samples.shape[1]), dtype=self.engine.complex_dtype)
            needs_padding = len(positive) != len(needed)
            if needs_padding:
                coeff = xp.concatenate((xp.zeros((1, *coeff.shape[1:]), dtype=coeff.dtype), coeff))
            relative_channels = {spec.channel for _, spec, _, _ in group if self._needs_frame_scale(spec)}
            scales = {channel: self._frame_scale(coeff[:, :, channel], xp) for channel in relative_channels}
            selected = {}

            def select(times, spec):
                key = (times.shape, times.tobytes())
                indices = selected.get(key)
                if indices is None:
                    indices = np.searchsorted(positive, times)
                    if needs_padding:
                        indices += 1
                        indices[times < 0] = 0
                    indices = self.engine._upload_metadata(indices, xp)
                    selected[key] = indices
                bin_id = self._bin(spec, freqs)
                scale = scales[spec.channel][indices] if spec.channel in scales else None
                if bin_id is not None:
                    return coeff[indices, bin_id, spec.channel], freqs[bin_id], scale
                return coeff[indices, :, spec.channel], frequencies, None if scale is None else scale[..., None]

            for name, spec, hop, times in group:
                values, frequency, scale = select(times, spec)
                order = _REQUIRED.get(spec.property, 0)
                previous = [select(times - step * hop, spec) for step in range(1, order + 1)]
                out[name] = self._property(spec, values, [item[0] for item in previous], frequency, hop,
                                           sample_rate, xp=xp, scale=scale,
                                           past_scales=[item[2] for item in previous])
        return out

    @staticmethod
    def _bin(spec, frequencies):
        return int(np.argmin(np.abs(frequencies - spec.hz))) if spec.hz is not None else spec.bin

    @staticmethod
    def _needs_frame_scale(spec):
        return spec.activity_level > 0 or spec.property in {"activity_score", "soft_persistence"}

    @staticmethod
    def _frame_scale(coefficients, xp):
        amplitude = xp.abs(coefficients)
        magnitude = xp.max(amplitude, axis=1)
        safe = xp.where(magnitude > 0, magnitude, 1)
        return magnitude * xp.sqrt(xp.mean((amplitude / safe[:, None]) ** 2, axis=1))

    @staticmethod
    def _property(spec, values, past, frequency, hop, rate, *, xp=np, scale=None, past_scales=()):
        key = spec.property
        dt = hop / rate
        if key in {"complex", "aligned_complex"}:
            result = values
        elif key == "real":
            result = values.real
        elif key == "imag":
            result = values.imag
        elif key == "phase":
            result = xp.angle(values)
        elif key == "frequency":
            result = xp.broadcast_to(frequency, values.shape)
        elif key in {"delta_phase", "observed_frequency", "frequency_shift"}:
            def wrap(phase):
                return (phase + np.pi) % (2 * np.pi) - np.pi

            def difference(current, prior):
                return xp.where((current != 0) & (prior != 0), wrap(xp.angle(current) - xp.angle(prior)), 0)

            measured = difference(values, past[0])
            if key == "delta_phase":
                result = measured
            else:
                def estimate(phase):
                    residual = phase - (2 * np.pi * frequency * dt)
                    return frequency + wrap(residual) / (2 * np.pi * dt)

                current = xp.where((values != 0) & (past[0] != 0), estimate(measured), frequency)
                result = current
                if key == "frequency_shift":
                    previous = difference(past[0], past[1])
                    estimate_previous = xp.where((past[0] != 0) & (past[1] != 0), estimate(previous), frequency)
                    result = current - estimate_previous
        elif key in _ACTIVITY_EVENTS:
            def detected(item, reference):
                return xp.abs(item) > spec.activity_level * reference if spec.activity_level else item != 0

            present = detected(values, scale)
            if key == "duration":
                return xp.sum(present, axis=1) * dt
            if key == "continuous_duration":
                return xp.sum(xp.cumprod(present[:, ::-1], axis=1), axis=1) * dt
            if key == "persistence":
                return xp.mean(present, axis=1)
            previous = detected(past[0], past_scales[0] if past_scales else None)
            events = (present & ~previous) if key in {"appearance", "last_appearance"} else (~present & previous)
            if key in {"last_appearance", "last_disappearance"}:
                ages = xp.arange(1 - spec.history, 1) * dt
                if spec.bin is None and spec.hz is None:
                    ages = ages[:, None]
                return xp.max(xp.where(events, ages, -spec.history * dt), axis=1)
            result = events.astype(float)
        else:
            amplitude = xp.abs(values)
            if key == "amplitude":
                result = amplitude
            elif key == "energy":
                result = amplitude ** 2
            elif key in {"activity_score", "soft_persistence"}:
                if key == "soft_persistence":
                    denominator = amplitude + (spec.activity_level or 1.0) * scale
                    return xp.mean(amplitude / xp.where(denominator > 0, denominator, 1), axis=1)
                result = amplitude / xp.where(scale > 0, scale, 1)
            else:
                previous = xp.abs(past[0])
                derivative = (amplitude - previous) / dt
                if key == "acceleration":
                    result = (amplitude - 2 * previous + xp.abs(past[1])) / dt ** 2
                elif key == "growth":
                    result = xp.maximum(derivative, 0)
                elif key == "decay":
                    result = xp.maximum(-derivative, 0)
                else:
                    result = derivative
        return result[:, 0] if spec.history == 1 else result


def required_history(sources, sample_rate, *, fast_hop=1, slow_ms=30.0):
    return max((spec.memory_samples(sample_rate, fast_hop, slow_ms) for spec in sources.values()), default=1)


def alignment_axes(source, sample_rate, fast_hop, slow_ms):
    if sample_rate is None:
        return {}
    hop = source.hop(sample_rate, fast_hop, slow_ms)
    return {"frequencies": np.fft.rfftfreq(source.size, d=1 / sample_rate),
            "positions": np.arange(source.history) * (hop / sample_rate)}


def apply_alignment(inputs, alignment, *, sources=None, sample_rate=None, fast_hop=1, slow_ms=30.0):
    from .optimize import AlignmentLaw

    result = dict(inputs)
    for name in set(inputs).intersection(alignment):
        axes = {} if sources is None else alignment_axes(sources[name], sample_rate, fast_hop, slow_ms)
        result[name] = AlignmentLaw.from_dict(alignment[name]).transform(inputs[name], **axes)
    return result
