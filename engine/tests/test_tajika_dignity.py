"""TAJIKA_DIGNITY_V1 (ADR-0151 s10, amended by s12). Synthetic births only. The certifier (scripts/certify_tajika_dignity.py) holds the holdout,
the constructed cases, the negative controls and the witness gates; these tests pin each public function's contract against
the frozen answers (reports/tajika_dignity_v1/freeze.json, exposed, not a holdout) and the component record's refusals."""

import ast
import dataclasses
import json
import math
from fractions import Fraction
from pathlib import Path

import pytest

from engine.evidence.entity import (
    ChartCandidate, DataClass, EntityKind, OriginCertainty, OriginMoment, Person, RecordProvenance, Shape)
from engine.evidence.store import EntityStore
from engine.varshaphal import record
from engine.varshaphal import tajika_dignity as td
from engine.varshaphal.record import VARSHAPHAL_TAJIKA, bind, issue
from engine.varshaphal.store import VarshaphalStore

ROOT = Path(__file__).resolve().parents[2]
FREEZE = json.loads((ROOT / "reports" / "tajika_dignity_v1" / "freeze.json").read_text(encoding="utf-8"))
PROVENANCE = RecordProvenance(source="synthetic test fixture", method="constructed", schema_version="h1-v2")
WHEN = "2021-01-28T05:40:00"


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
    return f"{value.numerator}/{value.denominator}" if value.denominator != 1 else str(value.numerator)


# ------------------------------------------------------------------------------------------------------------- tables


def test_the_tables_equal_the_frozen_tables():
    tables = FREEZE["tables"]
    assert list(td.DOMICILE) == tables["domicile"]
    assert {p: [td.SIGNS[s], d] for p, (s, d) in td.EXALTATION.items()} == tables["exaltation"]
    assert {td.SIGNS[s]: [list(pair) for pair in row] for s, row in enumerate(td.HADDA)} == tables["hadda"]
    assert {td.SIGNS[s]: list(row) for s, row in enumerate(td.DECANS)} == tables["decans"]
    assert {td.SIGNS[s]: td.SIGNS[n] for s, n in enumerate(td.NINTH_PART_START)} == tables["ninth_part_start"]
    assert {p: sorted(q for q in td.PLANETS if q != p and td.relation(p, q) == "friend") for p in td.PLANETS} == \
        tables["friends_F4"]
    assert {k: [fs(v) for v in values] for k, values in td.TWOFOLD.items()} == tables["twofold"]
    assert (td.DIVISOR, td.EXALTATION_DIVISOR) == (tables["divisor"], tables["exaltation_divisor"])
    assert {td.SIGNS[s]: list(pair) for s, pair in enumerate(td.TRIPLICITY_T1)} == tables["triplicity_T1"]


def test_every_hadda_row_spans_its_sign_and_rahu_rules_nothing():
    assert all(sum(extent for _ruler, extent in row) == 30 for row in td.HADDA)
    rulers = {ruler for row in td.HADDA for ruler, _extent in row}
    assert rulers == {"Mars", "Mercury", "Jupiter", "Venus", "Saturn"}
    assert "Rahu" not in td.PLANETS and set(td.F4_GROUPS[0]) | set(td.F4_GROUPS[1]) == set(td.PLANETS)


def test_relations_are_f4_with_no_neutral():
    assert td.relation("Sun", "Sun") == "own"
    assert td.relation("Sun", "Jupiter") == td.relation("Moon", "Mars") == "friend"
    assert td.relation("Mercury", "Saturn") == td.relation("Venus", "Mercury") == "friend"
    assert td.relation("Sun", "Venus") == td.relation("Saturn", "Moon") == "enemy"
    assert {td.relation(p, q) for p in td.PLANETS for q in td.PLANETS} == {"own", "friend", "enemy"}


def test_triplicity_is_t1():
    assert td.triplicity_ruler(0, "day") == "Sun" and td.triplicity_ruler(0, "night") == "Jupiter"
    assert td.triplicity_ruler(4, "day") == "Jupiter" and td.triplicity_ruler(4, "night") == "Sun"
    assert td.triplicity_ruler(11, "day") == td.triplicity_ruler(11, "night") == "Moon"


# ------------------------------------------------------------------------------------------------------- known answers


def point_record(d):
    return {"sign": td.SIGNS[d.sign], "ninth_sign": td.SIGNS[d.ninth_part_sign],
            "components": {k: {"ruler": getattr(d, k), "relation": getattr(d, f"{k}_relation"),
                               "value": fs(getattr(d, f"{k}_value"))} for k in td.DIGNITIES},
            "exaltation_arc": fs(d.exaltation_arc), "exaltation": fs(d.exaltation), "raw": fs(d.raw),
            "vimshopaka": fs(d.vimshopaka)}


@pytest.mark.parametrize("case", FREEZE["g3a_cases"], ids=[c["label"] for c in FREEZE["g3a_cases"]])
def test_the_frozen_known_answers(case):
    source = case["longitude_input"]
    x = float.fromhex(source.split()[1]) if source.startswith("float") else Fraction(case["longitude"])
    got = point_record(td.dignity(case["planet"], x))
    assert got == {k: case[k] for k in got}


def test_mercury_at_its_exaltation_in_virgo_by_hand():
    # Virgo 15: domicile Mercury own 30; hadda Venus (7 to 17) friend 15/2; decan Venus (10 to 20) friend 5; ninth-part
    # 13;20 to 16;40 is the fifth from Capricorn, Taurus, Venus, friend 5/2; arc 180, exaltation 20. Raw 65, vimshopaka 65/4.
    d = td.dignity("Mercury", 165)
    assert (d.domicile, d.hadda, d.decan, td.SIGNS[d.ninth_part_sign], d.ninth_part) == \
        ("Mercury", "Venus", "Venus", "Taurus", "Venus")
    assert (d.exaltation_arc, d.exaltation, d.raw, d.vimshopaka) == (180, 20, 65, Fraction(65, 4))


def test_boundaries_belong_to_the_later_part():
    assert td.dignity("Mars", 6).hadda == "Venus" and td.dignity("Mars", math.nextafter(6.0, 0.0)).hadda == "Jupiter"
    assert td.dignity("Mars", 10).decan == "Sun" and td.dignity("Mars", math.nextafter(10.0, 0.0)).decan == "Mars"
    assert td.dignity("Mars", Fraction(10, 3)).ninth_part_sign == 1
    assert td.dignity("Mars", 30).sign == 1 and td.dignity("Mars", math.nextafter(30.0, 0.0)).sign == 0


def test_the_exaltation_arc_is_folded_at_the_fall():
    assert td.dignity("Sun", 190).exaltation_arc == 0 and td.dignity("Sun", 10).exaltation_arc == 180
    assert td.dignity("Sun", 100).exaltation_arc == td.dignity("Sun", 280).exaltation_arc == 90


# ------------------------------------------------------------------------------------------------------------ suprema


@pytest.mark.parametrize("planet", td.PLANETS)
def test_the_suprema_equal_the_frozen_table(planet):
    value, where, attained = td.supremum(planet)
    frozen = FREEZE["g3b_suprema"][planet]
    assert (fs(value), [[fs(x), k] for x, k in where], attained) == \
        (frozen["supremum"], frozen["where"], frozen["attained"])
    assert value < 20 and (planet != "Mercury" or value <= 18)


def test_a_left_limit_is_not_attained():
    value, where, attained = td.supremum("Mars")
    assert where == ((Fraction(650, 3), "left_limit"),) and not attained
    assert td.dignity("Mars", Fraction(650, 3)).vimshopaka < value
    assert td.dignity("Mars", Fraction(650, 3) - Fraction(1, 10 ** 9)).vimshopaka < value


# ---------------------------------------------------------------------------------------------------------- intervals


def test_an_interval_sees_interior_values_and_left_limits():
    found = td.interval_dignity("Mars", 216, Fraction(650, 3) + 1)
    assert found.ninth_part == ("Mercury:enemy", "Sun:friend")
    assert (found.supremum, found.supremum_attained) == (td.supremum("Mars")[0], False)
    ends = {td.dignity("Mars", 216).vimshopaka, td.dignity("Mars", Fraction(650, 3) + 1).vimshopaka}
    assert found.supremum > max(ends)


def test_an_interval_wraps_past_360():
    found = td.interval_dignity("Venus", 359, 361)
    assert found.domicile == ("Jupiter:enemy", "Mars:enemy")
    assert found.low == 359 and found.high == 361


def test_an_interval_holds_both_ends_and_the_value_at_its_last_surface():
    # No surface inside: both ends decide (found in development: the low end was once dropped).
    low, high = Fraction(284369, 1000), Fraction(284370, 1000)
    found = td.interval_dignity("Sun", low, high)
    ends = sorted([td.dignity("Sun", low).vimshopaka, td.dignity("Sun", high).vimshopaka])
    assert [found.infimum, found.supremum] == ends and found.infimum_attained and found.supremum_attained
    # A surface inside: the value at the last surface (the next piece's left end) is attained, not only its left limit.
    found = td.interval_dignity("Mars", 216, Fraction(650, 3) + Fraction(1, 100))
    assert found.infimum == td.dignity("Mars", Fraction(650, 3)).vimshopaka and found.infimum_attained


def test_a_degenerate_interval_is_its_point():
    found = td.interval_dignity("Sun", 100, 100)
    point = td.dignity("Sun", 100)
    assert found.infimum == found.supremum == point.vimshopaka and found.infimum_attained and found.supremum_attained
    assert found.hadda == (f"{point.hadda}:{point.hadda_relation}",)


# ----------------------------------------------------------------------------------------------------------- refusals


@pytest.mark.parametrize("planet", ["Rahu", "Ketu", "sun", 3, None])
def test_a_planet_outside_the_seven_is_refused(planet):
    with pytest.raises(td.TajikaDignityError, match="the planet must be one of"):
        td.dignity(planet, 10)


@pytest.mark.parametrize("value, message", [
    (True, "real number"), ("10", "real number"), (None, "real number"), (float("nan"), "finite"),
    (float("inf"), "finite"), (360, r"\[0, 360\)"), (-1e-9, r"\[0, 360\)")])
def test_a_bad_longitude_is_refused(value, message):
    with pytest.raises(td.TajikaDignityError, match=message):
        td.dignity("Sun", value)


def test_a_bad_interval_is_refused():
    with pytest.raises(td.TajikaDignityError, match="low <= high"):
        td.interval_dignity("Sun", 10, 9)
    with pytest.raises(td.TajikaDignityError, match="narrower than 360"):
        td.interval_dignity("Sun", 0, 360)
    with pytest.raises(td.TajikaDignityError, match="finite"):
        td.interval_dignity("Sun", 0, float("inf"))


@pytest.mark.parametrize("sign, day_night", [(12, "day"), (-1, "day"), (True, "day"), (0, "Day"), (0, None)])
def test_a_bad_triplicity_query_is_refused(sign, day_night):
    with pytest.raises(td.TajikaDignityError):
        td.triplicity_ruler(sign, day_night)


# --------------------------------------------------------------------------------------------------- component record


def test_a_component_names_its_base_and_reissues_byte_identical(stores):
    entities, store = stores
    _owner, base = base_of(entities, store)
    stored = store._base_payload(base.identity)
    component = td.issue_component(store, entities, base.identity)
    assert component.base == base.identity and (component.capability, component.version) == ("TAJIKA_DIGNITY_V1", "P2")
    assert store._base_payload(base.identity) == stored
    again = td.issue_component(store, entities, base.identity)
    assert again == component and td.component_payload(again) == td.component_payload(component)
    import hashlib
    assert component.identity == hashlib.sha256(td.component_payload(component).encode()).hexdigest()


def test_the_payload_has_exactly_the_frozen_fields(stores):
    entities, store = stores
    component = td.issue_component(store, entities, base_of(entities, store)[1].identity)
    payload = json.loads(td.component_payload(component))
    assert set(payload) == {"type"} | {f.name for f in dataclasses.fields(td.TajikaDignityComponent)} - {"identity"}
    assert dict(component.choices) == {"friendship": "F4", "triplicity": "T1", "strength_scheme": "twofold", "divisor": "4",
                                       "exaltation_divisor": "9", "ownership": "[start, end)"}


def test_a_second_birth_gives_29_outputs_and_seven_enclosures(stores):
    entities, store = stores
    _owner, base = base_of(entities, store)
    component = td.issue_component(store, entities, base.identity)
    outputs = [f"{d}.{p}" for p in td.PLANETS for d in td.DIGNITIES] + ["triplicity.varsha_lagna"]
    assert [s.output for s in component.states] == outputs
    assert all(s.state == "STABLE" and s.values == s.possible and len(s.values) == 1 for s in component.states)
    assert [s.planet for s in component.strengths] == list(td.PLANETS)
    for strength, (planet, longitude, _speed) in zip(component.strengths, base.planets):
        exact = td.dignity(planet, Fraction(longitude) % 360).vimshopaka
        assert strength.state == "ENCLOSED"
        assert Fraction(strength.infimum) <= exact <= Fraction(strength.supremum)
        assert strength.at_recorded_longitude == fs(exact)
    recorded = dict(component.at_recorded_birth)
    for planet, longitude, _speed in base.planets:
        point = td.dignity(planet, Fraction(longitude) % 360)
        assert recorded[f"hadda.{planet}"] == f"{point.hadda}:{point.hadda_relation}"


def test_sub_sign_outputs_are_never_unstable(stores):
    entities, store = stores
    _owner, base = base_of(entities, store, 29, when="1962-05-30T16:00:00", latitude=57.5, longitude=-4.2, precision="hour",
                           certainty="documented")
    component = td.issue_component(store, entities, base.identity)
    for state in component.states:
        if state.output.split(".")[0] in ("hadda", "decan", "ninth_part"):
            assert state.state in ("STABLE", "UNKNOWN")
            assert state.state != "UNKNOWN" or len(state.possible) >= 2 or state.reason
    lagna = next(s for s in base.states if s.output == "varsha_lagna")
    triplicity = component.states[-1]
    assert lagna.state == "UNSTABLE" and triplicity.state in ("STABLE", "UNSTABLE")
    assert set(triplicity.values) <= set(triplicity.possible)


def test_a_lowered_moon_bound_gives_unknown_moon_outputs(stores, monkeypatch):
    entities, store = stores
    _owner, base = base_of(entities, store)
    monkeypatch.setitem(record.RATE_BOUNDS, "Moon", 1.0)
    component = td.issue_component(store, entities, base.identity)
    moon = [s for s in component.states if s.output.endswith(".Moon") and not s.output.startswith("domicile")]
    assert all(s.state == "UNKNOWN" and "rate bound" in s.reason for s in moon)
    assert next(s for s in component.strengths if s.planet == "Moon").state == "UNKNOWN"


def test_a_superseded_base_is_refused(stores):
    entities, store = stores
    owner, base = base_of(entities, store)
    entities.append_revision(owner, person(chart("2021-01-29T05:40:00")), "synthetic correction")
    with pytest.raises(td.TajikaDignityError, match="superseded"):
        td.issue_component(store, entities, base.identity)


def test_an_unknown_or_malformed_base_and_a_wrong_store_are_refused(stores):
    entities, store = stores
    _owner, base = base_of(entities, store)
    with pytest.raises(td.TajikaDignityError, match="does not verify"):
        td.issue_component(store, entities, "0" * 64)
    with pytest.raises(td.TajikaDignityError, match="does not verify"):
        td.issue_component(store, entities, "not an identity")
    with pytest.raises(td.TajikaDignityError, match="does not verify"):
        td.issue_component(entities, entities, base.identity)
    with pytest.raises(td.TajikaDignityError, match="does not verify"):
        td.issue_component(store, entities, base)
    with pytest.raises(td.TajikaDignityError, match="TajikaDignityComponent"):
        td.component_payload(base)


# ------------------------------------------------------------------------------------------------------------ isolation


def test_the_module_imports_only_the_standard_library_and_p1():
    tree = ast.parse((ROOT / "engine" / "varshaphal" / "tajika_dignity.py").read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0
            names.add(node.module)
    engine = {name for name in names if name.split(".")[0] == "engine"}
    assert engine == {"engine.varshaphal", "engine.varshaphal.record"}
    import sys
    assert all(name.split(".")[0] in sys.stdlib_module_names or name == "__future__" for name in names - engine)


def test_nothing_else_in_engine_imports_the_module():
    # ADR-0156 s7 (Amendment A1): VARSHESH_V1 is the one declared consumer (DP-045 s12.1); every other engine module still fails.
    declared = {"engine/varshaphal/varshesh.py"}
    for path in (ROOT / "engine").rglob("*.py"):
        if "tests" in path.parts or path.name == "tajika_dignity.py" or path.relative_to(ROOT).as_posix() in declared:
            continue
        assert "tajika_dignity" not in path.read_text(encoding="utf-8-sig"), path


# ------------------------------------------------------------------------------------- ADR-0151 s12 (A1): B1 and B2

class _Sign:
    """A base `sign.<planet>` state that is proved (as P1 gives it), for the enclosure tests."""

    def __init__(self, sign):
        self.state, self.values, self.possible, self.reason = "STABLE", (sign,), (sign,), ""


class _Base:
    def __init__(self, t_star, low, high, sign):
        self.return_julian_day, self.return_interval = t_star, (low, high)
        self.at_recorded_birth = (("sign.Mercury", sign),)


def _outputs(longitude, speed, before, after, t_star=0.0):
    sign = int(longitude // 30) % 12
    base = _Base(t_star, t_star - before, t_star + after, sign)
    states, strength, _labels = td._planet_outputs("Mercury", base, {"sign.Mercury": _Sign(sign)}, longitude, speed)
    return {s.output.split(".")[0]: s for s in states}, strength


def _radius(before, after):
    return Fraction(2.6) * max(Fraction(before), Fraction(after)) + Fraction(1e-6)


def test_the_ceo_counterexample_is_enclosed():
    """PR #80 comment 7459282242: Mercury L=5.99, speed -2, t*-r0=0.01, r1-t*=0.001. L(t)=5.99-2t reaches 6.01 at r0, in
    Venus's hadda; s10.6's enclosure [5.963999, 5.992601] reported only Jupiter:enemy, STABLE."""

    states, strength = _outputs(5.99, -2.0, 0.01, 0.001)
    radius = Fraction(2.6) * (Fraction(0.0) - Fraction(-0.01)) + Fraction(1e-6)
    assert (Fraction(strength.enclosure_low), Fraction(strength.enclosure_high)) == (Fraction(5.99) - radius,
                                                                                    Fraction(5.99) + radius)
    assert Fraction(strength.enclosure_high) > Fraction(601, 100)
    assert states["hadda"].state == "UNKNOWN" and set(states["hadda"].possible) == {"Jupiter:enemy", "Venus:friend"}
    assert states["hadda"].values == ("Jupiter:enemy",)
    assert Fraction(strength.supremum) >= td.dignity("Mercury", Fraction(601, 100)).vimshopaka
    old_high = Fraction(5.99) + Fraction(2.6) * (Fraction(0.001) - Fraction(0.0)) + Fraction(1e-6)
    assert td.interval_dignity("Mercury", Fraction(5.99) - radius, old_high).hadda == ("Jupiter:enemy",)


@pytest.mark.parametrize("speed", [-2.0, 2.0, 0.0])
def test_the_enclosure_is_symmetric_and_ignores_direction(speed):
    before, after = Fraction(1, 128), Fraction(1, 1024)
    _states, one = _outputs(5.99, speed, before, after)
    _states, other = _outputs(5.99, speed, after, before)
    expected = (Fraction(5.99) - _radius(before, after), Fraction(5.99) + _radius(before, after))
    for strength in (one, other):
        assert (Fraction(strength.enclosure_low), Fraction(strength.enclosure_high)) == expected


@pytest.mark.parametrize("longitude, speed, before, after", [
    (5.99, -2.0, 1 / 128, 1 / 1024), (30.01, -2.0, 1 / 1024, 1 / 128), (6.01, 2.0, 1 / 128, 1 / 1024),
    (5.99, 2.0, 1 / 1024, 1 / 128), (0.01, -2.0, 1 / 1024, 1 / 128), (359.99, -2.0, 1 / 128, 1 / 1024)])
def test_every_admissible_extreme_lies_in_the_enclosure_and_its_values_are_possible(longitude, speed, before, after):
    states, strength = _outputs(longitude, speed, before, after)
    low, high = Fraction(strength.enclosure_low), Fraction(strength.enclosure_high)
    L, B = Fraction(longitude), Fraction(2.6)
    ends = [L - B * Fraction(before), L + B * Fraction(before), L - B * Fraction(after), L + B * Fraction(after),
            L - Fraction(speed) * Fraction(before), L + Fraction(speed) * Fraction(after)]
    assert all(low <= x <= high for x in ends)
    hull = td.interval_dignity("Mercury", min(ends), max(ends))
    for name in ("hadda", "decan", "ninth_part"):
        assert set(getattr(hull, name)) <= set(states[name].possible)
        assert len(states[name].possible) >= 2 or states[name].state == "STABLE"
    assert Fraction(strength.infimum) <= hull.infimum and hull.supremum <= Fraction(strength.supremum)


def test_both_wraps_reach_across_zero():
    below, strength = _outputs(0.01, -2.0, 1 / 1024, 1 / 128)
    assert Fraction(strength.enclosure_low) < 0 and "Saturn:friend" in below["hadda"].possible
    above, strength = _outputs(359.99, -2.0, 1 / 128, 1 / 1024)
    assert Fraction(strength.enclosure_high) > 360 and "Jupiter:enemy" in above["hadda"].possible


def test_the_strength_flags_and_ends_are_named_for_the_enclosure():
    names = [f.name for f in dataclasses.fields(td.PlanetStrength)]
    assert names == ["planet", "state", "enclosure_low", "enclosure_high", "infimum", "infimum_attained_in_enclosure",
                     "supremum", "supremum_attained_in_enclosure", "at_recorded_longitude", "reason", "source_selection"]


SOURCE_SHA256 = "b231b5df34bf0137b2121240f8c6176e89f6945b26aca992b44e4a9b0aca2e89"


def test_the_source_selection_is_the_frozen_value():
    import hashlib
    canonical = json.dumps([list(pair) for pair in td.SOURCE_SELECTION], sort_keys=True, separators=(",", ":"),
                           ensure_ascii=True)
    assert hashlib.sha256(canonical.encode()).hexdigest() == SOURCE_SHA256
    assert dict(td.SOURCE_SELECTION)["source_selection_confidence"] == "low"


def test_every_friendship_dependent_output_carries_the_source_selection(stores):
    assert td.dignity("Mercury", 5).source_selection == td.SOURCE_SELECTION
    assert td.interval_dignity("Mercury", 5, 7).source_selection == td.SOURCE_SELECTION
    entities, store = stores
    component = td.issue_component(store, entities, base_of(entities, store)[1].identity)
    assert component.source_selection == td.SOURCE_SELECTION
    assert all(s.source_selection == td.SOURCE_SELECTION for s in component.states[:-1])
    assert component.states[-1].output == "triplicity.varsha_lagna" and component.states[-1].source_selection is None
    assert all(s.source_selection == td.SOURCE_SELECTION for s in component.strengths)
    payload = json.loads(td.component_payload(component))
    serialized = [list(pair) for pair in td.SOURCE_SELECTION]
    assert payload["source_selection"] == serialized
    assert [s["source_selection"] for s in payload["states"]] == [serialized] * 28 + [None]
    assert all(s["source_selection"] == serialized for s in payload["strengths"])


def test_the_primitives_name_the_source_selection():
    assert "SOURCE_SELECTION" in td.relation.__doc__ and "SOURCE_SELECTION" in td.supremum.__doc__
    assert "SOURCE_SELECTION" not in td.triplicity_ruler.__doc__
