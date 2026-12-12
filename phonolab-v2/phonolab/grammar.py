"""Etapa D2: gramatica matematică extensibilă a relațiilor dintre proprietăți măsurate.

Every expression is *typed*: each input carries its physical unit and its scale type, and an operator
exists for an input combination only where it is mathematically and physically meaningful:

=================  ==========================================  ===============================================
operator           value                                        allowed when
=================  ==========================================  ===============================================
``diff``           ``b - a``                                     same unit (any scale; dB - dB is a level ratio)
``logratio``       ``log(b / a)``                                same unit, both strictly positive (ratio scale)
``reldiff``        ``(b - a) / (b + a)``                         same unit, both strictly positive
``ratio``          ``b / a``                                     a ratio-scale or signed denominator (never dB)
``power``          ``log b - lambda log a``                      both strictly positive (lambda fitted)
``lin``            ``b - lambda a``                              same unit (lambda fitted)
``distratio``      ``(c - b) / (b - a)``                         three of the same unit
``relrate``        ``p_b / f_b - p_a / f_a``                     rates over their (positive) frequencies
``per_duration``   ``(b - a) / duration``                        times (speaking-rate normalised)
``abs_per_duration`` ``((b + on_b) - (a + on_a)) / duration``      event times relative to their own component's
                                                                 onset, placed on one time axis (D8)
``chain``          state of a succession of identified events      event times with their bounds and censoring
                   (+1, -1, 0, +-0.5, 2; see :func:`_evaluate_chain`) of 2, 3, 4 ... events (D8, lazy)
``interaction``    ``(a - m_a)(b - m_b)``                        dimensionless signed (medians fitted)
=================  ==========================================  ===============================================

dB values are interval-scale (their reference is arbitrary): they are never multiplied, divided or put in a
logarithm. Coefficients (``lambda``, medians) are fitted on the *discovery* units only (never constants
chosen by hand, never phoneme specific). Equivalent expressions are removed: antisymmetric operators are
canonical in their input order (a sign flip leaves every variance share unchanged), and expressions whose
discovery values are affinely identical are dropped (numeric fingerprint).

Numerical stability (:func:`evaluate`, D9): input standard errors (the ``*_se`` features of
:mod:`phonolab.events`) are propagated by the delta method *per row*; independence is never assumed between
inputs measured on the same samples -- the same component (linear sum), other components / resolutions of
one mode (the window-spectrum correlation of the *effective* window, :func:`input_correlation`), other
modes, kinds or derived descriptors of the same segment (worst case ``|rho| = 1``: the correlation is not
known). The fitted coefficients (``lambda`` with its standard error, the medians of an interaction with
theirs) and the duration (when its uncertainty is given; the labelled interval in samples is otherwise exact
by definition and said so) are propagated too, added linearly to the measurement error (they are estimated
on the same data: no independence assumed). Every denominator (the duration included) and every logarithm
argument is checked against its own uncertainty (``|d| <= 2 se_d`` -> UNMEASURABLE, never a clipped
epsilon); a compound denominator (``x_1 + x_0`` of ``reldiff``, ``x_1 - x_0`` of ``distratio``) has the SE of a
sum of two inputs under their effective covariance (D11: ``sqrt(s_i^2 + s_j^2 + 2 rho_ij s_i s_j)`` with the
bound ``rho_ij`` of :func:`input_correlation`; 1 -- the conservative bound -- when the dependence is not known
or both inputs come from one component). D11: the floating-point error bound ``gamma_8 sum |g_i x_i|`` (unit
roundoff of float64, eight operations at most per operator) is *added* to the propagated SE (an upper bound
whatever its correlation) and no row is removed for it; every row near zero gets one of four separate states
(:data:`VALUE_STATES`): EXACT_ZERO (the operator's zero holds exactly on the stored inputs: an exact
mathematical equality), NUMERICAL_CANCELLATION (the rounding bound reaches the value: zero within the
arithmetic, kept with the rounding in its SE), NOT_DISTINGUISHABLE_FROM_ZERO (``|v| <= 2 se``) and
UNCERTAINTY_UNDETERMINED (no SE: nothing can be said about its distance from zero). :func:`stability` judges the *rows*: a row without a finite standard error is
UNDETERMINED, a row with an infinite one carries no information; a relation is MEASURABLE only when every
row has a finite SE and the measurement variance (coefficient errors included) stays below the total
variance; with some rows undetermined it is UNCERTAINTY_PARTIAL, with none known UNCERTAINTY_UNDETERMINED --
both *exploratory*, kept apart from the acoustically reliable relations (:func:`acoustic_class`). Extremes
are never removed: :func:`extreme_audit` classifies each one as near a singularity, inside its own
uncertainty, a possible component-association error, or a real extreme.
"""

from __future__ import annotations

import hashlib
import math
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations

import numpy as np

from .events import GROUP_EVENTS, _alt_base, _group_base, parse_feature, feature_units
from .surfaces import ABSENT, EXCLUDED, PRESENT, UNMEASURABLE
from .trajectory import SHAPE_INDEXED

#: unit -> (dimension exponents (s, dB, octave), scale): "ratio" (positive, true zero), "interval" (arbitrary
#: reference), "signed" (any sign, true zero), "order" (+1 / 0 / -1). AC-11 (L24): the octave is a dimension of
#: its own for the typing -- a level tilt (dB per octave) and its time derivatives (dB per octave and second)
#: are never combined with a level (dB) or a level slope (dB/s), although an octave is a ratio of frequencies
UNITS = {"Hz": ((-1, 0, 0), "ratio"), "s": ((1, 0, 0), "ratio"), "dB": ((0, 1, 0), "interval"),
         "Hz/s": ((-2, 0, 0), "signed"), "Hz/s^2": ((-3, 0, 0), "signed"), "Hz/s^3": ((-4, 0, 0), "signed"),
         "dB/s": ((-1, 1, 0), "signed"), "dB/s^2": ((-2, 1, 0), "signed"), "dB/s^3": ((-3, 1, 0), "signed"),
         "1": ((0, 0, 0), "signed"), "1/s": ((-1, 0, 0), "signed"), "1/s^2": ((-2, 0, 0), "signed"),
         "1/s^3": ((-3, 0, 0), "signed"), "order": ((0, 0, 0), "order"),
         "count": ((0, 0, 0), "ratio"),
         # stage C aggregated descriptors (units of their names; kHz = 1000 / s)
         "ms": ((1, 0, 0), "ratio"), "1/ms": ((-1, 0, 0), "signed"), "Hz/ms": ((-2, 0, 0), "signed"),
         "dB/oct": ((0, 1, -1), "signed"), "dB/kHz": ((1, 1, 0), "signed"), "dB/kHz^2": ((2, 1, 0), "signed"),
         "dB/(s kHz)": ((0, 1, 0), "signed"),
         # AC-11 (L24): time derivatives of a level tilt keep the octave
         "dB/(oct s)": ((-1, 1, -1), "signed"), "dB/(oct s^2)": ((-2, 1, -1), "signed"),
         "dB/(oct s^3)": ((-3, 1, -1), "signed")}
#: dimension exponents of a dimensionless quantity
DIMENSIONLESS = (0, 0, 0)
#: properties whose values are positive physical magnitudes (logarithm allowed)
POSITIVE = {"f", "fa", "fm", "fe", "region_centroid_hz", "region_bandwidth_hz", "centroid_hz", "spread_hz"}
#: per-component property -> (standard error property, factor) for the propagation of uncertainty
SE_OF = {"f": ("f_se", 1.0), "L": ("L_se", 1.0), "fs": ("fs_se", 1.0), "fc": ("fc_se", 1.0), "Ls": ("Ls_se", 1.0),
         "Lc": ("Lc_se", 1.0), "f3": ("f3_se", 1.0), "L3": ("L3_se", 1.0),
         # onsets / offsets: half a window when demonstrated (level rise / fall, or censored), else up to the edge
         "ton": ("ton_se", 1.0), "toff": ("toff_se", 1.0),
         # time of the level maximum: the plateau of points not distinguishable from it (D4 perturbation study)
         "tmax": ("tmax_se", 1.0),
         # located extremes: the bound of their plateau; inflections / turns: one window = 2 x the half window
         "tfmax": ("tfmax_se", 1.0), "tfmin": ("tfmin_se", 1.0), "tLmax": ("tLmax_se", 1.0), "tLmin": ("tLmin_se", 1.0),
         "tfinf": ("t_se", 2.0), "tLinf": ("t_se", 2.0), "tfturn": ("t_se", 2.0), "tLturn": ("t_se", 2.0),
         # a third of the independent windows: sqrt(3) x the standard error of the whole median
         "fa": ("f_se", math.sqrt(3)), "fm": ("f_se", math.sqrt(3)), "fe": ("f_se", math.sqrt(3)),
         "La": ("L_se", math.sqrt(3)), "Lm": ("L_se", math.sqrt(3)), "Le": ("L_se", math.sqrt(3))}
#: properties of pairs / groups / correspondences / bands / segments with their own standard-error feature
#: (``{property}_se``); a group property is named by its base (``sr2_s`` -> ``sr_s``) and an alternative
#: identity of a correspondence by ``alt_<property>`` (``alt3_lf`` -> ``alt_lf``)
SE_OWN = {"pair": {"lr", "lr_s", "lr_c", "dL", "dL_s", "dL_c", "df", "df_s", "rsr"},
          "group": {"sr", "sr_s", "sr_c", "Ltilt", "Ltilt_s", "Ltilt_c", "gL", "gL_s", "gL_c",
                    *(f"{event}_span" for event in GROUP_EVENTS)},
          "cross": {"lf", "dL", "dfs", "alt_lf", "alt_dL"}, "segment": {"region_centroid_hz", "fspan", "Lmed"}}
#: explicit references of the logarithms of dimensional magnitudes (``log(x / ref)``, requirement 25)
REFERENCE = {"Hz": 1000.0, "s": 1.0, "count": 1.0}
#: robust |z| beyond which a value is listed by the extreme audit (diagnostic only: nothing is removed)
EXTREME_Z = 5.0
OPERATORS = ("diff", "logratio", "reldiff", "ratio", "power", "lin", "distratio", "relrate", "per_duration",
             "abs_per_duration", "chain", "interaction")
#: families described in docs/ARHITECTURA-INVARIANTI.md that this grammar does not generate yet (stage)
NOT_GENERATED = {"conditions / inequalities / AND-OR with fitted thresholds": "F",
                 "deep compositions and AND / OR optimisation of relations": "F-G",
                 "spectral-surface operators (gradients, edges, split / merge)": "E",
                 "automatically discovered spectral intervals": "E",
                 "integrals / accumulated energy over sub-intervals": "E",
                 "compositions of depth > 2 (except event chains)": "F"}


def scale_of(name: str) -> tuple[str, str]:
    unit = feature_units(name)
    return unit, UNITS.get(unit, (DIMENSIONLESS, "unknown"))[1]


def se_name(name: str) -> tuple[str | None, float]:
    """Name of the standard-error feature of ``name`` and its factor (None: not propagated -- the uncertainty
    of the relation is then UNDETERMINED, never assumed zero)."""
    info = parse_feature(name)
    prop = info["property"]
    stem = name.rsplit(":", 1)[0]
    if info["kind"] == "component" and prop in SE_OF:
        se, factor = SE_OF[prop]
        return f"{stem}:{se}", factor
    if info["kind"] == "band" and prop.endswith("_db"):
        return f"{name}_se", 1.0
    base = _group_base(prop) if info["kind"] == "group" else _alt_base(prop) if info["kind"] == "cross" else prop
    if base in SE_OWN.get(info["kind"], ()):
        return f"{stem}:{prop}_se", 1.0
    # indexed trajectory events (D5) and measurable segments (D6): time, value, duration, rate and the
    # derivatives of every order carry their own SE
    match = SHAPE_INDEXED.match(prop or "")
    if match and match.group(4) in ("t", "v", "dur", "rate", "d1", "d2", "d3"):
        return f"{stem}:{prop}_se", 1.0
    return None, 1.0


# ----------------------------------------------------------------------------------------- generation

def _rel(name, op, inputs, family, **extra):
    return {"name": name, "op": op, "inputs": list(inputs), "family": family, **extra}


def generate(names: list[str]) -> list[dict]:
    """Every typed candidate relation over ``names`` that is listed eagerly (definitions only; no fixed rank
    or band span). D8: event chains of any length (:class:`ChainSpace`) and the families of every other
    measured stage D property (:func:`lazy_families`) are generated lazily, on demand."""
    parsed = [parse_feature(name) for name in names]
    groups: dict = defaultdict(lambda: defaultdict(dict))
    single: dict = defaultdict(dict)
    pairs: dict = defaultdict(dict)
    aggregated: dict = defaultdict(dict)
    for item in parsed:
        if item["kind"] == "aggregated":
            aggregated[(item["mode"], item["resolution"])][item["property"]] = item["name"]
        elif item["kind"] == "component":
            groups[(item["mode"], item["resolution"], item["selector"])][item["property"]][item["rank"]] = item["name"]
        elif item["kind"] in ("band", "segment"):
            single[(item["mode"], item["resolution"])][item["property"]] = item["name"]
        elif item["kind"] == "pair":
            pairs[(item["mode"], item["resolution"], item["selector"], item["property"])][item["pair"]] = item["name"]
    out = []
    for (mode, res, selector), props in groups.items():
        base = f"{mode}:{res}:{selector}"
        f = props.get("f", {})
        for a, b in combinations(sorted(f), 2):
            out += [_rel(f"{base}:log(f{b}/f{a})", "logratio", [f[a], f[b]], "frequency"),
                    _rel(f"{base}:f{b}-f{a}", "diff", [f[a], f[b]], "frequency"),
                    _rel(f"{base}:(f{b}-f{a})/(f{b}+f{a})", "reldiff", [f[a], f[b]], "frequency"),
                    _rel(f"{base}:log f{b}-lambda log f{a}", "power", [f[a], f[b]], "frequency"),
                    _rel(f"{base}:f{b}-lambda f{a}", "lin", [f[a], f[b]], "frequency")]
        for a, b, c in combinations(sorted(f), 3):
            out.append(_rel(f"{base}:(f{c}-f{b})/(f{b}-f{a})", "distratio", [f[a], f[b], f[c]], "frequency distances"))
        for prop, family in (("L", "amplitude"), ("Lb", "band dominance"), ("Ls", "amplitude slope"),
                             ("Lc", "amplitude curvature")):
            p = props.get(prop, {})
            for a, b in combinations(sorted(p), 2):
                out.append(_rel(f"{base}:{prop}{b}-{prop}{a}", "diff", [p[a], p[b]], family))
                if prop == "L":
                    out.append(_rel(f"{base}:L{b}-lambda L{a}", "lin", [p[a], p[b]], family))
        for prop, family in (("fs", "frequency slope"), ("fc", "frequency curvature")):
            p = props.get(prop, {})
            for a, b in combinations(sorted(set(p) & set(f)), 2):
                out.append(_rel(f"{base}:{prop}{b}/f{b}-{prop}{a}/f{a}", "relrate", [p[a], f[a], p[b], f[b]], family))
            for k in sorted(set(p) & set(f)):
                out.append(_rel(f"{base}:{prop}{k}/f{k}", "ratio", [f[k], p[k]], family))
        for prop in ("tmax", "ton", "toff", "tLmax", "tLmin", "tfmax", "tfmin"):
            p = props.get(prop, {})
            for a, b in combinations(sorted(p), 2):
                out += [_rel(f"{base}:{prop}{b}-{prop}{a}", "diff", [p[a], p[b]], "temporal"),
                        _rel(f"{base}:({prop}{b}-{prop}{a})/duration", "per_duration", [p[a], p[b]], "temporal")]
        # indexed trajectory events (D5): the same located event (k-th maximum / minimum / inflection of f or
        # L) of two components, speaking-rate normalised, and the coupling of the frequency and level events
        # of one component (k-th frequency maximum vs k-th level maximum, ...)
        indexed = defaultdict(dict)
        for prop, ranks in props.items():
            match = SHAPE_INDEXED.match(prop)
            # located events only: runs and measurable segments are intervals (their starts are boundaries)
            if match and match.group(4) == "t" and match.group(2) not in ("run", "seg"):
                indexed[(match.group(1), match.group(2), int(match.group(3)))] = ranks
        onset = props.get("ton", {})
        for (q, kind, idx), ranks in sorted(indexed.items()):
            prop = f"{q}{kind}{idx}_t"
            # D8: the indexed times are relative to each component's own onset; two components are compared on
            # one time axis (onset added back, an exact offset: it adds no uncertainty)
            for a, b in combinations(sorted(set(ranks) & set(onset)), 2):
                out.append(_rel(f"{base}:(({prop}{b}+ton{b})-({prop}{a}+ton{a}))/duration", "abs_per_duration",
                                [ranks[a], onset[a], ranks[b], onset[b]], "indexed event timing", exact=[1, 3],
                                cancelled=[ranks[a], ranks[b]]))
            if q == "f" and ("L", kind, idx) in indexed:
                other = indexed[("L", kind, idx)]
                for k in sorted(set(ranks) & set(other)):
                    out.append(_rel(f"{base}:(L{kind}{idx}_t{k}-f{kind}{idx}_t{k})/duration", "per_duration",
                                    [ranks[k], other[k]], "frequency-level event coupling"))
        # trajectory shape of one component: glide, level change, disappearance at the maximum
        for k in sorted(set(props.get("fa", {})) & set(props.get("fe", {}))):
            out.append(_rel(f"{base}:log(fe{k}/fa{k})", "logratio", [props["fa"][k], props["fe"][k]], "trajectory"))
        for k in sorted(set(props.get("La", {})) & set(props.get("Le", {}))):
            out.append(_rel(f"{base}:Le{k}-La{k}", "diff", [props["La"][k], props["Le"][k]], "trajectory"))
        for k in sorted(set(props.get("tmax", {})) & set(props.get("toff", {}))):
            out.append(_rel(f"{base}:(toff{k}-tmax{k})/duration", "per_duration", [props["tmax"][k], props["toff"][k]],
                            "trajectory"))
        # located events relative to the onset of the same component (relative time)
        for prop in ("tLmax", "tfmax", "tLmin", "tfmin"):
            for k in sorted(set(props.get(prop, {})) & set(props.get("ton", {}))):
                out.append(_rel(f"{base}:({prop}{k}-ton{k})/duration", "per_duration", [props["ton"][k], props[prop][k]],
                                "trajectory"))
        # component against the global energy of the interval (local vs global)
        energy = single.get((mode, res), {}).get("energy_db")
        if energy:
            for k in sorted(props.get("L", {})):
                out.append(_rel(f"{base}:L{k}-energy", "diff", [energy, props["L"][k]], "component vs global"))
        # individual component against the group of components of the same interval
        median = single.get((mode, res), {}).get("Lmed")
        if median:
            for k in sorted(props.get("L", {})):
                out.append(_rel(f"{base}:L{k}-Lmed", "diff", [median, props["L"][k]], "component vs group"))
        # component frequency against the spectral centroid of the same interval and resolution (stage C)
        centroid = aggregated.get((f"aggregated:{mode}", res), {}).get("centroid_hz")
        if centroid:
            for k in sorted(f):
                out.append(_rel(f"{base}:log(f{k}/centroid)", "logratio", [centroid, f[k]], "component vs global"))
    # the same interval quantity at adjacent resolutions (window lengths in increasing order)
    for kind_items, family in ((single, "across resolutions"), (aggregated, "aggregated across resolutions")):
        by_mode: dict = defaultdict(dict)
        for (mode, res), props in kind_items.items():
            if res.startswith("res"):
                by_mode[mode][float(res[3:])] = props
        for mode, per_res in by_mode.items():
            ordered = sorted(per_res)
            # D5: every pair of resolutions, not only adjacent ones (a change between 4 and 64 ms can be
            # invisible between neighbours); non-adjacent pairs form their own family
            for i_a, i_b in combinations(range(len(ordered)), 2):
                a_res, b_res = ordered[i_a], ordered[i_b]
                fam = family if i_b == i_a + 1 else f"{family} (non-adjacent)"
                for prop in sorted(set(per_res[a_res]) & set(per_res[b_res])):
                    if prop.startswith("band") and not prop.endswith("rel_db"):
                        continue
                    a, b = per_res[a_res][prop], per_res[b_res][prop]
                    out.append(_rel(f"{mode}:res{a_res:g}~res{b_res:g}:{prop}", "diff", [a, b], fam))
    # stage C aggregated descriptors of one interval and resolution: dimensional pairs of the same unit
    for (mode, res), props in aggregated.items():
        by_unit: dict = defaultdict(list)
        for prop, name in props.items():
            unit = feature_units(name)
            if unit not in ("1", "count", "?"):
                by_unit[unit].append((prop, name))
        for unit, members in by_unit.items():
            for (pa, a), (pb, b) in combinations(sorted(members), 2):
                out.append(_rel(f"{mode}:{res}:{pb}-{pa}", "diff", [a, b], "aggregated within resolution"))
                if pa in POSITIVE and pb in POSITIVE:
                    out.append(_rel(f"{mode}:{res}:log({pb}/{pa})", "logratio", [a, b], "aggregated within resolution"))
    for (mode, res), props in single.items():
        bands = sorted((int(p[4:].split("_")[0]), n) for p, n in props.items() if p.startswith("band") and p.endswith("_db"))
        for (j, a), (l, b) in combinations(bands, 2):        # every band pair: near and far
            out.append(_rel(f"{mode}:{res}:band{l}-band{j}", "diff", [a, b], "band energy ratio"))
    # interactions of dimensionless dynamic relations of the same pair (combination of properties)
    for (mode, res, selector, prop), found in pairs.items():
        if prop not in ("lr", "fco", "Lco", "phx"):
            continue
        for pair, name in found.items():
            other = pairs.get((mode, res, selector, "lr_s"), {}).get(pair)
            if other and prop != "lr_s":
                out.append(_rel(f"{mode}:{res}:{selector}{pair[0]}~{pair[1]}:{prop}*lr_s", "interaction", [name, other],
                                "combination"))
    return [r for r in out if _typed(r)]


def inventory(names: list[str], relations: list[dict] | None = None) -> dict:
    """Inventory of the grammar over ``names`` (D5): per operator and per family the relations generated and
    how many of them carry a propagated SE (every input has its SE feature); and every measured property
    that enters no relation at all, by kind and property -- what the grammar cannot yet say anything about
    is listed, never hidden. ``relations`` defaults to :func:`generate`; D8: the properties the lazy families
    (:func:`lazy_families`) and the event chains (:class:`ChainSpace`) can reach are reported apart, as
    reachable (not as unused)."""
    relations = generate(names) if relations is None else relations
    pool = set(names)
    by_op, by_family = Counter(), defaultdict(Counter)
    used = set()
    for r in relations:
        by_op[r["op"]] += 1
        fam = by_family[r["family"]]
        fam["generated"] += 1
        fam[f"op:{r['op']}"] += 1
        propagated = all(se_name(i)[0] in pool for i in r["inputs"])
        fam["propagated" if propagated else "uncertainty_undetermined"] += 1
        used.update(r["inputs"])
    unused = Counter()
    lazily = Counter()
    reachable = lazy_coverage(names)
    in_chains = {item["time"] for items in chain_events(names).values() for item in items}
    for name in names:
        if name in used:
            continue
        info = parse_feature(name)
        prop = info["property"] or ""
        if prop.endswith("_se") or prop.endswith("_ub"):
            continue                                       # uncertainties enter through their value
        match = SHAPE_INDEXED.match(prop)
        key = f"{info['kind']}:{match.group(1) + match.group(2) + '<k>_' + match.group(4) if match else prop}"
        if name in in_chains or f"{info['kind']}:{prop}" in reachable:
            lazily[key] += 1
        else:
            unused[key] += 1
    return {"relations": len(relations), "by_operator": dict(by_op.most_common()),
            "by_family": {f: dict(c) for f, c in sorted(by_family.items())},
            "inputs_used": len(used & pool), "features": len(pool),
            "features_in_no_relation": sum(unused.values()),
            "properties_in_no_relation": dict(unused.most_common()),
            "properties_reached_lazily": dict(lazily.most_common()),
            "lazy_families": sorted(lazy_families(names)), "not_generated": NOT_GENERATED}


# ----------------------------------------------------------------------------------------- event chains (D8)

#: event time properties of one component -> event identity (the located events of
#: :func:`phonolab.trajectory.component_dynamics` / the component table; ``ton`` / ``toff`` can be censored by
#: the interval edge, ``ton_lim`` / ``toff_lim``)
EVENT_TIMES = {"ton": "on", "toff": "off", "tmax": "peak", "tLmax": "max", "tLmin": "Lmin", "tfmax": "fmax",
               "tfmin": "fmin", "tfturn": "fturn", "tLturn": "Lturn", "tfinf": "finf", "tLinf": "Linf"}
#: censoring evidence of an event (feature suffix, side): an onset at the first frame may be earlier, an
#: offset at the last frame later (:func:`phonolab.events._order3`)
EVENT_CENSOR = {"on": ("ton_lim", "early"), "off": ("toff_lim", "late")}
#: events that bound every other event of the same component (on <= e <= off): a chain that implies the
#: contrary is INCOMPATIBLE (a measurement / association contradiction, never a succession)
_CHAIN_STATES = {"plus": 1.0, "minus": -1.0, "simultaneous": 0.0, "mixed": 2.0, "partial_plus": 0.5,
                 "partial_minus": -0.5}


def _evidence_like(prop: str) -> bool:
    """Uncertainties, bounds and evidence counters never enter a relation as a value."""
    return (prop.endswith("_se") or prop.endswith("_ub") or any(t in prop for t in ("_count", "_lim", "chi", "reliab")))


def chain_events(names) -> dict:
    """Every located event of every component, by stem (mode, resolution, selector) (D8): the event identity
    is the component *and* the event (``on@2``, ``fmax@1``; the k-th repeated maximum / minimum / inflection
    of f or L: ``fmax#k@2`` with its absolute time = the component's onset + the time relative to it). Each:
    token, rank, kind, time feature, offset feature (indexed events), censoring feature and side, margin
    (the window, from the resolution label: simultaneity within one window)."""
    pool = set(names)
    out: dict = defaultdict(list)
    for name in sorted(pool):
        info = parse_feature(name)
        if info["kind"] != "component" or info["selector"] not in ("rank", "crank", "lrank"):
            continue
        prop = info["property"] or ""
        stem = name.rsplit(":", 1)[0]
        kind, offset = EVENT_TIMES.get(prop), None
        if kind is None:
            match = SHAPE_INDEXED.match(prop)
            if not (match and match.group(4) == "t" and match.group(1) in ("f", "L")
                    and match.group(2) in ("max", "min", "inf")):
                continue
            kind = f"{match.group(1)}{match.group(2)}#{match.group(3)}"
            offset = f"{stem}:ton"
            if offset not in pool:
                continue                                 # no absolute placement without the onset
        censor, side = EVENT_CENSOR.get(kind, (None, None))
        try:
            margin = float(info["resolution"][3:]) / 1000 if info["resolution"].startswith("res") else math.nan
        except ValueError:
            margin = math.nan
        out[(info["mode"], info["resolution"], info["selector"])].append({
            "token": f"{kind}@{info['rank']}", "rank": info["rank"], "kind": kind, "time": name, "offset": offset,
            "censor": f"{stem}:{censor}" if censor else None, "side": side, "margin": margin})
    return {stem: sorted(items, key=lambda e: (e["rank"], e["kind"])) for stem, items in sorted(out.items())}


def canonical_chain(tokens: tuple) -> tuple:
    """Orientation of a chain kept among the two (D8 equivalence): the reversed chain has the opposite state
    (+1 <-> -1, +0.5 <-> -0.5; 0 and 2 unchanged), identical variance shares, so one is enough."""
    tokens = tuple(tokens)
    return min(tokens, tokens[::-1])


def chain_relation(stem: tuple, tokens: tuple, events: dict) -> dict:
    """The relation of the chain of events ``tokens`` (identities, in order) of one stem."""
    mode, res, selector = stem
    items = [events[t] for t in tokens]
    inputs, cancelled = [], []
    for item in items:
        inputs.append(item["time"])
        cancelled.append(item["time"])
        if item["offset"] and item["offset"] not in inputs:
            inputs.append(item["offset"])
    return _rel(f"{mode}:{res}:{selector}:chain({','.join(tokens)})", "chain", inputs, "event succession",
                events=len(tokens), chain=[dict(item) for item in items], cancelled=cancelled,
                stem=list(stem), tokens=list(tokens))


class ChainSpace:
    """Lazy space of event chains (D8): no rank condition (indices may rise, fall or come back to a
    component), any events of the same component, repeated events, each event used once per chain. A chain of
    length n + 1 comes from a chain of length n by adding one event at *either* end (every canonical chain of
    length n + 1 is reachable from a canonical one of length n), the seeds are every two events of a stem.
    Nothing is listed before it is needed: :meth:`candidates` gives the i-th candidate of a node on demand."""

    def __init__(self, names):
        self.events = chain_events(names)
        self.by_token = {stem: {e["token"]: e for e in items} for stem, items in self.events.items()}
        self.tokens = {stem: [e["token"] for e in items] for stem, items in self.events.items()}

    def seed_nodes(self) -> list[dict]:
        return [{"id": f"seed:{':'.join(stem)}", "stem": list(stem), "tokens": None, "priority": 0.0, "served": 0,
                 "cursor": 0, "exhausted": len(self.tokens[stem]) < 2} for stem in self.tokens]

    def size(self, node: dict) -> int:
        """Number of candidates of a node (seed: every two events; chain: every free event at both ends)."""
        n = len(self.tokens.get(tuple(node["stem"]), ()))
        if node["tokens"] is None:
            return n * (n - 1) // 2
        return 2 * (n - len(node["tokens"]))

    def candidate(self, node: dict, i: int) -> tuple | None:
        """The i-th candidate chain (canonical token tuple) of ``node``."""
        tokens = self.tokens[tuple(node["stem"])]
        if node["tokens"] is None:
            n = len(tokens)
            a = 0
            while i >= n - 1 - a:                        # row a holds the pairs (a, a+1) ... (a, n-1)
                i -= n - 1 - a
                a += 1
            return canonical_chain((tokens[a], tokens[a + 1 + i]))
        chain = tuple(node["tokens"])
        free = [t for t in tokens if t not in chain]
        x = free[i // 2]
        return canonical_chain(chain + (x,) if i % 2 == 0 else (x,) + chain)

    def relation(self, stem, tokens) -> dict:
        return chain_relation(tuple(stem), tuple(tokens), self.by_token[tuple(stem)])


def _order_rows(ta, sa, early_a, late_a, tb, sb, early_b, late_b, margin):
    """:func:`phonolab.events._order3` per row: +1 / -1 demonstrated beyond both bounds and not undone by a
    censoring, 0 simultaneous within ``margin`` (neither censored), NaN not decidable."""
    with np.errstate(invalid="ignore"):
        d, bound = tb - ta, sa + sb
        plus = (d > bound) & ~late_a & ~early_b
        minus = (d < -bound) & ~early_a & ~late_b
        zero = ~(early_a | late_a | early_b | late_b) & (np.abs(d) + bound <= margin)
    out = np.where(plus, 1.0, np.where(minus, -1.0, np.where(zero, 0.0, np.nan)))
    out[~(np.isfinite(d) & np.isfinite(bound))] = np.nan
    return out


def _evaluate_chain(relation: dict, columns: dict, with_uncertainty: bool):
    """States of a chain of events per row (D8), kept apart:

    * +1 / -1: every link a demonstrated succession in one direction; 0: every link simultaneous;
    * +0.5 / -0.5: one direction with some simultaneous links; 2: mixed directions (a mixed succession);
    * INCOMPATIBLE (not present, counted): the decided links imply an order that a measured order between
      two events of the chain or the bounds of a component (on <= event <= off) contradict;
    * UNDECIDABLE (not present): every event measured but some link not decidable within the bounds
      (insufficient information, also a missing uncertainty); INCOMPLETE (not present): an event not measured."""
    items = relation["chain"]
    n_rows = len(next(iter(columns.values()))[0]) if columns else 0
    t, s, early, late, present = [], [], [], [], []
    some = np.zeros(n_rows, dtype=bool)
    missing_se = np.zeros(n_rows, dtype=bool)
    for item in items:
        values, mask = columns[item["time"]]
        values = np.asarray(values, dtype=float)
        mask = np.asarray(mask, dtype=bool)
        if item["offset"]:
            ov, om = columns[item["offset"]]
            values, mask = values + np.asarray(ov, dtype=float), mask & np.asarray(om, dtype=bool)
        se = _se_column(item["time"], columns)
        se = np.full(n_rows, np.nan) if se is None else se
        missing_se |= mask & ~np.isfinite(se)
        censored = np.zeros(n_rows, dtype=bool)
        if item["censor"]:
            if item["censor"] in columns:
                cv, cm = columns[item["censor"]]
                censored = ~np.asarray(cm, dtype=bool) | (np.asarray(cv, dtype=float) > 0.5)
            else:
                censored = np.ones(n_rows, dtype=bool)    # censoring unknown: as if censored (conservative)
        early.append(censored if item["side"] == "early" else np.zeros(n_rows, dtype=bool))
        late.append(censored if item["side"] == "late" else np.zeros(n_rows, dtype=bool))
        t.append(values)
        s.append(se)
        present.append(mask)
        some |= mask
    margin = float(items[0]["margin"]) if math.isfinite(items[0]["margin"]) else 0.0
    complete = np.logical_and.reduce(present)

    def order(i, j):
        return _order_rows(t[i], s[i], early[i], late[i], t[j], s[j], early[j], late[j], margin)

    n = len(items)
    links = np.vstack([order(i, i + 1) for i in range(n - 1)])
    decided = np.all(np.isfinite(links), axis=0)
    incompatible = np.zeros(n_rows, dtype=bool)
    for i in range(n):
        for j in range(i + 1, n):
            path = links[i:j]
            implied = np.where(np.all(path == 1, axis=0), 1.0, np.where(np.all(path == -1, axis=0), -1.0, 0.0))
            if j > i + 1:
                direct = order(i, j)
                incompatible |= np.isfinite(direct) & (implied * direct == -1)
            if items[i]["rank"] == items[j]["rank"]:
                ki, kj = items[i]["kind"], items[j]["kind"]
                # t_i < t_j: an offset before another event of the component, or an event before its onset
                before = (implied == 1) & ((ki == "off") | (kj == "on"))
                after = (implied == -1) & ((kj == "off") | (ki == "on"))
                incompatible |= before | after
    ok = complete & decided
    incompatible &= ok
    plus, minus, zero = (np.all(links == v, axis=0) for v in (1, -1, 0))
    has_plus, has_minus = np.any(links == 1, axis=0), np.any(links == -1, axis=0)
    value = np.where(plus, 1.0, np.where(minus, -1.0, np.where(zero, 0.0, np.where(
        has_plus & has_minus, 2.0, np.where(has_plus, 0.5, -0.5)))))
    mask = ok & ~incompatible
    values = np.where(mask, value, np.nan)
    if not with_uncertainty:
        return values, mask
    reasons = Counter({"CHAIN_INCOMPLETE": int((some & ~complete).sum()),
                       "CHAIN_UNDECIDABLE": int((complete & ~decided).sum()),
                       "CHAIN_UNCERTAINTY_MISSING": int((complete & missing_se).sum()),
                       "CHAIN_INCOMPATIBLE": int(incompatible.sum()),
                       "CHAIN_SIMULTANEOUS": int((mask & zero).sum()),
                       "CHAIN_PARTIAL_SIMULTANEITY": int((mask & (np.abs(value) == 0.5)).sum()),
                       "CHAIN_MIXED": int((mask & (value == 2.0)).sum())})
    zeros = np.where(mask, 0.0, np.nan)
    # a state is asserted only beyond the time bounds of both events (rows with a missing SE are undecidable
    # and not present): the value is BOUNDED, it carries no SE of its own
    return values, mask, {"se": zeros, "se_measurement": zeros, "se_independent": zeros, "dependent_inputs": False,
                          "input_rho_max": 0.0, "propagated": not bool((mask & missing_se).any()),
                          "reasons": dict(reasons), "bounded": True, "coefficients": [], "duration_uncertainty": None,
                          "denominator_z": None, "condition": np.where(mask, 1.0, np.nan)}


# ----------------------------------------------------------------------------------------- lazy families (D8)

def _members(names) -> dict:
    """Measured value features by kind: member stem -> {property: name}, and the scope of each member (the
    members whose same property can be contrasted: the components / pairs / groups / correspondences of one
    selector at one resolution and mode)."""
    members: dict = defaultdict(dict)
    scope_of: dict = {}
    for name in sorted(set(names)):
        info = parse_feature(name)
        prop = info["property"] or ""
        if info["kind"] not in ("component", "pair", "group", "cross", "segment") or _evidence_like(prop):
            continue
        if prop.startswith("o_") or feature_units(name) in ("?", "order"):
            continue                                       # orders are chained (event chains), not differenced
        stem = name.rsplit(":", 1)[0]
        if info["kind"] == "segment":
            stem = f"{name.rsplit(':', 1)[0]}"
        members[(info["kind"], stem)][prop] = name
        if info["kind"] in ("component", "pair", "group", "cross") and info.get("selector"):
            scope_of[(info["kind"], stem)] = f"{info['mode']}:{info['resolution']}:{info['selector']}"
    return {"members": members, "scope_of": scope_of}


def _member_label(stem: str) -> str:
    return stem.rsplit(":", 1)[-1]


def lazy_families(names) -> dict:
    """Relation families of every measured stage D property that the eager grammar (:func:`generate`) does not
    enumerate (D8, requirement 10): for components, pairs, groups of k >= 3, cross-resolution correspondences
    and segment-level quantities,

    * *same property across members* of one scope (two components / pairs / groups / correspondences): ``diff``;
    * *same unit within a member* (two properties of one component / pair / group): ``diff``;
    * *dimensionless interaction within a member* (two dimensionless signed properties, ``1`` or ``1/s``):
      ``interaction``.

    Every family is a *lazy*, deterministic stream (nothing is listed before it is drawn); every candidate is
    type-checked (:func:`_typed`) and canonical (sorted inputs: a sign flip or a symmetric operator is
    the same relation). Returns family -> zero-argument callable giving a fresh iterator."""
    found = _members(names)
    members, scope_of = found["members"], found["scope_of"]
    scopes: dict = defaultdict(lambda: defaultdict(dict))
    for (kind, stem), props in members.items():
        if (kind, stem) in scope_of:
            for prop, name in props.items():
                scopes[(kind, scope_of[(kind, stem)], prop)][stem] = name

    def across(kind):
        def stream():
            for (k, scope, prop), by_member in sorted(scopes.items()):
                if k != kind or len(by_member) < 2:
                    continue
                for (sa, a), (sb, b) in combinations(sorted(by_member.items()), 2):
                    rel = _rel(f"{scope}:{prop}[{_member_label(sb)}]-{prop}[{_member_label(sa)}]", "diff",
                               [a, b], f"{kind}: same property across members")
                    if _typed(rel):
                        yield rel
        return stream

    def within(kind, op):
        family = f"{kind}: same unit within a member" if op == "diff" else f"{kind}: dimensionless interaction"

        def stream():
            for (k, stem), props in sorted(members.items()):
                if k != kind or len(props) < 2:
                    continue
                for (pa, a), (pb, b) in combinations(sorted(props.items()), 2):
                    ua, ub = feature_units(a), feature_units(b)
                    if op == "diff" and ua != ub:
                        continue
                    if op == "interaction" and not all(UNITS.get(u, ((9, 9, 9), ""))[0] == DIMENSIONLESS or u == "1/s"
                                                       for u in (ua, ub)):
                        continue
                    label = f"{stem}:{pb}-{pa}" if op == "diff" else f"{stem}:{pa}*{pb}"
                    rel = _rel(label, op, [a, b], family)
                    if _typed(rel):
                        yield rel
        return stream

    out = {}
    for kind in ("component", "pair", "group", "cross"):
        out[f"{kind}: same property across members"] = across(kind)
    for kind in ("component", "pair", "group", "cross", "segment"):
        out[f"{kind}: same unit within a member"] = within(kind, "diff")
        out[f"{kind}: dimensionless interaction"] = within(kind, "interaction")
    return out


def lazy_coverage(names) -> dict:
    """Properties a lazy family can reach (without listing its relations): kind:property -> families."""
    found = _members(names)
    members, scope_of = found["members"], found["scope_of"]
    count: dict = defaultdict(set)
    per_scope = Counter((kind, scope_of.get((kind, stem)), prop) for (kind, stem), props in members.items()
                        for prop in props)
    for (kind, stem), props in members.items():
        units = Counter(feature_units(name) for name in props.values())
        for prop, name in props.items():
            if per_scope[(kind, scope_of.get((kind, stem)), prop)] >= 2 and (kind, stem) in scope_of:
                count[f"{kind}:{prop}"].add(f"{kind}: same property across members")
            if units[feature_units(name)] >= 2:
                count[f"{kind}:{prop}"].add(f"{kind}: same unit within a member")
    return {k: sorted(v) for k, v in count.items()}


def _typed(relation: dict) -> bool:
    """Dimensional / domain compatibility of a relation (see the module docstring)."""
    scales = [scale_of(name) for name in relation["inputs"]]
    units = [u for u, _ in scales]
    kinds = [s for _, s in scales]
    op = relation["op"]
    if "unknown" in kinds:
        return False
    props = [parse_feature(name)["property"] for name in relation["inputs"]]
    if op in ("diff", "lin", "distratio"):
        return len(set(units)) == 1 and "order" not in kinds
    if op in ("logratio", "reldiff", "power"):
        return len(set(units)) == 1 and all(p in POSITIVE for p in props)
    if op == "ratio":
        return kinds[0] in ("ratio", "signed") and units[0] != "dB" and kinds[1] != "interval"
    if op == "relrate":
        return props[1] in POSITIVE and props[3] in POSITIVE and units[0] == units[2] and "dB" not in units
    if op == "per_duration":
        return units == ["s", "s"]
    if op == "abs_per_duration":
        return units == ["s"] * 4
    if op == "chain":
        return all(u == "s" for u in units)
    if op == "interaction":
        return all(UNITS[u][0] == DIMENSIONLESS or u in ("1/s",) for u in units) and "interval" not in kinds
    return False


# ----------------------------------------------------------------------------------------- evaluation

def dependence_group(name: str) -> str:
    """Inputs with the same group are measured on the same component (or the same pair / segment
    quantity) of the same mode and resolution: their measurement errors may be correlated."""
    info = parse_feature(name)
    if info["kind"] in ("component", "pair", "group"):
        return name.rsplit(":", 1)[0]
    return name


class Columns(dict):
    """``name -> (values, present)`` with the measurement facts the names do not carry (D9): ``window``, the
    *effective* analysis window of the event set (``None`` = unknown: every correlation it would give is then
    the worst case 1, never a default window); D11 (PAS 9): ``states``, ``name -> int8`` per row, the four
    states of :mod:`phonolab.surfaces` (PRESENT / ABSENT / UNMEASURABLE / EXCLUDED) kept through the whole flow
    -- the boolean ``present`` alone cannot tell an absent event from an unmeasurable one."""

    def __init__(self, *args, window: str | None = None, states: dict | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.window = window
        self.states = dict(states or {})

    def __reduce__(self):
        return (Columns, (dict(self),), {"window": self.window, "states": self.states})

    def update(self, other=(), **kwargs):
        super().update(other, **kwargs)
        self.states.update(getattr(other, "states", {}))

    def subset(self, names) -> "Columns":
        """The columns ``names`` with their states and the window."""
        names = [n for n in names if n in self]
        return Columns({n: self[n] for n in names}, window=self.window,
                       states={n: self.states[n] for n in names if n in self.states})

    def put(self, name: str, values: np.ndarray, states: np.ndarray) -> None:
        """Store a column from its values and its four-state codes (``present`` = PRESENT)."""
        states = np.asarray(states, dtype=np.int8)
        self[name] = (values, states == PRESENT)
        self.states[name] = states


def columns_window(columns) -> str | None:
    return getattr(columns, "window", None)


def column_states(columns, name: str) -> np.ndarray:
    """Four-state codes of one column (D11). A column stored without its states (a plain ``(values, present)``
    pair) has PRESENT where present and UNMEASURABLE elsewhere: an absence is never inferred from a missing
    value."""
    stored = getattr(columns, "states", {}).get(name)
    if stored is not None:
        return np.asarray(stored, dtype=np.int8)
    values, present = columns[name]
    present = np.asarray(present, dtype=bool) & np.isfinite(np.asarray(values, dtype=float))
    return np.where(present, PRESENT, UNMEASURABLE).astype(np.int8)


#: D11: precedence of the input states for a row where a relation is not PRESENT -- an excluded input excludes
#: the row; an absent input (a component that does not exist there) makes the relation absent; otherwise the
#: relation is UNMEASURABLE there (an input unmeasurable, or every input present and the operator refused it:
#: denominator / logarithm not distinguishable from zero, value not finite)
STATE_PRECEDENCE = (EXCLUDED, ABSENT, UNMEASURABLE)


def relation_states(relation: dict, columns, present: np.ndarray) -> np.ndarray:
    """Four-state codes of a relation per row (D11, :data:`STATE_PRECEDENCE`): PRESENT where it was evaluated;
    elsewhere EXCLUDED if any input is excluded, else ABSENT if any input is absent, else UNMEASURABLE."""
    present = np.asarray(present, dtype=bool)
    out = np.where(present, PRESENT, UNMEASURABLE).astype(np.int8)
    inputs = [column_states(columns, name) for name in relation["inputs"] if name in columns]
    if not inputs:
        return out
    stacked = np.vstack(inputs)
    for code in STATE_PRECEDENCE[:2][::-1]:                  # ABSENT first, EXCLUDED overrides it
        out[~present & np.any(stacked == code, axis=0)] = code
    return out


#: D11 (PAS 9, point 10): the fitted coefficients each operator's formula needs -- omitted, the formula would
#: change implicitly (power -> a log ratio with lambda 1, interaction -> a raw product)
COEFFICIENT_OPS = {"power": ("lambda",), "lin": ("lambda",), "interaction": ("medians",)}


class CoefficientsMissing(ValueError):
    """A relation evaluated without (or with other values of) the coefficients that define it."""


def coefficient_arguments(item: dict) -> dict:
    """The full definition of a fitted relation for :func:`evaluate`: ``lam``, ``lam_se``, ``medians``,
    ``medians_se`` from the item. Raises :class:`CoefficientsMissing` when the operator needs a coefficient the
    item does not carry (never a silent default)."""
    for key in COEFFICIENT_OPS.get(item.get("op"), ()):
        if item.get(key) is None:
            raise CoefficientsMissing(f"{item.get('name')}: {item.get('op')} needs its fitted {key}")
    return {"lam": item.get("lambda"), "lam_se": item.get("lambda_se"), "medians": item.get("medians"),
            "medians_se": item.get("medians_se")}


def evaluate_fitted(item: dict, columns: dict, duration: np.ndarray, *, with_uncertainty: bool = False,
                    duration_se: np.ndarray | None = None):
    """:func:`evaluate` of a fitted relation with every coefficient and its SE (D11): the same formula in
    discovery, held-out, counterexamples, coefficient audits, perturbations, the rare path and on RESUME."""
    return evaluate(item, columns, duration, with_uncertainty=with_uncertainty, duration_se=duration_se,
                    **coefficient_arguments(item))


def _check_coefficients(relation: dict, lam, lam_se, medians, medians_se) -> None:
    """A relation that carries fitted coefficients must be evaluated with exactly those (D11)."""
    def same(a, b) -> bool:
        if a is None or b is None:
            return a is None and b is None
        a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
        return a.shape == b.shape and bool(np.all((a == b) | (np.isnan(a) & np.isnan(b))))

    for key, given in (("lambda", lam), ("lambda_se", lam_se), ("medians", medians), ("medians_se", medians_se)):
        stored = relation.get(key)
        if stored is not None and not same(stored, given):
            raise CoefficientsMissing(f"{relation.get('name')}: evaluated with {key}={given!r}, defined with "
                                      f"{stored!r} (the formula would change implicitly)")


_CORR_GRID = 2048
#: unit roundoff of float64 and the largest number of floating-point operations of one operator (power:
#: 2 divisions, 2 logarithms, 1 product, 1 difference; relrate / distratio fewer): the bound
#: ``gamma_8 = 8 u / (1 - 8 u)`` of the rounding error relative to ``sum |g_i x_i|``
UNIT_ROUNDOFF = float(np.finfo(np.float64).eps) / 2
GAMMA_OPS = 8 * UNIT_ROUNDOFF / (1 - 8 * UNIT_ROUNDOFF)
#: D11: state of every evaluated row with respect to zero (``extra["value_state"]`` codes 0..4; -1 not present).
#: None of them removes the row: a zero may be exactly the relation under study
VALUE_STATES = ("DISTINCT_FROM_ZERO", "EXACT_ZERO", "NUMERICAL_CANCELLATION", "NOT_DISTINGUISHABLE_FROM_ZERO",
                "UNCERTAINTY_UNDETERMINED")


def _exact_zero(op: str, xs: list, lam: float, medians, magnitude: np.ndarray) -> np.ndarray:
    """Rows whose zero is exact on the stored inputs (D11): every term zero, or the operator's zero is an exact
    floating-point identity -- a difference of equal numbers is exactly 0 and only then (IEEE 754: ``a - b == 0``
    iff ``a == b``), ``log(x / x) = log(1) = 0`` exactly, ``0 / x = 0`` exactly. A zero reached through rounded
    products / quotients (``lin`` with lambda != 1, ``relrate``, sums of four inputs) is not exact."""
    exact = np.asarray(magnitude == 0)
    if op in ("diff", "per_duration", "reldiff") or (op == "lin" and lam == 1.0):
        exact = exact | (xs[1] == xs[0])
    elif op in ("logratio",) or (op == "power" and lam == 1.0):
        exact = exact | (xs[1] == xs[0])
    elif op == "ratio":
        exact = exact | (xs[1] == 0)
    elif op == "distratio":
        exact = exact | (xs[2] == xs[1])
    elif op == "interaction":
        m = medians or [0.0, 0.0]
        exact = exact | (xs[0] == m[0]) | (xs[1] == m[1])
    return exact


@lru_cache(maxsize=None)
def _window_pair(window: str, ratio: float, kind: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Two centred windows on a common grid spanning the longer one (``ratio`` = short / long length) and
    the time axis in units of the long window; ``kind`` frequency uses the window derivatives."""
    from .measurement import COSINE_WINDOWS

    coefficients = COSINE_WINDOWS[window]
    n = np.arange(_CORR_GRID) + 0.5
    u_long = n / _CORR_GRID
    u_short = (u_long - 0.5) / ratio + 0.5
    out = []
    for u in (u_long, u_short):
        inside = (u >= 0) & (u < 1)
        if kind == "frequency":
            w = sum(-(-1) ** k * a * k * np.sin(2 * np.pi * k * u) for k, a in enumerate(coefficients))
        else:
            w = sum((-1) ** k * a * np.cos(2 * np.pi * k * u) for k, a in enumerate(coefficients))
        out.append(np.where(inside, w, 0.0))
    return out[0], out[1], u_long


@lru_cache(maxsize=200000)
def _coefficient_correlation(window: str, ratio: float, cycles: float, kind: str) -> float:
    """``|sum w1 w2 e^(-i 2 pi d t)| / sqrt(sum w1^2 sum w2^2)``: correlation of the white-noise errors of
    two STFT coefficients of the same instant, windows of lengths in ``ratio`` (short / long), ``cycles`` =
    frequency separation times the long window."""
    w1, w2, u = _window_pair(window, ratio, kind)
    norm = math.sqrt(float(np.sum(w1 ** 2) * np.sum(w2 ** 2)))
    if norm <= 0:
        return 1.0
    return float(min(1.0, abs(np.sum(w1 * w2 * np.exp(-2j * np.pi * cycles * u))) / norm))


def _components_of(info: dict) -> tuple | None:
    if info["kind"] == "component":
        return (info["rank"],)
    if info["kind"] == "pair":
        return info["pair"]
    if info["kind"] == "group":
        return info["group"]
    return None


def input_correlation(name_a: str, name_b: str, columns: dict, rows: int) -> np.ndarray:
    """Per-row bound on |correlation| of the measurement errors of two inputs (D5; D9: never None).

    Every input of one row is measured on the samples of the same segment, so independence is never assumed.
    Inputs on component(s) of the same mode measured by STFT: the errors of two coefficients of one instant
    correlate as :func:`_coefficient_correlation` of their windows (the *effective* window of the event set,
    :class:`Columns`) at their frequency separation (the larger of the level- and frequency-type values; sign
    unknown, so the bound enters as a worst case). Same resolution and the same frequency gives 1 (the same
    physical component under two selectors), different resolutions give the overlap of the two windows. The
    bound is 1 (worst case: the correlation is not known) for a needed frequency that is not measured, an
    unknown window, two analysis modes of the same samples, and every other kind (bands, segment
    quantities, correspondences, aggregated stage C descriptors: derived from the same samples)."""
    worst = np.ones(rows)
    ia, ib = parse_feature(name_a), parse_feature(name_b)
    ca, cb = _components_of(ia), _components_of(ib)
    window = columns_window(columns)
    if ca is None or cb is None or ia["mode"] != ib["mode"] or window is None:
        return worst
    if not (ia["resolution"].startswith("res") and ib["resolution"].startswith("res")):
        return worst
    try:
        ta, tb = float(ia["resolution"][3:]) / 1000, float(ib["resolution"][3:]) / 1000
    except ValueError:
        return worst
    long_s, ratio = max(ta, tb), round(min(ta, tb) / max(ta, tb), 3)

    def freq(info, k):
        col = columns.get(f"{info['mode']}:{info['resolution']}:{info['selector']}{k}:f")
        if col is None:
            return np.full(rows, np.nan)
        return np.where(col[1], np.asarray(col[0], dtype=float), np.nan)

    bound = np.zeros(rows)
    for a in ca:
        for b in cb:
            fa, fb = freq(ia, a), freq(ib, b)
            cycles = np.round(np.abs(fa - fb) * long_s, 2)
            rho = np.ones(rows)
            known = np.isfinite(cycles)
            if known.any():
                unique, inverse = np.unique(cycles[known], return_inverse=True)
                table = np.array([max(_coefficient_correlation(window, ratio, float(c), "level"),
                                      _coefficient_correlation(window, ratio, float(c), "frequency"))
                                  for c in unique])
                rho[known] = table[inverse]
            bound = np.maximum(bound, rho)
    return bound


def _se_column(name: str, columns: dict) -> np.ndarray | None:
    """Per-row standard error of ``name``: NaN where the SE is not PRESENT, not finite or negative (a negative
    SE is not an uncertainty; an infinite one is kept: the row then carries no information)."""
    se, factor = se_name(name)
    if se is None or se not in columns:
        return None
    values, present = columns[se]
    values = np.asarray(values, dtype=float) * factor
    with np.errstate(invalid="ignore"):
        valid = np.asarray(present, dtype=bool) & ~np.isnan(values) & (values >= 0)
    return np.where(valid, values, np.nan)


def evaluate(relation: dict, columns: dict, duration: np.ndarray, lam: float | None = None, *,
             medians: list | None = None, with_uncertainty: bool = False, lam_se: float | None = None,
             medians_se: list | None = None, duration_se: np.ndarray | None = None):
    """Values and PRESENT mask of one relation (``columns[name] = (values, present)``); with
    ``with_uncertainty`` also a dict with the propagated standard error per row (``se``: measurement and
    coefficient errors; ``se_measurement``: inputs and duration only), the rows refused per reason, the
    denominator distance from zero (in its standard errors) and the condition number per row.

    ``lam_se`` / ``medians_se``: standard errors of fitted coefficients (``None`` with a fitted coefficient =
    unknown, the SE is then undetermined; a coefficient not given is the fixed value 1 / 0, exact).
    ``duration_se``: per-row SE of the duration (``None``: the labelled interval in samples, exact by
    definition -- reported as such)."""
    _check_coefficients(relation, lam, lam_se, medians, medians_se)
    if relation["op"] == "chain":
        out = _evaluate_chain(relation, columns, with_uncertainty)
        if with_uncertainty:
            out[2]["state"] = relation_states(relation, columns, out[1])
        return out
    xs = [np.asarray(columns[name][0], dtype=float) for name in relation["inputs"]]
    present = np.logical_and.reduce([columns[name][1] for name in relation["inputs"]])
    ses = [_se_column(name, columns) for name in relation["inputs"]]
    # a missing standard error is unknown, not zero (D5): it is NaN in every propagated quantity, and the
    # domain / denominator checks that need it say so instead of treating the input as exact
    known = [s if s is not None else np.full_like(xs[0], np.nan) for s in ses]
    for i in relation.get("exact") or ():
        known[i] = np.zeros_like(xs[0])                  # an exact offset (D8: the onset of an indexed event)
    propagated = all(s is not None or i in (relation.get("exact") or ()) for i, s in enumerate(ses))
    op = relation["op"]
    reasons = Counter()
    denominator = None
    denominators = []
    groups = [dependence_group(name) for name in relation["inputs"]]
    dependent = len(set(groups)) < len(groups)
    fitted_lambda = lam is not None
    fitted_medians = medians is not None

    def combine(i, j):
        """SE of a sum / difference of inputs i and j (a compound denominator) under their effective covariance
        (D11): ``sqrt(s_i^2 + s_j^2 + 2 rho s_i s_j)``, ``rho`` = 1 for one component (the same frames) and the
        per-row bound of :func:`input_correlation` otherwise (itself 1 where the dependence is not known: the
        conservative bound, the linear sum). Independence is never assumed."""
        rho = (np.ones(len(xs[0])) if groups[i] == groups[j]
               else input_correlation(relation["inputs"][i], relation["inputs"][j], columns, len(xs[0])))
        return np.sqrt(known[i] ** 2 + known[j] ** 2 + 2 * rho * known[i] * known[j])
    lam = 1.0 if lam is None else lam
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        if op == "diff":
            value = xs[1] - xs[0]
            grads = [-np.ones_like(value), np.ones_like(value)]
        elif op == "lin":
            value = xs[1] - lam * xs[0]
            grads = [-lam * np.ones_like(value), np.ones_like(value)]
        elif op == "logratio":
            value = np.log(xs[1] / xs[0])
            grads = [-1 / xs[0], 1 / xs[1]]
            denominator = (xs[0], known[0])
        elif op == "power":
            # dimensionless arguments: each magnitude divided by the explicit reference of its unit (the
            # reference only adds the constant (lambda - 1) log(ref): no variance share changes)
            ref = REFERENCE.get(feature_units(relation["inputs"][0]), 1.0)
            value = np.log(xs[1] / ref) - lam * np.log(xs[0] / ref)
            grads = [-lam / xs[0], 1 / xs[1]]
            denominator = (xs[0], known[0])
        elif op == "reldiff":
            total = xs[1] + xs[0]
            value = (xs[1] - xs[0]) / total
            grads = [-2 * xs[1] / total ** 2, 2 * xs[0] / total ** 2]
            denominator = (total, combine(0, 1))
        elif op == "ratio":
            value = xs[1] / xs[0]
            grads = [-xs[1] / xs[0] ** 2, 1 / xs[0]]
            denominator = (xs[0], known[0])
        elif op == "distratio":
            gap = xs[1] - xs[0]
            value = (xs[2] - xs[1]) / gap
            grads = [(xs[2] - xs[1]) / gap ** 2, -(xs[2] - xs[0]) / gap ** 2, 1 / gap]
            denominator = (gap, combine(0, 1))
        elif op == "relrate":
            value = xs[2] / xs[3] - xs[0] / xs[1]
            grads = [-1 / xs[1], xs[0] / xs[1] ** 2, 1 / xs[3], -xs[2] / xs[3] ** 2]
            # two denominators, each checked against its own uncertainty
            denominators = [(xs[1], known[1]), (xs[3], known[3])]
        elif op == "per_duration":
            value = (xs[1] - xs[0]) / duration
            grads = [-1 / duration, 1 / duration]
        elif op == "abs_per_duration":
            value = ((xs[2] + xs[3]) - (xs[0] + xs[1])) / duration
            grads = [-1 / duration, -1 / duration, 1 / duration, 1 / duration]
        elif op == "interaction":
            m = medians or [0.0, 0.0]
            value = (xs[0] - m[0]) * (xs[1] - m[1])
            grads = [xs[1] - m[1], xs[0] - m[0]]
        else:
            raise ValueError(op)
        # D9: fitted coefficients (gradient, SE; NaN = unknown) and the duration
        coefficients = []
        if op in ("lin", "power") and fitted_lambda:
            g_lam = -xs[0] if op == "lin" else -np.log(xs[0] / REFERENCE.get(feature_units(relation["inputs"][0]), 1.0))
            coefficients.append(("lambda", g_lam, math.nan if lam_se is None else float(lam_se)))
        if op == "interaction" and fitted_medians:
            mse = list(medians_se) if medians_se is not None else [math.nan, math.nan]
            coefficients.append(("median_0", -(xs[1] - m[1]), float(mse[0])))
            coefficients.append(("median_1", -(xs[0] - m[0]), float(mse[1])))
        duration_term = None
        if op in ("per_duration", "abs_per_duration"):
            d = np.asarray(duration, dtype=float)
            bad = present & ~(np.isfinite(d) & (d > 0))
            reasons["DURATION_NOT_POSITIVE"] += int(bad.sum())
            present = present & ~bad
            if duration_se is not None:
                duration_term = np.abs(value / d) * np.asarray(duration_se, dtype=float)
                denominators.append((d, np.asarray(duration_se, dtype=float)))
        independent = np.sqrt(sum((g * s) ** 2 for g, s in zip(grads, known)))
        # inputs measured on the same component (same frames, same STFT noise) may have correlated errors:
        # their contributions add linearly (worst case |rho| = 1), groups add in quadrature
        by_group = defaultdict(lambda: 0.0)
        for g, s, key in zip(grads, known, groups):
            by_group[key] = by_group[key] + np.abs(g * s)
        # D5: different groups measured on the same samples (other components of the same frames, the same
        # component at another resolution) correlate through the window spectra: worst-case cross terms
        keys = list(by_group)
        first = {key: relation["inputs"][groups.index(key)] for key in keys}
        variance = sum(v ** 2 for v in by_group.values())
        rho_max = 0.0
        for ga, gb in combinations(keys, 2):
            rho = input_correlation(first[ga], first[gb], columns, len(xs[0]))
            if rho is not None:
                variance = variance + 2 * rho * by_group[ga] * by_group[gb]
                rho_max = max(rho_max, float(np.nanmax(rho)) if rho.size else 0.0)
        correlated = dependent or rho_max > 0
        se = np.sqrt(variance) if correlated else independent
        # duration and coefficients: added linearly (no independence from the measurement errors assumed)
        se_measurement = se if duration_term is None else se + duration_term
        se = se_measurement
        for _, g, sc in coefficients:
            se = se + np.abs(g) * sc
        if op in ("logratio", "power", "reldiff"):
            # logarithm / positive-sum arguments distinguishable from zero
            for x, s in zip(xs[:2], known[:2]):
                missing = ~np.isfinite(s)
                # positive beyond twice its uncertainty; without an uncertainty only the sign can be checked
                bad = present & np.isfinite(x) & np.where(missing, ~(x > 0), ~(x > 2 * s))
                reasons["LOG_ARGUMENT_NOT_POSITIVE"] += int(bad.sum())
                reasons["LOG_ARGUMENT_UNCERTAINTY_MISSING"] += int((present & ~bad & missing).sum())
                present = present & ~bad
        distance = None
        if denominator is not None:
            denominators = [denominator]
        for d, sd in denominators:
            missing = ~np.isfinite(sd)
            z = np.abs(d) / np.where(sd > 0, sd, np.nan)
            distance = z if distance is None else np.fmin(distance, z)
            singular = present & ((d == 0) | (~missing & (np.abs(d) <= 2 * sd)))
            reasons["DENOMINATOR_NOT_DISTINGUISHABLE_FROM_ZERO"] += int(singular.sum())
            reasons["DENOMINATOR_UNCERTAINTY_MISSING"] += int((present & ~singular & missing).sum())
            present = present & ~singular
        magnitude = sum(np.abs(g * x) for g, x in zip(grads, xs))
        condition = magnitude / np.abs(value)
        # D11 (PAS 9): the floating-point error bound is part of the uncertainty (added linearly: an upper bound
        # whatever its correlation with the measurement error); no row is removed for it -- a zero may be the
        # relation itself. The four states near zero are kept apart (:data:`VALUE_STATES`)
        rounding = np.where(np.isfinite(magnitude), GAMMA_OPS * magnitude, np.inf)
        known_meas = np.isfinite(se_measurement) & (se_measurement > 0)
        dominated = present & known_meas & (rounding >= se_measurement)
        reasons["ROUNDING_DOMINATES_MEASUREMENT_ERROR"] += int(dominated.sum())
        se_measurement = se_measurement + rounding
        se = se + rounding
        exact = present & (value == 0) & _exact_zero(op, xs, lam, medians, magnitude)
        cancel = present & np.isfinite(value) & ~exact & (rounding >= np.abs(value))
        undetermined = present & ~exact & ~cancel & ~np.isfinite(se)
        near = present & ~exact & ~cancel & ~undetermined & (np.abs(value) <= 2 * se)
        value_state = np.full(len(value), -1, dtype=np.int8)
        value_state[present] = 0
        for code, mask in ((1, exact), (2, cancel), (3, near), (4, undetermined)):
            value_state[mask] = code
    finite = np.isfinite(value)
    reasons["NOT_FINITE"] += int((present & ~finite).sum())
    present = present & finite
    value_state[~present] = -1
    values = np.where(present, value, np.nan)
    if not with_uncertainty:
        return values, present
    se_rows = np.where(present, se, np.nan)
    return values, present, {"se": se_rows, "value_state": value_state,
                             "value_states": {VALUE_STATES[k]: int(np.sum(value_state == k))
                                              for k in range(len(VALUE_STATES))},
                             "state": relation_states(relation, columns, present),
                             "coefficients_used": {"lambda": None if op not in ("lin", "power") else lam,
                                                   "lambda_source": None if op not in ("lin", "power") else
                                                   ("GIVEN" if fitted_lambda else "FIXED_1"),
                                                   "medians_source": None if op != "interaction" else
                                                   ("GIVEN" if fitted_medians else "FIXED_0")},
                             "se_measurement": np.where(present, se_measurement, np.nan),
                             "se_independent": np.where(present, independent, np.nan),
                             "dependent_inputs": dependent or rho_max > 0, "input_rho_max": rho_max,
                             "propagated": propagated, "reasons": dict(reasons),
                             "coefficients": [(name, np.where(present, g, np.nan), sc) for name, g, sc in coefficients],
                             "duration_uncertainty": (None if op not in ("per_duration", "abs_per_duration")
                                                      else "PROPAGATED" if duration_se is not None else
                                                      "DEFINITIONAL: the labelled interval in samples (exact; the "
                                                      "alignment error is a property of the labels, not measured)"),
                             "denominator_z": None if distance is None else np.where(present, distance, np.nan),
                             "condition": np.where(present, condition, np.nan)}


def stability(values: np.ndarray, present: np.ndarray, extra: dict, rows: np.ndarray) -> dict:
    """Reliability (1 - measurement variance / total variance) judged on the *rows* (D9), condition numbers
    and the rows refused.

    Each row's SE is checked: finite (known), infinite (the row carries no information: the measurement
    variance is infinite) or NaN / missing (undetermined). Statuses: ``BOUNDED`` (event chains: every state
    asserted beyond the bounds), ``MEASURABLE`` (every row known, measurement variance below the total),
    ``UNMEASURABLE`` (measurement variance >= total, or an infinite SE), ``UNCERTAINTY_PARTIAL`` (some rows
    undetermined: the reliability on the known rows is reported, exploratory -- a subset chosen by the
    availability of the SE is not the relation), ``UNCERTAINTY_UNDETERMINED`` (no row known).

    The measurement variance is ``mean_rows (se_meas + sum_c |g_c - mean(g_c)| se_c)^2``: a coefficient error
    is common to every row, so only the variation of its gradient across the rows moves the variance shares
    (a constant shift does not); its term is added linearly to the measurement error (Minkowski: an upper
    bound whatever their correlation)."""
    take = present & rows
    out = {"rows": int(take.sum()), "refused": extra["reasons"], "uncertainty_propagated": extra["propagated"],
           "duration_uncertainty": extra.get("duration_uncertainty")}
    if extra.get("value_state") is not None:
        # D11: the rows near zero by state (exact equality / numerical cancellation / not distinct / undetermined)
        state = np.asarray(extra["value_state"])[take]
        out["value_states"] = {VALUE_STATES[k]: int(np.sum(state == k)) for k in range(len(VALUE_STATES))}
    if take.sum() < 3:
        out["status"] = "INSUFFICIENT"
        return out
    v = values[take]
    total = float(np.var(v))
    cond = extra["condition"][take]
    cond = cond[np.isfinite(cond)]
    out["condition_median"] = float(np.median(cond)) if len(cond) else None
    out["condition_p95"] = float(np.percentile(cond, 95)) if len(cond) else None
    se_meas = np.asarray(extra.get("se_measurement", extra["se"]), dtype=float)[take]
    spread = np.zeros(len(se_meas))
    coefficient_known = True
    for name, g, sc in extra.get("coefficients") or ():
        gt = np.asarray(g, dtype=float)[take]
        if not math.isfinite(sc):
            coefficient_known = False
            continue
        spread = spread + np.abs(gt - np.nanmean(gt)) * sc
    row_se = se_meas + spread
    known = np.isfinite(row_se)
    infinite = np.isinf(row_se)
    undetermined = ~known & ~infinite
    if not coefficient_known:
        undetermined = np.ones(len(row_se), dtype=bool)
        known[:] = False
    out.update({"se_rows_known": int(known.sum()), "se_rows_infinite": int(infinite.sum()),
                "se_rows_undetermined": int(undetermined.sum()), "coefficients_uncertainty_known": coefficient_known})
    out["dependent_inputs"] = bool(extra.get("dependent_inputs"))
    if extra.get("bounded") and extra["propagated"] and not undetermined.any():
        out["status"], out["reliability"] = "BOUNDED", None
        return out
    if infinite.any():
        out["measurement_variance_fraction"], out["reliability"] = math.inf, -math.inf
        out["status"] = "UNMEASURABLE"
        out["reason"] = "infinite standard error on some rows (no information there)"
        return out
    if not known.any():
        out["reliability"] = None
        out["status"] = "UNCERTAINTY_UNDETERMINED"
        return out

    def reliability(mask):
        part = v[mask]
        tot = float(np.var(part)) if len(part) >= 3 else math.nan
        noise = float(np.mean(row_se[mask] ** 2))
        return noise, tot

    if undetermined.any():
        noise, tot = reliability(known)
        out["reliability_known_rows"] = (1 - noise / tot) if math.isfinite(tot) and tot > 0 else None
        out["reliability"] = None
        out["status"] = "UNCERTAINTY_PARTIAL"
        return out
    noise = float(np.mean(row_se ** 2))
    out["measurement_variance_fraction"] = noise / total if total > 0 else math.inf
    out["reliability"] = 1 - noise / total if total > 0 else -math.inf
    if extra.get("se_independent") is not None and extra.get("dependent_inputs"):
        independent = np.asarray(extra["se_independent"], dtype=float)[take]
        out["reliability_if_independent"] = (1 - float(np.mean(independent ** 2)) / total
                                             if total > 0 and np.all(np.isfinite(independent)) else None)
    out["status"] = "UNMEASURABLE" if (total <= 0 or noise >= total) else "MEASURABLE"
    return out


#: acoustic classes of a relation (D9, requirement 26): kept apart in every selection and report
ACOUSTIC_CLASSES = ("ACOUSTICALLY_RELIABLE", "EXPLORATORY_UNCERTAINTY_UNKNOWN", "UNMEASURABLE", "INSUFFICIENT")


def acoustic_class(numeric: dict) -> str:
    """``ACOUSTICALLY_RELIABLE``: every row has a known SE and the measurement variance stays below the total
    (or a bounded state); ``EXPLORATORY_UNCERTAINTY_UNKNOWN``: the uncertainty is undetermined on some or
    all rows (or a fitted coefficient has no SE) -- the relation can be examined statistically, it is not an
    acoustically reliable measurement; ``UNMEASURABLE``; ``INSUFFICIENT`` (fewer than 3 rows)."""
    status = numeric.get("status")
    if status in ("MEASURABLE", "BOUNDED"):
        return "ACOUSTICALLY_RELIABLE"
    if status in ("UNCERTAINTY_PARTIAL", "UNCERTAINTY_UNDETERMINED"):
        return "EXPLORATORY_UNCERTAINTY_UNKNOWN"
    if status == "UNMEASURABLE":
        return "UNMEASURABLE"
    return "INSUFFICIENT"


def extreme_audit(values: np.ndarray, present: np.ndarray, extra: dict, rows: np.ndarray,
                  ambiguous: np.ndarray | None = None) -> dict:
    """Classification of the extreme values (robust |z| > :data:`EXTREME_Z`; nothing is removed):
    NEAR_SINGULARITY (denominator within 4 standard errors of zero), WITHIN_OWN_UNCERTAINTY (the distance from
    the median is below twice the propagated standard error), ASSOCIATION_AMBIGUOUS (an input component
    changed frequency order with another), REAL_EXTREME (none of these)."""
    take = np.flatnonzero(present & rows)
    if len(take) < 5:
        return {"extremes": 0}
    v = values[take]
    median = float(np.median(v))
    mad = 1.4826 * float(np.median(np.abs(v - median)))
    if mad <= 0:
        spread = float(np.std(v))
        if spread <= 0:
            return {"extremes": 0}
        mad = spread
    z = (v - median) / mad
    extreme = take[np.abs(z) > EXTREME_Z]
    counts = Counter()
    for r in extreme:
        dz = extra.get("denominator_z")
        if dz is not None and np.isfinite(dz[r]) and dz[r] < 4:
            counts["NEAR_SINGULARITY"] += 1
        elif np.isfinite(extra["se"][r]) and abs(values[r] - median) < 2 * extra["se"][r]:
            counts["WITHIN_OWN_UNCERTAINTY"] += 1
        elif ambiguous is not None and ambiguous[r]:
            counts["ASSOCIATION_AMBIGUOUS"] += 1
        else:
            counts["REAL_EXTREME"] += 1
    return {"extremes": int(len(extreme)), "fraction": float(len(extreme) / len(take)), "by_kind": dict(counts),
            "rows": extreme.tolist()[:20]}


def ambiguity(relation: dict, columns: dict) -> np.ndarray | None:
    """Rows where an input component changed frequency order with another one (its ``cross_count`` > 0)."""
    flags = None
    for name in relation["inputs"]:
        info = parse_feature(name)
        if info["kind"] != "component":
            continue
        cross = name.rsplit(":", 1)[0] + ":cross_count"
        if cross in columns:
            values, present = columns[cross]
            mask = present & (values > 0)
            flags = mask if flags is None else (flags | mask)
    return flags


def fingerprint(values: np.ndarray, present: np.ndarray) -> str | None:
    """Hash of the affinely normalised values (sign included up to a flip): equal fingerprints have
    identical variance shares."""
    v = values[present]
    if len(v) < 3 or np.std(v) <= 0:
        return None
    z = (v - v.mean()) / v.std()
    first = z[np.flatnonzero(np.abs(z) > 1e-9)[0]]
    z = np.round(z * np.sign(first), 9) + 0.0
    return hashlib.sha1(np.packbits(present).tobytes() + z.tobytes()).hexdigest()


__all__ = ["UNITS", "OPERATORS", "NOT_GENERATED", "EXTREME_Z", "generate", "evaluate", "stability", "Columns",
           "columns_window", "column_states", "relation_states", "STATE_PRECEDENCE", "COEFFICIENT_OPS",
           "CoefficientsMissing", "coefficient_arguments", "evaluate_fitted", "VALUE_STATES", "acoustic_class", "ACOUSTIC_CLASSES", "UNIT_ROUNDOFF", "GAMMA_OPS",
           "extreme_audit", "ambiguity", "fingerprint", "se_name", "scale_of", "EVENT_TIMES", "chain_events",
           "canonical_chain", "chain_relation", "ChainSpace", "lazy_families", "lazy_coverage"]
