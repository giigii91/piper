"""Reverse-mode optimization of causal Fourier laws and symbolic decisions.

Version 2.1 training engine
---------------------------
The previous engine optimized every block with one fixed Adam learning rate on
a fixed random subset of at most ``max_rows`` observations, returned the last
iterate even when the loss had risen, and applied its stability penalties only
to classifier logits. This module replaces that loop with:

* epoch-wise, class-stratified, record-preserving mini-batches over *all*
  training observations, with gradient accumulation and unbiased batch
  estimates of the same full objective that is monitored;
* parameter groups (decision, AST, warp, gain/phase, matrices) with their own
  learning rates, warm-up + cosine schedule, per-group gradient clipping,
  non-finite rollback, plateau restarts from the best state and early stopping;
* best-state tracking that includes the initial configuration, so a fit is
  never returned worse than where it started;
* a convex warm start (and final polish) of the decision head, so spectral
  gradients are computed against a meaningful decision from step one;
* representation-level objectives on the formula outputs (all-pairs class
  separation, speaker invariance) in addition to the decision objectives;
* complete checkpoints (parameters, optimizer moments, schedule, RNG, batch
  cursor, best state) with exact resume;
* experimental comparison of optimizers on the same budget;
* a population of coefficient sets and several formulas optimized on the same
  mini-batches;
* verified mixed precision, OOM back-off, double-buffered host->device
  transfers and multi-device sharding.

Labels, speakers, conditions and recordings only shape the objective. The fitted
law at inference consumes spectra alone.
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import asdict, dataclass, replace
from math import log, prod
from pathlib import Path
from time import perf_counter
from typing import Mapping, Sequence

import numpy as np

from .ast import FormulaError, Node, Spec, _apply, infer, operation_spec
from .optimize import (ConstantFeatures, FormulaModel, _node_paths, _targets, _weighted_samples, fit_model,
                       resolve_decision)
from .failures import InsufficientData
from .pipeline import event_done

OPTIMIZERS = ("adam", "adamw", "sgd", "lbfgs")
DEFAULT_GROUP_LR = {"classifier": 1.0, "ast": 1.0, "gain_phase": 1.0, "matrix": 1.0, "warp": 1.0}


# Values that options introduced in 2.6.2 had implicitly in checkpoints written before them
# (the 2.6.1 schedule); a checkpoint is resumed only under the configuration that wrote it.
LEGACY_CHECKPOINT_DEFAULTS = {"schedule_revision": 1, "decision_fallback": "off", "min_epochs": 0.0,
                              "max_epochs": 10.0, "min_steps": 40, "max_steps": 2000, "plateau_tolerance": 5e-3,
                              "lr_reference": 0.035, "lr_candidates": [3.0, 1.0, 0.3, 0.1], "lr_probe_steps": 0}


@dataclass(frozen=True)
class JointConfig:
    # Budget and structure.
    # "auto": adaptive budget measured in epochs of the TRAIN rows (see _plan); an integer is a
    # fixed number of optimizer updates (2.6.1 default: 80, often less than one epoch).
    steps: int | str = "auto"
    mode: str = "joint"                  # joint | alternating
    rank: int = 2
    degree: int = 2
    seed: int = 0
    gradient_check: bool = True
    bounds: float = 4.0                  # bound for law and AST coefficients
    classifier_bound: float = 16.0
    interpolation: str = "cubic"         # cubic (C1 in warp positions) | linear (legacy)
    # Data usage.
    sampling: str = "epochs"             # epochs: all rows over epochs | fixed: legacy subset
    max_rows: int | None = None          # fixed: subset size; epochs: alias of batch_size
    batch_size: int = 512                # rows per optimizer update (statistical batch)
    micro_batch: int | str | None = None  # rows per forward pass; "auto" measures throughput
    # Optimizer and schedule.
    optimizer: str = "adam"              # adam | adamw | sgd | lbfgs | compare
    compare: tuple[str, ...] = ("adam", "adamw", "sgd")
    compare_fraction: float = 0.3
    learning_rate: float | str = "auto"  # "auto": deterministic short probe of lr_reference x lr_candidates
    lr_reference: float = 0.035
    lr_candidates: tuple[float, ...] = (3.0, 1.0, 0.3, 0.1)
    lr_probe_steps: int = 0              # 0: a quarter epoch, clipped to [4, 16] updates per candidate
    group_lr: Mapping[str, float] | None = None
    weight_decay: float = 1e-3           # used by adamw and sgd
    momentum: float = 0.9
    schedule: str = "constant"           # constant | warmup_cosine (measured worse at 80 steps)
    warmup: float = 0.05
    min_lr_ratio: float = 0.1
    clip_norm: float = 1.0               # per parameter group; 0 disables
    # Monitoring, selection and restarts.
    eval_every: int | str = "auto"       # "auto"/0: about four evaluations per epoch (at least 16 per run)
    patience: int | str = "auto"         # evaluations without improvement; "auto": about one epoch
    restarts: int | str = "auto"         # "auto": 1 with the adaptive budget, 2 with a fixed one
    restart_decay: float = 0.5
    restart_noise: float = 0.02
    min_delta: float = 1e-4
    # Adaptive budget. No early stop and no restart before min_epochs (capped by the budget):
    # 2.6.1 stopped after 60 of 80 updates (< 1 epoch) and restored the initial state.
    min_epochs: float = 2.0
    max_epochs: float = 10.0
    min_steps: int = 40
    max_steps: int = 2000
    plateau_tolerance: float = 5e-3      # adaptive budget: relative improvement of the best monitor per epoch
    # "auto": when training left the decision at its starting (constant) state, a convex decision is
    # fitted on the TRAIN representation and kept if it lowers the monitored objective.
    decision_fallback: str = "auto"
    # 1: the 2.6.1 schedule (fixed steps, eval_every=steps//16, no epoch gate), used only to resume
    # checkpoints written before 2.6.2; 2: epoch-aware schedule.
    schedule_revision: int = 2
    monitor: str = "auto"                # auto | train | speaker_holdout
    monitor_fraction: float = 0.2
    monitor_rows: int = 2048             # cap for the deterministic TRAIN monitor subset
    # Decision head and objective.
    # auto: quadratic for narrow (<= 32) or complex-valued outputs, affine otherwise. 2.6.1 used
    # "linear" here, which makes the zero rule optimal for a raw complex spectrum (REMEDIERE-2.6.2 §8).
    decision: str = "auto"
    warm_start: bool = False             # convex warm start of the decision (measured worse over 3 seeds)
    polish: bool = False                 # convex refit of the decision at the end (measured worse)
    balance: str = "initial"             # initial | none
    ema: float = 0.0                     # feature standardization momentum (0: frozen; >0 measured worse)
    average: float = 0.0                 # Polyak/EMA decay of the parameters; the monitor also scores the average
    population: int = 1
    # Numerics and hardware.
    precision: str = "float64"           # float64 | float32 | auto (verified against float64)
    precision_tolerance: float = 1e-4
    compile: str = "off"                 # off | auto | on (torch.compile, CUDA cc >= 7.0 for auto)
    resident: str = "auto"               # auto | device | host
    hardware_profile: str = "auto"       # auto: device-dependent safe defaults (see _apply_hardware_profile) | off
    # Checkpoints.
    checkpoint: str | None = None
    checkpoint_every: int = 0
    resume: bool = False
    stop_after: int | None = None        # testing aid: interrupt after this many updates
    representation_rows: int = 4096
    input_cache_mb: float | None = None  # inputs/RFFT shared by all members in one update; None: automatic
    batch_unit: int = 2                  # consecutive rows of one recording kept together (0: whole recording)
    # Aggregation of the representation separation over class pairs: None is the
    # arithmetic mean of the pair penalties (2.6.0); a positive temperature T uses
    # the log-mean-exp T*log(mean(exp(penalty/T))), which lies between that mean
    # and the worst pair and cannot be lowered by trading one pair for others.
    pair_temperature: float | None = None

    def __post_init__(self):
        if self.mode not in {"joint", "alternating"}:
            raise ValueError("joint fitting mode must be joint or alternating")
        for name in ("steps", "learning_rate", "eval_every", "patience", "restarts"):
            value = getattr(self, name)
            if isinstance(value, str) and value != "auto":
                raise ValueError(f"{name} must be a number or auto")
        if (self.steps != "auto" and (isinstance(self.steps, bool) or int(self.steps) != self.steps or self.steps < 1)) \
                or self.rank < 0 or self.degree < 1 or self.seed < 0:
            raise ValueError("invalid joint fitting steps, rank, degree or seed")
        if self.eval_every != "auto" and self.eval_every < 0:
            raise ValueError("eval_every must be nonnegative or auto")
        if not (0 <= self.min_epochs <= self.max_epochs and self.max_epochs > 0 and 1 <= self.min_steps <= self.max_steps):
            raise ValueError("invalid adaptive budget (min/max epochs or steps)")
        if not (np.isfinite(self.plateau_tolerance) and self.plateau_tolerance >= 0) or self.lr_probe_steps < 0:
            raise ValueError("invalid plateau tolerance or probe length")
        if not self.lr_candidates or any(not np.isfinite(v) or v <= 0 for v in self.lr_candidates) or self.lr_reference <= 0:
            raise ValueError("learning-rate candidates and reference must be positive")
        if self.decision_fallback not in {"auto", "off"} or self.schedule_revision not in {1, 2}:
            raise ValueError("decision_fallback must be auto or off; schedule_revision 1 or 2")
        if self.max_rows is not None and self.max_rows < 2:
            raise ValueError("a sampled joint aggregate needs at least two rows")
        if self.sampling not in {"epochs", "fixed"} or self.interpolation not in {"cubic", "linear"}:
            raise ValueError("unknown sampling or interpolation")
        if self.optimizer not in (*OPTIMIZERS, "compare") or set(self.compare) - set(OPTIMIZERS):
            raise ValueError(f"optimizer must be one of {OPTIMIZERS} or compare")
        if self.schedule not in {"warmup_cosine", "constant"} or self.balance not in {"initial", "none"}:
            raise ValueError("unknown schedule or balance")
        if self.monitor not in {"auto", "train", "speaker_holdout"} or self.decision not in {"auto", "linear", "quadratic"}:
            raise ValueError("unknown monitor or decision")
        if self.precision not in {"float64", "float32", "auto"} or self.compile not in {"off", "auto", "on"}:
            raise ValueError("unknown precision or compile mode")
        if self.resident not in {"auto", "device", "host"}:
            raise ValueError("unknown residency")
        if self.hardware_profile not in {"auto", "off"}:
            raise ValueError("hardware_profile must be auto or off")
        numbers = [self.bounds, self.classifier_bound] + ([] if self.learning_rate == "auto" else [self.learning_rate])
        if not np.isfinite(numbers).all() or min(numbers) <= 0:
            raise ValueError("joint learning rate and bounds must be finite and positive")
        if (self.batch_size < 2 or self.population < 1 or (self.patience != "auto" and self.patience < 1)
                or (self.restarts != "auto" and self.restarts < 0)):
            raise ValueError("invalid batch, population, patience or restarts")
        if not 0 <= self.warmup < 1 or not 0 < self.min_lr_ratio <= 1 or not 0 < self.compare_fraction < 1:
            raise ValueError("invalid warmup, minimum LR ratio or comparison fraction")
        if not 0 <= self.average < 1:
            raise ValueError("parameter averaging decay must lie in [0, 1)")
        if not 0 <= self.ema <= 1 or not 0 < self.monitor_fraction < 1 or self.clip_norm < 0 or self.monitor_rows < 2 or self.batch_unit < 0:
            raise ValueError("invalid EMA, monitor fraction or clip norm")
        if isinstance(self.micro_batch, str) and self.micro_batch != "auto":
            raise ValueError("micro_batch must be an integer, auto or None")
        if isinstance(self.micro_batch, int) and self.micro_batch < 1:
            raise ValueError("micro_batch must be positive")
        if self.input_cache_mb is not None and not (np.isfinite(self.input_cache_mb) and self.input_cache_mb >= 0):
            raise ValueError("input_cache_mb must be a nonnegative number or None")
        if self.pair_temperature is not None and not (np.isfinite(self.pair_temperature) and self.pair_temperature > 0):
            raise ValueError("pair_temperature must be None or a positive number")
        if self.group_lr is not None and (set(self.group_lr) - set(DEFAULT_GROUP_LR)
                                          or any(not np.isfinite(v) or v < 0 for v in self.group_lr.values())):
            raise ValueError(f"group_lr keys must be among {sorted(DEFAULT_GROUP_LR)}")

    @property
    def rows_per_update(self):
        return self.max_rows if self.sampling == "epochs" and self.max_rows is not None else self.batch_size

    def to_dict(self):
        data = asdict(self)
        data["compare"] = list(self.compare)
        data["lr_candidates"] = list(self.lr_candidates)
        data["group_lr"] = dict(self.group_lr) if self.group_lr is not None else None
        return data


class _TorchArray:
    """NumPy-shaped operations used by the shared AST and spectral laws.

    ``precision="float32"`` maps the nominal float64/complex128 names to
    float32/complex64 so that every literal created through this namespace
    follows the reduced precision instead of silently promoting the graph.
    """

    def __init__(self, torch, device, precision="float64"):
        self.torch, self.device = torch, device
        self.linalg = self
        single = precision == "float32"
        self.float64 = torch.float32 if single else torch.float64
        self.complex128 = torch.complex64 if single else torch.complex128
        self.int64 = torch.int64

    def asarray(self, array, dtype=None):
        if isinstance(array, self.torch.Tensor):
            return array.to(device=self.device, dtype=dtype)
        if type(array).__module__.startswith("cupy"):
            return self.torch.from_dlpack(array).to(device=self.device, dtype=dtype)
        array = np.asarray(array)
        default = self.complex128 if np.iscomplexobj(array) else self.float64 if array.dtype.kind == "f" else None
        if not array.flags.writeable or any(stride < 0 for stride in array.strides):
            array = array.copy()
        return self.torch.as_tensor(array, dtype=dtype or default, device=self.device)

    def linspace(self, lo, hi, count):
        return self.torch.linspace(lo, hi, count, device=self.device, dtype=self.float64)

    def concatenate(self, arrays, axis=0):
        return self.torch.cat(tuple(arrays), dim=axis)

    def stack(self, arrays, axis=0):
        return self.torch.stack(tuple(arrays), dim=axis)

    def norm(self, value, axis=-1):
        return self.torch.linalg.vector_norm(value, dim=axis)

    def clip(self, value, lo, hi):
        return self.torch.clamp(value, min=lo, max=hi)

    def take_along_axis(self, value, index, axis):
        return self.torch.take_along_dim(value, index, dim=axis)

    def matmul(self, a, b):
        dtype = self.torch.promote_types(a.dtype, b.dtype)
        return a.to(dtype=dtype) @ b.to(dtype=dtype)

    def einsum(self, expression, *operands):
        dtype = operands[0].dtype
        for operand in operands[1:]:
            dtype = self.torch.promote_types(dtype, operand.dtype)
        return self.torch.einsum(expression, *(operand.to(dtype=dtype) for operand in operands))

    def maximum(self, a, b):
        return self.torch.maximum(a, self.asarray(b, a.dtype))

    def diagonal(self, a, axis1, axis2):
        return self.torch.diagonal(a, dim1=axis1, dim2=axis2)

    def trace(self, a, axis1, axis2):
        return self.diagonal(a, axis1, axis2).sum(dim=-1)

    def imag(self, a):
        return a.imag if a.is_complex() else self.torch.zeros_like(a)

    def __getattr__(self, name):
        aliases = {"arctan2": "atan2", "broadcast_arrays": "broadcast_tensors", "conj": "conj", "det": "det"}
        return getattr(self.torch, aliases.get(name, name))


def _matmul(xp, a, b):
    return xp.matmul(a, b)


def _stats(xp, value, reference):
    # The scale is learned only on TRAIN and prevents overflow in energy moments.
    scaled = value / reference
    energy = xp.abs(scaled) ** 2
    _, times, bins = value.shape
    f = xp.linspace(-1.0, 1.0, bins) if bins > 1 else xp.asarray([0.0])
    t = xp.linspace(-1.0, 1.0, times) if times > 1 else xp.asarray([0.0])
    total = xp.sum(energy, axis=(-2, -1)) + 1e-12
    fm = xp.sum(energy * f, axis=(-2, -1)) / total
    tm = xp.sum(energy * t[:, None], axis=(-2, -1)) / total
    spread = xp.sum(energy * f ** 2, axis=(-2, -1)) / total
    level = xp.tanh(xp.log(total / (times * bins) + 1e-12) / 4)
    if times > 1:
        cross = xp.sum(scaled[:, 1:] * xp.conj(scaled[:, :-1]), axis=(-2, -1)) / total
        phase = xp.imag(cross)
    else:
        phase = xp.zeros_like(total)
    return xp.stack((xp.ones_like(total), level, fm, tm, spread, phase), axis=1), t, f


def _axis_warp(xp, context, coefficients, perpendicular, length, degree):
    if length <= 1:
        return None
    grid = xp.linspace(-1 + 1 / (length - 1), 1 - 1 / (length - 1), length - 1)
    basis = xp.stack(tuple(grid ** order for order in range(1, degree + 1)))
    potential = _matmul(xp, context, coefficients).reshape(-1, 2, degree)
    logits = _matmul(xp, potential, basis)
    logits = logits[:, 0:1, :] + logits[:, 1:2, :] * perpendicular[None, :, None]
    spacing = xp.exp(1.5 * xp.tanh(logits))
    position = xp.cumsum(spacing, axis=-1)
    position = (length - 1) * position / position[..., -1:]
    return xp.concatenate((xp.zeros_like(position[..., :1]), position), axis=-1)


def _linear_sample(xp, value, position):
    if position is None:
        return value
    length = value.shape[-1]
    lower = xp.clip(xp.floor(position), 0, length - 2)
    index = xp.asarray(lower, dtype=xp.int64)
    frac = position - lower
    a = xp.take_along_axis(value, index, axis=-1)
    b = xp.take_along_axis(value, index + 1, axis=-1)
    return a + frac * (b - a)


def _cubic_sample(xp, value, position):
    """Keys cubic convolution (a = -1/2): C1 in the sampling position.

    Piecewise-linear interpolation has a derivative with respect to the warped
    position that jumps at every grid point. Warp gradients then change sign
    discontinuously, which feeds oscillations. The cubic kernel removes those
    jumps and interpolates exactly at integer positions. Indices are clamped
    at the borders, i.e. the edge sample is repeated.
    """
    if position is None:
        return value
    length = value.shape[-1]
    if length < 2:
        return value
    base = xp.clip(xp.floor(position), 0, length - 2)
    t = position - base
    index = xp.asarray(base, dtype=xp.int64)
    taps = [xp.take_along_axis(value, xp.clip(index + offset, 0, length - 1), axis=-1) for offset in (-1, 0, 1, 2)]
    t2, t3 = t * t, t * t * t
    w0 = -0.5 * t3 + t2 - 0.5 * t
    w1 = 1.5 * t3 - 2.5 * t2 + 1.0
    w2 = -1.5 * t3 + 2.0 * t2 + 0.5 * t
    w3 = 0.5 * t3 - 0.5 * t2
    return w0 * taps[0] + w1 * taps[1] + w2 * taps[2] + w3 * taps[3]


def _law(xp, value, params, degree, reference, layout, enabled, interpolation="linear"):
    sample = _cubic_sample if interpolation == "cubic" else _linear_sample
    original_shape = value.shape
    value = value[:, None, :] if layout == "frequency" else value
    _, times, bins = value.shape
    context, t, f = _stats(xp, value, reference)
    if "frequency" in params:
        value = sample(xp, value, _axis_warp(xp, context, params["frequency"], t, bins, degree))
    if "time" in params:
        transposed = xp.swapaxes(value, -1, -2)
        transformed = sample(xp, transposed, _axis_warp(xp, context, params["time"], f, times, degree))
        value = xp.swapaxes(transformed, -1, -2)
    # Local time-frequency polynomials are multiplied by signal-dependent scalars.
    t_grid = t[:, None] + xp.zeros_like(f)[None, :]
    f_grid = xp.zeros_like(t)[:, None] + f[None, :]
    fields = [xp.ones_like(t_grid)]
    for order in range(1, degree + 1):
        fields.extend(t_grid ** i * f_grid ** (order - i) for i in range(order + 1))
    surface = xp.stack(tuple(fields), axis=0).reshape(len(fields), -1)
    if "amplitude" in enabled and "amplitude" in params:
        gain = _matmul(xp, _matmul(xp, context, params["amplitude"]), surface).reshape(-1, times, bins)
        value = value * xp.exp(2 * xp.tanh(gain))
    if "phase" in enabled and "phase" in params:
        phase = _matmul(xp, _matmul(xp, context, params["phase"]), surface).reshape(-1, times, bins)
        value = value * xp.exp(1j * np.pi * xp.tanh(phase))
    for dimension, key in ((bins, "spectral_matrix"), (times, "temporal_matrix")):
        if key not in enabled or dimension < 2 or key + "_in" not in params:
            continue
        transposed = xp.swapaxes(value, -1, -2) if key == "temporal_matrix" else value
        correction = _matmul(xp, _matmul(xp, transposed, params[key + "_in"]), params[key + "_out"])
        gate = 1 + 0.5 * xp.tanh(_matmul(xp, context, params[key + "_gate"]))
        transposed = transposed + 0.2 * gate[:, None, :] * correction
        value = xp.swapaxes(transposed, -1, -2) if key == "temporal_matrix" else transposed
    return value.reshape(original_shape)


LAW_BLOCKS = frozenset({"frequency", "time", "amplitude", "phase", "spectral_matrix", "temporal_matrix"})


@dataclass(frozen=True)
class JointTransform:
    laws: Mapping[str, dict]

    def apply(self, inputs, *, xp=np):
        result = dict(inputs)
        for name in set(inputs).intersection(self.laws):
            law = self.laws[name]
            params = {key: xp.asarray(value, dtype=xp.float64) for key, value in law["coefficients"].items()}
            result[name] = _law(xp, xp.asarray(inputs[name]), params, law["degree"], law["reference"],
                                law["layout"], frozenset(law["enabled"]), law.get("interpolation", "linear"))
        return result

    def to_dict(self):
        return {"format": "joint_spectral_v1", "laws": dict(self.laws)}

    @classmethod
    def from_dict(cls, data):
        if data.get("format") != "joint_spectral_v1":
            raise ValueError("unsupported joint spectral transform format")
        for law in data["laws"].values():
            if law["layout"] not in {"frequency", "time-frequency"} or law["degree"] < 1:
                raise ValueError("invalid spectral law layout or degree")
            if not np.isfinite(law["reference"]) or law["reference"] <= 0 or set(law["enabled"]) - LAW_BLOCKS:
                raise ValueError("invalid spectral law scale or action")
            if law.get("interpolation", "linear") not in {"linear", "cubic"}:
                raise ValueError("invalid spectral law interpolation")
            if any(not np.isfinite(values).all() for values in law["coefficients"].values()):
                raise ValueError("invalid spectral law coefficients")
        return cls(data["laws"])


@dataclass(frozen=True)
class JointFit:
    model: FormulaModel
    parameters: tuple[float, ...]
    transform: JointTransform
    diagnostics: dict


def tapered_pcm_frames(samples, sample_rate, source, anchors, *, fast_hop=1, slow_ms=30.0, precision="float64"):
    """Gather real causal PCM windows with the reference Fourier taper."""
    from .fourier import WindowSpec, window_values

    values = np.asarray(samples)
    if values.ndim == 1:
        values = values[:, None]
    anchors = np.asarray(anchors, dtype=np.int64)
    if values.ndim != 2 or source.channel >= values.shape[1] or anchors.ndim != 1:
        raise ValueError("unsupported signal or anchor shape for causal FFT replay")
    if source.bin is not None or source.hz is not None or source.property not in {"complex", "aligned_complex"}:
        raise ValueError("differentiable replay requires a full complex Fourier source")
    ends = source.window_ends(anchors, sample_rate, fast_hop, slow_ms)
    starts = ends - source.size + 1
    if np.any((starts < 0) | (ends >= len(values))):
        raise ValueError("causal FFT replay requires real complete windows")
    taper = window_values(WindowSpec(source.size, 1, source.window, alignment="causal"), precision)
    indices = starts[..., None] + np.arange(source.size, dtype=np.int64)
    result = values[indices, source.channel].astype(precision, copy=False) * taper
    result = result[:, 0] if source.history == 1 else result
    result.setflags(write=False)
    return result


def _torch_evaluate(node: Node, inputs, parameters, specs, xp):
    values, types = {}, {}

    def evaluate(current):
        if current in values:
            return values[current]
        if current.op == "input":
            value, spec = inputs[current.value], specs[current.value]
        elif current.op in {"const", "param"}:
            coefficient = current.value if current.op == "const" else parameters[current.value]
            complex_value = isinstance(coefficient, complex)
            value = xp.asarray(coefficient, xp.complex128 if complex_value else xp.float64)[None]
            spec = Spec(kind="complex" if complex_value else "real")
        else:
            operands = [evaluate(child) for child in current.args]
            type_children = [types[child] for child in current.args]
            spec = operation_spec(current.op, type_children, current.value)
            value = _apply(current, operands, type_children, xp, 1)
        types[current], values[current] = spec, value
        return value

    return evaluate(node)


def _torch_model_features(output, xp):
    values = output.reshape(len(output), -1)
    if output.is_complex():
        values = xp.concatenate((values.real, values.imag), axis=1)
    return values


# INT-03 (L11) provenance: kept at 0 by a human decision after reading VAL *and* TEST of the historical synthetic
# benchmark (docs/ETAPA-2.md §3.3). Those TEST scores belong to that benchmark and its conditions; they are not
# independent evidence for this value (VAL alone ranks 0 first on the same runs). See
# phonolab.selection.DEFAULT_PROVENANCE["WORST_PAIR_DEFAULT"]; enable the term via objective.
WORST_PAIR_DEFAULT = 0.0
WORST_PAIR_TEMPERATURE = 0.25


def smooth_worst(torch, values, temperature=WORST_PAIR_TEMPERATURE):
    """Log-mean-exp: between the mean (temperature -> inf) and the maximum (temperature -> 0).

    Every pair keeps a gradient weight softmax(values / temperature), so the
    weakest pairs dominate without the non-smooth switching of a hard maximum.
    """
    return temperature * (torch.logsumexp(values / temperature, dim=0) - math.log(values.numel()))


DEFAULT_JOINT_OBJECTIVE = {
    "classification": 1.0, "separation": 0.08, "speaker_stability": 0.12,
    "condition_stability": 0.08, "paired_stability": 0.2, "regularization": 0.002,
    "false_positive": 0.06, "false_negative": 0.06, "worst_group": 0.12,
    "temporal": 0.02, "transform_regularization": 0.005, "feature_collapse": 0.03,
    "complexity": 0.001, "cost": 0.001,
    # Representation-level terms act on the standardized formula outputs before
    # the decision: all-pairs class separation and speaker invariance.
    "representation_separation": 0.1, "representation_speaker": 0.05,
    # Weakest pair of classes: smooth maximum over class pairs of the pairwise
    # ranking loss (decision) and of the representation separation penalty.
    "decision_worst_pair": WORST_PAIR_DEFAULT, "representation_worst_pair": WORST_PAIR_DEFAULT,
}
_CONSTANT_TERMS = ("complexity", "cost")


def _torch_devices(device, gpu_count):
    """Torch module, devices and a hardware report.

    ``auto`` uses CUDA only when the installed PyTorch has kernels for the
    device (a build without ``sm_50`` cannot run on a Maxwell Quadro M1000M);
    otherwise it falls back to the CPU and says why. An explicit CUDA request
    on such a build fails with the reason instead of a late kernel-image error.
    """
    try:
        import torch
    except ImportError as exc:
        raise RuntimeError("joint spectral training requires the optional PyTorch dependency") from exc
    from .hardware import cuda_profile, torch_support
    report = {"requested_device": device, "torch": torch.__version__, "torch_cuda": torch.version.cuda}
    if device == "auto":
        device = "cpu"
        if torch.cuda.is_available():
            supported, reason = torch_support(torch, 0)
            if supported:
                device = "cuda"
            else:
                report["fallback_reason"] = reason
    if device == "gpu":
        device = "cuda"
    if device == "cpu":
        report["devices"] = ["cpu"]
        return torch, (torch.device("cpu"),), report
    if device != "cuda" and not device.startswith("cuda:"):
        raise ValueError(f"unknown joint optimization device {device}")
    first = int(device.partition(":")[2] or 0)
    gpu_count = gpu_count or 1
    if first < 0 or gpu_count < 1 or first + gpu_count > torch.cuda.device_count():
        raise RuntimeError("requested CUDA devices are unavailable to PyTorch")
    devices = tuple(torch.device(f"cuda:{index}") for index in range(first, first + gpu_count))
    runtime = None
    if torch.version.cuda:
        major, _, minor = torch.version.cuda.partition(".")
        runtime = 1000 * int(major) + 10 * int((minor or "0").split(".")[0])
    profiles = []
    for item in devices:
        supported, reason = torch_support(torch, item)
        if not supported:
            raise RuntimeError(reason)
        props = torch.cuda.get_device_properties(item)
        profiles.append(cuda_profile(torch.cuda.get_device_capability(item), name=props.name,
                                     total_memory=int(props.total_memory), runtime_version=runtime,
                                     torch_arch_list=torch.cuda.get_arch_list()))
    report.update(devices=[str(item) for item in devices], profiles=profiles)
    return torch, devices, report


def _apply_hardware_profile(config, report):
    """Device-dependent defaults; never applied on CPU, never overriding a reduced precision.

    On GPUs whose FP64 throughput is at most 1/8 of FP32 (Maxwell, consumer and
    mobile Pascal to Blackwell), a Float64 request becomes ``precision="auto"``:
    Float32 is used only if its logits match Float64 on a probe batch within
    ``precision_tolerance``, otherwise training stays in Float64. ``hardware_profile="off"``
    keeps the configuration exactly as given.
    """
    profiles = report.get("profiles") or []
    applied = {}
    if config.hardware_profile == "auto" and profiles and all(item["slow_fp64"] for item in profiles):
        if config.precision == "float64":
            applied["precision"] = "auto"
    report["applied"] = applied
    return replace(config, **applied) if applied else config


def _pair_indices(record_ids):
    previous, first, second = {}, [], []
    for index, record in enumerate(record_ids):
        if record in previous:
            first.append(previous[record])
            second.append(index)
        previous[record] = index
    return first, second


def _select_rows(count, maximum, target, records, seed):
    """Legacy fixed subset (``sampling="fixed"``)."""
    if maximum is None or count <= maximum:
        return np.arange(count, dtype=np.int64)
    rng = np.random.default_rng(seed)
    if records is not None:
        group_ids = np.asarray(records, dtype=str)
        _, inverse = np.unique(group_ids, return_inverse=True)
        order = np.lexsort((rng.random(count), inverse))
        starts = np.r_[True, inverse[order][1:] != inverse[order][:-1]]
        first = order[starts]
        if len(first) <= maximum:
            remaining = np.setdiff1d(np.arange(count), first)
            chosen = np.r_[first, rng.choice(remaining, maximum - len(first), replace=False)]
        else:
            chosen = rng.choice(first, maximum, replace=False)
    else:
        chosen = rng.choice(count, maximum, replace=False)
    sampled = target[chosen]
    if np.any((sampled.sum(axis=0) == 0) | (sampled.sum(axis=0) == len(chosen))):
        raise InsufficientData("sampled joint loss lacks positive or negative support for a class; increase max_rows")
    return np.sort(chosen)


# --------------------------------------------------------------------------- #
# Batch-level objective pieces (torch, vectorized over classes).
# --------------------------------------------------------------------------- #

def _nested_variance(torch, values, weights, target, child, parent=None):
    """Variance of weighted group centroids inside each class (and parent).

    For every class k and parent p, centroids of the child groups present in
    the batch are compared with their mean. Parents with a single child are
    skipped. Equivalent to the previous ``_contrast_loss`` but vectorized.
    """
    rows, classes = torch.nonzero(target > 0, as_tuple=True)
    if rows.numel() < 2:
        return values.new_zeros(())
    parent_ids = parent[rows] if parent is not None else torch.zeros_like(rows)
    span_child = int(child.max().item()) + 1 if child.numel() else 1
    span_parent = int(parent_ids.max().item()) + 1 if parent_ids.numel() else 1
    outer = classes * span_parent + parent_ids
    cell = outer * span_child + child[rows]
    cells, inverse = torch.unique(cell, return_inverse=True)
    mass = values.new_zeros(len(cells)).index_add(0, inverse, weights[rows])
    sums = values.new_zeros((len(cells), values.shape[1])).index_add(0, inverse, weights[rows, None] * values[rows])
    centroids = sums / mass[:, None].clamp_min(1e-300)
    owners, owner_index = torch.unique(cells // span_child, return_inverse=True)
    children = torch.bincount(owner_index, minlength=len(owners))
    keep = children[owner_index] > 1
    if not bool(keep.any()):
        return values.new_zeros(())
    center = values.new_zeros((len(owners), values.shape[1])).index_add(0, owner_index, centroids)
    center = center / children[:, None].to(values.dtype)
    residual = (centroids - center[owner_index])[keep]
    return residual.square().mean()


def tied_extreme(torch, values, valid, *, largest):
    """Row maximum (or minimum) of ``values`` over ``valid`` with an order-independent subgradient.

    The value is exactly ``max``/``min``. Where several entries tie for the
    extreme, ``torch.max``/``torch.min`` send the whole gradient to the first
    of them, i.e. to the class that comes first in label order. Here the
    gradient is shared equally between all tied entries: a valid subgradient
    that does not depend on the order of the classes. Where the extreme is
    unique, value and gradient are those of ``torch.max``/``torch.min`` bit
    for bit. Rows without a valid entry keep the value of the old code
    (+/-1e4) with zero gradient.
    """
    fill = torch.full_like(values, -1e4 if largest else 1e4)
    masked = torch.where(valid, values, fill)
    extreme = (masked.max(dim=1) if largest else masked.min(dim=1)).values.detach()
    tied = valid & (masked.detach() == extreme[:, None])
    share = tied.to(values.dtype) / tied.sum(dim=1, keepdim=True).clamp_min(1).to(values.dtype)
    return extreme + (share * (values - values.detach())).sum(dim=1)


def _class_geometry(torch, z, weights, labels, count):
    """Weighted class centroids and mean within-class variance per coordinate."""
    mass = z.new_zeros(count).index_add(0, labels, weights)
    present = mass > 0
    centroids = z.new_zeros((count, z.shape[1])).index_add(0, labels, weights[:, None] * z)
    centroids = centroids / mass[:, None].clamp_min(1e-300)
    spread = z.new_zeros(count).index_add(0, labels, weights * (z - centroids[labels]).square().mean(dim=1))
    spread = spread / mass.clamp_min(1e-300)
    return centroids, spread, present


def _representation_terms(torch, z, weights, single, labels, speakers, count, margin=4.0, temperature=None):
    """All-pairs separation and speaker invariance of the formula outputs.

    Both terms are invariant to a global rescaling of z, so they cannot be
    reduced by inflating the representation. Separation is
    softplus(log m - log(d^2_ab / (s_a + s_b))) averaged over every pair of
    classes present; speaker invariance is the variance of speaker centroids
    inside a class relative to that class's total within-class variance.
    """
    if int(single.sum()) < 2:
        zero = z.new_zeros(())
        return zero, zero, zero
    zs, ws, ys = z[single], weights[single], labels[single]
    centroids, spread, present = _class_geometry(torch, zs, ws, ys, count)
    index = torch.nonzero(present).squeeze(1)
    if index.numel() < 2:
        separation = worst = z.new_zeros(())
    else:
        c = centroids[index]
        s = spread[index]
        distance = (c[:, None, :] - c[None, :, :]).square().mean(dim=-1)
        pooled = s[:, None] + s[None, :] + 1e-12
        upper = torch.triu_indices(len(index), len(index), 1, device=z.device)
        ratio = distance[upper[0], upper[1]] / pooled[upper[0], upper[1]]
        penalty = torch.nn.functional.softplus(math.log(margin) - torch.log(ratio + 1e-12))
        separation = penalty.mean() if temperature is None else smooth_worst(torch, penalty, temperature)
        worst = smooth_worst(torch, penalty)
    if speakers is None:
        return separation, z.new_zeros(()), worst
    group = ys * (int(speakers.max().item()) + 1) + speakers[single]
    cells, inverse = torch.unique(group, return_inverse=True)
    mass = z.new_zeros(len(cells)).index_add(0, inverse, ws)
    means = z.new_zeros((len(cells), z.shape[1])).index_add(0, inverse, ws[:, None] * zs) / mass[:, None]
    cell_class = cells // (int(speakers.max().item()) + 1)
    spread_classes, class_index = torch.unique(cell_class, return_inverse=True)
    per_class = torch.bincount(class_index, minlength=len(spread_classes))
    keep = per_class[class_index] > 1
    if not bool(keep.any()):
        return separation, z.new_zeros(()), worst
    center = z.new_zeros((len(spread_classes), z.shape[1])).index_add(0, class_index, means)
    center = center / per_class[:, None].to(z.dtype)
    between = (means - center[class_index]).square().mean(dim=1)[keep]
    total = spread[cell_class][keep] + between + 1e-12
    return separation, (between / total).mean(), worst


def _decision_worst_pair(torch, logits, weights, single, labels, count):
    """Smooth maximum over class pairs of the weighted pairwise ranking loss.

    For rows of class a and a rival b, softplus(l_b - l_a) penalizes ranking b
    at or above a; each unordered pair averages both directions, each
    direction is a weighted mean over the rows of its class. The term targets
    the most confused pair instead of the average over all rows.
    """
    if int(single.sum()) < 2:
        return logits.new_zeros(())
    ls, ws, ys = logits[single], weights[single], labels[single]
    own = ls.gather(1, ys[:, None])
    loss = torch.nn.functional.softplus(ls - own)
    mass = ls.new_zeros(count).index_add(0, ys, ws)
    present = torch.nonzero(mass > 0).squeeze(1)
    if present.numel() < 2:
        return logits.new_zeros(())
    directed = ls.new_zeros((count, count)).index_add(0, ys, ws[:, None] * loss) / mass[:, None].clamp_min(1e-300)
    directed = directed[present][:, present]
    upper = torch.triu_indices(len(present), len(present), 1, device=logits.device)
    pairs = 0.5 * (directed[upper[0], upper[1]] + directed[upper[1], upper[0]])
    return smooth_worst(torch, pairs)


# --------------------------------------------------------------------------- #
# Data residency, transfers and batching.
# --------------------------------------------------------------------------- #

class _RowStore:
    """Observation arrays kept on host (optionally memory-mapped) or on device.

    Host-resident CUDA batches go through two pinned staging buffers per
    device and name, copied asynchronously on a side stream (double
    buffering). Device-resident arrays are uploaded once. CPU runs index
    the NumPy arrays directly.
    """

    def __init__(self, torch, arrays, devices, precision, resident, stats):
        self.torch, self.arrays, self.devices = torch, arrays, devices
        self.precision, self.stats = precision, stats
        self.cuda = devices[0].type == "cuda"
        self.device_copies = {}
        self.staging = {}
        self.streams = {}
        total = sum(int(np.asarray(value).nbytes) if not hasattr(value, "nbytes") else int(value.nbytes)
                    for value in arrays.values())
        self.mode = "cpu"
        if self.cuda:
            self.mode = "host_pinned_double_buffer"
            fits = all(total < 0.35 * torch.cuda.mem_get_info(device)[0] for device in devices)
            if resident == "device" or (resident == "auto" and fits):
                for device in devices:
                    self.device_copies[device] = {name: self._to_tensor(value, device) for name, value in arrays.items()}
                self.mode = "device_resident"
                stats["host_to_device_bytes"] += total * len(devices)
            else:
                for device in devices:
                    self.streams[device] = torch.cuda.Stream(device=device)
        self.bytes = total

    def _dtype(self, array):
        if np.iscomplexobj(array):
            return self.torch.complex64 if self.precision == "float32" else self.torch.complex128
        return self.torch.float32 if self.precision == "float32" else self.torch.float64

    def _to_tensor(self, value, device):
        if type(value).__module__.startswith("cupy"):
            return self.torch.from_dlpack(value).to(device=device, dtype=self._dtype(value))
        array = np.asarray(value)
        dtype = self._dtype(array)
        if array.flags.writeable and array.flags.c_contiguous:
            return self.torch.as_tensor(array, device=device).to(dtype)
        # Read-only (``np.memmap`` mode "r", ``to_host`` coefficients) or strided input:
        # ``torch.as_tensor`` would wrap non-writable memory (undefined behaviour on write,
        # a UserWarning). Rows are copied in bounded writable blocks, never the whole array at once.
        result = self.torch.empty(array.shape, dtype=dtype, device=device)
        rows = max(1, (64 * 1024 ** 2) // max(1, array[:1].nbytes)) if array.ndim else 1
        if array.ndim == 0:
            result.copy_(self.torch.as_tensor(np.array(array)))
            return result
        for start in range(0, len(array), rows):
            block = np.array(array[start:start + rows], order="C")
            result[start:start + len(block)].copy_(self.torch.from_numpy(block))
        return result

    def fetch(self, name, indices, device):
        torch = self.torch
        if device in self.device_copies:
            index = torch.as_tensor(indices, device=device)
            return self.device_copies[device][name].index_select(0, index)
        source = self.arrays[name]
        if type(source).__module__.startswith("cupy"):
            return torch.from_dlpack(source[indices]).to(device=device, dtype=self._dtype(source))
        rows = np.ascontiguousarray(np.asarray(source)[indices])
        dtype = self._dtype(rows)
        if not self.cuda:
            tensor = torch.from_numpy(rows) if rows.flags.writeable else torch.as_tensor(rows.copy())
            return tensor.to(dtype)
        key = (device, name)
        slots = self.staging.setdefault(key, {"buffers": [None, None], "events": [None, None], "next": 0})
        slot = slots["next"]
        slots["next"] ^= 1
        pending = slots["events"][slot]
        if pending is not None:
            # The asynchronous copy issued from this pinned slot two fetches ago may still be
            # reading it: the CPU must not overwrite the slot before that copy has finished.
            if not event_done(pending):
                self.stats["staging_waits"] = self.stats.get("staging_waits", 0) + 1
            pending.synchronize()
        host = torch.from_numpy(rows) if rows.flags.writeable else torch.as_tensor(rows.copy())
        buffer = slots["buffers"][slot]
        if buffer is None or buffer.numel() < host.numel() or buffer.dtype != host.dtype:
            buffer = slots["buffers"][slot] = self._pin(torch.empty(host.numel(), dtype=host.dtype))
        staged = buffer[:host.numel()].view(host.shape)
        staged.copy_(host)
        stream = self.streams[device]
        with torch.cuda.stream(stream):
            result = staged.to(device, non_blocking=True)
            event = torch.cuda.Event()
            event.record(stream)
        slots["events"][slot] = event
        torch.cuda.current_stream(device).wait_stream(stream)
        if result.is_cuda:
            result.record_stream(torch.cuda.current_stream(device))
        self.stats["host_to_device_bytes"] += rows.nbytes
        return result.to(dtype)

    @staticmethod
    def _pin(tensor):
        return tensor.pin_memory()


class SpillPool:
    """Row accumulator that moves to memory-mapped files once a byte budget is exceeded.

    Replaces the former hard ``MemoryError`` for large joint-training inputs.
    Columns stay in RAM (or on the GPU for CuPy inputs) while the total fits
    ``budget``; afterwards every column is streamed to a raw file in
    ``directory`` and returned as a read-only ``np.memmap``. The joint engine
    then fetches mini-batches from disk through pinned double buffers.
    """

    def __init__(self, budget, directory=None):
        import tempfile

        self.budget, self.spent, self.spilled = int(budget), 0, False
        self.directory = Path(directory or tempfile.mkdtemp(prefix="phonolab-joint-"))
        self.owned = directory is None
        self.columns = {}

    def append(self, name, array):
        column = self.columns.setdefault(name, {"parts": [], "rows": 0, "tail": None, "dtype": None, "handle": None})
        if column["tail"] is None:
            column["tail"], column["dtype"] = tuple(array.shape[1:]), np.dtype(str(array.dtype))
        elif tuple(array.shape[1:]) != column["tail"]:
            raise ValueError(f"inconsistent row shape for {name}")
        self.spent += int(array.nbytes)
        column["rows"] += len(array)
        if not self.spilled and self.spent > self.budget:
            self.spilled = True
            for key, other in self.columns.items():
                other["handle"] = open(self.directory / f"column{list(self.columns).index(key)}.rows", "wb")
                for part in other["parts"]:
                    other["handle"].write(np.ascontiguousarray(_host(part)).tobytes())
                other["parts"] = []
        if self.spilled:
            if column["handle"] is None:
                column["handle"] = open(self.directory / f"column{list(self.columns).index(name)}.rows", "wb")
            column["handle"].write(np.ascontiguousarray(_host(array)).astype(column["dtype"], copy=False).tobytes())
        else:
            column["parts"].append(array)

    def result(self, xp=np):
        arrays = {}
        for name, column in self.columns.items():
            if column["handle"] is None:
                arrays[name] = xp.concatenate(column["parts"])
                continue
            path = Path(column["handle"].name)
            column["handle"].close()
            arrays[name] = np.memmap(path, dtype=column["dtype"], mode="r", shape=(column["rows"], *column["tail"]))
        return arrays

    def report(self):
        return {"spilled_to_disk": self.spilled, "bytes": self.spent, "budget": self.budget}

    def close(self):
        import shutil

        for column in self.columns.values():
            if column["handle"] is not None and not column["handle"].closed:
                column["handle"].close()
        self.columns = {}
        if self.owned:
            shutil.rmtree(self.directory, ignore_errors=True)


def _host(array):
    return array.get() if type(array).__module__.startswith("cupy") else np.asarray(array)


def _record_batches(rows, records, target, size, rng, unit=2):
    """Epoch permutation into class-stratified batches of about ``size`` rows.

    Rows are grouped into units of ``unit`` consecutive observations of one
    recording (``unit=0``: whole recordings). Consecutive pairs keep the
    temporal-consistency term computable inside every batch, while short units
    put many recordings, speakers and conditions into each batch: whole
    recordings (about 7 correlated rows each on the benchmark) reduced the
    number of distinct recordings per 512-row batch from about 500 to 73 and
    measurably increased gradient variance.
    """
    if records is None:
        order = rng.permutation(rows)
        return [order[start:start + size] for start in range(0, len(order), size)]
    keys = np.asarray(records)[rows]
    unique, inverse = np.unique(keys, return_inverse=True)
    members_of = [[] for _ in unique]
    for position, group in zip(rows, inverse):
        members_of[group].append(position)
    groups = []
    for members in members_of:
        members = sorted(members)
        step = unit if unit and unit > 0 else len(members)
        groups.extend(members[start:start + step] for start in range(0, len(members), step))
    first_class = np.asarray([int(np.argmax(target[members[0]])) if target[members[0]].any() else -1
                              for members in groups])
    lanes = {}
    for group in rng.permutation(len(groups)):
        lanes.setdefault(int(first_class[group]), []).append(group)
    # Round-robin over classes spreads every class over the epoch.
    ordered = []
    queues = [lanes[key] for key in sorted(lanes)]
    rng.shuffle(queues)
    while any(queues):
        for queue in queues:
            if queue:
                ordered.append(queue.pop())
    batches, current = [], []
    for group in ordered:
        current.extend(groups[group])
        if len(current) >= size:
            batches.append(np.asarray(current, dtype=np.int64))
            current = []
    if current:
        if batches and len(current) < size // 2:
            batches[-1] = np.concatenate((batches[-1], np.asarray(current, dtype=np.int64)))
        else:
            batches.append(np.asarray(current, dtype=np.int64))
    return batches


# --------------------------------------------------------------------------- #
# One optimized member: formula, law coefficients, AST coefficients, decision.
# --------------------------------------------------------------------------- #

def _group_of(key):
    if "::" not in key:
        return "ast" if key == "ast" else "classifier"
    block = key.partition("::")[2]
    if block in {"frequency", "time"}:
        return "warp"
    if block in {"amplitude", "phase"}:
        return "gain_phase"
    return "matrix"


def _block_of(key):
    return key.partition("::")[2].removesuffix("_in").removesuffix("_out").removesuffix("_gate") if "::" in key else key


class _Member:
    def __init__(self, torch, expression, context, config, seed, member_index):
        self.torch = torch
        self.expression = expression
        self.context = context
        self.config = config
        self.index = member_index
        self.names = sorted(expression.inputs())
        if not self.names:
            raise ConstantFeatures("joint fitting requires a spectral formula input")
        specs = context["specs"]
        self.n_params = max((part.value + 1 for _, part in _node_paths(expression) if part.op == "param"), default=0)
        self.result_spec = infer(expression, specs, self.n_params, causal=True)
        if not self.result_spec.differentiable:
            raise FormulaError("joint fitting requires a differentiable AST")
        self.output_width = prod(self.result_spec.shape) * (2 if self.result_spec.kind == "complex" else 1)
        self.decision = resolve_decision(config.decision, self.output_width, self.result_spec.kind == "complex")
        self.enabled = context["enabled"]
        self.laws = {name: layout for name, layout in context["layouts"].items() if name in self.names} if self.enabled else {}
        self.rng = np.random.default_rng([config.seed, seed, member_index])
        self.trainable, self.law_params, self.references = {}, {}, {}
        primary = context["primary"]
        for name, layout in self.laws.items():
            self.references[name] = context["references"][name]
            times, bins = context["law_shapes"][name]
            fields = (config.degree + 1) * (config.degree + 2) // 2
            jitter = 0.0 if member_index == 0 else 0.05
            parameters = {}
            for key in ("frequency", "time", "amplitude", "phase"):
                if key not in self.enabled or (key == "frequency" and bins < 3) or (key == "time" and times < 3):
                    continue
                size = fields if key in {"amplitude", "phase"} else 2 * config.degree
                # Exact identity at member 0: zero warp potentials, unit gain, zero phase.
                std = jitter if key in {"amplitude", "phase"} else jitter / 4
                if config.interpolation == "linear" and key in {"frequency", "time"}:
                    std = max(std, 0.006)  # avoid the kinks of linear interpolation at the grid
                parameters[key] = self._new(f"{name}::{key}", (6, size), std, primary)
            for length, key in ((bins, "spectral_matrix"), (times, "temporal_matrix")):
                rank = min(config.rank, length)
                if key not in self.enabled or rank < 1 or length < 2:
                    continue
                parameters[key + "_in"] = self._new(f"{name}::{key}_in", (length, rank), 0.5 / np.sqrt(length), primary)
                parameters[key + "_out"] = self._new(f"{name}::{key}_out", (rank, length), jitter / 10, primary)
                parameters[key + "_gate"] = self._new(f"{name}::{key}_gate", (6, 1), jitter / 10, primary)
            self.law_params[name] = parameters
        self.ast = self._new("ast", (self.n_params,), 0.0, primary, initial=np.ones(self.n_params),
                             tuning=bool(self.n_params and context["fit_ast"]))
        labels = context["label_count"]
        self.weight = self._new("classifier_weight", (self.output_width, labels), 0.0, primary)
        self.quadratic = self._new("classifier_quadratic", (self.output_width, labels), 0.0, primary,
                                   tuning=self.decision == "quadratic")
        self.bias = self._new("classifier_bias", (labels,), 0.0, primary)
        self.center = None
        self.scale = None
        self.varying = None
        self.multipliers = {}
        self.ast_nodes = sum(1 for _ in _node_paths(expression))
        transform_count = sum(value.numel() for key, value in self.trainable.items() if "::" in key)
        self.fixed_complexity = log(1 + self.ast_nodes + transform_count)
        self.fixed_cost = log(1 + self.result_spec.cost + transform_count)
        self.compiled = None

    def _new(self, key, shape, std, device, initial=None, tuning=True):
        torch = self.torch
        start = self.rng.normal(0.0, std, shape) if initial is None else np.asarray(initial, dtype=np.float64)
        if initial is None and std == 0.0:
            start = np.zeros(shape)
        tensor = torch.nn.Parameter(torch.as_tensor(start, dtype=torch.float64, device=device), requires_grad=tuning)
        if tuning:
            self.trainable[key] = tensor
        return tensor

    # -- forward -----------------------------------------------------------
    def shard_features(self, xp, tensors):
        """Formula outputs of one device shard: one tensor (the function ``torch.compile`` wraps)."""
        return self._shard(xp, tensors)[0]

    def shard_features_with_spectra(self, xp, tensors):
        """``(features, transformed spectra)`` of one device shard."""
        return self._shard(xp, tensors)

    def _shard(self, xp, tensors):
        transformed = dict(tensors)
        precision = self.context["precision"]
        cast = (lambda value: value.to(xp.device, dtype=self.torch.float32)) if precision == "float32" else (
            lambda value: value.to(xp.device))
        for name, params in self.law_params.items():
            local = {key: cast(value) for key, value in params.items()}
            transformed[name] = _law(xp, tensors[name], local, self.config.degree, self.references[name],
                                     self.laws[name], self.enabled, self.config.interpolation)
        output = _torch_evaluate(self.expression, transformed, cast(self.ast), self.context["specs"], xp)
        features = _torch_model_features(output, xp)
        return features, {name: transformed[name] for name in self.law_params}

    def logits(self, features):
        z = (features - self.center) / self.scale
        logits = z @ self.weight + self.bias
        if self.decision == "quadratic":
            logits = logits + (z * z) @ self.quadratic
        return z, logits

    def snapshot(self):
        state = {key: value.detach().clone() for key, value in self.all_parameters().items()}
        state["__center__"] = self.center.clone()
        state["__scale__"] = self.scale.clone()
        return state

    def restore(self, state):
        with self.torch.no_grad():
            for key, value in self.all_parameters().items():
                value.copy_(state[key])
            self.center = state["__center__"].clone()
            self.scale = state["__scale__"].clone()

    def all_parameters(self):
        result = {"ast": self.ast, "classifier_weight": self.weight, "classifier_quadratic": self.quadratic,
                  "classifier_bias": self.bias}
        for name, params in self.law_params.items():
            for key, value in params.items():
                result[f"{name}::{key}"] = value
        return result

    def clamp(self):
        with self.torch.no_grad():
            for key, value in self.trainable.items():
                bound = self.config.classifier_bound if _group_of(key) == "classifier" else self.config.bounds
                value.clamp_(-bound, bound)


# --------------------------------------------------------------------------- #
# Engine.
# --------------------------------------------------------------------------- #

def _data_identity(raw, target, rows):
    digest = hashlib.sha256()
    for name in sorted(raw):
        array = np.asarray(raw[name]) if not type(raw[name]).__module__.startswith("cupy") else raw[name].get()
        digest.update(name.encode())
        digest.update(str(array.shape).encode())
        probe = np.ascontiguousarray(array[:: max(1, len(array) // 64)])
        digest.update(probe.tobytes())
    digest.update(np.ascontiguousarray(target).tobytes())
    digest.update(np.ascontiguousarray(rows).tobytes())
    return digest.hexdigest()


class _Engine:
    """Shared data, objective and training loop for one or more members."""

    def __init__(self, torch, devices, expressions, inputs, labels, speakers, *, specs, layouts, fft_sizes,
                 time_frames, conditions, owners, record_ids, weights, classes, config, objective,
                 enabled, fit_ast, fit_transform):
        self.torch, self.devices, self.primary = torch, devices, devices[0]
        self.config = config
        self.stats = {"host_to_device_bytes": 0, "oom_events": 0, "micro_batch_changes": []}
        enabled = LAW_BLOCKS if enabled is None else frozenset(enabled)
        if enabled - LAW_BLOCKS:
            raise ValueError("unknown joint transform block")
        if not fit_transform:
            enabled = frozenset()
        self.label_names, target = _targets(labels, classes)
        count = len(target)
        self.count = count
        names = sorted(set().union(*(expression.inputs() for expression in expressions)))
        if not names:
            raise ConstantFeatures("joint fitting requires a spectral formula input")
        raw = {}
        for name in names:
            value = inputs[name]
            raw[name] = value if type(value).__module__.startswith("cupy") else np.asarray(value)
        for name in names:
            value = raw[name]
            finite = bool(np.isfinite(value).all()) if isinstance(value, np.ndarray) else bool(
                torch.isfinite(torch.from_dlpack(value)).all().item())
            if value.shape != (count, *specs[name].shape) or not finite:
                raise ValueError(f"invalid observation array for joint terminal {name}")
        for name, layout in layouts.items():
            if name not in names:
                continue
            if layout not in {"frequency", "time-frequency"} or raw[name].ndim != (2 if layout == "frequency" else 3):
                raise ValueError(f"invalid time-frequency layout for {name}")
            if raw[name].dtype.kind != "c":
                raise ValueError(f"joint compensation requires a complex spectral input: {name}")
        for metadata in (speakers, conditions, owners, record_ids, weights):
            if metadata is not None and np.shape(metadata) != (count,):
                raise ValueError("joint loss metadata differs in observation count")
        objective_weights = DEFAULT_JOINT_OBJECTIVE | dict(objective or {})
        if (set(objective_weights) - DEFAULT_JOINT_OBJECTIVE.keys()
                or any(not np.isfinite(v) or v < 0 for v in objective_weights.values())
                or objective_weights["classification"] <= 0):
            raise ValueError("invalid joint objective weights")
        self.objective_weights = objective_weights

        # Row universe: legacy fixed subset or every observation.
        if config.sampling == "fixed":
            selected = _select_rows(count, config.max_rows, target, record_ids, config.seed)
        else:
            selected = np.arange(count, dtype=np.int64)
        self.selected = selected
        self.target = target
        self.records = None if record_ids is None else np.asarray(record_ids)
        sample_weights = _weighted_samples(count, weights, speakers)
        # Unbiased batch estimates: per-row weights are normalized over the universe.
        universe_weights = np.zeros(count)
        universe_weights[selected] = sample_weights[selected] / sample_weights[selected].sum()
        self.sample_weights = universe_weights

        def encode(values):
            if values is None:
                return None
            _, inverse = np.unique(np.asarray(values, dtype=str), return_inverse=True)
            return inverse.astype(np.int64)

        self.codes = {"speaker": encode(speakers), "condition": encode(conditions), "owner": encode(owners),
                      "record": encode(record_ids)}

        # Monitor rows: speaker-disjoint holdout or the whole training universe.
        monitor = config.monitor
        speaker_codes = self.codes["speaker"]
        distinct = 0 if speaker_codes is None else len(np.unique(speaker_codes[selected]))
        if monitor == "auto":
            # A speaker holdout removes training speakers from every gradient; with the
            # research pipeline's own disjoint VAL split, the default monitors TRAIN.
            monitor = "train"
        self.monitor_kind = monitor
        if monitor == "speaker_holdout":
            if speaker_codes is None or distinct < 3:
                raise ValueError("speaker_holdout monitoring needs at least three speakers")
            rng = np.random.default_rng([config.seed, 7919])
            universe_speakers = np.unique(speaker_codes[selected])
            holdout_count = max(1, int(round(config.monitor_fraction * len(universe_speakers))))
            for attempt in range(64):
                held = rng.choice(universe_speakers, holdout_count, replace=False)
                monitor_rows = selected[np.isin(speaker_codes[selected], held)]
                train_rows = selected[~np.isin(speaker_codes[selected], held)]
                tt, mt = target[train_rows], target[monitor_rows]
                if (np.all(tt.sum(0) > 0) and np.all(tt.sum(0) < len(train_rows))
                        and np.all(mt.sum(0) > 0)):
                    break
            else:
                monitor, monitor_rows, train_rows = "train", selected, selected
                self.monitor_kind = "train_fallback_no_class_coverage"
        else:
            train_rows = selected
            monitor_rows = selected
            if len(selected) > config.monitor_rows:
                # Deterministic, class-stratified subset of whole recordings.
                monitor_rows = np.sort(_record_batches(selected, self.records, target, config.monitor_rows,
                                                       np.random.default_rng([config.seed, 7907]),
                                                       config.batch_unit)[0])
                self.monitor_kind = "train_subset"
        self.train_rows = np.asarray(train_rows, dtype=np.int64)
        self.monitor_rows = np.asarray(monitor_rows, dtype=np.int64)
        if monitor == "speaker_holdout" or len(monitor_rows) != len(selected):
            # Re-normalize the train portion so batch estimates target the train objective.
            weights_train = np.zeros(count)
            weights_train[self.train_rows] = sample_weights[self.train_rows] / sample_weights[self.train_rows].sum()
            weights_monitor = np.zeros(count)
            weights_monitor[self.monitor_rows] = sample_weights[self.monitor_rows] / sample_weights[self.monitor_rows].sum()
        else:
            weights_train = weights_monitor = universe_weights
        self.row_weights = {"train": weights_train, "monitor": weights_monitor}

        # Class-balanced logistic masses per split (each class: half positive, half negative).
        def balanced(row_weights):
            pos = row_weights @ target
            neg = row_weights @ (1 - target)
            pos = np.where(pos > 0, pos, 1.0)
            neg = np.where(neg > 0, neg, 1.0)
            return row_weights[:, None] * (target / pos + (1 - target) / neg) / (2 * len(self.label_names))

        self.balanced = {key: balanced(value) for key, value in self.row_weights.items()}
        single = target.sum(axis=1) == 1
        self.single = single
        self.single_label = np.where(single, target.argmax(axis=1), 0).astype(np.int64)
        next_row = np.full(count, -1, dtype=np.int64)
        if record_ids is not None:
            first, second = _pair_indices(list(record_ids))
            next_row[np.asarray(first, dtype=np.int64)] = np.asarray(second, dtype=np.int64)
        self.next_row = next_row
        positive_any = target.any(axis=1) & (~target.astype(bool)).any(axis=1)
        self.hard_negative_rows = int(positive_any[selected].sum())
        self.temporal_pairs_total = int(np.sum((next_row[selected] >= 0)))

        # Precision: verified later; data store dtype follows the decision.
        self.raw = raw
        self.names = names
        self.specs = specs
        self.time_frames = {name: frames for name, frames in (time_frames or {}).items() if name in names}
        self.fft_sizes = {name: size for name, size in (fft_sizes or {}).items() if name in names}
        for name, size in self.fft_sizes.items():
            if size < 2 or raw[name].shape[-1] != size // 2 + 1 or raw[name].dtype.kind != "c":
                raise ValueError(f"differentiable FFT requires the complete RFFT for {name}")
            if name in self.time_frames and np.shape(self.time_frames[name]) != (*raw[name].shape[:-1], size):
                raise ValueError(f"invalid tapered PCM time frames for {name}")
        self.fft_audit = {name: {"origin": "direct_windowed_pcm" if name in self.time_frames
                                 else "ifft_of_preserved_complete_reference",
                                 "max_absolute_difference": 0.0, "max_relative_difference": 0.0}
                          for name in self.fft_sizes}
        self.precision = "float64"
        law_shapes, references = {}, {}
        for name, layout in layouts.items():
            if name not in names:
                continue
            data = raw[name]
            # A bounded deterministic probe keeps memory-mapped inputs on disk.
            probe_rows = selected if len(selected) <= 8192 else np.sort(
                np.random.default_rng([config.seed, 11]).choice(selected, 8192, replace=False))
            probe = np.asarray(data[probe_rows]) if isinstance(data, np.ndarray) else data[probe_rows].get()
            peak = np.abs(probe).reshape(len(probe), -1).max(axis=1)
            references[name] = float(np.median(peak[peak > 0])) if np.any(peak > 0) else 1.0
            law_shapes[name] = (1, data.shape[-1]) if layout == "frequency" else tuple(data.shape[-2:])
        self.context = {"specs": specs, "layouts": layouts, "enabled": enabled, "references": references,
                        "law_shapes": law_shapes, "primary": self.primary, "fit_ast": fit_ast,
                        "label_count": len(self.label_names), "precision": "float64"}
        self.expressions = expressions
        self.store = None
        self.input_cache, self.input_cache_used = None, 0
        # Automatic sharing budget: one statistical batch or one monitor pass of every
        # input (complex128 spectra), capped by 15% of free device memory or 20% of host RAM.
        row_bytes = sum(16 * prod(raw[name].shape[1:]) for name in names)
        needed = int(1.05 * row_bytes * max(config.rows_per_update, min(len(selected), config.monitor_rows)))
        if config.input_cache_mb is not None:
            self.input_cache_bytes = int(config.input_cache_mb * 2 ** 20)
        elif self.primary.type == "cuda":
            self.input_cache_bytes = min(needed, int(0.15 * torch.cuda.mem_get_info(self.primary)[0]))
        else:
            from .hardware import _cpu_memory
            self.input_cache_bytes = min(needed, int(0.2 * _cpu_memory()))
        self.identity = _data_identity(raw, target, selected)
        self.t = {}
        self._tensors()

    def _tensors(self):
        torch, primary = self.torch, self.primary
        as_t = lambda array, dtype=torch.float64: torch.as_tensor(np.asarray(array), dtype=dtype, device=primary)
        self.t = {"target": as_t(self.target), "single": as_t(self.single, torch.bool),
                  "single_label": as_t(self.single_label, torch.int64),
                  "train_weights": as_t(self.row_weights["train"]), "monitor_weights": as_t(self.row_weights["monitor"]),
                  "train_balanced": as_t(self.balanced["train"]), "monitor_balanced": as_t(self.balanced["monitor"])}
        for key, value in self.codes.items():
            self.t[key] = None if value is None else as_t(value, torch.int64)

    def build_store(self, precision):
        arrays = dict(self.raw)
        for name, frames in self.time_frames.items():
            arrays[f"{name}::pcm"] = frames
        self.store = _RowStore(self.torch, arrays, self.devices, precision, self.config.resident, self.stats)

    # -- shared inputs ----------------------------------------------------------
    def share_inputs(self, active=True):
        """Start (or stop) a sharing scope for parameter-independent inputs.

        Fetching rows and recomputing the RFFT of the tapered PCM do not depend
        on any trainable coefficient. Inside one scope (one update of every
        member, one monitor evaluation of every member) each micro-batch is
        fetched and transformed once and reused by every member and by both
        passes of the exact accumulation, up to ``input_cache_bytes``.
        Reused tensors are the very same values, so results are bit-identical.
        """
        self.input_cache = {} if active else None
        self.input_cache_used = 0

    def fetch_inputs(self, xp, indices, device, *, pcm_grad=False):
        cache = getattr(self, "input_cache", None)
        if cache is None or pcm_grad:
            return self._fetch_inputs(xp, indices, device, pcm_grad=pcm_grad)
        indices = np.asarray(indices, dtype=np.int64)
        key = (str(device), self.precision, indices.tobytes())
        hit = cache.get(key)
        if hit is not None:
            self.stats["input_cache_hits"] = self.stats.get("input_cache_hits", 0) + 1
            return dict(hit), {}
        tensors, pcm = self._fetch_inputs(xp, indices, device)
        self.stats["input_cache_misses"] = self.stats.get("input_cache_misses", 0) + 1
        size = sum(value.element_size() * value.numel() for value in tensors.values())
        if self.input_cache_used + size <= self.input_cache_bytes:
            cache[key] = dict(tensors)
            self.input_cache_used += size
        else:
            self.stats["input_cache_rejected"] = self.stats.get("input_cache_rejected", 0) + 1
        return tensors, pcm

    def _fetch_inputs(self, xp, indices, device, *, pcm_grad=False):
        torch = self.torch
        tensors, pcm = {}, {}
        for name in self.names:
            if name in self.time_frames:
                frames = self.store.fetch(f"{name}::pcm", indices, device)
                if pcm_grad:
                    frames = frames.detach().requires_grad_(True)
                    pcm[name] = frames
                tensors[name] = torch.fft.rfft(frames, n=self.fft_sizes[name], dim=-1)
            else:
                tensors[name] = self.store.fetch(name, indices, device)
        return tensors, pcm

    def features(self, member, indices):
        """Formula outputs for ``indices`` (sharded over devices, gathered on primary): one tensor."""
        return self._evaluate_features(member, indices, want_spectra=False, pcm_grad=False)[0]

    def features_with_pcm(self, member, indices):
        """``(features, pcm)``: ``pcm`` lists, per device shard, the windowed PCM leaves that receive gradients.

        Always a pair. Without ``time_frames`` (spectral inputs only) every shard
        dict is empty. Before 2.6.2 a single ``features(..., pcm_grad=...)``
        returned a tensor or a pair depending on ``pcm_grad``; the gradient check
        unpacked a pair even when ``pcm_grad`` was False and failed on every
        formula without PCM frames.
        """
        result, _, pcm = self._evaluate_features(member, indices, want_spectra=False, pcm_grad=bool(self.time_frames))
        return result, pcm

    def features_with_spectra(self, member, indices):
        """``(features, spectra)``: ``spectra`` maps each transformed input to its tensor ({} without laws)."""
        result, spectra, _ = self._evaluate_features(member, indices, want_spectra=True, pcm_grad=False)
        return result, spectra

    def _evaluate_features(self, member, indices, *, want_spectra, pcm_grad):
        """Always ``(features, spectra_dict, pcm_list)``; the public wrappers select fixed parts."""
        torch = self.torch
        chunks, spectra, pcm_all = [], [], []
        parts = np.array_split(np.asarray(indices), len(self.devices)) if len(self.devices) > 1 else [np.asarray(indices)]
        for device, part in zip(self.devices, parts):
            if not len(part):
                continue
            xp = _TorchArray(torch, device, self.precision)
            tensors, pcm = self.fetch_inputs(xp, part, device, pcm_grad=pcm_grad)
            pcm_all.append(pcm)
            forward = member.compiled or member.shard_features
            if want_spectra:
                values, laws = member.shard_features_with_spectra(xp, tensors)
                spectra.append({name: value.detach().to(self.primary) for name, value in laws.items()})
            else:
                values = forward(xp, tensors)
            chunks.append(values.to(self.primary, dtype=torch.float64))
        result = torch.cat(chunks, dim=0)
        merged = ({name: torch.cat([item[name] for item in spectra]) for name in spectra[0]}
                  if spectra and spectra[0] else {})
        return result, merged, pcm_all

    # -- objective ------------------------------------------------------------
    def terms(self, member, features, indices, split="train"):
        torch = self.torch
        index = torch.as_tensor(indices, device=self.primary)
        target = self.t["target"].index_select(0, index)
        weights_all = self.t[f"{split}_weights"].index_select(0, index)
        balanced = self.t[f"{split}_balanced"].index_select(0, index)
        mass = weights_all.sum().clamp_min(1e-300)
        # Rescale so the batch is an unbiased estimate of the full-split sums.
        scale = 1.0 / mass
        weights = weights_all * scale
        z, logits = member.logits(features)
        probability = torch.sigmoid(logits)
        signed = 2 * target - 1
        bce = torch.nn.functional.softplus(-signed * logits)
        result = {"classification": (balanced * bce).sum() * scale,
                  "false_positive": (balanced * (1 - target) * probability.square()).sum() * scale,
                  "false_negative": (balanced * target * (1 - probability).square()).sum() * scale}
        positive = target > 0
        active = positive.any(dim=1) & (~positive).any(dim=1)
        # Exact hardest positive/negative; ties (all logits equal at the zero
        # initialization) share the subgradient instead of favouring label order.
        hardest_positive = tied_extreme(torch, logits, positive, largest=False)
        hardest_negative = tied_extreme(torch, logits, ~positive, largest=True)
        pairs = torch.nn.functional.relu(0.75 + hardest_negative - hardest_positive).square()
        result["separation"] = (weights * active * pairs).sum()
        codes = {key: (None if value is None else value.index_select(0, index)) for key, value in self.t.items()
                 if key in self.codes}
        result["speaker_stability"] = (_nested_variance(torch, logits, weights, target, codes["speaker"])
                                       if codes["speaker"] is not None else logits.new_zeros(()))
        result["condition_stability"] = (_nested_variance(torch, logits, weights, target, codes["condition"])
                                         if codes["condition"] is not None else logits.new_zeros(()))
        result["paired_stability"] = (_nested_variance(torch, logits, weights, target, codes["condition"], codes["owner"])
                                      if codes["owner"] is not None and codes["condition"] is not None
                                      else logits.new_zeros(()))
        worst = []
        for key in ("speaker", "condition"):
            group = codes[key]
            if group is None:
                continue
            groups, inverse = torch.unique(group, return_inverse=True)
            sums = logits.new_zeros(len(groups)).index_add(0, inverse, weights)
            means = logits.new_zeros(len(groups)).index_add(0, inverse, weights * bce.mean(dim=1)) / sums.clamp_min(1e-300)
            worst.append(torch.logsumexp(means * 5, dim=0) / 5 - log(len(groups)) / 5)
        result["worst_group"] = torch.stack(worst).mean() if worst else logits.new_zeros(())
        follow = self.next_row[indices]
        position = {int(row): offset for offset, row in enumerate(indices)}
        first = [offset for offset, row in enumerate(follow) if row >= 0 and int(row) in position]
        if first:
            second = [position[int(follow[offset])] for offset in first]
            first_t = torch.as_tensor(first, device=self.primary)
            second_t = torch.as_tensor(second, device=self.primary)
            result["temporal"] = (logits[second_t] - logits[first_t]).square().mean()
        else:
            result["temporal"] = logits.new_zeros(())
        regularization = member.weight.square().mean() + member.bias.square().mean()
        if member.decision == "quadratic":
            regularization = regularization + member.quadratic.square().mean()
        if member.n_params:
            regularization = regularization + 0.2 * (member.ast - 1).square().mean()
        result["regularization"] = regularization
        transform = [value for key, value in member.trainable.items() if "::" in key and not key.endswith("_in")]
        result["transform_regularization"] = (torch.stack([value.square().mean() for value in transform]).mean()
                                              if transform else logits.new_zeros(()))
        if member.varying is not None and bool(member.varying.any()):
            selected = z[:, member.varying]
            variation = selected - weights @ selected
            dispersion = weights @ variation.square()
            result["feature_collapse"] = torch.nn.functional.relu(0.15 - dispersion).square().mean()
        else:
            result["feature_collapse"] = logits.new_zeros(())
        single = self.t["single"].index_select(0, index)
        labels = self.t["single_label"].index_select(0, index)
        separation, speaker, worst_pair = _representation_terms(torch, z, weights, single, labels, codes["speaker"],
                                                                len(self.label_names),
                                                                temperature=self.config.pair_temperature)
        result["representation_separation"] = separation
        result["representation_speaker"] = speaker
        result["representation_worst_pair"] = worst_pair
        result["decision_worst_pair"] = _decision_worst_pair(torch, logits, weights, single, labels,
                                                             len(self.label_names))
        result["complexity"] = logits.new_tensor(member.fixed_complexity)
        result["cost"] = logits.new_tensor(member.fixed_cost)
        return result

    def total(self, member, terms):
        value = 0.0
        for key, term in terms.items():
            value = value + self.objective_weights[key] * member.multipliers.get(key, 1.0) * term
        return value

    def chunks(self, rows, size):
        if self.records is None:
            return [rows[start:start + size] for start in range(0, len(rows), size)]
        ordered = rows[np.lexsort((rows, self.codes["record"][rows]))]
        result, current, last = [], [], None
        for row in ordered:
            record = self.codes["record"][row]
            if len(current) >= size and record != last:
                result.append(np.asarray(current, dtype=np.int64))
                current = []
            current.append(row)
            last = record
        if current:
            result.append(np.asarray(current, dtype=np.int64))
        return result

    def batch_objective(self, member, rows, micro, split="train", *, backward=True):
        """Exact objective of ``rows`` as ONE batch, computed in micro-batches of ``micro`` rows.

        Several terms are not sums over rows (class and speaker centroids and
        variances, all-pairs separation, worst-group log-sum-exp, feature
        dispersion, temporal pairs). Averaging per-micro-batch values is wrong
        for them (a micro-batch holding one class has zero class separation).
        The objective therefore depends on the parameters only through the
        formula outputs Z (rows x width) and the decision parameters:

        1. Z is computed micro-batch by micro-batch without an autograd graph;
        2. L(Z, decision) is evaluated once on the whole batch; its backward
           pass yields the exact decision gradients and dL/dZ;
        3. each micro-batch is recomputed with a graph and receives its slice
           of dL/dZ (vector-Jacobian product).

        By the chain rule the accumulated gradient equals the full-batch
        gradient for every term, for any micro-batch size. Cost: one extra
        forward pass per micro-batch when the batch is split; memory for Z
        is rows x width values.

        Returns ``(value, terms, features, order)``; ``features`` follow ``order``.
        """
        torch = self.torch
        rows = np.asarray(rows, dtype=np.int64)
        pieces = self.chunks(rows, micro) if len(rows) > micro else [rows]
        if len(pieces) == 1:
            if backward:
                features = self.features(member, rows)
                terms = self.terms(member, features, rows, split)
                value = self.total(member, terms)
                value.backward()
            else:
                with torch.no_grad():
                    features = self.features(member, rows)
                    terms = self.terms(member, features, rows, split)
                    value = self.total(member, terms)
            return (float(value.detach()), {key: float(term.detach()) for key, term in terms.items()},
                    features.detach(), rows)
        order = np.concatenate(pieces)
        with torch.no_grad():
            stacked = torch.cat([self.features(member, piece) for piece in pieces])
        if not backward:
            with torch.no_grad():
                terms = self.terms(member, stacked, order, split)
                value = self.total(member, terms)
            return float(value), {key: float(term) for key, term in terms.items()}, stacked, order
        stacked.requires_grad_(True)
        terms = self.terms(member, stacked, order, split)
        value = self.total(member, terms)
        value.backward()
        upstream = stacked.grad
        offset = 0
        for piece in pieces:
            features = self.features(member, piece)
            features.backward(upstream[offset:offset + len(piece)].to(features.dtype))
            offset += len(piece)
        self.stats["two_pass_micro_batches"] = self.stats.get("two_pass_micro_batches", 0) + len(pieces)
        return (float(value.detach()), {key: float(term.detach()) for key, term in terms.items()},
                stacked.detach(), order)

    def evaluate(self, member, rows, split, size):
        """Exact full objective over ``rows`` (one batch), computed in chunks of ``size`` rows."""
        value, terms, _, _ = self.batch_objective(member, rows, size, split, backward=False)
        return value, terms

    def all_features(self, member, rows, size):
        with self.torch.no_grad():
            return self.torch.cat([self.features(member, chunk) for chunk in self.chunks(rows, size)])


# --------------------------------------------------------------------------- #
# Optimizer construction, schedules and checkpointing.
# --------------------------------------------------------------------------- #

def _optimizer(torch, kind, member, config, lr_scale=1.0, learning_rate=None):
    """Optimizer over the member's parameter groups.

    ``base_lr`` is the undecayed group rate (resolved learning rate x group
    multiplier). The restart/rollback decay ``lr_scale`` and the schedule are
    applied once, by ``_update`` (``lr = base_lr * schedule * lr_scale``). Up to
    2.6.1 ``base_lr`` already contained ``lr_scale`` and ``_update`` multiplied by
    it again, so after r restarts the rate was decay^(2r) instead of decay^r.
    """
    groups = {}
    for key, tensor in member.trainable.items():
        groups.setdefault(_group_of(key), []).append(tensor)
    multipliers = DEFAULT_GROUP_LR | dict(config.group_lr or {})
    if learning_rate is None:
        learning_rate = config.lr_reference if config.learning_rate == "auto" else config.learning_rate
    rate = float(learning_rate)
    base = rate * (10.0 if kind == "sgd" else 1.0)
    param_groups = [{"params": tensors, "lr": base * multipliers[name] * lr_scale, "name": name,
                     "base_lr": base * multipliers[name]}
                    for name, tensors in sorted(groups.items())]
    if kind == "adam":
        return torch.optim.Adam(param_groups, foreach=False)
    if kind == "adamw":
        return torch.optim.AdamW(param_groups, weight_decay=config.weight_decay, foreach=False)
    if kind == "sgd":
        return torch.optim.SGD(param_groups, momentum=config.momentum, nesterov=True,
                               weight_decay=config.weight_decay, foreach=False)
    if kind == "lbfgs":
        return torch.optim.LBFGS([tensor for group in param_groups for tensor in group["params"]],
                                 lr=1.0, max_iter=4, history_size=10, line_search_fn="strong_wolfe")
    raise ValueError(kind)


def _schedule(config, step, total):
    if config.schedule == "constant":
        return 1.0
    warm = max(1, int(round(config.warmup * total)))
    if step < warm:
        return (step + 1) / warm
    progress = (step - warm) / max(1, total - warm)
    return config.min_lr_ratio + (1 - config.min_lr_ratio) * 0.5 * (1 + math.cos(math.pi * min(1.0, progress)))


def _save_checkpoint(torch, path, payload):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    torch.save(payload, temporary)
    temporary.replace(path)


def _load_checkpoint(torch, path):
    return torch.load(Path(path), map_location="cpu", weights_only=False)


def _is_oom(torch, error):
    oom = getattr(torch.cuda, "OutOfMemoryError", ())
    return isinstance(error, (MemoryError,) + ((oom,) if isinstance(oom, type) else ())) or "out of memory" in str(error).lower()


# --------------------------------------------------------------------------- #
# Diagnostics: gradient checks and representation separation.
# --------------------------------------------------------------------------- #

GRADIENT_TOLERANCE = 2e-5


def _compare_directional(evaluate, analytic, step, tolerance=GRADIENT_TOLERANCE, refinements=2):
    """Compare an analytic directional derivative with finite differences of ``evaluate(t)``.

    ``evaluate(t)`` is the objective at the base point moved by ``t`` along the
    direction. The central difference is tried at ``step`` and, when it does
    not match, at ``step/16`` and ``step/256``:

    * it must equal the analytic value within the relative tolerance at one of
      these steps (``kind="gradient"``). A correct gradient of a C1 function
      that is not C2 (cubic interpolation, a near tie of a max at distance
      below the step) only matches at a smaller step; a wrong gradient keeps
      the same discrepancy at every step and fails;
    * when the jump between the one-sided derivatives does not shrink with the
      step, the point is a genuine kink (e.g. exactly tied scores under a hard
      max/min). The central difference then averages two different slopes and
      is not a derivative; the analytic value must be a valid directional
      subgradient, i.e. lie between the one-sided derivatives
      (``kind="subgradient"``, ``differentiable=False``).
    """
    base = None
    jumps = []
    row = {"analytic": analytic, "differentiable": True, "kind": "gradient", "passed": False}
    for level in range(refinements + 1):
        h = step / 16 ** level
        plus, minus = evaluate(h), evaluate(-h)
        numeric = (plus - minus) / (2 * h)
        error = abs(numeric - analytic)
        scale = max(1.0, abs(numeric), abs(analytic))
        if level == 0:
            row.update(finite_difference=numeric, absolute_error=error, step=h)
        if error <= tolerance * scale:
            row.update(passed=True, finite_difference=numeric, absolute_error=error, step=h)
            if level:
                row["refined_from_step"] = step
            return row
        if base is None:
            base = evaluate(0.0)
        right, left = (plus - base) / h, (base - minus) / h
        jumps.append(abs(right - left))
        row.update(left_derivative=left, right_derivative=right, one_sided_jump=jumps[-1])
        if level and jumps[-1] > tolerance * scale and jumps[-1] > 0.5 * jumps[-2]:
            low, high = min(left, right), max(left, right)
            margin = tolerance * scale
            row.update(differentiable=False, kind="subgradient", step=h,
                       passed=bool(low - margin <= analytic <= high + margin))
            return row
    return row


def _gradient_checks(engine, member, rows):
    """Central finite differences per block, one random global direction and the windowed PCM.

    Every row says whether the point is differentiable in the checked
    direction; at a kink the analytic value is checked as a subgradient
    (see ``_compare_directional``).
    """
    torch = engine.torch
    checks = []

    def objective():
        features = engine.features(member, rows)
        return engine.total(member, engine.terms(member, features, rows))

    for parameter in member.trainable.values():
        parameter.grad = None
    features, pcm = engine.features_with_pcm(member, rows)
    value = engine.total(member, engine.terms(member, features, rows))
    value.backward()
    norms = {}
    for key, parameter in member.trainable.items():
        if parameter.grad is not None:
            norms[_block_of(key)] = norms.get(_block_of(key), 0.0) + float(torch.linalg.vector_norm(parameter.grad))
    pcm_norm = 0.0
    for shard in pcm:
        for tensor in shard.values():
            if tensor.grad is not None:
                pcm_norm += float(torch.linalg.vector_norm(tensor.grad))
    if engine.time_frames:
        norms["windowed_pcm"] = pcm_norm
    checked = set()
    for key, parameter in member.trainable.items():
        block = _block_of(key)
        if block in checked or parameter.grad is None or not parameter.numel():
            continue
        checked.add(block)
        flat = parameter.view(-1)
        gradient = parameter.grad.flatten()
        index = int(gradient.abs().argmax())
        original = flat[index].item()

        def at(delta, flat=flat, index=index, original=original):
            with torch.no_grad():
                flat[index] = original + delta
                try:
                    return objective().item()
                finally:
                    flat[index] = original

        row = _compare_directional(at, gradient[index].item(), 1e-6 * max(1.0, abs(original)))
        checks.append({"block": block, "coordinate": key, "index": index, **row})
    # One random direction through every trainable coefficient at once.
    generator = torch.Generator(device="cpu").manual_seed(engine.config.seed + 17)
    directions = {key: torch.randn(p.shape, generator=generator, dtype=torch.float64).to(p.device)
                  for key, p in member.trainable.items() if p.grad is not None}
    norm = math.sqrt(sum(float(d.square().sum()) for d in directions.values())) or 1.0
    analytic = sum(float((member.trainable[key].grad * d).sum()) for key, d in directions.items()) / norm
    originals = {key: member.trainable[key].detach().clone() for key in directions}

    def along(delta):
        with torch.no_grad():
            for key, d in directions.items():
                member.trainable[key].copy_(originals[key] + (delta / norm) * d)
            try:
                return objective().item()
            finally:
                for key in directions:
                    member.trainable[key].copy_(originals[key])

    checks.append({"block": "all_coefficients_random_direction", **_compare_directional(along, analytic, 1e-6)})
    if engine.time_frames and pcm and pcm[0]:
        name, frames = next(iter(pcm[0].items()))
        if frames.grad is not None:
            gradient = frames.grad.flatten()
            index = int(gradient.abs().argmax())
            analytic = gradient[index].item()
            step = 1e-7 * max(1.0, abs(frames.detach().flatten()[index].item()))
            first_device_rows = np.array_split(np.asarray(rows), len(engine.devices))[0]
            base = engine.store.fetch(f"{name}::pcm", first_device_rows, engine.devices[0]).detach().clone()

            def perturbed(delta):
                flat = base.clone().view(-1)
                flat[index] += delta
                original_fetch = engine.fetch_inputs

                def patched(xp, indices, device, *, pcm_grad=False):
                    tensors, extra = original_fetch(xp, indices, device, pcm_grad=False)
                    if device == engine.devices[0] and len(indices) == len(first_device_rows):
                        tensors[name] = torch.fft.rfft(flat.view(base.shape), n=engine.fft_sizes[name], dim=-1)
                    return tensors, extra

                engine.fetch_inputs = patched
                try:
                    with torch.no_grad():
                        return objective().item()
                finally:
                    engine.fetch_inputs = original_fetch

            checks.append({"block": "windowed_pcm", **_compare_directional(perturbed, analytic, step)})
    for parameter in member.trainable.values():
        parameter.grad = None
    return checks, norms


def _verify_gradients(engine, member, rows, *, differentiable_point=False):
    """Gradient checks in a float64 graph, optionally at a nearby differentiable point.

    With ``differentiable_point`` every trainable coefficient is moved by a
    seeded random displacement of 1e-3 (relative to its magnitude, at least
    absolute 1e-3) before checking, which breaks exact ties (the zero
    initialization of the decision makes every logit equal); the coefficients
    are restored bit for bit afterwards. Returns the check rows (with
    ``point`` set) and the gradient norms.
    """
    torch = engine.torch
    saved_precision = engine.precision
    if saved_precision != "float64":
        engine.precision = "float64"
        engine.context["precision"] = "float64"
        engine.build_store("float64")
    originals = {key: value.detach().clone() for key, value in member.trainable.items()}
    try:
        if differentiable_point:
            generator = torch.Generator(device="cpu").manual_seed(engine.config.seed + 29)
            with torch.no_grad():
                for key, value in member.trainable.items():
                    noise = torch.randn(value.shape, generator=generator, dtype=torch.float64).to(value.device)
                    value.add_(1e-3 * noise * value.detach().abs().clamp_min(1.0))
        checks, norms = _gradient_checks(engine, member, rows)
    finally:
        with torch.no_grad():
            for key, value in member.trainable.items():
                value.copy_(originals[key])
                value.grad = None
        if saved_precision != "float64":
            engine.precision = saved_precision
            engine.context["precision"] = saved_precision
            engine.build_store(saved_precision)
    point = "perturbed_differentiable" if differentiable_point else "current"
    return [{**row, "point": point} for row in checks], norms


def gradient_verification_summary(initial, differentiable, final):
    """Overall verdict: strict at differentiable points, subgradient only at genuine kinks."""
    groups = {"initial": initial, "differentiable_point": differentiable, "after_training": final}
    rows = [row for group in groups.values() for row in group or ()]
    return {
        "passed": bool(rows) and all(row["passed"] for row in rows),
        "strict_rows": sum(row["kind"] == "gradient" for row in rows),
        "subgradient_rows": sum(row["kind"] == "subgradient" for row in rows),
        "failed": [{"phase": phase, "block": row["block"], "kind": row["kind"], "absolute_error": row["absolute_error"]}
                   for phase, group in groups.items() for row in group or () if not row["passed"]],
        "nondifferentiable": [{"phase": phase, "block": row["block"]}
                              for phase, group in groups.items() for row in group or () if not row["differentiable"]],
        # Wherever the objective is differentiable the analytic gradient matched
        # the central difference within tolerance (no subgradient allowance).
        "strict_at_differentiable_points": all(row["passed"] for row in rows if row["differentiable"]),
        # The perturbed points, when used, must be differentiable in every checked direction.
        "perturbed_points_differentiable": all(row["differentiable"] for row in differentiable or ()),
    }


def representation_report(values, labels, speakers=None):
    """Class separation of a representation (rows x coordinates), labels per row.

    Returns the Fisher ratio trace(S_B)/trace(S_W), the fraction of within-class
    variance explained by speaker centroids, the smallest pairwise centroid
    distance relative to the pooled within-class spread (worst pair), and the
    leave-one-speaker-out nearest-centroid accuracy when speakers are given.
    """
    values = np.asarray(values, dtype=np.float64)
    labels = np.asarray(labels)
    classes = np.unique(labels)
    if len(classes) < 2 or len(values) < 3:
        return {"status": "insufficient"}
    mu = values.mean(axis=0)
    centroids = np.stack([values[labels == c].mean(axis=0) for c in classes])
    counts = np.asarray([(labels == c).sum() for c in classes])
    within = np.asarray([((values[labels == c] - centroids[i]) ** 2).sum(axis=1).mean() for i, c in enumerate(classes)])
    between = float(np.sum(counts * ((centroids - mu) ** 2).sum(axis=1)) / counts.sum())
    within_total = float(np.sum(counts * within) / counts.sum())
    pair = []
    for i in range(len(classes)):
        for j in range(i + 1, len(classes)):
            distance = float(((centroids[i] - centroids[j]) ** 2).sum())
            pair.append((distance / (within[i] + within[j] + 1e-300), str(classes[i]), str(classes[j])))
    worst = min(pair)
    report = {"fisher_ratio": between / max(within_total, 1e-300), "worst_pair": [worst[1], worst[2]],
              "worst_pair_distance_ratio": worst[0], "median_pair_distance_ratio": float(np.median([p[0] for p in pair])),
              "pair_distance_ratios": {f"{a}|{b}": ratio for ratio, a, b in pair},
              "rows": int(len(values)), "classes": int(len(classes))}
    if speakers is not None:
        speakers = np.asarray(speakers)
        explained, total = 0.0, 0.0
        for i, c in enumerate(classes):
            mask = labels == c
            for s in np.unique(speakers[mask]):
                member = mask & (speakers == s)
                explained += member.sum() * ((values[member].mean(axis=0) - centroids[i]) ** 2).sum()
            total += ((values[mask] - centroids[i]) ** 2).sum()
        report["speaker_fraction_of_within_variance"] = explained / max(total, 1e-300)
        unique_speakers = np.unique(speakers)
        if len(unique_speakers) >= 2:
            correct, seen = 0, 0
            for s in unique_speakers:
                held = speakers == s
                rest = ~held
                present = [c for c in classes if np.any(rest & (labels == c))]
                cents = np.stack([values[rest & (labels == c)].mean(axis=0) for c in present])
                scale = values[rest].std(axis=0) + 1e-12
                d = (((values[held][:, None, :] - cents[None]) / scale) ** 2).sum(axis=-1)
                predicted = np.asarray(present)[d.argmin(axis=1)]
                correct += int((predicted == labels[held]).sum())
                seen += int(held.sum())
            report["leave_one_speaker_out_nearest_centroid_accuracy"] = correct / seen
    return report


def pair_changes(initial, selected):
    """Every class pair before and after training: the mean (Fisher) can rise while single pairs fall.

    Reports how many pairs lost separation, the largest relative loss, and the
    weakest pair before and after, so that an improvement of the average is
    never mistaken for a simultaneous improvement of all classes.
    """
    before, after = initial.get("pair_distance_ratios"), selected.get("pair_distance_ratios")
    if not before or not after:
        return None
    common = sorted(set(before) & set(after))
    change = {key: after[key] / max(before[key], 1e-300) for key in common}
    worsened = sorted((key for key in common if change[key] < 1), key=change.get)
    return {"pairs": len(common), "pairs_worsened": len(worsened),
            "largest_relative_loss": None if not worsened else 1 - change[worsened[0]],
            "most_worsened_pair": worsened[0] if worsened else None,
            "fisher_ratio": [initial["fisher_ratio"], selected["fisher_ratio"]],
            "worst_pair_distance_ratio": [initial["worst_pair_distance_ratio"], selected["worst_pair_distance_ratio"]],
            "mean_improved_while_worst_pair_fell": bool(
                selected["fisher_ratio"] > initial["fisher_ratio"]
                and selected["worst_pair_distance_ratio"] < initial["worst_pair_distance_ratio"])}


def _invariance(engine, member, size):
    """Classifier-free verification of the learned representation on TRAIN (selected state)."""
    from .invariance import invariance_report

    rows = engine.train_rows
    if engine.records is not None and len(rows) > 4096:
        records = np.unique(engine.codes["record"][rows])
        chosen = np.random.default_rng([engine.config.seed, 5]).permutation(records)
        keep, total = [], 0
        for record in chosen:
            keep.append(record)
            total += int(np.sum(engine.codes["record"][rows] == record))
            if total >= 4096:
                break
        rows = rows[np.isin(engine.codes["record"][rows], keep)]
    rows = np.sort(rows)
    ordered = np.concatenate(engine.chunks(rows, size))
    values = engine.all_features(member, rows, size).cpu().numpy()
    names = np.asarray(engine.label_names, dtype=object)
    labels = [names[engine.single_label[row]] if engine.single[row] else None for row in ordered]
    speakers = engine.codes["speaker"][ordered] if engine.codes["speaker"] is not None else np.zeros(len(ordered))
    conditions = None if engine.codes["condition"] is None else engine.codes["condition"][ordered]
    records = None if engine.codes["record"] is None else engine.codes["record"][ordered]
    return invariance_report(values, labels, speakers, conditions=conditions, records=records, seed=engine.config.seed)


def _representation(engine, member, rows, size):
    """Separation of the law outputs (log|X'|) and of the standardized formula outputs."""
    torch = engine.torch
    rows = np.asarray(rows)
    single = engine.single[rows]
    rows = rows[single]
    if len(rows) > engine.config.representation_rows:
        rows = np.sort(np.random.default_rng([engine.config.seed, 3]).choice(rows, engine.config.representation_rows,
                                                                              replace=False))
    if len(rows) < 3:
        return {"status": "insufficient"}
    spectra_parts, feature_parts = [], []
    with torch.no_grad():
        for chunk in engine.chunks(rows, size):
            features, spectra = engine.features_with_spectra(member, chunk)
            feature_parts.append(((features - member.center) / member.scale).cpu().numpy())
            if spectra:
                spectra_parts.append(np.concatenate([np.log1p(np.abs(value.cpu().numpy())).reshape(len(chunk), -1)
                                                     for value in spectra.values()], axis=1))
            else:
                tensors, _ = engine.fetch_inputs(_TorchArray(torch, engine.primary, engine.precision), chunk, engine.primary)
                spectra_parts.append(np.concatenate([np.log1p(np.abs(tensors[name].cpu().numpy())).reshape(len(chunk), -1)
                                                     for name in engine.names if np.iscomplexobj(engine.raw[name])], axis=1))
    ordered = np.concatenate(engine.chunks(rows, size))
    labels = engine.single_label[ordered]
    speakers = None if engine.codes["speaker"] is None else engine.codes["speaker"][ordered]
    result = {"rows": int(len(ordered)), "split": engine.monitor_kind,
              "features": representation_report(np.concatenate(feature_parts), labels, speakers)}
    if spectra_parts and spectra_parts[0].shape[1]:
        result["spectrum_log_magnitude"] = representation_report(np.concatenate(spectra_parts), labels, speakers)
    return result


# --------------------------------------------------------------------------- #
# Public entry points.
# --------------------------------------------------------------------------- #

def fit_joint(expression, inputs, labels, speakers, *, specs, layouts, fft_sizes=None, time_frames=None,
              conditions=None, owners=None, record_ids=None, weights=None, classes=None, config=None,
              objective=None, device="cpu", gpu_count=1, enabled=None, fit_ast=True, fit_transform=True):
    """Fit one label-free transform and all phoneme decision functions simultaneously.

    Inputs are batched terminal arrays (NumPy, memory-mapped NumPy or CuPy). A
    complete complex RFFT terminal can additionally receive exact tapered time
    frames via ``time_frames``; the RFFT is then recomputed inside the graph.
    Only terminal history contributes to the per-observation transform.
    """
    return fit_joint_many([expression], inputs, labels, speakers, specs=specs, layouts=layouts, fft_sizes=fft_sizes,
                          time_frames=time_frames, conditions=conditions, owners=owners, record_ids=record_ids,
                          weights=weights, classes=classes, config=config, objective=objective, device=device,
                          gpu_count=gpu_count, enabled=enabled, fit_ast=fit_ast, fit_transform=fit_transform)[0]


class _EveryFormulaFailed(Exception):
    """Internal: no member survived preparation; ``failures`` maps each expression to its exception."""

    def __init__(self, failures):
        super().__init__("every formula failed")
        self.failures = failures


def fit_joint_many(expressions: Sequence[Node], inputs, labels, speakers, *, specs, layouts, fft_sizes=None,
                   time_frames=None, conditions=None, owners=None, record_ids=None, weights=None, classes=None,
                   config=None, objective=None, device="cpu", gpu_count=1, enabled=None, fit_ast=True,
                   fit_transform=True, errors="raise"):
    """Optimize several formulas (and ``config.population`` coefficient sets each) on shared mini-batches.

    Every member has its own law, AST coefficients, decision head, optimizer and
    best state, and is initialized exactly as ``fit_joint`` would initialize it
    alone. Members read the same batches; inside one update the rows and the
    RFFT of every micro-batch are computed once and shared by all members
    (``JointConfig.input_cache_mb``). With float64 the result of every
    expression equals its separate ``fit_joint`` result up to rounding.

    ``errors="raise"`` propagates the first formula error. ``errors="collect"``
    isolates failures: a formula outside its numerical domain, with constant
    outputs or failing during training is returned as the exception instead
    of a JointFit, and the other formulas continue.
    Returns one JointFit (or exception) per expression, the best population
    member by the monitored objective.
    """
    if errors not in {"raise", "collect"}:
        raise ValueError("errors must be raise or collect")
    try:
        prepared = _prepare(expressions, inputs, labels, speakers, specs=specs, layouts=layouts, fft_sizes=fft_sizes,
                            time_frames=time_frames, conditions=conditions, owners=owners, record_ids=record_ids,
                            weights=weights, classes=classes, config=config, objective=objective, device=device,
                            gpu_count=gpu_count, enabled=enabled, fit_ast=fit_ast, fit_transform=fit_transform,
                            errors=errors)
    except _EveryFormulaFailed as failed:
        # Every formula failed during preparation: still one result (its own exception) per formula,
        # so each failure stays attributed to its formula and stage.
        if errors == "raise":
            raise next(iter(failed.failures.values())) from None
        return [failed.failures[index] for index in range(len(expressions))]
    (engine, members, micro, eval_size, initial_monitor, statistical_batch, gradient_checks, initial_norms,
     precision_report, compile_report, autotune_report, initial_records, started_wall) = prepared
    failures = engine.failures
    result = _train(engine, members, micro, eval_size, initial_monitor, statistical_batch, errors=errors)
    sharing = {"expressions": len(expressions), "members": len(members),
               "input_cache_budget_bytes": engine.input_cache_bytes,
               "input_cache_hits": engine.stats.get("input_cache_hits", 0),
               "input_cache_misses": engine.stats.get("input_cache_misses", 0),
               "input_cache_rejected": engine.stats.get("input_cache_rejected", 0)}

    fits = []
    for expression_index, expression in enumerate(expressions):
        if expression_index in failures:
            fits.append(failures[expression_index])
            continue
        candidates = [(state, member) for (index, member), state in zip(members, result["states"])
                      if index == expression_index and not state.get("failed")]
        if not candidates:
            fits.append(next(state["failed"] for (index, _), state in zip(members, result["states"])
                             if index == expression_index))
            continue
        best_state, best_member = min(candidates, key=lambda item: item[0]["best_objective"])
        try:
            fit = _finish(engine, best_member, best_state, result, micro, eval_size,
                          gradient_checks.get(id(best_member), []), initial_norms.get(id(best_member), {}),
                          precision_report, compile_report, autotune_report,
                          initial_records.get(id(best_member), {}), started_wall,
                          population=[{"member": member.index, "best_objective": state["best_objective"]}
                                      for state, member in candidates])
        except (FormulaError, ConstantFeatures, ValueError, FloatingPointError, OverflowError) as error:
            if errors == "raise":
                raise
            fits.append(error)
            continue
        fit.diagnostics["shared_training"] = sharing
        fits.append(fit)
    return fits


def _prepare(expressions, inputs, labels, speakers, *, specs, layouts, fft_sizes, time_frames, conditions, owners,
             record_ids, weights, classes, config, objective, device, gpu_count, enabled, fit_ast, fit_transform,
             errors="raise"):
    """Data, members, initial decision, precision, autotuning, gradient checks and loss balance."""
    numerical = (FormulaError, ConstantFeatures, ValueError, FloatingPointError, OverflowError)
    config = config or JointConfig()
    torch, devices, hardware = _torch_devices(device, gpu_count)
    config = _apply_hardware_profile(config, hardware)
    started_wall = perf_counter()
    engine = _Engine(torch, devices, list(expressions), inputs, labels, speakers, specs=specs, layouts=layouts,
                     fft_sizes=fft_sizes, time_frames=time_frames, conditions=conditions, owners=owners,
                     record_ids=record_ids, weights=weights, classes=classes, config=config, objective=objective,
                     enabled=enabled, fit_ast=fit_ast, fit_transform=fit_transform)
    members = []
    engine.failures = {}
    engine.hardware = hardware

    def isolate(expression_index, error):
        if errors == "raise":
            raise error
        engine.failures.setdefault(expression_index, error)

    for expression_index, expression in enumerate(expressions):
        for member_index in range(config.population):
            # Seeded by the population index only: an expression is initialized
            # identically whether it is fitted alone or together with others.
            try:
                members.append((expression_index, _Member(torch, expression, engine.context, config, 0, member_index)))
            except numerical as error:
                isolate(expression_index, error)
                break
    if not members:
        raise _EveryFormulaFailed(engine.failures)
    statistical_batch = config.rows_per_update
    micro = config.micro_batch if isinstance(config.micro_batch, int) else statistical_batch
    engine.build_store("float64")

    # FFT replay audit: recomputed RFFT against the stored reference, every row.
    for name in engine.time_frames:
        if name not in engine.fft_sizes:
            continue
        for chunk in engine.chunks(engine.selected, 4096):
            with torch.no_grad():
                frames = engine.store.fetch(f"{name}::pcm", chunk, engine.primary)
                spectrum = torch.fft.rfft(frames, n=engine.fft_sizes[name], dim=-1)
                reference = engine.store.fetch(name, chunk, engine.primary)
                delta = float((spectrum - reference).abs().max())
                maximum = float(reference.abs().max())
            relative = delta / maximum if maximum else delta
            tolerance = 4e-6 if np.asarray(engine.raw[name]).dtype == np.complex64 else 2e-10
            if relative > tolerance:
                raise ValueError(f"tapered PCM / Fourier reference mismatch for {name}: {relative:.6g}")
            audit = engine.fft_audit[name]
            audit["max_absolute_difference"] = max(delta, audit["max_absolute_difference"])
            audit["max_relative_difference"] = max(relative, audit["max_relative_difference"])

    # Initial standardization and convex warm start of every decision head.
    initial_records = {}
    engine.share_inputs(len(members) > 1)
    valid = []
    for expression_index, member in members:
        try:
            _initialize_member(engine, member, micro, config, initial_records)
        except numerical as error:
            isolate(expression_index, error)
            continue
        valid.append((expression_index, member))
    engine.share_inputs(False)
    members = [(index, member) for index, member in valid if index not in engine.failures]
    if not members:
        raise _EveryFormulaFailed(engine.failures)
    return _prepare_rest(engine, members, micro, statistical_batch, config, devices, started_wall, initial_records,
                         numerical, isolate)


def _initialize_member(engine, member, micro, config, initial_records):
    """Initial standardization and optional convex warm start of one member's decision."""
    torch = engine.torch
    with torch.no_grad():
        features = engine.all_features(member, engine.train_rows, micro)
        if not bool(torch.isfinite(features).all()):
            raise FormulaError("joint AST initial output is outside the numerical domain")
    ordered = np.concatenate(engine.chunks(engine.train_rows, micro))
    weights_np = engine.row_weights["train"][ordered]
    values = features.cpu().numpy()
    center = weights_np @ values / weights_np.sum()
    spread = np.sqrt(weights_np @ (values - center) ** 2 / weights_np.sum())
    floor = np.maximum(np.finfo(np.float64).eps * 32 * np.abs(values).max(axis=0), np.finfo(np.float64).tiny)
    varying = spread > floor
    if not varying.any():
        raise ConstantFeatures("joint model yields constant training features")
    scale = np.where(varying, spread, np.maximum(np.abs(center), 1.0))
    member.center = torch.as_tensor(center, device=engine.primary)
    member.scale = torch.as_tensor(scale, device=engine.primary)
    member.varying = torch.as_tensor(varying, device=engine.primary)
    if config.warm_start:
        target_rows = engine.target[ordered]
        warm = fit_model(values, [tuple(np.asarray(engine.label_names)[row > 0]) for row in target_rows],
                         None, weights=weights_np / weights_np.sum() * len(weights_np), classes=engine.label_names,
                         decision=member.decision, max_iter=120, coefficient_bound=config.classifier_bound)
        # Express the convex decision in this member's standardization.
        ratio = scale / warm.scale
        shift = (center - warm.center) / warm.scale
        w = warm.weights * ratio[:, None]
        b = warm.bias + shift @ warm.weights
        q = np.zeros_like(warm.weights)
        if warm.quadratic is not None:
            q = warm.quadratic * (ratio ** 2)[:, None]
            w = w + 2 * (ratio * shift)[:, None] * warm.quadratic
            b = b + (shift ** 2) @ warm.quadratic
        with torch.no_grad():
            member.weight.copy_(torch.as_tensor(np.clip(w, -config.classifier_bound, config.classifier_bound)))
            member.bias.copy_(torch.as_tensor(b))
            member.quadratic.copy_(torch.as_tensor(np.clip(q, -config.classifier_bound, config.classifier_bound)))
        initial_records[id(member)] = {"warm_start_iterations": warm.diagnostics.get("iterations")}


def _set_precision(engine, precision):
    if engine.precision != precision:
        engine.precision = precision
        engine.context["precision"] = precision
        engine.build_store(precision)


def _precision_probe(engine, members, rows, tolerance):
    """Float32 against float64 on ``rows``: standardized features and logits; leaves the engine in float32.

    The decision starts at zero coefficients (``warm_start=False``), where every
    logit is the same constant in both precisions: a logit comparison alone is
    then vacuous (difference exactly 0 whatever the features). The standardized
    features ``z = (f - center) / scale`` that the decision consumes are
    therefore compared too; since the logits are ``z W + b`` (+ ``(z*z) Q``),
    their float32 error is bounded through ``z`` for any later coefficients.
    Both comparisons use the same relative criterion
    ``max |a64 - a32| <= tolerance * max(1, max |a64|)``.
    """
    torch = engine.torch
    _set_precision(engine, "float64")
    with torch.no_grad():
        reference = [member.logits(engine.features(member, rows)) for member in members]
        _set_precision(engine, "float32")
        reduced = [member.logits(engine.features(member, rows)) for member in members]
    feature_errors, logit_errors, agreements, finite = [], [], [], True
    feature_scale = logit_scale = 1.0
    informative = False
    for (z_ref, logits_ref), (z_red, logits_red) in zip(reference, reduced):
        finite = finite and bool(torch.isfinite(z_red).all()) and bool(torch.isfinite(logits_red).all())
        feature_errors.append(float((z_ref - z_red).abs().max()))
        logit_errors.append(float((logits_ref - logits_red).abs().max()))
        feature_scale = max(feature_scale, float(z_ref.abs().max()))
        logit_scale = max(logit_scale, float(logits_ref.abs().max()))
        agreements.append(float((logits_ref.argmax(1) == logits_red.argmax(1)).double().mean()))
        # Logits that do not vary over rows do not depend on the features: their comparison is vacuous.
        informative = informative or bool(float((logits_ref - logits_ref[:1]).abs().max()) > 0)
    feature_error, logit_error = max(feature_errors), max(logit_errors)
    accepted = bool(finite and feature_error <= tolerance * feature_scale and logit_error <= tolerance * logit_scale)
    return {"max_standardized_feature_difference": feature_error, "standardized_feature_scale": feature_scale,
            "max_logit_difference": logit_error, "logit_scale": logit_scale, "logit_check_informative": informative,
            "argmax_agreement": min(agreements), "finite": finite, "rows": int(len(rows)),
            "tolerance": tolerance, "accepted": accepted}


def _prepare_rest(engine, members, micro, statistical_batch, config, devices, started_wall, initial_records,
                  numerical, isolate):
    torch = engine.torch
    # Precision selection, verified on a probe batch against float64.
    precision_report = {"requested": config.precision, "selected": "float64"}
    probe = engine.chunks(engine.train_rows, min(micro, 256))[0]
    if config.precision in {"float32", "auto"}:
        probe_report = _precision_probe(engine, [member for _, member in members], probe, config.precision_tolerance)
        precision_report.update(probe_report)
        # An explicit float32 request is honoured but never reported as verified when the probe failed.
        precision_report["forced"] = bool(config.precision == "float32" and not probe_report["accepted"])
        if config.precision == "auto" and not probe_report["accepted"]:
            _set_precision(engine, "float64")
        precision_report["selected"] = engine.precision
    # Optional graph compilation.
    compile_report = {"requested": config.compile, "used": False}
    if config.compile != "off":
        capable = devices[0].type == "cuda" and torch.cuda.get_device_capability(devices[0])[0] >= 7
        if config.compile == "on" or capable:
            try:
                for _, member in members:
                    member.compiled = torch.compile(member.shard_features, dynamic=True)
                    engine.features(member, probe)
                compile_report["used"] = True
            except Exception as exc:  # fallback to eager, recorded
                for _, member in members:
                    member.compiled = None
                compile_report["error"] = f"{type(exc).__name__}: {exc}"[:300]
        else:
            compile_report["reason"] = "auto enables compilation only on CUDA compute capability >= 7.0"

    # Micro-batch autotuning by measured throughput (statistical batch unchanged).
    autotune_report = None
    if config.micro_batch == "auto":
        candidates = sorted({size for size in (64, 128, 256, 512, 1024, 2048, 4096)
                             if size <= max(64, statistical_batch)} | {min(statistical_batch, len(engine.train_rows))})
        timings = []
        member = members[0][1]
        for size in candidates:
            rows = engine.train_rows[:size]
            try:
                for repeat in range(2):
                    started = perf_counter()
                    features = engine.features(member, rows)
                    value = engine.total(member, engine.terms(member, features, rows))
                    value.backward()
                    if devices[0].type == "cuda":
                        torch.cuda.synchronize(devices[0])
                    elapsed = perf_counter() - started
                for parameter in member.trainable.values():
                    parameter.grad = None
                timings.append({"micro_batch": size, "rows_per_second": len(rows) / elapsed})
            except Exception as error:
                if not _is_oom(torch, error):
                    raise
                engine.stats["oom_events"] += 1
                if devices[0].type == "cuda":
                    torch.cuda.empty_cache()
                timings.append({"micro_batch": size, "error": "out_of_memory"})
                break
        valid = [row for row in timings if "rows_per_second" in row]
        micro = max(valid, key=lambda row: row["rows_per_second"])["micro_batch"] if valid else 64
        autotune_report = {"measurements": timings, "selected_micro_batch": micro}
    micro = max(1, min(micro, statistical_batch))

    # Gradient verification of every member on the probe batch (float64 graph).
    gradient_checks, initial_norms = {}, {}
    if config.gradient_check:
        # Every member is verified, as when each formula is fitted alone: at the
        # starting point and, when that point is not differentiable in some
        # checked direction (exact ties), strictly at a nearby differentiable point.
        # A failure is isolated to its formula (collect mode), never attributed to the whole group.
        for expression_index, member in members:
            if expression_index in engine.failures:
                continue
            try:
                initial, initial_norms[id(member)] = _verify_gradients(engine, member, probe)
                if any(not row["differentiable"] for row in initial):
                    initial = initial + _verify_gradients(engine, member, probe, differentiable_point=True)[0]
            except numerical as error:
                isolate(expression_index, error)
                continue
            gradient_checks[id(member)] = initial
        members = [(index, member) for index, member in members if index not in engine.failures]
        if not members:
            raise _EveryFormulaFailed(engine.failures)

    # Loss balancing: no auxiliary term may start above the classification term.
    eval_size = max(micro, 256)
    initial_monitor = {}
    engine.share_inputs(len(members) > 1)
    for _, member in members:
        objective_value, terms = engine.evaluate(member, engine.train_rows, "train", eval_size)
        if config.balance == "initial":
            base = max(terms["classification"], 1e-12)
            for key, value in terms.items():
                if key in _CONSTANT_TERMS or key == "classification" or value <= 0:
                    continue
                # Damp only terms that start larger than classification; terms that are
                # already small are satisfied and are never amplified (amplifying
                # logit-variance terms rewards flat, uninformative logits).
                member.multipliers[key] = float(np.clip(base / value, 0.1, 1.0))
        initial_monitor[id(member)] = engine.evaluate(member, engine.monitor_rows, "monitor", eval_size)
    engine.share_inputs(False)

    return (engine, members, micro, eval_size, initial_monitor, statistical_batch, gradient_checks, initial_norms,
            precision_report, compile_report, autotune_report, initial_records, started_wall)


def _plan(engine, config, statistical_batch):
    """Resolved budget, evaluation period, patience, restarts and epoch gate (recorded in the audit).

    Everything is derived from the number of class-stratified batches per epoch
    of the TRAIN rows, so the schedule follows the data instead of a fixed count
    of updates: the same formula on 7 or 27 classes, 10 or 160 speakers, short
    or long recordings sees the same number of passes over its observations.
    """
    batches = _record_batches(engine.train_rows, engine.records, engine.target, statistical_batch,
                              np.random.default_rng([config.seed, 0]), config.batch_unit)
    per_epoch = max(1, len(batches))
    legacy = config.schedule_revision < 2
    adaptive = config.steps == "auto"
    if adaptive:
        minimum = max(config.min_steps, math.ceil(config.min_epochs * per_epoch))
        # Small datasets have few batches per epoch: at least 4 x min_steps updates are allowed
        # (the plateau rule still stops a converged run early).
        maximum = max(minimum, min(config.max_steps, max(math.ceil(config.max_epochs * per_epoch), 4 * config.min_steps)))
    else:
        minimum = maximum = int(config.steps)
    if isinstance(config.eval_every, int) and config.eval_every > 0:
        eval_every, eval_source = config.eval_every, "configured"
    elif legacy:
        eval_every, eval_source = max(1, maximum // 16), "legacy_steps_div_16"
    else:
        eval_every, eval_source = max(1, min(200, round(per_epoch / 4), maximum // 16)), "quarter_epoch"
    if config.patience == "auto":
        patience, patience_source = max(3, math.ceil(per_epoch / eval_every)), "one_epoch_of_evaluations"
    else:
        patience, patience_source = int(config.patience), "configured"
    if config.restarts == "auto":
        restarts = 1 if adaptive else 2
    else:
        restarts = int(config.restarts)
    # Early stopping and restarts are decided only after the gate: no state can be restored and
    # no run can end before every observation was used min_epochs times (or the budget ends).
    gate = 0 if legacy else minimum if adaptive else min(maximum, math.ceil(config.min_epochs * per_epoch))
    return {"adaptive_budget": adaptive, "schedule_revision": config.schedule_revision,
            "batches_per_epoch": per_epoch, "rows_per_update": int(statistical_batch),
            "train_rows": int(len(engine.train_rows)), "min_steps": int(minimum), "max_steps": int(maximum),
            "min_epochs": config.min_epochs, "max_epochs": config.max_epochs if adaptive else maximum / per_epoch,
            "eval_every": int(eval_every), "eval_every_source": eval_source, "patience": int(patience),
            "patience_source": patience_source, "restarts": int(restarts), "gate_steps": int(gate),
            "plateau_tolerance": config.plateau_tolerance if adaptive and not legacy else None,
            "learning_rate": None}


def _probe_learning_rate(engine, member, kind, micro, eval_size, statistical_batch, plan):
    """Deterministic learning-rate choice: same start, same batches, lowest monitored objective.

    Each candidate ``lr_reference * factor`` runs the same short sequence of
    updates (a quarter epoch, 4..16 updates, on quarter-size batches of the
    TRAIN rows) from the same starting point; the candidate with the lowest
    monitored objective (TRAIN monitor, never VALIDATION or TEST) is kept. When
    the winner lies at an end of the grid, the grid is extended by its own
    ratio (at most twice). The member is restored to its starting point.
    """
    torch, config = engine.torch, engine.config
    origin = member.snapshot()
    steps = config.lr_probe_steps or int(np.clip(math.ceil(plan["batches_per_epoch"] / 4), 4, 16))
    rows = max(2, min(statistical_batch, max(64, statistical_batch // 4)))
    batches = _record_batches(engine.train_rows, engine.records, engine.target, rows,
                              np.random.default_rng([config.seed, 15485863]), config.batch_unit)
    outcomes = []

    def trial(factor):
        rate = config.lr_reference * factor
        member.restore(origin)
        optimizer = _optimizer(torch, kind, member, config, learning_rate=rate)
        scratch = {"nan_recoveries": 0, "best": origin, "lr_scale": 1.0, "stopped": False}
        for index in range(steps):
            if scratch["stopped"]:
                break
            batch = batches[index % len(batches)]
            _update(engine, member, optimizer, batch, min(micro, len(batch)), kind, scratch["lr_scale"], scratch,
                    record=False)
        value, _ = engine.evaluate(member, engine.monitor_rows, "monitor", eval_size)
        outcomes.append({"learning_rate": rate, "factor": factor, "monitor_objective": float(value),
                         "finite": bool(np.isfinite(value)), "nan_recoveries": scratch["nan_recoveries"]})

    def best():
        finite = [row for row in outcomes if row["finite"] and not row["nan_recoveries"]] or \
            [row for row in outcomes if row["finite"]]
        return min(finite, key=lambda row: row["monitor_objective"]) if finite else None

    for factor in sorted(config.lr_candidates, reverse=True):
        trial(factor)
    # A winner at either end of the grid is not bracketed: the grid is extended by the same ratio
    # (at most two extra candidates) until an inner candidate wins.
    factors = sorted(config.lr_candidates)
    ratio = factors[1] / factors[0] if len(factors) > 1 else 3.0
    for _ in range(2):
        winner = best()
        if winner is None or len(factors) < 2:
            break
        tried = sorted(row["factor"] for row in outcomes)
        if winner["factor"] == tried[0]:
            trial(tried[0] / ratio)
        elif winner["factor"] == tried[-1] and winner["nan_recoveries"] == 0:
            trial(tried[-1] * ratio)
        else:
            break
    member.restore(origin)
    winner = best()
    chosen = winner["learning_rate"] if winner else config.lr_reference * min(config.lr_candidates)
    return chosen, {"method": "short_probe_lowest_monitor_objective", "updates_per_candidate": steps,
                    "rows_per_probe_update": rows, "selection_split": engine.monitor_kind,
                    "candidates": outcomes, "selected": chosen,
                    "bracketed": bool(winner) and min(row["factor"] for row in outcomes) < winner["factor"]
                    < max(row["factor"] for row in outcomes),
                    "probe_updates_total": steps * len(outcomes)}


def _coverage(engine, seen, uses):
    """How the optimizer used the TRAIN rows: per class, speaker and recording (no row is ever excluded)."""
    rows = engine.train_rows
    seen_rows, use_rows = seen[rows], uses[rows]
    weights = engine.row_weights["train"][rows]
    total_weight = float(weights.sum()) or 1.0

    def summary(mask):
        count = int(mask.sum())
        return {"rows": count, "rows_seen": int(seen_rows[mask].sum()),
                "fraction_seen": float(seen_rows[mask].mean()) if count else None,
                "mean_uses": float(use_rows[mask].mean()) if count else None,
                "min_uses": int(use_rows[mask].min()) if count else None}

    per_class = {str(name): summary(engine.target[rows, index] > 0) for index, name in enumerate(engine.label_names)}
    result = {"rows": int(len(rows)), "unique_rows_seen": int(seen_rows.sum()),
              "fraction_unique_rows_seen": float(seen_rows.mean()) if len(rows) else 0.0,
              "weighted_fraction_seen": float(weights[seen_rows].sum() / total_weight),
              "mean_uses_per_row": float(use_rows.mean()) if len(rows) else 0.0,
              "min_uses_per_row": int(use_rows.min()) if len(rows) else 0,
              "max_uses_per_row": int(use_rows.max()) if len(rows) else 0,
              "per_class": per_class, "weighting": "1/windows per recording (every recording has equal total weight)",
              "selection": "every epoch is a permutation of all TRAIN rows; no row or class is excluded"}
    for key in ("speaker", "record"):
        codes = engine.codes.get(key)
        if codes is None:
            continue
        values = codes[rows]
        groups = np.unique(values)
        seen_groups = np.unique(values[seen_rows])
        fractions = np.asarray([seen_rows[values == group].mean() for group in groups])
        result[f"{key}s"] = {"count": int(len(groups)), "with_rows_seen": int(len(seen_groups)),
                             "min_fraction_seen": float(fractions.min()) if len(fractions) else None,
                             "mean_fraction_seen": float(fractions.mean()) if len(fractions) else None}
    return result


def _train(engine, members, micro, eval_size, initial_monitor, statistical_batch, errors="raise"):
    torch, config = engine.torch, engine.config
    numerical = (FormulaError, ConstantFeatures, ValueError, FloatingPointError, OverflowError)

    def fail(member, state, error):
        # collect mode: one formula leaving its domain stops only that member.
        if errors == "raise":
            raise error
        for parameter in member.trainable.values():
            parameter.grad = None
        state.update(stopped=True, stop_reason="formula_error", failed=error)
    plan = _plan(engine, config, statistical_batch)
    steps, eval_every = plan["max_steps"], plan["eval_every"]
    states = []
    for _, member in members:
        objective_value, terms = initial_monitor[id(member)]
        states.append({"best_objective": objective_value, "best_terms": terms, "best_step": 0,
                       "best": member.snapshot(), "initial": member.snapshot(),
                       "initial_objective": objective_value, "patience": 0, "restarts": 0, "lr_scale": 1.0,
                       "nan_recoveries": 0, "stopped": False, "stop_reason": None, "trace": [],
                       "evaluations": [{"step": 0, "monitor_objective": objective_value}],
                       "optimizer_kind": config.optimizer if config.optimizer != "compare" else None,
                       "comparison": None, "max_gradients": {}, "clip_events": 0,
                       "learning_rate": None if config.learning_rate == "auto" else float(config.learning_rate),
                       "learning_rate_probe": None})
    seen = np.zeros(engine.count, dtype=bool)
    uses = np.zeros(engine.count, dtype=np.int32)
    batches_per_epoch = None
    start_step = 0
    epoch, cursor = 0, 0
    optimizers = [None] * len(members)
    backward_seconds = 0.0
    checkpoint = config.checkpoint
    if config.resume and checkpoint and Path(checkpoint).exists():
        payload = _load_checkpoint(torch, checkpoint)
        # Keys that cannot change the optimized values are not compared: resuming may use
        # another stop point, cache budget or micro-batch (accumulation is exact).
        volatile = {"resume", "stop_after", "input_cache_mb", "micro_batch", "checkpoint_every"}
        # Options added in later versions are absent from older checkpoints: they took their
        # default value then, so the defaults fill the gap (an older run had no such option).
        saved_config = {**JointConfig().to_dict(), **LEGACY_CHECKPOINT_DEFAULTS, **payload["config"]} \
            if "schedule_revision" not in payload["config"] else {**JointConfig().to_dict(), **payload["config"]}
        saved_config = {key: value for key, value in saved_config.items() if key not in volatile}
        current_config = {key: value for key, value in config.to_dict().items() if key not in volatile}
        if payload["identity"] != engine.identity or saved_config != current_config:
            raise ValueError("checkpoint belongs to other data or another configuration")
        start_step, epoch, cursor = payload["step"], payload["epoch"], payload["cursor"]
        seen = payload["seen"]
        uses = payload.get("uses", seen.astype(np.int32))
        backward_seconds = payload["backward_seconds"]
        for (_, member), state, saved in zip(members, states, payload["members"]):
            member.restore(saved["current"])
            member.multipliers = saved["multipliers"]
            for key in ("best_objective", "best_terms", "best_step", "patience", "restarts", "lr_scale",
                        "nan_recoveries", "stopped", "stop_reason", "trace", "evaluations", "optimizer_kind",
                        "comparison", "max_gradients", "clip_events", "initial_objective"):
                state[key] = saved[key]
            state["best_is_average"] = saved.get("best_is_average", False)
            state["learning_rate"] = saved.get("learning_rate", state["learning_rate"])
            state["learning_rate_probe"] = saved.get("learning_rate_probe")
            state["last_restart_step"] = saved.get("last_restart_step", 0)
            state["best"] = saved["best"]
            state["initial"] = saved["initial"]
            state["average"] = saved.get("average")
            if saved.get("failed_message") is not None:
                state["failed"] = FormulaError(saved["failed_message"])
        for index, ((_, member), state, saved) in enumerate(zip(members, states, payload["members"])):
            optimizers[index] = _optimizer(torch, state["optimizer_kind"], member, config, state["lr_scale"],
                                           state["learning_rate"])
            optimizers[index].load_state_dict(saved["optimizer"])
    # Automatic learning rate: one deterministic probe per member before the first update.
    if config.learning_rate == "auto" and start_step == 0:
        for (_, member), state in zip(members, states):
            if state["learning_rate"] is not None:
                continue
            try:
                state["learning_rate"], state["learning_rate_probe"] = _probe_learning_rate(
                    engine, member, state["optimizer_kind"] or "adam", micro, eval_size, statistical_batch, plan)
            except numerical as error:
                fail(member, state, error)
    # Optimizer comparison phase: each candidate runs the same budget from the same state.
    if config.optimizer == "compare" and start_step == 0:
        budget = max(2, int(steps * config.compare_fraction / max(1, len(config.compare))))
        for index, ((_, member), state) in enumerate(zip(members, states)):
            origin = member.snapshot()
            outcomes = []
            for kind in config.compare:
                member.restore(origin)
                optimizer = _optimizer(torch, kind, member, config, learning_rate=state["learning_rate"])
                trial_epoch, trial_cursor = 0, 0
                for trial_step in range(budget):
                    batches = _record_batches(engine.train_rows, engine.records, engine.target, statistical_batch,
                                              np.random.default_rng([config.seed, 104729, trial_epoch]), config.batch_unit)
                    if trial_cursor >= len(batches):
                        trial_epoch, trial_cursor = trial_epoch + 1, 0
                        continue
                    batch = batches[trial_cursor]
                    trial_cursor += 1
                    _update(engine, member, optimizer, batch, micro, kind,
                            _schedule(config, trial_step, budget), state, record=False)
                objective_value, _ = engine.evaluate(member, engine.monitor_rows, "monitor", eval_size)
                outcomes.append({"optimizer": kind, "steps": budget, "monitor_objective": objective_value,
                                 "finite": bool(np.isfinite(objective_value))})
            finite = [row for row in outcomes if row["finite"]]
            chosen = min(finite, key=lambda row: row["monitor_objective"])["optimizer"] if finite else "adam"
            member.restore(origin)
            state["optimizer_kind"] = chosen
            state["comparison"] = {"budget_steps_per_candidate": budget, "candidates": outcomes, "selected": chosen,
                                   "selection_split": engine.monitor_kind, "note":
                                   "every candidate starts from the same state and sees the same batches"}
        start_step = 0
    for index, ((_, member), state) in enumerate(zip(members, states)):
        if optimizers[index] is None:
            optimizers[index] = _optimizer(torch, state["optimizer_kind"] or "adam", member, config, state["lr_scale"],
                                           state["learning_rate"])
    step = start_step
    while step < steps:
        if config.stop_after is not None and step >= config.stop_after:
            break
        if all(state["stopped"] for state in states):
            break
        batches = _record_batches(engine.train_rows, engine.records, engine.target, statistical_batch,
                                  np.random.default_rng([config.seed, epoch]), config.batch_unit)
        batches_per_epoch = len(batches)
        if cursor >= len(batches):
            epoch, cursor = epoch + 1, 0
            continue
        batch = batches[cursor]
        cursor += 1
        seen[batch] = True
        uses[batch] += 1
        factor = _schedule(config, step, steps)
        engine.share_inputs(len(members) > 1 or micro < len(batch))
        for index, ((_, member), state) in enumerate(zip(members, states)):
            if state["stopped"]:
                continue
            started = perf_counter()
            try:
                _update(engine, member, optimizers[index], batch, micro, state["optimizer_kind"],
                        factor * state["lr_scale"], state, record=True, step=step)
                if config.average:
                    _accumulate_average(member, state, config.average)
            except numerical as error:
                fail(member, state, error)
            backward_seconds += perf_counter() - started
        engine.share_inputs(False)
        step += 1
        if step % eval_every == 0 or step == steps:
            engine.share_inputs(len(members) > 1)
            for index, ((_, member), state) in enumerate(zip(members, states)):
                if state["stopped"]:
                    continue
                try:
                    objective_value, terms = engine.evaluate(member, engine.monitor_rows, "monitor", eval_size)
                    candidate = member.snapshot()
                    averaged, used_average = None, False
                    if config.average and state.get("average") is not None:
                        # The parameter average is scored on the same monitor; training continues
                        # from the current iterate either way.
                        current = candidate
                        member.restore(state["average"])
                        averaged, averaged_terms = engine.evaluate(member, engine.monitor_rows, "monitor", eval_size)
                        if np.isfinite(averaged) and (not np.isfinite(objective_value) or averaged < objective_value):
                            objective_value, terms, candidate = averaged, averaged_terms, member.snapshot()
                            used_average = True
                        member.restore(current)
                except numerical as error:
                    fail(member, state, error)
                    continue
                state["evaluations"].append({"step": step, "monitor_objective": objective_value}
                                            | ({"averaged_objective": averaged} if averaged is not None else {}))
                improved = np.isfinite(objective_value) and objective_value < state["best_objective"] * (1 - config.min_delta)
                if improved:
                    state.update(best_objective=objective_value, best_terms=terms, best_step=step,
                                 best=candidate, patience=0, best_is_average=used_average)
                    continue
                state["patience"] += 1
                if not np.isfinite(objective_value):
                    state["nan_recoveries"] += 1
                if step < plan["gate_steps"] and np.isfinite(objective_value):
                    continue  # before the epoch gate: keep training, never restore or stop
                exhausted = state["patience"] >= plan["patience"]
                if exhausted or not np.isfinite(objective_value):
                    if state["restarts"] < plan["restarts"]:
                        _restart(engine, member, state, index, optimizers)
                    else:
                        state.update(stopped=True, stop_reason="early_stopping_patience_exhausted")
            # Adaptive budget: stop when the best monitored objective gained less than the plateau
            # tolerance over the last epoch (after the gate), instead of running to max_steps.
            if plan["plateau_tolerance"] is not None and step >= plan["gate_steps"]:
                for index, ((_, member), state) in enumerate(zip(members, states)):
                    if state["stopped"] or state["best_step"] == 0 or \
                            step - state.get("last_restart_step", 0) < plan["batches_per_epoch"]:
                        continue
                    earlier = [row["monitor_objective"] for row in state["evaluations"]
                               if row["step"] <= step - plan["batches_per_epoch"] and np.isfinite(row["monitor_objective"])]
                    if not earlier:
                        continue
                    reference = min(earlier)
                    gain = (reference - state["best_objective"]) / max(abs(reference), 1e-12)
                    if gain < plan["plateau_tolerance"]:
                        if state["restarts"] < plan["restarts"]:
                            _restart(engine, member, state, index, optimizers)
                        else:
                            state.update(stopped=True, stop_reason="converged_plateau")
            engine.share_inputs(False)
        if checkpoint and config.checkpoint_every and step % config.checkpoint_every == 0:
            _save_checkpoint(torch, checkpoint, _payload(engine, members, states, optimizers, step, epoch, cursor,
                                                         seen, backward_seconds, uses))
    if checkpoint:
        _save_checkpoint(torch, checkpoint, _payload(engine, members, states, optimizers, step, epoch, cursor,
                                                     seen, backward_seconds, uses))
    for state in states:
        if not state["stopped"] and step >= steps:
            state["stop_reason"] = "budget_exhausted"
        elif not state["stopped"]:
            state["stop_reason"] = "interrupted"
    return {"states": states, "steps_run": step, "epochs": epoch + (cursor / batches_per_epoch if batches_per_epoch else 0),
            "observations_seen": int(seen[engine.train_rows].sum()), "batches_per_epoch": batches_per_epoch,
            "backward_seconds": backward_seconds, "plan": plan, "coverage": _coverage(engine, seen, uses)}


def _accumulate_average(member, state, decay):
    """Exponential average of every parameter (Polyak averaging), detached from the graph."""
    current = member.snapshot()
    average = state.get("average")
    if average is None:
        state["average"] = current
        return
    for key, value in current.items():
        if key.startswith("__"):
            average[key] = value  # standardization follows the iterate
        else:
            average[key].mul_(decay).add_(value, alpha=1 - decay)


def _restart(engine, member, state, index, optimizers):
    """Return to the best state, reduce the step size and perturb the law (escape a plateau)."""
    torch, config = engine.torch, engine.config
    member.restore(state["best"])
    state["average"] = None
    state["restarts"] += 1
    state["last_restart_step"] = state["evaluations"][-1]["step"] if state["evaluations"] else 0
    state["lr_scale"] *= config.restart_decay
    state["patience"] = 0
    if config.restart_noise:
        generator = torch.Generator(device="cpu").manual_seed(config.seed * 1000 + state["restarts"] + 31 * member.index)
        with torch.no_grad():
            for key, value in member.trainable.items():
                if "::" in key:
                    noise = torch.randn(value.shape, generator=generator, dtype=torch.float64).to(value.device)
                    value.add_(config.restart_noise * (value.abs() + 0.01) * noise)
        member.clamp()
    optimizers[index] = _optimizer(torch, state["optimizer_kind"] or "adam", member, config, state["lr_scale"],
                                   state["learning_rate"])
    state["trace"].append({"event": "restart", "restart": state["restarts"], "lr_scale": state["lr_scale"],
                           "step_size": state["learning_rate"] * state["lr_scale"] if state["learning_rate"] else None,
                           "restored_step": state["best_step"], "at_step": state["last_restart_step"]})


def _update(engine, member, optimizer, batch, micro, kind, lr_factor, state, *, record, step=0):
    """One optimizer update over ``batch`` with gradient accumulation, clipping and rollback."""
    torch, config = engine.torch, engine.config
    for group in getattr(optimizer, "param_groups", []):
        if "base_lr" in group:
            group["lr"] = group["base_lr"] * lr_factor
    if kind != "lbfgs":
        optimizer.zero_grad(set_to_none=True)
    weights = engine.row_weights["train"]
    micro_size = int(micro)
    batch_features = None
    loss_value, term_values = 0.0, {}

    def accumulate():
        nonlocal loss_value, term_values, micro_size, batch_features
        while True:
            try:
                loss_value, term_values, batch_features, _ = engine.batch_objective(member, batch, micro_size)
                return loss_value
            except Exception as error:
                if not _is_oom(torch, error) or micro_size <= 1:
                    raise
                engine.stats["oom_events"] += 1
                if engine.input_cache is not None:
                    engine.share_inputs(True)  # release shared inputs before retrying
                if engine.devices[0].type == "cuda":
                    torch.cuda.empty_cache()
                for parameter in member.trainable.values():
                    parameter.grad = None
                micro_size = max(1, micro_size // 2)
                engine.stats["micro_batch_changes"].append(micro_size)

    if kind == "lbfgs":
        def closure():
            optimizer.zero_grad(set_to_none=True)
            value = accumulate()
            return torch.as_tensor(value, dtype=torch.float64)
        try:
            optimizer.step(closure)
        except RuntimeError as error:
            if "nan" not in str(error).lower():
                raise
        grads_ok = True
    else:
        accumulate()
        grads_ok = np.isfinite(loss_value)
    norms, clipped = {}, False
    if kind != "lbfgs":
        if config.mode == "alternating":
            schedule = [name for name in ("classifier", "transform", "ast")
                        if any(("::" in key) == (name == "transform") and (key == "ast") == (name == "ast")
                               and (name != "classifier" or _group_of(key) == "classifier")
                               for key in member.trainable)]
            active = schedule[step % len(schedule)] if schedule else "classifier"
            for key, parameter in member.trainable.items():
                group = "transform" if "::" in key else "ast" if key == "ast" else "classifier"
                if group != active:
                    parameter.grad = None
        else:
            active = "all"
        groups = {}
        for key, parameter in member.trainable.items():
            if parameter.grad is not None:
                groups.setdefault(_group_of(key), []).append(parameter)
                block = _block_of(key)
                norm = float(torch.linalg.vector_norm(parameter.grad))
                norms[block] = norms.get(block, 0.0) + norm
                grads_ok = grads_ok and np.isfinite(norm)
        if grads_ok and config.clip_norm:
            for name, tensors in groups.items():
                total = float(torch.nn.utils.clip_grad_norm_(tensors, config.clip_norm))
                if total > config.clip_norm:
                    clipped = True
        if grads_ok:
            optimizer.step()
        else:
            state["nan_recoveries"] += 1
            member.restore(state["best"])
            # Halved once: _update applies lr_scale to base_lr at the next step (2.6.1 also
            # halved base_lr here, i.e. a factor 1/4 per rollback).
            state["lr_scale"] *= 0.5
            optimizer.state.clear()
    else:
        active = "all"
    member.clamp()
    if not grads_ok and state["nan_recoveries"] > 3:
        state.update(stopped=True, stop_reason="nonfinite_objective_repeated")
    # Feature standardization follows the representation slowly (whole batch, detached).
    with torch.no_grad():
        if config.ema > 0 and np.isfinite(loss_value) and grads_ok and batch_features is not None:
            ordered = np.concatenate(engine.chunks(batch, micro_size)) if len(batch) > micro_size else batch
            w = torch.as_tensor(weights[ordered], device=engine.primary)
            w = w / w.sum().clamp_min(1e-300)
            mean = w @ batch_features
            spread = torch.sqrt(w @ (batch_features - mean).square())
            m = config.ema
            new_center = (1 - m) * member.center + m * mean
            new_scale = torch.where(member.varying, (1 - m) * member.scale + m * spread.clamp_min(1e-12), member.scale)
            if bool(torch.isfinite(new_center).all()) and bool(torch.isfinite(new_scale).all()):
                member.center, member.scale = new_center, new_scale
    if record:
        state["clip_events"] += int(clipped)
        for key, value in norms.items():
            state["max_gradients"][key] = max(value, state["max_gradients"].get(key, 0.0))
        state["trace"].append({"step": step, "loss": loss_value, "trainable": active, "lr_factor": lr_factor,
                               "rows": int(len(batch)), "clipped": clipped,
                               "terms": term_values, "gradient_norms": norms})


def _payload(engine, members, states, optimizers, step, epoch, cursor, seen, backward_seconds, uses=None):
    return {"format": "phonolab_joint_checkpoint_v1", "identity": engine.identity, "config": engine.config.to_dict(),
            "step": step, "epoch": epoch, "cursor": cursor, "seen": seen, "backward_seconds": backward_seconds,
            "uses": uses,
            "members": [{"current": member.snapshot(), "multipliers": dict(member.multipliers),
                         "optimizer": optimizer.state_dict(),
                         **{key: state[key] for key in ("best_objective", "best_terms", "best_step", "patience",
                                                         "restarts", "lr_scale", "nan_recoveries", "stopped",
                                                         "stop_reason", "trace", "evaluations", "optimizer_kind",
                                                         "comparison", "max_gradients", "clip_events",
                                                         "initial_objective", "best", "initial")},
                         "failed_message": str(state["failed"]) if state.get("failed") is not None else None,
                         "average": state.get("average"), "best_is_average": state.get("best_is_average", False),
                         "learning_rate": state.get("learning_rate"),
                         "learning_rate_probe": state.get("learning_rate_probe"),
                         "last_restart_step": state.get("last_restart_step", 0)}
                        for (_, member), state, optimizer in zip(members, states, optimizers)]}


def _finish(engine, member, state, result, micro, eval_size, gradient_checks, initial_norms, precision_report,
            compile_report, autotune_report, warm, started_wall, population):
    """Final evaluation; reduced precision is verified again at the selected coefficients.

    The probe that selected float32 ran at the starting point. Training moves
    the AST, the spectral laws and the decision, so the comparison is repeated
    on the selected state. If it fails under ``precision="auto"``, this
    member's final evaluation (representation, objective, invariance, report)
    runs in float64; the engine returns to float32 afterwards so that other
    members are unaffected. Under an explicit ``float32`` the failure is
    reported, not hidden.
    """
    precision_report = dict(precision_report)
    switched = False
    if engine.precision == "float32":
        working = member.snapshot()
        member.restore(state["best"])
        probe = engine.chunks(engine.train_rows, min(micro, 256))[0]
        final = _precision_probe(engine, [member], probe, engine.config.precision_tolerance)
        member.restore(working)
        precision_report["selected_state_check"] = final
        if not final["accepted"] and engine.config.precision == "auto":
            _set_precision(engine, "float64")
            switched = True
            precision_report["final_evaluation"] = "float64"
        else:
            precision_report["final_evaluation"] = "float32"
            if not final["accepted"]:
                precision_report["forced"] = True
    try:
        return _finish_evaluation(engine, member, state, result, micro, eval_size, gradient_checks, initial_norms,
                                  precision_report, compile_report, autotune_report, warm, started_wall, population)
    finally:
        if switched:
            _set_precision(engine, "float32")


def _thin(rows, limit):
    """At most ``limit`` evenly spaced rows, always keeping the first and the last (journal size)."""
    if len(rows) <= limit:
        return rows
    keep = np.unique(np.linspace(0, len(rows) - 1, limit).round().astype(int))
    return [rows[index] for index in keep]


def _decision_is_constant(member):
    """True when every decision coefficient except the biases is exactly zero (the starting point)."""
    torch = member.torch
    with torch.no_grad():
        largest = float(member.weight.abs().max())
        if member.decision == "quadratic":
            largest = max(largest, float(member.quadratic.abs().max()))
    return largest == 0.0


def _convex_decision(engine, member, state, eval_size):
    """Convex refit of the decision on the member's current TRAIN representation; kept only if better."""
    torch, config = engine.torch, engine.config
    features = engine.all_features(member, engine.train_rows, eval_size).cpu().numpy()
    ordered = np.concatenate(engine.chunks(engine.train_rows, eval_size))
    weights_np = engine.row_weights["train"][ordered]
    target_rows = engine.target[ordered]
    polished = fit_model(features, [tuple(np.asarray(engine.label_names)[row > 0]) for row in target_rows], None,
                         weights=weights_np / weights_np.sum() * len(weights_np), classes=engine.label_names,
                         decision=member.decision, max_iter=150, coefficient_bound=config.classifier_bound)
    before = member.snapshot()
    center, scale = member.center.cpu().numpy(), member.scale.cpu().numpy()
    ratio = scale / polished.scale
    shift = (center - polished.center) / polished.scale
    w = polished.weights * ratio[:, None]
    b = polished.bias + shift @ polished.weights
    q = np.zeros_like(polished.weights)
    if polished.quadratic is not None:
        q = polished.quadratic * (ratio ** 2)[:, None]
        w = w + 2 * (ratio * shift)[:, None] * polished.quadratic
        b = b + (shift ** 2) @ polished.quadratic
    with torch.no_grad():
        member.weight.copy_(torch.as_tensor(w))
        member.bias.copy_(torch.as_tensor(b))
        member.quadratic.copy_(torch.as_tensor(q))
    objective_value, terms = engine.evaluate(member, engine.monitor_rows, "monitor", eval_size)
    report = {"monitor_objective_before": state["best_objective"], "monitor_objective_after": objective_value,
              "rows": int(len(ordered)), "decision": member.decision, "method": "fit_model_convex_decision"}
    if np.isfinite(objective_value) and objective_value < state["best_objective"]:
        state["best_objective"], state["best_terms"] = objective_value, terms
        state["best"] = member.snapshot()
        report["accepted"] = True
    else:
        member.restore(before)
        report["accepted"] = False
    return report


def _convergence(state, result, member, selected, initial_terms=None):
    """Explicit convergence verdict; a constant (all-zero) decision is never reported as converged."""
    plan = result.get("plan") or {}
    initial, best = state["initial_objective"], state["best_objective"]
    relative = (initial - best) / max(abs(initial), 1e-12) if np.isfinite(initial) and np.isfinite(best) else None
    per_epoch = plan.get("batches_per_epoch") or 1
    last = result["steps_run"]
    earlier = [row["monitor_objective"] for row in state["evaluations"]
               if row["step"] <= last - per_epoch and np.isfinite(row["monitor_objective"])]
    recent = [row["monitor_objective"] for row in state["evaluations"] if np.isfinite(row["monitor_objective"])]
    last_epoch_gain = ((min(earlier) - min(recent)) / max(abs(min(earlier)), 1e-12)) if earlier and recent else None
    constant = _decision_is_constant(member)
    reason = state["stop_reason"]
    tolerance = plan.get("plateau_tolerance") or engine_default_plateau()
    if reason in {"formula_error", "nonfinite_objective_repeated"}:
        status = "failed"
    elif reason == "interrupted":
        status = "interrupted"
    elif constant:
        status = "no_progress_constant_decision"
    elif "convex_decision_fallback" in selected:
        status = "decision_from_convex_fallback"
    elif state["best_step"] == 0 and selected == "initial":
        status = "no_progress"
    elif reason == "budget_exhausted" and (last_epoch_gain is None or last_epoch_gain >= tolerance):
        status = "budget_exhausted_still_improving"
    else:
        status = "converged"
    return {"status": status, "converged": status == "converged", "decision_is_zero": constant,
            "initial_objective": initial, "best_objective": best, "relative_improvement": relative,
            "last_epoch_relative_improvement": last_epoch_gain, "plateau_tolerance": tolerance,
            "epochs_run": result["epochs"], "gate_steps": plan.get("gate_steps"), "stop_reason": reason,
            "selected_state": selected, "best_step": state["best_step"]}


def engine_default_plateau():
    return JointConfig.__dataclass_fields__["plateau_tolerance"].default


def _finish_evaluation(engine, member, state, result, micro, eval_size, gradient_checks, initial_norms,
                       precision_report, compile_report, autotune_report, warm, started_wall, population):
    torch, config = engine.torch, engine.config
    representation = {}
    # Representation before (initial state) and after (selected state).
    rows_for_report = engine.monitor_rows
    member.restore(state["initial"])
    representation["initial"] = _representation(engine, member, rows_for_report, eval_size)
    member.restore(state["best"])
    selected = "initial" if state["best_step"] == 0 else (
        "best_monitored_parameter_average" if state.get("best_is_average") else "best_monitored")
    # Final convex polish of the decision on the selected representation.
    polish = None
    if config.polish:
        polish = _convex_decision(engine, member, state, eval_size)
    # A decision left at its constant starting point is never reported as converged: the convex
    # optimum of the decision on the selected representation is computed and kept when it lowers
    # the monitored objective (the representation itself is unchanged).
    fallback = None
    if config.decision_fallback == "auto" and _decision_is_constant(member) and not (polish or {}).get("accepted"):
        fallback = _convex_decision(engine, member, state, eval_size)
        if fallback["accepted"]:
            selected = "convex_decision_fallback" if state["best_step"] == 0 else selected + "+convex_decision_fallback"
    representation["selected"] = _representation(engine, member, rows_for_report, eval_size)
    representation["pair_changes"] = {
        space: pair_changes(representation["initial"][space], representation["selected"][space])
        for space in ("features", "spectrum_log_magnitude")
        if isinstance(representation["initial"].get(space), dict) and isinstance(representation["selected"].get(space), dict)
    }
    with torch.no_grad():
        observed = engine.all_features(member, engine.train_rows, eval_size)
        magnitude = observed.abs().amax(dim=0)
        span = observed.amax(dim=0) - observed.amin(dim=0)
        if not bool(torch.isfinite(observed).all()):
            raise FormulaError("joint model reached a nonfinite result")
        if not bool((span > torch.finfo(observed.dtype).eps * 32 * magnitude).any()):
            raise ConstantFeatures("joint model yields constant training features")
    final_objective, final_terms = engine.evaluate(member, engine.train_rows, "train", eval_size)
    invariance = _invariance(engine, member, eval_size)
    gradient_final = []
    if config.gradient_check:
        # The gradient is verified again on the selected (updated) coefficients.
        probe = engine.chunks(engine.train_rows, min(micro, 256))[0]
        gradient_final = _verify_gradients(engine, member, probe)[0]
        if any(not row["differentiable"] for row in gradient_final):
            gradient_final = gradient_final + _verify_gradients(engine, member, probe, differentiable_point=True)[0]
    initial_checks = [row for row in gradient_checks if row["point"] == "current"]
    perturbed_checks = [row for row in gradient_checks if row["point"] != "current"]
    perturbed_checks += [row for row in gradient_final if row["point"] != "current"]
    gradient_summary = (gradient_verification_summary(
        initial_checks, perturbed_checks, [row for row in gradient_final if row["point"] == "current"])
        if config.gradient_check else None)
    result_laws = {
        name: {"layout": member.laws[name], "reference": member.references[name], "degree": config.degree,
               "enabled": sorted(member.enabled), "interpolation": config.interpolation,
               "coefficients": {key: value.detach().cpu().tolist() for key, value in params.items()}}
        for name, params in member.law_params.items()
    }
    trace = _thin([row for row in state["trace"] if "loss" in row], 240)
    maximum_gradients = dict(initial_norms)
    for key, value in state["max_gradients"].items():
        maximum_gradients[key] = max(value, maximum_gradients.get(key, 0.0))
    transform_tensors = [value for key, value in member.trainable.items() if "::" in key]
    diagnostics = {
        "engine": "phonolab-joint-2.1",
        "loss": final_objective, "terms": final_terms, "trace": trace,
        "events": [row for row in state["trace"] if "event" in row],
        "mode": config.mode, "steps": result["plan"]["max_steps"], "steps_configured": config.steps,
        "steps_run": result["steps_run"], "adaptive": {**result["plan"], "learning_rate": state.get("learning_rate"),
                                                       "learning_rate_probe": state.get("learning_rate_probe")},
        "convergence": _convergence(state, result, member, selected), "coverage": result["coverage"],
        "decision_fallback": fallback,
        "epochs_run": result["epochs"], "batches_per_epoch": result["batches_per_epoch"],
        "observations_seen": result["observations_seen"], "train_rows": int(len(engine.train_rows)),
        "monitor": {"kind": engine.monitor_kind, "rows": int(len(engine.monitor_rows)),
                    "initial_objective": state["initial_objective"], "best_objective": state["best_objective"],
                    "best_step": state["best_step"], "evaluations": state["evaluations"]},
        "selected_state": selected, "stop_reason": state["stop_reason"], "restarts": state["restarts"],
        "nan_recoveries": state["nan_recoveries"], "clip_events": state["clip_events"],
        "optimizer": state["optimizer_kind"], "optimizer_comparison": state["comparison"], "decision": member.decision,
        "population": population, "polish": polish, "warm_start": warm,
        "loss_balance_multipliers": dict(member.multipliers),
        "config": config.to_dict(),
        "backend": "torch_reverse_mode", "devices": [str(item) for item in engine.devices],
        "hardware": getattr(engine, "hardware", None),
        "cuda_peak_memory_bytes": ([int(engine.torch.cuda.max_memory_allocated(item)) for item in engine.devices]
                                   if engine.devices[0].type == "cuda" else None),
        "precision": precision_report, "compile": compile_report, "micro_batch": micro,
        "micro_batch_autotune": autotune_report, "data_residency": engine.store.mode if engine.store else None,
        "accumulation": {"method": "exact_two_pass_feature_vjp" if micro < engine.config.rows_per_update
                         else "single_pass_whole_batch",
                         "two_pass_micro_batches": engine.stats.get("two_pass_micro_batches", 0),
                         "micro_batch_changes_after_oom": list(engine.stats["micro_batch_changes"])},
        "host_to_device_bytes": engine.stats["host_to_device_bytes"], "oom_events": engine.stats["oom_events"],
        "gradient_max_norms": maximum_gradients, "gradient_checks": gradient_checks,
        "gradient_checks_after_training": gradient_final, "gradient_verification": gradient_summary,
        "fft": engine.fft_audit,
        "aggregate": "full" if len(engine.selected) == engine.count else "deterministic_sample",
        "rows_used": int(len(engine.selected)), "rows_total": engine.count, "sample_seed": config.seed,
        "sampled_row_indices": engine.selected.tolist() if len(engine.selected) != engine.count else None,
        "hard_negative_rows": engine.hard_negative_rows, "temporal_pairs": engine.temporal_pairs_total,
        "transform_parameters": sum(value.numel() for value in transform_tensors),
        "formula_cost": member.result_spec.cost, "symbolic_nodes": member.ast_nodes,
        "representation": representation, "invariance": invariance,
        "training_wall_seconds": perf_counter() - started_wall,
        "backward_wall_dispatch_seconds": result["backward_seconds"],
        "timing_device_synchronization": "implicit_in_metric_copies",
    }
    quadratic = member.quadratic.detach().cpu().numpy() if member.decision == "quadratic" else None
    model = FormulaModel(engine.label_names, member.center.cpu().numpy(), member.scale.cpu().numpy(),
                         member.weight.detach().cpu().numpy(), member.bias.detach().cpu().numpy(),
                         np.full(len(engine.label_names), 0.5), member.result_spec.shape,
                         member.result_spec.kind == "complex", 0.0, diagnostics, quadratic)
    return JointFit(model, tuple(member.ast.detach().cpu().tolist()), JointTransform(result_laws), diagnostics)
