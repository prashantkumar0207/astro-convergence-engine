"""TAJIKA_ASPECT_V1 (ADR-0155 s5). Synthetic positions and births only. The certifier (scripts/certify_tajika_aspect.py) holds the
holdout, the constructed cases, the negative controls and the witness gates; these tests pin each public function's contract
against the frozen answers (reports/tajika_aspect_v1/freeze.json, exposed, not a holdout) and the component record's refusals."""

import ast
import dataclasses
import hashlib
import json
import math
import sys
from fractions import Fraction

import pytest

from engine.evidence.entity import (
    ChartCandidate, DataClass, EntityKind, OriginCertainty, OriginMoment, Person, RecordProvenance, Shape)
from engine.evidence.store import EntityStore
from engine.varshaphal import record
from engine.varshaphal import tajika_aspect as ta
from engine.varshaphal.record import VARSHAPHAL_TAJIKA, bind, issue
from engine.varshaphal.store import VarshaphalStore

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FREEZE = json.loads((ROOT / "reports" / "tajika_aspect_v1" / "freeze.json").read_text(encoding="utf-8"))
PROVENANCE = RecordProvenance(source="synthetic test fixture", method="constructed", schema_version="h1-v2")
WHEN = "2021-01-28T05:40:00"
SPEEDS = {p: Fraction(v) for p, v in FREEZE["example_speeds"].items()}


def chart(when=WHEN, latitude=13.0827, longitude=80.2707, precision="second", certainty="reported"):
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


def fs(value):
    value = Fraction(value)
    return f"{value.numerator}/{value.denominator}" if value.denominator != 1 else str(value.numerator)


def up(x):
    return math.nextafter(x, math.inf)


def down(x):
    return math.nextafter(x, -math.inf)


# ------------------------------------------------------------------------------------------------------------- tables


def test_the_tables_equal_the_frozen_tables():
    assert {str(p): {"kind": ta.PLACE_KIND[p], "samarasimha_value": fs(ta.PLACE_VALUE[p])} for p in ta.ASPECT_PLACES} == \
        FREEZE["places"]
    assert sorted(set(range(1, 13)) - set(ta.ASPECT_PLACES)) == FREEZE["no_aspect_places"]
    assert {str(r): (list(map(str, ta.N3_RULES[r])) if r in ta.N3_RULES else None) for r in range(12)} == FREEZE["n3_rules"]
    assert {p: fs(v) for p, v in ta.ORBS.items()} == FREEZE["orbs"]
    assert (fs(ta.PERFECTED_LIMIT), fs(ta.ISARAPHA_LIMIT), fs(ta.STATION_SPEED), fs(ta.RELATIVE_SPEED)) == \
        (FREEZE["perfected_limit"], FREEZE["isarapha_limit"], FREEZE["station_speed"], FREEZE["relative_speed"])
    assert {p: Fraction(v) for p, v in FREEZE["acceleration_bounds"].items()} == ta.ACCELERATION_BOUNDS
    assert {p: Fraction(v) for p, v in FREEZE["speed_departure_bounds"].items()} == ta.SPEED_DEPARTURE_BOUNDS


def test_every_rule_reaches_zero_at_the_end_of_its_band():
    for remainder, (multiplier, divisor, points) in ta.N3_RULES.items():
        assert points - Fraction(multiplier) * 30 / divisor == 0, remainder


# ------------------------------------------------------------------------------------------------------ known answers


@pytest.mark.parametrize("case", FREEZE["known_values"], ids=lambda c: c["label"])
def test_the_frozen_values(case):
    point = ta.aspect_value(Fraction(case["aspecting"]), Fraction(case["aspected"]))
    assert (fs(point.d), point.remainder, fs(point.f), fs(point.value)) == (case["d"], case["r"], case["f"], case["value"])


@pytest.mark.parametrize("case", FREEZE["known_configurations"], ids=lambda c: c["label"])
def test_the_frozen_configurations(case):
    c = ta.configuration(case["a"], Fraction(case["longitude_a"]), Fraction(case["speed_a"]), case["b"],
                         Fraction(case["longitude_b"]), Fraction(case["speed_b"]))
    assert c.value == case["value"]
    assert (None if c.strength is None else fs(c.strength)) == case["strength"]
    assert (None if c.x is None else fs(c.x), None if c.y is None else fs(c.y)) == (case["x"], case["y"])
    assert ta.place(Fraction(case["longitude_a"]), Fraction(case["longitude_b"])) == case["place_a_to_b"]


def test_the_remainder_and_the_place_are_reported_apart():
    # Aspecting at 20 degrees of Aries, aspected at 10 of Gemini: the third place, but a remainder of one sign.
    point = ta.aspect_value(20, 70)
    assert (point.place, point.remainder, point.value, point.remainder_place) == (3, 1, 0, "differs")
    assert (point.kind, point.place_value) == ("secret_friendship", 40)
    point = ta.aspect_value(20, 85)
    assert (point.place, point.remainder, point.value, point.remainder_place) == (3, 2, Fraction(100, 3), "same")


def test_each_band_owns_its_start():
    for k in range(12):
        assert ta.aspect_value(0, 30 * k).remainder == k
        assert ta.aspect_value(0, down(30.0 * k) if k else down(360.0)).remainder == (k - 1) % 12
    assert ta.aspect_value(0, 60).value == 40 and ta.aspect_value(0, down(60.0)).value < Fraction(1, 10**12)


def test_a_value_interval_sees_both_sides_of_a_band_edge():
    v = ta.value_interval(55, 65)
    assert v.remainders == (1, 2) and (v.supremum, v.supremum_attained) == (40, True)
    v = ta.value_interval(61, 62)
    assert (v.infimum, v.infimum_attained, v.supremum) == (Fraction(112, 3), True, Fraction(116, 3))
    v = ta.value_interval(85, 89)
    assert (v.infimum, v.supremum) == (Fraction(4, 3), Fraction(20, 3))
    v = ta.value_interval(85, 90)
    assert v.remainders == (2, 3) and v.supremum == 30 and v.infimum == 0 and not v.infimum_attained is None
    v = ta.value_interval(355, 365)
    assert v.remainders == (0, 11) and v.supremum == 60


# ---------------------------------------------------------------------------------------------- equality and limits


@pytest.mark.parametrize("swifter", ta.PLANETS)
def test_orb_membership_is_inclusive(swifter):
    slower = next(p for p in ta.PLANETS if p != swifter)
    orb = float(ta.ORBS[swifter])
    fast, slow = 20.0, 0.03125

    def label(ls, lt, vs=fast):
        return ta.configuration(swifter, ls, vs, slower, lt, slow).label

    assert label(2.0, 92.0 + orb) == "ITTHASALA_ONGOING"
    assert label(2.0, up(92.0 + orb)) == "ITTHASALA_FUTURE"
    assert label(20.0, 110.0 - orb) == "ISARAPHA"
    assert label(20.0, down(110.0 - orb)) == "NONE"
    assert label(29.0, 31.0 + orb - 2.0) == "ITTHASALA_CROSS_SIGN"
    assert label(29.0, up(31.0 + orb - 2.0)) == "NONE"
    assert ta.o1_class(swifter, 2.0, 92.0 + orb) == "FULL" and ta.o1_class(swifter, 2.0, up(92.0 + orb)) == "MIDDLING"


def test_the_perfected_passing_and_isarapha_limits():
    def label(lt):
        return ta.configuration("Moon", 10.0, 13.0, "Saturn", lt, 0.0625).label

    assert label(10.0) == "ITTHASALA_PERFECTED"
    assert label(10.0 + 1 / 128) == "ITTHASALA_PERFECTED"
    assert label(Fraction(10) + Fraction(1, 120)) == "ITTHASALA_PERFECTED"
    assert label(Fraction(10) + Fraction(1, 120) + Fraction(1, 10**9)) == "ITTHASALA_ONGOING"
    assert label(down(10.0)) == "ITTHASALA_PASSING"
    assert label(up(9.0)) == "ITTHASALA_PASSING"
    assert label(9.0) == "ISARAPHA"


def test_retrograde_and_station_rules():
    assert ta.configuration("Sun", 2.0, -1.0, "Mars", 95.0, 0.5).value == "NONE;Sun"
    assert ta.configuration("Sun", 2.0, -1.0, "Mars", 95.0, 0.5).reasons == ("retrograde swifter behind",)
    assert ta.configuration("Sun", 2.0, 1.0, "Mars", 95.0, -0.5).value == "ITTHASALA_ONGOING;Sun;slower_retrograde"
    assert ta.configuration("Sun", 29.0, -1.0, "Mars", 31.0, 0.5).value == "NONE;Sun"
    assert ta.configuration("Sun", 2.0, 1.0, "Mars", 2.0, 0.5).label == "ITTHASALA_PERFECTED"  # equal longitudes
    assert ta.configuration("Sun", 2.0, -1.0, "Mars", 2.0, 0.5).label == "ITTHASALA_PERFECTED"
    station = ta.configuration("Sun", 2.0, 1.0, "Saturn", 92.0, down(1 / 60))
    assert station.value == "NO_RESULT" and station.reasons == ("station:Saturn",)
    assert ta.configuration("Sun", 2.0, 1.0, "Saturn", 92.0, Fraction(1, 60)).value != "NO_RESULT"
    equal = ta.configuration("Sun", 2.0, 1.0, "Venus", 92.0, -1.0)
    assert equal.value == "NO_RESULT" and equal.reasons == ("equal_speeds",)
    assert ta.configuration("Sun", 2.0, 1.0, "Venus", 92.0, 1 - Fraction(1, 60)).value != "NO_RESULT"
    assert ta.configuration("Sun", 2.0, 1.0, "Venus", 92.0, 1 - Fraction(1, 60) + Fraction(1, 10**9)).value == "NO_RESULT"


def test_swiftness_is_by_absolute_speed():
    c = ta.configuration("Mercury", 2.0, -1.5, "Sun", 95.0, 1.0)
    assert c.swifter == "Mercury" and c.value == "NONE;Mercury"


# ---------------------------------------------------------------------------------------------------------- refusals


@pytest.mark.parametrize("planet", ["Rahu", "sun", None, 1])
def test_a_planet_outside_the_seven_is_refused(planet):
    with pytest.raises(ta.TajikaAspectError, match="unknown planet"):
        ta.o1_class(planet, 0, 0)


@pytest.mark.parametrize("value, message", [(True, "real number"), ("1", "real number"), (math.nan, "finite"),
                                            (math.inf, "finite")])
def test_a_bad_number_is_refused(value, message):
    with pytest.raises(ta.TajikaAspectError, match=message):
        ta.aspect_value(value, 0)
    with pytest.raises(ta.TajikaAspectError, match=message):
        ta.configuration("Sun", 0, value, "Moon", 0, 13)


def test_a_bad_interval_and_a_self_pair_are_refused():
    with pytest.raises(ta.TajikaAspectError, match="width"):
        ta.value_interval(10, 9)
    with pytest.raises(ta.TajikaAspectError, match="width"):
        ta.value_interval(0, 360)
    with pytest.raises(ta.TajikaAspectError, match="two different"):
        ta.configuration("Sun", 0, 1, "Sun", 10, 1)


# ----------------------------------------------------------------------------------------------------- the component


def test_a_component_names_its_base_and_reissues_byte_identical(stores):
    entities, store = stores
    _owner, base = base_of(entities, store)
    stored = store._base_payload(base.identity)
    component = ta.issue_component(store, entities, base.identity)
    assert component.base == base.identity and (component.capability, component.version) == ("TAJIKA_ASPECT_V1", "P3")
    assert store._base_payload(base.identity) == stored
    again = ta.issue_component(store, entities, base.identity)
    assert again == component and ta.component_payload(again) == ta.component_payload(component)
    assert component.identity == hashlib.sha256(ta.component_payload(component).encode()).hexdigest()


def test_the_payload_has_exactly_the_frozen_fields(stores):
    entities, store = stores
    component = ta.issue_component(store, entities, base_of(entities, store)[1].identity)
    payload = json.loads(ta.component_payload(component))
    assert set(payload) == {"type", "base", "capability", "version", "profile", "choices", "states", "values",
                            "configurations", "at_recorded_birth"}
    assert {f.name for f in dataclasses.fields(ta.TajikaAspectComponent)} - {"identity"} == set(payload) - {"type"}


def test_a_component_has_147_outputs_in_order_and_its_values_hold_the_recorded_value(stores):
    entities, store = stores
    _owner, base = base_of(entities, store)
    component = ta.issue_component(store, entities, base.identity)
    pairs = [(a, b) for a in ta.PLANETS for b in ta.PLANETS if a != b]
    expected = [f"{kind}.{a}.{b}" for a, b in pairs for kind in ("place", "remainder", "o1")]
    expected += [f"configuration.{p}.{q}" for i, p in enumerate(ta.PLANETS) for q in ta.PLANETS[i + 1:]]
    assert [s.output for s in component.states] == expected and len(expected) == 147
    positions = {p: (Fraction(lon) % 360, Fraction(v)) for p, lon, v in base.planets}
    for value, (a, b) in zip(component.values, pairs):
        point = ta.aspect_value(positions[a][0], positions[b][0])
        assert (value.aspecting, value.aspected, value.at_recorded) == (a, b, point.value)
        assert value.state == "ENCLOSED" and value.infimum <= point.value <= value.supremum
    recorded = dict(component.at_recorded_birth)
    for c in component.configurations:
        direct = ta.configuration(c.planet_a, *positions[c.planet_a], c.planet_b, *positions[c.planet_b])
        assert c == direct
        assert recorded[f"configuration.{c.planet_a}.{c.planet_b}"] in (None, c.value)
    for state in component.states:
        assert set(state.values) <= set(state.possible)
        if state.state == "STABLE":
            assert len(state.possible) == 1 and recorded[state.output] in (None, state.possible[0])


def test_only_places_can_be_unstable_and_an_hour_birth_has_unknowns(stores):
    entities, store = stores
    _owner, base = base_of(entities, store, 29, when="1962-05-30T16:00:00", latitude=57.5, longitude=-4.2, precision="hour",
                           certainty="documented")
    component = ta.issue_component(store, entities, base.identity)
    assert all(s.state != "UNSTABLE" for s in component.states if not s.output.startswith("place."))
    unknown = [s for s in component.states if s.state == "UNKNOWN"]
    assert unknown and all(len(s.possible) >= 2 or s.reason for s in unknown)


def test_a_lowered_moon_bound_gives_unknown_moon_outputs(stores, monkeypatch):
    entities, store = stores
    _owner, base = base_of(entities, store)
    monkeypatch.setitem(record.RATE_BOUNDS, "Moon", 1.0)
    component = ta.issue_component(store, entities, base.identity)
    # s5.5: every output of the failed planet, its places included, is UNKNOWN, with no value claimed at the recorded birth.
    moon = [s for s in component.states if ".Moon" in s.output]
    assert len(moon) == 42 and all(s.state == "UNKNOWN" and "rate bound" in s.reason and not s.possible for s in moon)
    recorded = dict(component.at_recorded_birth)
    assert all(recorded[s.output] is None for s in moon)
    assert all(v.state == "UNKNOWN" for v in component.values if "Moon" in (v.aspecting, v.aspected))


def test_a_superseded_base_is_refused(stores):
    entities, store = stores
    owner, base = base_of(entities, store)
    entities.append_revision(owner, person(chart("2021-01-29T05:40:00")), "synthetic correction")
    with pytest.raises(ta.TajikaAspectError, match="superseded"):
        ta.issue_component(store, entities, base.identity)


def test_an_unknown_or_malformed_base_and_a_wrong_store_are_refused(stores):
    entities, store = stores
    _owner, base = base_of(entities, store)
    for args in ((store, entities, "0" * 64), (store, entities, "not an identity"), (entities, entities, base.identity),
                 (store, entities, base)):
        with pytest.raises(ta.TajikaAspectError, match="does not verify"):
            ta.issue_component(*args)
    with pytest.raises(ta.TajikaAspectError, match="TajikaAspectComponent"):
        ta.component_payload(base)


# ------------------------------------------------------------------------------------------------------- enclosures


def test_the_enclosure_is_symmetric_and_reaches_both_ends():
    """ADR-0151 s12's lesson: with t* near one end, the enclosure still reaches the far end, in both directions of motion."""

    for speed in (Fraction(-2), Fraction(2)):
        positions = {p: (Fraction(100), speed if p == "Mercury" else Fraction(1)) for p in ta.PLANETS}
        box = ta._Box(positions, Fraction(1, 100), record.RATE_BOUNDS)
        low, high = box.longitude["Mercury"]
        assert (high - 100) == (100 - low) == Fraction(2.6) * Fraction(1, 100) + Fraction(record.ETA)
        v_low, v_high = box.speed["Mercury"]
        assert speed - v_low == v_high - speed == ta.ACCELERATION_BOUNDS["Mercury"] / 100 + \
            2 * ta.SPEED_DEPARTURE_BOUNDS["Mercury"] + Fraction(record.ETA)


def test_a_box_across_a_surface_admits_both_sides():
    positions = {p: (Fraction(10 * i), Fraction(1 + i)) for i, p in enumerate(ta.PLANETS)}
    positions["Sun"], positions["Mars"] = (Fraction(2), Fraction(1)), (Fraction(107), Fraction(1, 2))  # x = 15 = orb
    box = ta._Box(positions, Fraction(1, 100), record.RATE_BOUNDS)
    assert {"ITTHASALA_ONGOING;Sun", "ITTHASALA_FUTURE;Sun"} <= box.configuration("Sun", "Mars")
    positions["Mars"] = (Fraction(107), Fraction(1) - Fraction(1, 60))  # |v| differ by exactly 1/60
    box = ta._Box(positions, Fraction(1, 100), record.RATE_BOUNDS)
    found = box.configuration("Sun", "Mars")
    assert "NO_RESULT" in found and any(v.endswith(";Sun") for v in found)
    narrow = ta._Box(positions, Fraction(0), record.RATE_BOUNDS)
    assert "NO_RESULT" in narrow.configuration("Sun", "Mars")  # ETA alone reaches across the threshold


def test_an_interior_surface_is_seen_where_the_ends_agree():
    positions = {p: (Fraction(10 * i), Fraction(1 + i)) for i, p in enumerate(ta.PLANETS)}
    positions["Moon"], positions["Saturn"] = (Fraction(5), Fraction(13)), (Fraction(95) - Fraction(1, 2), Fraction(1, 16))
    box = ta._Box(positions, Fraction(1, 16), record.RATE_BOUNDS)  # the Moon's radius exceeds 1 degree
    found = box.configuration("Moon", "Saturn")
    assert {"ITTHASALA_PASSING;Moon", "ITTHASALA_PERFECTED;Moon", "ISARAPHA;Moon", "ITTHASALA_ONGOING;Moon"} <= found


@pytest.mark.parametrize("sign, expected", [
    (1, {"NO_RESULT", "ISARAPHA;Venus", "ITTHASALA_ONGOING;Mercury"}),
    (-1, {"NO_RESULT", "ISARAPHA;Venus", "NONE;Mercury"}),
])
def test_a_direction_of_motion_that_cannot_make_the_swifter_is_not_possible(sign, expected):
    # ADR-0155 s7 (the CEO's B1): Mercury's box reaches past Venus's speeds in one direction only. In the other, Mercury's
    # largest magnitude is below Venus's smallest, so Mercury cannot be the swifter there. The set is exact, not a superset.
    positions = {"Mercury": (Fraction(5), sign * Fraction(8, 100)), "Venus": (Fraction(10), sign * Fraction(22, 100))}
    box = ta._Box(positions, Fraction(0), record.RATE_BOUNDS)
    assert box.configuration("Mercury", "Venus") == expected


def test_the_e3_diagram_gives_y_5():
    # W1 printed 267's diagram: Venus 29 Aquarius, Jupiter 4 Pisces (ADR-0155 s7). The frozen E3 (329.5) is a representative.
    c = ta.configuration("Venus", 329, Fraction(5, 4), "Jupiter", 334, Fraction(1, 8))
    assert (c.value, c.x, c.y, c.strength) == ("ITTHASALA_CROSS_SIGN;Venus", None, 5, None)
    assert ta.place(329, 334) == 2


# ---------------------------------------------------------------------------------------------------------- isolation


def test_the_module_imports_only_the_standard_library_and_p1():
    tree = ast.parse((ROOT / "engine" / "varshaphal" / "tajika_aspect.py").read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0
            names.add(node.module)
    engine = {name for name in names if name.split(".")[0] == "engine"}
    assert engine == {"engine.varshaphal", "engine.varshaphal.record"}
    assert all(name.split(".")[0] in sys.stdlib_module_names or name == "__future__" for name in names - engine)


def test_nothing_else_in_engine_imports_the_module():
    # ADR-0156 s7 (Amendment A1): VARSHESH_V1 is the one declared consumer (DP-045 s12.1); every other engine module still fails.
    declared = {"engine/varshaphal/varshesh.py"}
    for path in (ROOT / "engine").rglob("*.py"):
        if "tests" in path.parts or path.name == "tajika_aspect.py" or path.relative_to(ROOT).as_posix() in declared:
            continue
        assert "tajika_aspect" not in path.read_text(encoding="utf-8-sig"), path


def test_the_public_api_is_exactly_the_frozen_one():
    public = {name for name, value in vars(ta).items() if not name.startswith("_") and callable(value)
              and getattr(value, "__module__", None) == ta.__name__}
    assert public == {"TajikaAspectError", "AspectPoint", "ValueInterval", "Configuration", "AspectState", "AspectValue",
                      "TajikaAspectComponent", "place", "aspect_value", "value_interval", "o1_class", "configuration",
                      "issue_component", "component_payload"}
