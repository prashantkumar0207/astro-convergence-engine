"""
ADR-0153 C (AS-05): the leakage audit opens the intended database, read-only, on every legal path. Frozen before the fix.

The original audit interpolated the raw path into SQLite's URI syntax. A directory containing '#' (or '?' on POSIX)
truncated the path and dropped `mode=ro`, so SQLite opened, and could create, another file; a literal '%20' was decoded
to a space. The repaired audit builds an encoded absolute `file:` URI with `mode=ro`.

Each database here is synthetic and empty except for its audit marker: a planted granted read with no declared purpose
(an L4 finding). Where an unencoded URI would resolve elsewhere, a decoy database with the opposite marker sits at that
path, so only the intended file gives the expected findings. No real or protected data is used.
"""

import os
import sqlite3
from pathlib import Path

import pytest

from engine.evidence import ledger as model
from engine.evidence.ledger import HistoricalLedger, leakage_findings

#: Characters legal in a directory name on this platform and reserved, or significant, in URI syntax.
NAMES = ["plain", "with space", "hash#dir", "pct%20dir", "pct%dir", "amp&dir", "semi;dir", "eq=dir", "at@dir",
         "plus+dir", "bang!dir", "dollar$dir", "quote'dir", "paren(dir)", "comma,dir", "brackets[1]", "tilde~dir",
         "accentädir"]
if os.name != "nt":
    NAMES += ["q?dir", "star*dir", "colon:dir"]

#: Where an unencoded URI would resolve instead: the decoy's path relative to the name's parent folder.
DECOYS = {"hash#dir": "hash", "pct%20dir": "pct dir/evidence.sqlite", "q?dir": "q"}


def make(path, planted):
    path.parent.mkdir(parents=True, exist_ok=True)
    store = HistoricalLedger(path)
    for _ in range(planted):
        store._db.execute("INSERT INTO access_log (purpose, protocol_number, granted, served, note) "
                          "VALUES ('undeclared', NULL, 1, '[]', 'synthetic marker')")
    store.close()


def l4(findings):
    return [finding for finding in findings if finding.startswith("L4 ")]


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("intended, decoy", [(1, 0), (0, 1)])
def test_the_audit_reads_the_intended_database(tmp_path, name, intended, decoy):
    path = tmp_path / name / "evidence.sqlite"
    make(path, intended)
    if name in DECOYS:
        make(tmp_path / DECOYS[name], decoy)
    findings = leakage_findings(path)
    assert len(l4(findings)) == intended, findings
    if not intended:
        assert findings == []


@pytest.mark.parametrize("name", ["missing", "missing#dir", "missing%20dir"])
def test_a_missing_database_is_refused_and_not_created(tmp_path, name):
    folder = tmp_path / name
    folder.mkdir()
    before = sorted(str(item) for item in tmp_path.rglob("*"))
    with pytest.raises(sqlite3.OperationalError):
        leakage_findings(folder / "evidence.sqlite")
    assert sorted(str(item) for item in tmp_path.rglob("*")) == before


@pytest.mark.parametrize("name", ["plain", "hash#dir", "pct%20dir"])
def test_the_audit_connection_is_read_only_and_names_the_file(tmp_path, monkeypatch, name):
    path = tmp_path / name / "evidence.sqlite"
    make(path, 1)
    opened = []
    real = sqlite3.connect

    class Shim:
        def __getattr__(self, attribute):
            return getattr(sqlite3, attribute)

        @staticmethod
        def connect(*args, **kwargs):
            opened.append((args, kwargs))
            return real(*args, **kwargs)

    monkeypatch.setattr(model, "sqlite3", Shim())
    assert len(l4(leakage_findings(path))) == 1
    (args, kwargs), = opened
    uri = args[0]
    assert kwargs.get("uri") is True and uri.startswith("file:") and uri.endswith("?mode=ro")
    connection = real(uri, uri=True)
    try:
        assert Path(connection.execute("PRAGMA database_list").fetchone()[2]).resolve() == path.resolve()
        with pytest.raises(sqlite3.OperationalError):
            connection.execute("INSERT INTO access_log (purpose, protocol_number, granted, served, note) "
                               "VALUES ('undeclared', NULL, 1, '[]', 'write attempt')")
    finally:
        connection.close()
    assert len(l4(leakage_findings(path))) == 1


def test_a_relative_path_resolves_to_the_same_database(tmp_path, monkeypatch):
    path = tmp_path / "rel#dir" / "evidence.sqlite"
    make(path, 1)
    monkeypatch.chdir(tmp_path)
    assert len(l4(leakage_findings(Path("rel#dir") / "evidence.sqlite"))) == 1
