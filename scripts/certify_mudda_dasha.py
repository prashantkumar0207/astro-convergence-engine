"""MUDDA_DASHA_V1 CERTIFICATION RUNNER (ADR-0158 s5: the rules, the Y1 solver, the TF seed cells and enclosures, M1 to M11, NC1 to
NC20 and MU1 to MU32 frozen at eb84c5e before this file existed; s6's Erratum E1 to M5(b)).

Regenerates certification/MUDDA_DASHA_V1_certification.json FROM SCRATCH on every run; the stored JSON is never accepted as proof.
The holdout's expected values come from the independent validator, run as its own process with the engine never imported; the
hermetic baseline (M6) and the constructed births (M5) are the validator's, committed before the holdout was drawn. Every gate
check takes the module under test as an argument, so the negative controls (M10) and the mutation runner
(reports/mudda_dasha_v1/mutations.py) run the same checks against substituted copies. Synthetic only. Exit 0 = PASS, 3 = FAIL.
"""

import ast
import contextlib
import dataclasses
import hashlib
import importlib.util
import inspect
import io
import itertools
import json
import math
import random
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

import validate_mudda_dasha_holdout as independent  # noqa: E402
from engine.dasha.tables import NAK_SPAN  # noqa: E402
from engine.dasha.vimshottari import vimshottari_from_snapshot  # noqa: E402
from engine.evidence.entity import (  # noqa: E402
    ChartCandidate, DataClass, EntityKind, OriginCertainty, OriginMoment, Person, RecordProvenance, Shape)
from engine.evidence.store import EntityStore  # noqa: E402
from engine.astronomy.profile import PARASHARI_LAHIRI  # noqa: E402
from engine.transits.crossing import TIME_TOLERANCE_DAYS, find_crossings  # noqa: E402
from engine.transits.solar_return import natal_parent  # noqa: E402
from engine.varshaphal import mudda_dasha as md  # noqa: E402
from engine.varshaphal import record  # noqa: E402
from engine.varshaphal.record import VARSHAPHAL_TAJIKA, bind, issue  # noqa: E402
from engine.varshaphal.store import VarshaphalStore  # noqa: E402

F = Fraction
TAU = TIME_TOLERANCE_DAYS
BIRTHS = 24
MIN_YEAR_LORD_STABLE = 20
MIN_ENCLOSED = F(97, 100)
MIN_MUTANTS = 30
MODULE = ROOT / "engine" / "varshaphal" / "mudda_dasha.py"
TESTS = ROOT / "engine" / "tests" / "test_mudda_dasha.py"
OUT = ROOT / "reports" / "mudda_dasha_v1"
FREEZE = OUT / "freeze.json"
DERIVE = OUT / "derive_freeze.py"
BASELINE = OUT / "baseline.json"
MUTATIONS = OUT / "mutations.json"
MUTATION_RUNNER = OUT / "mutations.py"
#: ADR-0158 s5 (freeze.json, derive_freeze.py) and a396931 (baseline.json, committed before the holdout was drawn;
#: ADR-0158 s7 E2 normalized its line endings from CRLF to LF and changed no other byte).
FREEZE_SHA256 = "5ada0bf0337a3582d7916a013db685f9c9ff7c5e2d6e040abdc3c980b4b3b4a5"
DERIVE_SHA256 = "c931ff1fa991ea26c0c50936ff0167182c1a2d72d76cb15cad6d2abcad727b0c"
BASELINE_SHA256 = "0f0ced1844fc65b6b3a0aa04918173bc5fd0c370fe14b672b1318e9b6e404fca"
FRACTION_TOLERANCE = 1e-8
INSTANT_TOLERANCE = 4 * TAU
CENTRAL_MARGIN = 0.01
ULP = F(1, 2 ** 52)
FRACTIONS = (F(0), F(1, 4), F(1, 2), F(2, 3), F(3, 4), F(1), ULP, 1 - ULP)
LORDS = independent.LORDS

PUBLIC_CLASSES = {"MuddaDashaError", "Span", "Hierarchy", "Boundary", "SeedCell", "MuddaState", "Membership", "MuddaComponent"}
PUBLIC_FUNCTIONS = {"nakshatra_lord": ("nakshatra",), "year_lord": ("nakshatra", "completed_years"),
                    "boundary_offsets": ("nakshatra", "completed_years"),
                    "hierarchy": ("nakshatra", "completed_years", "fraction"), "locate": ("tree", "offset"),
                    "issue_component": ("store", "entities", "base"), "membership": ("component", "julian_day"),
                    "component_payload": ("component",)}
ALLOWED_ENGINE_IMPORTS = {"engine.astronomy.profile", "engine.dasha.tables", "engine.dasha.vimshottari",
                          "engine.transits.crossing", "engine.transits.solar_return", "engine.varshaphal",
                          "engine.varshaphal.record"}
FORBIDDEN_PREFIXES = ("engine.parashari", "engine.astrology", "engine.kp", "engine.interpretation", "engine.convergence",
                      "engine.varshaphal.tajika_dignity", "engine.varshaphal.tajika_aspect", "engine.varshaphal.varshesh")
COMPONENT_FIELDS = {"type", "base", "capability", "version", "profile", "choices", "completed_years", "natal_interval",
                    "return_julian_day", "return_interval", "next_return_julian_day", "next_return_interval", "states",
                    "cells", "at_recorded_birth"}

#: M11: git blobs at main 4b9c689 (P5's integration base) of P4, VIMSHOTTARI_V1, and the P1 and SOLAR_RETURN_V1 files not in the
#: chain below. P1's modules, P2, P3, SOLAR_RETURN_V1's module, the crossing kernel, the astronomy layer and the CONVERGENCE and
#: evidence files come through P4's, P3's and P2's own pin sets, read from their certifiers (each pinned here or in the chain), so
#: the lists cannot drift apart. P1's certifier is excepted: s5.7 amends its R8.
PINS = {
    "engine/dasha/README.md": "8dd724f81e9a78c6a2d80de435905d381ace1eef",
    "engine/dasha/__init__.py": "35606f2fd7c1400ff920996578024fe214522a43",
    "engine/dasha/profile.py": "a819375618e3b66d0e2cbb5f9f2cb1fcaeef85b4",
    "engine/dasha/tables.py": "c5fc437b2baccab647956cbbfb552f856d532316",
    "engine/dasha/vimshottari.py": "5422e015b8f59d197c3e4eaed03883c2621e81ed",
    "engine/tests/test_solar_return.py": "25b41ae63bf3b7ed6190f044e9188609651ba9b0",
    "engine/tests/test_transit_crossing.py": "667a597ed4504ab4c3d0fcd10bbebffeea1f31d5",
    "engine/tests/test_assurance_as02_as04_crossing.py": "3432f93b81463f3e6284d03e078be84aa80420c2",
    "engine/tests/test_varsha_record.py": "23aa0c7a5a6b2b1aec1d3b0f6634221dae45aeb0",
    "engine/tests/test_varshesh.py": "98c110d586f5bef0460ab7d789839762536d7b89",
    "engine/tests/test_vimshottari_boundary_proximity_indicator.py": "6591d838f2111fdb32677d37afb1d243b5d147e1",
    "engine/tests/test_vimshottari_certification.py": "1d5e953ee4056db818e476753cf84c3fa35ed0b2",
    "engine/tests/test_vimshottari_consistency.py": "d746b3338f46423e9b95efa4ef5a061deb768099",
    "engine/tests/test_vimshottari_h08_boundary_convention.py": "8c2d0db8ab3bc819130c40f048096006d7b1c3e2",
    "engine/tests/test_vimshottari_hermetic_baseline.py": "8dbee2da7543df51c85f921208a62574603f87e8",
    "engine/tests/test_vimshottari_invariants.py": "c4e89afa4910d32a0d8c59079178e09935a9ea96",
    "engine/tests/test_vimshottari_m02_boundary_holdout.py": "fa8d42966f2f3035e248db7a82a674a91446248b",
    "engine/tests/test_vimshottari_profile_allow_list.py": "4503fb5a865752a52d0466ad6da1df06c1f5b729",
    "engine/tests/test_vimshottari_table_identity.py": "095767ba0356ffa134e614dec7cdc810352fc9fb",
    "engine/varshaphal/varshesh.py": "64065b941a85537aa0a07687d10b34e47f2e8f21",
    "reports/varshesh_v1/freeze.json": "0b71048d3745d49924a4eb6cbd6b7a36e6f037c7",
    "reports/varshesh_v1/mutations.json": "b3d9f452ed20d1632e353aae141472d94294683b",
    "reports/varshesh_v1/mutations.py": "a587ead546dfb3d6ed171ee5a0945b564d116a53",
    "scripts/certify_solar_return.py": "835eaf1dcf61782879efc44dc665b5435317308a",
    "scripts/certify_varshesh.py": "ad13e4f5888c03d5f72d74ec07e008c3f06a29da",
    "scripts/certify_vimshottari.py": "465f7fd92669aacf4af136421ae9dce7d2d33ac4",
    "solar_return_references.py": "5dc078872053b9d8a3b2a0768a9ed7e7b0ec51a7",
    "validate_solar_return_holdout.py": "4a1b964e3a2e84db90a459fc4ed73bf6cc6b94c6",
    "validate_varsha_record_holdout.py": "2ec55fc1c6622d67c6c0b5ff980f6a8d8a44848d",
    "validate_varshesh_holdout.py": "1674e04a77c21dff195d3d7f02f0f15a526b51bc",
    "validate_vimshottari_holdout.py": "5fd200571ddb033dac6124c9b5568be153e56992",
}
PINS_COMMIT = "4b9c689c5d6cd470baaaf671044d6547280b3a06"
PROVENANCE = RecordProvenance(source="synthetic certifier fixture", method="constructed", schema_version="h1-v2")


def fail(message):
    print("MUDDA_DASHA_V1 CERTIFICATION FAIL:", message)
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
    fail(f"M11: {name} not found in {path}")
    return None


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
        self.folder = tempfile.TemporaryDirectory(prefix="mudda_")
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
    return owner, issue(fixture.store, fixture.entities, binding.identity, item["years"], VARSHAPHAL_TAJIKA)


def row_counts(store):
    raw = sqlite3.connect(f"file:{store.path}?mode=ro", uri=True)
    try:
        tables = [r[0] for r in raw.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
        return {t: raw.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0] for t in tables}  # noqa: S608 - own schema
    finally:
        raw.close()


def refusal_fixture(item):
    """M9(e): a held base, a relabelled coherent forgery, a tampered stored base and a superseded base, in their own stores."""

    fx = Fixture()
    _owner, base = issued(fx, item)
    held = record._load_base(fx.store, fx.entities, base.identity)[0]
    values = {field.name: getattr(held, field.name) for field in dataclasses.fields(held) if field.name != "identity"}
    other = fx.entities.persist(person(chart(item["local"], item["latitude"], item["longitude"]))).value
    years = item["years"] % 119 + 1
    values.update(completed_years=years, varsha_number=years + 1, entity=other)
    relabelled, payload = record._seal(record.AnnualBase, values)
    fx.store._put_base(relabelled.identity, relabelled.binding, years, payload)
    _owner2, tampered = issued(fx, dict(item, latitude=item["latitude"] / 2.0))
    owner3, superseded_base = issued(fx, dict(item, latitude=item["latitude"] / 3.0))
    fx.entities.append_revision(owner3, person(chart(item["local"], item["latitude"] / 3.0, item["longitude"] + 1.0)),
                                "synthetic correction")
    raw = sqlite3.connect(str(fx.store.path), isolation_level=None)
    raw.execute("DROP TRIGGER bases_no_update")
    text = fx.store._base_payload(tampered.identity).replace('"VARSHA_RECORD_V1"', '"VARSHA_RECORD_V9"')
    raw.execute("UPDATE annual_bases SET payload = ? WHERE identity = ?", (text, tampered.identity))
    raw.close()
    stray = hashlib.sha256(b"a hand-built base with no stored record behind it").hexdigest()
    return {"fixture": fx, "base": base.identity, "held": held, "relabelled": relabelled.identity,
            "tampered": tampered.identity, "superseded": superseded_base.identity, "stray": stray}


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
    name = f"mudda_dasha_variant_{next(_COUNTER)}"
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
    result = subprocess.run([sys.executable, str(ROOT / "validate_mudda_dasha_holdout.py"), "--references"],
                            capture_output=True, text=True)
    if result.returncode != 0:
        fail(f"the validator's reference run failed: {result.stderr[-400:]}")
    data = json.loads(result.stdout)
    if data["engine_imported"] is not False or data["seed"] != independent.SEED or len(data["results"]) != BIRTHS:
        fail("the references were not produced apart from the engine, from the frozen seed, in full")
    return data["results"]


class Context:
    """The references, the baseline, the constructed births, the issued bases and the refusal fixture: built once, before any
    engine output is compared, and shared by the gates, the negative controls and the mutation runner."""

    def __init__(self):
        swe.set_ephe_path(str(ROOT))
        for path, digest in ((FREEZE, FREEZE_SHA256), (DERIVE, DERIVE_SHA256), (BASELINE, BASELINE_SHA256)):
            if sha256(path) != digest:
                fail(f"{path.relative_to(ROOT).as_posix()} does not hash to its recorded value")
        self.freeze = json.loads(FREEZE.read_text(encoding="utf-8"))
        hermetic = json.loads(BASELINE.read_text(encoding="utf-8"))
        if hermetic["engine_imported"] is not False:
            fail("the baseline was not produced apart from the engine")
        self.refs = references()
        self.fx = Fixture()
        groups = {"holdout": [dict(item) for item in self.refs],
                  "baseline": [dict(item, precision="second", certainty="reported", years=item["completed_years"])
                               for item in hermetic["baseline"]],
                  "constructed": [dict(item, certainty="reported") for item in hermetic["constructed"]]}
        self.bases = {name: [(item, issued(self.fx, item)[1]) for item in items] for name, items in groups.items()}
        self.refusals = refusal_fixture(groups["holdout"][0])
        self.cache = {}
        self.first_only = False
        self.facts = {}
        for name, pairs in self.bases.items():
            for item, base in pairs:
                parent = natal_parent(base.natal_julian_day, item["latitude"], item["longitude"])
                seed = vimshottari_from_snapshot(parent.snapshot, depth=1)
                self.facts[base.identity] = {
                    "sun": F(parent.snapshot.sidereal_planets["Sun"].longitude),
                    "seed": (seed.seed_nakshatra_number, seed.seed_boundary_convention, seed.seed_nakshatra_boundary_arcsec),
                    "arc_fraction": seed.seed_elapsed_fraction,
                    "ends": tuple(F(natal_parent(t, item["latitude"], item["longitude"]).snapshot.sidereal_planets["Sun"]
                                    .longitude) for t in base.natal_interval)}
        self.enclosures = {}

    def close(self):
        self.fx.close()
        self.refusals["fixture"].close()


def components(ctx, group):
    """(item, base, component) for a group, issued by the module under test (cached per module)."""

    key = (id(md), group)
    if key not in ctx.cache:
        ctx.cache[key] = [(item, base, md.issue_component(ctx.fx.store, ctx.fx.entities, base.identity))
                          for item, base in ctx.bases[group]]
    return ctx.cache[key]


def stop(ctx, found):
    return bool(found) and ctx.first_only


# ------------------------------------------------------------------------------------------------------- gate checks


def sums(tree, label):
    """s5.2: ten periods summing to 360, ninety subperiods each nine summing to their period, contiguous, by Fraction equality."""

    if len(tree.periods) != 10 or len(tree.subperiods) != 90:
        return [f"{label}: {len(tree.periods)} periods and {len(tree.subperiods)} subperiods"]
    found = []
    if tree.periods[0].start != 0 or tree.periods[-1].end != 360 or sum(p.end - p.start for p in tree.periods) != 360:
        found.append(f"{label}: the periods do not run 0 to 360")
    for p, period in enumerate(tree.periods):
        subs = tree.subperiods[9 * p:9 * p + 9]
        if sum(s.end - s.start for s in subs) != period.end - period.start or subs[0].start != period.start or \
                subs[-1].end != period.end or any(s.period_lord != period.lord or s.kind != period.kind for s in subs):
            found.append(f"{label}: period {p}'s subperiods do not make it")
    spans = list(tree.subperiods)
    if any(a.end != b.start for a, b in zip(spans, spans[1:])) or any(s.end < s.start for s in spans):
        found.append(f"{label}: the subperiods are not contiguous and ordered")
    return found + rules(tree, label)


def rules(tree, label):
    """Every span's lord, kind and length as the validator builds them (its stepping, its days and W1's table read row-wise):
    the full periods their lords' days, the fragments (1 - f) L0 and f L0, each subperiod its cell scaled to its period. The
    sums above telescope to 360 whatever the lengths; this is what makes them the rule's."""

    first = independent.stepped_first_lord(tree.nakshatra, tree.completed_years)
    expected = independent.periods(first, tree.fraction)
    if tree.first_lord != first:
        return [f"{label}: the first lord {tree.first_lord}, not {first}"]
    found = []
    for p, (lord, kind, length, subs) in enumerate(expected):
        period = tree.periods[p]
        if (period.lord, period.kind, period.end - period.start) != (lord, kind, length):
            found.append(f"{label}: period {p} is not {lord} {kind} {length}")
        if [(s.lord, s.end - s.start) for s in tree.subperiods[9 * p:9 * p + 9]] != list(subs):
            found.append(f"{label}: period {p}'s subperiods are not W1's cells scaled to it")
    return found


def check_m1(ctx):
    """M1: every N and n 1 to 119 at the eight frozen fractions; each first lord at 200 seeded rationals; the holdout's
    recorded hierarchies."""

    found = []
    for nakshatra in range(1, 28):
        for years in range(1, 120):
            offsets = md.boundary_offsets(nakshatra, years)
            for f in FRACTIONS:
                tree = md.hierarchy(nakshatra, years, f)
                found += sums(tree, f"M1 N={nakshatra} n={years} f={f}")
                if len(offsets) != 91 or [a + b * f for a, b in offsets] != [s.start for s in tree.subperiods] + [F(360)]:
                    found.append(f"M1 N={nakshatra} n={years} f={f}: boundary_offsets are not the hierarchy's starts")
            if stop(ctx, found):
                return found
    rng = random.Random("ADR-0158 M1")
    for k in range(9):
        for _ in range(200):
            denominator = rng.randrange(1, 10 ** 12)
            f = F(rng.randrange(0, denominator + 1), denominator)
            found += sums(md.hierarchy(3, 9 + k, f), f"M1 first lord {k} f={f}")
        if stop(ctx, found):
            return found
    for item, base, component in components(ctx, "holdout"):
        recorded = dict(component.at_recorded_birth)
        if recorded["fraction"] is not None:
            found += sums(md.hierarchy(recorded["nakshatra"], base.completed_years, recorded["fraction"]),
                          f"M1 holdout {item['index']}")
    return found


def check_m2(ctx):
    """M2: Misra's closed form equals the natal lord stepped one lord a year (the validator's walk from Krttika), n 0 to 119."""

    found = []
    for nakshatra in range(1, 28):
        if md.nakshatra_lord(nakshatra) != independent.stepped_first_lord(nakshatra, 0):
            found.append(f"M2 the lord of nakshatra {nakshatra}")
        for years in range(0, 120):
            if md.year_lord(nakshatra, years) != independent.stepped_first_lord(nakshatra, years):
                found.append(f"M2 N={nakshatra} n={years}")
    for example in ctx.freeze["misra_examples"]:
        if md.year_lord(example["nakshatra"], example["completed_years"]) != example["first_lord"]:
            found.append(f"M2 W1's example n={example['completed_years']}")
    return found


def sexagesimal(text):
    days, ghatis = text.split(";")
    return F(int(days)) + F(int(ghatis), 60)


def full_span(tree, period, sub):
    return next((s for s in tree.subperiods if s.period_lord == period and s.kind == "full" and s.lord == sub), None)


def check_m3(ctx):
    """M3: W1's 81 cells (freeze.json, and the validator's second, row-wise transcription), K2, K3 and K5 to K7, exactly."""

    found = []
    for cell in ctx.freeze["w1_table"]:
        k = LORDS.index(cell["period"])
        tree = md.hierarchy(3, 9 + (k + 1) % 9, F(1, 2))
        span = full_span(tree, cell["period"], cell["subperiod"])
        expected = sexagesimal(cell["days_ghatis"])
        second = dict(independent.TABLE[cell["period"]])[cell["subperiod"]]
        if expected != second:
            found.append(f"M3 the two transcriptions differ at {cell['period']}/{cell['subperiod']}")
        if span is None or span.end - span.start != expected:
            found.append(f"M3 cell {cell['period']}/{cell['subperiod']}")
    for case in ctx.freeze["known_years"]:
        tree = md.hierarchy(case["nakshatra"], case["completed_years"], F(case["fraction"]))
        if len(tree.periods) != 10 or len(tree.subperiods) != 90:
            found.append(f"M3 {case['case']}: not ten periods and ninety subperiods")
            continue
        for p, expected in enumerate(case["periods"]):
            period = tree.periods[p]
            if (period.lord, period.kind, period.end - period.start) != (expected["lord"], expected["kind"], F(expected["length"])):
                found.append(f"M3 {case['case']} period {p}")
            subs = [[s.lord, s.end - s.start] for s in tree.subperiods[9 * p:9 * p + 9]]
            if subs != [[lord, F(v)] for lord, v in expected["subperiods"]]:
                found.append(f"M3 {case['case']} period {p}'s subperiods")
    return found


def window_of(base):
    return (base.return_interval[0], base.next_return_interval[1])


def check_m4(ctx):
    """M4: the year closes at SR(n + 1): P1's next return and its interval are the last boundary's; the module's solver and the
    kernel itself put S0's last occurrence in the window within next_return_interval and 2 TAU of the next return, and its
    first within return_interval and 2 TAU of the return."""

    found = []
    for item, base, component in components(ctx, "holdout") + components(ctx, "constructed"):
        label = f"M4 {item.get('index', item.get('label'))}"
        recorded = dict(component.at_recorded_birth)
        for c, cell in enumerate(component.cells):
            if cell.state != "ENCLOSED":
                continue
            first, last = cell.boundaries[0], cell.boundaries[-1]
            if (first.low, first.high) != tuple(base.return_interval) or (last.low, last.high) != tuple(base.next_return_interval):
                found.append(f"{label}: cell {c}'s year ends are not P1's return intervals")
            if c == recorded["cell"] and (first.nominal != base.return_julian_day or last.nominal != base.next_return_julian_day):
                found.append(f"{label}: the recorded cell's year does not run from P1's return to its next return")
        s0, window = ctx.facts[base.identity]["sun"], window_of(base)
        end, _why = md._sun_at(s0, F(360), md._nearest, window)
        start, _why0 = md._sun_at(s0, F(0), md._nearest, window)
        if end is None or not base.next_return_interval[0] <= end <= base.next_return_interval[1] or \
                abs(end - base.next_return_julian_day) > 2 * TAU:
            found.append(f"{label}: the solver's S0 at offset 360 is not the next return")
        if start is None or not base.return_interval[0] <= start <= base.return_interval[1] or \
                abs(start - base.return_julian_day) > 2 * TAU:
            found.append(f"{label}: the solver's S0 at offset 0 is not the return")
        events = find_crossings("Sun", float(s0), window[0], window[1], PARASHARI_LAHIRI)
        if len(events) != 2 or abs(events[-1].julian_day - base.next_return_julian_day) > 2 * TAU or \
                not base.next_return_interval[0] <= events[-1].julian_day <= base.next_return_interval[1]:
            found.append(f"{label}: the kernel's last crossing of S0 is not within the next return's interval and 2 TAU")
        if stop(ctx, found):
            break
    return found


def check_m5(ctx):
    """M5 (a) to (e), on the constructed births and the holdout (s5.9; (b) as s6's E1)."""

    found = []
    for item, base, component in components(ctx, "constructed"):
        label = f"M5 {item['label']}"
        states = {state.output: state for state in component.states}
        u0, u1 = base.natal_interval
        if item["straddles"]:
            if states["seed.nakshatra"].state != "UNSTABLE" or states["year_lord"].state != "UNSTABLE" or \
                    len(component.cells) != 2 or [cell.nakshatra for cell in component.cells] != item["nakshatras"] or \
                    sorted(states["seed.nakshatra"].values) != item["nakshatras"]:
                found.append(f"{label} (a): not UNSTABLE with the two scanned nakshatras")
                continue
            a, b = component.cells
            c = a.exit
            if b.entry != c or abs(c - item["crossing"]) > 2 * TAU or a.births != (u0, min(u1, c + TAU)) or \
                    b.births != (max(u0, c - TAU), u1):
                found.append(f"{label} (a): the cells are not s5.5's, overlapping on the crossing's tolerance")
            if {a.first_lord, b.first_lord} != set(states["year_lord"].values) or a.first_lord == b.first_lord:
                found.append(f"{label} (a): both year lords are not given")
        else:
            if len(component.cells) != 1 or states["seed.nakshatra"].state != "STABLE":
                found.append(f"{label} (b): not one stable cell")
                continue
            (cell,) = component.cells
            kind = "remaining" if item["label"].endswith("before_2s") else "elapsed"
            f = dict(component.at_recorded_birth)["fraction"]
            fragment = md.hierarchy(cell.nakshatra, item["years"], f).periods[0 if kind == "remaining" else 9]
            length = fragment.end - fragment.start
            l0 = independent.DAYS[cell.first_lord]
            crossing = cell.exit if kind == "remaining" else cell.entry
            t_b = F(base.natal_julian_day)
            least = 86400 * NAK_SPAN / F(record.RATE_BOUNDS["Moon"])  # s6, E1: the least time in a nakshatra, seconds
            if not 0 < length < l0 * 3 / least or abs(crossing - item["crossing"]) > 2 * TAU or \
                    length != l0 * abs(t_b - F(crossing)) / (F(cell.exit) - F(cell.entry)):
                found.append(f"{label} (b): the near-zero {kind} fragment is {float(length)}, against E1's bound and identity")
        for cell in component.cells:
            if cell.state == "ENCLOSED" and not 0 <= cell.fraction_low <= cell.fraction_high <= 1:
                found.append(f"{label}: a fraction enclosure outside [0, 1]")
    for nakshatra, years in ((1, 1), (4, 7), (27, 118)):
        for f, empty in ((F(0), 9), (F(1), 0), (ULP, None), (1 - ULP, None)):
            tree = md.hierarchy(nakshatra, years, f)
            label = f"M5 (c) N={nakshatra} n={years} f={f}"
            if len(tree.periods) != 10 or len(tree.subperiods) != 90:
                found.append(f"{label}: not C2's structure")
                continue
            for p, period in enumerate(tree.periods):
                subs = tree.subperiods[9 * p:9 * p + 9]
                zero = p == empty
                if zero != (period.start == period.end) or any(zero != (s.start == s.end) for s in subs):
                    found.append(f"{label}: period {p}'s lengths")
            for span in tree.subperiods:
                if span.start < 360 and md.locate(tree, span.start)[1].start == md.locate(tree, span.start)[1].end:
                    found.append(f"{label}: locate returned a zero-length span")
    for group in ("holdout", "constructed"):
        for item, base, component in components(ctx, group):
            recorded = dict(component.at_recorded_birth)
            if (recorded["nakshatra"], recorded["boundary_convention"], recorded["boundary_arcsec"]) != \
                    ctx.facts[base.identity]["seed"]:
                found.append(f"M5 (d) {item.get('index', item.get('label'))}: the seed is not VIMSHOTTARI_V1's")
    found += forced_empty(ctx)
    return found


def forced_empty(ctx):
    """M5 (e): the kernel's Moon result forced empty for one holdout base: UNKNOWN boundaries, the lords given, no fraction and no
    arc fraction anywhere."""

    item, base = ctx.bases["holdout"][0]
    real = md.find_crossings
    md.find_crossings = lambda body, *args, **kwargs: [] if body == "Moon" else real(body, *args, **kwargs)
    try:
        component = md.issue_component(ctx.fx.store, ctx.fx.entities, base.identity)
    finally:
        md.find_crossings = real
    found = []
    payload = md.component_payload(component)
    arc = ctx.facts[base.identity]["arc_fraction"]
    recorded = dict(component.at_recorded_birth)
    if not component.cells or any(cell.state != "UNKNOWN" or not cell.reason or cell.fraction_low is not None or
                                  any(p.state != "UNKNOWN" or p.low is not None or p.nominal is not None
                                      for p in cell.boundaries) for cell in component.cells):
        found.append("M5 (e): a cell or boundary is not UNKNOWN with its reason")
    if recorded["fraction"] is not None or not recorded["reason"]:
        found.append("M5 (e): the recorded birth holds a fraction")
    if any(cell.first_lord != independent.stepped_first_lord(cell.nakshatra, base.completed_years) for cell in component.cells):
        found.append("M5 (e): the lords are not given")
    if "elapsed_fraction" in payload or f"{arc.numerator}/{arc.denominator}" in payload or float(arc).hex() in payload:
        found.append("M5 (e): the arc fraction is in the component")
    return found


def check_m6(ctx):
    """M6: the hermetic baseline: nakshatra, lords and (a, b) exact; f_b within 1e-8; every nominal instant within 4 TAU."""

    found = []
    for item, base, component in components(ctx, "baseline"):
        label = f"M6 {item['label']}"
        recorded = dict(component.at_recorded_birth)
        if base.natal_julian_day != item["julian_day"] or recorded["nakshatra"] != item["nakshatra"] or \
                recorded["first_lord"] != item["first_lord"] or recorded["cell"] is None:
            found.append(f"{label}: the birth, nakshatra or first lord differs")
            continue
        cell = component.cells[recorded["cell"]]
        tree = md.hierarchy(cell.nakshatra, item["years"], F(1, 2))
        if [[str(p.a), str(p.b)] for p in cell.boundaries] != item["offsets"] or \
                [[s.lord, s.kind] for s in tree.periods] != item["periods"] or \
                [[s.period_lord, s.kind, s.lord] for s in tree.subperiods] != item["subperiods"]:
            found.append(f"{label}: the lords or offsets differ")
        if recorded["fraction"] is None or abs(float(recorded["fraction"]) - item["fraction"]) > FRACTION_TOLERANCE:
            found.append(f"{label}: f_b {recorded['fraction']} against {item['fraction']}")
            continue
        worst = max((abs(p.nominal - x) if p.nominal is not None else math.inf) for p, x in zip(cell.boundaries, item["instants"]))
        if worst > INSTANT_TOLERANCE or len(cell.boundaries) != len(item["instants"]):
            found.append(f"{label}: a nominal instant differs by {worst}")
    return found


def check_m7(ctx):
    """M7 (a) locate, [start, end), on K5 to K7 and the holdout's recorded hierarchies; (b) membership on the holdout."""

    found = []
    trees = [md.hierarchy(c["nakshatra"], c["completed_years"], F(c["fraction"])) for c in ctx.freeze["known_years"]
             if c["case"] in ("K5", "K6", "K7")]
    for _item, base, component in components(ctx, "holdout"):
        recorded = dict(component.at_recorded_birth)
        if recorded["fraction"] is not None:
            trees.append(md.hierarchy(recorded["nakshatra"], base.completed_years, recorded["fraction"]))
    for t, tree in enumerate(trees):
        for index, span in enumerate(tree.subperiods):
            if span.start == 360:
                continue
            _period, at = md.locate(tree, span.start)
            nonempty = next(s for s in tree.subperiods[index:] if s.end > s.start)
            if at != nonempty:
                found.append(f"M7 (a) tree {t}: locate at a boundary gave another span")
            if span.start > 0:
                _period, before = md.locate(tree, span.start - F(1, 2 ** 40))
                if before != [s for s in tree.subperiods[:index] if s.end > s.start][-1]:
                    found.append(f"M7 (a) tree {t}: locate just below a boundary gave another span")
        try:
            md.locate(tree, 360)
            found.append(f"M7 (a) tree {t}: 360 located")
        except md.MuddaDashaError:
            pass
        if stop(ctx, found):
            return found
    for item, base, component in components(ctx, "holdout"):
        label = f"M7 (b) {item['index']}"
        for instant, year in ((base.return_julian_day, "boundary_start"), (base.next_return_julian_day, "boundary_end")):
            at = md.membership(component, instant)
            if (at.year, at.period_state, at.subperiod_state) != (year, "OUTSIDE", "OUTSIDE"):
                found.append(f"{label}: a return instant is assigned or not {year}")
        recorded = dict(component.at_recorded_birth)
        for cell in component.cells:
            if cell.state != "ENCLOSED":
                continue
            for point in cell.boundaries[1:-1]:
                if point.nominal is not None and md.membership(component, point.nominal).subperiod_state != "BOUNDARY":
                    found.append(f"{label}: an instant at a nominal boundary is not BOUNDARY")
        if len(component.cells) == 1 and recorded["fraction"] is not None:
            (cell,) = component.cells
            tree = md.hierarchy(cell.nakshatra, base.completed_years, recorded["fraction"])
            points = cell.boundaries
            for k in range(90):
                span = tree.subperiods[k]
                for instant in (math.nextafter(points[k].high + TAU, math.inf), math.nextafter(points[k + 1].low - TAU, -math.inf)):
                    if not points[k].high < instant < points[k + 1].low or not base.return_interval[1] < instant < \
                            base.next_return_interval[0]:
                        continue
                    at = md.membership(component, instant)
                    if (at.subperiod_state, at.subperiods) != ("ASSIGNED", ((span.period_lord, span.kind, span.lord),)):
                        found.append(f"{label}: one TAU beyond boundary {k} is not assigned to its span")
        if stop(ctx, found):
            return found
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


def reaching(root):
    found = []
    for path in sorted((root / "engine").rglob("*.py")):
        if "tests" in path.parts or path.name == "mudda_dasha.py":
            continue
        if "mudda_dasha" in path.read_text(encoding="utf-8-sig"):
            found.append(path.relative_to(root).as_posix())
    return found


def check_m8(ctx):
    """M8: s5.7's import rule, by AST, over the module under test; never the arc fraction nor the zodiac divided by hand."""

    found = []
    text = source_of(md)
    for name in imported_names(text):
        if name.split(".")[0] in sys.stdlib_module_names or name == "__future__":
            continue
        if name not in ALLOWED_ENGINE_IMPORTS or name.startswith(FORBIDDEN_PREFIXES):
            found.append(f"M8 the module imports {name}")
    for forbidden in ("elapsed_fraction", "40/3", "40 / 3", "//", "13.33"):
        if forbidden in text:
            found.append(f"M8 the module's text holds {forbidden!r}")
    return found


def check_m9a(ctx):
    """M9 (a): each component names its base; the base unchanged; a reissue byte-identical; the identity the payload's SHA-256;
    exactly s5.5's fields; nothing persisted."""

    found = []
    before = row_counts(ctx.fx.store)
    payloads = {base.identity: ctx.fx.store._base_payload(base.identity) for _item, base in ctx.bases["holdout"]}
    for item, base, first in components(ctx, "holdout"):
        again = md.issue_component(ctx.fx.store, ctx.fx.entities, base.identity)
        payload = md.component_payload(first)
        label = f"M9 (a) {item['index']}"
        if first.base != base.identity:
            found.append(f"{label}: the component does not name its base")
        if payload != md.component_payload(again) or first != again:
            found.append(f"{label}: a reissue differs")
        if hashlib.sha256(payload.encode("utf-8")).hexdigest() != first.identity:
            found.append(f"{label}: the identity is not the payload's SHA-256")
        content = json.loads(payload)
        if set(content) != COMPONENT_FIELDS or content["type"] != "MuddaComponent" or \
                (content["capability"], content["version"]) != ("MUDDA_DASHA_V1", "P5") or first.choices != md.CHOICES or \
                [s.output for s in first.states] != ["seed.nakshatra", "year_lord"]:
            found.append(f"{label}: the payload's fields are not s5.5's")
        if stop(ctx, found):
            return found
    if {identity: ctx.fx.store._base_payload(identity) for identity in payloads} != payloads:
        found.append("M9 (a) a base's stored bytes changed")
    if row_counts(ctx.fx.store) != before:
        found.append("M9 (a) issuing a component wrote to P1's store")
    return found


def outward(x, up):
    value = float(x)
    if up and F(value) < x:
        return math.nextafter(value, math.inf)
    if not up and F(value) > x:
        return math.nextafter(value, -math.inf)
    return value


def solve(target, offset, rounding, window):
    """s5.3's solver, restated: the kernel's crossings of the rounded target in the window; one, or two over 300 days apart; the
    first when the offset is at most 180, the last otherwise."""

    longitude = rounding(target % 360) % 360.0
    events = find_crossings("Sun", longitude, window[0], window[1], PARASHARI_LAHIRI)
    if not 1 <= len(events) <= 2 or any(e.direction != 1 or e.kind != "crossing" for e in events):
        return None
    if len(events) == 2 and not events[1].julian_day - events[0].julian_day > 300.0:
        return None
    return (events[0] if offset <= 180 else events[-1]).julian_day


def expected_cell(ctx, base, cell, nakshatra_years):
    """s5.5's fraction and boundary enclosures for a cell, from its own births and found instants, restated in the certifier."""

    key = (base.identity, cell.nakshatra, cell.births, cell.entry, cell.exit)
    if key in ctx.enclosures:
        return ctx.enclosures[key]
    tau = F(TAU)
    values = [(F(t) - t_in) / (t_out - t_in) for t in cell.births for t_in in (F(cell.entry) - tau, F(cell.entry) + tau)
              for t_out in (F(cell.exit) - tau, F(cell.exit) + tau)]
    f_lo, f_hi = (min(F(1), max(F(0), min(values))), min(F(1), max(F(0), max(values))))
    s_lo, s_end = ctx.facts[base.identity]["ends"]
    s_hi = s_lo + (s_end - s_lo) % 360
    window = window_of(base)
    ends = []
    for a, b in independent_offsets(cell.nakshatra, nakshatra_years):
        d_lo, d_hi = sorted((a + b * f_lo, a + b * f_hi))
        if d_hi == 0:
            ends.append(tuple(base.return_interval))
            continue
        if d_lo == 360:
            ends.append(tuple(base.next_return_interval))
            continue
        if d_lo == 0:
            low = base.return_interval[0]
        else:
            found = solve(s_lo + d_lo, d_lo, lambda x: outward(x, False), window)
            low = None if found is None else math.nextafter(found - TAU, -math.inf)
        if d_hi == 360:
            high = base.next_return_interval[1]
        else:
            found = solve(s_hi + d_hi, d_hi, lambda x: outward(x, True), window)
            high = None if found is None else math.nextafter(found + TAU, math.inf)
        ends.append((low, high))
    ctx.enclosures[key] = ((f_lo, f_hi), ends)
    return ctx.enclosures[key]


def independent_offsets(nakshatra, years):
    """The (a, b) of the 91 boundaries from the validator's offsets at f = 0 and f = 1 (W1's table read row by row)."""

    first = independent.stepped_first_lord(nakshatra, years)
    at0, at1 = independent.offsets(first, F(0)), independent.offsets(first, F(1))
    return [(a, c - a) for a, c in zip(at0, at1)]


def check_m9b(ctx, tallies=None):
    """M9 (b): the validator's scan of each natal interval lies inside the enclosures (possible nakshatras, f, the 91 instants);
    and every cell's enclosures are s5.5's, restated here from the cell's own births and found instants."""

    found = []
    scanned = 0
    for item, base, component in components(ctx, "holdout"):
        label = f"M9 (b) {item['index']}"
        states = {state.output: state for state in component.states}
        cells = {cell.nakshatra: cell for cell in component.cells}
        if sorted(states["seed.nakshatra"].possible) != sorted({s["nakshatra"] for s in item["scan"]}):
            found.append(f"{label}: possible nakshatras {states['seed.nakshatra'].possible}")
        for sample in item["scan"]:
            cell = cells.get(sample["nakshatra"])
            if cell is None or cell.state != "ENCLOSED":
                found.append(f"{label}: no enclosed cell for a scanned birth")
                continue
            if not cell.fraction_low <= F(sample["fraction"]) <= cell.fraction_high:
                found.append(f"{label}: a scanned f outside its enclosure")
            for point, instant in zip(cell.boundaries, sample["instants"]):
                scanned += 1
                if point.state != "ENCLOSED" or not point.low <= instant <= point.high:
                    found.append(f"{label}: boundary {point.index}'s scanned instant outside its enclosure")
        for cell in component.cells:
            if cell.state != "ENCLOSED":
                continue
            (f_lo, f_hi), ends = expected_cell(ctx, base, cell, base.completed_years)
            if (cell.fraction_low, cell.fraction_high) != (f_lo, f_hi):
                found.append(f"{label}: cell {cell.nakshatra}'s fraction enclosure is not s5.5's eight corners")
            if [(p.low, p.high) for p in cell.boundaries] != ends:
                found.append(f"{label}: cell {cell.nakshatra}'s boundary enclosures are not s5.5's")
        if stop(ctx, found):
            return found
    if tallies is not None:
        tallies["scanned_instants"] = scanned
    return found


def check_m9c(ctx):
    """M9 (c): where the recorded Moon is at least 0.01 degree from a nakshatra boundary: nakshatra and lords the validator's,
    f_b within 1e-8, every nominal instant within 4 TAU, the exact offsets equal."""

    found = []
    for item, base, component in components(ctx, "holdout"):
        central, label = item["central"], f"M9 (c) {item['index']}"
        if central["margin"] < CENTRAL_MARGIN:
            continue
        recorded = dict(component.at_recorded_birth)
        if (recorded["nakshatra"], recorded["first_lord"]) != (central["nakshatra"], central["first_lord"]) or \
                recorded["fraction"] is None:
            found.append(f"{label}: the nakshatra or first lord differs")
            continue
        if abs(float(recorded["fraction"]) - central["fraction"]) > FRACTION_TOLERANCE:
            found.append(f"{label}: f_b {float(recorded['fraction'])} against {central['fraction']}")
        cell = component.cells[recorded["cell"]]
        if [[str(p.a), str(p.b)] for p in cell.boundaries] != item["structure"]["offsets"]:
            found.append(f"{label}: the offsets differ")
        tree = md.hierarchy(cell.nakshatra, base.completed_years, F(1, 2))
        if [[s.lord, s.kind] for s in tree.periods] != item["structure"]["periods"] or \
                [[s.period_lord, s.kind, s.lord] for s in tree.subperiods] != item["structure"]["subperiods"]:
            found.append(f"{label}: the lords differ")
        if any(p.nominal is None or abs(p.nominal - x) > INSTANT_TOLERANCE for p, x in zip(cell.boundaries, central["instants"])):
            found.append(f"{label}: a nominal instant differs")
        if abs(base.return_julian_day - central["return"]) > independent.finder.BOUND_DAYS:
            found.append(f"{label}: the return differs")
        if stop(ctx, found):
            return found
    return found


def check_m9d(ctx, tallies=None):
    """M9 (d): at least 20 of 24 year_lord STABLE; at least 97 percent of all cells' boundaries ENCLOSED."""

    triples = components(ctx, "holdout")
    stable = sum(1 for _i, _b, c in triples if dict((s.output, s.state) for s in c.states)["year_lord"] == "STABLE")
    boundaries = sum(len(cell.boundaries) for _i, _b, c in triples for cell in c.cells)
    enclosed = sum(1 for _i, _b, c in triples for cell in c.cells for p in cell.boundaries if p.state == "ENCLOSED")
    unknown_without_reason = sum(1 for _i, _b, c in triples for cell in c.cells for p in cell.boundaries
                                 if p.state != "ENCLOSED" and not p.reason)
    if tallies is not None:
        tallies.update(year_lord_stable=stable, boundaries=boundaries, enclosed=enclosed,
                       seed_states=sorted(dict((s.output, s.state) for s in c.states)["seed.nakshatra"] for _i, _b, c in triples))
    found = []
    if stable < MIN_YEAR_LORD_STABLE:
        found.append(f"M9 (d) year_lord STABLE {stable} of {BIRTHS}")
    if boundaries == 0 or F(enclosed, boundaries) < MIN_ENCLOSED or unknown_without_reason:
        found.append(f"M9 (d) {enclosed} of {boundaries} boundaries ENCLOSED; {unknown_without_reason} without a reason")
    return found


REFUSALS = (
    ("a hand-built base: an identity with no stored record", "stray", "no such base record"),
    ("a relabelled coherent base", "relabelled", "lineage differs"),
    ("a tampered stored base", "tampered", "does not hash to its identity"),
    ("a superseded base", "superseded", "the base record is superseded; a component is issued only on a current base"),
    ("a malformed identity", "malformed", "64 lower-case hexadecimal digits"),
    ("a wrong store", "wrong_store", "read from a VarshaphalStore"),
    ("an AnnualBase object in place of an identity", "object", "64 lower-case hexadecimal digits"),
)


def check_m9e(ctx, log=None):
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
            md.issue_component(store, fx.entities, base)
        except md.MuddaDashaError as error:
            if message not in str(error) or (key == "superseded" and not str(error).startswith(message)):
                found.append(f"M9 (e) {label}: refused with another message: {error}")
            elif log is not None:
                log.append(label)
            continue
        except Exception as error:  # noqa: BLE001 - any other exception is a wrong refusal
            found.append(f"M9 (e) {label}: raised {type(error).__name__}, not MuddaDashaError")
            continue
        found.append(f"M9 (e) not refused: {label}")
    if {key: fx.store._base_payload(r[key]) for key in before} != before:
        found.append("M9 (e) a refusal changed a stored base")
    return found


#: Cheapest first, so a mutant run with first_only stops early.
CHECKS = {"M2": check_m2, "M3": check_m3, "M8": check_m8, "M1": check_m1, "M6": check_m6, "M7": check_m7, "M5": check_m5,
          "M4": check_m4, "M9a": check_m9a, "M9b": check_m9b, "M9c": check_m9c, "M9d": check_m9d, "M9e": check_m9e}


def checks(mod, ctx, names=None, first_only=False):
    """{check: failures} with the certifier's `md` rebound to `mod` for the call (a negative control or a mutant; the real
    module for the baseline); an exception is a failure of that check. With first_only, stop at the first rejecting check."""

    global md
    real, md = md, mod
    result = {}
    ctx.first_only = first_only
    try:
        for name in names or CHECKS:
            try:
                result[name] = CHECKS[name](ctx)
            except Exception as error:  # noqa: BLE001 - a crash is a rejection, recorded with its type
                result[name] = [f"{name} raised {type(error).__name__}: {error}"]
            if first_only and result[name]:
                break
    finally:
        md = real
        ctx.first_only = False
        if mod is not real:
            for key in [k for k in ctx.cache if k[0] == id(mod)]:
                del ctx.cache[key]
    return result


# ------------------------------------------------------------------------------------------------------------ gates


def gate_m1(ctx):
    require("M1", check_m1(ctx))
    return {"hierarchies": 27 * 119 * len(FRACTIONS) + 9 * 200 + BIRTHS, "fractions": [str(f) for f in FRACTIONS],
            "equality": "Fraction"}


def gate_m2(ctx):
    require("M2", check_m2(ctx))
    return {"pairs": 27 * 120, "stepping": "the validator's walk from Krttika, one lord a year",
            "w1_examples": len(ctx.freeze["misra_examples"])}


def gate_m3(ctx):
    require("M3", check_m3(ctx))
    return {"cells": len(ctx.freeze["w1_table"]), "transcriptions": ["freeze.json (column-wise)", "the validator (row-wise)"],
            "known_years": [c["case"] for c in ctx.freeze["known_years"]]}


def gate_m4(ctx):
    require("M4", check_m4(ctx))
    return {"components": BIRTHS + len(ctx.bases["constructed"]), "year_end": "P1's next return and its interval, by identity",
            "kernel": "the last crossing of S0 in the window within next_return_interval and 2 TAU"}


def gate_m5(ctx):
    require("M5", check_m5(ctx))
    return {"constructed": [item["label"] for item, _base in ctx.bases["constructed"]],
            "near_zero_bound": "ADR-0158 s6 E1: under L0 / 24000 degree, and exactly L0 |t_b - c| / (t_out - t_in)",
            "forced_empty": "UNKNOWN, lords given, no fraction"}


def gate_m6(ctx):
    require("M6", check_m6(ctx))
    return {"births": len(ctx.bases["baseline"]), "baseline_sha256": BASELINE_SHA256, "fraction_tolerance": FRACTION_TOLERANCE,
            "instant_tolerance_days": INSTANT_TOLERANCE}


def gate_m7(ctx):
    require("M7", check_m7(ctx))
    return {"locate": "K5 to K7 and every holdout recorded hierarchy", "membership": BIRTHS}


def gate_m8(ctx):
    require("M8", check_m8(ctx))
    if reaching(ROOT):
        fail(f"M8: {reaching(ROOT)} reaches MUDDA_DASHA_V1; nothing may")
    public = {name for name, value in vars(md).items() if not name.startswith("_") and
              (inspect.isclass(value) or inspect.isfunction(value)) and value.__module__ == md.__name__}
    if public != PUBLIC_CLASSES | set(PUBLIC_FUNCTIONS):
        fail(f"M8: the public API is not s5.7's: {sorted(public ^ (PUBLIC_CLASSES | set(PUBLIC_FUNCTIONS)))}")
    for name, parameters in PUBLIC_FUNCTIONS.items():
        if tuple(inspect.signature(getattr(md, name)).parameters) != parameters:
            fail(f"M8: {name}'s parameters are not s5.7's")
    for name in PUBLIC_CLASSES - {"MuddaDashaError"}:
        cls = getattr(md, name)
        if not dataclasses.is_dataclass(cls) or not cls.__dataclass_params__.frozen:
            fail(f"M8: {name} is not a frozen dataclass")
    p1 = load_certifier("certify_varsha_record")
    live = run_imports(p1, ROOT)
    if live[0] != 0 or not {"engine.transits.crossing", "engine.dasha.vimshottari", "engine.dasha.tables"} <= set(live[2]):
        fail(f"M8: P1's R8 (enforce_imports) does not accept the live tree: {live[1].strip()}")
    imports = sorted(n for n in imported_names(SOURCE) if n.split(".")[0] not in sys.stdlib_module_names and n != "__future__")
    return {"imports": imports, "public_api": sorted(public), "no_engine_module_reaches_it": True,
            "p1_r8": "enforce_imports(ROOT) accepts the live tree under s5.7's per-file allowance"}


def gate_m9(ctx):
    require("M9 (a)", check_m9a(ctx))
    tallies = {}
    require("M9 (b)", check_m9b(ctx, tallies))
    require("M9 (c)", check_m9c(ctx))
    require("M9 (d)", check_m9d(ctx, tallies))
    log = []
    require("M9 (e)", check_m9e(ctx, log))
    clear = sum(1 for item in ctx.refs if item["central"]["margin"] >= CENTRAL_MARGIN)
    return {"births": BIRTHS, "holdout": f"seed {independent.SEED}, label mudda", "clear_margin": clear, **tallies,
            "floors": {"year_lord_stable": MIN_YEAR_LORD_STABLE, "enclosed": str(MIN_ENCLOSED)},
            "scan": "each natal interval's ends, seven interior points and each side of any crossing at 1e-5 day",
            "refused": log}


# -------------------------------------------------------------------------------------------- negative controls (M10)

_NOMINAL = ("                elif d == YEAR:\n                    nominal = annual.next_return_julian_day\n"
            "                else:\n                    nominal, why = _sun_at(s_b + d, d, _nearest, window)\n")
_CUT = ("    points = [a + b * f for a, b in _offsets(nakshatra, completed_years)]\n",
        "    points = [a + b * f for a, b in _offsets(nakshatra, completed_years)]\n"
        "    _l = DAYS[ORDER.index(first)]\n"
        "    _cum = [Fraction(sum(MULTIPLIERS[ORDER.index(s)] for s in _rotation(first)[:k]), SCALE) * _l for k in range(9)]\n"
        "    points[0:9] = [max(c - f * _l, Fraction(0)) for c in _cum]\n"
        "    points[81:90] = [YEAR - f * _l + min(c, f * _l) for c in _cum]\n")
_SWAP_FRAGMENTS = [("    subdivide(0, 0, l0, -l0, first)\n    a, b = Fraction(l0), Fraction(-l0)\n",
                    "    subdivide(0, 0, 0, l0, first)\n    a, b = Fraction(0), Fraction(l0)\n"),
                   ("    subdivide(a, b, 0, l0, first)\n", "    subdivide(a, b, l0, -l0, first)\n"),
                   ('    return ((first, "remaining"),) + tuple((lord, "full") for lord in _rotation(first)[1:]) + ((first, "elapsed"),)',
                    '    return ((first, "elapsed"),) + tuple((lord, "full") for lord in _rotation(first)[1:]) + ((first, "remaining"),)')]
_FROM_SUN = [("        for sub in _rotation(lord):\n            c = Fraction(cumulative, SCALE)\n",
              "        for sub in ORDER:\n            c = Fraction(cumulative, SCALE)\n"),
             ("        for q, sub in enumerate(_rotation(lord)):\n", "        for q, sub in enumerate(ORDER):\n")]
_DROP_EMPTY = ("    for p, (lord, kind) in enumerate(_span_lords(first)):\n",
               "    for p, (lord, kind) in enumerate(_span_lords(first)):\n        if points[9 * p] == points[9 * p + 9]:\n"
               "            continue\n")
_ONE_CELL = (",\n            (n1, (max(u0, crossing - TAU), u1), crossing, exit_, why_out)), \"\"\n", ",), \"\"\n")
_EXCHANGE = ("    return (events[0] if offset <= 180 else events[-1]).julian_day, \"\"\n",
             "    return (events[-1] if offset <= 180 else events[0]).julian_day, \"\"\n")

NEGATIVE_CONTROLS = (
    ("NC1 Vimshottari-proportional subperiods (D14 P)", ["M3"],
     {"replacements": [("            c = Fraction(cumulative, SCALE)\n", "            c = Fraction(cumulative, YEAR)\n"),
                       ("            cumulative += MULTIPLIERS[ORDER.index(sub)]\n", "            cumulative += DAYS[ORDER.index(sub)]\n")]}),
    ("NC2 Y3: 360 civil days from SR(n)", ["M4"],
     {"replacements": [(_NOMINAL, "                else:\n                    nominal, why = annual.return_julian_day + float(d), \"\"\n")]}),
    ("NC3 Y2: civil days scaled by (SR(n+1) - SR(n)) / 360", ["M6", "M9c"],
     {"replacements": [("                    nominal, why = _sun_at(s_b + d, d, _nearest, window)\n",
                        "                    nominal, why = annual.return_julian_day + float(d) / YEAR * "
                        "(annual.next_return_julian_day - annual.return_julian_day), \"\"\n")]}),
    ("NC4 Y4: the constant year 365;15,31,30 days", ["M4"],
     {"replacements": [(_NOMINAL, "                else:\n                    nominal, why = annual.return_julian_day + float(d) * "
                                  "(365 + 15 / 60 + 31 / 3600 + 30 / 216000) / YEAR, \"\"\n")]}),
    ("NC5 AF, the arc fraction, in place of TF", ["M6", "M9c"],
     {"replacements": [("            f_b = _clip((Fraction(annual.natal_julian_day) - Fraction(entry)) / (Fraction(exit_) - "
                        "Fraction(entry)))\n", "            f_b = _clip(seed_b.seed_elapsed_fraction)\n")]}),
    ("NC6 Misra's anchor off by one", ["M2", "M6"],
     {"replacements": [("+ _nakshatra(nakshatra) - 3) % 9]", "+ _nakshatra(nakshatra) - 2) % 9]")]}),
    ("NC7 Mahadeva's school (lords from Ardra)", ["M2", "M6"],
     {"replacements": [("    return ORDER[(_nakshatra(nakshatra) - 3) % 9]", "    return ORDER[(_nakshatra(nakshatra) - 6) % 9]"),
                       ("+ _nakshatra(nakshatra) - 3) % 9]", "+ _nakshatra(nakshatra) - 6) % 9]")]}),
    ("NC8 the Sun's period 10 (W1's English, printed 845)", ["M1", "M3"],
     {"replacements": [("DAYS = (18, 30,", "DAYS = (10, 30,")]}),
    ("NC9 the elapsed fragment first, the remaining last", ["M3"], {"replacements": _SWAP_FRAGMENTS}),
    ("NC10 the fragments as the cut of one whole period", ["M3"], {"replacements": [_CUT]}),
    ("NC11 the natal Sun's uncertainty dropped (S0 at the recorded birth only)", ["M9b"],
     {"replacements": [("    s_lo = _sun(parent_lo)\n    s_hi = s_lo + (_sun(parent_hi) - s_lo) % YEAR\n",
                        "    s_lo = _sun(parent_b)\n    s_hi = s_lo\n")]}),
    ("NC12 one seed cell only", ["M5"], {"replacements": [_ONE_CELL]}),
    ("NC14 an import of engine.varshaphal.tajika_aspect planted", ["M8"],
     {"replacements": [("from engine.varshaphal.record import VarshaRecordError\n",
                        "from engine.varshaphal.record import VarshaRecordError\nfrom engine.varshaphal import tajika_aspect  # noqa\n")],
      "compile": False}),
    ("NC15 subperiods always from the Sun", ["M3"], {"replacements": _FROM_SUN}),
    # s5.11 names M4 and M6; M6 cannot see it (no baseline target occurs twice in its window), so M4 alone is required. Disclosed
    # in ADR-0158's implementation record.
    ("NC16 the other occurrence of a target (first and last exchanged)", ["M4"], {"replacements": [_EXCHANGE]}),
    ("NC17 the year's last span closed at SR(n + 1)", ["M7"],
     {"replacements": [("    if julian_day < a_next:\n        return \"in_year\"\n",
                        "    if julian_day <= b_next:\n        return \"in_year\"\n")]}),
    ("NC18 a zero-length fragment dropped (nine periods)", ["M1", "M7"], {"replacements": [_DROP_EMPTY]}),
)


def build_control(spec):
    if spec.get("compile") is False:
        text = SOURCE
        for old, new in spec["replacements"]:
            if text.count(old) != 1:
                raise RuntimeError(f"a control's anchor is not unique: {old[:70]!r}")
            text = text.replace(old, new)
        module = types.ModuleType(f"mudda_dasha_source_only_{next(_COUNTER)}")
        module.__source_text__ = text
        return module
    return variant(spec.get("replacements", ()))


def planted_tree(name, text, append_to=None):
    """A copy of engine/ with one more module `name` holding `text`, or with `text` appended to an existing module."""

    root = Path(tempfile.mkdtemp(prefix="mudda_nc_"))
    shutil.copytree(ROOT / "engine", root / "engine", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    target = root / "engine" / "varshaphal" / (append_to or name)
    prior = target.read_text(encoding="utf-8") if append_to else ""
    target.write_text(prior + text, encoding="utf-8", newline="\n")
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


def run_imports(mod, root):
    """(exit code, printed output, returned imports) of P1's own enforce_imports(root): 0 when it returns."""

    printed = io.StringIO()
    try:
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(printed):
            imports = mod.enforce_imports(root)
    except SystemExit as stop_:
        return stop_.code, printed.getvalue(), None
    return 0, printed.getvalue(), sorted(imports)


def without_fail(name, function):
    """The certifier's source with the one `fail(` call inside `function` removed (the control's control)."""

    source = (ROOT / "scripts" / f"{name}.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == function)
    calls = [n for n in ast.walk(node) if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "fail"]
    if len(calls) != 1:
        fail(f"M10: {name}'s {function} has {len(calls)} fail calls, not one")
    statement = next(n for n in ast.walk(node) if isinstance(n, ast.Expr) and n.value is calls[0])
    lines = source.splitlines(keepends=True)
    lines[statement.lineno - 1:statement.end_lineno] = [f"{' ' * statement.col_offset}pass  # control: the rejection removed\n"]
    return "".join(lines)


def import_control(label, name, text, append_to=None):
    """NC19 and NC20: P1's own enforce_imports, the function its R8 gate calls, on a planted tree (it must exit 3, naming the
    file); then the same tree on a copy of P1's certifier with that function's fail call removed (it must return)."""

    mod = load_certifier("certify_varsha_record")
    control = load_certifier("certify_varsha_record", without_fail("certify_varsha_record", "enforce_imports"))
    root = planted_tree(name, text, append_to)
    try:
        planted = run_imports(mod, root)
        uncontrolled = run_imports(control, root)
    finally:
        shutil.rmtree(root, ignore_errors=True)
    named = append_to or name
    result = {"planted_rejected": planted[0] == 3 and f"R8: {named} imports" in planted[1],
              "without_fail_returns": uncontrolled[0] == 0, "planted_exit": planted[0], "message": planted[1].strip()}
    if not (result["planted_rejected"] and result["without_fail_returns"]):
        fail(f"M10: {label}: P1's R8 rejects the planted tree {result['planted_rejected']}; with its fail call removed it "
             f"returns {result['without_fail_returns']}")
    return result


def gate_m10(ctx):
    rejected = {}
    for label, gates, spec in NEGATIVE_CONTROLS:
        control = build_control(spec)
        result = checks(control, ctx, gates)
        missed = [name for name in gates if not result[name]]
        if missed:
            fail(f"M10: {label} is not rejected by {missed}")
        rejected[label] = {name: len(result[name]) for name in gates}
    if not any(key == "stray" for _label, key, _m in REFUSALS) or check_m9e(ctx):
        fail("M10: NC13 (a hand-built base) is not refused by M9 (e)")
    rejected["NC13 a hand-built base"] = {"M9e": 1}
    rejected["NC19 engine.transits.crossing planted in another VARSHAPHAL module"] = import_control(
        "NC19", "planted_importer.py", "from engine.transits.crossing import find_crossings  # planted\n")
    rejected["NC20 engine.parashari planted in mudda_dasha.py"] = import_control(
        "NC20", "mudda_dasha.py", "from engine.parashari import drishti  # planted\n", append_to="mudda_dasha.py")
    return {"controls": len(rejected), "rejected_by": rejected}


# ----------------------------------------------------------------------------------------- non-invasiveness (M11)


def gate_calls_imports(source):
    """By syntax tree: P1's R8 gate assigns enforce_imports(ROOT)'s result, and enforce_imports holds the one fail branch."""

    tree = ast.parse(source)
    functions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
    if "gate_r8_non_invasiveness" not in functions or "enforce_imports" not in functions:
        return False
    assigned = any(isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) and
                   getattr(node.value.func, "id", None) == "enforce_imports" and
                   [getattr(a, "id", None) for a in node.value.args] == ["ROOT"]
                   for node in ast.walk(functions["gate_r8_non_invasiveness"]))
    fails = sum(1 for node in ast.walk(functions["enforce_imports"])
                if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "fail") == 1
    return assigned and fails


def gate_m11():
    source = (ROOT / "scripts" / "certify_varsha_record.py").read_text(encoding="utf-8")
    anchor = "    imports = enforce_imports(ROOT)\n"
    if not gate_calls_imports(source) or source.count(anchor) != 1 or \
            gate_calls_imports(source.replace(anchor, "    imports = set()\n")):
        fail("M11: P1's R8 gate does not call enforce_imports(ROOT), or the check does not reject its absence")
    p4 = literal("scripts/certify_varshesh.py", "PINS")
    p3 = literal("scripts/certify_tajika_aspect.py", "PINS")
    p2 = literal("scripts/certify_tajika_dignity.py", "FOLDER_PINS")
    pins = {**p2, **p3, **p4, **PINS}
    if "scripts/certify_varsha_record.py" in pins:
        fail("M11: P1's certifier is pinned, though s5.7 amends it")
    for path, blob in pins.items():
        if support._git_blob_id((ROOT / path).read_bytes()) != blob:
            fail(f"M11: {path} differs from its pin (main 4b9c689 or the chain's)")
    for folder in ("engine/evidence", "engine/convergence"):
        present = {path.relative_to(ROOT).as_posix() for path in (ROOT / folder).rglob("*")
                   if path.is_file() and "__pycache__" not in path.parts}
        if present != {path for path in p2 if path.startswith(folder + "/")}:
            fail(f"M11: {folder} differs in its files from its pins")
    data = json.loads(MUTATIONS.read_text(encoding="utf-8"))
    module_digest = hashlib.sha256(MODULE.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    if data["module_sha256"] != module_digest or data["runner_sha256"] != sha256(MUTATION_RUNNER):
        fail("M11: the committed mutation results are not for this module and runner")
    unresolved = [r["id"] for r in data["results"] if not (r["killed"] or r.get("equivalent_proof"))]
    if data["count"] < MIN_MUTANTS or len(data["results"]) != data["count"] or unresolved or not data["baseline_passed"]:
        fail(f"M11: the mutation audit is incomplete: {data['count']} mutants, unresolved {unresolved}")
    tests = subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "-rs", "-p", "no:cacheprovider", str(TESTS)],
                           capture_output=True, text=True, cwd=ROOT)
    summary = [line for line in tests.stdout.splitlines() if line.strip()][-1:] or [tests.stderr[-200:]]
    if tests.returncode != 0 or "skipped" in tests.stdout or " passed" not in summary[0]:
        fail(f"M11: P5's tests do not all pass without a skip: {summary[0]}")
    # ADR-0158 s7 E3: the artifact keeps pytest's counts only; its wall-clock duration is not a certified value, and recorded
    # here it drifted on every regeneration outside check_artifact_drift's volatile fields.
    counts = summary[0].rsplit(" in ", 1)[0]
    return {"pinned_files": len(pins), "pins_commit": PINS_COMMIT, "excepted": ["scripts/certify_varsha_record.py (s5.7)"],
            "p1_r8": "gate_r8_non_invasiveness assigns enforce_imports(ROOT); the check rejects its absence",
            "mutants": data["count"], "killed": sum(1 for r in data["results"] if r["killed"]),
            "equivalent": [r["id"] for r in data["results"] if not r["killed"]], "pytest": counts,
            "regression": "every certifier, validator and pytest: the CI run and the local regression record (ADR-0158)"}


# ------------------------------------------------------------------------------------------------------------- main


def main():
    tee = support.start_transcript()
    preconditions = support.preflight()
    ctx = Context()
    try:
        gates = {
            "M1_exact_sums": gate_m1(ctx),
            "M2_misra": gate_m2(ctx),
            "M3_w1_known_answers": gate_m3(ctx),
            "M4_year_closes_at_next_return": gate_m4(ctx),
            "M5_seed_near_boundaries": gate_m5(ctx),
            "M6_hermetic_baseline": gate_m6(ctx),
            "M7_membership": gate_m7(ctx),
            "M8_isolation": gate_m8(ctx),
            "M9_component_lineage_and_stability": gate_m9(ctx),
            "M10_negative_controls": gate_m10(ctx),
            "M11_non_invasiveness_and_mutation": gate_m11(),
        }
    finally:
        ctx.close()
    report = {
        "schema": "mudda_dasha_v1_certification",
        "adr": "ADR-0158",
        "date": str(date.today()),
        "scope": ("MUDDA_DASHA_V1 (engine/varshaphal/mudda_dasha.py; ADR-0158 s5): W1 7.9's Gauri mudda periods with D12 Y1 (a "
                  "day is one degree of the true Sun from SR(n)), D13 TF (the natal Moon's time fraction in its nakshatra, from "
                  "the crossing kernel), D14 G (the multipliers over 60) and D15 2 (period and subperiod), and the ACE "
                  "conventions C1 and C2; exact rational weights, numerical crossing instants within the kernel's tolerance; "
                  "an unpersisted component record of a verified VARSHA_RECORD_V1 annual base, with one or two seed cells "
                  "and sound enclosures of the fraction and every boundary across the birth-time interval."),
        "holdout_seed": independent.SEED,
        "gates": gates,
        "explicit_non_claims": [
            "certified support pending the CEO's checkpoint and the owner's ratification; no P5 certification PASS is "
            "claimed by the builder",
            "not a reading: periods are computed, not interpreted; no prediction, timing claim or confidence",
            "only the Gauri mudda of W1 7.9; no third level, no other period scheme",
            "C1 and C2 are ACE conventions where W1 is silent; ADR-0158 s6's E1 replaces M5(b)'s frozen bound, pending the CEO",
            "the enclosures are sound, not tight; W1 was read by one reader",
            "ADR-0158 s5.7 amends P1's R8 with a per-file allowance for this module only",
            "UNKNOWN is not UNSTABLE; the component record is not persisted",
            "P6 is not authorized; synthetic births only; no real record",
        ],
        "environment": {"python": sys.version.split()[0]},
        "preconditions": preconditions,
        "result": "PASS",
    }
    out = support.emit(report, "MUDDA_DASHA_V1_certification.json", "mudda_dasha", tee)
    g = report["gates"]
    print("=" * 60)
    print("MUDDA_DASHA_V1 CERTIFICATION")
    print("=" * 60)
    print(f"M1 exact sums      : {g['M1_exact_sums']['hierarchies']} hierarchies")
    print(f"M2 Misra           : {g['M2_misra']['pairs']} pairs")
    print(f"M3 W1              : {g['M3_w1_known_answers']['cells']} cells; {g['M3_w1_known_answers']['known_years']}")
    print(f"M4 year end        : {g['M4_year_closes_at_next_return']['components']} components")
    print(f"M5 seed            : {len(g['M5_seed_near_boundaries']['constructed'])} constructed births")
    print(f"M6 baseline        : {g['M6_hermetic_baseline']['births']} births")
    print(f"M7 membership      : {g['M7_membership']['membership']} components")
    print(f"M8 isolation       : imports {g['M8_isolation']['imports']}")
    m9 = g["M9_component_lineage_and_stability"]
    print(f"M9 component       : year_lord STABLE {m9['year_lord_stable']}; {m9['enclosed']} of {m9['boundaries']} ENCLOSED; "
          f"{m9['scanned_instants']} scanned instants; {len(m9['refused'])} refusals")
    print(f"M10 controls       : {g['M10_negative_controls']['controls']} rejected")
    print(f"M11 non-invasive   : {g['M11_non_invasiveness_and_mutation']['pinned_files']} files pinned; "
          f"{g['M11_non_invasiveness_and_mutation']['mutants']} mutants, {g['M11_non_invasiveness_and_mutation']['killed']} killed")
    print("archived           :", out.relative_to(ROOT).as_posix())
    print("RESULT             : PASS (the builder's run; the verdict is the CEO's)")


if __name__ == "__main__":
    main()
