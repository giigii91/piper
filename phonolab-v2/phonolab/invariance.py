"""Classifier-free verification of the relation a formula discovers.

Before any decision rule is fitted, the formula outputs on TRAIN are examined
directly: are the classes separated, and does that separation survive a change
of speaker and of recording condition? Nothing here is learned except class
centroids, so a positive verdict is a property of the formula, not of a
classifier that could have memorized speakers or conditions.

Statistics (on single-label rows, coordinates standardized on TRAIN):

* ``fisher_ratio`` - between-class over within-class variance;
* ``worst_pair_distance_ratio`` - smallest squared centroid distance over the
  pooled within-class spread of that pair (the weakest pair of classes);
* ``speaker_fraction_of_within_variance`` / ``condition_fraction_of_within_variance``
  - share of the within-class variance explained by speaker (condition)
  centroids inside each class: 0 for a perfectly invariant relation;
* ``leave_one_speaker_out_accuracy`` - nearest class centroid computed without
  the held-out speaker; ``chance`` is the accuracy of predicting the most
  frequent class;
* ``permutation_p_value`` - the same accuracy with class labels permuted
  between whole recordings (19 permutations by default, so the smallest
  attainable value is 0.05). Rows of one recording stay together, which keeps
  their dependence intact.

``verified`` requires the leave-one-speaker-out accuracy to exceed chance and
the permutation p-value to be at most ``alpha``.
"""

from __future__ import annotations

import numpy as np


def _matrix(values):
    values = np.asarray(values)
    flat = values.reshape(len(values), -1)
    if np.iscomplexobj(flat):
        flat = np.concatenate((flat.real, flat.imag), axis=1)
    return flat.astype(np.float64, copy=False)


def _loso_accuracy(values, labels, speakers, classes):
    """Leave-one-speaker-out nearest-centroid accuracy (labels and speakers of any comparable type)."""
    index = {label: code for code, label in enumerate(classes)}
    codes = np.fromiter((index.get(label, -1) for label in labels), dtype=np.int64, count=len(labels))
    _, speaker_codes = np.unique(np.asarray(speakers), return_inverse=True)
    return _loso_codes(values, codes, speaker_codes.reshape(-1), len(classes))


def _loso_codes(values, codes, speaker_codes, class_count):
    """Fused leave-one-speaker-out kernel on integer codes.

    Per held-out speaker, each centroid averages the same rows in the same
    order as before (bit-identical means); all held-out rows are then scored
    against their own speaker's centroids in one pass. Classes absent from the
    remaining speakers are excluded exactly as before (a speaker left with
    fewer than two classes is skipped).
    """
    by_class = [np.flatnonzero(codes == code) for code in range(class_count)]
    speaker_count = int(speaker_codes.max()) + 1 if len(speaker_codes) else 0
    width = values.shape[1]
    centroids = np.full((speaker_count, class_count, width), np.inf)
    usable = np.zeros(speaker_count, dtype=bool)
    for speaker in range(speaker_count):
        present = 0
        for code, rows in enumerate(by_class):
            rest = rows[speaker_codes[rows] != speaker]
            if len(rest):
                centroids[speaker, code] = values[rest].mean(axis=0)
                present += 1
        usable[speaker] = present >= 2
    held = usable[speaker_codes]
    if not held.any():
        return None
    rows = np.flatnonzero(held)
    chosen = centroids[speaker_codes[rows]]
    distances = ((values[rows][:, None, :] - chosen) ** 2).sum(axis=-1)
    # An absent class has an infinite centroid: its distance is inf (or nan for an inf coordinate
    # difference), never the minimum among present classes; mask it explicitly.
    distances[~np.isfinite(chosen).all(axis=-1)] = np.inf
    predicted = distances.argmin(axis=1)
    return int((predicted == codes[rows]).sum()) / len(rows)


def _within_fraction(values, labels, groups, centroids, classes):
    explained, total = 0.0, 0.0
    for index, label in enumerate(classes):
        mask = labels == label
        for group in np.unique(groups[mask]):
            member = mask & (groups == group)
            explained += member.sum() * ((values[member].mean(axis=0) - centroids[index]) ** 2).sum()
        total += ((values[mask] - centroids[index]) ** 2).sum()
    return float(explained / total) if total > 0 else 0.0


def invariance_report(values, labels, speakers, *, conditions=None, records=None, permutations=19, alpha=0.05,
                      max_rows=4096, seed=0):
    """Verify, without a classifier, that formula outputs separate classes across speakers.

    ``labels`` holds one label per row, or None for rows with several labels
    (they are excluded). ``records`` groups rows for the permutation test
    (default: one group per row).
    """
    matrix = _matrix(values)
    labels = np.asarray([("" if label is None else str(label)) for label in labels], dtype=object)
    speakers = np.asarray(speakers, dtype=str)
    keep = (labels != "") & np.isfinite(matrix).all(axis=1)
    conditions = None if conditions is None else np.asarray(conditions, dtype=str)
    records = np.arange(len(matrix)).astype(str) if records is None else np.asarray(records, dtype=str)
    rng = np.random.default_rng(seed)
    if keep.sum() > max_rows:
        # Whole recordings are sampled, so recording-level permutations stay meaningful.
        chosen = rng.permutation(np.unique(records[keep]))
        selected = np.zeros(len(matrix), dtype=bool)
        for record in chosen:
            selected |= keep & (records == record)
            if selected.sum() >= max_rows:
                break
        keep = selected
    matrix, labels, speakers, records = matrix[keep], labels[keep], speakers[keep], records[keep]
    conditions = None if conditions is None else conditions[keep]
    classes = sorted(set(labels.tolist()))
    if len(classes) < 2 or len(np.unique(speakers)) < 2 or len(matrix) < 4:
        return {"status": "insufficient", "rows": int(len(matrix)), "classes": len(classes),
                "speakers": int(len(np.unique(speakers))), "verified": False}
    scale = matrix.std(axis=0)
    varying = scale > 16 * np.finfo(np.float64).eps * np.maximum(np.abs(matrix).max(axis=0), 1e-300)
    if not varying.any():
        return {"status": "constant", "rows": int(len(matrix)), "verified": False}
    standardized = (matrix[:, varying] - matrix[:, varying].mean(axis=0)) / scale[varying]
    centroids = np.stack([standardized[labels == c].mean(axis=0) for c in classes])
    counts = np.asarray([(labels == c).sum() for c in classes])
    spread = np.asarray([((standardized[labels == c] - centroids[i]) ** 2).sum(axis=1).mean()
                         for i, c in enumerate(classes)])
    between = float(np.sum(counts * (centroids ** 2).sum(axis=1)) / counts.sum())
    within = float(np.sum(counts * spread) / counts.sum())
    pairs = []
    for i in range(len(classes)):
        for j in range(i + 1, len(classes)):
            distance = float(((centroids[i] - centroids[j]) ** 2).sum())
            pairs.append((distance / (spread[i] + spread[j] + 1e-300), classes[i], classes[j]))
    worst = min(pairs)
    label_index = {label: code for code, label in enumerate(classes)}
    label_codes = np.fromiter((label_index[label] for label in labels), dtype=np.int64, count=len(labels))
    speaker_codes = np.unique(speakers, return_inverse=True)[1].reshape(-1)
    accuracy = _loso_codes(standardized, label_codes, speaker_codes, len(classes))
    chance = float(counts.max() / counts.sum())
    exceed = 0
    unique_records = np.unique(records)
    record_label = {record: labels[records == record][0] for record in unique_records}
    record_index = {record: index for index, record in enumerate(unique_records)}
    row_record = np.asarray([record_index[record] for record in records])
    record_codes = np.asarray([label_index[record_label[record]] for record in unique_records], dtype=np.int64)
    for _ in range(permutations):
        # Same random stream and permutation as permuting the label objects themselves.
        shuffled = rng.permutation(record_codes)[row_record]
        permuted = _loso_codes(standardized, shuffled, speaker_codes, len(classes))
        if permuted is not None and accuracy is not None and permuted >= accuracy:
            exceed += 1
    p_value = (exceed + 1) / (permutations + 1)
    report = {
        "status": "evaluated", "rows": int(len(matrix)), "classes": len(classes),
        "speakers": int(len(np.unique(speakers))), "coordinates": int(varying.sum()),
        "fisher_ratio": between / max(within, 1e-300),
        "worst_pair": [worst[1], worst[2]], "worst_pair_distance_ratio": worst[0],
        "median_pair_distance_ratio": float(np.median([pair[0] for pair in pairs])),
        "speaker_fraction_of_within_variance": _within_fraction(standardized, labels, speakers, centroids, classes),
        "leave_one_speaker_out_accuracy": accuracy, "chance": chance,
        "permutations": permutations, "permutation_p_value": p_value, "alpha": alpha,
        "permutation_unit": "recording",
    }
    if conditions is not None and len(np.unique(conditions)) > 1:
        report["condition_fraction_of_within_variance"] = _within_fraction(standardized, labels, conditions,
                                                                           centroids, classes)
    report["verified"] = bool(accuracy is not None and accuracy > chance and p_value <= alpha)
    return report
