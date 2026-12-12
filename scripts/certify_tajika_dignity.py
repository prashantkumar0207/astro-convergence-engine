"""TAJIKA_DIGNITY_V1 CERTIFICATION RUNNER (ADR-0151 s10; the design, G1 to G7, the holdout, NC1 to NC17 and the 40 mutants
frozen at eb03f97 before this file existed; amendment A1, s12, frozen at 958f3d0: the corrected enclosure, c7 to c12, the D9
provenance and G5(e), NC18 to NC20, M41 to M48, and the fresh G5 holdout).

Regenerates certification/TAJIKA_DIGNITY_V1_certification.json FROM SCRATCH on every run; the stored JSON is never accepted
as proof. The holdout's expected values come from the independent validator, run as its own process with the engine never
imported; the constructed cases are found with the validator's functions before any engine output is compared. Every gate
check takes the module under test as an argument, so the negative controls (G6) and the mutation runner
(reports/tajika_dignity_v1/mutations.py) run the same checks against substituted copies. Synthetic only. Exit 0 = PASS,
3 = FAIL.
"""

import ast
import dataclasses
import hashlib
import inspect
import itertools
import json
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

import validate_tajika_dignity_holdout as independent  # noqa: E402
from engine.astrology.varga_d3 import D3_PARASHARA  # noqa: E402
from engine.evidence.entity import (  # noqa: E402
    ChartCandidate, DataClass, EntityKind, OriginCertainty, OriginMoment, Person, RecordProvenance, Shape)
from engine.evidence.store import EntityStore  # noqa: E402
from engine.varshaphal import record  # noqa: E402
from engine.varshaphal import tajika_dignity as td  # noqa: E402
from engine.varshaphal.record import VARSHAPHAL_TAJIKA, bind, issue  # noqa: E402
from engine.varshaphal.store import VarshaphalStore  # noqa: E402

annual = independent.annual_validator

# ADR-0151 s10.8, frozen.
MIN_STABLE = 500
OUTPUTS_PER_BIRTH = 29
BIRTHS = 24
SUN_ARIES_STATED = Fraction(35, 2)  # W1's 17;30: compared against, never an expected value (G3c)
SUN_LEO_STATED = Fraction(16)
MODULE = ROOT / "engine" / "varshaphal" / "tajika_dignity.py"
OUT = ROOT / "reports" / "tajika_dignity_v1"
FREEZE = OUT / "freeze.json"
MUTATIONS = OUT / "mutations.json"
MUTATION_RUNNER = OUT / "mutations.py"
MIN_MUTANTS = 30

#: s10.3: the witness files and the reproducible G1 scripts, by SHA-256.
WITNESS_SHA256 = {
    "witness/transcription_claude.json": "52aaae0300521a6a4d923afd3f6a0d7cf5f2ef86ed62894ab2ce2dc7863476f2",
    "witness/notes_claude.md": "c57e2bf684af0ceb1f9dacf7e764809ccc95a8286cde637c661aef6bb2eb9e62",
    "witness/transcription_ceo.json": "07e7bed50650a893ad64630fdef4a03f955a74c5051619c362a135c104b63657",
}
RECONCILE_SHA256 = "88ffe346946e5c1c59630af5fb8f6b1c40373a85b1372702b02ada4fd5c04ebf"
DERIVE_SHA256 = "c412e1c2ff7168226e46fe0098ed4d8408d6e64ce36b26804f05fe7f8786a73f"
RECONCILED_CELLS = 815

#: s10.5, the public API, exactly.
PUBLIC_CLASSES = {"TajikaDignityError", "DignityPoint", "DignityInterval", "DignityState", "PlanetStrength",
                  "TajikaDignityComponent"}
PUBLIC_FUNCTIONS = {"relation": ("planet", "ruler"), "dignity": ("planet", "longitude"),
                    "interval_dignity": ("planet", "low", "high"), "supremum": ("planet",),
                    "triplicity_ruler": ("sign", "day_night"), "issue_component": ("store", "entities", "base"),
                    "component_payload": ("component",)}
ALLOWED_ENGINE_IMPORTS = {"engine.varshaphal", "engine.varshaphal.record"}
COMPONENT_FIELDS = {"type", "base", "capability", "version", "profile", "choices", "source_selection", "states", "strengths",
                    "at_recorded_birth"}
#: s12.1: the discriminating constructed cases, derived before code (a1_derive_cases.py), and their file's SHA-256.
A1_CASES = OUT / "a1_cases.json"
A1_CASES_SHA256 = "c13904aaa549ef262c78be39f9de1dea81948e9076e9a036fd9dc35892de6077"
A1_DERIVE_SHA256 = "5991a4dc4fe806568891bc20799feb751d2b706aea025ffdd012a5dcae9a774a"
#: s12.2: the 28 friendship-dependent states of a component, then the triplicity (None).
SOURCE_SELECTION_SHA256 = "b231b5df34bf0137b2121240f8c6176e89f6945b26aca992b44e4a9b0aca2e89"

#: s10.8 G7: git blobs at main b375376 (the P2 integration base): P1's three files, SOLAR_RETURN_V1 and its crossing kernel,
#: the Parashari D3, the Tier-0 astronomy and models SOLAR_RETURN_V1 freezes, and every file of engine/evidence/ and
#: engine/convergence/.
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
}
#: Every file of these folders, pinned at b375376 (the blobs equal P1's FROZEN_BLOBS), with the ADR-0153 re-pin; a file
#: added or removed fails too.
PINNED_FOLDERS = ("engine/evidence", "engine/convergence")
FOLDER_PINS = {
    "engine/convergence/__init__.py": "fa2353e37298eadfc67cb85fcfa3a38556c5dc51",
    "engine/convergence/claim_publication.json": "bfff87a6ad764e45fe6b5b301cfa8f691e31e6a3",
    "engine/convergence/claims.py": "41e2e18c5d48d6a586932947b650542b114ef84c",
    "engine/convergence/dependencies.py": "06ade39365100dca193d9c391bdf33bedad9ef59",
    "engine/convergence/explanation.py": "3ed2bf25886ec2dbc82ceb3e9da4c7bae9f676bb",
    "engine/convergence/independence.py": "168003306e681dad5e27ff158e3448006bf60637",
    "engine/convergence/result.py": "300a96779da35bb48aaefd31b1229a967dfeefae",
    "engine/evidence/__init__.py": "04c8be2184488c5f4ee6d457a4c0110db28e4d1a",
    "engine/evidence/entity.py": "fa18d6df511a72e8853f253ecdfb44a7424da742",
    "engine/evidence/event_classes.py": "90d2ccc16cdb022ee40b27376a133552cc1f4a60",
    "engine/evidence/event_identifiers.py": "0c01af240f31399c056a5b4d4ddedbbecf9f5093",
    "engine/evidence/event_store.py": "d71ee9955c80cb616b6ade2ccd57d4540df9d6d5",
    "engine/evidence/events.py": "711823e0d8baee3e7950b6221511e0e705c1dc42",
    "engine/evidence/evidence.py": "a02b49891da2be49e296410ebff3a2b9af6e9201",
    "engine/evidence/evidence_identifiers.py": "4adee1dd6eee2f29d4434a64fcd83c515dca5922",
    "engine/evidence/evidence_store.py": "bd242feb6d9cf0c37f73bf02c7bbcecdff184fb9",
    "engine/evidence/explanation_boundary.py": "31ae9d4a74a30b8e8719e8e39732e01f3bbe8999",
    "engine/evidence/factor_graph.py": "30179bc4ad420249ad1f886954f6144a264e3997",
    "engine/evidence/factor_vocabulary.json": "6bb84ddceccb72ca98d50148fbc033ca65284194",
    "engine/evidence/factors.py": "91bfed4df3a3c98e4122c0200f69f313da747d3a",
    "engine/evidence/identifiers.py": "65e05f597726d85b5ee0444fe557b22fa9eeda9b",
    "engine/evidence/ledger.py": "f306288dd9562deec1e8c780f5536e9d2a95615c",
    "engine/evidence/provenance_graph.py": "31ac80ef9b9db4ddff80178745e894ddf13adb45",
    "engine/evidence/rule_registry.py": "4121af1796715eb1dfda2a58c601248373279c12",
    "engine/evidence/rule_registry_data/KP_FIXTURE_MANIFEST.json": "b276469acd4be0e62f82a2e9372e6f893acda79f",
    "engine/evidence/rule_registry_data/KP_SOURCED_MANIFEST.json": "889e40ec27c3a4f806eebf6719bef915801f95ac",
    "engine/evidence/rule_registry_data/KP_VERIFIED_MANIFEST.json": "c0a045ab5b4f7cdd081be712f9d7bfab13967820",
    "engine/evidence/rule_registry_data/MANIFEST.json": "fd6a7723d2a16c5fea00677509933ca4ff640ad9",
    "engine/evidence/rule_registry_data/SOURCED_MANIFEST.json": "bc9b027574ebc6f7ff7a2a6df91c24cb0e0b518b",
    "engine/evidence/rule_registry_data/VERIFIED_MANIFEST.json": "4e692aa99456cccabaebebd45bac38ba3b4b738a",
    "engine/evidence/rule_registry_data/allocation_history.json": "6d0a620aab0fd7bf76f310be4e14f5bc8493a95c",
    "engine/evidence/rule_registry_data/attestations.json": "3d8e52b334bd1c30caa84079ed20e8c51b033b77",
    "engine/evidence/rule_registry_data/kp_attestations.json": "4cbde718d3a4fe11fc3824390aa3b920e563e318",
    "engine/evidence/rule_registry_data/kp_fixture_snapshot.json": "f3347a42e1ff188eec2d1f974082a5d81d532557",
    "engine/evidence/rule_registry_data/kp_fixture_source.json": "09f816e719f4c2ea9e67f0a1fc695876a5ec751d",
    "engine/evidence/rule_registry_data/kp_sourced_snapshot.json": "e4942ecc7a3617f04d389fc168d4b185433259b4",
    "engine/evidence/rule_registry_data/kp_sourced_source.json": "bc5fb65c2d5b277e6da645cb48e4c33a4895c2ab",
    "engine/evidence/rule_registry_data/kp_verified_snapshot.json": "57c5ced0c7860868c6ff8abbe56eb22ea99ca76d",
    "engine/evidence/rule_registry_data/kp_verified_source.json": "86f837ca277ff4e8d9a4b000a6f24affd1850e3e",
    "engine/evidence/rule_registry_data/snapshot.json": "94a390bfacc9b9edbeb6aa5d3cd05632fcc93d65",
    "engine/evidence/rule_registry_data/source.json": "c0f011fe9d3fc1d971ca04b181e08f5f5d4f8f54",
    "engine/evidence/rule_registry_data/sourced_snapshot.json": "af592ea040c68b65f097791d4dfe224cf8d8d1d5",
    "engine/evidence/rule_registry_data/sourced_source.json": "a280d78a75ead19e28146250250d10c96dfedf35",
    "engine/evidence/rule_registry_data/verified_snapshot.json": "22fb98b46c2dca83b38046dbd098803337187f41",
    "engine/evidence/rule_registry_data/verified_source.json": "bbd41d6a19bcbd0821bba8a36b807046b3cc97dc",
    "engine/evidence/store.py": "b6da5c83d24461daeee80d946097423bcff8266b",
}
PINS_COMMIT = "b37537637119400529d9806efd5b812c2e44a5b3"

#: ADR-0153 s5 (AS-02 to AS-05): the enumerated re-pins, made after regression; the pins at b375376 they
#: replace are the prior pins here. P2's module, witness and validator are not among them.
#: (prior pin, current pin); only these files changed, every other pin above is unchanged.
ADR_0153_REPINS = {
    "engine/evidence/ledger.py": ("99d3b2107c3e12c865757bfe7a8efb047fd40ffd", "f306288dd9562deec1e8c780f5536e9d2a95615c"),
    "engine/transits/crossing.py": ("b166b7ac63d55d4477e33289fa142c55fa6b0728", "96435aeacf3b475dc2732d64042662d46748aa9b"),
}

PROVENANCE = RecordProvenance(source="synthetic certifier fixture", method="constructed", schema_version="h1-v2")


class GateFailure(Exception):
    """A certification failure."""


def fail(message):
    print("TAJIKA_DIGNITY_V1 CERTIFICATION FAIL:", message)
    sys.exit(3)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fs(value):
    value = Fraction(value)
    return f"{value.numerator}/{value.denominator}" if value.denominator != 1 else str(value.numerator)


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
        self.folder = tempfile.TemporaryDirectory(prefix="tajika_")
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
    """Temporarily replace one of P1's rate bounds (read by both P1 and P2 from engine.varshaphal.record)."""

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
    name = f"tajika_dignity_variant_{next(_COUNTER)}"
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
    result = subprocess.run([sys.executable, str(ROOT / "validate_tajika_dignity_holdout.py"), "--references"],
                            capture_output=True, text=True)
    if result.returncode != 0:
        fail(f"the validator's reference run failed: {result.stderr[-400:]}")
    data = json.loads(result.stdout)
    counts = {key: len(value) for key, value in data["results"].items()}
    if data["engine_imported"] is not False or data["seed"] != independent.SEED or counts["points"] != 240 or \
            counts["intervals"] != 60 or counts["births"] != BIRTHS or counts["g3a"] != 194 or \
            data["g5_seed"] != independent.G5_SEED or counts["births_a1"] != BIRTHS:
        fail(f"the references were not produced apart from the engine, from the frozen seed, in full: {counts}")
    return data["results"]


def case_from(label, attempt, precision, certainty):
    """A birth drawn like s10.9's, from its own label (a constructed-case search, not the holdout)."""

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


def search(builder, label):
    for attempt in range(240):
        found = builder(attempt)
        if found is not None:
            return found
    fail(f"constructed case {label}: no instance found by the validator's search")


def find_c1(attempt):
    """G5(c) c1: an hour birth whose scanned trajectory crosses a sub-sign surface of some planet."""

    item = independent.component_expected(case_from("tajika-constructed-c1", attempt, "hour", "uncertain"))
    crossing = sorted(output for output, values in item["sets"].items()
                      if output.split(".")[0] in ("hadda", "decan", "ninth_part") and len(values) >= 2)
    return dict(item, crossing=crossing) if crossing else None


def sunrise_longitude(julian_day, latitude):
    """The longitude at which the sidereal Sun is on the ascendant at this instant (the validator's functions)."""

    sun = annual.planet(julian_day, swe.SUN)

    def gap(longitude):
        return (annual.ascendant(julian_day, latitude, longitude) - sun + 180.0) % 360.0 - 180.0

    previous = gap(-180.0)
    for step in range(1, 361):
        longitude = -180.0 + step
        current = gap(longitude)
        if previous < 0.0 <= current and current - previous < 90.0:
            low, high = longitude - 1.0, longitude
            for _ in range(60):
                middle = (low + high) / 2.0
                low, high = (middle, high) if gap(middle) < 0.0 else (low, middle)
            return (low + high) / 2.0
        previous = current
    return None


def find_c3(attempt):
    """G5(c) c3: a minute birth whose return interval holds a sunrise, its Varsha Lagna fixed in a sign whose T1 day and night
    rulers differ (Aries to Scorpio)."""

    case = case_from("tajika-constructed-c3", attempt, "minute", "reported")
    case["latitude"] = 10.0 + case["latitude"] / 5.0
    central = annual.finder.independent_return(case["birth"], case["years"])
    sun = annual.planet(central, swe.SUN)
    if annual.sign(sun) > 7 or annual.cusp_distance(sun) < 1.0:
        return None
    longitude = sunrise_longitude(central, case["latitude"])
    if longitude is None:
        return None
    case["longitude"] = longitude
    p1 = annual.expected(case)
    if p1["sets"]["day_night"] != ["day", "night"] or len(p1["sets"]["varsha_lagna"]) != 1 or \
            p1["sets"]["varsha_lagna"][0] > 7:
        return None
    item = independent.component_expected(case)
    return item if len(item["sets"]["triplicity.varsha_lagna"]) == 2 else None


class Context:
    """The references, the issued holdout bases, the constructed cases and the refusal fixture: built once, before any engine
    output is compared, and shared by the gates, the negative controls and the mutation runner."""

    def __init__(self):
        swe.set_ephe_path(str(ROOT))
        self.freeze = json.loads(FREEZE.read_text(encoding="utf-8"))
        self.refs = references()
        self.c1 = search(find_c1, "c1")
        self.c3 = search(find_c3, "c3")
        self.fx = Fixture()
        self.holdout = []          # s12.4: the fresh G5 holdout
        for item in self.refs["births_a1"]:
            _owner, _binding, base = issued(self.fx, item)
            self.holdout.append((item, base.identity))
        self.exposed = []          # s10.9's G5 holdout: exposed regression evidence (s12.4)
        for item in self.refs["births"]:
            _owner, _binding, base = issued(self.fx, item)
            self.exposed.append((item, base.identity))
        first, first_base = self.holdout[0]
        self.c1_base = issued(self.fx, self.c1)[2].identity
        self.c3_base = issued(self.fx, self.c3)[2].identity
        with swap_bound("Moon", 1.0):  # c2 (i): P1's own rate proof fails for the Moon
            self.c2_lowered_base = issued(self.fx, first)[2].identity
        held = record._load_base(self.fx.store, self.fx.entities, first_base)[0]
        years = [y for y in range(1, 120) if y != first["years"]]
        self.c4_base = forge(self.fx.store, self.fx.entities, first_base, years[0],
                             return_julian_day=held.return_interval[1] + 0.01).identity
        saturn = next(entry for entry in held.planets if entry[0] == "Saturn")
        surface = 30.0 * int(saturn[1] // 30.0) + 10.0 / 3.0
        planets = tuple((name, surface + 1e-7, speed) if name == "Saturn" else (name, lon, speed)
                        for name, lon, speed in held.planets)
        self.c5_base = forge(self.fx.store, self.fx.entities, first_base, years[1], planets=planets,
                             return_interval=(held.return_julian_day, held.return_julian_day)).identity
        self.c5_surface = Fraction(surface)
        states = tuple(
            record.OutputState("varsha_lagna", "UNSTABLE", (0, 1), (0, 1), "") if state.output == "varsha_lagna" else
            record.OutputState("day_night", "UNSTABLE", ("day", "night"), ("day", "night"), "")
            if state.output == "day_night" else state for state in held.states)
        cell = dict(held.cells[0].values)
        low, high = held.return_interval
        middle = (low + high) / 2.0
        cells = (record.Cell(low, middle, tuple(dict(cell, varsha_lagna=0, day_night="day").items())),
                 record.Cell(middle, high, tuple(dict(cell, varsha_lagna=1, day_night="night").items())))
        self.c6_base = forge(self.fx.store, self.fx.entities, first_base, years[2], states=states, cells=cells).identity
        # s12.1: c7 to c12, coherent forged bases around the held return t*, with exact binary offsets.
        if sha256(A1_CASES) != A1_CASES_SHA256 or sha256(OUT / "a1_derive_cases.py") != A1_DERIVE_SHA256:
            fail("G5(c): a1_cases.json or a1_derive_cases.py is not the frozen file")
        self.a1_cases = json.loads(A1_CASES.read_text(encoding="utf-8"))
        self.a1_bases = {}
        t_star = held.return_julian_day
        for k, (name, case) in enumerate(self.a1_cases.items()):
            before, after = Fraction(case["t_star_minus_r0"]), Fraction(case["r1_minus_t_star"])
            low_t, high_t = t_star - float(before), t_star + float(after)
            if (Fraction(t_star) - Fraction(low_t), Fraction(high_t) - Fraction(t_star)) != (before, after):
                fail(f"G5(c) {name}: the offsets are not exact at this return")
            planets = tuple((p, case["longitude"], case["speed"]) if p == "Mercury" else (p, lon, speed)
                            for p, lon, speed in held.planets)
            self.a1_bases[name] = forge(self.fx.store, self.fx.entities, first_base, years[3 + k], planets=planets,
                                        return_julian_day=t_star, return_interval=(low_t, high_t)).identity
        self.refusals = refusal_fixture(first)

    def close(self):
        self.fx.close()
        self.refusals["fixture"].close()


def refusal_fixture(item):
    """G5(d): a held base, a relabelled coherent forgery, a tampered stored base and a superseded base, in their own stores."""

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


def engine_tables():
    """The module's tables in freeze.json's form."""

    signs = td.SIGNS
    return {
        "domicile": list(td.DOMICILE),
        "exaltation": {p: [signs[s], d] for p, (s, d) in td.EXALTATION.items()},
        "hadda": {signs[s]: [list(pair) for pair in row] for s, row in enumerate(td.HADDA)},
        "decans": {signs[s]: list(row) for s, row in enumerate(td.DECANS)},
        "ninth_part_start": {signs[s]: signs[n] for s, n in enumerate(td.NINTH_PART_START)},
        "friends_F4": {p: sorted(q for q in td.PLANETS if q != p and td.relation(p, q) == "friend") for p in td.PLANETS},
        "twofold": {k: [fs(v) for v in values] for k, values in td.TWOFOLD.items()},
        "divisor": td.DIVISOR,
        "exaltation_divisor": td.EXALTATION_DIVISOR,
        "triplicity_T1": {signs[s]: list(pair) for s, pair in enumerate(td.TRIPLICITY_T1)},
    }


def table_cells(tables):
    planets = list(tables["exaltation"])
    relations = [(p, q) for p in planets for q in planets]
    return {"domicile": len(tables["domicile"]), "exaltation": len(tables["exaltation"]),
            "hadda_pairs": sum(len(row) for row in tables["hadda"].values()),
            "decans": sum(len(row) for row in tables["decans"].values()),
            "ninth_part_starts": len(tables["ninth_part_start"]), "relations": len(relations),
            "values": sum(len(v) for v in tables["twofold"].values()), "divisors": 2,
            "triplicity_cells": sum(len(v) for v in tables["triplicity_T1"].values())}


def check_g1d(ctx):
    found = []
    mine, frozen = engine_tables(), ctx.freeze["tables"]
    for key in frozen:
        if mine.get(key) != frozen[key]:
            found.append(f"G1(d) table {key} differs from freeze.json")
    planets = list(frozen["exaltation"])
    for p in planets:
        for q in planets:
            expected = "own" if p == q else "friend" if q in frozen["friends_F4"][p] else "enemy"
            if td.relation(p, q) != expected:
                found.append(f"G1(d) relation {p}-{q}")
    # The F4 table itself, read directly as well as through `relation`: two disjoint groups covering the seven planets,
    # whose co-members are exactly freeze.json's friends.
    groups = td.F4_GROUPS
    if sorted(planet for group in groups for planet in group) != sorted(planets):
        found.append("G1(d) F4_GROUPS does not partition the seven planets")
    for p in planets:
        friends = sorted(q for group in groups if p in group for q in group if q != p)
        if friends != frozen["friends_F4"][p]:
            found.append(f"G1(d) F4_GROUPS gives {p} the friends {friends}")
    return found


def point_record(d):
    return {"sign": td.SIGNS[d.sign], "ninth_sign": td.SIGNS[d.ninth_part_sign],
            "components": {k: {"ruler": getattr(d, k), "relation": getattr(d, f"{k}_relation"),
                               "value": fs(getattr(d, f"{k}_value"))} for k in td.DIGNITIES},
            "exaltation_arc": fs(d.exaltation_arc), "exaltation": fs(d.exaltation), "raw": fs(d.raw),
            "vimshopaka": fs(d.vimshopaka)}


def g2_cells(ctx):
    domicile = ctx.freeze["tables"]["domicile"]
    cells = []
    for s in range(12):
        for k in range(3):
            target = D3_PARASHARA.segments[s][k][1]
            cells.append((s, k, domicile[target]))
    return cells


def check_g2(ctx):
    found = []
    frozen = ctx.freeze["g2_decans"]
    differ = agree = 0
    for (s, k, lord), cell in zip(g2_cells(ctx), frozen):
        if (td.SIGNS[s], k + 1, lord) != (cell["sign"], cell["decan"], cell["parashari_drekkana_lord"]):
            found.append(f"G2 D3_PARASHARA's lord of {td.SIGNS[s]} decan {k + 1} is not freeze.json's")
            continue
        got = td.dignity("Sun", 30 * s + 10 * k + 5).decan
        if got != cell["tajika"]:
            found.append(f"G2 {td.SIGNS[s]} decan {k + 1}: {got}, not the Tajika {cell['tajika']}")
        if cell["differ"]:
            differ += 1
            if got == lord:
                found.append(f"G2 {td.SIGNS[s]} decan {k + 1} gives the drekkana's lord {lord}")
        else:
            agree += 1
    if (differ, agree) != (27, 9):
        found.append(f"G2 counts {differ} differ, {agree} agree")
    if [list(row) for row in td.DECANS] != ctx.refs["decans"]:
        found.append("G2 the decans differ from the validator's ST 1.30 derivation")
    tree = ast.parse(source_of(td))
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            imports.add(node.module if node.level == 0 else "<relative>")
    for name in sorted(imports):
        if name in ALLOWED_ENGINE_IMPORTS or name == "__future__" or name.split(".")[0] in sys.stdlib_module_names:
            continue
        found.append(f"G2 the module imports {name}, outside s10.5's rule")
    return found


def check_g3a(ctx):
    found = []
    for case, mine in zip(ctx.freeze["g3a_cases"], ctx.refs["g3a"]):
        source = case["longitude_input"]
        x = float.fromhex(source.split()[1]) if source.startswith("float") else Fraction(case["longitude"])
        got = point_record(td.dignity(case["planet"], x))
        frozen = {key: case[key] for key in got}
        validator = {key: mine[key] for key in got}
        if not got == frozen == validator:
            found.append(f"G3a {case['label']}")
    return found


def shown(value, where, attained):
    return {"supremum": fs(value), "where": [[fs(x), kind] for x, kind in where], "attained": attained}


def check_g3b(ctx):
    found = []
    for planet in td.PLANETS:
        value, where, attained = td.supremum(planet)
        got = shown(value, where, attained)
        frozen = {key: ctx.freeze["g3b_suprema"][planet][key] for key in got}
        if not got == frozen == ctx.refs["suprema"][planet]:
            found.append(f"G3b {planet}: {got}")
        if not value < 20 or (planet == "Mercury" and not value <= 18):
            found.append(f"G3b {planet}'s supremum breaks W1's bound: {value}")
    return found


def check_g3c(ctx):
    found = []
    for key, (planet, sign) in {"Sun in Aries": ("Sun", 0), "Sun in Leo": ("Sun", 4), "Mercury in Virgo": ("Mercury", 5)}.items():
        frozen, mine = ctx.freeze["g3c_per_sign_suprema"][key], ctx.refs["per_sign"][key]
        if {k: frozen[k] for k in mine} != mine:
            found.append(f"G3c {key}: the validator differs from freeze.json")
        closed = td.interval_dignity(planet, 30 * sign, 30 * sign + 30)
        after = td.dignity(planet, (30 * sign + 30) % 360).vimshopaka
        if fs(closed.supremum) != mine["supremum"] or not after < closed.supremum:
            found.append(f"G3c {key}: the engine's supremum over the sign is not {mine['supremum']}")
    if not Fraction(ctx.refs["per_sign"]["Sun in Aries"]["supremum"]) < SUN_ARIES_STATED or \
            not Fraction(ctx.refs["per_sign"]["Sun in Leo"]["supremum"]) < SUN_LEO_STATED:
        found.append("G3c the equality reading is satisfiable")
    return found


def check_g4a(ctx):
    found = []
    for point in ctx.refs["points"]:
        kind, text = point["input"]
        x = float.fromhex(text) if kind == "float" else Fraction(text)
        got = point_record(td.dignity(point["planet"], x))
        if got != {key: point[key] for key in got}:
            found.append(f"G4(a) point {point['index']}")
    return found


def check_g4b(ctx):
    found = []
    for item in ctx.refs["intervals"]:
        r = td.interval_dignity(item["planet"], float.fromhex(item["low"]), float.fromhex(item["high"]))
        got = {"sets": {k: list(getattr(r, k)) for k in td.DIGNITIES}, "infimum": fs(r.infimum),
               "infimum_attained": r.infimum_attained, "supremum": fs(r.supremum), "supremum_attained": r.supremum_attained}
        if got != {key: item[key] for key in got}:
            found.append(f"G4(b) interval {item['index']}")
    return found


def check_g4c(ctx):
    found = []
    for sign in range(12):
        for k, dn in enumerate(("day", "night")):
            if td.triplicity_ruler(sign, dn) != ctx.refs["triplicity"][sign][k]:
                found.append(f"G4(c) {td.SIGNS[sign]} {dn}")
    return found


def components(ctx, which="holdout"):
    cache = ctx.__dict__.setdefault("_components", {})
    key = (id(td), which)
    if key not in cache:
        cache[key] = (td, [td.issue_component(ctx.fx.store, ctx.fx.entities, base) for _item, base in getattr(ctx, which)])
    return cache[key][1]


def loaded(ctx, base):
    return record._load_base(ctx.fx.store, ctx.fx.entities, base)[0]


def check_g5a(ctx):
    found = []
    for (item, base), component in zip(ctx.holdout, components(ctx)):
        label = f"G5(a) birth {item['index']}"
        stored = ctx.fx.store._base_payload(base)
        again = td.issue_component(ctx.fx.store, ctx.fx.entities, base)
        payload = td.component_payload(component)
        if component.base != base or (component.capability, component.version) != ("TAJIKA_DIGNITY_V1", "P2"):
            found.append(f"{label}: the component does not name its base and capability")
        if ctx.fx.store._base_payload(base) != stored or record._load_base(ctx.fx.store, ctx.fx.entities, base)[0].identity \
                != base:
            found.append(f"{label}: issuance changed the base")
        if again != component or td.component_payload(again) != payload:
            found.append(f"{label}: a reissue is not byte-identical")
        node = json.loads(payload)
        if set(node) != COMPONENT_FIELDS or node["base"] != base:
            found.append(f"{label}: the payload's fields are not s10.6's: {sorted(node)}")
        if json.dumps(node, sort_keys=True, separators=(",", ":"), ensure_ascii=True) != payload:
            found.append(f"{label}: the payload is not canonical")
        if component.identity != hashlib.sha256(payload.encode("utf-8")).hexdigest():
            found.append(f"{label}: the identity is not the payload's SHA-256")
        if len(component.states) != OUTPUTS_PER_BIRTH or len(component.strengths) != 7:
            found.append(f"{label}: {len(component.states)} outputs and {len(component.strengths)} strengths")
    return found


def check_component(component, item, label, counts=None, base=None):
    """G5(b): the states against the validator's dense scan, the enclosures, and the at-recorded values; with the base, each
    enclosure against s12.1's formula (the validator's statement of it) and the validator's scanned longitudes."""

    found = []
    if base is not None:
        planets = {name: lon for name, lon, _speed in base.planets}
        r0, r1 = base.return_interval
        for strength in component.strengths:
            if strength.state != "ENCLOSED":
                continue
            low, high = independent.enclosure(planets[strength.planet], base.return_julian_day, r0, r1,
                                              independent.P1_RATE_BOUNDS[strength.planet])
            if (Fraction(strength.enclosure_low), Fraction(strength.enclosure_high)) != (low, high):
                found.append(f"{label}: {strength.planet} enclosure {strength.enclosure_low}..{strength.enclosure_high} is "
                             f"not s12.1's {fs(low)}..{fs(high)}")
            lo, hi = (Fraction(v) for v in item["longitude_range"][strength.planet])
            shift = 360 * round((Fraction(planets[strength.planet]) - lo) / 360)
            if not low <= lo + shift <= hi + shift <= high:
                found.append(f"{label}: {strength.planet} scanned longitudes {fs(lo)}..{fs(hi)} leave the enclosure")
    recorded = dict(component.at_recorded_birth)
    for state in component.states:
        if counts is not None:
            counts[state.state] += 1
        scanned = item["sets"][state.output]
        values = sorted(state.values)
        if state.state == "STABLE" and values != scanned:
            found.append(f"{label}: {state.output} STABLE {values}, scan {scanned}")
        elif state.state == "UNSTABLE" and values != scanned:
            found.append(f"{label}: {state.output} UNSTABLE {values}, scan {scanned}")
        elif state.state == "UNKNOWN" and not (set(values) <= set(scanned) <= set(state.possible)):
            found.append(f"{label}: {state.output} UNKNOWN unsound: attained {values}, scan {scanned}, possible "
                         f"{list(state.possible)}")
        elif state.state not in ("STABLE", "UNSTABLE", "UNKNOWN"):
            found.append(f"{label}: {state.output} state {state.state}")
        excused = recorded[state.output] is None and state.reason.startswith(independent.BASE_FAILURES)
        if item["central_margin"][state.output] > independent.CENTRAL_MARGIN and not excused and \
                recorded[state.output] != item["central"][state.output]:
            found.append(f"{label}: {state.output} at the recorded birth {recorded[state.output]}, validator "
                         f"{item['central'][state.output]}")
    for strength in component.strengths:
        low, high = (Fraction(v) for v in item["strength_range"][strength.planet])
        if strength.state != "ENCLOSED" or not Fraction(strength.infimum) <= low <= high <= Fraction(strength.supremum):
            found.append(f"{label}: {strength.planet} strength {strength.state} {strength.infimum}..{strength.supremum} "
                         f"misses the scanned {low}..{high}")
    return found


def check_g5b(ctx, counts=None, exposed=None):
    found = []
    counts = {"STABLE": 0, "UNSTABLE": 0, "UNKNOWN": 0} if counts is None else counts
    exposed = {"STABLE": 0, "UNSTABLE": 0, "UNKNOWN": 0} if exposed is None else exposed
    if any(record.RATE_BOUNDS[p] != b for p, b in independent.P1_RATE_BOUNDS.items()) or record.ETA != independent.P1_ETA:
        found.append("G5(b) the validator's copies of P1's bounds differ from P1's")
    for (item, base), component in zip(ctx.holdout, components(ctx)):
        found += check_component(component, item, f"G5(b) birth {item['index']}", counts, loaded(ctx, base))
    if counts["STABLE"] < MIN_STABLE or sum(counts.values()) != BIRTHS * OUTPUTS_PER_BIRTH:
        found.append(f"G5(b) {counts}: fewer than {MIN_STABLE} STABLE of {BIRTHS * OUTPUTS_PER_BIRTH}")
    for (item, base), component in zip(ctx.exposed, components(ctx, "exposed")):
        found += check_component(component, item, f"G5(b) exposed birth {item['index']}", exposed, loaded(ctx, base))
    return found


def state(component, output):
    return next(s for s in component.states if s.output == output)


def check_g5c(ctx):
    found = []
    store, entities = ctx.fx.store, ctx.fx.entities
    c1 = td.issue_component(store, entities, ctx.c1_base)
    for output in ctx.c1["crossing"]:
        s = state(c1, output)
        if s.state != "UNKNOWN" or len(s.possible) < 2:
            found.append(f"G5(c) c1: {output} crosses a surface in the scan but is {s.state} with {len(s.possible)} possible")
    found += check_component(c1, ctx.c1, "G5(c) c1 scan")
    lowered = td.issue_component(store, entities, ctx.c2_lowered_base)
    for s in lowered.states:
        if s.output.endswith(".Moon") and s.state != "UNKNOWN":
            found.append(f"G5(c) c2 (i): {s.output} is {s.state} although P1's Moon proof failed")
    if next(x for x in lowered.strengths if x.planet == "Moon").state != "UNKNOWN":
        found.append("G5(c) c2 (i): the Moon's strength is enclosed although P1's Moon proof failed")
    with swap_bound("Moon", 1.0):
        speeding = td.issue_component(store, entities, ctx.holdout[0][1])
    for s in speeding.states:
        if s.output.endswith(".Moon") and not s.output.startswith("domicile") and s.state != "UNKNOWN":
            found.append(f"G5(c) c2 (ii): {s.output} is {s.state} with the Moon above its bound")
    if next(x for x in speeding.strengths if x.planet == "Moon").state != "UNKNOWN":
        found.append("G5(c) c2 (ii): the Moon's strength is enclosed above its bound")
    c3 = td.issue_component(store, entities, ctx.c3_base)
    t = state(c3, "triplicity.varsha_lagna")
    if t.state != "UNSTABLE" or sorted(t.values) != ctx.c3["sets"]["triplicity.varsha_lagna"]:
        found.append(f"G5(c) c3: the triplicity is {t.state} {t.values}, scan {ctx.c3['sets']['triplicity.varsha_lagna']}")
    # Additional constructed inputs (coherent forged bases), beyond s10.8's three: t* outside, ETA, triplicity cells.
    c4 = td.issue_component(store, entities, ctx.c4_base)
    for s in c4.states:
        if s.output.split(".")[0] in ("hadda", "decan", "ninth_part") and \
                (s.state != "UNKNOWN" or "outside" not in s.reason):
            found.append(f"G5(c) c4: {s.output} is {s.state} with the return outside its interval")
    if any(x.state != "UNKNOWN" for x in c4.strengths):
        found.append("G5(c) c4: a strength is enclosed with the return outside its interval")
    c5 = td.issue_component(store, entities, ctx.c5_base)
    s = state(c5, "ninth_part.Saturn")
    if s.state != "UNKNOWN" or len(s.possible) != 2:
        found.append(f"G5(c) c5: Saturn within ETA of a ninth-part surface is {s.state} with {len(s.possible)} possible")
    c6 = td.issue_component(store, entities, ctx.c6_base)
    t = state(c6, "triplicity.varsha_lagna")
    possible = {td.triplicity_ruler(sign, dn) for sign in (0, 1) for dn in ("day", "night")}
    if t.state != "UNKNOWN" or set(t.possible) != possible or set(t.values) != {td.triplicity_ruler(0, "day"),
                                                                                  td.triplicity_ruler(1, "night")}:
        found.append(f"G5(c) c6: the triplicity over two cells is {t.state} {t.values} of {t.possible}")
    found += check_a1_cases(ctx)
    return found


def check_a1_cases(ctx):
    """s12.1's c7 to c12: the enclosure, every admissible path inside it, the frozen states and the strength bounds."""

    found = []
    for name, case in ctx.a1_cases.items():
        component = td.issue_component(ctx.fx.store, ctx.fx.entities, ctx.a1_bases[name])
        strength = next(x for x in component.strengths if x.planet == "Mercury")
        if strength.state != "ENCLOSED":
            found.append(f"G5(c) {name}: Mercury's strength is {strength.state}")
            continue
        low, high = Fraction(strength.enclosure_low), Fraction(strength.enclosure_high)
        if [fs(low), fs(high)] != case["enclosure"]:
            found.append(f"G5(c) {name}: the enclosure {fs(low)}..{fs(high)} is not the frozen {case['enclosure']}")
        path = [Fraction(x) for x in case["linear_ends"] + case["admissible_hull"]]
        if not all(low <= x <= high for x in path):
            found.append(f"G5(c) {name}: an admissible path leaves the enclosure")
        for dignity_name, want in case["expected"].items():
            s = state(component, f"{dignity_name}.Mercury")
            if s.state != want["state"] or sorted(s.possible) != want["possible"]:
                found.append(f"G5(c) {name}: {dignity_name} is {s.state} {sorted(s.possible)}, frozen {want['state']} "
                             f"{want['possible']}")
        if [strength.infimum, strength.supremum] != case["expected_strength"]:
            found.append(f"G5(c) {name}: the strength bounds {strength.infimum}..{strength.supremum} are not the frozen "
                         f"{case['expected_strength']}")
    return found


def source_selection_ok(value):
    return independent.source_selection_ok(value)


def check_g5e(ctx):
    """s12.2: the D9 provenance, its canonical identity, and every friendship-dependent output carrying it."""

    found = []
    canonical = json.dumps([list(pair) for pair in td.SOURCE_SELECTION], sort_keys=True, separators=(",", ":"),
                           ensure_ascii=True)
    if hashlib.sha256(canonical.encode()).hexdigest() != SOURCE_SELECTION_SHA256:
        found.append("G5(e) SOURCE_SELECTION is not s12.2's value")
    serialized = [list(pair) for pair in td.SOURCE_SELECTION]
    for point in ctx.refs["points"]:
        if not source_selection_ok(td.dignity(point["planet"], independent.exact_input(point["input"])).source_selection):
            found.append(f"G5(e) point {point['index']}: no provenance")
    for item in ctx.refs["intervals"]:
        got = td.interval_dignity(item["planet"], float.fromhex(item["low"]), float.fromhex(item["high"]))
        if not source_selection_ok(got.source_selection):
            found.append(f"G5(e) interval {item['index']}: no provenance")
    for (item, _base), component in zip(ctx.holdout, components(ctx)):
        label = f"G5(e) birth {item['index']}"
        payload = json.loads(td.component_payload(component))
        if not source_selection_ok(component.source_selection) or payload.get("source_selection") != serialized:
            found.append(f"{label}: the component does not carry the provenance")
        for s, node in zip(component.states, payload["states"]):
            friendship = not s.output.startswith("triplicity.")
            want = serialized if friendship else None
            if (source_selection_ok(s.source_selection) if friendship else s.source_selection is None) is not True or \
                    node.get("source_selection") != want:
                found.append(f"{label}: {s.output} provenance {s.source_selection!r}")
        for s, node in zip(component.strengths, payload["strengths"]):
            if not source_selection_ok(s.source_selection) or node.get("source_selection") != serialized:
                found.append(f"{label}: {s.planet} strength provenance {s.source_selection!r}")
    for name in ("relation", "supremum"):
        if "SOURCE_SELECTION" not in (getattr(td, name).__doc__ or ""):
            found.append(f"G5(e) {name}'s docstring does not name SOURCE_SELECTION")
    return found


REFUSALS = (
    ("a hand-built base: an identity with no stored record (L-d)", "stray", "no such base record"),
    ("a relabelled coherent base (L-e)", "relabelled", "lineage differs"),
    ("a tampered stored base", "tampered", "does not hash to its identity"),
    ("a superseded base", "superseded", "superseded"),
    ("a malformed identity", "malformed", "64 lower-case hexadecimal digits"),
    ("a wrong store", "wrong_store", "read from a VarshaphalStore"),
    ("an AnnualBase object in place of an identity (hand-built)", "object", "64 lower-case hexadecimal digits"),
)


def check_g5d(ctx, log=None):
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
            td.issue_component(store, fx.entities, base)
        except td.TajikaDignityError as error:
            if message not in str(error):
                found.append(f"G5(d) {label}: refused with another message: {error}")
            elif log is not None:
                log.append(label)
            continue
        except Exception as error:  # noqa: BLE001 - any other exception is a wrong refusal
            found.append(f"G5(d) {label}: raised {type(error).__name__}, not TajikaDignityError")
            continue
        found.append(f"G5(d) not refused: {label}")
    if {key: fx.store._base_payload(r[key]) for key in before} != before:
        found.append("G5(d) a refusal changed a stored base")
    return found


CHECKS = {"G1d": check_g1d, "G2": check_g2, "G3a": check_g3a, "G3b": check_g3b, "G3c": check_g3c, "G4a": check_g4a,
          "G4b": check_g4b, "G4c": check_g4c, "G5a": check_g5a, "G5b": check_g5b, "G5c": check_g5c, "G5d": check_g5d,
          "G5e": check_g5e}


def checks(mod, ctx, names=None):
    """{check: failures} with the certifier's `td` rebound to `mod` for the call (a negative control or a mutant; the real
    module for the baseline); an exception is a failure of that check. The gates call the checks directly on the real module."""

    global td
    real, td = td, mod
    result = {}
    try:
        for name in names or CHECKS:
            try:
                result[name] = CHECKS[name](ctx)
            except Exception as error:  # noqa: BLE001 - a crash is a rejection, recorded with its type
                result[name] = [f"{name} raised {type(error).__name__}: {error}"]
    finally:
        td = real
    return result


# ------------------------------------------------------------------------------------------------------------ G1


def run(script, *args, cwd):
    result = subprocess.run([sys.executable, str(script), *map(str, args)], capture_output=True, text=True, cwd=cwd)
    return result


PERTURBATIONS = (
    ("a hadda ruler swapped", "T3.table_english.Aries[0][0]",
     lambda t: t["T3_hadda"]["table_english"]["Aries"].__setitem__(0, ["Venus", t["T3_hadda"]["table_english"]["Aries"][0][1]])),
    ("Mercury's Virgo hadda set to 6", "T3.table_english.Virgo[0][1]",
     lambda t: t["T3_hadda"]["table_english"]["Virgo"][0].__setitem__(1, 6)),
    ("the Parashari drekkana in Aries", "T4.table_english.Aries[2]",
     lambda t: t["T4_decan"]["table_english"]["Aries"].__setitem__(2, "Jupiter")),
    ("Rahu dropped", "T6.table_english.Mercury.friends",
     lambda t: t["T6_friendship_F4"]["table_english"]["Mercury"].__setitem__(
         "friends", [x for x in t["T6_friendship_F4"]["table_english"]["Mercury"]["friends"] if x != "Rahu"])),
    ("the 1;45 cell corrected to 1;52", "T7.fivefold_table_english_p203[5][1]",
     lambda t: t["T7_pancavargi"]["fivefold_table_english_p203"][5].__setitem__(1, "1;52")),
    ("the twofold row label corrected", "T7.twofold_table_english_p203[1][0]",
     lambda t: t["T7_pancavargi"]["twofold_table_english_p203"][1].__setitem__(0, "Hadda")),
    ("a T2-style ruler for Sagittarius", "T8.table_english.Sagittarius[0]",
     lambda t: t["T8_triplicity_T1"]["table_english"].__setitem__("Sagittarius", ["Sun", "Jupiter"])),
    ("a wrong ninth-part start", "T5.start_sign.Taurus",
     lambda t: t["T5_ninth_part"]["start_sign"].__setitem__("Taurus", "Taurus")),
    ("a wrong exaltation degree", "T2.verse.Sun[1]",
     lambda t: t["T2_exaltation"]["verse"]["Sun"].__setitem__(1, 11)),
)

ENGINE_PERTURBATIONS = (
    ("DOMICILE", lambda m: ("Venus",) + m.DOMICILE[1:]),
    ("EXALTATION", lambda m: dict(m.EXALTATION, Sun=(0, 11))),
    ("HADDA", lambda m: ((("Venus", 6), ("Jupiter", 6)) + m.HADDA[0][2:],) + m.HADDA[1:]),
    ("DECANS", lambda m: (("Mars", "Sun", "Jupiter"),) + m.DECANS[1:]),
    ("NINTH_PART_START", lambda m: (0, 1) + m.NINTH_PART_START[2:]),
    ("F4_GROUPS", lambda m: (frozenset({"Sun", "Moon", "Mars", "Jupiter", "Mercury"}), frozenset({"Venus", "Saturn"}))),
    ("TWOFOLD", lambda m: dict(m.TWOFOLD, domicile=(Fraction(30), Fraction(15), Fraction(15, 4)))),
    ("DIVISOR", lambda m: 5),
    ("EXALTATION_DIVISOR", lambda m: 10),
    ("TRIPLICITY_T1", lambda m: (("Jupiter", "Jupiter"),) + m.TRIPLICITY_T1[1:]),
)


def gate_g1(ctx):
    found = {}
    for name, digest in WITNESS_SHA256.items():
        if sha256(OUT / name) != digest:
            fail(f"G1(a): {name} does not hash to s10.3's value")
    if sha256(OUT / "reconcile.py") != RECONCILE_SHA256 or sha256(OUT / "derive_freeze.py") != DERIVE_SHA256:
        fail("G1: reconcile.py or derive_freeze.py is not the frozen script")
    claude, ceo = OUT / "witness" / "transcription_claude.json", OUT / "witness" / "transcription_ceo.json"
    with tempfile.TemporaryDirectory(prefix="tajika_g1_") as folder:
        folder = Path(folder)
        result = run(OUT / "reconcile.py", claude, ceo, folder / "g1.json", cwd=folder)
        if result.returncode != 0:
            fail(f"G1(b): reconcile.py failed: {result.stderr[-300:]}")
        rerun = json.loads((folder / "g1.json").read_text(encoding="utf-8"))
        committed = json.loads((OUT / "g1_reconciliation.json").read_text(encoding="utf-8"))
        if rerun != committed or (rerun["compared"], rerun["agree"], rerun["differ"]) != (RECONCILED_CELLS,
                                                                                            RECONCILED_CELLS, []):
            fail(f"G1(b): the reconciliation does not reproduce 815 of 815 with no disagreement: {rerun['compared']}, "
                 f"{rerun['agree']}, {len(rerun['differ'])}")
        result = run(OUT / "derive_freeze.py", ceo, folder / "freeze.json", cwd=folder)
        if result.returncode != 0:
            fail(f"G1(c): derive_freeze.py failed: {result.stderr[-300:]}")
        derived = (folder / "freeze.json").read_bytes().replace(b"\r\n", b"\n")
        if derived != FREEZE.read_bytes().replace(b"\r\n", b"\n") or json.loads(derived) != ctx.freeze:
            fail("G1(c): derive_freeze.py does not reproduce freeze.json exactly")
        detected = []
        for label, path, perturb in PERTURBATIONS:
            copy = json.loads(ceo.read_text(encoding="utf-8"))
            perturb(copy)
            target = folder / "perturbed.json"
            target.write_text(json.dumps(copy, ensure_ascii=False), encoding="utf-8")
            result = run(OUT / "reconcile.py", claude, target, folder / "perturbed_out.json", cwd=folder)
            out = json.loads((folder / "perturbed_out.json").read_text(encoding="utf-8"))
            if result.returncode != 0 or not any(d["path"].startswith(path) for d in out["differ"]):
                fail(f"G1(e): reconcile.py did not report the perturbation: {label}")
            detected.append(label)
    failures = check_g1d(ctx)
    if failures:
        fail(f"G1(d): {failures[:4]}")
    cells = table_cells(engine_tables())
    if cells != {"domicile": 12, "exaltation": 7, "hadda_pairs": 60, "decans": 36, "ninth_part_starts": 12, "relations": 49,
                 "values": 12, "divisors": 2, "triplicity_cells": 24}:
        fail(f"G1(d): the cell counts are not s10.8's: {cells}")
    rejected = []
    for name, change in ENGINE_PERTURBATIONS:
        copy = variant()
        setattr(copy, name, change(copy))
        if not checks(copy, ctx, ["G1d"])["G1d"]:
            fail(f"G1(e): a perturbed engine {name} passes G1(d)")
        rejected.append(name)
    found.update({"witness_sha256": WITNESS_SHA256, "reconcile": f"{RECONCILED_CELLS} compared, {RECONCILED_CELLS} agree, "
                  "0 raw disagreements (rerun; equal as parsed JSON)", "derive_freeze": "freeze.json reproduced exactly",
                  "tables_cells": cells, "reconcile_perturbations_detected": detected,
                  "engine_perturbations_rejected": rejected})
    return found


# ------------------------------------------------------------------------------------------------------- G2 to G5


def require(name, failures):
    if failures:
        fail(f"{name}: {len(failures)} failures; first {failures[:4]}")


#: ADR-0156 s7 (Amendment A1): the one engine module that may name TAJIKA_DIGNITY_V1, VARSHESH_V1, which DP-045 s12.1 makes
#: depend on it. Every other engine module that names it still fails G2.
DECLARED_CONSUMERS = frozenset({"engine/varshaphal/varshesh.py"})


def reaching_modules(root):
    """The engine modules under `root`, outside the tests and the module itself, that name TAJIKA_DIGNITY_V1, sorted."""

    found = []
    for path in sorted((root / "engine").rglob("*.py")):
        if "tests" in path.parts or path.relative_to(root) == MODULE.relative_to(ROOT):
            continue
        if "tajika_dignity" in path.read_text(encoding="utf-8-sig"):
            found.append(path.relative_to(root).as_posix())
    return found


def enforce_reach(root):
    """G2's reach rule, enforced (ADR-0156 s7, with s10's H2): the engine modules under `root` that name TAJIKA_DIGNITY_V1 must be
    exactly the declared consumer, or the certification fails (exit 3). gate_g2 calls it on the live tree; VARSHESH_V1's
    negative control calls this same function on a tree with a planted importer. Returns the reaching modules."""

    reaching = reaching_modules(root)
    if reaching != sorted(DECLARED_CONSUMERS):
        undeclared = sorted(set(reaching) - DECLARED_CONSUMERS)
        fail(f"G2: {undeclared or reaching} reaches TAJIKA_DIGNITY_V1; only ADR-0156 s7's declared consumer may")
    return reaching


def gate_g2(ctx):
    require("G2", check_g2(ctx))
    reaching = enforce_reach(ROOT)
    public = {name for name, value in vars(td).items() if not name.startswith("_") and
              (inspect.isclass(value) or inspect.isfunction(value)) and value.__module__ == td.__name__}
    if public != PUBLIC_CLASSES | set(PUBLIC_FUNCTIONS):
        fail(f"G2: the public API is not s10.5's: {sorted(public ^ (PUBLIC_CLASSES | set(PUBLIC_FUNCTIONS)))}")
    for name, parameters in PUBLIC_FUNCTIONS.items():
        if tuple(inspect.signature(getattr(td, name)).parameters) != parameters:
            fail(f"G2: {name}'s parameters are not s10.5's")
    for name in PUBLIC_CLASSES - {"TajikaDignityError"}:
        cls = getattr(td, name)
        if not dataclasses.is_dataclass(cls) or not cls.__dataclass_params__.frozen:
            fail(f"G2: {name} is not a frozen dataclass")
    drekkana = variant(patches={"DECANS": tuple(tuple(lord for (s2, k, lord) in g2_cells(ctx) if s2 == s) for s in range(12))})
    control = checks(drekkana, ctx, ["G2", "G3a"])
    if not (control["G2"] and control["G3a"]):
        fail("G2: the drekkana substituted for the decans is not rejected by G2 and G3a")
    return {"cells_differ": 27, "cells_agree": 9, "decans_equal_validator_st_1_30": True,
            "imports": sorted(ALLOWED_ENGINE_IMPORTS), "public_api": sorted(public), "engine_modules_reaching_it": reaching,
            "drekkana_substitution": {"G2": len(control["G2"]), "G3a": len(control["G3a"])}}


def gate_g3(ctx):
    require("G3a", check_g3a(ctx))
    require("G3b", check_g3b(ctx))
    require("G3c", check_g3c(ctx))
    reach = ctx.freeze["counts"]
    return {"G3a_cases": len(ctx.freeze["g3a_cases"]), "reachable_states": reach["reachable_states"],
            "structural_impossibilities": reach["unreachable_states"],
            "G3b_suprema": {p: ctx.refs["suprema"][p] for p in td.PLANETS},
            "G3c": {key: ctx.refs["per_sign"][key]["supremum"] for key in ctx.refs["per_sign"]},
            "G3c_stated_values_compared_not_expected": {"Sun in Aries": "35/2", "Sun in Leo": "16"},
            "G3b_kind": "exposed consistency evidence, not a blind holdout (s10.11)"}


def gate_g4(ctx):
    require("G4a", check_g4a(ctx))
    require("G4b", check_g4b(ctx))
    require("G4c", check_g4c(ctx))
    return {"points": len(ctx.refs["points"]), "intervals": len(ctx.refs["intervals"]), "triplicity_cells": 24,
            "seed": independent.SEED}


def gate_g5(ctx):
    counts = {"STABLE": 0, "UNSTABLE": 0, "UNKNOWN": 0}
    exposed = {"STABLE": 0, "UNSTABLE": 0, "UNKNOWN": 0}
    require("G5a", check_g5a(ctx))
    require("G5b", check_g5b(ctx, counts, exposed))
    require("G5c", check_g5c(ctx))
    log = []
    require("G5d", check_g5d(ctx, log))
    require("G5e", check_g5e(ctx))
    return {"births": BIRTHS, "holdout": f"fresh (ADR-0151 s12.4): seed {independent.G5_SEED}, label {independent.G5_LABEL}",
            "states": counts, "outputs": sum(counts.values()), "min_stable": MIN_STABLE,
            "exposed_regression": {"seed": independent.SEED, "births": BIRTHS, "states": exposed},
            "enclosure": "R = B max(t* - r0, r1 - t*) + ETA (s12.1): each ENCLOSED strength's ends equal the validator's "
                         "statement of it from the base's stored values, and hold every scanned longitude",
            "a1_constructed": {name: {"covers": case["covers"], "enclosure": case["enclosure"],
                                      "expected": {k: v["state"] for k, v in case["expected"].items()}}
                               for name, case in ctx.a1_cases.items()},
            "source_selection": {"sha256": SOURCE_SELECTION_SHA256, "carried_by": [
                "DignityPoint", "DignityInterval", "28 dignity states per component (the triplicity carries None)",
                "PlanetStrength", "TajikaDignityComponent"], "primitives_named_in_docstrings": ["relation", "supremum"]},
            "constructed": {"c1_crossing_outputs": ctx.c1["crossing"], "c1_birth": ctx.c1["local"],
                            "c3_birth": ctx.c3["local"], "c3_scan": ctx.c3["sets"]["triplicity.varsha_lagna"],
                            "additional": ["c4: the return outside its interval", "c5: Saturn within ETA of a surface",
                                           "c6: the triplicity over two cells, two combinations unattained"]},
            "refused": log}


# ------------------------------------------------------------------------------------------------------------ G6

NEGATIVE_CONTROLS = (
    ("NC1 hadda and decan values swapped (R1)", ["G1d", "G3a"], dict(replacements=[(
        '           "hadda": (Fraction(15), Fraction(15, 2), Fraction(15, 4)),\n'
        '           "decan": (Fraction(10), Fraction(5), Fraction(5, 2)),',
        '           "hadda": (Fraction(10), Fraction(5), Fraction(5, 2)),\n'
        '           "decan": (Fraction(15), Fraction(15, 2), Fraction(15, 4)),')])),
    ("NC2 Mercury's Virgo hadda at 6 (R2)", ["G1d", "G3a"], dict(replacements=[(
        '(("Mercury", 7), ("Venus", 10),', '(("Mercury", 6), ("Venus", 11),')])),
    ("NC3 note 35's ninth-part (R6)", ["G3a"], dict(replacements=[(
        "    return sign, DOMICILE[sign], hadda, decan, ninth_sign, DOMICILE[ninth_sign]\n",
        "    if sign == 5 and Fraction(40, 3) <= degree < Fraction(50, 3):\n        ninth_sign = 5\n"
        "    return sign, DOMICILE[sign], hadda, decan, ninth_sign, DOMICILE[ninth_sign]\n")])),
    ("NC4a fourfold values in place of the twofold", ["G1d", "G3a"], dict(patches={"TWOFOLD": {
        "domicile": (Fraction(30), Fraction(45, 2), Fraction(15, 2)), "hadda": (Fraction(15), Fraction(45, 4), Fraction(15, 4)),
        "decan": (Fraction(10), Fraction(15, 2), Fraction(5, 2)), "ninth_part": (Fraction(5), Fraction(15, 4), Fraction(5, 4))}})),
    ("NC4b fivefold values in place of the twofold", ["G1d", "G3a"], dict(patches={"TWOFOLD": {
        "domicile": (Fraction(30), Fraction(15), Fraction(15, 4)), "hadda": (Fraction(15), Fraction(15, 2), Fraction(28, 15)),
        "decan": (Fraction(10), Fraction(5), Fraction(5, 4)), "ninth_part": (Fraction(5), Fraction(5, 2), Fraction(37, 60))}})),
    ("NC5 Mercury moved into the Sun's group", ["G1d", "G3a"], dict(patches={"F4_GROUPS": (
        frozenset({"Sun", "Moon", "Mars", "Jupiter", "Mercury"}), frozenset({"Venus", "Saturn"}))})),
    ("NC6 the exaltation arc not folded at 180", ["G3a"], dict(replacements=[(
        "    return min(distance, 360 - distance)\n", "    return distance\n")])),
    ("NC7a a divisor of 5", ["G1d", "G3a"], dict(patches={"DIVISOR": 5})),
    ("NC7b exaltation omitted", ["G3a"], dict(replacements=[(
        "    exaltation = arc / EXALTATION_DIVISOR\n", "    exaltation = Fraction(0)\n")])),
    ("NC8 the Parashari drekkana in place of the Tajika decans", ["G2", "G3a"], "drekkana"),
    ("NC9 20 whenever domicile and exaltation are both the planet's own", ["G3a"], "twenty"),
    ("NC10 a T2-style triplicity", ["G1d", "G4c"], dict(patches={"TRIPLICITY_T1": tuple(
        td.TRIPLICITY_T1[s % 4] for s in range(12))})),
    ("NC11 T1 with day and night exchanged", ["G1d", "G4c"], dict(patches={"TRIPLICITY_T1": tuple(
        (night, day) for day, night in td.TRIPLICITY_T1)})),
    ("NC12 each sign given the next sign's hadda row", ["G1d", "G3a"], dict(replacements=[(
        "\n#: W1 printed 190 to 195:", "HADDA = HADDA[1:] + HADDA[:1]\n\n#: W1 printed 190 to 195:")])),
    ("NC13 stability from the recorded point only (no enclosure)", ["G5c"], dict(replacements=[(
        "        rate = Fraction(bound)\n", "        rate = Fraction(0)\n")])),
    ("NC14 sub-sign surfaces ignored (STABLE whenever the sign is)", ["G5c"], dict(replacements=[(
        '            states.append(_decide(f"{dignity_name}.{planet}", set(sets[k]), attained, None))\n',
        '            states.append(_decide(f"{dignity_name}.{planet}", set(near[k]) if sign_state.state == "STABLE" '
        'else set(sets[k]), attained, None))\n')])),
    ("NC15 the base's failed rate proof ignored", ["G5c"], dict(replacements=[(
        '    if sign_state.state == "UNKNOWN" and not sign_state.possible:\n', "    if False:\n")])),
    ("NC16 interval values judged at the interval ends only", ["G4b"], dict(replacements=[(
        "    points = [low] + _surfaces_in(planet, low, high)\n", "    points = [low]\n")])),
    ("NC17 a hand-built or relabelled annual base accepted", ["G5d"], dict(replacements=[(
        "        annual, _binding = record._load_base(store, entities, base)\n",
        "        annual = base if isinstance(base, record.AnnualBase) else record._unseal(record.AnnualBase, base, "
        "store._base_payload(base))\n")])),
    ("NC18 s10.6's old enclosure (s12.1)", ["G5b", "G5c"], dict(replacements=[(
        "        radius = rate * max(Fraction(t_star) - Fraction(low_t), Fraction(high_t) - Fraction(t_star)) + eta\n"
        "        low, high = exact - radius, exact + radius\n",
        "        low = exact - rate * (Fraction(t_star) - Fraction(low_t)) - eta\n"
        "        high = exact + rate * (Fraction(high_t) - Fraction(t_star)) + eta\n")])),
    ("NC19 the provenance removed from every output (s12.2)", ["G5a", "G5e"], dict(replacements=[
        ("    choices: tuple\n    source_selection: tuple\n    states: tuple\n", "    choices: tuple\n    states: tuple\n"),
        ("profile=annual.profile, choices=CHOICES, source_selection=SOURCE_SELECTION,\n",
         "profile=annual.profile, choices=CHOICES,\n"),
        ("choices=draft.choices, source_selection=draft.source_selection,\n", "choices=draft.choices,\n")],
        patches={"SOURCE_SELECTION": None})),
    ("NC20 the provenance's confidence relabelled high (s12.2)", ["G5e"], dict(patches={"SOURCE_SELECTION": (
        ("friendship_table", "F4"), ("decision", "D9"), ("source_selection_confidence", "high"),
        ("nature", "a fixed qualifier on the choice of source; not a computed, empirical or predictive confidence"))})),
)


def build_control(spec, ctx):
    if spec == "drekkana":
        return variant(patches={"DECANS": tuple(tuple(lord for (s2, _k, lord) in g2_cells(ctx) if s2 == s)
                                                for s in range(12))})
    if spec == "twenty":
        copy = variant()
        real = copy.dignity

        def dignity(planet, longitude):
            point = real(planet, longitude)
            sign, _degree = copy.EXALTATION[planet]
            if point.domicile == planet and point.sign == sign:
                return dataclasses.replace(point, vimshopaka=Fraction(20))
            return point

        copy.dignity = dignity
        return copy
    return variant(spec.get("replacements", ()), spec.get("patches"))


def gate_g6(ctx):
    rejected = {}
    for label, gates, spec in NEGATIVE_CONTROLS:
        control = build_control(spec, ctx)
        result = checks(control, ctx, gates)
        missed = [name for name in gates if not result[name]]
        if missed:
            fail(f"G6: {label} is not rejected by {missed}")
        rejected[label] = {name: len(result[name]) for name in gates}
    return {"controls": len(rejected), "rejected_by": rejected}


# ------------------------------------------------------------------------------------------------------------ G7


def gate_g7():
    found = {}
    for path, blob in PINS.items():
        if support._git_blob_id((ROOT / path).read_bytes()) != blob:
            fail(f"G7: {path} differs from its pin (main b375376, ADR-0153 re-pins; raw bytes)")
    for path, (_prior, current) in ADR_0153_REPINS.items():
        if {**PINS, **FOLDER_PINS}[path] != current:
            fail(f"G7: {path}'s pin disagrees with its ADR-0153 re-pin")
    pinned = FOLDER_PINS
    for folder in PINNED_FOLDERS:
        present = {path.relative_to(ROOT).as_posix() for path in (ROOT / folder).rglob("*")
                   if path.is_file() and "__pycache__" not in path.parts}
        if present != {path for path in pinned if path.startswith(folder + "/")}:
            fail(f"G7: {folder} differs in its files from b375376")
    for path, blob in pinned.items():
        if support._git_blob_id((ROOT / path).read_bytes()) != blob:
            fail(f"G7: {path} differs from its pin (main b375376, ADR-0153 re-pins; raw bytes)")
    data = json.loads(MUTATIONS.read_text(encoding="utf-8"))
    module_digest = hashlib.sha256(MODULE.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    if data["module_sha256"] != module_digest or data["runner_sha256"] != sha256(MUTATION_RUNNER):
        fail("G7: the committed mutation results are not for this module and runner")
    unresolved = [r["id"] for r in data["results"] if not (r["killed"] or r.get("equivalent_proof"))]
    if data["count"] < MIN_MUTANTS or len(data["results"]) != data["count"] or unresolved or not data["baseline_passed"]:
        fail(f"G7: the mutation audit is incomplete: {data['count']} mutants, unresolved {unresolved}")
    found.update({"pinned_files": len(PINS) + len(pinned), "pins_commit": PINS_COMMIT,
                  "adr_0153_repins": sorted(ADR_0153_REPINS),
                  "mutants": data["count"], "killed": sum(1 for r in data["results"] if r["killed"]),
                  "equivalent": [r["id"] for r in data["results"] if not r["killed"]],
                  "regression": "every certifier, validator and pytest: the CI run and the local regression record "
                                "(ADR-0151 s11)"})
    return found


# ------------------------------------------------------------------------------------------------------------- main


def main():
    tee = support.start_transcript()
    preconditions = support.preflight()
    ctx = Context()
    try:
        gates = {
            "G1_witness_and_tables": gate_g1(ctx),
            "G2_isolation": gate_g2(ctx),
            "G3_known_answers_and_bounds": gate_g3(ctx),
            "G4_protected_holdout": gate_g4(ctx),
            "G5_component_and_stability": gate_g5(ctx),
            "G6_negative_controls": gate_g6(ctx),
            "G7_non_invasiveness_and_mutation": gate_g7(),
        }
    finally:
        ctx.close()
    report = {
        "schema": "tajika_dignity_v1_certification",
        "adr": "ADR-0151",
        "date": str(date.today()),
        "scope": ("TAJIKA_DIGNITY_V1 (engine/varshaphal/tajika_dignity.py; ADR-0151 s10 as amended by s12): the Tajika "
                  "dignities of the seven planets (domicile, "
                  "hadda, decan, ninth-part) under F4 and the twofold values, the exaltation strength and the pancavargi "
                  "(vimshopaka) strength with divisor 4, exactly, at a longitude and over an interval; the zodiac suprema; "
                  "the T1 triplicity; and an unpersisted component record of a verified VARSHA_RECORD_V1 annual base, each "
                  "output proved STABLE or UNSTABLE across the birth-time interval, or UNKNOWN, with strength enclosures."),
        "holdout_seed": independent.SEED,
        "gates": gates,
        "explicit_non_claims": [
            "certified support pending the CEO's checkpoint and the owner's ratification; no P2 certification PASS is "
            "claimed by the builder",
            "not a reading: no interpretation, prediction or confidence; no grading is applied; no year lord is chosen",
            "F4's source selection stays low-confidence (D9); every friendship-dependent output carries it",
            "R1 to R10 are ACE's source resolutions, not universal claims about W1",
            "two transcriptions of one edition guard against misreading, not against an error in the edition",
            "G3b is exposed consistency evidence, not a blind test",
            "UNKNOWN is not UNSTABLE; rate bounds are inherited from P1, verified over a dense scan, not proved analytically",
            "the enclosure assumes no direction of motion (s12.1); s10.6's directional formula is withdrawn",
            "SOURCE_SELECTION is fixed provenance of the source choice (D9), not a computed, empirical or predictive confidence",
            "the first G5 holdout (s10.9) is exposed regression evidence; the fresh holdout (s12.4) is the G5 acceptance",
            "the component record is not persisted",
            "Q8 s9's exit is not met; P3 to P6 are not authorized",
            "synthetic births only; no real record",
        ],
        "environment": {"python": sys.version.split()[0]},
        "preconditions": preconditions,
        "result": "PASS",
    }
    out = support.emit(report, "TAJIKA_DIGNITY_V1_certification.json", "tajika_dignity", tee)
    print("=" * 60)
    print("TAJIKA_DIGNITY_V1 CERTIFICATION")
    print("=" * 60)
    g = report["gates"]
    print(f"G1 witness, tables : 815 of 815; {len(g['G1_witness_and_tables']['reconcile_perturbations_detected'])} "
          f"perturbations detected; {len(g['G1_witness_and_tables']['engine_perturbations_rejected'])} engine cells")
    print(f"G2 isolation       : 27 differ, 9 agree; drekkana control rejected")
    print(f"G3 known answers   : {g['G3_known_answers_and_bounds']['G3a_cases']} cases; 7 suprema; G3c recorded")
    print(f"G4 holdout         : {g['G4_protected_holdout']['points']} points, {g['G4_protected_holdout']['intervals']} "
          f"intervals, 24 T1 cells")
    print(f"G5 component       : {g['G5_component_and_stability']['states']}; "
          f"{len(g['G5_component_and_stability']['refused'])} refusals")
    print(f"G6 controls        : {g['G6_negative_controls']['controls']} rejected")
    print(f"G7 non-invasiveness: {g['G7_non_invasiveness_and_mutation']['pinned_files']} files pinned; "
          f"{g['G7_non_invasiveness_and_mutation']['mutants']} mutants")
    print("archived           :", out.relative_to(ROOT).as_posix())
    print("RESULT             : PASS (the builder's run; the verdict is the CEO's)")


if __name__ == "__main__":
    main()
