"""Orchestrate candidate search, training, and separate locked holdout evaluation."""

import json
import math
import time
from collections import Counter
from contextlib import nullcontext
from dataclasses import asdict, dataclass, replace
from pathlib import Path

import numpy as np
import psutil

from . import ALGORITHM_REVISION, __version__

from .ast import FormulaError, Node, evaluate, evaluate_many, infer
from .failures import (InsufficientData, SoftwareErrorMonitor, SystematicSoftwareError, is_mathematical,
                       record_failure)
from .augment import plan_augmentations
from .config import ResearchConfig
from .dataset import load_dataset, resample_audio
from .enumerate import FormulaSpace
from .features import TERMINAL_IDENTITY, FeatureExtractor, alignment_axes, apply_alignment
from .fourier import SpectralEngine
from .hardware import benchmark, default_memory_limit
from .pipeline import Prefetcher, mode as pipeline_mode
from .optimize import ConstantFeatures, Evolution, fit_alignment, fit_formula_parameters, fit_model
from .protocol import observed_classes, select_valid, split_development, summarize_masks
from .recognize import STATUS_CODE, STATUSES, RecognizerModel
from .simplify import simplify
from .state import stats_delta, Journal, digest, write_json
from .validation import AcceptanceCriteria, Observation, Prediction, classify, evaluate as validate

NUMERICAL_ERRORS = (ValueError, FloatingPointError, OverflowError, np.linalg.LinAlgError)
PREDICTION_ERRORS = NUMERICAL_ERRORS + (MemoryError,)


class InsufficientEvidence(InsufficientData):
    """The corpus cannot establish a test with the required support."""


def dataset_rows(records):
    return [
        {"id": item.id, "speaker": item.speaker, "labels": list(item.labels), "condition": item.condition,
         "split": item.split, "sources": list(item.sources), "file_hash": item.file_hash, "pcm_hash": item.pcm_hash,
         "source_client_id": getattr(item, "source_client_id", ""), "group": getattr(item, "group", ""),
         "raw_speaker": getattr(item, "raw_speaker", ""), "source_aliases": list(getattr(item, "source_aliases", ())),
         "emotion": getattr(item, "emotion", ""), "synthetic": bool(item.synthetic),
         "origin": getattr(item, "origin", "synthetic" if item.synthetic else "unknown"),
         "origin_evidence": getattr(item, "origin_evidence", ""),
         "sample_rate": item.sample_rate, "frames": getattr(item, "frames", None),
         "channels": getattr(item, "channels", None), "bits": getattr(item, "bits", None),
         "encoding": getattr(item, "encoding", None), "metadata": dict(getattr(item, "metadata", {}))}
        for item in records
    ]


def speaker_analysis(records):
    """What the per-speaker statistics of a run compare: persons or source recordings (never assumed)."""
    speech = [item for item in records if not getattr(item, "background", False)]
    units = Counter(getattr(item, "speaker_unit", "unverified") for item in speech)
    persons = units["client_id"] + units["declared_person"]
    level = ("persons" if speech and persons == len(speech) else "mixed" if persons
             else "source_recordings_or_unverified")
    return {"speaker_units": dict(units), "analysis_level": level,
            "independent_persons": level == "persons"}


def observation(item):
    return Observation(item.id, item.speaker, item.source, item.condition, tuple(item.labels),
                       item.synthetic, item.origin_ids[0], tuple(item.sources),
                       tuple(item.speakers), tuple(item.origin_ids),
                       origin_kind=getattr(item, "origin", "synthetic" if item.synthetic else "unknown"))


def prediction(item, scores, model, eligible=None):
    if eligible is None:
        eligible = np.ones(len(scores), dtype=bool)
    available = eligible & np.all(np.isfinite(scores), axis=1)
    record_scores = scores[available].mean(axis=0) if available.any() else np.full(scores.shape[1], np.nan)
    # Fused decision kernel: label masks and status codes for the recording and all its windows.
    record_labels, record_codes = model.decide_codes(record_scores[None, :], np.array([eligible.any()]))
    frame_labels, frame_codes = model.decide_codes(scores, eligible)
    blocked = (frame_codes == STATUS_CODE["AMBIGUOUS"]) | (frame_codes == STATUS_CODE["INSUFFICIENT_HISTORY"])
    record_status = STATUSES[record_codes[0]]

    return Prediction(observation(item), record_scores, scores, record_labels[0], frame_labels,
                      abstained=record_status in ("AMBIGUOUS", "INSUFFICIENT_HISTORY"),
                      window_abstained=blocked, window_eligible=eligible, unknown=record_status == "UNKNOWN",
                      window_unknown=frame_codes == STATUS_CODE["UNKNOWN"])


def evaluate_model(predictions, model, vocabulary, *, groups=True):
    return validate(predictions, model.classifier.labels, thresholds=model.classifier.thresholds,
                    target=model.target, negative_labels=vocabulary, groups=groups)


def _records(dataset, config, splits):
    rows = {split: list(dataset.by_split(split)) for split in splits}
    if config.augmentations:
        for record in plan_augmentations(dataset, config.augmentations, seed=config.seed, splits=splits):
            rows[record.split].append(record)
    if config.background_controls:
        # A small deterministic challenge per provenance group and condition.
        recipes = plan_augmentations(dataset, ("silence", "noise_only", "tone", "no_voice"),
                                     seed=config.seed, splits=splits)
        negatives = set()
        for row in recipes:
            key = row.split, row.speaker, row.kind
            if key not in negatives:
                negatives.add(key)
                rows[row.split].append(row)
    return rows


@dataclass(frozen=True)
class InputBlock:
    data: dict
    valid: dict
    count: int
    sample_count: int
    sample_rate: int

    def mask(self, names):
        return np.logical_and.reduce([self.valid[name] for name in sorted(names)], axis=0)

def _params(node):
    if node.op == "param":
        return {node.value}
    return set().union(*(_params(arg) for arg in node.args))


def _known_classes(records):
    labels = observed_classes(records)
    if not labels:
        raise ValueError("TRAIN necesită cel puțin o etichetă fonetică.")
    return labels


class Experiment:
    def __init__(self, config, *, device="auto", max_memory=None, gpu_count=None, workers=1,
                 fft_algorithm="batched", autotune=False, software_error_limit=3):
        self.config = config
        # Internal defects are never formula rejections; a repeated one stops the research.
        self.software_errors = SoftwareErrorMonitor(software_error_limit)
        self.alignment = {}
        self.control_cache = {}
        self.positions = {"requested": 0, "eligible": 0, "formula_window_evaluations": 0}
        self.fit_iterations = 0
        self.timings = {"inputs_seconds": 0.0, "ast_seconds": 0.0, "fit_seconds": 0.0, "validation_seconds": 0.0,
                        "invariance_seconds": 0.0}
        self.pipeline_stats = {"mode": pipeline_mode(), "prefetched_records": 0}
        self.max_memory = default_memory_limit() if max_memory is None else max_memory
        tuning = benchmark(device, size=max(config.sizes), repeats=2, precision=config.precision,
                           max_memory=self.max_memory, gpu_count=gpu_count, workers=workers) if autotune else {}
        fft_rows = tuning.get("recommended_resident_batch_rows") or tuning.get("recommended_batch_rows") or 256
        if autotune:
            from .tuning import tune_pipeline

            tuning["pipeline"] = tune_pipeline(device, size=max(config.sizes), precision=config.precision,
                                               max_memory=self.max_memory, gpu_count=gpu_count, workers=workers,
                                               fft_batch_rows=fft_rows)
        runtime = tuning.get("pipeline", {}).get("recommended", {})
        self.anchor_rows = runtime.get("anchor_rows")
        self.formula_rows = runtime.get("formulas")
        self.engine = SpectralEngine(device=device, precision=config.precision,
                                     max_memory=self.max_memory, gpu_count=gpu_count, workers=workers,
                                     batch_rows=fft_rows, algorithm=fft_algorithm)
        self.tuning = tuning
        self.extractor = FeatureExtractor(self.engine, config.fast_hop, config.slow_ms)

    def _anchors(self, length, rate):
        if self.config.analysis_hop is not None:
            hop = self.config.analysis_hop
        else:
            interval = self.config.analysis_ms or self.config.decision_ms
            hop = max(1, round(rate * interval / 1000))
        return np.arange(0, length, hop, dtype=np.int64)

    def _load(self, record, rate=None):
        return resample_audio(record.load(), self.config.sample_rate if rate is None else rate)

    def _loaded(self, records, rate=None):
        """``(record, audio)`` in order; the next recordings are decoded and resampled in the
        background while the current one is analysed (``pipeline`` mode ``auto``)."""
        records = list(records)
        if pipeline_mode() == "off" or len(records) < 2:
            for record in records:
                yield record, self._load(record, rate)
            return
        for record, audio in zip(records, Prefetcher(lambda item: self._load(item, rate), records)):
            self.pipeline_stats["prefetched_records"] += 1
            yield record, audio

    def _record_inputs(self, record, sources, *, align=True, last_only=False, resident=False, device_id=None,
                       audio=None):
        audio = self._load(record) if audio is None else audio
        anchors = self._anchors(len(audio.samples), audio.sample_rate)
        if not len(anchors):
            raise ValueError(f"Fișier fără poziții matematice: {record.id}")
        if last_only:
            anchors = anchors[-1:]
        identity = (record.file_hash or record.id, audio.sample_rate, audio.encoding, audio.bits)
        density = sum((source.size // 2 + 1) * (source.history + 2) * audio.channels * 24
                      for source in sources.values())
        tile = max(1, (self.max_memory // 6) // max(1, density))
        if self.anchor_rows is not None:
            tile = min(tile, self.anchor_rows)
        samples = audio.samples
        if resident and samples.nbytes <= self.max_memory // 8:
            try:
                samples = self.engine.to_device(samples, device_id)
            except self.engine.backend.oom_types:
                self.engine.backend.release()

        def extract(block):
            started = time.perf_counter()
            try:
                masks = self.extractor.validity(sources, block, audio.sample_rate, sample_count=audio.frames)
                valid = {name: item.valid for name, item in masks.sources.items()}
                union = np.logical_or.reduce(list(valid.values()), axis=0)
                data = self.extractor.inputs(samples, audio.sample_rate, sources, block[union],
                                             identity=identity, device_resident=resident, device_id=device_id) if union.any() else {}
                if data and align and self.alignment:
                    data = apply_alignment(data, self.alignment, sources=sources, sample_rate=audio.sample_rate,
                                           fast_hop=self.config.fast_hop, slow_ms=self.config.slow_ms)
                # FFT batches contain only rows where at least one source is valid.
                # Downstream nodes intersect the supports of their own sources.
                self.timings["inputs_seconds"] += time.perf_counter() - started
                yield InputBlock(data, valid, len(block), audio.frames, audio.sample_rate), union
                return
            except self.engine.backend.oom_types:
                if len(block) == 1:
                    raise
            middle = len(block) // 2
            yield from extract(block[:middle])
            yield from extract(block[middle:])

        for start in range(0, len(anchors), tile):
            yield from extract(anchors[start:start + tile])

    def inputs(self, records, sources, *, align=True, last_only=False, resident=False, device_id=None):
        for count, joined, _ in self._inputs_audio(records, sources, align=align, last_only=last_only,
                                                   resident=resident, device_id=device_id):
            yield count, joined

    def _inputs_audio(self, records, sources, *, align=True, last_only=False, resident=False, device_id=None):
        names = set(sources)
        for record, audio in self._loaded(records):
            blocks = list(self._record_inputs(record, sources, align=align, last_only=last_only, resident=resident,
                                              device_id=device_id, audio=audio))
            parts = {}
            count = 0
            for block, union in blocks:
                mask = block.mask(names) if names else np.ones(block.count, dtype=bool)
                count += int(mask.sum())
                if mask.any():
                    for name in names:
                        parts.setdefault(name, []).append(select_valid(block.data[name], mask[union]))
            backend = self.engine.backend
            xp = backend.array_module(device_resident=resident)
            with backend.context(device_id) if resident else nullcontext():
                joined = {name: items[0] if len(items) == 1 else xp.concatenate(items)
                          for name, items in parts.items()}
            yield count, joined, audio

    def _evaluate_many(self, nodes, data, specs, count, record_index):
        if self.formula_rows is not None and len(nodes) > self.formula_rows:
            return [value for start in range(0, len(nodes), self.formula_rows)
                    for value in self._evaluate_many(nodes[start:start + self.formula_rows], data, specs, count, record_index)]
        backend = self.engine.backend
        limit = max(1, self.max_memory // 4)
        if backend.cupy is None or not backend.devices or not data:
            return evaluate_many(nodes, data, specs, count, max_workspace_bytes=limit)
        cupy = backend.cupy
        first = next(iter(data.values()))
        device = first.device.id if isinstance(first, cupy.ndarray) else backend.devices[record_index % len(backend.devices)]
        try:
            with cupy.cuda.Device(device):
                values = evaluate_many(nodes, data, specs, count, xp=cupy, max_workspace_bytes=limit)
                return [value if isinstance(value, FormulaError) else cupy.asnumpy(value) for value in values]
        except backend.oom_types:
            backend.release()
        host = {key: cupy.asnumpy(value) if isinstance(value, cupy.ndarray) else value for key, value in data.items()}
        return evaluate_many(nodes, host, specs, count, max_workspace_bytes=limit)

    @staticmethod
    def output(node, inputs, count, specs, parameters=(), cache=None):
        values = evaluate(node, inputs, parameters, specs=specs, cache=cache)
        result = np.asarray(values)
        if not node.inputs():
            result = np.broadcast_to(result, (count,) + result.shape)
        elif result.shape[0] != count:
            raise FormulaError("Formula nu a produs câte un rezultat pentru fiecare poziție de decizie.")
        return result

    def _fit(self, features, records, classes, *, labels_override=None):
        lengths = [len(item) for item in features]
        weights, targets, speakers, conditions, owners = [], [], [], [], []
        for record, length in zip(records, lengths):
            labels = record.labels if labels_override is None else labels_override[record.id]
            targets.extend([tuple(label for label in labels if label in classes)] * length)
            speakers.extend([record.speaker] * length)
            conditions.extend([record.condition] * length)
            owners.extend([record.origin_ids[0]] * length)
            if length:
                weights.extend([1 / length] * length)
        if not targets or any(not any(label in row for row in targets) or all(label in row for row in targets)
                              for label in classes):
            raise InsufficientEvidence("Dovezi insuficiente în TRAIN după aplicarea măștii de istoric.")
        return fit_model(np.concatenate([item for item in features if len(item)]), targets, speakers, conditions=conditions, owners=owners,
                         weights=weights, classes=classes, seed=self.config.seed,
                         strategy="random-pattern" if self.config.training_mode == "none" else self.config.strategy,
                         max_iter=self._convex_iterations(), objective=self.config.objective,
                         decision=self.config.decision)

    def model(self, node, sources, train, features, *, classes, parameters=(), labels_override=None):
        classifier = self._fit(features, train, classes, labels_override=labels_override)
        return RecognizerModel(
            node, sources, classifier, tuple(parameters), self.config.fast_hop, self.config.slow_ms,
            self.config.decision_ms, self.config.sample_rate, self.config.precision,
            alignment={name: self.alignment[name] for name in node.inputs() if name in self.alignment} or None,
            multilabel=any(len(record.labels) > 1 for record in train),
            target=self.config.target, input_scale=self.config.input_scale,
        ), classifier.diagnostics

    def fit_alignments(self, sources, train):
        needed = {name: source for name, source in sources.items()
                  if (source.property == "aligned_complex" or
                      (self.config.training_mode == "alignment" and source.property == "complex"
                       and source.bin is None and source.hz is None and source.history > 1))
                  and name not in self.alignment}
        if not needed:
            return
        for name, source in needed.items():
            arrays, rates, owners = [], [], []
            byte_count = 0
            for record, (count, data) in zip(train, self.inputs(train, {name: source}, align=False, last_only=True)):
                if not count:
                    continue
                arrays.append(data[name][count - 1].copy())
                rates.append(self.config.sample_rate or record.sample_rate)
                owners.append(record.speaker)
                byte_count += arrays[-1].nbytes
                if byte_count > self.max_memory // 3:
                    raise MemoryError("Ajustarea aliniamentului depășește bugetul.")
            if not arrays:
                raise ConstantFeatures("Istoric insuficient pentru aliniere în TRAIN.")
            axes = [alignment_axes(source, rate, self.config.fast_hop, self.config.slow_ms) for rate in rates]
            law = fit_alignment(arrays, owners, frequencies=[axis["frequencies"] for axis in axes],
                                positions=[axis["positions"] for axis in axes])
            self.alignment[name] = law.to_dict()

    def fit_parameters(self, node, sources, specs, train, classes):
        indices = sorted(_params(node))
        if not indices:
            return (), None
        if self.config.training_mode in {"none", "classifier", "alignment"}:
            return tuple(np.ones(1 + max(indices))), None
        accumulated = []
        byte_count = 0
        labels, speakers, conditions, owners, weights = [], [], [], [], []
        for record, (count, inputs) in zip(train, self.inputs(train, sources)):
            byte_count += sum(value.nbytes for value in inputs.values())
            if byte_count > self.max_memory // 3:
                raise MemoryError("Datele de intrare pentru optimizarea coeficienților depășesc bugetul.")
            if not count:
                continue
            accumulated.append(inputs)
            labels.extend([tuple(label for label in record.labels if label in classes)] * count)
            speakers.extend([record.speaker] * count)
            conditions.extend([record.condition] * count)
            owners.extend([record.origin_ids[0]] * count)
            weights.extend([1 / count] * count)
        if not accumulated:
            raise ConstantFeatures("Istoric insuficient pentru optimizarea AST în TRAIN.")
        merged = {name: np.concatenate([part[name] for part in accumulated]) for name in sources}
        result = fit_formula_parameters(node, merged, labels, speakers, specs=specs, initial=np.ones(1 + max(indices)),
                                        conditions=conditions, owners=owners, weights=weights, classes=classes,
                                        strategy=self.config.strategy, objective=self.config.objective,
                                        max_iter=min(25, self._convex_iterations()),
                                        model_max_iter=self._convex_iterations(),
                                        decision=self.config.decision)
        return tuple(result.coefficients), result.optimizer.to_dict()

    def _convex_iterations(self):
        """Iterations of the convex (non-joint) decision fits: the joint step count when fixed, else 150."""
        steps = self.config.joint.get("steps", "auto")
        return 150 if steps == "auto" else int(steps)

    def _joint_model(self, node, sources, specs, train, classes):
        result = self._joint_models([node], sources, specs, train, classes)[0]
        if isinstance(result, BaseException):
            raise result
        return result

    def _joint_models(self, nodes, sources, specs, train, classes):
        """Joint fits of several formulas over the same terminals, on inputs extracted once.

        Every formula is optimized as by ``fit_joint`` alone (same initialization,
        batches and objective); the audio is read, the STFT inputs are extracted
        and the RFFT of every micro-batch is computed once for the whole group.
        Returns ``(model, diagnostics)`` or the exception, per formula.
        """
        from .end_to_end import JointConfig, SpillPool, fit_joint_many, tapered_pcm_frames

        layouts = {name: "frequency" if source.history == 1 else "time-frequency"
                   for name, source in sources.items() if source.property == "complex"
                   and source.bin is None and source.hz is None}
        if not layouts:
            raise ConstantFeatures("Formula comună necesită cel puțin un spectru complex complet.")
        resident = bool(self.engine.backend.devices)
        xp = self.engine.backend.cupy if resident else np
        options = dict(self.config.joint)
        options.pop("group_size", None)
        # The research decision family applies to the joint decision unless the joint options set one.
        options.setdefault("decision", self.config.decision)
        direct_pcm = options.pop("direct_pcm", not resident)
        objective = options.pop("objective", None)
        spill_directory = options.pop("spill_directory", None)
        checkpoint_dir = options.pop("checkpoint_dir", None)
        if checkpoint_dir:
            # One checkpoint per formula and terminal set: a resumed DISCOVER/TRAIN continues
            # an interrupted joint fit with its optimizer moments, schedule and batch cursor.
            import hashlib
            import json as _json

            key = _json.dumps({"node": nodes[0].to_dict() if len(nodes) == 1 else [node.to_dict() for node in nodes],
                               "sources": {k: v.to_dict() for k, v in sorted(sources.items())},
                               "classes": list(classes), "train": sorted(str(record.id) for record in train),
                               # A checkpoint is reused only by the same joint configuration and engine revision.
                               "joint": {k: v for k, v in sorted(options.items()) if k not in {"resume", "stop_after", "checkpoint_every", "input_cache_mb", "micro_batch"}},
                               "algorithm_revision": ALGORITHM_REVISION},
                              sort_keys=True, default=str)
            options["checkpoint"] = str(Path(checkpoint_dir) / f"joint-{hashlib.sha256(key.encode()).hexdigest()[:20]}.pt")
            options.setdefault("resume", True)
            # Adaptive budget: a checkpoint about every 25 updates (the budget is known only after planning).
            steps = options.get("steps", "auto")
            options.setdefault("checkpoint_every", 25 if steps == "auto" else max(1, int(steps) // 10))
        first_device = self.engine.backend.devices[0] if resident else None
        labels, speakers, conditions, owners, record_ids, weights = [], [], [], [], [], []
        # Inputs beyond a third of the memory budget are streamed to memory-mapped files
        # and fed to the optimizer in mini-batches, instead of aborting the run.
        pool = SpillPool(self.max_memory // 3, spill_directory)
        try:
            for record, (count, data, audio) in zip(train, self._inputs_audio(train, sources, align=False,
                                                                              resident=resident,
                                                                              device_id=first_device)):
                if not count:
                    continue
                for name in sources:
                    pool.append(name, data[name])
                if direct_pcm:
                    # The decoded recording is reused (it was decoded a second time before 2.4.0).
                    anchors = self._anchors(audio.frames, audio.sample_rate)
                    usable = self.extractor.validity(sources, anchors, audio.sample_rate, sample_count=audio.frames).combined
                    for name in layouts:
                        pool.append(f"{name}::pcm", tapered_pcm_frames(
                            audio.samples, audio.sample_rate, sources[name], anchors[usable],
                            fast_hop=self.config.fast_hop, slow_ms=self.config.slow_ms, precision=self.config.precision))
                labels.extend([tuple(label for label in record.labels if label in classes)] * count)
                speakers.extend([record.speaker] * count)
                conditions.extend([record.condition] * count)
                owners.extend([record.origin_ids[0]] * count)
                record_ids.extend([record.id] * count)
                weights.extend([1 / count] * count)
            if not labels or set(classes) - {label for row in labels for label in row}:
                raise InsufficientEvidence("Istoricul real pe TRAIN nu acoperă toate clasele cerute.")
            device = f"cuda:{first_device}" if resident else "cpu"
            with self.engine.backend.context(first_device) if resident else nullcontext():
                arrays = pool.result(np if pool.spilled else xp)
            joined = {name: arrays[name] for name in sources}
            frames = {name: arrays[f"{name}::pcm"] for name in layouts if f"{name}::pcm" in arrays}
            if pool.spilled:
                options.setdefault("resident", "host")
            # The sharing budget never exceeds a quarter of the research memory budget.
            options.setdefault("input_cache_mb", self.max_memory / 4 / 2 ** 20)
            fits = fit_joint_many(
                list(nodes), joined, labels, speakers,
                specs={name: specs[name] for name in sources}, layouts=layouts,
                fft_sizes={name: sources[name].size for name in layouts}, conditions=conditions,
                owners=owners, record_ids=record_ids, weights=weights, classes=classes, device=device,
                gpu_count=len(self.engine.backend.devices) or 1, objective=objective, time_frames=frames,
                config=JointConfig(**{"seed": self.config.seed, **options}), errors="collect",
            )
            storage = pool.report()
        finally:
            joined = frames = arrays = None
            pool.close()
        results = []
        multilabel = any(len(record.labels) > 1 for record in train)
        for node, fit in zip(nodes, fits):
            if isinstance(fit, BaseException):
                results.append(fit)
                continue
            fit.diagnostics["input_storage"] = storage
            fit.diagnostics.setdefault("shared_training", {})["group_formulas"] = len(nodes)
            model = RecognizerModel(node, sources, fit.model, tuple(fit.parameters), self.config.fast_hop,
                                    self.config.slow_ms, self.config.decision_ms, self.config.sample_rate,
                                    self.config.precision, multilabel=multilabel,
                                    joint_transform=fit.transform.to_dict(), target=self.config.target,
                                    input_scale=self.config.input_scale)
            results.append((model, fit.diagnostics))
        return results

    def _control_inputs(self, records, sources):
        if not hasattr(self, "_geometry"):
            self._geometry = {}
        values = {}
        for record in records:
            base = getattr(record, "base", record)
            if record.id not in self._geometry:
                inferred = getattr(base, "frames", None)
                if base is not record or inferred is None:
                    audio = record.load()
                    inferred, native = audio.frames, audio.sample_rate
                else:
                    native = record.sample_rate
                rate = self.config.sample_rate or native
                frames = int(math.ceil(inferred * rate / native))
                self._geometry[record.id] = (frames, rate)
            frames, rate = self._geometry[record.id]
            anchors = self._anchors(frames, rate)
            mask = self.extractor.validity(sources, anchors, rate, sample_count=frames)
            values[record.id] = {"duration": frames / rate,
                                 "padding": 1.0 - float(mask.combined.mean()) if len(anchors) else 1.0,
                                 "possible": frames, "requested": len(anchors), "real": int(mask.combined.sum())}
        return values

    def controls(self, train, assessment, sources, vocabulary):
        from .validation import baseline_controls

        first = self._control_inputs(train, sources)
        second = self._control_inputs(assessment, sources)
        key = tuple((name, round(row["padding"], 12)) for name, row in {**first, **second}.items())
        controls = self.control_cache.get(key)
        if controls is None:
            controls = baseline_controls([observation(record) for record in train],
                                         [observation(record) for record in assessment], vocabulary,
                                         seed=self.config.seed, target=self.config.target,
                                         train_nuisance=first, evaluation_nuisance=second)
            if len(self.control_cache) >= 32:
                self.control_cache.pop(next(iter(self.control_cache)))
            self.control_cache[key] = controls
        temporal = summarize_masks(*(sum(row[name] for row in second.values()) for name in ("possible", "requested", "real")))
        return controls, temporal

    def _score_values(self, model, records, scores_masks):
        return [prediction(item, scores, model, eligible) for item, (scores, eligible) in zip(records, scores_masks)]

    def _finish(self, candidate, model, diagnostics, train, cal, val, values, vocabulary, criteria):
        from .validation import calibrate_decision

        train_scores, cal_scores, val_scores = values
        if cal:
            calibration = calibrate_decision(self._score_values(model, cal, cal_scores), model.classifier.labels,
                                             target=model.target, multilabel=model.multilabel)
            rule = replace(model.classifier, thresholds=np.asarray(calibration["thresholds"]),
                           min_margin=float(calibration["min_margin"]))
            model = replace(model, classifier=rule)
        else:
            calibration = {"status": "insufficient_evidence", "reason": "disjoint_calibration_groups_unavailable"}
        from .validation import decision_diagnostics

        controls, temporal = self.controls(train, val, model.sources, vocabulary)
        train_predictions = self._score_values(model, train, train_scores)
        val_predictions = self._score_values(model, val, val_scores)
        train_report = evaluate_model(train_predictions, model, vocabulary)
        val_report = evaluate_model(val_predictions, model, vocabulary)
        # Diagnostic only (argmax without thresholds, score distributions, UNKNOWN/AMBIGUOUS rates):
        # never used for acceptance, which keeps the strict thresholded rule below.
        decision_report = {"train": decision_diagnostics(train_predictions, model.classifier.labels),
                           "validation": decision_diagnostics(val_predictions, model.classifier.labels)}
        training_score = train_report["per_record"]["macro_f1"] or 0.0
        validation_score = val_report["per_record"]["macro_f1"] or 0.0
        cost_penalty = 0.002 * math.log1p(candidate["cost"])
        candidate.update(
            score=float(validation_score - cost_penalty), objective_score=float(training_score - cost_penalty),
            training=train_report["per_record"], validation=val_report, model=model.to_dict(), optimizer=diagnostics,
            decision_calibration=calibration, baseline_controls=controls, temporal=temporal, vocabulary=list(vocabulary),
            archive_level=("raw_property" if candidate["nodes"] == 1 else "experimental_formula"),
        )
        candidate["weakest_pair"] = _weakest_pair(val_report)
        candidate["decision_diagnostics"] = decision_report
        candidate.update(_classification(criteria, train_report, val_report, candidate))
        _optimization_status(candidate, diagnostics)
        # Joint fits report the updates actually run (steps_run); "steps" is only the configured budget.
        done = diagnostics and diagnostics.get("iterations", diagnostics.get("steps_run", diagnostics.get("steps", 0)))
        self.fit_iterations += int(done or 0)

    def evaluate_group(self, candidates, train, val, sources, specs, criteria, cal=()):
        vocabulary = _known_classes(train)
        if self.config.target is not None and self.config.target not in vocabulary:
            raise ValueError(f"Eticheta cerută nu apare în TRAIN: {self.config.target}")
        classes = (self.config.target,) if self.config.target is not None else vocabulary
        records = (*train, *cal, *val)
        minimum_channels = min(record.channels if hasattr(record, "channels") else record.base.channels for record in records)
        minimum_nyquist = (self.config.sample_rate or min(record.sample_rate for record in records)) / 2
        viable = {}
        joint = self.config.training_mode.startswith("joint")
        joint_groups = {}
        for candidate, node in candidates:
            try:
                used = node.inputs()
                if not used or not any(sources[name].property != "frequency" for name in used):
                    raise ConstantFeatures("Expresia depinde doar de constante sau de grile Fourier nominale.")
                if any(sources[name].channel >= minimum_channels for name in used):
                    raise InsufficientEvidence("Canalul necesar lipsește din cel puțin un fragment de dezvoltare.")
                if any(sources[name].hz is not None and sources[name].hz > minimum_nyquist for name in used):
                    raise InsufficientEvidence("Frecvența necesară depășește Nyquist pentru cel puțin un fragment.")
                measure = infer(node, specs, parameter_count=self.config.parameters, max_cost=self.config.max_cost,
                                max_bytes=self.config.max_ast_bytes, causal=True)
                selected = {name: sources[name] for name in sorted(used)}
                candidate.update(cost=measure.cost, bytes=measure.bytes, lookback=measure.lookback,
                                 shape=list(measure.shape), differentiable=measure.differentiable,
                                 dependencies={name: source.to_dict() for name, source in selected.items()})
                if joint:
                    # Formulas over the same terminals are fitted together below.
                    joint_groups.setdefault(tuple(sorted(selected)), (selected, []))[1].append((candidate, node))
                    continue
                self.fit_alignments(selected, train)
                parameters, optimized = self.fit_parameters(node, selected, specs, train, classes)
                if optimized:
                    candidate["ast_optimization"] = optimized
                viable[candidate["signature"]] = (candidate, node, parameters, measure)
            except MemoryError:
                raise
            except Exception as exc:
                record_failure(candidate, exc, "screening_alignment_parameters", self.software_errors)
        for selected, members in joint_groups.values():
            self._evaluate_joint_group(members, selected, specs, train, cal, val, classes, vocabulary, criteria)
        if not viable:
            return

        outputs = {key: [] for key in viable}
        failures = {}
        needed = {name: sources[name] for _, node, _, _ in viable.values() for name in node.inputs()}
        resident = bool(self.engine.backend.devices) and not self.alignment and not any(item[2] for item in viable.values())
        memo_bytes = 0
        for record_index, (record, audio) in enumerate(self._loaded(records)):
            current = {key: [] for key in viable}
            device_ids = self.engine.backend.devices
            device_id = device_ids[record_index % len(device_ids)] if resident else None
            for block, union in self._record_inputs(record, needed, resident=resident, device_id=device_id,
                                                    audio=audio):
                started = time.perf_counter()
                by_mask = {}
                for key, (candidate, node, parameters, measure) in viable.items():
                    mask = block.mask(node.inputs())
                    if not mask.any():
                        current[key].append((np.empty((0, *measure.shape)), mask))
                    else:
                        by_mask.setdefault(mask.tobytes(), (mask, []))[1].append((key, candidate, node, parameters, measure))
                for mask, group in by_mask.values():
                    selected = {name for _, _, node, _, _ in group for name in node.inputs()}
                    data = {name: select_valid(block.data[name], mask[union]) for name in selected}
                    count = int(mask.sum())
                    reusable = [(key, node) for key, _, node, params, _ in group if not params]
                    patched = self._evaluate_many([node for _, node in reusable], data, specs, count, record_index)
                    results = {key: value for (key, _), value in zip(reusable, patched)}
                    for key, candidate, node, parameters, measure in group:
                        try:
                            result = self.output(node, data, count, specs, parameters) if parameters else results[key]
                            if isinstance(result, FormulaError):
                                raise result
                        except MemoryError:
                            raise
                        except Exception as exc:
                            if not is_mathematical(exc):
                                # A defect, not a numerical domain: never hidden as NaN windows.
                                failures.setdefault(key, (exc, "window_evaluation"))
                            candidate.setdefault("invalid_numeric_windows", 0)
                            candidate["invalid_numeric_windows"] += count
                            candidate["last_invalid_domain"] = str(exc)
                            result = np.full((count, *measure.shape), np.nan)
                        memo_bytes += result.nbytes
                        if memo_bytes > self.max_memory // 2:
                            raise MemoryError("Ieșirile în lot depășesc bugetul de memorie.")
                        current[key].append((result, mask))
                        candidate["estimated_operations"] = candidate.get("estimated_operations", 0) + candidate["cost"] * count
                        self.positions["formula_window_evaluations"] += count
                self.positions["requested"] += block.count
                self.positions["eligible"] += int(union.sum())
                self.timings["ast_seconds"] += time.perf_counter() - started
            for key, pieces in current.items():
                values = np.concatenate([item for item, _ in pieces])
                mask = np.concatenate([item for _, item in pieces])
                outputs[key].append((values, mask))

        for key, (candidate, node, parameters, _) in viable.items():
            if key in failures:
                error, stage = failures[key]
                record_failure(candidate, error, stage, self.software_errors)
                continue
            items = outputs[key]
            features = [value[np.isfinite(value).reshape(len(value), math.prod(value.shape[1:])).all(axis=1)]
                        if len(value) else value for value, _ in items[:len(train)]]
            try:
                # The relation is verified on the formula outputs before any decision is fitted.
                started = time.perf_counter()
                candidate["invariance"] = self.invariance(features, train)
                self.timings["invariance_seconds"] += time.perf_counter() - started
                if self._gated(candidate):
                    continue
                started = time.perf_counter()
                model, diagnostics = self.model(node, sources, train, features, classes=classes, parameters=parameters)
                self.timings["fit_seconds"] += time.perf_counter() - started
                started = time.perf_counter()
                scores = []
                for item, eligible in items:
                    finite = np.isfinite(item).reshape(len(item), math.prod(item.shape[1:])).all(axis=1)
                    probabilities = np.full((len(eligible), len(classes)), np.nan)
                    if finite.any():
                        probabilities[np.flatnonzero(eligible)[finite]] = model.classifier.predict_scores(item[finite])
                    scores.append((probabilities, eligible))
                self._finish(candidate, model, diagnostics, train, cal, val,
                             (scores[:len(train)], scores[len(train):len(train) + len(cal)], scores[len(train) + len(cal):]),
                             vocabulary, criteria)
                self.timings["validation_seconds"] += time.perf_counter() - started
            except MemoryError:
                raise
            except Exception as exc:
                record_failure(candidate, exc, "invariance_fit_validation", self.software_errors)

    def invariance(self, features, records):
        """Classifier-free invariance report of per-record formula outputs (TRAIN rows)."""
        from .invariance import invariance_report

        values, labels, speakers, conditions, owners = [], [], [], [], []
        for record, rows in zip(records, features):
            if not len(rows):
                continue
            present = [label for label in record.labels]
            if self.config.target is not None:
                label = "target" if self.config.target in present else "rest"
            else:
                label = present[0] if len(present) == 1 else None
            values.append(rows.reshape(len(rows), -1))
            labels.extend([label] * len(rows))
            speakers.extend([record.speaker] * len(rows))
            conditions.extend([record.condition or "unspecified"] * len(rows))
            owners.extend([str(record.id)] * len(rows))
        if not values:
            return {"status": "insufficient", "verified": False}
        return invariance_report(np.concatenate(values), labels, speakers, conditions=conditions, records=owners,
                                 seed=self.config.seed)

    def _gated(self, candidate):
        report = candidate.get("invariance")
        if not self.config.invariance_gate or report is None or report.get("verified"):
            return False
        candidate.update(status="rejected", error="Relația nu este verificată fără clasificator: "
                         "centroizii cu un vorbitor exclus nu depășesc șansa sau testul de permutare nu trece.")
        return True

    def _evaluate_joint_group(self, members, selected, specs, train, cal, val, classes, vocabulary, criteria):
        size = int(self.config.joint.get("group_size", 0) or len(members))
        for start in range(0, len(members), size):
            part = members[start:start + size]
            started = time.perf_counter()
            try:
                results = self._joint_models([node for _, node in part], selected, specs, train, classes)
            except MemoryError:
                raise
            except Exception as exc:
                # A failure of the shared group (inputs, engine) is attributed to every formula in it.
                for candidate, _ in part:
                    record_failure(candidate, exc, "joint_group_fit", self.software_errors)
                continue
            finally:
                self.timings["fit_seconds"] += time.perf_counter() - started
            for (candidate, node), result in zip(part, results):
                try:
                    if isinstance(result, BaseException):
                        raise result
                    model, diagnostics = result
                    # Learned representation, verified without the decision before validation.
                    candidate["invariance"] = diagnostics.get("invariance")
                    if self._gated(candidate):
                        continue
                    started = time.perf_counter()
                    chunks = [[(item.window_scores, item.window_eligible) for item in self.predict(model, group)]
                              for group in (train, cal, val)]
                    self._finish(candidate, model, diagnostics, train, cal, val, chunks, vocabulary, criteria)
                    self.timings["validation_seconds"] += time.perf_counter() - started
                except MemoryError:
                    raise
                except Exception as exc:
                    stage = "joint_fit" if isinstance(result, BaseException) else "joint_validation"
                    record_failure(candidate, exc, stage, self.software_errors)

    def predict(self, model, records):
        for record, audio in self._loaded(records, model.sample_rate):
            anchors = self._anchors(audio.frames, audio.sample_rate)
            eligible = model.history_valid(anchors, audio.sample_rate)
            count = len(model.classifier.labels)
            def score(block):
                if not len(block):
                    return np.empty((0, count))
                try:
                    return model.predict_scores(audio.samples, audio.sample_rate, anchors=block, extractor=self.extractor)
                except PREDICTION_ERRORS as exc:
                    # Only numerical domains and memory become NaN windows; defects propagate.
                    if not (is_mathematical(exc) or isinstance(exc, MemoryError)):
                        raise
                    if len(block) == 1:
                        return np.full((1, count), np.nan)
                middle = len(block) // 2
                return np.concatenate((score(block[:middle]), score(block[middle:])))
            scores = score(anchors)
            yield prediction(record, scores, model, eligible)


# Optimizer outcomes after which a rejection says nothing about the formula: the optimizer did not
# finish (still improving at the end of its budget) or the decision came only from the convex
# fallback because gradient training made no progress.
INCONCLUSIVE_CONVERGENCE = ("budget_exhausted_still_improving", "decision_from_convex_fallback", "no_progress")


def _optimization_status(candidate, diagnostics):
    """Keep optimization failures apart from mathematical rejections (re-evaluable later).

    A formula rejected while its optimizer had not converged gets the status
    ``optimization_inconclusive`` instead of ``rejected``: it is never counted
    as a mathematical rejection, never accepted either, and can be re-evaluated
    with ``--retry-inconclusive`` or ``--replay-filter inconclusive``. A
    decision that stayed constant even after its convex fallback is a real
    finding (no class information reachable with this decision family on the
    TRAIN representation) and remains a rejection with that reason.
    """
    convergence = (diagnostics or {}).get("convergence") or {}
    state = convergence.get("status")
    candidate["optimization"] = {key: convergence.get(key) for key in (
        "status", "converged", "decision_is_zero", "relative_improvement", "last_epoch_relative_improvement",
        "stop_reason", "selected_state", "best_step", "epochs_run")} if convergence else None
    if candidate.get("status") != "rejected" or not state:
        return
    if state in INCONCLUSIVE_CONVERGENCE:
        candidate.update(status="optimization_inconclusive",
                         rejection={"kind": "optimization", "convergence": state,
                                    "note": "respingerea nu este concludentă: optimizatorul nu a convers"})
        candidate.setdefault("acceptance", {})["status"] = "optimization_inconclusive"
    elif state == "no_progress_constant_decision":
        candidate["rejection"] = {"kind": "mathematical", "reason": "no_learnable_signal_for_decision_family",
                                  "note": "nici gradientul, nici decizia convexă nu extrag informație de clasă din TRAIN"}


def _weakest_pair(report):
    """Pair of classes with the lowest balanced per-window rate on VALIDATION (both directions averaged)."""
    rates = {}
    for item in report.get("pairwise", ()):
        stats = item.get("per_window") or {}
        positive, negative = stats.get("positive") or {}, stats.get("negative") or {}
        if positive.get("support") and negative.get("support"):
            key = tuple(sorted((item["target"], item["rival"])))
            rates.setdefault(key, []).append(0.5 * (positive["correct_rate"] + negative["correct_rate"]))
    if not rates:
        return None
    pair = min(rates, key=lambda key: np.mean(rates[key]))
    return {"pair": list(pair), "balanced_correct_rate": float(np.mean(rates[pair])),
            "pairs_evaluated": len(rates), "level": "per_window", "split": "validation"}


def _classification(criteria, train, val, candidate, independent=None, numeric_error=None, adjusted_p=None):
    if "per_record" in train:
        train = train["per_record"]
    result = classify(val, criteria, train_macro_f1=train["macro_f1"], independent_report=independent,
                      independent_disjoint=independent is not None, complexity=candidate.get("nodes"),
                      cost=candidate["cost"], numeric_error=numeric_error, adjusted_p=adjusted_p)
    controls = candidate.get("baseline_controls", {})
    comparators = {name: report for name, report in controls.items()
                   if isinstance(report, dict) and report.get("status") == "evaluated"}
    comparators.update({f"constant:{name}": report for name, report in controls.get("constant_by_label", {}).items()})
    baseline_f1 = max((report["per_record"].get("macro_f1") or 0.0 for report in comparators.values()), default=None)
    baseline_exact = max((report["per_record"].get("exact_match") or 0.0 for report in comparators.values()), default=None)
    metrics = val["per_record"]
    contrast = (baseline_f1 is not None and baseline_exact is not None
                and (metrics["macro_f1"] or 0) > baseline_f1 + 0.02
                and (metrics["exact_match"] or 0) > baseline_exact + 0.02)
    calibrated = bool(candidate.get("decision_calibration", {}).get("sufficient"))
    result["validation_checks"].update(trivial_controls_outperformed=contrast, decision_calibrated_disjoint=calibrated)
    result["control_score"] = {"minimum_improvement": 0.02, "best_baseline_macro_f1": baseline_f1,
                               "best_baseline_exact_match": baseline_exact}
    if not contrast:
        result.update(status="rejected", status_ro="Formulă respinsă", strict_candidate=False,
                      all_validation_checks_pass=False)
    elif not calibrated:
        result.update(status="insufficient_evidence", status_ro="Dovezi insuficiente", strict_candidate=False,
                      all_validation_checks_pass=False)
    return {"status": result["status"], "acceptance": result,
            "discriminatory": bool(result["strict_candidate"] and contrast and calibrated)}


def _space(config, terminals, specs):
    return FormulaSpace(terminals, config.operators, config.depth, max_nodes=config.max_nodes,
                        max_components=config.max_components, specs=specs, parameter_count=config.parameters)


def journal_identity(journal):
    """EN-02 (L14): identity version of the terminal names of a journal -- that of its stored domain (absent =
    version 1, every journal written before L14), :data:`TERMINAL_IDENTITY` for a new journal."""
    domain = journal.get("domain")
    if domain is None:
        return TERMINAL_IDENTITY
    return int(domain.get("terminal_identity", 1))


def _rename(node, mapping):
    if node.op == "input":
        return Node("input", value=mapping.get(node.value, node.value))
    if not node.args:
        return node
    return Node(node.op, tuple(_rename(arg, mapping) for arg in node.args), node.value)


def terminal_translation(old_config, old_identity, identity=TERMINAL_IDENTITY):
    """EN-02 (L14): how the terminal names of an older journal (its configuration and identity version) read in
    the current identity: ``(mapping, ambiguous)``. ``mapping`` renames every unambiguous old name to the name
    of the same selector; ``ambiguous`` lists, per old name shared by distinct selectors (the information lost
    before L14), every selector it may have meant. A formula using an ambiguous name is never translated."""
    mapping, ambiguous = {}, {}
    for name, chosen in old_config.terminal_candidates(old_identity).items():
        if len(chosen) > 1:
            ambiguous[name] = [source.to_dict() for source in chosen]
        else:
            mapping[name] = chosen[0].terminal_name(identity)
    return mapping, ambiguous


def _translated(node, mapping, ambiguous):
    """``(node in the current names, ambiguous names used)``."""
    used = sorted(set(node.inputs()) & set(ambiguous))
    if used:
        return None, used
    return _rename(node, mapping), []


def _domain(space, config, sources, identity=TERMINAL_IDENTITY):
    identity_field = {"terminal_identity": identity} if identity != 1 else {}
    return {**identity_field, "size": space.size, "ordered_size": space.ordered_size,
            "removed_by_proven_commutativity": space.ordered_size - space.size, "terminal_count": len(sources) + len(config.constants) + config.parameters,
            "spectral_terminals": len(sources), "rank_scope": "finite_canonical_typed_grammar",
            "canonical_equivalences": "commutative operand ordering; exact rewrites (phonolab.simplify) recorded as proven_equivalent",
            "formula_depth": config.depth,
            "window_order": list(config.sizes), "window_types": list(config.windows)}


def _cursor_order(items):
    """Journal rows in finite-grammar order; proposals without an index keep their order at the end."""
    return sorted(items, key=lambda item: (item["finite_index"] is None,
                                           int(item["finite_index"]) if item["finite_index"] is not None else 0))


def _nodes(node):
    return 1 + sum(_nodes(child) for child in node.args)


def _candidate(node, mode, index=None):
    ast = node.to_dict()
    return {"signature": digest(ast), "finite_index": index, "mode": mode, "status": "rejected",
            "expression": str(node), "ast": ast, "nodes": _nodes(node)}


def _formula_progress(item):
    """One console line per formula: budget, data use, losses, optimizer state, scores and statuses."""
    optimizer = item.get("optimizer") or {}
    monitor = optimizer.get("monitor") or {}
    coverage = optimizer.get("coverage") or {}
    adaptive = optimizer.get("adaptive") or {}
    convergence = optimizer.get("convergence") or {}
    trace = optimizer.get("trace") or []
    last = trace[-1] if trace else {}
    probe = adaptive.get("learning_rate_probe") or {}
    diagnostics = item.get("decision_diagnostics") or {}
    val_diag, train_diag = diagnostics.get("validation") or {}, diagnostics.get("train") or {}
    statuses = (val_diag.get("statuses_per_window") or {})
    return {
        "expression": item.get("expression"), "status": item.get("status"),
        "steps_configured": optimizer.get("steps_configured", optimizer.get("steps")),
        "steps_budget": optimizer.get("steps"), "steps_run": optimizer.get("steps_run"),
        "probe_updates": probe.get("probe_updates_total"), "epochs": optimizer.get("epochs_run"),
        "unique_rows_seen_percent": (100 * coverage["fraction_unique_rows_seen"]
                                     if coverage.get("fraction_unique_rows_seen") is not None else None),
        "loss_initial": monitor.get("initial_objective"), "loss_best": monitor.get("best_objective"),
        "loss_current": last.get("loss"), "terms_current": last.get("terms"),
        "learning_rate": adaptive.get("learning_rate"),
        "step_size_last": (last.get("lr_factor") * adaptive["learning_rate"]
                           if last.get("lr_factor") is not None and adaptive.get("learning_rate") else None),
        "gradient_norm_last": (sum(last["gradient_norms"].values()) if last.get("gradient_norms") else None),
        "train_macro_f1": (item.get("training") or {}).get("macro_f1"),
        "validation_macro_f1": ((item.get("validation") or {}).get("per_record") or {}).get("macro_f1"),
        "argmax_validation_accuracy_diagnostic": (val_diag.get("argmax_per_record") or {}).get("accuracy"),
        "argmax_train_accuracy_diagnostic": (train_diag.get("argmax_per_record") or {}).get("accuracy"),
        "unknown_window_percent": (100 * statuses["unknown_rate"] if statuses.get("unknown_rate") is not None else None),
        "ambiguous_window_percent": (100 * statuses["ambiguous_rate"] if statuses.get("ambiguous_rate") is not None else None),
        "convergence": convergence.get("status"), "stop_reason": optimizer.get("stop_reason"),
        "selected_state": optimizer.get("selected_state"), "restarts": optimizer.get("restarts"),
        "training_seconds": optimizer.get("training_wall_seconds"), "error": item.get("error"),
    }


def _emit_progress(summary, elapsed, recent):
    totals = summary["totals"]
    best = recent and max((item for item in recent if "score" in item), key=lambda item: item["score"], default=None)
    process = psutil.Process()
    return {
        "elapsed_seconds": elapsed, "trials": totals["trials"], "scored": totals["scored"],
        "coverage": summary["coverage"], "statuses": summary["statuses"], "rss_bytes": process.memory_info().rss,
        "cpu_percent": psutil.cpu_percent(), "ram_available_bytes": psutil.virtual_memory().available,
        "best_in_batch": None if not best else {key: best[key] for key in ("expression", "score", "status")},
        "formulas": [_formula_progress(item) for item in recent],
        "statuses_separated": {
            "software_errors": summary["statuses"].get("software_error", 0),
            "optimization_inconclusive": summary["statuses"].get("optimization_inconclusive", 0),
            "insufficient_evidence": summary["statuses"].get("insufficient_evidence", 0),
            "mathematical_rejections": summary["statuses"].get("rejected", 0)},
    }


def _training_identity(manifest, examples):
    return digest({
        "records": [entry for entry in manifest if entry["split"] in {"train", "val"}],
        "recipes": [(item.id, item.file_hash) for items in examples.values() for item in items
                    if not hasattr(item, "path")],
    })


def inherit_compatibility(directory):
    """EN-10 (L17): may the results of the journal in ``directory`` be imported as results of the current code?

    The criterion of RESUME (:meth:`phonolab.state.Journal.initialize`): the same package version *and* the same
    optimization algorithm revision. A journal with another revision, or written before the revision was recorded
    (unknown), holds scores and coefficients of another algorithm: they are not imported as current results (the
    same structures are re-evaluated with ``resume --from-results``). Returns both identities and the status
    COMPATIBLE, REVISION_DIFFERS, REVISION_UNKNOWN or VERSION_DIFFERS."""
    path = Path(directory) / "research.sqlite3"
    with Journal(path) as old:
        source = {"journal": str(path.resolve()), "version": old.get("version"),
                  "algorithm_revision": old.get("algorithm_revision")}
    current = {"version": __version__, "algorithm_revision": ALGORITHM_REVISION}
    if source["version"] != current["version"]:
        status = "VERSION_DIFFERS"
    elif source["algorithm_revision"] is None:
        status = "REVISION_UNKNOWN"
    elif source["algorithm_revision"] != current["algorithm_revision"]:
        status = "REVISION_DIFFERS"
    else:
        status = "COMPATIBLE"
    return {"status": status, "source": source, "destination": current}


def _check_inherit(directory):
    """EN-10 (L17): refuse an import whose identity differs, before the destination journal is written."""
    check = inherit_compatibility(directory)
    if check["status"] != "COMPATIBLE":
        source, current = check["source"], check["destination"]
        raise ValueError(
            f"Rezultatele din {source['journal']} nu sunt importate ({check['status']}): jurnal sursă versiunea "
            f"{source['version']}, revizia {source['algorithm_revision'] or 'necunoscută (anterioară înregistrării)'}; "
            f"codul curent versiunea {current['version']}, revizia {current['algorithm_revision']}. Scorurile și "
            "coeficienții altei revizii nu sunt rezultate ale codului curent: porniți cercetarea cu --from-results "
            "<director vechi> pentru reevaluarea acelorași structuri.")
    return check


def _inherit(journal, directory, config, identity, space):
    path = Path(directory) / "research.sqlite3"
    if path.resolve() == journal.path.resolve():
        raise ValueError("Extinderea necesită un director de rezultate distinct.")
    if journal.get("inherited_from"):
        if journal.get("inherited_from") != str(path.resolve()):
            raise ValueError("Jurnalul are deja altă origine pentru extindere.")
        return
    if journal.summary()["totals"]["trials"]:
        raise ValueError("Rezultatele preluate trebuie importate înaintea experimentelor noi.")
    # EN-10 (L17): the RESUME criterion (version and algorithm revision), checked again before any write
    compatibility = _check_inherit(directory)
    domain_fields = {"sizes", "windows", "flows", "properties", "channels", "lags", "histories",
                     "frequencies", "include_vectors", "full_spectra_only", "bin_stride", "operators", "constants",
                     "parameters", "max_components", "depth", "max_nodes", "mode"}
    with Journal(path) as old:
        current = config.to_dict()
        previous = old.get("config")
        incompatible = sorted(field for field in set(current) - domain_fields if current[field] != previous.get(field))
        if incompatible or old.get("training_identity") != identity or old.get("version") != journal.get("version"):
            raise ValueError(f"Rezultatele anterioare nu sunt reutilizabile. Câmpuri incompatibile: {incompatible}.")
        criteria = AcceptanceCriteria(**config.acceptance)
        # EN-02 (L14): old names read in the identity of this journal; ambiguous ones reported, never guessed
        mapping, ambiguous = terminal_translation(ResearchConfig.from_saved(previous), journal_identity(old),
                                                  journal_identity(journal))
        skipped = {}
        imported = 0
        with journal.conn:
            journal.conn.execute("BEGIN IMMEDIATE")

            def converted():
                nonlocal imported
                for row in old.trials():
                    if row["finite_index"] is None:
                        continue
                    original = Node.from_dict(row["ast"])
                    renamed, unclear = _translated(original, mapping, ambiguous)
                    if unclear:
                        for name in unclear:
                            skipped[name] = skipped.get(name, 0) + 1
                        continue
                    try:
                        index = space.rank(renamed)
                    except (ValueError, KeyError):
                        continue
                    node = space.unrank(index)
                    if digest(node.to_dict()) != (row["signature"] if renamed == original else digest(renamed.to_dict())):
                        continue
                    if renamed != original:
                        row.update(prior_signature=row["signature"], signature=digest(node.to_dict()),
                                   ast=node.to_dict(), expression=str(node),
                                   terminal_translation={name: mapping[name] for name in sorted(original.inputs())
                                                         if mapping.get(name, name) != name})
                    row.update(mode="inherited", finite_index=index)
                    if "model" in row:
                        row.update(_classification(criteria, row["training"], row["validation"], row))
                    imported += 1
                    yield (row["signature"], str(index), row["mode"], row["status"],
                           row.get("score"), json.dumps(row, ensure_ascii=False, allow_nan=False))

            journal.conn.executemany("""
                INSERT INTO trials(signature,finite_index,mode,status,score,record) VALUES(?,?,?,?,?,?)
            """, converted())
            journal._set("inherited_from", str(path.resolve()))
            # EN-10 (L17): the import history keeps both identities (source journal and importing code)
            journal._set("inherited_identity", {**compatibility, "imported_trials": imported})
            journal._set("counts", {"batches": 0, "inherited_trials": imported,
                                    "inherited_ambiguous_trials": sum(skipped.values())})
            if ambiguous:
                journal._set("terminal_identity_ambiguities", {
                    "source": str(path.resolve()), "names": ambiguous, "trials_not_imported": skipped})


REPLAY_FILTERS = ("all", "software_errors", "inconclusive")


def _replay_selected(record, replay_filter):
    """Whether an older trial is re-evaluated: all of them, only software errors, or an error text."""
    if replay_filter in (None, "all"):
        return True
    if replay_filter == "software_errors":
        return record.get("status") == "software_error"
    if replay_filter == "inconclusive":
        # Software errors, inconclusive optimizations and - for journals written before 2.6.2 - every
        # rejection whose optimizer returned its initial state (all-zero decision, best_step 0).
        optimizer = record.get("optimizer") or {}
        return (record.get("status") in {"software_error", "optimization_inconclusive"}
                or (record.get("status") == "rejected" and optimizer.get("selected_state") == "initial"))
    if replay_filter.startswith("error:"):
        return replay_filter[len("error:"):] in (record.get("error") or "")
    raise ValueError(f"Filtru de reevaluare necunoscut: {replay_filter}")


def _chain(first, second):
    yield from first
    yield from second


def _replay(journal, directory, space, replay_filter=None):
    """Prepare the re-evaluation archive now (table, manifest, refusals); return the lazy structure stream."""
    manifest = journal.get("replay_archive")
    if directory is not None:
        source_path = (Path(directory) / "research.sqlite3").resolve()
        if source_path == journal.path.resolve():
            raise ValueError("Reevaluarea claselor necesită un jurnal de destinație distinct.")
        if manifest is None:
            if journal.summary()["totals"]["trials"]:
                raise ValueError("Inițializează reevaluarea într-un jurnal fără încercări.")
            with Journal(source_path) as old, journal.conn:
                # EN-02 (L14): the old names read in the identity of this journal; ambiguous ones reported
                mapping, ambiguous = terminal_translation(ResearchConfig.from_saved(old.get("config")),
                                                          journal_identity(old), journal_identity(journal))
                skipped = {}
                journal.conn.execute("BEGIN IMMEDIATE")
                journal.conn.execute("""
                    CREATE TABLE replay_structures (
                        sequence INTEGER PRIMARY KEY,
                        finite_index TEXT UNIQUE NOT NULL,
                        ast TEXT NOT NULL,
                        prior_signature TEXT NOT NULL
                    )
                """)
                end = old.conn.execute("SELECT COALESCE(MAX(sequence), 0) FROM trials").fetchone()[0]

                def structures():
                    for row in old.conn.execute("SELECT sequence, record FROM trials WHERE sequence <= ? ORDER BY sequence", (end,)):
                        previous = json.loads(row["record"])
                        if not _replay_selected(previous, replay_filter):
                            continue
                        node, unclear = _translated(Node.from_dict(previous["ast"]), mapping, ambiguous)
                        if unclear:
                            for name in unclear:
                                skipped[name] = skipped.get(name, 0) + 1
                            continue
                        try:
                            index = space.rank(node)
                        except (ValueError, KeyError):
                            continue
                        yield row["sequence"], str(index), json.dumps(space.unrank(index).to_dict()), previous["signature"]

                journal.conn.executemany("INSERT OR IGNORE INTO replay_structures VALUES(?,?,?,?)", structures())
                manifest = {"path": str(source_path), "sequence_limit": end, "filter": replay_filter or "all",
                            "stored_structures":
                            journal.conn.execute("SELECT COUNT(*) FROM replay_structures").fetchone()[0]}
                if ambiguous:
                    manifest["terminal_identity_ambiguities"] = {"names": ambiguous, "structures_not_stored": skipped}
                journal._set("replay_archive", manifest)
        elif str(source_path) != manifest["path"]:
            raise ValueError("Jurnalul are deja altă arhivă pentru reevaluare.")
    if manifest is None:
        return iter(())
    return _replay_rows(journal)


def _replay_rows(journal):
    rows = journal.conn.execute("SELECT finite_index, ast, prior_signature FROM replay_structures ORDER BY sequence")
    for row in rows:
        node = Node.from_dict(json.loads(row["ast"]))
        item = _candidate(node, "revalidated_structure", int(row["finite_index"]))
        item["prior_signature"] = row["prior_signature"]
        yield item, node


def discover(roots, directory, config, *, experiments, batch_size, resume=False, device="auto",
             max_memory=None, gpu_count=None, workers=1, progress=None, inherit=None,
             fft_algorithm="batched", autotune=False, replay=None, replay_filter=None,
             software_error_limit=3, retry_software_errors=False, retry_inconclusive=False):
    """Search formulas and journal every trial.

    Software errors (``phonolab.failures``) are journaled with status
    ``software_error``, never as rejections. When one defect repeats
    ``software_error_limit`` times the batch is committed, the reports are
    written and ``SystematicSoftwareError`` stops the research.
    ``retry_software_errors`` re-evaluates the formulas of this journal that
    ended in a software error (same version), ``retry_inconclusive`` those whose
    optimization was inconclusive; ``replay`` with ``replay_filter``
    re-evaluates selected formulas of an older journal in a new one.
    """
    directory = Path(directory)
    if inherit:
        # EN-10 (L17): an import of another algorithm revision is refused before the destination journal is opened
        # (a new one is then not created, an existing one is not written)
        _check_inherit(inherit)
    with Journal(directory / "research.sqlite3", create=not resume) as journal:
        if resume:
            config = ResearchConfig.from_saved(journal.get("config"))
            roots = roots or journal.get("input_roots")
        dataset = load_dataset(roots, **config.dataset_options())
        examples = _records(dataset, config, ("train", "val"))
        train, val = examples["train"], examples["val"]
        if not train or not val or {record.speaker for record in train} & {record.speaker for record in val}:
            raise ValueError("Cercetarea necesită partiții TRAIN și VALIDATION cu vorbitori independenți.")
        classes = _known_classes(train)
        if config.target is not None and config.target not in classes:
            raise ValueError(f"Eticheta cerută nu apare în TRAIN: {config.target}")
        calibration_records, assessment_records = split_development(val, classes, config.seed)
        unknown = sorted(set(observed_classes(val)) - set(classes))
        if unknown and config.target is None:
            raise ValueError(f"Dovezi insuficiente: clase declarate în VALIDATION fără exemple în TRAIN: {unknown}.")
        dataset_manifest = dataset_rows(dataset.records)
        ident = _training_identity(dataset_manifest, examples)
        # EN-02 (L14): a journal keeps the terminal names it was written with (version 1 before L14); a
        # version-1 domain whose selectors collided is refused (AmbiguousTerminalError), never resumed
        identity = journal_identity(journal)
        sources, specs, terminals = config.domain_inputs(identity)
        space = _space(config, terminals, specs)
        journal.initialize(config.to_dict(), ident, [str(Path(root).resolve()) for root in roots],
                           _domain(space, config, sources, identity))
        with journal.conn:
            journal._set("provenance", {"dataset": dataset_manifest, "fingerprint": dataset.fingerprint,
                                        "speaker_analysis": speaker_analysis(dataset.records),
                                        "issues": [asdict(issue) for issue in dataset.issues],
                                        "augmentation_seed": config.seed, "training_examples": len(train),
                                        "validation_examples": len(val), "known_classes": list(classes),
                                        "declared_vocabulary": list(dataset.labels),
                                        "decision_calibration_ids": [item.id for item in calibration_records],
                                        "assessment_ids": [item.id for item in assessment_records]})
        if inherit:
            _inherit(journal, inherit, config, ident, space)
        replay_rows = _replay(journal, replay, space, replay_filter)
        retried = journal.release_software_errors() if retry_software_errors else []
        if retry_inconclusive:
            # Inconclusive optimizations are evaluated again with the current (adaptive) optimizer.
            retried = retried + journal.release_inconclusive()
        retried = list({row["signature"]: row for row in retried}.values())
        if retried:
            # Previously failed by a defect: evaluated again first, outside the experiment budget.
            replay_rows = _chain([(item, Node.from_dict(item["ast"])) for item in
                                  (_candidate(Node.from_dict(row["ast"]), row["mode"],
                                              None if row["finite_index"] is None else int(row["finite_index"]))
                                   for row in retried)], replay_rows)
        session = Experiment(config, device=device, max_memory=max_memory, gpu_count=gpu_count, workers=workers,
                             fft_algorithm=fft_algorithm, autotune=autotune, software_error_limit=software_error_limit)
        with journal.conn:
            journal._set("hardware_last_run", {"device": session.engine.backend.name,
                                                "batch_rows": session.engine.batch_rows,
                                                "fft_algorithm": fft_algorithm, "autotune": session.tuning})
        criteria = AcceptanceCriteria(**config.acceptance)
        evolution = Evolution.from_dict(journal.get("evolution")) if journal.get("evolution") else Evolution(config.seed)
        cursor = journal.get("cursor")
        selected = 0
        if replay is not None and replay_filter is not None:
            # A filtered re-evaluation (for example of formulas failed by a defect) is outside the budget:
            # every selected structure is evaluated, --experiments counts only new formulas.
            selected = journal.conn.execute("""
                SELECT COUNT(*) FROM replay_structures AS r
                 WHERE NOT EXISTS (SELECT 1 FROM trials AS t WHERE t.finite_index = r.finite_index)
            """).fetchone()[0]
        target = journal.summary()["totals"]["trials"] + experiments + len(retried) + selected
        started = time.perf_counter()
        last_audit = float("-inf")
        initial_count = journal.summary()["totals"]["trials"]
        starting_count = initial_count
        prior_stats = dict(session.engine.stats)
        starting_scored = journal.summary()["totals"]["scored"]
        starting_finite = journal.summary()["coverage"]["attempted"]
        while initial_count < target:
            initial_cursor = cursor
            work = []
            equivalents = []
            pending = set()
            pending_indices = set()
            count = (min(batch_size, target - initial_count)
                     if config.mode == "exhaustive" and config.training_mode != "joint-symbolic" else 1)
            for _ in range(count):
                selected = None
                for item, node in replay_rows:
                    index = item["finite_index"]
                    if item["signature"] not in pending and not journal.seen(signature=item["signature"]):
                        if index not in pending_indices and not journal.seen(finite_index=index):
                            selected = (item, node)
                            break
                if selected is None and (config.mode != "exhaustive" or config.training_mode == "joint-symbolic"):
                    for _ in range(12):
                        try:
                            node = evolution.propose(terminals, config.operators, config.depth, mode="adaptive" if config.mode == "exhaustive" else config.mode, specs=specs, max_components=config.max_components,
                                                     max_nodes=config.max_nodes, attempts=8)
                            try:
                                index = space.rank(node)
                            except (ValueError, KeyError):
                                index = None
                            if config.training_mode == "joint-symbolic" and index is None:
                                continue
                            item = _candidate(node, config.mode if config.mode != "exhaustive" else "adaptive", index)
                            if item["signature"] not in pending and not journal.seen(signature=item["signature"]):
                                if index is None or index not in pending_indices and not journal.seen(finite_index=index):
                                    selected = (item, node)
                                    break
                        except FormulaError:
                            continue
                if selected is None:
                    while cursor < space.size:
                        index = cursor
                        cursor += 1
                        if index not in pending_indices and not journal.seen(finite_index=index):
                            node = space.unrank(index)
                            item = _candidate(node, "exhaustive", index)
                            reduced, rule = simplify(node, specs, config.parameters)
                            if rule == "exact" and item["signature"] not in pending:
                                # Proven bit-identical to a smaller formula of the same grammar,
                                # which the cursor reaches first: recorded, never re-scored.
                                item.update(status="proven_equivalent", equivalence="exact_rewrite",
                                            equivalent_to=digest(reduced.to_dict()), equivalent_expression=str(reduced),
                                            equivalent_finite_index=str(space.rank(reduced)))
                                pending.add(item["signature"])
                                pending_indices.add(index)
                                equivalents.append(item)
                                continue
                            if item["signature"] not in pending and not journal.seen(signature=item["signature"]):
                                selected = (item, node)
                                break
                if selected is None:
                    break
                pending.add(selected[0]["signature"])
                if selected[0]["finite_index"] is not None:
                    pending_indices.add(selected[0]["finite_index"])
                work.append(selected)
            if not work:
                if cursor != initial_cursor:
                    journal.commit(equivalents, cursor, evolution.to_dict(), expected_cursor=initial_cursor,
                                   counts={"proven_equivalent_skipped": len(equivalents)})
                break
            def process(block):
                attempts = [item.copy() for item, _ in block]
                try:
                    session.evaluate_group(block, train, assessment_records, sources, specs, criteria, calibration_records)
                    return
                except MemoryError:
                    if len(block) == 1:
                        raise
                for (item, _), original in zip(block, attempts):
                    item.clear()
                    item.update(original)
                split = len(block) // 2
                process(block[:split])
                process(block[split:])
            process(work)
            recent = [item for item, _ in work]
            if config.mode != "exhaustive" or config.training_mode == "joint-symbolic":
                for item, node in work:
                    evolution.observe(node, item.get("objective_score", -1.0))
            current_stats = dict(session.engine.stats)
            delta, maxima = stats_delta(prior_stats, current_stats)
            prior_stats = current_stats
            journal.commit(_cursor_order(recent + equivalents), cursor, evolution.to_dict(), expected_cursor=initial_cursor,
                           counts={**delta, "estimated_ast_operations": sum(item.get("estimated_operations", 0) for item in recent),
                                   "proven_equivalent_skipped": len(equivalents),
                                   "software_errors": sum(item.get("status") == "software_error" for item in recent)},
                           maxima=maxima)
            initial_count += len(recent)
            # Reports follow the journal during the run (also RESUME): new rows appended to
            # formulas.csv, audit.json replaced atomically at most every 15 s.
            now = time.perf_counter()
            refresh = now - last_audit >= 15.0
            journal.append_reports(directory, _cursor_order(recent + equivalents), audit=refresh)
            if refresh:
                last_audit = now
            systematic = session.software_errors.systematic()
            if systematic is not None:
                fingerprint_, count_, report_ = systematic
                with journal.conn:
                    journal._set("stopped_for_software_error", {
                        "fingerprint": fingerprint_, "count": count_, "limit": session.software_errors.limit,
                        "stage": report_["stage"], "type": report_["type"], "message": report_["message"],
                        "traceback": report_["traceback"], "formula": report_["formula"], "at": time.time()})
                journal.write_reports(directory)
                raise SystematicSoftwareError(fingerprint_, count_, report_)
            if progress:
                status = _emit_progress(journal.summary(), time.perf_counter() - started, recent)
                status.update(files=len(dataset.records), speakers=len(dataset.speakers), phonemes=len(classes),
                              hardware=session.engine.backend.name, spectral=current_stats,
                              profiled_stage_seconds=dict(session.timings), temporal_counts=dict(session.positions),
                              optimization_iterations=session.fit_iterations)
                elapsed = max(status["elapsed_seconds"], 1e-12)
                status["trials_per_second"] = (initial_count - starting_count) / elapsed
                status["formulas_per_second"] = (status["scored"] - starting_scored) / elapsed
                status["combinations_per_second"] = (status["coverage"]["attempted"] - starting_finite) / elapsed
                progress(status)
        elapsed = max(time.perf_counter() - started, 1e-12)
        with journal.conn:
            journal._set("software_errors_last_run", session.software_errors.to_dict())
            journal._set("profile_last_run", {
                "seconds": elapsed, "stages": dict(session.timings), "spectral": dict(session.engine.stats), "pipeline": dict(session.pipeline_stats),
                "temporal_counts": dict(session.positions), "optimization_iterations": session.fit_iterations,
                "fft_transforms_per_second": session.engine.stats["fft_transforms"] / elapsed,
                "ast_window_evaluations_per_second": session.positions["formula_window_evaluations"] / elapsed,
                "optimization_iterations_per_second": session.fit_iterations / elapsed,
                "ram_process_rss_bytes_at_end": psutil.Process().memory_info().rss,
            })
        return journal.write_reports(directory)


def _selected(journal, signature=None):
    candidate = journal.best(signature)
    if candidate is None or "model" not in candidate:
        raise ValueError("Jurnalul nu conține formula cerută cu coeficienți evaluați.")
    return candidate, RecognizerModel.from_dict(candidate["model"])


def _development_matches(journal, dataset, config):
    rows = dataset_rows(dataset.records)
    verified = _training_identity(rows, _records(dataset, config, ("train", "val")))
    if verified != journal.get("training_identity"):
        raise ValueError("Datele de dezvoltare diferă de manifestul fixat în jurnal.")


def _overlap(development, independent):
    def collect(records):
        keys = set()
        for row in records:
            for field in ("speaker", "raw_speaker", "source_client_id", "file_hash", "pcm_hash"):
                if row.get(field):
                    keys.add(("speaker" if field == "raw_speaker" else field, row[field]))
            keys.update(("source", source) for source in (*row["sources"], *row.get("source_aliases", ())))
        return keys
    return sorted(collect(development) & collect(independent))


def fixed_model_identity(candidate):
    """EN-34 (L17): identity of the numeric rule fixed for the independent evaluation -- the digest of the serialized
    model (expression, sources, every classifier coefficient, the decision thresholds and margin after calibration)
    and of the decision calibration record the thresholds come from. The AST signature alone does not change when
    a refit or a recalibration changes a coefficient or a threshold."""
    return {"model_digest": digest(candidate["model"]),
            "decision_rule_digest": digest({"decision_calibration": candidate.get("decision_calibration"),
                                            "vocabulary": candidate.get("vocabulary")})}


def _check_fixed_model(journal, lock, candidate):
    """EN-34 (L17): with a lock, the selected model must be the one fixed -- checked before the independent set is
    read (no file of it is opened when the model differs). A lock written before L17 has no model identity: the
    model of the independent result recorded under that lock (same signature) is the one the set was evaluated
    with; without it the lock is refused (the fixed rule cannot be demonstrated). Returns the identity to lock."""
    current = fixed_model_identity(candidate)
    if "model_digest" in lock:
        fixed, origin = {k: lock.get(k) for k in current}, "holdout_lock"
    else:
        recorded = journal.get("independent") or {}
        if recorded.get("signature") != lock["signature"] or not recorded.get("model_digest"):
            raise ValueError("Blocarea setului independent (anterioară L17) nu conține identitatea modelului fixat, "
                             "iar jurnalul nu are un rezultat independent pentru această formulă: modelul evaluat "
                             "nu poate fi demonstrat. Setul independent nu este citit (LOCK_WITHOUT_MODEL_IDENTITY).")
        fixed = {"model_digest": recorded["model_digest"], "decision_rule_digest": None}
        origin = "independent_result_before_L17"
    changed = [k for k in current if fixed.get(k) is not None and fixed[k] != current[k]]
    if changed or fixed.get("model_digest") is None:
        raise ValueError(f"Modelul formulei {lock['signature'][:12]} diferă de cel fixat pentru setul independent "
                         f"({', '.join(changed) or 'model_digest'}; fixat: {origin}): coeficienții sau pragurile s-au "
                         "schimbat după fixare. Setul independent nu este citit (FIXED_MODEL_CHANGED).")
    return current, origin


def independent_test(directory, *, roots=(), external=False, signature=None, device="cpu",
                     max_memory=None, gpu_count=None, workers=1):
    """Evaluate the fixed formula on TEST (or on an external corpus) in Float64.

    EN-34 (L17): the first evaluation fixes the formula, the manifest of the independent set *and* the numeric rule
    (:func:`fixed_model_identity`: coefficients, thresholds, calibration); a later evaluation under that lock with
    another model -- same AST, other coefficients or thresholds -- is refused before any file of the independent
    set is read."""
    directory = Path(directory)
    with Journal(directory / "research.sqlite3") as journal:
        lock = journal.get("holdout_lock")
        if lock:
            if signature is not None and signature != lock["signature"]:
                raise ValueError("Setul independent este fixat deja pentru altă formulă în acest jurnal.")
            signature = lock["signature"]
        config = ResearchConfig.from_saved(journal.get("config"))
        candidate, model = _selected(journal, signature)
        identity, identity_origin = (fixed_model_identity(candidate), None) if not lock else \
            _check_fixed_model(journal, lock, candidate)
        dataset = load_dataset(roots or journal.get("input_roots"), **config.dataset_options())
        if external:
            real_records = list(dataset.records)
            records = [replace(record, id=f"external-{dataset.fingerprint[:12]}/{record.id}") for record in real_records]
        else:
            _development_matches(journal, dataset, config)
            real_records = list(dataset.by_split("test"))
            records = _records(dataset, config, ("test",))["test"]
        if not real_records:
            raise ValueError("TEST nu conține înregistrări.")
        missing = {label for obs in records for label in obs.labels} - set(model.classifier.labels)
        if missing and model.target is None:
            raise ValueError(f"Dovezi insuficiente: TEST conține clase neantrenate {sorted(missing)}. Reia cu --from-results.")
        development = [item for item in journal.get("provenance")["dataset"] if item["split"] in {"train", "val"}]
        manifest = dataset_rows(real_records)
        overlap = _overlap(development, manifest)
        if overlap:
            raise ValueError(f"Contaminare cu datele de dezvoltare: {overlap[:5]}")
        expected = {"signature": candidate["signature"], "dataset": digest(manifest), "external": external, **identity}
        base = ("signature", "dataset", "external")
        if lock is not None and {k: lock.get(k) for k in base} != {k: expected[k] for k in base}:
            raise ValueError("Setul independent a fost fixat deja. Identitatea manifestului diferă.")
        with journal.conn:
            journal.conn.execute("BEGIN IMMEDIATE")
            stored = journal.get("holdout_lock", expected)
            if {k: stored.get(k) for k in base} != {k: expected[k] for k in base} or any(
                    stored.get(k) not in (None, expected[k]) for k in identity):
                raise ValueError("Alt proces a fixat altă formulă sau alt set independent.")
            # EN-34 (L17): a lock written before L17 is completed with the identity of the model it evaluated
            origin = ({"model_identity_origin": identity_origin} if identity_origin not in (None, "holdout_lock")
                      else {k: stored[k] for k in ("model_identity_origin",) if k in stored})
            journal._set("holdout_lock", {**expected, **origin})
        precise = replace(model, precision="float64")
        precise_config = replace(config, precision="float64")
        experiment = Experiment(precise_config, device=device, max_memory=max_memory, gpu_count=gpu_count, workers=workers)
        predictions = list(experiment.predict(precise, records))
        vocabulary = sorted(set(candidate.get("vocabulary", precise.classifier.labels)) | missing)
        report = evaluate_model(predictions, precise, vocabulary)
        comparison = Experiment(replace(config, precision="float32"), device="cpu", max_memory=max_memory, workers=workers)
        less_precise = list(comparison.predict(replace(model, precision="float32"), records))
        agreement = [np.abs(first.window_scores - second.window_scores)
                     for first, second in zip(predictions, less_precise)]
        errors = [float(np.max(array[np.isfinite(array)])) for array in agreement if np.isfinite(array).any()]
        drift = max(errors, default=None)
        coverage_disagreements = sum(np.count_nonzero(
            np.isfinite(first.window_scores).all(axis=1) != np.isfinite(second.window_scores).all(axis=1))
            for first, second in zip(predictions, less_precise))
        calibration = journal.get("calibration", {})
        if calibration.get("scoped_trials") != journal.summary()["totals"]["trials"]:
            calibration = {}
        result = {
            "signature": candidate["signature"], "configuration": config.to_dict(), "holdout": expected,
            "formula": candidate["expression"], "model": model.to_dict(), "precision": "float64",
            "fp32_score_max_abs_difference": drift,
            "fp32_fp64_coverage_disagreements": int(coverage_disagreements), "report": report,
            "deployment_validation_precision": "float64",
            "synthetic_only": report["counts"]["natural"] == 0 and not report["counts"].get("unknown", 0)
                              and not report["counts"].get("tts", 0),
            **_classification(AcceptanceCriteria(**config.acceptance), candidate["training"], candidate["validation"],
                              candidate, report, drift, calibration.get("p_by_signature", {}).get(candidate["signature"])),
        }
        production = (result["status"] == "independently_validated"
                      and result["acceptance"]["strict_candidate"] and report["counts"]["natural"] > 0
                      and journal.get("version") == __version__)
        if not config.acceptance.get("require_natural_independent", True):
            production = False
        result["production_eligible"] = bool(production)
        write_json(directory / "independent.json", result)
        with journal.conn:
            journal._set("independent", {"status": result["status"], "signature": candidate["signature"],
                                         "production_eligible": bool(production), "vocabulary_digest": digest(vocabulary),
                                         "model_digest": digest(model.to_dict()), "holdout_digest": expected["dataset"]})
            if production:
                journal.update_assessment(candidate["signature"], result["status"], result["acceptance"])
        return result


def calibrate(directory, *, roots=(), permutations=999, unit="within-speaker", all_formulas=False,
              folds=False, signature=None, device="cpu", max_memory=None, gpu_count=None, workers=1):
    from .validation import calibrate_permutations, leave_one_out

    directory = Path(directory)
    with Journal(directory / "research.sqlite3") as journal:
        config = ResearchConfig.from_saved(journal.get("config"))
        dataset = load_dataset(roots or journal.get("input_roots"), **config.dataset_options())
        _development_matches(journal, dataset, config)
        records = _records(dataset, config, ("train", "val"))
        train, original_val = records["train"], records["val"]
        _, val = split_development(original_val, _known_classes(train), config.seed)
        candidate, model = _selected(journal, signature)
        models = [(candidate["signature"], model)]
        if all_formulas:
            models = [(row["signature"], RecognizerModel.from_dict(row["model"])) for row in journal.trials() if "model" in row]
        experiment = Experiment(config, device=device, max_memory=max_memory, gpu_count=gpu_count, workers=workers)
        predictions = [list(experiment.predict(current, val)) for _, current in models]
        observations = [item.observation for item in predictions[0]]

        def statistic(references):
            by_id = {obs.id: obs for obs in references}
            return [
                evaluate_model((replace(item, observation=by_id[item.observation.id]) for item in current),
                               evaluating, candidate.get("vocabulary", model.classifier.labels), groups=False)["per_record"]["macro_f1"] or 0.0
                for (_, evaluating), current in zip(models, predictions)
            ]

        hypotheses = len(models) if all_formulas else journal.summary()["totals"]["trials"]
        report = calibrate_permutations(observations, statistic, permutations=permutations, seed=config.seed,
                                        unit=unit, correction="max-statistic" if all_formulas else "bonferroni",
                                        hypotheses=hypotheses)
        report["p_by_signature"] = dict(zip((key for key, _ in models), report.get("adjusted_p_values") or []))
        report["selected_signature"] = candidate["signature"]
        report["reference_split"] = "val"
        report["selection_feedback_split"] = "train"
        if folds:
            development = (*train, *original_val)
            lookup = {item.id: item for item in development}
            specs = {name: source.type_spec(config.sample_rate or 16000, config.fast_hop, config.slow_ms)
                     for name, source in model.sources.items()}

            def fit_predict(training, held):
                training_records = [lookup[item.id] for item in training]
                held_records = [lookup[item.id] for item in held]
                experiment.alignment.clear()
                experiment.fit_alignments(model.sources, training_records)
                parameters, _ = experiment.fit_parameters(model.expression, model.sources, specs,
                                                           training_records, model.classifier.labels)
                if config.training_mode.startswith("joint"):
                    fitted, _ = experiment._joint_model(model.expression, model.sources, specs,
                                                        training_records, model.classifier.labels)
                    return list(experiment.predict(fitted, held_records))
                shape = model.classifier.feature_shape
                values = [experiment.output(model.expression, data, count, specs, parameters)
                          if count else np.empty((0, *shape))
                          for count, data in experiment.inputs(training_records, model.sources)]
                fitted, _ = experiment.model(model.expression, model.sources, training_records, values,
                                              classes=model.classifier.labels, parameters=parameters)
                return list(experiment.predict(fitted, held_records))

            report["cross_validation"] = {
                group: leave_one_out((observation(item) for item in development), fit_predict,
                                     group=group, labels=model.classifier.labels, target=model.target,
                                     negative_labels=candidate.get("vocabulary", model.classifier.labels))
                for group in ("speaker", "source")
            }
            report["cross_validation_scope"] = "development_folds_refit_fixed_formula"
        write_json(directory / "calibration.json", report)
        with journal.conn:
            journal._set("calibration", {"p_by_signature": report["p_by_signature"], "trials": hypotheses,
                                         "scoped_trials": journal.summary()["totals"]["trials"]})
            for key, adjusted in report["p_by_signature"].items():
                row = journal.best(key)
                if row["status"] == "independently_validated":
                    continue
                row.setdefault("baseline_controls", {})["permuted"] = {"status": "scoped_permutation_test",
                                                                         "adjusted_p": adjusted, "hypotheses": hypotheses}
                row.update(_classification(AcceptanceCriteria(**config.acceptance), row["training"], row["validation"],
                                           row, adjusted_p=adjusted))
                journal.conn.execute("UPDATE trials SET status=?,record=? WHERE signature=?",
                                     (row["status"], json.dumps(row, ensure_ascii=False, allow_nan=False), key))
        journal.write_reports(directory)
        return report
