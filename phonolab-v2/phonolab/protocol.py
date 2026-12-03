"""Speaker/source-disjoint research splits and explicit temporal accounting."""

from collections import defaultdict
from hashlib import sha256

import numpy as np


def observed_classes(records):
    return tuple(sorted({label for record in records for label in record.labels}))


def disjoint_components(records):
    """Collapse all known speaker, source and augmentation identities."""
    records = tuple(records)
    parents = list(range(len(records)))
    seen = {}

    def root(index):
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    for index, record in enumerate(records):
        keys = (
            [("speaker", item) for item in record.speakers]
            + [("source", item) for item in record.sources]
            + [("origin", item) for item in record.origin_ids]
        )
        for key in keys:
            prior = seen.setdefault(key, index)
            parents[root(index)] = root(prior)
    groups = defaultdict(list)
    for index, record in enumerate(records):
        groups[root(index)].append(record)
    return list(groups.values())


def _stable(seed, records):
    names = "\0".join(sorted(record.id for record in records))
    return sha256(f"{seed}\0{names}".encode()).digest()


def split_development(records, classes, seed, *, calibration_fraction=0.34):
    """Allocate whole components. Missing class support never borrows TEST."""
    records = tuple(records)
    groups = sorted(disjoint_components(records), key=lambda group: _stable(seed, group))
    vocabulary = set(classes)
    group_classes = [set(observed_classes(group)) for group in groups]
    if len(groups) < 2 or any(sum(label in cls for cls in group_classes) < 2 for label in vocabulary):
        return (), records
    target = max(1, round(len(groups) * calibration_fraction))
    selected = set()
    covered = set()
    while covered != vocabulary or len(selected) < target:
        eligible = []
        for index, labels in enumerate(group_classes):
            if index in selected:
                continue
            left = set().union(*(cls for number, cls in enumerate(group_classes)
                                 if number not in selected and number != index))
            if vocabulary <= left and len(selected) < len(groups) - 1:
                eligible.append((len(labels & (vocabulary - covered)), -index, index))
        if not eligible:
            break
        _, _, index = max(eligible)
        selected.add(index)
        covered.update(group_classes[index] & vocabulary)
    if covered != vocabulary:
        return (), records
    calibration = tuple(record for index, group in enumerate(groups) if index in selected for record in group)
    assessment = tuple(record for index, group in enumerate(groups) if index not in selected for record in group)
    return calibration, assessment


def summarize_masks(possible, original, valid):
    return {
        "clip_sample_positions": int(possible),
        "requested_math_positions": int(original),
        "fully_real_positions": int(valid),
        "structurally_insufficient_positions": int(original - valid),
        "math_grid_fraction_of_sample_positions": original / possible if possible else 0.0,
        "real_history_fraction_on_math_grid": valid / original if original else 0.0,
    }


def select_valid(array, mask):
    """Works with device arrays without copying coefficients to the host."""
    if hasattr(array, "__cuda_array_interface__"):
        import cupy
        with cupy.cuda.Device(array.device.id):
            return array[cupy.asarray(mask)]
    return np.asarray(array)[mask]
