"""Dataset verification before invariant research (stage B).

The audit loads the corpus without the strict leak check, so that conflicts are
reported instead of aborting, and writes:

* ``dataset-audit.json`` / ``dataset-audit.md`` - identity and analysis unit,
  leakage, label coverage per split and unit, repetitions, durations, recording
  quality, conditions, negative examples and the evidence limits that the
  number of independent units allows;
* ``dataset-quality.csv`` - per-segment nuisance variables (duration, level,
  DC, clipping, edge energy, leading/trailing low energy). They are kept for
  leakage detection in later stages and never used as formula terminals;
* ``dataset-fingerprints.json`` + ``dataset-fingerprints.npz`` - per record: PCM hash, person, source
  references and a conversion-robust content fingerprint (:mod:`phonolab.audio_fingerprint`), so that a
  later final corpus can be checked for independence (``--previous-audit``).

Independence of a corpus from the corpora already used is reported per level (exact PCM, audio content
including conversions and overlapping cuts, source recordings, persons) with one of three states:
``NOT_INDEPENDENT`` (an overlap was proved), ``UNVERIFIED`` (nothing proved, but the level could not be
checked for every record: missing person or source identity, records too short for a content comparison,
an incomplete or inconclusive search, an unconfirmed acoustic candidate, an earlier fingerprint file without
that information) and ``INDEPENDENT`` (checked for every record, nothing found). The absence of overlaps among
the identifiers that happen to be known is never reported as independence. The splits of one corpus get the
same verdict for their audio (``leakage.audio_across_splits``: exact PCM and audio content).

N-5 (L08b): the evidence is classified per pair (:data:`EVIDENCE_RULE`). An identical PCM hash of the whole
records is proof (``exact_pcm_copy``). An approximate acoustic region (BER at most ``max_ber`` on windows of
``min_overlap_seconds``) is an ``unconfirmed_acoustic_candidate``: it is kept with its positions and BER for
investigation, but alone it leaves the independence unverified; it never gives ``NOT_INDEPENDENT`` and is never
called the same audio content. The detection thresholds are unchanged.

Nothing is removed: outliers, uncertain alignments and suspicious segments are
listed for inspection only.
"""

from __future__ import annotations

import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable, Sequence

import numpy as np

from .audio_fingerprint import PARAMETERS as FINGERPRINT_PARAMETERS
from .audio_fingerprint import FingerprintIndex, FingerprintSet, fingerprint, frames_for
from .dataset import (ACCOUNT_STATES, SPEAKER_IDENTITY_RULE, SPEAKER_IDENTITY_STATES, SPLITS, Dataset, DatasetError,
                      load_dataset, normalize_split)
from . import STRATEGY_STAGE, __version__

INDEPENDENT, NOT_INDEPENDENT, UNVERIFIED = "INDEPENDENT", "NOT_INDEPENDENT", "UNVERIFIED"
SOURCE_COLUMNS = ("source_wav", "recording", "path", "clip", "source_clip", "source_path")

#: Negative categories requested for the research (matched as substrings of the imported category names).
DEFAULT_EXPECTED_NEGATIVES = ("keyboard", "mouse", "rustl", "click", "knock", "wind", "rain", "engine", "fan",
                              "noise", "music", "silence")
PERSON_UNITS = ("client_id", "declared_person")
QUALITY_FIELDS = ("file", "split", "label", "speaker", "speaker_unit", "source", "duration_s", "rms_dbfs",
                  "peak_dbfs", "dc_offset", "clipping_fraction", "edge_start_db", "edge_end_db",
                  "low_energy_lead_s", "low_energy_trail_s", "flags")
_FRAME_SECONDS = 0.002
_EDGE_SECONDS = 0.005
_LOW_ENERGY_DB = 40.0


def zero_error_bound(units: int, alpha: float = 0.05) -> float | None:
    """Exact upper (1 - alpha) bound on an error rate after 0 errors in ``units`` independent units."""
    return None if units <= 0 else 1.0 - alpha ** (1.0 / units)


def _db(value: float) -> float:
    return 20.0 * math.log10(value) if value > 0 else -math.inf


def _quality(record, fingerprints=None) -> dict:
    audio = record.load()
    samples = np.asarray(audio.normalized(), dtype=np.float64)
    if fingerprints is not None:
        fingerprints[record.id] = fingerprint(samples, audio.sample_rate)
    mono = samples.mean(axis=1)
    rate = audio.sample_rate
    rms = float(np.sqrt(np.mean(samples * samples)))
    peak = float(np.max(np.abs(samples))) if samples.size else 0.0
    if audio.pcm is not None:
        top, bottom = 2 ** (audio.bits - 1) - 1, -(2 ** (audio.bits - 1))
        if audio.bits == 8:
            top, bottom = 255, 0
        clipped = float(np.mean((audio.pcm >= top) | (audio.pcm <= bottom)))
    else:
        clipped = float(np.mean(np.abs(samples) >= 1.0))
    edge = max(1, round(_EDGE_SECONDS * rate))
    edge_start = _db(float(np.sqrt(np.mean(mono[:edge] ** 2)))) - _db(rms) if rms > 0 else math.nan
    edge_end = _db(float(np.sqrt(np.mean(mono[-edge:] ** 2)))) - _db(rms) if rms > 0 else math.nan
    frame = max(1, round(_FRAME_SECONDS * rate))
    usable = len(mono) // frame * frame
    lead = trail = 0.0
    if usable:
        energy = np.sqrt(np.mean(mono[:usable].reshape(-1, frame) ** 2, axis=1))
        reference = float(energy.max())
        if reference > 0:
            low = energy < reference * 10 ** (-_LOW_ENERGY_DB / 20)
            lead = (int(np.argmin(low)) if not low.all() else len(low)) * frame / rate
            trail = (int(np.argmin(low[::-1])) if not low.all() else len(low)) * frame / rate
    return {"duration_s": len(mono) / rate, "rms_dbfs": _db(rms), "peak_dbfs": _db(peak),
            "dc_offset": float(np.mean(mono)), "clipping_fraction": clipped,
            "edge_start_db": edge_start, "edge_end_db": edge_end,
            "low_energy_lead_s": lead, "low_energy_trail_s": trail}


def _quantiles(values: Sequence[float]) -> dict | None:
    finite = np.asarray([value for value in values if math.isfinite(value)], dtype=np.float64)
    if not finite.size:
        return None
    points = np.quantile(finite, [0.0, 0.05, 0.25, 0.5, 0.75, 0.95, 1.0])
    return {key: float(value) for key, value in zip(("min", "q05", "q25", "median", "q75", "q95", "max"), points)}


def _robust_outliers(items: list[tuple[str, float]], threshold: float = 5.0) -> list[dict]:
    values = np.asarray([value for _, value in items], dtype=np.float64)
    if len(values) < 5:
        return []
    median = float(np.median(values))
    scale = 1.4826 * float(np.median(np.abs(values - median)))
    if scale == 0:  # more than half the values identical: fall back to the mean absolute deviation
        scale = 1.2533 * float(np.mean(np.abs(values - median)))
    if scale == 0:
        return []
    return [{"file": name, "value": value, "robust_z": (value - median) / scale}
            for name, value in items if abs(value - median) / scale > threshold]


def _person(record) -> str | None:
    """ST-16: the identity a record gives evidence for (its account, the account of a univocal alias, or a declared
    person), never the conservative group of linked aliases (``record.speaker``). A record without an identity
    state (built outside the loader) keeps the earlier rule."""
    state = getattr(record, "speaker_identity_state", "")
    if state:
        return (record.speaker_identity or None) if state in (*ACCOUNT_STATES, "DECLARED_PERSON") else None
    return record.speaker if record.speaker_unit in PERSON_UNITS else None


def _account(record) -> str | None:
    """ST-16: the contributor account a record gives evidence for (an account, not a verified person)."""
    return (record.speaker_identity or None) if getattr(record, "speaker_identity_state", "") in ACCOUNT_STATES else None


def _link(record) -> dict:
    try:
        return json.loads(getattr(record, "speaker_identity_link", "") or "{}")
    except ValueError:
        return {}


def _stats(values: Iterable[int]) -> dict | None:
    values = sorted(values)
    if not values:
        return None
    return {"min": values[0], "median": float(np.median(values)), "max": values[-1], "count": len(values)}


def _load_previous(paths: Sequence[str | Path]) -> list[dict]:
    previous = []
    for path in map(Path, paths):
        if path.is_dir():
            path = path / "dataset-fingerprints.json"
        entry = {"path": str(path), **json.loads(path.read_text(encoding="utf-8"))}
        content = entry.get("content") or {}
        npz = path.parent / content["file"] if content.get("file") else None
        entry["content_set"] = FingerprintSet.load(npz) if npz and npz.exists() else None
        previous.append(entry)
    return previous


def _source_refs(record) -> list[str]:
    """Normalized source identities: clip / recording stems (format and directory independent), declared source."""
    from .speakers import clip_stem

    refs = {f"stem:{clip_stem(record.metadata[key])}" for key in SOURCE_COLUMNS if record.metadata.get(key)}
    if not record.source.startswith("pcm:"):
        refs.add(record.source)
    return sorted(refs)


def audit_dataset(roots: str | Path | Sequence[str | Path], output: str | Path, *, seed: int = 0,
                  previous: Sequence[str | Path] = (), expected_negatives: Sequence[str] = DEFAULT_EXPECTED_NEGATIVES,
                  min_units: int = 3, label_aliases=None, input_scale: str = "full_scale",
                  independence_scope: str = "all", min_overlap_seconds: float = 0.08, max_ber: float = 0.2,
                  max_alignments: int = 50) -> dict:
    """``independence_scope``: records compared with ``previous`` corpora (``all`` or ``test``); ``max_alignments``:
    candidate alignments verified per record (a search that needs more is reported incomplete)."""
    if independence_scope not in {"all", "test"} or not 0 < max_ber < 0.5 or min_overlap_seconds <= 0 or max_alignments < 1:
        raise ValueError("independence_scope must be all or test, max_ber in (0, 0.5), min_overlap_seconds > 0, "
                         "max_alignments >= 1")
    dataset = load_dataset(roots, label_aliases=label_aliases, seed=seed, strict=False, input_scale=input_scale)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    speech = [record for record in dataset.records if not record.background]
    negatives = [record for record in dataset.records if record.background]
    issue_codes = Counter(issue.code for issue in dataset.issues)

    quality_rows, quality, prints = [], {}, {}
    for record in dataset.records:
        try:
            values = _quality(record, prints)
        except (OSError, ValueError) as error:
            values = {"error": str(error)}
        quality[record.id] = values
    durations = defaultdict(list)
    for record in speech:
        if "duration_s" in quality[record.id]:
            durations[record.phoneme].append((record.id, quality[record.id]["duration_s"]))
    outliers = {label: _robust_outliers(items) for label, items in durations.items()}
    outlier_ids = {item["file"] for items in outliers.values() for item in items}
    uncertain = {record_id for issue in dataset.issues if issue.code == "uncertain_alignment" for record_id in issue.records}
    flags_count = Counter()
    for record in dataset.records:
        values = quality[record.id]
        flags = []
        if "error" in values:
            flags.append("unreadable")
        else:
            if values["clipping_fraction"] > 1e-3:
                flags.append("clipping")
            if values["rms_dbfs"] < -60:
                flags.append("near_silent")
            if abs(values["dc_offset"]) > 0.01:
                flags.append("dc_offset")
            if values["duration_s"] and (values["low_energy_lead_s"] + values["low_energy_trail_s"]) > 0.5 * values["duration_s"]:
                flags.append("mostly_low_energy")
        if record.id in outlier_ids:
            flags.append("duration_outlier")
        if record.id in uncertain:
            flags.append("uncertain_alignment")
        flags_count.update(flags)
        quality_rows.append({"file": record.id, "split": record.split, "label": "+".join(record.labels) or "",
                             "speaker": record.speaker, "speaker_unit": record.speaker_unit, "source": record.source,
                             **{key: (f"{value:.6g}" if isinstance(value, float) else value) for key, value in values.items()
                                if key != "error"}, "flags": ";".join(flags)})
    with (output / "dataset-quality.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=QUALITY_FIELDS, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(quality_rows)

    report = {
        "phonolab": {"version": __version__, "stage": STRATEGY_STAGE},
        "dataset": {"roots": [str(root) for root in dataset.roots], "fingerprint": dataset.fingerprint,
                    "records": len(dataset.records), "speech_records": len(speech), "negative_records": len(negatives),
                    "labels": list(dataset.labels), "issues": dict(issue_codes),
                    "issue_examples": [{"code": issue.code, "message": issue.message, "records": list(issue.records[:5])}
                                       for issue in dataset.issues[:100]]},
        "identity": _identity(speech),
        "leakage": _leakage(dataset, speech),
        "labels": _labels(speech, min_units),
        "durations": {label: {"seconds": _quantiles([value for _, value in items]), "outliers": outliers[label][:50],
                              "outlier_count": len(outliers[label])} for label, items in sorted(durations.items())},
        "quality": {"flags": dict(flags_count), "per_label": _quality_per_label(speech, quality),
                    "thresholds": {"clipping_fraction": 1e-3, "near_silent_dbfs": -60, "dc_offset": 0.01,
                                   "low_energy_db_below_peak_frame": _LOW_ENERGY_DB, "duration_outlier_robust_z": 5.0}},
        "conditions": _conditions(speech),
        "negatives": _negatives(negatives, expected_negatives),
        "independence": _independence(speech, negatives),
    }
    empty = (np.zeros(0, np.uint32), np.zeros(0, bool))
    content = FingerprintSet.build([prints.get(record.id, empty) for record in dataset.records])
    content.save(output / "dataset-fingerprints.npz")
    min_frames = frames_for(min_overlap_seconds)
    fingerprints = {"version": 2, "dataset_fingerprint": dataset.fingerprint,
                    "pcm_hashes": {split: sorted({r.pcm_hash for r in dataset.records if r.split == split}) for split in SPLITS},
                    "persons": {split: sorted({p for r in speech if r.split == split and (p := _person(r))}) for split in SPLITS},
                    "records": [{"id": r.id, "split": r.split, "background": r.background, "pcm_hash": r.pcm_hash,
                                 "person": _person(r) if not r.background else None, "source_refs": _source_refs(r),
                                 "seconds": round(r.frames / r.sample_rate, 6)} for r in dataset.records],
                    "content": {"file": "dataset-fingerprints.npz", "parameters": FINGERPRINT_PARAMETERS}}
    (output / "dataset-fingerprints.json").write_text(json.dumps(fingerprints, ensure_ascii=False, indent=1), encoding="utf-8")
    report["leakage"]["content_overlaps_across_splits"] = _content_leakage(dataset, content, min_frames, max_ber,
                                                                           max_alignments)
    report["leakage"]["audio_across_splits"] = _audio_across_splits(dataset, report["leakage"]["content_overlaps_across_splits"])
    report["previous_use"] = _previous_use(dataset, content, _load_previous(previous), scope=independence_scope,
                                           min_frames=min_frames, max_ber=max_ber,
                                           min_overlap_seconds=min_overlap_seconds, max_candidates=max_alignments)
    (output / "dataset-audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=1, default=float),
                                               encoding="utf-8")
    (output / "dataset-audit.md").write_text(_markdown(report), encoding="utf-8")
    return report


def _identity(speech) -> dict:
    units = Counter(record.speaker_unit for record in speech)
    per_split = {}
    for split in SPLITS:
        records = [record for record in speech if record.split == split]
        per_split[split] = {"files": len(records), "source_recordings": len({r.source for r in records}),
                            "persons": len({p for r in records if (p := _person(r))}),
                            # ST-16: accounts (evidence about an account) and declared persons, counted apart
                            "accounts": len({a for r in records if (a := _account(r))}),
                            "declared_persons": len({r.speaker_identity for r in records
                                                     if getattr(r, "speaker_identity_state", "") == "DECLARED_PERSON"}),
                            "records_without_identity": sum(1 for r in records if not _person(r)),
                            # the conservative groups of linked aliases and accounts (split protection only)
                            "speaker_link_groups": len({r.speaker for r in records}),
                            "speaker_ids_not_persons": len({r.speaker for r in records if not _person(r)})}
    person_fraction = sum(units[unit] for unit in PERSON_UNITS) / len(speech) if speech else 0.0
    level = ("persons" if person_fraction == 1.0 else "mixed" if person_fraction > 0 else "source_recordings_or_unverified")
    statement = {
        "persons": "Toate segmentele de vorbire au o persoană (cont client_id sau persoană declarată): analiza între vorbitori este între persoane.",
        "mixed": "Doar o parte din segmente au persoană confirmată: analiza între vorbitori se raportează separat pe persoane și pe înregistrări-sursă.",
        "source_recordings_or_unverified": "Niciun segment nu are persoană confirmată: analiza între vorbitori este o analiză între înregistrări-sursă (sau identificatori neverificați), NU între persoane independente.",
    }[level]
    states = Counter(getattr(record, "speaker_identity_state", "") or "NOT_RECORDED" for record in speech)
    ambiguous, links = Counter(), {}
    for record in speech:
        link = _link(record)
        if record.speaker_identity_state == "AMBIGUOUS_ALIAS":
            ambiguous[(link.get("alias", ""), tuple(link.get("accounts", ())))] += 1
        elif record.speaker_identity_state == "ACCOUNT_BY_ALIAS":
            key = (link.get("alias", ""), link.get("account", ""))
            entry = links.setdefault(key, {"alias": key[0], "account": key[1], "basis": link.get("basis", ""),
                                           "records": 0, "linking_records": link.get("linking_records", [])})
            entry["records"] += 1
    return {"speaker_units": dict(units), "person_fraction": person_fraction, "analysis_level": level,
            "statement": statement, "per_split": per_split,
            "identity_rule": SPEAKER_IDENTITY_RULE,
            "identity_states": {state: states.get(state, 0) for state in (*SPEAKER_IDENTITY_STATES, "NOT_RECORDED")},
            "ambiguous_aliases": [{"alias": alias, "accounts": list(accounts), "records": n}
                                  for (alias, accounts), n in sorted(ambiguous.items())],
            "alias_links": [links[key] for key in sorted(links)],
            "evidence_note": "Un cont (client_id) identifică un cont de contribuitor, nu o persoană verificată; o "
                             "persoană declarată este o declarație a corpusului, neverificată pe audio. Rândurile cu "
                             "alias ambiguu sau fără identitate nu sunt dovadă pentru nicio persoană; grupurile de "
                             "legături (aliasuri și conturi unite) protejează numai împărțirea."}


def _leakage(dataset: Dataset, speech) -> dict:
    def spanning(key):
        splits = defaultdict(set)
        for record in dataset.records:
            value = key(record)
            if value:
                splits[value].add(record.split)
        return {value: sorted(found) for value, found in splits.items() if len(found) > 1}

    persons = spanning(_person)
    link_groups = spanning(lambda record: record.speaker)
    sources = spanning(lambda record: record.source)
    hashes = spanning(lambda record: record.pcm_hash)
    return {"split_conflicts_reported_by_loader": sum(issue.code == "split_conflict" for issue in dataset.issues),
            "persons_in_several_splits": len(persons), "sources_in_several_splits": len(sources),
            "speaker_link_groups_in_several_splits": len(link_groups),
            "pcm_duplicates_in_several_splits": len(hashes),
            "examples": {"persons": dict(list(persons.items())[:20]), "sources": dict(list(sources.items())[:20])},
            # N-5 (L08b): these counts use the splits after the loader's reassignment; the verdict on audio between
            # the declared splits is ``audio_across_splits``.
            "counts_basis": "partițiile atribuite de încărcător (după mutarea înregistrărilor legate), nu cele declarate; "
                            "verdictul pentru audio între partițiile declarate este audio_across_splits",
            "note": "Încărcarea strictă refuză corpusul dacă partițiile declarate pun aceeași persoană, sursă sau "
                    "același audio în partiții diferite; auditul încarcă nestrict pentru a raporta toate conflictele."}


def _labels(speech, min_units) -> dict:
    labels = sorted({label for record in speech for label in record.labels})
    table = {}
    for label in labels:
        rows = [record for record in speech if label in record.labels]
        entry = {}
        for split in SPLITS:
            subset = [record for record in rows if record.split == split]
            entry[split] = {"files": len(subset), "source_recordings": len({r.source for r in subset}),
                            "persons": len({p for r in subset if (p := _person(r))})}
        repetitions = Counter((_person(record) or f"source:{record.source}") for record in rows)
        entry["repetitions_per_unit"] = _stats(repetitions.values())
        entry["below_min_units"] = sorted(
            split for split in SPLITS
            if (entry[split]["persons"] or entry[split]["source_recordings"]) < min_units)
        table[label] = entry
    return {"count": len(labels), "min_units": min_units, "per_label": table,
            "missing_in_split": {split: [label for label in labels if not table[label][split]["files"]] for split in SPLITS}}


def _quality_per_label(speech, quality) -> dict:
    per_label = {}
    for label in sorted({record.phoneme for record in speech}):
        rows = [quality[record.id] for record in speech if record.phoneme == label and "error" not in quality[record.id]]
        per_label[label] = {key: _quantiles([row[key] for row in rows])
                            for key in ("rms_dbfs", "edge_start_db", "edge_end_db", "low_energy_lead_s", "low_energy_trail_s")}
    return per_label


def _conditions(speech) -> dict:
    persons = {}
    for record in speech:
        person = _person(record)
        if person and person not in persons:
            persons[person] = record.metadata
    return {"condition": dict(Counter(record.condition or "nedeclarat" for record in speech)),
            "emotion": dict(Counter(record.emotion or "nedeclarat" for record in speech)),
            "speaker_gender_per_person": dict(Counter(meta.get("speaker_gender") or meta.get("gender") or "necunoscut"
                                                      for meta in persons.values())),
            "speaker_age_per_person": dict(Counter(meta.get("speaker_age") or meta.get("age") or "necunoscut"
                                                   for meta in persons.values()))}


def _negatives(negatives, expected) -> dict:
    per_split = {}
    for split in SPLITS:
        rows = [record for record in negatives if record.split == split]
        per_split[split] = {"files": len(rows), "groups": len({record.source for record in rows}),
                            "categories": dict(Counter(record.metadata.get("noise_category") or record.condition for record in rows)),
                            "licenses": dict(Counter(record.metadata.get("license", "nedeclarată") for record in rows)),
                            "seconds": round(sum(record.frames / record.sample_rate for record in rows), 3)}
    categories = {split: " ".join(per_split[split]["categories"]).casefold() for split in SPLITS}
    coverage = {name: {split: name.casefold() in categories[split] for split in SPLITS} for name in expected}
    groups = defaultdict(set)
    for record in negatives:
        groups[record.source].add(record.split)
    return {"per_split": per_split, "groups_spanning_splits": sum(len(found) > 1 for found in groups.values()),
            "expected_categories": coverage,
            "missing_for_discovery": [name for name, splits in coverage.items() if not splits["train"]],
            "missing_for_validation": [name for name, splits in coverage.items() if not splits["val"]],
            "without_license": sum(not record.metadata.get("license") for record in negatives)}


def _independence(speech, negatives) -> dict:
    """Independent units per split and label, with the exact zero-error bound each count allows (alpha = 0.05)."""
    result = {}
    for split in SPLITS:
        rows = [record for record in speech if record.split == split]
        per_label = {}
        for label in sorted({label for record in rows for label in record.labels}):
            subset = [record for record in rows if label in record.labels]
            counts = {"files": len(subset), "source_recordings": len({r.source for r in subset}),
                      "persons": len({p for r in subset if (p := _person(r))})}
            per_label[label] = {level: {"units": count, "zero_error_bound_95": zero_error_bound(count)}
                                for level, count in counts.items()}
        noise = [record for record in negatives if record.split == split]
        result[split] = {"labels": per_label,
                         "negatives": {"files": {"units": len(noise), "zero_error_bound_95": zero_error_bound(len(noise))},
                                       "groups": {"units": len({r.source for r in noise}),
                                                  "zero_error_bound_95": zero_error_bound(len({r.source for r in noise}))}}}
    result["note"] = ("Ferestrele nu sunt unități independente. Limita este 1 - 0,05^(1/n) pentru 0 erori din n unități, "
                      "înainte de corecția pentru numărul de formule comparate.")
    return result


def _level(found: int, eligible: int, compared: int, *, previous_complete: bool = True, candidates: int = 0,
           incomplete: int = 0, inconclusive: int = 0, **details) -> dict:
    """ST-17, N-5: a level is INDEPENDENT only if it had records to check, compared every one of them, the previous
    corpus could be compared in full and nothing was found. Only a proved overlap (``found``) is NOT_INDEPENDENT,
    whatever else is missing; unconfirmed candidates, incomplete and inconclusive searches leave it UNVERIFIED."""
    unverified = eligible - compared
    reasons = [] if eligible else ["no_records_in_scope"]
    if unverified:
        reasons.append("records_not_compared")
    if not previous_complete:
        reasons.append("previous_corpus_not_fully_comparable")
    if incomplete:
        reasons.append("incomplete_search")
    if inconclusive:
        reasons.append("inconclusive_search")
    if candidates:
        reasons.append("unconfirmed_acoustic_candidates")
    state = NOT_INDEPENDENT if found else (INDEPENDENT if not reasons else UNVERIFIED)
    return {"state": state, "eligible": eligible, "compared": compared, "unverified": unverified,
            "unverified_reasons": reasons, "proved": found, **details}


#: N-5 (L08b): what each kind of finding proves.
EXACT_PCM, ACOUSTIC_CANDIDATE = "exact_pcm_copy", "unconfirmed_acoustic_candidate"
EVIDENCE_RULE = (
    "Dovadă certă: hash PCM identic al înregistrărilor întregi (copie PCM exactă); dă NOT_INDEPENDENT și când "
    "analiza acustică este neconcludentă. Candidat de suprapunere acustică: o regiune aproximativă (BER cel mult "
    "max_ber pe ferestre de min_overlap_seconds), păstrată cu pozițiile și BER pentru investigație; neconfirmat, "
    "nu este dovadă de conținut comun și lasă independența neverificată (UNVERIFIED), nu NOT_INDEPENDENT. O căutare "
    "incompletă (bugetul de alinieri atins) sau neconcludentă lasă de asemenea independența neverificată. Pragurile "
    "de detecție nu au fost schimbate.")
REASON_TEXT = {
    "no_records_in_scope": "nicio înregistrare în domeniu",
    "records_not_compared": "înregistrări necomparate",
    "previous_corpus_not_fully_comparable": "corpusul anterior nu este comparabil integral",
    "incomplete_search": "căutare incompletă (bugetul de alinieri atins)",
    "inconclusive_search": "căutare neconcludentă (controlul perechii nu separă regiunea)",
    "unconfirmed_acoustic_candidates": "candidați acustici neconfirmați (nu sunt dovadă)",
}
LEVEL_NAMES = {"pcm": "PCM", "content": "conținut audio", "source_recordings": "înregistrări-sursă",
               "persons": "persoane"}
METHODS = {
    "pcm": "hash PCM al fiecărei înregistrări întregi, comparat exact",
    "content": "amprentă de conținut: candidați din coduri identice sau la un bit, regiuni locale verificate "
               "(min_overlap_seconds, max_ber, max_alignments) cu control pe pereche",
    "source_recordings": "identitatea înregistrării-sursă (stem de clip, sursa declarată)",
    "persons": "persoana (cont sau persoană declarată) a înregistrărilor de vorbire",
}


def _overall(states) -> str:
    states = list(states)
    return NOT_INDEPENDENT if NOT_INDEPENDENT in states else UNVERIFIED if UNVERIFIED in states else INDEPENDENT


def _conclusion(state: str, levels: dict, population: dict) -> dict:
    """N-5: the verdict in words — what proves it, why the independence stays unverified, or which methods and
    which population were checked when nothing was found."""
    proved = [f"{LEVEL_NAMES[key]} (înregistrări cu dovadă: {level['proved']})" for key, level in levels.items()
              if level["state"] == NOT_INDEPENDENT]
    open_ = [f"{LEVEL_NAMES[key]}: " + ", ".join(REASON_TEXT.get(reason, reason) for reason in level["unverified_reasons"])
             for key, level in levels.items() if level["state"] == UNVERIFIED]
    checked = [f"{LEVEL_NAMES[key]} ({METHODS[key]}; {level['compared']} din {level['eligible']} comparate)"
               for key, level in levels.items() if level["state"] == INDEPENDENT]
    if state == NOT_INDEPENDENT:
        text = "NOT_INDEPENDENT: dovadă certă la " + "; ".join(proved) + "."
        if open_:
            text += " Rămân neverificate: " + "; ".join(open_) + "."
    elif state == UNVERIFIED:
        text = "UNVERIFIED: independența rămâne neverificată — " + "; ".join(open_) + "."
        if any("unconfirmed_acoustic_candidates" in level["unverified_reasons"] for level in levels.values()):
            text += (" Candidații acustici sunt păstrați cu pozițiile și BER pentru investigație; neconfirmați, nu "
                     "justifică NOT_INDEPENDENT și nu arată același conținut audio.")
    else:
        text = ("INDEPENDENT conform protocolului: metode verificate complet — " + "; ".join(checked)
                + f". Populație: {json.dumps(population, ensure_ascii=False)}. Nu înseamnă absența dovedită a "
                "oricărei reutilizări (limita metodei de conținut).")
    return {"state": state, "statement": text, "proved_by": proved, "unverified_because": open_,
            "verified_methods": [key for key, level in levels.items() if level["state"] == INDEPENDENT],
            "population": population}


#: ST-26 / ST-17: what a negative content comparison can and cannot show.
CONTENT_METHOD_LIMIT = (
    "Conținut: candidații vin din coduri identice sau la un bit distanță (Hamming 1); o suprapunere în care fiecare "
    "cadru comparat diferă în cel puțin doi biți nu dă niciun candidat și nu este detectată. Se verifică cel mult "
    "max_candidates alinieri pe înregistrare; peste buget, căutarea este incompletă. Ferestrele au min_overlap_seconds, "
    "toate cadrele comparabile în ambele înregistrări, și BER cel mult max_ber; codurile 0 și 0xFFFFFFFF nu sunt "
    "comparate. Fereastra cea mai bună a unei regiuni este comparată cu ferestrele celeilalte înregistrări aflate la "
    "cel puțin FRAME/HOP + 1 cadre de aliniere; dacă una dintre ele este la fel de bună sau mai bună, regiunea este "
    "neconcludentă și înregistrarea rămâne neverificată. Controlul este pe fiecare pereche: nu limitează potrivirile "
    "întâmplătoare pe mulți candidați, deci perechile raportate sunt candidați de suprapunere cu pozițiile lor. "
    "INDEPENDENT înseamnă: nicio regiune găsită, căutare completă, toate înregistrările comparabile — nu absența "
    "dovedită a oricărei reutilizări.")


def _declared_split(record) -> str:
    """N-5 (L08b): the partition the corpus declares for a record (TXT / CSV), else the one the loader assigned. The
    non-strict loader moves linked records (the same PCM, person or source) into one split; comparing the assigned
    splits only would hide exactly the leak the audit has to report."""
    try:
        declared = normalize_split(record.metadata.get("split", "") or "")
    except DatasetError:
        declared = ""
    return declared or record.split


SPLIT_BASIS = ("partiția declarată în TXT / CSV, altfel cea atribuită de încărcător (încărcătorul nestrict mută "
               "înregistrările legate în aceeași partiție; auditul compară partițiile declarate)")


def _content_leakage(dataset, content, min_frames, max_ber, max_candidates=50) -> dict:
    """The same audio (converted or cut with overlap) in two different splits of this corpus.

    Every verifiable record is searched against the records of the other splits (in both directions, so the
    result does not depend on the order of the records); a pair is reported once, with the positions of the shared
    region in both records."""
    records = dataset.records
    index = FingerprintIndex(content)
    splits = [_declared_split(record) for record in records]
    reasons = content.unverifiable_reasons(min_frames)
    found, incomplete, inconclusive = {}, [], set()
    alignments = {"verified": 0, "candidates": 0}
    for position, record in enumerate(records):
        if reasons[position] is not None:
            continue
        codes, strong = content.record(position)
        search = index.search(codes, strong, min_frames=min_frames, max_ber=max_ber, max_candidates=max_candidates,
                              exclude=lambda other, split=splits[position]: splits[other] == split)
        alignments["verified"] += search["verified"]
        alignments["candidates"] += search["candidates"]
        if not search["complete"]:
            incomplete.append({"record": record.id, "candidates": search["candidates"], "verified": search["verified"],
                               "stop_reason": "alignment_budget_reached"})
        for other in search["inconclusive"]:
            inconclusive.add(tuple(sorted((record.id, records[other].id))))
        for match in search["matches"]:
            other = records[match["record"]]
            forward = record.id < other.id
            a, b = (record, other) if forward else (other, record)
            key = (a.id, b.id)
            a_side, b_side = ("query", "other") if forward else ("other", "query")
            a_frames, b_frames = match[f"{a_side}_frames"], match[f"{b_side}_frames"]
            item = {"a": a.id, "a_split": _declared_split(a), "b": b.id, "b_split": _declared_split(b),
                    "overlap_seconds": round(match["overlap_seconds"], 4), "ber": round(match["ber"], 4),
                    "a_seconds": [round(value, 4) for value in match[f"{a_side}_seconds"]],
                    "b_seconds": [round(value, 4) for value in match[f"{b_side}_seconds"]],
                    "a_frames": list(a_frames), "b_frames": list(b_frames), "same_pcm": a.pcm_hash == b.pcm_hash}
            item["evidence"] = EXACT_PCM if item["same_pcm"] else ACOUSTIC_CANDIDATE
            if key not in found or (item["ber"], -item["overlap_seconds"]) < (found[key]["ber"], -found[key]["overlap_seconds"]):
                found[key] = item
    pairs = [found[key] for key in sorted(found)]
    unverifiable = [{"record": records[i].id, "split": splits[i], "reason": reason}
                    for i, reason in enumerate(reasons) if reason is not None]
    inconclusive_pairs = sorted(inconclusive - set(found))
    incomplete_ids = {item["record"] for item in incomplete}
    inconclusive_ids = {record_id for pair in inconclusive_pairs for record_id in pair}
    unverified = {item["record"] for item in unverifiable} | incomplete_ids | inconclusive_ids
    compared = len(records) - len(unverified)
    confirmed = {record_id for pair in pairs if pair["evidence"] == EXACT_PCM for record_id in (pair["a"], pair["b"])}
    candidates = {record_id for pair in pairs if pair["evidence"] == ACOUSTIC_CANDIDATE
                  for record_id in (pair["a"], pair["b"])} - confirmed
    return {"pairs": len(pairs), "examples": pairs[:50],
            "exact_pcm_pairs": sum(pair["evidence"] == EXACT_PCM for pair in pairs),
            "unconfirmed_candidate_pairs": sum(pair["evidence"] == ACOUSTIC_CANDIDATE for pair in pairs),
            "records_confirmed_by_pcm": len(confirmed), "records_with_unconfirmed_candidates": len(candidates),
            "records_too_short_to_compare": len(unverifiable),
            "unverifiable_records": unverifiable[:50], "unverifiable_reasons": dict(Counter(item["reason"] for item in unverifiable)),
            "eligible": len(records), "compared": compared, "unverified": len(records) - compared,
            "incomplete_searches": len(incomplete), "incomplete_examples": incomplete[:20],
            "inconclusive_records": len(inconclusive_ids - incomplete_ids - {item["record"] for item in unverifiable}),
            "inconclusive_pairs": [list(pair) for pair in inconclusive_pairs[:20]],
            "alignments_verified": alignments["verified"], "alignment_candidates": alignments["candidates"],
            "complete": not unverifiable and not incomplete and not inconclusive_pairs,
            "max_candidates": max_candidates, "method_limit": CONTENT_METHOD_LIMIT, "evidence_rule": EVIDENCE_RULE,
            "split_basis": SPLIT_BASIS,
            "note": "Perechi de înregistrări din partiții diferite cu o regiune acustică apropiată, cu pozițiile ei în "
                    "ambele înregistrări (secunde de la începutul fiecăreia) și BER. evidence = exact_pcm_copy: hash PCM "
                    "identic (dovadă); unconfirmed_acoustic_candidate: candidat de investigat, nu dovadă de conținut comun."}


def _audio_across_splits(dataset, leak: dict) -> dict:
    """N-5 (L08b): the verdict on the audio of the splits of one corpus — exact PCM (proof) and audio content
    (proved only by an exact PCM copy; acoustic candidates, incomplete and inconclusive searches leave it
    unverified). Persons and source recordings are counted apart in ``leakage`` and are not part of this verdict."""
    records = dataset.records
    by_hash = defaultdict(list)
    for record in records:
        by_hash[record.pcm_hash].append(record)
    copies = [group for group in by_hash.values() if len({_declared_split(record) for record in group}) > 1]
    copied = sorted(record.id for group in copies for record in group)
    moved = [{"record": record.id, "declared": _declared_split(record), "assigned": record.split}
             for record in records if _declared_split(record) != record.split]
    levels = {
        "pcm": _level(len(copied), len(records), len(records), overlaps=len(copied),
                      examples=[{"records": sorted(record.id for record in group),
                                 "splits": sorted({_declared_split(record) for record in group})} for group in copies[:20]]),
        "content": _level(leak["records_confirmed_by_pcm"], leak["eligible"], leak["compared"],
                          candidates=leak["records_with_unconfirmed_candidates"], incomplete=leak["incomplete_searches"],
                          inconclusive=leak["inconclusive_records"],
                          exact_pcm_pairs=leak["exact_pcm_pairs"], unconfirmed_candidate_pairs=leak["unconfirmed_candidate_pairs"],
                          records_with_unconfirmed_candidates=leak["records_with_unconfirmed_candidates"],
                          incomplete_searches=leak["incomplete_searches"],
                          alignments_verified=leak["alignments_verified"], alignment_candidates=leak["alignment_candidates"],
                          max_candidates=leak["max_candidates"]),
    }
    state = _overall(level["state"] for level in levels.values())
    per_split = dict(Counter(_declared_split(record) for record in records))
    population = {"records": len(records), "per_split": per_split,
                  "compared_between": ("fiecare înregistrare cu înregistrările din celelalte partiții declarate"
                                       if len(per_split) > 1 else
                                       "o singură partiție declarată: nu există perechi de înregistrări între partiții")}
    return {"state": state, "levels": levels, "conclusion": _conclusion(state, levels, population),
            "split_basis": SPLIT_BASIS, "records_moved_by_loader": len(moved), "moved_examples": moved[:20],
            "methods": {key: METHODS[key] for key in levels}, "evidence_rule": EVIDENCE_RULE,
            "not_included": "persoane, înregistrări-sursă și grupuri de legături: contoarele din leakage, separat"}


def _pcm_inventory(entry) -> tuple[set | None, str | None]:
    """ST-17: the PCM hashes of a previous corpus, or why they are not known completely."""
    if entry.get("pcm_hashes"):
        return set().union(*map(set, entry["pcm_hashes"].values())), None
    old_records = entry.get("records")
    if old_records and all(item.get("pcm_hash") for item in old_records):
        return {item["pcm_hash"] for item in old_records}, None
    return None, "earlier fingerprint file without PCM hashes"


def _content_comparable(entry) -> str | None:
    """ST-17: why the content fingerprints of a previous corpus cannot be compared with the current ones."""
    old_set = entry.get("content_set")
    if old_set is None:
        return "earlier fingerprint file without content fingerprints"
    parameters = (entry.get("content") or {}).get("parameters")
    if parameters is None:
        return "earlier fingerprint file without fingerprint parameters"
    if parameters != FINGERPRINT_PARAMETERS:
        return "incompatible fingerprint parameters"
    old_records = entry.get("records")
    if old_records is not None and len(old_records) != len(old_set):
        return f"{len(old_set)} content fingerprints for {len(old_records)} records"
    return None


def _previous_use(dataset, content, previous, *, scope, min_frames, max_ber, min_overlap_seconds, max_candidates=50) -> dict:
    if not previous:
        return {"checked": False}
    scope_ids = [index for index, record in enumerate(dataset.records) if scope == "all" or record.split == "test"]
    records = dataset.records
    reasons = content.unverifiable_reasons(min_frames)
    comparisons = []
    for entry in previous:
        old_records = entry.get("records")
        levels = {}
        # exact PCM: needs the complete inventory of the previous corpus
        used_pcm, missing = _pcm_inventory(entry)
        pcm_hits = [records[i].id for i in scope_ids if used_pcm is not None and records[i].pcm_hash in used_pcm]
        levels["pcm"] = _level(len(pcm_hits), len(scope_ids), len(scope_ids) if used_pcm is not None else 0,
                               overlaps=len(pcm_hits), examples=pcm_hits[:20], **({"reason": missing} if missing else {}))
        # audio content (conversions, overlapping cuts)
        problem = _content_comparable(entry)
        if problem is not None:
            levels["content"] = _level(0, len(scope_ids), 0, reason=problem,
                                       **({"previous_parameters": (entry.get("content") or {}).get("parameters"),
                                           "current_parameters": FINGERPRINT_PARAMETERS}
                                          if problem == "incompatible fingerprint parameters" else {}))
        else:
            old_set = entry["content_set"]
            index = FingerprintIndex(old_set)
            hits, confirmed, candidates, incomplete, inconclusive, compared = [], set(), set(), [], [], 0
            alignments = {"verified": 0, "candidates": 0}
            for i in scope_ids:
                if reasons[i] is not None:
                    continue
                codes, strong = content.record(i)
                search = index.search(codes, strong, min_frames=min_frames, max_ber=max_ber, max_candidates=max_candidates)
                alignments["verified"] += search["verified"]
                alignments["candidates"] += search["candidates"]
                for match in search["matches"]:
                    old = old_records[match["record"]] if old_records else {}
                    same_pcm = bool(old.get("pcm_hash")) and old.get("pcm_hash") == records[i].pcm_hash
                    hits.append({"record": records[i].id, "previous_record": old.get("id", match["record"]),
                                 "overlap_seconds": round(match["overlap_seconds"], 4), "ber": round(match["ber"], 4),
                                 "record_seconds": [round(value, 4) for value in match["query_seconds"]],
                                 "previous_seconds": [round(value, 4) for value in match["other_seconds"]],
                                 "same_pcm": same_pcm, "evidence": EXACT_PCM if same_pcm else ACOUSTIC_CANDIDATE})
                    (confirmed if same_pcm else candidates).add(records[i].id)
                if not search["complete"]:
                    incomplete.append({"record": records[i].id, "candidates": search["candidates"],
                                       "verified": search["verified"], "stop_reason": "alignment_budget_reached"})
                elif search["inconclusive"]:
                    inconclusive.append(records[i].id)
                else:
                    compared += 1
            now = [{"record": records[i].id, "reason": reasons[i]} for i in scope_ids if reasons[i] is not None]
            before = [index for index, reason in enumerate(old_set.unverifiable_reasons(min_frames)) if reason is not None]
            candidates -= confirmed
            overlapping = confirmed | candidates
            levels["content"] = _level(len(confirmed), len(scope_ids), compared, previous_complete=not before,
                                       candidates=len(candidates), incomplete=len(incomplete),
                                       inconclusive=len(inconclusive),
                                       overlapping_records=len(overlapping), records_confirmed_by_pcm=len(confirmed),
                                       records_with_unconfirmed_candidates=len(candidates), examples=hits[:20],
                                       alignments_verified=alignments["verified"],
                                       alignment_candidates=alignments["candidates"],
                                       evidence_rule=EVIDENCE_RULE,
                                       records_too_short_now=len(now), unverifiable_now=now[:20],
                                       unverifiable_reasons_now=dict(Counter(item["reason"] for item in now)),
                                       records_too_short_before=len(before),
                                       unverifiable_before=[old_records[i]["id"] if old_records else i for i in before[:20]],
                                       incomplete_searches=len(incomplete), incomplete_examples=incomplete[:20],
                                       inconclusive_records=inconclusive[:20], max_candidates=max_candidates,
                                       min_overlap_seconds=min_overlap_seconds, max_ber=max_ber,
                                       method_limit=CONTENT_METHOD_LIMIT)
        # source recordings
        if old_records is None:
            levels["source_recordings"] = _level(0, len(scope_ids), 0,
                                                 reason="earlier fingerprint file without source identities")
        else:
            used = {ref for item in old_records for ref in item.get("source_refs", [])}
            mine = {i: _source_refs(records[i]) for i in scope_ids}
            hits = [records[i].id for i, refs in mine.items() if used.intersection(refs)]
            missing_now = sum(1 for refs in mine.values() if not refs)
            missing_before = sum(1 for item in old_records if not item.get("source_refs"))
            levels["source_recordings"] = _level(len(hits), len(scope_ids), len(scope_ids) - missing_now,
                                                 previous_complete=missing_before == 0,
                                                 overlaps=len(hits), examples=hits[:20],
                                                 records_without_source_now=missing_now,
                                                 records_without_source_before=missing_before)
        # persons (speech only)
        used_persons = set().union(*map(set, entry.get("persons", {}).values())) if entry.get("persons") else set()
        speech_ids = [i for i in scope_ids if not records[i].background]
        person_hits = sorted({_person(records[i]) for i in speech_ids if _person(records[i]) in used_persons})
        unknown_now = sum(1 for i in speech_ids if not _person(records[i]))
        if old_records is None:
            unknown_before, reason = None, "earlier fingerprint file: persons of unidentified records unknown"
        else:
            unknown_before = sum(1 for item in old_records if not item.get("background") and not item.get("person"))
            reason = None
        levels["persons"] = _level(len(person_hits), len(speech_ids), len(speech_ids) - unknown_now,
                                   previous_complete=unknown_before == 0,
                                   overlapping_persons=len(person_hits), examples=person_hits[:20],
                                   speech_records_without_person_now=unknown_now,
                                   speech_records_without_person_before=unknown_before, **({"reason": reason} if reason else {}))
        overall = _overall(level["state"] for level in levels.values())
        population = {"scope": scope, "records_in_scope": len(scope_ids), "speech_records_in_scope": len(speech_ids),
                      "previous_records": len(old_records) if old_records is not None else None}
        comparisons.append({"previous": entry["path"], "state": overall, "levels": levels,
                            "conclusion": _conclusion(overall, levels, population)})
    overall = _overall(item["state"] for item in comparisons)
    statement = (" ".join(f"{item['previous']}: {item['conclusion']['statement']}" for item in comparisons)
                 if len(comparisons) > 1 else comparisons[0]["conclusion"]["statement"])
    return {"checked": True, "scope": scope, "records_compared": len(scope_ids), "records_in_scope": len(scope_ids),
            "state": overall, "conclusion": statement, "evidence_rule": EVIDENCE_RULE,
            "comparisons": comparisons, "test_independent_of_previous": overall == INDEPENDENT,
            **({"reason": "no records in the comparison scope"} if not scope_ids else {}),
            "note": "INDEPENDENT numai dacă domeniul are înregistrări și fiecare nivel a putut fi verificat pentru fiecare "
                    "înregistrare (eligibile = comparate efectiv); lipsa suprapunerilor între identificatorii cunoscuți "
                    "nu este o dovadă de independență. records_compared este numărul de înregistrări din domeniu; "
                    "comparațiile efective sunt pe niveluri (compared)."}


def _markdown(report: dict) -> str:
    identity, leakage, negatives = report["identity"], report["leakage"], report["negatives"]
    lines = ["# Auditul datasetului (etapa B)", "",
             f"- Înregistrări: {report['dataset']['records']} (vorbire {report['dataset']['speech_records']}, "
             f"negative {report['dataset']['negative_records']}); etichete: {len(report['dataset']['labels'])}.",
             f"- Probleme semnalate la încărcare: {report['dataset']['issues']}.",
             "", "## Identitate și unitatea de analiză", "",
             f"- Unități: {identity['speaker_units']}.", f"- **{identity['statement']}**", ""]
    lines += ["| partiție | fișiere | înregistrări-sursă | persoane | identificatori care nu sunt persoane |", "|---|---|---|---|---|"]
    lines += [f"| {split} | {row['files']} | {row['source_recordings']} | {row['persons']} | {row['speaker_ids_not_persons']} |"
              for split, row in identity["per_split"].items()]
    if "identity_states" in identity:
        lines += ["", f"- Identitate pe rând (regula încărcătorului): {identity['identity_states']}.",
                  "- Conturi / persoane declarate / grupuri de legături pe partiție: "
                  + "; ".join(f"{split} {row['accounts']} / {row['declared_persons']} / {row['speaker_link_groups']}"
                              for split, row in identity["per_split"].items()) + ".",
                  *[f"- Alias ambiguu `{item['alias']}` (conturi {item['accounts']}): {item['records']} înregistrări fără "
                    "identitate, nicio dovadă pentru vreunul dintre conturi." for item in identity["ambiguous_aliases"]],
                  *[f"- Alias univoc `{item['alias']}` → cont `{item['account']}`: {item['records']} înregistrări; "
                    f"legătura din {item['linking_records'][:5]} ({item['basis']})." for item in identity["alias_links"]],
                  f"- {identity['evidence_note']}"]
    lines += ["", "## Scurgeri între partiții", "",
              f"- Conflicte raportate de încărcare: {leakage['split_conflicts_reported_by_loader']}; după repartizarea "
              "încărcătorului (partiții atribuite, nu cele declarate; pentru audio vezi „Audio între partițiile "
              "corpusului”): persoane în mai multe partiții: "
              f"{leakage['persons_in_several_splits']}; surse: {leakage['sources_in_several_splits']}; audio duplicat: "
              f"{leakage['pcm_duplicates_in_several_splits']}; grupuri de legături alias/cont: "
              f"{leakage.get('speaker_link_groups_in_several_splits', 0)}.",
              "", "## Etichete", "",
              f"- Etichete lipsă pe partiții: {report['labels']['missing_in_split']}.",
              f"- Calitate (semnalări, nimic eliminat): {report['quality']['flags']}.",
              "", "## Negative", "",
              f"- Pe partiții: { {split: (row['files'], row['groups']) for split, row in negatives['per_split'].items()} } (fișiere, grupuri).",
              f"- Grupuri care traversează partițiile: {negatives['groups_spanning_splits']}; fără licență: {negatives['without_license']}.",
              f"- Categorii cerute lipsă în descoperire: {negatives['missing_for_discovery']}; în validare: {negatives['missing_for_validation']}.",
              "", "## Audio între partițiile corpusului", "", *_splits_markdown(leakage),
              "", "## Independența față de corpusurile folosite", "", *_previous_markdown(report["previous_use"]), ""]
    return "\n".join(lines)


def _levels_table(rows, first: str = "corpus anterior", header: bool = True) -> list[str]:
    """rows: (corpus, method name, level). The reason column names every cause of an UNVERIFIED state."""
    lines = ([f"| {first} | metodă | stare | eligibile | comparate | neverificate | motiv |", "|---|---|---|---|---|---|---|"]
             if header else [])
    for corpus, name, level in rows:
        why = "; ".join([*level.get("unverified_reasons", []), *([level["reason"]] if level.get("reason") else [])])
        lines.append(f"| {corpus} | {name} | {level['state']} | {level.get('eligible', '')} | "
                     f"{level.get('compared', '')} | {level.get('unverified', '')} | {why} |")
    return lines


def _hit_line(evidence: str, left: str, right: str, overlap, ber) -> str:
    if evidence == EXACT_PCM:
        return f"- Copie PCM exactă (dovadă): {left} ↔ {right} (regiune {overlap} s, BER {ber})."
    return (f"- Candidat acustic neconfirmat (de investigat, nu este dovadă de conținut comun): {left} ↔ {right} "
            f"({overlap} s, BER {ber}).")


def _search_lines(level: dict, examples_key: str = "incomplete_examples") -> list[str]:
    lines = []
    if level.get("incomplete_searches"):
        lines.append(f"- Căutare incompletă (bugetul de {level['max_candidates']} alinieri depășit), înregistrări: "
                     f"{level['incomplete_searches']}; căutarea s-a oprit la buget (alignment_budget_reached); "
                     f"alinieri verificate "
                     f"{level.get('alignments_verified')} din {level.get('alignment_candidates')} candidate; exemple "
                     f"{[(item['record'], item['verified'], item['candidates']) for item in level.get(examples_key, [])[:5]]} "
                     "(înregistrare, verificate, candidate).")
    return lines


def _splits_markdown(leakage: dict) -> list[str]:
    verdict, leak = leakage["audio_across_splits"], leakage["content_overlaps_across_splits"]
    levels = verdict["levels"]
    lines = [f"- **Stare: {verdict['state']}.** {verdict['conclusion']['statement']}", f"- Regula dovezilor: {verdict['evidence_rule']}",
             f"- În afara acestui verdict: {verdict['not_included']}.", ""]
    lines += _levels_table([("acest corpus", LEVEL_NAMES[key], level) for key, level in levels.items()], first="corpus")
    lines += ["", f"- Copii PCM exacte între partiții (înregistrări): {levels['pcm']['overlaps']} "
                  f"{[item['records'] for item in levels['pcm']['examples'][:5]]}.",
              f"- Candidați de suprapunere acustică neconfirmați (perechi / înregistrări): "
              f"{leak['unconfirmed_candidate_pairs']} / {leak['records_with_unconfirmed_candidates']}; perechi "
              f"confirmate prin PCM exact: {leak['exact_pcm_pairs']}; înregistrări comparate {leak['compared']} din "
              f"{leak['eligible']}, neverificate {leak['unverified']}."]
    lines += [_hit_line(pair["evidence"], f"`{pair['a']}` [{pair['a_split']}] {pair['a_seconds']} s",
                        f"`{pair['b']}` [{pair['b_split']}] {pair['b_seconds']} s", pair["overlap_seconds"], pair["ber"])
              for pair in leak["examples"][:20]]
    lines += [f"- Neverificabilă: `{item['record']}` ({item['reason']})." for item in leak.get("unverifiable_records", [])[:20]]
    lines += _search_lines(leak)
    if leak.get("inconclusive_pairs"):
        lines.append(f"- Perechi neconcludente (controlul perechii nu separă regiunea): {leak['inconclusive_pairs'][:5]}.")
    lines.append(f"- Limita metodei: {leak['method_limit']}")
    return lines


def _previous_markdown(previous: dict) -> list[str]:
    if not previous.get("checked"):
        return ["- Nu a fost cerută (`--previous-audit`)."]
    lines = [f"- **Stare: {previous['state']}** (înregistrări în domeniu: {previous['records_in_scope']}, "
             f"domeniu: {previous['scope']}).", f"- Concluzie: {previous['conclusion']}",
             f"- Regula dovezilor: {previous['evidence_rule']}", f"- {previous['note']}"]
    if previous.get("reason"):
        lines.append(f"- Motiv: {previous['reason']}.")
    lines += ["", *_levels_table([])]
    for item in previous["comparisons"]:
        lines += _levels_table([(item["previous"], LEVEL_NAMES[key], item["levels"][key]) for key in LEVEL_NAMES],
                               header=False)
        lines.append(f"| {item['previous']} | total | {item['state']} | | | | |")
    for item in previous["comparisons"]:
        content = item["levels"]["content"]
        for hit in content.get("examples", [])[:20]:
            lines.append(_hit_line(hit.get("evidence", ACOUSTIC_CANDIDATE), f"`{hit['record']}` {hit.get('record_seconds')} s",
                                   f"`{hit['previous_record']}` {hit.get('previous_seconds')} s",
                                   hit["overlap_seconds"], hit["ber"]))
        lines += _search_lines(content)
        if content.get("inconclusive_records"):
            lines.append(f"- Înregistrări neconcludente (controlul perechii nu separă regiunea): "
                         f"{content['inconclusive_records'][:5]}.")
        if content.get("unverifiable_now"):
            lines.append(f"- Neverificabile acum: {content['unverifiable_now'][:5]}.")
        if content.get("method_limit"):
            lines.append(f"- Limita metodei: {content['method_limit']}")
    return lines
