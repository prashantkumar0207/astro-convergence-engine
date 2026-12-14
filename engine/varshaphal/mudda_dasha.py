"""
The Gauri mudda periods of the year (MUDDA_DASHA_V1; ADR-0158 s5; DP-045 s10).

The rules are W1's (Balabhadra, Hayanaratna 7.9, printed 841 to 847, quoting Tajikamuktavali and Misra), with the owner's decisions
D12 Y1, D13 TF, D14 G and D15 2, and two ACE conventions where W1 is silent:
- nine lords from Krttika, with 18, 30, 21, 54, 48, 57, 51, 21 and 60 "days" (s5.1);
- the year's first lord by Misra's rule from the natal Moon's nakshatra and the completed years (s5.1);
- ten periods: the first lord's remaining fragment, the next eight lords, the first lord's elapsed fragment, split by the time
  fraction of the natal Moon's course through its nakshatra (s5.2, s5.4);
- nine subperiods in each, by the multipliers 4, 8, 5, 7, 10, 6, 9, 5, 6 over 60, from the period's own lord; each fragment on its own
  length (C1); a span of length zero kept in place, owning nothing (C2);
- a "day" is one degree of the true Sun's motion from SR(n), so the year closes at SR(n + 1) (s5.3).

Every weight is exact: a degree offset is a + b f with exact rationals. Only instants are numerical: the Moon's nakshatra crossings
and the Sun's crossings come from the certified crossing kernel, each within its TIME_TOLERANCE_DAYS, and the year's ends are
VARSHA_RECORD_V1's returns. The nakshatra is VIMSHOTTARI_V1's certified [start, end) classifier; its arc fraction is never read.

The component record reads an annual base record through P1's checked loader. Over the birth-time interval it holds one or two seed
cells (the Moon may enter a nakshatra inside it) and, in each, an enclosure of the fraction and of every boundary instant (s5.5).
It interprets nothing, predicts nothing and computes no confidence.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, fields, is_dataclass
from fractions import Fraction

from engine.astronomy.profile import PARASHARI_LAHIRI
from engine.dasha.tables import NAK_SPAN
from engine.dasha.vimshottari import vimshottari_from_snapshot
from engine.transits.crossing import TIME_TOLERANCE_DAYS, find_crossings
from engine.transits.solar_return import SolarReturnError, natal_parent
from engine.varshaphal import record
from engine.varshaphal.record import VarshaRecordError

CAPABILITY = "MUDDA_DASHA_V1"
COMPONENT_VERSION = "P5"
ORDER = ("Sun", "Moon", "Mars", "Rahu", "Jupiter", "Saturn", "Mercury", "Ketu", "Venus")
DAYS = (18, 30, 21, 54, 48, 57, 51, 21, 60)
MULTIPLIERS = (4, 8, 5, 7, 10, 6, 9, 5, 6)
YEAR = 360
SCALE = 60
KINDS = ("remaining", "full", "elapsed")
NAKSHATRAS = 27
TAU = TIME_TOLERANCE_DAYS
#: s5.4: the Moon's entry is searched in [u0 - 1.5, u0 + 0.5] and its exit in [u1 - 0.5, u1 + 1.5] days.
BACK_DAYS = 1.5
AHEAD_DAYS = 0.5
#: s5.3: two occurrences of one target in the year's window must be this far apart, days.
SEPARATION_DAYS = 300.0
OUTPUTS = ("seed.nakshatra", "year_lord")
CHOICES = (("year_scale", "Y1: one degree of the true Sun's motion from SR(n) (D12)"),
           ("seed", "TF: the natal Moon's time in its nakshatra, from the crossing kernel (D13); no angular fallback"),
           ("subperiods", "G: the Gauri multipliers over 60, from the period's own lord (D14)"),
           ("depth", "2: period and subperiod (D15)"),
           ("fragments", "C1: each fragment subdivided on its own length (ACE convention; unwitnessed in W1 7.9)"),
           ("zero_duration", "C2: ten periods and ninety subperiods always; a span of length zero has start = end and owns "
                             "nothing (ACE convention)"))


class MuddaDashaError(ValueError):
    """A refused input or base record."""


@dataclass(frozen=True, slots=True)
class Span:
    """A period (level 1) or subperiod (level 2) on the degree scale: [start, end), exact."""

    level: int
    period: int
    subperiod: int | None
    lord: str
    period_lord: str
    kind: str
    start: Fraction
    end: Fraction


@dataclass(frozen=True, slots=True)
class Hierarchy:
    """The year's ten periods and ninety subperiods at one exact fraction (s5.2)."""

    nakshatra: int
    completed_years: int
    fraction: Fraction
    first_lord: str
    periods: tuple
    subperiods: tuple


@dataclass(frozen=True, slots=True)
class Boundary:
    """One of a cell's 91 boundaries: its exact offset a + b f, its instant's enclosure, and its nominal instant (recorded cell)."""

    index: int
    a: Fraction
    b: Fraction
    state: str
    low: float | None
    high: float | None
    nominal: float | None
    reason: str


@dataclass(frozen=True, slots=True)
class SeedCell:
    """Births of one nakshatra within the natal interval, with the fraction's enclosure and every boundary's (s5.5)."""

    nakshatra: int
    nakshatra_lord: str
    first_lord: str
    births: tuple
    entry: float | None
    exit: float | None
    state: str
    fraction_low: Fraction | None
    fraction_high: Fraction | None
    reason: str
    boundaries: tuple


@dataclass(frozen=True, slots=True)
class MuddaState:
    """One output across the birth-time interval (P1's vocabulary)."""

    output: str
    state: str
    values: tuple
    possible: tuple
    reason: str


@dataclass(frozen=True, slots=True)
class Membership:
    """Where an instant lies: the year (P1), and the period and subperiod over every cell (s5.6)."""

    julian_day: float
    year: str
    period_state: str
    periods: tuple
    subperiod_state: str
    subperiods: tuple


@dataclass(frozen=True, slots=True)
class MuddaComponent:
    """The MUDDA_DASHA_V1 component of one annual base record (ADR-0158 s5.5). Not persisted."""

    identity: str
    base: str
    capability: str
    version: str
    profile: str
    choices: tuple
    completed_years: int
    natal_interval: tuple
    return_julian_day: float
    return_interval: tuple
    next_return_julian_day: float
    next_return_interval: tuple
    states: tuple
    cells: tuple
    at_recorded_birth: tuple


# ------------------------------------------------------------------------------------------------------------ the rules


def _nakshatra(value) -> int:
    if type(value) is not int or not 1 <= value <= NAKSHATRAS:
        raise MuddaDashaError("the nakshatra must be an integer from 1 (Ashvini) to 27 (Revati)")
    return value


def _years(value, least: int = 0) -> int:
    if type(value) is not int or not least <= value <= record.MAX_COMPLETED_YEARS:
        raise MuddaDashaError(f"completed_years must be an integer from {least} to {record.MAX_COMPLETED_YEARS}")
    return value


def _exact(value, name: str) -> Fraction:
    if type(value) is bool or not isinstance(value, (int, Fraction)):
        raise MuddaDashaError(f"{name} must be an exact int or Fraction")
    return Fraction(value)


def _rotation(lord: str) -> tuple:
    k = ORDER.index(lord)
    return ORDER[k:] + ORDER[:k]


def nakshatra_lord(nakshatra) -> str:
    """The Gauri lord of a nakshatra: three each, from Krttika (3) the Sun's (s5.1)."""

    return ORDER[(_nakshatra(nakshatra) - 3) % 9]


def year_lord(nakshatra, completed_years) -> str:
    """Misra's first lord of the year after `completed_years` (W1 printed 845; s5.1)."""

    return ORDER[(_years(completed_years) + _nakshatra(nakshatra) - 3) % 9]


def boundary_offsets(nakshatra, completed_years) -> tuple:
    """The 91 boundaries' exact (a, b), the offset being a + b f degrees: the ninety subperiods' starts, then the year's end."""

    return _offsets(_nakshatra(nakshatra), _years(completed_years, 1))


def _offsets(nakshatra: int, completed_years: int) -> tuple:
    first = year_lord(nakshatra, completed_years)
    l0 = DAYS[ORDER.index(first)]
    found = []

    def subdivide(start_a, start_b, length_a, length_b, lord):
        cumulative = 0
        for sub in _rotation(lord):
            c = Fraction(cumulative, SCALE)
            found.append((Fraction(start_a) + c * length_a, Fraction(start_b) + c * length_b))
            cumulative += MULTIPLIERS[ORDER.index(sub)]

    subdivide(0, 0, l0, -l0, first)
    a, b = Fraction(l0), Fraction(-l0)
    for lord in _rotation(first)[1:]:
        days = DAYS[ORDER.index(lord)]
        subdivide(a, b, days, 0, lord)
        a += days
    subdivide(a, b, 0, l0, first)
    found.append((Fraction(YEAR), Fraction(0)))
    return tuple(found)


def _span_lords(first: str) -> tuple:
    """(period lord, kind) for the ten periods."""

    return ((first, "remaining"),) + tuple((lord, "full") for lord in _rotation(first)[1:]) + ((first, "elapsed"),)


def hierarchy(nakshatra, completed_years, fraction) -> Hierarchy:
    """The ten periods and ninety subperiods at an exact fraction in [0, 1] (s5.2)."""

    f = _exact(fraction, "the fraction")
    if not 0 <= f <= 1:
        raise MuddaDashaError("the fraction must lie in [0, 1]")
    first = year_lord(nakshatra, completed_years)
    points = [a + b * f for a, b in _offsets(nakshatra, completed_years)]
    periods, subperiods = [], []
    for p, (lord, kind) in enumerate(_span_lords(first)):
        periods.append(Span(1, p, None, lord, lord, kind, points[9 * p], points[9 * p + 9]))
        for q, sub in enumerate(_rotation(lord)):
            subperiods.append(Span(2, p, q, sub, lord, kind, points[9 * p + q], points[9 * p + q + 1]))
    return Hierarchy(nakshatra, completed_years, f, first, tuple(periods), tuple(subperiods))


def locate(tree: Hierarchy, offset) -> tuple:
    """(period, subperiod) whose [start, end) holds an exact offset in [0, 360). A span of length zero holds nothing (C2)."""

    if type(tree) is not Hierarchy:
        raise MuddaDashaError("locate reads a Hierarchy")
    x = _exact(offset, "the offset")
    if not 0 <= x < YEAR:
        raise MuddaDashaError("the offset must lie in [0, 360); 360 belongs to the next year")
    for span in tree.subperiods:
        if span.start <= x < span.end:
            return tree.periods[span.period], span
    raise MuddaDashaError("no span holds the offset")  # unreachable for a hierarchy summing to 360


# ------------------------------------------------------------------------------------------------- crossings and seed


def _down(x: Fraction) -> float:
    value = float(x)
    return math.nextafter(value, -math.inf) if Fraction(value) > x else value


def _up(x: Fraction) -> float:
    value = float(x)
    return math.nextafter(value, math.inf) if Fraction(value) < x else value


def _one_crossing(body: str, target: float, start: float, end: float) -> tuple:
    """(instant, reason): the one direct crossing of `target` in the window, from the certified kernel (s5.4)."""

    try:
        events = find_crossings(body, target, start, end, PARASHARI_LAHIRI)
    except ValueError as exc:
        return None, f"the crossing kernel refused the {body}'s window: {exc}"
    if len(events) != 1:
        return None, f"the {body}'s window holds {len(events)} crossings of {target!r}, not one"
    event = events[0]
    if event.direction != 1 or event.kind != "crossing":
        return None, f"the {body}'s crossing of {target!r} is not a direct crossing"
    return event.julian_day, ""


def _sun_at(target: Fraction, offset: Fraction, rounding, window: tuple) -> tuple:
    """(instant, reason): the instant in the year's window at which the Sun reaches `target` (mod 360), the occurrence whose
    unwrapped offset is `offset`: the first when offset <= 180, the last otherwise (s5.3)."""

    longitude = rounding(target % YEAR) % 360.0
    try:
        events = find_crossings("Sun", longitude, window[0], window[1], PARASHARI_LAHIRI)
    except ValueError as exc:
        return None, f"the crossing kernel refused the year's window: {exc}"
    if not 1 <= len(events) <= 2 or any(e.direction != 1 or e.kind != "crossing" for e in events):
        return None, f"the year's window holds {len(events)} Sun crossings of {longitude!r}, not one or two direct ones"
    if len(events) == 2 and not events[1].julian_day - events[0].julian_day > SEPARATION_DAYS:
        return None, "two Sun crossings of one target lie too close together"
    return (events[0] if offset <= 180 else events[-1]).julian_day, ""


def _nearest(x: Fraction) -> float:
    return float(x)


def _classify(julian_day: float, latitude: float, longitude: float) -> tuple:
    """(parent, timeline) at an instant: SOLAR_RETURN_V1's natal parent and VIMSHOTTARI_V1's seed (s5.4)."""

    parent = natal_parent(julian_day, latitude, longitude)
    return parent, vimshottari_from_snapshot(parent.snapshot, depth=1)


def _sun(parent) -> Fraction:
    return Fraction(parent.snapshot.sidereal_planets["Sun"].longitude)


def _clip(value: Fraction) -> Fraction:
    return min(Fraction(1), max(Fraction(0), value))


def _fraction_bounds(births: tuple, entry: float, exit_: float) -> tuple:
    """f's least and greatest values over the box (s5.5): births over the cell, each crossing within TAU. f is monotone in each
    variable with the others fixed, so its extremes are at the eight corners; clipped to [0, 1]."""

    tau = Fraction(TAU)
    values = []
    for t in births:
        for t_in in (Fraction(entry) - tau, Fraction(entry) + tau):
            for t_out in (Fraction(exit_) - tau, Fraction(exit_) + tau):
                values.append((Fraction(t) - t_in) / (t_out - t_in))
    return _clip(min(values)), _clip(max(values))


# --------------------------------------------------------------------------------------------------------- the record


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
    if type(value) is float:
        return "float:" + value.hex()
    return value


def _canonical(content) -> str:
    return json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def component_payload(component: MuddaComponent) -> str:
    """The canonical typed content of a component, every field but the identity. Its SHA-256 is the identity."""

    if type(component) is not MuddaComponent:
        raise MuddaDashaError("the payload is read from a MuddaComponent")
    return _canonical(_typed(component))


def _cells(natal_interval: tuple, n0: int, n1: int) -> tuple:
    """(cells, reason): the seed cells of s5.5, each (nakshatra, births, entry, exit, reason), from the classifier's nakshatras
    `n0` and `n1` at the natal interval's ends."""

    u0, u1 = natal_interval
    if not (u1 - u0) * record.RATE_BOUNDS["Moon"] < NAK_SPAN:
        return (), "the natal interval is too wide for the Moon's rate bound to exclude a second nakshatra change"

    def entry_of(nakshatra, around):
        return _one_crossing("Moon", float(NAK_SPAN * (nakshatra - 1)), around - BACK_DAYS, around + AHEAD_DAYS)

    def exit_of(nakshatra, around):
        return _one_crossing("Moon", float(NAK_SPAN * nakshatra % YEAR), around - AHEAD_DAYS, around + BACK_DAYS)

    if n0 == n1:
        entry, why_in = entry_of(n0, u0)
        exit_, why_out = exit_of(n0, u1)
        reason = why_in or why_out
        if not reason and not entry <= u0 + TAU:
            reason = "the Moon's entry into its nakshatra is found after the birth interval begins"
        if not reason and not exit_ >= u1 - TAU:
            reason = "the Moon's exit from its nakshatra is found before the birth interval ends"
        return ((n0, (u0, u1), entry, exit_, reason),), ""
    if n1 != n0 % NAKSHATRAS + 1:
        return (), f"the natal Moon's nakshatra goes from {n0} to {n1} across the birth interval; at most one step is possible"
    crossing, why = _one_crossing("Moon", float(NAK_SPAN * (n1 - 1)), u0 - AHEAD_DAYS, u1 + AHEAD_DAYS)
    if why:
        return (), f"the Moon's crossing into nakshatra {n1} is not resolved: {why}"
    if not u0 - TAU <= crossing <= u1 + TAU:
        return (), "the Moon's crossing between the two nakshatras lies outside the birth interval"
    entry, why_in = entry_of(n0, u0)
    if not why_in and not entry <= u0 + TAU:
        why_in = "the Moon's entry into its nakshatra is found after the birth interval begins"
    exit_, why_out = exit_of(n1, u1)
    if not why_out and not exit_ >= u1 - TAU:
        why_out = "the Moon's exit from its nakshatra is found before the birth interval ends"
    return ((n0, (u0, min(u1, crossing + TAU)), entry, crossing, why_in),
            (n1, (max(u0, crossing - TAU), u1), crossing, exit_, why_out)), ""


def _decide(output: str, values: list, reason: str) -> MuddaState:
    if reason:
        return MuddaState(output, "UNKNOWN", (), (), reason)
    found = tuple(dict.fromkeys(values))
    if len(found) == 1:
        return MuddaState(output, "STABLE", found, found, "")
    return MuddaState(output, "UNSTABLE", found, found, "")


def issue_component(store, entities, base) -> MuddaComponent:
    """Issue (or reproduce, byte-identical) the MUDDA_DASHA_V1 component of a verified, unsuperseded annual base record."""

    try:
        annual, bound = record._load_base(store, entities, base)
        if record.superseded(store, entities, annual.identity):
            raise MuddaDashaError("the base record is superseded; a component is issued only on a current base")
    except VarshaRecordError as exc:
        raise MuddaDashaError(f"the base record does not verify: {exc}") from exc

    latitude, longitude = bound.natal_latitude, bound.natal_longitude
    years = annual.completed_years
    window = (annual.return_interval[0], annual.next_return_interval[1])
    try:
        parent_b, seed_b = _classify(annual.natal_julian_day, latitude, longitude)
        parent_lo, seed_lo = _classify(annual.natal_interval[0], latitude, longitude)
        parent_hi, seed_hi = _classify(annual.natal_interval[1], latitude, longitude)
    except SolarReturnError as exc:
        raise MuddaDashaError(f"SOLAR_RETURN_V1 refused a natal instant of the base: {exc}") from exc
    if parent_b.identity != bound.parent_identity:
        raise MuddaDashaError("the recomputed natal parent's identity differs from the bound one")
    raw_cells, failure = _cells(annual.natal_interval, seed_lo.seed_nakshatra_number, seed_hi.seed_nakshatra_number)

    s_lo = _sun(parent_lo)
    s_hi = s_lo + (_sun(parent_hi) - s_lo) % YEAR
    s_b = s_lo + (_sun(parent_b) - s_lo) % YEAR
    recorded_n = seed_b.seed_nakshatra_number

    cells, recorded_cell, recorded_fraction, recorded_reason = [], None, None, ""
    for index, (nakshatra, births, entry, exit_, reason) in enumerate(raw_cells):
        offsets = _offsets(nakshatra, years)
        is_recorded = nakshatra == recorded_n and recorded_cell is None
        if is_recorded:
            recorded_cell = index
        if reason:
            boundaries = tuple(Boundary(k, a, b, "UNKNOWN", None, None, None, reason) for k, (a, b) in enumerate(offsets))
            cells.append(SeedCell(nakshatra, nakshatra_lord(nakshatra), year_lord(nakshatra, years), births, entry, exit_,
                                  "UNKNOWN", None, None, reason, boundaries))
            if is_recorded:
                recorded_reason = reason
            continue
        f_lo, f_hi = _fraction_bounds(births, entry, exit_)
        f_b = None
        if is_recorded:
            f_b = _clip((Fraction(annual.natal_julian_day) - Fraction(entry)) / (Fraction(exit_) - Fraction(entry)))
            recorded_fraction = f_b
        boundaries = []
        for k, (a, b) in enumerate(offsets):
            d_lo, d_hi = sorted((a + b * f_lo, a + b * f_hi))
            low = high = None
            why = ""
            if d_hi == 0:
                low, high = annual.return_interval
            elif d_lo == YEAR:
                low, high = annual.next_return_interval
            else:
                if d_lo == 0:
                    low = annual.return_interval[0]
                else:
                    found, why = _sun_at(s_lo + d_lo, d_lo, _down, window)
                    low = None if found is None else math.nextafter(found - TAU, -math.inf)
                if d_hi == YEAR:
                    high = annual.next_return_interval[1]
                elif not why:
                    found, why = _sun_at(s_hi + d_hi, d_hi, _up, window)
                    high = None if found is None else math.nextafter(found + TAU, math.inf)
            nominal = None
            if f_b is not None and not why:
                d = a + b * f_b
                if d == 0:
                    nominal = annual.return_julian_day
                elif d == YEAR:
                    nominal = annual.next_return_julian_day
                else:
                    nominal, why = _sun_at(s_b + d, d, _nearest, window)
            if why:
                boundaries.append(Boundary(k, a, b, "UNKNOWN", None, None, None, why))
            else:
                boundaries.append(Boundary(k, a, b, "ENCLOSED", low, high, nominal, ""))
        cells.append(SeedCell(nakshatra, nakshatra_lord(nakshatra), year_lord(nakshatra, years), births, entry, exit_,
                              "ENCLOSED", f_lo, f_hi, "", tuple(boundaries)))

    if recorded_cell is None and not failure:
        recorded_reason = "no seed cell holds the recorded birth's nakshatra"
    states = (_decide("seed.nakshatra", [cell.nakshatra for cell in cells], failure),
              _decide("year_lord", [cell.first_lord for cell in cells], failure))
    at_recorded = (("nakshatra", recorded_n), ("boundary_convention", seed_b.seed_boundary_convention),
                   ("boundary_arcsec", seed_b.seed_nakshatra_boundary_arcsec),
                   ("first_lord", year_lord(recorded_n, years)), ("cell", recorded_cell), ("fraction", recorded_fraction),
                   ("reason", failure or recorded_reason))
    draft = MuddaComponent(identity="", base=annual.identity, capability=CAPABILITY, version=COMPONENT_VERSION,
                           profile=annual.profile, choices=CHOICES, completed_years=years,
                           natal_interval=tuple(annual.natal_interval), return_julian_day=annual.return_julian_day,
                           return_interval=tuple(annual.return_interval), next_return_julian_day=annual.next_return_julian_day,
                           next_return_interval=tuple(annual.next_return_interval), states=states, cells=tuple(cells),
                           at_recorded_birth=at_recorded)
    identity = hashlib.sha256(component_payload(draft).encode("utf-8")).hexdigest()
    return MuddaComponent(identity=identity, base=draft.base, capability=draft.capability, version=draft.version,
                          profile=draft.profile, choices=draft.choices, completed_years=draft.completed_years,
                          natal_interval=draft.natal_interval, return_julian_day=draft.return_julian_day,
                          return_interval=draft.return_interval, next_return_julian_day=draft.next_return_julian_day,
                          next_return_interval=draft.next_return_interval, states=draft.states, cells=draft.cells,
                          at_recorded_birth=draft.at_recorded_birth)


# ------------------------------------------------------------------------------------------------------- membership


def _year(component: MuddaComponent, julian_day: float) -> str:
    (a_n, b_n), (a_next, b_next) = component.return_interval, component.next_return_interval
    if julian_day < a_n:
        return "before"
    if julian_day <= b_n:
        return "boundary_start"
    if julian_day < a_next:
        return "in_year"
    if julian_day <= b_next:
        return "boundary_end"
    return "after"


def _level(cell: SeedCell, level: int, julian_day: float) -> tuple:
    """(state, assignment) of one cell at one level (s5.6): BOUNDARY inside an enclosure; ASSIGNED between two neighbouring
    enclosures, both ENCLOSED, with the instant above the first and below the second; UNKNOWN otherwise. The enclosures are in
    order, B being increasing in the offset, so the neighbours decide alone."""

    points = cell.boundaries if level == 2 else cell.boundaries[::9]
    if any(point.state == "ENCLOSED" and point.low <= julian_day <= point.high for point in points):
        return "BOUNDARY", None
    found = [k for k in range(len(points) - 1) if points[k].state == points[k + 1].state == "ENCLOSED"
             and points[k].high < julian_day < points[k + 1].low]
    if len(found) != 1:
        return "UNKNOWN", None
    k = found[0]
    lords = _span_lords(cell.first_lord)
    if level == 1:
        return "ASSIGNED", lords[k]
    period, sub = divmod(k, 9)
    return "ASSIGNED", lords[period] + (_rotation(lords[period][0])[sub],)


def _combine(results: list) -> tuple:
    if not results:
        return "UNKNOWN", ()
    states = [state for state, _value in results]
    if all(state == "ASSIGNED" for state in states):
        found = tuple(dict.fromkeys(value for _state, value in results))
        return ("ASSIGNED" if len(found) == 1 else "AMBIGUOUS"), found
    return ("UNKNOWN" if "UNKNOWN" in states else "BOUNDARY"), ()


def membership(component: MuddaComponent, julian_day: float) -> Membership:
    """Where an instant lies (s5.6): the year on P1's return intervals; then, per level, ASSIGNED, BOUNDARY (inside a boundary's
    enclosure: never assigned), AMBIGUOUS (the cells assign different lords) or UNKNOWN."""

    if type(component) is not MuddaComponent:
        raise MuddaDashaError("membership is read from a MuddaComponent")
    if type(julian_day) is not float or not math.isfinite(julian_day):
        raise MuddaDashaError("the instant must be a finite float Julian Day")
    year = _year(component, julian_day)
    if year != "in_year":
        return Membership(julian_day, year, "OUTSIDE", (), "OUTSIDE", ())
    period_state, periods = _combine([_level(cell, 1, julian_day) for cell in component.cells])
    sub_state, subs = _combine([_level(cell, 2, julian_day) for cell in component.cells])
    return Membership(julian_day, year, period_state, periods, sub_state, subs)
