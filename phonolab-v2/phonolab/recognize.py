"""Deterministic inference over selected, causal Fourier dependencies."""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
import math
from time import perf_counter
from typing import Any, Mapping

import numpy as np
from scipy.special import expit

from .ast import FormulaError, Node, evaluate, infer
from .features import FeatureExtractor, FeatureSpec, apply_alignment, required_history
from .fourier import SpectralEngine

MODEL_VERSION = 1
DEFAULT_MIN_MARGIN = 0.02
RECOGNIZED = "RECOGNIZED"
UNKNOWN = "UNKNOWN"
AMBIGUOUS = "AMBIGUOUS"
INSUFFICIENT_HISTORY = "INSUFFICIENT_HISTORY"
#: Status codes of ``DecisionRule.decide_codes`` index this tuple.
STATUSES = (UNKNOWN, INSUFFICIENT_HISTORY, AMBIGUOUS, RECOGNIZED)
STATUS_CODE = {name: code for code, name in enumerate(STATUSES)}


def _matrix(value: Any) -> np.ndarray:
    result = np.array(value, dtype=np.float64, copy=True)
    if np.any(~np.isfinite(result)):
        raise ValueError("non-finite decision coefficient")
    result.flags.writeable = False
    return result


@dataclass(frozen=True)
class DecisionRule:
    """The frozen projection and sigmoid decision rule fitted during research."""

    labels: tuple[str, ...]
    center: np.ndarray
    scale: np.ndarray
    weights: np.ndarray
    bias: np.ndarray
    thresholds: np.ndarray
    feature_shape: tuple[int, ...] = ()
    complex_features: bool = False
    min_margin: float = DEFAULT_MIN_MARGIN
    calibration_scale: np.ndarray | None = None
    calibration_bias: np.ndarray | None = None
    background_labels: tuple[str, ...] = ()
    quadratic: np.ndarray | None = None

    def __post_init__(self) -> None:
        labels = tuple(self.labels)
        shape = tuple(self.feature_shape)
        if not labels or len(set(labels)) != len(labels) or not all(isinstance(item, str) and item for item in labels):
            raise ValueError("decision labels must be nonempty and unique")
        if any(not isinstance(size, int) or size <= 0 for size in shape):
            raise ValueError("invalid formula output shape")
        width = math.prod(shape) * (2 if self.complex_features else 1)
        object.__setattr__(self, "labels", labels)
        object.__setattr__(self, "feature_shape", shape)
        for field in ("center", "scale", "weights", "bias", "thresholds"):
            object.__setattr__(self, field, _matrix(getattr(self, field)))
        if self.center.shape != (width,) or self.scale.shape != (width,) or self.weights.shape != (width, len(labels)):
            raise ValueError("formula output and decision coefficient shapes differ")
        if self.bias.shape != (len(labels),) or self.thresholds.shape != (len(labels),):
            raise ValueError("decision labels and coefficient shapes differ")
        if self.quadratic is not None:
            quadratic = _matrix(self.quadratic)
            if quadratic.shape != self.weights.shape:
                raise ValueError("quadratic decision coefficients differ from the affine shape")
            object.__setattr__(self, "quadratic", quadratic if np.any(quadratic) else None)
        if np.any(self.scale <= 0) or np.any((self.thresholds < 0) | (self.thresholds > 1)):
            raise ValueError("invalid decision scales or thresholds")
        if not math.isfinite(self.min_margin) or not 0 <= self.min_margin <= 1:
            raise ValueError("invalid decision margin")
        if self.min_margin == 0:
            object.__setattr__(self, "min_margin", DEFAULT_MIN_MARGIN)
        transform_shape = (len(labels),)
        if self.calibration_scale is not None or self.calibration_bias is not None:
            calibration_scale = _matrix(np.ones(transform_shape) if self.calibration_scale is None else self.calibration_scale)
            calibration_bias = _matrix(np.zeros(transform_shape) if self.calibration_bias is None else self.calibration_bias)
            if calibration_scale.shape != transform_shape or calibration_bias.shape != transform_shape or np.any(calibration_scale <= 0):
                raise ValueError("invalid sigmoid calibration parameters")
            object.__setattr__(self, "calibration_scale", calibration_scale)
            object.__setattr__(self, "calibration_bias", calibration_bias)
        background = tuple(self.background_labels)
        if len(set(background)) != len(background) or set(background) - set(labels):
            raise ValueError("background labels must be distinct classifier labels")
        object.__setattr__(self, "background_labels", background)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> DecisionRule:
        return cls(
            labels=tuple(data["labels"]), center=data["center"], scale=data["scale"],
            weights=data["weights"], bias=data["bias"], thresholds=data["thresholds"],
            feature_shape=tuple(data.get("feature_shape", ())),
            complex_features=bool(data.get("complex_features", False)),
            min_margin=float(data.get("min_margin", DEFAULT_MIN_MARGIN)),
            calibration_scale=data.get("calibration_scale"), calibration_bias=data.get("calibration_bias"),
            background_labels=tuple(data.get("background_labels", ())),
            quadratic=data.get("quadratic"),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "labels": list(self.labels), "center": self.center.tolist(), "scale": self.scale.tolist(),
            "weights": self.weights.tolist(), "bias": self.bias.tolist(), "thresholds": self.thresholds.tolist(),
            "feature_shape": list(self.feature_shape), "complex_features": self.complex_features,
            "min_margin": self.min_margin,
            "calibration_scale": None if self.calibration_scale is None else self.calibration_scale.tolist(),
            "calibration_bias": None if self.calibration_bias is None else self.calibration_bias.tolist(),
            "background_labels": list(self.background_labels),
            "quadratic": None if self.quadratic is None else self.quadratic.tolist(),
        }

    def predict_scores(self, features: np.ndarray) -> np.ndarray:
        values = np.asarray(features)
        expected = (values.shape[0],) + self.feature_shape if values.ndim else ()
        if not expected or values.shape != expected:
            raise ValueError("formula output does not match the exported decision shape")
        values = values.reshape((values.shape[0], math.prod(self.feature_shape)))
        if self.complex_features:
            values = np.concatenate((values.real, values.imag), axis=1)
        elif np.iscomplexobj(values):
            raise ValueError("complex formula output supplied to a real decision rule")
        if not np.all(np.isfinite(values)):
            raise ValueError("non-finite formula output")
        with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
            normalized = (values - self.center) / self.scale
            logits = normalized @ self.weights + self.bias
            if self.quadratic is not None:
                logits = logits + (normalized * normalized) @ self.quadratic
            if self.calibration_scale is not None:
                logits = logits * self.calibration_scale + self.calibration_bias
        if not np.all(np.isfinite(logits)):
            raise FormulaError("Invalid numeric result at decision projection")
        return expit(logits)

    def decide_codes(
        self, scores: np.ndarray, valid: np.ndarray | None = None, *, multilabel: bool = False,
        target: str | None = None,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Fused decision kernel: ``(label mask [rows, labels], status code [rows])`` for every row at once.

        The same comparisons, in the same floating-point operations, as the
        row-by-row rule (thresholds, background competition, margins, target,
        multilabel), evaluated as whole-array masks. Status codes index
        ``STATUSES``.
        """
        scores = np.asarray(scores, dtype=np.float64)
        if scores.ndim != 2 or scores.shape[1] != len(self.labels):
            raise ValueError("decision scores must have one column per class")
        rows, width = scores.shape
        eligible = np.ones(rows, dtype=bool) if valid is None else np.asarray(valid, dtype=bool)
        if eligible.shape != (rows,):
            raise ValueError("invalid shape for history eligibility")
        if target is not None and (target not in self.labels or target in self.background_labels):
            raise ValueError("the target must be a non-background classifier label")
        background = np.isin(self.labels, self.background_labels)
        codes = np.full(rows, STATUS_CODE[UNKNOWN], dtype=np.int8)
        codes[~eligible] = STATUS_CODE[INSUFFICIENT_HISTORY]
        chosen = np.zeros((rows, width), dtype=bool)
        if not rows:
            return chosen, codes
        everywhere = np.arange(rows)
        with np.errstate(invalid="ignore"):
            active = eligible & np.all(np.isfinite(scores) & (scores >= 0) & (scores <= 1), axis=1)
            passed = scores >= self.thresholds
            accepted = passed & ~background
            if target is not None:
                accepted &= np.arange(width) == self.labels.index(target)
            active &= accepted.any(axis=1)
            # First maximum among the accepted classes (the row rule's argmax over ascending indices).
            best = np.argmax(np.where(accepted, scores, -np.inf), axis=1)
            best_score = scores[everywhere, best]
            background_score = np.max(np.where(passed & background, scores, -np.inf), axis=1)
            unknown = (background_score > best_score) & (background_score - best_score >= self.min_margin)
            background_close = np.isfinite(background_score) & (best_score - background_score < self.min_margin)
            others = scores.copy()
            others[everywhere, best] = -np.inf
            runner_up = np.max(others, axis=1)
            close = best_score - runner_up < self.min_margin
        undecided = active & ~unknown
        ambiguous = undecided & background_close
        undecided &= ~background_close
        if multilabel and target is None:
            recognized = undecided
            chosen[recognized] = accepted[recognized]
        else:
            ambiguous |= undecided & close
            recognized = undecided & ~close
            chosen[everywhere[recognized], best[recognized]] = True
        codes[ambiguous] = STATUS_CODE[AMBIGUOUS]
        codes[recognized] = STATUS_CODE[RECOGNIZED]
        return chosen, codes

    def decide_status(
        self, scores: np.ndarray, valid: np.ndarray | None = None, *, multilabel: bool = False,
        target: str | None = None,
    ) -> tuple[list[tuple[str, ...]], list[str]]:
        """Apply calibrated thresholds and explicit abstention to every observation."""
        chosen, codes = self.decide_codes(scores, valid, multilabel=multilabel, target=target)
        labels = self.labels
        decisions: list[tuple[str, ...]] = [()] * len(codes)
        for row in np.flatnonzero(chosen.any(axis=1)):
            decisions[row] = tuple(labels[index] for index in np.flatnonzero(chosen[row]))
        return decisions, [STATUSES[code] for code in codes.tolist()]

    def decide(self, scores: np.ndarray, *, multilabel: bool = False, target: str | None = None) -> list[tuple[str, ...]]:
        return self.decide_status(scores, multilabel=multilabel, target=target)[0]

    def predict(self, features: np.ndarray, *, multilabel: bool = False) -> list[tuple[str, ...]]:
        return self.decide(self.predict_scores(features), multilabel=multilabel)


@dataclass(frozen=True)
class RecognizerModel:
    """Only the chosen formula, spectral inputs and fitted coefficients."""

    expression: Node
    sources: Mapping[str, FeatureSpec]
    classifier: DecisionRule
    parameters: tuple[float, ...] = ()
    fast_hop: int = 1
    slow_ms: float = 30.0
    decision_ms: float = 30.0
    sample_rate: int | None = None
    precision: str = "float64"
    alignment: Mapping[str, Any] | None = None
    multilabel: bool = False
    joint_transform: Mapping[str, Any] | None = None
    artifact: Mapping[str, Any] | None = None
    target: str | None = None
    input_scale: str = "native"

    def __post_init__(self) -> None:
        if self.input_scale not in {"native", "full_scale"}:
            raise ValueError("input scale must be native or full_scale")
        names = self.expression.inputs()
        missing = set(names) - set(self.sources)
        if missing:
            raise ValueError(f"missing spectral sources: {sorted(missing)}")
        object.__setattr__(self, "sources", {name: self.sources[name] for name in sorted(names)})
        if self.alignment is not None:
            chosen = {name: {key: value for key, value in self.alignment[name].items() if key != "diagnostics"}
                      for name in self.sources if name in self.alignment}
            object.__setattr__(self, "alignment", chosen or None)
        if self.joint_transform is not None:
            laws = {name: law for name, law in self.joint_transform["laws"].items() if name in self.sources}
            object.__setattr__(self, "joint_transform", {"format": self.joint_transform["format"], "laws": laws} if laws else None)
        if self.artifact is not None:
            object.__setattr__(self, "artifact", dict(self.artifact))
        if any(source.property == "aligned_complex" and name not in (self.alignment or {})
               and name not in (self.joint_transform or {}).get("laws", {}) for name, source in self.sources.items()):
            raise ValueError("a selected aligned spectrum is missing its trained transformation")
        if not isinstance(self.classifier, DecisionRule):
            object.__setattr__(self, "classifier", DecisionRule.from_dict(self.classifier.to_dict()))
        if self.target is not None and (self.target not in self.classifier.labels or self.target in self.classifier.background_labels):
            raise ValueError("the target must be a non-background classifier label")
        parameters = tuple(float(value) for value in self.parameters)
        if any(not math.isfinite(value) for value in parameters):
            raise ValueError("non-finite formula coefficient")
        object.__setattr__(self, "parameters", parameters)
        if not isinstance(self.fast_hop, int) or self.fast_hop <= 0:
            raise ValueError("fast hop must be a positive number of samples")
        if not math.isfinite(self.slow_ms) or not math.isfinite(self.decision_ms) or self.slow_ms <= 0 or self.decision_ms <= 0:
            raise ValueError("flow and decision intervals must be finite and positive")
        if self.sample_rate is not None and (not isinstance(self.sample_rate, int) or self.sample_rate <= 0):
            raise ValueError("sample rate must be a positive integer or native")
        if self.precision not in {"float32", "float64"}:
            raise ValueError("unsupported precision")
        result = infer(self.expression, {name: source.type_spec() for name, source in self.sources.items()},
                       len(self.parameters), causal=True)
        if result.shape != self.classifier.feature_shape or (result.kind == "complex") != self.classifier.complex_features:
            raise ValueError("the formula result and exported decision rule disagree")

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> RecognizerModel:
        if data.get("version") != MODEL_VERSION:
            raise ValueError("unrecognized recognizer format version")
        return cls(
            Node.from_dict(data["expression"]),
            {name: FeatureSpec.from_dict(spec) for name, spec in data["sources"].items()},
            DecisionRule.from_dict(data["classifier"]), tuple(data["parameters"]),
            data["fast_hop"], data["slow_ms"], data["decision_ms"], data["sample_rate"],
            data["precision"], data.get("alignment"), bool(data.get("multilabel", False)),
            data.get("joint_transform"), data.get("artifact"), data.get("target"),
            data.get("input_scale", "native"),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": MODEL_VERSION, "expression": self.expression.to_dict(),
            "sources": {name: source.to_dict() for name, source in self.sources.items()},
            "classifier": self.classifier.to_dict(), "parameters": list(self.parameters),
            "fast_hop": self.fast_hop, "slow_ms": self.slow_ms, "decision_ms": self.decision_ms,
            "sample_rate": self.sample_rate, "precision": self.precision, "alignment": self.alignment,
            "multilabel": self.multilabel, "joint_transform": self.joint_transform,
            "artifact": self.artifact, "target": self.target, "input_scale": self.input_scale,
        }

    def pcm_input(self, pcm: np.ndarray, bits: int = 16) -> np.ndarray:
        """Convert signed integer PCM to the amplitude units this model was trained in."""
        values = np.asarray(pcm)
        if values.dtype.kind not in "iu":
            raise ValueError("pcm_input expects integer PCM samples")
        if self.input_scale == "native":
            return values.astype(np.float64)
        from .dataset import pcm_full_scale

        return pcm_full_scale(values, bits)

    def validate_rate(self, sample_rate: int) -> None:
        if not isinstance(sample_rate, (int, np.integer)) or sample_rate <= 0:
            raise ValueError("sample rate must be a positive integer")
        if self.sample_rate is not None and sample_rate != self.sample_rate:
            raise ValueError(f"model requires {self.sample_rate} Hz, received {sample_rate} Hz")

    def hop(self, sample_rate: int) -> int:
        self.validate_rate(sample_rate)
        return max(1, round(self.decision_ms * sample_rate / 1000))

    def flow_hop(self, source: FeatureSpec, sample_rate: int) -> int:
        return self.fast_hop if source.flow == "fast" else max(1, round(self.slow_ms * sample_rate / 1000))

    def history_samples(self, sample_rate: int) -> int:
        self.validate_rate(sample_rate)
        return required_history(self.sources, sample_rate, fast_hop=self.fast_hop, slow_ms=self.slow_ms)

    def history_valid(self, anchors: np.ndarray, sample_rate: int, offset: int = 0) -> np.ndarray:
        from .features import history_valid

        self.validate_rate(sample_rate)
        return history_valid(self.sources, anchors, sample_rate, fast_hop=self.fast_hop,
                             slow_ms=self.slow_ms, offset=offset)

    def make_extractor(self, *, device: str = "cpu", max_memory: int = 64 * 1024**2) -> FeatureExtractor:
        return FeatureExtractor(SpectralEngine(device=device, precision=self.precision, max_memory=max_memory),
                                fast_hop=self.fast_hop, slow_ms=self.slow_ms)

    def anchors(self, frames: int, sample_rate: int) -> np.ndarray:
        return np.arange(0, frames, self.hop(sample_rate), dtype=np.int64)

    def predict_scores(
        self, samples: np.ndarray, sample_rate: int, anchors: np.ndarray | None = None, *,
        offset: int = 0, extractor: FeatureExtractor | None = None,
    ) -> np.ndarray:
        self.validate_rate(sample_rate)
        if not isinstance(offset, (int, np.integer)) or offset < 0:
            raise ValueError("audio offset must be a nonnegative sample index")
        if anchors is None:
            anchors = self.anchors(len(samples) + offset, sample_rate)
            anchors = anchors[anchors >= offset]
        anchors = np.asarray(anchors, dtype=np.int64)
        if anchors.ndim != 1 or np.any((anchors < offset) | (anchors >= len(samples) + offset)):
            raise ValueError("decision anchors must index the supplied sample interval")
        scores = np.full((len(anchors), len(self.classifier.labels)), np.nan)
        available = np.flatnonzero(self.history_valid(anchors, sample_rate, offset))
        if len(available):
            if extractor is None:
                extractor = self.make_extractor()
            inputs = extractor.inputs(samples, sample_rate, self.sources, anchors[available], offset=offset)

            def score_rows(begin: int, end: int) -> None:
                group = {name: values[begin:end] for name, values in inputs.items()}
                try:
                    scores[available[begin:end]] = self.score_inputs(group, end - begin, sample_rate=sample_rate)
                except FormulaError as exc:
                    if not str(exc).startswith(("Invalid numeric result", "Invalid numerical domain", "Formula produced a nonfinite")):
                        raise
                    # Domain errors do not erase other valid observations in a block.
                    if end - begin > 1:
                        middle = (begin + end) // 2
                        score_rows(begin, middle)
                        score_rows(middle, end)

            score_rows(0, len(available))
        return scores

    def score_inputs(self, inputs: Mapping[str, np.ndarray], count: int,
                     *, sample_rate: int | None = None) -> np.ndarray:
        rate = sample_rate if sample_rate is not None else self.sample_rate
        if self.alignment:
            # Alignment is an auxiliary deterministic pre-transform fitted using training data.
            inputs = apply_alignment(inputs, self.alignment, sources=self.sources, sample_rate=rate,
                                     fast_hop=self.fast_hop, slow_ms=self.slow_ms)
        if self.joint_transform:
            from .end_to_end import JointTransform

            inputs = JointTransform.from_dict(self.joint_transform).apply(inputs)
        specs = {name: source.type_spec(rate or 16000, self.fast_hop, self.slow_ms)
                 for name, source in self.sources.items()}
        values = evaluate(self.expression, inputs, self.parameters, specs=specs)
        if not self.sources:
            values = np.broadcast_to(values, (count,) + self.classifier.feature_shape)
        return self.classifier.predict_scores(values)

    def predict(self, samples: np.ndarray, sample_rate: int, anchors: np.ndarray | None = None,
                *, multilabel: bool | None = None) -> list[tuple[str, ...]]:
        return self.predict_status(samples, sample_rate, anchors, multilabel=multilabel)[0]

    def predict_status(self, samples: np.ndarray, sample_rate: int, anchors: np.ndarray | None = None, *,
                       multilabel: bool | None = None) -> tuple[list[tuple[str, ...]], list[str]]:
        if anchors is None:
            anchors = self.anchors(len(samples), sample_rate)
        scores = self.predict_scores(samples, sample_rate, anchors)
        return self.decide_status(scores, self.history_valid(anchors, sample_rate), multilabel=multilabel)

    def decide_status(self, scores: np.ndarray, valid: np.ndarray | None = None, *,
                      multilabel: bool | None = None) -> tuple[list[tuple[str, ...]], list[str]]:
        return self.classifier.decide_status(scores, valid, target=self.target,
                                             multilabel=self.multilabel if multilabel is None else multilabel)

    def decide_codes(self, scores: np.ndarray, valid: np.ndarray | None = None, *,
                     multilabel: bool | None = None) -> tuple[np.ndarray, np.ndarray]:
        return self.classifier.decide_codes(scores, valid, target=self.target,
                                            multilabel=self.multilabel if multilabel is None else multilabel)


class _StreamFourier(SpectralEngine):
    """Reuse overlapping absolute rows across contiguous blocks of the same stream."""

    def __init__(self, device: str, precision: str, max_memory: int) -> None:
        self._stream_limit = max_memory // 8
        super().__init__(device=device, precision=precision, max_memory=max_memory - self._stream_limit,
                         cache_bytes=0)
        self._last_tiles: OrderedDict = OrderedDict()
        self._stream_cache_bytes = 0

    @staticmethod
    def _bytes(tile) -> int:
        return tile.anchors.nbytes + tile.coefficients.nbytes

    def clear_cache(self) -> None:
        super().clear_cache()
        self._last_tiles.clear()
        self._stream_cache_bytes = 0

    def at(self, samples, sample_rate, spec, anchors, *, identity=None, origin=0,
           device_resident=False, device_id=None, _reuse=None):
        key = (sample_rate, spec.size, spec.window, spec.alignment, device_resident, device_id)
        previous = self._last_tiles.get(key)
        # A stream owns immutable samples at each seen absolute index. The engine
        # can reuse rows by anchor independently of the shape or origin of the block.
        tile = super().at(samples, sample_rate, spec, anchors, identity=0, origin=origin,
                          device_resident=device_resident, device_id=device_id, _reuse=previous)
        old = self._last_tiles.pop(key, None)
        if old is not None:
            self._stream_cache_bytes -= self._bytes(old)
        size = self._bytes(tile)
        if size <= self._stream_limit:
            self._last_tiles[key] = tile
            self._stream_cache_bytes += size
            while self._stream_cache_bytes > self._stream_limit:
                _, evicted = self._last_tiles.popitem(last=False)
                self._stream_cache_bytes -= self._bytes(evicted)
        self.stats["cache_bytes"] = self._stream_cache_bytes
        return tile


class StreamingRecognizer:
    """Incremental causal predictions with bounded retained audio and block invariance."""

    def __init__(
        self, model: RecognizerModel, sample_rate: int, channels: int = 1, *, hop: int | None = None,
        device: str = "cpu", max_memory: int = 64 * 1024**2, multilabel: bool | None = None,
        block_frames: int = 4096,
    ) -> None:
        model.validate_rate(sample_rate)
        if not isinstance(channels, int) or channels <= 0:
            raise ValueError("channels must be a positive integer")
        if any(source.channel >= channels for source in model.sources.values()):
            raise ValueError("audio is missing a source channel required by the formula")
        self.hop = model.hop(sample_rate) if hop is None else hop
        if not isinstance(self.hop, int) or self.hop <= 0:
            raise ValueError("decision hop must be a positive integer")
        if not isinstance(block_frames, int) or block_frames <= 0:
            raise ValueError("block size must be a positive integer")
        self.model = model
        self.sample_rate = sample_rate
        self.channels = channels
        self.history = max(1, model.history_samples(sample_rate))
        self.multilabel = model.multilabel if multilabel is None else multilabel
        self.extractor = FeatureExtractor(_StreamFourier(device, model.precision, max_memory),
                                          fast_hop=model.fast_hop, slow_ms=model.slow_ms)
        self.block_frames = block_frames
        self.dtype = np.float32 if model.precision == "float32" else np.float64
        self._tail = np.empty((0, channels), dtype=self.dtype)
        self._next_anchor = 0
        self._samples = 0
        self._evaluations = 0
        self._elapsed = 0.0
        self._peak_audio_bytes = 0
        self._oom_retries = 0
        self._statuses = {name: 0 for name in (RECOGNIZED, UNKNOWN, AMBIGUOUS, INSUFFICIENT_HISTORY)}
        self._estimated_ops_per_decision = self._operation_budget()

    def _operation_budget(self) -> float:
        specs = {name: source.type_spec(self.sample_rate, self.model.fast_hop, self.model.slow_ms)
                 for name, source in self.model.sources.items()}
        formula = infer(self.model.expression, specs, len(self.model.parameters), causal=True)
        transforms = set()
        for source in self.model.sources.values():
            if source.property == "frequency":
                continue
            hop = self.model.flow_hop(source, self.sample_rate)
            required = source.memory_samples(self.sample_rate, self.model.fast_hop, self.model.slow_ms)
            ancestors = (required - source.size - hop + 1) // hop + 1
            for lag in range(source.lag, ancestors):
                transforms.add((source.size, source.window, hop, lag))
        fft = sum((5 * size * math.log2(size) + size) * self.channels for size, *_ in transforms)
        width, classes = self.model.classifier.weights.shape
        projection = 2 * width + (2 * width + 4) * classes
        if self.model.classifier.quadratic is not None:
            projection += width + 2 * width * classes
        return fft + formula.cost + projection

    def push(self, samples: np.ndarray) -> list[dict[str, Any]]:
        if np.iscomplexobj(samples):
            raise ValueError("stream input must contain real PCM samples")
        samples = np.asarray(samples)
        if samples.ndim == 1 and self.channels == 1:
            samples = samples[:, None]
        if samples.ndim != 2 or samples.shape[1] != self.channels:
            raise ValueError("invalid stream PCM channel layout")
        start = perf_counter()
        frames = []
        beginning = 0
        block_frames = self.block_frames
        while beginning < len(samples):
            block = samples[beginning:beginning + block_frames]
            if not np.all(np.isfinite(block)):
                raise ValueError("non-finite stream PCM")
            offset = self._samples - len(self._tail)
            pending = np.concatenate((self._tail, block.astype(self.dtype, copy=False)), axis=0)
            self._peak_audio_bytes = max(self._peak_audio_bytes, pending.nbytes + self._tail.nbytes)
            end = self._samples + len(block)
            anchors = np.arange(self._next_anchor, end, self.hop, dtype=np.int64)
            if len(anchors):
                try:
                    scores = self.model.predict_scores(pending, self.sample_rate, anchors, offset=offset,
                                                      extractor=self.extractor)
                except MemoryError:
                    self.extractor.engine.clear_cache()
                    if len(block) == 1:
                        raise
                    block_frames = max(1, len(block) // 2)
                    self.block_frames = min(self.block_frames, block_frames)
                    self._oom_retries += 1
                    continue
                except Exception:
                    self.extractor.engine.clear_cache()
                    raise
                available = self.model.history_valid(anchors, self.sample_rate, offset)
                decisions, statuses = self.model.decide_status(scores, available, multilabel=self.multilabel)
                for anchor, distribution, labels, status in zip(anchors, scores, decisions, statuses):
                    self._statuses[status] += 1
                    probability = [float(value) if np.isfinite(value) else None for value in distribution]
                    frames.append({
                        "sample": int(anchor), "time_seconds": float(anchor / self.sample_rate),
                        "status": status, "labels": list(labels),
                        "scores": dict(zip(self.model.classifier.labels, probability)),
                    })
                self._next_anchor = int(anchors[-1] + self.hop)
                self._evaluations += len(anchors)
            self._samples = end
            beginning += len(block)
            retained = min(self.history - 1, len(pending))
            self._tail = pending[-retained:].copy() if retained else np.empty((0, self.channels), dtype=self.dtype)
        self._elapsed += perf_counter() - start
        return frames

    def metrics(self) -> dict[str, Any]:
        audio_seconds = self._samples / self.sample_rate
        return {
            "samples": self._samples, "evaluations": self._evaluations,
            "audio_seconds": audio_seconds, "compute_seconds": self._elapsed,
            "decision_interval_seconds": self.hop / self.sample_rate,
            "lookahead_samples": 0, "algorithmic_lookahead_seconds": 0.0,
            "history_samples": self.history, "history_span_seconds": (self.history - 1) / self.sample_rate,
            "retained_audio_bytes": self._tail.nbytes, "peak_audio_working_bytes": self._peak_audio_bytes,
            "real_time_factor": self._elapsed / audio_seconds if audio_seconds else None,
            "estimated_max_operations_per_decision": self._estimated_ops_per_decision,
            "estimated_max_operations_per_sample": self._estimated_ops_per_decision / self.hop,
            "estimated_max_operations_per_audio_second": self._estimated_ops_per_decision * self.sample_rate / self.hop,
            "stream_instances_measured": 1, "oom_retries": self._oom_retries,
            "decision_statuses": dict(self._statuses),
            "coverage": self._statuses[RECOGNIZED] / self._evaluations if self._evaluations else None,
            "history_coverage": (self._evaluations - self._statuses[INSUFFICIENT_HISTORY]) / self._evaluations
                                if self._evaluations else None,
            "fourier_counters": dict(self.extractor.engine.stats),
        }
