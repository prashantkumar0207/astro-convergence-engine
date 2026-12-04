"""VARSHAPHAL's append-only store: parent bindings and annual base records (ADR-0150 s3.2, s3.3; DP-045 s11.1).

One SQLite database, apart from H0's. A parent binding is unique per H0 reference and parent profile, and an annual base per
binding and year, by database constraints that do not depend on any record's own hash. Triggers refuse every UPDATE and
DELETE, and every INSERT that meets a held identity or natural key, so even direct SQL cannot rewrite a record: INSERT OR
REPLACE and REPLACE are refused before SQLite's conflict resolution would delete the held row, whatever the connection's
recursive_triggers setting (ADR-0150 s10). A row whose payload does not hash to its identity is refused on every
read. Records are written and read only through engine.varshaphal.record, which re-derives each from its sources.
"""

from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

SCHEMA_VERSION = "ace-varshaphal-store-v1"

_SCHEMA = """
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


class VarshaRecordError(ValueError):
    """A VARSHAPHAL request, record or store operation that P1 refuses."""


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class VarshaphalStore:
    """The append-only store of parent bindings and annual base records."""

    def __init__(self, path: Path | str):
        self.path = Path(path)
        self._db = sqlite3.connect(str(self.path), isolation_level=None, timeout=10.0)
        self._db.execute("PRAGMA foreign_keys = ON")
        self._db.executescript(_SCHEMA)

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
        row = self._db.execute(
            "SELECT identity, payload FROM parent_bindings WHERE entity_id = ? AND revision = ? AND chart_label = ? AND "
            "parent_profile = ?", (entity_id, revision, chart_label, parent_profile)).fetchone()
        if row is not None:
            if row != (identity, payload):
                raise VarshaRecordError("one binding per H0 reference and parent profile: a different binding is already held")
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
