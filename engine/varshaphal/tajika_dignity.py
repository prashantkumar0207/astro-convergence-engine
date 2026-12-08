"""
Tajika dignities and the pancavargi (vimshopaka) strength (TAJIKA_DIGNITY_V1; ADR-0151 s10, s12; DP-045 s7.1 to s7.3, s8.3).

The tables are W1's (Balabhadra, Hayanaratna, ed. and tr. Gansten, Brill 2020, CC BY 4.0), as reconciled from two independent
transcriptions and resolved by R1 to R10 (ADR-0151 s8, s10.4): domicile rulers; exaltations, with falls opposite; the haddas;
the Chaldean decans; the ninth-parts by element; D9 = F4, the constant friendship groups (low source-selection confidence);
the twofold strength values; the exaltation strength (the arc from the fall, folded at 180, over 9); the divisor 4; and
D19 = T1, the day and night triplicity table, which is separate from the pancavargi.

Every value is exact: a longitude is taken as the exact Fraction of the number given, and every strength is a Fraction. Each
sign, hadda, decan and ninth-part owns [start, end).

The component record reads an annual base record (VARSHA_RECORD_V1) through its checked loader and states, for each planet's
dignities and the Varsha Lagna's triplicity ruler, whether each is proved STABLE or UNSTABLE across the birth-time interval,
or UNKNOWN; and each planet's strength enclosure. A sub-sign value is proved only by the rate-bound enclosure around the
recorded birth's longitude, E = [L - R, L + R] with R = B max(t* - r0, r1 - t*) + ETA (ADR-0151 s12.1: the bound is on the absolute
rate, so no direction of motion is assumed), so it is STABLE or UNKNOWN, never UNSTABLE.

Every friendship-dependent output carries SOURCE_SELECTION, D9's fixed statement that F4 was selected with low source-selection
confidence (ADR-0151 s1, s12.2). It is provenance, not a computed confidence. The bare primitives `relation` and `supremum` are
accompanied by it, as their docstrings say.

It interprets nothing, predicts nothing and computes no confidence. No grading is applied and no year lord is chosen.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, fields, is_dataclass
from fractions import Fraction

from engine.varshaphal import record
from engine.varshaphal.record import VarshaRecordError

CAPABILITY = "TAJIKA_DIGNITY_V1"
COMPONENT_VERSION = "P2"

SIGNS = ("Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius",
         "Pisces")
PLANETS = record.PLANETS
DIGNITIES = ("domicile", "hadda", "decan", "ninth_part")
RELATIONS = ("own", "friend", "enemy")

#: W1 printed 186 to 187 (Vamana), by sign.
DOMICILE = ("Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter")

#: W1 printed 188 to 189: (sign, degree). The fall is the opposite point.
EXALTATION = {"Sun": (0, 10), "Moon": (1, 3), "Mars": (9, 28), "Mercury": (5, 15), "Jupiter": (3, 5), "Venus": (11, 27),
              "Saturn": (6, 20)}

#: W1 printed 188 to 191 (Samjnatantra 1.33 to 1.38): per sign, five (ruler, extent in degrees). R2: Mercury's Virgo hadda is 7.
HADDA = (
    (("Jupiter", 6), ("Venus", 6), ("Mercury", 8), ("Mars", 5), ("Saturn", 5)),
    (("Venus", 8), ("Mercury", 6), ("Jupiter", 8), ("Saturn", 5), ("Mars", 3)),
    (("Mercury", 6), ("Venus", 6), ("Jupiter", 5), ("Mars", 7), ("Saturn", 6)),
    (("Mars", 7), ("Venus", 6), ("Mercury", 6), ("Jupiter", 7), ("Saturn", 4)),
    (("Jupiter", 6), ("Venus", 5), ("Saturn", 7), ("Mercury", 6), ("Mars", 6)),
    (("Mercury", 7), ("Venus", 10), ("Jupiter", 4), ("Mars", 7), ("Saturn", 2)),
    (("Saturn", 6), ("Mercury", 8), ("Jupiter", 7), ("Venus", 7), ("Mars", 2)),
    (("Mars", 7), ("Venus", 4), ("Mercury", 8), ("Jupiter", 5), ("Saturn", 6)),
    (("Jupiter", 12), ("Venus", 5), ("Mercury", 4), ("Mars", 5), ("Saturn", 4)),
    (("Mercury", 7), ("Jupiter", 7), ("Venus", 8), ("Saturn", 4), ("Mars", 4)),
    (("Mercury", 7), ("Venus", 6), ("Jupiter", 7), ("Mars", 5), ("Saturn", 5)),
    (("Venus", 12), ("Jupiter", 4), ("Mercury", 3), ("Mars", 9), ("Saturn", 2)),
)

#: W1 printed 190 to 195: the Chaldean decans, from Mars in weekday order (never the Parashari drekkana).
DECANS = (
    ("Mars", "Sun", "Venus"), ("Mercury", "Moon", "Saturn"), ("Jupiter", "Mars", "Sun"), ("Venus", "Mercury", "Moon"),
    ("Saturn", "Jupiter", "Mars"), ("Sun", "Venus", "Mercury"), ("Moon", "Saturn", "Jupiter"), ("Mars", "Sun", "Venus"),
    ("Mercury", "Moon", "Saturn"), ("Jupiter", "Mars", "Sun"), ("Venus", "Mercury", "Moon"), ("Saturn", "Jupiter", "Mars"),
)

#: W1 printed 194 to 197: the first ninth-part's sign, by element (fire Aries, earth Capricorn, air Libra, water Cancer). R6.
NINTH_PART_START = (0, 9, 6, 3, 0, 9, 6, 3, 0, 9, 6, 3)

#: D9 = F4 (Tajikasara 73, W1 printed 185): two constant groups, mutually friends, each the other's enemy. R4: no Rahu.
F4_GROUPS = (frozenset({"Sun", "Moon", "Mars", "Jupiter"}), frozenset({"Mercury", "Venus", "Saturn"}))

#: R1: the verses' twofold values (own, friend, enemy).
TWOFOLD = {"domicile": (Fraction(30), Fraction(15), Fraction(15, 2)),
           "hadda": (Fraction(15), Fraction(15, 2), Fraction(15, 4)),
           "decan": (Fraction(10), Fraction(5), Fraction(5, 2)),
           "ninth_part": (Fraction(5), Fraction(5, 2), Fraction(5, 4))}
DIVISOR = 4
EXALTATION_DIVISOR = 9

#: D19 = T1 (W1 printed 451 to 453): (day, night) by sign.
TRIPLICITY_T1 = (
    ("Sun", "Jupiter"), ("Venus", "Moon"), ("Saturn", "Mercury"), ("Venus", "Mars"), ("Jupiter", "Sun"), ("Moon", "Venus"),
    ("Mercury", "Saturn"), ("Mars", "Venus"), ("Saturn", "Saturn"), ("Mars", "Mars"), ("Jupiter", "Jupiter"), ("Moon", "Moon"),
)

CHOICES = (("friendship", "F4"), ("triplicity", "T1"), ("strength_scheme", "twofold"), ("divisor", str(DIVISOR)),
           ("exaltation_divisor", str(EXALTATION_DIVISOR)), ("ownership", "[start, end)"))

#: ADR-0151 s1 and s12.2 (D9): carried by every friendship-dependent output. Fixed provenance, never computed.
SOURCE_SELECTION = (("friendship_table", "F4"), ("decision", "D9"), ("source_selection_confidence", "low"),
                    ("nature", "a fixed qualifier on the choice of source; not a computed, empirical or predictive confidence"))


class TajikaDignityError(ValueError):
    """Every refusal of TAJIKA_DIGNITY_V1."""


@dataclass(frozen=True, slots=True)
class DignityPoint:
    """A planet's four dignities, its exaltation strength and its vimshopaka at one longitude, all exact."""

    planet: str
    longitude: Fraction
    sign: int
    domicile: str
    domicile_relation: str
    domicile_value: Fraction
    hadda: str
    hadda_relation: str
    hadda_value: Fraction
    decan: str
    decan_relation: str
    decan_value: Fraction
    ninth_part_sign: int
    ninth_part: str
    ninth_part_relation: str
    ninth_part_value: Fraction
    exaltation_arc: Fraction
    exaltation: Fraction
    raw: Fraction
    vimshopaka: Fraction
    source_selection: tuple


@dataclass(frozen=True, slots=True)
class DignityInterval:
    """Every value each dignity takes over a closed interval, and the strength's infimum and supremum there."""

    planet: str
    low: Fraction
    high: Fraction
    domicile: tuple
    hadda: tuple
    decan: tuple
    ninth_part: tuple
    infimum: Fraction
    infimum_attained: bool
    supremum: Fraction
    supremum_attained: bool
    source_selection: tuple


@dataclass(frozen=True, slots=True)
class DignityState:
    """One categorical output across the birth-time interval: the values proved attained, every value possible, and the state."""

    output: str
    state: str
    values: tuple
    possible: tuple
    reason: str
    source_selection: tuple | None


@dataclass(frozen=True, slots=True)
class PlanetStrength:
    """A planet's longitude enclosure E across the birth-time interval (its ends unwrapped), the vimshopaka's bounds over E,
    and its value at the recorded longitude. Each `*_attained_in_enclosure` flag says whether that bound is reached at some
    longitude inside E: a property of the enclosure, not attainment by a birth (ADR-0151 s12.1)."""

    planet: str
    state: str
    enclosure_low: str | None
    enclosure_high: str | None
    infimum: str | None
    infimum_attained_in_enclosure: bool | None
    supremum: str | None
    supremum_attained_in_enclosure: bool | None
    at_recorded_longitude: str
    reason: str
    source_selection: tuple


@dataclass(frozen=True, slots=True)
class TajikaDignityComponent:
    """The TAJIKA_DIGNITY_V1 component record of one annual base record (DP-045 s4.2)."""

    identity: str
    base: str
    capability: str
    version: str
    profile: str
    choices: tuple
    source_selection: tuple
    states: tuple
    strengths: tuple
    at_recorded_birth: tuple


# ------------------------------------------------------------------------------------------------------------ inputs


def _planet(planet) -> str:
    if type(planet) is not str or planet not in PLANETS:
        raise TajikaDignityError(f"the planet must be one of {', '.join(PLANETS)}")
    return planet


def _exact(value, name: str) -> Fraction:
    if type(value) is bool or not isinstance(value, (int, float, Fraction)):
        raise TajikaDignityError(f"{name} must be a real number (int, float or Fraction), not {type(value).__name__}")
    if isinstance(value, float) and not math.isfinite(value):
        raise TajikaDignityError(f"{name} must be finite")
    return Fraction(value)


# ----------------------------------------------------------------------------------------------------------- tables


def relation(planet: str, ruler: str) -> str:
    """The ruler's relation to the planet under F4: own, friend or enemy (F4 has no neutral). Accompanied by SOURCE_SELECTION:
    F4 was selected with low source-selection confidence (D9; ADR-0151 s12.2)."""

    _planet(planet)
    _planet(ruler)
    if planet == ruler:
        return "own"
    return "friend" if any(planet in group and ruler in group for group in F4_GROUPS) else "enemy"


def triplicity_ruler(sign: int, day_night: str) -> str:
    """The T1 triplicity ruler of a sign (0 Aries to 11 Pisces) by day or by night."""

    if type(sign) is not int or not 0 <= sign <= 11:
        raise TajikaDignityError("the sign must be an integer from 0 (Aries) to 11 (Pisces)")
    if day_night not in ("day", "night") or type(day_night) is not str:
        raise TajikaDignityError("day_night must be 'day' or 'night'")
    return TRIPLICITY_T1[sign][0 if day_night == "day" else 1]


def _lords(x: Fraction) -> tuple:
    """(sign, domicile, hadda, decan, ninth-part sign, ninth-part ruler) at x in [0, 360)."""

    sign = int(x // 30)
    degree = x - 30 * sign
    end, hadda = 0, None
    for ruler, extent in HADDA[sign]:
        end += extent
        if degree < end:
            hadda = ruler
            break
    decan = DECANS[sign][int(degree // 10)]
    ninth_sign = (NINTH_PART_START[sign] + int(degree * 3 // 10)) % 12
    return sign, DOMICILE[sign], hadda, decan, ninth_sign, DOMICILE[ninth_sign]


def _arc(planet: str, x: Fraction) -> Fraction:
    sign, degree = EXALTATION[planet]
    fall = (30 * sign + degree + 180) % 360
    distance = (x - fall) % 360
    return min(distance, 360 - distance)


def _categorical(planet: str, x: Fraction) -> tuple:
    """((ruler, relation, value) for each dignity, ninth-part sign) at x."""

    _sign, domicile, hadda, decan, ninth_sign, ninth = _lords(x)
    found = []
    for dignity, ruler in zip(DIGNITIES, (domicile, hadda, decan, ninth)):
        rel = relation(planet, ruler)
        found.append((ruler, rel, TWOFOLD[dignity][RELATIONS.index(rel)]))
    return tuple(found), ninth_sign


def _constant(planet: str, x: Fraction) -> Fraction:
    return sum(value for _ruler, _rel, value in _categorical(planet, x)[0])


def _strength(planet: str, constant: Fraction, x: Fraction) -> Fraction:
    return (constant + _arc(planet, x % 360) / EXALTATION_DIVISOR) / DIVISOR


def dignity(planet: str, longitude) -> DignityPoint:
    """The four dignities, the exaltation strength and the vimshopaka of a planet at a sidereal longitude in [0, 360)."""

    planet = _planet(planet)
    x = _exact(longitude, "the longitude")
    if not 0 <= x < 360:
        raise TajikaDignityError("the longitude must lie in [0, 360)")
    (dom, had, dec, nin), ninth_sign = _categorical(planet, x)
    arc = _arc(planet, x)
    exaltation = arc / EXALTATION_DIVISOR
    raw = dom[2] + had[2] + dec[2] + nin[2] + exaltation
    return DignityPoint(planet=planet, longitude=x, sign=int(x // 30),
                        domicile=dom[0], domicile_relation=dom[1], domicile_value=dom[2],
                        hadda=had[0], hadda_relation=had[1], hadda_value=had[2],
                        decan=dec[0], decan_relation=dec[1], decan_value=dec[2],
                        ninth_part_sign=ninth_sign, ninth_part=nin[0], ninth_part_relation=nin[1], ninth_part_value=nin[2],
                        exaltation_arc=arc, exaltation=exaltation, raw=raw, vimshopaka=raw / DIVISOR,
                        source_selection=SOURCE_SELECTION)


# ------------------------------------------------------------------------------------------- surfaces and intervals


def _breakpoints(planet: str) -> tuple:
    """Every decision surface in [0, 360): the categorical boundaries, and the planet's exaltation and fall (kinks)."""

    points = set()
    for sign in range(12):
        base = Fraction(30 * sign)
        points.add(base)
        end = 0
        for _ruler, extent in HADDA[sign][:-1]:
            end += extent
            points.add(base + end)
        points |= {base + 10, base + 20}
        points |= {base + Fraction(10 * k, 3) for k in range(1, 9)}
    sign, degree = EXALTATION[planet]
    exaltation = Fraction(30 * sign + degree)
    points |= {exaltation, (exaltation + 180) % 360}
    return tuple(sorted(points))


_BREAKPOINTS = {planet: _breakpoints(planet) for planet in PLANETS}


def _surfaces_in(planet: str, low: Fraction, high: Fraction) -> list:
    """Every surface u with low < u <= high, in unwrapped coordinates."""

    found = []
    turn = math.floor(low / 360)
    while 360 * turn <= high:
        for point in _BREAKPOINTS[planet]:
            u = 360 * turn + point
            if low < u <= high:
                found.append(u)
        turn += 1
    return sorted(found)


def _labels(planet: str, x: Fraction) -> tuple:
    cats, _ninth = _categorical(planet, x % 360)
    return tuple(f"{ruler}:{rel}" for ruler, rel, _value in cats)


def _scan(planet: str, low: Fraction, high: Fraction) -> tuple:
    """(value sets per dignity, candidates [(value, attained)]) over the closed interval [low, high], low <= high <= low + 360."""

    sets = [set() for _ in DIGNITIES]
    candidates = []
    points = [low] + _surfaces_in(planet, low, high)
    if points[-1] < high:
        points.append(high)
    for a, c in zip(points, points[1:]):
        if not a < c:
            continue
        middle = (a + c) / 2
        constant = _constant(planet, middle % 360)
        for k, label in enumerate(_labels(planet, middle)):
            sets[k].add(label)
        candidates.append((_strength(planet, constant, a), True))
        candidates.append((_strength(planet, constant, c), False))
    for k, label in enumerate(_labels(planet, high)):
        sets[k].add(label)
    candidates.append((_strength(planet, _constant(planet, high % 360), high), True))
    return sets, candidates


def _extremum(candidates: list, pick) -> tuple:
    value = pick(v for v, _attained in candidates)
    return value, any(attained for v, attained in candidates if v == value)


def interval_dignity(planet: str, low, high) -> DignityInterval:
    """Every (ruler, relation) each dignity takes over the closed interval [low, high], wrapping past 360, and the
    vimshopaka's infimum and supremum there, each marked attained or a one-sided limit. Requires low <= high < low + 360."""

    planet = _planet(planet)
    lo, hi = _exact(low, "low"), _exact(high, "high")
    if not lo <= hi:
        raise TajikaDignityError("the interval needs low <= high")
    if not hi - lo < 360:
        raise TajikaDignityError("the interval must be narrower than 360 degrees")
    sets, candidates = _scan(planet, lo, hi)
    infimum, inf_attained = _extremum(candidates, min)
    supremum_, sup_attained = _extremum(candidates, max)
    return DignityInterval(planet=planet, low=lo, high=hi, domicile=tuple(sorted(sets[0])), hadda=tuple(sorted(sets[1])),
                           decan=tuple(sorted(sets[2])), ninth_part=tuple(sorted(sets[3])), infimum=infimum,
                           infimum_attained=inf_attained, supremum=supremum_, supremum_attained=sup_attained,
                           source_selection=SOURCE_SELECTION)


def supremum(planet: str) -> tuple:
    """(value, where, attained): the vimshopaka's supremum over the zodiac, and every location as (longitude, 'attained' or
    'left_limit'). Each piece between surfaces is linear, so its left end (attained) and its right-end limit decide.
    Accompanied by SOURCE_SELECTION: the value rests on F4, selected with low source-selection confidence (D9; ADR-0151 s12.2)."""

    planet = _planet(planet)
    points = _BREAKPOINTS[planet]
    best, where = None, []
    for a, c in zip(points, points[1:] + (Fraction(360),)):
        constant = _constant(planet, (a + c) / 2)
        for x, kind in ((a, "attained"), (c, "left_limit")):
            value = _strength(planet, constant, x)
            if kind == "left_limit" and x < 360 and dignity(planet, x).vimshopaka == value:
                kind = "attained"
            entry = (x % 360, kind)
            if best is None or value > best:
                best, where = value, [entry]
            elif value == best and entry not in where:
                where.append(entry)
    where = tuple(sorted(set(where)))
    return best, where, any(kind == "attained" for _x, kind in where)


# --------------------------------------------------------------------------------------------------- component record


def _fraction_text(value: Fraction) -> str:
    return f"{value.numerator}/{value.denominator}" if value.denominator != 1 else str(value.numerator)


def _source(output: str):
    """SOURCE_SELECTION for an output that depends on F4; None for the triplicity, which does not (ADR-0151 s12.2)."""

    return None if output.startswith("triplicity.") else SOURCE_SELECTION


def _decide(output: str, possible: set, attained: set, reason: str | None) -> DignityState:
    """ADR-0150's rule: STABLE, UNSTABLE or UNKNOWN; UNKNOWN is never shown as STABLE."""

    source = _source(output)
    if reason is not None:
        return DignityState(output, "UNKNOWN", tuple(sorted(attained)), tuple(sorted(possible)), reason, source)
    if len(possible) == 1:
        return DignityState(output, "STABLE", tuple(possible), tuple(possible), "", source)
    if possible == attained:
        return DignityState(output, "UNSTABLE", tuple(sorted(attained)), tuple(sorted(possible)), "", source)
    return DignityState(output, "UNKNOWN", tuple(sorted(attained)), tuple(sorted(possible)),
                        "a possible value is not proved attained by any birth in the interval", source)


def _domicile_label(planet: str, sign: int) -> str:
    return f"{DOMICILE[sign]}:{relation(planet, DOMICILE[sign])}"


def _typed(value):
    if is_dataclass(value):
        return {"type": type(value).__qualname__,
                **{field.name: _typed(getattr(value, field.name)) for field in fields(value) if field.name != "identity"}}
    if isinstance(value, (tuple, list)):
        return [_typed(item) for item in value]
    if isinstance(value, Fraction):
        return _fraction_text(value)
    return value


def _canonical(content) -> str:
    return json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def component_payload(component: TajikaDignityComponent) -> str:
    """The canonical typed content of a component, every field but the identity. Its SHA-256 is the identity."""

    if type(component) is not TajikaDignityComponent:
        raise TajikaDignityError("the payload is read from a TajikaDignityComponent")
    return _canonical(_typed(component))


def _planet_outputs(planet, base, base_states, longitude, speed):
    """The four dignity states, the strength and the at-recorded values of one planet (ADR-0151 s10.6)."""

    sign_state = base_states[f"sign.{planet}"]
    bound = record.RATE_BOUNDS[planet]
    low_t, high_t = base.return_interval
    t_star = base.return_julian_day
    failure = None
    if sign_state.state == "UNKNOWN" and not sign_state.possible:
        failure = f"the base could not bound {planet}: {sign_state.reason}"
    elif not abs(speed) <= bound:
        failure = f"the recorded speed of {planet} exceeds its rate bound"
    elif not low_t <= t_star <= high_t:
        failure = "the recorded return lies outside the return interval"

    domicile_possible = {_domicile_label(planet, sign) for sign in sign_state.possible}
    domicile_attained = {_domicile_label(planet, sign) for sign in sign_state.values}
    states = [_decide(f"domicile.{planet}", domicile_possible, domicile_attained,
                      sign_state.reason if sign_state.state == "UNKNOWN" else None)]

    exact = Fraction(longitude)
    eta = Fraction(record.ETA)
    at_recorded = [None, None, None, None]
    if failure is None:
        # ADR-0151 s12.1: |lambda(t) - lambda(t*)| <= B |t - t*| for every t in [r0, r1], whichever way the planet moves.
        rate = Fraction(bound)
        radius = rate * max(Fraction(t_star) - Fraction(low_t), Fraction(high_t) - Fraction(t_star)) + eta
        low, high = exact - radius, exact + radius
        if high - low >= 360:
            high = low + 360
        sets, candidates = _scan(planet, low, high)
        near, _near_candidates = _scan(planet, exact - eta, exact + eta)
        for k, dignity_name in enumerate(DIGNITIES[1:], start=1):
            attained = set(near[k]) if len(near[k]) == 1 else set()
            states.append(_decide(f"{dignity_name}.{planet}", set(sets[k]), attained, None))
            at_recorded[k] = next(iter(attained)) if attained else None
        infimum, inf_attained = _extremum(candidates, min)
        supremum_, sup_attained = _extremum(candidates, max)
        strength = PlanetStrength(planet, "ENCLOSED", _fraction_text(low), _fraction_text(high), _fraction_text(infimum),
                                  inf_attained, _fraction_text(supremum_), sup_attained,
                                  _fraction_text(dignity(planet, exact % 360).vimshopaka), "", SOURCE_SELECTION)
    else:
        for dignity_name in DIGNITIES[1:]:
            output = f"{dignity_name}.{planet}"
            states.append(DignityState(output, "UNKNOWN", (), (), failure, _source(output)))
        strength = PlanetStrength(planet, "UNKNOWN", None, None, None, None, None, None,
                                  _fraction_text(dignity(planet, exact % 360).vimshopaka), failure, SOURCE_SELECTION)
    recorded_sign = dict(base.at_recorded_birth).get(f"sign.{planet}")
    at_recorded[0] = None if recorded_sign is None else _domicile_label(planet, recorded_sign)
    labels = tuple((f"{name}.{planet}", value) for name, value in zip(DIGNITIES, at_recorded))
    return states, strength, labels


def _triplicity(base, base_states):
    lagna, day_night = base_states["varsha_lagna"], base_states["day_night"]
    output = "triplicity.varsha_lagna"
    if (lagna.state == "UNKNOWN" and not lagna.possible) or (day_night.state == "UNKNOWN" and not day_night.possible):
        state = DignityState(output, "UNKNOWN", (), (), "the base could not bound the Varsha Lagna or day or night",
                             _source(output))
    else:
        possible = {triplicity_ruler(sign, dn) for sign in lagna.possible for dn in day_night.possible}
        attained = set()
        for cell in base.cells:
            values = dict(cell.values)
            attained.add(triplicity_ruler(values["varsha_lagna"], values["day_night"]))
        state = _decide(output, possible, attained, None)
    recorded = dict(base.at_recorded_birth)
    sign, dn = recorded.get("varsha_lagna"), recorded.get("day_night")
    return state, (output, None if sign is None or dn is None else triplicity_ruler(sign, dn))


def issue_component(store, entities, base) -> TajikaDignityComponent:
    """Issue (or reproduce, byte-identical) the TAJIKA_DIGNITY_V1 component of a verified, unsuperseded annual base record."""

    try:
        annual, _binding = record._load_base(store, entities, base)
        if record.superseded(store, entities, annual.identity):
            raise TajikaDignityError("the base record is superseded; a component is issued only on a current base")
    except VarshaRecordError as exc:
        raise TajikaDignityError(f"the base record does not verify: {exc}") from exc
    base_states = {state.output: state for state in annual.states}
    states, strengths, at_recorded = [], [], []
    for planet, longitude, speed in annual.planets:
        planet_states, strength, labels = _planet_outputs(planet, annual, base_states, longitude, speed)
        states += planet_states
        strengths.append(strength)
        at_recorded += labels
    triplicity_state, triplicity_label = _triplicity(annual, base_states)
    states.append(triplicity_state)
    at_recorded.append(triplicity_label)
    draft = TajikaDignityComponent(identity="", base=annual.identity, capability=CAPABILITY, version=COMPONENT_VERSION,
                                   profile=annual.profile, choices=CHOICES, source_selection=SOURCE_SELECTION,
                                   states=tuple(states), strengths=tuple(strengths), at_recorded_birth=tuple(at_recorded))
    identity = hashlib.sha256(component_payload(draft).encode("utf-8")).hexdigest()
    return TajikaDignityComponent(identity=identity, base=draft.base, capability=draft.capability, version=draft.version,
                                  profile=draft.profile, choices=draft.choices, source_selection=draft.source_selection,
                                  states=draft.states, strengths=draft.strengths, at_recorded_birth=draft.at_recorded_birth)
