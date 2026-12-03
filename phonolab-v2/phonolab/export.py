"""Versioned deterministic artifacts and portable native code generation."""

from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
from fractions import Fraction
import json
import math
import os
from pathlib import Path
import tempfile
from typing import Any
import zlib

import numpy as np

from .ast import Node, infer
from .features import FeatureSpec
from .fourier import WindowSpec, window_values
from .recognize import RecognizerModel

MAGIC = b"PHONOLAB\x01"
MAX_ARTIFACT_BYTES = 64 * 1024**2


class ExportError(ValueError):
    """The selected representation cannot preserve the fitted model's semantics."""


def _json(model: RecognizerModel) -> str:
    return json.dumps(model.to_dict(), ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"))


def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    name = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
            name = handle.name
            handle.write(data)
        os.replace(name, path)
    finally:
        if name is not None and os.path.exists(name):
            os.unlink(name)


def load_model(path: str | Path) -> RecognizerModel:
    """Read an inert JSON or compressed binary artifact without executing code."""
    with Path(path).open("rb") as handle:
        data = handle.read(MAX_ARTIFACT_BYTES + 1)
    if len(data) > MAX_ARTIFACT_BYTES:
        raise ExportError("recognizer artifact exceeds its size limit")
    if data.startswith(MAGIC):
        digest_end = len(MAGIC) + 32
        digest = data[len(MAGIC):digest_end]
        codec = zlib.decompressobj()
        try:
            data = codec.decompress(data[digest_end:], MAX_ARTIFACT_BYTES + 1)
        except zlib.error as exc:
            raise ExportError("unreadable compressed recognizer artifact") from exc
        if len(data) > MAX_ARTIFACT_BYTES or not codec.eof or codec.unused_data or sha256(data).digest() != digest:
            raise ExportError("recognizer artifact failed its size or integrity check")
    try:
        return RecognizerModel.from_dict(json.loads(data))
    except (KeyError, TypeError, RecursionError, ValueError) as exc:
        raise ExportError(f"invalid recognizer artifact: {exc}") from exc


def _python(model: RecognizerModel) -> str:
    return f'''"""Exported deterministic recognizer for the phonolab inference runtime."""
import json

from phonolab.recognize import RecognizerModel, StreamingRecognizer

MODEL = RecognizerModel.from_dict(json.loads({_json(model)!r}))


def predict(samples, sample_rate, anchors=None):
    return MODEL.predict(samples, sample_rate, anchors)


def scores(samples, sample_rate, anchors=None):
    return MODEL.predict_scores(samples, sample_rate, anchors)


def predict_status(samples, sample_rate, anchors=None):
    return MODEL.predict_status(samples, sample_rate, anchors)


def stream(sample_rate, channels=1, **options):
    return StreamingRecognizer(MODEL, sample_rate, channels, **options)
'''


def _double(value: float) -> str:
    value = float(value)
    if not math.isfinite(value):
        raise ExportError("portable C requires finite constants")
    return repr(value)


def _c_initializer(values) -> str:
    values = list(values)
    width = 8
    if len(values) <= width:
        return "{" + ", ".join(values) + "}"
    lines = [", ".join(values[start:start + width]) for start in range(0, len(values), width)]
    return "{\n    " + ",\n    ".join(lines) + "\n}"


def _array(values: Any) -> str:
    return _c_initializer(_double(value) for value in values)


def _artifact_string(model: RecognizerModel) -> str:
    return _c_string(json.dumps(model.artifact, ensure_ascii=False, sort_keys=True, separators=(",", ":")))


def _c_background(model: RecognizerModel) -> str:
    return _c_initializer(str(int(label in model.classifier.background_labels)) for label in model.classifier.labels)


def _c_scale(model):
    if getattr(model, "input_scale", "native") == "full_scale":
        return "full scale, i.e. integer PCM divided by 2^(bits-1) (8-bit: subtract 128 first), float WAV unchanged"
    return "native units, i.e. integer PCM values as stored, float WAV unchanged"


def _c_target(model: RecognizerModel) -> int:
    return -1 if model.target is None else model.classifier.labels.index(model.target)


def _c_string(value: str) -> str:
    return '"' + "".join(f"\\{value:03o}" for value in value.encode("utf-8")) + '"'


_C_CORE = """
#include <math.h>
#include <stddef.h>
#include <stdint.h>
#include <limits.h>

#ifdef __cplusplus
extern "C" {
#endif

static const double pl_tau = 6.283185307179586;
typedef struct { double r, i; } pl_complex;

static inline pl_complex pl_z(double r, double i) {
    pl_complex z = {r, i};
    return z;
}
static inline pl_complex pl_conj(pl_complex z) { return pl_z(z.r, -z.i); }
static inline pl_complex pl_zadd(pl_complex a, pl_complex b) { return pl_z(a.r + b.r, a.i + b.i); }
static inline pl_complex pl_zsub(pl_complex a, pl_complex b) { return pl_z(a.r - b.r, a.i - b.i); }
static inline pl_complex pl_zmul(pl_complex a, pl_complex b) {
    return pl_z(a.r * b.r - a.i * b.i, a.r * b.i + a.i * b.r);
}
static inline pl_complex pl_zdiv(pl_complex a, pl_complex b, int protected_division) {
    double d = hypot(b.r, b.i);
    if (protected_division) d = fmax(d, 1.e-12);
    pl_complex product = pl_zmul(a, pl_z(b.r / d, -b.i / d));
    return pl_z(product.r / d, product.i / d);
}
static inline int pl_nonzero(pl_complex z) { return z.r != 0.0 || z.i != 0.0; }
static inline double pl_angle(pl_complex z) { return atan2(z.i, z.r); }
static inline double pl_wrap(double phase) { return atan2(sin(phase), cos(phase)); }
static inline double pl_centered_phase(double phase) {
    double modulo = fmod(phase + pl_tau * 0.5, pl_tau);
    if (modulo < 0.0) modulo += pl_tau;
    return modulo - pl_tau * 0.5;
}
static inline double pl_phase_change(pl_complex value, pl_complex past) {
    if (!pl_nonzero(value) || !pl_nonzero(past)) return 0.0;
    return pl_centered_phase(pl_angle(value) - pl_angle(past));
}
static inline double pl_sigmoid(double x) {
    double inverse = exp(-fabs(x));
    return x >= 0.0 ? 1.0 / (1.0 + inverse) : inverse / (1.0 + inverse);
}
static inline double pl_sdiv(double a, double b) {
    double d = fmax(fabs(b), 1.e-12);
    return (a * (b / d)) / d;
}
/* Python's round uses ties to even. */
static inline int64_t pl_hop(int sample_rate, double milliseconds) {
    double number = sample_rate * milliseconds / 1000.0;
    if (number >= 9223372036854775808.0) return 0;
    double integer = floor(number);
    double fraction = number - integer;
    if (fraction > 0.5 || (fraction == 0.5 && fmod(integer, 2.0) == 1.0)) integer += 1.0;
    return integer >= 1.0 ? (int64_t)integer : 1;
}
static inline int pl_bin(int size, int sample_rate, double hz) {
    int best = 0;
    double error = hz;
    for (int k = 1; k <= size / 2; ++k) {
        double next = fabs(k * (1.0 / (size * (1.0 / sample_rate))) - hz);
        if (next < error) { best = k; error = next; }
    }
    return best;
}
static inline int64_t pl_end(int64_t anchor, int64_t hop, int64_t lag) {
    int64_t grid_position = anchor / hop;
    return lag > grid_position ? -1 : (grid_position - lag) * hop;
}
static inline pl_complex pl_transform(
    const double *samples, int64_t origin, int64_t end, int channels, int channel, int size,
    const double *cos_kernel, const double *sin_kernel, const double *window, int bin
) {
    pl_complex result = {0.0, 0.0};
    if (end < 0) return result;
    int64_t start = end - size + 1;
    if (origin > (start > 0 ? start : 0)) return pl_z(NAN, NAN);
    int begin = start < 0 ? (int)(-start) : 0;
    for (int j = begin; j < size; ++j) {
        double value = samples[(size_t)(start + j - origin) * (size_t)channels + (size_t)channel];
        if (window == NULL) {
            result.r += value * cos_kernel[j];
            result.i += value * sin_kernel[j];
        } else {
            const double phase = -pl_tau * ((double)bin * j / size);
            value *= window[j];
            result.r += value * (bin == 0 ? 1.0 : size == 2 * bin ? (j % 2 == 0 ? 1.0 : -1.0) : cos(phase));
            if (bin != 0 && size != 2 * bin) result.i += value * sin(phase);
        }
    }
    return result;
}
static inline double pl_observed_frequency(pl_complex value, pl_complex past, double f, double dt) {
    if (!pl_nonzero(value) || !pl_nonzero(past)) return f;
    double phase = pl_phase_change(value, past);
    return f + pl_centered_phase(phase - pl_tau * f * dt) / (pl_tau * dt);
}
"""


def _native_shape(model: RecognizerModel, width: int) -> bool:
    return model.classifier.feature_shape == ((width,) if width > 1 else ())


def _concat_components(node: Node) -> tuple[Node, ...]:
    if node.op == "concat":
        return _concat_components(node.args[0]) + _concat_components(node.args[1])
    return (node,)


class _CCompiler:
    def __init__(self, model: RecognizerModel) -> None:
        if model.precision != "float64":
            raise ExportError("C/C++ exports require a validated float64 model")
        if model.alignment or model.joint_transform:
            raise ExportError("C/C++ does not support this fitted adaptive alignment or joint transform")
        self.components = _concat_components(model.expression)
        self.model = model
        if not _native_shape(model, len(self.components)):
            raise ExportError("C/C++ supports scalar formulas or a concatenation of scalar formulas")
        self.types = {name: source.type_spec() for name, source in model.sources.items()}
        self.statements: list[str] = []
        self.definitions: list[str] = []
        self.variables: dict[Node, tuple[str, str]] = {}
        self.kernels: dict[tuple[int, str, int], str] = {}
        self.windows: dict[tuple[int, str], str] = {}
        self.coefficients: dict[tuple[Any, ...], str] = {}
        self.bins: dict[tuple[int, float], str] = {}
        self.hops: set[str] = set()
        self.rate_guards: set[str] = set()

    def kind(self, node: Node) -> str:
        result = infer(node, self.types, len(self.model.parameters), causal=True)
        if result.shape:
            raise ExportError(f"C/C++ does not support a tensor at {node.op}")
        return result.kind

    def emit(self, expr: str, kind: str = "real") -> str:
        identifier = f"v{len(self.statements)}"
        native_type = {"real": "double", "complex": "pl_complex", "index": "int"}[kind]
        self.statements.append(f"    const {native_type} {identifier} = {expr};")
        if kind == "complex":
            self.statements.append(f"    if (!isfinite({identifier}.r) || !isfinite({identifier}.i)) return -2;")
        elif kind == "real":
            self.statements.append(f"    if (!isfinite({identifier})) return -2;")
        return identifier

    def hop(self, source: FeatureSpec) -> str:
        name = f"{source.flow}_hop"
        self.hops.add(name)
        return name

    def bin(self, source: FeatureSpec) -> tuple[str, int | None]:
        if source.bin is not None:
            return str(source.bin), source.bin
        if source.hz is None:
            raise ExportError("C/C++ requires a single bin or physical frequency for each source")
        self.rate_guards.add(f"    if ({_double(source.hz)} > sample_rate / 2.0) return -1;")
        if self.model.sample_rate is not None:
            frequencies = np.fft.rfftfreq(source.size, 1 / self.model.sample_rate)
            bin_id = int(np.argmin(np.abs(frequencies - source.hz)))
            return str(bin_id), bin_id
        key = (source.size, source.hz)
        if key not in self.bins:
            self.bins[key] = self.emit(f"pl_bin({source.size}, sample_rate, {_double(source.hz)})", "index")
        return self.bins[key], None

    def coefficient(self, source: FeatureSpec, bin_ref: str, fixed_bin: int | None, history_offset: int) -> str:
        key = (source.size, source.window, source.channel, source.flow, source.lag + history_offset, bin_ref)
        if key in self.coefficients:
            return self.coefficients[key]
        window_key = (source.size, source.window)
        size = source.size
        if fixed_bin is None:
            if window_key not in self.windows:
                name = f"pl_window_{len(self.windows)}"
                window = window_values(WindowSpec(size, 1, source.window, alignment="causal"), "float64")
                self.definitions.append(f"static const double {name}[{size}] = {_array(window)};")
                self.windows[window_key] = name
            cosine, sine, window = "NULL", "NULL", self.windows[window_key]
        else:
            kernel_key = (size, source.window, fixed_bin)
            if kernel_key not in self.kernels:
                stem = f"pl_kernel_{len(self.kernels)}"
                cos_kernel, sin_kernel = _kernel(size, source.window, fixed_bin)
                self.definitions.append(f"static const double {stem}_r[{size}] = {_array(cos_kernel)};")
                self.definitions.append(f"static const double {stem}_i[{size}] = {_array(sin_kernel)};")
                self.kernels[kernel_key] = stem
            stem = self.kernels[kernel_key]
            cosine, sine, window = f"{stem}_r", f"{stem}_i", "NULL"
        end = f"pl_end(anchor, {self.hop(source)}, INT64_C({source.lag + history_offset}))"
        result = self.emit(f"pl_transform(samples, offset, {end}, channels, {source.channel}, {size}, "
                           f"{cosine}, {sine}, {window}, {bin_ref})", "complex")
        self.coefficients[key] = result
        return result

    def source(self, name: str) -> tuple[str, str]:
        source = self.model.sources[name]
        if source.size > 16384 or source.channel >= 2**31 - 1 or source.lag + source.ancestor_count >= 2**63 - 1:
            raise ExportError("source exceeds the checked native size or index range")
        if source.history != 1:
            raise ExportError("C/C++ supports one observation per spectral source; use explicit lags")
        bin_ref, fixed_bin = self.bin(source)
        frequency = f"({bin_ref} * (1.0 / ({source.size} * (1.0 / sample_rate))))"
        key = source.property
        if key == "frequency":
            return self.emit(frequency), "real"
        value = self.coefficient(source, bin_ref, fixed_bin, 0)
        if key == "complex":
            return value, "complex"
        amplitude = f"hypot({value}.r, {value}.i)"
        basic = {"real": f"{value}.r", "imag": f"{value}.i", "amplitude": amplitude,
                 "phase": f"pl_angle({value})", "energy": f"({amplitude} * {amplitude})"}
        if key in basic:
            return self.emit(basic[key]), "real"
        if key in {"duration", "persistence", "appearance", "disappearance"}:
            # Exact presence is sensitive to floating-point cancellation in an alternate transform.
            raise ExportError(f"C/C++ cannot certify exact spectral presence for {key}")
        past = self.coefficient(source, bin_ref, fixed_bin, 1)
        previous = f"hypot({past}.r, {past}.i)"
        dt = f"((double){self.hop(source)} / sample_rate)"
        derivative = f"(({amplitude} - {previous}) / {dt})"
        derivatives = {"delta_amplitude": derivative, "growth": f"fmax({derivative}, 0.0)",
                       "decay": f"fmax(-{derivative}, 0.0)",
                       "delta_phase": f"pl_phase_change({value}, {past})",
                       "observed_frequency": f"pl_observed_frequency({value}, {past}, {frequency}, {dt})"}
        if key in derivatives:
            return self.emit(derivatives[key]), "real"
        earlier = self.coefficient(source, bin_ref, fixed_bin, 2)
        if key == "acceleration":
            return self.emit(f"({amplitude} - 2.0 * {previous} + hypot({earlier}.r, {earlier}.i)) / ({dt} * {dt})"), "real"
        if key == "frequency_shift":
            return self.emit(f"{derivatives['observed_frequency']} - "
                             f"pl_observed_frequency({past}, {earlier}, {frequency}, {dt})"), "real"
        raise ExportError(f"unsupported C/C++ spectral property: {key}")

    def node(self, node: Node) -> tuple[str, str]:
        if node in self.variables:
            return self.variables[node]
        kind = self.kind(node)
        if node.op == "input":
            result = self.source(node.value)
        elif node.op == "const":
            expr = f"pl_z({_double(node.value.real)}, {_double(node.value.imag)})" if kind == "complex" else _double(node.value)
            result = self.emit(expr, kind), kind
        elif node.op == "param":
            result = self.emit(_double(self.model.parameters[node.value])), kind
        else:
            operands = [self.node(arg) for arg in node.args]
            result = self.emit(self.operation(node.op, operands), kind), kind
        self.variables[node] = result
        return result

    @staticmethod
    def operation(op: str, operands: list[tuple[str, str]]) -> str:
        a, ak = operands[0]
        if len(operands) == 1:
            if ak == "complex":
                complex_ops = {"neg": f"pl_z(-{a}.r, -{a}.i)", "square": f"pl_zmul({a}, {a})",
                               "conj": f"pl_conj({a})", "real": f"{a}.r", "imag": f"{a}.i",
                               "abs": f"hypot({a}.r, {a}.i)", "abslog": f"log1p(hypot({a}.r, {a}.i))",
                               "phase": f"pl_angle({a})"}
                if op in complex_ops:
                    return complex_ops[op]
            else:
                real_ops = {"neg": f"-{a}", "square": f"{a} * {a}", "abs": f"fabs({a})",
                            "conj": a, "real": a, "imag": "0.0", "phase": f"atan2(0.0, {a})",
                            "abslog": f"log1p(fabs({a}))", "sigmoid": f"pl_sigmoid({a})"}
                if op in real_ops:
                    return real_ops[op]
                if op in {"sqrt", "log", "log1p", "exp", "sin", "cos", "tan", "tanh"}:
                    return f"{op}({a})"
        elif len(operands) == 2:
            b, bk = operands[1]
            if op == "phase_difference":
                phase_a = f"pl_angle({a})" if ak == "complex" else a
                phase_b = f"pl_angle({b})" if bk == "complex" else b
                return f"pl_wrap({phase_a} - {phase_b})"
            if ak == "complex" or bk == "complex":
                a = a if ak == "complex" else f"pl_z({a}, 0.0)"
                b = b if bk == "complex" else f"pl_z({b}, 0.0)"
                if op in {"add", "sub", "mul"}:
                    return f"pl_z{op}({a}, {b})"
                if op in {"div", "sdiv"}:
                    return f"pl_zdiv({a}, {b}, {int(op == 'sdiv')})"
            else:
                infix = {"add": "+", "sub": "-", "mul": "*", "div": "/", "frequency_ratio": "/"}
                calls = {"minimum": "fmin", "maximum": "fmax", "pow": "pow", "atan2": "atan2", "sdiv": "pl_sdiv"}
                if op in infix:
                    return f"{a} {infix[op]} {b}"
                if op in calls:
                    return f"{calls[op]}({a}, {b})"
        raise ExportError(f"unsupported C/C++ operation or operand type: {op}")

    def render(self) -> str:
        components = [self.node(node) for node in self.components]
        model = self.model
        rule = model.classifier
        labels = len(rule.labels)
        rate_check = f"    if (sample_rate != {model.sample_rate}) return -1;\n" if model.sample_rate else ""
        required_channels = max((source.channel for source in model.sources.values()), default=0) + 1
        definitions = "\n".join(self.definitions)
        guards = "\n".join(sorted(self.rate_guards))
        if model.sample_rate is not None and model.sample_rate >= 2**31:
            raise ExportError("sample rate exceeds the native integer range")
        body = "\n".join(self.statements)
        dependencies = []
        for source in model.sources.values():
            if source.ancestor_count:
                oldest = source.lag + source.ancestor_count - 1
                end = f"pl_end(anchor, {self.hop(source)}, INT64_C({oldest}))"
                dependencies.append(f"    if ({end} - {source.size} + 1 < offset) return PHONOLAB_INSUFFICIENT_HISTORY;")
        history_checks = "\n".join(dict.fromkeys(dependencies))
        hops = []
        if "fast_hop" in self.hops:
            if model.fast_hop >= 2**63:
                raise ExportError("fast hop exceeds the native integer range")
            hops.append(f"    const int64_t fast_hop = INT64_C({model.fast_hop});")
        if "slow_hop" in self.hops:
            hops.append(f"    const int64_t slow_hop = pl_hop(sample_rate, {_double(model.slow_ms)});")
            hops.append("    if (slow_hop == 0) return -1;")
        hop_declarations = "\n".join(hops)
        label_data = ", ".join(_c_string(label) for label in rule.labels)
        features = [f"{value}.r" if kind == "complex" else value for value, kind in components]
        if rule.complex_features:
            features.extend(f"{value}.i" if kind == "complex" else "0.0" for value, kind in components)
        terms = [f"    const double f{k} = ({value} - {_double(rule.center[k])}) / {_double(rule.scale[k])};"
                 for k, value in enumerate(features)]
        for k in range(labels):
            projection = " + ".join(f"f{j} * {_double(rule.weights[j, k])}" for j in range(len(features)))
            if rule.quadratic is not None:
                projection += "".join(f" + f{j} * f{j} * {_double(rule.quadratic[j, k])}"
                                      for j in range(len(features)) if rule.quadratic[j, k] != 0.0)
            logit = f"(({projection}) + {_double(rule.bias[k])})"
            if rule.calibration_scale is not None:
                logit = f"({logit} * {_double(rule.calibration_scale[k])} + {_double(rule.calibration_bias[k])})"
            terms.append(f"    const double logit_{k} = {logit};")
            terms.append(f"    if (!isfinite(logit_{k})) return -2;")
            terms.append(f"    scores[{k}] = pl_sigmoid(logit_{k});")
        scores = "\n".join(terms)
        return f'''/* Deterministic phonolab recognizer. Compile with C99 or C++11 and libm.
   Supply interleaved real PCM in the model's input scale: {_c_scale(model)}. The offset is the
   global index of samples[0]. Full causal window support is required.
   Predict returns 0 for scores, -1 for invalid arguments, -2 for an invalid
   numerical result and -3 for insufficient history. Decide returns a label
   index, -1 for unknown or -2 for ambiguous.
   The selected discrete Fourier coefficients use double dot products. */
{_C_CORE}
{definitions}
#define PHONOLAB_LABEL_COUNT {labels}
#define PHONOLAB_REQUIRED_CHANNELS {required_channels}
#define PHONOLAB_UNKNOWN -1
#define PHONOLAB_AMBIGUOUS -2
#define PHONOLAB_INSUFFICIENT_HISTORY -3
#define PHONOLAB_TARGET {_c_target(model)}
static const char *const pl_labels[PHONOLAB_LABEL_COUNT] = {{{label_data}}};
static const double pl_thresholds[PHONOLAB_LABEL_COUNT] = {_array(rule.thresholds)};
static const int pl_background[PHONOLAB_LABEL_COUNT] = {_c_background(model)};
const char *phonolab_artifact_json(void) {{ return {_artifact_string(model)}; }}

int phonolab_label_count(void) {{ return PHONOLAB_LABEL_COUNT; }}
const char *phonolab_label(int label_index) {{
    return label_index >= 0 && label_index < PHONOLAB_LABEL_COUNT ? pl_labels[label_index] : NULL;
}}
int64_t phonolab_decision_hop(int sample_rate) {{
    return sample_rate > 0 ? pl_hop(sample_rate, {_double(model.decision_ms)}) : 0;
}}
int phonolab_predict_at(const double *samples, size_t frames, int64_t offset, int64_t anchor,
                        int sample_rate, int channels, double *scores) {{
    if (samples == NULL || scores == NULL || sample_rate <= 0 || channels < PHONOLAB_REQUIRED_CHANNELS ||
            offset < 0 || anchor < offset || (uint64_t)(anchor - offset) >= frames ||
            frames > SIZE_MAX / (size_t)channels) return -1;
{rate_check}{guards}
{hop_declarations}
    for (int k = 0; k < PHONOLAB_LABEL_COUNT; ++k) scores[k] = NAN;
{history_checks}
{body}
{scores}
    for (int k = 0; k < PHONOLAB_LABEL_COUNT; ++k) if (!isfinite(scores[k])) return -2;
    return 0;
}}
int phonolab_predict(const double *samples, size_t frames, int64_t anchor, int sample_rate, int channels, double *scores) {{
    return phonolab_predict_at(samples, frames, 0, anchor, sample_rate, channels, scores);
}}
static int pl_best_candidate(const double *scores) {{
    int best = PHONOLAB_UNKNOWN;
    for (int k = 0; k < PHONOLAB_LABEL_COUNT; ++k) {{
        if (!isfinite(scores[k])) return PHONOLAB_UNKNOWN;
        if (pl_background[k] || (PHONOLAB_TARGET >= 0 && k != PHONOLAB_TARGET) || scores[k] < pl_thresholds[k]) continue;
        if (best < 0 || scores[k] > scores[best]) best = k;
    }}
    return best;
}}
static int pl_background_competition(const double *scores, int best) {{
    double background = -INFINITY;
    for (int k = 0; k < PHONOLAB_LABEL_COUNT; ++k)
        if (pl_background[k] && scores[k] >= pl_thresholds[k]) background = fmax(background, scores[k]);
    if (background > scores[best] && background - scores[best] >= {_double(rule.min_margin)}) return PHONOLAB_UNKNOWN;
    if (scores[best] - background < {_double(rule.min_margin)}) return PHONOLAB_AMBIGUOUS;
    return best;
}}
int phonolab_decide(const double *scores) {{
    if (scores == NULL) return PHONOLAB_UNKNOWN;
    int best = pl_best_candidate(scores);
    if (best < 0) return best;
    best = pl_background_competition(scores, best);
    if (best < 0) return best;
    double runner = -INFINITY;
    for (int k = 0; k < PHONOLAB_LABEL_COUNT; ++k) if (k != best) runner = fmax(runner, scores[k]);
    return scores[best] - runner >= {_double(rule.min_margin)} ? best : PHONOLAB_AMBIGUOUS;
}}
int phonolab_decide_multilabel(const double *scores, int *accepted) {{
    if (scores == NULL || accepted == NULL) return PHONOLAB_UNKNOWN;
    for (int k = 0; k < PHONOLAB_LABEL_COUNT; ++k) accepted[k] = 0;
    int best = PHONOLAB_TARGET >= 0 ? phonolab_decide(scores) : pl_best_candidate(scores);
    if (best < 0) return best;
    best = pl_background_competition(scores, best);
    if (best < 0) return best;
    for (int k = 0; k < PHONOLAB_LABEL_COUNT; ++k)
        accepted[k] = !pl_background[k] && (PHONOLAB_TARGET < 0 || k == best) && scores[k] >= pl_thresholds[k];
    return 0;
}}
#ifdef __cplusplus
}}
#endif
'''


def _kernel(size: int, window: str, bin_id: int) -> tuple[np.ndarray, np.ndarray]:
    coefficients = window_values(WindowSpec(size, 1, window, alignment="causal"), "float64")
    sample_indices = np.arange(size)
    if bin_id == 0:
        return coefficients, np.zeros(size)
    if 2 * bin_id == size:
        return coefficients * np.where(sample_indices % 2 == 0, 1.0, -1.0), np.zeros(size)
    phase = -2 * np.pi * bin_id * sample_indices / size
    return coefficients * np.cos(phase), coefficients * np.sin(phase)


def _affine(model: RecognizerModel, node: Node) -> tuple[float, dict[FeatureSpec, float]]:
    """Reduce a supported scalar AST to a real affine combination of bins."""
    if node.op == "const" and not isinstance(node.value, complex):
        return float(node.value), {}
    if node.op == "param":
        return model.parameters[node.value], {}
    if node.op == "input":
        source = model.sources[node.value]
        if source.history == 1 and source.property in {"real", "imag"}:
            return 0.0, {source: 1.0}
    if node.op in {"real", "imag"} and node.args[0].op == "input":
        source = model.sources[node.args[0].value]
        if source.history == 1 and source.property == "complex":
            return 0.0, {replace(source, property=node.op): 1.0}
    if node.op == "neg":
        bias, terms = _affine(model, node.args[0])
        return -bias, {spec: -weight for spec, weight in terms.items()}
    if node.op in {"add", "sub", "mul", "div"}:
        left, a = _affine(model, node.args[0])
        right, b = _affine(model, node.args[1])
        if node.op in {"add", "sub"}:
            sign = 1 if node.op == "add" else -1
            return left + sign * right, {spec: a.get(spec, 0) + sign * b.get(spec, 0) for spec in (*a, *b)}
        if node.op == "mul" and (not a or not b):
            return left * right, {spec: left * b[spec] for spec in b} if not a else {spec: right * a[spec] for spec in a}
        if node.op == "div" and not b and right != 0:
            return left / right, {spec: weight / right for spec, weight in a.items()}
    raise ExportError(f"fixed-point export requires a real scalar affine formula over individual bins; received {node.op}")


def _integer_literal(value: int) -> str:
    return f"(-INT64_C({-value}))" if value < 0 else f"INT64_C({value})"


def _fixed(model: RecognizerModel, pcm_bits: int, maximum_error: float) -> str:
    """Generate bounded integer logits with conservative runtime abstention."""
    rule = model.classifier
    components = _concat_components(model.expression)
    if (model.precision != "float64" or model.alignment or model.joint_transform
            or not _native_shape(model, len(components)) or rule.complex_features):
        raise ExportError("fixed-point requires float64 real scalar components without learned alignment")
    if rule.quadratic is not None:
        raise ExportError("fixed-point covers affine decisions only; this model has a quadratic decision term")
    if not isinstance(pcm_bits, int) or not 2 <= pcm_bits <= 32 or not math.isfinite(maximum_error) or maximum_error <= 0:
        raise ExportError("fixed-point requires 2–32 PCM bits and a positive finite maximum logit error")
    peak = 2 ** (pcm_bits - 1)
    # The C entry point receives integer PCM. A full-scale model was trained on
    # PCM / 2^(bits-1); the DFT is linear, so that factor folds into the kernels.
    input_gain = 1.0 / peak if getattr(model, "input_scale", "native") == "full_scale" else 1.0
    affine = [_affine(model, term) for term in components]
    gains = rule.weights / rule.scale[:, None]
    bias = (np.asarray([constant for constant, _ in affine]) - rule.center) @ gains + rule.bias
    if rule.calibration_scale is not None:
        gains = gains * rule.calibration_scale
        bias = bias * rule.calibration_scale + rule.calibration_bias
    kernels: dict[tuple[int, int, str, int], np.ndarray] = {}
    for component, (_, terms) in enumerate(affine):
        for spec, weight in terms.items():
            if spec.size > 16384 or spec.channel >= 2**31 - 1 or spec.lag >= 2**63 - 1:
                raise ExportError("fixed-point source exceeds the checked native size or index range")
            bin_id = spec.bin
            if bin_id is None and spec.hz is not None and model.sample_rate is not None and spec.hz <= model.sample_rate / 2:
                grid = np.fft.rfftfreq(spec.size, 1 / model.sample_rate)
                bin_id = int(np.argmin(np.abs(grid - spec.hz)))
            if bin_id is None:
                raise ExportError("fixed-point requires a bin or a physical frequency and a fixed sample rate")
            real, imag = _kernel(spec.size, spec.window, bin_id)
            coefficient = real if spec.property == "real" else imag
            key = (spec.size, spec.channel, spec.flow, spec.lag)
            if key not in kernels:
                kernels[key] = np.zeros((len(rule.labels), spec.size))
            kernels[key] += np.outer(weight * gains[component] * input_gain, coefficient)
    if not np.all(np.isfinite(bias)) or any(not np.all(np.isfinite(value)) for value in kernels.values()):
        raise ExportError("affine expansion exceeds float64 coefficient range")
    exact_bias = [Fraction(float(value)) for value in bias]
    exact_kernels = {key: [[Fraction(float(entry)) for entry in row] for row in values]
                     for key, values in kernels.items()}
    for shift in range(52, 2, -1):
        q = 2**shift
        bias_q = [round(value * q) for value in exact_bias]
        kernel_q = {key: [[round(entry * q) for entry in row] for row in values]
                    for key, values in exact_kernels.items()}
        # Reserve one bit for subtraction of two logits at the decision boundary.
        acc = [abs(value) for value in bias_q]
        for rows in kernel_q.values():
            for k, row in enumerate(rows):
                acc[k] += peak * sum(abs(value) for value in row)
        if max(acc) < 2**62:
            break
    else:
        raise ExportError("no safe signed 64-bit fixed-point accumulator for this formula")
    # Python's round gives nearest grid values. Use the worst possible error per term
    # to avoid relying on a calibration recording or the observed rounding direction.
    max_terms = sum(key[0] for key in kernels)
    error = (peak * max_terms + 1) / (2 * q)
    if error > maximum_error:
        raise ExportError(f"fixed-point error bound {error:.6g} exceeds requested {maximum_error:.6g} logit units")
    # Sigmoid has derivative <= 1/4 and absolute second derivative <= 0.1.
    # The table has a 1/8 logit grid and truncates tails outside ±16. The
    # fixed-point probability bound includes both interpolation and logit error.
    probability_q = 2**30
    probability_error = error / 4 + max(0.1 / (8 * 8**2), math.exp(-16)) + 2**-24 + 3 / probability_q
    probability_guard = math.ceil(probability_error * probability_q)
    probability_intervals = _c_initializer(str(round(probability_q / (1 + math.exp(-index / 8))))
                                           for index in range(-128, 129))
    threshold_data = _c_initializer(str(round(prob * probability_q)) for prob in rule.thresholds)
    margin_q = round(rule.min_margin * probability_q)
    labels = len(rule.labels)
    label_data = ", ".join(_c_string(label) for label in rule.labels)
    bias_data = ", ".join(_integer_literal(value) for value in bias_q)
    rate_check = f"    if (sample_rate != {model.sample_rate}) return -1;\n" if model.sample_rate else ""
    declarations = []
    accumulators = []
    hops = []
    if any(key[2] == "fast" for key in kernels):
        if model.fast_hop >= 2**63:
            raise ExportError("fast hop exceeds the native integer range")
        hops.append(f"    const int64_t fast_hop = INT64_C({model.fast_hop});")
    if any(key[2] == "slow" for key in kernels):
        hops.append(f"    const int64_t slow_hop = pl_hop(sample_rate, {_double(model.slow_ms)});")
        hops.append("    if (slow_hop == 0) return -1;")
    history_checks = []
    for k, ((size, channel, flow, lag), coefficients) in enumerate(kernel_q.items()):
        rows = [_c_initializer(_integer_literal(value) for value in row) for row in coefficients]
        declarations.append(f"static const int64_t pl_weights_{k}[{labels}][{size}] = {{{', '.join(rows)}}};")
        history_checks.append(f"    const int64_t first_{k} = pl_end(anchor, {flow}_hop, INT64_C({lag})) - {size} + 1;")
        history_checks.append(f"    if (first_{k} < offset) return PHONOLAB_INSUFFICIENT_HISTORY;")
        accumulators.append(f"""    for (int j = 0; j < {size}; ++j) {{
        const int32_t x = samples[(size_t)(first_{k} + j - offset) * (size_t)channels + {channel}];
        if ((int64_t)x < -INT64_C({peak}) || (int64_t)x >= INT64_C({peak})) return -2;
        for (int label = 0; label < PHONOLAB_LABEL_COUNT; ++label)
            logits[label] += pl_weights_{k}[label][j] * x;
    }}""")
    history_text = "\n".join(history_checks)
    definition_text = "\n".join(declarations)
    accumulation_text = "\n".join(accumulators)
    hop_text = "\n".join(hops)
    channels = max((key[1] for key in kernels), default=0) + 1
    integer_helpers = _C_CORE[_C_CORE.index("/* Python's round"): _C_CORE.index("static inline int pl_bin")]
    integer_helpers += _C_CORE[_C_CORE.index("static inline int64_t pl_end"): _C_CORE.index("static inline pl_complex pl_transform")]
    return f'''/* Fixed-point phonolab recognizer, signed PCM{pcm_bits}, Q{shift} logits.
   Compile with C99 or C++11 and libm. Fourier kernels and the fitted affine
   rule are folded into integers. Worst-case kernel quantization error in logit
   units is {error:.17g} over the full supported PCM range. Returns -1 for
   invalid arguments, -2 for samples outside range and -3 for insufficient
   history. Class decisions abstain when quantization might change an answer.
   The score interpolation and decisions are performed with integer operations. */
#include <math.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {{
#endif

{integer_helpers}
#define PHONOLAB_LABEL_COUNT {labels}
#define PHONOLAB_LOGIT_FRACTION_BITS {shift}
#define PHONOLAB_PCM_BITS {pcm_bits}
#define PHONOLAB_UNKNOWN -1
#define PHONOLAB_AMBIGUOUS -2
#define PHONOLAB_INSUFFICIENT_HISTORY -3
#define PHONOLAB_TARGET {_c_target(model)}
#define PL_PROBABILITY_Q INT64_C({probability_q})
#define PL_PROBABILITY_GUARD INT64_C({probability_guard})
#define PL_MARGIN_Q INT64_C({margin_q})
#define PL_LOGIT_STEP INT64_C({q // 8})
#define PL_LOGIT_TAIL INT64_C({16 * q})
static const char *const pl_labels[PHONOLAB_LABEL_COUNT] = {{{label_data}}};
static const int64_t pl_bias[PHONOLAB_LABEL_COUNT] = {{{bias_data}}};
static const int64_t pl_thresholds[PHONOLAB_LABEL_COUNT] = {threshold_data};
static const int pl_background[PHONOLAB_LABEL_COUNT] = {_c_background(model)};
static const int64_t pl_sigmoid_table[257] = {probability_intervals};
const char *phonolab_artifact_json(void) {{ return {_artifact_string(model)}; }}
{definition_text}

int phonolab_label_count(void) {{ return PHONOLAB_LABEL_COUNT; }}
int phonolab_logit_fraction_bits(void) {{ return PHONOLAB_LOGIT_FRACTION_BITS; }}
double phonolab_logit_error_bound(void) {{ return {_double(error)}; }}
double phonolab_probability_error_bound(void) {{ return {_double(probability_error)}; }}
const char *phonolab_label(int label_index) {{
    return label_index >= 0 && label_index < PHONOLAB_LABEL_COUNT ? pl_labels[label_index] : NULL;
}}
int phonolab_predict_fixed(const int32_t *samples, size_t frames, int64_t offset, int64_t anchor,
                           int sample_rate, int channels, int64_t *logits) {{
    if (samples == NULL || logits == NULL || channels < {channels} || sample_rate <= 0 || offset < 0 ||
            anchor < offset || (uint64_t)(anchor - offset) >= frames || frames > SIZE_MAX / (size_t)channels) return -1;
{rate_check}{hop_text}
{history_text}
    for (int k = 0; k < PHONOLAB_LABEL_COUNT; ++k) logits[k] = pl_bias[k];
{accumulation_text}
    return 0;
}}
static int64_t pl_probability(int64_t logit) {{
    if (logit <= -PL_LOGIT_TAIL) return 0;
    if (logit >= PL_LOGIT_TAIL) return PL_PROBABILITY_Q;
    int64_t position = logit + PL_LOGIT_TAIL;
    int index = (int)(position / PL_LOGIT_STEP);
    int64_t fraction = (position % PL_LOGIT_STEP) >> {max(shift - 3 - 24, 0)};
    int64_t change = pl_sigmoid_table[index + 1] - pl_sigmoid_table[index];
    return pl_sigmoid_table[index] + ((change * fraction) >> {min(shift - 3, 24)});
}}
static int pl_passes(int64_t score, int index) {{
    int64_t threshold = pl_thresholds[index];
    if (threshold == 0 || score - PL_PROBABILITY_GUARD >= threshold) return 1;
    return score + PL_PROBABILITY_GUARD < threshold ? 0 : -1;
}}
static int pl_fixed_decision(const int64_t *logits, int *accepted, int multilabel) {{
    if (logits == NULL) return PHONOLAB_UNKNOWN;
    int64_t scores[PHONOLAB_LABEL_COUNT];
    int passes[PHONOLAB_LABEL_COUNT];
    if (accepted != NULL) for (int k = 0; k < PHONOLAB_LABEL_COUNT; ++k) accepted[k] = 0;
    int best = PHONOLAB_UNKNOWN;
    int64_t background = -PL_PROBABILITY_Q, runner = -PL_PROBABILITY_Q;
    for (int k = 0; k < PHONOLAB_LABEL_COUNT; ++k) {{
        scores[k] = pl_probability(logits[k]);
        passes[k] = pl_passes(scores[k], k);
        if (passes[k] < 0 && (PHONOLAB_TARGET < 0 || PHONOLAB_TARGET == k || pl_background[k]))
            return PHONOLAB_AMBIGUOUS;
        if (passes[k] <= 0) continue;
        if (pl_background[k]) {{
            if (scores[k] > background) background = scores[k];
        }} else if (PHONOLAB_TARGET < 0 || PHONOLAB_TARGET == k) {{
            if (best < 0 || scores[k] > scores[best]) best = k;
        }}
    }}
    if (best < 0) return PHONOLAB_UNKNOWN;
    if (background >= 0) {{
        if (background - scores[best] >= PL_MARGIN_Q + 2 * PL_PROBABILITY_GUARD) return PHONOLAB_UNKNOWN;
        if (scores[best] - background < PL_MARGIN_Q + 2 * PL_PROBABILITY_GUARD) return PHONOLAB_AMBIGUOUS;
    }}
    if (!multilabel || PHONOLAB_TARGET >= 0) {{
        for (int k = 0; k < PHONOLAB_LABEL_COUNT; ++k)
            if (k != best && scores[k] > runner) runner = scores[k];
        if (runner >= 0 && scores[best] - runner < PL_MARGIN_Q + 2 * PL_PROBABILITY_GUARD)
            return PHONOLAB_AMBIGUOUS;
        if (accepted != NULL) accepted[best] = 1;
        return best;
    }}
    for (int k = 0; k < PHONOLAB_LABEL_COUNT; ++k) accepted[k] = !pl_background[k] && passes[k] > 0;
    return 0;
}}
int phonolab_decide_fixed(const int64_t *logits) {{ return pl_fixed_decision(logits, NULL, 0); }}
int phonolab_decide_multilabel_fixed(const int64_t *logits, int *accepted) {{
    if (accepted == NULL) return PHONOLAB_UNKNOWN;
    int result = pl_fixed_decision(logits, accepted, 1);
    return result < 0 ? result : 0;
}}
#ifdef __cplusplus
}}
#endif
'''


def export_model(
    model: RecognizerModel, path: str | Path, format: str = "json", *,
    fixed_bits: int = 16, fixed_logit_error: float = 1e-3, experimental: bool = False,
) -> Path:
    """Export an independently validated recognizer or an explicit research artifact."""
    artifact = dict(model.artifact or {})
    if experimental:
        artifact.update(mode="experimental", status=artifact.get("status") or "unvalidated")
        model = replace(model, artifact=artifact)
    elif not (artifact.get("mode") == "production" and artifact.get("status") == "independently_validated"
              and isinstance(artifact.get("vocabulary_digest"), str) and artifact["vocabulary_digest"]):
        raise ExportError("production export requires independent validation and a locked vocabulary; use explicit experimental export")
    path = Path(path)
    fmt = format.lower()
    if fmt in {"json", "bin", "binary"}:
        encoded = _json(model).encode("utf-8")
        if len(encoded) > MAX_ARTIFACT_BYTES:
            raise ExportError("recognizer artifact exceeds its size limit")
        data = encoded + b"\n" if fmt == "json" else MAGIC + sha256(encoded).digest() + zlib.compress(encoded, level=9)
    elif fmt in {"python", "py"}:
        data = _python(model).encode("utf-8")
    elif fmt in {"c", "cpp", "c++"}:
        data = _CCompiler(model).render().encode("utf-8")
    elif fmt in {"fixed", "fixedpoint", "fixed-point"}:
        data = _fixed(model, fixed_bits, fixed_logit_error).encode("utf-8")
    else:
        raise ExportError(f"unknown recognizer export format: {format}")
    _atomic_write(path, data)
    return path
