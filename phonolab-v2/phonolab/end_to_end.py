"""Reverse-mode optimization of causal Fourier laws and symbolic decisions."""

from __future__ import annotations

from dataclasses import dataclass
from math import log, prod
from time import perf_counter
from typing import Mapping

import numpy as np

from .ast import FormulaError, Node, Spec, _apply, infer, operation_spec
from .optimize import ConstantFeatures, FormulaModel, _node_paths, _targets, _weighted_samples


@dataclass(frozen=True)
class JointConfig:
    steps: int = 80
    mode: str = "joint"
    rank: int = 2
    degree: int = 2
    learning_rate: float = 0.035
    max_rows: int | None = None
    seed: int = 0
    gradient_check: bool = True
    bounds: float = 4.0

    def __post_init__(self):
        if self.mode not in {"joint", "alternating"}:
            raise ValueError("joint fitting mode must be joint or alternating")
        if self.steps < 1 or self.rank < 0 or self.degree < 1 or self.seed < 0:
            raise ValueError("invalid joint fitting steps, rank, degree or seed")
        if self.max_rows is not None and self.max_rows < 2:
            raise ValueError("a sampled joint aggregate needs at least two rows")
        if not np.isfinite([self.bounds, self.learning_rate]).all() or min(self.bounds, self.learning_rate) <= 0:
            raise ValueError("joint learning rate and bounds must be finite and positive")


class _TorchArray:
    """NumPy-shaped operations used by the shared AST and spectral laws."""

    def __init__(self, torch, device):
        self.torch, self.device = torch, device
        self.linalg = self
        self.float64, self.complex128, self.int64 = torch.float64, torch.complex128, torch.int64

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


def _law(xp, value, params, degree, reference, layout, enabled):
    original_shape = value.shape
    value = value[:, None, :] if layout == "frequency" else value
    _, times, bins = value.shape
    context, t, f = _stats(xp, value, reference)
    if "frequency" in params:
        value = _linear_sample(xp, value, _axis_warp(xp, context, params["frequency"], t, bins, degree))
    if "time" in params:
        transposed = xp.swapaxes(value, -1, -2)
        transformed = _linear_sample(xp, transposed, _axis_warp(xp, context, params["time"], f, times, degree))
        value = xp.swapaxes(transformed, -1, -2)
    # Local time-frequency polynomials are multiplied by signal-dependent scalars.
    t_grid = t[:, None] + xp.zeros_like(f)[None, :]
    f_grid = xp.zeros_like(t)[:, None] + f[None, :]
    fields = [xp.ones_like(t_grid)]
    for order in range(1, degree + 1):
        fields.extend(t_grid ** i * f_grid ** (order - i) for i in range(order + 1))
    surface = xp.stack(tuple(fields), axis=0).reshape(len(fields), -1)
    if "amplitude" in enabled:
        gain = _matmul(xp, _matmul(xp, context, params["amplitude"]), surface).reshape(-1, times, bins)
        value = value * xp.exp(2 * xp.tanh(gain))
    if "phase" in enabled:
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
                                law["layout"], frozenset(law["enabled"]))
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


DEFAULT_JOINT_OBJECTIVE = {
    "classification": 1.0, "separation": 0.08, "speaker_stability": 0.12,
    "condition_stability": 0.08, "paired_stability": 0.2, "regularization": 0.002,
    "false_positive": 0.06, "false_negative": 0.06, "worst_group": 0.12,
    "temporal": 0.02, "transform_regularization": 0.005, "feature_collapse": 0.03,
    "complexity": 0.001, "cost": 0.001,
}


def _torch_devices(device, gpu_count):
    try:
        import torch
    except ImportError as exc:
        raise RuntimeError("joint spectral training requires the optional PyTorch dependency") from exc
    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    if device == "gpu":
        device = "cuda"
    if device == "cpu":
        return torch, (torch.device("cpu"),)
    if device != "cuda" and not device.startswith("cuda:"):
        raise ValueError(f"unknown joint optimization device {device}")
    first = int(device.partition(":")[2] or 0)
    gpu_count = gpu_count or 1
    if first < 0 or gpu_count < 1 or first + gpu_count > torch.cuda.device_count():
        raise RuntimeError("requested CUDA devices are unavailable to PyTorch")
    return torch, tuple(torch.device(f"cuda:{index}") for index in range(first, first + gpu_count))


def _pair_indices(record_ids):
    previous, first, second = {}, [], []
    for index, record in enumerate(record_ids):
        if record in previous:
            first.append(previous[record])
            second.append(index)
        previous[record] = index
    return first, second


def _select_rows(count, maximum, target, records, seed):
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
        raise ValueError("sampled joint loss lacks positive or negative support for a class; increase max_rows")
    return np.sort(chosen)


def _group_plan(torch, device, groups, owners, weights, target):
    if groups is None:
        return []
    groups = np.asarray(groups, dtype=str)
    owners = np.asarray(owners, dtype=str) if owners is not None else np.repeat("", len(groups))
    result = []
    for label in range(target.shape[1]):
        subset = np.flatnonzero(target[:, label])
        if not len(subset):
            continue
        keys = np.stack((owners[subset], groups[subset]), axis=1)
        cells, cell = np.unique(keys, axis=0, return_inverse=True)
        _, parent = np.unique(cells[:, 0], return_inverse=True)
        children = np.bincount(parent)
        keep = children[parent[cell]] > 1
        if not keep.any():
            continue
        subset, cell = subset[keep], cell[keep]
        inv, cell = np.unique(cell, return_inverse=True)
        _, parent = np.unique(parent[inv], return_inverse=True)
        masses = np.bincount(cell, weights=weights[subset])
        result.append((
            torch.as_tensor(subset, device=device), torch.as_tensor(cell, device=device),
            torch.as_tensor(parent, device=device), torch.as_tensor(weights[subset] / masses[cell], device=device),
            torch.as_tensor(np.bincount(parent), device=device),
        ))
    return result


def _contrast_loss(torch, logits, plans):
    total = logits.new_zeros(())
    count = 0
    for subset, cells, parents, weights, children in plans:
        values = logits.new_zeros((len(parents), logits.shape[1]))
        values = values.index_add(0, cells, weights[:, None] * logits[subset])
        center = logits.new_zeros((len(children), logits.shape[1])).index_add(0, parents, values)
        residual = values - (center / children[:, None])[parents]
        total = total + residual.square().sum()
        count += residual.numel()
    return total / max(count, 1)


def fit_joint(expression, inputs, labels, speakers, *, specs, layouts, fft_sizes=None, time_frames=None,
              conditions=None, owners=None, record_ids=None, weights=None, classes=None, config=None,
              objective=None, device="cpu", gpu_count=1, enabled=None, fit_ast=True, fit_transform=True):
    """Fit one label-free transform and all phoneme decision functions simultaneously.

    Inputs are batched terminal arrays. A complete complex RFFT terminal can
    additionally receive exact taped time frames via ``time_frames``. Otherwise
    an inverse of its preserved RFFT supplies algebraically equivalent frames.
    Only terminal history contributes to the per-observation transform.
    """
    torch, devices = _torch_devices(device, gpu_count)
    config = config or JointConfig()
    enabled = LAW_BLOCKS if enabled is None else frozenset(enabled)
    if enabled - LAW_BLOCKS:
        raise ValueError("unknown joint transform block")
    if not fit_transform:
        enabled = frozenset()
    primary = devices[0]
    names = sorted(expression.inputs())
    if not names:
        raise ConstantFeatures("joint fitting requires a spectral formula input")
    laws = {name: layout for name, layout in layouts.items() if name in names} if enabled else {}
    fft_sizes = {name: size for name, size in (fft_sizes or {}).items() if name in names}
    time_frames = time_frames or {}
    n_params = max((part.value + 1 for _, part in _node_paths(expression) if part.op == "param"), default=0)
    result_spec = infer(expression, specs, n_params, causal=True)
    if not result_spec.differentiable:
        raise FormulaError("joint fitting requires a differentiable AST")
    output_width = prod(result_spec.shape) * (2 if result_spec.kind == "complex" else 1)
    label_names, target = _targets(labels, classes)
    count = len(target)
    primary_xp = _TorchArray(torch, primary)
    raw = {name: inputs[name] if type(inputs[name]).__module__.startswith("cupy") else np.asarray(inputs[name])
           for name in names}
    for name in names:
        value = raw[name]
        finite = (np.isfinite(value).all() if isinstance(value, np.ndarray)
                  else torch.isfinite(primary_xp.asarray(value)).all().item())
        if value.shape != (count, *specs[name].shape) or not finite:
            raise ValueError(f"invalid observation array for joint terminal {name}")
    for name, layout in laws.items():
        if layout not in {"frequency", "time-frequency"} or raw[name].ndim != (2 if layout == "frequency" else 3):
            raise ValueError(f"invalid time-frequency layout for {name}")
        if raw[name].dtype.kind != "c":
            raise ValueError(f"joint compensation requires a complex spectral input: {name}")
    for metadata in (speakers, conditions, owners, record_ids, weights):
        if metadata is not None and np.shape(metadata) != (count,):
            raise ValueError("joint loss metadata differs in observation count")
    selected = _select_rows(count, config.max_rows, target, record_ids, config.seed)
    subset_target = target[selected]
    metadata = [None if value is None else np.asarray(value)[selected] for value in (speakers, conditions, owners, record_ids, weights)]
    speakers, conditions, owners, records, weights = metadata
    sample_weights = _weighted_samples(len(selected), weights, speakers)
    target_t = torch.as_tensor(subset_target, device=primary)
    sample_weights_t = torch.as_tensor(sample_weights, device=primary)
    pos = np.sum(sample_weights[:, None] * subset_target, axis=0)
    neg = np.sum(sample_weights[:, None] * (1 - subset_target), axis=0)
    normalized = sample_weights[:, None] * (subset_target / pos + (1 - subset_target) / neg) / (2 * len(label_names))
    normalized = torch.as_tensor(normalized, device=primary)
    positive = target_t > 0
    active_pairs = positive.any(dim=1) & (~positive).any(dim=1)
    objective_weights = DEFAULT_JOINT_OBJECTIVE | dict(objective or {})
    if set(objective_weights) - DEFAULT_JOINT_OBJECTIVE.keys() or any(not np.isfinite(v) or v < 0 for v in objective_weights.values()) or objective_weights["classification"] <= 0:
        raise ValueError("invalid joint objective weights")
    plans = {
        "speaker_stability": _group_plan(torch, primary, speakers, None, sample_weights, subset_target),
        "condition_stability": _group_plan(torch, primary, conditions, None, sample_weights, subset_target),
        "paired_stability": _group_plan(torch, primary, conditions, owners, sample_weights, subset_target) if owners is not None else [],
    }
    worst_groups = []
    for group_values in (speakers, conditions):
        if group_values is not None:
            keys, inverse = np.unique(group_values, return_inverse=True)
            worst_groups.append((torch.as_tensor(inverse, device=primary),
                                 torch.as_tensor(np.bincount(inverse, weights=sample_weights), device=primary), len(keys)))
    temporal = _pair_indices(records) if records is not None else ([], [])
    temporal = tuple(torch.as_tensor(ids, dtype=torch.int64, device=primary) for ids in temporal)

    rng = np.random.default_rng(config.seed)
    trainable, law_params, references = {}, {}, {}

    def new(key, shape, std=0.0, initial=None, tuning=True):
        start = rng.normal(0.0, std, shape) if initial is None else np.asarray(initial, dtype=np.float64)
        tensor = torch.nn.Parameter(torch.as_tensor(start, dtype=torch.float64, device=primary), requires_grad=tuning)
        if tuning:
            trainable[key] = tensor
        return tensor

    for name, layout in laws.items():
        data = raw[name][selected]
        peak = primary_xp.asarray(data).abs().flatten(start_dim=1).amax(dim=1).cpu().numpy()
        references[name] = float(np.median(peak[peak > 0])) if np.any(peak > 0) else 1.0
        times, bins = (1, data.shape[-1]) if layout == "frequency" else data.shape[-2:]
        fields = (config.degree + 1) * (config.degree + 2) // 2
        parameters = {}
        for key in ("frequency", "time", "amplitude", "phase"):
            if key not in enabled or (key == "frequency" and bins < 3) or (key == "time" and times < 3):
                continue
            size = fields if key in {"amplitude", "phase"} else 2 * config.degree
            parameters[key] = new(f"{name}::{key}", (6, size), 0.006)
        for length, key in ((bins, "spectral_matrix"), (times, "temporal_matrix")):
            rank = min(config.rank, length)
            if key not in enabled or rank < 1 or length < 2:
                continue
            parameters[key + "_in"] = new(f"{name}::{key}_in", (length, rank), 0.5 / np.sqrt(length))
            parameters[key + "_out"] = new(f"{name}::{key}_out", (rank, length), 0.004)
            parameters[key + "_gate"] = new(f"{name}::{key}_gate", (6, 1), 0.004)
        law_params[name] = parameters

    shards = []
    pcm_tensors = []
    fft_audit = {}
    for name, size in fft_sizes.items():
        if size < 2 or raw[name].shape[-1] != size // 2 + 1 or raw[name].dtype.kind != "c":
            raise ValueError(f"differentiable FFT requires the complete RFFT for {name}")
        if name in time_frames and np.shape(time_frames[name]) != (*raw[name].shape[:-1], size):
            raise ValueError(f"invalid tapered PCM time frames for {name}")
        fft_audit[name] = {"origin": "direct_windowed_pcm" if name in time_frames else "ifft_of_preserved_complete_reference",
                           "max_absolute_difference": 0.0, "max_relative_difference": 0.0}
    for target_device, indices in zip(devices, np.array_split(selected, len(devices))):
        if not len(indices):
            continue
        xp = _TorchArray(torch, target_device)
        tensors = {}
        for name in names:
            raw_values = raw[name][indices]
            if name in fft_sizes:
                size = fft_sizes[name]
                reference_spectrum = xp.asarray(raw_values, torch.complex128)
                frames = (xp.asarray(time_frames[name][indices], torch.float64) if name in time_frames
                          else torch.fft.irfft(reference_spectrum, n=size, dim=-1))
                entries = frames.detach().requires_grad_(True)
                spectrum = torch.fft.rfft(entries, n=size, dim=-1)
                pcm_tensors.append((name, entries, tensors))
                with torch.no_grad():
                    delta = torch.abs(spectrum - reference_spectrum).max().item()
                    maximum = reference_spectrum.abs().max().item()
                relative = delta / maximum if maximum else delta
                tolerance = 4e-6 if raw_values.dtype == np.complex64 else 2e-10
                if relative > tolerance:
                    raise ValueError(f"tapered PCM / Fourier reference mismatch for {name}: {relative:.6g}")
                fft_audit[name]["max_absolute_difference"] = max(delta, fft_audit[name]["max_absolute_difference"])
                fft_audit[name]["max_relative_difference"] = max(relative, fft_audit[name]["max_relative_difference"])
                tensors[name] = spectrum
            else:
                tensors[name] = xp.asarray(raw_values)
        shards.append((xp, tensors))

    parameters = new("ast", (n_params,), initial=np.ones(n_params), tuning=bool(n_params and fit_ast))
    classifier_w = new("classifier_weight", (output_width, len(label_names)), 0.06 / np.sqrt(output_width))
    classifier_b = new("classifier_bias", (len(label_names),))

    def transform_output():
        chunks = []
        for xp, tensors in shards:
            transformed = dict(tensors)
            for name, params in law_params.items():
                local = {key: value.to(xp.device) for key, value in params.items()}
                transformed[name] = _law(xp, tensors[name], local, config.degree, references[name], laws[name], enabled)
            chunk = _torch_evaluate(expression, transformed, parameters.to(xp.device), specs, xp)
            chunks.append(_torch_model_features(chunk, xp).to(primary))
        return torch.cat(chunks, dim=0)

    with torch.no_grad():
        initial_features = transform_output()
        if not torch.isfinite(initial_features).all().item():
            raise FormulaError("joint AST initial output is outside the numerical domain")
        center = sample_weights_t @ initial_features
        initial_scale = torch.sqrt(sample_weights_t @ (initial_features - center).square())
        floor = torch.maximum(torch.finfo(initial_features.dtype).eps * 32 * initial_features.abs().amax(dim=0),
                              torch.full_like(initial_scale, torch.finfo(initial_features.dtype).tiny))
        scale = torch.where(initial_scale > floor, initial_scale, torch.maximum(center.abs(), torch.ones_like(center)))
        varying = initial_scale > floor
        has_varying = bool(varying.any())

    transform_tensors = [item for name, item in trainable.items() if "::" in name]
    ast_nodes = sum(1 for _ in _node_paths(expression))
    fixed_complexity = log(1 + ast_nodes + sum(value.numel() for value in transform_tensors))
    fixed_cost = log(1 + result_spec.cost + sum(value.numel() for value in transform_tensors))

    def loss_terms():
        scaled_features = (transform_output() - center) / scale
        logits = scaled_features @ classifier_w + classifier_b
        probability = torch.sigmoid(logits)
        signed = 2 * target_t - 1
        bce = torch.nn.functional.softplus(-signed * logits)
        loss = {"classification": torch.sum(normalized * bce),
                "false_positive": (normalized * (1 - target_t) * probability.square()).sum(),
                "false_negative": (normalized * target_t * (1 - probability).square()).sum()}
        large = torch.full_like(logits, 1e4)
        hardest_positive = torch.where(positive, logits, large).min(dim=1).values
        hardest_negative = torch.where(~positive, logits, -large).max(dim=1).values
        pairs = torch.nn.functional.relu(0.75 + hardest_negative - hardest_positive).square()
        loss["separation"] = (sample_weights_t * active_pairs * pairs).sum()
        for name, plan in plans.items():
            loss[name] = _contrast_loss(torch, logits, plan)
        worst = []
        for row_ids, sums, size in worst_groups:
            means = logits.new_zeros(size).index_add(0, row_ids, sample_weights_t * bce.mean(dim=1)) / sums
            worst.append(torch.logsumexp(means * 5, dim=0) / 5 - log(size) / 5)
        loss["worst_group"] = torch.stack(worst).mean() if worst else logits.new_zeros(())
        loss["temporal"] = (logits[temporal[1]] - logits[temporal[0]]).square().mean() if temporal[0].numel() else logits.new_zeros(())
        loss["regularization"] = classifier_w.square().mean() + classifier_b.square().mean()
        if n_params:
            loss["regularization"] = loss["regularization"] + 0.2 * (parameters - 1).square().mean()
        loss["transform_regularization"] = torch.stack([value.square().mean() for value in transform_tensors]).mean() if transform_tensors else logits.new_zeros(())
        if has_varying:
            variation = scaled_features[:, varying] - sample_weights_t @ scaled_features[:, varying]
            dispersion = sample_weights_t @ variation.square()
            loss["feature_collapse"] = torch.nn.functional.relu(0.15 - dispersion).square().mean()
        else:
            loss["feature_collapse"] = logits.new_zeros(())
        loss["complexity"] = logits.new_tensor(fixed_complexity)
        loss["cost"] = logits.new_tensor(fixed_cost)
        return sum(objective_weights[key] * value for key, value in loss.items()), loss

    optimizer = torch.optim.Adam(list(trainable.values()), lr=config.learning_rate, foreach=False)
    trace = []
    maximum_gradients = {}
    gradient_checks = []
    tolerance = 2e-5
    training_started = perf_counter()
    backward_seconds = 0.0
    for iteration in range(config.steps):
        optimizer.zero_grad(set_to_none=True)
        for _, entries, _ in pcm_tensors:
            entries.grad = None
        value, terms = loss_terms()
        if not torch.isfinite(value).item():
            raise FormulaError("joint loss crossed the finite numerical domain")
        # The Fourier tensors are shared across steps, so preserve only that
        # connected graph through backwards. Each new downstream graph replaces it.
        backward_started = perf_counter()
        value.backward(retain_graph=bool(pcm_tensors))
        backward_seconds += perf_counter() - backward_started
        gradient_tensors = {}
        for name, param in trainable.items():
            if param.grad is None:
                continue
            group = name.partition("::")[2].removesuffix("_in").removesuffix("_out").removesuffix("_gate") if "::" in name else name
            norm = torch.linalg.vector_norm(param.grad)
            gradient_tensors[group] = gradient_tensors.get(group, 0.0) + norm
        for name, tensor, _ in pcm_tensors:
            if tensor.grad is not None:
                norm = torch.linalg.vector_norm(tensor.grad).to(primary)
                gradient_tensors["windowed_pcm"] = gradient_tensors.get("windowed_pcm", 0.0) + norm
        measurements = torch.stack([value.detach(), *(term.detach() for term in terms.values()),
                                    *gradient_tensors.values()]).cpu().tolist()
        gradients = dict(zip(gradient_tensors, measurements[1 + len(terms):]))
        for key, norm in gradients.items():
            if not np.isfinite(norm):
                raise FormulaError(f"nonfinite gradient through {key}")
        for key, norm in gradients.items():
            maximum_gradients[key] = max(norm, maximum_gradients.get(key, 0.0))
        if iteration == 0 and config.gradient_check:
            checked = set()
            for key, param in trainable.items():
                group = key.partition("::")[2].removesuffix("_in").removesuffix("_out").removesuffix("_gate") if "::" in key else key
                if group in checked or param.grad is None or not param.numel():
                    continue
                checked.add(group)
                flat = param.view(-1)
                gradient = param.grad.flatten()
                index = int(gradient.abs().argmax())
                step = 1e-7 if group in {"frequency", "time"} else 1e-5
                with torch.no_grad():
                    original = flat[index].item()
                    flat[index] = original + step
                    plus = loss_terms()[0].item()
                    flat[index] = original - step
                    minus = loss_terms()[0].item()
                    flat[index] = original
                numeric = (plus - minus) / (2 * step)
                analytic = gradient[index].item()
                error = abs(numeric - analytic)
                gradient_checks.append({"block": group, "analytic": analytic, "finite_difference": numeric,
                                        "absolute_error": error, "passed": error <= tolerance * max(1.0, abs(numeric), abs(analytic))})
            if pcm_tensors:
                name, pcm, tensors = pcm_tensors[0]
                if pcm.grad is not None:
                    gradient = pcm.grad.flatten()
                    index = int(gradient.abs().argmax())
                    analytic = gradient[index].item()
                    flat = pcm.detach().clone().view(-1)
                    step = 1e-7 * max(1.0, abs(flat[index].item()))
                    original = tensors[name]
                    with torch.no_grad():
                        flat[index] += step
                        tensors[name] = torch.fft.rfft(flat.view(pcm.shape), dim=-1)
                        plus = loss_terms()[0].item()
                        flat[index] -= 2 * step
                        tensors[name] = torch.fft.rfft(flat.view(pcm.shape), dim=-1)
                        minus = loss_terms()[0].item()
                        tensors[name] = original
                    numeric = (plus - minus) / (2 * step)
                    error = abs(numeric - analytic)
                    gradient_checks.append({"block": "windowed_pcm", "analytic": analytic, "finite_difference": numeric,
                                            "absolute_error": error, "passed": error <= tolerance * max(1.0, abs(numeric), abs(analytic))})
        if config.mode == "alternating":
            blocks = ({"classifier"}, {"transform"}, {"ast"})
            present = {"classifier", *(["transform"] if transform_tensors else []), *(["ast"] if n_params and fit_ast else [])}
            schedule = tuple(next(iter(entry)) for entry in blocks if entry & present)
            step_block = schedule[iteration % len(schedule)]
            for key, param in trainable.items():
                group = "transform" if "::" in key else "ast" if key == "ast" else "classifier"
                if group != step_block:
                    param.grad = None
        else:
            step_block = "all"
        optimizer.step()
        with torch.no_grad():
            for param in trainable.values():
                param.clamp_(-config.bounds, config.bounds)
        trace.append({"step": iteration, "loss": measurements[0], "trainable": step_block,
                      "terms": dict(zip(terms, measurements[1:1 + len(terms)])), "gradient_norms": gradients})
        del value, terms
    with torch.no_grad():
        final_loss, final_terms = loss_terms()
        observed = transform_output()
        magnitude = observed.abs().amax(dim=0)
        span = observed.amax(dim=0) - observed.amin(dim=0)
        if not torch.isfinite(final_loss) or not torch.isfinite(observed).all():
            raise FormulaError("joint model reached a nonfinite result")
        if not bool((span > torch.finfo(observed.dtype).eps * 32 * magnitude).any()):
            raise ConstantFeatures("joint model yields constant training features")
    result_laws = {
        name: {"layout": laws[name], "reference": references[name], "degree": config.degree,
               "enabled": sorted(enabled), "coefficients": {key: value.detach().cpu().tolist() for key, value in params.items()}}
        for name, params in law_params.items()
    }
    fitted_transform = JointTransform(result_laws)
    diagnostics = {
        "loss": final_loss.item(), "terms": {name: term.item() for name, term in final_terms.items()}, "trace": trace,
        "mode": config.mode, "steps": config.steps, "backend": "torch_reverse_mode", "devices": [str(item) for item in devices],
        "gradient_max_norms": maximum_gradients, "gradient_checks": gradient_checks, "fft": fft_audit,
        "aggregate": "full" if len(selected) == count else "deterministic_sample", "rows_used": len(selected), "rows_total": count,
        "sample_seed": config.seed, "sampled_row_indices": selected.tolist() if len(selected) != count else None,
        "hard_negative_rows": int(active_pairs.sum().item()), "temporal_pairs": temporal[0].numel(),
        "transform_parameters": sum(value.numel() for value in transform_tensors), "formula_cost": result_spec.cost,
        "symbolic_nodes": ast_nodes,
        "training_wall_seconds": perf_counter() - training_started,
        "backward_wall_dispatch_seconds": backward_seconds,
        "timing_device_synchronization": "implicit_in_metric_copies",
    }
    model = FormulaModel(label_names, center.cpu().numpy(), scale.cpu().numpy(), classifier_w.detach().cpu().numpy(),
                         classifier_b.detach().cpu().numpy(), np.full(len(label_names), 0.5), result_spec.shape,
                         result_spec.kind == "complex", 0.0, diagnostics)
    return JointFit(model, tuple(parameters.detach().cpu().tolist()), fitted_transform, diagnostics)
