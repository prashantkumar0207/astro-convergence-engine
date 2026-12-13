"""MUDDA_DASHA_V1 (ADR-0158 s5): the frozen known answers, the exact sums, Misra's rule, membership, the component and isolation.

Synthetic births only. The holdout is not read here; the hermetic baseline's constructed births are (M5).
"""

import ast
import dataclasses
import hashlib
import json
import math
import random
import sys
from fractions import Fraction
from pathlib import Path

import pytest

from engine.evidence.entity import (
    ChartCandidate, DataClass, EntityKind, OriginCertainty, OriginMoment, Person, RecordProvenance, Shape)
from engine.evidence.store import EntityStore
from engine.transits.crossing import TIME_TOLERANCE_DAYS
from engine.varshaphal import mudda_dasha as md
from engine.varshaphal.record import VARSHAPHAL_TAJIKA, bind, issue
from engine.varshaphal.store import VarshaphalStore

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / "reports" / "mudda_dasha_v1"
FREEZE = json.loads((FOLDER / "freeze.json").read_text(encoding="utf-8"))
BASELINE = json.loads((FOLDER / "baseline.json").read_text(encoding="utf-8"))
PROVENANCE = RecordProvenance(source="synthetic test fixture", method="constructed", schema_version="h1-v2")
FRACTIONS = (Fraction(0), Fraction(1, 4), Fraction(1, 2), Fraction(2, 3), Fraction(3, 4), Fraction(1), Fraction(1, 2 ** 52),
             1 - Fraction(1, 2 ** 52))


def chart(when="2021-01-28T05:40:00", latitude=13.0827, longitude=80.2707, precision="second", certainty="reported"):
    return ChartCandidate(label="natal", origin=OriginMoment(local_datetime=when, timezone="UTC",
                                                          timezone_source="synthetic fixture", latitude=latitude,
                                                          longitude=longitude, precision=precision),
                          origin_certainty=OriginCertainty(certainty), provenance=PROVENANCE)


def person(*charts):
    return Person(kind=EntityKind.PERSON, shape=Shape.ORIGIN, charts=charts, applicable_domains=("synthetic",),
                  applicable_systems=("parashari",), provenance=PROVENANCE, data_class=DataClass.SYNTHETIC)


@pytest.fixture
def stores(tmp_path):
    entities, store = EntityStore(tmp_path / "h0.sqlite"), VarshaphalStore(tmp_path / "varshaphal.sqlite")
    yield entities, store
    store.close()
    entities.close()


def base_of(entities, store, years=30, **origin):
    owner = entities.persist(person(chart(**origin)))
    binding = bind(store, entities, owner, 1, "natal")
    return owner, issue(store, entities, binding.identity, years, VARSHAPHAL_TAJIKA)


@pytest.fixture(scope="module")
def issued(tmp_path_factory):
    """One second-precision synthetic birth's base and component, shared by the read-only tests."""

    folder = tmp_path_factory.mktemp("mudda")
    entities, store = EntityStore(folder / "h0.sqlite"), VarshaphalStore(folder / "varshaphal.sqlite")
    _owner, base = base_of(entities, store)
    component = md.issue_component(store, entities, base.identity)
    yield entities, store, base, component
    store.close()
    entities.close()


def sexagesimal(text):
    days, ghatis = text.split(";")
    return Fraction(int(days)) + Fraction(int(ghatis), 60)


# --------------------------------------------------------------------------------------------------- the frozen rules


def test_the_constants_are_the_frozen_ones():
    assert md.ORDER == tuple(FREEZE["order"])
    assert md.DAYS == tuple(FREEZE["days"]) and md.MULTIPLIERS == tuple(FREEZE["multipliers"])
    assert sum(md.DAYS) == md.YEAR == 360 and sum(md.MULTIPLIERS) == md.SCALE == 60
    assert md.TAU == TIME_TOLERANCE_DAYS and md.KINDS == ("remaining", "full", "elapsed")
    assert [name for name, _text in md.CHOICES] == ["year_scale", "seed", "subperiods", "depth", "fragments", "zero_duration"]


def test_the_nakshatra_lords_run_from_krttika():
    assert [md.nakshatra_lord(n) for n in (3, 12, 21)] == ["Sun"] * 3
    assert [md.nakshatra_lord(n) for n in (1, 2, 27)] == ["Ketu", "Venus", "Mercury"]
    assert [md.nakshatra_lord(n) for n in range(3, 12)] == list(md.ORDER)


@pytest.mark.parametrize("cell", FREEZE["w1_table"], ids=lambda c: f"{c['period']}-{c['subperiod']}")
def test_every_cell_of_w1s_table(cell):
    """M3: each of the 81 cells of W1 printed 847 is the subperiod of a full period, from the engine's own hierarchy."""

    k = md.ORDER.index(cell["period"])
    tree = md.hierarchy(3, (k + 1) % 9, Fraction(1, 2))  # the first lord is the next one, so this period is full
    span = next(s for s in tree.subperiods if s.period_lord == cell["period"] and s.kind == "full" and s.lord == cell["subperiod"])
    assert span.end - span.start == sexagesimal(cell["days_ghatis"])


@pytest.mark.parametrize("case", FREEZE["known_years"], ids=lambda c: c["case"])
def test_the_frozen_years(case):
    """M3: K2 (W1's year 8), K3 (DP-045's example) and the C1 and C2 cases K5 to K7, exactly."""

    tree = md.hierarchy(case["nakshatra"], case["completed_years"], Fraction(case["fraction"]))
    assert len(tree.periods) == 10 and len(tree.subperiods) == 90
    for p, expected in enumerate(case["periods"]):
        period = tree.periods[p]
        assert (period.lord, period.kind, period.end - period.start) == (expected["lord"], expected["kind"],
                                                                         Fraction(expected["length"]))
        subs = tree.subperiods[9 * p:9 * p + 9]
        assert [[s.lord, s.end - s.start] for s in subs] == [[lord, Fraction(v)] for lord, v in expected["subperiods"]]


@pytest.mark.parametrize("example", FREEZE["misra_examples"], ids=lambda e: str(e["completed_years"]))
def test_misras_rohini_examples(example):
    assert md.year_lord(example["nakshatra"], example["completed_years"]) == example["first_lord"]


def test_misras_rule_equals_stepping_one_lord_a_year():
    """M2: for every nakshatra and n from 0 to 119, Misra's closed form is the natal lord stepped n times."""

    for nakshatra in range(1, 28):
        lord = md.nakshatra_lord(nakshatra)
        for years in range(0, 120):
            assert md.year_lord(nakshatra, years) == lord
            lord = md.ORDER[(md.ORDER.index(lord) + 1) % 9]


def check_sums(tree):
    assert sum(p.end - p.start for p in tree.periods) == 360
    assert tree.periods[0].start == 0 and tree.periods[-1].end == 360
    for p, period in enumerate(tree.periods):
        subs = tree.subperiods[9 * p:9 * p + 9]
        assert sum(s.end - s.start for s in subs) == period.end - period.start
        assert subs[0].start == period.start and subs[-1].end == period.end
        assert all(s.end >= s.start for s in subs)
    assert all(a.end == b.start for a, b in zip(tree.subperiods, tree.subperiods[1:]))
    assert all(a.end == b.start for a, b in zip(tree.periods, tree.periods[1:]))


def test_the_year_sums_exactly_at_the_frozen_fractions():
    """M1 on a sample of years (the certifier sweeps every n): sums, contiguity and the offsets equal to the starts."""

    for nakshatra in range(1, 28):
        for years in (1, 7, 59, 118, 119):
            offsets = md.boundary_offsets(nakshatra, years)
            assert len(offsets) == 91 and offsets[-1] == (360, 0)
            for f in FRACTIONS:
                tree = md.hierarchy(nakshatra, years, f)
                check_sums(tree)
                assert [a + b * f for a, b in offsets] == [s.start for s in tree.subperiods] + [Fraction(360)]


def test_the_year_sums_exactly_at_seeded_rationals_for_every_first_lord():
    rng = random.Random("ADR-0158 M1")
    for k in range(9):
        for _ in range(20):
            f = Fraction(rng.randrange(0, 10 ** 9), 10 ** 9)
            check_sums(md.hierarchy(3, k, f))


def test_each_fragment_is_subdivided_on_its_own_length():
    """C1: the remaining and elapsed fragments' subperiods are the first lord's multipliers over 60 of each fragment."""

    tree = md.hierarchy(4, 10, Fraction(1, 4))
    first = tree.first_lord
    for p in (0, 9):
        length = tree.periods[p].end - tree.periods[p].start
        subs = tree.subperiods[9 * p:9 * p + 9]
        assert [s.lord for s in subs] == list(md.ORDER[md.ORDER.index(first):] + md.ORDER[:md.ORDER.index(first)])
        assert [s.end - s.start for s in subs] == [Fraction(md.MULTIPLIERS[md.ORDER.index(s.lord)], 60) * length for s in subs]


@pytest.mark.parametrize("fraction, empty", [(Fraction(0), 9), (Fraction(1), 0)])
def test_a_fragment_of_length_zero_keeps_its_place_and_owns_nothing(fraction, empty):
    """C2: ten periods and ninety subperiods always; the empty fragment's spans have start = end and locate never returns one."""

    tree = md.hierarchy(1, 1, fraction)
    assert len(tree.periods) == 10 and len(tree.subperiods) == 90
    period = tree.periods[empty]
    assert period.start == period.end
    assert all(s.start == s.end for s in tree.subperiods[9 * empty:9 * empty + 9])
    for offset in (period.start, Fraction(0), Fraction(359)):
        if offset < 360:
            found_period, found_sub = md.locate(tree, offset)
            assert found_sub.start < found_sub.end and found_period.start < found_period.end


# ------------------------------------------------------------------------------------------------ locate, [start, end)


@pytest.mark.parametrize("case", FREEZE["known_years"], ids=lambda c: c["case"])
def test_locate_is_start_inclusive_and_end_exclusive(case):
    """M7(a) on the frozen years: the offset D gives the span that starts there (or the next non-empty one); D - 2^-40 the one
    before; a zero-length span is never returned; 360 is refused."""

    tree = md.hierarchy(case["nakshatra"], case["completed_years"], Fraction(case["fraction"]))
    for index, span in enumerate(tree.subperiods):
        if span.start == 360:  # an empty elapsed fragment at the year's end (K6): 360 belongs to the next year
            with pytest.raises(md.MuddaDashaError, match=r"\[0, 360\)"):
                md.locate(tree, span.start)
            continue
        _period, at = md.locate(tree, span.start)
        assert at.start <= span.start < at.end
        assert at == next(s for s in tree.subperiods[index:] if s.end > s.start)
        if span.start > 0:
            _period, before = md.locate(tree, span.start - Fraction(1, 2 ** 40))
            assert before == [s for s in tree.subperiods[:index] if s.end > s.start][-1]
    with pytest.raises(md.MuddaDashaError, match=r"\[0, 360\)"):
        md.locate(tree, 360)
    with pytest.raises(md.MuddaDashaError, match=r"\[0, 360\)"):
        md.locate(tree, Fraction(-1, 2 ** 40))


# ------------------------------------------------------------------------------------------------------------ refusals


@pytest.mark.parametrize("call, message", [
    (lambda: md.nakshatra_lord(0), "1 \\(Ashvini\\) to 27"),
    (lambda: md.nakshatra_lord(28), "1 \\(Ashvini\\) to 27"),
    (lambda: md.nakshatra_lord(True), "1 \\(Ashvini\\) to 27"),
    (lambda: md.nakshatra_lord(4.0), "1 \\(Ashvini\\) to 27"),
    (lambda: md.year_lord(4, -1), "completed_years"),
    (lambda: md.year_lord(4, 120), "completed_years"),
    (lambda: md.year_lord(4, "7"), "completed_years"),
    (lambda: md.boundary_offsets(4, 0), "completed_years must be an integer from 1"),
    (lambda: md.hierarchy(4, 7, 0.5), "exact int or Fraction"),
    (lambda: md.hierarchy(4, 7, True), "exact int or Fraction"),
    (lambda: md.hierarchy(4, 7, Fraction(3, 2)), "\\[0, 1\\]"),
    (lambda: md.hierarchy(4, 7, -1), "\\[0, 1\\]"),
    (lambda: md.locate("tree", 0), "Hierarchy"),
    (lambda: md.locate(md.hierarchy(4, 7, 0), 1.5), "exact int or Fraction"),
])
def test_bad_inputs_are_refused(call, message):
    with pytest.raises(md.MuddaDashaError, match=message):
        call()


def test_year_zero_is_admitted_by_year_lord_and_hierarchy_only():
    assert md.year_lord(4, 0) == "Moon"
    check_sums(md.hierarchy(4, 0, Fraction(1, 3)))


# ----------------------------------------------------------------------------------------------------- the component


def test_a_component_names_its_base_and_reissues_byte_identical(stores):
    entities, store = stores
    _owner, base = base_of(entities, store)
    stored = store._base_payload(base.identity)
    component = md.issue_component(store, entities, base.identity)
    assert (component.capability, component.version, component.base) == ("MUDDA_DASHA_V1", "P5", base.identity)
    assert component.choices == md.CHOICES and component.completed_years == 30
    assert store._base_payload(base.identity) == stored
    again = md.issue_component(store, entities, base.identity)
    assert again == component and md.component_payload(again) == md.component_payload(component)
    assert component.identity == hashlib.sha256(md.component_payload(component).encode()).hexdigest()


def test_the_payload_has_exactly_the_frozen_fields_and_no_arc_fraction(issued):
    _entities, _store, _base, component = issued
    text = md.component_payload(component)
    payload = json.loads(text)
    assert set(payload) == {"type", "base", "capability", "version", "profile", "choices", "completed_years", "natal_interval",
                            "return_julian_day", "return_interval", "next_return_julian_day", "next_return_interval",
                            "states", "cells", "at_recorded_birth"}
    assert [key for key, _value in component.at_recorded_birth] == [
        "nakshatra", "boundary_convention", "boundary_arcsec", "first_lord", "cell", "fraction", "reason"]
    assert "elapsed_fraction" not in text


def test_a_second_birth_has_one_stable_cell_whose_year_closes_at_the_next_return(issued):
    """M4 and M9 on a fixture: one cell; every boundary ENCLOSED around its nominal; D = 0 and 360 are P1's returns."""

    _entities, _store, base, component = issued
    states = {state.output: state for state in component.states}
    assert states["seed.nakshatra"].state == states["year_lord"].state == "STABLE"
    (cell,) = component.cells
    recorded = dict(component.at_recorded_birth)
    assert (recorded["nakshatra"], recorded["first_lord"], recorded["cell"]) == (cell.nakshatra, cell.first_lord, 0)
    assert recorded["boundary_convention"] == "kp_exact_start_end"
    assert cell.fraction_low <= recorded["fraction"] <= cell.fraction_high
    assert len(cell.boundaries) == 91 and all(point.state == "ENCLOSED" for point in cell.boundaries)
    assert all(point.low <= point.nominal <= point.high for point in cell.boundaries)
    assert all(a.nominal < b.nominal for a, b in zip(cell.boundaries, cell.boundaries[1:]) if (a.a, a.b) != (b.a, b.b))
    first, last = cell.boundaries[0], cell.boundaries[-1]
    assert (first.nominal, (first.low, first.high)) == (base.return_julian_day, tuple(base.return_interval))
    assert (last.nominal, (last.low, last.high)) == (base.next_return_julian_day, tuple(base.next_return_interval))
    tree = md.hierarchy(cell.nakshatra, 30, recorded["fraction"])
    assert [(point.a, point.b) for point in cell.boundaries] == list(md.boundary_offsets(cell.nakshatra, 30))
    assert [point.a + point.b * recorded["fraction"] for point in cell.boundaries[:-1]] == [s.start for s in tree.subperiods]


def test_membership_assigns_between_enclosures_and_never_inside_one(issued):
    """M7(b): BOUNDARY at a nominal boundary; ASSIGNED one TAU beyond its enclosure; OUTSIDE in a return interval."""

    _entities, _store, base, component = issued
    (cell,) = component.cells
    tree = md.hierarchy(cell.nakshatra, 30, dict(component.at_recorded_birth)["fraction"])
    for k in (1, 9, 45, 89):
        point = cell.boundaries[k]
        at = md.membership(component, point.nominal)
        assert (at.period_state, at.subperiod_state) == ("BOUNDARY", "BOUNDARY") or at.subperiod_state == "BOUNDARY"
        after = math.nextafter(point.high + md.TAU, math.inf)
        if after < cell.boundaries[k + 1].low:
            found = md.membership(component, after)
            span = tree.subperiods[k]
            assert found.subperiod_state == "ASSIGNED"
            assert found.subperiods == ((span.period_lord, span.kind, span.lord),)
    middle = 0.5 * (cell.boundaries[0].high + cell.boundaries[1].low)
    found = md.membership(component, middle)
    assert found.period_state == "ASSIGNED" and found.periods == ((tree.periods[0].lord, tree.periods[0].kind),)
    for instant, year in ((base.return_julian_day, "boundary_start"), (base.next_return_julian_day, "boundary_end"),
                          (base.return_julian_day - 1.0, "before"), (base.next_return_julian_day + 1.0, "after")):
        found = md.membership(component, instant)
        assert (found.year, found.period_state, found.subperiod_state, found.periods) == (year, "OUTSIDE", "OUTSIDE", ())
    for bad in (2459000, math.nan, math.inf):
        with pytest.raises(md.MuddaDashaError, match="finite float"):
            md.membership(component, bad)
    with pytest.raises(md.MuddaDashaError, match="MuddaComponent"):
        md.membership(base, 2459000.5)


def constructed(label):
    return next(item for item in BASELINE["constructed"] if item["label"] == label)


def test_a_birth_interval_straddling_a_nakshatra_crossing_has_two_cells(stores):
    """M5(a) on a constructed birth: UNSTABLE, two overlapping cells, both values, membership never wrongly certain."""

    entities, store = stores
    item = constructed("X2:second_straddle")
    _owner, base = base_of(entities, store, item["years"], when=item["local"], latitude=item["latitude"],
                           longitude=item["longitude"], precision=item["precision"])
    component = md.issue_component(store, entities, base.identity)
    states = {state.output: state for state in component.states}
    assert states["seed.nakshatra"].state == states["year_lord"].state == "UNSTABLE"
    assert list(states["seed.nakshatra"].values) == item["nakshatras"]
    a, b = component.cells
    assert (a.nakshatra, b.nakshatra) == tuple(item["nakshatras"])
    assert a.exit == b.entry and abs(a.exit - item["crossing"]) < 2 * md.TAU
    assert a.births[1] >= b.births[0]  # the overlap on the crossing's tolerance
    assert a.state == b.state == "ENCLOSED"
    # Across the crossing the two timelines meet: A's first lord is B's predecessor, A's remaining fragment is near zero and B's
    # near whole, so A's third period and B's second are one span, assigned by both cells.
    assert (a.first_lord, b.first_lord) == ("Mars", "Rahu")
    found = md.membership(component, 0.5 * (a.boundaries[18].high + a.boundaries[19].low))
    assert (found.subperiod_state, found.subperiods) == ("ASSIGNED", (("Jupiter", "full", "Jupiter"),))
    # At the year's end they differ: A is in its first lord's elapsed fragment, B in that lord's full period.
    found = md.membership(component, 0.5 * (a.boundaries[-2].high + a.boundaries[-1].low))
    assert (found.period_state, set(found.periods)) == ("AMBIGUOUS", {("Mars", "elapsed"), ("Mars", "full")})


@pytest.mark.parametrize("label, kind", [(f"{x}:second_{side}_2s", kind) for x in ("X1", "X2", "X3")
                                         for side, kind in (("before", "remaining"), ("after", "elapsed"))])
def test_a_birth_seconds_from_a_crossing_has_a_near_zero_fragment(stores, label, kind):
    """M5(b): one cell; the fragment on the crossing's side is exactly L0 times the found time fraction, and tiny."""

    entities, store = stores
    item = constructed(label)
    _owner, base = base_of(entities, store, item["years"], when=item["local"], latitude=item["latitude"],
                           longitude=item["longitude"], precision=item["precision"])
    component = md.issue_component(store, entities, base.identity)
    (cell,) = component.cells
    f = dict(component.at_recorded_birth)["fraction"]
    tree = md.hierarchy(cell.nakshatra, item["years"], f)
    fragment = tree.periods[0 if kind == "remaining" else 9]
    length = fragment.end - fragment.start
    seconds = abs(base.natal_julian_day - item["crossing"]) * 86400.0
    assert 2.0 <= seconds <= 3.0
    l0 = md.DAYS[md.ORDER.index(cell.first_lord)]
    # ADR-0158 s6, E1 (i): under L0 x 3 s over the least time in a nakshatra (NAK_SPAN over P1's Moon bound).
    least = 86400 * md.NAK_SPAN / Fraction(md.record.RATE_BOUNDS["Moon"])
    assert 0 < length < l0 * 3 / least == Fraction(l0, 24000)
    # E1 (ii): exactly L0 |t_b - c| / (t_out - t_in) of the cell's own found instants; c within 2 TAU of the validator's.
    crossing = cell.exit if kind == "remaining" else cell.entry
    assert abs(crossing - item["crossing"]) <= 2 * md.TAU
    t_b = Fraction(base.natal_julian_day)
    assert length == l0 * abs(t_b - Fraction(crossing)) / (Fraction(cell.exit) - Fraction(cell.entry))


def test_an_unresolved_moon_crossing_gives_unknown_boundaries_and_no_fraction(stores, monkeypatch):
    """M5(e): the kernel's Moon result forced empty; the lords still given; no fraction and no boundary instant anywhere."""

    entities, store = stores
    _owner, base = base_of(entities, store)
    real = md.find_crossings
    monkeypatch.setattr(md, "find_crossings",
                        lambda body, *args, **kwargs: [] if body == "Moon" else real(body, *args, **kwargs))
    component = md.issue_component(store, entities, base.identity)
    (cell,) = component.cells
    assert cell.state == "UNKNOWN" and "holds 0 crossings" in cell.reason
    assert cell.fraction_low is None and cell.fraction_high is None
    assert all(point.state == "UNKNOWN" and point.low is None and point.nominal is None for point in cell.boundaries)
    recorded = dict(component.at_recorded_birth)
    assert recorded["fraction"] is None and "holds 0 crossings" in recorded["reason"]
    assert recorded["first_lord"] == cell.first_lord == md.year_lord(cell.nakshatra, 30)
    found = md.membership(component, 0.5 * (base.return_julian_day + base.next_return_julian_day))
    assert (found.period_state, found.subperiod_state) == ("UNKNOWN", "UNKNOWN")


def test_a_superseded_base_is_refused(stores):
    entities, store = stores
    owner, base = base_of(entities, store)
    entities.append_revision(owner, person(chart("2021-01-29T05:40:00")), "synthetic correction")
    with pytest.raises(md.MuddaDashaError, match="superseded"):
        md.issue_component(store, entities, base.identity)


def test_an_unknown_or_malformed_base_and_a_wrong_store_are_refused(stores):
    entities, store = stores
    _owner, base = base_of(entities, store)
    for args in ((store, entities, "0" * 64), (store, entities, "not an identity"), (entities, entities, base.identity),
                 (store, entities, base)):
        with pytest.raises(md.MuddaDashaError, match="does not verify"):
            md.issue_component(*args)
    with pytest.raises(md.MuddaDashaError, match="MuddaComponent"):
        md.component_payload(base)


# ---------------------------------------------------------------------------------------------------------- isolation


def test_the_module_imports_only_the_frozen_set():
    """M8 (s5.7)."""

    tree = ast.parse((ROOT / "engine" / "varshaphal" / "mudda_dasha.py").read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0
            names |= {node.module} | ({f"{node.module}.{a.name}" for a in node.names} if node.module == "engine.varshaphal" else set())
    engine = {name for name in names if name.split(".")[0] == "engine"}
    assert engine == {"engine.astronomy.profile", "engine.dasha.tables", "engine.dasha.vimshottari", "engine.transits.crossing",
                      "engine.transits.solar_return", "engine.varshaphal", "engine.varshaphal.record"}
    assert all(name.split(".")[0] in sys.stdlib_module_names or name == "__future__" for name in names - engine)


def test_the_module_never_reads_the_arc_fraction_nor_divides_the_zodiac_itself():
    text = (ROOT / "engine" / "varshaphal" / "mudda_dasha.py").read_text(encoding="utf-8")
    for forbidden in ("elapsed_fraction", "40/3", "40 / 3", "//", "13.33", "Fraction(40"):
        assert forbidden not in text, forbidden


def test_nothing_else_in_engine_imports_the_module():
    for path in (ROOT / "engine").rglob("*.py"):
        if "tests" in path.parts or path.name == "mudda_dasha.py":
            continue
        assert "mudda_dasha" not in path.read_text(encoding="utf-8-sig"), path


def test_the_public_api_is_exactly_the_frozen_one():
    public = {name for name, value in vars(md).items() if not name.startswith("_") and callable(value)
              and getattr(value, "__module__", None) == md.__name__}
    assert public == {"MuddaDashaError", "Span", "Hierarchy", "Boundary", "SeedCell", "MuddaState", "Membership",
                      "MuddaComponent", "nakshatra_lord", "year_lord", "boundary_offsets", "hierarchy", "locate",
                      "issue_component", "membership", "component_payload"}
    for name in ("Span", "Hierarchy", "Boundary", "SeedCell", "MuddaState", "Membership", "MuddaComponent"):
        assert dataclasses.is_dataclass(getattr(md, name)) and getattr(md, name).__dataclass_params__.frozen
