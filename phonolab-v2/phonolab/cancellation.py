"""Etapa D: căutarea automată a relațiilor care reduc efectul unității și păstrează diferențele dintre foneme.

Base properties come from :func:`phonolab.events.segment_features` (every component without an upper rank,
dynamic pair relations, physically matched cross-resolution correspondences, bands, ...) -- never deleted:
a property dominated by the unit may take part in a relation that cancels it. Candidate relations are the
typed expressions of :mod:`phonolab.grammar` (units, scales and domains checked; no fixed rank or band span;
equivalent expressions removed; uncertainty propagated, rows with a denominator indistinguishable from zero
UNMEASURABLE, relations whose measurement variance reaches their total variance UNMEASURABLE). Fitted
coefficients (``lambda`` of ``log b - lambda log a`` and ``b - lambda a``: the slope of the unit effects of
``b`` on those of ``a``; medians of interactions) use the *discovery* units only.

Scoring (scale-free shares of :mod:`phonolab.decompose`): ``U`` = unit share (``unit_total``: the larger of
the share adjusted for duration / position / context and the share after the label only, so that a unit
effect mediated by the duration -- a speaking-rate factor -- still counts), ``P`` = label share.
``gain = min(U_inputs) - U_relation``, ``retention = P_relation / max(P_inputs)``. A relation whose label
share falls under ``effect_size`` is a **collapse** (a constant-like formula that removes the phonetic
differences together with the unit), never a result.

Protocol against selection bias: the TRAIN units are split once, deterministically by unit id, into
*discovery* and *held-out* units. Relations are generated, fitted (lambda) and ranked on discovery only;
the selected ones are re-estimated on held-out units with bootstrap intervals over units and the
within-unit label test of C3 (Benjamini-Hochberg over the evaluated relations). VALIDATION is never used.
Both in discovery and on held-out units a relation is compared with its inputs on exactly the relation's
own eligible rows (the same observations). Discovery scores are computed on the raw
values *and* on their rank-normal scores: a relation whose reduction or label share exists only on the raw
values (a few extreme values, e.g. a ratio of differences with a denominator near zero) is
``OUTLIER_DRIVEN`` and is not selected. ``REDUCES_UNIT_EFFECT_HELD_OUT`` requires
the upper 95% bound of the relation's unit share to lie below the lower bound of every input's (separate
bootstraps: a conservative non-overlap rule), the within-unit label test to pass BH and its lower bound to
reach ``effect_size``. Every status is exploratory (UNVERIFIED corpus): it is not an accepted invariant.

DSR-32 (L05): :func:`search` and :func:`confirm` (with ``discovery``) refuse overlapping unit sets before anything is
fitted -- a common unit, identical sets or one physical identity component (L01) on both sides
(:func:`check_disjoint`). Discovery scores and fitted coefficients carry the split they were computed on
(:func:`split_provenance`); :func:`confirm` refuses those of unknown origin or of another split, :func:`search`
recomputes them on its own discovery set.
"""

from __future__ import annotations

import hashlib
import math
from collections import Counter, defaultdict
import numpy as np
from scipy.stats import norm, rankdata

from .decompose import EFFECT_SIZE, Design, decompose
from .provenance import valid_fingerprint

#: DSR-23: identities that make two units one physical observation set -- the same source record, the same
#: source PCM or the same segment PCM (an empty or malformed value is no evidence and joins nothing)
IDENTITY_KINDS = ("recording", "source_pcm", "segment_pcm")
SPLIT_RULE = ("units joined by a shared physical identity (same source record, source PCM SHA-256 or segment PCM "
              "SHA-256; empty / malformed values join nothing) form one component; a component is held-out iff "
              "sha256(salt:smallest unit id) < fraction -- a single unit keeps sha256(salt:unit), the former rule")


class SplitIdentityError(ValueError):
    """A discovery / held-out split that separates one physical identity component."""


def _held(salt: str, key: str, fraction: float) -> bool:
    return int(hashlib.sha256(f"{salt}:{key}".encode()).hexdigest()[:8], 16) / 0xFFFFFFFF < fraction


def identity_components(units, *, recording=None, source_pcm=None, segment_pcm=None) -> tuple[list, dict]:
    """DSR-23: connected components of the units under the physical identities of their rows (union-find, order
    independent). Returns ``(components, evidence)``: ``components`` the sorted unit lists, ``evidence`` per
    component (its smallest unit) the identity kinds that joined it, plus the missing / malformed counts and the
    rows without any PCM identity (kept in the analysis, reported as unverified)."""
    units = np.asarray(units).astype(str)
    parent: dict = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for unit in units.tolist():
        find(("unit", unit))
    members: dict = defaultdict(set)
    missing, invalid = Counter(), Counter()
    verified = np.zeros(len(units), dtype=bool)
    for kind, values in (("recording", recording), ("source_pcm", source_pcm), ("segment_pcm", segment_pcm)):
        if values is None:
            continue
        values = np.asarray(values).astype(str)
        if len(values) != len(units):
            raise ValueError(f"{kind}: {len(values)} values for {len(units)} rows")
        for row, (unit, value) in enumerate(zip(units.tolist(), values.tolist())):
            if not value:
                missing[kind] += 1
                continue
            if kind != "recording" and not valid_fingerprint(value):
                invalid[kind] += 1
                continue
            if kind != "recording":
                verified[row] = True
            members[(kind, value)].add(unit)
            a, b = find(("unit", unit)), find((kind, value))
            if a != b:
                parent[max(a, b)] = min(a, b)
    groups: dict = defaultdict(set)
    for unit in set(units.tolist()):
        groups[find(("unit", unit))].add(unit)
    components = sorted(sorted(group) for group in groups.values())
    root_of = {unit: component[0] for component in components for unit in component}
    joined: dict = defaultdict(set)
    for (kind, _), shared in members.items():
        if len(shared) > 1:
            joined[root_of[next(iter(shared))]].add(kind)
    return components, {"joined_by": {key: sorted(kinds) for key, kinds in joined.items()},
                        "missing_values": {kind: int(missing[kind]) for kind in IDENTITY_KINDS},
                        "invalid_values": {kind: int(invalid[kind]) for kind in IDENTITY_KINDS},
                        "rows_without_pcm_identity": int((~verified).sum())
                        if source_pcm is not None or segment_pcm is not None else int(len(units))}


def identity_split(units, *, recording=None, source_pcm=None, segment_pcm=None, held_out_fraction: float = 1 / 3,
                   salt: str = "stage-d") -> tuple[set, set, dict]:
    """Deterministic discovery / held-out split of the units (DSR-23, :data:`SPLIT_RULE`): every unit of one
    physical identity component on one side, independent of the row order and of any result. Returns
    ``(discovery, held_out, audit)``; the audit lists the joined components, those the former name-only rule
    would have separated, the identity values missing / malformed and the rows without PCM identity."""
    units = np.asarray(units).astype(str)
    components, evidence = identity_components(units, recording=recording, source_pcm=source_pcm,
                                               segment_pcm=segment_pcm)
    discovery, held = set(), set()
    merged = []
    for component in components:
        side = _held(salt, component[0], held_out_fraction)
        (held if side else discovery).update(component)
        if len(component) > 1:
            by_name = {_held(salt, unit, held_out_fraction) for unit in component}
            merged.append({"units": component, "by": evidence["joined_by"].get(component[0], []),
                           "held_out": bool(side), "separated_by_name_rule": len(by_name) > 1})
    overlap = _component_overlap(components, discovery, held)
    if overlap:
        raise SplitIdentityError(f"split overlap on physical identity components {overlap[:5]}")
    return discovery, held, {
        "rule": SPLIT_RULE, "held_out_fraction": held_out_fraction, "salt": salt, "units": len(set(units.tolist())),
        "components": len(components), "components_merged": len(merged), "merged": merged,
        "pairs_separated_by_name_rule": sum(1 for m in merged if m["separated_by_name_rule"]),
        "overlap_after_split": len(overlap), "missing_values": evidence["missing_values"],
        "invalid_values": evidence["invalid_values"], "rows_without_pcm_identity": evidence["rows_without_pcm_identity"]}


def _component_overlap(components: list, discovery: set, held: set) -> list:
    return [component for component in components
            if any(u in discovery for u in component) and any(u in held for u in component)]


def split_design(design: Design, held_out_fraction: float = 1 / 3, salt: str = "stage-d") -> tuple[set, set, dict]:
    """:func:`identity_split` on the rows of ``design`` (units, source records, source and segment PCM)."""
    return identity_split(design.unit, recording=design.recording, source_pcm=design.source_pcm,
                          segment_pcm=design.segment_pcm, held_out_fraction=held_out_fraction, salt=salt)


def check_split(design: Design, discovery, held_out) -> dict:
    """L01 / DSR-23 guard of a split given from outside: refuses (:class:`SplitIdentityError`) a split that puts
    units of one physical identity component -- or one unit -- on both sides. The DSR-32 guard of the public
    APIs (unit names of both sets, identical sets) is :func:`check_disjoint`, which applies this check too."""
    components, _ = identity_components(design.unit, recording=design.recording, source_pcm=design.source_pcm,
                                        segment_pcm=design.segment_pcm)
    overlap = _component_overlap(components, set(discovery), set(held_out))
    if overlap:
        raise SplitIdentityError(f"the given split separates {len(overlap)} physical identity component(s) "
                                 f"(same source record / source PCM / segment PCM), e.g. {overlap[0]}")
    return {"components": len(components), "checked": "physical identity components (L01 / DSR-23)"}


class ScoreProvenanceError(ValueError):
    """DSR-32: discovery scores / fitted coefficients whose split is unknown or not the split being confirmed."""


#: DSR-32: the guard every public input receiving both unit sets applies before any fitting or estimation
DISJOINT_RULE = ("discovery and held-out unit sets must be disjoint: no unit name in both (identical sets included) and "
                 "no physical identity component -- same source record, source PCM or segment PCM SHA-256 (L01 / "
                 "DSR-23) -- with units on both sides; checked before any coefficient is fitted or estimated")
#: DSR-32: what a score / coefficient carries to be reused; ``discovery_digest`` covers the discovery units present
#: in the design (every unit whose rows could enter the fit or the discovery scores)
SCORE_PROVENANCE_RULE = ("a discovery score or fitted coefficient carries split_provenance = sha256 of the sorted discovery "
                         "units present in the design; it is reused only for the same discovery set (whose units are "
                         "then disjoint from the held-out ones by the guard); unknown or another split -> refused "
                         "by confirm, recomputed by search")
#: keys whose value was computed from the discovery rows: an item carrying one of them needs a split provenance
#: (a bare relation definition -- name, op, inputs, family, a declared path -- needs none)
SCORE_DATA_KEYS = ("lambda", "lambda_se", "lambda_fitted", "medians", "medians_se", "rows", "units",
                   "units_two_labels", "stability", "acoustic_class", "fingerprint", "unit_share", "label_share",
                   "inputs_unit_share", "inputs_label_share", "gain", "retention", "rank_unit_share", "rank_label_share",
                   "rank_gain", "extremes", "phi", "inputs_phi", "split_provenance")
#: every key :func:`discover` (and the annotations of stage D after it) adds to a relation definition
SCORE_KEYS = SCORE_DATA_KEYS + ("status", "reason", "path", "rank_status", "status_before_equivalence",
                                "equivalent_to", "phase_classes", "phase_rank", "phase_compensated",
                                "status_before_sensitivity", "held_out_untestable")


def check_disjoint(design: Design, discovery, held_out, *, where: str = "split") -> dict:
    """DSR-32 guard (:data:`DISJOINT_RULE`): refuses (:class:`SplitIdentityError`) unit sets sharing a unit name --
    one common unit or identical sets -- and sets whose units of one physical identity component lie on both sides
    (renamed copies of one record, :func:`check_split`). Pure set / identity check: nothing is fitted or
    estimated before it. Returns the audit of the check."""
    disc = {str(u) for u in discovery}
    held = {str(u) for u in held_out}
    common = sorted(disc & held)
    if common:
        kind = "identical unit sets" if disc == held else f"{len(common)} unit(s) in both sets"
        raise SplitIdentityError(f"{where}: discovery / held-out overlap -- {kind}, e.g. {common[:5]}")
    try:
        audit = check_split(design, disc, held)
    except SplitIdentityError as error:
        raise SplitIdentityError(f"{where}: {error}") from error
    present = set(np.asarray(design.unit).astype(str).tolist())
    return {"rule": DISJOINT_RULE, "where": where, "discovery_units": len(disc & present),
            "held_out_units": len(held & present), "components": audit["components"],
            "identities_checked": [kind for kind, values in (("recording", design.recording),
                                                             ("source_pcm", design.source_pcm),
                                                             ("segment_pcm", design.segment_pcm))
                                   if values is not None and any(str(v) for v in np.asarray(values).tolist())]}


def split_provenance(design: Design, discovery) -> dict:
    """DSR-32: the split record of scores fitted on ``discovery`` (:data:`SCORE_PROVENANCE_RULE`)."""
    present = set(np.asarray(design.unit).astype(str).tolist())
    units = sorted({str(u) for u in discovery} & present)
    digest = hashlib.sha256("\n".join(units).encode()).hexdigest()[:32]
    return {"rule": "discovery-units-sha256/v1", "discovery_digest": digest, "discovery_units": len(units)}


def score_needs_provenance(item: dict) -> bool:
    """Whether ``item`` carries a value computed from discovery rows (:data:`SCORE_DATA_KEYS`)."""
    return any(item.get(key) is not None for key in SCORE_DATA_KEYS)


def provenance_problem(item: dict, expected: dict | None) -> str | None:
    """Why ``item`` cannot be reused against the split record ``expected`` (``None``: it can). A bare relation
    definition needs no provenance; a scored / fitted one without provenance is of unknown origin."""
    if not score_needs_provenance(item):
        return None
    found = item.get("split_provenance")
    if not isinstance(found, dict) or not found.get("discovery_digest"):
        return "UNKNOWN_ORIGIN"
    if expected is None:
        return "SPLIT_NOT_GIVEN"
    if found.get("rule") != expected["rule"] or found.get("discovery_digest") != expected["discovery_digest"]:
        return "OTHER_SPLIT"
    return None


def relation_definition(item: dict) -> dict:
    """The relation definition of a scored item (every key :func:`discover` and stage D add removed)."""
    return {key: value for key, value in item.items() if key not in SCORE_KEYS}


def split_units(units, held_out_fraction: float = 1 / 3, salt: str = "stage-d") -> tuple[set, set]:
    """Deterministic split of unit ids (hash), independent of their order and of any result. Units only: without
    the physical identities of the rows -- stage D splits with :func:`split_design` (DSR-23)."""
    discovery, held, _ = identity_split(units, held_out_fraction=held_out_fraction, salt=salt)
    return discovery, held


from .grammar import (acoustic_class, ambiguity, evaluate as _evaluate_typed, evaluate_fitted,  # noqa: E402
                      extreme_audit, fingerprint, generate, stability)


def evaluate(relation: dict, columns: dict, duration: np.ndarray, lam: float | None = None, **kwargs):
    """Values and PRESENT mask of one relation (see :func:`phonolab.grammar.evaluate`). D11: a relation that
    carries fitted coefficients is evaluated with all of them and their SEs (the stored ones; another value is
    refused by :func:`phonolab.grammar.evaluate`, never a silent change of the formula)."""
    if lam is None and relation.get("lambda") is not None:
        lam = relation["lambda"]
    if "medians" not in kwargs and relation.get("medians") is not None:
        kwargs["medians"] = relation["medians"]
    # D9: the standard errors of the fitted coefficients travel with the relation
    if "lam_se" not in kwargs and relation.get("lambda_se") is not None:
        kwargs["lam_se"] = relation["lambda_se"]
    if "medians_se" not in kwargs and relation.get("medians_se") is not None:
        kwargs["medians_se"] = relation["medians_se"]
    return _evaluate_typed(relation, columns, duration, lam, **kwargs)


def cancelled_inputs(relation: dict) -> list[str]:
    """Inputs whose unit effect the relation is meant to cancel (denominators of rates are context; D8: the
    onsets that only place an indexed event on the time axis are context too)."""
    if relation.get("cancelled"):
        return list(relation["cancelled"])
    if relation["op"] == "relrate":
        return relation["inputs"][0::2]
    if relation["op"] == "ratio":
        return relation["inputs"][1:]
    return list(relation["inputs"])


def _unit_effects(y: np.ndarray, present: np.ndarray, design: Design) -> dict:
    """Unit effects of ``y`` after the label effect (least squares, unit + label dummies)."""
    rows = np.flatnonzero(present)
    if len(rows) < 5:
        return {}
    units, ui = np.unique(design.unit[rows], return_inverse=True)
    labels, li = np.unique(design.label[rows], return_inverse=True)
    X = np.zeros((len(rows), len(units) + len(labels) - 1))
    X[np.arange(len(rows)), ui] = 1
    if len(labels) > 1:
        mask = li > 0
        X[np.flatnonzero(mask), len(units) + li[mask] - 1] = 1
    coef = np.linalg.lstsq(X, y[rows], rcond=None)[0]
    return dict(zip(units.tolist(), coef[:len(units)]))


def fit_lambda(columns: dict, relation: dict, design: Design, mask: np.ndarray | None = None) -> float:
    """Slope of the unit effects of ``log b`` on those of ``log a`` (``power``) or of ``b`` on ``a``
    (``lin``), rows in ``mask`` only (discovery units)."""
    return fit_lambda_se(columns, relation, design, mask)[0]


def fit_lambda_se(columns: dict, relation: dict, design: Design, mask: np.ndarray | None = None) -> tuple[float, float, bool]:
    """(lambda, its standard error, fitted) -- D9. The slope is a least-squares fit over the units (independent
    sampling units), so its standard error is the OLS one, ``sqrt(sum r^2 / (n - 2) / sum (x - mean x)^2)``.
    With fewer than 5 common units or no spread of ``a`` the coefficient is not estimated: lambda = 1
    (the fixed ``logratio`` / ``diff``), exact, ``fitted`` False."""
    a, b = relation["inputs"]
    linear = relation["op"] == "lin"
    with np.errstate(invalid="ignore"):
        present = columns[a][1] & columns[b][1] & np.isfinite(columns[a][0]) & np.isfinite(columns[b][0])
        if not linear:
            present = present & (columns[a][0] > 0) & (columns[b][0] > 0)
    if mask is not None:
        present = present & mask
    transform = (lambda x: x) if linear else np.log  # noqa: E731
    ua = _unit_effects(transform(np.where(present, columns[a][0], 1.0)), present, design)
    ub = _unit_effects(transform(np.where(present, columns[b][0], 1.0)), present, design)
    common = sorted(set(ua) & set(ub))
    if len(common) < 5:
        return 1.0, 0.0, False
    xa, xb = np.array([ua[u] for u in common]), np.array([ub[u] for u in common])
    va = np.var(xa)
    if not va > 0:
        return 1.0, 0.0, False
    lam = float(np.cov(xa, xb, bias=True)[0, 1] / va)
    resid = (xb - xb.mean()) - lam * (xa - xa.mean())
    se = math.sqrt(float(resid @ resid) / (len(common) - 2) / float(np.sum((xa - xa.mean()) ** 2)))
    return lam, se, True


def median_se(values: np.ndarray, units: np.ndarray) -> float:
    """Distribution-free standard error of a sample median with clustered rows (D9): the order-statistic
    interval of the median, ``x_(N/2 -+ 1.96 sqrt(N deff) / 2)``, with the design effect of the clusters
    ``deff = sum_units (sum_i psi_i)^2 / (N / 4)`` (``psi_i = 1/2 - 1[x_i <= median]``, the influence of a
    row on the median's rank), half its width over 1.96. No density estimate, no bandwidth. NaN with fewer
    than 5 rows or when the interval leaves the sample (not determinable)."""
    values = np.asarray(values, dtype=float)
    n = len(values)
    if n < 5:
        return math.nan
    order = np.sort(values)
    m = float(np.median(values))
    psi = 0.5 - (values <= m)
    _, inverse = np.unique(np.asarray(units).astype(str), return_inverse=True)
    sums = np.bincount(inverse, weights=psi)
    # never below the independent-rows value: a design effect < 1 would claim more precision than the rows
    deff = max(float(np.sum(sums ** 2)) / (n / 4), 1.0)
    half = 1.96 * math.sqrt(n * deff) / 2
    lo, hi = int(math.floor(n / 2 - half)), int(math.ceil(n / 2 + half))
    if lo < 0 or hi > n - 1:
        return math.nan
    return float(order[hi] - order[lo]) / (2 * 1.96)


def _shares(result: dict) -> tuple[float, float]:
    if result.get("status") != "ESTIMATED":
        return math.nan, math.nan
    return result["unit_total"], (result["blocks"].get("label", {}).get("omega2") or 0.0)


def rank_normal(values: np.ndarray, rows: np.ndarray) -> np.ndarray:
    """Rank-based inverse normal scores of ``values[rows]`` (Blom); other entries NaN. Insensitive to the
    heavy tails a ratio of differences produces when its denominator nears zero."""
    out = np.full(len(values), np.nan)
    idx = np.flatnonzero(rows)
    if len(idx):
        ranks = rankdata(values[idx])
        out[idx] = norm.ppf((ranks - 0.375) / (len(idx) + 0.25))
    return out


def _both(values, present, design, mask, mode, min_units, cache):
    """(unit, label) shares on the raw values and on their rank-normal scores (rows ``present & mask``)."""
    rows = present & mask
    raw = _shares(decompose(values, rows, design, mode=mode, min_units=min_units, cache=cache))
    ranked = _shares(decompose(rank_normal(values, rows), rows, design, mode=mode, min_units=min_units, cache=cache))
    return raw, ranked


def fit_coefficients(relation: dict, columns: dict, design: Design, mask: np.ndarray) -> dict:
    """Coefficients of a relation fitted on the rows in ``mask`` (discovery units only)."""
    out = {"lambda": None, "medians": None, "lambda_se": None, "medians_se": None}
    if relation["op"] in ("power", "lin"):
        out["lambda"], out["lambda_se"], out["lambda_fitted"] = fit_lambda_se(columns, relation, design, mask)
    elif relation["op"] == "interaction":
        medians, ses = [], []
        for name in relation["inputs"]:
            values, present = columns[name]
            take = present & mask & np.isfinite(values)
            medians.append(float(np.median(values[take])) if take.any() else 0.0)
            # D9: the sampling error of the fitted median (clustered by unit); NaN = undetermined
            ses.append(median_se(values[take], design.unit[take]) if take.any() else math.nan)
        out["medians"], out["medians_se"] = medians, ses
    return out


def discover(columns: dict, design: Design, relations: list[dict], *, discovery: set, mode: str = "source_recording",
             effect_size: float = EFFECT_SIZE, min_units: int = 12, progress=None) -> list[dict]:
    """Point scores of every relation on the discovery units only (no interval: ranking, not inference).

    The relation and its inputs are decomposed on exactly the relation's eligible discovery rows, on the raw
    values and on their rank-normal scores; a relation is a CANDIDATE only if it reduces the unit share and
    keeps the label share on both (``OUTLIER_DRIVEN`` / ``RANK_ONLY`` otherwise, with the extreme audit).
    A relation whose propagated measurement variance reaches its total variance is ``UNMEASURABLE``."""
    in_disc = np.isin(design.unit, list(discovery))
    # DSR-32: every score / coefficient below is fitted on these discovery units; the record travels with it
    provenance = split_provenance(design, discovery)
    cache: dict = {}

    def judge(u_r, p_r, u_in, p_in):
        gain = min(u_in) - u_r
        status = "COLLAPSE" if p_r < effect_size else "CANDIDATE" if gain > 0 else "NO_REDUCTION"
        return gain, status

    scored = []
    for index, relation in enumerate(relations):
        coefficients = fit_coefficients(relation, columns, design, in_disc)
        lam = coefficients["lambda"]
        values, present, extra = evaluate(relation, columns, design.duration, lam, medians=coefficients["medians"],
                                          lam_se=coefficients["lambda_se"], medians_se=coefficients["medians_se"],
                                          with_uncertainty=True)
        rows = present & in_disc
        chosen = values[rows]
        units_rows = design.unit[rows]
        labels_rows = np.asarray(design.label)[rows]
        per_unit = {}
        for u, lab in zip(units_rows.tolist(), labels_rows.tolist()):
            per_unit.setdefault(u, set()).add(lab)
        base = {**relation, **coefficients, "rows": int(len(chosen)), "units": len(per_unit),
                "units_two_labels": sum(1 for labs in per_unit.values() if len(labs) >= 2),
                "split_provenance": dict(provenance)}
        numeric = stability(values, present, extra, in_disc)
        base["stability"] = numeric
        # D9: acoustically reliable vs exploratory (uncertainty unknown) kept apart from here on
        base["acoustic_class"] = acoustic_class(numeric)
        base["fingerprint"] = fingerprint(values, rows)
        if len(chosen) and np.ptp(chosen) <= 1e-12 * max(1.0, float(np.max(np.abs(chosen)))):
            scored.append({**base, "status": "CONSTANT"})
            continue
        if numeric.get("status") == "UNMEASURABLE":
            scored.append({**base, "status": "UNMEASURABLE", "reason": "measurement variance >= total variance"})
            continue
        (u_r, p_r), (ur_r, pr_r) = _both(values, present, design, in_disc, mode, min_units, cache)
        names_in = cancelled_inputs(relation)
        inputs = [_both(columns[name][0], present, design, in_disc, mode, min_units, cache) for name in names_in]
        # an input whose estimate failed is never dropped (a relation must not pass by losing a comparison)
        failed = [name for name, (raw, ranked) in zip(names_in, inputs)
                  if not (math.isfinite(raw[0]) and math.isfinite(ranked[0]))]
        if not math.isfinite(u_r) or not math.isfinite(ur_r) or failed or not inputs:
            scored.append({**base, "status": "INSUFFICIENT",
                           "reason": "relation not estimable" if not (math.isfinite(u_r) and math.isfinite(ur_r))
                           else f"inputs not estimable on the relation's rows: {failed}" if failed else "no input"})
            continue
        u_in = [raw[0] for raw, _ in inputs]
        p_in = [raw[1] for raw, _ in inputs]
        ur_in = [ranked[0] for _, ranked in inputs]
        pr_in = [ranked[1] for _, ranked in inputs]
        gain, status = judge(u_r, p_r, u_in, p_in)
        gain_rank, status_rank = judge(ur_r, pr_r, ur_in, pr_in)
        reason = None
        phi = lambda u, p: u / (u + p) if u + p > 0 else math.nan  # noqa: E731
        phi_r, phi_in = phi(u_r, p_r), [phi(u, p) for u, p in zip(u_in, p_in)]
        phi_rank, phi_rank_in = phi(ur_r, pr_r), [phi(u, p) for u, p in zip(ur_in, pr_in)]
        phi_falls = (math.isfinite(phi_r) and all(math.isfinite(x) and phi_r < x for x in phi_in)
                     and math.isfinite(phi_rank) and all(math.isfinite(x) and phi_rank < x for x in phi_rank_in))
        if status == "CANDIDATE" and status_rank == "CANDIDATE" and not phi_falls:
            # requirement 23: U fell but the unit's part of the systematic variance did not (residual inflation)
            status, reason = "RESIDUAL_ONLY", "unit share reduced without a fall of phi = U / (U + P) (raw and rank)"
        elif status == "CANDIDATE" and status_rank != "CANDIDATE":
            status, reason = "OUTLIER_DRIVEN", "reduction / label share present on the raw values only"
        elif status != "CANDIDATE" and status_rank == "CANDIDATE":
            status, reason = "RANK_ONLY", "reduction / label share present on the rank-normal scores only"
        audit = extreme_audit(values, present, extra, in_disc, ambiguity(relation, columns))
        retention = p_r / max(p_in) if p_in and max(p_in) > 0 else math.nan
        # discovery path (requirement 24): gain > 0 is not required of a natively stable relation
        native = (u_r < effect_size and p_r >= effect_size and ur_r < effect_size and pr_r >= effect_size)
        path = "CANCELLATION" if status == "CANDIDATE" else "NATIVE_STABILITY" if native else None
        scored.append({**base, "path": path, "unit_share": u_r, "label_share": p_r, "inputs_unit_share": u_in,
                       "inputs_label_share": p_in, "gain": gain, "retention": retention, "status": status,
                       "reason": reason, "rank_unit_share": ur_r, "rank_label_share": pr_r, "rank_gain": gain_rank,
                       "rank_status": status_rank, "extremes": audit, "phi": phi_r, "inputs_phi": phi_in})
        if progress and index % 200 == 0:
            progress(index, len(relations))
    return scored


def testable_on_held_out(item: dict, held_fraction: float | None, min_units: int) -> bool:
    """Whether a relation can be tested on the held-out units at all, judged from discovery only: its
    discovery unit counts scaled by ``held_fraction`` (held-out units / discovery units) must reach
    ``min_units`` both for the paired bootstrap (units with the relation) and for the within-unit label
    test (units with >= 2 labels on the relation's rows). No held-out value is looked at."""
    if held_fraction is None:
        return True
    return (item.get("units", 0) * held_fraction >= min_units
            and item.get("units_two_labels", 0) * held_fraction >= min_units)


def select(scored: list[dict], top: int, native_share: float = 0.25, *, held_fraction: float | None = None,
           min_units: int = 12) -> list[dict]:
    """Best discovery relations by label share minus unit share (raw and rank), per path: CANCELLATION
    candidates and, for a share ``native_share`` of ``top``, NATIVE_STABILITY relations (no reduction needed).

    With ``held_fraction``, a relation whose discovery coverage predicts fewer than ``min_units`` held-out
    units (:func:`testable_on_held_out`) is not given a held-out slot: it is flagged ``held_out_untestable``
    (kept in the discovery ledger with its scores; untestable here is not evidence against it)."""
    for s in scored:
        if s["status"] == "CANDIDATE" or s.get("path") == "NATIVE_STABILITY":
            s["held_out_untestable"] = not testable_on_held_out(s, held_fraction, min_units)
    ok = lambda s: not s.get("held_out_untestable")  # noqa: E731
    # D9: acoustically reliable relations first, exploratory ones (uncertainty unknown) only after them in
    # each path -- an exploratory relation never takes the slot of a reliable one; each keeps its class
    reliable = lambda s: 0 if s.get("acoustic_class") == "ACOUSTICALLY_RELIABLE" else 1  # noqa: E731
    # D10: then by the phase sensitivity class of the worst phase input (``phase_rank``; 0 without phase input):
    # channel / noise / reverberation / resolution / measurability-limited relations after the invariant ones
    key = lambda s: (reliable(s), int(s.get("phase_rank") or 0),  # noqa: E731
                     -min(s["label_share"] - s["unit_share"], s["rank_label_share"] - s["rank_unit_share"]), s["name"])
    cancel = sorted((s for s in scored if s["status"] == "CANDIDATE" and ok(s)), key=key)
    native = sorted((s for s in scored if s.get("path") == "NATIVE_STABILITY" and s["status"] != "CANDIDATE"
                     and s["status"] not in ("EQUIVALENT",) and ok(s)), key=key)
    n_native = min(len(native), int(round(top * native_share)))
    return cancel[:top - n_native] + native[:n_native]


def search(columns: dict, design: Design, relations: list[dict], *, discovery: set, held_out: set,
           mode: str = "source_recording", top: int = 40, effect_size: float = EFFECT_SIZE, bootstrap: int = 200,
           test_bootstrap: int = 999, min_units: int = 12, rng: np.random.Generator | None = None,
           progress=None, scored: list[dict] | None = None) -> dict:
    """Discovery ranking (or the given ``scored``) and held-out confirmation (see the module docstring).

    DSR-32: the two unit sets are checked first (:func:`check_disjoint`: a common unit, identical sets or one
    physical identity component on both sides are refused before anything is fitted). A given ``scored`` item is
    reused only when its ``split_provenance`` is this discovery set; one of unknown origin or of another split is
    recomputed on this discovery set (reported in ``score_provenance``), never confirmed as it was."""
    guard = check_disjoint(design, discovery, held_out, where="search")
    expected = split_provenance(design, discovery)
    reuse = {"rule": SCORE_PROVENANCE_RULE, "split": expected, "given": scored is not None, "reused": 0,
             "recomputed": 0, "recomputed_by_reason": {}}
    if scored is None:
        scored = discover(columns, design, relations, discovery=discovery, mode=mode, effect_size=effect_size,
                          min_units=min_units, progress=progress)
    else:
        problems = [provenance_problem(item, expected) if score_needs_provenance(item) else "NOT_SCORED"
                    for item in scored]
        stale = [i for i, problem in enumerate(problems) if problem is not None]
        if stale:
            fresh = discover(columns, design, [relation_definition(scored[i]) for i in stale], discovery=discovery,
                             mode=mode, effect_size=effect_size, min_units=min_units, progress=progress)
            scored = list(scored)
            for i, item in zip(stale, fresh):
                scored[i] = item
        reuse.update(reused=len(scored) - len(stale), recomputed=len(stale),
                     recomputed_by_reason=dict(Counter(problems[i] for i in stale)))
    selected = select(scored, top, held_fraction=len(held_out) / max(len(discovery), 1), min_units=min_units)
    out = confirm(columns, design, selected, held_out=held_out, mode=mode, effect_size=effect_size, bootstrap=bootstrap,
                  test_bootstrap=test_bootstrap, min_units=min_units, rng=rng, discovery=discovery)
    out["split_guard"] = guard
    out["score_provenance"] = reuse
    out["summary"].update({"relations": len(relations), "discovery_units": len(discovery),
                           "by_status_discovery": {s: sum(1 for x in scored if x["status"] == s)
                                                   for s in sorted({x["status"] for x in scored})}})
    out["discovery"] = scored
    return out


def confirm(columns: dict, design: Design, selected: list[dict], *, held_out: set, mode: str = "source_recording",
            effect_size: float = EFFECT_SIZE, bootstrap: int = 200, test_bootstrap: int = 999, min_units: int = 12,
            rng: np.random.Generator | None = None, independence: str = "INDEPENDENT", alpha: float = 0.05,
            discovery: set | None = None) -> dict:
    """Re-estimation of the selected relations on the held-out units (requirements 21-23, 32).

    Every relation and its inputs: paired unit bootstrap + jackknife on exactly the same rows, raw and
    rank-normal (:func:`phonolab.inference.paired_unit_bootstrap`); the within-unit label test of C3 on the
    same rows. A missing interval or a failed input estimate gives ``INSUFFICIENT_EVIDENCE`` (never a point
    estimate in its place, never a dropped input). The confirmation hypothesis is the intersection of: the
    reduction against every input (raw and rank), the fall of ``phi`` (no artificial reduction), the
    within-unit label dependence; its p-value is the maximum of the component p-values (intersection-union
    test), Benjamini-Hochberg over the evaluated relations; the label effect's lower bound must reach
    ``effect_size``. NATIVE_STABILITY relations are confirmed by their own intervals (unit share upper bound
    below ``effect_size``, label test passed) -- no reduction is required of them.

    DSR-32, before any evaluation: with ``discovery`` the two sets pass :func:`check_disjoint`; a selected item
    carrying a discovery score or fitted coefficient (:data:`SCORE_DATA_KEYS`) must carry the split provenance
    of ``discovery`` (:func:`provenance_problem`) -- unknown origin, another split or no ``discovery`` given
    raise :class:`ScoreProvenanceError`. A bare relation definition (nothing fitted) needs no provenance."""
    from .inference import paired_unit_bootstrap, reduction_type, bh

    guard = None if discovery is None else check_disjoint(design, discovery, held_out, where="confirm")
    expected = None if discovery is None else split_provenance(design, discovery)
    refused = [(item.get("name"), problem) for item in selected
               for problem in [provenance_problem(item, expected)] if problem is not None]
    if refused:
        found = Counter(problem for _, problem in refused)
        raise ScoreProvenanceError(
            f"confirm: {len(refused)} selected relation(s) carry discovery scores / coefficients that cannot be traced "
            f"to the discovery set of this split ({dict(found)}; UNKNOWN_ORIGIN = no split provenance, OTHER_SPLIT = "
            f"fitted on another discovery set, SPLIT_NOT_GIVEN = discovery not given), e.g. {refused[:3]}")
    rng = rng or np.random.default_rng(0)
    in_held = np.isin(design.unit, list(held_out))
    evaluated, finals = [], []
    for item in selected:
        values, present, extra = evaluate_fitted(item, columns, design.duration, with_uncertainty=True)
        names_in = cancelled_inputs(item)
        entry = {k: item.get(k) for k in ("name", "op", "inputs", "family", "lambda", "lambda_se", "medians",
                                          "medians_se", "path", "acoustic_class")}
        entry["held_out_stability"] = stability(values, present, extra, in_held)
        entry["discovery"] = {k: item.get(k) for k in ("unit_share", "label_share", "gain", "retention", "rank_unit_share",
                                                       "rank_label_share", "rank_gain", "rows", "path")}
        paired = paired_unit_bootstrap(values, [columns[n][0] for n in names_in], present & in_held, design, names=names_in,
                                       bootstrap=bootstrap, mode=mode, min_units=min_units, effect_size=effect_size, rng=rng)
        rows = paired.pop("_rows")
        result = decompose(values, rows, design, mode=mode, min_units=min_units, bootstrap=0, within_test=True,
                           test_bootstrap=test_bootstrap, rng=rng, population=in_held, effect_bootstrap=400)
        test = result.get("within_unit_label_test") or {}
        entry["paired"] = paired
        entry["held_out"] = {"rows": paired.get("rows"), "units": paired.get("units"),
                             "within_unit_label_effect": test.get("effect"), "within_unit_label_ci95": test.get("effect_ci95"),
                             "within_unit_label_p": test.get("p_value"), "within_unit_label_status": test.get("status"),
                             "label_coverage": result.get("label_coverage"), "label_coverage_biased": result.get("coverage_biased"),
                             "missing_labels": result.get("missing_labels")}
        reasons = []
        if paired.get("status") != "ESTIMATED":
            reasons.append(f"paired bootstrap: {paired.get('reason')}")
        if test.get("status") != "TESTED" or test.get("effect_ci95") is None:
            reasons.append(f"within-unit label test: {test.get('status')} {test.get('reason') or ''}".strip())
        if reasons:
            entry.update(status="INSUFFICIENT_EVIDENCE", reason="; ".join(reasons))
            evaluated.append(entry)
            finals.append(math.nan)
            continue
        raw, ranked = paired["raw"], paired["rank"]
        native = item.get("path") == "NATIVE_STABILITY"
        if native:
            # natively stable: the relation's own unit share must be bounded below effect_size (raw and rank)
            his = [(raw["relation_unit_share_ci95"] or [None, None])[1], (ranked["relation_unit_share_ci95"] or [None, None])[1]]
            entry["native_bounded"] = all(h is not None and h < effect_size for h in his)
            final_p = test["p_value"]
        else:
            final_p = max(raw["p_iut"], raw["phi_p_iut"], ranked["p_iut"], ranked["phi_p_iut"], test["p_value"])
        entry["confirmation_p"] = final_p
        finals.append(final_p)
        evaluated.append(entry)
    passed = bh(finals, alpha)
    label_p = [e["held_out"]["within_unit_label_p"] if "paired" in e and e.get("status") != "INSUFFICIENT_EVIDENCE" else math.nan
               for e in evaluated]
    label_bh = bh(label_p, alpha)
    for i, entry in enumerate(evaluated):
        entry["confirmation_bh"] = passed[i]
        if entry.get("status") == "INSUFFICIENT_EVIDENCE":
            continue
        raw, ranked = entry["paired"]["raw"], entry["paired"]["rank"]
        held = entry["held_out"]
        label_lo = held["within_unit_label_ci95"][0]
        label_ok = label_bh[i] and label_lo >= effect_size
        entry["within_unit_label_bh"] = label_bh[i]
        raw_sig = raw["p_iut"] <= alpha
        rank_sig = ranked["p_iut"] <= alpha
        entry["reduction_type"] = reduction_type(entry["paired"], significant=raw_sig and rank_sig,
                                                 phi_significant=raw["phi_p_iut"] <= alpha and ranked["phi_p_iut"] <= alpha,
                                                 label_retained=label_ok, alpha=alpha)
        entry["rank_agreement"] = {"raw_significant": raw_sig, "rank_significant": rank_sig,
                                   "delta_raw": raw["delta"], "delta_rank": ranked["delta"],
                                   "delta_difference": raw["delta"] - ranked["delta"],
                                   "label_raw": raw["relation_label_share"], "label_rank": ranked["relation_label_share"]}
        if raw["relation_label_share"] < effect_size and not label_ok:
            entry["status"] = "COLLAPSE_HELD_OUT"
        elif entry.get("path") == "NATIVE_STABILITY":
            entry["status"] = ("NATIVELY_STABLE_HELD_OUT" if passed[i] and label_ok and entry["native_bounded"]
                               else "NATIVE_NOT_CONFIRMED")
        elif passed[i] and label_ok and entry["reduction_type"] == "TRUE_UNIT_REMOVAL":
            entry["status"] = "REDUCES_UNIT_EFFECT_HELD_OUT"
        elif raw_sig != rank_sig:
            entry["status"] = "RAW_ONLY" if raw_sig else "RANK_ONLY"
        elif entry["reduction_type"] in ("ARTIFICIAL_RESIDUAL_INFLATION", "JOINT_REMOVAL", "SCALE_ONLY"):
            entry["status"] = entry["reduction_type"]
        elif raw["delta"] > 0 and label_ok:
            entry["status"] = "REDUCTION_NOT_SEPARATED_FROM_UNCERTAINTY"
        else:
            entry["status"] = "NOT_CONFIRMED"
    for entry in evaluated:
        entry.update(reliability_split(entry, independence))
    summary = {"held_out_units": len(held_out), "selected": len(selected), "held_out_independence": independence,
               # D10 (requirement 24): the three judgements, never merged into one
               "validation_independence": validation_independence(independence),
               "by_verdict": dict(Counter("|".join(x["verdict"][k] for k in VERDICT_AXES)
                                          for x in evaluated).most_common()),
               "inference": "paired unit bootstrap + jackknife, IUT over inputs / raw / rank / phi / label, BH over relations",
               "by_status_held_out": dict(Counter(x["status"] for x in evaluated).most_common()),
               "marginal_rule_diagnostic": dict(Counter((x.get("paired") or {}).get("marginal_rule_diagnostic", {}).get("status", "NONE")
                                                        for x in evaluated)),
               "evidence_of_confirmed": dict(Counter(x["evidence"] for x in evaluated
                                                     if x["status"] in CONFIRMED_STATUSES).most_common()),
               # D9: the two classes are never pooled
               "by_status_held_out_by_acoustic_class": {
                   cls: dict(Counter(x["status"] for x in evaluated
                                     if (x.get("acoustic_reliability") or {}).get("class") == cls).most_common())
                   for cls in ("ACOUSTICALLY_RELIABLE", "EXPLORATORY_UNCERTAINTY_UNKNOWN", "UNMEASURABLE", "INSUFFICIENT")}}
    summary["split_provenance"] = expected
    return {"summary": summary, "evaluated": evaluated, "split_guard": guard}


#: held-out statuses that are a statistical confirmation
CONFIRMED_STATUSES = ("REDUCES_UNIT_EFFECT_HELD_OUT", "NATIVELY_STABLE_HELD_OUT")
#: D10: the three separate judgements of a held-out result (statistical confirmation, acoustic reliability,
#: independence of the validation units)
VERDICT_AXES = ("statistical", "acoustic", "validation_independence")


def validation_independence(statement: str | None) -> str:
    """Independence of the validation units from the development (D10, requirement 24), from the declared
    statement: ``COMPROMISED`` (the units were seen before the method was fixed), ``DECLARED_INDEPENDENT`` (an
    ``INDEPENDENT: <justification>`` statement -- declared, not verified by the program) or ``UNVERIFIED``
    (anything else, a bare ``INDEPENDENT`` included). Never inferred from the results."""
    text = (statement or "").strip()
    if text.startswith("COMPROMISED"):
        return "COMPROMISED"
    if text.startswith("INDEPENDENT:") and text.split(":", 1)[1].strip():
        return "DECLARED_INDEPENDENT"
    return "UNVERIFIED"


def reliability_split(entry: dict, independence: str | None = None) -> dict:
    """Statistical and acoustic reliability of one held-out relation, kept apart (D5).

    *Statistical*: the held-out decision itself (BH-corrected confirmation, the within-unit label test, the
    paired bootstrap intervals) -- is the effect pattern reproducible on units never used for discovery?
    *Acoustic*: is the value a measurement at all on those rows -- its propagated measurement variance
    against its total variance (``reliability = 1 - noise / total``), the condition numbers and refused rows.
    A statistical confirmation of a relation whose measurement uncertainty is not propagated is reported as
    STATISTICAL_ONLY (acoustic reliability undetermined), never as a confirmed acoustic invariant."""
    stability = entry.get("held_out_stability") or {}
    status = stability.get("status")
    acoustic = {"status": {"MEASURABLE": "RELIABLE", "BOUNDED": "RELIABLE", "UNMEASURABLE": "UNRELIABLE"}.get(status, "UNDETERMINED"),
                "class": acoustic_class(stability), "discovery_class": entry.get("acoustic_class"),
                "se_rows_known": stability.get("se_rows_known"), "se_rows_undetermined": stability.get("se_rows_undetermined"),
                "reliability_known_rows": stability.get("reliability_known_rows"),
                "reliability": stability.get("reliability"),
                "measurement_variance_fraction": stability.get("measurement_variance_fraction"),
                "reliability_if_independent": stability.get("reliability_if_independent"),
                "condition_p95": stability.get("condition_p95"), "rows_refused": stability.get("refused")}
    statistical = {"status": "CONFIRMED" if entry.get("status") in CONFIRMED_STATUSES else "NOT_CONFIRMED",
                   "held_out_status": entry.get("status"), "confirmation_p": entry.get("confirmation_p"),
                   "confirmation_bh": entry.get("confirmation_bh"),
                   "within_unit_label_ci95": (entry.get("held_out") or {}).get("within_unit_label_ci95")}
    if statistical["status"] != "CONFIRMED":
        evidence = "NOT_CONFIRMED"
    elif acoustic["status"] == "RELIABLE":
        evidence = "STATISTICAL_AND_ACOUSTIC"
    elif acoustic["status"] == "UNRELIABLE":
        evidence = "STATISTICAL_ONLY_ACOUSTICALLY_UNRELIABLE"
    else:
        evidence = "STATISTICAL_ONLY_ACOUSTIC_UNDETERMINED"
    # D10: the third axis -- a statistical confirmation on compromised held-out units is a confirmation of the
    # pattern on units not used for selection, not an independent validation
    verdict = {"statistical": statistical["status"], "acoustic": acoustic["status"],
               "validation_independence": validation_independence(independence)}
    return {"statistical_reliability": statistical, "acoustic_reliability": acoustic, "evidence": evidence,
            "validation_independence": verdict["validation_independence"], "verdict": verdict}


__all__ = ["split_units", "split_design", "identity_split", "identity_components", "check_split", "SplitIdentityError",
           "check_disjoint", "split_provenance", "provenance_problem", "score_needs_provenance", "relation_definition",
           "ScoreProvenanceError", "DISJOINT_RULE", "SCORE_PROVENANCE_RULE", "SCORE_DATA_KEYS", "SCORE_KEYS",
           "IDENTITY_KINDS", "SPLIT_RULE", "generate", "evaluate", "cancelled_inputs", "fit_lambda", "fit_lambda_se", "median_se",
           "fit_coefficients", "discover", "select",
           "confirm", "search", "reliability_split", "validation_independence", "CONFIRMED_STATUSES", "VERDICT_AXES"]
