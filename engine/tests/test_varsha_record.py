"""VARSHA_RECORD_V1 (ADR-0150). Synthetic births only. The certifier (scripts/certify_varsha_record.py) holds the holdout and
the constructed cases; these tests pin the contract of each public function and the proof's own refusals."""

import dataclasses
import inspect
import json
import math
import sqlite3

import pytest

from engine.evidence.entity import (
    ChartCandidate, DataClass, EntityKind, OriginCertainty, OriginMoment, ParentLink, Person, RecordProvenance, Shape)
from engine.evidence.identifiers import EntityId
from engine.evidence.store import EntityStore
from engine.varshaphal import record
from engine.varshaphal import store as record_store
from engine.varshaphal.record import VARSHAPHAL_TAJIKA, bind, issue, lineage, membership, superseded
from engine.varshaphal.store import VarshaphalStore, VarshaRecordError

PROVENANCE = RecordProvenance(source="synthetic test fixture", method="constructed", schema_version="h1-v2")
WHEN = "2021-01-28T05:40:00"


def chart(when=WHEN, latitude=13.0827, longitude=80.2707, precision="second", certainty="reported", zone="UTC"):
    return ChartCandidate(label="natal", origin=OriginMoment(local_datetime=when, timezone=zone,
                                                          timezone_source="synthetic fixture", latitude=latitude,
                                                          longitude=longitude, precision=precision),
                          origin_certainty=OriginCertainty(certainty), provenance=PROVENANCE)


def person(*charts, parent=None):
    return Person(kind=EntityKind.PERSON, shape=Shape.ORIGIN if parent is None else Shape.DERIVED, charts=charts,
                  applicable_domains=("synthetic",), applicable_systems=("parashari",), provenance=PROVENANCE,
                  data_class=DataClass.SYNTHETIC, parent=parent)


@pytest.fixture
def stores(tmp_path):
    entities, store = EntityStore(tmp_path / "h0.sqlite"), VarshaphalStore(tmp_path / "varshaphal.sqlite")
    yield entities, store
    store.close()
    entities.close()


@pytest.fixture
def issued(stores):
    entities, store = stores
    owner = entities.persist(person(chart()))
    binding = bind(store, entities, owner, 1, "natal")
    return entities, store, owner, binding, issue(store, entities, binding.identity, 30, VARSHAPHAL_TAJIKA)


def test_the_binding_carries_the_chart_reference_half_width_and_certainty(stores):
    entities, store = stores
    owner = entities.persist(person(chart(precision="minute", certainty="uncertain")))
    binding = bind(store, entities, owner, 1, "natal")
    assert (binding.entity, binding.revision, binding.chart_label, binding.parent_profile) == \
        (owner.value, 1, "natal", "parashari_lahiri")
    assert (binding.half_width_seconds, binding.origin_certainty, binding.precision) == (60.0, "uncertain", "minute")
    assert bind(store, entities, owner, 1, "natal") == binding


def test_issue_and_byte_identical_reissue(issued):
    entities, store, _owner, binding, base = issued
    payload = store._base_payload(base.identity)
    assert issue(store, entities, binding.identity, 30, VARSHAPHAL_TAJIKA) == base
    assert store._base_payload(base.identity) == payload
    assert (base.completed_years, base.varsha_number, base.record_version) == (30, 31, "VARSHA_RECORD_V1")
    assert base.return_interval[0] <= base.return_julian_day <= base.return_interval[1]
    assert base.next_return_julian_day - base.return_julian_day == pytest.approx(365.2564, abs=0.01)


def test_the_base_payload_has_exactly_the_frozen_fields(issued):
    _entities, store, _owner, _binding, base = issued
    node = json.loads(store._base_payload(base.identity))
    assert node[0] == "AnnualBase"
    assert set(node[1]) == {field.name for field in dataclasses.fields(record.AnnualBase)} - {"identity"}
    assert not any("component" in name for name in node[1])


def test_second_precision_states_are_all_stable(issued):
    base = issued[4]
    assert [state.output for state in base.states] == list(record.OUTPUTS)
    assert all(state.state == "STABLE" and len(state.values) == 1 for state in base.states)
    assert len(base.cells) == 1 and dict(base.cells[0].values) == {state.output: state.values[0] for state in base.states}


@pytest.mark.parametrize("when, precision, message", [
    ("2021-01-28T05:40:00.5", "second", "not a whole-second"),
    ("2021-01-28T05:40", "second", "not a whole-second"),
    ("2021-01-28T05:40:00", "approximately", "has no declared half-width"),
    ("2021-01-28T05:40:07", "minute", "not written at its stated precision"),
    ("2021-01-28T05:30:00", "hour", "not written at its stated precision"),
])
def test_binding_refuses_unsupported_origin_text(stores, when, precision, message):
    entities, store = stores
    owner = entities.persist(person(chart(when, precision=precision)))
    with pytest.raises(VarshaRecordError, match=message):
        bind(store, entities, owner, 1, "natal")


def test_binding_refuses_ambiguous_and_nonexistent_local_times(stores):
    entities, store = stores
    twice = entities.persist(person(chart("2021-11-07T01:30:00", 40.7, -74.0, zone="America/New_York")))
    never = entities.persist(person(chart("2021-03-14T02:30:00", 40.7, -74.0, zone="America/New_York")))
    with pytest.raises(VarshaRecordError, match="ambiguous"):
        bind(store, entities, twice, 1, "natal")
    with pytest.raises(VarshaRecordError, match="birth input is refused"):
        bind(store, entities, never, 1, "natal")


def test_binding_refuses_unknown_references_derived_subjects_and_high_latitudes(stores):
    entities, store = stores
    owner = entities.persist(person(chart()))
    derived = entities.persist(person(chart(), parent=ParentLink(owner, "natal", "synthetic derivation")))
    polar = entities.persist(person(chart(latitude=60.01)))
    for call, message in ((lambda: bind(store, entities, EntityId("ENT-00009999"), 1, "natal"), "no such H0 entity"),
                          (lambda: bind(store, entities, owner, 2, "natal"), "has no revision 2"),
                          (lambda: bind(store, entities, owner, 1, "annual"), "is not one chart of"),
                          (lambda: bind(store, entities, derived, 1, "natal"), "derives from another entity"),
                          (lambda: bind(store, entities, polar, 1, "natal"), "outside the P1 domain")):
        with pytest.raises(VarshaRecordError, match=message):
            call()


def test_issue_refuses_other_profiles_years_and_identifiers(issued):
    entities, store, _owner, binding, _base = issued
    with pytest.raises(VarshaRecordError, match="certified VARSHAPHAL_TAJIKA"):
        issue(store, entities, binding.identity, 30, dataclasses.replace(VARSHAPHAL_TAJIKA))
    with pytest.raises(VarshaRecordError, match="no such binding"):
        issue(store, entities, "f" * 64, 30, VARSHAPHAL_TAJIKA)
    with pytest.raises(VarshaRecordError, match="record identity"):
        issue(store, entities, binding.identity[:-1], 30, VARSHAPHAL_TAJIKA)


@pytest.mark.parametrize("years", [0, 120, -1, True, False, 30.0, "30", None])
def test_the_year_guard_refuses_before_any_downstream_call(issued, monkeypatch, years):
    """ADR-0150 s10 (M18): the module's own guard refuses, not a later stage and not a TypeError."""

    entities, store, _owner, binding, _base = issued
    reached = []

    class Reached(Exception):
        pass

    def tripwire(name):
        def called(*_args, **_kwargs):
            reached.append(name)
            raise Reached(name)
        return called

    for name in ("_load_binding", "natal_parent", "solar_return"):
        monkeypatch.setattr(record, name, tripwire(name))
    try:
        issue(store, entities, binding.identity, years, VARSHAPHAL_TAJIKA)
        outcome = None
    except Exception as error:  # noqa: BLE001 - every other outcome is the contract failure asserted below
        outcome = error
    assert reached == [] and type(outcome) is VarshaRecordError and outcome.__cause__ is None and \
        str(outcome) == "completed_years must be an integer from 1 to 119", (reached, repr(outcome))


def test_no_parent_place_half_width_or_certainty_is_accepted_at_request_time():
    assert tuple(inspect.signature(issue).parameters) == ("store", "entities", "binding", "completed_years", "profile")
    assert tuple(inspect.signature(bind).parameters) == ("store", "entities", "entity", "revision", "chart_label")


def test_one_binding_per_reference_and_profile(issued):
    entities, store, _owner, binding, _base = issued
    values = {field.name: getattr(binding, field.name) for field in dataclasses.fields(binding) if field.name != "identity"}
    forged, payload = record._seal(record.ParentBinding, dict(values, half_width_seconds=3600.0))
    with pytest.raises(VarshaRecordError, match="one binding per H0 reference"):
        store._put_binding(forged.identity, forged.entity, forged.revision, forged.chart_label, forged.parent_profile, payload)
    raw = sqlite3.connect(str(store.path))
    row = (forged.identity, forged.entity, forged.revision, forged.chart_label, forged.parent_profile, payload)
    with pytest.raises(sqlite3.IntegrityError, match="append-only: one is already held"):
        raw.execute("INSERT INTO parent_bindings VALUES (?, ?, ?, ?, ?, ?)", row)
    raw.execute("DROP TRIGGER bindings_no_replace")
    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
        raw.execute("INSERT INTO parent_bindings VALUES (?, ?, ?, ?, ?, ?)", row)
    raw.close()


def _statement(name):
    return next(statement for statement in record_store._SCHEMA if statement.split()[2] == name)


def _raw(store):
    raw = sqlite3.connect(str(store.path), isolation_level=None)
    raw.execute("PRAGMA recursive_triggers = OFF")
    raw.execute("PRAGMA foreign_keys = ON")
    assert (raw.execute("PRAGMA recursive_triggers").fetchone(), raw.execute("PRAGMA foreign_keys").fetchone()) == ((0,), (1,))
    return raw


@pytest.mark.parametrize("verb", ["INSERT", "INSERT OR REPLACE", "REPLACE"])
def test_no_binding_is_replaced_by_raw_sql(issued, verb):
    """ADR-0150 s10 (H1): by identity or by H0 reference, with and without a dependent base."""

    entities, store, owner, binding, base = issued
    fresh = bind(store, entities, entities.persist(person(chart("2021-01-29T05:40:00"))), 1, "natal")
    raw = _raw(store)
    held = raw.execute("SELECT * FROM parent_bindings ORDER BY identity").fetchall()
    for name in (binding, fresh):
        values = {field.name: getattr(name, field.name) for field in dataclasses.fields(name) if field.name != "identity"}
        forged, payload = record._seal(record.ParentBinding, dict(values, half_width_seconds=3600.0))
        key = (name.entity, name.revision, name.chart_label, name.parent_profile)
        other_key = (name.entity, name.revision, "identity-probe", name.parent_profile)
        for row in ((forged.identity, *key), (name.identity, *key), (name.identity, *other_key)):
            with pytest.raises(sqlite3.IntegrityError, match="parent bindings are append-only: one is already held"):
                raw.execute(f"{verb} INTO parent_bindings VALUES (?, ?, ?, ?, ?, ?)", (*row, payload))
    assert raw.execute("SELECT * FROM parent_bindings ORDER BY identity").fetchall() == held
    raw.close()
    assert bind(store, entities, owner, 1, "natal") == binding
    assert issue(store, entities, binding.identity, 30, VARSHAPHAL_TAJIKA) == base
    newcomer = entities.persist(person(chart("2021-01-30T05:40:00")))
    assert bind(store, entities, newcomer, 1, "natal").entity == newcomer.value


@pytest.mark.parametrize("verb", ["INSERT", "INSERT OR REPLACE", "REPLACE"])
def test_no_base_is_replaced_by_raw_sql(issued, verb):
    """ADR-0150 s10 (H1): by identity or by (binding, year)."""

    entities, store, _owner, binding, base = issued
    payload = store._base_payload(base.identity)
    altered = payload.replace("VARSHA_RECORD_V1", "VARSHA_RECORD_V2")
    raw = _raw(store)
    for values in ((record_store._digest(altered), binding.identity, 30, altered), (base.identity, binding.identity, 31, altered)):
        with pytest.raises(sqlite3.IntegrityError, match="annual base records are append-only: one is already held"):
            raw.execute(f"{verb} INTO annual_bases VALUES (?, ?, ?, ?)", values)
    assert raw.execute("SELECT identity, payload FROM annual_bases").fetchall() == [(base.identity, payload)]
    raw.execute("DROP TRIGGER bases_no_replace")
    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
        raw.execute("INSERT INTO annual_bases VALUES (?, ?, ?, ?)", (record_store._digest(altered), binding.identity, 30, altered))
    raw.execute(_statement("bases_no_replace"))  # the exact schema again, so the store writes (ADR-0150 s12)
    raw.close()
    assert store._base_payload(base.identity) == payload and lineage(store, entities, base.identity).base == base.identity
    assert issue(store, entities, binding.identity, 30, VARSHAPHAL_TAJIKA) == base
    assert issue(store, entities, binding.identity, 31, VARSHAPHAL_TAJIKA).completed_years == 31


@pytest.mark.parametrize("verb", ["INSERT OR REPLACE", "REPLACE"])
@pytest.mark.parametrize("alias", ["rowid", "oid", "_rowid_"])
def test_no_record_is_replaced_through_an_implicit_rowid(issued, verb, alias):
    """ADR-0150 s11 (H1 residual): both tables are WITHOUT ROWID, so no rowid alias is a third conflict key."""

    entities, store, _owner, binding, base = issued
    fresh = bind(store, entities, entities.persist(person(chart("2021-01-29T05:40:00"))), 1, "natal")
    raw = _raw(store)
    held = {table: raw.execute(f"SELECT * FROM {table} ORDER BY identity").fetchall()
            for table in ("parent_bindings", "annual_bases")}
    attempts = (("parent_bindings", "identity, entity_id, revision, chart_label, parent_profile, payload",
                 ("b" * 64, fresh.entity, fresh.revision, "rowid-probe", fresh.parent_profile, "x")),
                ("annual_bases", "identity, binding, completed_years, payload", ("c" * 64, binding.identity, 31, "x")))
    for table, columns, values in attempts:
        with pytest.raises(sqlite3.OperationalError, match=f"no such column: {alias}"):
            raw.execute(f"SELECT {alias} FROM {table}")
        with pytest.raises(sqlite3.OperationalError, match=f"has no column named {alias}"):
            raw.execute(f"{verb} INTO {table} ({alias}, {columns}) VALUES (1, {', '.join('?' * len(values))})", values)
        assert raw.execute(f"SELECT * FROM {table} ORDER BY identity").fetchall() == held[table]
    raw.close()
    assert issue(store, entities, binding.identity, 30, VARSHAPHAL_TAJIKA) == base
    assert bind(store, entities, entities.persist(person(chart("2021-01-30T05:40:00"))), 1, "natal").revision == 1


_ROWID_TABLES = (
    "CREATE TABLE parent_bindings (identity TEXT PRIMARY KEY CHECK (length(identity) = 64), entity_id TEXT NOT NULL, "
    "revision INTEGER NOT NULL CHECK (revision >= 1), chart_label TEXT NOT NULL, parent_profile TEXT NOT NULL, "
    "payload TEXT NOT NULL, UNIQUE (entity_id, revision, chart_label, parent_profile));"
    "CREATE TABLE annual_bases (identity TEXT PRIMARY KEY CHECK (length(identity) = 64), binding TEXT NOT NULL REFERENCES "
    "parent_bindings (identity), completed_years INTEGER NOT NULL, payload TEXT NOT NULL, UNIQUE (binding, completed_years));")


@pytest.mark.parametrize("schema", [_ROWID_TABLES, ";".join(record_store._SCHEMA[:2]) + ";",
                                    ";".join(record_store._SCHEMA[:-1]) + ";",
                                    ";".join(record_store._SCHEMA) + ";CREATE TABLE notes (note TEXT);"])
def test_a_store_with_another_schema_is_refused_unchanged(tmp_path, schema):
    """ADR-0150 s11, s12: an earlier rowid store, one missing triggers, or one holding another object, is refused before
    anything is written."""

    path = tmp_path / "old.sqlite"
    raw = sqlite3.connect(str(path), isolation_level=None)
    raw.executescript(schema)
    raw.execute("INSERT INTO parent_bindings VALUES (?, 'held', 1, 'natal', 'parashari_lahiri', 'held')", ("a" * 64,))
    raw.close()
    before = path.read_bytes()
    with pytest.raises(VarshaRecordError, match="does not hold exactly the ace-varshaphal-store-v2 schema"):
        VarshaphalStore(path)
    assert path.read_bytes() == before


def test_an_empty_file_gets_the_schema_and_a_store_reopens(issued, tmp_path):
    entities, store, owner, binding, base = issued
    empty = tmp_path / "empty.sqlite"
    empty.touch()
    VarshaphalStore(empty).close()
    reader = sqlite3.connect(str(empty))
    created = set(reader.execute("SELECT type, name, tbl_name, sql FROM sqlite_master").fetchall())
    reader.close()
    assert created == record_store._INVENTORY and len(created) == 10
    assert {("index", "sqlite_autoindex_parent_bindings_2", "parent_bindings", None),
            ("index", "sqlite_autoindex_annual_bases_2", "annual_bases", None)} <= created
    with VarshaphalStore(store.path) as again:
        assert bind(again, entities, owner, 1, "natal") == binding
        assert issue(again, entities, binding.identity, 30, VARSHAPHAL_TAJIKA) == base


_EXTRA_INDEXES = ["CREATE UNIQUE INDEX extra ON parent_bindings (revision)",
                  "CREATE UNIQUE INDEX extra ON annual_bases (binding)",
                  "CREATE UNIQUE INDEX extra ON parent_bindings (parent_profile) WHERE revision >= 1",
                  "CREATE UNIQUE INDEX extra ON annual_bases (length(identity))",
                  "CREATE INDEX extra ON annual_bases (completed_years)"]


@pytest.mark.parametrize("statement", _EXTRA_INDEXES)
def test_a_store_given_an_extra_index_is_refused_unchanged(issued, statement):
    """ADR-0150 s12: an extra index on an issued store (a UNIQUE one is a further conflict key for REPLACE) is refused at
    open with the file unchanged; without the index, the same store opens and reissues byte-identical."""

    entities, store, owner, binding, base = issued
    store.close()
    raw = sqlite3.connect(str(store.path), isolation_level=None)
    raw.execute(statement)
    raw.close()
    before = store.path.read_bytes()
    with pytest.raises(VarshaRecordError, match="does not hold exactly the ace-varshaphal-store-v2 schema"):
        VarshaphalStore(store.path)
    assert store.path.read_bytes() == before
    raw = sqlite3.connect(str(store.path), isolation_level=None)
    raw.execute("DROP INDEX extra")
    raw.close()
    with VarshaphalStore(store.path) as again:
        assert bind(again, entities, owner, 1, "natal") == binding
        assert issue(again, entities, binding.identity, 30, VARSHAPHAL_TAJIKA) == base


@pytest.mark.parametrize("table, statement", [("parent_bindings", _EXTRA_INDEXES[0]),
                                              ("parent_bindings", "CREATE INDEX extra ON parent_bindings (chart_label)"),
                                              ("annual_bases", _EXTRA_INDEXES[1]), ("annual_bases", _EXTRA_INDEXES[4])])
def test_an_index_added_after_open_is_refused_at_the_next_write(issued, table, statement):
    """ADR-0150 s12: the inventory is checked again inside every write's transaction, whether or not the new row would
    meet the extra index."""

    entities, store, _owner, binding, _base = issued
    raw = sqlite3.connect(str(store.path), isolation_level=None)
    raw.execute(statement)
    raw.close()
    before = store.path.read_bytes()
    with pytest.raises(VarshaRecordError, match="does not hold exactly the ace-varshaphal-store-v2 schema"):
        if table == "parent_bindings":
            bind(store, entities, entities.persist(person(chart("2021-01-29T05:40:00"))), 1, "natal")
        else:
            issue(store, entities, binding.identity, 31, VARSHAPHAL_TAJIKA)
    assert store.path.read_bytes() == before


@pytest.mark.parametrize("changes, field", [({"half_width_seconds": 0.5}, "half_width_seconds"),
                                             ({"origin_certainty": "documented"}, "origin_certainty"),
                                             ({"parent_identity": "0" * 64}, "parent_identity")])
def test_a_coherent_binding_that_differs_from_h0_is_refused(stores, tmp_path, changes, field):
    entities, _store = stores
    owner = entities.persist(person(chart()))
    true, _payload = record._derive_binding(entities, owner, 1, "natal")
    values = {name.name: getattr(true, name.name) for name in dataclasses.fields(true) if name.name != "identity"}
    forged, payload = record._seal(record.ParentBinding, dict(values, **changes))
    with VarshaphalStore(tmp_path / "forged.sqlite") as other:
        other._put_binding(forged.identity, forged.entity, forged.revision, forged.chart_label, forged.parent_profile, payload)
        with pytest.raises(VarshaRecordError, match=f"differs from its H0 record in: {field}"):
            issue(other, entities, forged.identity, 30, VARSHAPHAL_TAJIKA)


def test_triggers_refuse_update_and_delete(issued):
    store = issued[1]
    raw = sqlite3.connect(str(store.path))
    for statement in ("UPDATE parent_bindings SET payload = 'x'", "DELETE FROM parent_bindings",
                      "UPDATE annual_bases SET payload = 'x'", "DELETE FROM annual_bases"):
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            raw.execute(statement)
    raw.close()


def test_an_altered_row_does_not_read(issued):
    entities, store, _owner, binding, base = issued
    raw = sqlite3.connect(str(store.path), isolation_level=None)
    raw.execute("DROP TRIGGER bases_no_update")
    raw.execute("UPDATE annual_bases SET payload = replace(payload, 'VARSHA_RECORD_V1', 'VARSHA_RECORD_V2')")
    raw.execute(_statement("bases_no_update"))  # the exact schema again, so the write path reaches the row (ADR-0150 s12)
    raw.close()
    with pytest.raises(VarshaRecordError, match="does not hash to its identity"):
        lineage(store, entities, base.identity)
    with pytest.raises(VarshaRecordError, match="differs from the stored one|does not hash"):
        issue(store, entities, binding.identity, 30, VARSHAPHAL_TAJIKA)


def test_records_are_frozen(issued):
    base = issued[4]
    for value in (base, issued[3], base.states[0], base.cells[0], VARSHAPHAL_TAJIKA):
        with pytest.raises(dataclasses.FrozenInstanceError):
            setattr(value, dataclasses.fields(value)[0].name, None)


def test_membership_never_assigns_a_boundary_instant_to_a_year(issued):
    base = issued[4]
    (a_n, b_n), (a_next, b_next) = base.return_interval, base.next_return_interval
    assert membership(base, a_n - 1e-3) == "before"
    assert membership(base, a_n) == membership(base, b_n) == "boundary_start"
    assert membership(base, (b_n + a_next) / 2.0) == "in_year"
    assert membership(base, a_next) == membership(base, b_next) == "boundary_end"
    assert membership(base, b_next + 1e-3) == "after"
    for value in (2459000, float("nan")):
        with pytest.raises(VarshaRecordError, match="finite float"):
            membership(base, value)


def test_lineage_and_supersession(issued):
    entities, store, owner, binding, base = issued
    found = lineage(store, entities, base.identity)
    assert (found.base, found.binding, found.entity, found.revision, found.chart_label) == \
        (base.identity, binding.identity, owner.value, 1, "natal")
    assert found.output_keys == tuple(f"varsha:{base.identity}:{name}" for name in record.OUTPUTS + ("validity",))
    assert not superseded(store, entities, base.identity)
    entities.append_revision(owner, person(chart("2021-01-29T05:40:00")), "synthetic correction")
    assert superseded(store, entities, base.identity)
    assert issue(store, entities, binding.identity, 30, VARSHAPHAL_TAJIKA) == base
    assert bind(store, entities, owner, 2, "natal").identity != binding.identity


def test_an_hour_birth_gives_an_unstable_ascendant_with_joint_cells(stores):
    entities, store = stores
    owner = entities.persist(person(chart("1962-05-30T16:00:00", 57.5, -4.2, "hour", "documented")))
    base = issue(store, entities, bind(store, entities, owner, 1, "natal").identity, 29, VARSHAPHAL_TAJIKA)
    lagna = next(state for state in base.states if state.output == "varsha_lagna")
    assert lagna.state == "UNSTABLE" and len(lagna.values) >= 3 and lagna.values == lagna.possible
    assert len(base.cells) >= 3
    window = (base.return_interval[0] + 2 * record.TAU, base.return_interval[1] - 2 * record.TAU)
    assert all(window[0] <= cell.start < cell.end <= window[1] for cell in base.cells)


def test_the_muntha_rule():
    assert [record._muntha(sign, years) for sign, years in ((0, 1), (11, 1), (5, 119), (7, 12))] == [1, 0, 4, 7]


def test_the_proof_refuses_a_quantity_that_breaks_its_bound():
    segments, failed = record._partition(lambda x: ({"Moon": (15.0 + 360.0 * x) % 360.0}, {"Moon": 360.0}), ("Moon",),
                                         0.0, 1.0)
    assert "Moon" in failed
    segments, failed = record._partition(lambda x: ({"Moon": (15.0 + 40.0 * x) % 360.0}, {}), ("Moon",), 0.0, 1.0)
    assert "Moon" in failed and "faster than its rate bound" in failed["Moon"]


def test_the_proof_finds_a_crossing_within_its_resolution():
    segments, failed = record._partition(lambda x: ({"Moon": 25.0 + 10.0 * x}, {"Moon": 10.0}), ("Moon",), 0.0, 1.0)
    assert not failed
    boundaries = [segment for segment in segments if segment[0] == "boundary"]
    assert boundaries and all(segment[2] - segment[1] <= record.W_MIN for segment in boundaries)
    # Every boundary interval lies where the quantity is within the evaluation tolerance of the surface (speed 10).
    assert all(abs((segment[1] + segment[2]) / 2.0 - 0.5) <= record.ETA / 10.0 + record.W_MIN for segment in boundaries)
    cells = record._merge(segments)
    assert [known["Moon"] for _lo, _hi, known in cells] == [0, 1]


def test_an_exhausted_budget_is_unknown(monkeypatch):
    monkeypatch.setattr(record, "MAX_EVALUATIONS", 3)
    segments, failed = record._partition(lambda x: ({"Moon": 25.0 + 10.0 * x}, {"Moon": 10.0}), ("Moon",), 0.0, 1.0)
    assert segments is None and failed == {"Moon": "the evaluation budget is exhausted"}


def test_unknown_is_never_shown_as_stable():
    assert record._state("x", {1, 2}, {1}, None).state == "UNKNOWN"
    assert record._state("x", {1}, set(), "a reason").state == "UNKNOWN"
    assert record._state("x", {1}, {1}, None).state == "STABLE"
    assert record._state("x", {1, 2}, {1, 2}, None).state == "UNSTABLE"


def test_the_profile_is_the_ratified_one():
    assert dataclasses.astuple(VARSHAPHAL_TAJIKA) == ("VARSHAPHAL_TAJIKA", "P1", "parashari_lahiri", "birthplace", "sign",
                                                      "DN1", "M1", 1, 119, 60.0)
    assert record.PRECISION_HALF_WIDTH == {"second": 1.0, "minute": 60.0, "hour": 3600.0}


def test_the_proof_follows_a_quantity_that_leaves_its_sign_and_returns():
    # Within its bound (2.5 x 2 pi < 16 degrees a day), from 28.5 up to 31 and back: both ends in sign 0, sign 1 attained.
    def evaluate(x):
        return {"Moon": 28.5 + 2.5 * math.sin(2.0 * math.pi * x)}, {"Moon": 5.0 * math.pi * math.cos(2.0 * math.pi * x)}

    segments, failed = record._partition(evaluate, ("Moon",), 0.0, 1.0)
    assert not failed
    possible, attained = record._sets(segments, "Moon", None)
    assert possible == attained == {0, 1}


def test_a_stored_base_reads_back_exactly(issued):
    _entities, store, _owner, _binding, base = issued
    assert record._unseal(record.AnnualBase, base.identity, store._base_payload(base.identity)) == base


def test_a_base_needs_its_binding_in_the_store(issued, tmp_path):
    _entities, store, _owner, _binding, base = issued
    with VarshaphalStore(tmp_path / "other.sqlite") as other:
        with pytest.raises(VarshaRecordError, match="refused the record"):
            other._put_base(base.identity, base.binding, base.completed_years, store._base_payload(base.identity))
