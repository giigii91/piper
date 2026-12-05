"""Finite experiment configuration and spectral terminal construction."""

from dataclasses import asdict, dataclass, field
from decimal import Decimal
from itertools import product
from unicodedata import normalize

from .ast import constant, leaf, parameter
from .features import FeatureSpec, PROPERTIES

INITIAL_WINDOWS = (2, 4, 8, 16, 32, 64, 80, 128, 160, 256, 320, 480, 512,
                   640, 960, 1024, 1920, 2048, 3840, 4096)
WINDOW_KINDS = ("rectangular", "hann", "hamming", "blackman", "blackman-harris", "flat-top", "bartlett")


def window_order(sizes, minimum=None, maximum=None, strategy="progressive"):
    sizes = tuple(dict.fromkeys(sizes))
    if (minimum is None) != (maximum is None):
        raise ValueError("Intervalul ferestrelor necesită ambele capete.")
    if minimum is None:
        return sizes
    if not 2 <= minimum <= maximum:
        raise ValueError("Interval invalid pentru dimensiunile ferestrelor.")
    if strategy == "all":
        return tuple(range(minimum, maximum + 1))
    initial = [size for size in sizes if minimum <= size <= maximum]
    pending = [(minimum, maximum)]
    seen = set(initial)
    output = list(initial)
    while pending:
        following = []
        for left, right in pending:
            middle = (left + right) // 2
            if middle not in seen:
                output.append(middle)
                seen.add(middle)
            if left < middle:
                following.append((left, middle - 1))
            if middle < right:
                following.append((middle + 1, right))
        pending = following
    return tuple(output)


def number_grid(spec):
    """Inclusive decimal grid. Decimal construction avoids floating accumulation."""
    if spec is None:
        return ()
    start, stop, step = (Decimal(part) for part in spec.split(":"))
    if not all(number.is_finite() for number in (start, stop, step)) or step <= 0 or stop < start:
        raise ValueError("Grila constantelor trebuie să fie MIN:MAX:PAS, cu PAS pozitiv.")
    return tuple(dict.fromkeys(float(start + index * step) for index in range(int((stop - start) // step) + 1)))


@dataclass
class ResearchConfig:
    sizes: tuple[int, ...] = (128, 480)
    windows: tuple[str, ...] = ("rectangular",)
    flows: tuple[str, ...] = ("fast", "slow")
    properties: tuple[str, ...] = ("amplitude", "phase", "real", "imag", "observed_frequency", "complex")
    channels: tuple[int, ...] = (0,)
    lags: tuple[int, ...] = (0,)
    histories: tuple[int, ...] = (1,)
    frequencies: tuple[float, ...] = ()
    include_vectors: bool = True
    full_spectra_only: bool = False
    alignment: bool = False
    bin_stride: int = 1
    operators: tuple[str | tuple[str, int], ...] = ("add", "sub", "mul", "div", "abs")
    constants: tuple[float, ...] = (0.0, 1.0, -1.0)
    parameters: int = 0
    max_components: int = 4
    depth: int = 1
    max_nodes: int = 7
    max_cost: int = 1_000_000
    max_ast_bytes: int = 16_777_216
    mode: str = "exhaustive"
    strategy: str = "hybrid"
    sample_rate: int | None = None
    fast_hop: int = 1
    slow_ms: float = 30.0
    decision_ms: float = 30.0
    analysis_hop: int | None = None
    analysis_ms: float | None = None
    training_mode: str = "formula"
    joint: dict = field(default_factory=dict)
    target: str | None = None
    background_controls: bool = True
    label_aliases: dict[str, str] = field(default_factory=dict)
    precision: str = "float64"
    seed: int = 0
    augmentations: tuple = ()
    objective: dict = field(default_factory=dict)
    acceptance: dict = field(default_factory=dict)
    decision: str = "auto"
    label_separator: str | None = "+"
    input_scale: str = "full_scale"
    invariance_gate: bool = False

    def __post_init__(self):
        if self.target is not None:
            self.target = normalize("NFC", self.target.strip())
            if not self.target:
                raise ValueError("Eticheta țintă trebuie să fie nevidă.")
        if not self.sizes or min(self.sizes) < 2:
            raise ValueError("Ferestrele necesită cel puțin două eșantioane.")
        if not self.windows or set(self.windows) - set(WINDOW_KINDS):
            raise ValueError(f"Tipuri de ferestre acceptate: {', '.join(WINDOW_KINDS)}")
        if not self.properties or set(self.properties) - set(PROPERTIES):
            raise ValueError(f"Proprietăți acceptate: {', '.join(PROPERTIES)}")
        if not self.flows or set(self.flows) - {"fast", "slow"}:
            raise ValueError("Fluxurile acceptate sunt fast și slow.")
        if min(self.bin_stride, self.max_components, self.max_nodes, self.fast_hop) < 1:
            raise ValueError("Pasul și limitele de complexitate trebuie să fie pozitive.")
        if min(self.depth, self.parameters, self.seed) < 0:
            raise ValueError("Adâncimea, parametrii și seed-ul trebuie să fie nenegativi.")
        if self.training_mode not in {"none", "classifier", "formula", "alignment", "joint", "joint-symbolic"}:
            raise ValueError("Mod de antrenare necunoscut.")
        if self.analysis_hop is not None and (self.analysis_hop <= 0 or self.analysis_ms is not None):
            raise ValueError("Intervalul matematic în eșantioane și cel în ms sunt alternative.")
        if self.analysis_ms is not None and self.analysis_ms <= 0:
            raise ValueError("Intervalul matematic trebuie să fie pozitiv.")
        if min(self.slow_ms, self.decision_ms) <= 0 or (self.sample_rate is not None and self.sample_rate <= 0):
            raise ValueError("Intervale temporale sau rată de eșantionare invalide.")
        if self.decision not in {"auto", "linear", "quadratic"}:
            raise ValueError("Regula de decizie acceptată: linear sau quadratic.")
        if self.input_scale not in {"full_scale", "native"}:
            raise ValueError("Scala audio acceptată: full_scale sau native.")
        if self.label_separator is not None and (not isinstance(self.label_separator, str) or not self.label_separator.strip()):
            raise ValueError("Separatorul de etichete trebuie să fie un text nevid sau absent.")

    def to_dict(self):
        def arrays(value):
            if isinstance(value, tuple):
                return [arrays(item) for item in value]
            if isinstance(value, dict):
                return {key: arrays(item) for key, item in value.items()}
            return value
        return arrays(asdict(self))

    @classmethod
    def from_saved(cls, data):
        data = dict(data)
        if data.pop("romanian_equivalence", False):
            raise ValueError("Pentru acest jurnal vechi, pornește un domeniu nou cu aliasurile explicite.")
        # Journals written before 2.1.0 keep their exact historical semantics.
        if "decision" not in data:
            joint = dict(data.get("joint") or {})
            for key, value in (("sampling", "fixed"), ("interpolation", "linear"), ("decision", "linear"),
                               ("warm_start", False), ("clip_norm", 0.0), ("balance", "none")):
                joint.setdefault(key, value)
            data["joint"] = joint
        # Journals written before 2.2.0 keep their objective: no weakest-pair terms.
        if "invariance_gate" not in data:
            data["objective"] = {"worst_pair": 0.0, **dict(data.get("objective") or {})}
            joint = dict(data.get("joint") or {})
            joint["objective"] = {"decision_worst_pair": 0.0, "representation_worst_pair": 0.0,
                                  **dict(joint.get("objective") or {})}
            data["joint"] = joint
            data["invariance_gate"] = False
        data.setdefault("decision", "linear")
        data.setdefault("label_separator", None)
        data.setdefault("input_scale", "native")
        return cls(**data)

    def dataset_options(self):
        return {"label_aliases": self.label_aliases, "seed": self.seed,
                "label_separator": self.label_separator, "input_scale": self.input_scale}

    def domain_inputs(self):
        # Spread comparable ordinal positions across every selected resolution and taper.
        groups = list(product(self.sizes, self.windows, self.flows, self.properties, self.lags,
                              self.histories, self.channels))
        sources = {}
        for bin_id in (() if self.full_spectra_only else range(0, max(self.sizes) // 2 + 1, self.bin_stride)):
            for size, window, flow, prop, lag, history, channel in groups:
                if bin_id <= size // 2:
                    source = FeatureSpec(size, window, flow, prop, bin_id, lag, history, channel)
                    sources[source.name] = source
        if self.full_spectra_only and not self.include_vectors:
            raise ValueError("Spectrele complete necesită terminale vectoriale.")
        if self.include_vectors or self.frequencies:
            coordinates = ((None,) if self.include_vectors else ()) + tuple(self.frequencies)
            for args in groups:
                size, window, flow, prop, lag, history, channel = args
                for hz in coordinates:
                    source = FeatureSpec(size, window, flow, prop, None, lag, history, channel, hz)
                    sources[source.name] = source
        if self.alignment:
            if not any(history > 1 for history in self.histories):
                raise ValueError("--alignment necesită cel puțin o valoare --histories mai mare decât 1.")
            for size, window, flow, lag, history, channel in product(
                    self.sizes, self.windows, self.flows, self.lags, self.histories, self.channels):
                if history > 1:
                    for prop in ("complex", "aligned_complex"):
                        source = FeatureSpec(size, window, flow, prop, None, lag, history, channel)
                        sources[source.name] = source
        specs = {name: source.type_spec(self.sample_rate or 16000, self.fast_hop, self.slow_ms)
                 for name, source in sources.items()}
        terminals = [leaf(name) for name in sources]
        terminals.extend(constant(value) for value in dict.fromkeys(self.constants))
        terminals.extend(parameter(index) for index in range(self.parameters))
        return sources, specs, terminals
