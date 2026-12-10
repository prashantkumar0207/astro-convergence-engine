"""
Tajika aspects: places, the numeric value, orbs, itthasala and isarapha (TAJIKA_ASPECT_V1; ADR-0155 s5; DP-045 s7.4 to s7.6).

The rules are W1's (Balabhadra, Hayanaratna, ed. and tr. Gansten, Brill 2020, CC BY 4.0), as ADR-0155 freezes them:
- places counted inclusively from the aspecting planet's sign, with Samarasimha's values and the four kinds (printed 161 to 165);
- D7, N3 (Tuka, Tajikamuktavali 40 to 41, printed 174 to 179) with Samarasimha's ratios for the two sextiles. The value follows
  the remainder of (aspected - aspecting), as printed; the place is reported beside it, never merged (s5.1);
- D8, O1 (the aspecting planet's own orb, before or behind) and O2 (the swifter planet's orb in itthasala and isarapha);
- itthasala (perfected, ongoing, passing, Samarasimha's future, and the cross-sign case) and isarapha, with the retrograde rules
  and the twenty-point strengths (printed 257 to 275); NO_RESULT for equal speeds or a station (ACE conventions, s5.3).

Every value is exact: a longitude or speed is taken as the exact Fraction of the number given. Each sign and each 30-degree
remainder band owns [start, end); orb membership is inclusive at equality (s5.2).

The component record reads an annual base record (VARSHA_RECORD_V1) through its checked loader and states, for each of its 147
outputs, whether it is proved STABLE across the birth-time interval, or UNKNOWN (places, from the base's joint cells, may also be
UNSTABLE). Possible values come from the box of every planet's enclosures (s5.5): longitude L +- (B Delta + ETA), speed
v +- (A Delta + 2J + ETA), Delta = max(t* - r0, r1 - t*), with no direction of motion assumed.

It interprets nothing, predicts nothing and computes no confidence. No year lord is chosen and no timing is produced.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, fields, is_dataclass
from fractions import Fraction

from engine.varshaphal import record
from engine.varshaphal.record import VarshaRecordError

CAPABILITY = "TAJIKA_ASPECT_V1"
COMPONENT_VERSION = "P3"
PLANETS = record.PLANETS

#: W1 printed 161 to 165: the aspect places, counted inclusively, their kinds and Samarasimha's values.
ASPECT_PLACES = (1, 3, 4, 5, 7, 9, 10, 11)
PLACE_KIND = {1: "same_sign_full", 3: "secret_friendship", 4: "secret_enmity", 5: "open_friendship", 7: "open_enmity",
              9: "open_friendship", 10: "secret_enmity", 11: "secret_friendship"}
PLACE_VALUE = {1: Fraction(60), 3: Fraction(40), 4: Fraction(15), 5: Fraction(45), 7: Fraction(60), 9: Fraction(45),
               10: Fraction(15), 11: Fraction(10)}
#: D7: N3 by remainder r, as (multiplier, divisor, points): value = points - multiplier * f / divisor (printed 175, with
#: Samarasimha's rows for r = 2 and 10). Remainders 1, 5, 7 and 11 have no aspect value.
N3_RULES = {0: (2, 1, 60), 2: (4, 3, 40), 3: (1, 1, 30), 4: (3, 2, 45), 6: (2, 1, 60), 8: (3, 2, 45), 9: (1, 1, 30),
            10: (2, 6, 10)}
#: D8: the orbs of light, degrees (printed 251).
ORBS = {"Sun": Fraction(15), "Moon": Fraction(12), "Mars": Fraction(8), "Mercury": Fraction(7), "Jupiter": Fraction(9),
        "Venus": Fraction(7), "Saturn": Fraction(9)}
#: s5.2: half an arcminute (Tajikayogasudhanidhi 6.7) and one degree (printed 273 to 275).
PERFECTED_LIMIT = Fraction(1, 120)
ISARAPHA_LIMIT = Fraction(1)
#: s5.3: ACE conventions, degrees a day.
STATION_SPEED = Fraction(1, 60)
RELATIVE_SPEED = Fraction(1, 60)
#: s5.7: the speed enclosure's dense-scan bounds (reports/tajika_aspect_v1/acceleration_scan.json, doubled, rounded up).
ACCELERATION_BOUNDS = {"Sun": Fraction("0.064"), "Moon": Fraction("7.8"), "Mars": Fraction("0.11"), "Mercury": Fraction("2.8"),
                       "Jupiter": Fraction("1.6"), "Venus": Fraction("0.32"), "Saturn": Fraction("1.1")}
SPEED_DEPARTURE_BOUNDS = {"Sun": Fraction("0.0001"), "Moon": Fraction("0.0099"), "Mars": Fraction("0.00026"),
                          "Mercury": Fraction("0.12"), "Jupiter": Fraction("0.0063"), "Venus": Fraction("0.0014"),
                          "Saturn": Fraction("0.00059")}
CHOICES = (("numeric_method", "N3, Samarasimha's sextile ratios (D7)"), ("orbs", "O1 with O2 (D8)"),
           ("value_geometry", "remainder of aspected - aspecting; place reported beside it"),
           ("orb_equality", "inclusive"), ("perfected_limit", "1/120"), ("isarapha_limit", "1"),
           ("station_speed", "1/60"), ("relative_speed", "1/60"), ("bands", "[start, end)"))
_BY_PLACE = frozenset(place - 1 for place in ASPECT_PLACES)


class TajikaAspectError(ValueError):
    """A refused input or base."""


@dataclass(frozen=True, slots=True)
class AspectPoint:
    """The N3 value of one aspect at one pair of longitudes, with the place beside it (ADR-0155 s5.1)."""

    d: Fraction
    remainder: int
    f: Fraction
    value: Fraction
    place: int
    kind: str | None
    place_value: Fraction | None
    remainder_place: str


@dataclass(frozen=True, slots=True)
class ValueInterval:
    """The remainders met and the N3 value's infimum and supremum over d in [low, high]."""

    low: Fraction
    high: Fraction
    remainders: tuple
    infimum: Fraction
    infimum_attained: bool
    supremum: Fraction
    supremum_attained: bool


@dataclass(frozen=True, slots=True)
class Configuration:
    """Itthasala, isarapha, NONE or NO_RESULT for a pair at one point (ADR-0155 s5.1, s5.3)."""

    planet_a: str
    planet_b: str
    value: str
    label: str
    swifter: str | None
    slower: str | None
    reasons: tuple
    x: Fraction | None
    y: Fraction | None
    strength: Fraction | None


@dataclass(frozen=True, slots=True)
class AspectState:
    """One output across the birth-time interval: the values proved attained, the values possible, and the state."""

    output: str
    state: str
    values: tuple
    possible: tuple
    reason: str


@dataclass(frozen=True, slots=True)
class AspectValue:
    """An ordered pair's N3 value: its enclosure over the interval and its exact value at the recorded birth."""

    aspecting: str
    aspected: str
    state: str
    infimum: Fraction | None
    infimum_attained: bool | None
    supremum: Fraction | None
    supremum_attained: bool | None
    at_recorded: Fraction
    remainder: int
    place: int
    remainder_place: str
    reason: str


@dataclass(frozen=True, slots=True)
class TajikaAspectComponent:
    """The TAJIKA_ASPECT_V1 component of one annual base record (ADR-0155 s5.5). Not persisted."""

    identity: str
    base: str
    capability: str
    version: str
    profile: str
    choices: tuple
    states: tuple
    values: tuple
    configurations: tuple
    at_recorded_birth: tuple


# ------------------------------------------------------------------------------------------------------------ inputs


def _planet(planet) -> str:
    if type(planet) is not str or planet not in PLANETS:
        raise TajikaAspectError(f"unknown planet {planet!r}; the seven are {PLANETS}")
    return planet


def _exact(value, name: str) -> Fraction:
    if type(value) is bool or not isinstance(value, (int, float, Fraction)):
        raise TajikaAspectError(f"{name} must be a real number")
    if isinstance(value, float) and not math.isfinite(value):
        raise TajikaAspectError(f"{name} must be finite")
    return Fraction(value)


def _sign(x: Fraction) -> int:
    return int(x // 30)


def _within(x: Fraction) -> Fraction:
    return x - 30 * _sign(x)


# ------------------------------------------------------------------------------------------------------- the rules


def _n3(d: Fraction) -> tuple:
    remainder = int(d // 30)
    f = d - 30 * remainder
    if remainder not in N3_RULES:
        return remainder, f, Fraction(0)
    multiplier, divisor, points = N3_RULES[remainder]
    return remainder, f, points - Fraction(multiplier) * f / divisor


def place(aspecting, aspected) -> int:
    """The place of `aspected` from `aspecting`, counted inclusively (the aspecting planet's sign is the first)."""

    a = _exact(aspecting, "the aspecting longitude") % 360
    b = _exact(aspected, "the aspected longitude") % 360
    return (_sign(b) - _sign(a)) % 12 + 1


def aspect_value(aspecting, aspected) -> AspectPoint:
    """N3 with Samarasimha's sextile ratios (D7) at two longitudes; the place reported beside it (ADR-0155 s5.1)."""

    a = _exact(aspecting, "the aspecting longitude") % 360
    b = _exact(aspected, "the aspected longitude") % 360
    d = (b - a) % 360
    remainder, f, value = _n3(d)
    where = (_sign(b) - _sign(a)) % 12 + 1
    in_place = where in PLACE_KIND
    return AspectPoint(d, remainder, f, value, where, PLACE_KIND[where] if in_place else None,
                       PLACE_VALUE[where] if in_place else None, "same" if remainder == where - 1 else "differs")


def _limit(remainder: int) -> Fraction:
    """The value approached as f approaches 30 within a band (0 for every rule)."""

    if remainder not in N3_RULES:
        return Fraction(0)
    multiplier, divisor, points = N3_RULES[remainder]
    return points - Fraction(multiplier) * 30 / divisor


def _value_range(low: Fraction, high: Fraction) -> tuple:
    """(remainders, candidates) over d in the closed [low, high], high - low < 360; a candidate is (value, attained)."""

    remainders, candidates = set(), []
    start = low
    while start <= high:
        band = math.floor(start / 30)
        end = Fraction(30 * (band + 1))
        remainder = band % 12
        remainders.add(remainder)
        candidates.append((_n3(start % 360)[2], True))
        if high < end:
            candidates.append((_n3(high % 360)[2], True))
            break
        candidates.append((_limit(remainder), False))
        start = end
    return remainders, candidates


def _extremum(candidates: list, pick) -> tuple:
    value = pick(value for value, _attained in candidates)
    return value, any(attained for v, attained in candidates if v == value)


def value_interval(low, high) -> ValueInterval:
    """The remainders met and the N3 value's infimum and supremum over d in [low, high] (low <= high < low + 360)."""

    lo, hi = _exact(low, "low"), _exact(high, "high")
    if lo > hi or hi - lo >= 360:
        raise TajikaAspectError("the interval must have low <= high and a width under 360")
    remainders, candidates = _value_range(lo, hi)
    infimum, inf_attained = _extremum(candidates, min)
    supremum, sup_attained = _extremum(candidates, max)
    return ValueInterval(lo, hi, tuple(sorted(remainders)), infimum, inf_attained, supremum, sup_attained)


def o1_class(planet, aspecting, aspected) -> str:
    """O1: FULL within `planet`'s own orb, before or behind, at an aspect place; MIDDLING beyond; NONE off the places."""

    orb = ORBS[_planet(planet)]
    a = _exact(aspecting, "the aspecting longitude") % 360
    b = _exact(aspected, "the aspected longitude") % 360
    if (_sign(b) - _sign(a)) % 12 not in _BY_PLACE:
        return "NONE"
    return "FULL" if abs(_within(b) - _within(a)) <= orb else "MIDDLING"


def _classify(k: int, x: Fraction, swifter_retrograde: bool, orb: Fraction) -> tuple:
    """(label, reason) for the swifter S and slower T: k = (s(T) - s(S)) mod 12, x = w(T) - w(S) (ADR-0155 s5.1)."""

    if k in _BY_PLACE:
        if x > 0 and swifter_retrograde:
            return "NONE", "retrograde swifter behind"
        if 0 <= x <= PERFECTED_LIMIT:
            return "ITTHASALA_PERFECTED", ""
        if PERFECTED_LIMIT < x <= orb:
            return "ITTHASALA_ONGOING", ""
        if x > orb:
            return "ITTHASALA_FUTURE", ""
        if -ISARAPHA_LIMIT < x < 0:
            return "ITTHASALA_PASSING", ""
        if -orb <= x <= -ISARAPHA_LIMIT:
            return "ISARAPHA", ""
        return "NONE", ""
    y = 30 + x
    if 0 < y <= orb:
        if swifter_retrograde:
            return "NONE", "retrograde swifter behind"
        return "ITTHASALA_CROSS_SIGN", ""
    return "NONE", ""


def _value(label: str, swifter: str, slower_retrograde: bool) -> str:
    suffix = ";slower_retrograde" if label.startswith("ITTHASALA") and slower_retrograde else ""
    return f"{label};{swifter}{suffix}"


def _no_result(planet_a, speed_a, planet_b, speed_b) -> tuple:
    reasons = []
    if abs(abs(speed_a) - abs(speed_b)) < RELATIVE_SPEED:
        reasons.append("equal_speeds")
    for name, speed in ((planet_a, speed_a), (planet_b, speed_b)):
        if abs(speed) < STATION_SPEED:
            reasons.append(f"station:{name}")
    return tuple(reasons)


def configuration(planet_a, longitude_a, speed_a, planet_b, longitude_b, speed_b) -> Configuration:
    """The configuration of two planets at one point (ADR-0155 s5.1, s5.3)."""

    pa, pb = _planet(planet_a), _planet(planet_b)
    if pa == pb:
        raise TajikaAspectError("a configuration needs two different planets")
    la = _exact(longitude_a, f"the longitude of {pa}") % 360
    lb = _exact(longitude_b, f"the longitude of {pb}") % 360
    va, vb = _exact(speed_a, f"the speed of {pa}"), _exact(speed_b, f"the speed of {pb}")
    reasons = _no_result(pa, va, pb, vb)
    if reasons:
        return Configuration(pa, pb, "NO_RESULT", "NO_RESULT", None, None, reasons, None, None, None)
    if abs(va) > abs(vb):
        swifter, slower, ls, lt, vs, vt = pa, pb, la, lb, va, vb
    else:
        swifter, slower, ls, lt, vs, vt = pb, pa, lb, la, vb, va
    orb = ORBS[swifter]
    k = (_sign(lt) - _sign(ls)) % 12
    x = _within(lt) - _within(ls)
    label, reason = _classify(k, x, vs < 0, orb)
    strength = None
    if label in ("ITTHASALA_PERFECTED", "ITTHASALA_ONGOING"):
        strength = 20 * (orb - x) / orb
    elif label == "ISARAPHA":
        strength = 20 * abs(x) / orb
    by_place = k in _BY_PLACE
    return Configuration(pa, pb, _value(label, swifter, vt < 0), label, swifter, slower, (reason,) if reason else (),
                         x if by_place else None, None if by_place else 30 + x, strength)


# -------------------------------------------------------------------------------------------------- the enclosures


def _signs_of(low: Fraction, high: Fraction) -> list:
    """[(sign, w_low, w_high)] over the closed longitude interval [low, high] (width under 360, wrapping)."""

    found = []
    start = low
    while start <= high:
        band = math.floor(start / 30)
        end = Fraction(30 * (band + 1))
        top = min(high, end)
        found.append((band % 12, start - 30 * band, top - 30 * band))
        if high < end:
            break
        start = end
    merged = {}
    for sign, lo, hi in found:
        if sign in merged:
            merged[sign] = (min(merged[sign][0], lo), max(merged[sign][1], hi))
        else:
            merged[sign] = (lo, hi)
    return [(sign, lo, hi) for sign, (lo, hi) in sorted(merged.items())]


def _abs_range(low: Fraction, high: Fraction) -> tuple:
    if low >= 0:
        return low, high
    if high <= 0:
        return -high, -low
    return Fraction(0), max(-low, high)


def _motions(low: Fraction, high: Fraction) -> list:
    """[(retrograde, smallest magnitude, largest magnitude)] for each direction of motion clear of a station in [low, high]."""

    found = []
    if low <= -STATION_SPEED:
        found.append((True, max(STATION_SPEED, -high), -low))
    if high >= STATION_SPEED:
        found.append((False, max(STATION_SPEED, low), high))
    return found


def _labels_over(k: int, low: Fraction, high: Fraction, swifter_retrograde: bool, orb: Fraction) -> set:
    """Every label of _classify for x in the closed [low, high]: at each surface inside, and between consecutive ones."""

    surfaces = sorted({Fraction(0), PERFECTED_LIMIT, orb, -ISARAPHA_LIMIT, -orb, orb - 30})
    points = [low, high] + [s for s in surfaces if low <= s <= high]
    points = sorted(set(points))
    probes = points + [(a + b) / 2 for a, b in zip(points, points[1:])]
    return {_classify(k, x, swifter_retrograde, orb)[0] for x in probes}


class _Box:
    """The enclosures of every planet of a base over one radius of time (ADR-0155 s5.5)."""

    def __init__(self, positions: dict, delta: Fraction, rate_bounds: dict):
        eta = Fraction(record.ETA)
        self.longitude, self.speed = {}, {}
        for planet, (longitude, speed) in positions.items():
            radius = Fraction(rate_bounds[planet]) * delta + eta
            if 2 * radius >= 360:
                self.longitude[planet] = None  # the whole circle
            else:
                self.longitude[planet] = (longitude - radius, longitude + radius)
            spread = ACCELERATION_BOUNDS[planet] * delta + 2 * SPEED_DEPARTURE_BOUNDS[planet] + eta
            self.speed[planet] = (speed - spread, speed + spread)

    def signs(self, planet) -> list:
        interval = self.longitude[planet]
        if interval is None:
            return [(sign, Fraction(0), Fraction(30)) for sign in range(12)]
        return _signs_of(*interval)

    def place(self, a, b) -> set:
        return {(sb - sa) % 12 + 1 for sa, _l, _h in self.signs(a) for sb, _l2, _h2 in self.signs(b)}

    def remainder(self, a, b) -> set:
        la, lb = self.longitude[a], self.longitude[b]
        if la is None or lb is None:
            return set(range(12))
        low, high = lb[0] - la[1], lb[1] - la[0]
        if high - low >= 360:
            return set(range(12))
        return _value_range(low, high)[0]

    def o1(self, a, b) -> set:
        orb, found = ORBS[a], set()
        for sa, wa_lo, wa_hi in self.signs(a):
            for sb, wb_lo, wb_hi in self.signs(b):
                if (sb - sa) % 12 not in _BY_PLACE:
                    found.add("NONE")
                    continue
                low, high = wb_lo - wa_hi, wb_hi - wa_lo
                if low <= orb and high >= -orb:
                    found.add("FULL")
                if low < -orb or high > orb:
                    found.add("MIDDLING")
        return found

    def configuration(self, p, q) -> set:
        (vp_lo, vp_hi), (vq_lo, vq_hi) = self.speed[p], self.speed[q]
        ap, bp = _abs_range(vp_lo, vp_hi)
        aq, bq = _abs_range(vq_lo, vq_hi)
        found = set()
        if (ap - bq < RELATIVE_SPEED and bp - aq > -RELATIVE_SPEED) or ap < STATION_SPEED or aq < STATION_SPEED:
            found.add("NO_RESULT")
        for swifter, slower in ((p, q), (q, p)):
            # A pair of directions is possible only if, with both, the swifter's magnitude can exceed the slower's by
            # RELATIVE_SPEED: its largest magnitude in that direction against the slower's smallest in its own.
            motions = [(s_retro, t_retro) for s_retro, _s_low, s_high in _motions(*self.speed[swifter])
                       for t_retro, t_low, _t_high in _motions(*self.speed[slower]) if s_high - t_low >= RELATIVE_SPEED]
            orb = ORBS[swifter]
            for ss, ws_lo, ws_hi in self.signs(swifter):
                for st, wt_lo, wt_hi in self.signs(slower):
                    k = (st - ss) % 12
                    for s_retro, t_retro in motions:
                        for label in _labels_over(k, wt_lo - ws_hi, wt_hi - ws_lo, s_retro, orb):
                            found.add(_value(label, swifter, t_retro))
        return found


# ---------------------------------------------------------------------------------------------------- the component


def _fraction_text(value: Fraction) -> str:
    return f"{value.numerator}/{value.denominator}" if value.denominator != 1 else str(value.numerator)


def _decide(output: str, possible: set, attained: set, reason: str | None) -> AspectState:
    """ADR-0150's rule: STABLE, UNSTABLE or UNKNOWN; UNKNOWN is never shown as STABLE."""

    if reason is not None:
        return AspectState(output, "UNKNOWN", tuple(sorted(attained)), tuple(sorted(possible)), reason)
    if len(possible) == 1:
        return AspectState(output, "STABLE", tuple(possible), tuple(possible), "")
    if possible == attained:
        return AspectState(output, "UNSTABLE", tuple(sorted(attained)), tuple(sorted(possible)), "")
    return AspectState(output, "UNKNOWN", tuple(sorted(attained)), tuple(sorted(possible)),
                       "a possible value is not proved attained by any birth in the interval")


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


def component_payload(component: TajikaAspectComponent) -> str:
    """The canonical typed content of a component, every field but the identity. Its SHA-256 is the identity."""

    if type(component) is not TajikaAspectComponent:
        raise TajikaAspectError("the payload is read from a TajikaAspectComponent")
    return _canonical(_typed(component))


def _failures(base, base_states) -> dict:
    """{planet: reason} for the planets whose enclosures cannot be formed (ADR-0155 s5.5)."""

    low_t, high_t = base.return_interval
    t_star = base.return_julian_day
    found = {}
    for planet, _longitude, speed in base.planets:
        sign_state = base_states[f"sign.{planet}"]
        if sign_state.state == "UNKNOWN" and not sign_state.possible:
            found[planet] = f"the base could not bound {planet}: {sign_state.reason}"
        elif not abs(speed) <= record.RATE_BOUNDS[planet]:
            found[planet] = f"the recorded speed of {planet} exceeds its rate bound"
        elif not low_t <= t_star <= high_t:
            found[planet] = "the recorded return lies outside the return interval"
    return found


def _boxed(output: str, involved: tuple, failures: dict, wide: set, narrow: set) -> AspectState:
    failed = [failures[p] for p in involved if p in failures]
    if failed:
        return AspectState(output, "UNKNOWN", (), (), failed[0])
    attained = narrow if len(narrow) == 1 else set()
    return _decide(output, wide, attained, None)


def _recorded(narrow: set, pair: tuple, failures: dict):
    """The value at the recorded birth: the ETA box's one value, or None (none, or a failed planet)."""

    if len(narrow) != 1 or any(p in failures for p in pair):
        return None
    return next(iter(narrow))


def _place_state(output: str, a: str, b: str, base, base_states) -> AspectState:
    state_a, state_b = base_states[f"sign.{a}"], base_states[f"sign.{b}"]
    for state in (state_a, state_b):
        if state.state == "UNKNOWN":
            possible = {(sb - sa) % 12 + 1 for sa in state_a.possible for sb in state_b.possible}
            return AspectState(output, "UNKNOWN", (), tuple(sorted(possible)), state.reason)
    possible = {(sb - sa) % 12 + 1 for sa in state_a.possible for sb in state_b.possible}
    attained = set()
    for cell in base.cells:
        values = dict(cell.values)
        attained.add((values[f"sign.{b}"] - values[f"sign.{a}"]) % 12 + 1)
    return _decide(output, possible, attained, None)


def issue_component(store, entities, base) -> TajikaAspectComponent:
    """Issue (or reproduce, byte-identical) the TAJIKA_ASPECT_V1 component of a verified, unsuperseded annual base record."""

    try:
        annual, _binding = record._load_base(store, entities, base)
        if record.superseded(store, entities, annual.identity):
            raise TajikaAspectError("the base record is superseded; a component is issued only on a current base")
    except VarshaRecordError as exc:
        raise TajikaAspectError(f"the base record does not verify: {exc}") from exc
    base_states = {state.output: state for state in annual.states}
    positions = {planet: (Fraction(longitude) % 360, Fraction(speed)) for planet, longitude, speed in annual.planets}
    low_t, high_t = annual.return_interval
    t_star = Fraction(annual.return_julian_day)
    delta = max(t_star - Fraction(low_t), Fraction(high_t) - t_star, Fraction(0))
    wide = _Box(positions, delta, record.RATE_BOUNDS)
    narrow = _Box(positions, Fraction(0), record.RATE_BOUNDS)
    failures = _failures(annual, base_states)
    recorded_signs = dict(annual.at_recorded_birth)
    eta = Fraction(record.ETA)

    states, values, configurations, at_recorded = [], [], [], []
    for a in PLANETS:
        for b in PLANETS:
            if a == b:
                continue
            pair = (a, b)
            failed = [failures[p] for p in pair if p in failures]
            if failed:  # s5.5: every output of a failed planet is UNKNOWN, its places included
                place_state = AspectState(f"place.{a}.{b}", "UNKNOWN", (), (), failed[0])
            else:
                place_state = _place_state(f"place.{a}.{b}", a, b, annual, base_states)
            sign_a, sign_b = recorded_signs[f"sign.{a}"], recorded_signs[f"sign.{b}"]
            place_recorded = None if failed or sign_a is None or sign_b is None else (sign_b - sign_a) % 12 + 1
            remainder_state = _boxed(f"remainder.{a}.{b}", pair, failures, wide.remainder(a, b), narrow.remainder(a, b))
            o1_state = _boxed(f"o1.{a}.{b}", pair, failures, wide.o1(a, b), narrow.o1(a, b))
            states += [place_state, remainder_state, o1_state]
            at_recorded += [(place_state.output, place_recorded),
                            (remainder_state.output, _recorded(narrow.remainder(a, b), pair, failures)),
                            (o1_state.output, _recorded(narrow.o1(a, b), pair, failures))]
            point = aspect_value(positions[a][0], positions[b][0])
            if failed:
                values.append(AspectValue(a, b, "UNKNOWN", None, None, None, None, point.value, point.remainder, point.place,
                                          point.remainder_place, failed[0]))
            else:
                radius_a = Fraction(record.RATE_BOUNDS[a]) * delta + eta
                radius_b = Fraction(record.RATE_BOUNDS[b]) * delta + eta
                spread = radius_a + radius_b
                if 2 * spread >= 360:
                    candidates = [(Fraction(0), True), (Fraction(60), True)]
                else:
                    candidates = _value_range(point.d - spread, point.d + spread)[1]
                infimum, inf_attained = _extremum(candidates, min)
                supremum, sup_attained = _extremum(candidates, max)
                values.append(AspectValue(a, b, "ENCLOSED", infimum, inf_attained, supremum, sup_attained, point.value,
                                          point.remainder, point.place, point.remainder_place, ""))
    for i, p in enumerate(PLANETS):
        for q in PLANETS[i + 1:]:
            output = f"configuration.{p}.{q}"
            state = _boxed(output, (p, q), failures, wide.configuration(p, q), narrow.configuration(p, q))
            states.append(state)
            at_recorded.append((output, _recorded(narrow.configuration(p, q), (p, q), failures)))
            configurations.append(configuration(p, positions[p][0], positions[p][1], q, positions[q][0], positions[q][1]))
    draft = TajikaAspectComponent(identity="", base=annual.identity, capability=CAPABILITY, version=COMPONENT_VERSION,
                                  profile=annual.profile, choices=CHOICES, states=tuple(states), values=tuple(values),
                                  configurations=tuple(configurations), at_recorded_birth=tuple(at_recorded))
    identity = hashlib.sha256(component_payload(draft).encode("utf-8")).hexdigest()
    return TajikaAspectComponent(identity=identity, base=draft.base, capability=draft.capability, version=draft.version,
                                 profile=draft.profile, choices=draft.choices, states=draft.states, values=draft.values,
                                 configurations=draft.configurations, at_recorded_birth=draft.at_recorded_birth)
