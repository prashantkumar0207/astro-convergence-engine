"""VARSHESH_V1 CERTIFICATION RUNNER (ADR-0156 s5: the candidates, the chain with W first, the decision surfaces, V1 to V8, NC1 to
NC16 and M1 to M32 frozen at e9c360b before this file existed; s7's Amendment A1 with NC17 and NC18; s8's Amendment A2; s10's
corrections H1 to H3, with V6(e) c5 and c6 and M33).

Regenerates certification/VARSHESH_V1_certification.json FROM SCRATCH on every run; the stored JSON is never accepted as proof. The
holdout's expected values come from the independent validator, run as its own process with the engine never imported. Every gate check
takes the module under test as an argument, so the negative controls (V7) and the mutation runner (reports/varshesh_v1/mutations.py)
run the same checks against substituted copies. Synthetic only. Exit 0 = PASS, 3 = FAIL.
"""

import ast
import contextlib
import dataclasses
import functools
import hashlib
import importlib.util
import inspect
import io
import itertools
import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import types
from datetime import date
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import certification_support as support  # noqa: E402

import swisseph as swe  # noqa: E402

import validate_varshesh_holdout as independent  # noqa: E402
from engine.evidence.entity import (  # noqa: E402
    ChartCandidate, DataClass, EntityKind, OriginCertainty, OriginMoment, Person, RecordProvenance, Shape)
from engine.evidence.store import EntityStore  # noqa: E402
from engine.varshaphal import record, tajika_aspect, tajika_dignity  # noqa: E402
from engine.varshaphal import varshesh as vs  # noqa: E402
from engine.varshaphal.record import VARSHAPHAL_TAJIKA, bind, issue  # noqa: E402
from engine.varshaphal.store import VarshaphalStore  # noqa: E402

F = Fraction
aspect_validator = independent.aspect_validator

BIRTHS = 24
MIN_STABLE = 90
MIN_YEAR_LORD_STABLE = 12
MIN_MUTANTS = 33  # M1 to M32 (s5.11) and M33 (s10)
MODULE = ROOT / "engine" / "varshaphal" / "varshesh.py"
OUT = ROOT / "reports" / "varshesh_v1"
FREEZE = OUT / "freeze.json"
FREEZE_SHA256 = "73d43b558d0b104ceddf589b96ed79ee0c35781b4bfef669ebd9967ca0ece1c4"  # ADR-0156 s5
MUTATIONS = OUT / "mutations.json"
MUTATION_RUNNER = OUT / "mutations.py"
FORBIDDEN = ("death", "mrityu", "marana")

PUBLIC_CLASSES = {"VarsheshError", "Choice", "VarsheshState", "Bound", "CandidateTrace", "Trace", "VarsheshComponent"}
PUBLIC_FUNCTIONS = {"candidates": ("natal_sign", "varsha_lagna_sign", "muntha_sign", "day_night", "sun_sign", "moon_sign"),
                    "choose": ("roles", "strengths", "aspects", "values"),
                    "possible_values": ("roles", "strengths", "aspects", "values"),
                    "issue_component": ("store", "entities", "base"), "component_payload": ("component",)}
ALLOWED_ENGINE_IMPORTS = {"engine.varshaphal", "engine.varshaphal.record", "engine.varshaphal.tajika_dignity",
                          "engine.varshaphal.tajika_aspect"}
FORBIDDEN_PREFIXES = ("engine.parashari", "engine.astrology", "engine.kp", "engine.interpretation", "engine.convergence")
COMPONENT_FIELDS = {"type", "base", "dignity_component", "aspect_component", "capability", "version", "profile", "choices",
                    "source_selection", "states", "bounds", "trace", "at_recorded_birth"}

#: V8: git blobs at main db7aa38 (P4's integration base) of P3's module, validator and evidence, and, after ADR-0156 s7's
#: Amendment A1, P3's certifier and test (re-pinned with their db7aa38 blobs named). P1, P2, SOLAR_RETURN_V1, the kernel and the
#: CONVERGENCE files come through P3's own pin set, read from P3's certifier (itself pinned here), so the lists cannot drift apart.
PINS = {
    "engine/varshaphal/tajika_aspect.py": "57f7b6e88cfbcfee15dfb20ddef311c00a2c8f5f",
    "validate_tajika_aspect_holdout.py": "aa083864e9458f8c129d9321b7401a33eaf6a09a",
    "reports/tajika_aspect_v1/acceleration_scan.json": "2fb9840719986fe7bcfb0679771f6914060d23f6",
    "reports/tajika_aspect_v1/acceleration_scan.py": "20699b8ee425ddffe691c1db052dd102ff6b254b",
    "reports/tajika_aspect_v1/derive_freeze.py": "c9edb88e9d56df542727f4c824b0f2a67ff35c27",
    "reports/tajika_aspect_v1/freeze.json": "9253eda41adaf4cf2e9bd82e79a8bb47a6db6daf",
    "reports/tajika_aspect_v1/mutations.json": "559b2fabf6dbbb85acc70c387d7208e79d1cce07",
    "reports/tajika_aspect_v1/mutations.py": "a521b380f0a5553bace3a449b596a21233bda7fc",
    "reports/tajika_aspect_v1/reconcile.py": "bdce9544e21a8d4ee1f9a4628cc9275f0c0adf2b",
    "reports/tajika_aspect_v1/witness/ATTRIBUTION.md": "81656bd9bfb21e173fc7d6a5d42e294d15056c0b",
    "reports/tajika_aspect_v1/witness/transcription_ceo.json": "65524ecf0851d7686a30e292fc52fa903820a3e7",
    "reports/tajika_aspect_v1/witness/transcription_claude.json": "3890d73f5c43b5f6d4cb1bfd459d193844443db4",
    # Re-pinned under ADR-0156 s7 (Amendment A1); a1f0662 at db7aa38.
    "engine/tests/test_tajika_aspect.py": "0b9680875499dff644f04c6f751acbecb363a6ba",
    # Re-pinned under ADR-0156 s7 (Amendment A1, with P2's two re-pins in its own PINS); 70b659f at db7aa38. Re-pinned again
    # under s10's H2 (enforce_reach in P3's certifier, and P2's certifier re-pinned in P3's PINS); 0556782 at 56cc700.
    "scripts/certify_tajika_aspect.py": "2803decb3948fcfef86f676ba0a0777fb1755087",
}
PINS_COMMIT = "db7aa38a3b302df2ce504c45e309efcea70cc9db"
PROVENANCE = RecordProvenance(source="synthetic certifier fixture", method="constructed", schema_version="h1-v2")


def fail(message):
    print("VARSHESH_V1 CERTIFICATION FAIL:", message)
    sys.exit(3)


def require(name, failures):
    if failures:
        fail(f"{name}: {len(failures)} failures; first {failures[:4]}")


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def literal(path, name):
    tree = ast.parse((ROOT / path).read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            return ast.literal_eval(node.value)
    fail(f"V8: {name} not found in {path}")
    return None


fs = independent.fs


# ----------------------------------------------------------------------------------------------------------- fixtures


def chart(when, latitude, longitude, precision="second", certainty="reported"):
    return ChartCandidate(label="natal", origin=OriginMoment(local_datetime=when, timezone="UTC",
                                                          timezone_source="synthetic fixture", latitude=latitude,
                                                          longitude=longitude, precision=precision),
                          origin_certainty=OriginCertainty(certainty), provenance=PROVENANCE)


def person(*charts):
    return Person(kind=EntityKind.PERSON, shape=Shape.ORIGIN, charts=charts, applicable_domains=("synthetic",),
                  applicable_systems=("parashari",), provenance=PROVENANCE, data_class=DataClass.SYNTHETIC)


class Fixture:
    """A fresh H0 store and VARSHAPHAL store in a temporary folder."""

    def __init__(self):
        self.folder = tempfile.TemporaryDirectory(prefix="varshesh_")
        path = Path(self.folder.name)
        self.entities = EntityStore(path / "h0.sqlite")
        self.store = VarshaphalStore(path / "varshaphal.sqlite")

    def close(self):
        self.store.close()
        self.entities.close()
        self.folder.cleanup()


def issued(fixture, item):
    owner = fixture.entities.persist(person(chart(item["local"], item["latitude"], item["longitude"], item["precision"],
                                                  item["certainty"])))
    binding = bind(fixture.store, fixture.entities, owner, 1, "natal")
    return owner, binding, issue(fixture.store, fixture.entities, binding.identity, item["years"], VARSHAPHAL_TAJIKA)


class swap_bound:  # noqa: N801 - a context manager
    """Temporarily replace one of P1's rate bounds (read by P1, P2 and P3 from engine.varshaphal.record)."""

    def __init__(self, planet, value):
        self.planet, self.value = planet, value

    def __enter__(self):
        self.real = record.RATE_BOUNDS[self.planet]
        record.RATE_BOUNDS[self.planet] = self.value

    def __exit__(self, *_):
        record.RATE_BOUNDS[self.planet] = self.real


def forge(store, entities, base_identity, years, **changes):
    """A coherent base record resealed under a free year (P1's loader checks integrity and lineage, not recomputation)."""

    held, _binding = record._load_base(store, entities, base_identity)
    values = {field.name: getattr(held, field.name) for field in dataclasses.fields(held) if field.name != "identity"}
    values.update(completed_years=years, varsha_number=years + 1, **changes)
    forged, payload = record._seal(record.AnnualBase, values)
    store._put_base(forged.identity, forged.binding, years, payload)
    return forged


def row_counts(store):
    raw = sqlite3.connect(f"file:{store.path}?mode=ro", uri=True)
    try:
        tables = [r[0] for r in raw.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
        return {t: raw.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0] for t in tables}  # noqa: S608 - own schema
    finally:
        raw.close()


# ---------------------------------------------------------------------------------------------------------- variants

_COUNTER = itertools.count()
SOURCE = MODULE.read_text(encoding="utf-8")


def variant(replacements=(), patches=None, source=None):
    """A copy of the module under certification, with exact source replacements and attribute patches."""

    text = SOURCE if source is None else source
    for old, new in replacements:
        if text.count(old) != 1:
            raise RuntimeError(f"a substitution's anchor is not unique in the module: {old[:70]!r}")
        text = text.replace(old, new)
    name = f"varshesh_variant_{next(_COUNTER)}"
    module = types.ModuleType(name)
    module.__file__ = str(MODULE)
    sys.modules[name] = module
    exec(compile(text, f"<{name}>", "exec"), module.__dict__)  # noqa: S102 - the module's own text, substituted
    module.__source_text__ = text
    for key, value in (patches or {}).items():
        setattr(module, key, value)
    return module


def source_of(mod):
    return getattr(mod, "__source_text__", None) or MODULE.read_text(encoding="utf-8")


# ----------------------------------------------------------------------------------------------------------- context


def references():
    result = subprocess.run([sys.executable, str(ROOT / "validate_varshesh_holdout.py"), "--references"],
                            capture_output=True, text=True)
    if result.returncode != 0:
        fail(f"the validator's reference run failed: {result.stderr[-400:]}")
    data = json.loads(result.stdout)
    r = data["results"]
    counts = {"chain": len(r["chain"]), "intervals": len(r["intervals"]), "candidates": r["candidates"]["lines"],
              "births": len(r["births"])}
    if data["engine_imported"] is not False or data["seed"] != independent.SEED or counts != {
            "chain": 20000, "intervals": 400, "candidates": 497664, "births": BIRTHS}:
        fail(f"the references were not produced apart from the engine, from the frozen seed, in full: {counts}")
    return r


def find_c1():
    """V6(e) c1: the first `hour` birth drawn from the seed under its own label whose validator scan gives two or more year lords
    (a constructed-case search, not the holdout)."""

    for case in aspect_validator.births(seed=independent.SEED, label="varshesh-c1"):
        if case["precision"] != "hour":
            continue
        expected = independent.component_expected(case)
        if len(expected["sets"]["year_lord"]) >= 2:
            return expected
    fail("V6(e) c1: no hour birth with two or more scanned year lords was found from the seed")
    return None


def refusal_fixture(item):
    """V6(f): a held base, a relabelled coherent forgery, a tampered stored base and a superseded base, in their own stores."""

    fx = Fixture()
    _owner, _binding, base = issued(fx, item)
    relabelled = forge(fx.store, fx.entities, base.identity, item["years"] % 119 + 1,
                       entity=fx.entities.persist(person(chart(item["local"], item["latitude"], item["longitude"]))).value)
    _owner2, _binding2, tampered = issued(fx, dict(item, latitude=item["latitude"] / 2.0))
    owner3, _binding3, superseded_base = issued(fx, dict(item, latitude=item["latitude"] / 3.0))
    fx.entities.append_revision(owner3, person(chart(item["local"], item["latitude"] / 3.0, item["longitude"] + 1.0)),
                                "synthetic correction")
    raw = sqlite3.connect(str(fx.store.path), isolation_level=None)
    raw.execute("DROP TRIGGER bases_no_update")
    text = fx.store._base_payload(tampered.identity).replace('"VARSHA_RECORD_V1"', '"VARSHA_RECORD_V9"')
    raw.execute("UPDATE annual_bases SET payload = ? WHERE identity = ?", (text, tampered.identity))
    raw.close()
    held = record._load_base(fx.store, fx.entities, base.identity)[0]
    stray = hashlib.sha256(b"a hand-built base with no stored record behind it").hexdigest()
    return {"fixture": fx, "base": base.identity, "held": held, "relabelled": relabelled.identity,
            "tampered": tampered.identity, "superseded": superseded_base.identity, "stray": stray}


@functools.cache
def weak_longitude(planet):
    """A longitude whose 0.01-degree neighbourhood has a strength supremum below 5 (P2's interval dignity, exact). Mars has none:
    its least strength is above 5, so c4 picks a year where Mars is not a candidate."""

    for k in range(0, 360 * 8):
        x = F(k, 8)
        if tajika_dignity.interval_dignity(planet, x - F(1, 100), x + F(1, 100)).supremum < 5:
            return x
    return None


@functools.cache
def exactly_five(planet):
    """A dyadic longitude where the planet's strength is exactly 5 and its 0.001-degree neighbourhood reaches both above and
    below 5 (so the ETA box around it straddles 5)."""

    for k in range(0, 360 * 64):
        x = F(k, 64)
        if tajika_dignity.dignity(planet, x).vimshopaka != 5:
            continue
        near = tajika_dignity.interval_dignity(planet, x - F(1, 1000), x + F(1, 1000))
        if near.infimum < 5 < near.supremum:
            return x
    return None


def build_c4(fx, first):
    """V6(e) c4: a forged base whose every candidate is weak, one at exactly 5 (a constructed input: P1's loader checks
    integrity and lineage, not recomputation). The at-recorded outputs are the held base's; only the longitudes change."""

    item, identity, held = first
    recorded = dict(held.at_recorded_birth)
    for years in range(1, 120):
        if years == item["years"]:
            continue
        roles = dict(vs.candidates((recorded["muntha"] - years) % 12, recorded["varsha_lagna"], recorded["muntha"],
                                   recorded["day_night"], recorded["sign.Sun"], recorded["sign.Moon"]))
        pool = sorted(set(roles.values()))
        if any(weak_longitude(p) is None for p in pool):
            continue
        planet = next((p for p in pool if exactly_five(p) is not None), None)
        if planet is None:
            continue
        longitudes = {p: (exactly_five(p) if p == planet else weak_longitude(p)) for p in pool}
        planets = tuple((p, float(longitudes[p]) if p in longitudes else lon, speed) for p, lon, speed in held.planets)
        forged = forge(fx.store, fx.entities, identity, years, planets=planets)
        return {"base": forged, "planet": planet, "longitude": longitudes[planet], "muntha_lord": roles["muntha_lord"],
                "years": years, "candidates": pool}
    fail("V6(e) c4: no year whose candidates can all be weak with one at exactly 5")
    return None


def build_lights(fx, first, used):
    """V6(e) c5 and c6 (ADR-0156 s10, H1): forged bases with day_night bound to one value and the light that value reads given no
    possible sign: a day birth without sign.Sun (c5) and its night mirror without sign.Moon (c6). Constructed inputs under free
    years, as c4; every other output is the held base's."""

    item, identity, held = first
    free = (years for years in range(1, 120) if years not in used)
    cases = {}
    for key, day_night, light in (("c5", "day", "sign.Sun"), ("c6", "night", "sign.Moon")):
        states = tuple(record.OutputState(s.output, "STABLE", (day_night,), (day_night,), "") if s.output == "day_night" else
                       record.OutputState(s.output, "UNKNOWN", (), (), "constructed: no possible sign") if s.output == light
                       else s for s in held.states)
        recorded = tuple((name, day_night if name == "day_night" else None if name == light else value)
                         for name, value in held.at_recorded_birth)
        years = next(free)
        cases[key] = {"base": forge(fx.store, fx.entities, identity, years, states=states, at_recorded_birth=recorded),
                      "day_night": day_night, "light": light, "years": years}
    return cases


def light_roles(base, day_night):
    """The validator's possible planets of the four roles that read no light (validate_varshesh_holdout.roles_of, over the base's
    own possible signs; the light arguments are placeholders those roles do not read)."""

    signs = {s.output: s.possible for s in base.states}
    found = {role: set() for role in independent.ROLES if role != "day_night_lord"}
    for muntha, lagna in itertools.product(signs["muntha"], signs["varsha_lagna"]):
        roles = independent.roles_of((muntha - base.completed_years) % 12, lagna, muntha, day_night, 0, 0)
        for role in found:
            found[role].add(roles[role])
    return found


class Context:
    """The references, the issued holdout bases, the constructed cases and the refusal fixture: built once, before any engine
    output is compared, and shared by the gates, the negative controls and the mutation runner."""

    def __init__(self):
        swe.set_ephe_path(str(ROOT))
        if sha256(FREEZE) != FREEZE_SHA256:
            fail("V1: reports/varshesh_v1/freeze.json does not hash to ADR-0156 s5's value")
        self.freeze = json.loads(FREEZE.read_text(encoding="utf-8"))
        self.refs = references()
        self.c1 = find_c1()
        self.fx = Fixture()
        self.holdout = []
        for item in self.refs["births"]:
            _owner, _binding, base = issued(self.fx, item)
            self.holdout.append((item, base.identity, record._load_base(self.fx.store, self.fx.entities, base.identity)[0]))
        self.c1_base = issued(self.fx, self.c1)[2]
        self.c4 = build_c4(self.fx, self.holdout[0])
        self.lights = build_lights(self.fx, self.holdout[0], {self.holdout[0][0]["years"], self.c4["years"]})
        self.refusals = refusal_fixture(self.holdout[0][0])

    def close(self):
        self.fx.close()
        self.refusals["fixture"].close()


# ------------------------------------------------------------------------------------------------------- gate checks


def exact(mapping):
    return {k: F(v) for k, v in mapping.items()}


def point(mapping):
    return {k: (F(v), F(v)) for k, v in mapping.items()}


def k3_inputs(case):
    """K3's aspects and values, through the module's own binding of TAJIKA_ASPECT_V1 (the rule NC12 substitutes)."""

    lagna = F(case["positions"]["varsha_lagna"])
    flags, values = {}, {}
    for planet in case["strengths"]:
        longitude = F(case["positions"][planet])
        flags[planet] = vs.tajika_aspect.place(longitude, lagna) in vs.tajika_aspect.ASPECT_PLACES
        if flags[planet]:
            values[planet] = vs.tajika_aspect.aspect_value(longitude, lagna).value
    return flags, values


def k3_by_position(case):
    """K3 through the module's own position path (`_evaluate`: the aspect flag from the candidate's sign and the Varsha Lagna's,
    as the component computes it), at points: the frozen answer and nothing else."""

    positions = {k: F(v) for k, v in case["positions"].items()}
    lagna = int(positions["varsha_lagna"] // 30)
    roles = tuple((role, case["roles"][role]) for role in vs.ROLES)
    signs = {f"sign.{p}": {int(positions[p] // 30)} for p in case["strengths"]}
    strengths = {p: (F(s), F(s)) for p, s in case["strengths"].items()}
    values = {p: (vs.tajika_aspect.aspect_value(positions[p], positions["varsha_lagna"]).value,) * 2 for p in case["strengths"]}
    got = vs._evaluate([roles], signs, {lagna}, strengths, values)
    return [] if got == {case["expected"]} else [f"V1(a) {case['case']} by position: {sorted(got)} != {case['expected']}"]


#: DP-045 s8.4, "every step is recorded": the steps tried, in order, for each deciding step of s5.4.
FINDINGS = {"ALL_WEAK_MUNTHA_LORD": ["W"], "STRONGEST_ASPECTING": ["W", "aspect", "L1.1"],
            "GREATER_ASPECT": ["W", "aspect", "L1.1", "L1.2"], "EQUAL_MUNTHA_LORD": ["W", "aspect", "L1.1", "L1.2", "L1.3"],
            "STRONGEST_NO_ASPECT": ["W", "aspect", "L1.4"], "NO_ASPECT_TIE_MUNTHA_LORD": ["W", "aspect", "L1.4", "P4-T"],
            "NO_UNIQUE_RESULT": ["W", "aspect", "L1.4", "P4-T"]}


def check_v1(ctx):
    """V1: (a) the frozen K1 to K12, every row of s5.4 reached; (b) choose against the validator's chain on 20000 cases;
    (c) possible_values against the validator's brute force on 400 interval cases."""

    found, steps = [], set()
    for case in ctx.freeze["chain_cases"]:
        flags, values = (k3_inputs(case) if "positions" in case else (case["aspects"], exact(case["values"])))
        chosen = vs.choose(case["roles"], exact(case["strengths"]), flags, values)
        steps.add(chosen.step)
        if [label for label, _text in chosen.findings] != FINDINGS[chosen.step]:
            found.append(f"V1(a) {case['case']}: the findings {chosen.findings} are not every step tried, in order")
        if chosen.value != case["expected"]:
            found.append(f"V1(a) {case['case']}: {chosen.value} != {case['expected']}")
        possible = vs.possible_values(case["roles"], point(case["strengths"]), flags, {p: (v, v) for p, v in values.items()})
        if possible != {case["expected"]}:
            found.append(f"V1(a) {case['case']}: possible {sorted(possible)} at a point")
    if steps != set(vs.STEPS) | {vs.NO_UNIQUE_RESULT}:
        found.append(f"V1(a) the frozen cases reach {sorted(steps)}, not every row of s5.4")
    for case in ctx.freeze["chain_cases"]:
        if "positions" in case:
            found += k3_by_position(case)
    for k, case in enumerate(ctx.refs["chain"]):
        got = vs.choose(case["roles"], exact(case["strengths"]), case["aspects"], exact(case["values"])).value
        if got != case["expected"]:
            found.append(f"V1(b) case {k}: {got} != {case['expected']}")
            if len(found) > 20:
                break
    for k, case in enumerate(ctx.refs["intervals"]):
        got = sorted(vs.possible_values(case["roles"], {p: (F(a), F(b)) for p, (a, b) in case["strengths"].items()},
                                        case["aspects"], {p: (F(a), F(b)) for p, (a, b) in case["values"].items()}))
        if got != case["expected"]:
            found.append(f"V1(c) case {k}: {got} != {case['expected']}")
            if len(found) > 40:
                break
    return found


def check_v2(ctx):
    """V2: (a) candidates over all 497664 inputs against the validator's digest; (b) the frozen candidate cases, and one
    candidate per planet with no self-tie (K8 to K10, K12)."""

    found = []
    digest = hashlib.sha256()
    for natal, lagna, muntha, day_night, sun, moon in itertools.product(range(12), range(12), range(12), ("day", "night"),
                                                                         range(12), range(12)):
        roles = vs.candidates(natal, lagna, muntha, day_night, sun, moon)
        digest.update(f"{natal},{lagna},{muntha},{day_night},{sun},{moon}:{','.join(p for _r, p in roles)}\n".encode())
    if digest.hexdigest() != ctx.refs["candidates"]["sha256"]:
        found.append("V2(a) the candidates differ from the validator's over the 497664 inputs")
    for case in ctx.freeze["candidate_cases"]:
        got = vs.candidates(*case["inputs"])
        if [r for r, _p in got] != list(vs.ROLES) or [p for _r, p in got] != case["expected"]:
            found.append(f"V2(b) {case['case']}: {got}")
    for case in ctx.freeze["chain_cases"]:
        if case["case"] not in ("K8", "K9", "K10", "K12"):
            continue
        chosen = vs.choose(case["roles"], exact(case["strengths"]), case["aspects"], exact(case["values"]))
        planets = [p for p, _held in chosen.candidates]
        if len(planets) != len(set(planets)) or set(planets) != set(case["roles"].values()):
            found.append(f"V2(b) {case['case']}: candidates {chosen.candidates} are not one per planet")
        if chosen.value != case["expected"]:
            found.append(f"V2(b) {case['case']}: {chosen.value} != {case['expected']}")
    return found


def check_v3(ctx):
    """V3: the all-weak and no-aspect paths at their edges, at a point and over intervals."""

    found = []
    if type(vs.WEAK_LIMIT) is not Fraction or vs.WEAK_LIMIT != 5:
        found.append(f"V3 the weak limit is {vs.WEAK_LIMIT!r}, not s5.4's 5 (inclusive)")
    by_name = {c["case"]: c for c in ctx.freeze["chain_cases"]}
    for name in ("K1", "K4", "K6", "K7", "K10", "K11", "K12"):
        c = by_name[name]
        got = vs.choose(c["roles"], exact(c["strengths"]), c["aspects"], exact(c["values"])).value
        if got != c["expected"]:
            found.append(f"V3 {name}: {got} != {c['expected']}")
    roles = by_name["K1"]["roles"]
    flags = by_name["K1"]["aspects"]
    lows = {p: (F(v), F(v)) for p, v in by_name["K1"]["strengths"].items()}
    touching = dict(lows, Moon=(F(5), F(5) + F(1, 2 ** 40)))
    got = vs.possible_values(roles, touching, flags, {"Moon": (F(45), F(45))})
    if got != {"ALL_WEAK_MUNTHA_LORD;Saturn", "STRONGEST_ASPECTING;Moon"}:
        found.append(f"V3 an interval touching 5 from above: {sorted(got)}")
    above = dict(lows, Moon=(F(5) + F(1, 2 ** 40), F(6)))
    if vs.possible_values(roles, above, flags, {"Moon": (F(45), F(45))}) != {"STRONGEST_ASPECTING;Moon"}:
        found.append("V3 an interval wholly above 5 admits W")
    k7 = by_name["K7"]
    tie = dict(point(k7["strengths"]), Mars=(F(10), F(12)))
    # Mars over [10, 12] against Jupiter at 11: Mars alone above 11, the two tied at 11 (the Muntha lord Saturn not among them),
    # Jupiter alone below 11. The set is exact and is also the independent validator's brute force.
    expected = {"STRONGEST_NO_ASPECT;Mars", vs.NO_UNIQUE_RESULT, "STRONGEST_NO_ASPECT;Jupiter"}
    got = vs.possible_values(k7["roles"], tie, k7["aspects"], {})
    if got != expected or got != set(independent.brute(k7["roles"], tie, k7["aspects"], {})):
        found.append(f"V3 a no-aspect tie inside an interval: {sorted(got)}")
    return found


def string_constants(text):
    return [n.value for n in ast.walk(ast.parse(text)) if isinstance(n, ast.Constant) and isinstance(n.value, str)]


def check_v4(ctx):
    """V4: the closed vocabulary of 43; no forbidden word in the module's string constants, its values or the payloads."""

    found = []
    vocabulary = {f"{s};{p}" for s in independent.STEPS for p in independent.PLANETS} | {independent.NONE}
    if set(vs.VALUES) != vocabulary or len(vs.VALUES) != 43:
        found.append("V4 the module's vocabulary is not s5.4's 43 values")
    outputs = tuple(f"candidate.{role}" for role in independent.ROLES) + ("year_lord",)
    if tuple(vs.OUTPUTS) != outputs:
        found.append(f"V4 the module's outputs {vs.OUTPUTS} are not s5.6's six")
    if any(w in f"{key} {text}".lower() for key, text in vs.CHOICES for w in FORBIDDEN):
        found.append("V4 the module's recorded choices name a forbidden word")
    words = [t for t in string_constants(source_of(vs)) if any(w in t.lower() for w in FORBIDDEN)]
    if words:
        found.append(f"V4 the module names a forbidden word: {words[:2]}")
    produced = {c["expected"] for c in ctx.refs["chain"]} | {v for c in ctx.refs["intervals"] for v in c["expected"]}
    for c in ctx.freeze["chain_cases"]:
        produced.add(vs.choose(c["roles"], exact(c["strengths"]), c["aspects"], exact(c["values"])).value)
    for _item, identity, _base in ctx.holdout:
        component = vs.issue_component(ctx.fx.store, ctx.fx.entities, identity)
        payload = vs.component_payload(component)
        if any(w in payload.lower() for w in FORBIDDEN):
            found.append("V4 a payload names a forbidden word")
        if tuple(state.output for state in component.states) != outputs or component.choices != vs.CHOICES:
            found.append("V4 a component's outputs or recorded choices differ from the module's OUTPUTS and CHOICES")
        produced |= set(component.states[-1].possible)
    if not produced <= vocabulary:
        found.append(f"V4 values outside the vocabulary: {sorted(produced - vocabulary)[:3]}")
    return found


def imported_names(text):
    names = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add(node.module or "")
            names |= {f"{node.module}.{alias.name}" for alias in node.names if node.module == "engine.varshaphal"}
    return names


def check_v5(ctx):
    """V5: s5.7's import rule, by AST, over the module under test."""

    found = []
    for name in imported_names(source_of(vs)):
        if name.split(".")[0] in sys.stdlib_module_names or name == "__future__":
            continue
        if name not in ALLOWED_ENGINE_IMPORTS or name.startswith(FORBIDDEN_PREFIXES):
            found.append(f"V5 the module imports {name}")
    return found


def reaching_varshesh(root):
    found = []
    for path in sorted((root / "engine").rglob("*.py")):
        if "tests" in path.parts or path.name == "varshesh.py":
            continue
        if "varshesh" in path.read_text(encoding="utf-8-sig"):
            found.append(path.relative_to(root).as_posix())
    return found


def check_v6a(ctx):
    """V6(a): each component names its base and the P2 and P3 components issued from it; the base is unchanged; a reissue is
    byte-identical; the payload holds exactly s5.6's fields; the identity is the payload's SHA-256; nothing is persisted."""

    found = []
    before = row_counts(ctx.fx.store)
    payloads = {identity: ctx.fx.store._base_payload(identity) for _item, identity, _base in ctx.holdout}
    for item, identity, _base in ctx.holdout:
        first = vs.issue_component(ctx.fx.store, ctx.fx.entities, identity)
        again = vs.issue_component(ctx.fx.store, ctx.fx.entities, identity)
        payload = vs.component_payload(first)
        label = f"V6(a) birth {item['index']}"
        if first.base != identity:
            found.append(f"{label}: the component does not name its base")
        if first.dignity_component != tajika_dignity.issue_component(ctx.fx.store, ctx.fx.entities, identity).identity or \
                first.aspect_component != tajika_aspect.issue_component(ctx.fx.store, ctx.fx.entities, identity).identity:
            found.append(f"{label}: the lineage does not name the P2 and P3 components issued from the base")
        if payload != vs.component_payload(again) or first != again:
            found.append(f"{label}: a reissue differs")
        if hashlib.sha256(payload.encode("utf-8")).hexdigest() != first.identity:
            found.append(f"{label}: the identity is not the payload's SHA-256")
        content = json.loads(payload)
        if set(content) != COMPONENT_FIELDS or content["type"] != "VarsheshComponent" or \
                (content["capability"], content["version"]) != ("VARSHESH_V1", "P4"):
            found.append(f"{label}: the payload's fields are not s5.6's: {sorted(content)}")
        if [s.output for s in first.states] != [f"candidate.{r}" for r in independent.ROLES] + ["year_lord"]:
            found.append(f"{label}: not s5.6's six outputs in order")
    if {identity: ctx.fx.store._base_payload(identity) for _item, identity, _base in ctx.holdout} != payloads:
        found.append("V6(a) a base's stored bytes changed")
    if row_counts(ctx.fx.store) != before:
        found.append("V6(a) issuing a component wrote to P1's store")
    return found


def check_bounds(ctx, component, base, label):
    """Each planet's strength interval is the P2 component's, and its value interval is s5.6's formula, stated here with the
    validator's own copies of P1's bounds and the P3 validator's value range: rho = R(c) + R(ascendant), R = B Delta + ETA."""

    found = []
    p2 = {s.planet: s for s in tajika_dignity.issue_component(ctx.fx.store, ctx.fx.entities, base.identity).strengths}
    r0, r1 = base.return_interval
    t_star = F(base.return_julian_day)
    delta = max(t_star - F(r0), F(r1) - t_star, F(0))
    reach = {p: F(b) * delta + F(independent.P1_ETA) for p, b in independent.P1_RATE_BOUNDS.items()}
    lagna = F(base.varsha_lagna) % 360
    longitudes = {p: F(lon) % 360 for p, lon, _speed in base.planets}
    for b in component.bounds:
        if b.state != ("ENCLOSED" if p2[b.planet].state == "ENCLOSED" else "UNKNOWN"):
            found.append(f"{label}: {b.planet}'s bound state differs from P2's strength state")
            continue
        if b.state != "ENCLOSED":
            continue
        if (b.strength_low, b.strength_high) != (F(p2[b.planet].infimum), F(p2[b.planet].supremum)):
            found.append(f"{label}: {b.planet}'s strength interval is not the P2 component's")
        rho = reach[b.planet] + reach["ascendant"]
        d = (lagna - longitudes[b.planet]) % 360
        if 2 * rho >= 360:
            expected = (F(0), F(60))
        else:
            _r, low, _la, high, _ha = aspect_validator.value_range(d - rho, d + rho)
            expected = (low, high)
        if (b.value_low, b.value_high) != expected:
            found.append(f"{label}: {b.planet}'s value interval {(b.value_low, b.value_high)} is not s5.6's {expected}")
    return found


def check_v6b(ctx, tallies=None):
    """V6(b), (c) and (d): the validator's comparison of each holdout component with its dense joint scan, and the floors."""

    found = []
    counts = {"STABLE": 0, "UNSTABLE": 0, "UNKNOWN": 0}
    year_lord = 0
    for item, identity, base in ctx.holdout:
        component = vs.issue_component(ctx.fx.store, ctx.fx.entities, identity)
        found += independent.check_component(component, item, f"V6(b, c) birth {item['index']}", base, vs, counts)
        found += check_bounds(ctx, component, base, f"V6(b) birth {item['index']}")
        year_lord += component.states[-1].state == "STABLE"
    if year_lord < MIN_YEAR_LORD_STABLE or counts["STABLE"] < MIN_STABLE:
        found.append(f"V6(d) {year_lord} year_lord and {counts['STABLE']} outputs STABLE, below "
                     f"{MIN_YEAR_LORD_STABLE} and {MIN_STABLE}")
    if tallies is not None:
        tallies.update(counts=counts, year_lord_stable=year_lord)
    return found


def ends_only(case):
    """Every value of the chain at the interval ends only (NC11's evaluation), with the engine's real chain."""

    roles = case["roles"]
    pool = sorted(set(roles.values()))
    found = set()
    for s_ends in itertools.product(*((F(case["strengths"][p][0]), F(case["strengths"][p][1])) for p in pool)):
        aspecting = [p for p in pool if case["aspects"][p]]
        for v_ends in itertools.product(*((F(case["values"][p][0]), F(case["values"][p][1])) for p in aspecting)):
            found.add(vs.choose(roles, dict(zip(pool, s_ends)), case["aspects"], dict(zip(aspecting, v_ends))).value)
    return found


def check_v6e(ctx, log=None):
    """V6(e): c1, an hour birth with an UNKNOWN year lord whose possible set contains the scan's two or more; c2, a candidate's
    failed P2 strength gives UNKNOWN with no possible value; c3, on every interval case where ends-only evaluation misses a value the
    brute force finds, the module's possible values are the brute force's; c4, a candidate at exactly 5; c5 and c6 (ADR-0156 s10, H1),
    a day birth without sign.Sun and its night mirror without sign.Moon fail the day or night lord and the year lord alone, the
    other four roles keeping the validator's sets."""

    found = []
    c1 = vs.issue_component(ctx.fx.store, ctx.fx.entities, ctx.c1_base.identity)
    state = c1.states[-1]
    scanned = set(ctx.c1["sets"]["year_lord"])
    if state.state != "UNKNOWN" or not scanned <= set(state.possible) or len(scanned) < 2:
        found.append(f"V6(e) c1: {state.state} {state.possible} against the scan's {sorted(scanned)}")
    item, identity, _base = next((h for h in ctx.holdout if len(h[0]["sets"]["year_lord"]) == 1 and h[0]["precision"] ==
                                  "second"), ctx.holdout[0])
    lord = item["sets"]["year_lord"][0].split(";")[-1] if ";" in item["sets"]["year_lord"][0] else "Sun"
    with swap_bound(lord, 1e-9):
        failed = vs.issue_component(ctx.fx.store, ctx.fx.entities, identity)
    state = failed.states[-1]
    if state.state != "UNKNOWN" or state.possible or "rate bound" not in state.reason or \
            dict(failed.at_recorded_birth)["year_lord"] is not None:
        found.append(f"V6(e) c2: a failed strength of {lord} gives {state.state} {state.possible} {state.reason!r}")
    c4 = vs.issue_component(ctx.fx.store, ctx.fx.entities, ctx.c4["base"].identity)
    state = c4.states[-1]
    weak = f"ALL_WEAK_MUNTHA_LORD;{ctx.c4['muntha_lord']}"
    if dict(c4.at_recorded_birth)["year_lord"] is not None or weak not in state.possible or len(state.possible) < 2:
        found.append(f"V6(e) c4: a candidate at exactly 5 gives {state.possible}, recorded "
                     f"{dict(c4.at_recorded_birth)['year_lord']}; the ETA box straddles 5")
    lights = {}
    for key, case in ctx.lights.items():
        component = vs.issue_component(ctx.fx.store, ctx.fx.entities, case["base"].identity)
        states, recorded = {s.output: s for s in component.states}, dict(component.at_recorded_birth)
        for role, planets in light_roles(case["base"], case["day_night"]).items():
            state = states[f"candidate.{role}"]
            if not planets or set(state.possible) != planets or state.state != ("STABLE" if len(planets) == 1 else "UNKNOWN") \
                    or state.reason not in ("", "more than one value is possible over the birth-time interval"):
                found.append(f"V6(e) {key}: without {case['light']}, candidate.{role} gives {state.state} {state.possible} "
                             f"{state.reason!r}; the validator's {sorted(planets)}")
        for output in ("candidate.day_night_lord", "year_lord"):
            state = states[output]
            if state.state != "UNKNOWN" or state.possible or state.values or recorded[output] is not None or \
                    state.reason != f"the base could not bound {case['light']}":
                found.append(f"V6(e) {key}: without {case['light']}, {output} gives {state.state} {state.possible} "
                             f"{state.reason!r}")
        if component.trace.state != "UNAVAILABLE" or case["light"] not in component.trace.reason:
            found.append(f"V6(e) {key}: without {case['light']}, the trace is {component.trace.state}")
        lights[key] = {"day_night": case["day_night"], "unbounded": case["light"], "years": case["years"],
                       "roles": {s.output: list(s.possible) for s in component.states}}
    missed = [k for k, case in enumerate(ctx.refs["intervals"]) if set(case["expected"]) - ends_only(case)]
    if not missed:
        found.append("V6(e) c3: no interval case where the ends alone miss a value")
    for k in missed:
        case = ctx.refs["intervals"][k]
        got = vs.possible_values(case["roles"], {p: (F(a), F(b)) for p, (a, b) in case["strengths"].items()},
                                 case["aspects"], {p: (F(a), F(b)) for p, (a, b) in case["values"].items()})
        if set(got) != set(case["expected"]):
            found.append(f"V6(e) c3 case {k}: the module gives {sorted(got)}; the brute force {case['expected']}, which the "
                         f"ends alone miss")
            break
    if log is not None:
        log.update(c1={"birth": ctx.c1["local"], "precision": "hour", "possible": list(c1.states[-1].possible),
                       "scanned": sorted(scanned)},
                   c2={"planet": lord, "reason": failed.states[-1].reason}, c3={"cases_where_the_ends_miss": len(missed)},
                   c4={"planet": ctx.c4["planet"], "longitude": str(ctx.c4["longitude"]), "strength": "5",
                       "years": ctx.c4["years"], "candidates": ctx.c4["candidates"],
                       "possible": list(c4.states[-1].possible)}, **lights)
    return found


REFUSALS = (
    ("a hand-built base: an identity with no stored record", "stray", "no such base record"),
    ("a relabelled coherent base", "relabelled", "lineage differs"),
    ("a tampered stored base", "tampered", "does not hash to its identity"),
    ("a superseded base", "superseded", "the base record is superseded; a component is issued only on a current base"),
    ("a malformed identity", "malformed", "64 lower-case hexadecimal digits"),
    ("a wrong store", "wrong_store", "read from a VarshaphalStore"),
    ("an AnnualBase object in place of an identity (hand-built)", "object", "64 lower-case hexadecimal digits"),
)


def check_v6f(ctx, log=None):
    found = []
    r = ctx.refusals
    fx = r["fixture"]
    before = {key: fx.store._base_payload(r[key]) for key in ("base", "relabelled", "superseded")}
    for label, key, message in REFUSALS:
        store, base = fx.store, r.get(key)
        if key == "malformed":
            base = "not an identity"
        elif key == "wrong_store":
            store, base = fx.entities, r["base"]
        elif key == "object":
            base = r["held"]
        try:
            vs.issue_component(store, fx.entities, base)
        except vs.VarsheshError as error:
            if message not in str(error) or (key == "superseded" and not str(error).startswith(message)):
                found.append(f"V6(f) {label}: refused with another message: {error}")
            elif log is not None:
                log.append(label)
            continue
        except Exception as error:  # noqa: BLE001 - any other exception is a wrong refusal
            found.append(f"V6(f) {label}: raised {type(error).__name__}, not VarsheshError")
            continue
        found.append(f"V6(f) not refused: {label}")
    if {key: fx.store._base_payload(r[key]) for key in before} != before:
        found.append("V6(f) a refusal changed a stored base")
    return found


CHECKS = {"V1": check_v1, "V2": check_v2, "V3": check_v3, "V4": check_v4, "V5": check_v5, "V6a": check_v6a,
          "V6b": check_v6b, "V6e": check_v6e, "V6f": check_v6f}


def checks(mod, ctx, names=None):
    """{check: failures} with the certifier's `vs` rebound to `mod` for the call (a negative control or a mutant; the real
    module for the baseline); an exception is a failure of that check."""

    global vs
    real, vs = vs, mod
    result = {}
    try:
        for name in names or CHECKS:
            try:
                result[name] = CHECKS[name](ctx)
            except Exception as error:  # noqa: BLE001 - a crash is a rejection, recorded with its type
                result[name] = [f"{name} raised {type(error).__name__}: {error}"]
    finally:
        vs = real
    return result


# ------------------------------------------------------------------------------------------------------------ gates


def gate_v1(ctx):
    require("V1", check_v1(ctx))
    return {"frozen_cases": len(ctx.freeze["chain_cases"]), "freeze_sha256": FREEZE_SHA256,
            "rows_reached": sorted(set(vs.STEPS) | {vs.NO_UNIQUE_RESULT}), "chain_cases": len(ctx.refs["chain"]),
            "interval_cases": len(ctx.refs["intervals"]),
            "known_answer": "DP-045 s8.5 under N3: GREATER_ASPECT;Venus (40 against Saturn's 30)"}


def gate_v2(ctx):
    require("V2", check_v2(ctx))
    return {"inputs": ctx.refs["candidates"]["lines"], "digest": ctx.refs["candidates"]["sha256"],
            "candidate_cases": len(ctx.freeze["candidate_cases"]), "multiplicity_cases": ["K8", "K9", "K10", "K12"]}


def gate_v3(ctx):
    require("V3", check_v3(ctx))
    return {"cases": ["K1", "K4", "K6", "K7", "K10", "K11", "K12", "interval touching 5", "interval above 5",
                      "no-aspect tie inside an interval"], "weak_limit": "5, inclusive", "precedence": "W first"}


def gate_v4(ctx):
    require("V4", check_v4(ctx))
    return {"vocabulary": len(vs.VALUES), "forbidden": list(FORBIDDEN)}


def gate_v5(ctx):
    require("V5", check_v5(ctx))
    if reaching_varshesh(ROOT):
        fail(f"V5: {reaching_varshesh(ROOT)} reaches VARSHESH_V1; nothing may")
    public = {name for name, value in vars(vs).items() if not name.startswith("_") and
              (inspect.isclass(value) or inspect.isfunction(value)) and value.__module__ == vs.__name__}
    if public != PUBLIC_CLASSES | set(PUBLIC_FUNCTIONS):
        fail(f"V5: the public API is not s5.7's: {sorted(public ^ (PUBLIC_CLASSES | set(PUBLIC_FUNCTIONS)))}")
    for name, parameters in PUBLIC_FUNCTIONS.items():
        if tuple(inspect.signature(getattr(vs, name)).parameters) != parameters:
            fail(f"V5: {name}'s parameters are not s5.7's")
    for name in PUBLIC_CLASSES - {"VarsheshError"}:
        cls = getattr(vs, name)
        if not dataclasses.is_dataclass(cls) or not cls.__dataclass_params__.frozen:
            fail(f"V5: {name} is not a frozen dataclass")
    imports = sorted(n for n in imported_names(SOURCE) if n.split(".")[0] not in sys.stdlib_module_names and n != "__future__")
    return {"imports": imports, "public_api": sorted(public), "no_engine_module_reaches_it": True}


def gate_v6(ctx):
    require("V6(a)", check_v6a(ctx))
    tallies = {}
    require("V6(b, c, d)", check_v6b(ctx, tallies))
    constructed = {}
    require("V6(e)", check_v6e(ctx, constructed))
    log = []
    require("V6(f)", check_v6f(ctx, log))
    targeted = ctx.refs["a2_targeted"]
    if [case["kind"] for case in targeted] != ["hadda", "decan", "ninth_part", "n3_band_edge"] or \
            not all(case["piecewise_contains"] and case["slope_rejects"] for case in targeted):
        fail(f"V6: ADR-0156 s10's A2 (ii) targeted boundary checks do not hold: {targeted}")
    return {"births": BIRTHS, "holdout": f"seed {independent.SEED}, label {independent.LABEL}", "states": tallies["counts"],
            "year_lord_stable": tallies["year_lord_stable"], "outputs": sum(tallies["counts"].values()),
            "floors": {"year_lord": MIN_YEAR_LORD_STABLE, "outputs": MIN_STABLE},
            "scan": "birth times across the natal window, each paired with its return instant by linear interpolation of "
                    "[r0, r1], at most 30 seconds a sample, and the recorded birth itself",
            "at_recorded": "equal to the validator's where every sign and horizon margin exceeds 0.01 degree and every "
                           "strength and value gap 0.001; the trace exact on the stored longitudes and, on every RECORDED "
                           "trace, within the P2 and P3 validators' piecewise bounds about the validator's positions "
                           "(ADR-0156 s10, H3); place and aspect equal where the sign-cusp margin is clear",
            "a2_targeted": targeted,
            "constructed": constructed, "refused": log}


DRISHTI = {"Mars": {4, 7, 8}, "Jupiter": {5, 7, 9}, "Saturn": {3, 7, 10}}


#: NC7's Parashari drishti, per planet, as ADR-0156 s5.11 freezes it: every planet the 7th; Mars also the 4th and 8th, Jupiter
#: the 5th and 9th, Saturn the 3rd and 10th (counted from the candidate, as the place is).
NC7_SOURCE = [
    ("WEAK_LIMIT = Fraction(5)\n",
     "WEAK_LIMIT = Fraction(5)\n_DRISHTI = {'Mars': (4, 7, 8), 'Jupiter': (5, 7, 9), 'Saturn': (3, 7, 10)}\n"),
    ("tajika_aspect.place(30 * sign, 30 * lagna) in tajika_aspect.ASPECT_PLACES\n                                    for sign in chosen))",
     "tajika_aspect.place(30 * sign, 30 * lagna) in _DRISHTI.get(_p, (7,))\n"
     "                                    for _p, sign in zip(planets, chosen)))"),
    ("        aspects[planet] = where in tajika_aspect.ASPECT_PLACES\n",
     "        aspects[planet] = where in _DRISHTI.get(planet, (7,))\n"),
]


def n2_binding():
    """NC12: N2 (DP-045 s8.5) in place of N3 for the greater aspect."""

    def aspect_value(aspecting, aspected):
        d = (F(aspected) - F(aspecting)) % 360
        return types.SimpleNamespace(value=aspect_validator.n2(d))

    return types.SimpleNamespace(place=tajika_aspect.place, ASPECT_PLACES=tajika_aspect.ASPECT_PLACES,
                                 aspect_value=aspect_value, value_interval=tajika_aspect.value_interval)


NEGATIVE_CONTROLS = (
    ("NC1 L1a at equal strength: the Sun's sign lord by day, the Moon's by night", ["V1", "V3"],
     {"replacements": [("        best = max(v[planet] for planet in tied)\n",
                        "        return done(\"GREATER_ASPECT\", roles[\"day_night_lord\"])\n"
                        "        best = max(v[planet] for planet in tied)\n")]}),
    ("NC2 W dropped", ["V1", "V3"], {"replacements": [("    if not strong:\n", "    if False:\n")]}),
    ("NC3 W after L1 step 1 (only when none aspects)", ["V3"],
     {"replacements": [("    if not strong:\n", "    if not strong and not aspecting:\n")]}),
    ("NC4 W exclusive (< 5)", ["V3"],
     {"replacements": [("    strong = [planet for planet in planets if s[planet] > WEAK_LIMIT]\n",
                        "    strong = [planet for planet in planets if s[planet] >= WEAK_LIMIT]\n")]}),
    ("NC5 the no-aspect tie always to the Muntha lord", ["V3"],
     {"replacements": [("    if muntha_lord in tied:\n", "    if True:\n")]}),
    ("NC6 the no-aspect tie to the first tied candidate", ["V3"],
     {"replacements": [("    return done(NO_UNIQUE_RESULT, None)\n", "    return done(\"STRONGEST_NO_ASPECT\", tied[0])\n")]}),
    ("NC7 Parashari drishti in place of the places", ["V1"], {"replacements": NC7_SOURCE}),
    ("NC8 L2's order: the greatest aspect first, then strength", ["V1"],
     {"replacements": [("        top = max(s[planet] for planet in aspecting)\n        tied = [planet for planet in aspecting if "
                        "s[planet] == top]\n",
                        "        top = max(v[planet] for planet in aspecting)\n        tied = [planet for planet in aspecting if "
                        "v[planet] == top]\n")]}),
    ("NC9 candidates counted per role", ["V2"],
     {"replacements": [("        if roles[role] not in order:\n            order.append(roles[role])\n",
                        "        order.append(roles[role])\n")]}),
    ("NC10 the day and night lords exchanged", ["V2"],
     {"replacements": [('("day_night_lord", lord[sun] if day_night == "day" else lord[moon])',
                        '("day_night_lord", lord[moon] if day_night == "day" else lord[sun])')]}),
    ("NC11 possible values from the interval ends only", ["V1", "V6e"],
     {"replacements": [("    muntha_lord = roles[\"muntha_lord\"]\n    found = set()\n",
                        "    lows = choose(roles, {p: s[p][0] for p in planets}, flags, {p: v[p][0] for p in v})\n"
                        "    highs = choose(roles, {p: s[p][1] for p in planets}, flags, {p: v[p][1] for p in v})\n"
                        "    return frozenset({lows.value, highs.value})\n"
                        "    muntha_lord = roles[\"muntha_lord\"]\n    found = set()\n")]}),
    ("NC12 N2 in place of N3 for the greater aspect", ["V1"], {"patches": {"tajika_aspect": "N2"}}),
    ("NC14 an import of engine.parashari.drishti planted", ["V5"],
     {"replacements": [("from engine.varshaphal.record import VarshaRecordError\n",
                        "from engine.varshaphal.record import VarshaRecordError\nfrom engine.parashari import drishti  # noqa\n")],
      "compile": False}),
    ("NC15 L2's final line as the value for no unique result", ["V4"],
     {"replacements": [('NO_UNIQUE_RESULT = "NO_UNIQUE_RESULT"\n', 'NO_UNIQUE_RESULT = "NO_RULER_DEATH_PREDICTED"\n')]}),
    ("NC16 the P2 component's identity replaced by the base's in the lineage", ["V6a"],
     {"replacements": [("dignity_component=dignity.identity,", "dignity_component=annual.identity,")]}),
)


def build_control(spec):
    patches = {}
    for key, value in spec.get("patches", {}).items():
        patches[key] = {"N2": n2_binding}[value]()
    if spec.get("compile") is False:
        text = SOURCE
        for old, new in spec["replacements"]:
            text = text.replace(old, new)
        module = types.ModuleType(f"varshesh_source_only_{next(_COUNTER)}")
        module.__source_text__ = text
        return module
    return variant(spec.get("replacements", ()), patches)


def planted_tree(name, text):
    """A copy of engine/ with one more module, named `name`, holding `text` (NC17 and NC18)."""

    folder = tempfile.mkdtemp(prefix="varshesh_nc_")
    root = Path(folder)
    shutil.copytree(ROOT / "engine", root / "engine", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    (root / "engine" / "varshaphal" / name).write_text(text, encoding="utf-8", newline="\n")
    return root


def load_certifier(name, source=None):
    """A prior certifier as a module: its own file, or `source` (a modified copy) compiled under its file name so its ROOT holds."""

    path = ROOT / "scripts" / f"{name}.py"
    if source is None:
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
        return mod
    mod = types.ModuleType(f"{name}_control")
    mod.__file__ = str(path)
    exec(compile(source, str(path), "exec"), mod.__dict__)  # noqa: S102 - the certifier's own source, one call removed
    return mod


def run_reach(mod, root):
    """(exit code, printed output, returned modules) of the certifier's own enforce_reach(root): 0 when it returns."""

    printed = io.StringIO()
    try:
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(printed):
            reaching = mod.enforce_reach(root)
    except SystemExit as stop:
        return stop.code, printed.getvalue(), None
    return 0, printed.getvalue(), reaching


def without_fail(name):
    """The certifier's source with the one `fail(` call inside enforce_reach removed (the control of NC17 and NC18)."""

    source = (ROOT / "scripts" / f"{name}.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "enforce_reach")
    calls = [node for node in ast.walk(function) if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "fail"]
    if len(calls) != 1:
        fail(f"V7: {name}'s enforce_reach has {len(calls)} fail calls, not one")
    lines = source.splitlines(keepends=True)
    call = calls[0]
    statement = next(node for node in ast.walk(function) if isinstance(node, ast.Expr) and node.value is call)
    indent = " " * statement.col_offset
    lines[statement.lineno - 1:statement.end_lineno] = [f"{indent}pass  # control: the rejection removed\n"]
    return "".join(lines)


def scan_control(certifier, module_text):
    """NC17 and NC18 (ADR-0156 s7, with s10's H2): the prior certifier's own enforce_reach, the function its gate calls, on the
    live tree (it must return the declared consumer) and on a tree with a planted importer (it must exit 3, naming it); then the
    same planted call on a copy of the certifier with that function's fail call removed (it must return: the control's control)."""

    mod = load_certifier(certifier)
    live = run_reach(mod, ROOT)
    control = load_certifier(certifier, without_fail(certifier))
    root = planted_tree("planted_importer.py", module_text)
    try:
        planted = run_reach(mod, root)
        uncontrolled = run_reach(control, root)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    planted_name = "engine/varshaphal/planted_importer.py"
    return {"live_accepted": live[0] == 0 and live[2] == sorted(mod.DECLARED_CONSUMERS),
            "planted_rejected": planted[0] == 3 and planted_name in planted[1] and "CERTIFICATION FAIL" in planted[1],
            "without_fail_returns": uncontrolled[0] == 0 and planted_name in (uncontrolled[2] or []),
            "planted_exit": planted[0], "planted_message": planted[1].strip()}


def gate_v7(ctx):
    rejected = {}
    for label, gates, spec in NEGATIVE_CONTROLS:
        control = build_control(spec)
        result = checks(control, ctx, gates)
        missed = [name for name in gates if not result[name]]
        if missed:
            fail(f"V7: {label} is not rejected by {missed}")
        rejected[label] = {name: len(result[name]) for name in gates}
    if not any(label == "a hand-built base: an identity with no stored record" for label, _k, _m in REFUSALS) or \
            check_v6f(ctx):
        fail("V7: NC13 (a hand-built base) is not refused by V6(f)")
    rejected["NC13 a hand-built base"] = {"V6f": 1}
    for nc, certifier, text in (
            ("NC17 an import of tajika_aspect planted in another engine module", "certify_tajika_aspect",
             "from engine.varshaphal import tajika_aspect  # planted\n"),
            ("NC18 an import of tajika_dignity planted in another engine module", "certify_tajika_dignity",
             "from engine.varshaphal import tajika_dignity  # planted\n")):
        result = scan_control(certifier, text)
        if not (result["live_accepted"] and result["planted_rejected"] and result["without_fail_returns"]):
            fail(f"V7: {nc}: enforce_reach accepts the live tree {result['live_accepted']}, rejects the planted "
                 f"{result['planted_rejected']}; with its fail call removed it returns {result['without_fail_returns']}")
        rejected[nc] = {"A5" if "aspect" in certifier else "G2": result["planted_exit"],
                        "message": result["planted_message"], "without_fail": "returned, not rejected"}
    return {"controls": len(rejected), "rejected_by": rejected}


def gate_calls_reach(source, gate):
    """V8 (ADR-0156 s10, H2): by syntax tree, the prior certifier's gate assigns enforce_reach(ROOT)'s result, and enforce_reach
    scans `root` with reaching_modules and holds the fail branch, so NC17 and NC18 exercise the gate's own rejection path."""

    tree = ast.parse(source)
    functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
    if gate not in functions or "enforce_reach" not in functions:
        return False

    def call(node, function, argument):
        return isinstance(node, ast.Call) and getattr(node.func, "id", None) == function and not node.keywords and \
            [getattr(a, "id", None) for a in node.args] == [argument]

    assigned = any(isinstance(node, ast.Assign) and call(node.value, "enforce_reach", "ROOT") for node in ast.walk(functions[gate]))
    enforce = functions["enforce_reach"]
    scans = any(call(node, "reaching_modules", "root") for node in ast.walk(enforce))
    fails = sum(1 for node in ast.walk(enforce) if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "fail") == 1
    return assigned and scans and fails


def gate_v8():
    for name, gate in (("certify_tajika_aspect", "gate_a5"), ("certify_tajika_dignity", "gate_g2")):
        source = (ROOT / "scripts" / f"{name}.py").read_text(encoding="utf-8")
        if not gate_calls_reach(source, gate):
            fail(f"V8: {name}'s {gate} does not call enforce_reach(ROOT), or enforce_reach is not the enforced scan")
        # The check's own control: the gate's pre-H2 form (its own scan, beside the enforced function) must be rejected.
        if source.count("    reaching = enforce_reach(ROOT)\n") != 1 or \
                gate_calls_reach(source.replace("    reaching = enforce_reach(ROOT)\n", "    reaching = reaching_modules(ROOT)\n"), gate):
            fail(f"V8: the enforce_reach check does not reject {name}'s {gate} scanning on its own")
    p3_pins = literal("scripts/certify_tajika_aspect.py", "PINS")
    p2_folders = literal("scripts/certify_tajika_dignity.py", "FOLDER_PINS")
    pins = {**p3_pins, **p2_folders, **PINS}
    for path, blob in pins.items():
        if support._git_blob_id((ROOT / path).read_bytes()) != blob:
            fail(f"V8: {path} differs from its pin (main db7aa38 or ADR-0156 s7's re-pin; raw bytes)")
    for folder in ("engine/evidence", "engine/convergence"):
        present = {path.relative_to(ROOT).as_posix() for path in (ROOT / folder).rglob("*")
                   if path.is_file() and "__pycache__" not in path.parts}
        if present != {path for path in p2_folders if path.startswith(folder + "/")}:
            fail(f"V8: {folder} differs in its files from its pins")
    data = json.loads(MUTATIONS.read_text(encoding="utf-8"))
    module_digest = hashlib.sha256(MODULE.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    if data["module_sha256"] != module_digest or data["runner_sha256"] != sha256(MUTATION_RUNNER):
        fail("V8: the committed mutation results are not for this module and runner")
    unresolved = [r["id"] for r in data["results"] if not (r["killed"] or r.get("equivalent_proof"))]
    if data["count"] < MIN_MUTANTS or len(data["results"]) != data["count"] or unresolved or not data["baseline_passed"]:
        fail(f"V8: the mutation audit is incomplete: {data['count']} mutants, unresolved {unresolved}")
    return {"pinned_files": len(pins), "pins_commit": PINS_COMMIT,
            "re_pinned": ["engine/tests/test_tajika_aspect.py", "scripts/certify_tajika_aspect.py",
                          "engine/tests/test_tajika_dignity.py", "scripts/certify_tajika_dignity.py"],
            "reach_gates": {"gate_a5": "enforce_reach(ROOT)", "gate_g2": "enforce_reach(ROOT)",
                            "control": "each gate's pre-H2 form (reaching_modules(ROOT)) rejected"},
            "mutants": data["count"], "killed": sum(1 for r in data["results"] if r["killed"]),
            "equivalent": [r["id"] for r in data["results"] if not r["killed"]],
            "regression": "every certifier, validator and pytest: the CI run and the local regression record (ADR-0156)"}


# ------------------------------------------------------------------------------------------------------------- main


def main():
    tee = support.start_transcript()
    preconditions = support.preflight()
    ctx = Context()
    try:
        gates = {
            "V1_chain": gate_v1(ctx),
            "V2_candidate_multiplicity": gate_v2(ctx),
            "V3_no_aspect_and_all_weak": gate_v3(ctx),
            "V4_no_death": gate_v4(ctx),
            "V5_isolation": gate_v5(ctx),
            "V6_component_lineage_and_stability": gate_v6(ctx),
            "V7_negative_controls": gate_v7(ctx),
            "V8_non_invasiveness_and_mutation": gate_v8(),
        }
    finally:
        ctx.close()
    report = {
        "schema": "varshesh_v1_certification",
        "adr": "ADR-0156",
        "date": str(date.today()),
        "scope": ("VARSHESH_V1 (engine/varshaphal/varshesh.py; ADR-0156 s5): the five year-lord candidates of W2 ST 1.62; the "
                  "aspect to the Varsha Lagna by place and the greater aspect by D7's N3 to its degree (TAJIKA_ASPECT_V1); "
                  "the pancavargi strength (TAJIKA_DIGNITY_V1, F4); the chain D8 = L1 with W (every candidate at most 5) "
                  "first and P4-T for the no-aspect tie, every step recorded; and an unpersisted component record of a "
                  "verified VARSHA_RECORD_V1 annual base naming the P2 and P3 components issued from it, its six outputs "
                  "proved STABLE across the birth-time interval or UNKNOWN with a sound possible set."),
        "holdout_seed": independent.SEED,
        "gates": gates,
        "explicit_non_claims": [
            "certified support pending the CEO's checkpoint and the owner's ratification; no P4 certification PASS is "
            "claimed by the builder",
            "not a reading: the year lord is computed, not interpreted; no prediction, timing or confidence; W1 printed "
            "461's final line has no value; duruhpha is not applied",
            "not L1a, L2 or L3; W's precedence is ADR-0156 s3's reading of W2's commentary, and step 3 is L1 as read",
            "every strength-derived output depends on F4 (D9, low source-selection confidence)",
            "the possible set is sound, not tight: strengths and values of different planets are treated as independent",
            "W2 was read by one reader; the CEO's selection rules are read as s1's, pending the CEO's confirmation",
            "ADR-0156 s7 (Amendment A1) changes P2's and P3's isolation scans to admit exactly this module",
            "UNKNOWN is not UNSTABLE; the component record is not persisted",
            "P5 and P6 are not authorized; synthetic births only; no real record",
        ],
        "environment": {"python": sys.version.split()[0]},
        "preconditions": preconditions,
        "result": "PASS",
    }
    out = support.emit(report, "VARSHESH_V1_certification.json", "varshesh", tee)
    g = report["gates"]
    print("=" * 60)
    print("VARSHESH_V1 CERTIFICATION")
    print("=" * 60)
    print(f"V1 chain           : {g['V1_chain']['frozen_cases']} frozen; {g['V1_chain']['chain_cases']} chain; "
          f"{g['V1_chain']['interval_cases']} interval cases")
    print(f"V2 candidates      : {g['V2_candidate_multiplicity']['inputs']} inputs")
    print(f"V3 paths           : {len(g['V3_no_aspect_and_all_weak']['cases'])} cases")
    print(f"V4 vocabulary      : {g['V4_no_death']['vocabulary']} values")
    print(f"V5 isolation       : imports {g['V5_isolation']['imports']}")
    print(f"V6 component       : {g['V6_component_lineage_and_stability']['states']}; year_lord STABLE "
          f"{g['V6_component_lineage_and_stability']['year_lord_stable']}; "
          f"{len(g['V6_component_lineage_and_stability']['refused'])} refusals")
    print(f"V7 controls        : {g['V7_negative_controls']['controls']} rejected")
    print(f"V8 non-invasiveness: {g['V8_non_invasiveness_and_mutation']['pinned_files']} files pinned; "
          f"{g['V8_non_invasiveness_and_mutation']['mutants']} mutants, {g['V8_non_invasiveness_and_mutation']['killed']} killed")
    print("archived           :", out.relative_to(ROOT).as_posix())
    print("RESULT             : PASS (the builder's run; the verdict is the CEO's)")


if __name__ == "__main__":
    main()
