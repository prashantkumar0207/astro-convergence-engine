"""Independent MUDDA_DASHA_V1 validator (ADR-0158 s5.10; M5, M6, M9).

The references below import nothing from engine. Every value is built another way than the engine builds it:
- positions are the tropical apparent longitude less the true Lahiri ayanamsa (P1's validator's construction), where the engine asks
  Swiss Ephemeris for sidereal values directly;
- the returns come from SOLAR_RETURN_V1's independent finder, which counts revolutions;
- the Moon's nakshatra entry and exit are the last crossing of the start at or before the birth and the first crossing of the end
  after it, by a backward and a forward scan and bisection, not by the engine's windows and kernel;
- a boundary instant is found by bisection on the Sun's advance from this validator's own return, near the mean-motion estimate;
- the nakshatra follows the [start, end) convention of ADR-0071 as transcribed (exact decimal spelling), not imported;
- the year's first lord is found by stepping one lord a year from the natal nakshatra's lord;
- the subperiods come from W1's 81-cell table (printed 847), read again into this file row by row, scaled to each fragment.
Same ephemeris files as the engine; disclosed.

    python validate_mudda_dasha_holdout.py               # compare the production module with the references
    python validate_mudda_dasha_holdout.py --references   # JSON of the independent results; the engine is never imported
    python validate_mudda_dasha_holdout.py --baseline     # JSON of the hermetic baseline's nominal timelines (M6)
"""

import hashlib
import json
import math
import sys
import tempfile
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import swisseph as swe  # noqa: E402

import validate_solar_return_holdout as finder  # noqa: E402

#: ADR-0158 s5.10: the full SHA of the commit that froze the design.
SEED = "eb84c5e797d4f04cf3858e6b7820d80e2630b90d"
COUNT = 24
FIRST_BIRTH = 2415021.5  # 1900-01-02 0h UT
DOMAIN_END = 2488434.5
MEAN_SIDEREAL_YEAR = 365.256363004
PRECISIONS = ("second", "minute", "hour")
HALF_WIDTH = {"second": 1.0, "minute": 60.0, "hour": 3600.0}
CERTAINTIES = ("documented", "reported", "uncertain")
FREEZE = json.loads((ROOT / "reports" / "mudda_dasha_v1" / "freeze.json").read_text(encoding="utf-8"))

LORDS = ("Sun", "Moon", "Mars", "Rahu", "Jupiter", "Saturn", "Mercury", "Ketu", "Venus")
DAYS = {"Sun": 18, "Moon": 30, "Mars": 21, "Rahu": 54, "Jupiter": 48, "Saturn": 57, "Mercury": 51, "Ketu": 21, "Venus": 60}
# W1 printed 847, read row by row: row r holds, for each period column (Sun to Venus), its r-th subperiod as (lord, days;ghatis).
ROWS = (
    "Su 1;12 | Mo 4;0 | Ma 1;45 | Ra 6;18 | Ju 8;0 | Sa 5;42 | Me 7;39 | Ke 1;45 | Ve 6;0",
    "Mo 2;24 | Ma 2;30 | Ra 2;27 | Ju 9;0 | Sa 4;48 | Me 8;33 | Ke 4;15 | Ve 2;6 | Su 4;0",
    "Ma 1;30 | Ra 3;30 | Ju 3;30 | Sa 5;24 | Me 7;12 | Ke 4;45 | Ve 5;6 | Su 1;24 | Mo 8;0",
    "Ra 2;6 | Ju 5;0 | Sa 2;6 | Me 8;6 | Ke 4;0 | Ve 5;42 | Su 3;24 | Mo 2;48 | Ma 5;0",
    "Ju 3;0 | Sa 3;0 | Me 3;9 | Ke 4;30 | Ve 4;48 | Su 3;48 | Mo 6;48 | Ma 1;45 | Ra 7;0",
    "Sa 1;48 | Me 4;30 | Ke 1;45 | Ve 5;24 | Su 3;12 | Mo 7;36 | Ma 4;15 | Ra 2;27 | Ju 10;0",
    "Me 2;42 | Ke 2;30 | Ve 2;6 | Su 3;36 | Mo 6;24 | Ma 4;45 | Ra 5;57 | Ju 3;30 | Sa 6;0",
    "Ke 1;30 | Ve 3;0 | Su 1;24 | Mo 7;12 | Ma 4;0 | Ra 6;39 | Ju 8;30 | Sa 2;6 | Me 9;0",
    "Ve 1;48 | Su 2;0 | Mo 2;48 | Ma 4;30 | Ra 5;36 | Ju 9;30 | Sa 5;6 | Me 3;9 | Ke 5;0",
)
ABBREVIATION = {lord[:2]: lord for lord in LORDS}
CENTRAL_MARGIN = 0.01  # degrees of the recorded Moon from a nakshatra boundary (M9 c)
FRACTION_TOLERANCE = 1e-8
INSTANT_TOLERANCE = 4e-6
SCAN_INTERIOR = 7
CROSSING_SIDE = 1e-5


def table():
    """{period lord: ((sub lord, Fraction days), ...)} from the rows."""

    columns = {lord: [] for lord in LORDS}
    for row in ROWS:
        for column, cell in zip(LORDS, row.split(" | ")):
            name, value = cell.split()
            days, ghatis = value.split(";")
            columns[column].append((ABBREVIATION[name], Fraction(int(days)) + Fraction(int(ghatis), 60)))
    for lord, cells in columns.items():
        if sum(value for _name, value in cells) != DAYS[lord]:
            raise AssertionError(f"W1's column {lord} does not sum to its period")
    return {lord: tuple(cells) for lord, cells in columns.items()}


TABLE = table()


def fraction(index, part):
    digest = hashlib.sha256(f"{SEED}:mudda:{index}".encode()).digest()
    return int.from_bytes(digest[8 * part:8 * part + 8], "big") / 2 ** 64


def local_birth(instant, precision):
    year, month, day, hours = swe.revjul(instant, swe.GREG_CAL)
    seconds = int(hours * 3600.0)
    hour, minute, second = seconds // 3600, seconds % 3600 // 60, seconds % 60
    if precision != "second":
        second = 0
    if precision == "hour":
        minute = 0
    local = f"{year:04d}-{month:02d}-{day:02d}T{hour:02d}:{minute:02d}:{second:02d}"
    return local, swe.julday(year, month, day, hour + minute / 60.0 + second / 3600.0, swe.GREG_CAL)


def cases():
    """ADR-0150 s4's rules, as P1 to P4 draw them, under this package's seed."""

    found = []
    for index in range(COUNT):
        years = 1 + min(118, int(fraction(index, 0) * 119))
        latitude = -60.0 + 120.0 * fraction(index, 1)
        longitude = -180.0 + 360.0 * fraction(index, 2)
        last = DOMAIN_END - (years + 1) * MEAN_SIDEREAL_YEAR - 3.0
        instant = FIRST_BIRTH + fraction(index, 3) * (last - FIRST_BIRTH)
        precision = PRECISIONS[index % 3]
        local, birth = local_birth(instant, precision)
        found.append({"index": index, "local": local, "birth": birth, "years": years, "latitude": latitude,
                      "longitude": longitude, "precision": precision, "half_width_seconds": HALF_WIDTH[precision],
                      "certainty": CERTAINTIES[index % 3]})
    return found


# ---------------------------------------------------------------------------------------------------------- positions


def ayanamsa(jd):
    swe.set_sid_mode(swe.SIDM_LAHIRI)
    return swe.get_ayanamsa_ex_ut(jd, swe.FLG_SWIEPH)[1]


def moon(jd):
    values, flags = swe.calc_ut(jd, swe.MOON, swe.FLG_SWIEPH)
    if flags & swe.FLG_MOSEPH:
        raise RuntimeError("ephemeris fallback")
    return (values[0] - ayanamsa(jd)) % 360.0


def wrap(delta):
    return (delta + 180.0) % 360.0 - 180.0


def nakshatra(longitude):
    """ADR-0071's [start, end) on the exact decimal spelling of the float, transcribed: 1 (Ashvini) to 27 (Revati)."""

    exact = Fraction(Decimal(repr(longitude))) % 360
    return int(exact * 3 / 40) + 1


def boundary_distance(longitude):
    exact = Fraction(Decimal(repr(longitude))) % 360
    rest = exact - Fraction(40, 3) * int(exact * 3 / 40)
    return float(min(rest, Fraction(40, 3) - rest))


def bisect(function, low, high):
    """The root of an increasing sign change of `function` in [low, high], to 5e-10 day."""

    f_low = function(low)
    while high - low > 5e-10:
        middle = 0.5 * (low + high)
        if middle in (low, high):
            break
        if (function(middle) < 0.0) == (f_low < 0.0):
            low, f_low = middle, function(middle)
        else:
            high = middle
    return 0.5 * (low + high)


def moon_entry(birth, start):
    """The last instant at or before the birth at which the Moon crosses `start`, scanning backward in 0.05-day steps."""

    at = birth
    while True:
        before = at - 0.05
        if wrap(moon(before) - start) < 0.0 <= wrap(moon(at) - start):
            return bisect(lambda t: wrap(moon(t) - start), before, at)
        at = before
        if birth - at > 2.0:
            raise RuntimeError("no entry found within two days")


def moon_exit(birth, end):
    """The first instant after the birth at which the Moon crosses `end`, scanning forward in 0.05-day steps."""

    at = birth
    while True:
        after = at + 0.05
        if wrap(moon(at) - end) < 0.0 <= wrap(moon(after) - end):
            return bisect(lambda t: wrap(moon(t) - end), at, after)
        at = after
        if at - birth > 2.0:
            raise RuntimeError("no exit found within two days")


# -------------------------------------------------------------------------------------------------------- the periods


def stepped_first_lord(number, years):
    """The natal nakshatra's lord, found by walking from Krttika (the Sun's), then stepped one lord a year."""

    lord_index, at = 0, 3
    while at != number:
        at = at % 27 + 1
        lord_index = (lord_index + 1) % 9
    for _year in range(years):
        lord_index = (lord_index + 1) % 9
    return LORDS[lord_index]


def periods(first, f):
    """[(lord, kind, length, ((sub lord, length), ...)), ...]: ten periods, each fragment scaled from W1's table."""

    start = LORDS.index(first)
    following = [LORDS[(start + k) % 9] for k in range(1, 9)]
    rows = [(first, "remaining", (1 - f) * DAYS[first])] + [(lord, "full", Fraction(DAYS[lord])) for lord in following] + \
        [(first, "elapsed", f * DAYS[first])]
    return [(lord, kind, length, tuple((sub, value * length / DAYS[lord]) for sub, value in TABLE[lord]))
            for lord, kind, length in rows]


def offsets(first, f):
    """The 91 exact offsets at f: every subperiod's start, then 360."""

    found, at = [], Fraction(0)
    for _lord, _kind, _length, subs in periods(first, f):
        for _sub, value in subs:
            found.append(at)
            at += value
    found.append(at)
    if at != 360:
        raise AssertionError("the year does not sum to 360")
    return found


def sun_advance(birth_sun, start, end, degrees):
    """The instant in [start, end] at which the Sun has advanced `degrees` from `birth_sun` (start and end being the returns)."""

    if degrees == 0:
        return start
    if degrees == 360:
        return end
    estimate = start + float(degrees) / 360.0 * (end - start)
    low, high = estimate - 6.0, estimate + 6.0  # the Sun advances monotonically across the whole window
    target = birth_sun + float(degrees)
    h = lambda t: wrap(finder.sidereal(t) - target)  # noqa: E731
    if not h(low) < 0.0 < h(high):
        raise RuntimeError("the Sun's advance is not bracketed")
    return bisect(h, low, high)


def timeline(birth, years, near=None):
    """The nominal timeline of one birth: nakshatra, first lord, crossings, fraction, the 91 instants."""

    longitude = moon(birth)
    number = nakshatra(longitude)
    start = float(Fraction(40, 3) * (number - 1))
    end = float(Fraction(40, 3) * number % 360)
    entry, exit_ = moon_entry(birth, start), moon_exit(birth, end)
    f = min(Fraction(1), max(Fraction(0), (Fraction(birth) - Fraction(entry)) / (Fraction(exit_) - Fraction(entry))))
    first = stepped_first_lord(number, years)
    if near is None:
        sr_n = finder.independent_return(birth, years)
    else:
        sr_n = finder.independent_return(birth, years, near=near)
    sr_next = finder.independent_return(birth, years + 1, near=sr_n + MEAN_SIDEREAL_YEAR)
    birth_sun = finder.sidereal(birth)
    instants = [sun_advance(birth_sun, sr_n, sr_next, d) for d in offsets(first, f)]
    return {"birth": birth, "moon": longitude, "nakshatra": number, "margin": boundary_distance(longitude),
            "first_lord": first, "entry": entry, "exit": exit_, "fraction": float(f), "return": sr_n, "next_return": sr_next,
            "instants": instants}


def structure(first, f):
    """Lords, kinds and the exact (a, b) of every boundary, from offsets at f = 0 and f = 1."""

    at0, at1 = offsets(first, Fraction(0)), offsets(first, Fraction(1))
    rows = periods(first, Fraction(1, 2))
    return {"periods": [[lord, kind] for lord, kind, _length, _subs in rows],
            "subperiods": [[lord, kind, sub] for lord, kind, _length, subs in rows for sub, _value in subs],
            "offsets": [[str(a), str(b - a)] for a, b in zip(at0, at1)]}


def crossing_inside(low, high):
    """The Moon's nakshatra crossing inside [low, high], if any, by this validator's own scan."""

    a, b = nakshatra(moon(low)), nakshatra(moon(high))
    if a == b:
        return None
    target = float(Fraction(40, 3) * (b - 1))
    return bisect(lambda t: wrap(moon(t) - target), low, high)


def expected(case):
    birth, years, half = case["birth"], case["years"], case["half_width_seconds"] / 86400.0
    central = timeline(birth, years)
    low, high = birth - half, birth + half
    points = [low + (high - low) * k / (SCAN_INTERIOR + 1) for k in range(SCAN_INTERIOR + 2)]
    crossing = crossing_inside(low, high)
    if crossing is not None:
        points += [crossing - CROSSING_SIDE, crossing + CROSSING_SIDE]
    scan = []
    for point in sorted(p for p in points if low <= p <= high):
        sample = timeline(point, years, near=central["return"] + (point - birth))
        scan.append({key: sample[key] for key in ("birth", "nakshatra", "first_lord", "fraction", "instants")})
    return {**case, "central": central, "structure": structure(central["first_lord"], Fraction(1, 2)),
            "crossing": crossing, "scan": scan}


def independent_results():
    return [expected(case) for case in cases()]


def baseline():
    """M6: the nominal timelines of freeze.json's seven baseline births."""

    found = []
    for item in FREEZE["baseline_births"]:
        date, time = item["local"].split("T")
        year, month, day = (int(x) for x in date.split("-"))
        hour, minute, second = (int(x) for x in time.split(":"))
        birth = swe.julday(year, month, day, hour + minute / 60.0 + second / 3600.0, swe.GREG_CAL)
        line = timeline(birth, item["completed_years"])
        found.append({**item, "julian_day": birth,
                      **{key: line[key] for key in ("nakshatra", "first_lord", "fraction", "return", "next_return",
                                                    "instants")},
                      **structure(line["first_lord"], Fraction(1, 2))})
    return found


def boundary_births():
    """M5: freeze.json's constructed births around the validator's root-found Moon crossings."""

    found = []
    for item in FREEZE["boundary_constructions"]:
        date, _time = item["search_from"].split("T")
        year, month, day = (int(x) for x in date.split("-"))
        start = swe.julday(year, month, day, 0.0, swe.GREG_CAL)
        at = start
        while nakshatra(moon(at + 0.05)) == nakshatra(moon(at)):
            at += 0.05
        crossing = crossing_inside(at, at + 0.05)
        for kind in item["births"]:
            seconds = crossing * 86400.0
            if kind == "hour_straddle":
                instant, precision = round(seconds / 3600.0) * 3600.0 / 86400.0, "hour"
            elif kind == "minute_straddle":
                instant, precision = round(seconds / 60.0) * 60.0 / 86400.0, "minute"
            elif kind == "second_straddle":
                instant, precision = round(seconds) / 86400.0, "second"
            elif kind == "second_before_2s":
                instant, precision = (math.floor(seconds) - 2.0) / 86400.0, "second"
            else:
                instant, precision = (math.ceil(seconds) + 2.0) / 86400.0, "second"
            local, birth = local_birth(instant + 1e-9, precision)
            half = HALF_WIDTH[precision] / 86400.0
            found.append({"label": f"{item['label']}:{kind}", "local": local, "birth": birth, "precision": precision,
                          "latitude": item["latitude"], "longitude": item["longitude"], "years": item["completed_years"],
                          "crossing": crossing, "straddles": birth - half < crossing < birth + half,
                          "nakshatras": sorted({nakshatra(moon(birth - half)), nakshatra(moon(birth + half))})})
    return found


# ------------------------------------------------------------------------------------------------------- comparison


def compare(results):
    """The production module against the references (imported only here, after the references are computed)."""

    from engine.evidence.entity import (  # noqa: PLC0415 - SUBJECT
        ChartCandidate, DataClass, EntityKind, OriginCertainty, OriginMoment, Person, RecordProvenance, Shape)
    from engine.evidence.store import EntityStore  # noqa: PLC0415
    from engine.varshaphal import mudda_dasha, record  # noqa: PLC0415
    from engine.varshaphal.store import VarshaphalStore  # noqa: PLC0415

    provenance = RecordProvenance(source="synthetic holdout", method="ADR-0158 s5.10", schema_version="v1")
    failures = []
    tally = {"year_lord_stable": 0, "boundaries": 0, "enclosed": 0, "scanned_instants": 0, "clear_margin": 0}
    with tempfile.TemporaryDirectory(prefix="mudda_") as folder:
        entities = EntityStore(Path(folder) / "h0.sqlite")
        store = VarshaphalStore(Path(folder) / "varshaphal.sqlite")
        try:
            for item in results:
                chart = ChartCandidate(label="natal", origin=OriginMoment(
                    local_datetime=item["local"], timezone="UTC", timezone_source="synthetic fixture",
                    latitude=item["latitude"], longitude=item["longitude"], precision=item["precision"]),
                    origin_certainty=OriginCertainty(item["certainty"]), provenance=provenance)
                owner = entities.persist(Person(
                    kind=EntityKind.PERSON, shape=Shape.ORIGIN, charts=(chart,), applicable_domains=("synthetic",),
                    applicable_systems=("parashari",), provenance=provenance, data_class=DataClass.SYNTHETIC))
                binding = record.bind(store, entities, owner, 1, "natal")
                base = record.issue(store, entities, binding.identity, item["years"], record.VARSHAPHAL_TAJIKA)
                component = mudda_dasha.issue_component(store, entities, base.identity)
                failures += check(item, component, tally)
        finally:
            store.close()
            entities.close()
    return failures, tally


def check(item, component, tally):
    """M9 (b) and (c) for one holdout birth."""

    label, failures = f"case {item['index']}", []
    central = item["central"]
    if abs(component.return_julian_day - central["return"]) > finder.BOUND_DAYS or \
            abs(component.next_return_julian_day - central["next_return"]) > finder.BOUND_DAYS:
        failures.append(f"{label}: the year's returns differ")
    states = {state.output: state for state in component.states}
    tally["year_lord_stable"] += states["year_lord"].state == "STABLE"
    cells = {cell.nakshatra: cell for cell in component.cells}
    for cell in component.cells:
        tally["boundaries"] += len(cell.boundaries)
        tally["enclosed"] += sum(point.state == "ENCLOSED" for point in cell.boundaries)
    scanned = sorted({sample["nakshatra"] for sample in item["scan"]})
    if sorted(states["seed.nakshatra"].possible) != scanned:
        failures.append(f"{label}: possible nakshatras {states['seed.nakshatra'].possible}, scan {scanned}")
    for sample in item["scan"]:
        cell = cells.get(sample["nakshatra"])
        if cell is None:
            continue
        if cell.state != "ENCLOSED":
            failures.append(f"{label}: cell {cell.nakshatra} UNKNOWN ({cell.reason})")
            continue
        f = Fraction(sample["fraction"])
        if not cell.fraction_low <= f <= cell.fraction_high:
            failures.append(f"{label}: scanned fraction {sample['fraction']} outside its enclosure")
        for point, instant in zip(cell.boundaries, sample["instants"]):
            tally["scanned_instants"] += 1
            if point.state != "ENCLOSED" or not point.low <= instant <= point.high:
                failures.append(f"{label}: boundary {point.index} at birth {sample['birth']!r}: {instant!r} outside "
                                f"[{point.low!r}, {point.high!r}]")
    recorded = dict(component.at_recorded_birth)
    if central["margin"] >= CENTRAL_MARGIN:
        tally["clear_margin"] += 1
        if recorded["nakshatra"] != central["nakshatra"] or recorded["first_lord"] != central["first_lord"]:
            failures.append(f"{label}: recorded nakshatra or first lord differs")
        elif recorded["fraction"] is None or abs(float(recorded["fraction"]) - central["fraction"]) > FRACTION_TOLERANCE:
            failures.append(f"{label}: recorded fraction {recorded['fraction']} against {central['fraction']}")
        else:
            cell = component.cells[recorded["cell"]]
            for point, instant in zip(cell.boundaries, central["instants"]):
                if point.nominal is None or abs(point.nominal - instant) > INSTANT_TOLERANCE:
                    failures.append(f"{label}: nominal boundary {point.index} {point.nominal!r} against {instant!r}")
            failures += same_structure(label, cell, component.completed_years, item["structure"])
    return failures


def same_structure(label, cell, years, reference):
    """The engine's lords, kinds and exact (a, b) of a cell against this validator's (W1's table read row by row)."""

    from engine.varshaphal import mudda_dasha  # noqa: PLC0415

    tree = mudda_dasha.hierarchy(cell.nakshatra, years, Fraction(1, 2))
    found = []
    if [[s.lord, s.kind] for s in tree.periods] != reference["periods"]:
        found.append(f"{label}: period lords differ")
    if [[s.period_lord, s.kind, s.lord] for s in tree.subperiods] != reference["subperiods"]:
        found.append(f"{label}: subperiod lords differ")
    if [[str(point.a), str(point.b)] for point in cell.boundaries] != reference["offsets"]:
        found.append(f"{label}: boundary offsets differ")
    return found


def main():
    swe.set_ephe_path(str(ROOT))
    if "--baseline" in sys.argv[1:]:
        print(json.dumps({"engine_imported": any(name.split(".")[0] == "engine" for name in sys.modules),
                          "baseline": baseline(), "constructed": boundary_births()}, indent=1))
        return 0
    results = independent_results()
    if "--references" in sys.argv[1:]:
        print(json.dumps({"engine_imported": any(name.split(".")[0] == "engine" for name in sys.modules),
                          "seed": SEED, "results": results}))
        return 0
    failures, tally = compare(results)
    print("=" * 60)
    print("INDEPENDENT MUDDA DASHA VALIDATION")
    print("=" * 60)
    print(f"Births cross-checked : {len(results)}")
    print(f"Tally                : {tally}")
    if failures:
        print(f"FAILURES: {len(failures)}; first: {failures[:4]}")
        print("RESULT: FAIL")
        return 1
    print()
    print("RESULT: ALL INDEPENDENT MUDDA DASHA CASES PASSED")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    sys.exit(main())
