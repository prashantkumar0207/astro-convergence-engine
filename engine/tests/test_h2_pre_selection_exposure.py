"""
H2 pre-selection exposure (forensic finding F04; owner-ratified ADR-0152 D5; frozen before code). Synthetic only.

Rule: an EVR served by a granted read for selection, tuning, rectification or development before a freeze is
ineligible for that freeze. Exposure attaches to the EVR across revisions and corrections. Refused (attempted) reads
and audit reads do not expose. Check and freeze are one transaction. A holdout with a pre-freeze-exposed member (an
older store) is flagged by `leakage_findings` (L5) and disqualified for blind validation; nothing is erased.
"""

import sqlite3
from pathlib import Path

import pytest

from engine.evidence.entity import (ChartCandidate, DataClass, EntityKind, OriginCertainty, OriginMoment, Person,
                                    RecordProvenance, Shape)
from engine.evidence.events import (Assertion, AsserterCertainty, AsserterKind, Confirmation, ConfirmationState,
                                    ConfirmerKind, EventRecord, EventTime, TimeKind, TimeUnit)
from engine.evidence.ledger import (EXCLUDED_FROM_PROTECTED, Elicitation, HistoricalLedger, LedgerError, Protocol,
                                    Purpose, leakage_findings)

PROV = RecordProvenance("synthetic", "remediation fixture", "1")
TS = "2024-03-01T12:00:00Z"


@pytest.fixture
def world(tmp_path):
    path = tmp_path / "h2.sqlite"
    ledger = HistoricalLedger(path)
    chart = ChartCandidate("fx", OriginMoment("2001-05-06T07:08:09", "UTC", "fx", 0.0, 0.0, "second"),
                           OriginCertainty.DOCUMENTED, PROV)
    owner = ledger.events.entities.persist(Person(EntityKind.PERSON, Shape.ORIGIN, (chart,), ("jataka",),
                                                  ("parashari",), PROV, DataClass.SYNTHETIC))
    yield ledger, owner, path
    ledger.close()


def admit(ledger, owner, day):
    record = EventRecord(owner, "EV-CAR-001", EventTime(TimeKind.INSTANT, TimeUnit.DAY, "UTC", "fx",
                                                        at=f"2020-01-{day:02d}"),
                         Assertion(AsserterKind.USER_RECOLLECTION, "fx", TS, "fx", AsserterCertainty.CERTAIN), PROV,
                         DataClass.SYNTHETIC)
    event = ledger.events.persist(record)
    ledger.events.confirm(event, 1, Confirmation(ConfirmationState.CONFIRMED, ConfirmerKind.SUBJECT, "fx", TS, "s",
                                                 PROV))
    ledger.admit(event, Elicitation.VOLUNTEERED, PROV)
    return event


def protocol(holdout, minimum_n=1):
    return Protocol(holdout=holdout, event_classes=("EV-CAR-001",), hypotheses=("synthetic hypothesis",),
                    rule_references=(), development_set="entries outside the holdout", hypothesis_count=1,
                    event_count=1, multiple_comparison_method="Bonferroni", effect_size_measures=("risk difference",),
                    negative_controls=("shifted dates",), replication="not feasible: synthetic", minimum_n=minimum_n,
                    provenance=PROV, data_class=DataClass.SYNTHETIC)


def rows(path, table):
    db = sqlite3.connect(f"file:{Path(path).as_posix()}?mode=ro", uri=True)
    try:
        return db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    finally:
        db.close()


@pytest.mark.parametrize("purpose", sorted(EXCLUDED_FROM_PROTECTED, key=lambda item: item.value))
def test_each_excluded_purpose_makes_an_event_ineligible(world, purpose):
    ledger, owner, path = world
    viewed, clean = admit(ledger, owner, 1), admit(ledger, owner, 2)
    ledger.read(purpose, event_id=viewed)
    with pytest.raises(LedgerError, match=viewed.value):
        ledger.freeze_and_select("two", (viewed, clean), 1)
    assert (rows(path, "eligible_sets"), rows(path, "holdouts"), rows(path, "protected_events")) == (0, 0, 0)
    assert ledger.freeze_and_select("clean only", (clean,), 1) == 1


def test_an_aggregate_development_read_exposes_every_served_entry(world):
    ledger, owner, _ = world
    members = [admit(ledger, owner, day) for day in (1, 2, 3)]
    ledger.read(Purpose.DEVELOPMENT)
    for member in members:
        with pytest.raises(LedgerError):
            ledger.freeze_and_select("one", (member,), 1)


def test_exposure_survives_a_correction(world):
    ledger, owner, _ = world
    event = admit(ledger, owner, 4)
    ledger.read(Purpose.DEVELOPMENT, event_id=event)
    ledger.correct(event, Elicitation.PROMPTED_BY_EXPECTATION, PROV, "synthetic correction")
    with pytest.raises(LedgerError, match=event.value):
        ledger.freeze_and_select("corrected", (event,), 1)


def test_refused_and_audit_reads_do_not_expose(world):
    ledger, owner, _ = world
    attempted, audited, untouched = admit(ledger, owner, 5), admit(ledger, owner, 6), admit(ledger, owner, 7)
    with pytest.raises(LedgerError):
        ledger.read(Purpose.DEVELOPMENT, protocol=3, event_id=attempted)  # refused: development names no protocol
    assert [row[3] for row in ledger.access_log()] == [False]
    ledger.read(Purpose.AUDIT, event_id=audited)
    number = ledger.freeze_and_select("eligible", (attempted, audited, untouched), 3)
    assert set(ledger.holdout(number).selected) == {attempted, audited, untouched}
    assert leakage_findings(ledger.path) == []


def test_post_lock_exclusion_still_holds(world):
    ledger, owner, _ = world
    event = admit(ledger, owner, 8)
    ledger.freeze_and_select("one", (event,), 1)
    with pytest.raises(LedgerError):
        ledger.read(Purpose.DEVELOPMENT, event_id=event)
    assert ledger.read(Purpose.DEVELOPMENT) == []


def test_legacy_pre_freeze_exposure_is_flagged_and_disqualifies_the_holdout(world, monkeypatch):
    """Emulate an older store that froze an exposed event (eligibility check disabled), then audit it."""

    ledger, owner, path = world
    exposed, other = admit(ledger, owner, 9), admit(ledger, owner, 10)
    ledger.read(Purpose.TUNING, event_id=exposed)
    with monkeypatch.context() as patched:
        patched.setattr(HistoricalLedger, "_refuse_exposed", lambda self, members, before: None)
        number = ledger.freeze_and_select("legacy", (exposed, other), 2)
    findings = leakage_findings(path)
    assert any(finding.startswith("L5") and exposed.value in finding and "tuning" in finding for finding in findings)
    assert not any(other.value in finding for finding in findings)
    with pytest.raises(LedgerError, match="disqualified"):
        ledger.register_protocol(protocol(number))
    log_before = len(ledger.access_log())
    assert ledger.reproduces(number) and rows(path, "protected_events") == 2
    assert len(ledger.access_log()) == log_before


def test_legacy_protocol_registered_before_disqualification_cannot_read(world, monkeypatch):
    ledger, owner, _ = world
    exposed = admit(ledger, owner, 11)
    ledger.read(Purpose.SELECTION, event_id=exposed)
    with monkeypatch.context() as patched:
        patched.setattr(HistoricalLedger, "_refuse_exposed", lambda self, members, before: None)
        patched.setattr(HistoricalLedger, "_refuse_disqualified", lambda self, holdout: None)
        number = ledger.freeze_and_select("legacy", (exposed,), 1)
        registered = ledger.register_protocol(protocol(number))
    with pytest.raises(LedgerError, match="disqualified"):
        ledger.read(Purpose.PROTECTED_VALIDATION, registered)
    assert ledger.access_log()[-1][3] is False
