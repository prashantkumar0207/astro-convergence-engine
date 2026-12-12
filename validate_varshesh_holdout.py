"""Independent VARSHESH_V1 validator (ADR-0156 s5.9: V1 to V3 and V6's references; s5.10's holdout).

The expected values below import nothing from engine. They are built by routes other than the engine's:
- the five candidates from the P2 validator's own tables (the domicile rulers from the witness's T1, the triplicity from T8), with the
  natal sign scanned from the natal ascendant itself, not recovered from the Muntha;
- the aspect by place and the N3 value from the P3 validator's references (its place count and its table-row N3);
- the strength from the P2 validator's own evaluation of the witness tables;
- the chain written as a ranking (sort the candidates; read the top group), not as the engine's sequence of tests;
- the possible set of V1(c) by brute force: every combination of the interval ends, the limit 5 and the midpoints between them, which
  realizes every order of the values that the chain can distinguish;
- the holdout by a dense joint scan: birth times across the natal window, each paired with its return instant by linear interpolation of
  [r0, r1], at most 30 seconds a sample, with the natal ascendant, the Varsha Lagna, day or night, the planets, the strengths and the
  N3 values computed at each sample.
Positions and returns come from VARSHA_RECORD_V1's independent validator.

    python validate_varshesh_holdout.py               # compare the production module with the references
    python validate_varshesh_holdout.py --references   # JSON of the independent results; the engine is never imported
"""

import hashlib
import json
import math
import random
import sys
import tempfile
from fractions import Fraction as F
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import swisseph as swe  # noqa: E402

import validate_tajika_aspect_holdout as aspect_validator  # noqa: E402
import validate_tajika_dignity_holdout as dignity_validator  # noqa: E402
import validate_varsha_record_holdout as annual_validator  # noqa: E402

SEED = "e9c360b18e948146bd76bf8b1c11656aeec0d69b"
LABEL = "varshesh"
ROLES = ("natal_lagna_lord", "varsha_lagna_lord", "muntha_lord", "triplicity_lord", "day_night_lord")
PLANETS = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
WEAK = F(5)
STEPS = ("ALL_WEAK_MUNTHA_LORD", "STRONGEST_ASPECTING", "GREATER_ASPECT", "EQUAL_MUNTHA_LORD", "STRONGEST_NO_ASPECT",
         "NO_ASPECT_TIE_MUNTHA_LORD")
NONE = "NO_UNIQUE_RESULT"
VOCABULARY = {f"{s};{p}" for s in STEPS for p in PLANETS} | {NONE}
FORBIDDEN = ("death", "mrityu", "marana")
#: ADR-0150 s3.4 and s3.6 as stated there, with the ascendant's bound (asserted equal to P1's when the engine is compared).
P1_RATE_BOUNDS = {**aspect_validator.P1_RATE_BOUNDS, "ascendant": 1700.0}
P1_ETA = aspect_validator.P1_ETA
#: s5.9 V6(b): at most 30 seconds a sample.
STEP_DAYS = 30.0 / 86400.0
#: s5.9 V6(c).
LONGITUDE_MARGIN = 0.01
VALUE_MARGIN = 0.001
CHAIN_CASES = 20000
INTERVAL_CASES = 400
FREEZE = ROOT / "reports" / "varshesh_v1" / "freeze.json"
DOMICILE = dignity_validator.TABLES["domicile"]
TRIPLICITY = dignity_validator.TABLES["triplicity"]
ASPECT_PLACES = frozenset(aspect_validator.TABLES["places"])


def fs(value):
    value = F(value)
    return f"{value.numerator}/{value.denominator}" if value.denominator != 1 else str(value.numerator)


# ------------------------------------------------------------------------------------------------- the references


def roles_of(natal, lagna, muntha, day_night, sun, moon):
    light = sun if day_night == "day" else moon
    return {"natal_lagna_lord": DOMICILE[natal], "varsha_lagna_lord": DOMICILE[lagna], "muntha_lord": DOMICILE[muntha],
            "triplicity_lord": TRIPLICITY[lagna][0 if day_night == "day" else 1], "day_night_lord": DOMICILE[light]}


def chain(roles, s, flags, v):
    """L1 with P4-W first and P4-T, as a ranking: the value only."""

    pool = sorted(set(roles.values()))
    m = roles["muntha_lord"]
    if max(s[p] for p in pool) <= WEAK:
        return f"ALL_WEAK_MUNTHA_LORD;{m}"
    aspecting = [p for p in pool if flags[p]]
    ranked = sorted(aspecting or pool, key=lambda p: s[p], reverse=True)
    top = [p for p in ranked if s[p] == s[ranked[0]]]
    if aspecting:
        if len(top) == 1:
            return f"STRONGEST_ASPECTING;{top[0]}"
        by_value = sorted(top, key=lambda p: v[p], reverse=True)
        greater = [p for p in by_value if v[p] == v[by_value[0]]]
        return f"GREATER_ASPECT;{greater[0]}" if len(greater) == 1 else f"EQUAL_MUNTHA_LORD;{m}"
    if len(top) == 1:
        return f"STRONGEST_NO_ASPECT;{top[0]}"
    return f"NO_ASPECT_TIE_MUNTHA_LORD;{m}" if m in top else NONE


def points(low, high, critical):
    inside = sorted({c for c in critical if low <= c <= high} | {low, high})
    return inside + [(a + b) / 2 for a, b in zip(inside, inside[1:])]


def brute(roles, s_bounds, flags, v_bounds):
    """Every value of the chain over the closed intervals, by enumeration of the order-realizing points."""

    pool = sorted(set(roles.values()))
    critical = {WEAK} | {x for b in s_bounds.values() for x in b}
    s_points = {p: points(*s_bounds[p], critical) for p in pool}
    v_critical = {x for b in v_bounds.values() for x in b}
    v_points = {p: points(*v_bounds[p], v_critical) for p in v_bounds}
    found = set()
    aspecting = [p for p in pool if flags[p]]
    for combo in product(*(s_points[p] for p in pool)):
        s = dict(zip(pool, combo))
        top = max(s[p] for p in aspecting) if aspecting else None
        tied = [p for p in aspecting if s[p] == top]
        if aspecting and len(tied) > 1 and max(s.values()) > WEAK:
            for values in product(*(v_points[p] for p in tied)):
                found.add(chain(roles, s, flags, dict(zip(tied, values))))
        else:
            found.add(chain(roles, s, flags, {}))
    return sorted(found)


def chain_cases():
    """V1(b): CHAIN_CASES seeded cases, strengths and values from small grids that force ties and the value 5."""

    rng = random.Random(f"{SEED}:{LABEL}:chain")
    grid = [F(k, 2) for k in range(6, 15)] + [F(5)] * 3
    values = [F(k * 5) for k in range(0, 13)]
    found = []
    for _ in range(CHAIN_CASES):
        roles = {r: rng.choice(PLANETS) for r in ROLES}
        pool = sorted(set(roles.values()))
        s = {p: rng.choice(grid) for p in pool}
        flags = {p: rng.random() < 0.4 for p in pool}
        v = {p: rng.choice(values[:4]) if rng.random() < 0.5 else rng.choice(values) for p in pool if flags[p]}
        found.append({"roles": roles, "strengths": {p: fs(x) for p, x in s.items()}, "aspects": flags,
                      "values": {p: fs(x) for p, x in v.items()}, "expected": chain(roles, s, flags, v)})
    return found


def interval_cases():
    """V1(c): INTERVAL_CASES seeded interval cases with two to four candidates, and their brute-force possible sets."""

    rng = random.Random(f"{SEED}:{LABEL}:intervals")
    grid = [F(k, 2) for k in range(6, 15)]
    found = []
    for _ in range(INTERVAL_CASES):
        pool = rng.sample(PLANETS, rng.randrange(2, 5))
        roles = {r: (pool[k] if k < len(pool) else rng.choice(pool)) for k, r in enumerate(ROLES)}
        roles = dict(zip(ROLES, rng.sample(list(roles.values()), 5)))
        pool = sorted(set(roles.values()))
        s = {p: tuple(sorted(rng.sample(grid, 2))) if rng.random() < 0.8 else (rng.choice(grid),) * 2 for p in pool}
        flags = {p: rng.random() < 0.5 for p in pool}
        v = {p: tuple(sorted((F(rng.randrange(0, 7) * 10), F(rng.randrange(0, 7) * 10)))) for p in pool if flags[p]}
        found.append({"roles": roles, "strengths": {p: [fs(a), fs(b)] for p, (a, b) in s.items()}, "aspects": flags,
                      "values": {p: [fs(a), fs(b)] for p, (a, b) in v.items()}, "expected": brute(roles, s, flags, v)})
    return found


def candidate_digest():
    """V2(a): SHA-256 of every input's five candidates, one line per input, in input order (497664 lines)."""

    digest = hashlib.sha256()
    count = 0
    for natal, lagna, muntha, day_night, sun, moon in product(range(12), range(12), range(12), ("day", "night"), range(12),
                                                               range(12)):
        roles = roles_of(natal, lagna, muntha, day_night, sun, moon)
        digest.update(f"{natal},{lagna},{muntha},{day_night},{sun},{moon}:{','.join(roles[r] for r in ROLES)}\n".encode())
        count += 1
    return {"lines": count, "sha256": digest.hexdigest()}


# ------------------------------------------------------------------------------------------------------ the holdout


def year_at(t, u, years, latitude, longitude):
    """Every quantity of the chain at natal instant t and return instant u."""

    natal = annual_validator.ascendant(t, latitude, longitude)
    rising = annual_validator.ascendant(u, latitude, longitude)
    where = {p: annual_validator.planet(u, aspect_validator.BODIES[p]) for p in PLANETS}
    day_night = annual_validator.day_night(where["Sun"], rising)
    natal_sign, lagna = annual_validator.sign(natal), annual_validator.sign(rising)
    muntha = (natal_sign + years) % 12
    roles = roles_of(natal_sign, lagna, muntha, day_night, annual_validator.sign(where["Sun"]),
                     annual_validator.sign(where["Moon"]))
    pool = sorted(set(roles.values()))
    s, flags, v, places = {}, {}, {}, {}
    for p in pool:
        places[p] = aspect_validator.place(F(where[p]), F(rising))
        flags[p] = places[p] in ASPECT_PLACES
        s[p] = dignity_validator.evaluate(p, F(where[p]))["vimshopaka"]
        v[p] = aspect_validator.aspect_point(F(where[p]), F(rising))["value"]
    value = chain(roles, s, flags, {p: v[p] for p in pool if flags[p]})
    return {"natal": natal, "rising": rising, "where": where, "day_night": day_night, "roles": roles, "strengths": s,
            "aspects": flags, "values": v, "places": places, "value": value}


def cusp(x):
    rest = float(F(x) % 30)
    return min(rest, 30.0 - rest)


def margins(at):
    """The recorded birth's distances from s5.5's surfaces: signs and the horizon in degrees; strengths and values."""

    pool = sorted(at["strengths"])
    longitude = min([cusp(at["natal"]), cusp(at["rising"])] + [cusp(at["where"][p]) for p in PLANETS] +
                    [annual_validator.cusp_distance((at["where"]["Sun"] - at["rising"]) % 360.0, 180.0)])
    gaps = [abs(float(at["strengths"][p] - WEAK)) for p in pool]
    gaps += [abs(float(at["strengths"][p] - at["strengths"][q])) for i, p in enumerate(pool) for q in pool[i + 1:]]
    gaps += [abs(float(at["values"][p] - at["values"][q])) for i, p in enumerate(pool) for q in pool[i + 1:]]
    return {"longitude": longitude, "value": min(gaps) if gaps else math.inf}


def births():
    return aspect_validator.births(seed=SEED, label=LABEL)


def component_expected(case):
    birth, years, half = case["birth"], case["years"], case["half_width_seconds"] / 86400.0
    lat, lon = case["latitude"], case["longitude"]
    finder = annual_validator.finder
    central = finder.independent_return(birth, years)
    low = finder.independent_return(birth - half, years, near=central - half)
    high = finder.independent_return(birth + half, years, near=central + half)
    count = max(1, math.ceil(2 * half / STEP_DAYS), math.ceil((high - low) / STEP_DAYS))
    pairs = [(birth - half + 2 * half * k / count, low + (high - low) * k / count) for k in range(count + 1)]
    pairs.append((birth, central))
    sets = {f"candidate.{r}": set() for r in ROLES}
    sets["year_lord"] = set()
    rising, strength, value = [], {p: [] for p in PLANETS}, {p: [] for p in PLANETS}
    at_central = year_at(birth, central, years, lat, lon)
    for t, u in pairs:
        at = year_at(t, u, years, lat, lon)
        for r in ROLES:
            sets[f"candidate.{r}"].add(at["roles"][r])
        sets["year_lord"].add(at["value"])
        rising.append(at_central["rising"] + ((at["rising"] - at_central["rising"] + 180.0) % 360.0 - 180.0))
        for p in at["strengths"]:
            strength[p].append(at["strengths"][p])
            value[p].append(at["values"][p])
    trace = [{"planet": p, "strength": fs(at_central["strengths"][p]), "value": fs(at_central["values"][p]),
              "place": at_central["places"][p], "aspects": at_central["aspects"][p], "longitude": fs(at_central["where"][p])}
             for p in sorted(at_central["strengths"])]
    return {**case, "return": central, "rising": fs(at_central["rising"]), "return_low": low, "return_high": high, "samples": len(pairs),
            "central": {**{f"candidate.{r}": at_central["roles"][r] for r in ROLES}, "year_lord": at_central["value"]},
            "trace": trace, "margins": margins(at_central), "sets": {k: sorted(v) for k, v in sets.items()},
            "rising_range": [min(rising), max(rising)],
            "strength_range": {p: [fs(min(x)), fs(max(x))] for p, x in strength.items() if x},
            "value_range": {p: [fs(min(x)), fs(max(x))] for p, x in value.items() if x}}


def independent_results():
    return {"chain": chain_cases(), "intervals": interval_cases(), "candidates": candidate_digest(),
            "births": [component_expected(case) for case in births()], "a2_targeted": a2_targeted()}


# ------------------------------------------------------------------------------------------------- A2's bound (s10, H3)


def inside(x, infimum, infimum_attained, supremum, supremum_attained):
    return (infimum <= x if infimum_attained else infimum < x) and (x <= supremum if supremum_attained else x < supremum)


def a2_within(planet, strength, value, longitude, rising, reach, ascendant_reach):
    """(strength inside, value inside): the strength within the P2 validator's interval(planet, L - R(c), L + R(c)) and the N3
    value within the P3 validator's value_range(d - rho, d + rho), d = (A - L) mod 360, rho = R(c) + R(ascendant)."""

    longitude, rising = F(longitude) % 360, F(rising) % 360
    held = dignity_validator.interval(planet, longitude - reach, longitude + reach)
    strength_in = inside(F(strength), held["infimum"], held["infimum_attained"], held["supremum"], held["supremum_attained"])
    rho = reach + ascendant_reach
    if 2 * rho >= 360:
        return strength_in, False  # no bound is derived for a full circle; the holdout's rho is far below it
    d = (rising - longitude) % 360
    _remainders, low, low_attained, high, high_attained = aspect_validator.value_range(d - rho, d + rho)
    return strength_in, inside(F(value), low, low_attained, high, high_attained)


def slope_within(strength_gap, value_gap, reach, ascendant_reach):
    """The replaced A2 (ii) bound (ADR-0156 s8), kept only to show the targeted cases' defect: the strength's slope 1/36 a degree,
    the N3 value's at most 2."""

    return abs(strength_gap) <= reach / 36 and abs(value_gap) <= 2 * (reach + ascendant_reach)


A2_EPSILON = F(1, 10**7)


def a2_surface(kind):
    """The first (planet, longitude, rulers changed) in a fixed order on a `kind` surface (not a sign edge, nor a hadda edge for
    the others) where the strength jumps: preferring one where only the `kind` ruler changes. A decan edge is also a ninth-part
    edge (ten degrees is three ninths), so its ninth-part ruler may change with it."""

    hadda = {F(30 * sign + edge) for sign in range(12) for edge in
             (sum(extent for _r, extent in dignity_validator.TABLES["hadda"][sign][:k + 1]) for k in range(4))}
    on = {"hadda": lambda u: u in hadda and (3 * u) % 10 != 0,
          "decan": lambda u: u % 10 == 0 and u not in hadda,
          "ninth_part": lambda u: (3 * u) % 10 == 0 and u % 10 != 0 and u not in hadda}[kind]
    found = []
    for planet in PLANETS:
        for u in sorted({F(10 * k, 3) for k in range(108)} | hadda):
            if u % 30 == 0 or not on(u):
                continue
            below = dignity_validator.evaluate(planet, u - A2_EPSILON)
            above = dignity_validator.evaluate(planet, u + A2_EPSILON)
            changed = [n for n in below["components"] if below["components"][n]["ruler"] != above["components"][n]["ruler"]]
            if kind in changed and "hadda" not in set(changed) - {kind} and below["vimshopaka"] != above["vimshopaka"]:
                found.append((changed != [kind], planet, u, changed))
    if not found:
        raise ValueError(f"no {kind} surface with a strength jump")
    _mixed, planet, u, changed = min(found, key=lambda f: (f[0], PLANETS.index(f[1]), f[2]))
    return planet, u, changed


def a2_targeted():
    """ADR-0156 s10 (H3)'s constructed boundary checks: the stored position and the validator's on opposite sides of a hadda,
    a decan and a ninth-part boundary, and the CEO's N3 band edge (candidate at 15, ascendant at 75 plus or minus 1e-7). In each
    the piecewise bound must contain the rule's value at the stored position and the replaced slope bound must reject it."""

    found = []
    reach = 2 * A2_EPSILON
    for kind in ("hadda", "decan", "ninth_part"):
        planet, u, changed = a2_surface(kind)
        mine, stored = u - A2_EPSILON, u + A2_EPSILON
        rising = (mine + 90) % 360
        strength = dignity_validator.evaluate(planet, stored)["vimshopaka"]
        value = aspect_validator.aspect_point(stored, rising)["value"]
        gap = strength - dignity_validator.evaluate(planet, mine)["vimshopaka"]
        vgap = value - aspect_validator.aspect_point(mine, rising)["value"]
        found.append({"kind": kind, "planet": planet, "surface": fs(u), "rulers_changed": changed, "validator": fs(mine), "stored": fs(stored),
                      "reach": fs(reach), "strength_at_stored": fs(strength), "strength_gap": fs(gap),
                      "piecewise_contains": all(a2_within(planet, strength, value, mine, rising, reach, F(0))),
                      "slope_rejects": not slope_within(gap, vgap, reach, F(0))})
    planet, longitude = "Sun", F(15)
    mine, stored = F(75) - A2_EPSILON, F(75) + A2_EPSILON
    value = aspect_validator.aspect_point(longitude, stored)["value"]
    vgap = value - aspect_validator.aspect_point(longitude, mine)["value"]
    strength = dignity_validator.evaluate(planet, longitude)["vimshopaka"]
    found.append({"kind": "n3_band_edge", "planet": planet, "surface": "d = 60", "validator": f"ascendant {fs(mine)}",
                  "stored": f"ascendant {fs(stored)}", "reach": f"ascendant {fs(reach)}", "value_at_stored": fs(value),
                  "value_gap": fs(vgap),
                  "piecewise_contains": all(a2_within(planet, strength, value, longitude, mine, F(0), reach)),
                  "slope_rejects": not slope_within(F(0), vgap, F(0), reach)})
    return found


# ----------------------------------------------------------------------------------------------------------- compare


def check_component(component, item, label, base, vs, counts):
    """V6(b) and (c) for one component, against the dense joint scan."""

    failures = []
    states = {s.output: s for s in component.states}
    if [s.output for s in component.states] != [f"candidate.{r}" for r in ROLES] + ["year_lord"]:
        return [f"{label}: the outputs are not s5.6's six in order"]
    recorded = dict(component.at_recorded_birth)
    for output, state in states.items():
        counts[state.state] += 1
        scanned = set(item["sets"][output])
        if not scanned <= VOCABULARY | set(PLANETS):
            failures.append(f"{label}: {output} scanned values outside the vocabulary")
        if state.state == "STABLE":
            if scanned != set(state.possible):
                failures.append(f"{label}: {output} STABLE {state.possible} but the scan gives {sorted(scanned)}")
        elif state.possible:
            if not scanned <= set(state.possible):
                failures.append(f"{label}: {output} scan {sorted(scanned - set(state.possible))} outside the possible set")
            if not set(state.values) <= scanned:
                failures.append(f"{label}: {output} attained {state.values} not in the scan")
        elif not state.reason:
            failures.append(f"{label}: {output} UNKNOWN with no possible value and no reason")
        clear = item["margins"]["longitude"] > LONGITUDE_MARGIN and item["margins"]["value"] > VALUE_MARGIN
        if clear and recorded[output] != item["central"][output]:
            failures.append(f"{label}: {output} at the recorded birth {recorded[output]} != {item['central'][output]}")
    r0, r1 = base.return_interval
    delta = max(F(base.return_julian_day) - F(r0), F(r1) - F(base.return_julian_day), F(0))
    radius = F(P1_RATE_BOUNDS["ascendant"]) * delta + F(P1_ETA)
    lo, hi = (F(x) for x in item["rising_range"])
    lagna = F(base.varsha_lagna)
    shift = 360 * round((lagna - lo) / 360)
    if 2 * radius < 360 and not lagna - radius <= lo + shift <= hi + shift <= lagna + radius:
        failures.append(f"{label}: scanned Varsha Lagna {float(lo)}..{float(hi)} leaves its enclosure")
    bounds = {b.planet: b for b in component.bounds}
    for p, (slo, shi) in item["strength_range"].items():
        b = bounds[p]
        if b.state == "ENCLOSED":
            if not (b.strength_low <= F(slo) and F(shi) <= b.strength_high):
                failures.append(f"{label}: {p} scanned strengths leave the P2 interval")
            vlo, vhi = (F(x) for x in item["value_range"][p])
            if not (b.value_low <= vlo and vhi <= b.value_high):
                failures.append(f"{label}: {p} scanned N3 values to the Varsha Lagna leave the interval")
    if component.trace.state == "RECORDED":
        # ADR-0156 s8 (Amendment A2), (i): the validator's own rules on the base's stored longitudes equal the trace exactly.
        stored = {p: F(lon) % 360 for p, lon, _speed in base.planets}
        for c in component.trace.candidates:
            point = aspect_validator.aspect_point(stored[c.planet], lagna)
            if c.strength != dignity_validator.evaluate(c.planet, stored[c.planet])["vimshopaka"] or c.value != point["value"] or \
                    c.place != point["place"] or c.aspects != (point["place"] in ASPECT_PLACES):
                failures.append(f"{label}: the trace's {c.planet} differs from the validator's rules on the stored longitudes")
    if component.trace.state == "RECORDED":
        # A2 (ii), as ADR-0156 s10 (H3) replaces it: against the validator's own positions (the candidate at L, the ascendant at
        # A). The validator's return instant differs from the base's by |dt|, so each stored longitude lies within R = B |dt| + ETA
        # of the validator's; the trace's strength and N3 value must lie within the P2 and P3 validators' piecewise bounds over
        # those intervals, which hold every dignity and band surface (no jump is assumed away). Every RECORDED trace; place and
        # aspect, which read signs alone, only where the sign-cusp margin is clear.
        dt = abs(F(base.return_julian_day) - F(item["return"]))
        reach = {p: F(P1_RATE_BOUNDS[p]) * dt + F(P1_ETA) for p in P1_RATE_BOUNDS}
        clear = item["margins"]["longitude"] > LONGITUDE_MARGIN
        mine = {c.planet: c for c in component.trace.candidates}
        for row in item["trace"]:
            c = mine.get(row["planet"])
            if c is None:
                failures.append(f"{label}: the trace lacks the validator's candidate {row['planet']}")
                continue
            within = a2_within(c.planet, c.strength, c.value, F(row["longitude"]), F(item["rising"]), reach[c.planet],
                               reach["ascendant"])
            if not all(within):
                failures.append(f"{label}: the trace's {c.planet} leaves A2's piecewise bound (strength, value: {within})")
            if clear and (c.place != row["place"] or c.aspects != row["aspects"]):
                failures.append(f"{label}: the trace's {c.planet} place or aspect differs from the validator's")
        if len(mine) != len(item["trace"]):
            failures.append(f"{label}: the trace has {len(mine)} candidates; the validator {len(item['trace'])}")
    payload = vs.component_payload(component).lower()
    if any(word in payload for word in FORBIDDEN):
        failures.append(f"{label}: the payload names a forbidden word")
    return failures


def check_functions(results, vs):
    failures = []
    for k, case in enumerate(results["chain"]):
        got = vs.choose(case["roles"], {p: F(x) for p, x in case["strengths"].items()}, case["aspects"],
                        {p: F(x) for p, x in case["values"].items()}).value
        if got != case["expected"]:
            failures.append(f"V1(b) case {k}: {got} != {case['expected']}")
    for k, case in enumerate(results["intervals"]):
        got = sorted(vs.possible_values(case["roles"], {p: (F(a), F(b)) for p, (a, b) in case["strengths"].items()},
                                        case["aspects"], {p: (F(a), F(b)) for p, (a, b) in case["values"].items()}))
        if got != case["expected"]:
            failures.append(f"V1(c) case {k}: {got} != {case['expected']}")
    digest = hashlib.sha256()
    for natal, lagna, muntha, day_night, sun, moon in product(range(12), range(12), range(12), ("day", "night"), range(12),
                                                               range(12)):
        found = vs.candidates(natal, lagna, muntha, day_night, sun, moon)
        digest.update(f"{natal},{lagna},{muntha},{day_night},{sun},{moon}:{','.join(p for _r, p in found)}\n".encode())
    if digest.hexdigest() != results["candidates"]["sha256"]:
        failures.append("V2(a): the engine's candidates differ from the validator's over the 497664 inputs")
    return failures


def compare(results):
    """The production module against the references (imported only here, after the references are computed)."""

    from engine.evidence.entity import (  # noqa: PLC0415 - SUBJECT
        ChartCandidate, DataClass, EntityKind, OriginCertainty, OriginMoment, Person, RecordProvenance, Shape)
    from engine.evidence.store import EntityStore  # noqa: PLC0415
    from engine.varshaphal import record  # noqa: PLC0415
    from engine.varshaphal import varshesh as vs  # noqa: PLC0415
    from engine.varshaphal.store import VarshaphalStore  # noqa: PLC0415

    failures = []
    if dict(record.RATE_BOUNDS) != P1_RATE_BOUNDS or record.ETA != P1_ETA:
        failures.append("P1's rate bounds or ETA differ from the validator's statement")
    if vs.WEAK_LIMIT != WEAK or set(vs.VALUES) != VOCABULARY or tuple(vs.ROLES) != ROLES:
        failures.append("the engine's limit, vocabulary or roles differ from s5's")
    failures += check_functions(results, vs)
    for case in results["a2_targeted"]:
        if not (case["piecewise_contains"] and case["slope_rejects"]):
            failures.append(f"A2 (ii) targeted {case['kind']}: piecewise contains {case['piecewise_contains']}, the replaced "
                            f"slope bound rejects {case['slope_rejects']}")
    counts = {"STABLE": 0, "UNSTABLE": 0, "UNKNOWN": 0}
    year_lord_stable = 0
    provenance = RecordProvenance(source="synthetic holdout", method="ADR-0156 s5.10", schema_version="v1")
    with tempfile.TemporaryDirectory(prefix="varshesh_") as folder:
        entities = EntityStore(Path(folder) / "h0.sqlite")
        store = VarshaphalStore(Path(folder) / "varshaphal.sqlite")
        try:
            for item in results["births"]:
                chart = ChartCandidate(label="natal", origin=OriginMoment(
                    local_datetime=item["local"], timezone="UTC", timezone_source="synthetic fixture",
                    latitude=item["latitude"], longitude=item["longitude"], precision=item["precision"]),
                    origin_certainty=OriginCertainty(item["certainty"]), provenance=provenance)
                owner = entities.persist(Person(
                    kind=EntityKind.PERSON, shape=Shape.ORIGIN, charts=(chart,), applicable_domains=("synthetic",),
                    applicable_systems=("parashari",), provenance=provenance, data_class=DataClass.SYNTHETIC))
                binding = record.bind(store, entities, owner, 1, "natal")
                base = record.issue(store, entities, binding.identity, item["years"], record.VARSHAPHAL_TAJIKA)
                component = vs.issue_component(store, entities, base.identity)
                failures += check_component(component, item, f"birth {item['index']}", base, vs, counts)
                year_lord_stable += component.states[-1].state == "STABLE"
        finally:
            store.close()
            entities.close()
    if year_lord_stable < 12 or counts["STABLE"] < 90:
        failures.append(f"V6(d): {year_lord_stable} year_lord and {counts['STABLE']} outputs STABLE, below 12 and 90")
    return failures, counts, year_lord_stable


def main():
    swe.set_ephe_path(str(ROOT))
    results = independent_results()
    if "--references" in sys.argv[1:]:
        print(json.dumps({"engine_imported": any(name.split(".")[0] == "engine" for name in sys.modules),
                          "seed": SEED, "results": results}))
        return 0
    failures, counts, year_lord_stable = compare(results)
    print("=" * 60)
    print("INDEPENDENT VARSHESH VALIDATION")
    print("=" * 60)
    print(f"V1(b) chain cases    : {len(results['chain'])}")
    print(f"V1(c) interval cases : {len(results['intervals'])}")
    print(f"V2(a) candidates     : {results['candidates']['lines']} inputs")
    print(f"Births cross-checked : {len(results['births'])}; samples {sum(b['samples'] for b in results['births'])}")
    print(f"A2 (ii) targeted     : {[c['kind'] for c in results['a2_targeted']]}")
    print(f"Component states     : {counts}; year_lord STABLE {year_lord_stable} of {len(results['births'])}")
    if failures:
        print(f"FAILURES: {len(failures)}; first: {failures[:4]}")
        print("RESULT: FAIL")
        return 1
    print()
    print("RESULT: ALL INDEPENDENT VARSHESH CASES PASSED")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    sys.exit(main())
