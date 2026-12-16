"""
The sahams (SAHAM_V1; ADR-0159 s9; DP-045 s9).

The forty-five sahams of Nilakantha's Samjnatantra 3.1 to 3.24 that need no house position (D11), each S = A - B + C (mod 360),
with the add-one rule of ST 3.5 (D10 = H1): one sign is added when the addend does not lie on the closed arc from the subtrahend
forward to the minuend. The formulas are the table reconciled from two independent transcriptions (ADR-0159 s7, s8; saham 44 as
W1 reads it, R-a). Sahams 25, 26, 27, 34 and 50 need a house position and are refused, never approximated.

The owner's ruling R-b (ADR-0159 s8):
- an addend that is by formula the same point as the minuend or the subtrahend adds no sign (witnessed);
- a numerical equality of the addend with either end adds no sign and is flagged ENDPOINT (ACE-defined);
- a minuend equal to the subtrahend (a degenerate arc) keeps both values unless both readings agree, flagged DEGENERATE_ARC
  (ACE-defined);
- an enclosure that may cross any of those surfaces keeps both branches.

The component reads an annual base record (VARSHA_RECORD_V1) through its checked loader. Over the birth-time interval each term is
enclosed by P1's rate bounds about its stored value, the categories (day or night, the signs that give lords) are P1's possible
sets, and each saham is STABLE (one branch), BRANCHED (every possible branch, each enclosed, none chosen) or UNKNOWN (with the
reason). The enclosures are sound, not tight. The recorded birth's values are the rule at the stored positions.

The sign lords and the two exaltation points are the values TAJIKA_DIGNITY_V1 certifies, held here and gated equal to it by the
certifier (ADR-0159 s9.5). Every value is exact. It interprets nothing, predicts nothing and computes no confidence.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, fields, is_dataclass
from fractions import Fraction
from itertools import product

from engine.varshaphal import record
from engine.varshaphal.record import VarshaRecordError

CAPABILITY = "SAHAM_V1"
COMPONENT_VERSION = "P6"
TURN = Fraction(360)
SIGN = Fraction(30)
PLANETS = record.PLANETS
INPUTS = PLANETS + ("Lagna",)
NESTED = {"Saham1": 1, "Saham2": 2, "Saham3": 3}
FLAGS = ("DEGENERATE_ARC", "ENDPOINT")
STATES = ("STABLE", "BRANCHED", "UNKNOWN")
SURFACES = ("day_night", "lagna_lord", "sign_lord", "add_one")
DAY_NIGHT = ("day", "night")

NAMES = {
    1: "Punya (Fortune)", 2: "Guru (Teacher)", 3: "Vidya (Knowledge)", 4: "Yasas (Renown)", 5: "Mitra (Friends)",
    6: "Mahatmya (Greatness)", 7: "Asa (Hope)", 8: "Samarthya (Ability)", 9: "Bhratr (Brothers)", 10: "Gaurava (Honour)",
    11: "Rajya (Dominion)", 12: "Pitr (Father)", 13: "Matr (Mother)", 14: "Putra (Children)", 15: "Jivita (Life)",
    16: "Jala (Water)", 17: "Karma (Work)", 18: "Roga (Illness)", 19: "Manmatha (Desire)", 20: "Kali (Strife)",
    21: "Ksama (Forbearance)", 22: "Sastra (Instruction)", 23: "Bandhu (Kinsmen)", 24: "Bhrtya (Serfs)",
    28: "Paradara (Others' wives)", 29: "Anyakarma (Others' work)", 30: "Vanij (Trade)", 31: "Karyasiddhi (Success)",
    32: "Vivaha (Marriage)", 33: "Prasava (Birth)", 35: "Sraddha (Faith)", 36: "Priti (Love)", 37: "Bala (Force)",
    38: "Tanu (Body)", 39: "Jadya (Dullness)", 40: "Vyapara (Occupation)", 41: "Jalapatana (Falling into water)",
    42: "Satru (Enemy)", 43: "Saurya (Valour)", 44: "Upaya (Means)", 45: "Daridrya (Poverty)", 46: "Mahatta (Dignity)",
    47: "Jalapatha (Travel by water)", 48: "Bandhana (Imprisonment)", 49: "Duhitr (Daughters)"}

#: ADR-0159 s9.1: (minuend, subtrahend, addend) by day and by night, the night rule written out.
FORMULAS = {
    1: (("Moon", "Sun", "Lagna"), ("Sun", "Moon", "Lagna")),
    2: (("Sun", "Moon", "Lagna"), ("Moon", "Sun", "Lagna")),
    3: (("Sun", "Moon", "Lagna"), ("Moon", "Sun", "Lagna")),
    4: (("Jupiter", "Saham1", "Lagna"), ("Saham1", "Jupiter", "Lagna")),
    5: (("Saham2", "Saham1", "Venus"), ("Saham1", "Saham2", "Venus")),
    6: (("Saham1", "Mars", "Lagna"), ("Mars", "Saham1", "Lagna")),
    7: (("Saturn", "Venus", "Lagna"), ("Venus", "Saturn", "Lagna")),
    8: (("Mars", "LagnaLord", "Lagna"), ("LagnaLord", "Mars", "Lagna")),
    9: (("Jupiter", "Saturn", "Lagna"), ("Jupiter", "Saturn", "Lagna")),
    10: (("Jupiter", "Moon", "Sun"), ("Jupiter", "Sun", "Moon")),
    11: (("Saturn", "Sun", "Lagna"), ("Sun", "Saturn", "Lagna")),
    12: (("Saturn", "Sun", "Lagna"), ("Sun", "Saturn", "Lagna")),
    13: (("Moon", "Venus", "Lagna"), ("Venus", "Moon", "Lagna")),
    14: (("Jupiter", "Moon", "Lagna"), ("Jupiter", "Moon", "Lagna")),
    15: (("Saturn", "Jupiter", "Lagna"), ("Jupiter", "Saturn", "Lagna")),
    16: (("Moon", "Venus", "Lagna"), ("Venus", "Moon", "Lagna")),
    17: (("Mars", "Mercury", "Lagna"), ("Mercury", "Mars", "Lagna")),
    18: (("Lagna", "Moon", "Lagna"), ("Lagna", "Moon", "Lagna")),
    19: (("Moon", "LagnaLord", "Lagna"), ("LagnaLord", "Moon", "Lagna")),
    20: (("Jupiter", "Mars", "Lagna"), ("Mars", "Jupiter", "Lagna")),
    21: (("Jupiter", "Mars", "Lagna"), ("Mars", "Jupiter", "Lagna")),
    22: (("Jupiter", "Saturn", "Mercury"), ("Saturn", "Jupiter", "Mercury")),
    23: (("Mercury", "Moon", "Lagna"), ("Mercury", "Moon", "Lagna")),
    24: (("Moon", "Mercury", "Lagna"), ("Mercury", "Moon", "Lagna")),
    28: (("Venus", "Sun", "Lagna"), ("Venus", "Sun", "Lagna")),
    29: (("Moon", "Saturn", "Lagna"), ("Saturn", "Moon", "Lagna")),
    30: (("Moon", "Mercury", "Lagna"), ("Moon", "Mercury", "Lagna")),
    31: (("Saturn", "Sun", "LordOfSunSign"), ("Saturn", "Moon", "LordOfMoonSign")),
    32: (("Venus", "Saturn", "Lagna"), ("Venus", "Saturn", "Lagna")),
    33: (("Jupiter", "Mercury", "Lagna"), ("Mercury", "Jupiter", "Lagna")),
    35: (("Venus", "Mars", "Lagna"), ("Venus", "Mars", "Lagna")),
    36: (("Saham3", "Saham1", "Lagna"), ("Saham3", "Saham1", "Lagna")),
    37: (("Jupiter", "Saham1", "Lagna"), ("Saham1", "Jupiter", "Lagna")),
    38: (("Jupiter", "Saham1", "Lagna"), ("Saham1", "Jupiter", "Lagna")),
    39: (("Mars", "Saturn", "Mercury"), ("Saturn", "Mars", "Mercury")),
    40: (("Mars", "Mercury", "Lagna"), ("Mars", "Mercury", "Lagna")),
    41: (("Saturn", "Moon", "Lagna"), ("Moon", "Saturn", "Lagna")),
    42: (("Mars", "Saturn", "Lagna"), ("Saturn", "Mars", "Lagna")),
    43: (("Saham1", "Mars", "Lagna"), ("Mars", "Saham1", "Lagna")),
    44: (("Sun", "Jupiter", "Lagna"), ("Jupiter", "Sun", "Lagna")),
    45: (("Saham1", "Mercury", "Mercury"), ("Mercury", "Saham1", "Mercury")),
    46: (("Aries10", "Sun", "Lagna"), ("Taurus3", "Moon", "Lagna")),
    47: (("Cancer15", "Saturn", "Lagna"), ("Saturn", "Cancer15", "Lagna")),
    48: (("Saham1", "Saturn", "Lagna"), ("Saturn", "Saham1", "Lagna")),
    49: (("Venus", "Moon", "Lagna"), ("Venus", "Moon", "Lagna")),
}
SAHAMS = tuple(sorted(FORMULAS))
#: D11 (ADR-0159 s2): refused, never approximated. Each needs a house position.
EXCLUDED = {25: "Mrtyu (Death): the eighth house", 26: "Desantara (Foreign countries): the ninth house and its lord",
            27: "Artha (Wealth): the second house and its lord", 34: "Santapa (Affliction): the sixth house",
            50: "Asva (Horses): the eleventh house"}
#: If the lagna lord is the named planet, this formula by day and by night (ADR-0159 s9.1).
EXCEPTIONS = {8: ("Mars", ("Jupiter", "Mars", "Lagna")), 19: ("Moon", ("Sun", "Moon", "Lagna"))}
#: Sign lords, Aries (0) to Pisces (11): TAJIKA_DIGNITY_V1's domicile rulers (D3's sign houses).
LORDS = ("Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter")
#: The Sun's and the Moon's exaltations (TAJIKA_DIGNITY_V1's) and the middle of Cancer, degrees of sidereal longitude.
FIXED_POINTS = {"Aries10": Fraction(10), "Taurus3": Fraction(33), "Cancer15": Fraction(105)}
#: The sahams whose formula is the same by day and by night and reads no nested saham.
DAY_NIGHT_FREE = tuple(n for n in SAHAMS if FORMULAS[n][0] == FORMULAS[n][1] and not set(FORMULAS[n][0]) & set(NESTED))
CHOICES = (
    ("formulas", "Samjnatantra 3.1 to 3.24, reconciled from two independent transcriptions (ADR-0159 s7, s8)"),
    ("add_one", "D10 = H1: one sign added when the addend is off the closed arc from the subtrahend forward to the minuend"),
    ("scope", "D11: the 45 that need no house position; 25, 26, 27, 34 and 50 refused"),
    ("houses", "D3: sign houses; the lagna lord is the lord of the Varsha Lagna's sign"),
    ("saham_44", "R-a: Sun - Jupiter by day, Jupiter - Sun by night (W1); source confidence low to medium"),
    ("structural", "R-b: an addend that is the minuend or the subtrahend by formula adds no sign (witnessed)"),
    ("endpoint", "R-b: a numerical equality of the addend with either end adds no sign, flagged ENDPOINT (ACE-defined)"),
    ("degenerate", "R-b: minuend equal to subtrahend keeps both values unless both readings agree, DEGENERATE_ARC (ACE-defined)"),
    ("nested", "a nested saham with two values gives the union of the outer values (ACE-defined)"),
    ("signs", "a sign is floor(longitude / 30), [start, end) (ACE-defined)"),
    ("enclosure", "each term within P1's rate bound times the return interval's half-width plus ETA; a nested saham as the "
                  "hull of its branches (ACE-defined); sound, not tight"),
)
VARIANTS = (
    ("H2", "no add-one (DP-045 s9.3); recorded, not computed"),
    ("V44-S", "saham 44 as Saturn - Jupiter by day, Jupiter - Saturn by night (W2; W1's manuscript G); recorded, not computed"),
    ("TM27", "saham 8 as Mars - Jupiter when Mars is the lagna lord (Tajikamuktavali 27); recorded, not computed"),
)


class SahamError(ValueError):
    """A refused input or base record."""


@dataclass(frozen=True, slots=True)
class Evaluation:
    """The add-one rule at exact values: one value, or two for an unresolved degenerate arc, and its flags."""

    values: tuple
    flags: tuple


@dataclass(frozen=True, slots=True)
class SahamValue:
    """One saham at exact positions: its resolved formula, value or values and flags; or no value, with the reason."""

    number: int
    name: str
    formula: tuple | None
    values: tuple
    flags: tuple
    reason: str


@dataclass(frozen=True, slots=True)
class Branch:
    """One possible branch over the birth-time interval: its formula and sign, and a sound enclosure (center, radius)."""

    day_night: tuple
    minuend: str
    subtrahend: str
    addend: str
    add_one: bool
    center: Fraction
    radius: Fraction


@dataclass(frozen=True, slots=True)
class SahamState:
    """One saham across the birth-time interval: STABLE, BRANCHED or UNKNOWN (ADR-0159 s9.4)."""

    number: int
    name: str
    state: str
    branches: tuple
    surfaces: tuple
    reason: str


@dataclass(frozen=True, slots=True)
class SahamComponent:
    """The SAHAM_V1 component of one annual base record (ADR-0159 s9.5). Not persisted."""

    identity: str
    base: str
    capability: str
    version: str
    profile: str
    choices: tuple
    variants: tuple
    excluded: tuple
    radii: tuple
    states: tuple
    at_recorded_birth: tuple


# ------------------------------------------------------------------------------------------------------------ inputs


def _number(number) -> int:
    if type(number) is not int:
        raise SahamError(f"a saham is named by its number, an integer from 1 to 50, not {number!r}")
    if number in EXCLUDED:
        raise SahamError(f"saham {number}, {EXCLUDED[number]}, needs a house position and is excluded by D11 (ADR-0159 s2); "
                         "refused, never approximated")
    if number not in FORMULAS:
        raise SahamError(f"there is no saham {number}: the Samjnatantra's are numbered 1 to 50")
    return number


def _day_night(value) -> str:
    if type(value) is not str or value not in DAY_NIGHT:
        raise SahamError("day_night must be 'day' or 'night'")
    return value


def _sign(value, name: str) -> int:
    if type(value) is not int or not 0 <= value <= 11:
        raise SahamError(f"{name} must be an integer from 0 (Aries) to 11 (Pisces)")
    return value


def _exact(value, name: str) -> Fraction:
    if type(value) is bool or not isinstance(value, (int, float, Fraction)):
        raise SahamError(f"{name} must be a real number")
    if isinstance(value, float) and not math.isfinite(value):
        raise SahamError(f"{name} must be finite")
    return Fraction(value)


def _longitude(value, name: str) -> Fraction:
    return _exact(value, name) % TURN


def _sign_of(longitude: Fraction) -> int:
    return int(math.floor(longitude / SIGN)) % 12


# -------------------------------------------------------------------------------------------------------- the rules


def _resolve(number: int, day_night: str, lagna_sign, sun_sign, moon_sign) -> tuple:
    if number in EXCEPTIONS and LORDS[lagna_sign] == EXCEPTIONS[number][0]:
        return EXCEPTIONS[number][1]
    terms = FORMULAS[number][DAY_NIGHT.index(day_night)]
    named = {"LagnaLord": lambda: LORDS[lagna_sign], "LordOfSunSign": lambda: LORDS[sun_sign],
             "LordOfMoonSign": lambda: LORDS[moon_sign]}
    return tuple(named[term]() if term in named else term for term in terms)


def formula(number, day_night, lagna_sign, sun_sign, moon_sign) -> tuple:
    """The resolved (minuend, subtrahend, addend) of a saham (ADR-0159 s9.1). Signs 0 (Aries) to 11 (Pisces)."""

    return _resolve(_number(number), _day_night(day_night), _sign(lagna_sign, "lagna_sign"), _sign(sun_sign, "sun_sign"),
                    _sign(moon_sign, "moon_sign"))


def _rule(a: Fraction, b: Fraction, c: Fraction, structural: bool) -> Evaluation:
    raw = (a - b + c) % TURN
    flags = []
    if a == b:
        flags.append("DEGENERATE_ARC")
    if not structural and (c == a or c == b):
        flags.append("ENDPOINT")
    if structural:
        values = {raw}
    elif a == b:
        values = {raw} if c == b else {raw, (raw + SIGN) % TURN}
    elif c == a or c == b:
        values = {raw}
    else:
        values = {(raw + SIGN) % TURN} if (c - b) % TURN > (a - b) % TURN else {raw}
    return Evaluation(tuple(sorted(values)), tuple(flags))


def saham_value(minuend, subtrahend, addend, structural=False) -> Evaluation:
    """ADR-0159 s9.2 at exact values: S = A - B + C (mod 360), with the add-one rule of D10 = H1 and R-b."""

    if type(structural) is not bool:
        raise SahamError("structural must be True or False")
    return _rule(_longitude(minuend, "the minuend"), _longitude(subtrahend, "the subtrahend"),
                 _longitude(addend, "the addend"), structural)


def _needs(number: int, day_night: str) -> tuple:
    """(lagna sign, Sun's sign, Moon's sign): which signs the formula reads."""

    terms = FORMULAS[number][DAY_NIGHT.index(day_night)]
    return number in EXCEPTIONS or "LagnaLord" in terms, "LordOfSunSign" in terms, "LordOfMoonSign" in terms


def _value(number: int, day_night: str, positions: dict, signs: dict, cache: dict) -> SahamValue:
    if number in cache:
        return cache[number]
    needs = dict(zip(("Lagna", "Sun", "Moon"), _needs(number, day_night)))
    missing = [body for body, needed in needs.items() if needed and signs.get(body) is None]
    if missing:
        found = SahamValue(number, NAMES[number], None, (), (),
                           f"the sign of {missing[0]} has no value at the recorded birth (within ETA of a sign boundary)")
        cache[number] = found
        return found
    terms = _resolve(number, day_night, signs.get("Lagna"), signs.get("Sun"), signs.get("Moon"))
    options = []
    for term in terms:
        if term in FIXED_POINTS:
            options.append((FIXED_POINTS[term],))
        elif term in NESTED:
            inner = _value(NESTED[term], day_night, positions, signs, cache)
            if not inner.values:
                found = SahamValue(number, NAMES[number], terms, (), (), f"saham {NESTED[term]} has no value: {inner.reason}")
                cache[number] = found
                return found
            options.append(inner.values)
        else:
            if term not in positions:
                raise SahamError(f"no position for {term}")
            options.append((positions[term],))
    structural = terms[2] in terms[:2]
    values, flags = set(), set()
    for a, b, c in product(*options):
        result = _rule(a, b, c, structural)
        values.update(result.values)
        flags.update(result.flags)
    found = SahamValue(number, NAMES[number], terms, tuple(sorted(values)), tuple(f for f in FLAGS if f in flags), "")
    cache[number] = found
    return found


def _positions(positions, required: bool) -> dict:
    if not isinstance(positions, dict):
        raise SahamError("positions must be a dict of longitudes by name")
    unknown = set(positions) - set(INPUTS)
    if unknown:
        raise SahamError(f"unknown positions {sorted(map(str, unknown))}; the inputs are {INPUTS}")
    if required:
        for name in INPUTS:
            if name not in positions:
                raise SahamError(f"no position for {name}")
    return {name: _longitude(value, f"the position of {name}") for name, value in positions.items()}


def _signs_of(positions: dict) -> dict:
    return {body: _sign_of(positions[body]) if body in positions else None for body in ("Lagna", "Sun", "Moon")}


def saham(number, positions, day_night) -> SahamValue:
    """One saham at exact positions (only the terms it reads are required; the signs come from those positions)."""

    number = _number(number)
    day_night = _day_night(day_night)
    exact = _positions(positions, required=False)
    signs = _signs_of(exact)
    needs = dict(zip(("Lagna", "Sun", "Moon"), _needs(number, day_night)))
    for body, needed in needs.items():
        if needed and signs[body] is None:
            raise SahamError(f"no position for {body}")
    return _value(number, day_night, exact, signs, {})


def evaluate(positions, day_night) -> tuple:
    """The 45 sahams at exact positions of the seven planets and the Lagna (ADR-0159 s9.1, s9.2)."""

    day_night = _day_night(day_night)
    exact = _positions(positions, required=True)
    signs = _signs_of(exact)
    cache = {}
    return tuple(_value(number, day_night, exact, signs, cache) for number in SAHAMS)


# ------------------------------------------------------------------------------------------------------ enclosures


def _avoids(x: tuple, y: tuple) -> bool:
    """Whether the surface x = y is strictly avoided by the two enclosures (touching counts as crossing)."""

    d = (x[0] - y[0]) % TURN
    w = x[1] + y[1]
    return w < d < TURN - w


def _hull(arcs: list) -> tuple:
    """The smallest arc covering every (center, radius) arc: the complement of the largest gap of their union."""

    if any(2 * radius >= TURN for _center, radius in arcs):
        return Fraction(0), TURN / 2
    pieces = []
    for center, radius in arcs:
        start = (center - radius) % TURN
        end = start + 2 * radius
        if end > TURN:
            pieces += [(start, TURN), (Fraction(0), end - TURN)]
        else:
            pieces.append((start, end))
    pieces.sort()
    merged = [list(pieces[0])]
    for start, end in pieces[1:]:
        if start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    gaps = [(merged[k][1], merged[k + 1][0]) for k in range(len(merged) - 1)]
    gaps.append((merged[-1][1], merged[0][0] + TURN))
    low, high = max(gaps, key=lambda gap: gap[1] - gap[0])
    if high - low <= 0:
        return Fraction(0), TURN / 2
    length = TURN - (high - low)
    return (high + length / 2) % TURN, length / 2


def _enclose(centers: dict, radii: dict, categories: dict, reasons: dict) -> tuple:
    """The 45 states (ADR-0159 s9.4). `centers[name]` is None when that input has no enclosure; `categories` holds the possible
    sets of day_night, Lagna, Sun and Moon (signs); `reasons` the reason for each unavailable input or empty set."""

    raw, hulls, out = {}, {}, []
    for number in SAHAMS:
        free = number in DAY_NIGHT_FREE
        nights = ("day",) if free else tuple(d for d in DAY_NIGHT if d in categories["day_night"])
        reason = None if nights else reasons.get("day_night", "day or night has no possible value")
        surfaces, found = set(), []
        if not free and len(nights) > 1:
            surfaces.add("day_night")
        for night in nights:
            if reason:
                break
            needs = dict(zip(("Lagna", "Sun", "Moon"), _needs(number, night)))
            sets = {}
            for body, needed in needs.items():
                sets[body] = tuple(sorted(categories[body])) if needed else (0,)
                if needed and not sets[body]:
                    reason = reasons.get(body, f"the sign of {body} has no possible value")
            if reason:
                break
            resolutions = sorted({_resolve(number, night, lagna, sun, moon)
                                  for lagna, sun, moon in product(sets["Lagna"], sets["Sun"], sets["Moon"])})
            if len(resolutions) > 1:
                surfaces.add("lagna_lord" if needs["Lagna"] else "sign_lord")
            for terms in resolutions:
                enclosures = []
                for term in terms:
                    if term in FIXED_POINTS:
                        enclosures.append((FIXED_POINTS[term], Fraction(0)))
                    elif term in NESTED:
                        inner = hulls.get((NESTED[term], night))
                        if inner is None:
                            reason = f"saham {NESTED[term]} has no enclosure"
                            break
                        enclosures.append(inner)
                    elif centers[term] is None:
                        reason = reasons.get(term, f"{term} has no enclosure")
                        break
                    else:
                        enclosures.append((centers[term], radii[term]))
                if reason:
                    break
                ea, eb, ec = enclosures
                if terms[2] in terms[:2]:
                    adds = (False,)
                elif _avoids(ec, ea) and _avoids(ec, eb) and _avoids(ea, eb):
                    adds = ((ec[0] - eb[0]) % TURN > (ea[0] - eb[0]) % TURN,)
                else:
                    adds = (False, True)
                    surfaces.add("add_one")
                radius = ea[1] + eb[1] + ec[1]
                for add in adds:
                    center = (ea[0] - eb[0] + ec[0] + (SIGN if add else 0)) % TURN
                    found.append((night, terms, add, center, radius))
        if reason is None and any(2 * item[4] >= TURN for item in found):
            reason = "an enclosure is not narrower than the circle"
        raw[number] = found
        if number in NESTED.values():
            for night in DAY_NIGHT:
                arcs = [(item[3], item[4]) for item in found if item[0] == night or free]
                if reason is None and arcs:
                    hulls[(number, night)] = _hull(arcs)
        if reason:
            out.append(SahamState(number, NAMES[number], "UNKNOWN", (), (), reason))
            continue
        merged = {}
        for night, terms, add, center, radius in found:
            labels = DAY_NIGHT if free else (night,)
            merged.setdefault((terms, add, center, radius), set()).update(labels)
        branches = tuple(Branch(tuple(d for d in DAY_NIGHT if d in labels), *terms, add, center, radius)
                         for (terms, add, center, radius), labels in sorted(merged.items(), key=lambda item: (
                             item[0][0], item[0][1], item[0][2], item[0][3])))
        state = "STABLE" if len(branches) == 1 else "BRANCHED"
        out.append(SahamState(number, NAMES[number], state, branches, tuple(s for s in SURFACES if s in surfaces), ""))
    return tuple(out)


def enclose(centers, radii, day_nights, lagna_signs, sun_signs, moon_signs) -> tuple:
    """The 45 states over a box (ADR-0159 s9.4): each input within its radius of its center (None: no enclosure), and the
    possible sets of day or night and of the signs of the Lagna, the Sun and the Moon."""

    if not isinstance(centers, dict) or set(centers) != set(INPUTS):
        raise SahamError(f"centers must hold exactly {INPUTS}")
    if not isinstance(radii, dict) or set(radii) != set(INPUTS):
        raise SahamError(f"radii must hold exactly {INPUTS}")
    exact_centers, exact_radii = {}, {}
    for name in INPUTS:
        exact_centers[name] = None if centers[name] is None else _longitude(centers[name], f"the center of {name}")
        exact_radii[name] = _exact(radii[name], f"the radius of {name}")
        if exact_radii[name] < 0:
            raise SahamError(f"the radius of {name} must not be negative")
    categories = {"day_night": {_day_night(value) for value in day_nights},
                  "Lagna": {_sign(value, "a lagna sign") for value in lagna_signs},
                  "Sun": {_sign(value, "a sign of the Sun") for value in sun_signs},
                  "Moon": {_sign(value, "a sign of the Moon") for value in moon_signs}}
    return _enclose(exact_centers, exact_radii, categories, {})


# ------------------------------------------------------------------------------------------------------ the record


def _text(value: Fraction) -> str:
    return f"{value.numerator}/{value.denominator}" if value.denominator != 1 else str(value.numerator)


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


def component_payload(component: SahamComponent) -> str:
    """The canonical typed content of a component, every field but the identity. Its SHA-256 is the identity."""

    if type(component) is not SahamComponent:
        raise SahamError("the payload is read from a SahamComponent")
    return _canonical(_typed(component))


def issue_component(store, entities, base) -> SahamComponent:
    """Issue (or reproduce, byte-identical) the SAHAM_V1 component of a verified, unsuperseded annual base record."""

    try:
        annual, _binding = record._load_base(store, entities, base)
        if record.superseded(store, entities, annual.identity):
            raise SahamError("the base record is superseded; a component is issued only on a current base")
    except VarshaRecordError as exc:
        raise SahamError(f"the base record does not verify: {exc}") from exc

    states = {state.output: state for state in annual.states}
    recorded = dict(annual.at_recorded_birth)
    t_star = Fraction(annual.return_julian_day)
    low, high = (Fraction(x) for x in annual.return_interval)
    delta = max(t_star - low, high - t_star, Fraction(0))
    eta = Fraction(record.ETA)
    radii = {planet: Fraction(record.RATE_BOUNDS[planet]) * delta + eta for planet in PLANETS}
    radii["Lagna"] = Fraction(record.RATE_BOUNDS["ascendant"]) * delta + eta
    positions = {planet: Fraction(longitude) % TURN for planet, longitude, _speed in annual.planets}
    positions["Lagna"] = Fraction(annual.varsha_lagna) % TURN

    centers, reasons = dict(positions), {}
    for name in INPUTS:
        output = "varsha_lagna" if name == "Lagna" else f"sign.{name}"
        if not states[output].possible:
            centers[name] = None
            reasons[name] = f"the base could not bound {output}: {states[output].reason}"
    categories = {"day_night": set(states["day_night"].possible), "Lagna": set(states["varsha_lagna"].possible),
                  "Sun": set(states["sign.Sun"].possible), "Moon": set(states["sign.Moon"].possible)}
    for key, output in (("day_night", "day_night"), ("Lagna", "varsha_lagna"), ("Sun", "sign.Sun"), ("Moon", "sign.Moon")):
        if not categories[key]:
            reasons.setdefault(key, f"the base could not bound {output}: {states[output].reason}")
    enclosed = _enclose(centers, radii, categories, reasons)

    signs = {"Lagna": recorded["varsha_lagna"], "Sun": recorded["sign.Sun"], "Moon": recorded["sign.Moon"]}
    night = recorded["day_night"]
    at_recorded = []
    cache = {}
    for number in SAHAMS:
        if night is None and number not in DAY_NIGHT_FREE:
            at_recorded.append(SahamValue(number, NAMES[number], None, (), (),
                                          "day or night has no value at the recorded birth (within ETA of the horizon)"))
            continue
        at_recorded.append(_value(number, night or "day", positions, signs, cache))

    draft = SahamComponent(identity="", base=annual.identity, capability=CAPABILITY, version=COMPONENT_VERSION,
                           profile=annual.profile, choices=CHOICES, variants=VARIANTS, excluded=tuple(sorted(EXCLUDED)),
                           radii=tuple((name, radii[name]) for name in INPUTS), states=enclosed,
                           at_recorded_birth=tuple(at_recorded))
    identity = hashlib.sha256(component_payload(draft).encode("utf-8")).hexdigest()
    return SahamComponent(identity=identity, base=draft.base, capability=draft.capability, version=draft.version,
                          profile=draft.profile, choices=draft.choices, variants=draft.variants, excluded=draft.excluded,
                          radii=draft.radii, states=draft.states, at_recorded_birth=draft.at_recorded_birth)
