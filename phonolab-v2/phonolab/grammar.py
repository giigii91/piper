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
``chain``          ``+1`` / ``-1`` if every consecutive order    event orders (+1, 0, -1) of 2, 3, 4 ... events
                   agrees, else ``0``
``interaction``    ``(a - m_a)(b - m_b)``                        dimensionless signed (medians fitted)
=================  ==========================================  ===============================================

dB values are interval-scale (their reference is arbitrary): they are never multiplied, divided or put in a
logarithm. Coefficients (``lambda``, medians) are fitted on the *discovery* units only (never constants
chosen by hand, never phoneme specific). Equivalent expressions are removed: antisymmetric operators are
canonical in their input order (a sign flip leaves every variance share unchanged), and expressions whose
discovery values are affinely identical are dropped (numeric fingerprint).

Numerical stability (:func:`evaluate`): input standard errors (the ``*_se`` features of
:mod:`phonolab.events`, independence assumed) are propagated by the delta method; a row whose denominator
is not distinguishable from zero (``|d| <= 2 se_d``) or whose logarithm argument is not distinguishable
from a non-positive value is UNMEASURABLE (never a clipped epsilon); per-row condition numbers are
reported; a relation whose propagated measurement variance reaches its total variance is UNMEASURABLE as a
whole (reliability <= 0). Extremes are never removed: :func:`extreme_audit` classifies each one as near a
singularity, inside its own uncertainty, a possible component-association error, or a real extreme.
"""

from __future__ import annotations

import hashlib
import math
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations

import numpy as np

from .events import GROUP_EVENTS, ORDERS, _alt_base, _group_base, parse_feature, feature_units
from .trajectory import SHAPE_INDEXED

#: unit -> (dimension exponents (s, dB), scale): "ratio" (positive, true zero), "interval" (arbitrary
#: reference), "signed" (any sign, true zero), "order" (+1 / 0 / -1)
UNITS = {"Hz": ((-1, 0), "ratio"), "s": ((1, 0), "ratio"), "dB": ((0, 1), "interval"), "Hz/s": ((-2, 0), "signed"),
         "Hz/s^2": ((-3, 0), "signed"), "Hz/s^3": ((-4, 0), "signed"), "dB/s": ((-1, 1), "signed"),
         "dB/s^2": ((-2, 1), "signed"), "dB/s^3": ((-3, 1), "signed"),
         "1": ((0, 0), "signed"), "1/s": ((-1, 0), "signed"), "1/s^2": ((-2, 0), "signed"),
         "1/s^3": ((-3, 0), "signed"), "order": ((0, 0), "order"),
         "count": ((0, 0), "ratio"),
         # stage C aggregated descriptors (units of their names; kHz = 1000 / s, an octave is dimensionless)
         "ms": ((1, 0), "ratio"), "1/ms": ((-1, 0), "signed"), "Hz/ms": ((-2, 0), "signed"),
         "dB/oct": ((0, 1), "signed"), "dB/kHz": ((1, 1), "signed"), "dB/kHz^2": ((2, 1), "signed"),
         "dB/(s kHz)": ((0, 1), "signed")}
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
          "cross": {"lf", "dL", "dfs", "alt_lf", "alt_dL"}, "segment": {"region_centroid_hz"}}
#: explicit references of the logarithms of dimensional magnitudes (``log(x / ref)``, requirement 25)
REFERENCE = {"Hz": 1000.0, "s": 1.0, "count": 1.0}
#: robust |z| beyond which a value is listed by the extreme audit (diagnostic only: nothing is removed)
EXTREME_Z = 5.0
OPERATORS = ("diff", "logratio", "reldiff", "ratio", "power", "lin", "distratio", "relrate", "per_duration", "chain",
             "interaction")
#: families described in docs/ARHITECTURA-INVARIANTI.md that this grammar does not generate yet (stage)
NOT_GENERATED = {"conditions / inequalities / AND-OR with fitted thresholds": "F",
                 "deep compositions and AND / OR optimisation of relations": "F-G",
                 "spectral-surface operators (gradients, edges, split / merge)": "E",
                 "automatically discovered spectral intervals": "E",
                 "integrals / accumulated energy over sub-intervals": "E",
                 "compositions of depth > 2 (except event chains)": "F"}


def scale_of(name: str) -> tuple[str, str]:
    unit = feature_units(name)
    return unit, UNITS.get(unit, ((0, 0), "unknown"))[1]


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
    """Every typed candidate relation over ``names`` (definitions only; no fixed rank or band span).

    Event chains of three and more events are built progressively by :func:`extend_chains`."""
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
        for (q, kind, idx), ranks in sorted(indexed.items()):
            prop = f"{q}{kind}{idx}_t"
            for a, b in combinations(sorted(ranks), 2):
                out.append(_rel(f"{base}:({prop}{b}-{prop}{a})/duration", "per_duration", [ranks[a], ranks[b]],
                                "indexed event timing"))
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
    # event successions of two events are the pair orders themselves; chains of three events here. Two orders
    # chain when the event of the middle component is the same one (``o_on_max`` a~b: on(a) vs max(b), then
    # ``o_max`` b~c: max(b) vs max(c) -> on(a) < max(b) < max(c)); mixed chains are named by their orders
    by_stem = defaultdict(dict)
    for (mode, res, selector, prop), found in pairs.items():
        if prop in ORDER_EVENTS:
            by_stem[(mode, res, selector)][prop] = found
    for (mode, res, selector), props in by_stem.items():
        for p1, found1 in props.items():
            for p2, found2 in props.items():
                if ORDER_EVENTS[p1][1] != ORDER_EVENTS[p2][0]:
                    continue
                for (a, b), first in found1.items():
                    for (b2, c), second in found2.items():
                        if b2 == b and c > b:
                            out.append(_rel(_chain_name(mode, res, selector, [a, b, c], [p1, p2]), "chain",
                                            [first, second], "event succession", events=3, orders=[p1, p2]))
    return [r for r in out if _typed(r)]


def inventory(names: list[str], relations: list[dict] | None = None) -> dict:
    """Inventory of the grammar over ``names`` (D5): per operator and per family the relations generated and
    how many of them carry a propagated SE (every input has its SE feature); and every measured property
    that enters no relation at all, by kind and property -- what the grammar cannot yet say anything about
    is listed, never hidden. ``relations`` defaults to :func:`generate` (chains of 3 events included)."""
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
    for name in names:
        if name in used:
            continue
        info = parse_feature(name)
        prop = info["property"] or ""
        if prop.endswith("_se") or prop.endswith("_ub"):
            continue                                       # uncertainties enter through their value
        match = SHAPE_INDEXED.match(prop)
        unused[f"{info['kind']}:{match.group(1) + match.group(2) + '<k>_' + match.group(4) if match else prop}"] += 1
    return {"relations": len(relations), "by_operator": dict(by_op.most_common()),
            "by_family": {f: dict(c) for f, c in sorted(by_family.items())},
            "inputs_used": len(used & pool), "features": len(pool),
            "features_in_no_relation": sum(unused.values()),
            "properties_in_no_relation": dict(unused.most_common()), "not_generated": NOT_GENERATED}


#: order property -> (event of the first component, event of the second component)
ORDER_EVENTS = {key: (ea, eb) for key, ea, eb in ORDERS}


def _chain_name(mode, res, selector, indices, orders) -> str:
    props = orders[0] if len(set(orders)) == 1 else "+".join(orders)
    return f"{mode}:{res}:{selector}{'<'.join(map(str, indices))}:{props}"


def extend_chains(relations: list[dict], names: set) -> list[dict]:
    """Chains of k + 1 events from chosen chains of k events (progressive combination); the next order must
    start with the event the chain ends with (mixed orders allowed, as in :func:`generate`)."""
    out = []
    # every continuation present among the names (D5: no limit on the rank of the next component)
    following: dict = defaultdict(list)
    for name in names:
        info = parse_feature(name)
        if info["kind"] == "pair" and info["property"] in ORDER_EVENTS:
            stem = name.rsplit(":", 2)[0]
            following[(stem, info["selector"], info["pair"][0], info["property"])].append(info["pair"][1])
    for rel in relations:
        if rel["op"] != "chain":
            continue
        inputs = [parse_feature(name) for name in rel["inputs"]]
        last = inputs[-1]
        orders = rel.get("orders") or [item["property"] for item in inputs]
        indices = [inputs[0]["pair"][0]] + [item["pair"][1] for item in inputs]
        b = last["pair"][1]
        stem = rel["inputs"][-1].rsplit(":", 2)[0]
        end_event = ORDER_EVENTS.get(last["property"], (None, None))[1]
        for prop, (start_event, _) in ORDER_EVENTS.items():
            if start_event != end_event:
                continue
            for c in sorted(following.get((stem, last["selector"], b, prop), ())):
                nxt = f"{stem}:{last['selector']}{b}~{c}:{prop}"
                if c > b and nxt in names:
                    out.append(_rel(_chain_name(last["mode"], last["resolution"], last["selector"], indices + [c],
                                                orders + [prop]), "chain", rel["inputs"] + [nxt], "event succession",
                                    events=rel.get("events", len(rel["inputs"]) + 1) + 1, orders=orders + [prop]))
    return out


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
    if op == "chain":
        return all(k == "order" for k in kinds)
    if op == "interaction":
        return all(UNITS[u][0] == (0, 0) or u in ("1/s",) for u in units) and "interval" not in kinds
    return False


# ----------------------------------------------------------------------------------------- evaluation

def dependence_group(name: str) -> str:
    """Inputs with the same group are measured on the same component (or the same pair / segment
    quantity) of the same mode and resolution: their measurement errors may be correlated."""
    info = parse_feature(name)
    if info["kind"] in ("component", "pair", "group"):
        return name.rsplit(":", 1)[0]
    return name


#: window assumed for the inputs' STFT (the names do not carry it; MeasureConfig default)
DEFAULT_WINDOW = "blackman-harris"
_CORR_GRID = 2048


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


def input_correlation(name_a: str, name_b: str, columns: dict, rows: int) -> np.ndarray | None:
    """Per-row bound on |correlation| of the measurement errors of two inputs (D5; D4 used only the name).

    Inputs on component(s) of the same mode measured by STFT share samples: the errors of two coefficients
    of one instant correlate as :func:`_coefficient_correlation` of their windows at their frequency
    separation (the larger of the level- and frequency-type values; sign unknown, so the bound enters as a
    worst case). Same resolution and the same frequency gives 1 (the same physical component under two
    selectors), different resolutions give the overlap of the two windows. A needed frequency that is not
    measured gives the bound 1. None: no shared measurement is known (other kinds, other modes)."""
    ia, ib = parse_feature(name_a), parse_feature(name_b)
    ca, cb = _components_of(ia), _components_of(ib)
    if ca is None or cb is None or ia["mode"] != ib["mode"]:
        return None
    if not (ia["resolution"].startswith("res") and ib["resolution"].startswith("res")):
        return None
    try:
        ta, tb = float(ia["resolution"][3:]) / 1000, float(ib["resolution"][3:]) / 1000
    except ValueError:
        return None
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
                table = np.array([max(_coefficient_correlation(DEFAULT_WINDOW, ratio, float(c), "level"),
                                      _coefficient_correlation(DEFAULT_WINDOW, ratio, float(c), "frequency"))
                                  for c in unique])
                rho[known] = table[inverse]
            bound = np.maximum(bound, rho)
    return bound


def _se_column(name: str, columns: dict) -> np.ndarray | None:
    se, factor = se_name(name)
    if se is None or se not in columns:
        return None
    values, present = columns[se]
    return np.where(present, values * factor, np.nan)


def evaluate(relation: dict, columns: dict, duration: np.ndarray, lam: float | None = None, *,
             medians: list | None = None, with_uncertainty: bool = False):
    """Values and PRESENT mask of one relation (``columns[name] = (values, present)``); with
    ``with_uncertainty`` also a dict with the propagated standard error, the rows refused per reason, the
    denominator distance from zero (in its standard errors) and the condition number per row."""
    xs = [np.asarray(columns[name][0], dtype=float) for name in relation["inputs"]]
    present = np.logical_and.reduce([columns[name][1] for name in relation["inputs"]])
    ses = [_se_column(name, columns) for name in relation["inputs"]]
    # a missing standard error is unknown, not zero (D5): it is NaN in every propagated quantity, and the
    # domain / denominator checks that need it say so instead of treating the input as exact
    known = [s if s is not None else np.full_like(xs[0], np.nan) for s in ses]
    propagated = all(s is not None for s in ses)
    op = relation["op"]
    reasons = Counter()
    denominator = None
    denominators = []
    groups = [dependence_group(name) for name in relation["inputs"]]
    dependent = len(set(groups)) < len(groups)

    def combine(i, j):
        """SE of a sum / difference of inputs i and j: quadrature if independent, |rho| = 1 bound otherwise."""
        return known[i] + known[j] if groups[i] == groups[j] else np.hypot(known[i], known[j])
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
        elif op == "chain":
            # distinct states (D5): +1 / -1 every link in one direction (a strict succession), 0 every link
            # simultaneous, 2 mixed (directions or simultaneity differ between links); a chain with a link
            # missing is incomplete (not present, counted)
            stacked = np.vstack(xs)
            value = np.where(np.all(stacked == 1, axis=0), 1.0, np.where(np.all(stacked == -1, axis=0), -1.0,
                             np.where(np.all(stacked == 0, axis=0), 0.0, 2.0)))
            grads = [np.zeros_like(value) for _ in xs]
            some = np.logical_or.reduce([columns[name][1] for name in relation["inputs"]])
            reasons["CHAIN_INCOMPLETE"] += int((some & ~present).sum())
            reasons["CHAIN_MIXED"] += int((present & (value == 2.0)).sum())
            reasons["CHAIN_SIMULTANEOUS"] += int((present & (value == 0.0)).sum())
        elif op == "interaction":
            m = medians or [0.0, 0.0]
            value = (xs[0] - m[0]) * (xs[1] - m[1])
            grads = [xs[1] - m[1], xs[0] - m[0]]
        else:
            raise ValueError(op)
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
        condition = sum(np.abs(g * x) for g, x in zip(grads, xs)) / np.abs(value)
    finite = np.isfinite(value)
    reasons["NOT_FINITE"] += int((present & ~finite).sum())
    present = present & finite
    values = np.where(present, value, np.nan)
    if not with_uncertainty:
        return values, present
    return values, present, {"se": np.where(present, se, np.nan), "se_independent": np.where(present, independent, np.nan),
                             "dependent_inputs": dependent or rho_max > 0, "input_rho_max": rho_max,
                             "propagated": propagated, "reasons": dict(reasons),
                             "denominator_z": None if distance is None else np.where(present, distance, np.nan),
                             "condition": np.where(present, condition, np.nan)}


def stability(values: np.ndarray, present: np.ndarray, extra: dict, rows: np.ndarray) -> dict:
    """Reliability (1 - measurement variance / total variance), condition numbers and the rows refused."""
    take = present & rows
    out = {"rows": int(take.sum()), "refused": extra["reasons"], "uncertainty_propagated": extra["propagated"]}
    if take.sum() < 3:
        out["status"] = "INSUFFICIENT"
        return out
    v = values[take]
    total = float(np.var(v))
    cond = extra["condition"][take]
    cond = cond[np.isfinite(cond)]
    out["condition_median"] = float(np.median(cond)) if len(cond) else None
    out["condition_p95"] = float(np.percentile(cond, 95)) if len(cond) else None
    if extra["propagated"]:
        noise = float(np.nanmean(extra["se"][take] ** 2))
        out["measurement_variance_fraction"] = noise / total if total > 0 else math.inf
        out["reliability"] = 1 - noise / total if total > 0 else -math.inf
        out["dependent_inputs"] = bool(extra.get("dependent_inputs"))
        if extra.get("se_independent") is not None and extra.get("dependent_inputs"):
            out["reliability_if_independent"] = 1 - float(np.nanmean(extra["se_independent"][take] ** 2)) / total if total > 0 else -math.inf
        out["status"] = "UNMEASURABLE" if (total <= 0 or noise >= total) else "MEASURABLE"
    else:
        out["reliability"] = None
        out["status"] = "UNCERTAINTY_UNDETERMINED"
    return out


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
        elif extra["propagated"] and np.isfinite(extra["se"][r]) and abs(values[r] - median) < 2 * extra["se"][r]:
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


__all__ = ["UNITS", "OPERATORS", "NOT_GENERATED", "EXTREME_Z", "generate", "extend_chains", "evaluate", "stability",
           "extreme_audit", "ambiguity", "fingerprint", "se_name", "scale_of"]
