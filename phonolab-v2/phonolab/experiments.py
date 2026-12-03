"""Reproducible ablations, nested structural search and compact student extraction."""

from dataclasses import replace
from itertools import islice
from pathlib import Path
from time import perf_counter

import numpy as np

from .ast import Node, leaf
from .config import ResearchConfig
from .dataset import load_dataset, resample_audio
from .distill import distill_teacher
from .export import export_model
from .protocol import disjoint_components, observed_classes, split_development
from .recognize import RecognizerModel
from .research import Experiment, _candidate, _development_matches, _records, _selected, _space, discover, evaluate_model
from .state import Journal, digest, write_json
from .validation import AcceptanceCriteria

ABLATIONS = (
    ("A", "none"), ("B", "classifier"), ("C", "formula"),
    ("D", "alignment"), ("E", "joint"), ("F", "joint-symbolic"),
)


def ablate(source, destination, *, roots=(), experiments, batch_size, **hardware):
    directory = Path(destination)
    with Journal(Path(source) / "research.sqlite3") as previous:
        config = ResearchConfig.from_saved(previous.get("config"))
        roots = roots or previous.get("input_roots")
    records = []
    for name, mode in ABLATIONS:
        chosen = replace(config, training_mode=mode, mode="exhaustive", alignment=False, strategy="hybrid")
        directory_run = directory / name
        before = perf_counter()
        completed = 0
        if (directory_run / "research.sqlite3").exists():
            with Journal(directory_run / "research.sqlite3") as existing:
                completed = existing.summary()["totals"]["trials"]
        if completed > experiments:
            raise ValueError(f"Varianta {name} depășește bugetul cerut în jurnalul existent.")
        summary = discover(roots, directory_run, chosen, experiments=experiments - completed,
                           batch_size=batch_size, **hardware)
        best = summary["best"]
        records.append({
            "variant": name, "training_mode": mode, "seconds": perf_counter() - before,
            "attempts": summary["totals"]["trials"], "evaluated": summary["totals"]["scored"],
            "coverage": summary["coverage"], "best": None if best is None else {
                "formula": best["expression"], "status": best["status"],
                "train_macro_f1": best["training"]["macro_f1"],
                "assessment_macro_f1": best["validation"]["per_record"]["macro_f1"],
                "assessment_exact_match": best["validation"]["per_record"]["exact_match"],
                "optimizer": best["optimizer"],
            },
        })
    result = {
        "dataset_roots": [str(item) for item in roots], "budget_per_variant": experiments,
        "controlled_structure": "A–E use the same finite prefix. F proposes structures from the same grammar.",
        "same_calibration_and_validation": True, "test_used": False, "variants": records,
    }
    write_json(directory / "ablation.json", result)
    return result


def _outer_group(records, mode):
    if mode == "speaker":
        names = sorted({speaker for record in records for speaker in record.speakers})
        return [(name, tuple(record for record in records if name in record.speakers)) for name in names]
    names = sorted({source for record in records for source in record.sources})
    return [(name, tuple(record for record in records if name in record.sources)) for name in names]


def nested(source, *, roots=(), group="speaker", experiments=8, max_folds=None, **hardware):
    directory = Path(source)
    with Journal(directory / "research.sqlite3") as journal:
        config = ResearchConfig.from_saved(journal.get("config"))
        roots = roots or journal.get("input_roots")
        dataset = load_dataset(roots, label_aliases=config.label_aliases, seed=config.seed)
        _development_matches(journal, dataset, config)
    config = replace(config, mode="exhaustive")
    source_rows = _records(dataset, config, ("train", "val"))
    development = (*source_rows["train"], *source_rows["val"])
    vocabulary = observed_classes(development)
    components = disjoint_components(development)
    sources, specs, terminals = config.domain_inputs()
    grammar = _space(config, terminals, specs)
    criteria = AcceptanceCriteria(**config.acceptance)
    groups = _outer_group(development, group)
    folds = []
    for name, held in groups[:max_folds]:
        held_ids = {row.id for row in held}
        remaining = tuple(row for rows in components if held_ids.isdisjoint(row.id for row in rows) for row in rows)
        inner_held, train = split_development(remaining, vocabulary, config.seed, calibration_fraction=0.45)
        cal, val = split_development(inner_held, vocabulary, config.seed)
        fold = {"group": name, "held_records": len(held), "train_records": len(train),
                "calibration_records": len(cal), "inner_validation_records": len(val)}
        if not train or not val or not cal or set(observed_classes(held)) != set(vocabulary):
            fold.update(status="insufficient_evidence", reason="required_disjoint_groups_or_classes_missing")
            folds.append(fold)
            continue
        runner = Experiment(config, **hardware)
        work = []
        for index in range(min(grammar.size, experiments)):
            node = grammar.unrank(index)
            work.append((_candidate(node, "nested_exhaustive", index), node))
        runner.evaluate_group(work, train, val, sources, specs, criteria, cal)
        candidates = [row for row, _ in work if "model" in row]
        fold.update(structures_researched=len(work), models_fitted=len(candidates),
                    structures=[{"signature": row["signature"], "status": row["status"]} for row, _ in work])
        if candidates:
            trial = max(candidates, key=lambda row: (row.get("discriminatory", False), row["score"]))
            model = RecognizerModel.from_dict(trial["model"])
            report = evaluate_model(runner.predict(model, held), model, vocabulary)
            fold.update(status="diagnostic", formula=trial["expression"], inner_status=trial["status"],
                        structure=trial["signature"], held_report=report)
        else:
            fold.update(status="insufficient_evidence", reason="no_fitted_inner_model")
        folds.append(fold)
    result = {"scope": "new_structural_search_per_outer_fold", "group": group,
              "budget_per_inner_search": experiments, "groups_available": len(groups),
              "group_selection": "lexicographic_prefix_if_limited", "test_used": False, "folds": folds}
    write_json(directory / f"nested-{group}.json", result)
    return result


def extract_student(source, *, roots=(), signature=None, max_candidates=512, max_terms=4,
                    output_model=None, **hardware):
    directory = Path(source)
    with Journal(directory / "research.sqlite3") as journal:
        config = ResearchConfig.from_saved(journal.get("config"))
        roots = roots or journal.get("input_roots")
        dataset = load_dataset(roots, label_aliases=config.label_aliases, seed=config.seed)
        _development_matches(journal, dataset, config)
        candidate, teacher = _selected(journal, signature)
    groups = _records(dataset, config, ("train", "val"))
    train = groups["train"]
    _, val = split_development(groups["val"], observed_classes(train), config.seed)
    selected = teacher.sources
    vocabulary = candidate.get("vocabulary", list(teacher.classifier.labels))
    specs = {name: item.type_spec(config.sample_rate or 16000, config.fast_hop, config.slow_ms)
             for name, item in selected.items()}
    session = Experiment(config, **hardware)

    def inputs_and_scores(records):
        buffers = {name: [] for name in selected}
        targets = []
        weights = []
        budget = session.max_memory // 3
        used = 0
        for record, (count, data) in zip(records, session.inputs(records, selected, align=False)):
            if not count:
                continue
            scores = teacher.score_inputs(data, count, sample_rate=config.sample_rate or record.sample_rate)
            finite = np.isfinite(scores).all(axis=1)
            if not finite.any():
                continue
            used += sum(value.nbytes for value in data.values())
            if used > budget:
                raise MemoryError("Datele pentru distilare depășesc bugetul.")
            for name in selected:
                buffers[name].append(data[name][finite])
            targets.append(scores[finite])
            weights.extend([1 / int(finite.sum())] * int(finite.sum()))
        if not targets:
            raise ValueError("Dovezi insuficiente pentru distilare după excluderea istoricului artificial.")
        return {name: np.concatenate(parts) for name, parts in buffers.items()}, np.concatenate(targets), np.array(weights)

    train_values, train_scores, train_weights = inputs_and_scores(train)
    val_values, val_scores, val_weights = inputs_and_scores(val)
    def scalar_proposals():
        for name, spec in specs.items():
            shape = spec.shape
            term = leaf(name)
            if shape:
                yield Node("norm", (term,))
            for index in np.ndindex(shape):
                scalar = term
                for coordinate in reversed(index):
                    scalar = Node("take", (scalar,), coordinate)
                for operator in (("abs", "real", "imag") if spec.kind == "complex" else ("abs",)):
                    yield Node(operator, (scalar,))

    student = distill_teacher(
        train_values, train_scores, val_values, val_scores, specs, max_candidates=max_candidates,
        max_terms=max_terms, train_weights=train_weights, val_weights=val_weights,
        max_library_bytes=session.max_memory // 3, proposals=tuple(islice(scalar_proposals(), max_candidates)),
    )
    report = {
        "teacher": candidate["signature"], "scope": "train_teacher_targets_then_validation_only",
        "student": student.to_dict(), "test_used": False,
        "teacher_record_metrics": evaluate_model(session.predict(teacher, val), teacher, vocabulary)["per_record"],
        "student_record_metrics": None, "validation_fidelity": student.diagnostics["teacher_fidelity"]["validation"],
        "status": "no_compact_expression",
    }
    if student.expression is not None:
        rule = student.to_decision_rule(teacher.classifier.labels, thresholds=teacher.classifier.thresholds,
                                        min_margin=teacher.classifier.min_margin,
                                        background_labels=teacher.classifier.background_labels)
        model = replace(
            teacher, expression=student.expression, classifier=rule, parameters=(), alignment=None,
            sources={name: replace(spec, property="complex") if spec.property == "aligned_complex" else spec
                     for name, spec in selected.items()},
            joint_transform=None, artifact={"mode": "experimental", "status": "distilled_unvalidated",
                                           "vocabulary_digest": digest(vocabulary)},
        )
        metrics = evaluate_model(session.predict(model, val), model, vocabulary)["per_record"]
        report.update(status="experimental_student", student_record_metrics=metrics)
        if output_model:
            export_model(model, output_model, "json", experimental=True)
            report["student_model"] = str(output_model)
    write_json(directory / "distillation.json", report)
    return report
