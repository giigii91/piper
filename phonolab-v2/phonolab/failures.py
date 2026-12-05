"""Separation of legitimate mathematical rejections from internal software errors.

A formula may be rejected only for a reason that depends on the formula or on
the evidence: it leaves its numerical domain, is ill-typed or over budget,
produces constant or nonfinite features, or the data cannot support a test.
Those reasons are raised as ``Rejection`` (``FormulaError``,
``ConstantFeatures``, ``InsufficientEvidence``, ``InsufficientData``) or as the
floating-point exceptions listed in ``MATHEMATICAL_ERRORS``.

Every other exception during the evaluation of a formula - including a plain
``ValueError`` such as ``too many values to unpack`` or a broadcasting error,
``KeyError``, ``TypeError``, ``AttributeError``, ``IndexError`` or
``RuntimeError`` - is a software error. It is recorded with the full traceback,
the execution stage and the formula, is never counted as a rejection, can be
re-evaluated after the defect is fixed, and stops the research when the same
defect repeats (``SoftwareErrorMonitor``).
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path
import traceback

import numpy as np


class Rejection(ValueError):
    """A legitimate, formula- or evidence-dependent rejection (subclasses ``ValueError`` for compatibility)."""


class InsufficientData(Rejection):
    """The supplied observations cannot support the requested fit (for example a class without negatives)."""


MATHEMATICAL_ERRORS = (Rejection, FloatingPointError, OverflowError, np.linalg.LinAlgError)
_PACKAGE = str(Path(__file__).resolve().parent)


def is_mathematical(error: BaseException) -> bool:
    return isinstance(error, MATHEMATICAL_ERRORS)


def _frames(error):
    return traceback.extract_tb(error.__traceback__) if error.__traceback__ is not None else []


def fingerprint(error: BaseException) -> str:
    """``Type@file:line`` of the innermost Phonolab frame (the innermost frame if none): one per defect."""
    frames = _frames(error)
    own = [frame for frame in frames if str(Path(frame.filename).resolve()).startswith(_PACKAGE)]
    frame = (own or frames or [None])[-1]
    where = "unknown" if frame is None else f"{Path(frame.filename).name}:{frame.lineno}"
    return f"{type(error).__name__}@{where}"


def software_error_report(error: BaseException, stage: str, candidate: dict | None = None) -> dict:
    from . import __version__

    candidate = candidate or {}
    return {
        "type": f"{type(error).__module__}.{type(error).__qualname__}",
        "message": str(error),
        "stage": stage,
        "fingerprint": fingerprint(error),
        "traceback": "".join(traceback.format_exception(type(error), error, error.__traceback__)),
        "formula": candidate.get("expression"),
        "signature": candidate.get("signature"),
        "finite_index": candidate.get("finite_index"),
        "phonolab_version": __version__,
    }


def record_failure(candidate: dict, error: BaseException, stage: str, monitor: SoftwareErrorMonitor | None = None):
    """Mark ``candidate`` as rejected (mathematical) or as a software error; return the classification.

    ``InsufficientData`` (including ``InsufficientEvidence``) gets the status
    ``insufficient_evidence``.
    ``MemoryError`` is never classified here: callers handle out-of-memory by
    splitting the work.
    """
    if isinstance(error, MemoryError):
        raise error
    if is_mathematical(error):
        status = "insufficient_evidence" if isinstance(error, InsufficientData) else "rejected"
        candidate.update(status=status, error=str(error),
                         rejection={"kind": "mathematical", "type": type(error).__name__, "stage": stage})
        return "mathematical"
    report = software_error_report(error, stage, candidate)
    candidate.update(status="software_error", error=f"{type(error).__name__}: {error}", software_error=report,
                     rejection=None)
    candidate.pop("score", None)
    if monitor is not None:
        monitor.add(report)
    return "software"


class SystematicSoftwareError(RuntimeError):
    """The same internal defect repeated: the research stops instead of rejecting formulas wrongly."""

    def __init__(self, fingerprint, count, report):
        self.fingerprint, self.count, self.report = fingerprint, count, report
        super().__init__(
            f"Defect intern sistematic ({count} formule, {fingerprint}, etapa {report['stage']}): "
            f"{report['type']}: {report['message']}. Cercetarea a fost oprită; formulele afectate au statusul "
            "software_error și pot fi reevaluate după remediere (--retry-software-errors).")


class SoftwareErrorMonitor:
    """Counts software errors per defect fingerprint; ``check`` raises once one reaches ``limit``."""

    def __init__(self, limit: int = 3):
        if limit < 1:
            raise ValueError("software_error_limit must be a positive integer")
        self.limit = limit
        self.counts: Counter = Counter()
        self.first: dict = {}

    def add(self, report: dict) -> None:
        self.counts[report["fingerprint"]] += 1
        self.first.setdefault(report["fingerprint"], report)

    def total(self) -> int:
        return sum(self.counts.values())

    def systematic(self):
        for key, count in self.counts.most_common():
            if count >= self.limit:
                return key, count, self.first[key]
        return None

    def check(self) -> None:
        found = self.systematic()
        if found is not None:
            raise SystematicSoftwareError(*found)

    def to_dict(self) -> dict:
        return {"limit": self.limit, "total": self.total(), "by_fingerprint": dict(self.counts)}
