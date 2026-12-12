"""
The year lord, Varshesh (VARSHESH_V1; ADR-0156 s5; DP-045 s8).

The rules are W2's (Nilakantha, Tajikanilakanthi, ST 1.62 to 1.64, printed 28 to 29) as ADR-0156 freezes them, with the owner's two
decisions:
- five candidates: the lords of the natal ascendant, the Varsha Lagna and the Muntha; the Varsha Lagna's triplicity ruler by day or
  night; by day the lord of the Sun's sign, by night the lord of the Moon's (s5.1). A planet holding several roles is one candidate;
- a candidate aspects the Varsha Lagna by place, from its sign (TAJIKA_ASPECT_V1's places); the greater aspect is D7's N3 value from
  the candidate to the Varsha Lagna's degree (s5.2);
- strength is TAJIKA_DIGNITY_V1's pancavargi (vimshopaka) strength, which depends on F4 (D9, low source-selection confidence; s5.3);
- the chain, D8 = L1, with its precedence explicit (s5.4): W, every candidate at most 5 (inclusive), gives the Muntha lord, first;
  then the strongest aspecting candidate; at equal strength the greater aspect; aspect and strength equal, the Muntha lord; none
  aspecting, the strongest; and, the owner's P4-T, a no-aspect tie gives the Muntha lord only if it is among the tied strongest,
  otherwise NO_UNIQUE_RESULT. Equality is exact. The vocabulary is closed: 43 values.

Every value is exact: a longitude, strength or value is taken as the exact Fraction of the number given.

The component record reads an annual base record (VARSHA_RECORD_V1) through its checked loader, issues the TAJIKA_DIGNITY_V1 and
TAJIKA_ASPECT_V1 components from the same base and names all three. For each of its six outputs it states whether the output is proved
STABLE across the birth-time interval, or UNKNOWN, with every possible value: the union over the product of the base's possible signs,
with each strength and N3 value ranging independently over its closed interval (s5.6). That set is sound, not tight. The recorded
birth's value is the same evaluation over the ETA box, and the trace records every step tried there.

It interprets nothing, predicts nothing and computes no confidence. W1 printed 461's final line has no value here.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, fields, is_dataclass
from fractions import Fraction
from itertools import combinations, product

from engine.varshaphal import record, tajika_aspect, tajika_dignity
from engine.varshaphal.record import VarshaRecordError

CAPABILITY = "VARSHESH_V1"
COMPONENT_VERSION = "P4"
PLANETS = record.PLANETS
ROLES = ("natal_lagna_lord", "varsha_lagna_lord", "muntha_lord", "triplicity_lord", "day_night_lord")
WEAK_LIMIT = Fraction(5)
STEPS = ("ALL_WEAK_MUNTHA_LORD", "STRONGEST_ASPECTING", "GREATER_ASPECT", "EQUAL_MUNTHA_LORD", "STRONGEST_NO_ASPECT",
         "NO_ASPECT_TIE_MUNTHA_LORD")
NO_UNIQUE_RESULT = "NO_UNIQUE_RESULT"
VALUES = tuple(f"{step};{planet}" for step in STEPS for planet in PLANETS) + (NO_UNIQUE_RESULT,)
OUTPUTS = tuple(f"candidate.{role}" for role in ROLES) + ("year_lord",)
CHOICES = (("chain", "L1 (D8)"), ("weak_limit", "5, inclusive (P4-W)"), ("precedence", "W first, then L1 steps 1 to 4"),
           ("no_aspect_tie", "the Muntha lord if among the tied strongest, else NO_UNIQUE_RESULT (P4-T)"),
           ("strength", "pancavargi vimshopaka (TAJIKA_DIGNITY_V1)"),
           ("aspect", "by place, from the candidate's sign to the Varsha Lagna's sign (TAJIKA_ASPECT_V1)"),
           ("greater_aspect", "N3 from the candidate to the Varsha Lagna's degree (D7)"))


class VarsheshError(ValueError):
    """A refused input or base record."""


@dataclass(frozen=True, slots=True)
class Choice:
    """The chain at one point (ADR-0156 s5.4): the value, its step and planet, and each step tried with its finding."""

    value: str
    step: str
    planet: str | None
    candidates: tuple
    aspecting: tuple
    findings: tuple


@dataclass(frozen=True, slots=True)
class VarsheshState:
    """One output across the birth-time interval: the value proved attained, every value possible, and the state."""

    output: str
    state: str
    values: tuple
    possible: tuple
    reason: str
    source_selection: tuple | None


@dataclass(frozen=True, slots=True)
class Bound:
    """A planet's strength interval (from the P2 component) and its N3 value interval to the Varsha Lagna's degree."""

    planet: str
    state: str
    strength_low: Fraction | None
    strength_high: Fraction | None
    value_low: Fraction | None
    value_high: Fraction | None
    reason: str


@dataclass(frozen=True, slots=True)
class CandidateTrace:
    """One distinct candidate at the recorded birth."""

    planet: str
    roles: tuple
    sign: int
    place: int
    aspects: bool
    strength: Fraction
    value: Fraction


@dataclass(frozen=True, slots=True)
class Trace:
    """Every step of the chain tried at the recorded birth (DP-045 s8.4: every step is recorded), or why there is none."""

    state: str
    reason: str
    candidates: tuple
    findings: tuple
    value: str | None


@dataclass(frozen=True, slots=True)
class VarsheshComponent:
    """The VARSHESH_V1 component of one annual base record (ADR-0156 s5.6). Not persisted."""

    identity: str
    base: str
    dignity_component: str
    aspect_component: str
    capability: str
    version: str
    profile: str
    choices: tuple
    source_selection: tuple
    states: tuple
    bounds: tuple
    trace: Trace
    at_recorded_birth: tuple


# ------------------------------------------------------------------------------------------------------------ inputs


def _planet(planet) -> str:
    if type(planet) is not str or planet not in PLANETS:
        raise VarsheshError(f"unknown planet {planet!r}; the seven are {PLANETS}")
    return planet


def _exact(value, name: str) -> Fraction:
    if type(value) is bool or not isinstance(value, (int, float, Fraction)):
        raise VarsheshError(f"{name} must be a real number")
    if isinstance(value, float) and not math.isfinite(value):
        raise VarsheshError(f"{name} must be finite")
    return Fraction(value)


def _sign(value, name: str) -> int:
    if type(value) is not int or not 0 <= value <= 11:
        raise VarsheshError(f"{name} must be an integer from 0 (Aries) to 11 (Pisces)")
    return value


def _roles(roles) -> dict:
    found = dict(roles.items() if isinstance(roles, dict) else roles)
    if set(found) != set(ROLES) or len(found) != len(ROLES):
        raise VarsheshError(f"the roles must be exactly {ROLES}")
    return {role: _planet(found[role]) for role in ROLES}


def _distinct(roles: dict) -> tuple:
    """((planet, (role, ...)), ...): each planet once, in the order of its first role."""

    order = []
    for role in ROLES:
        if roles[role] not in order:
            order.append(roles[role])
    return tuple((planet, tuple(role for role in ROLES if roles[role] == planet)) for planet in order)


def _text(value: Fraction) -> str:
    return f"{value.numerator}/{value.denominator}" if value.denominator != 1 else str(value.numerator)


# -------------------------------------------------------------------------------------------------------- the rules


def candidates(natal_sign, varsha_lagna_sign, muntha_sign, day_night, sun_sign, moon_sign) -> tuple:
    """The five (role, planet) pairs of ADR-0156 s5.1 (signs 0 Aries to 11 Pisces; day_night 'day' or 'night')."""

    natal = _sign(natal_sign, "natal_sign")
    lagna = _sign(varsha_lagna_sign, "varsha_lagna_sign")
    muntha = _sign(muntha_sign, "muntha_sign")
    sun, moon = _sign(sun_sign, "sun_sign"), _sign(moon_sign, "moon_sign")
    if type(day_night) is not str or day_night not in ("day", "night"):
        raise VarsheshError("day_night must be 'day' or 'night'")
    lord = tajika_dignity.DOMICILE
    return (("natal_lagna_lord", lord[natal]), ("varsha_lagna_lord", lord[lagna]), ("muntha_lord", lord[muntha]),
            ("triplicity_lord", tajika_dignity.triplicity_ruler(lagna, day_night)),
            ("day_night_lord", lord[sun] if day_night == "day" else lord[moon]))


def choose(roles, strengths, aspects, values) -> Choice:
    """The chain of ADR-0156 s5.4 at one point: W first, then L1 steps 1 to 4, then P4-T. `strengths` holds every candidate's
    strength, `aspects` every candidate's flag, `values` every aspecting candidate's N3 value to the Varsha Lagna's degree.
    The strengths depend on F4 (TAJIKA_DIGNITY_V1's SOURCE_SELECTION)."""

    roles = _roles(roles)
    distinct = _distinct(roles)
    planets = [planet for planet, _held in distinct]
    s, flags, v = {}, {}, {}
    for planet in planets:
        if planet not in strengths:
            raise VarsheshError(f"no strength for the candidate {planet}")
        s[planet] = _exact(strengths[planet], f"the strength of {planet}")
        if planet not in aspects or type(aspects[planet]) is not bool:
            raise VarsheshError(f"the aspect of {planet} must be True or False")
        flags[planet] = aspects[planet]
        if flags[planet]:
            if planet not in values:
                raise VarsheshError(f"no aspect value for the aspecting candidate {planet}")
            v[planet] = _exact(values[planet], f"the aspect value of {planet}")
    muntha_lord = roles["muntha_lord"]
    aspecting = tuple(planet for planet in planets if flags[planet])
    findings = []

    def done(step: str, planet: str | None) -> Choice:
        value = NO_UNIQUE_RESULT if step == NO_UNIQUE_RESULT else f"{step};{planet}"
        return Choice(value, step, planet, distinct, aspecting, tuple(findings))

    strong = [planet for planet in planets if s[planet] > WEAK_LIMIT]
    if not strong:
        findings.append(("W", "every candidate's strength is at most 5"))
        return done("ALL_WEAK_MUNTHA_LORD", muntha_lord)
    findings.append(("W", "above 5: " + ", ".join(f"{planet} {_text(s[planet])}" for planet in strong)))
    findings.append(("aspect", "aspecting the Varsha Lagna: " + (", ".join(aspecting) if aspecting else "none")))
    if aspecting:
        top = max(s[planet] for planet in aspecting)
        tied = [planet for planet in aspecting if s[planet] == top]
        findings.append(("L1.1", f"the strongest aspecting at {_text(top)}: {', '.join(tied)}"))
        if len(tied) == 1:
            return done("STRONGEST_ASPECTING", tied[0])
        best = max(v[planet] for planet in tied)
        greater = [planet for planet in tied if v[planet] == best]
        findings.append(("L1.2", f"the greater aspect at {_text(best)}: {', '.join(greater)}"))
        if len(greater) == 1:
            return done("GREATER_ASPECT", greater[0])
        findings.append(("L1.3", "aspect and strength equal: the Muntha lord"))
        return done("EQUAL_MUNTHA_LORD", muntha_lord)
    top = max(s[planet] for planet in planets)
    tied = [planet for planet in planets if s[planet] == top]
    findings.append(("L1.4", f"none aspects; the strongest at {_text(top)}: {', '.join(tied)}"))
    if len(tied) == 1:
        return done("STRONGEST_NO_ASPECT", tied[0])
    if muntha_lord in tied:
        findings.append(("P4-T", "tied; the Muntha lord is among the tied strongest"))
        return done("NO_ASPECT_TIE_MUNTHA_LORD", muntha_lord)
    findings.append(("P4-T", "tied; the Muntha lord is not among the tied strongest"))
    return done(NO_UNIQUE_RESULT, None)


def _interval(pair, name: str) -> tuple:
    if not isinstance(pair, (tuple, list)) or len(pair) != 2:
        raise VarsheshError(f"{name} must be a (low, high) pair")
    low, high = _exact(pair[0], f"{name} low"), _exact(pair[1], f"{name} high")
    if low > high:
        raise VarsheshError(f"{name} needs low <= high")
    return low, high


def _top_sets(members: list, bounds: dict):
    """(T, H) for every non-empty T within `members` that can be exactly the top set, the members ranging independently over
    their closed intervals: max low(T) <= min high(T) = H, and H > every other member's low (ADR-0156 s5.6)."""

    for size in range(1, len(members) + 1):
        for top in combinations(members, size):
            low = max(bounds[planet][0] for planet in top)
            high = min(bounds[planet][1] for planet in top)
            if low > high:
                continue
            rest = [bounds[planet][0] for planet in members if planet not in top]
            if rest and not high > max(rest):
                continue
            yield top, high


def possible_values(roles, strengths, aspects, values) -> frozenset:
    """Every value the chain of s5.4 can give when each candidate's strength and each aspecting candidate's N3 value range
    independently over their closed (low, high) intervals; `aspects` fixes each candidate's flag (ADR-0156 s5.6)."""

    roles = _roles(roles)
    planets = [planet for planet, _held in _distinct(roles)]
    s, v, flags = {}, {}, {}
    for planet in planets:
        if planet not in strengths:
            raise VarsheshError(f"no strength interval for the candidate {planet}")
        s[planet] = _interval(strengths[planet], f"the strength of {planet}")
        if planet not in aspects or type(aspects[planet]) is not bool:
            raise VarsheshError(f"the aspect of {planet} must be True or False")
        flags[planet] = aspects[planet]
        if flags[planet]:
            if planet not in values:
                raise VarsheshError(f"no aspect value interval for the aspecting candidate {planet}")
            v[planet] = _interval(values[planet], f"the aspect value of {planet}")
    muntha_lord = roles["muntha_lord"]
    found = set()
    if all(s[planet][0] <= WEAK_LIMIT for planet in planets):
        found.add(f"ALL_WEAK_MUNTHA_LORD;{muntha_lord}")
    aspecting = [planet for planet in planets if flags[planet]]
    if aspecting:
        strong_outside = any(s[planet][1] > WEAK_LIMIT for planet in planets if not flags[planet])
        for top, high in _top_sets(aspecting, s):
            if not (high > WEAK_LIMIT or strong_outside):
                continue
            if len(top) == 1:
                found.add(f"STRONGEST_ASPECTING;{top[0]}")
                continue
            for greater, _value in _top_sets(list(top), v):
                found.add(f"GREATER_ASPECT;{greater[0]}" if len(greater) == 1 else f"EQUAL_MUNTHA_LORD;{muntha_lord}")
    else:
        for top, high in _top_sets(planets, s):
            if not high > WEAK_LIMIT:
                continue
            if len(top) == 1:
                found.add(f"STRONGEST_NO_ASPECT;{top[0]}")
            elif muntha_lord in top:
                found.add(f"NO_ASPECT_TIE_MUNTHA_LORD;{muntha_lord}")
            else:
                found.add(NO_UNIQUE_RESULT)
    return frozenset(found)


# ------------------------------------------------------------------------------------------------------ the record


def _typed(value):
    if is_dataclass(value):
        return {"type": type(value).__qualname__,
                **{field.name: _typed(getattr(value, field.name)) for field in fields(value) if field.name != "identity"}}
    if isinstance(value, (tuple, list)):
        return [_typed(item) for item in value]
    if isinstance(value, Fraction):
        return _text(value)
    return value


def _canonical(content) -> str:
    return json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def component_payload(component: VarsheshComponent) -> str:
    """The canonical typed content of a component, every field but the identity. Its SHA-256 is the identity."""

    if type(component) is not VarsheshComponent:
        raise VarsheshError("the payload is read from a VarsheshComponent")
    return _canonical(_typed(component))


def _decide(output: str, possible: set, attained: set, reason: str | None) -> VarsheshState:
    source = tajika_dignity.SOURCE_SELECTION if output == "year_lord" else None
    if reason is not None:
        return VarsheshState(output, "UNKNOWN", (), (), reason, source)
    if len(possible) == 1:
        return VarsheshState(output, "STABLE", tuple(possible), tuple(possible), "", source)
    return VarsheshState(output, "UNKNOWN", tuple(sorted(attained)), tuple(sorted(possible)),
                         "more than one value is possible over the birth-time interval", source)


def _role_sets(signs: dict, years: int) -> list:
    """Every (role, planet) tuple over the product of the sign sets. The light that does not enter (the Moon by day, the Sun by
    night) is given a placeholder sign, unused by s5.1."""

    found = set()
    for muntha, lagna, day_night in product(signs["muntha"], signs["varsha_lagna"], signs["day_night"]):
        lights = signs["sign.Sun"] if day_night == "day" else signs["sign.Moon"]
        for light in lights:
            sun, moon = (light, 0) if day_night == "day" else (0, light)
            found.add(candidates((muntha - years) % 12, lagna, muntha, day_night, sun, moon))
    return sorted(found)


def _role_values(signs: dict, years: int, k: int) -> set:
    """The possible planets of the k-th role, from only the sign inputs that role reads under s5.1 (ADR-0156 s10, H1): the light
    enters the day or night lord alone, so a light with no possible sign leaves the other four roles' sets intact (s5.6)."""

    role = ROLES[k]
    found = set()
    for muntha, lagna, day_night in product(signs["muntha"], signs["varsha_lagna"], signs["day_night"]):
        if role == "day_night_lord":
            lights = signs["sign.Sun"] if day_night == "day" else signs["sign.Moon"]
        else:
            lights = (0,)  # a placeholder: s5.1 reads no light for this role
        for light in lights:
            sun, moon = (light, 0) if day_night == "day" else (0, light)
            found.add(candidates((muntha - years) % 12, lagna, muntha, day_night, sun, moon)[k][1])
    return found


def _evaluate(role_sets: list, signs: dict, lagna_signs, strengths: dict, value_bounds: dict) -> set:
    """The union of possible_values over every role tuple and every product of its candidates' signs (s5.6)."""

    found = set()
    for roles in role_sets:
        held = dict(roles)
        planets = [planet for planet, _held in _distinct(held)]
        flag_sets = set()
        for lagna in lagna_signs:
            for chosen in product(*(signs[f"sign.{planet}"] for planet in planets)):
                flag_sets.add(tuple(tajika_aspect.place(30 * sign, 30 * lagna) in tajika_aspect.ASPECT_PLACES
                                    for sign in chosen))
        for flags in sorted(flag_sets):
            aspects = dict(zip(planets, flags))
            found |= possible_values(held, {p: strengths[p] for p in planets}, aspects,
                                     {p: value_bounds[p] for p in planets if aspects[p]})
    return found


def _role_failure(role: str, signs: dict) -> str | None:
    if role == "day_night_lord":
        needed = (["sign.Sun"] if "day" in signs["day_night"] else []) + (["sign.Moon"] if "night" in signs["day_night"] else [])
        for name in needed:
            if not signs[name]:
                return f"the base could not bound {name}"
    return None


def _trace(annual, recorded: dict, positions: dict, lagna: Fraction) -> Trace:
    needed = ["muntha", "varsha_lagna", "day_night"]
    if any(recorded.get(name) is None for name in needed):
        return Trace("UNAVAILABLE", "a sign input has no value at the recorded birth (within ETA of a surface)", (), (), None)
    day_night = recorded["day_night"]
    light = "sign.Sun" if day_night == "day" else "sign.Moon"
    if recorded.get(light) is None:
        return Trace("UNAVAILABLE", f"{light} has no value at the recorded birth (within ETA of a surface)", (), (), None)
    sun, moon = (recorded[light], 0) if day_night == "day" else (0, recorded[light])
    muntha, lagna_sign = recorded["muntha"], recorded["varsha_lagna"]
    roles = dict(candidates((muntha - annual.completed_years) % 12, lagna_sign, muntha, day_night, sun, moon))
    rows, strengths, aspects, values = [], {}, {}, {}
    for planet, held in _distinct(roles):
        sign = recorded.get(f"sign.{planet}")
        if sign is None:
            return Trace("UNAVAILABLE", f"sign.{planet} has no value at the recorded birth (within ETA of a surface)", (), (),
                         None)
        where = tajika_aspect.place(30 * sign, 30 * lagna_sign)
        strengths[planet] = tajika_dignity.dignity(planet, positions[planet]).vimshopaka
        aspects[planet] = where in tajika_aspect.ASPECT_PLACES
        values[planet] = tajika_aspect.aspect_value(positions[planet], lagna).value
        rows.append(CandidateTrace(planet, held, sign, where, aspects[planet], strengths[planet], values[planet]))
    chosen = choose(roles, strengths, aspects, {p: values[p] for p in values if aspects[p]})
    return Trace("RECORDED", "", tuple(rows), chosen.findings, chosen.value)


def issue_component(store, entities, base) -> VarsheshComponent:
    """Issue (or reproduce, byte-identical) the VARSHESH_V1 component of a verified, unsuperseded annual base record."""

    try:
        annual, _binding = record._load_base(store, entities, base)
        if record.superseded(store, entities, annual.identity):
            raise VarsheshError("the base record is superseded; a component is issued only on a current base")
    except VarshaRecordError as exc:
        raise VarsheshError(f"the base record does not verify: {exc}") from exc
    try:
        dignity = tajika_dignity.issue_component(store, entities, annual.identity)
        aspect = tajika_aspect.issue_component(store, entities, annual.identity)
    except (tajika_dignity.TajikaDignityError, tajika_aspect.TajikaAspectError) as exc:
        raise VarsheshError(f"a component of the base could not be issued: {exc}") from exc
    if dignity.base != annual.identity or aspect.base != annual.identity:
        raise VarsheshError("the TAJIKA_DIGNITY_V1 and TAJIKA_ASPECT_V1 components must name this base")

    base_states = {state.output: state for state in annual.states}
    recorded = dict(annual.at_recorded_birth)
    years = annual.completed_years
    positions = {planet: Fraction(longitude) % 360 for planet, longitude, _speed in annual.planets}
    lagna = Fraction(annual.varsha_lagna) % 360
    low_t, high_t = annual.return_interval
    t_star = Fraction(annual.return_julian_day)
    delta = max(t_star - Fraction(low_t), Fraction(high_t) - t_star, Fraction(0))
    eta = Fraction(record.ETA)
    ascendant_radius = Fraction(record.RATE_BOUNDS["ascendant"]) * delta + eta

    wide = {name: set(base_states[name].possible) for name in record.OUTPUTS}
    narrow = {name: ({recorded[name]} if recorded.get(name) is not None else set(wide[name])) for name in record.OUTPUTS}
    failure = None
    for name in ("muntha", "varsha_lagna", "day_night"):
        if not wide[name]:
            failure = f"the base could not bound {name}: {base_states[name].reason}"
            break
    if failure is None and not Fraction(low_t) <= t_star <= Fraction(high_t):
        failure = "the recorded return lies outside the return interval"

    strength_state = {s.planet: s for s in dignity.strengths}
    bounds, wide_strength, wide_value, narrow_strength, narrow_value = [], {}, {}, {}, {}
    for planet in PLANETS:
        p2 = strength_state[planet]
        d = (lagna - positions[planet]) % 360
        if p2.state != "ENCLOSED":
            bounds.append(Bound(planet, "UNKNOWN", None, None, None, None, p2.reason))
            continue
        wide_strength[planet] = (Fraction(p2.infimum), Fraction(p2.supremum))
        rho = Fraction(record.RATE_BOUNDS[planet]) * delta + eta + ascendant_radius
        if 2 * rho >= 360:
            wide_value[planet] = (Fraction(0), Fraction(60))
        else:
            interval = tajika_aspect.value_interval(d - rho, d + rho)
            wide_value[planet] = (interval.infimum, interval.supremum)
        near = tajika_dignity.interval_dignity(planet, positions[planet] - eta, positions[planet] + eta)
        narrow_strength[planet] = (near.infimum, near.supremum)
        close = tajika_aspect.value_interval(d - 2 * eta, d + 2 * eta)
        narrow_value[planet] = (close.infimum, close.supremum)
        bounds.append(Bound(planet, "ENCLOSED", *wide_strength[planet], *wide_value[planet], ""))

    states, at_recorded = [], []
    # The joint role tuples, for year_lord only: it needs every role (s5.6).
    wide_roles = [] if failure else _role_sets(wide, years) if all(_role_failure(r, wide) is None for r in ROLES) else []
    narrow_roles = _role_sets(narrow, years) if not failure and all(_role_failure(r, wide) is None for r in ROLES) else []
    for k, role in enumerate(ROLES):
        output = f"candidate.{role}"
        reason = failure or _role_failure(role, wide)
        if reason:
            states.append(_decide(output, set(), set(), reason))
            at_recorded.append((output, None))
            continue
        possible = _role_values(wide, years, k)
        near = _role_values(narrow, years, k)
        attained = near if len(near) == 1 else set()
        states.append(_decide(output, possible, attained, None))
        at_recorded.append((output, next(iter(attained)) if attained else None))

    reason = failure or next((r for r in (_role_failure(role, wide) for role in ROLES) if r), None)
    if reason is None:
        involved = sorted({planet for roles in wide_roles for _role, planet in roles}, key=PLANETS.index)
        for planet in involved:
            if planet not in wide_strength:
                reason = f"the strength of the candidate {planet} is UNKNOWN: {strength_state[planet].reason}"
                break
            if not wide[f"sign.{planet}"]:
                reason = f"the base could not bound sign.{planet}"
                break
    if reason:
        states.append(_decide("year_lord", set(), set(), reason))
        at_recorded.append(("year_lord", None))
    else:
        possible = _evaluate(wide_roles, wide, wide["varsha_lagna"], wide_strength, wide_value)
        near = _evaluate(narrow_roles, narrow, narrow["varsha_lagna"], narrow_strength, narrow_value)
        attained = near if len(near) == 1 else set()
        states.append(_decide("year_lord", possible, attained, None))
        at_recorded.append(("year_lord", next(iter(attained)) if attained else None))

    if failure:
        trace = Trace("UNAVAILABLE", failure, (), (), None)
    else:
        trace = _trace(annual, recorded, positions, lagna)
    draft = VarsheshComponent(identity="", base=annual.identity, dignity_component=dignity.identity,
                              aspect_component=aspect.identity, capability=CAPABILITY, version=COMPONENT_VERSION,
                              profile=annual.profile, choices=CHOICES, source_selection=tajika_dignity.SOURCE_SELECTION,
                              states=tuple(states), bounds=tuple(bounds), trace=trace, at_recorded_birth=tuple(at_recorded))
    identity = hashlib.sha256(component_payload(draft).encode("utf-8")).hexdigest()
    return VarsheshComponent(identity=identity, base=draft.base, dignity_component=draft.dignity_component,
                             aspect_component=draft.aspect_component, capability=draft.capability, version=draft.version,
                             profile=draft.profile, choices=draft.choices, source_selection=draft.source_selection,
                             states=draft.states, bounds=draft.bounds, trace=draft.trace,
                             at_recorded_birth=draft.at_recorded_birth)
