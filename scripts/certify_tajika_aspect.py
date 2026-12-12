"""TAJIKA_ASPECT_V1 CERTIFICATION RUNNER (ADR-0155 s5: the geometry, the DP-045 s13 P3 items, A0 to A8, NC1 to NC15 and
M1 to M44 frozen at 030e8e7 before this file existed).

Regenerates certification/TAJIKA_ASPECT_V1_certification.json FROM SCRATCH on every run; the stored JSON is never accepted as
proof. The holdout's expected values come from the independent validator, run as its own process with the engine never
imported. The constructed cases are found or built with the validator's functions before any engine output is compared. Every
gate check takes the module under test as an argument, so the negative controls (A7) and the mutation runner
(reports/tajika_aspect_v1/mutations.py) run the same checks against substituted copies. Synthetic only. Exit 0 = PASS, 3 = FAIL.
"""

import ast
import dataclasses
import hashlib
import importlib.util
import inspect
import itertools
import json
import re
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

import validate_tajika_aspect_holdout as independent  # noqa: E402
from engine.evidence.entity import (  # noqa: E402
    ChartCandidate, DataClass, EntityKind, OriginCertainty, OriginMoment, Person, RecordProvenance, Shape)
from engine.evidence.store import EntityStore  # noqa: E402
from engine.varshaphal import record  # noqa: E402
from engine.varshaphal import tajika_aspect as ta  # noqa: E402
from engine.varshaphal.record import VARSHAPHAL_TAJIKA, bind, issue  # noqa: E402
from engine.varshaphal.store import VarshaphalStore  # noqa: E402

annual = independent.annual_validator
F = Fraction

MIN_STABLE = 2400
OUTPUTS_PER_BIRTH = 147
BIRTHS = 24
MIN_MUTANTS = 40
MODULE = ROOT / "engine" / "varshaphal" / "tajika_aspect.py"
OUT = ROOT / "reports" / "tajika_aspect_v1"
FREEZE = OUT / "freeze.json"
WITNESS = OUT / "witness" / "transcription_claude.json"
SECOND = OUT / "witness" / "transcription_ceo.json"
MUTATIONS = OUT / "mutations.json"
MUTATION_RUNNER = OUT / "mutations.py"

#: ADR-0155 s4 and s5's frozen-files table.
FROZEN_SHA256 = {
    "witness/transcription_claude.json": "5e97ded61fc489c203fdcef0614202ad9c4aa919941d21800973e1f45cf5d696",
    "derive_freeze.py": "3bc12870a8a4f235b722b4bd9a6f97a9cd1a5fdd68a1c8aaeec69034f3702f22",
    "freeze.json": "715f4dd74bca916b511520650d9bb7015d26b6aeaddddfad34bac982cffcc55e",
    "reconcile.py": "704509cd7f2d23eda8459c4f1d3ef4911efe255304ece1f832b62be5f09bb27e",
    "acceleration_scan.py": "bf4e8b857e1e367a5c9e7721d67df6826a1e8bb9ee774d3ae5eb1143d2f81d4d",
    "acceleration_scan.json": "b7de0375f9cca3ab23656ca0c2252f2e7e275609bfd396c27b3b5ccf3603001c",
}
COMPARED_CELLS = 85
#: The sections holding compared cells (A0(b)): one planted disagreement in each.
PLANTED = (
    ("T1_places", lambda t: t["T1_places"]["samarasimha_value"].__setitem__("3", "15")),
    ("T2_n1_constants", lambda t: t["T2_n1_constants"]["by_remainder"].__setitem__(2, "45")),
    ("T3_tuka_table", lambda t: t["T3_tuka_table"]["samarasimha_rows"][0].__setitem__(3, "45")),
    ("T4_n2_easy_method", lambda t: t["T4_n2_easy_method"]["by_remainder"].__setitem__("7", "2f")),
    ("T5_example_177", lambda t: t["T5_example_177"].__setitem__("stated_value_easy_method", "25")),
    ("T6_n3_tuka", lambda t: t["T6_n3_tuka"]["by_remainder_samarasimha_ratios"].__setitem__("10", "15 - f/2")),
    ("T7_orbs", lambda t: t["T7_orbs"]["degrees"].__setitem__("Mars", "7")),
    ("T9_itthashala", lambda t: t["T9_itthashala"].__setitem__("perfected_limit_degrees", "1/60")),
    ("T10_examples", lambda t: t["T10_examples"]["E2"]["planets"].__setitem__("Saturn", "7s2;18")),
    ("T11_strength", lambda t: t["T11_strength"]["worked"].__setitem__("points", "5/3")),
)

PUBLIC_CLASSES = {"TajikaAspectError", "AspectPoint", "ValueInterval", "Configuration", "AspectState", "AspectValue",
                  "TajikaAspectComponent"}
PUBLIC_FUNCTIONS = {"place": ("aspecting", "aspected"), "aspect_value": ("aspecting", "aspected"),
                    "value_interval": ("low", "high"), "o1_class": ("planet", "aspecting", "aspected"),
                    "configuration": ("planet_a", "longitude_a", "speed_a", "planet_b", "longitude_b", "speed_b"),
                    "issue_component": ("store", "entities", "base"), "component_payload": ("component",)}
ALLOWED_ENGINE_IMPORTS = {"engine.varshaphal", "engine.varshaphal.record"}
FORBIDDEN_PREFIXES = ("engine.parashari", "engine.astrology", "engine.kp", "engine.interpretation", "engine.convergence",
                      "engine.varshaphal.tajika_dignity")
COMPONENT_FIELDS = {"type", "base", "capability", "version", "profile", "choices", "states", "values", "configurations",
                    "at_recorded_birth"}

#: A8: git blobs at main fbdf6c4 (P3's integration base): P2's own pin set (ADR-0151 s10.8 G7 with the ADR-0153 re-pins,
#: unchanged at fbdf6c4), and P2's module, tests, validator, certifier and evidence files.
PINS = {
    "engine/astrology/varga_d3.py": "363017313ff11657802a38ef44ca8d18f2d9618d",
    "engine/astronomy/aspects.py": "42f4b9c5db09eecc3636df5faa4404315e72ee79",
    "engine/astronomy/astronomy_pipeline.py": "a8e81905e19d66f541adec64031099fc4f6892c3",
    "engine/astronomy/astronomy_snapshot.py": "5c597ec15a26de334e292ecac667c7ee4fb257b4",
    "engine/astronomy/ayanamsa.py": "7880f5ebd9bd605545d8984eb89ea3430ce5c22b",
    "engine/astronomy/ephemeris.py": "4e2bf2c9f12fed0de9e48bbb537be6c87c6ebba4",
    "engine/astronomy/house_positions.py": "ffaf70974f5ab7d18914b0d1dd99d44d885c20f8",
    "engine/astronomy/planet_collection.py": "1fd911171fb6b28130267f7aca599578dba99be5",
    "engine/astronomy/planet_positions.py": "846dc8da950f93bb596a6eb73e49a522f4df975a",
    "engine/astronomy/profile.py": "dccfeb0ea6555f69fd41696c7e36d6a77d702649",
    "engine/astronomy/rise_set.py": "e310b3b08399b9d02d8d4bbbfcc8f4920667555b",
    "engine/astronomy/sidereal_planets.py": "a9c4af0de1c21076629bbd9c4c70be14da275257",
    "engine/models/astronomy_snapshot.py": "52887a1032a4ca94f1b35fcd266beda6ff38a45c",
    "engine/models/provenance.py": "8b7fc0331e7c4e73359b8f2306b828c112eafbde",
    "engine/transits/crossing.py": "96435aeacf3b475dc2732d64042662d46748aa9b",
    "engine/transits/solar_return.py": "dc348cefad56968d0186417d08ad5a7a2bfc71aa",
    "engine/varshaphal/__init__.py": "08c240cadeb78f5d40b171dbe23eb3ffa61096aa",
    "engine/varshaphal/record.py": "5b098d1431951661b0adceda0e3c936cebde5c8c",
    "engine/varshaphal/store.py": "17ffed5ed66fa1ff1c9b0da9a5ba3c16c44079c0",
    # P2 (TAJIKA_DIGNITY_V1)
    "engine/varshaphal/tajika_dignity.py": "2840b7d9ff97899acf2fa3b7b1b19dd0a33dcc12",
    # Re-pinned under ADR-0156 s7 (Amendment A1: the declared consumer VARSHESH_V1); 070a256 at fbdf6c4.
    "engine/tests/test_tajika_dignity.py": "48b0c2b92d1cd7ab914ad023526b06c06990df4e",
    "validate_tajika_dignity_holdout.py": "ccb41f494e1585520146b25ea07f71c22c520268",
    # Re-pinned under ADR-0156 s7 (Amendment A1: the declared consumer VARSHESH_V1); a17048c at fbdf6c4. Re-pinned again under
    # s10's H2 (enforce_reach: the gate's reach rule as one enforced function); 070f5bb at 56cc700.
    "scripts/certify_tajika_dignity.py": "8aba19f3b648cd3fee961b257ee13dcb819b0fdc",
    "reports/tajika_dignity_v1/a1_cases.json": "9a272ff635eb0375beef92d95aa2a5549f956e1c",
    "reports/tajika_dignity_v1/a1_derive_cases.py": "86dc12b029dad131bcdfd8b2a8f245d7e452b56e",
    "reports/tajika_dignity_v1/derive_freeze.py": "0beff95bd18cbc13f86d93b5ae6038ae523ffc06",
    "reports/tajika_dignity_v1/freeze.json": "aa870e3a239543919fba7085729b186bdf2f09a5",
    "reports/tajika_dignity_v1/g1_reconciliation.json": "51e201a53651946af651df96c5cd2ff82568cd65",
    "reports/tajika_dignity_v1/mutations.json": "79db250fcbd5abd842f08a9ed2975848772dc137",
    "reports/tajika_dignity_v1/mutations.py": "d0a4eb988dd883c730673470f4a63a8b3a20a23e",
    "reports/tajika_dignity_v1/reconcile.py": "08ee24fb52f8c74e35bb45feffded4c8e7bd307e",
    "reports/tajika_dignity_v1/witness/ATTRIBUTION.md": "58545d3e5b839c5fa9842821eca8ebc872827fde",
    "reports/tajika_dignity_v1/witness/notes_claude.md": "3124bd5bd19509030e2f939617619ece943ee95a",
    "reports/tajika_dignity_v1/witness/transcription_ceo.json": "e218d300279c5cbf53cf969084d293b5d2e5217a",
    "reports/tajika_dignity_v1/witness/transcription_claude.json": "328a282674bf18d79fe85dfc776a57288b863717",
}
#: Every file of these folders, pinned at fbdf6c4 (equal to P2's FOLDER_PINS); a file added or removed fails too.
PINNED_FOLDERS = ("engine/evidence", "engine/convergence")
PINS_COMMIT = "fbdf6c4c4200cc9c30201c550208f325b7a9d661"
#: P2's folder pins, read from P2's certifier (itself pinned above), so the two lists cannot drift apart.
PROVENANCE = RecordProvenance(source="synthetic certifier fixture", method="constructed", schema_version="h1-v2")


class GateFailure(Exception):
    """A certification failure."""


def fail(message):
    print("TAJIKA_ASPECT_V1 CERTIFICATION FAIL:", message)
    sys.exit(3)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


fs = independent.fs


def folder_pins():
    tree = ast.parse((ROOT / "scripts" / "certify_tajika_dignity.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "FOLDER_PINS" for t in node.targets):
            return ast.literal_eval(node.value)
    fail("A8: P2's FOLDER_PINS not found")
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
        self.folder = tempfile.TemporaryDirectory(prefix="tajika_aspect_")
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
    """Temporarily replace one of P1's rate bounds (read by P1 and P3 from engine.varshaphal.record)."""

    def __init__(self, planet, value):
        self.planet, self.value = planet, value

    def __enter__(self):
        self.real = record.RATE_BOUNDS[self.planet]
        record.RATE_BOUNDS[self.planet] = self.value

    def __exit__(self, *_):
        record.RATE_BOUNDS[self.planet] = self.real


def forge(store, entities, base_identity, years, **changes):
    """A coherent base record: a held one with fields changed, resealed and stored under a free year. P1's loader checks
    integrity and lineage, not recomputation (ADR-0150's disclosed non-claim), so it reads back: a constructed input."""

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
            raise GateFailure(f"a substitution's anchor is not unique in the module: {old[:70]!r}")
        text = text.replace(old, new)
    name = f"tajika_aspect_variant_{next(_COUNTER)}"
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
    result = subprocess.run([sys.executable, str(ROOT / "validate_tajika_aspect_holdout.py"), "--references"],
                            capture_output=True, text=True)
    if result.returncode != 0:
        fail(f"the validator's reference run failed: {result.stderr[-400:]}")
    data = json.loads(result.stdout)
    r = data["results"]
    counts = {"grid": len(r["a1"]["grid"]), "births": len(r["births"]), "a3": len(r["a3"]["configurations"]),
              "a4": len(r["a4"]["configurations"])}
    if data["engine_imported"] is not False or data["seed"] != independent.SEED or counts != {
            "grid": 23040, "births": BIRTHS, "a3": 58, "a4": 15}:
        fail(f"the references were not produced apart from the engine, from the frozen seed, in full: {counts}")
    return r


def case_from(label, attempt, precision, certainty):
    """A birth drawn like s5.9's, from its own label (a constructed-case search, not the holdout)."""

    data = hashlib.sha256(f"{independent.SEED}:{label}:{attempt}".encode()).digest()
    part = [int.from_bytes(data[8 * k:8 * k + 8], "big") / 2 ** 64 for k in range(4)]
    years = 1 + min(118, int(part[0] * 119))
    latitude = -50.0 + 100.0 * part[1]
    longitude = -180.0 + 360.0 * part[2]
    last = annual.DOMAIN_END - (years + 1) * annual.MEAN_SIDEREAL_YEAR - 3.0
    instant = annual.FIRST_BIRTH + part[3] * (last - annual.FIRST_BIRTH)
    year, month, day, hours = swe.revjul(instant, swe.GREG_CAL)
    seconds = int(hours * 3600.0)
    hour, minute = seconds // 3600, seconds % 3600 // 60
    if precision == "hour":
        minute = 0
    local = f"{year:04d}-{month:02d}-{day:02d}T{hour:02d}:{minute:02d}:00"
    birth = swe.julday(year, month, day, hour + minute / 60.0, swe.GREG_CAL)
    return {"index": f"{label}-{attempt}", "local": local, "birth": birth, "years": years, "latitude": latitude,
            "longitude": longitude, "precision": precision, "half_width_seconds": annual.HALF_WIDTH[precision],
            "certainty": certainty}


def find_c1():
    """A6(e) c1: an hour birth whose scanned Moon crosses a configuration surface (two or more values in the scan)."""

    for attempt in range(240):
        item = independent.component_expected(case_from("tajika-aspect-constructed-c1", attempt, "hour", "uncertain"))
        crossing = sorted(output for output, values in item["sets"].items()
                          if output.startswith("configuration.") and "Moon" in output.split(".") and len(values) >= 2)
        if crossing:
            return dict(item, crossing=crossing)
    fail("A6(e) c1: no instance found by the validator's search")
    return None


#: A6(e) c3: forged bases over the first holdout base's return t*, each (planet: (longitude, speed)) changed and the window
#: [t* - before, t* + after]; `probe` names the planets whose boxes are sampled.
C3_CASES = (
    ("c3a a box across |v(Mercury)| = |v(Venus)|", {"Mercury": (100.0, 1.1), "Venus": (225.0, 1.0)}, 0.01, 0.01,
     ("Mercury",)),
    ("c3b t* = r0, retrograde", {"Mercury": (30.5, -1.5), "Saturn": (180.0, None)}, 0.0, 0.5, ("Mercury",)),
    ("c3b t* = r1, retrograde", {"Mercury": (29.5, -1.5), "Saturn": (180.0, None)}, 0.5, 0.0, ("Mercury",)),
    ("c3b t* = r0, direct", {"Mercury": (29.5, 1.5), "Saturn": (180.0, None)}, 0.0, 0.5, ("Mercury",)),
    ("c3b t* = r1, direct", {"Mercury": (30.5, 1.5), "Saturn": (180.0, None)}, 0.5, 0.0, ("Mercury",)),
    ("c3c ETA alone across a band edge", {"Mercury": (30.0000005, 1.5), "Saturn": (180.0, None)}, 0.0, 0.0, ("Mercury",)),
    ("c3d the Moon's box across five configuration labels", {"Moon": (100.0, 13.0), "Saturn": (280.0, 0.1)}, 0.125, 0.125,
     ("Moon",)),
    ("c3e O1 by the aspecting planet's orb", {"Sun": (10.0, 1.0), "Mars": (144.0, 0.5)}, 0.0, 0.0, ()),
)

#: A6(e) c4 (ADR-0155 s7, the CEO's B1): forged bases with Delta = 0, so each speed box is v +- (2J + ETA): Mercury about
#: [v - 0.240001, v + 0.240001], Venus about [v - 0.002801, v + 0.002801]. Mercury can be retrograde (c4a) or direct (c4b)
#: only at magnitudes below Venus's, so in that direction it can never be the swifter. s5.5's possible set is exact: the
#: configuration's whole set must equal the set derived by hand below, and the validator's values over both boxes.
#: (name, changes, output, the exact possible set)
C4_CASES = (
    ("c4a Mercury 5 at +0.08, Venus 10 at +0.22 (the CEO's case)", {"Mercury": (5.0, 0.08), "Venus": (10.0, 0.22)},
     "configuration.Mercury.Venus", {"NO_RESULT", "ISARAPHA;Venus", "ITTHASALA_ONGOING;Mercury"}),
    ("c4b its mirror: Mercury 5 at -0.08, Venus 10 at -0.22", {"Mercury": (5.0, -0.08), "Venus": (10.0, -0.22)},
     "configuration.Mercury.Venus", {"NO_RESULT", "ISARAPHA;Venus", "NONE;Mercury"}),
)


class Context:
    """The references, the issued holdout bases, the constructed cases and the refusal fixture: built once, before any engine
    output is compared, and shared by the gates, the negative controls and the mutation runner."""

    def __init__(self):
        swe.set_ephe_path(str(ROOT))
        self.freeze = json.loads(FREEZE.read_text(encoding="utf-8"))
        self.refs = references()
        self.c1 = find_c1()
        self.fx = Fixture()
        self.holdout = []
        for item in self.refs["births"]:
            _owner, _binding, base = issued(self.fx, item)
            self.holdout.append((item, base.identity, record._load_base(self.fx.store, self.fx.entities, base.identity)[0]))
        first, first_id, held = self.holdout[0]
        self.c1_base = issued(self.fx, self.c1)[2]
        with swap_bound("Moon", 1.0):  # c2: P1's own rate proof fails for the Moon
            self.c2_base = issued(self.fx, first)[2]
        years = iter(y for y in range(1, 120) if y != first["years"])
        t_star = held.return_julian_day
        self.c3 = []
        for name, changes, before, after, probe in C3_CASES:
            planets = tuple((p, changes[p][0], speed if changes[p][1] is None else changes[p][1]) if p in changes else
                            (p, lon, speed) for p, lon, speed in held.planets)
            window = (t_star - before, t_star + after)
            forged = forge(self.fx.store, self.fx.entities, first_id, next(years), planets=planets, return_julian_day=t_star,
                           return_interval=window)
            self.c3.append({"name": name, "base": forged, "probe": probe})
        self.c4 = []
        for name, changes, output, expected in C4_CASES:
            planets = tuple((p, *changes[p]) if p in changes else (p, lon, speed) for p, lon, speed in held.planets)
            forged = forge(self.fx.store, self.fx.entities, first_id, next(years), planets=planets, return_julian_day=t_star,
                           return_interval=(t_star, t_star))
            self.c4.append({"name": name, "base": forged, "output": output, "expected": expected})
        self.refusals = refusal_fixture(first)

    def close(self):
        self.fx.close()
        self.refusals["fixture"].close()


def refusal_fixture(item):
    """A6(f): a held base, a relabelled coherent forgery, a tampered stored base and a superseded base, in their own stores."""

    fx = Fixture()
    owner, binding, base = issued(fx, item)
    relabelled = forge(fx.store, fx.entities, base.identity, item["years"] % 119 + 1,
                       entity=fx.entities.persist(person(chart(item["local"], item["latitude"], item["longitude"]))).value)
    _owner2, _binding2, tampered = issued(fx, dict(item, latitude=item["latitude"] / 2.0))
    owner3, _binding3, superseded_base = issued(fx, dict(item, latitude=item["latitude"] / 3.0))
    fx.entities.append_revision(owner3, person(chart(item["local"], item["latitude"] / 3.0, item["longitude"] + 1.0)),
                                "synthetic correction")
    # Last: P1's store checks its inventory before every write, and this drops one of its guards.
    raw = sqlite3.connect(str(fx.store.path), isolation_level=None)
    raw.execute("DROP TRIGGER bases_no_update")
    text = fx.store._base_payload(tampered.identity).replace('"VARSHA_RECORD_V1"', '"VARSHA_RECORD_V9"')
    raw.execute("UPDATE annual_bases SET payload = ? WHERE identity = ?", (text, tampered.identity))
    raw.close()
    held = record._load_base(fx.store, fx.entities, base.identity)[0]
    stray = hashlib.sha256(b"a hand-built base with no stored record behind it").hexdigest()
    return {"fixture": fx, "base": base.identity, "held": held, "relabelled": relabelled.identity,
            "tampered": tampered.identity, "superseded": superseded_base.identity, "stray": stray}


# ------------------------------------------------------------------------------------------------------- gate checks


def check_a0_witness(path=WITNESS):
    """A0(a), first part (and NC15): the witness file hashes to s4's value."""

    return [] if sha256(path) == FROZEN_SHA256["witness/transcription_claude.json"] else \
        [f"A0 {Path(path).name} does not hash to ADR-0155 s4's value"]


def check_a0_tables(ctx):
    """A0(a): the engine's constants equal freeze.json's tables cell by cell, and the validator's copies equal the engine's."""

    found = []
    fz = ctx.freeze
    for p, cell in fz["places"].items():
        if ta.PLACE_KIND.get(int(p)) != cell["kind"] or ta.PLACE_VALUE.get(int(p)) != F(cell["samarasimha_value"]):
            found.append(f"A0 place {p}")
    if set(ta.PLACE_KIND) != {int(p) for p in fz["places"]} or set(ta.ASPECT_PLACES) != {int(p) for p in fz["places"]} or \
            set(range(1, 13)) - set(ta.ASPECT_PLACES) != set(fz["no_aspect_places"]):
        found.append("A0 the aspect places")
    if ta._BY_PLACE != frozenset(int(p) - 1 for p in fz["places"]):
        found.append("A0 the places by sign count")
    for r, row in fz["n3_rules"].items():
        if (int(r) in ta.N3_RULES) != (row is not None) or \
                (row is not None and tuple(F(v) for v in ta.N3_RULES[int(r)]) != tuple(F(v) for v in row)):
            found.append(f"A0 N3 rule r = {r}")
    if {p: F(v) for p, v in ta.ORBS.items()} != {p: F(v) for p, v in fz["orbs"].items()}:
        found.append("A0 orbs")
    for name, value, key in (("PERFECTED_LIMIT", ta.PERFECTED_LIMIT, "perfected_limit"),
                             ("ISARAPHA_LIMIT", ta.ISARAPHA_LIMIT, "isarapha_limit"),
                             ("STATION_SPEED", ta.STATION_SPEED, "station_speed"),
                             ("RELATIVE_SPEED", ta.RELATIVE_SPEED, "relative_speed")):
        if F(value) != F(fz[key]):
            found.append(f"A0 {name}")
    for name, table, key in (("ACCELERATION_BOUNDS", ta.ACCELERATION_BOUNDS, "acceleration_bounds"),
                             ("SPEED_DEPARTURE_BOUNDS", ta.SPEED_DEPARTURE_BOUNDS, "speed_departure_bounds")):
        if {p: F(v) for p, v in table.items()} != {p: F(v) for p, v in fz[key].items()}:
            found.append(f"A0 {name}")
    return found + independent.check_constants(ta)


point_record = independent.point_record
engine_config = independent.engine_config
exact_input = independent.exact_input
opt = independent.opt


def spec_value(item):
    """An input as given: the exact Fraction for ("exact", n/d), the float itself for ("float", hex)."""

    return exact_input(item) if item[0] == "exact" else float.fromhex(item[1])


def run_config(inputs):
    pa, la, va, pb, lb, vb = inputs
    return engine_config(ta.configuration(pa, spec_value(la), spec_value(va), pb, spec_value(lb), spec_value(vb)))


def check_a1(ctx):
    """A1: the engine's N3 equals the validator's over the grid, the band edges, every place with both orders of the degrees
    (with the place, kind, value and O1), and the value intervals."""

    found = []
    a1 = ctx.refs["a1"]
    for j, value in enumerate(a1["grid"]):
        got = fs(ta.aspect_value(0, F(j, 64)).value)
        if got != value:
            found.append(f"A1 grid d = {j}/64: {got}, validator {value}")
            if len(found) > 20:
                break
    for edge in a1["edges"]:
        got = point_record(ta.aspect_value(0.0, float.fromhex(edge["aspected"])))
        if got != {k: edge[k] for k in got}:
            found.append(f"A1 edge {edge['aspected']}: {got}")
    for pair in a1["pairs"]:
        la, lb = F(pair["aspecting"]), F(pair["aspected"])
        point = ta.aspect_value(la, lb)
        got = {**point_record(point), "kind": point.kind, "place_value": opt(point.place_value)}
        if got != {k: pair[k] for k in got}:
            found.append(f"A1 pair {pair['aspecting']} {pair['aspected']}: {got}")
        if ta.place(la, lb) != pair["place"]:
            found.append(f"A1 place {pair['aspecting']} {pair['aspected']}")
        for planet, value in pair["o1"].items():
            if ta.o1_class(planet, la, lb) != value:
                found.append(f"A1 O1 {planet} {pair['aspecting']} {pair['aspected']}")
    for item in a1["intervals"]:
        r = ta.value_interval(float.fromhex(item["low"]), float.fromhex(item["high"]))
        got = {"remainders": list(r.remainders), "infimum": fs(r.infimum), "infimum_attained": r.infimum_attained,
               "supremum": fs(r.supremum), "supremum_attained": r.supremum_attained}
        if got != {k: item[k] for k in got}:
            found.append(f"A1 interval {item['low']} {item['high']}: {got}")
    return found


def check_configurations(ctx, key):
    found = []
    for case in ctx.refs[key]["configurations"]:
        got = run_config(case["inputs"])
        if got != {k: case[k] for k in got}:
            found.append(f"{key.upper()} {case['name']}: engine {got['value']}, validator {case['value']}")
    return found


def check_a2(ctx):
    """A2: the validator's known answers, and each known value's and example's place, kind and value from T1."""

    found = []
    a2 = ctx.refs["a2"]
    for row in a2["rows"]:
        if fs(ta.aspect_value(0, F(row["d"])).value) != row["value"]:
            found.append(f"A2(a) d = {row['d']}")
    for item in a2["values"]:
        got = ta.aspect_value(F(item["aspecting"]), F(item["aspected"]))
        if not item["agrees_with_freeze"] or item.get("n2_agrees") is False or \
                (fs(got.d), fs(got.f), got.remainder, fs(got.value)) != (item["d"], item["f"], item["r"], item["value"]):
            found.append(f"A2 {item['label']}: engine {fs(got.value)}, validator {item['value']}")
    for item in a2["configurations"]:
        la, va, lb, vb = (F(v) for v in item["inputs"])
        got = engine_config(ta.configuration(item["a"], la, va, item["b"], lb, vb))
        expected = {k: item[k] for k in got}
        if not item["agrees_with_freeze"] or got != expected:
            found.append(f"A2 {item['example']}: engine {got}, validator {expected}")
    for item in ctx.refs["a2"]["values"]:
        mine = independent.aspect_point(F(item["aspecting"]), F(item["aspected"]))
        got = ta.aspect_value(F(item["aspecting"]), F(item["aspected"]))
        if (got.place, got.kind, got.place_value, got.remainder_place) != \
                (mine["place"], mine["kind"], mine["place_value"], mine["remainder_place"]):
            found.append(f"A2 {item['label']}: place {got.place} {got.kind} {got.place_value}")
    for item in ctx.freeze["known_configurations"]:
        la, lb = F(item["longitude_a"]), F(item["longitude_b"])
        if ta.place(la, lb) != item["place_a_to_b"] or ta.aspect_value(la, lb).place != item["place_a_to_b"]:
            found.append(f"A2 {item['label']}: place")
    found += check_e3_diagram(ctx)
    return found


#: A2 (ADR-0155 s7, the CEO's E3 finding): W1 printed 267's diagram gives Venus 29 Aquarius and Jupiter 4 Pisces exactly
#: (329 and 334 degrees), so y = 5. The frozen E3 (Venus 329.5, y = 9/2) is a synthetic representative of the prose "last
#: degree" and stays as frozen; this is the diagram's own case. The speeds are freeze.json's synthetic example speeds.
E3_DIAGRAM = {"example": "E3-diagram", "locator": "printed 267, the diagram (Ve 29, Ju 4)", "a": "Venus", "longitude_a": "329",
              "b": "Jupiter", "longitude_b": "334", "place_a_to_b": 2,
              "expected": {"value": "ITTHASALA_CROSS_SIGN;Venus", "label": "ITTHASALA_CROSS_SIGN", "swifter": "Venus",
                           "slower": "Jupiter", "reasons": [], "x": None, "y": "5", "strength": None}}


def check_e3_diagram(ctx):
    """The diagram's E3: the engine equals the validator's configuration and the stated answer, and the place is 2."""

    item, speeds = E3_DIAGRAM, ctx.freeze["example_speeds"]
    la, lb, va, vb = F(item["longitude_a"]), F(item["longitude_b"]), F(speeds[item["a"]]), F(speeds[item["b"]])
    got = engine_config(ta.configuration(item["a"], la, va, item["b"], lb, vb))
    mine = independent.config_record(independent.configuration(item["a"], la, va, item["b"], lb, vb))
    found = []
    if got != mine or got != item["expected"]:
        found.append(f"A2 {item['example']}: engine {got}, validator {mine}, stated {item['expected']}")
    if ta.place(la, lb) != item["place_a_to_b"] or ta.aspect_value(la, lb).place != item["place_a_to_b"]:
        found.append(f"A2 {item['example']}: place")
    return found


def state_of(component, output):
    return next(s for s in component.states if s.output == output)


def check_a3(ctx):
    """A3: orb membership at equality (the validator's cases), and O1 in the component by the aspecting planet's orb."""

    found = check_configurations(ctx, "a3")
    for case in ctx.refs["a3"]["o1"]:
        la, lb = float.fromhex(case["aspecting"]), float.fromhex(case["aspected"])
        if ta.o1_class(case["planet"], la, lb) != case["value"] or \
                ta.o1_class(case["other_planet"], la, lb) != case["other_value"]:
            found.append(f"A3 O1 {case['planet']} {case['aspecting']} {case['aspected']}")
    case = next(c for c in ctx.c3 if c["name"].startswith("c3e"))
    component = ta.issue_component(ctx.fx.store, ctx.fx.entities, case["base"].identity)
    stored = {p: F(lon) for p, lon, _v in case["base"].planets}
    for a, b in (("Sun", "Mars"), ("Mars", "Sun")):
        expected = independent.o1(a, stored[a], stored[b])
        state = state_of(component, f"o1.{a}.{b}")
        if (state.state, state.values) != ("STABLE", (expected,)):
            found.append(f"A3 component o1.{a}.{b}: {state.state} {state.values}, validator {expected}")
    return found


def check_a4(ctx):
    return check_configurations(ctx, "a4")


def imported_names(text):
    names = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add(node.module or "")
            names |= {f"{node.module}.{alias.name}" for alias in node.names if node.module == "engine.varshaphal"}
    return names


#: ADR-0156 s7 (Amendment A1): the one engine module that may name TAJIKA_ASPECT_V1, VARSHESH_V1, which DP-045 s12.1 makes
#: depend on it. Every other engine module that names it still fails A5.
DECLARED_CONSUMERS = frozenset({"engine/varshaphal/varshesh.py"})


def reaching_modules(root):
    """The engine modules under `root`, outside the tests and the module itself, that name TAJIKA_ASPECT_V1, sorted."""

    found = []
    for path in sorted((root / "engine").rglob("*.py")):
        if "tests" in path.parts or path.relative_to(root) == MODULE.relative_to(ROOT):
            continue
        text = path.read_text(encoding="utf-8-sig")
        if "tajika_aspect" in text or any("tajika_aspect" in name for name in imported_names(text)):
            found.append(path.relative_to(root).as_posix())
    return found


def enforce_reach(root):
    """A5's reach rule, enforced (ADR-0156 s7, with s10's H2): the engine modules under `root` that name TAJIKA_ASPECT_V1 must be
    exactly the declared consumer, or the certification fails (exit 3). gate_a5 calls it on the live tree; VARSHESH_V1's
    negative control calls this same function on a tree with a planted importer. Returns the reaching modules."""

    reaching = reaching_modules(root)
    if reaching != sorted(DECLARED_CONSUMERS):
        undeclared = sorted(set(reaching) - DECLARED_CONSUMERS)
        fail(f"A5: {undeclared or reaching} reaches TAJIKA_ASPECT_V1; only ADR-0156 s7's declared consumer may")
    return reaching


def check_a5(ctx):
    """A5: s5.6's import rule, by AST, over the module under test."""

    found = []
    for name in imported_names(source_of(ta)):
        if name.split(".")[0] in sys.stdlib_module_names or name == "__future__":
            continue
        if name not in ALLOWED_ENGINE_IMPORTS or name.startswith(FORBIDDEN_PREFIXES):
            found.append(f"A5 the module imports {name}")
    return found


def components(ctx, items):
    return [(item, base, ta.issue_component(ctx.fx.store, ctx.fx.entities, identity)) for item, identity, base in items]


def check_a6a(ctx):
    """A6(a): each component names its base; the base is unchanged; a reissue is byte-identical; the payload holds exactly
    s5.5's fields; the identity is the payload's SHA-256; nothing is persisted."""

    found = []
    before = row_counts(ctx.fx.store)
    payloads = {identity: ctx.fx.store._base_payload(identity) for _item, identity, _base in ctx.holdout}
    for item, identity, base in ctx.holdout:
        first = ta.issue_component(ctx.fx.store, ctx.fx.entities, identity)
        again = ta.issue_component(ctx.fx.store, ctx.fx.entities, identity)
        payload = ta.component_payload(first)
        label = f"A6(a) birth {item['index']}"
        if first.base != identity or base.identity != identity:
            found.append(f"{label}: the component does not name its base")
        if payload != ta.component_payload(again) or first != again:
            found.append(f"{label}: a reissue differs")
        if hashlib.sha256(payload.encode("utf-8")).hexdigest() != first.identity:
            found.append(f"{label}: the identity is not the payload's SHA-256")
        content = json.loads(payload)
        if set(content) != COMPONENT_FIELDS or content["type"] != "TajikaAspectComponent" or \
                content["capability"] != "TAJIKA_ASPECT_V1" or content["version"] != "P3":
            found.append(f"{label}: the payload's fields are not s5.5's: {sorted(content)}")
        if len(first.states) != OUTPUTS_PER_BIRTH or len(first.values) != 42 or len(first.configurations) != 21:
            found.append(f"{label}: not 147 outputs, 42 values and 21 configurations")
    if {identity: ctx.fx.store._base_payload(identity) for _item, identity, _base in ctx.holdout} != payloads:
        found.append("A6(a) a base's stored bytes changed")
    if row_counts(ctx.fx.store) != before:
        found.append("A6(a) issuing a component wrote to P1's store")
    return found


def place_rule(base, a, b):
    """P1's rule for a place over the base's joint cells, restated (s5.5)."""

    states = {s.output: s for s in base.states}
    sa, sb = states[f"sign.{a}"], states[f"sign.{b}"]
    possible = {(y - x) % 12 + 1 for x in sa.possible for y in sb.possible}
    if "UNKNOWN" in (sa.state, sb.state):
        return "UNKNOWN", possible
    attained = {(dict(c.values)[f"sign.{b}"] - dict(c.values)[f"sign.{a}"]) % 12 + 1 for c in base.cells}
    if len(possible) == 1:
        return "STABLE", possible
    return ("UNSTABLE" if possible == attained else "UNKNOWN"), possible


def check_place_rule(component, base, label):
    found = []
    for state in component.states:
        if state.output.startswith("place.") and not (state.state == "UNKNOWN" and not state.possible):
            _kind, a, b = state.output.split(".")
            expected, possible = place_rule(base, a, b)
            if (state.state, set(state.possible)) != (expected, possible):
                found.append(f"{label}: {state.output} {state.state} {state.possible}, P1's rule {expected} {sorted(possible)}")
    return found


def check_a6b(ctx, counts=None):
    """A6(b), (c) and (d): the holdout against the validator's dense scan, s5.5's enclosures and the at-recorded values;
    the places by P1's rule; the STABLE floor."""

    counts = {"STABLE": 0, "UNSTABLE": 0, "UNKNOWN": 0} if counts is None else counts
    found = []
    for item, base, component in components(ctx, ctx.holdout):
        label = f"birth {item['index']}"
        found += independent.check_component(component, item, label, counts, base, ta)
        found += check_place_rule(component, base, label)
    if counts["STABLE"] < MIN_STABLE:
        found.append(f"A6(d) {counts['STABLE']} STABLE, below the floor of {MIN_STABLE}")
    return found


def outputs_of(planet, where):
    """{output: value} of every non-place output naming `planet`, by the validator's functions."""

    found = {}
    for other in ta.PLANETS:
        if other == planet:
            continue
        for a, b in ((planet, other), (other, planet)):
            point = independent.aspect_point(where[a][0], where[b][0])
            found[f"remainder.{a}.{b}"] = point["remainder"]
            found[f"o1.{a}.{b}"] = independent.o1(a, where[a][0], where[b][0])
        p, q = sorted((planet, other), key=ta.PLANETS.index)
        found[f"configuration.{p}.{q}"] = independent.configuration(p, where[p][0], where[p][1], q, where[q][0],
                                                                    where[q][1])["value"]
    return found


def probe(component, base, planet):
    """A6(e) c3: the validator's values at points of the frozen box (s5.5, the validator's statement of it) of one planet,
    the others at their recorded values: a 33-point longitude grid with its ends and centre, by the speeds of a 17-point grid
    and every speed surface inside the box. Each value must be possible (or the STABLE value)."""

    states = {s.output: s for s in component.states}
    r0, r1 = base.return_interval
    box = independent.enclosures(base.planets, base.return_julian_day, r0, r1)[planet]
    stored = {p: (F(lon) % 360, F(v)) for p, lon, v in base.planets}
    lons = [box["longitude"] - box["radius"] + 2 * box["radius"] * j / 32 for j in range(33)]
    lo, hi = box["speed"] - box["spread"], box["speed"] + box["spread"]
    speeds = {lo + (hi - lo) * j / 16 for j in range(17)}
    for q, (_l, v) in stored.items():
        for s in (abs(v), abs(v) + independent.RELATIVE, abs(v) - independent.RELATIVE):
            speeds |= {x for x in (s, -s) if lo <= x <= hi}
    speeds |= {x for x in (F(0), independent.STATION, -independent.STATION) if lo <= x <= hi}
    found, seen = [], set()
    for lon in lons:
        for speed in sorted(speeds):
            where = dict(stored)
            where[planet] = (lon, speed)
            for output, value in outputs_of(planet, where).items():
                state = states[output]
                if value not in state.possible and (output, value) not in seen:
                    seen.add((output, value))
                    found.append(f"{output}: {value} at {float(lon):.7f}, {float(speed):.4f} is not possible "
                                 f"({state.state} {list(state.possible)})")
    return found


def box_values(base, output):
    """A6(e) c4: the validator's values of one configuration over both planets' frozen boxes (its statement of s5.5), jointly:
    each longitude at its ends and centre, each speed on a 9-point grid with 0, +-1/60, and every speed at which its magnitude
    is the other box's end magnitude, or that plus or minus 1/60."""

    _kind, p, q = output.split(".")
    r0, r1 = base.return_interval
    boxes = independent.enclosures(base.planets, base.return_julian_day, r0, r1)

    def points(planet, other):
        box, far = boxes[planet], boxes[other]
        lons = [box["longitude"] + box["radius"] * j for j in (-1, 0, 1)]
        lo, hi = box["speed"] - box["spread"], box["speed"] + box["spread"]
        speeds = {lo + (hi - lo) * j / 8 for j in range(9)}
        speeds |= {x for x in (F(0), independent.STATION, -independent.STATION) if lo <= x <= hi}
        for end in (far["speed"] - far["spread"], far["speed"] + far["spread"]):
            for s in (abs(end), abs(end) + independent.RELATIVE, abs(end) - independent.RELATIVE):
                speeds |= {x for x in (s, -s) if lo <= x <= hi}
        return lons, sorted(speeds)

    (p_lons, p_speeds), (q_lons, q_speeds) = points(p, q), points(q, p)
    return {independent.configuration(p, la, va, q, lb, vb)["value"]
            for la in p_lons for va in p_speeds for lb in q_lons for vb in q_speeds}


def one_sided(longitude, bound, t_star, r0, r1):
    """ADR-0151 s12's B1: the withdrawn one-sided enclosure, for comparison only."""

    L, B = F(longitude), F(bound)
    return L - B * (F(t_star) - F(r0)) - F(record.ETA), L + B * (F(r1) - F(t_star)) + F(record.ETA)


def endpoints(base, planet):
    """The true longitudes at r0 and r1 of the constant-speed trajectory through the recorded point."""

    lon, speed = next((F(l), F(v)) for p, l, v in base.planets if p == planet)
    r0, r1 = base.return_interval
    t = F(base.return_julian_day)
    return {"r0": lon + speed * (F(r0) - t), "r1": lon + speed * (F(r1) - t)}


def check_a6e(ctx, log=None):
    """A6(e): c1 (a searched hour birth across a configuration surface), c2 (a lowered Moon bound), c3 (function-level boxes:
    speeds, asymmetric windows, ETA, interior labels, O1), c4 (exact whole possible sets where a direction of motion cannot
    make the swifter; ADR-0155 s7)."""

    found = []
    c1 = ta.issue_component(ctx.fx.store, ctx.fx.entities, ctx.c1_base.identity)
    found += [f"c1 {f}" for f in independent.check_component(c1, ctx.c1, "c1", {"STABLE": 0, "UNSTABLE": 0, "UNKNOWN": 0},
                                                             ctx.c1_base, ta)]
    for output in ctx.c1["crossing"]:
        state = state_of(c1, output)
        if state.state != "UNKNOWN" or len(state.possible) < 2 or not set(ctx.c1["sets"][output]) <= set(state.possible):
            found.append(f"c1 {output}: {state.state} {state.possible}, scan {ctx.c1['sets'][output]}")
    with swap_bound("Moon", 1.0):
        c2 = ta.issue_component(ctx.fx.store, ctx.fx.entities, ctx.c2_base.identity)
    recorded = dict(c2.at_recorded_birth)
    moon = [s for s in c2.states if "Moon" in s.output.split(".")]
    if len(moon) != 42 or any(s.state != "UNKNOWN" or recorded[s.output] is not None for s in moon) or \
            any(v.state != "UNKNOWN" for v in c2.values if "Moon" in (v.aspecting, v.aspected)):
        found.append(f"c2: not every Moon output UNKNOWN: {[(s.output, s.state) for s in moon if s.state != 'UNKNOWN'][:4]}")
    contained = {}
    for case in ctx.c3:
        base = case["base"]
        component = ta.issue_component(ctx.fx.store, ctx.fx.entities, base.identity)
        for planet in case["probe"]:
            found += [f"{case['name']} {f}" for f in probe(component, base, planet)]
        if case["name"].startswith("c3b"):
            r0, r1 = base.return_interval
            ends = endpoints(base, "Mercury")
            end = ends["r1"] if case["name"].startswith("c3b t* = r0") else ends["r0"]
            stored = {p: (F(lon) % 360, F(v)) for p, lon, v in base.planets}
            where = dict(stored)
            where["Mercury"] = (end % 360, stored["Mercury"][1])
            for output, value in outputs_of("Mercury", where).items():
                if value not in state_of(component, output).possible:
                    found.append(f"{case['name']}: the true endpoint's {output} {value} is not possible")
            low, high = one_sided(stored["Mercury"][0], record.RATE_BOUNDS["Mercury"], base.return_julian_day, r0, r1)
            contained[case["name"]] = low <= end <= high
    expected = {"c3b t* = r0, retrograde": False, "c3b t* = r1, retrograde": False, "c3b t* = r0, direct": True,
                "c3b t* = r1, direct": True}
    if contained != expected:
        found.append(f"c3b: the one-sided formula's containment of the true endpoints is not as constructed: {contained}")
    exact = {}
    for case in ctx.c4:
        component = ta.issue_component(ctx.fx.store, ctx.fx.entities, case["base"].identity)
        state = state_of(component, case["output"])
        sampled = box_values(case["base"], case["output"])
        if sampled != case["expected"]:
            found.append(f"{case['name']}: the validator's values over the boxes {sorted(sampled)} are not the set derived "
                         f"{sorted(case['expected'])}")
        if set(state.possible) != case["expected"]:
            found.append(f"{case['name']}: {case['output']} possible {list(state.possible)}, exactly "
                         f"{sorted(case['expected'])} expected")
        exact[case["name"]] = sorted(state.possible)
    if log is not None:
        log.update({"c1_birth": ctx.c1["local"], "c1_crossing": ctx.c1["crossing"],
                    "c3b_one_sided_contains_true_endpoint": contained,
                    "c3_cases": [case["name"] for case in ctx.c3],
                    "c4_exact_possible_sets": exact})
    return found


REFUSALS = (
    ("a hand-built base: an identity with no stored record", "stray", "no such base record"),
    ("a relabelled coherent base", "relabelled", "lineage differs"),
    ("a tampered stored base", "tampered", "does not hash to its identity"),
    ("a superseded base", "superseded", "superseded"),
    ("a malformed identity", "malformed", "64 lower-case hexadecimal digits"),
    ("a wrong store", "wrong_store", "read from a VarshaphalStore"),
    ("an AnnualBase object in place of an identity (hand-built)", "object", "64 lower-case hexadecimal digits"),
)


def check_a6f(ctx, log=None):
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
            ta.issue_component(store, fx.entities, base)
        except ta.TajikaAspectError as error:
            if message not in str(error):
                found.append(f"A6(f) {label}: refused with another message: {error}")
            elif log is not None:
                log.append(label)
            continue
        except Exception as error:  # noqa: BLE001 - any other exception is a wrong refusal
            found.append(f"A6(f) {label}: raised {type(error).__name__}, not TajikaAspectError")
            continue
        found.append(f"A6(f) not refused: {label}")
    if {key: fx.store._base_payload(r[key]) for key in before} != before:
        found.append("A6(f) a refusal changed a stored base")
    return found


CHECKS = {"A0": check_a0_tables, "A1": check_a1, "A2": check_a2, "A3": check_a3, "A4": check_a4, "A5": check_a5,
          "A6a": check_a6a, "A6b": check_a6b, "A6e": check_a6e, "A6f": check_a6f}


def checks(mod, ctx, names=None):
    """{check: failures} with the certifier's `ta` rebound to `mod` for the call (a negative control or a mutant; the real
    module for the baseline); an exception is a failure of that check. The gates call the checks directly on the real module."""

    global ta
    real, ta = ta, mod
    result = {}
    try:
        for name in names or CHECKS:
            try:
                result[name] = CHECKS[name](ctx)
            except Exception as error:  # noqa: BLE001 - a crash is a rejection, recorded with its type
                result[name] = [f"{name} raised {type(error).__name__}: {error}"]
    finally:
        ta = real
    return result


# ------------------------------------------------------------------------------------------------------------ A0


def run(script, *args, cwd):
    return subprocess.run([sys.executable, str(script), *map(str, args)], capture_output=True, text=True, cwd=cwd)


def gate_a0(ctx):
    for name, digest in FROZEN_SHA256.items():
        if sha256(OUT / name) != digest:
            fail(f"A0: {name} does not hash to ADR-0155 s5's value")
    result = run(OUT / "derive_freeze.py", "--check", cwd=OUT)
    if result.returncode != 0:
        fail(f"A0(a): derive_freeze.py does not reproduce freeze.json: {result.stdout[-200:]}{result.stderr[-200:]}")
    require("A0(a)", check_a0_tables(ctx))
    with tempfile.TemporaryDirectory(prefix="tajika_aspect_a0_") as folder:
        folder = Path(folder)
        result = run(OUT / "reconcile.py", WITNESS, WITNESS, cwd=folder)
        report = json.loads(result.stdout)
        if result.returncode != 0 or report["compared_cells"] != COMPARED_CELLS or report["disagreements"]:
            fail(f"A0(b): the witness against itself: {report['compared_cells']} compared, "
                 f"{len(report['disagreements'])} disagreements")
        sections = sorted({cell.split("/")[0] for cell in (
            path for path, _v in _leaves(json.loads(WITNESS.read_text(encoding="utf-8")))) if _compared(cell)})
        if sections != sorted(name for name, _plant in PLANTED):
            fail(f"A0(b): the sections with compared cells are not the ten planted: {sections}")
        copy = json.loads(WITNESS.read_text(encoding="utf-8"))
        for _name, plant in PLANTED:
            plant(copy)
        target = folder / "planted.json"
        target.write_text(json.dumps(copy, ensure_ascii=False), encoding="utf-8")
        result = run(OUT / "reconcile.py", target, WITNESS, cwd=folder)
        planted = json.loads(result.stdout)
        reported = sorted(d["cell"].split("/")[0] for d in planted["disagreements"])
        if result.returncode != 1 or reported != sorted(name for name, _plant in PLANTED):
            fail(f"A0(b): ten planted disagreements are not reported exactly: {reported}")
        equal = json.loads(WITNESS.read_text(encoding="utf-8"))
        equal["T6_n3_tuka"]["by_remainder_samarasimha_ratios"]["2"] = "(120 - 4f)/3"
        equal["T4_n2_easy_method"]["by_remainder"]["4"] = "45 - 3f/2"
        target.write_text(json.dumps(equal, ensure_ascii=False), encoding="utf-8")
        result = run(OUT / "reconcile.py", target, WITNESS, cwd=folder)
        if result.returncode != 0 or json.loads(result.stdout)["disagreements"]:
            fail("A0(b): rules written in other but equal forms do not agree")
    if SECOND.exists():
        result = run(OUT / "reconcile.py", SECOND, WITNESS, cwd=OUT)
        second = json.loads(result.stdout)
        if result.returncode != 0 or second["compared_cells"] != COMPARED_CELLS or second["disagreements"]:
            fail(f"A0(c): the second transcription disagrees: {second['disagreements'][:4]}")
        second_state = {"file": SECOND.relative_to(ROOT).as_posix(), "sha256": sha256(SECOND),
                        "compared": second["compared_cells"], "disagreements": 0}
    else:
        second_state = "pending_ceo_check"
    return {"frozen_sha256": FROZEN_SHA256, "derive_freeze": "freeze.json reproduced exactly",
            "tables": "the engine's constants equal freeze.json cell by cell; the validator's copies equal the engine's",
            "reconcile_self": f"{COMPARED_CELLS} compared, 0 disagreements (consistency, not independence)",
            "sections_with_compared_cells": len(PLANTED), "planted_disagreements_reported": len(PLANTED),
            "equal_forms_agree": ["T6 r = 2 as (120 - 4f)/3", "T4 r = 4 as 45 - 3f/2"],
            "second_transcription": second_state}


def _leaves(node, path=()):
    if isinstance(node, dict):
        for key, value in node.items():
            yield from _leaves(value, path + (key,))
    else:
        yield "/".join(path), node


def _compared(path):
    """Whether reconcile.py compares this cell (its own COMPARED patterns, loaded from the frozen file)."""

    global _RECONCILE
    if _RECONCILE is None:
        spec = importlib.util.spec_from_file_location("tajika_aspect_reconcile", OUT / "reconcile.py")
        _RECONCILE = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_RECONCILE)
    return path.split("/")[-1] != "locator" and any(re.fullmatch(p, path) for p in _RECONCILE.COMPARED)


_RECONCILE = None


# ------------------------------------------------------------------------------------------------------- A1 to A6


def require(name, failures):
    if failures:
        fail(f"{name}: {len(failures)} failures; first {failures[:4]}")


def gate_a1(ctx):
    require("A1", check_a1(ctx))
    a1 = ctx.refs["a1"]
    return {"grid": f"d = j/64, j = 0 to 23039 ({len(a1['grid'])} points)", "band_edges": len(a1["edges"]),
            "pairs": len(a1["pairs"]), "value_intervals": len(a1["intervals"]),
            "rule_source": "the validator's N3 from the transcription's T3 rows with Samarasimha's two rows"}


def gate_a2(ctx):
    require("A2", check_a2(ctx))
    a2 = ctx.refs["a2"]
    return {"rows": len(a2["rows"]),
            "known_values": {v["label"]: {"value": v["value"], **({"n2": v["n2_value"]} if "n2_value" in v else {})}
                             for v in a2["values"]},
            "examples": {c["example"]: {"value": c["value"], "x": c["x"], "y": c["y"], "strength": c["strength"]}
                         for c in a2["configurations"]},
            "E2_disclosed": "W1 states perfected at x = 1/60; the frozen 1/120 limit gives ONGOING (not tuned)",
            "E3_provenance": "E3 (Venus 329.5, y = 9/2) is a synthetic representative of the prose 'last degree', kept as "
                             "frozen; W1 printed 267's diagram (Ve 29, Ju 4) is checked as E3-diagram",
            "E3_diagram": {"value": E3_DIAGRAM["expected"]["value"], "y": E3_DIAGRAM["expected"]["y"],
                           "place": E3_DIAGRAM["place_a_to_b"], "locator": E3_DIAGRAM["locator"]}}


def gate_a3(ctx):
    require("A3", check_a3(ctx))
    return {"configuration_cases": len(ctx.refs["a3"]["configurations"]), "o1_cases": len(ctx.refs["a3"]["o1"]),
            "component_o1": "o1.Sun.Mars FULL and o1.Mars.Sun MIDDLING at |w(B) - w(A)| = 14 (c3e)"}


def gate_a4(ctx):
    require("A4", check_a4(ctx))
    return {"cases": [c["name"] for c in ctx.refs["a4"]["configurations"]]}


def gate_a5(ctx):
    require("A5", check_a5(ctx))
    reaching = enforce_reach(ROOT)
    public = {name for name, value in vars(ta).items() if not name.startswith("_") and
              (inspect.isclass(value) or inspect.isfunction(value)) and value.__module__ == ta.__name__}
    if public != PUBLIC_CLASSES | set(PUBLIC_FUNCTIONS):
        fail(f"A5: the public API is not s5.6's: {sorted(public ^ (PUBLIC_CLASSES | set(PUBLIC_FUNCTIONS)))}")
    for name, parameters in PUBLIC_FUNCTIONS.items():
        if tuple(inspect.signature(getattr(ta, name)).parameters) != parameters:
            fail(f"A5: {name}'s parameters are not s5.6's")
    for name in PUBLIC_CLASSES - {"TajikaAspectError"}:
        cls = getattr(ta, name)
        if not dataclasses.is_dataclass(cls) or not cls.__dataclass_params__.frozen:
            fail(f"A5: {name} is not a frozen dataclass")
    control = checks(build_control("drishti", ctx), ctx, ["A1", "A2", "A5"])
    if not (control["A2"] and control["A5"]):
        fail("A5: NC1 (Parashari drishti in place of the places) is not rejected by A2 and A5")
    imports = sorted(n for n in imported_names(SOURCE) if n.split(".")[0] not in sys.stdlib_module_names and n != "__future__")
    return {"imports": imports, "public_api": sorted(public), "engine_modules_reaching_it": reaching,
            "nc1": {k: len(v) for k, v in control.items()}}


def gate_a6(ctx):
    counts = {"STABLE": 0, "UNSTABLE": 0, "UNKNOWN": 0}
    require("A6(a)", check_a6a(ctx))
    require("A6(b, c, d)", check_a6b(ctx, counts))
    constructed = {}
    require("A6(e)", check_a6e(ctx, constructed))
    log = []
    require("A6(f)", check_a6f(ctx, log))
    return {"births": BIRTHS, "holdout": f"seed {independent.SEED}, label {independent.LABEL}", "states": counts,
            "outputs": sum(counts.values()), "min_stable": MIN_STABLE,
            "scan": "every sample of [r0, r1] with the Moon at most 0.05 degree a sample, and the return itself",
            "enclosures": "L +- (B Delta + ETA), v +- (A Delta + 2J + ETA), Delta = max(t* - r0, r1 - t*): every scanned "
                          "longitude and speed inside; each value enclosure equal to s5.5's from the base's stored values "
                          "and holding every scanned N3 value",
            "at_recorded": "equal to the validator's where every surface is more than 0.01 degree and 1e-4 degree a day "
                           "away; a configuration withheld (None) only within its ETA box's speed spread (2J + ETA)",
            "constructed": constructed, "refused": log}


# ------------------------------------------------------------------------------------------------------------ A7


def n_variant(value):
    def rule(d):
        return int(d // 30), d - 30 * int(d // 30), value(d)
    return rule


NEGATIVE_CONTROLS = (
    ("NC1 Parashari drishti in place of the places", ["A2", "A5"], "drishti"),
    ("NC2 N1 (printed 173) in place of N3", ["A1", "A2"], dict(patches={"_n3": n_variant(independent.n1)})),
    ("NC3 N2 (printed 175 to 177) in place of N3", ["A1", "A2"], dict(patches={"_n3": n_variant(independent.n2)})),
    ("NC4 N3 with Vamana's sextile ratios", ["A1", "A2"], dict(patches={"_n3": n_variant(
        lambda d: independent.n3(d, independent.TABLES["vamana_rows"])[2])})),
    ("NC5 O4: half the sum of the two orbs", ["A3"], dict(replacements=[(
        "    orb = ORBS[swifter]\n    k = (_sign(lt) - _sign(ls)) % 12\n",
        "    orb = (ORBS[swifter] + ORBS[slower]) / 2\n    k = (_sign(lt) - _sign(ls)) % 12\n")])),
    ("NC6 O3: twelve degrees for every pair", ["A3"], dict(patches={"ORBS": {p: Fraction(12) for p in ta.PLANETS}})),
    ("NC7 O1 with the aspected planet's orb", ["A3"], dict(replacements=[(
        "        orb, found = ORBS[a], set()\n", "        orb, found = ORBS[b], set()\n")])),
    ("NC8 O2 with the slower planet's orb", ["A2", "A3"], dict(replacements=[(
        "    orb = ORBS[swifter]\n    k = (_sign(lt) - _sign(ls)) % 12\n",
        "    orb = ORBS[slower]\n    k = (_sign(lt) - _sign(ls)) % 12\n")])),
    ("NC9 the value gated by the sign-count place", ["A1"], dict(replacements=[(
        "    return AspectPoint(d, remainder, f, value, where,",
        "    return AspectPoint(d, remainder, f, value if remainder == where - 1 else Fraction(0), where,")])),
    ("NC10 stability judged at the enclosure's ends only", ["A6e"], dict(replacements=[(
        "    probes = points + [(a + b) / 2 for a, b in zip(points, points[1:])]\n", "    probes = [low, high]\n")])),
    ("NC11 the one-sided enclosure of ADR-0151 s12's B1", ["A6e"], dict(replacements=[(
        "    wide = _Box(positions, delta, record.RATE_BOUNDS)\n",
        "    wide = _Box(positions, delta, record.RATE_BOUNDS)\n"
        "    for _p, (_l, _v) in positions.items():\n"
        "        _b = Fraction(record.RATE_BOUNDS[_p])\n"
        "        wide.longitude[_p] = (_l - _b * (t_star - Fraction(low_t)) - Fraction(record.ETA),\n"
        "                              _l + _b * (Fraction(high_t) - t_star) + Fraction(record.ETA))\n")])),
    ("NC12 speeds taken as constant over the interval", ["A6e"], dict(replacements=[(
        "            spread = ACCELERATION_BOUNDS[planet] * delta + 2 * SPEED_DEPARTURE_BOUNDS[planet] + eta\n",
        "            spread = Fraction(0)\n")])),
    ("NC13 a hand-built base accepted", ["A6f"], dict(replacements=[(
        "        annual, _binding = record._load_base(store, entities, base)\n",
        "        annual = base if isinstance(base, record.AnnualBase) else record._load_base(store, entities, base)[0]\n")])),
    ("NC14 an import of engine.parashari.drishti planted in the module", ["A5"], dict(replacements=[(
        "from engine.varshaphal import record\n",
        "from engine.varshaphal import record\nimport engine.parashari.drishti  # noqa: F401\n")])),
    # ADR-0155 s7: the branch the CEO's B1 found, as it stood at 3a9599b (the global absolute-speed margin, then every
    # direction of motion clear of a station, without its own magnitudes).
    ("NC16 the swifter's directions of motion admitted by the global speed margin (B1, as at 3a9599b)", ["A6e"],
     dict(replacements=[(
         "            motions = [(s_retro, t_retro) for s_retro, _s_low, s_high in _motions(*self.speed[swifter])\n"
         "                       for t_retro, t_low, _t_high in _motions(*self.speed[slower]) if s_high - t_low >= RELATIVE_SPEED]\n",
         "            (s_lo, s_hi), (t_lo, t_hi) = self.speed[swifter], self.speed[slower]\n"
         "            _sa, _sb = _abs_range(s_lo, s_hi)\n"
         "            _ta, _tb = _abs_range(t_lo, t_hi)\n"
         "            if _sb - _ta < RELATIVE_SPEED or bp < STATION_SPEED or bq < STATION_SPEED:\n"
         "                continue\n"
         "            motions = [(s_retro, t_retro) for s_retro, _a, _b in _motions(s_lo, s_hi)\n"
         "                       for t_retro, _c, _d in _motions(t_lo, t_hi)]\n")])),
)


def build_control(spec, ctx):
    if spec == "drishti":
        places = (3, 4, 5, 7, 8, 9, 10)  # the union of every planet's drishti places (7th full; Mars, Jupiter, Saturn)
        return variant([("from engine.varshaphal import record\n",
                         "from engine.varshaphal import record\nfrom engine.parashari.drishti import DRISHTI_OFFSETS  # noqa\n")],
                       patches={"ASPECT_PLACES": places, "_BY_PLACE": frozenset(p - 1 for p in places),
                                "PLACE_KIND": {p: "parashari_drishti" for p in places},
                                "PLACE_VALUE": {p: Fraction(60) for p in places}})
    return variant(spec.get("replacements", ()), spec.get("patches"))


def gate_a7(ctx):
    rejected = {}
    for label, gates, spec in NEGATIVE_CONTROLS:
        control = build_control(spec, ctx)
        result = checks(control, ctx, gates)
        missed = [name for name in gates if not result[name]]
        if missed:
            fail(f"A7: {label} is not rejected by {missed}")
        rejected[label] = {name: len(result[name]) for name in gates}
    with tempfile.TemporaryDirectory(prefix="tajika_aspect_nc15_") as folder:
        tampered = Path(folder) / "transcription_claude.json"
        text = WITNESS.read_text(encoding="utf-8").replace('"Mars": "8"', '"Mars": "7"', 1)
        tampered.write_text(text, encoding="utf-8", newline="\n")
        if not check_a0_witness(tampered) or check_a0_witness(WITNESS):
            fail("A7: NC15 (a tampered witness file) is not rejected by A0")
    rejected["NC15 a tampered witness file"] = {"A0": 1}
    return {"controls": len(rejected), "rejected_by": rejected}


# ------------------------------------------------------------------------------------------------------------ A8


def gate_a8():
    pinned = folder_pins()
    for path, blob in {**PINS, **pinned}.items():
        if support._git_blob_id((ROOT / path).read_bytes()) != blob:
            fail(f"A8: {path} differs from its pin (main fbdf6c4; raw bytes)")
    for folder in PINNED_FOLDERS:
        present = {path.relative_to(ROOT).as_posix() for path in (ROOT / folder).rglob("*")
                   if path.is_file() and "__pycache__" not in path.parts}
        if present != {path for path in pinned if path.startswith(folder + "/")}:
            fail(f"A8: {folder} differs in its files from fbdf6c4")
    data = json.loads(MUTATIONS.read_text(encoding="utf-8"))
    module_digest = hashlib.sha256(MODULE.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    if data["module_sha256"] != module_digest or data["runner_sha256"] != sha256(MUTATION_RUNNER):
        fail("A8: the committed mutation results are not for this module and runner")
    unresolved = [r["id"] for r in data["results"] if not (r["killed"] or r.get("equivalent_proof"))]
    if data["count"] < MIN_MUTANTS or len(data["results"]) != data["count"] or unresolved or not data["baseline_passed"]:
        fail(f"A8: the mutation audit is incomplete: {data['count']} mutants, unresolved {unresolved}")
    return {"pinned_files": len(PINS) + len(pinned), "pins_commit": PINS_COMMIT,
            "mutants": data["count"], "killed": sum(1 for r in data["results"] if r["killed"]),
            "equivalent": [r["id"] for r in data["results"] if not r["killed"]],
            "regression": "every certifier, validator and pytest: the CI run and the local regression record (ADR-0155 s6)"}


# ------------------------------------------------------------------------------------------------------------- main


def main():
    tee = support.start_transcript()
    preconditions = support.preflight()
    if check_a0_witness():
        fail("A0(a): the witness file does not hash to ADR-0155 s4's value")
    ctx = Context()
    try:
        gates = {
            "A0_witness_and_transcription": gate_a0(ctx),
            "A1_numeric_method": gate_a1(ctx),
            "A2_known_answers": gate_a2(ctx),
            "A3_orb_membership": gate_a3(ctx),
            "A4_retrograde_and_station": gate_a4(ctx),
            "A5_isolation": gate_a5(ctx),
            "A6_component_and_stability": gate_a6(ctx),
            "A7_negative_controls": gate_a7(ctx),
            "A8_non_invasiveness_and_mutation": gate_a8(),
        }
    finally:
        ctx.close()
    report = {
        "schema": "tajika_aspect_v1_certification",
        "adr": "ADR-0155",
        "date": str(date.today()),
        "scope": ("TAJIKA_ASPECT_V1 (engine/varshaphal/tajika_aspect.py; ADR-0155 s5): the Tajika aspect places counted "
                  "inclusively with Samarasimha's values and kinds; the numeric aspect value by D7 (N3 with Samarasimha's "
                  "sextile ratios), exactly, by the remainder of (aspected - aspecting) with the place reported beside it, "
                  "at a point and over an interval; O1 (the aspecting planet's orb); itthasala, isarapha and NO_RESULT for a "
                  "pair with O2 (the swifter planet's orb) and the twenty-point strengths; and an unpersisted component "
                  "record of a verified VARSHA_RECORD_V1 annual base, each of its 147 outputs proved STABLE across the "
                  "birth-time interval, or UNSTABLE (places) or UNKNOWN, with value enclosures."),
        "holdout_seed": independent.SEED,
        "gates": gates,
        "explicit_non_claims": [
            "certified support pending the CEO's checkpoint and the owner's ratification; no P3 certification PASS is "
            "claimed by the builder",
            "not a reading: no interpretation, prediction, timing or confidence; no year lord and no greater aspect (P4)",
            "V1 configurations are itthasala and isarapha only; no aspect outside the places and none by O3",
            "the geometry (value by remainder, place beside it) is ADR-0155 s5.1's reading of the printed rule, put to the CEO",
            "STATION_SPEED and RELATIVE_SPEED are ACE conventions, not source values",
            "E2: W1 states perfected at x = 1/60; the frozen 1/120 limit gives ONGOING, disclosed and not tuned",
            "the speed bounds A and J, like P1's rate bounds, are verified over a dense scan, not proved analytically",
            "the second transcription is pending the CEO's check unless A0 records it",
            "two transcriptions of one edition guard against misreading, not against an error in the edition",
            "UNKNOWN is not UNSTABLE; the component record is not persisted",
            "P4 to P6 are not authorized; synthetic births only; no real record",
        ],
        "environment": {"python": sys.version.split()[0]},
        "preconditions": preconditions,
        "result": "PASS",
    }
    out = support.emit(report, "TAJIKA_ASPECT_V1_certification.json", "tajika_aspect", tee)
    g = report["gates"]
    print("=" * 60)
    print("TAJIKA_ASPECT_V1 CERTIFICATION")
    print("=" * 60)
    print(f"A0 witness         : {COMPARED_CELLS} compared, 0 disagreements; {len(PLANTED)} planted reported; second "
          f"transcription {g['A0_witness_and_transcription']['second_transcription'] if isinstance(g['A0_witness_and_transcription']['second_transcription'], str) else 'reconciled'}")
    print(f"A1 numeric method  : {g['A1_numeric_method']['grid']}; {g['A1_numeric_method']['pairs']} pairs; "
          f"{g['A1_numeric_method']['value_intervals']} intervals")
    print(f"A2 known answers   : {g['A2_known_answers']['rows']} rows; {len(g['A2_known_answers']['examples'])} examples")
    print(f"A3 orb membership  : {g['A3_orb_membership']['configuration_cases']} + {g['A3_orb_membership']['o1_cases']} O1")
    print(f"A4 retrograde      : {len(g['A4_retrograde_and_station']['cases'])} cases")
    print(f"A5 isolation       : imports {g['A5_isolation']['imports']}")
    print(f"A6 component       : {g['A6_component_and_stability']['states']}; "
          f"{len(g['A6_component_and_stability']['refused'])} refusals")
    print(f"A7 controls        : {g['A7_negative_controls']['controls']} rejected")
    print(f"A8 non-invasiveness: {g['A8_non_invasiveness_and_mutation']['pinned_files']} files pinned; "
          f"{g['A8_non_invasiveness_and_mutation']['mutants']} mutants, {g['A8_non_invasiveness_and_mutation']['killed']} killed")
    print("archived           :", out.relative_to(ROOT).as_posix())
    print("RESULT             : PASS (the builder's run; the verdict is the CEO's)")


if __name__ == "__main__":
    main()
