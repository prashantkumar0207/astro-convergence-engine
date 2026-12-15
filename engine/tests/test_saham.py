"""SAHAM_V1 (ADR-0159 s9): the frozen table, the add-one rule with R-b, the known answers, scope rejection, the enclosures and the
component.

Synthetic positions and births only. The holdout is not read here.
"""

import ast
import hashlib
import json
import random
from fractions import Fraction
from pathlib import Path

import pytest

from engine.evidence.entity import (
    ChartCandidate, DataClass, EntityKind, OriginCertainty, OriginMoment, Person, RecordProvenance, Shape)
from engine.evidence.store import EntityStore
from engine.varshaphal import record
from engine.varshaphal import saham as sh
from engine.varshaphal.record import VARSHAPHAL_TAJIKA, bind, issue
from engine.varshaphal.store import VarshaphalStore

ROOT = Path(__file__).resolve().parents[2]
FREEZE = json.loads((ROOT / "reports" / "saham_v1" / "freeze.json").read_text(encoding="utf-8"))
PROVENANCE = RecordProvenance(source="synthetic test fixture", method="constructed", schema_version="h1-v2")
F = Fraction


def chart(when="2021-01-28T05:40:00", latitude=13.0827, longitude=80.2707, precision="second", certainty="reported"):
    return ChartCandidate(label="natal", origin=OriginMoment(local_datetime=when, timezone="UTC",
                                                          timezone_source="synthetic fixture", latitude=latitude,
                                                          longitude=longitude, precision=precision),
                          origin_certainty=OriginCertainty(certainty), provenance=PROVENANCE)


def person(*charts):
    return Person(kind=EntityKind.PERSON, shape=Shape.ORIGIN, charts=charts, applicable_domains=("synthetic",),
                  applicable_systems=("parashari",), provenance=PROVENANCE, data_class=DataClass.SYNTHETIC)


def base_of(entities, store, years=30, **origin):
    owner = entities.persist(person(chart(**origin)))
    binding = bind(store, entities, owner, 1, "natal")
    return owner, issue(store, entities, binding.identity, years, VARSHAPHAL_TAJIKA)


@pytest.fixture(scope="module")
def issued(tmp_path_factory):
    folder = tmp_path_factory.mktemp("saham")
    entities, store = EntityStore(folder / "h0.sqlite"), VarshaphalStore(folder / "varshaphal.sqlite")
    _owner, base = base_of(entities, store)
    component = sh.issue_component(store, entities, base.identity)
    yield entities, store, base, component
    store.close()
    entities.close()


def positions(seed):
    rng = random.Random(seed)
    return {name: F(rng.random() * 360.0) for name in sh.INPUTS}


# ---------------------------------------------------------------------------------------------------- the table (S1)


def test_the_table_is_the_frozen_one():
    table = FREEZE["formulas"]
    assert tuple(FREEZE["in_scope"]) == sh.SAHAMS and len(sh.SAHAMS) == 45
    assert tuple(sorted(sh.EXCLUDED)) == (25, 26, 27, 34, 50)
    for number in range(1, 51):
        row = table[str(number)]
        assert row["excluded"] == (number in sh.EXCLUDED)
        if number in sh.FORMULAS:
            assert sh.FORMULAS[number] == (tuple(row["day"]), tuple(row["night"]))
            assert sh.NAMES[number] == row["name"]
        if "exception" in row:
            assert sh.EXCEPTIONS[number] == (row["exception"]["if_lagna_lord"], tuple(row["exception"]["formula"]))
    assert set(sh.EXCEPTIONS) == {int(n) for n, row in table.items() if "exception" in row}
    assert {k: str(v) for k, v in sh.FIXED_POINTS.items()} == FREEZE["fixed_points"]
    assert list(sh.LORDS) == FREEZE["sign_lords"]


def test_the_lords_and_exaltations_equal_the_certified_p2_tables():
    import importlib
    certified = importlib.import_module("engine.varshaphal." + "tajika_" + "dignity")
    assert tuple(certified.DOMICILE) == sh.LORDS
    assert sh.FIXED_POINTS["Aries10"] == 30 * certified.EXALTATION["Sun"][0] + certified.EXALTATION["Sun"][1]
    assert sh.FIXED_POINTS["Taurus3"] == 30 * certified.EXALTATION["Moon"][0] + certified.EXALTATION["Moon"][1]


def test_saham_44_is_r_a_and_24_is_the_sanskrit():
    assert sh.formula(44, "day", 0, 0, 0) == ("Sun", "Jupiter", "Lagna")
    assert sh.formula(44, "night", 0, 0, 0) == ("Jupiter", "Sun", "Lagna")
    assert sh.formula(24, "night", 0, 0, 0) == ("Mercury", "Moon", "Lagna")


def test_exceptions_and_lords():
    for lagna in range(12):
        lord = sh.LORDS[lagna]
        for night in ("day", "night"):
            eight, nineteen = sh.formula(8, night, lagna, 0, 0), sh.formula(19, night, lagna, 0, 0)
            assert eight == (("Jupiter", "Mars", "Lagna") if lord == "Mars" else
                             (("Mars", lord, "Lagna") if night == "day" else (lord, "Mars", "Lagna")))
            assert nineteen == (("Sun", "Moon", "Lagna") if lord == "Moon" else
                                (("Moon", lord, "Lagna") if night == "day" else (lord, "Moon", "Lagna")))
    assert sh.formula(31, "day", 0, 4, 0) == ("Saturn", "Sun", "Sun")
    assert sh.formula(31, "night", 0, 0, 9) == ("Saturn", "Moon", "Saturn")


# --------------------------------------------------------------------------------------------- the rule (S2, S3, S4)


@pytest.mark.parametrize("case", FREEZE["known_answers"], ids=lambda c: c["id"])
def test_known_answers(case):
    got = sh.saham(1, {k: F(v) for k, v in case["positions"].items()}, case["day_night"])
    assert got.values == (F(case["expected"]),) and got.flags == ()


@pytest.mark.parametrize("case", FREEZE["boundary_cases"], ids=lambda c: c["id"])
def test_boundary_cases(case):
    got = sh.saham_value(float.fromhex(case["minuend"]), float.fromhex(case["subtrahend"]), float.fromhex(case["addend"]),
                         case["structural"])
    assert [str(v) for v in got.values] == case["values"] and list(got.flags) == case["flags"]


def test_structural_sahams_through_evaluate():
    pos = positions(7)
    for night in ("day", "night"):
        values = {v.number: v for v in sh.evaluate(pos, night)}
        fortune = values[1].values[0]
        assert values[18].flags == () and values[18].values == (((pos["Lagna"] - pos["Moon"] + pos["Lagna"]) % 360),)
        expected_45 = fortune if night == "day" else (2 * pos["Mercury"] - fortune) % 360
        assert values[45].values == (expected_45,) and "ENDPOINT" not in values[45].flags
    leo_sun = dict(pos, Sun=F(125))
    assert sh.saham(31, leo_sun, "day").formula == ("Saturn", "Sun", "Sun")
    assert sh.saham(31, leo_sun, "day").values == ((leo_sun["Saturn"] - 125 + 125) % 360,)
    capricorn_moon = dict(pos, Moon=F(275))
    assert sh.saham(31, capricorn_moon, "night").formula == ("Saturn", "Moon", "Saturn")


def test_day_and_night_exchange():
    for number in sh.SAHAMS:
        day, night = sh.FORMULAS[number]
        assert night in (day, (day[1], day[0], day[2])) or number in (10, 31, 46)
    assert sh.FORMULAS[10][1] == ("Jupiter", "Sun", "Moon")
    assert sh.FORMULAS[31][1] == ("Saturn", "Moon", "LordOfMoonSign")
    assert sh.FORMULAS[46][1] == ("Taurus3", "Moon", "Lagna")
    assert sh.DAY_NIGHT_FREE == (9, 14, 18, 23, 28, 30, 32, 35, 40, 49)


def test_values_are_reduced_and_exact():
    for seed in range(50):
        for v in sh.evaluate(positions(seed), "night" if seed % 2 else "day"):
            assert v.values and all(type(x) is Fraction and 0 <= x < 360 for x in v.values)


# --------------------------------------------------------------------------------------------- scope rejection (S5)


@pytest.mark.parametrize("number", [25, 26, 27, 34, 50])
def test_excluded_sahams_are_refused(number):
    for call in (lambda: sh.formula(number, "day", 0, 0, 0), lambda: sh.saham(number, positions(1), "day")):
        with pytest.raises(sh.SahamError, match="D11") as info:
            call()
        assert "house position" in str(info.value)


@pytest.mark.parametrize("number", [0, 51, -1, True, 8.0, "8", None])
def test_other_numbers_are_refused_differently(number):
    with pytest.raises(sh.SahamError) as info:
        sh.formula(number, "day", 0, 0, 0)
    assert "D11" not in str(info.value)


def test_inputs_are_refused():
    with pytest.raises(sh.SahamError):
        sh.saham(1, positions(1), "noon")
    with pytest.raises(sh.SahamError):
        sh.evaluate({**positions(1), "Sun": float("nan")}, "day")
    with pytest.raises(sh.SahamError):
        sh.evaluate({**positions(1), "Sun": True}, "day")
    with pytest.raises(sh.SahamError):
        sh.evaluate({k: v for k, v in positions(1).items() if k != "Venus"}, "day")
    with pytest.raises(sh.SahamError):
        sh.formula(1, "day", 12, 0, 0)
    with pytest.raises(sh.SahamError):
        sh.saham_value(1, 2, 3, structural=1)
    with pytest.raises(sh.SahamError):
        sh.enclose(positions(1), {k: F(-1) for k in sh.INPUTS}, {"day"}, {0}, {0}, {0})


# ------------------------------------------------------------------------------------------------- enclosures (S6)


def test_zero_radii_give_the_point_values():
    pos = positions(3)
    zero = {k: F(0) for k in sh.INPUTS}
    signs = {body: {int(pos[body] // 30)} for body in ("Lagna", "Sun", "Moon")}
    states = sh.enclose(pos, zero, {"day"}, signs["Lagna"], signs["Sun"], signs["Moon"])
    points = {v.number: v for v in sh.evaluate(pos, "day")}
    for s in states:
        assert s.state == "STABLE" and s.branches[0].radius == 0
        assert s.branches[0].center in points[s.number].values


def test_a_straddling_lagna_keeps_both_branches():
    pos = positions(4)
    pos["Lagna"] = pos["Moon"]
    radii = {k: F(1, 100) for k in sh.INPUTS}
    signs = {body: {int(pos[body] // 30)} for body in ("Lagna", "Sun", "Moon")}
    fortune = sh.enclose(pos, radii, {"day"}, signs["Lagna"], signs["Sun"], signs["Moon"])[0]
    assert fortune.state == "BRANCHED" and fortune.surfaces == ("add_one",)
    assert {b.add_one for b in fortune.branches} == {False, True}


def test_both_day_and_night_branch_every_dependent_saham():
    pos = positions(5)
    radii = {k: F(1, 10**6) for k in sh.INPUTS}
    signs = {body: {int(pos[body] // 30)} for body in ("Lagna", "Sun", "Moon")}
    for s in sh.enclose(pos, radii, {"day", "night"}, signs["Lagna"], signs["Sun"], signs["Moon"]):
        if s.number in sh.DAY_NIGHT_FREE:
            assert "day_night" not in s.surfaces and s.branches[0].day_night == ("day", "night")
        elif s.state != "UNKNOWN":
            labels = {d for b in s.branches for d in b.day_night}
            assert labels == {"day", "night"} and "day_night" in s.surfaces


def test_a_circle_wide_enclosure_is_unknown():
    pos = positions(6)
    radii = {k: F(100) for k in sh.INPUTS}
    states = sh.enclose(pos, radii, {"day"}, set(range(12)), set(range(12)), set(range(12)))
    assert all(s.state == "UNKNOWN" and s.reason and not s.branches for s in states)


def test_an_empty_category_is_unknown_with_a_reason():
    pos = positions(8)
    radii = {k: F(0) for k in sh.INPUTS}
    states = {s.number: s for s in sh.enclose(pos, radii, set(), {0}, {0}, {0})}
    assert states[1].state == "UNKNOWN" and states[1].reason
    assert states[9].state == "STABLE"


# ------------------------------------------------------------------------------------------------ component (S7)


def test_component_names_its_base_and_reissues_identically(issued):
    entities, store, base, component = issued
    assert component.base == base.identity and component.capability == "SAHAM_V1" and component.version == "P6"
    assert component.identity == hashlib.sha256(sh.component_payload(component).encode("utf-8")).hexdigest()
    again = sh.issue_component(store, entities, base.identity)
    assert again == component and sh.component_payload(again) == sh.component_payload(component)
    assert [s.number for s in component.states] == list(sh.SAHAMS)
    assert [v.number for v in component.at_recorded_birth] == list(sh.SAHAMS)
    assert component.excluded == (25, 26, 27, 34, 50)
    assert {name for name, _r in component.radii} == set(sh.INPUTS)


def test_recorded_values_are_the_rule_at_the_stored_positions(issued):
    _entities, _store, base, component = issued
    pos = {planet: F(longitude) for planet, longitude, _speed in base.planets}
    pos["Lagna"] = F(base.varsha_lagna)
    night = dict(base.at_recorded_birth)["day_night"]
    expected = {v.number: v for v in sh.evaluate(pos, night)}
    for v in component.at_recorded_birth:
        assert v.values == expected[v.number].values and v.formula == expected[v.number].formula


def test_second_precision_is_almost_all_stable(issued):
    _entities, _store, _base, component = issued
    assert sum(s.state == "STABLE" for s in component.states) >= 40


def test_refusals(issued, tmp_path):
    entities, store, base, _component = issued
    with pytest.raises(sh.SahamError, match="does not verify"):
        sh.issue_component(store, entities, "0" * 64)
    with pytest.raises(sh.SahamError, match="does not verify"):
        sh.issue_component(store, entities, base)
    with pytest.raises(sh.SahamError, match="does not verify"):
        sh.issue_component(store, entities, "not an identity")
    with pytest.raises(sh.SahamError, match="does not verify"):
        sh.issue_component(entities, entities, base.identity)
    with pytest.raises(sh.SahamError):
        sh.component_payload(base)


def test_superseded_base_is_refused(tmp_path):
    entities, store = EntityStore(tmp_path / "h0.sqlite"), VarshaphalStore(tmp_path / "varshaphal.sqlite")
    try:
        owner, base = base_of(entities, store)
        entities.append_revision(owner, person(chart("2021-01-29T05:40:00")), "synthetic correction")
        with pytest.raises(sh.SahamError, match="superseded"):
            sh.issue_component(store, entities, base.identity)
    finally:
        store.close()
        entities.close()


# -------------------------------------------------------------------------------------------------- isolation (S8)


def test_isolation():
    text = (ROOT / "engine" / "varshaphal" / "saham.py").read_text(encoding="utf-8")
    names = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add(node.module)
    engine = {name for name in names if name and name.startswith("engine")}
    assert engine == {"engine.varshaphal", "engine.varshaphal.record"}
    for word in ("tajika_" + "dignity", "tajika_" + "aspect", "varsh" + "esh", "mudda_" + "dasha", ".houses", "cusp"):
        assert word not in text
    for path in (ROOT / "engine").rglob("*.py"):
        if "tests" in path.parts or path.name == "saham.py":
            continue
        assert "varshaphal.saham" not in path.read_text(encoding="utf-8-sig")
        assert "import saham" not in path.read_text(encoding="utf-8-sig")
    assert record.PLANETS == sh.PLANETS
