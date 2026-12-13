"""VARSHA_RECORD_V1 CERTIFICATION RUNNER (ADR-0150, design and R1 to R8 frozen at 04c94be before this file existed).

Regenerates certification/VARSHA_RECORD_V1_certification.json FROM SCRATCH on every run; the stored JSON is never accepted
as proof. Gates R1 to R8 are ADR-0150 s5's. The holdout's expected values come from the independent validator, run as its
own process with the engine never imported; the constructed cases are built with the validator's functions before any
engine output is compared. The R7 adapter below is verification-only: it lives here, never in engine/, and nothing it makes
is an evidence item, a claim or a convergence result. Synthetic only. Exit 0 = PASS, 3 = FAIL.
"""

import ast
import dataclasses
import inspect
import json
import math
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import certification_support as support  # noqa: E402

import swisseph as swe  # noqa: E402

import validate_varsha_record_holdout as independent  # noqa: E402
import engine.convergence.dependencies as convergence_dependencies  # noqa: E402
import engine.convergence.independence as independence  # noqa: E402
from engine.astronomy.astronomy_snapshot import astronomy_snapshot  # noqa: E402
from engine.astronomy.profile import PARASHARI_LAHIRI  # noqa: E402
from engine.evidence import rule_registry  # noqa: E402
from engine.evidence.entity import (  # noqa: E402
    ChartCandidate, DataClass, EntityKind, OriginCertainty, OriginMoment, ParentLink, Person, RecordProvenance, Shape)
from engine.evidence.evidence import ChartReference  # noqa: E402
from engine.evidence.evidence_identifiers import RuleId  # noqa: E402
from engine.evidence.evidence_store import EvidenceStore  # noqa: E402
from engine.evidence.identifiers import EntityId  # noqa: E402
from engine.evidence.store import EntityStore  # noqa: E402
from engine.interpretation import application as interpretation  # noqa: E402
from engine.projection import natal  # noqa: E402
from engine.varshaphal import record  # noqa: E402
from engine.varshaphal import store as varsha_store  # noqa: E402
from engine.varshaphal.record import VARSHAPHAL_TAJIKA, bind, issue, lineage, membership, superseded  # noqa: E402
from engine.varshaphal.store import VarshaphalStore, VarshaRecordError  # noqa: E402

# ADR-0150 s5, frozen.
SWETEST_BOUND_ARCSEC = 0.5
FINDER_BOUND_DAYS = 1.5e-6
CENTRAL_MARGIN = 0.01
MIN_UNSTABLE = 2
MIN_STABLE = 250
TAU = 1e-6
DAY = 86400.0

PROVENANCE = RecordProvenance(source="synthetic certifier fixture", method="constructed", schema_version="h1-v2")
#: ADR-0150 s3.7: gate AH's synthetic natal charts.
FIRING = "2021-01-28T05:40:00"
SUBSTITUTE = "2021-01-29T05:40:00"
AH_PLACE = (13.0827, 80.2707)
FIXTURE_SYSTEM = "tajika_fixture"
R7_YEARS = 30
#: A number no certifier store reaches, for the unknown-entity and relabelled-origin controls.
UNUSED_NUMBER = 99999999
YEAR_REFUSAL = "completed_years must be an integer from 1 to 119"
ROWID_ALIASES = ("rowid", "oid", "_rowid_")
SCHEMA_REFUSAL = "does not hold exactly the ace-varshaphal-store-v2 schema"
#: ADR-0150 s12: extra indexes on an actual P1 store. A UNIQUE one is a further conflict key: with it, REPLACE under a fresh
#: identity and natural key deletes a held row. The non-unique ones are no conflict key, and are refused as unexpected objects.
EXTRA_INDEXES = (
    ("a UNIQUE index on parent_bindings (revision)", "parent_bindings",
     "CREATE UNIQUE INDEX extra ON parent_bindings (revision)"),
    ("a partial UNIQUE index on parent_bindings", "parent_bindings",
     "CREATE UNIQUE INDEX extra ON parent_bindings (parent_profile) WHERE revision >= 1"),
    ("an expression UNIQUE index on parent_bindings", "parent_bindings",
     "CREATE UNIQUE INDEX extra ON parent_bindings (length(identity))"),
    ("a non-unique index on parent_bindings", "parent_bindings", "CREATE INDEX extra ON parent_bindings (chart_label)"),
    ("a UNIQUE index on annual_bases (binding)", "annual_bases", "CREATE UNIQUE INDEX extra ON annual_bases (binding)"),
    ("a partial UNIQUE index on annual_bases", "annual_bases",
     "CREATE UNIQUE INDEX extra ON annual_bases (binding) WHERE completed_years >= 1"),
    ("an expression UNIQUE index on annual_bases", "annual_bases",
     "CREATE UNIQUE INDEX extra ON annual_bases (length(identity))"),
    ("a non-unique index on annual_bases", "annual_bases", "CREATE INDEX extra ON annual_bases (completed_years)"),
)
#: The P1 store schema as committed at 72d2a44, transcribed: ordinary rowid tables. b089ee1's is the same without the two
#: BEFORE INSERT guards. ADR-0150 s11 refuses both at open; nothing is migrated.
LEGACY_ROWID_SCHEMA = """
CREATE TABLE IF NOT EXISTS parent_bindings (
    identity TEXT PRIMARY KEY CHECK (length(identity) = 64),
    entity_id TEXT NOT NULL,
    revision INTEGER NOT NULL CHECK (revision >= 1),
    chart_label TEXT NOT NULL,
    parent_profile TEXT NOT NULL,
    payload TEXT NOT NULL,
    UNIQUE (entity_id, revision, chart_label, parent_profile)
);
CREATE TABLE IF NOT EXISTS annual_bases (
    identity TEXT PRIMARY KEY CHECK (length(identity) = 64),
    binding TEXT NOT NULL REFERENCES parent_bindings (identity),
    completed_years INTEGER NOT NULL,
    payload TEXT NOT NULL,
    UNIQUE (binding, completed_years)
);
CREATE TRIGGER IF NOT EXISTS bindings_no_replace BEFORE INSERT ON parent_bindings
    WHEN EXISTS (SELECT 1 FROM parent_bindings WHERE identity = NEW.identity OR (entity_id = NEW.entity_id AND
                 revision = NEW.revision AND chart_label = NEW.chart_label AND parent_profile = NEW.parent_profile))
    BEGIN SELECT RAISE(ABORT, 'parent bindings are append-only: one is already held under this identity or H0 reference');
    END;
CREATE TRIGGER IF NOT EXISTS bases_no_replace BEFORE INSERT ON annual_bases
    WHEN EXISTS (SELECT 1 FROM annual_bases WHERE identity = NEW.identity OR (binding = NEW.binding AND
                 completed_years = NEW.completed_years))
    BEGIN SELECT RAISE(ABORT, 'annual base records are append-only: one is already held under this identity or year');
    END;
CREATE TRIGGER IF NOT EXISTS bindings_no_update BEFORE UPDATE ON parent_bindings
    BEGIN SELECT RAISE(ABORT, 'parent bindings are append-only'); END;
CREATE TRIGGER IF NOT EXISTS bindings_no_delete BEFORE DELETE ON parent_bindings
    BEGIN SELECT RAISE(ABORT, 'parent bindings are append-only'); END;
CREATE TRIGGER IF NOT EXISTS bases_no_update BEFORE UPDATE ON annual_bases
    BEGIN SELECT RAISE(ABORT, 'annual base records are append-only'); END;
CREATE TRIGGER IF NOT EXISTS bases_no_delete BEFORE DELETE ON annual_bases
    BEGIN SELECT RAISE(ABORT, 'annual base records are append-only'); END;
"""

#: ADR-0150 s3.3, transcribed: the base payload's fields, identity excluded. No component field, no placeholder.
BASE_FIELDS = (
    "binding", "entity", "revision", "chart_label", "parent_profile", "parent_identity", "completed_years", "varsha_number",
    "profile", "profile_version", "record_version", "half_width_seconds", "origin_certainty", "natal_julian_day",
    "natal_interval", "natal_ascendant", "return_julian_day", "return_interval", "next_return_julian_day",
    "next_return_interval", "planets", "varsha_lagna", "at_recorded_birth", "states", "cells")
OUTPUTS = ("muntha", "varsha_lagna", "day_night", "sign.Sun", "sign.Moon", "sign.Mars", "sign.Mercury", "sign.Jupiter",
           "sign.Venus", "sign.Saturn")

#: ADR-0150 s3.1, the import rule.
ALLOWED_IMPORTS = ("engine.astronomy", "engine.models", "engine.core", "engine.services.time_service",
                   "engine.transits.solar_return", "engine.evidence.entity", "engine.evidence.store",
                   "engine.evidence.identifiers", "engine.varshaphal")
#: ADR-0158 s5.7, the narrow per-file amendment: mudda_dasha.py alone may also import the certified crossing kernel and
#: VIMSHOTTARI_V1's classifier and table. Nothing else in the rule changes (controls NC19 and NC20, P5's certifier).
FILE_ALLOWED_IMPORTS = {"mudda_dasha.py": ("engine.transits.crossing", "engine.dasha.vimshottari", "engine.dasha.tables")}
#: ADR-0150 s3.1, the public API, exactly.
PUBLIC_CLASSES = {"VarshaphalStore", "VarshaphalProfile", "ParentBinding", "AnnualBase", "OutputState", "Cell",
                  "AnnualLineage", "VarshaRecordError"}
PUBLIC_FUNCTIONS = {"bind": ("store", "entities", "entity", "revision", "chart_label"),
                    "issue": ("store", "entities", "binding", "completed_years", "profile"),
                    "membership": ("base", "julian_day"),
                    "lineage": ("store", "entities", "base"),
                    "superseded": ("store", "entities", "base")}
SUBSTITUTABLE = ("parent", "place", "latitude", "longitude", "half_width", "half_width_seconds", "certainty",
                 "origin_certainty", "natal_parent")

#: Git blobs at main 9ab7a52 (ADR-0150 s3.1), with the enumerated ADR-0152 and ADR-0153 re-pins (see ADR_0152_REPINS
#: and ADR_0153_REPINS): H0, every file in engine/evidence/ and engine/convergence/, SOLAR_RETURN_V1, its
#: crossing kernel, and the Tier-0 astronomy files SOLAR_RETURN_V1 freezes.
FROZEN_BLOBS = {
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
    "engine/transits/crossing.py": "96435aeacf3b475dc2732d64042662d46748aa9b",
    "engine/transits/solar_return.py": "dc348cefad56968d0186417d08ad5a7a2bfc71aa",
    "engine/astronomy/astronomy_snapshot.py": "5c597ec15a26de334e292ecac667c7ee4fb257b4",
    "engine/astronomy/ayanamsa.py": "7880f5ebd9bd605545d8984eb89ea3430ce5c22b",
    "engine/astronomy/ephemeris.py": "4e2bf2c9f12fed0de9e48bbb537be6c87c6ebba4",
    "engine/astronomy/house_positions.py": "ffaf70974f5ab7d18914b0d1dd99d44d885c20f8",
    "engine/astronomy/planet_collection.py": "1fd911171fb6b28130267f7aca599578dba99be5",
    "engine/astronomy/profile.py": "dccfeb0ea6555f69fd41696c7e36d6a77d702649",
    "engine/astronomy/sidereal_planets.py": "a9c4af0de1c21076629bbd9c4c70be14da275257",
    "engine/models/astronomy_snapshot.py": "52887a1032a4ca94f1b35fcd266beda6ff38a45c",
    "engine/models/provenance.py": "8b7fc0331e7c4e73359b8f2306b828c112eafbde",
}

#: ADR-0152 D7 / X-3: the enumerated re-pins, made after regression; the historic ADR-0150 s3.1 lineage (main 9ab7a52) is kept here.
#: (historic pin, current pin); only these files changed, every other pin above is unchanged.
ADR_0152_REPINS = {
    "engine/evidence/ledger.py": ("44eb99288f0d317c943328be7b000e7ac8e7706b", "99d3b2107c3e12c865757bfe7a8efb047fd40ffd"),
    "engine/transits/crossing.py": ("4c041c9b1cbe74de3421b4e4c9595928c92119b3", "b166b7ac63d55d4477e33289fa142c55fa6b0728"),
}

#: Pins superseded within ADR-0152, kept for lineage: crossing.py's first ADR-0152 re-pin (0ccefda) was replaced
#: by the CEO HOLD H1 correction (PR #81 comment 7452162163: a touching station exactly on the window start).
ADR_0152_SUPERSEDED = {
    "engine/transits/crossing.py": ("bccb817cab8e2c3c73c8e805cc7ffe9db56c4b51",),
}

#: ADR-0153 s5 (AS-02 to AS-05): the enumerated re-pins, made after regression; the ADR-0152 pins they replace are the
#: prior pins here.
#: (prior pin, current pin); only these files changed, every other pin above is unchanged.
ADR_0153_REPINS = {
    "engine/evidence/ledger.py": ("99d3b2107c3e12c865757bfe7a8efb047fd40ffd", "f306288dd9562deec1e8c780f5536e9d2a95615c"),
    "engine/transits/crossing.py": ("b166b7ac63d55d4477e33289fa142c55fa6b0728", "96435aeacf3b475dc2732d64042662d46748aa9b"),
}


def fail(message):
    print("VARSHA_RECORD_V1 CERTIFICATION FAIL:", message)
    sys.exit(3)


# ----------------------------------------------------------------------------------------------------------- fixtures


def chart(when, latitude=AH_PLACE[0], longitude=AH_PLACE[1], precision="second", certainty="reported", label="natal",
          zone="UTC"):
    return ChartCandidate(label=label, origin=OriginMoment(local_datetime=when, timezone=zone,
                                                          timezone_source="synthetic fixture", latitude=latitude,
                                                          longitude=longitude, precision=precision),
                          origin_certainty=OriginCertainty(certainty), provenance=PROVENANCE)


def person(*charts, parent=None):
    return Person(kind=EntityKind.PERSON, shape=Shape.ORIGIN if parent is None else Shape.DERIVED, charts=charts,
                  applicable_domains=("synthetic",), applicable_systems=("parashari",), provenance=PROVENANCE,
                  data_class=DataClass.SYNTHETIC, parent=parent)


class Fixture:
    """A fresh H0 store and VARSHAPHAL store in a temporary folder."""

    def __enter__(self):
        self.folder = tempfile.TemporaryDirectory(prefix="varsha_")
        path = Path(self.folder.name)
        self.entities = EntityStore(path / "h0.sqlite")
        self.store = VarshaphalStore(path / "varshaphal.sqlite")
        return self

    def __exit__(self, *_exc):
        self.store.close()
        self.entities.close()
        self.folder.cleanup()


class swap:  # noqa: N801 - a context manager, used like a function
    """Temporarily replace a name in the module under certification."""

    def __init__(self, name, value, module=record):
        self.name, self.value, self.module = name, value, module

    def __enter__(self):
        self.real = getattr(self.module, self.name)
        setattr(self.module, self.name, self.value)

    def __exit__(self, *_):
        setattr(self.module, self.name, self.real)


def refused(label, message, call, log, kind=VarshaRecordError):
    try:
        call()
    except kind as error:
        if message not in str(error):
            fail(f"{label}: refused with another message: {error}")
        log.append(label)
        return
    fail(f"not refused: {label}")


def local_of(julian_day, unit_seconds):
    """The UTC whole-unit local time nearest a Julian Day, as H0 writes it."""

    total = round((julian_day - 2440587.5) * DAY / unit_seconds) * unit_seconds
    return (datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=total)).strftime("%Y-%m-%dT%H:%M:%S")


def case_of(local, latitude, longitude, precision, certainty, years, label):
    """A case in the validator's own form, its birth instant by the validator's own conversion."""

    year, month, day = (int(part) for part in local[:10].split("-"))
    hour, minute, second = (int(part) for part in local[11:].split(":"))
    return {"index": label, "local": local, "birth": swe.julday(year, month, day, hour + minute / 60.0 + second / 3600.0,
                                                                swe.GREG_CAL),
            "years": years, "latitude": latitude, "longitude": longitude, "precision": precision,
            "half_width_seconds": record.PRECISION_HALF_WIDTH[precision], "certainty": certainty}


def issued(fixture, item):
    owner = fixture.entities.persist(person(chart(item["local"], item["latitude"], item["longitude"], item["precision"],
                                                  item["certainty"])))
    binding = bind(fixture.store, fixture.entities, owner, 1, "natal")
    return owner, binding, issue(fixture.store, fixture.entities, binding.identity, item["years"], VARSHAPHAL_TAJIKA)


def state_of(base, output):
    return next(state for state in base.states if state.output == output)


def scanned(item, output):
    return sorted(item["sets"][output], key=str)


def matches_scan(state, item):
    """R5(a): STABLE is the scan's one value; UNSTABLE is the scan's set exactly."""

    found = sorted(state.values, key=str)
    return state.state in ("STABLE", "UNSTABLE") and found == scanned(item, state.output) and \
        (state.state == "STABLE") == (len(found) == 1)


def references():
    result = subprocess.run([sys.executable, str(ROOT / "validate_varsha_record_holdout.py"), "--references"],
                            capture_output=True, text=True)
    if result.returncode != 0:
        fail(f"the validator's reference run failed: {result.stderr[-400:]}")
    data = json.loads(result.stdout)
    if data["engine_imported"] is not False or data["seed"] != independent.SEED or len(data["results"]) != 36:
        fail("the references were not produced apart from the engine, from the frozen seed, for 36 births")
    return data["results"]


def search(builder, label):
    for attempt in range(240):
        found = builder(attempt)
        if found is not None:
            return found
    fail(f"constructed case {label}: no instance found by the validator's search")


def constructed():
    """ADR-0150 s4 (i) to (iv), and the enclosure case of R5(g), by the validator alone. Deterministic searches."""

    cases = {}

    def natal_cusp(attempt):
        # (i-a): a minute birth whose natal ascendant crosses a cusp inside its interval; a year whose Varsha Lagna is fixed.
        start = swe.julday(1971, 3, 9, 4.0) + attempt * 0.7
        latitude, longitude = 28.6, 77.2
        low = independent.sign(independent.ascendant(start, latitude, longitude))
        for k in range(1, 200):
            t = start + k * 60.0 / DAY
            if independent.sign(independent.ascendant(t, latitude, longitude)) != low:
                local = local_of(t - 30.0 / DAY, 60.0)
                for years in range(20, 120):
                    item = independent.expected(case_of(local, latitude, longitude, "minute", "documented", years, "i-a"))
                    if len(item["sets"]["muntha"]) == 2 and len(item["sets"]["varsha_lagna"]) == 1 and \
                            item["central_margin"]["varsha_lagna"] > 3.0:
                        return item
                return None
        return None

    def annual_cusp(attempt):
        # (i-b): a minute birth whose natal ascendant is mid-sign; a year whose Varsha Lagna crosses a cusp.
        latitude, longitude = 19.1, 72.9
        local = local_of(swe.julday(1983, 7, 21, 9.0) + attempt * 0.37, 60.0)
        base = case_of(local, latitude, longitude, "minute", "reported", 1, "i-b")
        if independent.cusp_distance(independent.ascendant(base["birth"], latitude, longitude)) < 3.0:
            return None
        for years in range(1, 120):
            item = independent.expected(dict(base, years=years))
            if len(item["sets"]["varsha_lagna"]) == 2 and len(item["sets"]["muntha"]) == 1:
                return item
        return None

    def horizon(attempt):
        # (ii): an hour birth; a year whose return interval holds a sunrise or sunset, the Sun's sign fixed.
        latitude, longitude = -33.9, 18.4
        local = local_of(swe.julday(1990, 10, 2, 13.0) + attempt * 1.3, 3600.0)
        base = case_of(local, latitude, longitude, "hour", "uncertain", 1, "ii")
        for years in range(1, 120):
            item = independent.expected(dict(base, years=years))
            if item["sets"]["day_night"] == ["day", "night"] and len(item["sets"]["sign.Sun"]) == 1:
                return item
        return None

    def three_signs(attempt):
        # (iv): an hour birth whose Varsha Lagna passes through three or more signs.
        latitude, longitude = 57.5, -4.2
        local = local_of(swe.julday(1962, 5, 30, 16.0) + attempt * 0.9, 3600.0)
        base = case_of(local, latitude, longitude, "hour", "documented", 1, "iv")
        for years in range(1, 120, 7):
            item = independent.expected(dict(base, years=years))
            if len(item["sets"]["varsha_lagna"]) >= 3:
                return item
        return None

    def enclosure(attempt):
        # R5(g): a second birth; the longitude is solved so that the annual ascendant crosses a cusp half the kernel's
        # tolerance before the validator's return of the interval's first birth. The return does not depend on place.
        latitude = 35.0
        local = local_of(swe.julday(1995, 1, 17, 20.0) + attempt * 2.1, 1.0)
        item = case_of(local, latitude, 0.0, "second", "reported", 40, "enclosure")
        first = independent.finder.independent_return(item["birth"] - 1.0 / DAY, 40)
        target = first - 0.5 * TAU
        cusp = 30.0 * math.ceil(independent.ascendant(target, latitude, 0.0) / 30.0)

        def gap(longitude):
            return independent.finder.wrap(independent.ascendant(target, latitude, longitude) - cusp)

        low, high = -20.0, 10.0
        if not gap(low) < 0.0 < gap(high):
            return None
        for _step in range(80):
            middle = (low + high) / 2.0
            low, high = (middle, high) if gap(middle) < 0.0 else (low, middle)
        found = independent.expected(dict(item, longitude=(low + high) / 2.0))
        after = independent.sign(independent.ascendant(target + 0.25 * TAU, latitude, found["longitude"]))
        before = independent.sign(independent.ascendant(target - 0.25 * TAU, latitude, found["longitude"]))
        if found["sets"]["varsha_lagna"] != [after] or before == after or \
                abs(found["return_low"] - first) > 1e-9:
            return None
        return dict(found, before=before)

    for name, builder in (("i-a", natal_cusp), ("i-b", annual_cusp), ("ii", horizon), ("iv", three_signs),
                          ("enclosure", enclosure)):
        cases[name] = search(builder, name)
    return cases


# --------------------------------------------------------------------------------------------------------------- R1


def forge(binding, **changes):
    """A coherent binding: the given one with fields changed and its identity recomputed, and its payload."""

    values = {field.name: getattr(binding, field.name) for field in dataclasses.fields(binding) if field.name != "identity"}
    values.update(changes)
    return record._seal(record.ParentBinding, values)


def put(store, forged):
    binding, payload = forged
    store._put_binding(binding.identity, binding.entity, binding.revision, binding.chart_label, binding.parent_profile,
                       payload)
    return binding


def drop_triggers(path, tables):
    db = sqlite3.connect(str(path), isolation_level=None)
    for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'trigger'").fetchall():
        if any(table in name for table in tables):
            db.execute(f"DROP TRIGGER {name}")
    return db


class _Reached(Exception):
    """A downstream call that a refusal should have come before."""


def year_refused_first(fx, binding, years, log):
    """ADR-0150 s10 (M18): issue() refuses a wrong year type or range with its own message, before any downstream call.

    Every call issue() makes after the year guard is replaced by a tripwire, so a value the guard lets through is caught
    here as an assertion, whatever a later stage would have done with it."""

    reached = []

    def tripwire(name):
        def called(*_args, **_kwargs):
            reached.append(name)
            raise _Reached(name)
        return called

    with swap("_load_binding", tripwire("_load_binding")), swap("natal_parent", tripwire("natal_parent")), \
            swap("solar_return", tripwire("solar_return")):
        try:
            issue(fx.store, fx.entities, binding.identity, years, VARSHAPHAL_TAJIKA)
            outcome = None
        except Exception as error:  # noqa: BLE001 - any other outcome is the contract failure reported below
            outcome = error
    if reached or type(outcome) is not VarshaRecordError or str(outcome) != YEAR_REFUSAL or outcome.__cause__ is not None:
        fail(f"R1: completed years {years!r} are not refused by issue()'s own year guard before any downstream call "
             f"(reached {reached}; outcome {type(outcome).__name__}: {outcome})")
    log.append(f"completed years {years!r}")


def replacement_controls(fx, table, collisions, log):
    """ADR-0150 s10 (H1): on a raw connection with recursive_triggers OFF and foreign_keys ON, INSERT, INSERT OR REPLACE and
    REPLACE meeting a held identity or natural key are each refused, and every held row stays byte-identical."""

    db = sqlite3.connect(str(fx.store.path), isolation_level=None)
    db.execute("PRAGMA recursive_triggers = OFF")
    db.execute("PRAGMA foreign_keys = ON")
    if (db.execute("PRAGMA recursive_triggers").fetchone(), db.execute("PRAGMA foreign_keys").fetchone()) != ((0,), (1,)):
        fail("the replacement controls' connection is not recursive_triggers OFF and foreign_keys ON")
    held = db.execute(f"SELECT * FROM {table} ORDER BY identity").fetchall()
    noun = {"parent_bindings": "parent bindings", "annual_bases": "annual base records"}[table]
    for collision, values in collisions:
        for verb in ("INSERT OR REPLACE", "REPLACE", "INSERT"):
            refused(f"{verb} on {table} meeting a held {collision}", f"{noun} are append-only: one is already held",
                    lambda verb=verb, values=values: db.execute(
                        f"{verb} INTO {table} VALUES ({', '.join('?' * len(values))})", values), log, sqlite3.IntegrityError)
    if db.execute(f"SELECT * FROM {table} ORDER BY identity").fetchall() != held:
        fail(f"a refused replacement changed {table}")
    db.close()


def rowid_controls(fx, table, held_identity, fresh, log):
    """ADR-0150 s11 (H1 residual): no implicit rowid, under any alias, is a third conflict key. INSERT OR REPLACE and
    REPLACE naming the held row's rowid with a fresh identity and a fresh natural key are refused, the table has no rowid
    to read, and every held row stays byte-identical. Run on a raw connection, recursive_triggers OFF, foreign_keys ON."""

    db = sqlite3.connect(str(fx.store.path), isolation_level=None)
    db.execute("PRAGMA recursive_triggers = OFF")
    db.execute("PRAGMA foreign_keys = ON")
    if (db.execute("PRAGMA recursive_triggers").fetchone(), db.execute("PRAGMA foreign_keys").fetchone()) != ((0,), (1,)):
        fail("the rowid controls' connection is not recursive_triggers OFF and foreign_keys ON")
    columns = {"parent_bindings": "identity, entity_id, revision, chart_label, parent_profile, payload",
               "annual_bases": "identity, binding, completed_years, payload"}[table]
    held = db.execute(f"SELECT * FROM {table} ORDER BY identity").fetchall()
    for alias in ROWID_ALIASES:
        try:  # The held row's rowid where one exists (only under a defect); otherwise any number.
            number = db.execute(f"SELECT {alias} FROM {table} WHERE identity = ?", (held_identity,)).fetchone()[0]
        except sqlite3.OperationalError:
            number = 1
        for verb in ("INSERT OR REPLACE", "REPLACE"):
            refused(f"{verb} on {table} naming the held row's {alias} (a fresh identity and natural key)",
                    f"has no column named {alias}", lambda verb=verb, alias=alias, number=number: db.execute(
                        f"{verb} INTO {table} ({alias}, {columns}) VALUES (?, {', '.join('?' * len(fresh))})",
                        (number, *fresh)), log, sqlite3.OperationalError)
        refused(f"reading {alias} from {table}", f"no such column: {alias}",
                lambda alias=alias: db.execute(f"SELECT {alias} FROM {table}").fetchall(), log, sqlite3.OperationalError)
    if db.execute(f"SELECT * FROM {table} ORDER BY identity").fetchall() != held:
        fail(f"a refused rowid replacement changed {table}")
    db.close()


def schema_controls(log):
    """ADR-0150 s11, s12: a store opens only when every object in its file is exactly the current schema's inventory, or it
    is created in a file with no objects. An earlier rowid schema, an altered one, or an extra object is refused before
    anything in it is written: the file's bytes are unchanged."""

    current = list(varsha_store._SCHEMA)
    legacy_b089ee1 = "\n".join("CREATE " + part for part in ("\n" + LEGACY_ROWID_SCHEMA.strip()).split("\nCREATE ")[1:]
                               if "_no_replace" not in part)
    cases = (
        ("the rowid schema of b089ee1", [legacy_b089ee1]),
        ("the rowid schema of 72d2a44", [LEGACY_ROWID_SCHEMA]),
        ("the current schema with annual_bases as a rowid table",
         [statement.replace(") WITHOUT ROWID", ")") if "TABLE annual_bases" in statement else statement
          for statement in current]),
        ("the current schema without one trigger", [statement for statement in current if "bases_no_update" not in statement]),
        ("the current schema with an extra trigger",
         current + ["CREATE TRIGGER bases_extra AFTER INSERT ON annual_bases BEGIN SELECT 1; END"]),
        ("only one of the two tables", current[:1]),
        ("the current schema with an extra non-unique index", current + ["CREATE INDEX extra ON parent_bindings (revision)"]),
        ("the current schema and another table", current + ["CREATE TABLE notes (note TEXT)"]),
    )
    with tempfile.TemporaryDirectory(prefix="varsha_schema_") as folder:
        for number, (label, statements) in enumerate(cases):
            path = Path(folder) / f"old_{number}.sqlite"
            raw = sqlite3.connect(str(path), isolation_level=None)
            for statement in statements:
                raw.executescript(statement + ";")
            raw.execute("INSERT INTO parent_bindings VALUES (?, ?, 1, 'natal', 'parashari_lahiri', 'held')",
                        ("a" * 64, EntityId.from_number(UNUSED_NUMBER).value))
            raw.close()
            before = path.read_bytes()
            refused(f"a store with {label}", SCHEMA_REFUSAL, lambda path=path: VarshaphalStore(path), log)
            if path.read_bytes() != before:
                fail(f"opening a store with {label} changed its file")
        empty = Path(folder) / "empty.sqlite"
        empty.touch()
        with VarshaphalStore(empty):
            pass
        reader = sqlite3.connect(str(empty))
        created = set(reader.execute("SELECT type, name, tbl_name, sql FROM sqlite_master").fetchall())
        reader.close()
        automatic = {("index", f"sqlite_autoindex_{table}_2", table, None) for table in ("parent_bindings", "annual_bases")}
        if created != varsha_store._INVENTORY or len(created) != 10 or not automatic <= created:
            fail("an empty store is not created with exactly the current inventory (2 tables, 6 triggers, 2 automatic indexes)")
        with VarshaphalStore(empty):
            pass
    with Fixture() as fx:
        owner = fx.entities.persist(person(chart(FIRING, *AH_PLACE)))
        binding = bind(fx.store, fx.entities, owner, 1, "natal")
        base = issue(fx.store, fx.entities, binding.identity, R7_YEARS, VARSHAPHAL_TAJIKA)
        fx.store.close()
        fx.store = VarshaphalStore(fx.store.path)
        if bind(fx.store, fx.entities, owner, 1, "natal") != binding or \
                issue(fx.store, fx.entities, binding.identity, R7_YEARS, VARSHAPHAL_TAJIKA) != base:
            fail("a reopened current store does not rebind and reissue byte-identical")


def index_controls(log):
    """ADR-0150 s12 (CEO HOLD at a4e0863): an extra index on an actual P1 store, its records issued. The store is refused at
    open, with its file's bytes unchanged; once the index is dropped again, the same store opens and rebinds and reissues
    byte-identical, so the refusal changed nothing. An index added while a store is open is refused at its next write, on
    either table, before anything is written: a UNIQUE one the new row would meet, and a non-unique one it would not."""

    for label, table, statement in EXTRA_INDEXES:
        with Fixture() as fx:
            owner = fx.entities.persist(person(chart(FIRING, *AH_PLACE)))
            binding = bind(fx.store, fx.entities, owner, 1, "natal")
            base = issue(fx.store, fx.entities, binding.identity, R7_YEARS, VARSHAPHAL_TAJIKA)
            path = fx.store.path
            fx.store.close()
            raw = sqlite3.connect(str(path), isolation_level=None)
            raw.execute(statement)
            raw.close()
            before = path.read_bytes()
            refused(f"a P1 store given {label}", SCHEMA_REFUSAL, lambda path=path: VarshaphalStore(path).close(), log)
            if path.read_bytes() != before:
                fail(f"refusing a P1 store given {label} changed its file")
            raw = sqlite3.connect(str(path), isolation_level=None)
            raw.execute("DROP INDEX extra")
            raw.close()
            fx.store = VarshaphalStore(path)
            if bind(fx.store, fx.entities, owner, 1, "natal") != binding or \
                    issue(fx.store, fx.entities, binding.identity, R7_YEARS, VARSHAPHAL_TAJIKA) != base:
                fail(f"a P1 store refused for {label} does not, without it, rebind and reissue byte-identical")
    for label, table, statement in (EXTRA_INDEXES[0], EXTRA_INDEXES[3], EXTRA_INDEXES[4], EXTRA_INDEXES[7]):
        with Fixture() as fx:
            owner = fx.entities.persist(person(chart(FIRING, *AH_PLACE)))
            binding = bind(fx.store, fx.entities, owner, 1, "natal")
            issue(fx.store, fx.entities, binding.identity, R7_YEARS, VARSHAPHAL_TAJIKA)
            raw = sqlite3.connect(str(fx.store.path), isolation_level=None)
            raw.execute(statement)
            raw.close()
            before = fx.store.path.read_bytes()
            if table == "parent_bindings":
                other = fx.entities.persist(person(chart(SUBSTITUTE, *AH_PLACE)))
                write = lambda: bind(fx.store, fx.entities, other, 1, "natal")  # noqa: E731
            else:
                write = lambda: issue(fx.store, fx.entities, binding.identity, R7_YEARS + 1, VARSHAPHAL_TAJIKA)  # noqa: E731
            refused(f"writing to {table} in a P1 store given {label} after it opened", SCHEMA_REFUSAL, write, log)
            if fx.store.path.read_bytes() != before:
                fail(f"a write refused for {label} changed the store's file")


def gate_r1_parent_binding():
    log = []
    with Fixture() as fx:
        owner = fx.entities.persist(person(chart(FIRING, *AH_PLACE)))
        other = fx.entities.persist(person(chart(SUBSTITUTE, 51.5, -0.1, "minute", "uncertain")))
        binding = bind(fx.store, fx.entities, owner, 1, "natal")
        again = bind(fx.store, fx.entities, owner, 1, "natal")
        base = issue(fx.store, fx.entities, binding.identity, 30, VARSHAPHAL_TAJIKA)
        payload = fx.store._base_payload(base.identity)
        if again != binding or issue(fx.store, fx.entities, binding.identity, 30, VARSHAPHAL_TAJIKA) != base or \
                fx.store._base_payload(base.identity) != payload:
            fail("R1: the unchanged binding does not issue the base byte-identically on reissue")
        if record.PRECISION_HALF_WIDTH != {"second": 1.0, "minute": 60.0, "hour": 3600.0} or record.LATITUDE_LIMIT != 60.0:
            fail("R1: the precision table or the latitude limit is not ADR-0150 s3.2's")
        if (binding.half_width_seconds, binding.origin_certainty, binding.precision) != (1.0, "reported", "second"):
            fail("R1: the binding does not carry the chart's half-width and certainty")
        other_binding = bind(fx.store, fx.entities, other, 1, "natal")
        if (other_binding.half_width_seconds, other_binding.origin_certainty) != (60.0, "uncertain"):
            fail("R1: a minute chart's half-width or certainty is not carried")
        # Binding issuance.
        refused("an unknown entity", "no such H0 entity",
                lambda: bind(fx.store, fx.entities, EntityId.from_number(UNUSED_NUMBER), 1, "natal"), log)
        refused("an unknown revision", "has no revision 2", lambda: bind(fx.store, fx.entities, owner, 2, "natal"), log)
        refused("an unknown chart label", "is not one chart of", lambda: bind(fx.store, fx.entities, owner, 1, "annual"), log)
        derived = fx.entities.persist(person(chart(SUBSTITUTE), parent=ParentLink(owner, "natal", "synthetic derivation")))
        refused("an entity with a ParentLink", "derives from another entity",
                lambda: bind(fx.store, fx.entities, derived, 1, "natal"), log)
        for text in ("approximately", "Second", "day", "minutes", ""):
            if not text:
                continue
            vague = fx.entities.persist(person(chart(FIRING, precision=text)))
            refused(f"the precision text {text!r}", "has no declared half-width",
                    lambda vague=vague: bind(fx.store, fx.entities, vague, 1, "natal"), log)
        for when, why in (("2021-01-28T05:40:00.5", "fraction"), ("2021-01-28 05:40:00", "space"),
                          ("2021-01-28T05:40", "no seconds"), ("2021-1-28T05:40:00", "short month")):
            odd = fx.entities.persist(person(chart(when)))
            refused(f"an origin outside the whole-second domain ({why})", "not a whole-second",
                    lambda odd=odd: bind(fx.store, fx.entities, odd, 1, "natal"), log)
        for when, precision in (("2021-01-28T05:40:07", "minute"), ("2021-01-28T05:40:00", "hour"),
                                ("2021-01-28T05:00:09", "hour")):
            loose = fx.entities.persist(person(chart(when, precision=precision)))
            refused(f"a {precision} chart written at {when}", "not written at its stated precision",
                    lambda loose=loose: bind(fx.store, fx.entities, loose, 1, "natal"), log)
        twice = fx.entities.persist(person(chart("2021-11-07T01:30:00", 40.7, -74.0, zone="America/New_York")))
        refused("an ambiguous local time", "ambiguous", lambda: bind(fx.store, fx.entities, twice, 1, "natal"), log)
        never = fx.entities.persist(person(chart("2021-03-14T02:30:00", 40.7, -74.0, zone="America/New_York")))
        refused("a nonexistent local time", "birth input is refused", lambda: bind(fx.store, fx.entities, never, 1, "natal"),
                log)
        polar = fx.entities.persist(person(chart(FIRING, math.nextafter(record.LATITUDE_LIMIT, 90.0), 10.0)))
        refused("a latitude beyond 60 degrees", "outside the P1 domain", lambda: bind(fx.store, fx.entities, polar, 1, "natal"),
                log)
        edge = fx.entities.persist(person(chart(FIRING, -record.LATITUDE_LIMIT, 10.0)))
        if bind(fx.store, fx.entities, edge, 1, "natal").natal_latitude != -60.0:
            fail("R1: latitude -60 is inside the domain, inclusive")
        refused("an equal profile that is not the certified one", "certified VARSHAPHAL_TAJIKA",
                lambda: issue(fx.store, fx.entities, binding.identity, 30, dataclasses.replace(VARSHAPHAL_TAJIKA)), log)
        refused("a profile named by text", "certified VARSHAPHAL_TAJIKA",
                lambda: issue(fx.store, fx.entities, binding.identity, 30, "VARSHAPHAL_TAJIKA"), log)
        for years in (0, 120, True, 30.0, "30"):
            year_refused_first(fx, binding, years, log)
        refused("a second binding with another half-width (by API)", "one binding per H0 reference",
                lambda: put(fx.store, forge(binding, half_width_seconds=3600.0)), log)
        refused("a second binding with another identity (by API)", "one binding per H0 reference",
                lambda: put(fx.store, forge(binding, binding_version="VARSHAPHAL_PARENT_BINDING_V0")), log)
        # H1 (ADR-0150 s10): replacement by raw SQL, of a binding with a base and of a fresh one without.
        fresh = bind(fx.store, fx.entities, other, 1, "natal")
        held = {name: fx.store._binding_payload(name.identity) for name in (binding, fresh)}
        collisions = []
        for name, kind in ((fresh, "fresh binding"), (binding, "binding with a base")):
            forged, forged_payload = forge(name, half_width_seconds=3600.0)
            key = (name.entity, name.revision, name.chart_label, name.parent_profile)
            collisions += [(f"natural key ({kind}; a coherent forgery)", (forged.identity, *key, forged_payload)),
                           (f"identity ({kind}; another payload)", (name.identity, *key, forged_payload)),
                           (f"identity only ({kind}; another chart label, so another natural key)",
                            (name.identity, name.entity, name.revision, "identity-probe", name.parent_profile,
                             forged_payload))]
        replacement_controls(fx, "parent_bindings", collisions, log)
        probe, probe_payload = forge(fresh, chart_label="rowid-probe")
        rowid_controls(fx, "parent_bindings", fresh.identity, (probe.identity, fresh.entity, fresh.revision, "rowid-probe",
                                                               fresh.parent_profile, probe_payload), log)
        if any(fx.store._binding_payload(name.identity) != text for name, text in held.items()) or \
                bind(fx.store, fx.entities, owner, 1, "natal") != binding or \
                bind(fx.store, fx.entities, other, 1, "natal") != fresh or \
                issue(fx.store, fx.entities, binding.identity, 30, VARSHAPHAL_TAJIKA) != base or \
                fx.store._base_payload(base.identity) != payload or \
                lineage(fx.store, fx.entities, base.identity).binding != binding.identity:
            fail("R1: after the refused replacements, a held binding no longer reads, rebinds or reissues byte-identical")
        newcomer = fx.entities.persist(person(chart(SUBSTITUTE, *AH_PLACE)))
        if bind(fx.store, fx.entities, newcomer, 1, "natal").entity != newcomer.value:
            fail("R1: a new valid H0 reference is not bound after the refused replacements")
        with Fixture() as guarded:
            owner_g = guarded.entities.persist(person(chart(FIRING, *AH_PLACE)))
            held_g = bind(guarded.store, guarded.entities, owner_g, 1, "natal")
            forged, forged_payload = forge(held_g, half_width_seconds=3600.0)
            key = (held_g.entity, held_g.revision, held_g.chart_label, held_g.parent_profile)
            raw = sqlite3.connect(str(guarded.store.path), isolation_level=None)
            raw.execute("DROP TRIGGER bindings_no_replace")
            refused("a second binding by raw SQL against the UNIQUE constraint (insert guard dropped)",
                    "UNIQUE constraint failed", lambda: raw.execute(
                        "INSERT INTO parent_bindings VALUES (?, ?, ?, ?, ?, ?)", (forged.identity, *key, forged_payload)),
                    log, sqlite3.IntegrityError)
            refused("a binding by raw SQL against the primary key (insert guard dropped)", "UNIQUE constraint failed",
                    lambda: raw.execute("INSERT INTO parent_bindings VALUES (?, ?, ?, ?, ?, ?)",
                                        (held_g.identity, held_g.entity, 2, held_g.chart_label, held_g.parent_profile,
                                         forged_payload)), log, sqlite3.IntegrityError)
            raw.close()
        refused("a payload that does not hash to its identity", "does not hash to its identity",
                lambda: fx.store._put_binding("0" * 64, owner.value, 1, "natal", "parashari_lahiri", "x"), log)
        # Annual issuance.
        refused("an unknown binding identifier", "no such binding",
                lambda: issue(fx.store, fx.entities, "0" * 64, 30, VARSHAPHAL_TAJIKA), log)
        refused("a binding identifier that is not an identity", "must be a record identity",
                lambda: issue(fx.store, fx.entities, binding.identity.upper(), 30, VARSHAPHAL_TAJIKA), log)
        refused("a store that is not a VarshaphalStore", "VarshaphalStore",
                lambda: issue(object(), fx.entities, binding.identity, 30, VARSHAPHAL_TAJIKA), log)
        refused("entities that are not an H0 EntityStore", "H0 EntityStore",
                lambda: issue(fx.store, object(), binding.identity, 30, VARSHAPHAL_TAJIKA), log)
    with Fixture() as fx:
        owner = fx.entities.persist(person(chart(FIRING, *AH_PLACE)))
        other = fx.entities.persist(person(chart(SUBSTITUTE, 51.5, -0.1, "minute", "uncertain")))
        true_binding, _payload = record._derive_binding(fx.entities, owner, 1, "natal")
        other_binding, _payload = record._derive_binding(fx.entities, other, 1, "natal")
        for label, changes, field in (
                ("a stored half-width below the table's", {"half_width_seconds": 0.5}, "half_width_seconds"),
                ("a stored certainty upgraded", {"origin_certainty": "documented"}, "origin_certainty"),
                ("a coherent binding for another entity's parent", {"parent_identity": other_binding.parent_identity},
                 "parent_identity"),
                ("another entity's binding presented with this entity's chart", {
                    name: getattr(other_binding, name) for name in ("local_datetime", "natal_julian_day", "natal_latitude",
                                                                    "natal_longitude", "parent_identity")},
                 "local_datetime"),
                ("a binding naming another parent profile", {"parent_profile": "kp_krishnamurti"}, "parent_profile")):
            with Fixture() as forged_fx:
                forged_fx.entities.persist(person(chart(FIRING, *AH_PLACE)))
                forged = put(forged_fx.store, forge(true_binding, **changes))
                refused(label, f"differs from its H0 record in: {field}" if field != "local_datetime" else
                        "differs from its H0 record in: local_datetime, natal_julian_day, natal_latitude",
                        lambda forged_fx=forged_fx, forged=forged: issue(forged_fx.store, forged_fx.entities, forged.identity,
                                                                         30, VARSHAPHAL_TAJIKA), log)
        # A binding row, a base row and an H0 revision row altered in test stores with their triggers dropped.
        binding = bind(fx.store, fx.entities, owner, 1, "natal")
        base = issue(fx.store, fx.entities, binding.identity, 30, VARSHAPHAL_TAJIKA)
        db = drop_triggers(fx.store.path, ("bindings", "bases"))
        db.execute("UPDATE parent_bindings SET payload = replace(payload, '\"reported\"', '\"documented\"')")
        db.execute("UPDATE annual_bases SET payload = replace(payload, 'VARSHA_RECORD_V1', 'VARSHA_RECORD_V2')")
        db.close()
        refused("a binding row altered in its store", "does not hash to its identity",
                lambda: issue(fx.store, fx.entities, binding.identity, 30, VARSHAPHAL_TAJIKA), log)
        refused("a base row altered in its store", "does not hash to its identity",
                lambda: lineage(fx.store, fx.entities, base.identity), log)
    with Fixture() as fx:
        owner = fx.entities.persist(person(chart(FIRING, *AH_PLACE)))
        binding = bind(fx.store, fx.entities, owner, 1, "natal")
        db = drop_triggers(fx.entities.path, ("revisions",))
        db.execute("UPDATE entity_revisions SET payload = replace(payload, ?, ?)", (FIRING, SUBSTITUTE))
        db.close()
        refused("a bound H0 revision row altered (the recomputed parent differs)",
                "differs from its H0 record in: local_datetime, natal_julian_day, parent_identity",
                lambda: issue(fx.store, fx.entities, binding.identity, 30, VARSHAPHAL_TAJIKA), log)
    with Fixture() as fx, Fixture() as elsewhere:
        owner = fx.entities.persist(person(chart(FIRING, *AH_PLACE)))
        binding = bind(fx.store, fx.entities, owner, 1, "natal")
        elsewhere.entities.persist(person(chart(SUBSTITUTE, *AH_PLACE)))
        put(elsewhere.store, (binding, fx.store._binding_payload(binding.identity)))
        refused("a binding read against another H0 store's entity of the same number",
                "differs from its H0 record in: local_datetime, natal_julian_day, parent_identity",
                lambda: issue(elsewhere.store, elsewhere.entities, binding.identity, 30, VARSHAPHAL_TAJIKA), log)
    # The public signature takes no parent, place, half-width or certainty.
    signatures = {name: tuple(inspect.signature(getattr(record, name)).parameters) for name in PUBLIC_FUNCTIONS}
    if signatures != PUBLIC_FUNCTIONS or any(name in SUBSTITUTABLE for names in signatures.values() for name in names):
        fail(f"R1: the public signatures are not ADR-0150 s3.1's: {signatures}")
    for keyword in ("parent", "half_width_seconds", "origin_certainty", "latitude"):
        refused(f"issue() called with {keyword}=", "unexpected keyword", lambda keyword=keyword: issue(
            None, None, "0" * 64, 30, VARSHAPHAL_TAJIKA, **{keyword: 1}), log, TypeError)
    # Correction: after H0 revision 2, the revision-1 binding still verifies; revision 2 needs its own binding.
    with Fixture() as fx:
        owner = fx.entities.persist(person(chart(FIRING, *AH_PLACE)))
        first = bind(fx.store, fx.entities, owner, 1, "natal")
        base = issue(fx.store, fx.entities, first.identity, 30, VARSHAPHAL_TAJIKA)
        fx.entities.append_revision(owner, person(chart(SUBSTITUTE, *AH_PLACE)), "synthetic correction")
        if issue(fx.store, fx.entities, first.identity, 30, VARSHAPHAL_TAJIKA) != base:
            fail("R1: after a correction, the revision-1 binding no longer issues its base")
        second = bind(fx.store, fx.entities, owner, 2, "natal")
        if second.identity == first.identity or second.revision != 2 or second.parent_identity == first.parent_identity:
            fail("R1: the revision-2 binding is not a distinct binding of the corrected chart")
    return {"positive_control": "issued, reissued byte-identical", "refusals": len(log), "refused": log,
            "public_signatures": {name: list(names) for name, names in signatures.items()}}


# ---------------------------------------------------------------------------------------------------------- R2 to R5


def swetest_ascendant(binary, julian_day, latitude, longitude):
    out = subprocess.run([str(binary), f"-edir{ROOT}", f"-bj{julian_day:.10f}", "-ut", "-p0", "-eswe", "-sid1",
                          f"-house{longitude!r},{latitude!r},P", "-fPl", "-g,", "-head"],
                         capture_output=True, text=True, check=True).stdout
    for line in out.splitlines():
        parts = [part.strip() for part in line.split(",")]
        if len(parts) >= 2 and parts[0] == "Ascendant":
            return float(parts[1])
    fail("R2: swetest printed no ascendant")


def holdout_bases(results):
    found = []
    with Fixture() as fx:
        for item in results:
            _owner, binding, base = issued(fx, item)
            found.append((item, binding, base))
    return found


def gate_r2_varsha_lagna(results):
    bases = holdout_bases(results)
    largest_swetest, largest_return, compared_signs = 0.0, 0.0, 0
    with tempfile.TemporaryDirectory(prefix="swetest_") as folder:
        binary = Path(folder) / "swetest"
        shutil.copy2(ROOT / "swetest", binary)
        binary.chmod(binary.stat().st_mode | stat.S_IXUSR)
        for item, binding, base in bases:
            snapshot = astronomy_snapshot(base.return_julian_day, binding.natal_latitude, binding.natal_longitude,
                                          PARASHARI_LAHIRI)
            if base.varsha_lagna.hex() != snapshot.houses.ascendant.hex():
                fail(f"R2: case {item['index']}: the Varsha Lagna is not the Tier-0 snapshot's ascendant bit for bit")
            outside = swetest_ascendant(binary, base.return_julian_day, binding.natal_latitude, binding.natal_longitude)
            largest_swetest = max(largest_swetest, abs(independent.finder.wrap(outside - base.varsha_lagna)) * 3600.0)
            largest_return = max(largest_return, abs(base.return_julian_day - item["return"]),
                                 abs(base.next_return_julian_day - item["next_return"]))
            if item["central_margin"]["varsha_lagna"] > CENTRAL_MARGIN:
                compared_signs += 1
                if dict(base.at_recorded_birth)["varsha_lagna"] != item["central"]["varsha_lagna"] or \
                        int(base.varsha_lagna // 30.0) != item["central"]["varsha_lagna"]:
                    fail(f"R2: case {item['index']}: the Varsha Lagna's sign differs from the validator's")
    if largest_swetest > SWETEST_BOUND_ARCSEC or largest_return > FINDER_BOUND_DAYS:
        fail(f"R2: swetest {largest_swetest} arcsec, returns {largest_return} day")
    return {"cases": len(bases), "bit_identical_to_snapshot": len(bases), "swetest_bound_arcsec": SWETEST_BOUND_ARCSEC,
            "swetest_worst_arcsec": round(largest_swetest, 4), "return_bound_days": FINDER_BOUND_DAYS,
            "return_worst_days": largest_return, "signs_compared": compared_signs}


def gate_r3_muntha(results):
    bases = holdout_bases(results)
    pairs = 0
    for natal_sign in range(12):
        for years in range(1, 120):
            expected = (natal_sign + years) % 12
            if record._muntha(natal_sign, years) != expected:
                fail(f"R3: the Muntha rule differs at sign {natal_sign}, year {years}")
            pairs += 1
    compared = 0
    for item, _binding, base in bases:
        if item["central_margin"]["muntha"] > CENTRAL_MARGIN:
            compared += 1
            if dict(base.at_recorded_birth)["muntha"] != item["central"]["muntha"]:
                fail(f"R3: case {item['index']}: the central Muntha differs from the validator's")
        if base.varsha_number != base.completed_years + 1 or base.completed_years != item["years"]:
            fail(f"R3: case {item['index']}: the year is not the one asked for")
    return {"rule_pairs": pairs, "holdout_compared": compared}


def gate_r4_day_night(results, built):
    bases = holdout_bases(results)
    compared = 0
    for item, _binding, base in bases:
        if item["central_margin"]["day_night"] > CENTRAL_MARGIN:
            compared += 1
            if dict(base.at_recorded_birth)["day_night"] != item["central"]["day_night"]:
                fail(f"R4: case {item['index']}: day or night differs from the validator's DN1")
    item, base = built["ii"]
    if state_of(base, "day_night").state != "UNSTABLE" or state_of(base, "sign.Sun").state != "STABLE" or \
            not matches_scan(state_of(base, "day_night"), item):
        fail("R4: constructed case (ii): day or night is not UNSTABLE with the Sun's sign STABLE")
    return {"holdout_compared": compared, "constructed_ii": {"day_night": list(state_of(base, "day_night").values),
                                                              "sun_sign": list(state_of(base, "sign.Sun").values)}}


def birth_returning(item, target):
    """The validator's birth instant whose return is `target`: the return advances with the birth almost one to one."""

    t = item["birth"] + (target - item["return"])
    for _step in range(8):
        t -= independent.finder.independent_return(t, item["years"], near=target) - target
    return t


def joint_check(item, base):
    """Each joint cell's ten values are the validator's at its middle, and no two cells overlap: one birth, one cell."""

    ordered = sorted(base.cells, key=lambda cell: cell.start)
    if any(first.end > second.start for first, second in zip(ordered, ordered[1:])):
        return False
    for cell in base.cells:
        middle = (cell.start + cell.end) / 2.0
        values, _rising, _longitudes = independent.annual(middle, item["latitude"], item["longitude"])
        values["muntha"] = (independent.sign(independent.ascendant(birth_returning(item, middle), item["latitude"],
                                                                     item["longitude"])) + item["years"]) % 12
        if dict(cell.values) != values:
            return False
    return True


def ends_only(evaluate, quantities, start, end):
    """Weakened: categories read at the two ends only."""

    middle = start + (end - start) / 2.0
    first, last = evaluate(start)[0], evaluate(end)[0]
    return (("cell", start, middle, {q: record._category(q, first[q]) for q in quantities}),
            ("cell", middle, end, {q: record._category(q, last[q]) for q in quantities})), {}


def without_horizon(julian_day, latitude, longitude):
    """Weakened: day or night read from the Sun alone, with no horizon surface."""

    values, speeds = real_annual_values(julian_day, latitude, longitude)
    return dict(values, delta=values["Sun"]), speeds


def without_enclosure(parent, completed_years, half_width_seconds, origin_certainty):
    """Weakened: the return interval without the kernel's outward enclosure."""

    found = real_solar_return(parent, completed_years, half_width_seconds, origin_certainty)
    low, high = found.return_interval
    return dataclasses.replace(found, return_interval=(low + TAU, high - TAU))


real_annual_values = record._annual_values
real_solar_return = record.solar_return


def gate_r5_stability(results, built):
    bases = holdout_bases(results)
    counts = {"STABLE": 0, "UNSTABLE": 0, "UNKNOWN": 0}
    for item, _binding, base in bases:
        for state in base.states:
            counts[state.state] += 1
            if not matches_scan(state, item):
                fail(f"R5(a): case {item['index']}: {state.output} {state.state} {state.values}, scan "
                     f"{scanned(item, state.output)}")
    if counts["UNKNOWN"] != 0 or counts["UNSTABLE"] < MIN_UNSTABLE or counts["STABLE"] < MIN_STABLE:
        fail(f"R5(a): holdout states {counts}")
    item, base = built["i-a"]
    if (state_of(base, "muntha").state, state_of(base, "varsha_lagna").state) != ("UNSTABLE", "STABLE") or \
            not all(matches_scan(state_of(base, output), item) for output in ("muntha", "varsha_lagna")):
        fail("R5(b): constructed (i): the Muntha UNSTABLE with the Varsha Lagna STABLE is not shown")
    item, base = built["i-b"]
    if (state_of(base, "muntha").state, state_of(base, "varsha_lagna").state) != ("STABLE", "UNSTABLE") or \
            not all(matches_scan(state_of(base, output), item) for output in ("muntha", "varsha_lagna")):
        fail("R5(b): constructed (i): the Varsha Lagna UNSTABLE with the Muntha STABLE is not shown")
    # (c) membership.
    base = bases[0][2]
    (a_n, b_n), (a_next, b_next) = base.return_interval, base.next_return_interval
    expected = [((a_n + b_n) / 2.0, "boundary_start"), (a_n, "boundary_start"), (b_n, "boundary_start"),
                ((a_next + b_next) / 2.0, "boundary_end"), (a_next, "boundary_end"), (b_next, "boundary_end"),
                (math.nextafter(a_n, -math.inf), "before"), (math.nextafter(b_n, math.inf), "in_year"),
                (math.nextafter(a_next, -math.inf), "in_year"), (math.nextafter(b_next, math.inf), "after"),
                (base.return_julian_day, "boundary_start"), (base.next_return_julian_day, "boundary_end")]
    for instant, where in expected:
        if membership(base, instant) != where:
            fail(f"R5(c): membership({instant}) is not {where}")
    log = []
    for value in (2451545, float("nan"), float("inf"), "2451545.0"):
        refused(f"membership of {value!r}", "finite float", lambda value=value: membership(base, value), log)
    refused("membership of a non-base", "from an AnnualBase", lambda: membership(object(), 2451545.0), log)
    # (d) three signs.
    item, base = built["iv"]
    lagna = state_of(base, "varsha_lagna")
    if lagna.state != "UNSTABLE" or len(lagna.values) < 3 or not matches_scan(lagna, item):
        fail("R5(d): constructed (iv): the Varsha Lagna is not UNSTABLE through three or more signs, as scanned")
    # (e) joint cells against the validator.
    cells = 0
    for item, base in [(item, base) for item, _binding, base in bases] + [built[name] for name in ("i-a", "i-b", "ii", "iv")]:
        if not base.cells or not joint_check(item, base):
            fail(f"R5(e): case {item['index']}: a joint cell's values differ from the validator's at its middle")
        cells += len(base.cells)
    # (f) a lowered rate bound, and a budget of one.
    item = built["iv"][0]
    lowered = {}
    for quantity, value, outputs in (("Moon", 1.0, ("sign.Moon",)),
                                     ("ascendant", 100.0, ("muntha", "varsha_lagna", "day_night"))):
        with swap("RATE_BOUNDS", dict(record.RATE_BOUNDS, **{quantity: value})), Fixture() as fx:
            base = issued(fx, item)[2]
        if any(state_of(base, output).state != "UNKNOWN" for output in outputs):
            fail(f"R5(f): a lowered {quantity} bound gives a state other than UNKNOWN")
        lowered[quantity] = [state_of(base, output).reason for output in outputs]
    with swap("MAX_EVALUATIONS", 1), Fixture() as fx:
        base = issued(fx, item)[2]
    if any(state.state != "UNKNOWN" for state in base.states) or base.cells:
        fail("R5(f): a budget of one evaluation gives a state other than UNKNOWN")
    # (g) weakened checks, each admitting a wrong state this gate catches.
    weakened = {}
    item = built["iv"][0]
    with swap("_partition", ends_only), Fixture() as fx:
        state = state_of(issued(fx, item)[2], "varsha_lagna")
    if matches_scan(state, item):
        fail("R5(g): ends only was not caught")
    weakened["ends_only"] = f"varsha_lagna {list(state.values)} against the scan's {scanned(item, 'varsha_lagna')}"
    item = built["ii"][0]
    with swap("_annual_values", without_horizon), Fixture() as fx:
        state = state_of(issued(fx, item)[2], "day_night")
    if matches_scan(state, item):
        fail("R5(g): no horizon surface was not caught")
    weakened["no_horizon_surface"] = f"day_night {state.state} {list(state.values)} against the scan's " \
                                     f"{scanned(item, 'day_night')}"
    item = built["iv"][0]
    with swap("RATE_BOUNDS", dict(record.RATE_BOUNDS, ascendant=100.0)), swap("_wrap", lambda delta: 0.0), Fixture() as fx:
        state = state_of(issued(fx, item)[2], "varsha_lagna")
    if state.state == "UNKNOWN":
        fail("R5(g): with the property check removed, a lowered bound still gives UNKNOWN; the control shows nothing")
    synthetic = record._partition(lambda x: ({"Moon": (15.0 + 360.0 * x) % 360.0}, {"Moon": 360.0}), ("Moon",), 0.0, 1.0)
    with swap("_wrap", lambda delta: 0.0):
        unchecked = record._partition(lambda x: ({"Moon": (15.0 + 360.0 * x) % 360.0}, {}), ("Moon",), 0.0, 1.0)
    if "Moon" not in synthetic[1] or unchecked[1] or [segment[0] for segment in unchecked[0]] != ["cell"]:
        fail("R5(g): the property check is not what refuses a quantity lapping its sign between two samples")
    weakened["no_property_check"] = (f"a lowered ascendant bound gives varsha_lagna {state.state} (R5(f) requires "
                                     f"UNKNOWN); a Moon lapping all twelve signs in one day is proved to stay in one")
    item = built["enclosure"][0]
    with Fixture() as fx:
        honest = state_of(issued(fx, item)[2], "varsha_lagna")
    with swap("solar_return", without_enclosure), Fixture() as fx:
        state = state_of(issued(fx, item)[2], "varsha_lagna")
    reachable = {item["before"]} | set(item["sets"]["varsha_lagna"])
    if honest.state != "UNKNOWN" or set(honest.possible) != reachable or list(honest.values) != item["sets"]["varsha_lagna"]:
        fail(f"R5(g): the enclosure case is not UNKNOWN with the tolerance-reachable sign possible: {honest}")
    if state.state == "UNKNOWN" or set(state.possible) == reachable:
        fail("R5(g): outward enclosure removed was not caught")
    weakened["outward_enclosure_removed"] = (f"varsha_lagna {state.state} {list(state.values)}, a sign reachable within "
                                             f"the kernel's tolerance ({item['before']}) dropped; with the enclosure it is "
                                             f"UNKNOWN, possible {list(honest.possible)}")
    return {"holdout_states": counts, "minimum_unstable": MIN_UNSTABLE, "minimum_stable": MIN_STABLE,
            "constructed": {name: {"local": built[name][0]["local"], "latitude": built[name][0]["latitude"],
                                   "longitude": built[name][0]["longitude"], "precision": built[name][0]["precision"],
                                   "years": built[name][0]["years"],
                                   "states": {state.output: [state.state, list(state.values)]
                                              for state in built[name][1].states}}
                            for name in ("i-a", "i-b", "ii", "iv", "enclosure")},
            "membership_cases": len(expected), "membership_refusals": len(log), "joint_cells_checked": cells,
            "lowered_bounds": lowered, "budget_one": "every output UNKNOWN, no cell", "weakened_checks": weakened}


# --------------------------------------------------------------------------------------------------------------- R6


def gate_r6_immutability(results):
    log = []
    item, binding, base = holdout_bases(results[:1])[0]
    for value in (binding, base, base.states[0], VARSHAPHAL_TAJIKA):
        field = dataclasses.fields(value)[0].name
        refused(f"assigning {type(value).__name__}.{field}", "cannot assign",
                lambda value=value, field=field: setattr(value, field, None), log, dataclasses.FrozenInstanceError)
    if base.cells:
        refused("assigning Cell.start", "cannot assign", lambda: setattr(base.cells[0], "start", 0.0), log,
                dataclasses.FrozenInstanceError)
    with Fixture() as fx:
        owner, binding, base = issued(fx, item)
        payload = fx.store._base_payload(base.identity)
        node = json.loads(payload)
        if node[0] != "AnnualBase" or tuple(sorted(node[1])) != tuple(sorted(BASE_FIELDS)) or \
                any("component" in name for name in node[1]):
            fail(f"R6: the base payload's fields are not exactly s3.3's: {sorted(node[1])}")
        refused("a reissue under a lowered bound (a differing recomputation)", "differs from the stored one", lambda: _lowered(
            fx, binding), log)
        if fx.store._base_payload(base.identity) != payload or issue(fx.store, fx.entities, binding.identity, item["years"],
                                                                     VARSHAPHAL_TAJIKA) != base:
            fail("R6: a refused recomputation changed the stored base")
        # H1 (ADR-0150 s10): replacement of the held base by raw SQL, by its natural key and by its identity.
        altered = payload.replace("VARSHA_RECORD_V1", "VARSHA_RECORD_V2")
        another_year = item["years"] + 1 if item["years"] < record.MAX_COMPLETED_YEARS else item["years"] - 1
        replacement_controls(fx, "annual_bases", (
            ("natural key (binding, year; a coherent other payload)",
             (varsha_store._digest(altered), binding.identity, item["years"], altered)),
            ("identity (another year and payload)", (base.identity, binding.identity, another_year, altered))), log)
        probe = altered.replace("VARSHA_RECORD_V2", "VARSHA_RECORD_ROWID_PROBE")
        rowid_controls(fx, "annual_bases", base.identity,
                       (varsha_store._digest(probe), binding.identity, another_year, probe), log)
        if fx.store._base_payload(base.identity) != payload or \
                lineage(fx.store, fx.entities, base.identity).binding != binding.identity or \
                issue(fx.store, fx.entities, binding.identity, item["years"], VARSHAPHAL_TAJIKA) != base:
            fail("R6: after the refused replacements, the held base no longer reads or reissues byte-identical")
        later = issue(fx.store, fx.entities, binding.identity, another_year, VARSHAPHAL_TAJIKA)
        if later.completed_years != another_year or lineage(fx.store, fx.entities, later.identity).base != later.identity:
            fail("R6: a new valid year is not issued after the refused replacements")
        with Fixture() as guarded:
            _owner, held_binding, held_base = issued(guarded, item)
            raw = sqlite3.connect(str(guarded.store.path), isolation_level=None)
            raw.execute("DROP TRIGGER bases_no_replace")
            text = guarded.store._base_payload(held_base.identity).replace("VARSHA_RECORD_V1", "VARSHA_RECORD_V2")
            refused("a second base by raw SQL against the UNIQUE constraint (insert guard dropped)",
                    "UNIQUE constraint failed", lambda: raw.execute("INSERT INTO annual_bases VALUES (?, ?, ?, ?)", (
                        varsha_store._digest(text), held_binding.identity, item["years"], text)),
                    log, sqlite3.IntegrityError)
            refused("a base by raw SQL against the primary key (insert guard dropped)", "UNIQUE constraint failed",
                    lambda: raw.execute("INSERT INTO annual_bases VALUES (?, ?, ?, ?)", (
                        held_base.identity, held_binding.identity, another_year, text)), log, sqlite3.IntegrityError)
            raw.close()
        db = sqlite3.connect(str(fx.store.path), isolation_level=None)
        for table, label in (("parent_bindings", "parent bindings"), ("annual_bases", "annual base records")):
            refused(f"UPDATE on {table}", f"{label} are append-only",
                    lambda table=table: db.execute(f"UPDATE {table} SET payload = 'x'"), log, sqlite3.IntegrityError)
            refused(f"DELETE on {table}", f"{label} are append-only",
                    lambda table=table: db.execute(f"DELETE FROM {table}"), log, sqlite3.IntegrityError)
        if db.execute("SELECT COUNT(*) FROM annual_bases").fetchone()[0] != 2:
            fail("R6: a reissue added a row (the held base and the one new year only)")
        db.close()
        if superseded(fx.store, fx.entities, base.identity):
            fail("R6: a base is superseded before any correction")
        fx.entities.append_revision(owner, person(chart(local_of(item["birth"] + 1.0, 1.0), item["latitude"],
                                                        item["longitude"])), "synthetic correction")
        if not superseded(fx.store, fx.entities, base.identity) or lineage(fx.store, fx.entities, base.identity).revision != 1 \
                or issue(fx.store, fx.entities, binding.identity, item["years"], VARSHAPHAL_TAJIKA) != base:
            fail("R6: after a new H0 revision, the base is not superseded, or no longer verifies")
    schema_controls(log)
    index_controls(log)
    return {"frozen_assignments_refused": sum(1 for label in log if label.startswith("assigning")),
            "trigger_refusals": sum(1 for label in log if label.split()[0] in ("UPDATE", "DELETE")),
            "replacement_refusals": sum(1 for label in log if " meeting a held " in label),
            "constraint_refusals_insert_guard_dropped": sum(1 for label in log if "(insert guard dropped)" in label),
            "rowid_refusals": sum(1 for label in log if "naming the held row's" in label or label.startswith("reading ")),
            "schema_refusals": sum(1 for label in log if label.startswith("a store with")),
            "index_refusals_at_open": sum(1 for label in log if label.startswith("a P1 store given")),
            "index_refusals_at_write": sum(1 for label in log if label.startswith("writing to ")),
            "base_fields": len(BASE_FIELDS), "refused": log,
            "superseded": "set by H0 revision 2; the revision-1 base still verifies and reissues byte-identical"}


def _lowered(fx, binding):
    with swap("RATE_BOUNDS", dict(record.RATE_BOUNDS, Moon=1.0)):
        return issue(fx.store, fx.entities, binding.identity, bases_years(fx, binding), VARSHAPHAL_TAJIKA)


def bases_years(fx, binding):
    return fx.store._db.execute("SELECT completed_years FROM annual_bases WHERE binding = ?",
                                (binding.identity,)).fetchone()[0]


# --------------------------------------------------------------------------------------------------------------- R7


def adapter(found, cut, polarity, system=FIXTURE_SYSTEM):
    """Verification-only (ADR-0150 s3.7): an AnnualLineage as a SupportUnit. Never in engine/, never persisted."""

    keys = set(found.output_keys) | ({f"origin:entity:{found.entity}"} if cut is independence.Cut.CHART else set())
    name = f"annual:{found.base}"
    return independence.SupportUnit(unit=name, members=(name,), system=system, origin=f"entity:{found.entity}",
                                    polarity=polarity, dependencies=frozenset(keys))


def admit(unit, store, entities, cut, natal_system):
    """The harness: an annual unit is admitted only as the resolver's own output; C3's system label and C4's withheld
    dependencies are the only variations, and both can only lower a count."""

    if type(unit) is not independence.SupportUnit or not unit.unit.startswith("annual:"):
        raise VarshaRecordError("an annual unit is named annual:<base identity>")
    resolved = adapter(lineage(store, entities, unit.unit[len("annual:"):]), cut, unit.polarity)
    if (unit.unit, unit.members, unit.origin) != (resolved.unit, resolved.members, resolved.origin) or \
            (unit.dependencies is not None and unit.dependencies != resolved.dependencies):
        raise VarshaRecordError("the unit differs from the resolver's output for its base")
    if unit.system not in (FIXTURE_SYSTEM, natal_system):
        raise VarshaRecordError("the unit's system is neither the fixture label nor the natal system")
    return unit


def figures(units, cut):
    found = independence.compute(units, cut)
    classes = {name: count for name, count in found.pair_classes if count}
    return found.separation, found.independence, tuple(sorted(classes)), len(found.unavailable)


def gate_r7_path_reduction():
    log = []
    with tempfile.TemporaryDirectory(prefix="varsha_r7_") as folder:
        path = Path(folder)
        evidence = EvidenceStore(path / "evidence.sqlite", natal_verifier=natal.verify_natal_item)
        store = VarshaphalStore(path / "varshaphal.sqlite")
        try:
            rule = RuleId.from_number(1)
            evidence.register_rule(rule_registry.for_evidence(rule, 1, "base").rule_version(rule, 1, "base"))
            entities = evidence.entities
            ent_a = entities.persist(person(chart(FIRING, *AH_PLACE)))
            ent_b = entities.persist(person(chart(SUBSTITUTE, *AH_PLACE)))
            at = ChartReference(1, "natal")
            kernel = natal.kernel_chart(natal.entity_chart(evidence, ent_a, at))
            fired = [item for item in interpretation.apply_rule(kernel, rule, 1).records if item.fired]
            evd = natal.project(evidence, fired[0], kernel, ent_a, at)
            bnd_a, bnd_b = bind(store, entities, ent_a, 1, "natal"), bind(store, entities, ent_b, 1, "natal")
            var_a = issue(store, entities, bnd_a.identity, R7_YEARS, VARSHAPHAL_TAJIKA)
            var_b = issue(store, entities, bnd_b.identity, R7_YEARS, VARSHAPHAL_TAJIKA)
            found_a, found_b = lineage(store, entities, var_a.identity), lineage(store, entities, var_b.identity)
            # The adapter's keys and lineage are complete and equal to lineage()'s.
            for found, base, binding, owner in ((found_a, var_a, bnd_a, ent_a), (found_b, var_b, bnd_b, ent_b)):
                if (found.base, found.binding, found.entity, found.revision, found.chart_label) != \
                        (base.identity, binding.identity, owner.value, 1, "natal") or \
                        found.output_keys != tuple(f"varsha:{base.identity}:{name}" for name in OUTPUTS + ("validity",)):
                    fail("R7: the lineage is not the base's, its binding's and its H0 chart's, with every output key")
            cases, causes = {}, {}
            for cut in independence.Cut:
                natal_unit = convergence_dependencies.support_units(evidence, [evd], cut)[0]
                if natal_unit.origin != f"entity:{ent_a.value}" or natal_unit.dependencies is None:
                    fail("R7: EVD-1 is not a factor-complete natal unit on ENT-A")
                polarity = natal_unit.polarity
                unit_a, unit_b = adapter(found_a, cut, polarity), adapter(found_b, cut, polarity)
                same_system = dataclasses.replace(unit_b, system=natal_unit.system)
                withheld = dataclasses.replace(unit_b, dependencies=None)
                for name, unit in (("C1", unit_a), ("C2", unit_b), ("C3", same_system), ("C4", withheld)):
                    admitted = admit(unit, store, entities, cut, natal_unit.system)
                    cases[f"{name}_{cut.value}"] = figures([natal_unit, admitted], cut)
                if cut is independence.Cut.FACTOR:
                    if unit_a.origin != natal_unit.origin or not unit_a.dependencies.isdisjoint(natal_unit.dependencies):
                        fail("R7: C1 at the factor cut is not the same origin with disjoint sets")
                else:
                    if unit_a.dependencies & natal_unit.dependencies != {f"origin:entity:{ent_a.value}"}:
                        fail("R7: C1 at the chart cut does not share exactly origin:entity:ENT-A")
                if unit_b.system == natal_unit.system or unit_b.origin == natal_unit.origin or \
                        not unit_b.dependencies.isdisjoint(natal_unit.dependencies):
                    fail("R7: C2 is not different systems, different origins and disjoint sets")
                causes[cut.value] = {"natal_keys": len(natal_unit.dependencies), "annual_keys": len(unit_a.dependencies)}
                # L-d and L-e, at this cut.
                refused(f"L-d: a hand-built unit with no base record ({cut.value})", "no such base record", lambda: admit(
                    independence.SupportUnit(unit="annual:" + "a" * 64, members=("annual:" + "a" * 64,),
                                             system=FIXTURE_SYSTEM, origin=f"entity:{ent_a.value}", polarity=polarity,
                                             dependencies=frozenset({"varsha:x"})), store, entities, cut,
                    natal_unit.system), log)
                refused(f"L-d: a hand-built unit naming VAR-A with other keys ({cut.value})", "differs from the resolver's",
                        lambda: admit(dataclasses.replace(unit_a, dependencies=frozenset({"varsha:x"})), store, entities,
                                      cut, natal_unit.system), log)
                refused(f"L-e: resolver(VAR-A) relabelled entity:ENT-Z ({cut.value})", "differs from the resolver's",
                        lambda: admit(dataclasses.replace(unit_a, origin=f"entity:{EntityId.from_number(UNUSED_NUMBER).value}"),
                                      store, entities, cut, natal_unit.system), log)
                refused(f"a unit under a third system label ({cut.value})", "neither the fixture label",
                        lambda: admit(dataclasses.replace(unit_b, system="kp"), store, entities, cut, natal_unit.system),
                        log)
            expected = {"C1_factor": (2, 1, ("unknown",), 0), "C1_chart": (1, 1, ("shared",), 0),
                        "C2_factor": (2, 2, ("independent",), 0), "C2_chart": (2, 2, ("independent",), 0),
                        "C3_factor": (2, 1, ("unknown",), 0), "C3_chart": (2, 1, ("unknown",), 0),
                        "C4_factor": (1, 1, ("unknown",), 1), "C4_chart": (1, 1, ("unknown",), 1)}
            if cases != expected:
                fail(f"R7: the figures are not DP-045 s11.4's: {cases}")
            # L-a: a base whose binding is missing from the binding store.
            lost = VarshaphalStore(path / "lost.sqlite")
            try:
                db = sqlite3.connect(str(lost.path), isolation_level=None)
                db.execute("INSERT INTO annual_bases (identity, binding, completed_years, payload) VALUES (?, ?, ?, ?)",
                           (var_a.identity, bnd_a.identity, R7_YEARS, store._base_payload(var_a.identity)))
                db.close()
                refused("L-a: a base record whose binding is missing", "no such binding",
                        lambda: lineage(lost, entities, var_a.identity), log)
            finally:
                lost.close()
            # L-b, L-c, L-f: forged bindings in separate stores, each with VAR-A's own base payload re-pointed at them.
            derived = entities.persist(person(chart(SUBSTITUTE), parent=ParentLink(ent_a, "natal", "synthetic derivation")))
            for label, changes, message in (
                    ("L-b: BND-A carrying ENT-B's parent identity", {"parent_identity": bnd_b.parent_identity},
                     "differs from its H0 record in: parent_identity"),
                    ("L-c: a binding naming a chart ENT-A does not have", {"chart_label": "annual"}, "is not one chart of"),
                    ("L-c: a binding naming a revision that does not exist", {"revision": 2}, "has no revision 2"),
                    ("L-f: a binding to a subject with a ParentLink", {"entity": derived.value},
                     "derives from another entity")):
                forged_store = VarshaphalStore(path / f"forged_{len(log)}.sqlite")
                try:
                    forged = put(forged_store, forge(bnd_a, **changes))
                    values = record._unseal(record.AnnualBase, var_a.identity, store._base_payload(var_a.identity))
                    moved, moved_payload = record._seal(record.AnnualBase, {
                        **{field.name: getattr(values, field.name) for field in dataclasses.fields(values)
                           if field.name != "identity"},
                        "binding": forged.identity, "entity": forged.entity, "revision": forged.revision,
                        "chart_label": forged.chart_label, "parent_identity": forged.parent_identity})
                    forged_store._put_base(moved.identity, forged.identity, R7_YEARS, moved_payload)
                    refused(label, message, lambda forged_store=forged_store, moved=moved: admit(
                        adapter(dataclasses.replace(found_a, base=moved.identity), independence.Cut.CHART, "positive"),
                        forged_store, entities, independence.Cut.CHART, "parashari"), log)
                finally:
                    forged_store.close()
            # A base re-pointed at another entity's checked binding, its own lineage fields left as they were.
            repointed_store = VarshaphalStore(path / "repointed.sqlite")
            try:
                put(repointed_store, (bnd_b, store._binding_payload(bnd_b.identity)))
                values = record._unseal(record.AnnualBase, var_a.identity, store._base_payload(var_a.identity))
                moved, moved_payload = record._seal(record.AnnualBase, {
                    **{field.name: getattr(values, field.name) for field in dataclasses.fields(values)
                       if field.name != "identity"}, "binding": bnd_b.identity})
                repointed_store._put_base(moved.identity, bnd_b.identity, R7_YEARS, moved_payload)
                refused("a base re-pointed at another entity's binding", "lineage differs from its binding's",
                        lambda: lineage(repointed_store, entities, moved.identity), log)
            finally:
                repointed_store.close()
            items = sqlite3.connect(str(path / "evidence.sqlite")).execute("SELECT COUNT(*) FROM evidence_items").fetchone()[0]
            if items != 1:
                fail(f"R7: the evidence store holds {items} items; only EVD-1 was the fixture's")
        finally:
            store.close()
            evidence.close()
    return {"figures": {name: {"separation": value[0], "independence": value[1], "pair_classes": list(value[2]),
                               "unavailable": value[3]} for name, value in cases.items()},
            "causes": causes, "lineage_controls_refused": log, "evidence_items": items,
            "adapter": "verification-only, in this certifier; nothing it makes is persisted"}


# --------------------------------------------------------------------------------------------------------------- R8


def imported(path):
    """Every module a file imports, by its syntax tree; a relative import is named <relative>."""

    found = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8-sig"))):
        if isinstance(node, ast.Import):
            found += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            found.append(node.module if node.level == 0 else "<relative>")
    return found


def enforce_imports(root):
    """R8's import rule over root's engine/varshaphal (ADR-0150 s3.1, with ADR-0158 s5.7's per-file allowance): the modules
    imported, or exit 3. One function, called by the gate on ROOT and by P5's controls NC19 and NC20 on planted trees."""

    imports = set()
    for path in sorted((root / "engine" / "varshaphal").glob("*.py")):
        for name in imported(path):
            imports.add(name)
            if name.split(".")[0] in sys.stdlib_module_names or name == "__future__":
                continue
            allowed_here = ALLOWED_IMPORTS + FILE_ALLOWED_IMPORTS.get(path.name, ())
            if not any(name == allowed or name.startswith(allowed + ".") for allowed in allowed_here):
                fail(f"R8: {path.name} imports {name}, outside ADR-0150 s3.1's rule")
    return imports


def gate_r8_non_invasiveness():
    for path, (_prior, current) in ADR_0153_REPINS.items():
        if FROZEN_BLOBS[path] != current:
            fail(f"R8: {path}'s pin disagrees with its ADR-0153 re-pin")
    for path, blob in FROZEN_BLOBS.items():
        data = (ROOT / path).read_bytes().replace(b"\r\n", b"\n")
        if support._git_blob_id(data) != blob:
            fail(f"R8: {path} differs from its pin (main 9ab7a52 lineage; ADR-0152 re-pins)")
    for folder in ("engine/evidence", "engine/convergence"):
        present = {path.relative_to(ROOT).as_posix() for path in (ROOT / folder).rglob("*")
                   if path.is_file() and "__pycache__" not in path.parts}
        if present != {path for path in FROZEN_BLOBS if path.startswith(folder + "/")}:
            fail(f"R8: {folder} holds a file main 9ab7a52 does not: {sorted(present - set(FROZEN_BLOBS))}")
    imports = enforce_imports(ROOT)
    for path in sorted((ROOT / "engine").rglob("*.py")):
        if "varshaphal" in path.parts or "tests" in path.parts:
            continue
        if any(name.startswith("engine.varshaphal") for name in imported(path)):
            fail(f"R8: {path.relative_to(ROOT).as_posix()} reaches VARSHAPHAL; nothing outside it may")
    public = set()
    for module in (record, varsha_store):
        for name, value in vars(module).items():
            if not name.startswith("_") and (inspect.isclass(value) or inspect.isfunction(value)) and \
                    value.__module__.startswith("engine.varshaphal"):
                public.add(name)
    if public != PUBLIC_CLASSES | set(PUBLIC_FUNCTIONS):
        fail(f"R8: the public API is not s3.1's: {sorted(public ^ (PUBLIC_CLASSES | set(PUBLIC_FUNCTIONS)))}")
    if type(VARSHAPHAL_TAJIKA) is not record.VarshaphalProfile or dataclasses.astuple(VARSHAPHAL_TAJIKA) != (
            "VARSHAPHAL_TAJIKA", "P1", "parashari_lahiri", "birthplace", "sign", "DN1", "M1", 1, 119, 60.0):
        fail("R8: the profile is not D2 to D6 as ratified")
    result = subprocess.run([sys.executable, str(ROOT / "validate_solar_return_holdout.py")], capture_output=True, text=True)
    if result.returncode != 0 or "ALL INDEPENDENT SOLAR RETURN CASES PASSED" not in result.stdout:
        fail("R8: the SOLAR_RETURN_V1 validator does not pass")
    return {"files_identical_to_main": len(FROZEN_BLOBS), "imports": sorted(imports),
            "public_api": sorted(public), "solar_return_validator": "PASS",
            "regression": "every certifier, validator and pytest: the CI run and the local regression record (ADR-0150 s9)"}


# ------------------------------------------------------------------------------------------------------------- main


def main():
    tee = support.start_transcript()
    preconditions = support.preflight()
    swe.set_ephe_path(str(ROOT))
    results = references()
    built = {}
    for name, item in constructed().items():
        with Fixture() as fx:
            built[name] = (item, issued(fx, item)[2])
    report = {
        "schema": "varsha_record_v1_certification",
        "adr": "ADR-0150",
        "date": str(date.today()),
        "scope": ("VARSHA_RECORD_V1 (engine/varshaphal/): for a root natal chart held in H0 with a whole-second local time, "
                  "a stated precision and a latitude within 60 degrees, an append-only ParentBinding, then for 1 to 119 "
                  "completed years an append-only annual base record: SOLAR_RETURN_V1's SR(n) and SR(n + 1) with their "
                  "intervals, the seven planets' signs and the Varsha Lagna at SR(n) at the birthplace, day or night (DN1) "
                  "and the Muntha (M1), each proved STABLE or UNSTABLE across the birth-time interval, or UNKNOWN, with "
                  "joint cells; its lineage, validity membership and supersession."),
        "holdout_seed": independent.SEED,
        "gates": {
            "R1_parent_binding": gate_r1_parent_binding(),
            "R2_varsha_lagna": gate_r2_varsha_lagna(results),
            "R3_muntha": gate_r3_muntha(results),
            "R4_day_night": gate_r4_day_night(results, built),
            "R5_stability": gate_r5_stability(results, built),
            "R6_immutability": gate_r6_immutability(results),
            "R7_path_reduction": gate_r7_path_reduction(),
            "R8_non_invasiveness": gate_r8_non_invasiveness(),
        },
        "explicit_non_claims": [
            "certified support, not a production analytical input: no ratified entry serves it (ADR-0150 s8)",
            "not a reading: no interpretation, prediction or confidence; no house, lord, aspect, saham or period",
            "DN1 is an ACE convention, not source-certified",
            "the precision table states record precision, not the empirical accuracy of a clock or a record",
            "identities are integrity against held records: a coherent forgery is not detected as forgery, and no issuer is "
            "authenticated",
            "R7 is a structural count on a verification fixture: no annual evidence is admitted, no cross-domain convergence "
            "is performed, and no statistical independence is claimed; C2's I = 2 follows from deliberately distinct "
            "fixture systems, origins and dependencies",
            "joint combinations are sound, not claimed complete",
            "rate bounds are verified over a dense scan, not proved analytically for every instant; a run-time violation "
            "gives UNKNOWN",
            "Q8 s9's exit is not met; P2 to P6 are not authorized",
            "synthetic births only; no real record",
        ],
        "environment": {"python": sys.version.split()[0]},
        "preconditions": preconditions,
        "result": "PASS",
    }
    out = support.emit(report, "VARSHA_RECORD_V1_certification.json", "varsha_record", tee)
    gates = report["gates"]
    print("=" * 60)
    print("VARSHA_RECORD_V1 CERTIFICATION")
    print("=" * 60)
    print(f"R1 parent binding  : {gates['R1_parent_binding']['refusals']} refusals; positive control PASS")
    print(f"R2 Varsha Lagna    : {gates['R2_varsha_lagna']['cases']} bit-identical; swetest worst "
          f"{gates['R2_varsha_lagna']['swetest_worst_arcsec']} arcsec")
    print(f"R3 Muntha          : {gates['R3_muntha']['rule_pairs']} rule pairs; "
          f"{gates['R3_muntha']['holdout_compared']} holdout compared")
    print(f"R4 day or night    : {gates['R4_day_night']['holdout_compared']} holdout compared; case (ii) PASS")
    print(f"R5 stability       : {gates['R5_stability']['holdout_states']}; "
          f"{gates['R5_stability']['joint_cells_checked']} joint cells; "
          f"{len(gates['R5_stability']['weakened_checks'])} weakened checks caught")
    print(f"R6 immutability    : {len(gates['R6_immutability']['refused'])} refusals")
    print(f"R7 path reduction  : C1 to C4 as DP-045 s11.4; "
          f"{len(gates['R7_path_reduction']['lineage_controls_refused'])} lineage controls refused")
    print(f"R8 non-invasiveness: {gates['R8_non_invasiveness']['files_identical_to_main']} files identical")
    print("archived           :", out.relative_to(ROOT).as_posix())
    print("RESULT             : PASS")


if __name__ == "__main__":
    main()
