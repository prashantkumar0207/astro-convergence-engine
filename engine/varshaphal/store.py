"""VARSHAPHAL's append-only store: parent bindings and annual base records (ADR-0150 s3.2, s3.3; DP-045 s11.1).

One SQLite database, apart from H0's. A parent binding is unique per H0 reference and parent profile, and an annual base per
binding and year, by database constraints that do not depend on any record's own hash. Triggers refuse every UPDATE and
DELETE, and every INSERT that meets a held identity or natural key, so even direct SQL cannot rewrite a record: INSERT OR
REPLACE and REPLACE are refused before SQLite's conflict resolution would delete the held row, whatever the connection's
recursive_triggers setting (ADR-0150 s10). Both tables are WITHOUT ROWID, so no implicit rowid (or its aliases oid and
_rowid_) exists as a third conflict key (ADR-0150 s11). The file holds nothing but this store: it is opened only when every
object SQLite records in it (tables, triggers and indexes, the automatic constraint indexes included) is exactly this schema's
inventory, or when it holds no object at all and the schema is created, and its inventory verified, in one transaction. The
inventory is checked again inside every write's transaction. Any other store is refused before anything in it is written:
an earlier rowid schema, an extra index (a UNIQUE one would be a further conflict key for REPLACE), or any other object
(ADR-0150 s12). Nothing is migrated. A row whose payload does not hash to its identity is refused on every read. Records
are written and read only through engine.varshaphal.record, which re-derives each from its sources.
"""

from __future__ import annotations

import hashlib
import sqlite3
from contextlib import contextmanager
from pathlib import Path

SCHEMA_VERSION = "ace-varshaphal-store-v2"

#: The schema, statement by statement, in the form SQLite records in sqlite_master (no IF NOT EXISTS, no semicolon).
_SCHEMA = (
    """CREATE TABLE parent_bindings (
    identity TEXT PRIMARY KEY CHECK (length(identity) = 64),
    entity_id TEXT NOT NULL,
    revision INTEGER NOT NULL CHECK (revision >= 1),
    chart_label TEXT NOT NULL,
    parent_profile TEXT NOT NULL,
    payload TEXT NOT NULL,
    UNIQUE (entity_id, revision, chart_label, parent_profile)
) WITHOUT ROWID""",
    """CREATE TABLE annual_bases (
    identity TEXT PRIMARY KEY CHECK (length(identity) = 64),
    binding TEXT NOT NULL REFERENCES parent_bindings (identity),
    completed_years INTEGER NOT NULL,
    payload TEXT NOT NULL,
    UNIQUE (binding, completed_years)
) WITHOUT ROWID""",
    """CREATE TRIGGER bindings_no_replace BEFORE INSERT ON parent_bindings
    WHEN EXISTS (SELECT 1 FROM parent_bindings WHERE identity = NEW.identity OR (entity_id = NEW.entity_id AND
                 revision = NEW.revision AND chart_label = NEW.chart_label AND parent_profile = NEW.parent_profile))
    BEGIN SELECT RAISE(ABORT, 'parent bindings are append-only: one is already held under this identity or H0 reference');
    END""",
    """CREATE TRIGGER bases_no_replace BEFORE INSERT ON annual_bases
    WHEN EXISTS (SELECT 1 FROM annual_bases WHERE identity = NEW.identity OR (binding = NEW.binding AND
                 completed_years = NEW.completed_years))
    BEGIN SELECT RAISE(ABORT, 'annual base records are append-only: one is already held under this identity or year');
    END""",
    """CREATE TRIGGER bindings_no_update BEFORE UPDATE ON parent_bindings
    BEGIN SELECT RAISE(ABORT, 'parent bindings are append-only'); END""",
    """CREATE TRIGGER bindings_no_delete BEFORE DELETE ON parent_bindings
    BEGIN SELECT RAISE(ABORT, 'parent bindings are append-only'); END""",
    """CREATE TRIGGER bases_no_update BEFORE UPDATE ON annual_bases
    BEGIN SELECT RAISE(ABORT, 'annual base records are append-only'); END""",
    """CREATE TRIGGER bases_no_delete BEFORE DELETE ON annual_bases
    BEGIN SELECT RAISE(ABORT, 'annual base records are append-only'); END""",
)
#: The indexes SQLite makes itself, one for each table's UNIQUE constraint, recorded with no SQL. A WITHOUT ROWID table's
#: primary key is the table itself and has no index of its own.
_AUTOMATIC_INDEXES = (("sqlite_autoindex_parent_bindings_2", "parent_bindings"),
                      ("sqlite_autoindex_annual_bases_2", "annual_bases"))


def _entry(statement: str) -> tuple:
    words = statement.split()
    kind, name = words[1].lower(), words[2]
    return kind, name, name if kind == "table" else words[words.index("ON") + 1], statement


#: Every object the store's file may hold, as sqlite_master records it: (type, name, tbl_name, sql). Nothing else is permitted.
_INVENTORY = frozenset([_entry(statement) for statement in _SCHEMA] +
                       [("index", name, table, None) for name, table in _AUTOMATIC_INDEXES])
_INVENTORY_QUERY = "SELECT type, name, tbl_name, sql FROM sqlite_master"


class VarshaRecordError(ValueError):
    """A VARSHAPHAL request, record or store operation that P1 refuses."""


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class VarshaphalStore:
    """The append-only store of parent bindings and annual base records."""

    def __init__(self, path: Path | str):
        self.path = Path(path)
        self._db = sqlite3.connect(str(self.path), isolation_level=None, timeout=10.0)
        try:
            self._db.execute("PRAGMA foreign_keys = ON")
            self._open_schema()
        except BaseException:
            self._db.close()
            raise

    @contextmanager
    def _transaction(self):
        self._db.execute("BEGIN IMMEDIATE")
        try:
            yield
        except BaseException:
            self._db.execute("ROLLBACK")
            raise
        self._db.execute("COMMIT")

    def _check_inventory(self) -> None:
        """Refuse the store unless every object in its file is exactly the schema's inventory."""

        if frozenset(self._db.execute(_INVENTORY_QUERY).fetchall()) != _INVENTORY:
            raise VarshaRecordError(
                f"the store does not hold exactly the {SCHEMA_VERSION} schema (an earlier rowid schema, an extra index or "
                "other object, or an altered one): it is refused, and nothing in it is changed or migrated")

    def _open_schema(self) -> None:
        """Create the schema in a file with no objects, accept it exactly, or refuse the store without writing to it."""

        with self._transaction():
            if self._db.execute("SELECT count(*) FROM sqlite_master").fetchone() == (0,):
                for statement in _SCHEMA:
                    self._db.execute(statement)
            self._check_inventory()

    def close(self) -> None:
        self._db.close()

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.close()

    def _put_binding(self, identity: str, entity_id: str, revision: int, chart_label: str, parent_profile: str,
                     payload: str) -> None:
        if _digest(payload) != identity:
            raise VarshaRecordError("a binding's payload does not hash to its identity")
        with self._transaction():
            self._check_inventory()
            row = self._db.execute(
                "SELECT identity, payload FROM parent_bindings WHERE entity_id = ? AND revision = ? AND chart_label = ? AND "
                "parent_profile = ?", (entity_id, revision, chart_label, parent_profile)).fetchone()
            if row is not None:
                if row != (identity, payload):
                    raise VarshaRecordError(
                        "one binding per H0 reference and parent profile: a different binding is already held")
                return
            try:
                self._db.execute("INSERT INTO parent_bindings (identity, entity_id, revision, chart_label, parent_profile, "
                                 "payload) VALUES (?, ?, ?, ?, ?, ?)",
                                 (identity, entity_id, revision, chart_label, parent_profile, payload))
            except sqlite3.IntegrityError as exc:
                raise VarshaRecordError(f"the binding store refused the binding: {exc}") from exc

    def _binding_payload(self, identity: str) -> str:
        row = self._db.execute("SELECT payload FROM parent_bindings WHERE identity = ?", (identity,)).fetchone()
        if row is None:
            raise VarshaRecordError(f"no such binding: {identity}")
        if _digest(row[0]) != identity:
            raise VarshaRecordError("a stored binding does not hash to its identity")
        return row[0]

    def _put_base(self, identity: str, binding: str, completed_years: int, payload: str) -> None:
        if _digest(payload) != identity:
            raise VarshaRecordError("a base record's payload does not hash to its identity")
        with self._transaction():
            self._check_inventory()
            row = self._db.execute("SELECT identity, payload FROM annual_bases WHERE binding = ? AND completed_years = ?",
                                   (binding, completed_years)).fetchone()
            if row is not None:
                if row != (identity, payload):
                    raise VarshaRecordError("the recomputed base record differs from the stored one; nothing is overwritten")
                return
            try:
                self._db.execute("INSERT INTO annual_bases (identity, binding, completed_years, payload) VALUES (?, ?, ?, ?)",
                                 (identity, binding, completed_years, payload))
            except sqlite3.IntegrityError as exc:
                raise VarshaRecordError(f"the base store refused the record: {exc}") from exc

    def _base_payload(self, identity: str) -> str:
        row = self._db.execute("SELECT payload FROM annual_bases WHERE identity = ?", (identity,)).fetchone()
        if row is None:
            raise VarshaRecordError(f"no such base record: {identity}")
        if _digest(row[0]) != identity:
            raise VarshaRecordError("a stored base record does not hash to its identity")
        return row[0]
