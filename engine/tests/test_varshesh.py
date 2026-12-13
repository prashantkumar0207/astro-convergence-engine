"""VARSHESH_V1 (ADR-0156 s5). Synthetic values and births only. The certifier (scripts/certify_varshesh.py) holds the holdout, the
constructed cases, the negative controls and the mutation audit; these tests pin each public function's contract against the frozen
answers (reports/varshesh_v1/freeze.json, exposed, not a holdout) and the component record's lineage and refusals."""

import ast
import dataclasses
import hashlib
import json
import random
import sys
from fractions import Fraction
from pathlib import Path

import pytest

from engine.evidence.entity import (
    ChartCandidate, DataClass, EntityKind, OriginCertainty, OriginMoment, Person, RecordProvenance, Shape)
from engine.evidence.store import EntityStore
from engine.varshaphal import record, tajika_aspect, tajika_dignity
from engine.varshaphal import varshesh as vs
from engine.varshaphal.record import VARSHAPHAL_TAJIKA, bind, issue
from engine.varshaphal.store import VarshaphalStore

ROOT = Path(__file__).resolve().parents[2]
FREEZE = json.loads((ROOT / "reports" / "varshesh_v1" / "freeze.json").read_text(encoding="utf-8"))
PROVENANCE = RecordProvenance(source="synthetic test fixture", method="constructed", schema_version="h1-v2")
FORBIDDEN = ("death", "mrityu", "marana")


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


def exact(mapping):
    return {k: Fraction(v) for k, v in mapping.items()}


def point(mapping):
    return {k: (Fraction(v), Fraction(v)) for k, v in mapping.items()}


# ------------------------------------------------------------------------------------------------------------ the chain


@pytest.mark.parametrize("case", FREEZE["chain_cases"], ids=lambda c: c["case"])
def test_the_frozen_chain_cases(case):
    chosen = vs.choose(case["roles"], exact(case["strengths"]), case["aspects"], exact(case["values"]))
    assert chosen.value == case["expected"]
    assert vs.possible_values(case["roles"], point(case["strengths"]), case["aspects"], point(case["values"])) == {chosen.value}


def test_every_row_of_the_chain_is_reached_by_the_frozen_cases():
    steps = {vs.choose(c["roles"], exact(c["strengths"]), c["aspects"], exact(c["values"])).step for c in FREEZE["chain_cases"]}
    assert steps == set(vs.STEPS) | {vs.NO_UNIQUE_RESULT}


def test_k3_takes_its_aspects_and_values_from_the_positions():
    case = next(c for c in FREEZE["chain_cases"] if c["case"] == "K3")
    lagna = Fraction(case["positions"]["varsha_lagna"])
    for planet, flag in case["aspects"].items():
        longitude = Fraction(case["positions"][planet])
        assert (tajika_aspect.place(longitude, lagna) in tajika_aspect.ASPECT_PLACES) == flag
        if flag:
            assert tajika_aspect.aspect_value(longitude, lagna).value == Fraction(case["values"][planet])


@pytest.mark.parametrize("case", FREEZE["candidate_cases"], ids=lambda c: c["case"])
def test_the_frozen_candidate_cases(case):
    found = vs.candidates(*case["inputs"])
    assert [role for role, _p in found] == list(vs.ROLES) and [p for _r, p in found] == case["expected"]


def test_the_weak_limit_is_inclusive_at_exactly_5():
    roles = dict(zip(vs.ROLES, ("Sun", "Moon", "Saturn", "Venus", "Mercury")))
    flags = {p: p == "Moon" for p in roles.values()}
    strengths = {"Sun": 4, "Moon": 5, "Saturn": 3, "Venus": 4, "Mercury": 2}
    assert vs.choose(roles, strengths, flags, {"Moon": 1}).value == "ALL_WEAK_MUNTHA_LORD;Saturn"
    strengths["Moon"] = 5 + Fraction(1, 2 ** 40)
    assert vs.choose(roles, strengths, flags, {"Moon": 1}).value == "STRONGEST_ASPECTING;Moon"


def test_step_3_gives_the_muntha_lord_even_when_it_is_not_tied():
    case = next(c for c in FREEZE["chain_cases"] if c["case"] == "K4")
    chosen = vs.choose(case["roles"], exact(case["strengths"]), case["aspects"], exact(case["values"]))
    assert chosen.planet == case["roles"]["muntha_lord"] and chosen.planet not in ("Mars", "Jupiter")


def test_the_findings_record_every_step_tried_in_order():
    case = next(c for c in FREEZE["chain_cases"] if c["case"] == "K7")
    chosen = vs.choose(case["roles"], exact(case["strengths"]), case["aspects"], exact(case["values"]))
    assert [label for label, _text in chosen.findings] == ["W", "aspect", "L1.4", "P4-T"]
    case = next(c for c in FREEZE["chain_cases"] if c["case"] == "K4")
    chosen = vs.choose(case["roles"], exact(case["strengths"]), case["aspects"], exact(case["values"]))
    assert [label for label, _text in chosen.findings] == ["W", "aspect", "L1.1", "L1.2", "L1.3"]


def test_a_planet_in_several_roles_is_one_candidate():
    roles = dict(zip(vs.ROLES, ("Jupiter", "Jupiter", "Saturn", "Sun", "Jupiter")))
    chosen = vs.choose(roles, {"Jupiter": 9, "Saturn": 8, "Sun": 7}, {"Jupiter": True, "Saturn": True, "Sun": False},
                       {"Jupiter": 10, "Saturn": 40})
    assert chosen.candidates == (("Jupiter", ("natal_lagna_lord", "varsha_lagna_lord", "day_night_lord")),
                                 ("Saturn", ("muntha_lord",)), ("Sun", ("triplicity_lord",)))
    assert chosen.value == "STRONGEST_ASPECTING;Jupiter"


def test_the_vocabulary_is_closed_and_never_names_death():
    assert len(vs.VALUES) == 43 and len(set(vs.VALUES)) == 43
    assert vs.OUTPUTS == tuple(f"candidate.{r}" for r in vs.ROLES) + ("year_lord",)
    tree = ast.parse((ROOT / "engine" / "varshaphal" / "varshesh.py").read_text(encoding="utf-8"))
    constants = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    assert not any(word in text.lower() for text in constants for word in FORBIDDEN)


def test_possible_values_contains_every_sampled_point():
    rng = random.Random(156)
    grid = [Fraction(k, 2) for k in range(4, 26)]
    for _ in range(300):
        roles = dict(zip(vs.ROLES, (rng.choice(vs.PLANETS) for _ in vs.ROLES)))
        planets = sorted(set(roles.values()))
        flags = {p: rng.random() < 0.5 for p in planets}
        s = {p: tuple(sorted(rng.sample(grid, 2))) for p in planets}
        v = {p: tuple(sorted((Fraction(rng.randrange(0, 13) * 5), Fraction(rng.randrange(0, 13) * 5)))) for p in planets if flags[p]}
        possible = vs.possible_values(roles, s, flags, v)
        assert possible <= set(vs.VALUES)
        for _ in range(20):
            at = {p: rng.choice([lo, hi, (lo + hi) / 2, lo + (hi - lo) * Fraction(rng.randrange(0, 9), 8)]) for p, (lo, hi) in s.items()}
            av = {p: rng.choice([lo, hi, (lo + hi) / 2]) for p, (lo, hi) in v.items()}
            assert vs.choose(roles, at, flags, av).value in possible


def test_possible_values_sees_a_tie_inside_overlapping_intervals():
    roles = dict(zip(vs.ROLES, ("Mars", "Jupiter", "Saturn", "Sun", "Venus")))
    flags = {p: False for p in roles.values()}
    s = {"Mars": (8, 10), "Jupiter": (9, 11), "Saturn": (1, 2), "Sun": (1, 2), "Venus": (1, 2)}
    assert vs.possible_values(roles, s, flags, {}) == {"STRONGEST_NO_ASPECT;Mars", "STRONGEST_NO_ASPECT;Jupiter",
                                                         vs.NO_UNIQUE_RESULT}


@pytest.mark.parametrize("call, message", [
    (lambda: vs.candidates(12, 0, 0, "day", 0, 0), "natal_sign"),
    (lambda: vs.candidates(0, 0, 0, "dusk", 0, 0), "day_night"),
    (lambda: vs.candidates(True, 0, 0, "day", 0, 0), "natal_sign"),
    (lambda: vs.choose({"muntha_lord": "Sun"}, {}, {}, {}), "roles"),
    (lambda: vs.choose(dict(zip(vs.ROLES, ["Pluto"] * 5)), {}, {}, {}), "unknown planet"),
    (lambda: vs.choose(dict(zip(vs.ROLES, ["Sun"] * 5)), {}, {"Sun": False}, {}), "no strength"),
    (lambda: vs.choose(dict(zip(vs.ROLES, ["Sun"] * 5)), {"Sun": True}, {"Sun": False}, {}), "real number"),
    (lambda: vs.choose(dict(zip(vs.ROLES, ["Sun"] * 5)), {"Sun": float("nan")}, {"Sun": False}, {}), "finite"),
    (lambda: vs.choose(dict(zip(vs.ROLES, ["Sun"] * 5)), {"Sun": 6}, {"Sun": 1}, {}), "True or False"),
    (lambda: vs.choose(dict(zip(vs.ROLES, ["Sun"] * 5)), {"Sun": 6}, {"Sun": True}, {}), "no aspect value"),
    (lambda: vs.possible_values(dict(zip(vs.ROLES, ["Sun"] * 5)), {"Sun": (7, 6)}, {"Sun": False}, {}), "low <= high"),
    (lambda: vs.possible_values(dict(zip(vs.ROLES, ["Sun"] * 5)), {"Sun": 6}, {"Sun": False}, {}), "pair"),
])
def test_bad_inputs_are_refused(call, message):
    with pytest.raises(vs.VarsheshError, match=message):
        call()


# ------------------------------------------------------------------------------------------------------- the record


def test_a_component_names_its_base_and_the_p2_and_p3_components_and_reissues_byte_identical(stores):
    entities, store = stores
    _owner, base = base_of(entities, store)
    stored = store._base_payload(base.identity)
    component = vs.issue_component(store, entities, base.identity)
    assert (component.capability, component.version, component.base) == ("VARSHESH_V1", "P4", base.identity)
    assert component.dignity_component == tajika_dignity.issue_component(store, entities, base.identity).identity
    assert component.aspect_component == tajika_aspect.issue_component(store, entities, base.identity).identity
    assert store._base_payload(base.identity) == stored
    again = vs.issue_component(store, entities, base.identity)
    assert again == component and vs.component_payload(again) == vs.component_payload(component)
    assert component.identity == hashlib.sha256(vs.component_payload(component).encode()).hexdigest()


def test_the_payload_has_exactly_the_frozen_fields(stores):
    entities, store = stores
    component = vs.issue_component(store, entities, base_of(entities, store)[1].identity)
    payload = json.loads(vs.component_payload(component))
    assert set(payload) == {"type", "base", "dignity_component", "aspect_component", "capability", "version", "profile",
                            "choices", "source_selection", "states", "bounds", "trace", "at_recorded_birth"}
    assert not any(word in vs.component_payload(component).lower() for word in FORBIDDEN)


def test_a_second_birth_is_stable_and_its_trace_agrees_with_its_value(stores):
    entities, store = stores
    component = vs.issue_component(store, entities, base_of(entities, store)[1].identity)
    states = {s.output: s for s in component.states}
    assert [s.output for s in component.states] == list(vs.OUTPUTS)
    assert all(s.state == "STABLE" for s in component.states)
    assert component.trace.state == "RECORDED" and component.trace.value == states["year_lord"].values[0]
    assert dict(component.at_recorded_birth)["year_lord"] == component.trace.value
    assert states["year_lord"].source_selection == tajika_dignity.SOURCE_SELECTION
    assert states["candidate.muntha_lord"].source_selection is None


def test_an_hour_birth_is_unknown_with_its_attained_value_among_the_possible(stores):
    entities, store = stores
    component = vs.issue_component(store, entities, base_of(entities, store, when="1999-03-02T03:00:00",
                                                            precision="hour")[1].identity)
    year_lord = component.states[-1]
    assert year_lord.state == "UNKNOWN" and len(year_lord.possible) >= 2
    assert set(year_lord.values) <= set(year_lord.possible)


def test_a_failed_candidate_strength_gives_an_unknown_year_lord(stores, monkeypatch):
    entities, store = stores
    _owner, base = base_of(entities, store)
    component = vs.issue_component(store, entities, base.identity)
    lord = component.trace.value.split(";")[1]
    monkeypatch.setitem(record.RATE_BOUNDS, lord, 1e-9)
    failed = vs.issue_component(store, entities, base.identity)
    year_lord = failed.states[-1]
    assert year_lord.state == "UNKNOWN" and not year_lord.possible and "rate bound" in year_lord.reason
    assert dict(failed.at_recorded_birth)["year_lord"] is None


def _without_light(store, entities, base, day_night, light):
    """A base forged through the record's own sealing (as the certifier's forge), with day_night bound to one value and the light
    it reads unbounded."""
    held, _binding = record._load_base(store, entities, base.identity)
    states = tuple(record.OutputState(s.output, s.state, (day_night,), (day_night,), "") if s.output == "day_night" else
                   record.OutputState(s.output, "UNKNOWN", (), (), "synthetic: no possible sign") if s.output == light else s
                   for s in held.states)
    recorded = tuple((name, day_night if name == "day_night" else None if name == light else value)
                     for name, value in held.at_recorded_birth)
    values = {f.name: getattr(held, f.name) for f in dataclasses.fields(held) if f.name != "identity"}
    years = held.completed_years + 1  # an unissued year: the store never overwrites the issued one
    values.update(completed_years=years, varsha_number=years + 1, states=states, at_recorded_birth=recorded)
    forged, payload = record._seal(record.AnnualBase, values)
    store._put_base(forged.identity, forged.binding, years, payload)
    return forged


@pytest.mark.parametrize("day_night, light", [("day", "sign.Sun"), ("night", "sign.Moon")])
def test_an_unbounded_light_fails_only_the_roles_that_read_it(stores, day_night, light):
    # ADR-0156 s10, H1: the light enters the day or night lord alone (s5.1); the other four roles keep their own sets.
    entities, store = stores
    _owner, base = base_of(entities, store)
    forged = _without_light(store, entities, base, day_night, light)
    component = vs.issue_component(store, entities, forged.identity)
    states = {s.output: s for s in component.states}
    signs = {s.output: s.possible for s in forged.states}
    years, lord = forged.completed_years, tajika_dignity.DOMICILE
    expected = {"natal_lagna_lord": {lord[(m - years) % 12] for m in signs["muntha"]},
                "varsha_lagna_lord": {lord[v] for v in signs["varsha_lagna"]},
                "muntha_lord": {lord[m] for m in signs["muntha"]},
                "triplicity_lord": {tajika_dignity.triplicity_ruler(v, day_night) for v in signs["varsha_lagna"]}}
    for role, planets in expected.items():
        state = states[f"candidate.{role}"]
        assert planets and set(state.possible) == planets and not state.reason, role
    for output in ("candidate.day_night_lord", "year_lord"):
        state = states[output]
        assert state.state == "UNKNOWN" and not state.possible and not state.values, output
        assert state.reason == f"the base could not bound {light}", output
    recorded = dict(component.at_recorded_birth)
    assert recorded["candidate.day_night_lord"] is None and recorded["year_lord"] is None
    assert component.trace.state == "UNAVAILABLE" and light in component.trace.reason
    assert vs.issue_component(store, entities, forged.identity) == component


def test_a_superseded_base_is_refused(stores):
    entities, store = stores
    owner, base = base_of(entities, store)
    entities.append_revision(owner, person(chart("2021-01-29T05:40:00")), "synthetic correction")
    with pytest.raises(vs.VarsheshError, match="superseded"):
        vs.issue_component(store, entities, base.identity)


def test_an_unknown_or_malformed_base_and_a_wrong_store_are_refused(stores):
    entities, store = stores
    _owner, base = base_of(entities, store)
    for args in ((store, entities, "0" * 64), (store, entities, "not an identity"), (entities, entities, base.identity),
                 (store, entities, base)):
        with pytest.raises(vs.VarsheshError, match="does not verify"):
            vs.issue_component(*args)
    with pytest.raises(vs.VarsheshError, match="VarsheshComponent"):
        vs.component_payload(base)


# ---------------------------------------------------------------------------------------------------------- isolation


def test_the_module_imports_only_the_standard_library_and_p1_to_p3():
    tree = ast.parse((ROOT / "engine" / "varshaphal" / "varshesh.py").read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0
            names |= {node.module} | ({f"{node.module}.{a.name}" for a in node.names} if node.module == "engine.varshaphal" else set())
    engine = {name for name in names if name.split(".")[0] == "engine"}
    assert engine == {"engine.varshaphal", "engine.varshaphal.record", "engine.varshaphal.tajika_aspect",
                      "engine.varshaphal.tajika_dignity"}
    assert all(name.split(".")[0] in sys.stdlib_module_names or name == "__future__" for name in names - engine)


def test_nothing_else_in_engine_imports_the_module():
    for path in (ROOT / "engine").rglob("*.py"):
        if "tests" in path.parts or path.name == "varshesh.py":
            continue
        assert "varshesh" not in path.read_text(encoding="utf-8-sig"), path


def test_the_public_api_is_exactly_the_frozen_one():
    public = {name for name, value in vars(vs).items() if not name.startswith("_") and callable(value)
              and getattr(value, "__module__", None) == vs.__name__}
    assert public == {"VarsheshError", "Choice", "VarsheshState", "Bound", "CandidateTrace", "Trace", "VarsheshComponent",
                      "candidates", "choose", "possible_values", "issue_component", "component_payload"}
    for name in public - {"VarsheshError", "candidates", "choose", "possible_values", "issue_component", "component_payload"}:
        assert dataclasses.is_dataclass(getattr(vs, name)) and getattr(vs, name).__dataclass_params__.frozen
