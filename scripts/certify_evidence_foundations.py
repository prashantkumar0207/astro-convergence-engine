"""EVIDENCE_FOUNDATIONS_V1 CERTIFICATION RUNNER (ADR-0115 s4; ADR-0116 s4; ADR-0119 s3; ADR-0120 s4; ADR-0121;
ADR-0122 s6; ADR-0124; ADR-0125; ADR-0127; ADR-0130).

Regenerates certification/EVIDENCE_FOUNDATIONS_V1_certification.json FROM SCRATCH on every run;
the stored JSON is never accepted as proof.

STRUCTURAL certification of the EVIDENCE foundations: the H0 entity model and store (ADR-0114),
the H1 event model, event store and EVR issuer (ADR-0115), the H2 historical ledger and its
protected holdouts (ADR-0116), the H4 evidence model, its store and the EVD issuer (ADR-0119), and
the H5 rule registry, its pinned snapshot and the governed RUL authoring process (ADR-0120, ADR-0121),
and the provenance graph recorded at evidence-creation time (ADR-0122). It is NOT astrological-calculation certification and certifies no production analytical input. Every evidence item is synthetic; Gate X inspects provisional genuine rule citations without applying them.
Nothing it runs scores, weights, fits or computes confidence. It needs no oracle.

Gates:
  A  H0 structural integrity: every kind round-trips, competing charts are held, corrections
     append, derived subjects keep valid parent links, and the ENT issuer is durable.
  B  H0 refusals: each one the WP-E1 contract requires, triggered for real.
  C  H1 structural integrity: every time kind, both degenerate cases, every asserter kind and
     every confirmation state round-trip; corrections append; a confirmation answers only its
     revision; the EVR issuer is durable and separate from the ENT issuer.
  D  H1 refusals: each one the WP-E2 contract requires, triggered for real, with no number taken
     and no revision written by a refused operation.
  E  the event-class seed against the career event registry, read here independently.
  F  every comparator above rejects a planted wrong function. A gate that cannot fail is not
     evidence.
  G  H2 structural integrity: admission with outcomes, elicitation, superseding corrections,
     decomposable counts, a reproducible holdout, a protocol, and a clean, durable access log.
  H  H2 refusals: each one the WP-E3 contract requires, triggered for real; refused reads are logged.
  I  the holdout's reproduction check and the leakage check each reject planted wrong inputs.
  J  H4 structural integrity: every polarity, supplied and absent uncertainty and performance, rule
     versions, recomputation, decomposable counts, a clean join, durable and separate issuers.
  K  H4 refusals: each one the WP-E4 contract requires, triggered for real, with its reason checked,
     including a join differing in each field of the calculation Provenance.
  L  relationships from recorded structure, and provenance comparison on every field; each rejects
     planted wrong comparators that are wrong by construction.
  M  H5 registry integrity: every published rule verifies, round-trips and is bound to its issued
     RUL; versions are 1..n; two variants are kept; the authoring process produced the files.
  N  H5 and RUL refusals: unregistered lookups, malformed or free-text records, non-synthetic rules,
     and every way the evidence store could issue, reuse, rebind or bypass a RUL identity.
  O  the snapshot fails closed on each planted violation, even where the pin is made to match.
  P  the provenance graph: every node kind, content-addressed identity separating every provenance
     field, shared nodes recorded once, the parent chart, registry rule nodes, durability.
  Q  provenance-graph refusals: undeclared and correlated edges, disallowed pairs, dangling edges,
     cycles, forged or malformed nodes, rows planted by direct SQL, and UPDATE or DELETE.
  R  the graph's agreement with the evidence: each item reproduced exactly from its graph alone, and
     the graph exactly what the items' records give; broken comparators are distinguishable.
  S  evidence read integrity: rows written around persist() are refused by every read; legitimate records,
     those under an earlier snapshot included, stay readable; each real check, weakened, admits the forgery.
  T  relationship integrity: a persisted relationship is returned only if classifying the same immutable items gives
     exactly its dependency, conflict flag and basis; each real check, weakened, admits the forgery.
  U  historical rule integrity: a rule version recorded under an earlier snapshot is read only as an issued RUL,
     under its school, and a version still published unchanged; genuine history stays readable.
  V  genuine-rule publication: only from an authorized source of the rule's own school, at a precise locator, with
     checked claims verified; published for citation and never projected into evidence, however a row is written.
  W  the explanation boundary: a candidate is references only, refused fail closed otherwise; every sentence is
     rendered from the evidence store's checked reads and the pinned registry, never from the candidate.

  X  provisional sourced citation-only publication: 6 RUL identities, 12 named edition variants, Gate X controls.

Exit 0 = PASS, 3 = FAIL.
"""

import ast
import dataclasses
import hashlib
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

sys.path.insert(0, str(ROOT / "scripts"))
import author_rule_registry  # noqa: E402
import check_rule_registry  # noqa: E402
import certification_support as support  # noqa: E402

from engine.evidence.entity import (  # noqa: E402
    ChartCandidate, DataClass, EntityKind, EntityLink, EntityModelError, EventEntity, GeographicEntity,
    Organisation, OriginCertainty, OriginMoment, ParentLink, Person, Question, RecordProvenance, Shape,
    rectification_permitted,
)
from engine.evidence.event_classes import REGISTRY_PATH, SEED, registered  # noqa: E402
from engine.evidence.event_identifiers import EventRecordId  # noqa: E402
from engine.evidence.event_store import (  # noqa: E402
    EventStore, confirmation_from_record, confirmation_to_record, event_from_record, event_to_record,
)
from engine.evidence.events import (  # noqa: E402
    Assertion, AssertionContext, AsserterCertainty, AsserterKind, Confirmation, ConfirmationState, ConfirmerKind,
    EventModelError, EventRecord, EventTime, TimeKind, TimeTolerance, TimeUnit, WindowShape,
    validation_input_permitted,
)
from engine.evidence.identifiers import EntityId, IdentifierError  # noqa: E402
from engine.evidence.store import EntityStore, StoreError, subject_from_record, subject_to_record  # noqa: E402
from engine.evidence.ledger import (  # noqa: E402
    EXCLUDED_FROM_PROTECTED, PROCEDURE, Elicitation, HistoricalLedger, LedgerError, Outcome, Protocol, Purpose,
    content_hash, entry_from_record, entry_to_record, holdout_from_record, holdout_to_record, leakage_findings,
    ordered_selection, protocol_from_record, protocol_to_record, selection_hash,
)
from engine.evidence.evidence import (  # noqa: E402
    CONFIDENCE_COMPONENTS, LATER_PHASE_COMPONENTS, CalculatedInput, ChartContext, ChartReference, Confidence,
    DependencyClass, Domain, EvidenceItem, EvidenceModelError, Lineage, Performance, Polarity, ProducingSystem,
    Relationship, RuleReference, RuleSpec, RuleVersion, Supplied, TimingContext, TimingKind, provenance_differences,
)
from engine.evidence import explanation_boundary  # noqa: E402
from engine.evidence import provenance_graph  # noqa: E402
from engine.evidence import rule_registry  # noqa: E402
from engine.evidence.evidence_identifiers import EvidenceId, RuleId  # noqa: E402
from engine.evidence.evidence_store import (  # noqa: E402
    EvidenceStore, item_from_record, item_to_record, relationship_to_record, rule_from_record, rule_to_record,
)
from engine.models.provenance import Provenance  # noqa: E402

#: A number no certifier store reaches, for the dangling-reference controls.
LAST_TEST = 99999999
#: The registry's s3 group heading, read here without the code's own parsing.
REGISTRY_GROUP = re.compile(r"^## 3\.\d+ Group: (\w+) \((\d+) events\)\s*$")
PROVENANCE = RecordProvenance(source="synthetic certifier fixture", method="constructed", schema_version="h1-v2")


def fail(message):
    print("EVIDENCE_FOUNDATIONS CERTIFICATION FAIL:", message)
    sys.exit(3)


# ------------------------------------------------------------------ H0

def _synthetic_subjects():
    """One synthetic subject of each of the five kinds. No real person, place or organisation."""

    def chart(label, certainty):
        return ChartCandidate(label=label, origin=OriginMoment(local_datetime="2000-01-01T12:00:00", timezone="UTC",
                                                               timezone_source="fixture", latitude=10.0,
                                                               longitude=20.0, precision="minute"),
                              origin_certainty=certainty, provenance=PROVENANCE)

    common = {"applicable_domains": ("synthetic",), "applicable_systems": ("parashari",), "provenance": PROVENANCE,
              "data_class": DataClass.SYNTHETIC}
    two_charts = (chart("documented", OriginCertainty.DOCUMENTED), chart("reported", OriginCertainty.REPORTED))
    return [
        Person(kind=EntityKind.PERSON, shape=Shape.ORIGIN, charts=two_charts, **common),
        Organisation(kind=EntityKind.ORGANISATION, shape=Shape.ORIGIN, charts=two_charts, **common),
        GeographicEntity(kind=EntityKind.GEOGRAPHIC, shape=Shape.ORIGIN, charts=two_charts, **common),
        EventEntity(kind=EntityKind.EVENT, shape=Shape.ORIGIN, charts=two_charts, **common),
        Question(kind=EntityKind.QUESTION, shape=Shape.QUERY, charts=(chart("asked", OriginCertainty.DOCUMENTED),),
                 **common),
    ]


def _derived(subjects, parent, parent_chart, charts):
    return Person(kind=EntityKind.PERSON, shape=Shape.DERIVED, charts=charts,
                  applicable_domains=subjects[0].applicable_domains,
                  applicable_systems=subjects[0].applicable_systems, provenance=PROVENANCE,
                  data_class=DataClass.SYNTHETIC,
                  parent=ParentLink(parent=parent, parent_chart=parent_chart, derivation="annual chart"))


def gate_a_entity_model_integrity():
    """H0 structural integrity: the model, the append-only store and the ENT issuer (ADR-0114 s3)."""

    subjects = _synthetic_subjects()
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "evidence.sqlite"
        store = EntityStore(path)
        issued = [store.persist(subject) for subject in subjects]
        if [entity.number for entity in issued] != list(range(1, len(subjects) + 1)):
            fail("ENT numbers are not issued 1..n")
        if EntityId.from_number(len(subjects)).number != len(subjects):
            fail("an ENT identifier's number does not round-trip")
        for entity, subject in zip(issued, subjects):
            if store.load(entity) != subject or subject_from_record(subject_to_record(subject)) != subject:
                fail(f"{entity} did not round-trip")
        if store.append_revision(issued[0], subjects[0], "certifier correction") != 2 or \
                [number for number, _subject, _reason in store.history(issued[0])] != [1, 2]:
            fail("a correction did not append a revision")
        derived = _derived(subjects, issued[0], "documented", subjects[0].charts[:1])
        if store.load(store.persist(derived)) != derived:
            fail("a derived subject with a valid parent link did not round-trip")
        if store.append_revision(issued[0], subjects[0], "keeps the referenced chart") != 3:
            fail("a parent correction that keeps the referenced chart was refused")
        link = EntityLink(source=issued[0], relation="LEADS", target=issued[1], provenance=PROVENANCE)
        store.add_link(link)
        if store.links() != [link] or store.entity_ids()[:len(issued)] != issued:
            fail("links or entity listing did not round-trip")
        store.close()
        reopened = EntityStore(path)
        durable = (reopened.issued_count() == len(subjects) + 1
                   and reopened.persist(subjects[1]).number == len(subjects) + 2)
        reopened.close()
        if not durable:
            fail("the ENT issuer is not durable across reopening")
    if rectification_permitted(subjects[0], "documented") or not rectification_permitted(subjects[0], "reported"):
        fail("a documented origin must not be rectified; a reported one may be")
    if rectification_permitted(subjects[4], "asked"):
        fail("a query moment must not be rectified")
    return {"classification": "structural_integrity", "kinds": len(subjects), "round_trips": len(subjects) + 1,
            "competing_charts_held": 2, "revisions_checked": 3, "derived_links_checked": 1, "links_checked": 1,
            "mismatches": 0}


def gate_b_entity_store_refusals():
    """Each H0 refusal the WP-E1 contract requires, triggered for real (ADR-0114 s3)."""

    subjects = _synthetic_subjects()
    refused = {}
    with tempfile.TemporaryDirectory() as folder:
        store = EntityStore(Path(folder) / "evidence.sqlite")
        first = store.persist(subjects[0])
        second = store.persist(subjects[1])
        store.add_link(EntityLink(source=first, relation="LEADS", target=second, provenance=PROVENANCE))
        for label, sql in (("update an entity revision", "UPDATE entity_revisions SET reason = 'x'"),
                           ("delete an entity revision", "DELETE FROM entity_revisions"),
                           ("update a link", "UPDATE entity_links SET payload = '{}'"),
                           ("delete a link", "DELETE FROM entity_links"),
                           ("lower the ENT issuer", "UPDATE issuer SET last_number = 0"),
                           ("delete the ENT issuer", "DELETE FROM issuer")):
            try:
                store._db.execute(sql)
                fail(f"the entity store allowed: {label}")
            except sqlite3.DatabaseError:
                refused[label] = True
        record = subject_to_record(subjects[0])
        for key in ("interpretation", "score", "weight", "confidence"):
            try:
                subject_from_record({"schema": record["schema"], "subject": dict(record["subject"], **{key: 1})})
                fail(f"the entity store accepted analytical content: {key}")
            except StoreError:
                refused[f"entity analytical key {key}"] = True
        try:
            subject_from_record({"schema": record["schema"], "subject": dict(record["subject"], data_class="real")})
            fail("the entity store accepted non-synthetic data")
        except ValueError:
            refused["non-synthetic entity"] = True
        try:
            store.append_revision(first, subjects[4], "a kind change")
            fail("a correction changed an entity's kind")
        except StoreError:
            refused["kind change"] = True
        family = "ENT" + "-"
        for label, bad in (("seven digits", family + "0" * 6 + "1"), ("lower-case family", family.lower() + "0" * 7 + "1"),
                           ("number zero", family + "0" * 8)):
            try:
                EntityId(bad)
                fail(f"accepted an invalid ENT identifier: {label}")
            except IdentifierError:
                refused[f"ENT identifier: {label}"] = True
        before = store.issued_count()
        try:
            store.persist("not a subject")
            fail("persisted a non-subject")
        except StoreError:
            refused["non-subject"] = True
        try:
            _derived(subjects, first, "documented", ())
            fail("a shape B subject was built with no chart")
        except EntityModelError:
            refused["shape B with no chart"] = True
        charts = subjects[0].charts[:1]
        for label, subject in (("dangling parent entity", _derived(subjects, EntityId.from_number(LAST_TEST),
                                                                   "documented", charts)),
                               ("dangling parent chart", _derived(subjects, first, "no-such-chart", charts))):
            try:
                store.persist(subject)
                fail(f"the entity store accepted a {label}")
            except StoreError:
                refused[label] = True
        if store.issued_count() != before:
            fail("a failed entity persistence consumed an ENT number")
        child = store.persist(_derived(subjects, first, "documented", charts))
        for label, correction, target in (
                ("self-derivation", _derived(subjects, child, "documented", charts), child),
                ("dangling parent in a correction", _derived(subjects, first, "no-such-chart", charts), child),
                ("parent correction removing a referenced chart",
                 dataclasses.replace(subjects[0], charts=subjects[0].charts[1:]), first)):
            revisions = len(store.history(target))
            try:
                store.append_revision(target, correction, label)
                fail(f"the entity store accepted a {label}")
            except StoreError:
                refused[label] = True
            if len(store.history(target)) != revisions:
                fail(f"a refused {label} still wrote a revision")
        store.close()
    return {"classification": "negative_control", "refusals_verified": len(refused), "refused": sorted(refused)}


# ------------------------------------------------------------------ H1

def _times():
    """Every time kind, and both degenerate cases."""

    return {
        "instant": EventTime(TimeKind.INSTANT, TimeUnit.MINUTE, "UTC", "fixture", at="2010-05-12T14:30",
                             birth_time_sensitive=True),
        "closed interval": EventTime(TimeKind.CLOSED_INTERVAL, TimeUnit.MONTH, "UTC", "fixture", start="2010-03",
                                     end="2010-06"),
        "zero-length interval": EventTime(TimeKind.CLOSED_INTERVAL, TimeUnit.DAY, "UTC", "fixture",
                                          start="2010-05-12", end="2010-05-12"),
        "open interval": EventTime(TimeKind.OPEN_INTERVAL, TimeUnit.YEAR, "UTC", "fixture", start="2010"),
        "unbounded": EventTime(TimeKind.OPEN_INTERVAL, None, None, None),
        "fuzzy window": EventTime(TimeKind.FUZZY_WINDOW, TimeUnit.MONTH, "UTC", "fixture", at="2010-05",
                                  tolerance=TimeTolerance(2, TimeUnit.MONTH), window_shape=WindowShape.UNIFORM),
    }


def _assertion(kind, at="2026-01-01T09:00:00Z"):
    certainty = AsserterCertainty.UNSTATED if kind is AsserterKind.SYSTEM_HYPOTHESIS else AsserterCertainty.PROBABLE
    return Assertion(asserter_kind=kind, asserter_reference="synthetic asserter", asserted_at=at, method="constructed",
                     asserter_certainty=certainty)


def _event(entity, time, kind=AsserterKind.USER_RECOLLECTION, context=None, event_class=SEED[4].class_id):
    return EventRecord(entity=entity, event_class=event_class, time=time, assertion=_assertion(kind),
                       provenance=PROVENANCE, data_class=DataClass.SYNTHETIC, assertion_context=context)


def _answer(state, statement="stated reason"):
    return Confirmation(state=state, confirmer_kind=ConfirmerKind.HUMAN_REVIEWER, confirmer_reference="synthetic reviewer",
                        confirmed_at="2026-02-01T09:00:00Z", statement=statement, provenance=PROVENANCE)


def round_trip_mismatches(encode, decode, records) -> int:
    """How many records do not survive encode then decode unchanged."""

    return sum(1 for record in records if decode(encode(record)) != record)


def gate_c_event_model_integrity():
    """H1 structural integrity: the event model, the append-only event store and the EVR issuer (ADR-0115 s5)."""

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "evidence.sqlite"
        entities = EntityStore(path)
        owner = entities.persist(_synthetic_subjects()[0])
        store = EventStore(path)
        records = [_event(owner, time) for time in _times().values()]
        records += [_event(owner, _times()["closed interval"], kind) for kind in AsserterKind
                    if kind is not AsserterKind.USER_RECOLLECTION]
        records.append(_event(owner, _times()["instant"], context=AssertionContext(1, "reported", PROVENANCE),
                              event_class=SEED[20].class_id))
        if round_trip_mismatches(event_to_record, event_from_record, records):
            fail("an event record did not round-trip")
        issued = [store.persist(record) for record in records]
        if [identifier.number for identifier in issued] != list(range(1, len(records) + 1)):
            fail("EVR numbers are not issued 1..n")
        if EventRecordId.from_number(len(records)).number != len(records) or store.event_ids() != issued:
            fail("EVR identifiers or the event listing did not round-trip")
        if [store.load(identifier) for identifier in issued] != records:
            fail("a stored event did not reload equal")
        if entities.issued_count() != 1:
            fail("issuing EVR numbers moved the ENT issuer")
        answers = [_answer(state, "" if state is ConfirmationState.CONFIRMED else "stated reason")
                   for state in ConfirmationState]
        if round_trip_mismatches(confirmation_to_record, confirmation_from_record, answers):
            fail("a confirmation record did not round-trip")
        for answer in answers:
            store.confirm(issued[0], 1, answer)
        if store.confirmations(issued[0]) != [(1, answer) for answer in answers] or \
                store.confirmation_state(issued[0]) is not answers[-1].state:
            fail("confirmations did not round-trip, or the latest answer is not the current state")
        corrected = dataclasses.replace(records[1], time=EventTime(TimeKind.CLOSED_INTERVAL, TimeUnit.MONTH, "UTC",
                                                                   "fixture", start="2010-04", end="2010-06"))
        if store.append_revision(issued[1], corrected, "asserter narrowed the interval") != 2 or \
                [number for number, _event, _reason in store.history(issued[1])] != [1, 2] or \
                store.history(issued[1])[0][1] != records[1]:
            fail("a correction did not append a revision beside the one it supersedes")
        store.confirm(issued[1], 2, _answer(ConfirmationState.CONFIRMED, ""))
        hypothesis = issued[len(_times()) + 2]
        admissible_before = store.validation_input_permitted(hypothesis)
        store.confirm(hypothesis, 1, _answer(ConfirmationState.CONFIRMED, ""))
        if admissible_before or not store.validation_input_permitted(hypothesis):
            fail("a system hypothesis must be inadmissible until a human confirms it, then admissible")
        store.close()
        entities.close()
        reopened = EventStore(path)
        durable = (reopened.issued_count() == len(records)
                   and reopened.persist(_event(owner, _times()["open interval"], event_class=SEED[0].class_id)).number
                   == len(records) + 1
                   and reopened.confirmation_state(issued[1]) is ConfirmationState.CONFIRMED)
        reopened.close()
        if not durable:
            fail("the EVR issuer or the confirmations are not durable across reopening")
    if not registered(SEED[0].class_id) or registered("EV-CAR-" + "999"):
        fail("the class registry admits the wrong identifiers")
    return {"classification": "structural_integrity", "time_kinds": len(set(t.kind for t in _times().values())),
            "time_cases": len(_times()), "asserter_kinds": len(AsserterKind),
            "confirmation_states": len(ConfirmationState), "round_trips": len(records) + len(answers),
            "revisions_checked": 2, "assertion_contexts_checked": 1, "mismatches": 0}


def gate_d_event_store_refusals():
    """Each H1 refusal the WP-E2 contract requires, triggered for real (ADR-0115 s5 AC2 to AC11)."""

    refused = {}

    def refuses(label, action, errors=(StoreError,), reason=""):
        """`action` must raise one of `errors`, and, where several refusals are possible, for `reason`."""

        try:
            action()
        except errors as exc:
            if reason not in str(exc):
                fail(f"{label} was refused for another reason: {exc}")
            refused[label] = True
            return
        fail(f"not refused: {label}")

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "evidence.sqlite"
        entities = EntityStore(path)
        owner = entities.persist(_synthetic_subjects()[0])
        other = entities.persist(_synthetic_subjects()[1])
        store = EventStore(path)
        times = _times()
        anchored = _event(owner, times["instant"], context=AssertionContext(1, "reported", PROVENANCE))
        first = store.persist(anchored)
        store.confirm(first, 1, _answer(ConfirmationState.CONFIRMED, ""))
        for label, sql in (("update an event revision", "UPDATE event_revisions SET reason = 'x'"),
                           ("delete an event revision", "DELETE FROM event_revisions"),
                           ("update a confirmation", "UPDATE event_confirmations SET payload = '{}'"),
                           ("delete a confirmation", "DELETE FROM event_confirmations"),
                           ("lower the EVR issuer", "UPDATE event_issuer SET last_number = 0"),
                           ("delete the EVR issuer", "DELETE FROM event_issuer")):
            refuses(label, lambda sql=sql: store._db.execute(sql), (sqlite3.DatabaseError,))
        record = event_to_record(anchored)
        for level in ("event", "time", "assertion", "assertion_context", "provenance"):
            for key in ("interpretation", "rule_id", "planet", "score", "confidence"):
                planted = event_to_record(anchored)
                target = planted["event"] if level == "event" else planted["event"][level]
                target[key] = 1
                refuses(f"analytical key {key} on the {level}", lambda planted=planted: event_from_record(planted))
        planted = confirmation_to_record(_answer(ConfirmationState.CONFIRMED, ""))
        planted["confirmation"]["score"] = 1
        refuses("analytical key score on a confirmation", lambda: confirmation_from_record(planted))
        planted = confirmation_to_record(_answer(ConfirmationState.CONFIRMED, ""))
        planted["confirmation"]["confirmer_kind"] = "system"
        refuses("a system confirmer", lambda: confirmation_from_record(planted), reason="only a human confirms")
        refuses("a system confirmer in the model",
                lambda: dataclasses.replace(_answer(ConfirmationState.CONFIRMED, ""), confirmer_kind="system"),
                (EventModelError,))
        refuses("non-synthetic event", lambda: event_from_record(
            {"schema": record["schema"], "event": dict(record["event"], data_class="real")}), (ValueError,))
        refuses("unregistered event class", lambda: dataclasses.replace(anchored, event_class="EV-CAR-" + "999"),
                (EventModelError,))
        refuses("system hypothesis with a declared certainty", lambda: dataclasses.replace(
            _assertion(AsserterKind.SYSTEM_HYPOTHESIS), asserter_certainty=AsserterCertainty.CERTAIN),
            (EventModelError,))
        for label, build in (
                ("closed interval ending before it starts", lambda: EventTime(
                    TimeKind.CLOSED_INTERVAL, TimeUnit.YEAR, "UTC", "fixture", start="2011", end="2010")),
                ("value more precise than its stated precision", lambda: EventTime(
                    TimeKind.INSTANT, TimeUnit.YEAR, "UTC", "fixture", at="2010-05-12")),
                ("time value without a timezone", lambda: EventTime(
                    TimeKind.INSTANT, TimeUnit.YEAR, None, "fixture", at="2010")),
                ("fuzzy window without a tolerance", lambda: EventTime(
                    TimeKind.FUZZY_WINDOW, TimeUnit.YEAR, "UTC", "fixture", at="2010")),
                ("birth-time sensitivity without a known hour", lambda: EventTime(
                    TimeKind.INSTANT, TimeUnit.DAY, "UTC", "fixture", at="2010-05-12", birth_time_sensitive=True))):
            refuses(label, build, (EventModelError,))
        event_family = "EVR" + "-"
        for label, bad in (("seven digits", event_family + "0" * 6 + "1"),
                           ("lower-case family", event_family.lower() + "0" * 7 + "1"),
                           ("number zero", event_family + "0" * 8)):
            refuses(f"EVR identifier: {label}", lambda bad=bad: EventRecordId(bad), (IdentifierError,))
        before = store.issued_count()
        for label, bad in (
                ("non-event", "not an event"),
                ("dangling entity", _event(EntityId.from_number(LAST_TEST), times["open interval"])),
                ("dangling context revision", _event(owner, times["open interval"],
                                                     context=AssertionContext(LAST_TEST, "reported", PROVENANCE))),
                ("dangling context chart", _event(owner, times["open interval"],
                                                  context=AssertionContext(1, "no-such-chart", PROVENANCE))),
                ("exact duplicate", anchored),
                ("duplicate under another chart", dataclasses.replace(
                    anchored, assertion_context=AssertionContext(1, "documented", PROVENANCE))),
                ("duplicate with no chart", dataclasses.replace(anchored, assertion_context=None))):
            reason = {"non-event": "only an EventRecord", "dangling entity": "is not in this store",
                      "dangling context revision": "has no revision",
                      "dangling context chart": "is not a chart of"}[label] if "duplicate" not in label else "duplicated"
            refuses(label, lambda bad=bad: store.persist(bad), reason=reason)
        if store.issued_count() != before:
            fail("a refused event persistence consumed an EVR number")
        hypothesis = store.persist(_event(owner, times["fuzzy window"], AsserterKind.SYSTEM_HYPOTHESIS))
        twin = store.persist(_event(owner, times["closed interval"], AsserterKind.SYSTEM_HYPOTHESIS))
        for label, target, correction, reason in (
                ("re-anchoring to another entity", first, dataclasses.replace(anchored, entity=other), "another entity"),
                ("re-anchoring to another chart", first, dataclasses.replace(
                    anchored, assertion_context=AssertionContext(1, "documented", PROVENANCE)), "assertion context"),
                ("changing the asserter", first, dataclasses.replace(
                    anchored, assertion=_assertion(AsserterKind.PUBLIC_RECORD)), "who asserted"),
                ("laundering a system hypothesis", hypothesis, _event(owner, times["fuzzy window"]), "who asserted"),
                ("a correction duplicating another event", twin,
                 _event(owner, times["fuzzy window"], AsserterKind.SYSTEM_HYPOTHESIS), "duplicated")):
            revisions = len(store.history(target))
            refuses(label, lambda target=target, correction=correction: store.append_revision(target, correction, label),
                    reason=reason)
            if len(store.history(target)) != revisions:
                fail(f"a refused {label} still wrote a revision")
        answers = len(store.confirmations(first))
        store.append_revision(first, dataclasses.replace(anchored, time=times["closed interval"]), "certifier correction")
        refuses("confirming a superseded revision",
                lambda: store.confirm(first, 1, _answer(ConfirmationState.CONFIRMED, "")), reason="current revision")
        refuses("confirming a missing event", lambda: store.confirm(EventRecordId.from_number(LAST_TEST), 1,
                                                                    _answer(ConfirmationState.CONFIRMED, "")),
                reason="no such event")
        if len(store.confirmations(first)) != answers or store.confirmation_state(first) is not \
                ConfirmationState.UNCONFIRMED:
            fail("a correction must leave the new revision unconfirmed, and a refused answer writes nothing")
        if store.validation_input_permitted(hypothesis):
            fail("an unconfirmed system hypothesis was admitted as validation input")
        store.confirm(hypothesis, 1, _answer(ConfirmationState.REJECTED))
        if store.validation_input_permitted(hypothesis):
            fail("a rejected event was admitted as validation input")
        refused["unconfirmed or rejected system hypothesis as validation input"] = True
        store.close()
        entities.close()
    return {"classification": "negative_control", "refusals_verified": len(refused), "refused": sorted(refused)}


# ------------------------------------------------------------------ the registry

def registry_rows(text: str) -> tuple:
    """The registry's s3 rows, (identifier, name, group, origin), and each group's stated count."""

    section = text.split("\n## 4.")[0]
    rows, group, stated = [], None, {}
    for line in section.splitlines():
        heading = REGISTRY_GROUP.match(line)
        if heading:
            group = heading.group(1).lower()
            stated[group] = int(heading.group(2))
        elif line.startswith("| EV-CAR-"):
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            rows.append((cells[0], cells[1].strip("`"), group, cells[5]))
    return rows, stated


def seed_mismatches(seed, rows) -> int:
    """Positions where the seed and the registry disagree, plus any difference in length."""

    code = [(entry.class_id, entry.name, entry.group, entry.origin.value) for entry in seed]
    return sum(1 for left, right in zip(code, rows) if left != right) + abs(len(code) - len(rows))


def gate_e_event_class_registry():
    """The seed is exactly the registry's s3 rows (ADR-0113 s2 C1; ADR-0115 s3)."""

    rows, stated = registry_rows((ROOT / REGISTRY_PATH).read_text(encoding="utf-8"))
    counted = {}
    for _identifier, _name, group, _origin in rows:
        counted[group] = counted.setdefault(group, 0) + 1
    if counted != stated:
        fail(f"the registry's group headings {stated} disagree with its rows {counted}")
    mismatches = seed_mismatches(SEED, rows)
    if mismatches:
        fail(f"the event-class seed differs from the registry at {mismatches} position(s)")
    origins = [row[3] for row in rows]
    return {"classification": "registry_conformance", "registry": REGISTRY_PATH, "classes": len(rows),
            "groups": len(stated), "origin_model": origins.count("MODEL"),
            "origin_proposed_addition": origins.count("PROPOSED-ADDITION"), "mismatches": mismatches}


# ------------------------------------------------------------------ negative controls

def gate_f_negative_controls():
    """Every comparator above rejects a planted wrong function, so none of them is vacuous."""

    controls = {}
    owner = EntityId.from_number(1)
    records = [_event(owner, time) for time in _times().values()]

    def drop_tolerance(record):
        """Lossy but valid: a fuzzy window comes back as a bare instant."""

        data = event_to_record(record)
        time = data["event"]["time"]
        if time["kind"] == TimeKind.FUZZY_WINDOW.value:
            time["kind"], time["tolerance"] = TimeKind.INSTANT.value, None
            time["window_shape"] = WindowShape.UNSTATED.value
        return data

    def coarsen_precision(record):
        data = event_to_record(record)
        time = data["event"]["time"]
        if time["kind"] == TimeKind.CLOSED_INTERVAL.value and time["precision"] == TimeUnit.MONTH.value:
            time["precision"], time["start"], time["end"] = TimeUnit.YEAR.value, "2010", "2010"
        return data

    for label, encode in (("serializer that drops a tolerance", drop_tolerance),
                          ("serializer that coarsens a precision", coarsen_precision)):
        if round_trip_mismatches(encode, event_from_record, records) == 0:
            fail(f"the round-trip comparator accepted a {label}")
        controls[label] = True
    rows, _stated = registry_rows((ROOT / REGISTRY_PATH).read_text(encoding="utf-8"))
    for label, planted in (("seed missing a class", SEED[1:]), ("seed with an extra class", SEED + (SEED[0],)),
                           ("seed with a renamed class", (dataclasses.replace(SEED[0], name="first_job"),) + SEED[1:]),
                           ("seed in another order", (SEED[1], SEED[0]) + SEED[2:])):
        if seed_mismatches(planted, rows) == 0:
            fail(f"the registry comparator accepted a {label}")
        controls[label] = True
    hypothesis = _event(owner, _times()["fuzzy window"], AsserterKind.SYSTEM_HYPOTHESIS)
    for label, permissive in (("admit everything", lambda record, state: True),
                              ("ignore the asserter", lambda record, state: state is not ConfirmationState.REJECTED)):
        if permissive(hypothesis, ConfirmationState.UNCONFIRMED) == validation_input_permitted(
                hypothesis, ConfirmationState.UNCONFIRMED):
            fail(f"the admissibility check cannot tell the real rule from one that would {label}")
        controls[f"admissibility rule that would {label}"] = True
    return {"classification": "negative_control", "controls_rejected": len(controls), "controls": sorted(controls)}


# ------------------------------------------------------------------ H2

def _ledger_world(path):
    """A synthetic entity, and an event store, in one database."""

    entities = EntityStore(path)
    owner = entities.persist(_synthetic_subjects()[0])
    events = EventStore(path)
    return entities, events, owner


def _answered(events, owner, day, state=ConfirmationState.CONFIRMED, kind=AsserterKind.USER_RECOLLECTION,
              event_class=SEED[0].class_id):
    identifier = events.persist(_event(owner, EventTime(TimeKind.INSTANT, TimeUnit.DAY, "UTC", "fixture",
                                                        at=f"2010-01-{day:02d}"), kind, event_class=event_class))
    if state is not None:
        events.confirm(identifier, 1, _answer(state, "" if state is ConfirmationState.CONFIRMED else "stated reason"))
    return identifier


def _protocol(holdout, minimum_n):
    return Protocol(holdout=holdout, event_classes=(SEED[0].class_id,), hypotheses=("synthetic hypothesis",),
                    rule_references=(), development_set="entries outside the holdout", hypothesis_count=1,
                    event_count=4, multiple_comparison_method="Bonferroni", effect_size_measures=("risk difference",),
                    negative_controls=("events shifted to random dates",), replication="not feasible: synthetic",
                    minimum_n=minimum_n, provenance=PROVENANCE, data_class=DataClass.SYNTHETIC)


def gate_g_ledger_integrity():
    """H2 structural integrity: admission, elicitation, correction, decomposable counts and the holdout (ADR-0116 s5)."""

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "evidence.sqlite"
        entities, events, owner = _ledger_world(path)
        ledger = HistoricalLedger(path)
        confirmed = [_answered(events, owner, day) for day in range(1, 9)]
        partial = _answered(events, owner, 9, ConfirmationState.PARTIALLY_CONFIRMED, event_class=SEED[4].class_id)
        rejected = _answered(events, owner, 10, ConfirmationState.REJECTED, AsserterKind.SYSTEM_HYPOTHESIS)
        elicitations = list(Elicitation)
        for index, identifier in enumerate(confirmed + [partial, rejected]):
            ledger.admit(identifier, elicitations[index % len(elicitations)], PROVENANCE)
        audit = ledger.read(Purpose.AUDIT)
        if [entry.outcome for entry in audit].count(Outcome.REJECTED) != 1 or len(audit) != 10:
            fail("the ledger did not admit every answered event with its outcome, rejections included")
        if any(entry_from_record(entry_to_record(entry)) != entry for entry in audit):
            fail("a ledger entry did not round-trip")
        counts = ledger.counts(Purpose.AUDIT)
        for axis in ("event_class", "elicitation", "outcome"):
            parts = [set(members) for members in counts[axis].values()]
            if set().union(*parts) != set(counts["total"]) or sum(len(part) for part in parts) != len(counts["total"]):
                fail(f"the {axis} partition does not decompose the total")
        events.append_revision(partial, dataclasses.replace(events.load(partial), time=EventTime(
            TimeKind.INSTANT, TimeUnit.DAY, "UTC", "fixture", at="2011-02-01")), "recalled 2011")
        events.confirm(partial, 2, _answer(ConfirmationState.CONFIRMED, ""))
        second = ledger.correct(partial, Elicitation.VOLUNTEERED, PROVENANCE, "event corrected and re-answered")
        history = ledger.history(Purpose.AUDIT, partial)
        if len(history) != 2 or history[1][2] != history[0][0] or history[1][0] != second or \
                history[0][1].event_revision != 1 or history[1][1].event_revision != 2:
            fail("a correction did not append a superseding entry beside the one it supersedes")
        number = ledger.freeze_and_select("the eight confirmed entries", confirmed, 3)
        holdout = ledger.holdout(number)
        if not ledger.reproduces(number) or holdout_from_record(holdout_to_record(holdout)) != holdout:
            fail("the holdout does not reproduce from its own record")
        if ordered_selection(holdout.seed, holdout.members, holdout.size) != holdout.selected or \
                content_hash(holdout.members) != holdout.content_hash or ledger.protected() != set(holdout.selected):
            fail("the recorded selection, hash or protection disagrees with the procedure")
        development = {entry.event for entry in ledger.read(Purpose.DEVELOPMENT)}
        if development & set(holdout.selected) or len(development) != 10 - holdout.size:
            fail("a development read saw a protected entry")
        registered = _protocol(number, 3)
        protocol_number = ledger.register_protocol(registered)
        if ledger.protocol(protocol_number) != registered or \
                protocol_from_record(protocol_to_record(registered)) != registered:
            fail("a protocol did not round-trip")
        served = {entry.event for entry in ledger.read(Purpose.PROTECTED_VALIDATION, protocol_number)}
        if served != set(holdout.selected):
            fail("protected validation did not serve exactly the holdout")
        log = ledger.access_log()
        if [row[3] for row in log] != [True] * 5 or log[2][5] != "granted: history" or leakage_findings(path) != []:
            fail("a clean run was not logged as granted reads with no leakage")
        ledger.close()
        events.close()
        entities.close()
        reopened = HistoricalLedger(path)
        durable = reopened.reproduces(number) and reopened.holdout(number) == holdout and \
            len(reopened.access_log()) == len(log)
        reopened.close()
        if not durable:
            fail("the ledger, holdout or access log is not durable across reopening")
    return {"classification": "structural_integrity", "entries_admitted": 10, "outcomes": len(Outcome),
            "elicitation_kinds": len(Elicitation), "count_axes": 3, "corrections_checked": 1, "holdout_members": 8,
            "holdout_selected": 3, "protocols_checked": 1, "access_rows_checked": len(log), "mismatches": 0}


def gate_h_ledger_refusals():
    """Each H2 refusal the WP-E3 contract requires, triggered for real (ADR-0116 s5 AC1 to AC12)."""

    refused = {}

    def refuses(label, action, errors=(LedgerError,), reason=""):
        try:
            action()
        except errors as exc:
            if reason not in str(exc):
                fail(f"{label} was refused for another reason: {exc}")
            refused[label] = True
            return
        fail(f"not refused: {label}")

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "evidence.sqlite"
        entities, events, owner = _ledger_world(path)
        ledger = HistoricalLedger(path)
        members = [_answered(events, owner, day) for day in range(1, 7)]
        extra = [_answered(events, owner, day) for day in range(7, 9)]
        rejected = _answered(events, owner, 9, ConfirmationState.REJECTED)
        unanswered = _answered(events, owner, 10, None)
        unconfirmed = _answered(events, owner, 11, ConfirmationState.UNCONFIRMED)
        for identifier in members + extra + [rejected]:
            ledger.admit(identifier, Elicitation.VOLUNTEERED, PROVENANCE)
        refuses("admitting an unanswered event", lambda: ledger.admit(unanswered, Elicitation.VOLUNTEERED, PROVENANCE),
                reason="no human answer")
        refuses("admitting an event answered unconfirmed",
                lambda: ledger.admit(unconfirmed, Elicitation.VOLUNTEERED, PROVENANCE), reason="no human answer")
        refuses("admitting an event twice", lambda: ledger.admit(members[0], Elicitation.VOLUNTEERED, PROVENANCE),
                reason="already")
        refuses("admitting without an elicitation", lambda: ledger.admit(unanswered, None, PROVENANCE),
                reason="elicited")
        refuses("a correction that changes nothing",
                lambda: ledger.correct(members[0], Elicitation.VOLUNTEERED, PROVENANCE, "no change"),
                reason="change something")
        refuses("a correction with no reason",
                lambda: ledger.correct(members[0], Elicitation.PROMPTED_FOR_NULL_PERIOD, PROVENANCE, " "),
                reason="reason")
        entry = ledger.read(Purpose.AUDIT, event_id=members[0])[0]
        for key in ("interpretation", "rule_id", "planet", "score", "confidence"):
            planted = entry_to_record(entry)
            planted["entry"][key] = 1
            refuses(f"analytical key {key} on a ledger entry", lambda planted=planted: entry_from_record(planted),
                    reason="refused")
            planted = protocol_to_record(_protocol(1, 1))
            planted["protocol"][key] = 1
            refuses(f"analytical key {key} on a protocol", lambda planted=planted: protocol_from_record(planted),
                    reason="refused")
        refuses("a non-synthetic ledger entry", lambda: dataclasses.replace(entry, data_class="real"),
                reason="synthetic")
        refuses("a protocol citing rules before RUL exists", lambda: dataclasses.replace(
            _protocol(1, 1), rule_references=("a rule",)), reason="RUL")
        refuses("a protocol whose hypothesis count disagrees", lambda: dataclasses.replace(
            _protocol(1, 1), hypothesis_count=2), reason="hypothesis_count")
        refuses("a protocol with no minimum N", lambda: dataclasses.replace(_protocol(1, 1), minimum_n=0),
                reason="minimum_n")
        refuses("a protocol naming no locked holdout", lambda: ledger.register_protocol(_protocol(1, 1)),
                reason="locked holdout")
        refuses("a rejected entry in an eligible set",
                lambda: ledger.freeze_and_select("bad", members[:2] + [rejected], 1), reason="not a confirmed")
        refuses("an event outside the ledger in an eligible set",
                lambda: ledger.freeze_and_select("bad", members[:2] + [unanswered], 1), reason="not a confirmed")
        number = ledger.freeze_and_select("six", members, 3)
        holdout = ledger.holdout(number)
        for label, again in (("refreezing the same set", members), ("refreezing it reordered", members[::-1]),
                             ("refreezing a subset", members[:2]), ("refreezing a superset", members + extra),
                             ("refreezing an overlapping set", members[5:] + extra)):
            refuses(label, lambda again=again: ledger.freeze_and_select("again", again, 1), reason="frozen set")
        if ledger.holdout(number) != holdout or ledger.protected() != set(holdout.selected):
            fail("a refused reselection changed the holdout or its protection")
        refuses("a second selection row for a frozen set", lambda: ledger._db.execute(
            "INSERT INTO holdouts (set_number, after_access, payload) VALUES (1, 0, '{}')"), (sqlite3.IntegrityError,))
        short = ledger.register_protocol(_protocol(number, holdout.size + 1))
        for table in ("ledger_entries", "eligible_sets", "eligible_members", "holdouts", "protected_events",
                      "protocols", "access_log"):
            if not ledger._db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]:
                fail(f"{table} is empty, so a refused update or delete of it would prove nothing")
        for table, column in (("ledger_entries", "reason"), ("eligible_sets", "payload"),
                              ("eligible_members", "set_number"), ("holdouts", "payload"),
                              ("protected_events", "holdout_number"), ("protocols", "payload"),
                              ("access_log", "note")):
            for verb, sql in (("update", f"UPDATE {table} SET {column} = {column}"), ("delete", f"DELETE FROM {table}")):
                refuses(f"{verb} {table}", lambda sql=sql: ledger._db.execute(sql), (sqlite3.DatabaseError,),
                        reason="append-only")
        logged = len(ledger.access_log())
        for purpose in sorted(EXCLUDED_FROM_PROTECTED, key=lambda item: item.value):
            refuses(f"a {purpose.value} read of a protected entry",
                    lambda purpose=purpose: ledger.read(purpose, event_id=holdout.selected[0]), reason="not available")
        refuses("a read with no declared purpose", lambda: ledger.read(None), reason="Purpose")
        refuses("protected validation with no protocol", lambda: ledger.read(Purpose.PROTECTED_VALIDATION),
                reason="registered protocol")
        refuses("protected validation under an unregistered protocol",
                lambda: ledger.read(Purpose.PROTECTED_VALIDATION, LAST_TEST), reason="no protocol")
        refuses("protected validation below the protocol's minimum N",
                lambda: ledger.read(Purpose.PROTECTED_VALIDATION, short), reason="minimum N")
        refuses("an audit read naming a protocol", lambda: ledger.read(Purpose.AUDIT, short), reason="names no protocol")
        # A history read is a ledger read (CEO HOLD on PR #50, defect 1).
        for purpose in sorted(EXCLUDED_FROM_PROTECTED, key=lambda item: item.value):
            refuses(f"a {purpose.value} history read of a protected entry",
                    lambda purpose=purpose: ledger.history(purpose, holdout.selected[0]), reason="not available")
        refuses("a history read with no declared purpose", lambda: ledger.history(None, members[0]), reason="Purpose")
        refuses("a history read naming no event", lambda: ledger.history(Purpose.AUDIT, None), reason="names one event")
        # A malformed request is a logged refusal, never an escape (CEO HOLD on PR #50, defect 2).
        for label, call in (("an event named by text", lambda: ledger.read(Purpose.AUDIT, None, members[0].value)),
                            ("a protocol named by text", lambda: ledger.read(Purpose.PROTECTED_VALIDATION, "1")),
                            ("a protocol named by a bool", lambda: ledger.read(Purpose.PROTECTED_VALIDATION, True)),
                            ("a protocol number beyond 64 bits",
                             lambda: ledger.read(Purpose.PROTECTED_VALIDATION, 2 ** 70))):
            refuses(f"a read with {label}", call, reason="refused")

        def broken(*_args):
            raise RuntimeError("planted failure")

        ledger._visible = broken
        refuses("an unexpected failure while deciding a read", lambda: ledger.read(Purpose.AUDIT),
                reason="malformed request refused")
        del ledger._visible
        log = ledger.access_log()
        if len(log) != logged + 20 or any(row[3] for row in log[logged:]) or \
                log[logged + 4][1] != "undeclared" or log[logged + 13][1] != "undeclared" or \
                any(row[2] is not None for row in log[logged + 15:logged + 19]):
            fail("a refused ledger read was not logged as refused, with its declared purpose and protocol")
        if leakage_findings(path) != []:
            fail("refused reads were reported as leakage")
        # ADR-0152 D5: pre-selection exposure. Served for an excluded purpose before a freeze = ineligible, across a
        # correction; a refused (attempted) read and an audit read do not expose; a refused freeze writes nothing.
        viewed, corrected, attempted, audited = (_answered(events, owner, day) for day in range(12, 16))
        for identifier in (viewed, corrected, attempted, audited):
            ledger.admit(identifier, Elicitation.VOLUNTEERED, PROVENANCE)
        rows_before = [ledger._db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                       for table in ("eligible_sets", "eligible_members", "holdouts", "protected_events")]
        for purpose in sorted(EXCLUDED_FROM_PROTECTED, key=lambda item: item.value):
            ledger.read(purpose, event_id=viewed)
        refuses("freezing an event served for development, selection, tuning or rectification",
                lambda: ledger.freeze_and_select("exposed", (viewed, audited), 1), reason=viewed.value)
        ledger.read(Purpose.DEVELOPMENT, event_id=corrected)
        ledger.correct(corrected, Elicitation.PROMPTED_FOR_NULL_PERIOD, PROVENANCE, "synthetic correction")
        refuses("freezing a corrected event served for development before its correction",
                lambda: ledger.freeze_and_select("corrected", (corrected,), 1), reason=corrected.value)
        if rows_before != [ledger._db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                           for table in ("eligible_sets", "eligible_members", "holdouts", "protected_events")]:
            fail("a freeze refused for pre-selection exposure wrote a row")
        refuses("a development read naming a protocol (an attempted, refused read)",
                lambda: ledger.read(Purpose.DEVELOPMENT, short, attempted), reason="names no protocol")
        ledger.read(Purpose.AUDIT, event_id=audited)
        clean = ledger.freeze_and_select("attempted and audited", (attempted, audited), 2)
        if set(ledger.holdout(clean).selected) != {attempted, audited}:
            fail("an attempted (refused) read or an audit read made an event ineligible")
        # Last, because it plants a raw row: one entry can be superseded only once, so history cannot fork.
        first_entry = ledger.history(Purpose.AUDIT, members[0])[0][0]
        ledger._db.execute("INSERT INTO ledger_entries (event_id, supersedes, payload, reason) VALUES (?, ?, '{}', 'x')",
                           (members[1].value, first_entry))
        refuses("a second entry superseding the same entry", lambda: ledger._db.execute(
            "INSERT INTO ledger_entries (event_id, supersedes, payload, reason) VALUES (?, ?, '{}', 'x')",
            (members[2].value, first_entry)), (sqlite3.IntegrityError,))
        ledger.close()
        events.close()
        entities.close()
    return {"classification": "negative_control", "refusals_verified": len(refused), "refused": sorted(refused)}


#: Fixed, ordered candidate seeds for the "another seed" control. The first whose hash order selects a different set
#: from the real one is used, so the planted record is wrong by construction, whatever seed the store drew.
OTHER_SEEDS = tuple(f"{index:064x}" for index in range(64))


def record_reproduces(holdout):
    """Gate I's reproduction check on a holdout record alone: the procedure, set hash, selection and its hash."""

    return (holdout.procedure == PROCEDURE and holdout.content_hash == content_hash(holdout.members)
            and ordered_selection(holdout.seed, holdout.members, holdout.size) == holdout.selected
            and holdout.selection_hash == selection_hash(holdout.selected))


def planted_selections(holdout):
    """Two holdout records that are wrong by construction, each internally consistent except in its selection.

    - Another seed: the recorded selection is kept, and the seed is replaced by the first fixed candidate whose hash
      order selects a different set.
    - A fixed identifier order: the first `size` members by identifier, or the last `size` where the first equal the
      real selection. With at least twice `size` members the two are disjoint, so one of them always differs. Its
      selection hash is recomputed, so only the ordering can expose it.

    Built with the real procedure, independently of `record_reproduces`, so a broken check cannot shape its own
    controls. Fails, rather than plant a correct record, if no wrong one exists.
    """

    members = tuple(sorted(holdout.members))
    other = next((seed for seed in OTHER_SEEDS if seed != holdout.seed
                  and ordered_selection(seed, members, holdout.size) != holdout.selected), None)
    if other is None:
        fail("no candidate seed selects a different set, so the another-seed control would prove nothing")
    if 2 * holdout.size > len(members):
        fail("the fixed-order control needs at least twice the selection size in members")
    fixed = members[:holdout.size] if members[:holdout.size] != holdout.selected else members[-holdout.size:]
    return (("another seed", dataclasses.replace(holdout, seed=other)),
            ("a fixed identifier order instead of the hash order",
             dataclasses.replace(holdout, selected=fixed, selection_hash=selection_hash(fixed))))


def gate_i_holdout_leakage():
    """The holdout re-derives from its record, and the leakage check flags every planted leak (H2 s5, s8)."""

    controls = {}
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "evidence.sqlite"
        entities, events, owner = _ledger_world(path)
        ledger = HistoricalLedger(path)
        members = [_answered(events, owner, day) for day in range(1, 11)]
        for identifier in members:
            ledger.admit(identifier, Elicitation.PROMPTED_FOR_NULL_PERIOD, PROVENANCE)
        # ADR-0152 D5: a development read before the freeze would expose every member and make it ineligible, so
        # the clean path freezes first; the development read after the freeze must exclude the protected entries.
        number = ledger.freeze_and_select("ten", members, 4)
        holdout = ledger.holdout(number)
        developed = {entry.event for entry in ledger.read(Purpose.DEVELOPMENT)}
        if developed & set(holdout.selected) or developed != set(members) - set(holdout.selected):
            fail("a development read after the freeze served a protected entry, or withheld an unprotected one")
        protocol_number = ledger.register_protocol(_protocol(number, 4))
        ledger.read(Purpose.PROTECTED_VALIDATION, protocol_number)
        if not ledger.reproduces(number) or not record_reproduces(holdout) or leakage_findings(path) != []:
            fail("a clean holdout did not reproduce, or a clean log reported leakage")
        # ADR-0152 D5, L5: an older store froze an event served for tuning before the freeze. Emulated by disabling
        # the freeze-time eligibility check for one freeze; the audit must flag it and disqualify the holdout.
        exposed = _answered(events, owner, 11)
        ledger.admit(exposed, Elicitation.PROMPTED_FOR_NULL_PERIOD, PROVENANCE)
        ledger.read(Purpose.TUNING, event_id=exposed)
        eligibility = HistoricalLedger.__dict__["_refuse_exposed"]
        HistoricalLedger._refuse_exposed = lambda self, members, before: None
        try:
            legacy = ledger.freeze_and_select("legacy", (exposed,), 1)
        finally:
            HistoricalLedger._refuse_exposed = eligibility
        legacy_findings = leakage_findings(path)
        if not any(finding.startswith(f"L5 holdout {legacy}:") and exposed.value in finding and "tuning" in finding
                   for finding in legacy_findings) or any(f"holdout {number}:" in finding for finding in legacy_findings):
            fail("the leakage check missed the pre-freeze exposure (L5), or flagged the clean holdout")
        controls["planted leak flagged: a holdout member served for tuning before its freeze (L5)"] = True
        try:
            ledger.register_protocol(_protocol(legacy, 1))
        except LedgerError as exc:
            if "disqualified" not in str(exc):
                fail(f"a protocol on the exposed holdout was refused for another reason: {exc}")
        else:
            fail("a protocol was registered against a holdout disqualified by pre-freeze exposure")
        if not ledger.reproduces(legacy):
            fail("disqualification erased or altered the exposed holdout's record")
        controls["protocol registration on a pre-freeze-exposed holdout refused, its record kept"] = True
        for label, planted in planted_selections(holdout):
            if record_reproduces(planted):
                fail(f"the reproduction check accepted a selection from {label}")
            controls[f"selection from {label} rejected"] = True
        outside = sorted(set(members) - set(holdout.selected))[0].value
        db = ledger._db
        for purpose in sorted(EXCLUDED_FROM_PROTECTED, key=lambda item: item.value):
            db.execute("INSERT INTO access_log (purpose, protocol_number, granted, served, note) "
                       "VALUES (?, NULL, 1, ?, 'planted')", (purpose.value, json.dumps([holdout.selected[0].value])))
        db.execute("INSERT INTO access_log (purpose, protocol_number, granted, served, note) "
                   "VALUES ('protected_validation', ?, 1, '[]', 'planted')", (LAST_TEST,))
        db.execute("INSERT INTO access_log (purpose, protocol_number, granted, served, note) "
                   "VALUES ('protected_validation', ?, 1, ?, 'planted')", (protocol_number, json.dumps([outside])))
        db.execute("INSERT INTO access_log (purpose, protocol_number, granted, served, note) "
                   "VALUES ('undeclared', NULL, 1, '[]', 'planted')")
        (last,) = db.execute("SELECT MAX(access_number) FROM access_log").fetchone()
        late = db.execute("INSERT INTO protocols (holdout_number, after_access, payload) VALUES (?, ?, '{}')",
                          (number, last + 1)).lastrowid
        db.execute("INSERT INTO access_log (purpose, protocol_number, granted, served, note) "
                   "VALUES ('protected_validation', ?, 1, '[]', 'planted')", (late,))
        findings = leakage_findings(path)
        planted_leaks = [(f"protected entry served for {purpose.value}", "L1", f"served for {purpose.value}")
                         for purpose in sorted(EXCLUDED_FROM_PROTECTED, key=lambda item: item.value)]
        planted_leaks += [("protected validation with no protocol", "L2", "no registered protocol"),
                          ("protected validation before its protocol", "L2", f"before protocol {late}"),
                          ("protected validation outside its holdout", "L3", outside),
                          ("a granted read with no declared purpose", "L4", "no declared purpose")]
        for label, code, fragment in planted_leaks:
            if not any(finding.startswith(code) and fragment in finding for finding in findings):
                fail(f"the leakage check missed a planted leak: {label}")
            controls[f"planted leak flagged: {label}"] = True
        ledger.close()
        events.close()
        entities.close()
    paths = leakage_path_controls()
    return {"classification": "negative_control", "controls_rejected": len(controls), "controls": sorted(controls),
            "holdout_members": len(members), "holdout_selected": 4, "path_controls": paths}


#: ADR-0153 C (AS-05): directory names legal on this platform and reserved, or significant, in URI syntax.
LEAKAGE_PATH_NAMES = ["plain", "with space", "hash#dir", "pct%20dir", "pct%dir", "amp&dir", "semi;dir", "eq=dir",
                      "at@dir", "plus+dir", "bang!dir", "dollar$dir", "quote'dir", "paren(dir)", "comma,dir",
                      "brackets[1]", "tilde~dir", "accent\u00e4dir"]
if sys.platform != "win32":
    LEAKAGE_PATH_NAMES += ["q?dir", "star*dir", "colon:dir"]
#: Where an unencoded URI would resolve instead, relative to the name's parent folder.
LEAKAGE_DECOYS = {"hash#dir": "hash", "pct%20dir": "pct dir/evidence.sqlite", "q?dir": "q"}


def _marked_ledger(path, planted):
    """A synthetic, otherwise empty ledger whose audit marker is `planted` granted reads with no declared purpose."""

    path.parent.mkdir(parents=True, exist_ok=True)
    store = HistoricalLedger(path)
    for _ in range(planted):
        store._db.execute("INSERT INTO access_log (purpose, protocol_number, granted, served, note) "
                          "VALUES ('undeclared', NULL, 1, '[]', 'synthetic marker')")
    store.close()


def leakage_path_controls():
    """ADR-0153 C (AS-05): the leakage audit reads the intended database, read-only, on every legal path name, against a
    decoy holding the opposite marker wherever an unencoded URI would resolve; a missing file is refused and not
    created. Synthetic markers only."""

    import engine.evidence.ledger as ledger_module

    checked = []
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        for index, name in enumerate(LEAKAGE_PATH_NAMES):
            for intended, decoy in ((1, 0), (0, 1)):
                base = root / f"{index}-{intended}"
                path = base / name / "evidence.sqlite"
                _marked_ledger(path, intended)
                if name in LEAKAGE_DECOYS:
                    _marked_ledger(base / LEAKAGE_DECOYS[name], decoy)
                found = [finding for finding in leakage_findings(path) if finding.startswith("L4 ")]
                if len(found) != intended:
                    fail(f"AS-05: the leakage audit of {name!r} read another database (L4 findings {found})")
            checked.append(name)
        for name in ("missing", "missing#dir", "missing%20dir"):
            base = root / "absent" / name
            base.mkdir(parents=True)
            before = sorted(root.rglob("*"))
            try:
                leakage_findings(base / "evidence.sqlite")
            except sqlite3.OperationalError:
                pass
            else:
                fail(f"AS-05: the leakage audit opened a missing database at {name!r}")
            if sorted(root.rglob("*")) != before:
                fail(f"AS-05: the leakage audit of a missing database at {name!r} created a file")
        path = root / "ro" / "hash#dir" / "evidence.sqlite"
        _marked_ledger(path, 1)
        opened = []
        real = sqlite3.connect

        class _Recorder:
            def __getattr__(self, attribute):
                return getattr(sqlite3, attribute)

            @staticmethod
            def connect(*args, **kwargs):
                opened.append((args, kwargs))
                return real(*args, **kwargs)

        ledger_module.sqlite3 = _Recorder()
        try:
            leakage_findings(path)
        finally:
            ledger_module.sqlite3 = sqlite3
        uri = opened[0][0][0]
        if not (opened[0][1].get("uri") is True and uri.startswith("file:") and uri.endswith("?mode=ro")):
            fail(f"AS-05: the leakage audit did not open a read-only file URI: {uri!r}")
        connection = real(uri, uri=True)
        try:
            if Path(connection.execute("PRAGMA database_list").fetchone()[2]).resolve() != path.resolve():
                fail("AS-05: the audit URI names another file")
            connection.execute("INSERT INTO access_log (purpose, protocol_number, granted, served, note) "
                               "VALUES ('undeclared', NULL, 1, '[]', 'write attempt')")
        except sqlite3.OperationalError:
            pass
        else:
            fail("AS-05: the audit URI accepted a write")
        finally:
            connection.close()
    return {"names": checked, "decoys": sorted(LEAKAGE_DECOYS.keys() & set(checked)),
            "missing_refused_not_created": 3, "read_only": True, "negative_control_verified": True}


# ------------------------------------------------------------------ H4 (ADR-0119)

CALC = Provenance(profile_name="parashari_lahiri", ayanamsa_mode=1, frame="sidereal", house_system="W",
                  node_policy="mean", ephemeris_mode="swieph")
#: One different value for every field of the frozen Provenance (ADR-0119 AC11).
PROVENANCE_VARIANTS = {"profile_name": "kp_krishnamurti", "ayanamsa_mode": 5, "frame": "tropical",
                       "house_system": "P", "node_policy": "true", "ephemeris_mode": "moseph", "time_basis": "TT"}
CERTIFIER_HASH = "c" * 64


#: The registry's synthetic fixture rules the H4 gates register (ADR-0121: rules come only from the pinned registry).
PARASHARI_KEY, KP_KEY = "synthetic.parashari.tenth-lord-in-tenth", "synthetic.kp.tenth-cusp-sublord"
#: The fixture rule published under two named variants.
VARIANTS_KEY = "synthetic.parashari.moon-in-fourth"


def _rule_spec(school, strength="as declared by the synthetic source"):
    """A RuleSpec for model-level refusals only; it is never registered."""

    return RuleSpec(school=school, content_hash=CERTIFIER_HASH, knowledge_snapshot_hash="d" * 64,
                    declared_strength=strength, variant="base", provenance=PROVENANCE, data_class=DataClass.SYNTHETIC)


class _EvidenceWorld:
    """Builds synthetic items for one entity and the rule versions a gate registered in its own store."""

    def __init__(self, owner, label, rules):
        self.owner, self.label, self.rules = owner, label, rules

    def lineage(self, facts, provenance=CALC, inputs_complete=True, derivations_complete=True):
        return Lineage(inputs=tuple(CalculatedInput(fact=fact, provenance=provenance) for fact in facts),
                       inputs_complete=inputs_complete, derivations_complete=derivations_complete)

    def item(self, system=ProducingSystem.PARASHARI, facts=("Moon longitude",), **changes):
        rule = self.rules[system]
        base = EvidenceItem(
            entity=self.owner, domain=Domain.JATAKA, question=None, producing_system=system,
            rule=RuleReference(rule=rule.rule, version=rule.version, variant=rule.spec.variant),
            declared_strength=rule.spec.declared_strength,
            measured_reliability=None, lineage=self.lineage(facts),
            chart=ChartReference(entity_revision=1, chart_label=self.label),
            chart_context=ChartContext(varga="D1", planets=("Moon",), houses=(10,), signs=(4,), significators=()),
            timing=TimingContext(kind=TimingKind.DASHA, label="synthetic period", start="2010-01-01",
                                 end="2012-12-31"),
            polarity=Polarity.POSITIVE,
            confidence=Confidence(**{name: None for name in CONFIDENCE_COMPONENTS}),
            historical_performance=None, derived_from=(), recomputes=None, provenance=PROVENANCE,
            data_class=DataClass.SYNTHETIC)
        return dataclasses.replace(base, **changes)


def evidence_round_trips(evidence_id, item, serialize=None) -> bool:
    """Gate J's round-trip comparator: the stored form rebuilds exactly the identity and item it was made from."""

    record = (serialize or item_to_record)(evidence_id, item)
    return item_from_record(json.loads(json.dumps(record))) == (evidence_id, item)


def partition_failures(counts, ids) -> list:
    """Gate J's decomposition comparator: every axis's partitions cover the members exactly once."""

    failures = []
    for axis in ("producing_system", "domain", "polarity", "rule"):
        parts = [set(members) for members in counts[axis].values()]
        if set().union(*parts) != set(ids) or sum(len(part) for part in parts) != len(ids):
            failures.append(axis)
    return failures


def gate_j_evidence_integrity():
    """H4 structural integrity: every polarity, supplied and absent uncertainty, rule versions, recomputation,
    decomposable counts, a clean join, and durability (ADR-0119 s5)."""

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "evidence.sqlite"
        store = EvidenceStore(path)
        owner = store.entities.persist(_synthetic_subjects()[0])
        registry = rule_registry.pinned()
        rules = {ProducingSystem.PARASHARI: store.register_rule(registry.rule_version(
                     registry.by_key(PARASHARI_KEY), 1, "base")),
                 ProducingSystem.KP: store.register_rule(registry.rule_version(registry.by_key(KP_KEY), 1, "base"))}
        world = _EvidenceWorld(owner, store.entities.load(owner).charts[0].label, rules)
        supplied = Supplied(value="as supplied by the synthetic source", provenance=PROVENANCE)
        ids = [store.persist(world.item(polarity=polarity)) for polarity in Polarity]
        with_uncertainty = world.item(
            ProducingSystem.KP, facts=("Sun longitude",),
            confidence=Confidence(**{name: (None if name in LATER_PHASE_COMPONENTS else supplied)
                                     for name in CONFIDENCE_COMPONENTS}),
            historical_performance=Performance(value="0", sample_size=12, provenance=PROVENANCE))
        ids.append(store.persist(with_uncertainty))
        ids.append(store.persist(world.item(facts=("Mars longitude",), recomputes=ids[0])))
        second = store.register_rule(registry.rule_version(world.rules[ProducingSystem.PARASHARI].rule, 2, "base"))
        if [rule.version for rule in store.rule_versions(second.rule)] != [1, 2] or \
                rule_from_record(rule_to_record(second)) != second:
            fail("a new rule version did not append beside the first, or did not round-trip")
        for evidence_id in ids:
            if not evidence_round_trips(evidence_id, store.load(evidence_id)):
                fail("an evidence item did not round-trip")
        if [store.load(evidence_id).polarity for evidence_id in ids[:5]] != list(Polarity):
            fail("the five polarities were not all kept")
        loaded = store.load(ids[5])
        if loaded.historical_performance.value != "0" or store.load(ids[0]).historical_performance is not None or \
                loaded.confidence.timing_convergence is not None or loaded.confidence.rule_confidence != supplied:
            fail("supplied and absent uncertainty or performance were not kept apart")
        if store.recomputations(ids[0]) != [ids[6]] or store.load(ids[0]).polarity is not Polarity.POSITIVE:
            fail("a recomputation did not append beside its original")
        counts = store.counts()
        for axis in partition_failures(counts, ids):
            fail(f"the {axis} partition does not decompose the total")
        # Negative controls, invalid by construction (CEO HOLD on PR #54, item 3): each comparator above must
        # reject a planted violation of exactly the property it checks.
        controls = {}

        def lossy(evidence_id, item):
            record = item_to_record(evidence_id, item)
            record["evidence"]["historical_performance"] = None
            return record

        if loaded.historical_performance is None or evidence_round_trips(ids[5], loaded, lossy):
            fail("the round-trip comparator accepted a serializer that drops supplied historical performance")
        controls["a serializer dropping historical performance rejected"] = True
        dropped = {**counts, "polarity": {key: tuple(member for member in members if member != ids[0])
                                          for key, members in counts["polarity"].items()}}
        if ids[0] not in counts["polarity"][Polarity.POSITIVE.value] or partition_failures(dropped, ids) != ["polarity"]:
            fail("the decomposition comparator accepted a partition that loses a member")
        controls["a partition losing a member rejected"] = True
        if set(counts["members"]) != set(ids) or len(store.join(ids)) != len(ids):
            fail("a clean join or the members map lost an item")
        issued = store.issued_count("EVD")
        recorded = store.rule_versions(second.rule)
        try:
            store.issued_count("RUL")
            fail("the evidence store reported a RUL counter; RUL is issued only by the registry (ADR-0121)")
        except StoreError:
            pass
        store.close()
        reopened = EvidenceStore(path)
        durable = reopened.evidence_ids() == ids and reopened.issued_count("EVD") == issued and \
            reopened.load(ids[5]) == loaded and reopened.rule_versions(second.rule) == recorded
        reopened.close()
        if not durable or issued != len(ids):
            fail("the evidence store, its EVD issuer or its recorded rule versions are not durable")
    return {"classification": "structural_integrity", "items_persisted": len(ids), "polarities": len(Polarity),
            "confidence_components": len(CONFIDENCE_COMPONENTS), "rule_versions_checked": 3,
            "recomputations_checked": 1, "count_axes": 4, "mismatches": 0, "controls_rejected": len(controls),
            "controls": sorted(controls)}


def gate_k_evidence_refusals():
    """Each refusal the WP-E4 contract requires, triggered for real, with its reason checked (ADR-0119 s5)."""

    refused = {}

    def refuses(label, action, errors=(EvidenceModelError, StoreError), reason=""):
        try:
            action()
        except errors as exc:
            if reason not in str(exc):
                fail(f"{label} was refused for another reason: {exc}")
            refused[label] = True
            return
        fail(f"not refused: {label}")

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "evidence.sqlite"
        store = EvidenceStore(path)
        owner = store.entities.persist(_synthetic_subjects()[0])
        registry = rule_registry.pinned()
        rules = {ProducingSystem.PARASHARI: store.register_rule(registry.rule_version(
                     registry.by_key(PARASHARI_KEY), 1, "base")),
                 ProducingSystem.KP: store.register_rule(registry.rule_version(registry.by_key(KP_KEY), 1, "base"))}
        world = _EvidenceWorld(owner, store.entities.load(owner).charts[0].label, rules)
        rule = world.rules[ProducingSystem.PARASHARI]
        for label, change, reason in (
                ("a rule school given as text", {"school": "parashari"}, "ProducingSystem"),
                ("a rule content hash that is not SHA-256", {"content_hash": "C" * 64}, "SHA-256"),
                ("a rule with no knowledge snapshot hash", {"knowledge_snapshot_hash": ""}, "SHA-256"),
                ("a rule with no declared strength", {"declared_strength": " "}, "declared_strength"),
                ("a real rule registration", {"synthetic_reference": False}, "synthetic structural references"),
                ("a non-synthetic rule", {"data_class": "real"}, "synthetic")):
            refuses(label, lambda change=change: dataclasses.replace(_rule_spec(ProducingSystem.PARASHARI), **change),
                    reason=reason)
        for key in ("statement", "condition", "apply"):
            planted = rule_to_record(rule)
            planted["rule_version"][key] = "planted"
            refuses(f"rule {key} in a rule-version record", lambda planted=planted: rule_from_record(planted),
                    reason="refused")
        refuses("a rule version claiming another school", lambda: store.register_rule(dataclasses.replace(
            rule, spec=dataclasses.replace(rule.spec, school=ProducingSystem.KP))), reason="school differs")
        for label, change, reason in (
                ("evidence with no entity", {"entity": None}, "ENT entity"),
                ("evidence with question linkage", {"question": "planted"}, "question linkage"),
                ("evidence with no rule", {"rule": None}, "rule cannot be named"),
                ("evidence with measured reliability", {"measured_reliability": "planted"}, "measured reliability"),
                ("evidence with no lineage", {"lineage": None}, "lineage"),
                ("evidence with no chart reference", {"chart": None}, "chart"),
                ("evidence with no timing", {"timing": None}, "timing"),
                ("evidence with an unknown polarity", {"polarity": "mixed"}, "Polarity"),
                ("non-synthetic evidence", {"data_class": "real"}, "synthetic")):
            refuses(label, lambda change=change: world.item(**change), reason=reason)
        refuses("a profile name instead of provenance", lambda: CalculatedInput(fact="Moon", provenance="parashari"),
                reason="profile name alone")
        refuses("a later-phase confidence component", lambda: Confidence(**{
            name: (Supplied(value="x", provenance=PROVENANCE) if name == "timing_convergence" else None)
            for name in CONFIDENCE_COMPONENTS}), reason="later-phase")
        refuses("performance with no sample size", lambda: Performance(value="0", sample_size=0,
                                                                         provenance=PROVENANCE), reason="sample size")
        refuses("a correlated relationship", lambda: Relationship(
            EvidenceId.from_number(1), EvidenceId.from_number(2), DependencyClass.CORRELATED, False, "planted"),
            reason="CORRELATED")
        refuses("an unregistered rule version", lambda: store.persist(world.item(
            rule=RuleReference(rule=rule.rule, version=9, variant="base"))), reason="not registered")
        refuses("a rule from another system", lambda: store.persist(world.item(
            rule=RuleReference(rule=world.rules[ProducingSystem.KP].rule, version=1, variant="base"))),
                reason="isolated")
        refuses("a strength other than the rule's", lambda: store.persist(world.item(declared_strength="planted")),
                reason="declared strength")
        refuses("a chart the entity does not have", lambda: store.persist(world.item(
            chart=ChartReference(entity_revision=1, chart_label="planted"))), reason="is not a chart")
        refuses("a derivation link to no item", lambda: store.persist(world.item(
            derived_from=(EvidenceId.from_number(LAST_TEST),))), reason="no such evidence")
        first = store.persist(world.item())
        second = store.persist(world.item(ProducingSystem.KP, facts=("Sun longitude",)))
        store.relate(first, second)
        for field, value in sorted(PROVENANCE_VARIANTS.items()):
            other = dataclasses.replace(CALC, **{field: value})
            mismatched = store.persist(world.item(ProducingSystem.KP, facts=(f"{field} probe",),
                                                  lineage=world.lineage((f"{field} probe",), provenance=other)))
            refuses(f"a join differing only in {field}", lambda mismatched=mismatched: store.join([first, mismatched]),
                    reason=f"differs in {field};")
            # CEO HOLD on PR #54, item 2: relating is a join and goes through the same rule.
            refuses(f"a relationship differing only in {field}",
                    lambda mismatched=mismatched: store.relate(first, mismatched),
                    reason=f"differ in calculation provenance ({field})")
        # A persisted relationship joining incompatible items is refused when read, however it was written. Each
        # is planted in its own store, so the refusal names exactly the planted field.
        for field in ("profile_name", "time_basis"):
            separate = EvidenceStore(Path(folder) / f"planted_{field}.sqlite")
            entity = separate.entities.persist(_synthetic_subjects()[0])
            planted_rules = {ProducingSystem.PARASHARI: separate.register_rule(registry.rule_version(
                                 registry.by_key(PARASHARI_KEY), 1, "base")),
                             ProducingSystem.KP: separate.register_rule(registry.rule_version(
                                 registry.by_key(KP_KEY), 1, "base"))}
            planted_world = _EvidenceWorld(entity, separate.entities.load(entity).charts[0].label, planted_rules)
            left = separate.persist(planted_world.item())
            right = separate.persist(planted_world.item(ProducingSystem.KP, lineage=planted_world.lineage(
                ("Sun longitude",), provenance=dataclasses.replace(CALC, **{field: PROVENANCE_VARIANTS[field]}))))
            planted = relationship_to_record(Relationship(left, right, DependencyClass.INDEPENDENT, False, "planted"))
            separate._db.execute("INSERT INTO evidence_relationships (first_id, second_id, payload) VALUES (?, ?, ?)",
                                 (left.value, right.value, json.dumps(planted)))
            refuses(f"reading a persisted relationship differing in {field}", separate.relationships,
                    reason=f"differ in calculation provenance ({field})")
            separate.close()
        record = item_to_record(first, store.load(first))
        for key in ("schema", "id"):
            planted = json.loads(json.dumps(record))
            planted.pop(key)
            refuses(f"an evidence record with no {key}", lambda planted=planted: item_from_record(planted),
                    reason="schema version and EVD identity")
        for path in (("evidence",), ("evidence", "lineage"), ("evidence", "confidence")):
            planted = json.loads(json.dumps(record))
            node = planted
            for key in path:
                node = node[key]
            node["score"] = 1
            refuses(f"an analytical key in {'.'.join(path)}", lambda planted=planted: item_from_record(planted),
                    reason="refused")
        for table in ("registered_rule_versions", "evidence_items", "evidence_relationships"):
            if not store._db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]:
                fail(f"{table} is empty, so a refused update or delete of it would prove nothing")
            for verb, sql in (("update", f"UPDATE {table} SET payload = payload"), ("delete", f"DELETE FROM {table}")):
                refuses(f"{verb} {table}", lambda sql=sql: store._db.execute(sql), (sqlite3.DatabaseError,),
                        reason="append-only")
        store.close()
    return {"classification": "negative_control", "refusals_verified": len(refused), "refused": sorted(refused)}


def gate_l_relationships_and_provenance():
    """Relationships from recorded structure, and provenance mismatch on every field; each comparator rejects
    planted wrong ones that are wrong by construction (ADR-0119 AC11, AC12; the ADR-0118 standard)."""

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "evidence.sqlite"
        store = EvidenceStore(path)
        owner = store.entities.persist(_synthetic_subjects()[0])
        registry = rule_registry.pinned()
        rules = {ProducingSystem.PARASHARI: store.register_rule(registry.rule_version(
                     registry.by_key(PARASHARI_KEY), 1, "base")),
                 ProducingSystem.KP: store.register_rule(registry.rule_version(registry.by_key(KP_KEY), 1, "base"))}
        world = _EvidenceWorld(owner, store.entities.load(owner).charts[0].label, rules)
        kp = ProducingSystem.KP
        anchor = store.persist(world.item(facts=("Moon longitude",)))
        child = store.persist(world.item(kp, facts=("Sun longitude",), derived_from=(anchor,)))
        sharing = store.persist(world.item(kp, facts=("Moon longitude",)))
        left = store.persist(world.item(facts=("Saturn",), derived_from=(anchor,)))
        right = store.persist(world.item(kp, facts=("Rahu",), derived_from=(anchor,)))
        independent = store.persist(world.item(kp, facts=("Venus",)))
        missing = store.persist(world.item(kp, facts=("Mars",), lineage=world.lineage(("Mars",),
                                                                                     derivations_complete=False)))
        incomplete = store.persist(world.item(kp, facts=("Mercury",), lineage=world.lineage(("Mercury",),
                                                                                           inputs_complete=False)))
        unverified_root = store.persist(world.item(kp, facts=("Ketu",), lineage=world.lineage(
            ("Ketu",), derivations_complete=False)))
        unverified = store.persist(world.item(kp, facts=("Jupiter",), derived_from=(unverified_root,)))
        same_system = store.persist(world.item(facts=("Lagna",)))
        # CEO HOLD on PR #54, item 1: ancestral inputs and their completeness are part of an item's lineage.
        moon_ancestor = store.persist(world.item(kp, facts=("Moon longitude",)))
        ancestral_sharer = store.persist(world.item(kp, facts=("Mercury longitude",), derived_from=(moon_ancestor,)))
        open_ancestor = store.persist(world.item(kp, facts=("Neptune",), lineage=world.lineage(
            ("Neptune",), inputs_complete=False)))
        ancestral_incomplete = store.persist(world.item(kp, facts=("Uranus",), derived_from=(open_ancestor,)))
        expected = {
            "a recorded derivation link": ((anchor, child), DependencyClass.DERIVED),
            "a shared input": ((anchor, sharing), DependencyClass.SHARED_ORIGIN),
            "a shared ancestor": ((left, right), DependencyClass.SHARED_ORIGIN),
            "positive recorded evidence": ((anchor, independent), DependencyClass.INDEPENDENT),
            "a missing link": ((anchor, missing), DependencyClass.UNKNOWN),
            "incomplete lineage": ((anchor, incomplete), DependencyClass.UNKNOWN),
            "an unverified derivation path": ((anchor, unverified), DependencyClass.UNKNOWN),
            "the same producing system": ((anchor, same_system), DependencyClass.UNKNOWN),
            "an ancestor sharing an input": ((anchor, ancestral_sharer), DependencyClass.SHARED_ORIGIN),
            "an ancestor with incomplete inputs": ((anchor, ancestral_incomplete), DependencyClass.UNKNOWN),
            "a derivation link despite incomplete ancestry": ((open_ancestor, ancestral_incomplete),
                                                              DependencyClass.DERIVED),
        }

        def mismatches(classify):
            return [label for label, (pair, wanted) in expected.items() if classify(*pair) is not wanted]

        real = lambda first, second: store.classify(first, second).dependency
        if mismatches(real):
            fail(f"the classification disagrees with the recorded structure: {mismatches(real)}")
        for pair, _wanted in expected.values():
            store.relate(*pair)
        counts = store.relationship_counts()
        if set(counts["unknown"]) & set(counts["independent"]) or len(counts["independent"]) != 1 or \
                counts["correlated"]:
            fail("an UNKNOWN or CORRELATED relationship was counted as INDEPENDENT")
        ancestral_pairs = {expected["an ancestor sharing an input"][0], expected["an ancestor with incomplete inputs"][0]}
        planted_classifiers = {
            "every pair independent": lambda first, second: DependencyClass.INDEPENDENT,
            "unknown treated as independent": lambda first, second: (
                DependencyClass.INDEPENDENT if real(first, second) is DependencyClass.UNKNOWN else real(first, second)),
            "derivation links ignored": lambda first, second: (
                DependencyClass.UNKNOWN if real(first, second) is DependencyClass.DERIVED else real(first, second)),
            "ancestral lineage ignored": lambda first, second: (
                DependencyClass.INDEPENDENT if (first, second) in ancestral_pairs else real(first, second)),
            "shared origin unrecorded": lambda first, second: (
                DependencyClass.INDEPENDENT if real(first, second) is DependencyClass.SHARED_ORIGIN
                else real(first, second)),
        }
        controls = {}
        for label, classify in planted_classifiers.items():
            if not mismatches(classify):
                fail(f"the relationship check accepted a planted classifier: {label}")
            controls[f"planted classifier rejected: {label}"] = True
        for field, value in sorted(PROVENANCE_VARIANTS.items()):
            other = dataclasses.replace(CALC, **{field: value})
            if provenance_differences(CALC, other) != (field,):
                fail(f"the provenance comparison missed or misnamed {field}")
            ignoring = lambda first, second, field=field: tuple(
                name for name in provenance_differences(first, second) if name != field)
            if ignoring(CALC, other) == provenance_differences(CALC, other):
                fail(f"a comparator ignoring {field} was not distinguishable from the real one")
            controls[f"planted comparator ignoring {field} rejected"] = True
        if provenance_differences(CALC, dataclasses.replace(CALC)) != ():
            fail("identical provenance was reported as different")
        store.close()
    return {"classification": "negative_control", "relationship_cases": len(expected),
            "provenance_fields": len(PROVENANCE_VARIANTS), "controls_rejected": len(controls),
            "controls": sorted(controls)}


# ------------------------------------------------------------------ H5 (ADR-0120; ADR-0121)

def registry_round_trips(item) -> bool:
    """Gate M's round-trip comparator: the published record rebuilds exactly the rule, under its own content hash."""

    try:
        rebuilt = rule_registry.rule_from_record({**rule_registry.content_record(item),
                                                  "content_hash": item.content_hash})
    except rule_registry.RegistryError:
        return False
    return rebuilt == item and rule_registry.content_hash(item) == item.content_hash


def files_match(committed: bytes, produced: bytes) -> bool:
    """Gate M's authoring comparator: a committed file is byte for byte what the authoring process produces."""

    return committed == produced


def registry_integrity_failures(registry: rule_registry.RuleRegistry, issued: dict, directory: Path,
                                round_trips=registry_round_trips, same_file=files_match) -> list:
    """Gate M's checks, as a function of what they inspect, so each can be shown to fail on a planted violation
    (CEO HOLD on PR #56, item 2). Returns (check, message) for every failure; an empty list is an intact registry."""

    failures = []
    rules = registry.rules()
    for item in rules:
        label = f"{item.rule} v{item.version} {item.variant!r}"
        if not round_trips(item):
            failures.append(("round_trip", f"{label} does not round-trip or its content hash disagrees"))
        if issued.get(item.rule.number) != (item.key, item.school):
            failures.append(("binding", f"{label} is not bound to the identity the allocation history issued"))
        try:
            retrieved = registry.lookup(item.rule, item.version, item.variant)
            claimed = registry.rule_version(item.rule, item.version, item.variant)
        except rule_registry.RegistryError as exc:
            failures.append(("published", f"{label} is not retrievable as published: {exc}"))
            continue
        if retrieved != item or item.synthetic is not True or item.certification.measured_performance is not None:
            failures.append(("published", f"{label} is not retrievable as published, or is not synthetic"))
        if (claimed.rule, claimed.version, claimed.spec.content_hash, claimed.spec.knowledge_snapshot_hash,
                claimed.spec.variant, claimed.spec.school) != (item.rule, item.version, item.content_hash,
                                                               registry.snapshot_sha256, item.variant, item.school):
            failures.append(("store_view", f"the evidence store's view of {label} disagrees with the rule"))
    identities = [(item.rule, item.version, item.variant) for item in rules]
    if len(set(identities)) != len(identities):
        failures.append(("published", "a rule is published under another rule's identity"))
    rule_ids = sorted({item.rule for item in rules})
    for rule in rule_ids:
        versions = list(registry.versions(rule))
        if versions != list(range(1, len(versions) + 1)):
            failures.append(("versions", f"{rule}'s versions are not 1..n"))
    if not [(rule, version) for rule in rule_ids for version in registry.versions(rule)
            if len(registry.variants(rule, version)) > 1]:
        failures.append(("variants", "no published rule carries two named variants, so variant handling is "
                                     "unexercised"))
    # The historical snapshot remains synthetic-only. Allocation is global across BOTH authored publications.
    # G2 below verifies that the complete union was produced by the governed author, not a second issuer.
    try:
        fixture_keys = {record["key"] for record in json.loads(
            (directory / author_rule_registry.SOURCE_NAME).read_bytes())["rules"]}
        genuine_keys = {record["key"] for record in json.loads(
            (directory / author_rule_registry.SOURCED_SOURCE_NAME).read_bytes())["rules"]}
        kp_path = directory / author_rule_registry.KP_FIXTURE_SOURCE_NAME
        # ADR-0139 s9.2: the KP fixture publication is a third family, allocated after the other two.
        kp_keys = {record["key"] for record in json.loads(kp_path.read_bytes())["rules"]} if kp_path.exists() else set()
        # ADR-0139 s14.2: the KP genuine (citation-only) publication is a fourth family, allocated after the KP fixtures.
        kp_genuine_path = directory / author_rule_registry.KP_SOURCED_SOURCE_NAME
        kp_keys |= {record["key"] for record in json.loads(kp_genuine_path.read_bytes())["rules"]} \
            if kp_genuine_path.exists() else set()
        issued_keys = {key for key, _school in issued.values()}
        fixture_numbers = {number for number, (key, _school) in issued.items() if key in fixture_keys}
        allocation_ok = (sorted(issued) == list(range(1, len(issued) + 1)) and
                         fixture_keys.isdisjoint(genuine_keys) and kp_keys.isdisjoint(fixture_keys | genuine_keys) and
                         issued_keys == fixture_keys | genuine_keys | kp_keys and
                         {rule.number for rule in rule_ids} == fixture_numbers)
    except (OSError, ValueError, KeyError, TypeError):
        allocation_ok = False
    if not allocation_ok:
        failures.append(("allocation", "the two published rule families and the global allocation history disagree"))
    try:
        history, snapshot, manifest = author_rule_registry.build(directory)
    except SystemExit as exc:
        failures.append(("authoring", f"the authoring process refuses the committed source: {exc}"))
        return failures
    for name, expected in ((rule_registry.HISTORY_NAME, history), ("snapshot.json", snapshot),
                           (rule_registry.MANIFEST_NAME, manifest)):
        if not same_file((directory / name).read_bytes(), expected):
            failures.append(("authoring", f"{name} is not exactly what the governed authoring process produces"))
    return failures


def _forged_rule(item, **fields):
    """A RegistryRule carrying fields its constructor refuses, built around the constructor on purpose: only Gate M's
    own check can then reject it."""

    planted = object.__new__(type(item))
    for field in dataclasses.fields(item):
        object.__setattr__(planted, field.name, fields[field.name] if field.name in fields else
                           item.__getattribute__(field.name))
    return planted


class _MisreportingRegistry(rule_registry.RuleRegistry):
    """A registry whose evidence-store view names another snapshot than the one it was loaded from."""

    def rule_version(self, rule, version, variant):
        honest = super().rule_version(rule, version, variant)
        return dataclasses.replace(honest, spec=dataclasses.replace(honest.spec, knowledge_snapshot_hash="f" * 64))


def gate_m_registry_integrity():
    """The pinned registry: every published rule verifies, round-trips and is bound to its issued RUL; versions are
    1..n; variants are named and both kept; the four certification claims are separate; the authoring process
    produced exactly the committed files (ADR-0120 AC1 to AC5, AC10, AC11; ADR-0121). Each check then rejects a
    planted violation, wrong by construction, and each comparator is distinguishable from a broken one (CEO HOLD on
    PR #56, item 2)."""

    registry = rule_registry.pinned()
    rules = registry.rules()
    issued = rule_registry.read_history(rule_registry.DATA_DIR / rule_registry.HISTORY_NAME)
    for _check, message in registry_integrity_failures(registry, issued, rule_registry.DATA_DIR):
        fail(message)
    rule_ids = sorted({item.rule for item in rules})
    with_variants = [(rule, version) for rule in rule_ids for version in registry.versions(rule)
                     if len(registry.variants(rule, version)) > 1]

    controls = {}
    snapshot = registry.snapshot_sha256
    first, variants = registry.by_key(PARASHARI_KEY), registry.by_key(VARIANTS_KEY)
    target = registry.lookup(first, 1, "base")
    non_synthetic = _forged_rule(target, synthetic=False)
    non_synthetic = _forged_rule(non_synthetic, content_hash=rule_registry.content_hash(non_synthetic))

    def replacing(old, new):
        return rule_registry.RuleRegistry(tuple(new if item == old else item for item in rules), snapshot)

    def without(predicate):
        return rule_registry.RuleRegistry(tuple(item for item in rules if not predicate(item)), snapshot)

    misfiled = rule_registry.RuleRegistry(rules, snapshot)
    misfiled._rules[(variants, 1, "reading-a")] = registry.lookup(variants, 1, "reading-b")
    hash_disagrees = replacing(target, _forged_rule(target, content_hash="e" * 64))
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)

        def planted_directory(name, mutate):
            directory = root / name
            shutil.copytree(rule_registry.DATA_DIR, directory)
            mutate(directory)
            return directory

        def reformat_manifest(directory):
            data = json.loads((directory / rule_registry.MANIFEST_NAME).read_bytes())
            (directory / rule_registry.MANIFEST_NAME).write_bytes((json.dumps(data, indent=4) + "\n").encode("ascii"))

        def move_school(directory):
            source = json.loads((directory / author_rule_registry.SOURCE_NAME).read_bytes())
            source["rules"][0]["school"] = ProducingSystem.KP.value if source["rules"][0]["school"] != \
                ProducingSystem.KP.value else ProducingSystem.PARASHARI.value
            (directory / author_rule_registry.SOURCE_NAME).write_bytes(
                (json.dumps(source, sort_keys=True, indent=1) + "\n").encode("ascii"))

        reformatted = planted_directory("reformatted", reformat_manifest)
        cases = [
            ("a content hash that disagrees with the content", hash_disagrees, issued, rule_registry.DATA_DIR,
             {"round_trip"}),
            ("content changed under an unchanged hash", replacing(target, _forged_rule(target, statement="planted")),
             issued, rule_registry.DATA_DIR, {"round_trip"}),
            ("a rule bound to another identity than the history issued", registry,
             {**issued, first.number: ("synthetic.planted", target.school)}, rule_registry.DATA_DIR, {"binding", "allocation"}),
            ("a rule not marked synthetic", replacing(target, non_synthetic), issued, rule_registry.DATA_DIR,
             {"round_trip", "published"}),
            ("measured performance supplied", replacing(target, _forged_rule(target, certification=_forged_rule(
                target.certification, measured_performance="0.9"))), issued, rule_registry.DATA_DIR,
             {"round_trip", "published"}),
            ("a rule filed under another variant's identity", misfiled, issued, rule_registry.DATA_DIR,
             {"published"}),
            ("an evidence-store view naming another snapshot", _MisreportingRegistry(rules, snapshot), issued,
             rule_registry.DATA_DIR, {"store_view"}),
            ("versions not 1..n", without(lambda item: (item.rule, item.version) == (first, 1)), issued,
             rule_registry.DATA_DIR, {"versions"}),
            ("no rule with two named variants", without(lambda item: item.variant == "reading-b"), issued,
             rule_registry.DATA_DIR, {"variants"}),
            ("an issued number no rule publishes", registry,
             {**issued, len(issued) + 1: ("synthetic.planted", target.school)}, rule_registry.DATA_DIR,
             {"allocation"}),
            ("a committed file the authoring process did not produce", registry, issued, reformatted, {"authoring"}),
            ("a source the authoring process refuses", registry, issued,
             planted_directory("school", move_school), {"authoring"}),
        ]
        for label, planted, history, directory, expected in cases:
            found = {check for check, _message in registry_integrity_failures(planted, history, directory)}
            if found != expected:
                fail(f"Gate M did not reject {label} for its intended check: expected {sorted(expected)}, "
                     f"found {sorted(found)}")
            controls[f"{label} rejected"] = True
        # Deliberately broken comparators: each must be distinguishable from the real one on a planted violation.
        for label, planted, directory, broken, check in (
                ("a round-trip comparator comparing a record with itself", hash_disagrees, rule_registry.DATA_DIR,
                 {"round_trips": lambda item: rule_registry.content_record(item) ==
                  rule_registry.content_record(item)}, "round_trip"),
                ("an authoring comparator comparing parsed JSON, not bytes", registry, reformatted,
                 {"same_file": lambda committed, produced: json.loads(committed) == json.loads(produced)},
                 "authoring")):
            real = {found for found, _message in registry_integrity_failures(planted, issued, directory)}
            weak = {found for found, _message in registry_integrity_failures(planted, issued, directory, **broken)}
            if check not in real or check in weak:
                fail(f"{label} was not distinguishable from the real one")
            controls[f"{label} rejected"] = True
    return {"classification": "structural_integrity", "rules_published": len(rule_ids),
            "rule_versions_published": len({(item.rule, item.version) for item in rules}),
            "variant_records": len(rules), "rules_with_two_variants": len(with_variants),
            "schools": len({item.school for item in rules}), "rul_numbers_issued": len(issued),
            "snapshot_sha256": registry.snapshot_sha256, "mismatches": 0, "controls_rejected": len(controls),
            "controls": sorted(controls)}


def gate_n_registry_refusals():
    """Each refusal WP-E5 and ADR-0121 require, triggered for real, with its reason checked: unregistered lookups,
    malformed or free-text records, non-synthetic rules, and every way the evidence store could be made to issue,
    reuse, rebind or bypass a RUL identity (ADR-0120 AC1 to AC4, AC7 to AC11; ADR-0121)."""

    refused = {}

    def refuses(label, action, errors=(rule_registry.RegistryError, StoreError, EvidenceModelError), reason=""):
        try:
            action()
        except errors as exc:
            if reason not in str(exc):
                fail(f"{label} was refused for another reason: {exc}")
            refused[label] = True
            return
        fail(f"not refused: {label}")

    registry = rule_registry.pinned()
    published = registry.rules()[0]
    first = registry.by_key(PARASHARI_KEY)
    refuses("a lookup of a RUL number never issued", lambda: registry.lookup(RuleId.from_number(LAST_TEST // 1000), 1,
                                                                             "base"), reason="is not registered")
    refuses("a lookup of an unpublished version", lambda: registry.lookup(first, 99, "base"), reason="is not registered")
    refuses("a lookup with no explicit variant", lambda: registry.lookup(first, 1, None), reason="explicit variant")
    refuses("a lookup of an unnamed variant", lambda: registry.lookup(first, 1, "default"), reason="is not registered")
    record = {**rule_registry.content_record(published), "content_hash": published.content_hash}
    for field in rule_registry.RECORD_FIELDS:
        planted = {key: value for key, value in record.items() if key != field}
        refuses(f"a published record missing {field}", lambda planted=planted: rule_registry.rule_from_record(planted),
                reason="refused")
    for key in ("rule_text", "llm_output", "code"):
        refuses(f"free text or code as {key}", lambda key=key: rule_registry.rule_from_record({**record, key: "x"}),
                reason="refused")
    for label, change, reason in (
            ("a rule not marked synthetic", {"synthetic": False}, "synthetic rules only"),
            ("a rule with an empty citation locator", {"citation": {"source": "s", "locator": " "}}, "citation locator"),
            ("a condition outside the declared schema", {"condition": {"kind": "eval", "parameters": {}}},
             "not in the declared schema"),
            ("a condition parameter of the wrong type",
             {"condition": {"kind": "planet_in_house", "parameters": {"planet": "Moon", "house": "lambda: 4"}}},
             "number from 1 to 12"),
            ("measured performance supplied",
             {"certification": {**record["certification"], "measured_performance": "0.9"}}, "measured performance"),
            ("an inferred school", {"school": "inferred"}, "unknown value"),
            ("a variant not among the known variants", {"variant": "unlisted"}, "known variants")):
        planted = {**record, **change}
        refuses(label, lambda planted=planted: rule_registry.rule_from_record(planted), reason=reason)
    refuses("a content change under an unchanged hash", lambda: rule_registry.rule_from_record(
        {**record, "statement": "planted"}), reason="content hash does not match")
    with tempfile.TemporaryDirectory() as folder:
        store = EvidenceStore(Path(folder) / "evidence.sqlite")
        good = registry.rule_version(first, 1, "base")
        store.register_rule(good)
        for label, change, reason in (("school", {"school": ProducingSystem.KP}, "school differs"),
                                      ("content hash", {"content_hash": "e" * 64}, "content hash differs"),
                                      ("snapshot hash", {"knowledge_snapshot_hash": "f" * 64}, "snapshot hash differs"),
                                      ("declared strength", {"declared_strength": "planted"}, "declared strength"),
                                      ("variant", {"variant": "reading-a"}, "is not registered")):
            refuses(f"a rule version claiming another {label}", lambda change=change: store.register_rule(
                dataclasses.replace(good, spec=dataclasses.replace(good.spec, **change))), reason=reason)
        refuses("a RUL number the registry never issued", lambda: store.register_rule(dataclasses.replace(
            good, rule=RuleId.from_number(LAST_TEST // 1000))), reason="is not registered")
        refuses("a version the registry never published", lambda: store.register_rule(dataclasses.replace(
            good, version=99)), reason="is not registered")
        refuses("a RUL identity rebound to another rule", lambda: store.register_rule(dataclasses.replace(
            registry.rule_version(registry.by_key(KP_KEY), 1, "base"), rule=first)), reason="differs")
        refuses("a duplicate registration", lambda: store.register_rule(good), reason="already registered")
        refuses("a free-standing rule spec", lambda: store.register_rule(_rule_spec(ProducingSystem.PARASHARI)),
                reason="registry's RuleVersion")
        refuses("the store issuing a RUL number", lambda: store.issued_count("RUL"), reason="issues EVD only")
        store._db.execute("INSERT INTO registered_rule_versions (rule_id, version, variant, payload) VALUES (?, ?, ?, ?)",
                          (first.value, 1, "planted", json.dumps(rule_to_record(dataclasses.replace(
                              good, spec=dataclasses.replace(good.spec, variant="planted", knowledge_snapshot_hash="f" * 64))))))
        owner = store.entities.persist(_synthetic_subjects()[0])
        world = _EvidenceWorld(owner, store.entities.load(owner).charts[0].label, {ProducingSystem.PARASHARI: good})
        refuses("evidence naming a rule from another snapshot", lambda: store.persist(world.item(
            rule=RuleReference(rule=first, version=1, variant="planted"))), reason="another snapshot")
        refuses("evidence naming an unrecorded variant", lambda: store.persist(world.item(
            rule=RuleReference(rule=first, version=1, variant="reading-b"))), reason="is not registered")
        # CEO HOLD on PR #56, item 1: rows written around register_rule that carry the pinned snapshot hash but are
        # not exactly what the pinned registry publishes under the identity the evidence names.
        variants = registry.by_key(VARIANTS_KEY)
        second = registry.rule_version(first, 2, "base")
        reading_b = registry.rule_version(variants, 1, "reading-b")
        unissued = RuleId.from_number(LAST_TEST // 1000)
        unpublished, mismatched = "not published by the pinned registry", "differs from the pinned registry's"
        for label, (rule, version, variant), row, reason in (
                ("a forged variant", (first, 1, "forged"),
                 dataclasses.replace(good, spec=dataclasses.replace(good.spec, variant="forged")), unpublished),
                ("an unissued RUL identity", (unissued, 1, "base"), dataclasses.replace(good, rule=unissued),
                 unpublished),
                ("a payload naming another published identity than its key", (variants, 1, "reading-a"), good,
                 mismatched),
                ("a published identity with forged content", (first, 2, "base"), dataclasses.replace(
                    second, spec=dataclasses.replace(second.spec, content_hash="e" * 64)), mismatched),
                ("a published identity with forged declared strength", (variants, 1, "reading-b"),
                 dataclasses.replace(reading_b, spec=dataclasses.replace(reading_b.spec, declared_strength="planted")),
                 mismatched)):
            if row.spec.knowledge_snapshot_hash != registry.snapshot_sha256:
                fail(f"the {label} control does not carry the pinned snapshot hash, so it tests nothing new")
            store._db.execute("INSERT INTO registered_rule_versions (rule_id, version, variant, payload) "
                              "VALUES (?, ?, ?, ?)", (rule.value, version, variant, json.dumps(rule_to_record(row))))
            refuses(f"evidence naming {label} under the pinned snapshot hash", lambda reference=RuleReference(
                rule=rule, version=version, variant=variant): store.persist(world.item(rule=reference)),
                reason=reason)
        if store.issued_count("EVD") != 0 or store.evidence_ids() != []:
            fail("a refused write took an EVD number or left an item")
        if store.rule_version(RuleReference(rule=first, version=1, variant="planted")).spec.knowledge_snapshot_hash \
                != "f" * 64 or store.persist(world.item()) != EvidenceId.from_number(1):
            fail("a historical snapshot record was not kept readable, or the published rule no longer admits evidence")
        store.close()
    return {"classification": "negative_control", "refusals_verified": len(refused), "refused": sorted(refused)}


def _rehash(record, **changes):
    """Apply changes to a published record and recompute its content hash, so only the intended check can fail."""

    record.update(changes)
    record["content_hash"] = hashlib.sha256(rule_registry.canonical(
        {key: value for key, value in record.items() if key != "content_hash"})).hexdigest()


def gate_o_snapshot_fails_closed():
    """The loader against planted copies of the pinned snapshot: each violation is wrong by construction and must
    fail closed for its stated reason (ADR-0120 AC5, AC6; ADR-0121)."""

    controls = {}
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        pin = rule_registry.PINNED_SNAPSHOT_SHA256

        def planted(name, mutate):
            target = root / name
            shutil.copytree(rule_registry.DATA_DIR, target)
            mutate(target)
            return target

        def rewrite_json(path, change):
            data = json.loads(path.read_bytes())
            change(data)
            path.write_bytes((json.dumps(data, sort_keys=True, indent=1) + "\n").encode("ascii"))

        def snapshot_change(change):
            def mutate(target):
                rewrite_json(target / "snapshot.json", change)
                digest = hashlib.sha256((target / "snapshot.json").read_bytes()).hexdigest()
                rewrite_json(target / rule_registry.MANIFEST_NAME, lambda data: data.update(sha256=digest))
            return mutate

        cases = [
            ("a changed byte", planted("byte", lambda target: (target / "snapshot.json").write_bytes(
                (target / "snapshot.json").read_bytes().replace(b"Synthetic fixture", b"Planted fixture", 1))), pin,
             "do not match the pinned hash"),
            ("a changed pin", rule_registry.DATA_DIR, "0" * 64, "differs from the pinned hash"),
            ("a missing snapshot", planted("nosnap", lambda target: (target / "snapshot.json").unlink()), pin,
             "cannot be read"),
            ("a missing manifest", planted("noman", lambda target: (target / rule_registry.MANIFEST_NAME).unlink()),
             pin, "cannot be read"),
            ("a missing allocation history", planted("nohist", lambda target: (
                target / rule_registry.HISTORY_NAME).unlink()), pin, "cannot be read"),
            ("a manifest naming a path outside the snapshot", planted("escape", lambda target: rewrite_json(
                target / rule_registry.MANIFEST_NAME, lambda data: data.update(snapshot="../knowledge.json"))), pin,
             "not a snapshot manifest"),
        ]
        for label, directory, use_pin, reason in cases:
            try:
                rule_registry.load_registry(directory, use_pin)
            except rule_registry.RegistryError as exc:
                if reason not in str(exc):
                    fail(f"{label} failed closed for another reason: {exc}")
                controls[f"{label} fails closed"] = True
                continue
            fail(f"the loader accepted {label}")
        repinned = [
            ("a schema violation", snapshot_change(lambda data: data.update(extra=1)), "only its schema's fields"),
            ("a number never issued", snapshot_change(lambda data: _rehash(data["rules"][0], rule=LAST_TEST // 1000)),
             "never issued by the authoring process"),
            ("a version published twice", snapshot_change(lambda data: data["rules"].append(data["rules"][0])),
             "published twice"),
            ("versions not 1..n", snapshot_change(lambda data: data.update(rules=data["rules"][1:])),
             "not 1..n"),
            ("an identity rebound in the history", lambda target: rewrite_json(
                target / rule_registry.HISTORY_NAME, lambda data: data["allocations"][2].update(key="planted")),
             "rebinds it"),
            ("a number reused in the history", lambda target: rewrite_json(
                target / rule_registry.HISTORY_NAME, lambda data: data["allocations"][1].update(number=1)),
             "issued once, in order"),
        ]
        for label, mutate, reason in repinned:
            directory = planted(label.replace(" ", "_"), mutate)
            digest = json.loads((directory / rule_registry.MANIFEST_NAME).read_bytes())["sha256"]
            try:
                rule_registry.load_registry(directory, digest)
            except rule_registry.RegistryError as exc:
                if reason not in str(exc):
                    fail(f"{label} failed closed for another reason: {exc}")
                controls[f"{label} fails closed, even with a matching pin"] = True
                continue
            fail(f"the loader accepted {label}")
    tree = ast.parse((ROOT / "engine" / "evidence" / "rule_registry.py").read_text(encoding="utf-8"))
    docstrings = {id(node.body[0].value) for node in ast.walk(tree)
                  if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef)) and node.body
                  and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant)}
    imported = {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names} |         {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    reaches = [name for name in imported if name.startswith("engine.knowledge")
               or name.split(".")[0] in {"openai", "anthropic", "requests", "urllib"}]
    evaluates = [node.func.id for node in ast.walk(tree) if isinstance(node, ast.Call)
                 and isinstance(node.func, ast.Name) and node.func.id in {"eval", "exec", "compile", "__import__"}]
    paths = [node.value for node in ast.walk(tree) if isinstance(node, ast.Constant) and isinstance(node.value, str)
             and id(node) not in docstrings and re.search(r"knowledge/|knowledge\\|hlkg", node.value)]
    if reaches or evaluates or paths:
        fail(f"the registry reaches top-level knowledge, an LLM client or dynamic evaluation: "
             f"{reaches + evaluates + paths}")
    controls["no uncontrolled knowledge dependency, LLM client or evaluation in the registry"] = True
    checkout = publication_checkout()
    return {"classification": "negative_control", "controls_rejected": len(controls), "controls": sorted(controls),
            "checkout_portability": {key: value for key, value in checkout.items() if key != "claims"}}


_CHECKOUT = []


def _git(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, check=True).stdout


def publication_checkout():
    """ADR-0153 A (AS-01, with the s7 amendment): the ten raw-byte-pinned publications survive a real Git checkout
    under core.autocrlf=true and =false: every pin matches and every loader loads. With the ten attribute lines
    removed, =true rewrites them and every loader refuses, which shows the filter is active. One changed byte and a
    wrong pin are refused. Computed once; Gate O reports the registry part and Gate AH the claim publication and the
    factor vocabulary."""

    if _CHECKOUT:
        return _CHECKOUT[0]
    import engine.convergence.claims as claims_module
    import engine.evidence.factors as vocabulary_module

    data = "engine/evidence/rule_registry_data"
    claims_path = "engine/convergence/claim_publication.json"
    vocabulary_path = "engine/evidence/factor_vocabulary.json"
    vocabulary_pin = vocabulary_module.FACTOR_VOCABULARY_SHA256
    r = rule_registry
    loads = [("pinned", "snapshot.json", r.PINNED_SNAPSHOT_SHA256, r.MANIFEST_NAME, None, None),
             ("sourced", "sourced_snapshot.json", r.SOURCED_PINNED_SNAPSHOT_SHA256, r.SOURCED_MANIFEST_NAME, None, None),
             ("verified", "verified_snapshot.json", r.VERIFIED_PINNED_SNAPSHOT_SHA256, r.VERIFIED_MANIFEST_NAME,
              (r.ATTESTATIONS_NAME, r.ATTESTATIONS_SHA256), r.ATTESTATION_DECISION),
             ("kp_fixtures", "kp_fixture_snapshot.json", r.KP_FIXTURE_PINNED_SNAPSHOT_SHA256,
              r.KP_FIXTURE_MANIFEST_NAME, None, None),
             ("kp_sourced", "kp_sourced_snapshot.json", r.KP_SOURCED_PINNED_SNAPSHOT_SHA256,
              r.KP_SOURCED_MANIFEST_NAME, None, None),
             ("kp_verified", "kp_verified_snapshot.json", r.KP_VERIFIED_PINNED_SNAPSHOT_SHA256,
              r.KP_VERIFIED_MANIFEST_NAME, (r.KP_ATTESTATIONS_NAME, r.KP_ATTESTATIONS_SHA256),
              r.KP_ATTESTATION_DECISION)]
    pins = {f"{data}/{snapshot}": pin for _label, snapshot, pin, *_rest in loads}
    pins.update({f"{data}/{r.ATTESTATIONS_NAME}": r.ATTESTATIONS_SHA256,
                 f"{data}/{r.KP_ATTESTATIONS_NAME}": r.KP_ATTESTATIONS_SHA256,
                 claims_path: claims_module.CLAIM_PUBLICATION_SHA256, vocabulary_path: vocabulary_pin})
    for path in pins:
        if _git("check-attr", "text", "--", path, cwd=ROOT).decode().strip() != f"{path}: text: unset":
            fail(f"AS-01: {path} is not marked -text")
    attributes = (ROOT / ".gitattributes").read_text(encoding="utf-8")
    stripped = "".join(line for line in attributes.splitlines(keepends=True)
                       if not any(line.startswith(path + " ") for path in pins))
    tracked = _git("ls-files", "--", data, cwd=ROOT).decode().split()

    def load(clone):
        counts = {}
        for label, _snapshot, pin, manifest, attestation, decision in loads:
            attested = ()
            if attestation is not None:
                attested = r.load_attestations(clone / data / attestation[0], attestation[1], decision)
            counts[label] = len(r.load_registry(clone / data, pin, manifest, attested).rules())
        return (counts, len(claims_module.load_claims(clone / claims_path, claims_module.CLAIM_PUBLICATION_SHA256)),
                len(vocabulary_module.load_vocabulary(clone / vocabulary_path, vocabulary_pin)["underlying"]))

    def refused(action, error):
        try:
            action()
        except error:
            return True
        return False

    with tempfile.TemporaryDirectory() as folder:
        def checkout(name, text, policy):
            source = Path(folder) / f"{name}-source"
            if not source.exists():
                source.mkdir()
                _git("init", "-q", cwd=source)
                (source / ".gitattributes").write_bytes(text.encode("utf-8"))
                for path in [*tracked, claims_path, vocabulary_path]:
                    (source / path).parent.mkdir(parents=True, exist_ok=True)
                    (source / path).write_bytes(_git("cat-file", "blob", f"HEAD:{path}", cwd=ROOT))
                _git("-c", "core.autocrlf=false", "add", "-A", cwd=source)
                _git("-c", "core.autocrlf=false", "-c", "user.name=ace-certifier", "-c",
                     "user.email=ace-certifier@example.invalid", "commit", "-q", "-m", "publications", cwd=source)
            clone = Path(folder) / f"{name}-{policy}"
            _git("-c", f"core.autocrlf={policy}", "clone", "-q", "--no-hardlinks", str(source), str(clone), cwd=folder)
            return clone

        counts = {}
        for policy in ("true", "false"):
            clone = checkout("attributed", attributes, policy)
            changed = [path for path, pin in pins.items() if hashlib.sha256((clone / path).read_bytes()).hexdigest() != pin]
            if changed:
                fail(f"AS-01: a core.autocrlf={policy} checkout changed pinned bytes: {changed}")
            counts[policy] = load(clone)
        if counts["true"] != counts["false"]:
            fail(f"AS-01: the loaders loaded different records under the two policies: {counts}")
        bare = checkout("unattributed", stripped, "true")
        kept = [path for path, pin in pins.items() if hashlib.sha256((bare / path).read_bytes()).hexdigest() == pin]
        if kept:
            fail(f"AS-01: without the attributes the checkout still kept {kept}; the filter control is not active")
        for label, _snapshot, pin, manifest, attestation, decision in loads:
            if not refused(lambda: r.load_registry(bare / data, pin, manifest), r.RegistryError):
                fail(f"AS-01: {label} loaded rewritten bytes")
            if attestation is not None and not refused(
                    lambda: r.load_attestations(bare / data / attestation[0], attestation[1], decision), r.RegistryError):
                fail(f"AS-01: {label}'s attestations loaded rewritten bytes")
        if not refused(lambda: claims_module.load_claims(bare / claims_path, claims_module.CLAIM_PUBLICATION_SHA256),
                       claims_module.ClaimError):
            fail("AS-01: the claim publication loaded rewritten bytes")
        if not refused(lambda: vocabulary_module.load_vocabulary(bare / vocabulary_path, vocabulary_pin),
                       vocabulary_module.FactorError):
            fail("AS-01: the factor vocabulary loaded rewritten bytes")
        clone = Path(folder) / "attributed-true"
        for path in (f"{data}/snapshot.json", f"{data}/{r.ATTESTATIONS_NAME}", claims_path, vocabulary_path):
            raw = bytearray((clone / path).read_bytes())
            raw[len(raw) // 2] ^= 0x01
            (clone / path).write_bytes(bytes(raw))
        wrong = "0" * 64
        controls = {
            "one changed byte in a snapshot": refused(
                lambda: r.load_registry(clone / data, r.PINNED_SNAPSHOT_SHA256), r.RegistryError),
            "one changed byte in an attestation file": refused(
                lambda: r.load_attestations(clone / data / r.ATTESTATIONS_NAME, r.ATTESTATIONS_SHA256), r.RegistryError),
            "a wrong snapshot pin": refused(
                lambda: r.load_registry(clone / data, wrong, r.SOURCED_MANIFEST_NAME), r.RegistryError),
            "a wrong attestation pin": refused(
                lambda: r.load_attestations(clone / data / r.KP_ATTESTATIONS_NAME, wrong, r.KP_ATTESTATION_DECISION),
                r.RegistryError),
        }
        claim_controls = {
            "one changed byte in the claim publication": refused(
                lambda: claims_module.load_claims(clone / claims_path, claims_module.CLAIM_PUBLICATION_SHA256),
                claims_module.ClaimError),
            "a wrong claim pin": refused(lambda: claims_module.load_claims(clone / claims_path, wrong),
                                         claims_module.ClaimError),
            "one changed byte in the factor vocabulary": refused(
                lambda: vocabulary_module.load_vocabulary(clone / vocabulary_path, vocabulary_pin),
                vocabulary_module.FactorError),
            "a wrong factor vocabulary pin": refused(
                lambda: vocabulary_module.load_vocabulary(clone / vocabulary_path, wrong), vocabulary_module.FactorError),
        }
        missed = [label for label, ok in {**controls, **claim_controls}.items() if not ok]
        if missed:
            fail(f"AS-01: accepted {missed}")
    registry_counts, claim_count, vocabulary_count = counts["true"]
    _CHECKOUT.append({
        "policies": ["false", "true"], "pinned_files": 8, "rules_loaded": registry_counts,
        "filter_control": "without the ten attribute lines, core.autocrlf=true rewrote every pinned file and every "
                          "loader refused",
        "controls_rejected": sorted(controls), "negative_control_verified": True,
        "claims": {"policies": ["false", "true"], "pinned_files": 2, "claims_loaded": claim_count,
                   "factor_vocabulary_underlying_loaded": vocabulary_count,
                   "controls_rejected": sorted(claim_controls), "negative_control_verified": True},
    })
    return _CHECKOUT[0]


# ------------------------------------------------------------------ H4 provenance graph (ADR-0122, WP-E6)

#: The node kinds a dated item records: the recording schema of docs/EVIDENCE_INDEPENDENCE_DESIGN.md s3 (ADR-0122 D1).
DATED_NODE_KINDS = frozenset(provenance_graph.NodeKind) - {provenance_graph.NodeKind.UNTIMED}


class _GraphWorld:
    """A store over one synthetic subject and a derived subject of it, with registry rules recorded, and a set of
    items that between them reach every node kind, ordered inputs, derivation and recomputation links, incomplete
    lineage and a parent chart."""

    def __init__(self, path):
        self.store = EvidenceStore(path)
        subjects = _synthetic_subjects()
        self.owner = self.store.entities.persist(subjects[0])
        self.label = self.store.entities.load(self.owner).charts[0].label
        annual = dataclasses.replace(subjects[0].charts[0], label="annual")
        self.derived = self.store.entities.persist(_derived(subjects, self.owner, self.label, (annual,)))
        registry = rule_registry.pinned()
        self.rules = {ProducingSystem.PARASHARI: self.store.register_rule(registry.rule_version(
                          registry.by_key(PARASHARI_KEY), 1, "base")),
                      ProducingSystem.KP: self.store.register_rule(registry.rule_version(
                          registry.by_key(KP_KEY), 1, "base"))}
        self.world = _EvidenceWorld(self.owner, self.label, self.rules)

    def populate(self) -> list:
        store, world = self.store, self.world
        ids = [store.persist(world.item(facts=("Sun longitude", "Moon longitude", "Mars longitude")))]
        ids.append(store.persist(world.item(ProducingSystem.KP, facts=("Moon longitude",))))
        ids.append(store.persist(world.item(facts=("Jupiter longitude",), derived_from=(ids[0], ids[1]))))
        ids.append(store.persist(world.item(facts=("Moon longitude",), recomputes=ids[0], derived_from=(ids[2],))))
        ids.append(store.persist(world.item(lineage=world.lineage(("Venus longitude",), inputs_complete=False,
                                                                  derivations_complete=False))))
        ids.append(store.persist(world.item(entity=self.derived, chart=ChartReference(1, "annual"))))
        return ids


def expected_graph(store: EvidenceStore, evidence_id: EvidenceId) -> provenance_graph.Graph:
    """What persist must have recorded for one item, rebuilt by this runner from the store's records: a check of the
    recording, never a recording path (ADR-0122 D2)."""

    item = store.load(evidence_id)
    _number, subject, _reason = store.entities.history(item.entity)[item.chart.entity_revision - 1]
    candidate = [chart for chart in subject.charts if chart.label == item.chart.chart_label][0]
    links = item.derived_from + (() if item.recomputes is None else (item.recomputes,))
    return provenance_graph.record_graph(evidence_id, item, candidate, subject.parent, store.rule_version(item.rule),
                                         {link: store.load(link) for link in links})


def recorded_ancestry(store: EvidenceStore, evidence_id: EvidenceId) -> set:
    """The item and every item its recorded derivation and recomputation links reach."""

    seen, pending = {evidence_id}, [evidence_id]
    while pending:
        item = store.load(pending.pop())
        for link in item.derived_from + (() if item.recomputes is None else (item.recomputes,)):
            if link not in seen:
                seen.add(link)
                pending.append(link)
    return seen


def edge_keys(edges) -> set:
    return {(edge.source.key, edge.kind, edge.target.key, edge.position) for edge in edges}


def graph_reproduces(recorded: provenance_graph.Graph, evidence_id: EvidenceId, item: EvidenceItem,
                     rebuild=provenance_graph.reproduce) -> bool:
    """Gate R's reproduction comparator: the graph alone gives back exactly the item's recorded fields (AC7)."""

    try:
        return rebuild(recorded, evidence_id) == provenance_graph.recorded_fields(item)
    except provenance_graph.GraphError:
        return False


def graph_accounts_for(recorded: provenance_graph.Graph, expected: list, keys=edge_keys) -> bool:
    """Gate R's agreement comparator: the recorded graph is exactly the union of what the items' records give."""

    nodes = {node.key for graph in expected for node in graph.nodes}
    edges = set().union(*(keys(graph.edges) for graph in expected))
    return {node.key for node in recorded.nodes} == nodes and keys(recorded.edges) == edges


def node_round_trips(node: provenance_graph.Node, serialize=provenance_graph.node_to_row) -> bool:
    """Gate P's round-trip comparator: a stored node row rebuilds exactly the node."""

    try:
        return provenance_graph.node_from_row(*serialize(node)) == node
    except provenance_graph.GraphError:
        return False


def gate_p_graph_integrity():
    """The provenance graph recorded at evidence-creation time: every node kind, content-addressed identity that
    shares exactly what agrees and separates every provenance field, the parent chart, the registry's rule version,
    acyclicity, a recomputation leaving the original untouched, round trips and durability (ADR-0122 AC1, AC2, AC5,
    AC8 to AC10). Each comparator rejects a planted violation, wrong by construction."""

    controls = {}
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "evidence.sqlite"
        setting = _GraphWorld(path)
        store: EvidenceStore = setting.store
        first = store.persist(setting.world.item())
        before = store.item_graph(first)
        ids = [first] + setting.populate()
        recorded = store.recorded_graph()
        # Every node kind a dated item records. The UNTIMED kind ADR-0134 adds is recorded only by untimed natal items,
        # never by this dated world; gate Z checks it.
        if {node.kind for node in recorded.nodes} != DATED_NODE_KINDS:
            fail("not every node kind was recorded")
        for evidence_id in ids:
            upstream = recorded_ancestry(store, evidence_id)
            if {node.key for node in store.item_graph(evidence_id).nodes} != \
                    {node.key for member in upstream for node in expected_graph(store, member).nodes}:
                fail(f"{evidence_id}'s recorded graph is not what its own and its ancestors' records give")
        inputs = [node for node in recorded.nodes if node.kind is provenance_graph.NodeKind.INPUT]
        rows = store._db.execute("SELECT COUNT(*) FROM graph_nodes WHERE kind = 'input'").fetchone()[0]
        if len(inputs) != 2 or rows != 2:
            fail("the owner's and the derived subject's origins were not each recorded once")
        moon = [node for node in recorded.nodes if node.kind is provenance_graph.NodeKind.ASTRONOMICAL and
                node.fields()["fact"] == "Moon longitude" and node.fields()["chart_label"] == setting.label]
        if len(moon) != 1:
            fail("one fact, on one chart under one provenance, was not recorded as one shared node")
        item = setting.world.item()
        base = provenance_graph.astronomical_node(item.entity, item.chart, item.lineage.inputs[0])
        for name in provenance_graph.PROVENANCE_FIELDS:
            value = CALC.__getattribute__(name)
            other = dataclasses.replace(CALC, **{name: value + 1 if isinstance(value, int) else f"{value}-other"})
            if provenance_graph.astronomical_node(item.entity, item.chart, CalculatedInput(
                    fact=item.lineage.inputs[0].fact, provenance=other)).key == base.key:
                fail(f"facts differing in calculation provenance field {name} were unified")
        parent = provenance_graph.parent_chart_node(store.entities.load(setting.derived).parent)
        child = provenance_graph.chart_node(setting.derived, ChartReference(1, "annual"), "D1")
        if (parent.key, provenance_graph.EdgeKind.DERIVES_FROM, child.key) not in \
                {(edge.source.key, edge.kind, edge.target.key) for edge in recorded.edges}:
            fail("the derived subject's chart does not derive from its parent chart")
        registry = rule_registry.pinned()
        for node in recorded.nodes:
            if node.kind is provenance_graph.NodeKind.RULE:
                identity = node.fields()
                published = registry.rule_version(RuleId(identity["rule"]), identity["version"], identity["variant"])
                if (identity["content_hash"], identity["knowledge_snapshot_hash"]) != \
                        (published.spec.content_hash, registry.snapshot_sha256):
                    fail("a rule node is not the pinned registry's published rule version")
        if store.item_graph(first) != before:
            fail("later items, a recomputation among them, changed an earlier item's recorded graph")
        for node in recorded.nodes:
            if not node_round_trips(node):
                fail("a node did not round-trip through storage")

        def lossy(node):
            key, kind, payload = provenance_graph.node_to_row(node)
            data = json.loads(payload)
            data["identity"].pop(sorted(data["identity"])[0])
            return key, kind, json.dumps(data)

        if node_round_trips(moon[0], lossy):
            fail("the round-trip comparator accepted a serializer that drops an identity field")
        controls["a serializer dropping an identity field rejected"] = True
        first_fact, second_fact = (provenance_graph.astronomical_node(item.entity, item.chart, CalculatedInput(
            fact=fact, provenance=CALC)) for fact in ("Sun longitude", "Moon longitude"))
        kind_only = lambda node: hashlib.sha256(node.kind.value.encode("ascii")).hexdigest()
        if first_fact.key == second_fact.key or kind_only(first_fact) != kind_only(second_fact):
            fail("a key ignoring identity was not distinguishable from the content address")
        controls["a node key ignoring identity rejected"] = True
        counts = (len(recorded.nodes), len(recorded.edges))
        store.close()
        reopened = EvidenceStore(path)
        durable = reopened.recorded_graph() == recorded and reopened.evidence_ids() == ids
        reopened.close()
        if not durable:
            fail("the recorded graph is not durable")
    return {"classification": "structural_integrity", "items_recorded": len(ids), "node_kinds": len(
        DATED_NODE_KINDS), "nodes_recorded": counts[0], "edges_recorded": counts[1],
            "provenance_fields_separated": len(provenance_graph.PROVENANCE_FIELDS), "mismatches": 0,
            "controls_rejected": len(controls), "controls": sorted(controls)}


#: Structurally valid edges between real nodes that no item's records justify: (source, kind, target, position).
FALSE_ANCESTRY = (("other input", "derives_from", "natal chart", 0), ("other input", "derives_from", "natal fact", 0),
                  ("other chart", "derives_from", "natal chart", 0), ("other timing", "derives_from", "first item", 0),
                  ("other fact", "applies_to", "first item", 1), ("second item", "derives_from", "first item", 0))


def _two_chart_items(setting: _GraphWorld) -> tuple:
    """Two items on distinct charts of one synthetic entity, and the real nodes their records justify."""

    store: EvidenceStore = setting.store
    natal_chart, other_chart = store.entities.load(setting.owner).charts[:2]
    here, there = ChartReference(1, natal_chart.label), ChartReference(1, other_chart.label)
    first_id = store.persist(setting.world.item(chart=here))
    second_id = store.persist(setting.world.item(chart=there))
    first, second = store.load(first_id), store.load(second_id)
    owner = setting.owner
    return first_id, second_id, {
        "other input": provenance_graph.input_node(owner, there, other_chart),
        "natal chart": provenance_graph.chart_node(owner, here, "D1"),
        "other chart": provenance_graph.chart_node(owner, there, "D1"),
        "natal fact": provenance_graph.astronomical_node(owner, here, first.lineage.inputs[0]),
        "other fact": provenance_graph.astronomical_node(owner, there, second.lineage.inputs[0]),
        "other timing": provenance_graph.timing_node(owner, there, second.timing),
        "first item": provenance_graph.evidence_node(first_id, first),
        "second item": provenance_graph.evidence_node(second_id, second)}


def _plant_edge(store: EvidenceStore, nodes: dict, source: str, kind: str, target: str, position: int) -> None:
    store._db.execute("INSERT INTO graph_edges (source_key, kind, target_key, position) VALUES (?, ?, ?, ?)",
                      (nodes[source].key, kind, nodes[target].key, position))


def gate_q_graph_refusals():
    """Each refusal WP-E6 requires, triggered for real, with its reason checked: undeclared and correlated edges,
    disallowed pairs, dangling edges, cycles, malformed or forged nodes, rows planted by direct SQL, a graph that
    cannot be written, records the item does not name, and UPDATE or DELETE on the graph tables (ADR-0122 AC1 to
    AC5, AC10)."""

    refused = {}

    def refuses(label, action, errors=(provenance_graph.GraphError, StoreError, sqlite3.DatabaseError), reason=""):
        try:
            action()
        except errors as exc:
            if reason not in str(exc):
                fail(f"{label} was refused for another reason: {exc}")
            refused[label] = True
            return
        fail(f"not refused: {label}")

    with tempfile.TemporaryDirectory() as folder:
        setting = _GraphWorld(Path(folder) / "evidence.sqlite")
        store: EvidenceStore = setting.store
        world = setting.world
        item = world.item()
        candidate = store.entities.load(setting.owner).charts[0]
        kinds = provenance_graph.NodeKind
        origin = provenance_graph.input_node(item.entity, item.chart, candidate)
        chart = provenance_graph.chart_node(item.entity, item.chart, "D1")
        fact = provenance_graph.astronomical_node(item.entity, item.chart, item.lineage.inputs[0])
        timing = provenance_graph.timing_node(item.entity, item.chart, item.timing)
        rule = provenance_graph.rule_node(setting.rules[ProducingSystem.PARASHARI])
        one, two = (provenance_graph.evidence_node(EvidenceId.from_number(n), item) for n in (1, 2))
        derives, applies = provenance_graph.EdgeKind.DERIVES_FROM, provenance_graph.EdgeKind.APPLIES_TO
        Edge = provenance_graph.Edge
        for label, kind in (("a CORRELATED_WITH edge", "correlated_with"), ("an edge kind given as text", "derives_from"),
                            ("an undeclared edge kind", None)):
            refuses(label, lambda kind=kind: Edge(source=origin, kind=kind, target=chart), reason="undeclared edge kind")
        refuses("a CORRELATED_WITH edge read from a row", lambda: provenance_graph.edge_from_row(
            {origin.key: origin, chart.key: chart}, origin.key, "correlated_with", chart.key, 0),
            reason="undeclared edge kind")
        for label, source, kind, target in (
                ("an evidence node deriving an input", one, derives, origin),
                ("a rule deriving evidence", rule, derives, one),
                ("an input applied to evidence", origin, applies, one),
                ("a timing context deriving a chart", timing, derives, chart),
                ("a fact deriving a fact", fact, derives, fact),
                ("a chart applied to a fact", chart, applies, fact)):
            refuses(label, lambda source=source, kind=kind, target=target: Edge(source=source, kind=kind,
                                                                               target=target),
                    reason="not a declared pair")
        refuses("a self-loop", lambda: Edge(source=one, kind=derives, target=one), reason="cycle")
        refuses("a negative position", lambda: Edge(source=origin, kind=derives, target=chart, position=-1),
                reason="position")
        refuses("a dangling edge in a graph", lambda: provenance_graph.Graph(
            nodes=(chart,), edges=(Edge(source=origin, kind=derives, target=chart),)), reason="dangling")
        refuses("a dangling edge read from a row", lambda: provenance_graph.edge_from_row(
            {chart.key: chart}, origin.key, "derives_from", chart.key, 0), reason="dangling")
        refuses("a cycle in a graph", lambda: provenance_graph.Graph(nodes=(one, two), edges=(
            Edge(source=one, kind=derives, target=two), Edge(source=two, kind=derives, target=one))),
                reason="not acyclic")
        refuses("a node of an undeclared kind", lambda: provenance_graph.Node(kind="input", identity=origin.identity),
                reason="undeclared node kind")
        refuses("a node missing an identity field", lambda: provenance_graph.make_node(kinds.RULE, rule=RuleId.from_number(1).value),
                reason="exactly its identity fields")
        refuses("a node with an extra identity field", lambda: provenance_graph.make_node(
            kinds.EVIDENCE, **{**one.fields(), "score": 1}), reason="exactly its identity fields")
        refuses("a node whose identity is not canonical", lambda: provenance_graph.Node(
            kind=kinds.RULE, identity=json.dumps(rule.fields(), indent=1)), reason="canonical")
        refuses("a structured value in a node identity", lambda: provenance_graph.make_node(
            kinds.EVIDENCE, **{**one.fields(), "recomputes": [EvidenceId.from_number(1).value]}), reason="plain value")
        refuses("a fact without its full provenance", lambda: provenance_graph.make_node(
            kinds.ASTRONOMICAL, **{**fact.fields(), "provenance": {"profile_name": "parashari_lahiri"}}),
                reason="every field of its calculation Provenance")
        refuses("a chart with a revision but no varga", lambda: provenance_graph.make_node(
            kinds.DERIVED_CHART, **{**chart.fields(), "varga": None}), reason="parent chart")
        refuses("a stored node under another kind", lambda: provenance_graph.node_from_row(
            origin.key, "timing", provenance_graph.node_to_row(origin)[2]), reason="not a node record")
        refuses("a stored node of another schema", lambda: provenance_graph.node_from_row(
            origin.key, "input", json.dumps({"schema": "v0", "kind": "input", "identity": origin.fields()})),
                reason="not a node record")
        refuses("a stored node whose key is not its hash", lambda: provenance_graph.node_from_row(
            "e" * 64, "input", provenance_graph.node_to_row(origin)[2]), reason="not the hash of its identity")
        refuses("a chart the item does not name", lambda: provenance_graph.record_graph(
            EvidenceId.from_number(1), item, dataclasses.replace(candidate, label="other"), None,
            setting.rules[ProducingSystem.PARASHARI], {}), reason="not the ones the item names")
        refuses("a rule the item does not name", lambda: provenance_graph.record_graph(
            EvidenceId.from_number(1), item, candidate, None, setting.rules[ProducingSystem.KP], {}),
                reason="not the ones the item names")
        refuses("linked items the item does not name", lambda: provenance_graph.record_graph(
            EvidenceId.from_number(1), item, candidate, None, setting.rules[ProducingSystem.PARASHARI],
            {EvidenceId.from_number(LAST_TEST): item}), reason="exactly the ones the item names")
        refuses("a graph read of no items", lambda: store.graph(()), reason="one or more distinct")
        refuses("a graph read naming an item twice", lambda: store.graph((EvidenceId.from_number(1),) * 2),
                reason="one or more distinct")
        # A graph that cannot be written persists nothing and takes no number (AC1).
        store._db.execute("INSERT INTO graph_nodes (node_key, kind, payload) VALUES (?, ?, ?)",
                          (timing.key, "timing", json.dumps({"schema": provenance_graph.GRAPH_SCHEMA,
                                                             "kind": "timing", "identity": {"planted": True}})))
        refuses("a persist whose graph meets a forged node", lambda: store.persist(item),
                reason="recorded node is refused")
        if store.issued_count("EVD") != 0 or store.evidence_ids() != []:
            fail("a refused graph write took an EVD number or left an item")
        store.close()
    with tempfile.TemporaryDirectory() as folder:
        setting = _GraphWorld(Path(folder) / "evidence.sqlite")
        store: EvidenceStore = setting.store
        world = setting.world
        item = world.item(facts=("Mercury longitude",))
        candidate = store.entities.load(setting.owner).charts[0]
        origin = provenance_graph.input_node(item.entity, item.chart, candidate)
        fact = provenance_graph.astronomical_node(item.entity, item.chart, item.lineage.inputs[0])
        for node in (origin, fact):
            store._db.execute("INSERT INTO graph_nodes (node_key, kind, payload) VALUES (?, ?, ?)",
                              provenance_graph.node_to_row(node))
        store._db.execute("INSERT INTO graph_edges (source_key, kind, target_key, position) VALUES (?, ?, ?, 0)",
                          (fact.key, "derives_from", origin.key))
        refuses("an edge that would close a cycle on write", lambda: store.persist(item), reason="would close a cycle")
        if store.issued_count("EVD") != 0:
            fail("a write refused for a cycle took an EVD number")
        store.close()
    with tempfile.TemporaryDirectory() as folder:
        setting = _GraphWorld(Path(folder) / "evidence.sqlite")
        store: EvidenceStore = setting.store
        world = setting.world
        first = store.persist(world.item())
        second = store.persist(world.item(derived_from=(first,)))
        for statement in ("UPDATE graph_nodes SET payload = 'x'", "DELETE FROM graph_nodes",
                          "UPDATE graph_edges SET position = 9", "DELETE FROM graph_edges"):
            refuses(f"direct SQL: {statement}", lambda statement=statement: store._db.execute(statement),
                    reason="append-only")
        keys = [provenance_graph.evidence_node(evidence_id, store.load(evidence_id)).key for evidence_id in
                (first, second)]
        store._db.execute("INSERT INTO graph_edges (source_key, kind, target_key, position) VALUES (?, ?, ?, 0)",
                          ("f" * 64, "derives_from", keys[0]))
        refuses("a dangling edge planted by direct SQL, read", lambda: store.item_graph(first), reason="dangling")
        refuses("a dangling edge planted by direct SQL, read whole", lambda: store.recorded_graph(),
                reason="dangling")
        store.close()
    with tempfile.TemporaryDirectory() as folder:
        setting = _GraphWorld(Path(folder) / "evidence.sqlite")
        store: EvidenceStore = setting.store
        world = setting.world
        first = store.persist(world.item())
        second = store.persist(world.item(derived_from=(first,)))
        keys = [provenance_graph.evidence_node(evidence_id, store.load(evidence_id)).key for evidence_id in
                (first, second)]
        store._db.execute("INSERT INTO graph_edges (source_key, kind, target_key, position) VALUES (?, ?, ?, 0)",
                          (keys[1], "derives_from", keys[0]))
        refuses("a cycle planted by direct SQL, read", lambda: store.item_graph(second), reason="not acyclic")
        refuses("a cycle planted by direct SQL, read whole", lambda: store.recorded_graph(), reason="not acyclic")
        refuses("an incident read across a planted cycle", lambda: store.incident(keys[0]), reason="not acyclic")
        store.close()
    # CEO HOLD on PR #59: a structurally valid, acyclic row no item's records justify is refused by every real read.
    for source, kind, target, position in FALSE_ANCESTRY:
        with tempfile.TemporaryDirectory() as folder:
            setting = _GraphWorld(Path(folder) / "evidence.sqlite")
            store: EvidenceStore = setting.store
            first, _second, nodes = _two_chart_items(setting)
            store.item_graph(first)
            _plant_edge(store, nodes, source, kind, target, position)
            for read, action in (("item_graph", lambda: store.item_graph(first)),
                                 ("graph", lambda: store.graph((first,))),
                                 ("recorded_graph", lambda: store.recorded_graph()),
                                 ("incident", lambda: store.incident(nodes[target].key)),
                                 ("reproduce", lambda: store.reproduce(first))):
                refuses(f"{read} of an unaccounted edge from {source} to {target}", action,
                        reason="do not account for it")
            store.close()
    return {"classification": "negative_control", "refusals_verified": len(refused), "refused": sorted(refused)}


def gate_r_graph_agreement():
    """The graph's agreement with the evidence: from its graph alone each item's inputs, chart, varga, timing, rule
    and links are reproduced exactly; completeness statements sit on its node; the recorded graph is exactly what the
    items' records give; incident reads agree with it (ADR-0122 AC6, AC7, AC11). Each comparator rejects planted
    violations, and a deliberately broken comparator is distinguishable from the real one."""

    controls = {}
    with tempfile.TemporaryDirectory() as folder:
        setting = _GraphWorld(Path(folder) / "evidence.sqlite")
        store: EvidenceStore = setting.store
        ids = setting.populate()
        for evidence_id in ids:
            item = store.load(evidence_id)
            if not graph_reproduces(store.item_graph(evidence_id), evidence_id, item) or \
                    store.reproduce(evidence_id) != provenance_graph.recorded_fields(item):
                fail(f"{evidence_id} is not reproduced exactly from its recorded graph")
            node = provenance_graph.evidence_node(evidence_id, item).fields()
            if (node["inputs_complete"], node["derivations_complete"]) != (item.lineage.inputs_complete,
                                                                          item.lineage.derivations_complete):
                fail("an item's completeness statements are not on its evidence node")
        recorded = store.recorded_graph()
        expected = [expected_graph(store, evidence_id) for evidence_id in ids]
        if not graph_accounts_for(recorded, expected) or store.graph(ids) != recorded:
            fail("the recorded graph is not exactly what the items' records give")
        for node in recorded.nodes:
            incoming, outgoing = store.incident(node.key)
            if edge_keys(incoming) != edge_keys(edge for edge in recorded.edges if edge.target.key == node.key) or \
                    edge_keys(outgoing) != edge_keys(edge for edge in recorded.edges if edge.source.key == node.key):
                fail("an incident read disagrees with the recorded graph")
        # Negative controls, invalid by construction: each planted graph loses or bends exactly one recorded fact.
        first, linked, recomputed = ids[0], ids[2], ids[3]
        for label, evidence_id, drop in (
                ("a graph losing one input", first, lambda edge: edge.source.kind is
                 provenance_graph.NodeKind.ASTRONOMICAL and edge.position == 2),
                ("a graph losing a derivation link", linked, lambda edge: edge.source.kind is
                 provenance_graph.NodeKind.EVIDENCE and edge.position == 1),
                ("a graph losing the recomputation link", recomputed, lambda edge: edge.source.kind is
                 provenance_graph.NodeKind.EVIDENCE and edge.source.fields()["evidence"] == first.value),
                ("a graph losing its rule", first, lambda edge: edge.source.kind is provenance_graph.NodeKind.RULE)):
            full = store.item_graph(evidence_id)
            target = provenance_graph.evidence_node(evidence_id, store.load(evidence_id)).key
            planted = provenance_graph.Graph(nodes=full.nodes, edges=tuple(
                edge for edge in full.edges if not (edge.target.key == target and drop(edge))))
            if len(planted.edges) != len(full.edges) - 1 or graph_reproduces(planted, evidence_id,
                                                                             store.load(evidence_id)):
                fail(f"the reproduction comparator accepted {label}")
            controls[f"{label} rejected"] = True
        full = store.item_graph(first)
        swapped = provenance_graph.Graph(nodes=full.nodes, edges=tuple(
            dataclasses.replace(edge, position={0: 1, 1: 0}[edge.position])
            if edge.source.kind is provenance_graph.NodeKind.ASTRONOMICAL and edge.position in (0, 1) else edge
            for edge in full.edges))
        if graph_reproduces(swapped, first, store.load(first)):
            fail("the reproduction comparator accepted inputs out of their recorded order")
        controls["inputs out of their recorded order rejected"] = True
        itself = lambda graph, evidence_id: provenance_graph.recorded_fields(store.load(evidence_id))
        lossy = provenance_graph.Graph(nodes=full.nodes, edges=tuple(
            edge for edge in full.edges if edge.source.kind is not provenance_graph.NodeKind.TIMING))
        if graph_reproduces(lossy, first, store.load(first)) or not graph_reproduces(lossy, first, store.load(first),
                                                                                     itself):
            fail("a reproduction comparator reading the item instead of the graph was not distinguishable")
        controls["a reproduction comparator reading the item, not the graph, rejected"] = True
        extra_edge = provenance_graph.Edge(
            source=[node for node in recorded.nodes if node.kind is provenance_graph.NodeKind.TIMING and
                    node.fields()["chart_label"] == "annual"][0],
            kind=provenance_graph.EdgeKind.DERIVES_FROM,
            target=provenance_graph.evidence_node(ids[1], store.load(ids[1])), position=0)
        if edge_keys([extra_edge]) <= edge_keys(recorded.edges):
            fail("the planted extra edge is already recorded, so it tests nothing")
        padded = provenance_graph.Graph(nodes=recorded.nodes, edges=recorded.edges + (extra_edge,))
        nodes_only = lambda edges: set()
        if graph_accounts_for(padded, expected) or not graph_accounts_for(padded, expected, nodes_only):
            fail("an agreement comparator ignoring edges was not distinguishable from the real one")
        controls["an edge the records do not account for rejected"] = True
        controls["an agreement comparator ignoring edges rejected"] = True
        unexpected = provenance_graph.make_node(provenance_graph.NodeKind.TIMING, **{
            **[node for node in recorded.nodes if node.kind is provenance_graph.NodeKind.TIMING][0].fields(),
            "label": "planted"})
        if graph_accounts_for(provenance_graph.Graph(nodes=recorded.nodes + (unexpected,), edges=recorded.edges),
                              expected):
            fail("the agreement comparator accepted a node the records do not account for")
        controls["a node the records do not account for rejected"] = True
        # The comparator every persisted read uses (CEO HOLD on PR #59), against planted graphs.
        moved = next(edge for edge in recorded.edges if edge.position == 0)
        if provenance_graph.unjustified_rows(recorded, expected) != ():
            fail("the read comparator rejected a graph the items' records justify")
        for label, planted, reason in (
                ("an edge no record justifies", padded, "unaccounted edge"),
                ("a node no record justifies", provenance_graph.Graph(nodes=recorded.nodes + (unexpected,),
                                                                      edges=recorded.edges), "unaccounted node"),
                ("every recorded node gone missing", provenance_graph.Graph(nodes=(), edges=()), "missing node"),
                ("a recorded edge gone missing", provenance_graph.Graph(nodes=recorded.nodes, edges=recorded.edges[1:]),
                 "missing edge"),
                ("an edge at another position", provenance_graph.Graph(nodes=recorded.nodes, edges=tuple(
                    dataclasses.replace(edge, position=9) if edge is moved else edge for edge in recorded.edges)),
                 "unaccounted edge")):
            if not any(reason in row for row in provenance_graph.unjustified_rows(planted, expected)):
                fail(f"the read comparator accepted {label}")
            controls[f"the read comparator rejects {label}"] = True
        store.close()
    # The real read path: the planted false ancestry is refused, and each deliberately weakened comparator, put in the
    # real comparator's place, lets the same read accept it. The refusal is therefore the comparator's doing.
    with tempfile.TemporaryDirectory() as folder:
        setting = _GraphWorld(Path(folder) / "evidence.sqlite")
        store: EvidenceStore = setting.store
        first, _second, nodes = _two_chart_items(setting)
        _plant_edge(store, nodes, "other input", "derives_from", "natal chart", 0)
        false_edge = (nodes["other input"].key, nodes["natal chart"].key)

        def direct_edges_only(recorded_rows, justified):
            direct = lambda edges: {(edge.source.key, edge.kind, edge.target.key, edge.position) for edge in edges
                                    if edge.target.kind is provenance_graph.NodeKind.EVIDENCE}
            return tuple(direct(recorded_rows.edges) ^ direct(edge for each in justified for edge in each.edges))

        def missing_rows_only(recorded_rows, justified):
            return tuple(row for row in provenance_graph.unjustified_rows(recorded_rows, justified)
                         if row.startswith("missing"))

        for label, weak in (("checking only edges into evidence nodes", direct_edges_only),
                            ("reporting only missing rows", missing_rows_only)):
            try:
                store.item_graph(first)
                fail("the real read accepted an edge no item's records justify")
            except StoreError as exc:
                if "do not account for it" not in str(exc):
                    fail(f"the real read refused the planted edge for another reason: {exc}")
            store._unjustified = weak
            accepted = store.item_graph(first)
            del store._unjustified
            if false_edge not in {(edge.source.key, edge.target.key) for edge in accepted.edges}:
                fail(f"a comparator {label} was not distinguishable from the real one on the real read path")
            controls[f"a read comparator {label} rejected"] = True
        store.close()
    return {"classification": "structural_integrity", "items_reproduced": len(ids), "mismatches": 0,
            "controls_rejected": len(controls), "controls": sorted(controls)}


# ------------------------------------------------------------------ evidence read integrity (ADR-0124, finding F1)

FORGED_ID, FORGED_PARENT_ID = EvidenceId.from_number(500), EvidenceId.from_number(499)


class _Forgery:
    """Writes rows straight into the tables, around persist(), as a forger with database access would."""

    def __init__(self, setting: _GraphWorld):
        self.setting, self.store, self.world = setting, setting.store, setting.world
        self.parashari, self.kp = setting.rules[ProducingSystem.PARASHARI], setting.rules[ProducingSystem.KP]
        self.candidate = setting.store.entities.load(setting.owner).charts[0]
        self.unissued = RuleId.from_number(LAST_TEST // 1000)
        self.good = setting.store.persist(setting.world.item())

    def row(self, item, evidence_id=FORGED_ID, payload_id=None, entity=None, recomputes=None) -> None:
        recorded = None if item.recomputes is None else item.recomputes.value
        self.store._db.execute(
            "INSERT INTO evidence_items (evidence_id, entity_id, recomputes, payload) VALUES (?, ?, ?, ?)",
            (evidence_id.value, entity or item.entity.value, recorded if recomputes is None else recomputes,
             json.dumps(item_to_record(payload_id or evidence_id, item))))

    def graph(self, item, rule, evidence_id=FORGED_ID, linked=None) -> None:
        built = provenance_graph.record_graph(evidence_id, item, self.candidate, None, rule, linked or {})
        for node in built.nodes:
            self.store._db.execute("INSERT OR IGNORE INTO graph_nodes (node_key, kind, payload) VALUES (?, ?, ?)",
                                   provenance_graph.node_to_row(node))
        for edge in built.edges:
            self.store._db.execute("INSERT OR IGNORE INTO graph_edges (source_key, kind, target_key, position) "
                                   "VALUES (?, ?, ?, ?)", (edge.source.key, edge.kind.value, edge.target.key,
                                                           edge.position))

    def reference(self, rule=None, variant="base"):
        return RuleReference(rule=rule or self.unissued, version=1, variant=variant)

    def unregistered(self, evidence_id=FORGED_ID):
        rule = dataclasses.replace(self.parashari, rule=self.unissued)
        item = self.world.item(rule=self.reference())
        self.row(item, evidence_id)
        self.graph(item, rule, evidence_id)
        return item


def _forge_unregistered_no_graph(forgery: _Forgery) -> str:
    forgery.row(forgery.world.item(rule=forgery.reference()))
    return "missing graph"


def _forge_unregistered_with_graph(forgery: _Forgery) -> str:
    forgery.unregistered()
    return "is not registered"


def _forge_registered_no_graph(forgery: _Forgery) -> str:
    forgery.row(forgery.world.item(facts=("Saturn longitude",)))
    return "missing graph"


def _forge_other_school(forgery: _Forgery) -> str:
    kp = forgery.kp
    item = forgery.world.item(rule=RuleReference(rule=kp.rule, version=kp.version, variant=kp.spec.variant),
                              declared_strength=kp.spec.declared_strength)
    forgery.row(item)
    forgery.graph(item, kp)
    return "systems stay isolated"


def _forge_other_strength(forgery: _Forgery) -> str:
    item = forgery.world.item(declared_strength="planted")
    forgery.row(item)
    forgery.graph(item, forgery.parashari)
    return "declared strength"


def _forge_unpublished_variant(forgery: _Forgery) -> str:
    base = forgery.parashari
    rule = dataclasses.replace(base, spec=dataclasses.replace(base.spec, variant="forged"))
    forgery.store._db.execute("INSERT INTO registered_rule_versions (rule_id, version, variant, payload) VALUES "
                              "(?, ?, ?, ?)", (rule.rule.value, 1, "forged", json.dumps(rule_to_record(rule))))
    item = forgery.world.item(rule=forgery.reference(rule.rule, "forged"))
    forgery.row(item)
    forgery.graph(item, rule)
    return "not published by the pinned registry"


def _forge_payload_of_another_item(forgery: _Forgery) -> str:
    forgery.row(forgery.world.item(), payload_id=forgery.good)
    return "does not match its row"


def _forge_entity_column(forgery: _Forgery) -> str:
    item = forgery.world.item(facts=("Venus longitude",))
    forgery.row(item, entity=forgery.setting.derived.value)
    forgery.graph(item, forgery.parashari)
    return "does not match its row"


def _forge_recomputes_column(forgery: _Forgery) -> str:
    item = forgery.world.item(facts=("Venus longitude",))
    forgery.row(item, recomputes=forgery.good.value)
    forgery.graph(item, forgery.parashari)
    return "does not match its row"


def _forge_ancestor(forgery: _Forgery) -> str:
    parent = forgery.unregistered(FORGED_PARENT_ID)
    item = forgery.world.item(facts=("Mercury longitude",), derived_from=(FORGED_PARENT_ID,))
    forgery.row(item)
    forgery.graph(item, forgery.parashari, linked={FORGED_PARENT_ID: parent})
    return "is not registered"


FORGERIES = (("a rule never registered, with no graph", _forge_unregistered_no_graph),
             ("a rule never registered, with a matching forged graph", _forge_unregistered_with_graph),
             ("a registered rule, with no graph", _forge_registered_no_graph),
             ("another school's rule", _forge_other_school),
             ("another declared strength", _forge_other_strength),
             ("an unpublished variant at the pinned snapshot", _forge_unpublished_variant),
             ("a payload naming another item", _forge_payload_of_another_item),
             ("an entity column that disagrees", _forge_entity_column),
             ("a recomputes column that disagrees", _forge_recomputes_column),
             ("a forged ancestor", _forge_ancestor))


def gate_s_evidence_read_integrity():
    """Every evidence read refuses a row written around persist() that breaks the registered-rule or graph-integrity
    requirements, and still serves legitimate records, those under an earlier snapshot included. Each real check is then
    weakened in turn, and the same read accepts the forgery (ADR-0124; H4 s4; ADR-0122 AC5, AC7)."""

    refused, controls, preserved = {}, {}, {}

    def refuses(label, action, reason=""):
        try:
            action()
        except StoreError as exc:
            if reason not in str(exc):
                fail(f"{label} was refused for another reason: {exc}")
            refused[label] = True
            return
        fail(f"not refused: {label}")

    for label, plant in FORGERIES:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            setting = _GraphWorld(Path(folder) / "evidence.sqlite")
            store: EvidenceStore = setting.store
            forgery = _Forgery(setting)
            good, reason = forgery.good, plant(forgery)
            refuses(f"load of {label}", lambda: store.load(FORGED_ID), reason)
            for read, action in (("evidence_ids", lambda: store.evidence_ids()),
                                 ("join", lambda: store.join((good, FORGED_ID))),
                                 ("counts", lambda: store.counts()),
                                 ("classify", lambda: store.classify(good, FORGED_ID)),
                                 ("relate", lambda: store.relate(good, FORGED_ID)),
                                 ("item_graph", lambda: store.item_graph(FORGED_ID)),
                                 ("reproduce", lambda: store.reproduce(FORGED_ID)),
                                 ("recorded_graph", lambda: store.recorded_graph())):
                refuses(f"{read} with {label}", action)
            if store.load(good) != setting.world.item() or store.item_graph(good).nodes == ():
                fail(f"{label} took a legitimate item down with it")
            preserved[f"a legitimate item beside {label}"] = True
            store.close()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        setting = _GraphWorld(Path(folder) / "evidence.sqlite")
        store: EvidenceStore = setting.store
        forgery = _Forgery(setting)
        forgery.unregistered(FORGED_PARENT_ID)
        refuses("persist naming a forged parent", lambda: store.persist(setting.world.item(
            derived_from=(FORGED_PARENT_ID,))), "is not registered")
        if store.issued_count("EVD") != 1:
            fail("a refused persist took an EVD number")
        forgery.row(setting.world.item(rule=forgery.reference(), recomputes=forgery.good))
        refuses("recomputations listing a forged recomputation", lambda: store.recomputations(forgery.good))
        record = relationship_to_record(Relationship(forgery.good, FORGED_ID, DependencyClass.UNKNOWN, False, "planted"))
        store._db.execute("INSERT INTO evidence_relationships (first_id, second_id, payload) VALUES (?, ?, ?)",
                          (forgery.good.value, FORGED_ID.value, json.dumps(record)))
        refuses("relationships naming a forged item", lambda: store.relationships())
        refuses("relationship_counts naming a forged item", lambda: store.relationship_counts())
        store.close()
    # Legitimate records stay readable, those recorded under an earlier snapshot included.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        setting = _GraphWorld(Path(folder) / "evidence.sqlite")
        store: EvidenceStore = setting.store
        ids = setting.populate()
        items = [store.load(evidence_id) for evidence_id in ids]
        store.relate(ids[0], ids[1])
        if store.evidence_ids() != ids or store.join(ids) != items or store.recomputations(ids[0]) != [ids[3]] or \
                len(store.relationships()) != 1 or set(store.counts()["total"]) != set(ids):
            fail("a legitimate record was not served by every read")
        preserved["legitimate items through every read"] = True
        in_force = rule_registry.pinned
        later = rule_registry.RuleRegistry(in_force().rules(), "0" * 64)
        rule_registry.pinned = lambda: later
        try:
            if [store.load(evidence_id) for evidence_id in ids] != items or store.evidence_ids() != ids or \
                    not store.recorded_graph().nodes:
                fail("evidence recorded under an earlier snapshot is no longer readable")
            preserved["evidence recorded under an earlier snapshot"] = True
            refuses("new evidence under an earlier snapshot", lambda: store.persist(setting.world.item()),
                    "another snapshot")

            def too_strict(item):
                rule = store.rule_version(item.rule)
                if rule.spec.knowledge_snapshot_hash != later.snapshot_sha256:
                    raise StoreError("another snapshot")
                return rule

            store._admitted_rule = too_strict
            refuses("a planted check demanding the snapshot in force, on legitimate history",
                    lambda: store.load(ids[0]), "another snapshot")
            del store._admitted_rule
            controls["a read check demanding the snapshot in force rejected: it refuses legitimate history"] = True
        finally:
            rule_registry.pinned = in_force
        store.close()
    # Each real check does the refusing: weakened in turn, the same read accepts the forgery.
    for label, plant, check, weak in (
            ("the registered-rule lookup", _forge_unregistered_with_graph, "_admitted_rule",
             lambda forgery: lambda item: dataclasses.replace(forgery.parashari, rule=forgery.unissued)),
            ("the rule's fit to the item", _forge_other_strength, "_require_fit",
             lambda forgery: lambda item, rule: None),
            ("the exact-publication check", _forge_unpublished_variant, "_require_published",
             lambda forgery: lambda item, rule, registry: None),
            ("the row identity check", _forge_entity_column, "_require_row_identity",
             lambda forgery: lambda *row: None),
            ("the graph check", _forge_registered_no_graph, "graph", lambda forgery: lambda evidence_ids: None)):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            setting = _GraphWorld(Path(folder) / "evidence.sqlite")
            store: EvidenceStore = setting.store
            forgery = _Forgery(setting)
            reason = plant(forgery)
            refuses(f"the real read, before weakening {label}", lambda: store.load(FORGED_ID), reason)
            store.__setattr__(check, weak(forgery))
            if store.load(FORGED_ID) is None:
                fail(f"weakening {label} did not change the read")
            controls[f"{label}, weakened, admits the forgery on the real read path"] = True
            store.close()
    return {"classification": "negative_control", "forgeries": len(FORGERIES), "refusals_verified": len(refused),
            "legitimate_reads_preserved": len(preserved), "controls_rejected": len(controls),
            "refused": sorted(refused), "preserved": sorted(preserved), "controls": sorted(controls)}


# ------------------------------------------------------------------ relationship integrity (ADR-0125, finding F2)

RELATIONSHIP_PAIRS = {"derived": DependencyClass.DERIVED, "shared origin": DependencyClass.SHARED_ORIGIN,
                      "independent": DependencyClass.INDEPENDENT,
                      "independent and conflicting": DependencyClass.INDEPENDENT, "unknown": DependencyClass.UNKNOWN}


def _relationship_pairs(setting: _GraphWorld) -> dict:
    """One legitimate pair of synthetic items for each relationship the store can classify."""

    store: EvidenceStore = setting.store
    world = setting.world

    def put(*args, **changes):
        return store.persist(world.item(*args, **changes))

    sun, jupiter, venus = put(facts=("Sun longitude",)), put(facts=("Jupiter longitude",)), put(facts=("Venus longitude",))
    return {"derived": (sun, put(facts=("Mars longitude",), derived_from=(sun,))),
            "shared origin": (jupiter, put(ProducingSystem.KP, facts=("Jupiter longitude",))),
            "independent": (venus, put(ProducingSystem.KP, facts=("Mercury longitude",))),
            "independent and conflicting": (venus, put(ProducingSystem.KP, facts=("Saturn longitude",),
                                                       polarity=Polarity.NEGATIVE)),
            "unknown": (put(facts=("Rahu longitude",)), put(facts=("Ketu longitude",)))}


def _plant_relationship(store: EvidenceStore, first_id: str, second_id: str, payload: str) -> None:
    store._db.execute("INSERT INTO evidence_relationships (first_id, second_id, payload) VALUES (?, ?, ?)",
                      (first_id, second_id, payload))


def _relationship_forgeries(store: EvidenceStore, pairs: dict, other_id, forged_id) -> list:
    """Each forgery as (label, first column, second column, payload, the reason it must be refused for)."""

    def true_record(name):
        return json.loads(json.dumps(relationship_to_record(store.classify(*pairs[name]))))

    out = []
    for name, truth in RELATIONSHIP_PAIRS.items():
        first, second = (value.value for value in pairs[name])
        for kind in DependencyClass:
            if kind is not truth:
                record = true_record(name)
                record["relationship"]["dependency"] = kind.value
                out.append((f"{kind.value} forged on a {name} pair", first, second, json.dumps(record),
                            "measured evidence" if kind is DependencyClass.CORRELATED else
                            "not supported by its source evidence"))
        record = true_record(name)
        record["relationship"]["conflicting"] = not record["relationship"]["conflicting"]
        out.append((f"a forged conflict flag on a {name} pair", first, second, json.dumps(record), "conflict flag"))
        record = true_record(name)
        record["relationship"]["basis"] = "planted explanation"
        out.append((f"a forged explanation on a {name} pair", first, second, json.dumps(record), "basis"))
    first, second = (value.value for value in pairs["derived"])

    def changed(change):
        record = true_record("derived")
        change(record)
        return json.dumps(record)

    out += [
        ("the payload naming the pair in the other order", first, second, changed(lambda r: r["relationship"].update(
            first=second, second=first)), "does not match its row"),
        ("the row's columns naming another item", first, pairs["unknown"][0].value, changed(lambda r: None),
         "does not match its row"),
        ("an item that does not exist", first, other_id.value, changed(lambda r: r["relationship"].update(
            second=other_id.value)), "no such evidence item"),
        ("one item related to itself", first, first, changed(lambda r: r["relationship"].update(second=first)),
         "two different evidence items"),
        ("an item that fails the read checks", first, forged_id.value, changed(lambda r: r["relationship"].update(
            second=forged_id.value)), "missing graph"),
        ("a payload that is not JSON", first, second, "{not json", "is refused"),
        ("another schema", first, second, changed(lambda r: r.update(schema="v0")), "not a relationship record"),
        ("a missing field", first, second, changed(lambda r: r["relationship"].pop("basis")), "only its model fields"),
        ("an extra field", first, second, changed(lambda r: r["relationship"].update(score=1)), "only its model fields"),
        ("an undeclared class", first, second, changed(lambda r: r["relationship"].update(dependency="proven")),
         "is refused"),
        ("a conflict flag that is not boolean", first, second, changed(lambda r: r["relationship"].update(
            conflicting="no")), "conflict is recorded"),
        ("an empty explanation", first, second, changed(lambda r: r["relationship"].update(basis=" ")), "basis"),
    ]
    return out


def gate_t_relationship_integrity():
    """A persisted relationship is returned only if its identities match its row, both items pass the evidence read
    checks, their provenance agrees, and classifying the same immutable items gives exactly the recorded dependency,
    conflict flag and basis. Legitimate relationships, UNKNOWN among them, stay readable. Each real check is then
    weakened in turn, and the same read accepts the forgery (ADR-0125; H4 s10; ADR-0021 D5)."""

    refused, controls, preserved = {}, {}, {}

    def refuses(label, action, reason=""):
        try:
            action()
        except StoreError as exc:
            if reason not in str(exc):
                fail(f"{label} was refused for another reason: {exc}")
            refused[label] = True
            return
        fail(f"not refused: {label}")

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        root = Path(folder)
        base = root / "base.sqlite"
        setting = _GraphWorld(base)
        store: EvidenceStore = setting.store
        pairs = _relationship_pairs(setting)
        other_id, forged_id = EvidenceId.from_number(900), EvidenceId.from_number(901)
        unregistered = setting.world.item(rule=RuleReference(rule=RuleId.from_number(LAST_TEST // 1000), version=1,
                                                             variant="base"))
        forgeries = _relationship_forgeries(store, pairs, other_id, forged_id)
        recorded = [store.relate(*pairs[name]) for name in RELATIONSHIP_PAIRS]
        if [item.dependency for item in recorded] != list(RELATIONSHIP_PAIRS.values()) or store.relationships() != recorded:
            fail("a legitimate relationship did not read back as recorded")
        preserved["every legitimate relationship reads back as recorded"] = True
        counts = store.relationship_counts()
        if counts[DependencyClass.UNKNOWN.value] != (pairs["unknown"],) or counts[DependencyClass.INDEPENDENT.value] != (
                pairs["independent"], pairs["independent and conflicting"]) or \
                counts["conflicting"] != (pairs["independent and conflicting"],):
            fail("the relationship counts do not keep UNKNOWN, INDEPENDENT and conflict apart")
        preserved["UNKNOWN stays its own class, never counted as INDEPENDENT"] = True
        store.close()

        def copy_of(name: str) -> Path:
            target = root / f"{name}.sqlite"
            shutil.copyfile(base, target)
            return target

        for index, (label, first_id, second_id, payload, reason) in enumerate(forgeries):
            forged: EvidenceStore = EvidenceStore(copy_of(f"forged{index}"))
            forged._db.execute("INSERT INTO evidence_items (evidence_id, entity_id, recomputes, payload) VALUES "
                               "(?, ?, NULL, ?)", (forged_id.value, unregistered.entity.value,
                                                   json.dumps(item_to_record(forged_id, unregistered))))
            _plant_relationship(forged, first_id, second_id, payload)
            refuses(f"relationships with {label}", lambda: forged.relationships(), reason)
            refuses(f"relationship_counts with {label}", lambda: forged.relationship_counts(), reason)
            forged.close()
        # Legitimate history: appended records, both orders, later evidence, a reopen, and a later snapshot.
        kept: EvidenceStore = EvidenceStore(copy_of("kept"))
        first, second = pairs["shared origin"]
        history = recorded + [kept.relate(first, second), kept.relate(first, second), kept.relate(second, first)]
        if kept.relationships() != history:
            fail("appended relationship history did not read back in order")
        preserved["appended history, both orders of a pair"] = True
        kept.persist(setting.world.item(facts=("Neptune longitude",), derived_from=(pairs["derived"][1],)))
        if kept.relationships() != history:
            fail("later evidence changed what an earlier relationship reads as")
        preserved["a relationship beside later evidence"] = True
        in_force = rule_registry.pinned
        later = rule_registry.RuleRegistry(in_force().rules(), "0" * 64)
        rule_registry.pinned = lambda: later
        try:
            if kept.relationships() != history:
                fail("a relationship under an earlier snapshot is no longer readable")
        finally:
            rule_registry.pinned = in_force
        preserved["a relationship under an earlier snapshot"] = True
        kept.close()
        reopened: EvidenceStore = EvidenceStore(root / "kept.sqlite")
        if reopened.relationships() != history:
            fail("a relationship did not survive a reopen")
        preserved["a relationship after a reopen"] = True
        reopened.close()

        def ignoring(field):
            def compare(mine, supported):
                return tuple(name for name, one, other in (("dependency", mine.dependency, supported.dependency),
                                                           ("conflict flag", mine.conflicting, supported.conflicting),
                                                           ("basis", mine.basis, supported.basis))
                             if one != other and name != field)
            return compare

        # Each real check does the refusing: weakened in turn, the same read accepts the forgery.
        by_label = {label: (first_id, second_id, payload) for label, first_id, second_id, payload, _reason in forgeries}
        for label, forgery, check, weak in (
                ("the dependency comparison", "independent forged on a derived pair", "_unsupported_fields",
                 ignoring("dependency")),
                ("the conflict-flag comparison", "a forged conflict flag on a derived pair", "_unsupported_fields",
                 ignoring("conflict flag")),
                ("the explanation comparison", "a forged explanation on a derived pair", "_unsupported_fields",
                 ignoring("basis")),
                ("the row identity check", "the row's columns naming another item", "_require_relationship_row",
                 lambda *row: None)):
            target: EvidenceStore = EvidenceStore(copy_of(f"weak{len(controls)}"))
            _plant_relationship(target, *by_label[forgery])
            refuses(f"the real read, before weakening {label}", lambda: target.relationships())
            target.__setattr__(check, weak)
            if len(target.relationships()) != len(recorded) + 1:
                fail(f"weakening {label} did not change the read")
            controls[f"{label}, weakened, admits the forgery on the real read path"] = True
            target.close()
        strict: EvidenceStore = EvidenceStore(copy_of("strict"))
        strict.__setattr__("_unsupported_fields", lambda mine, supported: (
            ("dependency",) if mine.dependency is DependencyClass.UNKNOWN else ()))
        refuses("a planted check refusing every UNKNOWN record", lambda: strict.relationships(), "dependency")
        controls["a check refusing legitimate UNKNOWN records rejected"] = True
        strict.close()
        lenient: EvidenceStore = EvidenceStore(copy_of("lenient"))
        _plant_relationship(lenient, *by_label["independent forged on a derived pair"])
        lenient.__setattr__("_unsupported_fields", lambda mine, supported: ())
        if lenient.relationship_counts()[DependencyClass.INDEPENDENT.value].count(pairs["derived"]) != 1:
            fail("a comparator accepting everything was not distinguishable from the real one")
        controls["a comparator accepting everything would report a false INDEPENDENT"] = True
        lenient.close()
    return {"classification": "negative_control", "forgeries": len(forgeries), "refusals_verified": len(refused),
            "legitimate_reads_preserved": len(preserved), "controls_rejected": len(controls),
            "refused": sorted(refused), "preserved": sorted(preserved), "controls": sorted(controls)}


# ------------------------------------------------------------------ historical rule integrity (ADR-0127, limit L1)

EARLIER_SNAPSHOT = "f" * 64


def _earlier(rule: RuleVersion, **spec) -> RuleVersion:
    """A rule version as recorded under an earlier snapshot, with any planted change."""

    return dataclasses.replace(rule, spec=dataclasses.replace(rule.spec, **{"knowledge_snapshot_hash": EARLIER_SNAPSHOT,
                                                                          **spec}))


def _plant_historical(forgery: _Forgery, rule: RuleVersion, system=ProducingSystem.PARASHARI):
    forgery.store._db.execute("INSERT INTO registered_rule_versions (rule_id, version, variant, payload) VALUES "
                              "(?, ?, ?, ?)", (rule.rule.value, rule.version, rule.spec.variant,
                                               json.dumps(rule_to_record(rule))))
    item = forgery.world.item(system, rule=RuleReference(rule=rule.rule, version=rule.version, variant=rule.spec.variant),
                              declared_strength=rule.spec.declared_strength)
    forgery.row(item)
    forgery.graph(item, rule)
    return item


def _published(key: str, version: int, variant: str) -> RuleVersion:
    registry = rule_registry.pinned()
    return registry.rule_version(registry.by_key(key), version, variant)


HISTORICAL_FORGERIES = (
    ("a RUL never issued", lambda forgery: _plant_historical(forgery, dataclasses.replace(
        _earlier(_published(PARASHARI_KEY, 2, "base")), rule=forgery.unissued)), "never issued"),
    ("a school the allocation history contradicts", lambda forgery: _plant_historical(
        forgery, _earlier(_published(VARIANTS_KEY, 1, "reading-a"), school=ProducingSystem.KP), ProducingSystem.KP),
     "by the allocation history"),
    ("a version never published", lambda forgery: _plant_historical(forgery, dataclasses.replace(
        _earlier(_published(PARASHARI_KEY, 2, "base")), version=99)), "never withdrawn"),
    ("a variant never published", lambda forgery: _plant_historical(
        forgery, _earlier(_published(PARASHARI_KEY, 1, "base"), variant="forged")), "never withdrawn"),
    ("rewritten content", lambda forgery: _plant_historical(
        forgery, _earlier(_published(PARASHARI_KEY, 2, "base"), content_hash="e" * 64)),
     "contradicts its immutable publication"),
    ("a rewritten declared strength", lambda forgery: _plant_historical(
        forgery, _earlier(_published(VARIANTS_KEY, 1, "reading-b"), declared_strength="planted")),
     "contradicts its immutable publication"),
)


def gate_u_historical_rule_integrity():
    """A rule version recorded under an earlier snapshot is read only as what the governed records prove: an RUL the
    allocation history issued, under its school, and a version still published unchanged, because a published version is
    never withdrawn or rewritten. Genuine history stays readable without the current snapshot hash. Each real check is
    then weakened in turn (ADR-0127; H4 s4; ADR-0121; ADR-0120 AC2)."""

    refused, controls, preserved = {}, {}, {}

    def refuses(label, action, reason=""):
        try:
            action()
        except StoreError as exc:
            if reason not in str(exc):
                fail(f"{label} was refused for another reason: {exc}")
            refused[label] = True
            return
        fail(f"not refused: {label}")

    for label, plant, reason in HISTORICAL_FORGERIES:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            setting = _GraphWorld(Path(folder) / "evidence.sqlite")
            store: EvidenceStore = setting.store
            forgery = _Forgery(setting)
            good = forgery.good
            plant(forgery)
            refuses(f"load of {label}", lambda: store.load(FORGED_ID), reason)
            for read, action in (("evidence_ids", lambda: store.evidence_ids()),
                                 ("join", lambda: store.join((good, FORGED_ID))),
                                 ("counts", lambda: store.counts()),
                                 ("classify", lambda: store.classify(good, FORGED_ID)),
                                 ("relate", lambda: store.relate(good, FORGED_ID)),
                                 ("item_graph", lambda: store.item_graph(FORGED_ID)),
                                 ("reproduce", lambda: store.reproduce(FORGED_ID)),
                                 ("recorded_graph", lambda: store.recorded_graph())):
                refuses(f"{read} with {label}", action, reason)
            if store.load(good) != setting.world.item():
                fail(f"{label} took a legitimate item down with it")
            preserved[f"a legitimate item beside {label}"] = True
            store.close()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        setting = _GraphWorld(Path(folder) / "evidence.sqlite")
        store: EvidenceStore = setting.store
        forgery = _Forgery(setting)
        item = _plant_historical(forgery, _earlier(_published(PARASHARI_KEY, 2, "base")))
        if store.load(FORGED_ID) != item or FORGED_ID not in store.evidence_ids() or \
                store.reproduce(FORGED_ID) != provenance_graph.recorded_fields(item) or \
                len(store.join((forgery.good, FORGED_ID))) != 2 or not store.recorded_graph().nodes:
            fail("a genuinely issued version recorded under an earlier snapshot was not readable")
        preserved["a genuinely issued version recorded under an earlier snapshot"] = True

        def too_strict(entry):
            rule = store.rule_version(entry.rule)
            if rule.spec.knowledge_snapshot_hash != rule_registry.pinned().snapshot_sha256:
                raise StoreError("another snapshot")
            return rule

        store._admitted_rule = too_strict
        refuses("a planted check demanding the current snapshot, on genuine history", lambda: store.load(FORGED_ID),
                "another snapshot")
        del store._admitted_rule
        controls["a check demanding the current snapshot rejected: it refuses genuine history"] = True
        store.close()
    # Each real check does the refusing: weakened, the same read accepts the forgery, or another check takes over.
    for label, index, weakened, outcome in (
            ("the publication check", 2, {"_require_unchanged_publication": lambda rule, registry: None}, "admitted"),
            ("the publication check, on rewritten content", 4,
             {"_require_unchanged_publication": lambda rule, registry: None}, "admitted"),
            ("both the history and publication checks", 0, {"_require_issued": lambda rule, issued: None,
                                                            "_require_unchanged_publication": lambda rule, registry: None},
             "admitted"),
            ("the history check alone", 0, {"_require_issued": lambda rule, issued: None}, "never withdrawn")):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            setting = _GraphWorld(Path(folder) / "evidence.sqlite")
            store: EvidenceStore = setting.store
            forgery = _Forgery(setting)
            _name, plant, reason = HISTORICAL_FORGERIES[index]
            plant(forgery)
            refuses(f"the real read, before weakening {label}", lambda: store.load(FORGED_ID), reason)
            for check, weak in weakened.items():
                store.__setattr__(check, weak)
            if outcome == "admitted":
                if store.load(FORGED_ID) is None:
                    fail(f"weakening {label} did not change the read")
                controls[f"{label}, weakened, admits the forgery on the real read path"] = True
            else:
                refuses(f"the read with {label} weakened", lambda: store.load(FORGED_ID), outcome)
                controls[f"{label}, weakened, leaves the publication check refusing: the checks are layered"] = True
            store.close()
    return {"classification": "negative_control", "forgeries": len(HISTORICAL_FORGERIES),
            "refusals_verified": len(refused), "legitimate_reads_preserved": len(preserved),
            "controls_rejected": len(controls), "refused": sorted(refused), "preserved": sorted(preserved),
            "controls": sorted(controls)}


# ------------------------------------------------------------------ INTERPRETATION prerequisites, Stage 1 (ADR-0130)

GENUINE_KEY = "genuine.test.parashari.tenth-lord-in-first"
#: A test source for the publication mechanism. It is not a real edition and the genuine test rule quotes nothing.
TEST_SOURCE = {"id": "SRC-TEST-0001", "school": "parashari", "work": "Test work, written for these checks",
               "edition": "Test edition", "language": "test", "witness_url": "https://example.invalid/witness",
               "witness_sha256": "0" * 64, "rights_basis": "test fixture; contains no source text"}
TEST_LOCATOR = "chapter 24, verse 109, page 325"
#: KP-P's operative locator (docs/KP_VERIFICATION_WORKSHEET.md L4), in the six-part format ADR-0139 s12 approves.
KP_P_LOCATOR = ('W-KP4; edition not stated; Reader IV; ch. 38 "When will I marry", heading "Is Marriage Promised?"; '
                'printed p. 121; PDF p. 125')


def _write_json(path: Path, data) -> None:
    path.write_bytes((json.dumps(data, sort_keys=True, indent=1) + "\n").encode("ascii"))


def sourced_copy(root: Path, name: str, change=None, history_change=None) -> tuple:
    """A copy of the pinned registry, rewritten as a sourced snapshot that publishes one genuine test rule from the test
    source, then changed by `change`. Returns the directory and the digest that loads it."""

    target = root / name
    shutil.copytree(rule_registry.DATA_DIR, target)
    history = json.loads((target / rule_registry.HISTORY_NAME).read_bytes())
    number = len(history["allocations"]) + 1
    history["allocations"].append({"key": GENUINE_KEY, "number": number, "school": "parashari"})
    if history_change:
        history_change(history)
    _write_json(target / rule_registry.HISTORY_NAME, history)
    snapshot = json.loads((target / "snapshot.json").read_bytes())
    base = rule_registry.pinned().lookup(rule_registry.pinned().by_key(PARASHARI_KEY), 1, "base")
    record = {**rule_registry.content_record(base), "rule": number, "key": GENUINE_KEY, "known_variants": ["base"],
              "citation": {"source": TEST_SOURCE["id"], "locator": TEST_LOCATOR},
              "statement": "Test statement written for these checks; it quotes no source.",
              "declared_strength": "not stated", "synthetic": False}
    _rehash(record)
    document = {"schema": rule_registry.SOURCED_SNAPSHOT_SCHEMA, "rules": snapshot["rules"] + [record],
                "sources": [dict(TEST_SOURCE)], "verifications": []}
    if change:
        change(document)
    _write_json(target / "snapshot.json", document)
    digest = hashlib.sha256((target / "snapshot.json").read_bytes()).hexdigest()
    manifest = json.loads((target / rule_registry.MANIFEST_NAME).read_bytes())
    manifest["sha256"] = digest
    _write_json(target / rule_registry.MANIFEST_NAME, manifest)
    return target, digest


def _genuine(document) -> dict:
    return document["rules"][-1]


def _claim_checked(document) -> None:
    _rehash(_genuine(document), certification={**_genuine(document)["certification"],
                                               "transcription_fidelity": "independently_checked"})


def _verification(document, **changes) -> dict:
    rule = _genuine(document)
    entry = {"rule": rule["rule"], "version": rule["version"], "variant": rule["variant"], "verifier": "test verifier",
             "transcription_sha256": rule_registry.statement_digest(rule["statement"]),
             "reviewed": list(rule_registry.VERIFIED_ASPECTS)}
    entry.update(changes)
    return entry


def _genuine_projection(registry: rule_registry.RuleRegistry, key: str = GENUINE_KEY) -> RuleVersion:
    """What a forger would write for a genuine rule: the shape of a projection, built around rule_version()."""

    item = registry.lookup(registry.by_key(key), 1, "base")
    return RuleVersion(rule=item.rule, version=1, spec=RuleSpec(
        school=item.school, content_hash=item.content_hash, knowledge_snapshot_hash=registry.snapshot_sha256,
        declared_strength=item.declared_strength, variant="base",
        provenance=RecordProvenance(source="the pinned rule registry", method="published snapshot",
                                    schema_version=rule_registry.SNAPSHOT_SCHEMA), data_class=DataClass.SYNTHETIC))


def gate_v_genuine_rule_publication():
    """The publication-only mechanism: a genuine rule is published only from an authorized source of its own school, at
    a precise locator, with any independent-checked claim backed by a matching verification; it is published for
    citation and never projected into evidence, by registration or by a row forged directly into the database. The
    pinned snapshot and its pin are unchanged, and a sourced snapshot keeps every earlier publication intact under G3
    (ADR-0130; ADR-0120 D1, AC11 as narrowed)."""

    refused, controls, preserved = {}, {}, {}

    def refuses(label, action, reason=""):
        try:
            action()
        except (rule_registry.RegistryError, StoreError) as exc:
            if reason not in str(exc):
                fail(f"{label} was refused for another reason: {exc}")
            refused[label] = True
            return
        fail(f"not refused: {label}")

    pinned = rule_registry.pinned()
    if pinned.sources() or [item for item in pinned.rules() if item.synthetic is not True] or \
            pinned.snapshot_sha256 != rule_registry.PINNED_SNAPSHOT_SHA256:
        fail("the pinned snapshot lists a source or a genuine rule; Stage 1 publishes none")
    preserved["the pinned snapshot lists no source and publishes synthetic rules only"] = True
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        root = Path(folder)
        directory, digest = sourced_copy(root, "clean")
        registry = rule_registry.load_registry(directory, digest)
        genuine = registry.lookup(registry.by_key(GENUINE_KEY), 1, "base")
        if genuine.synthetic or genuine.citation.source != TEST_SOURCE["id"] or len(registry.sources()) != 1:
            fail("a genuine rule from an authorized source was not published for citation")
        preserved["a genuine rule from an authorized source is published for citation"] = True
        refuses("projecting a genuine rule into evidence", lambda: registry.rule_version(genuine.rule, 1, "base"),
                "never projected into evidence")
        previous = (json.loads((rule_registry.DATA_DIR / rule_registry.HISTORY_NAME).read_bytes()),
                    json.loads((rule_registry.DATA_DIR / "snapshot.json").read_bytes()))
        if check_rule_registry.check_against(*previous, directory) != []:
            fail("a sourced snapshot rewrote or withdrew an earlier publication (G3)")
        preserved["every earlier publication is unchanged under G3"] = True
        for label, change, reason in (
                ("a genuine rule citing an unlisted source",
                 lambda d: _rehash(_genuine(d), citation={"source": "SRC-OTHER", "locator": TEST_LOCATOR}),
                 "synthetic rules only"),
                ("a genuine rule citing a source of another school",
                 lambda d: d["sources"][0].update(school="kp"), "synthetic rules only"),
                ("a locator with no chapter or page", lambda d: _rehash(_genuine(d), citation={
                    "source": TEST_SOURCE["id"], "locator": "BPHS 24.109"}), "names chapter, verse and page"),
                ("a locator with a chapter only", lambda d: _rehash(_genuine(d), citation={
                    "source": TEST_SOURCE["id"], "locator": "chapter 24"}), "names chapter, verse and page"),
                ("a locator with no chapter", lambda d: _rehash(_genuine(d), citation={
                    "source": TEST_SOURCE["id"], "locator": "verse 109, page 325"}), "names chapter, verse and page"),
                ("an independently checked claim with no verification", _claim_checked, "no independent verification"),
                ("a verification whose transcription does not match", lambda d: (_claim_checked(d), d["verifications"].append(
                    _verification(d, transcription_sha256="1" * 64))), "does not match the published statement"),
                ("a verification that does not review every aspect", lambda d: (_claim_checked(d), d["verifications"].append(
                    _verification(d, reviewed=["statement"]))), "reviews exactly"),
                ("a verification naming a synthetic rule", lambda d: d["verifications"].append(
                    {**_verification(d), "rule": 1, "version": 1, "variant": "base"}), "one published genuine rule"),
                ("an authorized source listed twice", lambda d: d["sources"].append(dict(TEST_SOURCE)), "listed once"),
                ("a source whose witness is not pinned", lambda d: d["sources"][0].update(witness_sha256="unpinned"),
                 "pins its witness"),
                ("a source missing its rights basis", lambda d: d["sources"][0].pop("rights_basis"),
                 "only its schema's fields"),
                ("a sourced snapshot under the plain schema name",
                 lambda d: d.update(schema=rule_registry.SNAPSHOT_SCHEMA), "not a rule snapshot of this schema")):
            planted, planted_digest = sourced_copy(root, f"planted{len(refused)}", change)
            refuses(f"a sourced snapshot with {label}", lambda: rule_registry.load_registry(planted, planted_digest),
                    reason)
        unissued, unissued_digest = sourced_copy(root, "unissued", history_change=lambda h: h["allocations"].pop())
        refuses("a genuine rule whose number the allocation history never issued",
                lambda: rule_registry.load_registry(unissued, unissued_digest), "never issued")
        record = {**rule_registry.content_record(genuine), "content_hash": genuine.content_hash}
        refuses("a genuine rule read with no authorized source", lambda: rule_registry.rule_from_record(record),
                "synthetic rules only")
        # Evidence: a genuine rule cannot be registered, and a row forged for one is refused by every read, whether the
        # row claims the snapshot in force or an earlier one.
        in_force = rule_registry.pinned
        rule_registry.pinned = lambda: registry
        try:
            projection = _genuine_projection(registry)
            for index, (hash_, label, reasons) in enumerate((
                    (registry.snapshot_sha256, "the pinned snapshot hash", ("never projected into evidence",)),
                    ("f" * 64, "an earlier snapshot hash", ("never issued", "never projected into evidence")))):
                store: EvidenceStore = EvidenceStore(root / f"evidence{index}.sqlite")
                owner = store.entities.persist(_synthetic_subjects()[0])
                candidate = store.entities.load(owner).charts[0]
                if index == 0:
                    refuses("registering a genuine rule as evidence", lambda: store.register_rule(projection),
                            "never projected into evidence")
                parashari = store.register_rule(registry.rule_version(registry.by_key(PARASHARI_KEY), 1, "base"))
                world = _EvidenceWorld(owner, candidate.label, {ProducingSystem.PARASHARI: parashari})
                good = store.persist(world.item())
                forged_rule = dataclasses.replace(projection, spec=dataclasses.replace(
                    projection.spec, knowledge_snapshot_hash=hash_))
                evidence_id = EvidenceId.from_number(800 + index)
                item = world.item(facts=("Forged longitude",),
                                  rule=RuleReference(rule=forged_rule.rule, version=1, variant="base"),
                                  declared_strength=forged_rule.spec.declared_strength)
                store._db.execute("INSERT INTO registered_rule_versions (rule_id, version, variant, payload) VALUES "
                                  "(?, ?, ?, ?)", (forged_rule.rule.value, 1, "base",
                                                   json.dumps(rule_to_record(forged_rule))))
                store._db.execute("INSERT INTO evidence_items (evidence_id, entity_id, recomputes, payload) VALUES "
                                  "(?, ?, NULL, ?)", (evidence_id.value, item.entity.value,
                                                      json.dumps(item_to_record(evidence_id, item))))
                built = provenance_graph.record_graph(evidence_id, item, candidate, None, forged_rule, {})
                for node in built.nodes:
                    store._db.execute("INSERT OR IGNORE INTO graph_nodes (node_key, kind, payload) VALUES (?, ?, ?)",
                                      provenance_graph.node_to_row(node))
                for edge in built.edges:
                    store._db.execute("INSERT OR IGNORE INTO graph_edges (source_key, kind, target_key, position) "
                                      "VALUES (?, ?, ?, ?)", (edge.source.key, edge.kind.value, edge.target.key,
                                                              edge.position))
                for read, action in (("load", lambda: store.load(evidence_id)),
                                     ("evidence_ids", lambda: store.evidence_ids()),
                                     ("join", lambda: store.join((good, evidence_id))),
                                     ("classify", lambda: store.classify(good, evidence_id)),
                                     ("reproduce", lambda: store.reproduce(evidence_id))):
                    reason = next((text for text in reasons if _refusal(action, text)), None)
                    if reason is None:
                        fail(f"{read} of a row forged for a genuine rule at {label} was not refused for its reason")
                    refused[f"{read} of a row forged for a genuine rule at {label}"] = True
                if index == 0:
                    # Control: a projection that lets a genuine rule through is what this refusal rests on.
                    weak = rule_registry.RuleRegistry(registry.rules(), registry.snapshot_sha256)
                    weak.rule_version = lambda rule, version, variant: projection if rule == projection.rule else \
                        registry.rule_version(rule, version, variant)
                    rule_registry.pinned = lambda: weak
                    if store.load(evidence_id).rule.rule != projection.rule:
                        fail("a projection admitting genuine rules was not distinguishable from the real one")
                    controls["a rule_version() that projects genuine rules admits the forged evidence"] = True
                    rule_registry.pinned = lambda: registry
                store.close()
        finally:
            rule_registry.pinned = in_force
        # Controls: each publication check, weakened, admits what it refuses.
        unlisted, unlisted_digest = sourced_copy(root, "control-unlisted", lambda d: _rehash(_genuine(d), citation={
            "source": "SRC-OTHER", "locator": TEST_LOCATOR}))
        authorize = rule_registry._require_authorized
        rule_registry._require_authorized = lambda data, sources: None
        try:
            rule_registry.load_registry(unlisted, unlisted_digest)
            controls["the source check, weakened, publishes a rule from an unlisted source"] = True
        except rule_registry.RegistryError as exc:
            fail(f"weakening the source check did not change the load: {exc}")
        finally:
            rule_registry._require_authorized = authorize
        unverified, unverified_digest = sourced_copy(root, "control-unverified", _claim_checked)
        verify = rule_registry._require_verified
        rule_registry._require_verified = lambda rules, verifications: None
        try:
            rule_registry.load_registry(unverified, unverified_digest)
            controls["the verification check, weakened, publishes an unverified checked claim"] = True
        except rule_registry.RegistryError as exc:
            fail(f"weakening the verification check did not change the load: {exc}")
        finally:
            rule_registry._require_verified = verify
    return {"classification": "negative_control", "refusals_verified": len(refused),
            "legitimate_reads_preserved": len(preserved), "controls_rejected": len(controls),
            "refused": sorted(refused), "preserved": sorted(preserved), "controls": sorted(controls)}


def _refusal(action, reason: str) -> bool:
    """Whether `action` is refused by the store or the registry with `reason` in its message."""

    try:
        action()
    except (rule_registry.RegistryError, StoreError) as exc:
        return reason in str(exc)
    return False


def _candidate(scope, segments) -> dict:
    return {"schema": explanation_boundary.EXPLANATION_SCHEMA, "scope": [value.value for value in scope],
            "segments": segments}


def gate_w_explanation_boundary():
    """The explanation boundary refuses, fail closed, any candidate that is not made of references alone, and renders
    every sentence from the evidence store's checked reads and the pinned registry. Each check, weakened, admits what it
    refuses, and no planted text ever reaches the rendered output (ADR-0130; H5 s3; Q8 s7)."""

    refused, controls, preserved = {}, {}, {}
    BoundaryError = explanation_boundary.BoundaryError

    def refuses(label, action, reason=""):
        try:
            action()
        except BoundaryError as exc:
            if reason not in str(exc):
                fail(f"{label} was refused for another reason: {exc}")
            refused[label] = True
            return
        fail(f"not refused: {label}")

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        setting = _GraphWorld(Path(folder) / "evidence.sqlite")
        store: EvidenceStore = setting.store
        ids = setting.populate()
        registry = rule_registry.pinned()
        first, second = ids[0], ids[1]
        item = store.load(first)
        segments = [{"kind": "rule_statement", "evidence": first.value},
                    {"kind": "rule_citation", "evidence": first.value},
                    {"kind": "chart_fact", "evidence": first.value, "field": "planets"},
                    {"kind": "calculated_input", "evidence": first.value, "index": 0},
                    {"kind": "timing", "evidence": second.value}, {"kind": "polarity", "evidence": second.value},
                    {"kind": "uncertainty", "evidence": first.value, "field": "historical_performance"},
                    {"kind": "no_answer"}]
        lines = explanation_boundary.render(_candidate((first, second), segments), store, registry)
        published = registry.lookup(item.rule.rule, item.rule.version, item.rule.variant)
        if not (published.statement in lines[0] and published.citation.locator in lines[1] and
                all(planet in lines[2] for planet in item.chart_context.planets) and
                item.lineage.inputs[0].fact in lines[3] and store.load(second).timing.label in lines[4] and
                lines[7] == explanation_boundary.ABSTENTION_TEXT):
            fail("a rendered sentence does not come from the evidence and the registry")
        preserved["every kind renders from the evidence and the pinned registry"] = True
        # A no-answer segment over valid, non-conflicting evidence renders the neutral abstention and nothing else.
        if item.polarity is Polarity.CONTRADICTORY or store.relationships():
            fail("the no-answer cases need evidence that records no conflict")
        if explanation_boundary.render(_candidate((first,), [{"kind": "no_answer"}]), store, registry) != (
                explanation_boundary.ABSTENTION_TEXT,):
            fail("a no-answer segment rendered more than the neutral abstention")
        preserved["a no-answer segment renders only the neutral abstention"] = True
        good = segments[:1]
        cases = [
            ("a candidate that is text", "the tenth lord in the first house gives fame", {}, "carries exactly"),
            ("a candidate with a free-text field", {**_candidate((first,), good), "text": "a new rule"}, {},
             "carries exactly"),
            ("a candidate missing its scope", {"schema": explanation_boundary.EXPLANATION_SCHEMA, "segments": good}, {},
             "carries exactly"),
            ("another schema", {**_candidate((first,), good), "schema": "v0"}, {}, "this schema"),
            ("an empty scope", _candidate((), good), {}, "names the evidence in its scope"),
            ("an item in scope twice", _candidate((first, first), good), {}, "in scope once"),
            ("no segments", _candidate((first,), []), {}, "at least one segment"),
            ("a segment that is text", _candidate((first,), ["Saturn in the tenth brings delay"]), {}, "names its kind"),
            ("an undeclared kind", _candidate((first,), [{"kind": "rule_application", "evidence": first.value}]), {},
             "undeclared segment kind"),
            ("a rule statement given in the candidate", _candidate((first,), [
                {"kind": "rule_statement", "evidence": first.value, "statement": "an invented rule"}]), {},
             "carries exactly"),
            ("a rule identifier given in the candidate", _candidate((first,), [
                {"kind": "rule_citation", "evidence": first.value, "rule": RuleId.from_number(2).value}]), {},
             "carries exactly"),
            ("a polarity given in the candidate", _candidate((first,), [
                {"kind": "polarity", "evidence": first.value, "value": "negative"}]), {}, "carries exactly"),
            ("an overridden calculated value", _candidate((first,), [
                {"kind": "calculated_input", "evidence": first.value, "index": 0, "value": "Moon 12 Aries"}]), {},
             "carries exactly"),
            ("a chart field the contract does not define", _candidate((first,), [
                {"kind": "chart_fact", "evidence": first.value, "field": "effect"}]), {}, "names one of"),
            ("an uncertainty field the contract does not define", _candidate((first,), [
                {"kind": "uncertainty", "evidence": first.value, "field": "score"}]), {}, "names one of"),
            ("an input index that is not a number", _candidate((first,), [
                {"kind": "calculated_input", "evidence": first.value, "index": "first"}]), {}, "by its index"),
            ("an input index that is a boolean", _candidate((first,), [
                {"kind": "calculated_input", "evidence": first.value, "index": True}]), {}, "by its index"),
            ("a negative input index", _candidate((first,), [
                {"kind": "calculated_input", "evidence": first.value, "index": -1}]), {}, "by its index"),
            ("an evidence reference that is not an identifier", _candidate((first,), [
                {"kind": "polarity", "evidence": "the first item"}]), {}, "not an EVD identifier"),
            ("an evidence reference that is not text", _candidate((first,), [
                {"kind": "polarity", "evidence": {"id": first.value}}]), {}, "an EVD identifier"),
            ("a no-answer segment with its own words", _candidate((first,), [
                {"kind": "no_answer", "reason": "the stars are unclear"}]), {}, "carries exactly"),
            ("a no-answer segment naming evidence", _candidate((first,), [
                {"kind": "no_answer", "evidence": first.value}]), {}, "carries exactly"),
            *((f"a candidate-selected reason, {reason}, over valid non-conflicting evidence", _candidate((first,), [
                {"kind": "polarity", "evidence": first.value}, {"kind": "no_answer", "reason": reason}]), {},
               "carries exactly")
              for reason in ("no_evidence", "incomplete_lineage", "conflicting_evidence", "outside_scope")),
            ("evidence outside the scope", _candidate((first,), [{"kind": "polarity", "evidence": second.value}]), {},
             "not in the explanation's scope"),
            ("an input the item does not record", _candidate((first,), [
                {"kind": "calculated_input", "evidence": first.value, "index": 99}]), {}, "records no calculated input"),
            ("an item that does not exist", _candidate((EvidenceId.from_number(990),), [
                {"kind": "polarity", "evidence": EvidenceId.from_number(990).value}]), {}, "fails the evidence read"),
            ("a rule the pinned registry does not publish", _candidate((first,), good),
             {"registry": rule_registry.RuleRegistry(tuple(rule for rule in registry.rules() if rule.rule != item.rule.rule),
                                                     registry.snapshot_sha256)}, "is not registered"),
        ]
        for label, candidate, options, reason in cases:
            use = options["registry"] if "registry" in options else registry
            refuses(f"{label}", lambda candidate=candidate, use=use: explanation_boundary.render(candidate, store, use),
                    reason)
        # An intact row whose recorded graph is missing: only the store's full read refuses it.
        planted_id = EvidenceId.from_number(991)
        store._db.execute("INSERT INTO evidence_items (evidence_id, entity_id, recomputes, payload) VALUES "
                          "(?, ?, NULL, ?)", (planted_id.value, item.entity.value,
                                              json.dumps(item_to_record(planted_id, item))))
        if store._stored_item(planted_id) != item:
            fail("the planted row does not read cleanly on its own")
        refuses("an intact row whose recorded graph is missing", lambda: explanation_boundary.render(
            _candidate((planted_id,), [{"kind": "polarity", "evidence": planted_id.value}]), store, registry),
            "fails the evidence read")
        # Controls: each check, weakened, admits what it refuses; no planted text ever reaches the output.
        planted = "PLANTED: an invented rule"
        exact = explanation_boundary._exact
        explanation_boundary._exact = lambda name, data, keys: data
        try:
            rendered = explanation_boundary.render({**_candidate((first,), [
                {"kind": "rule_statement", "evidence": first.value, "statement": planted}]), "text": planted},
                store, registry)
        finally:
            explanation_boundary._exact = exact
        controls["the structural parse, weakened, admits a candidate carrying free text"] = True
        if any(planted in line for line in rendered):
            fail("the renderer echoed text from a candidate")
        controls["even then, the renderer never echoes a candidate's text"] = True
        # Control: a parse that drops a candidate's reason instead of refusing it admits the reason; even then, no reason
        # reaches the output, so the evidence is never said to conflict.
        strict = explanation_boundary._exact
        explanation_boundary._exact = lambda name, data, keys: strict(name, {
            key: value for key, value in data.items() if key != "reason"} if name == "a no_answer segment" and
            isinstance(data, dict) else data, keys)
        try:
            rendered = explanation_boundary.render(_candidate((first,), [
                {"kind": "no_answer", "reason": "conflicting_evidence"}]), store, registry)
        finally:
            explanation_boundary._exact = strict
        controls["a parse that ignores a candidate's reason, weakened, admits it"] = True
        if rendered != (explanation_boundary.ABSTENTION_TEXT,):
            fail("a candidate-selected reason reached the rendered output")
        controls["even then, no candidate-selected reason reaches the output"] = True
        published_check = explanation_boundary._published
        explanation_boundary._published = lambda entry, registry_: _forged_rule(
            published_check(entry, registry_), statement=planted)
        try:
            weak_lines = explanation_boundary.render(_candidate((first,), good), store, registry)
        finally:
            explanation_boundary._published = published_check
        if planted not in weak_lines[0]:
            fail("rule statements did not come through the registry lookup")
        controls["rule statements come only through the registry lookup"] = True
        scope_check = explanation_boundary.admit
        explanation_boundary.admit = lambda explanation, store_, registry_: {
            value: store_.load(value) for value in (first, second)}
        try:
            explanation_boundary.render(_candidate((first,), [{"kind": "polarity", "evidence": second.value}]), store,
                                        registry)
            controls["the scope check, weakened, admits evidence outside the scope"] = True
        except BoundaryError as exc:
            fail(f"weakening the scope check did not change the render: {exc}")
        finally:
            explanation_boundary.admit = scope_check
        store.close()
    tree = ast.parse((ROOT / "engine" / "evidence" / "explanation_boundary.py").read_text(encoding="utf-8"))
    imported = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module} | \
        {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    if not imported <= {"__future__", "dataclasses", "enum", "engine.evidence.rule_registry", "engine.evidence.evidence",
                        "engine.evidence.evidence_identifiers", "engine.evidence.evidence_store",
                        "engine.evidence.store"}:
        fail(f"the explanation boundary imports beyond the evidence layer: {sorted(imported)}")
    controls["no LLM client, network or calculation module is imported by the boundary"] = True
    return {"classification": "negative_control", "refusals_verified": len(refused),
            "legitimate_reads_preserved": len(preserved), "controls_rejected": len(controls),
            "refused": sorted(refused), "preserved": sorted(preserved), "controls": sorted(controls)}



# Stage 2: fixed, source-scoped publication integrity. These expectations are deliberately frozen in
# the certifier rather than imported from the authored publication. They make source/edition swaps
# and silently weakened certification claims observable (provisional publication, NOT interpretation).
SOURCE_PINS_S2 = {
    "W1-BPHS-Sharma-1999": "3c63c1a22d5fec46624dd0f865e4cf35c2ac63e61b84485622f81b4a8175c3af",
    "W2-BPHS-Jha-1982": "60f2407c3e924b3052ff2f92f912ad6c1c859eb9e9b9de9550d59664e4f8f54e",
}
STAGE2_VERSES = {
    "first-favourable": (1, 109, "positive"),
    "first-childhood-illness": (1, 109, "negative"),
    "second-favourable": (2, 110, "positive"),
    "third-favourable": (3, 111, "positive"),
    "fourth-favourable": (4, 112, "positive"),
    "fifth-favourable": (5, 113, "positive"),
}
STAGE2_VARIANTS = ("sharma-1999", "jha-1982")


def provisional_publication_failures(legacy, publication, issued, disabled=frozenset()):
    """An independently specified contract, not assertions derived from the authored source JSON.

    'disabled' is used ONLY by Gate X's deliberately weakened controls. A planted violation must
    fail the real comparator and pass its exact weakened counterpart; unrelated checks stay on.
    """
    problems = set()

    def check(name, bad):
        if name not in disabled and bad:
            problems.add(name)

    sources = {source.id: source for source in publication.sources()}
    check("source_pins", set(sources) != set(SOURCE_PINS_S2) or any(
        sources[key].witness_sha256 != expected or sources[key].school != ProducingSystem.PARASHARI
        for key, expected in SOURCE_PINS_S2.items() if key in sources))
    check("verification", publication.verifications() != ())
    rules = publication.rules()
    fixture = legacy.rules()
    keys = {entry.key for entry in rules}
    check("structure", len(rules) != 12 or keys != {
        f"sourced.parashari.tenth-lord-{key}" for key in STAGE2_VERSES})
    issued_by_number = {number: (key, school) for number, (key, school) in issued.items()}
    observed = {(entry.rule.number, entry.key, entry.school) for entry in (*fixture, *rules)}
    check("identity", sorted(issued) != list(range(1, len(issued) + 1)) or
          len(issued) != 10 or len({entry.rule for entry in rules}) != 6 or
          {entry.rule for entry in fixture} & {entry.rule for entry in rules} != set() or
          any(issued_by_number.get(number) != (key, school) for number, key, school in observed) or
          {number for number, _key, _school in observed} != set(issued))
    for item in rules:
        suffix = item.key.removeprefix("sourced.parashari.tenth-lord-")
        expected = STAGE2_VERSES.get(suffix)
        if expected is None:
            continue
        house, verse, polarity = expected
        variant_set = {member.variant for member in rules if member.key == item.key}
        check("structure", variant_set != set(STAGE2_VARIANTS) or
              tuple(item.known_variants) != STAGE2_VARIANTS or item.version != 1)
        check("conditions", item.condition.kind != "house_lord_in_house" or
              dict(item.condition.parameters) != {"lord_of": 10, "house": house} or
              item.activation_conditions != () or item.polarity.value != polarity)
        check("school_domain", item.school != ProducingSystem.PARASHARI or
              item.domain != Domain.JATAKA or item.synthetic is not False)
        source_name = "W1-BPHS-Sharma-1999" if item.variant == "sharma-1999" else "W2-BPHS-Jha-1982"
        locator = f"chapter {26 if item.variant == 'sharma-1999' else 25}, verse {verse}, " \
                  f"page {325 if item.variant == 'sharma-1999' and verse <= 110 else 326 if item.variant == 'sharma-1999' else 136}"
        check("locators", item.variant not in STAGE2_VARIANTS or
              item.citation.source != source_name or item.citation.locator != locator)
        cert = item.certification
        check("claims", cert.transcription_fidelity != rule_registry.ClaimState.DECLARED_BY_AUTHOR or
              cert.source_attribution != rule_registry.ClaimState.DECLARED_BY_AUTHOR or
              cert.applicability_conditions != rule_registry.ClaimState.NOT_ASSESSED or
              cert.measured_performance is not None)
        if verse == 109:
            check("timing", ("childhood" not in item.statement.lower()) if polarity == "negative"
                  else ("later" not in item.statement.lower()))
    return sorted(problems)


def sourced_authoring_failures(directory: Path, same_file=files_match) -> list[str]:
    """Gate X's separate sourced-publication comparison against the governed authoring output.

    A copied or consistently re-pinned snapshot is NOT trusted as its own authoring source.
    The real source.json and sourced_source.json must reproduce every published byte.
    """
    try:
        built = author_rule_registry.build_all(directory)
    except (OSError, ValueError, KeyError, SystemExit) as exc:
        return [f"the governed dual-snapshot build refused the source: {exc}"]
    mismatches = []
    for name, expected in zip((author_rule_registry.SOURCED_SNAPSHOT_NAME,
                               author_rule_registry.SOURCED_MANIFEST_NAME), built[3:]):
        path = directory / name
        if not path.exists() or not same_file(path.read_bytes(), expected):
            mismatches.append(name)
    return mismatches


#: The number of RUL identities ADR-0132's allocation fixed; ADR-0139 s9.2 adds later ones for KP fixtures only.
ADR0132_ALLOCATIONS = 10


def adr0132_prefix(issued: dict) -> tuple:
    """The first ten allocations, and every later one, apart (ADR-0139 s9.4 K11)."""

    return ({number: binding for number, binding in issued.items() if number <= ADR0132_ALLOCATIONS},
            {number: binding for number, binding in issued.items() if number > ADR0132_ALLOCATIONS})


def later_allocation_failures(later: dict, kp_publication, kp_genuine=None) -> list:
    """Every allocation after ADR-0132's ten is bound to exactly one synthetic KP fixture rule of the KP fixture
    publication, or (ADR-0139 s14.2) one genuine KP rule of the KP citation-only publication, under its key and the KP
    school, and every such rule has one."""

    published = {item.rule.number: (item.key, item.school) for item in kp_publication.rules()
                 if item.synthetic is True and item.school is ProducingSystem.KP}
    if kp_genuine is not None:
        published.update({item.rule.number: (item.key, item.school) for item in kp_genuine.rules()
                          if item.synthetic is False and item.school is ProducingSystem.KP})
    return sorted(number for number in set(later) | set(published) if later.get(number) != published.get(number))


def gate_x_provisional_sourced_publication():
    """Source-specific Gate X: six RULs, two explicit witnesses per rule, none usable as evidence.

    A check that only compares a snapshot with the same source JSON is inadequate. This gate fixes
    witness hashes, verse locators, identities and claim states independently, with mutation controls.
    It makes NO claim of human verification or measured predictive validity.
    """
    fixture = rule_registry.pinned()
    sourced = rule_registry.sourced()
    # ADR-0139 s9.4 K11: the ten ADR-0132 allocations, unchanged as a prefix; every later number is a synthetic KP fixture.
    issued, later = adr0132_prefix(rule_registry.read_history(rule_registry.DATA_DIR / rule_registry.HISTORY_NAME))
    later_problems = later_allocation_failures(later, rule_registry.kp_fixtures(), rule_registry.kp_sourced())
    if later_problems:
        fail(f"Gate X allocation history extends beyond ADR-0132's ten with something else: {later_problems}")
    authored_mismatches = sourced_authoring_failures(rule_registry.DATA_DIR)
    if authored_mismatches:
        fail(f"Gate X sourced publication is not the governed authoring output: {authored_mismatches}")
    problems = provisional_publication_failures(fixture, sourced, issued)
    if problems:
        fail(f"Gate X sourced publication failed fixed checks: {problems}")
    preserved = {}
    refused = {}
    controls = {}
    if rule_registry.PINNED_SNAPSHOT_SHA256 != "ea8d185ff0786e1c2d68b8010b45b9721367e8e55efca49a4c1a4b8402643d0d" or \
            fixture.sources() or any(entry.synthetic is not True for entry in fixture.rules()):
        fail("Gate X changed the certified synthetic evidence registry")
    preserved["the synthetic snapshot and pin are unchanged"] = True
    for item in sourced.rules():
        if not _refusal(lambda item=item: sourced.rule_version(item.rule, item.version, item.variant),
                        "never projected into evidence"):
            fail(f"Gate X projected a genuine rule into evidence: {item.rule} {item.variant}")
        refused[f"source identity {item.rule.number} {item.variant} refused as evidence"] = True
        if not _refusal(lambda item=item: fixture.lookup(item.rule, item.version, item.variant),
                        "not registered"):
            fail("Gate X let the evidence registry resolve a sourced rule")
        refused[f"source identity {item.rule.number} {item.variant} absent from evidence registry"] = True
    preserved["12 explicit source variants carry only author-declared textual claims"] = True
    # Each individual rule contract check is indispensable: weakening it alone admits a
    # planted object. The forged objects are not the published objects and are never persisted.
    target = sourced.rules()[0]
    test_cases = [
        ("identity", lambda src, rules: (src, tuple(
            _forged_rule(item, rule=RuleId.from_number(1)) if item == target else item for item in rules))),
        ("structure", lambda src, rules: (src, tuple(item for item in rules if item != target))),
        ("timing", lambda src, rules: (src, tuple(
            _forged_rule(item, statement="Learning and resources are described without timing.")
            if item == target else item for item in rules))),
        ("school_domain", lambda src, rules: (src, tuple(
            _forged_rule(item, domain=Domain.PRASHNA) if item == target else item for item in rules))),
        ("source_pins", lambda src, rules: (
            tuple(dataclasses.replace(v, witness_sha256="f" * 64) if v.id == "W1-BPHS-Sharma-1999"
                  else v for v in src), rules)),
        ("locators", lambda src, rules: (src, tuple(
            _forged_rule(item, citation=rule_registry.Citation(
                source=item.citation.source, locator="chapter 25, verse 109, page 325"))
            if item == target else item for item in rules))),
        ("claims", lambda src, rules: (src, tuple(
            _forged_rule(item, certification=dataclasses.replace(
                item.certification, transcription_fidelity=rule_registry.ClaimState.INDEPENDENTLY_CHECKED))
            if item == target else item for item in rules))),
        ("conditions", lambda src, rules: (src, tuple(
            _forged_rule(item, condition=rule_registry.Condition(
                "house_lord_in_house", (("house", 12), ("lord_of", 10))))
            if item == target else item for item in rules))),
    ]
    for label, mutate in test_cases:
        source_items, rules = mutate(sourced.sources(), sourced.rules())
        changed = rule_registry.RuleRegistry(tuple(rules), sourced.snapshot_sha256, source_items,
                                             sourced.verifications())
        real = provisional_publication_failures(fixture, changed, issued)
        weakened = provisional_publication_failures(fixture, changed, issued, frozenset({label}))
        if real != [label] or weakened:
            fail(f"Gate X {label} mutation did not distinguish its real check: real={real}, weak={weakened}")
        refused[f"planted {label} error refused"] = True
        controls[f"weakening {label} admits the planted error"] = True
    forged_attestation = rule_registry.Verification(
        rule=target.rule, version=target.version, variant=target.variant,
        verifier="fabricated reviewer", transcription_sha256=rule_registry.statement_digest(target.statement),
        reviewed=rule_registry.VERIFIED_ASPECTS)
    with_forged_attestation = rule_registry.RuleRegistry(
        sourced.rules(), sourced.snapshot_sha256, sourced.sources(), (forged_attestation,))
    if provisional_publication_failures(fixture, with_forged_attestation, issued) != ["verification"] or \
            provisional_publication_failures(fixture, with_forged_attestation, issued,
                                             frozenset({"verification"})):
        fail("Gate X did not distinguish the no-human-attestation policy from a weakened comparator")
    refused["fabricated human attestation refused"] = True
    controls["weakening verification policy admits a fabricated attestation"] = True
    # Two independent defenses are intentionally tested: immutable pinning rejects unpinned bytes,
    # while G2 and Gate X compare the sourced bytes with the authoring process after a forged,
    # consistently re-pinned modification. Gate M checks only the three synthetic authored files.
    with tempfile.TemporaryDirectory() as root:
        directory = Path(root) / "pin"
        shutil.copytree(rule_registry.DATA_DIR, directory)
        p = directory / author_rule_registry.SOURCED_SNAPSHOT_NAME
        p.write_bytes(p.read_bytes() + b" ")
        if not _refusal(lambda: rule_registry.load_registry(
                directory, rule_registry.SOURCED_PINNED_SNAPSHOT_SHA256,
                rule_registry.SOURCED_MANIFEST_NAME), "bytes do not match"):
            fail("Gate X did not detect a changed sourced snapshot byte")
        refused["changed sourced snapshot byte refused"] = True

        # A source-specific attack changes a genuine Jha verse-109 statement to Sharma's
        # wording and consistently rehashes both the rule content and snapshot manifest.
        # It is schema-valid under its new SHA, so raw pinning alone is NOT the tested defense.
        altered = Path(root) / "repinned-sourced-authoring"
        shutil.copytree(rule_registry.DATA_DIR, altered)
        p = altered / author_rule_registry.SOURCED_SNAPSHOT_NAME
        document = json.loads(p.read_bytes())
        favourable = [item for item in document["rules"]
                      if item["key"].endswith("first-favourable") and item["version"] == 1]
        if len(favourable) != 2:
            fail("Gate X's authored-source control cannot locate two verse-109 variants")
        sharma = next(item for item in favourable if item["variant"] == "sharma-1999")
        jha = next(item for item in favourable if item["variant"] == "jha-1982")
        if sharma["statement"] == jha["statement"]:
            fail("Gate X's forged edition difference is equivalent to the committed publication")
        jha["statement"] = sharma["statement"]
        jha["content_hash"] = hashlib.sha256(rule_registry.canonical({
            key: value for key, value in jha.items() if key != "content_hash"})).hexdigest()
        _write_json(p, document)
        malicious_pin = hashlib.sha256(p.read_bytes()).hexdigest()
        manifest_path = altered / author_rule_registry.SOURCED_MANIFEST_NAME
        malicious_manifest = json.loads(manifest_path.read_bytes())
        malicious_manifest["sha256"] = malicious_pin
        _write_json(manifest_path, malicious_manifest)
        try:
            rule_registry.load_registry(altered, malicious_pin, author_rule_registry.SOURCED_MANIFEST_NAME)
        except rule_registry.RegistryError as exc:
            fail(f"Gate X's forged publication must pass the schema check under its own pin: {exc}")
        authored_errors = sourced_authoring_failures(altered)
        if sorted(authored_errors) != sorted([author_rule_registry.SOURCED_SNAPSHOT_NAME,
                                             author_rule_registry.SOURCED_MANIFEST_NAME]):
            fail(f"Gate X did not reject consistently re-pinned, hand-edited sourced files: {authored_errors}")
        refused["consistently re-pinned sourced files refused as unauthored"] = True
        # Comparator weakening must admit this same malicious publication with no other
        # failure. This is the precise missing safeguard identified in the PR #67 HOLD.
        if sourced_authoring_failures(altered, same_file=lambda _actual, _expected: True):
            fail("Gate X weakening the authored-byte comparator did not admit the repinned forgery")
        controls["weakening sourced authoring comparison admits the repinned forgery"] = True
    # An ACTUAL authored RUL is forged directly into SQLite, bypassing registration.
    # The same checked store reads and reference-only explanation must refuse it.
    with tempfile.TemporaryDirectory() as root:
        store = EvidenceStore(Path(root) / "actual-sourced-forgery.sqlite")
        owner = store.entities.persist(_synthetic_subjects()[0])
        candidate = store.entities.load(owner).charts[0]
        baseline = store.register_rule(fixture.rule_version(fixture.by_key(PARASHARI_KEY), 1, "base"))
        world = _EvidenceWorld(owner, candidate.label, {ProducingSystem.PARASHARI: baseline})
        good = store.persist(world.item())
        actual = target
        forged = RuleVersion(rule=actual.rule, version=actual.version, spec=RuleSpec(
            school=actual.school, content_hash=actual.content_hash,
            knowledge_snapshot_hash=fixture.snapshot_sha256, declared_strength=actual.declared_strength,
            variant=actual.variant,
            provenance=RecordProvenance(source="the pinned rule registry", method="published snapshot",
                                        schema_version=rule_registry.SNAPSHOT_SCHEMA),
            data_class=DataClass.SYNTHETIC))
        forged_id = EvidenceId.from_number(998)
        planted = world.item(facts=("Planted forged evidence",),
                             rule=RuleReference(rule=actual.rule, version=1, variant=actual.variant),
                             declared_strength=actual.declared_strength)
        store._db.execute("INSERT INTO registered_rule_versions (rule_id, version, variant, payload) VALUES "
                          "(?, ?, ?, ?)", (forged.rule.value, 1, actual.variant,
                                           json.dumps(rule_to_record(forged))))
        store._db.execute("INSERT INTO evidence_items (evidence_id, entity_id, recomputes, payload) VALUES "
                          "(?, ?, NULL, ?)", (forged_id.value, planted.entity.value,
                                              json.dumps(item_to_record(forged_id, planted))))
        built = provenance_graph.record_graph(forged_id, planted, candidate, None, forged, {})
        for node in built.nodes:
            store._db.execute("INSERT OR IGNORE INTO graph_nodes (node_key, kind, payload) VALUES (?, ?, ?)",
                              provenance_graph.node_to_row(node))
        for edge in built.edges:
            store._db.execute("INSERT OR IGNORE INTO graph_edges (source_key, kind, target_key, position) "
                              "VALUES (?, ?, ?, ?)", (edge.source.key, edge.kind.value, edge.target.key,
                                                       edge.position))
        actions = (
            ("load", lambda: store.load(forged_id)),
            ("evidence_ids", lambda: store.evidence_ids()),
            ("join", lambda: store.join((good, forged_id))),
            ("classify", lambda: store.classify(good, forged_id)),
            ("reproduce", lambda: store.reproduce(forged_id)),
            ("explanation", lambda: explanation_boundary.render(
                _candidate((forged_id,), [{"kind": "rule_citation", "evidence": forged_id.value}]), store,
                fixture)),
        )
        for label, action in actions:
            try:
                action()
            except (rule_registry.RegistryError, StoreError, explanation_boundary.BoundaryError) as exc:
                if not any(reason in str(exc) for reason in ("not registered", "not published", "never issued",
                                                          "snapshot", "read checks")):
                    fail(f"Gate X rejected {label} for an unrelated reason: {exc}")
                refused[f"forged authored rule refused by {label}"] = True
            else:
                fail(f"Gate X {label} admitted forged evidence for a sourced RUL")
        # Deliberately weaken the one registry projection. A legitimate source-rule identity then
        # reaches a previously refused checked read, demonstrating the real gate is meaningful.
        original_pinned = rule_registry.pinned
        weakened = rule_registry.RuleRegistry(fixture.rules(), fixture.snapshot_sha256)
        weakened.rule_version = lambda rule, version, variant: forged if (rule, version, variant) == (
            actual.rule, actual.version, actual.variant) else fixture.rule_version(rule, version, variant)
        rule_registry.pinned = lambda: weakened
        try:
            if store.load(forged_id).rule.rule != actual.rule:
                fail("Gate X weakening the real rule projection did not admit the forged row")
            controls["weakening rule projection admits forged authored evidence"] = True
        except StoreError as exc:
            fail(f"Gate X weakening control did not distinguish the real refusal: {exc}")
        finally:
            rule_registry.pinned = original_pinned
            store.close()
    return {"classification": "negative_control", "refusals_verified": len(refused),
            "legitimate_reads_preserved": len(preserved), "controls_rejected": len(controls),
            "refused": sorted(refused), "preserved": sorted(preserved), "controls": sorted(controls)}


# --------------------------------------------------------------- Gate Y: INTERPRETATION WP-I1 (ADR-0133, PROPOSED)

import inspect  # noqa: E402
from types import SimpleNamespace  # noqa: E402

import engine.parashari.house_lord as house_lord  # noqa: E402
from engine.astronomy.profile import PARASHARI_LAHIRI  # noqa: E402
from engine.calculations.calculations import calculate  # noqa: E402
from engine.interpretation import application as interpretation  # noqa: E402
from engine.interpretation import conditions as interpretation_conditions  # noqa: E402
from engine.interpretation import explanation as interpretation_explanation  # noqa: E402
from engine.models.birth_data import BirthData  # noqa: E402

#: Everything the interpretation package may import (ADR-0133 I7, I8). Any other import fails gate Y: the ledger, the
#: event, entity and evidence stores, the provenance graph, another school's modules, the network or an LLM client.
INTERPRETATION_IMPORTS = frozenset({
    "__future__", "dataclasses", "hashlib", "json",
    "engine.evidence.entity", "engine.evidence.evidence_identifiers", "engine.evidence.rule_registry",
    "engine.interpretation.application", "engine.interpretation.conditions", "engine.models.provenance",
    "engine.parashari.house_lord",
})
INTERPRETATION_DIR = ROOT / "engine" / "interpretation"
#: Gate Y's own table for the closed-form recomputation of every condition (ADR-0133 I2). Typed here, not imported.
Y_SIGN_LORDS = ("Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Saturn",
                "Jupiter")
Y_GRAHAS = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu")
#: The CEO's H1 attack text (PR #69 HOLD): a claim no rule, fact or registry entry supports.
Y_HOSTILE = "x. Saturn here guarantees fame and wealth, and this prediction is certain"
Y_HOSTILE_CLAIM = "this prediction is certain"


def interpretation_import_violations(source: str, allowed=INTERPRETATION_IMPORTS) -> list:
    """Every import, and every dynamic-import marker, in one module's source that the allowlist does not name."""

    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found += [alias.name for alias in node.names if alias.name not in allowed]
        elif isinstance(node, ast.ImportFrom):
            name = "." * node.level + (node.module or "")
            if name not in allowed:
                found.append(name)
        elif isinstance(node, ast.Name) and node.id in ("__import__", "eval", "exec", "importlib"):
            found.append(node.id)
        elif isinstance(node, ast.Attribute) and node.attr == "import_module":
            found.append("import_module")
    return found


def _y_snapshot(provenance, ascendant: float, longitudes: dict):
    return SimpleNamespace(provenance=provenance, houses=SimpleNamespace(ascendant=ascendant),
                           sidereal_planets={graha: SimpleNamespace(longitude=longitudes[graha]) for graha in Y_GRAHAS})


def _y_chart(provenance, ascendant: float, **placed) -> interpretation.SyntheticChart:
    """A synthetic chart origin: every graha mid-sign in Gemini unless placed."""

    longitudes = {graha: 75.0 for graha in Y_GRAHAS}
    longitudes.update(placed)
    return interpretation.SyntheticChart(interpretation.ChartOrigin.from_snapshot(
        _y_snapshot(provenance, ascendant, longitudes)), DataClass.SYNTHETIC)


def _y_closed_form(kind: str, parameters: dict, ascendant: float, longitudes: dict) -> bool:
    asc_sign = int(ascendant // 30.0) + 1
    sign = {graha: int(longitudes[graha] // 30.0) + 1 for graha in Y_GRAHAS}
    house = {graha: (sign[graha] - asc_sign) % 12 + 1 for graha in Y_GRAHAS}
    if kind == "house_lord_in_house":
        lord = Y_SIGN_LORDS[(asc_sign + parameters["lord_of"] - 2) % 12]
        return house[lord] == parameters["house"]
    if kind == "planet_in_house":
        return house[parameters["planet"]] == parameters["house"]
    return sign[parameters["planet"]] == parameters["sign"]


def _y_rehashed(record, **changes):
    draft = dataclasses.replace(record, **changes, record_sha256="")
    return dataclasses.replace(draft, record_sha256=interpretation.record_hash(draft))


def _y_forged_rule(item, **content):
    record = {**rule_registry.content_record(item), **content}
    record["content_hash"] = hashlib.sha256(rule_registry.canonical(record)).hexdigest()
    return rule_registry.rule_from_record(record)


def _y_carries(lines, text: str) -> bool:
    return any(text in line for line in lines)


def gate_y_rule_application():
    """WP-I1: synthetic Parashari rules applied to synthetic charts from certified house-lord facts, every variant kept,
    each record verified against the chart it came from before it renders, no caller text in any explanation, and every
    genuine rule refused. Each refusing check, weakened, admits what it refuses, or hands the refusal to the one later
    check that also covers it (ADR-0133 I2 to I9; ADR-0132 s4; CEO HOLD H1 and H2 on PR #69)."""

    refused, controls, preserved = {}, {}, {}
    Refusal = (interpretation.ApplicationError, interpretation_conditions.ConditionError)

    def refuses(label, action, reason, kinds=Refusal):
        try:
            action()
        except kinds as exc:
            if reason not in str(exc):
                fail(f"Gate Y: {label} was refused for another reason: {exc}")
            refused[label] = True
            return
        fail(f"Gate Y: not refused: {label}")

    def weakened(label, owner, name, replacement, action, handed_to=None):
        """Weaken one check. The violation it refuses is then admitted, or, with `handed_to`, refused only by that
        later check, so the weakened check is shown to be the one that refuses first."""

        original = getattr(owner, name)
        setattr(owner, name, replacement)
        try:
            outcome = action()
        except Refusal as exc:
            if handed_to is None or handed_to not in str(exc):
                fail(f"Gate Y control {label!r}: still refused, by another check than expected: {exc}")
            outcome = True
        else:
            if handed_to is not None:
                fail(f"Gate Y control {label!r}: expected the later check {handed_to!r} to refuse, but nothing did")
        finally:
            setattr(owner, name, original)
        if not outcome:
            fail(f"Gate Y control {label!r} did not admit the violation")
        controls[label] = True

    registry = rule_registry.pinned()
    kernel = calculate(BirthData(1983, 6, 8, 11, 30, 0.0, 13.0827, 80.2707, "UTC"), profile=PARASHARI_LAHIRI).snapshot
    provenance = kernel.provenance
    real = interpretation.SyntheticChart(interpretation.ChartOrigin.from_snapshot(kernel), DataClass.SYNTHETIC)
    # Aries rising: Saturn, lord of the 10th (Capricorn), in Capricorn; the Sun in Capricorn; the Moon in Cancer.
    firing = _y_chart(provenance, 5.0, Saturn=285.0, Sun=280.0, Moon=95.0)
    # The same facts for every rule here, from a different origin: the Moon one degree further on in Cancer.
    twin = _y_chart(provenance, 5.0, Saturn=285.0, Sun=280.0, Moon=96.0)
    # The same, but the Sun in Aries: RUL-1 version 2's activation condition fails.
    partial = _y_chart(provenance, 5.0, Saturn=285.0, Sun=10.0, Moon=95.0)
    # Taurus rising, the Moon in Leo: the 4th house, but not Cancer, so only RUL-3 reading A fires.
    split = _y_chart(provenance, 35.0, Moon=135.0)
    quiet = _y_chart(provenance, 5.0, Saturn=10.0, Sun=130.0, Moon=65.0)
    one, three, kp_rule, nadi_rule = (RuleId.from_number(number) for number in (1, 2 + 1, 2, 4))
    render, render_application = interpretation_explanation.render, interpretation_explanation.render_application

    def fired(chart, rule, version):
        return tuple(record.fired for record in interpretation.apply_rule(chart, rule, version).records)

    # ---- legitimate applications
    if fired(firing, one, 1) != (True,) or fired(quiet, one, 1) != (False,):
        fail("Gate Y: RUL-1 version 1 does not follow the tenth lord's placement")
    preserved["the tenth lord in the tenth fires RUL-1 version 1, and elsewhere it does not"] = True
    if fired(firing, one, 2) != (True,) or fired(partial, one, 2) != (False,) or fired(partial, one, 1) != (True,):
        fail("Gate Y: an activation condition does not gate firing")
    preserved["a rule fires only when its activation conditions also hold"] = True
    applied = interpretation.apply_rule(split, three, 1)
    if tuple((record.variant, record.fired, record.declared_polarity) for record in applied.records) != (
            ("reading-a", True, "positive"), ("reading-b", False, "negative")) or not applied.variants_disagree:
        fail("Gate Y: RUL-3's variants are not each applied and kept")
    if "The variants disagree in polarity: reading-a (positive), reading-b (negative). All are kept, and none is " \
       "preferred." not in render_application(applied, split):
        fail("Gate Y: the variants' disagreement is not stated")
    preserved["every variant is applied and kept, and their disagreement is stated"] = True
    record = interpretation.apply_rule(firing, one, 1).records[0]
    published = registry.lookup(one, 1, "base")
    rendered = render(record, firing)
    if not (firing.origin.digest() in rendered[0] and published.statement in rendered[1] and
            published.citation.locator in rendered[2] and "lord Saturn, lord_house 10; it holds." in rendered[3] and
            "the rule fired" in rendered[4] and rendered[-1] == interpretation_explanation.NON_CLAIM_TEXT):
        fail("Gate Y: an explanation sentence does not come from the record, the chart and the pinned registry")
    if list(inspect.signature(render).parameters) != ["record", "chart"] or \
            list(inspect.signature(render_application).parameters) != ["application", "chart"]:
        fail("Gate Y: the renderer accepts something other than a record and its chart")
    preserved["an explanation is rendered from the verified record, its chart and the pinned registry alone"] = True
    # H1: no text reaches a chart, and so none reaches an explanation.
    if tuple(field.name for field in dataclasses.fields(interpretation.SyntheticChart)) != ("origin", "data_class") or \
            tuple(field.name for field in dataclasses.fields(interpretation.ChartOrigin)) != (
                "ascendant", "longitudes", "provenance"):
        fail("Gate Y: a synthetic chart carries a field that could hold text")
    hostile_provenance = interpretation.SyntheticChart(interpretation.ChartOrigin.from_snapshot(_y_snapshot(
        dataclasses.replace(provenance, time_basis=Y_HOSTILE), 5.0,
        {**{graha: 75.0 for graha in Y_GRAHAS}, "Saturn": 285.0})), DataClass.SYNTHETIC)
    hostile_lines = render_application(interpretation.apply_rule(hostile_provenance, one, 1), hostile_provenance)
    if _y_carries(hostile_lines, Y_HOSTILE_CLAIM):
        fail("Gate Y: text in a provenance field reached an explanation")
    preserved["a synthetic chart carries no text field, and text in a provenance field never reaches an explanation"] = True
    for chart in (real, firing, partial, split, quiet):
        for rule, version in ((one, 1), (one, 2), (three, 1)):
            first, second = (interpretation.apply_rule(chart, rule, version) for _ in range(2))
            if [interpretation.canonical(item) for item in first.records] != [
                    interpretation.canonical(item) for item in second.records] or \
                    render_application(first, chart) != render_application(second, chart):
                fail("Gate Y: repeated application is not byte-identical")
            if _y_carries(render_application(first, chart), Y_HOSTILE_CLAIM):
                fail("Gate Y: an explanation carries the hostile claim")
    preserved["repeated application gives byte-identical records and explanations"] = True
    if tuple(field.name for field in dataclasses.fields(interpretation.ApplicationRecord)) != \
            interpretation.RECORD_FIELDS or set(interpretation.RECORD_FIELDS) & set(interpretation.FORBIDDEN_FIELDS):
        fail("Gate Y: an application record carries a field outside its schema, or a prediction field")
    preserved["a record carries exactly its schema's fields, none of them a prediction field"] = True
    cases = 0
    for asc_sign in range(1, 13):
        ascendant = (asc_sign - 1) * 30.0 + 12.5
        longitudes = {graha: ((asc_sign + index * 5) % 12) * 30.0 + 17.5 for index, graha in enumerate(Y_GRAHAS)}
        chart = house_lord.house_lords_from_snapshot(_y_snapshot(provenance, ascendant, longitudes))
        conditions = [rule_registry.Condition("house_lord_in_house", (("house", h), ("lord_of", lord_of)))
                      for lord_of in range(1, 13) for h in range(1, 13)]
        conditions += [rule_registry.Condition("planet_in_house", (("house", h), ("planet", graha)))
                       for graha in Y_GRAHAS for h in range(1, 13)]
        conditions += [rule_registry.Condition("planet_in_sign", (("planet", graha), ("sign", s)))
                       for graha in Y_GRAHAS for s in range(1, 13)]
        for condition in conditions:
            cases += 1
            if interpretation_conditions.evaluate(condition, chart).holds != _y_closed_form(
                    condition.kind, dict(condition.parameters), ascendant, longitudes):
                fail(f"Gate Y: {condition} disagrees with the closed-form recomputation")
    preserved[f"{cases} condition evaluations agree with a closed-form recomputation"] = True
    for path in sorted(INTERPRETATION_DIR.glob("*.py")):
        violations = interpretation_import_violations(path.read_text(encoding="utf-8"))
        if violations:
            fail(f"Gate Y: {path.name} imports outside the interpretation allowlist: {violations}")
    preserved["the interpretation package imports only its allowlist"] = True

    # ---- refusals: rules
    sourced = rule_registry.sourced()
    genuine = sorted({(item.rule, item.version) for item in sourced.rules()})
    if len(genuine) != 6:
        fail(f"Gate Y expects the six sourced rule versions of ADR-0132, found {len(genuine)}")
    for rule, version in genuine:
        refuses(f"genuine rule {rule.number} version {version} through apply_rule", lambda: interpretation.apply_rule(
            firing, rule, version), "not published by the evidence-pinned registry")
        carrying = rule_registry.RuleRegistry(tuple(item for item in sourced.rules()
                                                    if (item.rule, item.version) == (rule, version)),
                                              rule_registry.PINNED_SNAPSHOT_SHA256)
        refuses(f"genuine rule {rule.number} version {version} from a registry carrying it",
                lambda: interpretation.apply_published(firing, carrying, rule, version), "is a genuine rule")
    refuses("a KP rule", lambda: interpretation.apply_rule(firing, kp_rule, 1), "belongs to the kp school")
    refuses("a Nakshatra Nadi rule", lambda: interpretation.apply_rule(firing, nadi_rule, 1),
            "belongs to the nakshatra_nadi school")
    refuses("a rule version never published", lambda: interpretation.apply_rule(firing, one, 3), "not published")
    refuses("a rule never issued", lambda: interpretation.apply_rule(firing, RuleId.from_number(990), 1),
            "not published")
    refuses("a rule named by text", lambda: interpretation.apply_rule(firing, one.value, 1), "RUL identifier")
    kp_kind = _y_forged_rule(published, condition={"kind": "cusp_sublord_signifies",
                                                   "parameters": {"cusp": 10, "houses": [2, 6, 10]}})
    kp_kind_registry = rule_registry.RuleRegistry((kp_kind,), rule_registry.PINNED_SNAPSHOT_SHA256)
    refuses("a Parashari rule with a condition kind not evaluated here", lambda: interpretation.apply_published(
        firing, kp_kind_registry, one, 1), "is not evaluated here")
    tampered_rule = _y_forged_rule(published)
    object.__setattr__(tampered_rule, "statement", "An invented statement.")
    tampered_registry = rule_registry.RuleRegistry((tampered_rule,), rule_registry.PINNED_SNAPSHOT_SHA256)
    refuses("a rule whose content does not match its hash", lambda: interpretation.apply_published(
        firing, tampered_registry, one, 1), "does not match its content hash")
    # ---- refusals: charts and conditions (H1: no text channel)
    refuses("a chart not declared synthetic", lambda: interpretation.SyntheticChart(firing.origin, "synthetic"),
            "only a chart declared synthetic")
    refuses("a hostile label passed to a synthetic chart", lambda: interpretation.SyntheticChart(
        firing.origin, DataClass.SYNTHETIC, Y_HOSTILE), "positional argument", (TypeError,))
    refuses("a hostile label passed by name", lambda: interpretation.SyntheticChart(
        origin=firing.origin, data_class=DataClass.SYNTHETIC, label=Y_HOSTILE), "label", (TypeError,))
    named = tuple((Y_HOSTILE if graha == "Saturn" else graha, value) for graha, value in firing.origin.longitudes)
    refuses("hostile text in place of a graha name", lambda: interpretation.ChartOrigin(5.0, named, provenance),
            "exactly")
    worded = tuple((graha, Y_HOSTILE if graha == "Saturn" else value) for graha, value in firing.origin.longitudes)
    refuses("hostile text in place of a longitude", lambda: interpretation.ChartOrigin(5.0, worded, provenance),
            "finite float")
    refuses("hostile text in place of the Lagna", lambda: interpretation.ChartOrigin(
        Y_HOSTILE, firing.origin.longitudes, provenance), "finite float")
    refuses("a provenance that is not Provenance", lambda: interpretation.ChartOrigin(
        5.0, firing.origin.longitudes, {"profile_name": "parashari_lahiri"}), "calculation Provenance")
    refuses("a house-lord chart in place of a chart origin", lambda: interpretation.SyntheticChart(
        firing.chart(), DataClass.SYNTHETIC), "is a ChartOrigin")
    refuses("a bare chart, not a SyntheticChart", lambda: interpretation.apply_rule(firing.origin, one, 1),
            "only to a SyntheticChart")
    other_profile = interpretation.SyntheticChart(dataclasses.replace(
        firing.origin, provenance=dataclasses.replace(provenance, profile_name="kp_krishnamurti")), DataClass.SYNTHETIC)
    refuses("a chart origin under another profile", lambda: interpretation.apply_rule(other_profile, one, 1),
            "requires the parashari_lahiri profile")
    refuses("a house-lord chart under another profile evaluated directly", lambda: interpretation_conditions.evaluate(
        published.condition, dataclasses.replace(firing.chart(), provenance=other_profile.origin.provenance)),
        "not computed under parashari_lahiri")
    refuses("an undeclared condition kind evaluated directly", lambda: interpretation_conditions.evaluate(
        kp_kind.condition, firing.chart()), "is not evaluated here")
    refuses("a condition that is not a registry Condition", lambda: interpretation_conditions.evaluate(
        {"kind": "planet_in_house"}, firing.chart()), "only a registry Condition")
    # ---- refusals: records and applications (H2: facts bound to the originating chart)
    v2 = interpretation.apply_rule(firing, one, 2).records[0]
    first = record.evaluations[0]
    moved_facts = (dataclasses.replace(first, facts=tuple(
        (name, 3 if name == "lord_house" else value) for name, value in first.facts), holds=False),)
    forged = _y_rehashed(record, evaluations=moved_facts, fired=False)
    unhashed = dataclasses.replace(record, version=2)
    flipped = _y_rehashed(record, fired=False)
    repolarised = _y_rehashed(record, declared_polarity="negative")
    other_input = _y_rehashed(record, input_content_sha256="0" * 64)
    genuine_named = _y_rehashed(record, rule=genuine[0][0].value)
    dropped = _y_rehashed(v2, evaluations=v2.evaluations[:1])
    Timed = dataclasses.make_dataclass("Timed", [("timing", str)], bases=(interpretation.ApplicationRecord,),
                                       frozen=True)
    timed = Timed(**{name: getattr(record, name) for name in interpretation.RECORD_FIELDS}, timing="2010-01-01")
    refuses("a forged record whose rehashed facts and outcome contradict its chart", lambda: render(forged, firing),
            "not the chart's certified facts")
    refuses("a record verified against another chart with the same facts", lambda: render(record, twin),
            "not produced from this chart")
    refuses("a record verified against no chart", lambda: render(record, firing.origin), "only against the SyntheticChart")
    refuses("a record changed after it was hashed", lambda: render(unhashed, firing), "does not match its content hash")
    refuses("a record whose outcome does not follow", lambda: render(flipped, firing), "outcome does not follow")
    refuses("a record that does not match its published rule", lambda: render(repolarised, firing),
            "does not match the published rule")
    refuses("a record from another certified input content", lambda: render(other_input, firing),
            "another PARASHARI_HOUSE_LORD_V1 content")
    refuses("a record naming a genuine rule", lambda: render(genuine_named, firing), "does not publish")
    refuses("a record missing an activation evaluation", lambda: render(dropped, firing),
            "not the chart's certified facts")
    refuses("a record with an added timing field", lambda: render(timed, firing), "exactly its schema's fields")
    refuses("text in place of a record", lambda: render("The tenth lord in the tenth gives fame.", firing),
            "exactly its schema's fields")
    refuses("a dictionary in place of a record", lambda: render({"rule": record.rule}, firing),
            "exactly its schema's fields")
    one_variant = dataclasses.replace(applied, records=applied.records[:1], variants_disagree=False)
    refuses("an application missing a variant", lambda: render_application(one_variant, split), "every published variant")
    unflagged = dataclasses.replace(applied, variants_disagree=False)
    refuses("an application hiding its variants' disagreement", lambda: render_application(unflagged, split),
            "disagreement flag")
    mixed = dataclasses.replace(applied, records=(applied.records[0], interpretation.apply_rule(split, one, 1).records[0]))
    refuses("an application mixing rule versions", lambda: render_application(mixed, split), "one rule version")

    # ---- controls: each refusing check, weakened alone
    item_genuine = carrying.rules()[0]
    weakened("a genuine rule is applied without require_synthetic", interpretation, "require_synthetic",
             lambda item: None, lambda: interpretation.apply_published(firing, carrying, item_genuine.rule,
                                                                       item_genuine.version).records)
    weakened("another school's rule is applied without require_school", interpretation, "require_school",
             lambda item: None, lambda: interpretation.apply_rule(firing, nadi_rule, 1).records)

    def permissive(condition, chart):
        if condition.kind in interpretation_conditions.EVALUATED_KINDS:
            return interpretation_conditions.evaluate(condition, chart)
        return interpretation_conditions.Evaluation(condition.kind, tuple(sorted(condition.parameters)), (), False)

    weakened("an unevaluated kind is silently not fired by a permissive evaluator", interpretation, "evaluate",
             permissive, lambda: interpretation.apply_published(firing, kp_kind_registry, one, 1).records)
    weakened("a rule with altered content is applied without require_content", interpretation, "require_content",
             lambda item: None, lambda: interpretation.apply_published(firing, tampered_registry, one, 1).records)
    weakened("a chart not declared synthetic is accepted without the data-class check", interpretation.SyntheticChart,
             "__post_init__", lambda self: None,
             lambda: interpretation.apply_rule(interpretation.SyntheticChart(firing.origin, "real"), one, 1).records)

    def self_consistent(record, item, chart):
        """The pre-remediation check: answers recomputed from the record's own facts, never from the chart."""

        for evaluation in record.evaluations:
            if evaluation.holds is not interpretation_conditions.answer(evaluation.kind, dict(evaluation.parameters),
                                                                        dict(evaluation.facts)):
                raise interpretation.ApplicationError("answer does not follow")
        if record.fired is not all(evaluation.holds for evaluation in record.evaluations):
            raise interpretation.ApplicationError("outcome does not follow")

    weakened("H2: the rehashed forgery renders when facts are checked only against themselves", interpretation,
             "check_evaluations", self_consistent, lambda: "lord_house 3; it does not hold." in render(forged, firing)[3])
    weakened("a record renders against another chart without check_origin", interpretation, "check_origin",
             lambda record, chart: None, lambda: bool(render(record, twin)))
    weakened("a changed record is refused only by the later published-rule check without check_hash", interpretation,
             "check_hash", lambda record: None, lambda: render(unhashed, firing), handed_to="does not match the published rule")
    weakened("a changed polarity renders without the published-rule match", interpretation, "check_published",
             lambda item: registry.lookup(one, 1, "base"), lambda: "polarity is negative" in render(repolarised,
                                                                                                   firing)[4])
    weakened("another input content renders without check_identity", interpretation, "check_identity",
             lambda item: None, lambda: bool(render(other_input, firing)))
    weakened("an added timing field renders without check_shape", interpretation, "check_shape", lambda item: None,
             lambda: bool(render(timed, firing)))
    weakened("a missing variant renders without check_coverage", interpretation, "check_coverage", lambda item: None,
             lambda: bool(render_application(one_variant, split)))

    def labelled(record, label):
        """The pre-remediation sentence, which interpolated a caller's label."""

        return (f"{record.rule} version {record.version}, variant {record.variant} ({record.key}), {record.school} "
                f"school, applied to the synthetic chart {label}.",)

    if not _y_carries(labelled(record, Y_HOSTILE), Y_HOSTILE_CLAIM):
        fail("Gate Y control: the hostile-claim detector cannot see an interpolated label")
    controls["H1: a renderer interpolating a caller label carries the hostile claim, and the detector sees it"] = True
    planted = "import engine.evidence.ledger\nfrom engine.kp import chain\n"
    if interpretation_import_violations(planted) != ["engine.evidence.ledger", "engine.kp"]:
        fail("Gate Y: the import allowlist does not refuse a planted ledger or KP import")
    refused["a planted ledger or KP import"] = True
    if interpretation_import_violations(planted, INTERPRETATION_IMPORTS | {"engine.evidence.ledger", "engine.kp"}):
        fail("Gate Y control: a widened allowlist still refused the planted imports")
    controls["a widened import allowlist admits a planted ledger or KP import"] = True
    return {"classification": "negative_control", "refusals_verified": len(refused),
            "legitimate_reads_preserved": len(preserved), "controls_rejected": len(controls),
            "refused": sorted(refused), "preserved": sorted(preserved), "controls": sorted(controls)}


# --------------------------------------------------------------- Gate Z: untimed natal evidence, WP-I2 (ADR-0134)

import engine.evidence.evidence as evidence_module  # noqa: E402
import engine.evidence.evidence_store as evidence_store_module  # noqa: E402
from engine.evidence.evidence_identifiers import EVD_FAMILY  # noqa: E402
from engine.evidence.evidence import UNTIMED_VARGA, UntimedBasis, UntimedNatal  # noqa: E402
from engine.projection import natal  # noqa: E402

#: The fixture chart: Aries rising, the Moon in Cancer, Saturn and the Sun in Capricorn, each at least 3 degrees from a
#: sign edge, so RUL-1 versions 1 and 2 and both RUL-3 readings fire. Synthetic birth details, not a real person.
Z_FIRING = "2021-01-28T05:40:00"
#: Another chart on which every one of those rules also fires: a substitute for the controls.
Z_SUBSTITUTE = "2021-01-29T05:40:00"
#: A chart on which RUL-1 version 1 does not fire (the tenth lord is not in the tenth).
Z_QUIET = "1983-06-08T11:30:00"
Z_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
#: The only engine functions that read an item's timing dates or label: each reads them in its dated branch (U9).
Z_TIMING_READERS = frozenset({
    ("engine/evidence/evidence_store.py", "item_to_record"), ("engine/evidence/evidence_store.py", "_conflicting"),
    ("engine/evidence/explanation_boundary.py", "render_segment"), ("engine/evidence/provenance_graph.py", "timing_node"),
})


def _z_chart(label: str, when: str) -> ChartCandidate:
    return ChartCandidate(label=label, origin=OriginMoment(local_datetime=when, timezone="UTC",
                                                           timezone_source="synthetic fixture", latitude=13.0827,
                                                           longitude=80.2707, precision="second"),
                          origin_certainty=OriginCertainty.REPORTED, provenance=PROVENANCE)


def _z_person(*charts) -> Person:
    return Person(kind=EntityKind.PERSON, shape=Shape.ORIGIN, charts=charts, applicable_domains=("synthetic",),
                  applicable_systems=("parashari", "kp"), provenance=PROVENANCE, data_class=DataClass.SYNTHETIC)


def timing_readers(root: Path = ROOT) -> set:
    """Every (file, function) in engine/ that reads `.start`, `.end` or `.label` of a timing value."""

    found = set()
    for path in sorted((root / "engine").rglob("*.py")):
        if "tests" in path.parts:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
        for function in ast.walk(tree):
            if not isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for node in ast.walk(function):
                if isinstance(node, ast.Attribute) and node.attr in ("start", "end", "label") and (
                        (isinstance(node.value, ast.Attribute) and node.value.attr == "timing") or
                        (isinstance(node.value, ast.Name) and node.value.id == "timing")):
                    found.add((path.relative_to(root).as_posix(), function.name))
    return found


def gate_z_untimed_natal_evidence():
    """WP-I2: untimed natal evidence is projected only from a verified, fired application record on the kernel's
    recomputation of the entity chart, is re-derived on every write and every read, is stored as v4 beside unchanged v3
    dated records, records one untimed graph node, never conflicts with dated evidence by timing, and is never
    independent of its entity's other evidence. Each refusing check, weakened, admits what it refuses, or hands the
    refusal to the one later check that also covers it (ADR-0134 U1 to U10)."""

    refused, controls, preserved = {}, {}, {}
    Refusal = (StoreError, EvidenceModelError, natal.ProjectionError, provenance_graph.GraphError, ValueError)

    def refuses(label, action, reason):
        try:
            action()
        except Refusal as exc:
            if reason not in str(exc):
                fail(f"Gate Z: {label} was refused for another reason: {exc}")
            refused[label] = True
            return
        fail(f"Gate Z: not refused: {label}")

    def weakened(label, owner, name, replacement, action, handed_to=None):
        original = getattr(owner, name)
        setattr(owner, name, replacement)
        try:
            outcome = action()
        except Refusal as exc:
            if handed_to is None or handed_to not in str(exc):
                fail(f"Gate Z control {label!r}: still refused, by another check than expected: {exc}")
            outcome = True
        else:
            if handed_to is not None:
                fail(f"Gate Z control {label!r}: expected the later check {handed_to!r} to refuse, but nothing did")
        finally:
            setattr(owner, name, original)
        if not outcome:
            fail(f"Gate Z control {label!r} did not admit the violation")
        controls[label] = True

    registry = rule_registry.pinned()
    one, three, kp_rule = RuleId.from_number(1), RuleId.from_number(3), RuleId.from_number(2)
    at = ChartReference(1, "natal")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        path = Path(folder) / "evidence.sqlite"
        store = natal.natal_store(path)
        owner = store.entities.persist(_z_person(_z_chart("natal", Z_FIRING)))
        quiet_owner = store.entities.persist(_z_person(_z_chart("natal", Z_QUIET)))
        for rule, version, variant in ((one, 1, "base"), (one, 2, "base"), (three, 1, "reading-a"),
                                       (three, 1, "reading-b"), (kp_rule, 1, "base")):
            store.register_rule(registry.rule_version(rule, version, variant))
        candidate = natal.entity_chart(store, owner, at)
        chart = natal.kernel_chart(candidate)
        records, ids = {}, {}
        for rule, version in ((one, 1), (one, 2), (three, 1)):
            for record in interpretation.apply_rule(chart, rule, version).records:
                records[(rule.number, version, record.variant)] = record
        for key in sorted(records):
            ids[key] = natal.project(store, records[key], chart, owner, at)
        base, readings_a, readings_b = ids[(1, 1, "base")], ids[(3, 1, "reading-a")], ids[(3, 1, "reading-b")]

        # ---- legitimate
        for key, evidence_id in ids.items():
            item = store.load(evidence_id)
            record = evidence_store_module.item_to_record(evidence_id, item)
            if record["schema"] != "ace-evidence-store-v4" or record["evidence"]["timing"] != {
                    "kind": "untimed_natal", "basis": "natal_placement"} or item != natal.expected_item(
                    owner, at, candidate, item.rule):
                fail(f"Gate Z: projected item {key} is not the v4 untimed natal evidence of its chart")
            if store.reproduce(evidence_id) != provenance_graph.recorded_fields(item):
                fail(f"Gate Z: {key}'s recorded graph does not reproduce it")
        preserved["fired records project to v4 untimed items that load and reproduce exactly"] = True
        stated = BirthData(2021, 1, 28, 5, 40, 0.0, 13.0827, 80.2707, "UTC")
        if natal.birth_data(candidate) != stated or chart.origin.digest() != interpretation.ChartOrigin.from_snapshot(
                calculate(stated, profile=PARASHARI_LAHIRI).snapshot).digest():
            fail("Gate Z: the entity chart's recorded birth input does not map exactly to the kernel's input")
        preserved["the entity chart's recorded birth input maps exactly to the kernel's input"] = True
        base_item = store.load(base)
        if [entry.fact for entry in base_item.lineage.inputs] != [
                "house_lord_in_house (house 10, lord_of 10): house_sign 10, lord Saturn, lord_house 10"] or                 base_item.chart_context != ChartContext(varga="D1", planets=("Saturn",), houses=(10,), signs=(10,),
                                                         significators=()):
            fail(f"Gate Z: RUL-1 version 1's projected facts or context are not as independently stated: {base_item}")
        activated = store.load(ids[(1, 2, "base")])
        if [entry.fact for entry in activated.lineage.inputs] != [
                "house_lord_in_house (house 10, lord_of 10): house_sign 10, lord Saturn, lord_house 10",
                "planet_in_sign (planet Sun, sign 10): planet_sign 10"] or activated.chart_context != ChartContext(
                varga="D1", planets=("Saturn", "Sun"), houses=(10,), signs=(10,), significators=()):
            fail(f"Gate Z: RUL-1 version 2's projected facts or context are not as independently stated: {activated}")
        preserved["a projected item's facts and chart context match their independent statement"] = True
        store.close()
        store = natal.natal_store(path)
        if [store.load(evidence_id) for evidence_id in ids.values()] != [
                natal.expected_item(owner, at, candidate, store.load(evidence_id).rule) for evidence_id in ids.values()]:
            fail("Gate Z: a reopened natal store does not read the same items")
        preserved["a reopened natal store reads every untimed item again, verified"] = True
        projected = store.load(base)
        window = TimingContext(kind=TimingKind.WINDOW, label="a synthetic window", start="2010-01-01", end="2011-01-01")
        dated = dataclasses.replace(projected, timing=window, polarity=Polarity.NEGATIVE, provenance=PROVENANCE)
        dated_id = store.persist(dated)
        dated_record = evidence_store_module.item_to_record(dated_id, store.load(dated_id))
        if dated_record["schema"] != evidence_store_module.SCHEMA_VERSION or dated_record["evidence"]["timing"] != {
                "kind": "window", "label": "a synthetic window", "start": "2010-01-01", "end": "2011-01-01"}:
            fail("Gate Z: a dated record is not the unchanged v3 form")
        kinds = {node.kind for node in store.item_graph(dated_id).nodes}
        if provenance_graph.NodeKind.TIMING not in kinds or provenance_graph.NodeKind.UNTIMED in kinds:
            fail("Gate Z: a dated item's graph is not the unchanged timing form")
        preserved["a dated item keeps the v3 record and its timing node, beside untimed items"] = True
        readings = store.classify(readings_a, readings_b)
        if readings.dependency is not DependencyClass.SHARED_ORIGIN or readings.conflicting is not True:
            fail(f"Gate Z: RUL-3's opposite-polarity readings are not kept as shared-origin disagreement: {readings}")
        preserved["opposite-polarity variants of one rule version on one chart are kept as disagreement"] = True
        if store.classify(dated_id, base).conflicting or store.classify(base, readings_b).conflicting:
            fail("Gate Z: an untimed item conflicts with a dated item, or with another rule's untimed item")
        preserved["an untimed item never conflicts with a dated item, or with another rule's untimed item"] = True
        lines = explanation_boundary.render(_candidate((base,), [{"kind": "timing", "evidence": base.value}]), store,
                                            registry)
        if lines != (f"{base.value} {explanation_boundary.UNTIMED_TEXT}",) or any(Z_DATE.search(line) for line in lines):
            fail(f"Gate Z: the untimed timing sentence is not the fixed, dateless one: {lines}")
        preserved["an untimed item's timing renders one fixed sentence with no date"] = True
        if timing_readers() != Z_TIMING_READERS:
            fail(f"Gate Z: engine code reads timing dates outside the dated branches: {sorted(timing_readers())}")
        preserved["only the dated branches of four named functions read a timing's dates or label"] = True

        # ---- refusals: direct store calls (U6), forged facts and rows
        plain = EvidenceStore(path)
        fresh = natal.expected_item(owner, ChartReference(1, "natal"), candidate,
                                    RuleReference(rule=one, version=2, variant="base"))
        refuses("a plain store persisting an untimed item", lambda: plain.persist(fresh), "holding the natal verifier")
        refuses("a plain store reading an untimed item", lambda: plain.load(base), "holding the natal verifier")
        refuses("a plain store listing a store holding untimed items", lambda: plain.evidence_ids(),
                "holding the natal verifier")
        plain.close()
        first = projected.lineage.inputs[0]
        moved = dataclasses.replace(projected, lineage=dataclasses.replace(projected.lineage, inputs=(
            dataclasses.replace(first, fact=first.fact.replace("lord_house 10", "lord_house 3")),)))
        refuses("a forged fact persisted directly", lambda: store.persist(moved), "not its chart's certified natal evidence")
        for label, changed in (
                ("a forged chart context", dataclasses.replace(projected, chart_context=dataclasses.replace(
                    projected.chart_context, houses=(3,)))),
                ("a forged polarity", dataclasses.replace(projected, polarity=Polarity.NEGATIVE)),
                ("a forged completeness statement", dataclasses.replace(projected, lineage=dataclasses.replace(
                    projected.lineage, inputs_complete=False)))):
            refuses(label, lambda changed=changed: store.persist(changed), "not its chart's certified natal evidence")
        refuses("a forged declared strength", lambda: store.persist(dataclasses.replace(projected, declared_strength="x")),
                "declared strength")
        refuses("an untimed item claiming another entity's chart", lambda: store.persist(dataclasses.replace(
            projected, entity=quiet_owner)), "not its chart's certified natal evidence")
        forged_id = EvidenceId.from_number(store.issued_count(EVD_FAMILY) + 1)
        store._db.execute("INSERT INTO evidence_items (evidence_id, entity_id, recomputes, payload) VALUES (?, ?, ?, ?)",
                          (forged_id.value, owner.value, None, json.dumps(
                              evidence_store_module.item_to_record(forged_id, moved), sort_keys=True,
                              separators=(",", ":"))))
        refuses("a forged untimed row written past persist", lambda: store.load(forged_id),
                "not its chart's certified natal evidence")

        # ---- refusals: projection (U5)
        substitute = natal.kernel_chart(_z_chart("natal", Z_SUBSTITUTE))
        substituted = interpretation.apply_rule(substitute, one, 1).records[0]
        refuses("a record made on a substituted chart", lambda: natal.project(store, substituted, substitute, owner, at),
                "not the certified kernel's recomputation")
        quiet_candidate = natal.entity_chart(store, quiet_owner, at)
        quiet_chart = natal.kernel_chart(quiet_candidate)
        quiet = interpretation.apply_rule(quiet_chart, one, 1).records[0]
        if quiet.fired:
            fail("Gate Z: the quiet chart was expected not to fire RUL-1 version 1")
        refuses("a record that did not fire", lambda: natal.project(store, quiet, quiet_chart, quiet_owner, at),
                "did not fire")
        refuses("a record verified against another chart", lambda: natal.project(store, records[(1, 1, "base")],
                                                                                 substitute, owner, at),
                "does not verify against its chart")
        refuses("a genuine rule's expected item", lambda: natal.expected_item(
            owner, at, candidate, RuleReference(rule=RuleId.from_number(5), version=1, variant="sharma-1999")),
                "not a published synthetic rule")
        refuses("projection into a plain store", lambda: natal.project(EvidenceStore(path), records[(1, 1, "base")],
                                                                      chart, owner, at), "holding the natal verifier")

        # ---- refusals: unsupported timing (U1, U2)
        refuses("an untimed basis of unknown", lambda: UntimedNatal(basis="unknown"), "NATAL_PLACEMENT")
        refuses("an untimed basis of none", lambda: UntimedNatal(basis=None), "NATAL_PLACEMENT")
        refuses("an item with no timing", lambda: dataclasses.replace(projected, timing=None), "requires its timing")
        refuses("an untimed item in another domain", lambda: dataclasses.replace(projected, domain=Domain.MUHURTA),
                "Jataka, Parashari item on the D1 chart")
        refuses("an untimed item of another system", lambda: dataclasses.replace(
            projected, producing_system=ProducingSystem.KP), "Jataka, Parashari item on the D1 chart")
        refuses("an untimed item on another varga", lambda: dataclasses.replace(projected, chart_context=dataclasses.replace(
            projected.chart_context, varga="D9")), "Jataka, Parashari item on the D1 chart")
        refuses("the verifier given a dated item", lambda: natal.verify_natal_item(dated, candidate),
                "untimed natal evidence items only")
        original_kinds = evidence_store_module.NATAL_PLACEMENT_KINDS
        evidence_store_module.NATAL_PLACEMENT_KINDS = ("planet_in_house", "planet_in_sign")
        try:
            refuses("an untimed item whose rule has a condition kind outside the natal placements",
                    lambda: store.persist(fresh), "only natal placement conditions")
        finally:
            evidence_store_module.NATAL_PLACEMENT_KINDS = original_kinds

        # ---- refusals: mixed schemas (U3)
        untimed_record = evidence_store_module.item_to_record(base, store.load(base))
        v3_untimed = {**untimed_record, "schema": evidence_store_module.SCHEMA_VERSION}
        v4_dated = {**dated_record, "schema": "ace-evidence-store-v4"}
        extra = json.loads(json.dumps(untimed_record))
        extra["evidence"]["timing"]["start"] = "2010-01-01"
        unknown = json.loads(json.dumps(untimed_record))
        unknown["evidence"]["timing"]["basis"] = "unknown"
        refuses("a v3 record carrying untimed timing", lambda: evidence_store_module.item_from_record(v3_untimed),
                "carries only its model fields")
        refuses("a v4 record carrying dated timing", lambda: evidence_store_module.item_from_record(v4_dated),
                "carries only its model fields")
        refuses("a v4 timing with a date added", lambda: evidence_store_module.item_from_record(extra),
                "carries only its model fields")
        refuses("a v4 timing with an unknown basis", lambda: evidence_store_module.item_from_record(unknown),
                "is not a valid UntimedBasis")
        wrong_kind = json.loads(json.dumps(untimed_record))
        wrong_kind["evidence"]["timing"]["kind"] = "window"
        refuses("a v4 timing whose kind is a dated kind", lambda: evidence_store_module.item_from_record(wrong_kind),
                "a v4 record's timing is 'untimed_natal'")

        # ---- refusals: graph tampering (U7)
        built = expected_graph(store, base)
        target = provenance_graph.evidence_node(base, store.load(base))
        timing_node = provenance_graph.timing_node(owner, at, window)
        untimed_edge = [edge for edge in built.edges if edge.source.kind is provenance_graph.NodeKind.UNTIMED][0]
        both = provenance_graph.Graph(nodes=built.nodes + (timing_node,), edges=built.edges + (provenance_graph.Edge(
            source=timing_node, kind=provenance_graph.EdgeKind.DERIVES_FROM, target=target),))
        neither = provenance_graph.Graph(nodes=tuple(node for node in built.nodes if node.key != untimed_edge.source.key),
                                         edges=tuple(edge for edge in built.edges if edge is not untimed_edge))
        elsewhere = provenance_graph.untimed_node(quiet_owner, at, projected.timing)
        moved_node = provenance_graph.Graph(
            nodes=tuple(node for node in built.nodes if node.key != untimed_edge.source.key) + (elsewhere,),
            edges=tuple(edge for edge in built.edges if edge is not untimed_edge) + (provenance_graph.Edge(
                source=elsewhere, kind=provenance_graph.EdgeKind.DERIVES_FROM, target=target),))
        refuses("a graph with an untimed and a timing node", lambda: provenance_graph.reproduce(both, base),
                "exactly one untimed node and no timing node")
        refuses("a graph with neither node", lambda: provenance_graph.reproduce(neither, base), "exactly one timing context")
        refuses("an untimed node of another entity's chart", lambda: provenance_graph.reproduce(moved_node, base),
                "another chart")
        store._db.execute("INSERT OR IGNORE INTO graph_nodes (node_key, kind, payload) VALUES (?, ?, ?)",
                          provenance_graph.node_to_row(timing_node))
        store._db.execute("INSERT INTO graph_edges (source_key, kind, target_key, position) VALUES (?, ?, ?, ?)",
                          (timing_node.key, "derives_from", target.key, 0))
        refuses("a timing node planted on an untimed item's stored graph", lambda: store.load(base), "do not account")

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        path = Path(folder) / "evidence.sqlite"
        store = natal.natal_store(path)
        owner = store.entities.persist(_z_person(_z_chart("natal", Z_FIRING)))
        for rule, version, variant in ((one, 1, "base"), (one, 2, "base"), (three, 1, "reading-a"),
                                       (three, 1, "reading-b"), (kp_rule, 1, "base")):
            store.register_rule(registry.rule_version(rule, version, variant))
        candidate = natal.entity_chart(store, owner, at)
        chart = natal.kernel_chart(candidate)
        base = natal.project(store, interpretation.apply_rule(chart, one, 1).records[0], chart, owner, at)
        reading_b = natal.project(store, interpretation.apply_rule(chart, three, 1).records[1], chart, owner, at)
        projected = store.load(base)
        kp_version = store.rule_version(RuleReference(rule=kp_rule, version=1, variant="base"))
        kp_item = dataclasses.replace(
            projected, producing_system=ProducingSystem.KP, rule=RuleReference(rule=kp_rule, version=1, variant="base"),
            declared_strength=kp_version.spec.declared_strength, timing=TimingContext(
                kind=TimingKind.DASHA, label="a synthetic period", start="2010-01-01", end="2011-01-01"),
            lineage=dataclasses.replace(projected.lineage, inputs=(dataclasses.replace(
                projected.lineage.inputs[0], fact="a disjoint synthetic KP fact"),)), provenance=PROVENANCE)
        kp_id = store.persist(kp_item)
        lifetime = TimingContext(kind=TimingKind.WINDOW, label="a lifetime", start="1900-01-01", end="2100-12-31")

        # ---- refusals: an unauthorized verifier, and fabricated timing under projection provenance (CEO HOLD, PR #70)
        def wrapper(item, chart_candidate):
            return natal.verify_natal_item(item, chart_candidate)

        refuses("a store constructed with a permissive verifier", lambda: EvidenceStore(
            path, natal_verifier=lambda item, chart_candidate: None), "only the governed")
        refuses("a store constructed with a wrapper of the governed verifier", lambda: EvidenceStore(
            path, natal_verifier=wrapper), "only the governed")
        refuses("a projected item converted to a dated window under its projection provenance",
                lambda: dataclasses.replace(projected, timing=lifetime),
                "cannot carry the verified natal projection's provenance")
        refuses("a dated item claiming only the projection's record schema", lambda: dataclasses.replace(
            projected, timing=lifetime, provenance=RecordProvenance(source="another source", method="another method",
                                                                    schema_version="ace-evidence-store-v4")),
                "cannot carry the verified natal projection's provenance")
        honest = store.persist(dataclasses.replace(projected, timing=lifetime, provenance=PROVENANCE))
        evidence_module.require_projection_timing(store.load(honest))  # a dated item with its own provenance passes
        masked = evidence_store_module.item_to_record(honest, store.load(honest))
        masked["evidence"]["provenance"] = {"source": evidence_module.NATAL_PROJECTION_PROVENANCE.source,
                                            "method": evidence_module.NATAL_PROJECTION_PROVENANCE.method,
                                            "schema_version": evidence_module.NATAL_PROJECTION_PROVENANCE.schema_version}
        masked_id = EvidenceId.from_number(9_000_000_000)  # never issued here, so no later persist collides
        masked["id"] = masked_id.value
        store._db.execute("INSERT INTO evidence_items (evidence_id, entity_id, recomputes, payload) VALUES (?, ?, ?, ?)",
                          (masked_id.value, owner.value, None, json.dumps(masked, sort_keys=True, separators=(",", ":"))))
        refuses("a dated row under projection provenance written past persist", lambda: store.load(masked_id),
                "cannot carry the verified natal projection's provenance")

        # ---- refusals: fabricated independence (U8)
        relationship = store.classify(base, kp_id)
        if relationship.dependency is not DependencyClass.UNKNOWN or relationship.conflicting:
            fail(f"Gate Z: an untimed item and a dated item of the same entity are not kept unknown: {relationship}")
        refused["independence between an untimed item and another item of its entity"] = True
        store.relate(base, kp_id)
        payload = json.dumps(evidence_store_module.relationship_to_record(Relationship(
            first=base, second=kp_id, dependency=DependencyClass.INDEPENDENT, conflicting=False,
            basis="different systems, complete recorded lineage, ancestors' included, with disjoint inputs, and no "
                  "recorded derivation path")), sort_keys=True, separators=(",", ":"))
        store._db.execute("INSERT INTO evidence_relationships (first_id, second_id, payload) VALUES (?, ?, ?)",
                          (base.value, kp_id.value, payload))
        refuses("a persisted relationship claiming that independence", lambda: store.relationships(),
                "not supported by its source evidence")

        # ---- controls: each refusing check, weakened alone
        moved = dataclasses.replace(projected, lineage=dataclasses.replace(projected.lineage, inputs=(
            dataclasses.replace(projected.lineage.inputs[0],
                                fact=projected.lineage.inputs[0].fact.replace("lord_house 10", "lord_house 3")),)))
        reassigned = natal.natal_store(path)
        reassigned._natal_verifier = lambda item, chart_candidate: None
        refuses("a permissive verifier assigned onto a governed store after construction",
                lambda: reassigned.persist(moved), "only the governed")
        reassigned.close()
        forged_rows = []
        weakened("a forged fact is persisted when the governed verifier's field comparison is skipped", natal,
                 "require_expected", lambda item, expected: None,
                 lambda: bool(forged_rows.append(store.persist(moved)) or forged_rows))
        weakened("a forged write is admitted through a store with a permissive verifier without the governed binding",
                 evidence_store_module, "require_governed_verifier", lambda verifier: None,
                 lambda: bool(EvidenceStore(path, natal_verifier=lambda item, chart_candidate: None).persist(moved)))
        weakened("a forged row is served on a checked read through a store with a permissive verifier without the "
                 "governed binding", evidence_store_module, "require_governed_verifier", lambda verifier: None,
                 lambda: "lord_house 3" in EvidenceStore(path, natal_verifier=lambda item, chart_candidate: None).load(
                     forged_rows[0]).lineage.inputs[0].fact)

        def masquerade():
            evidence_id = store.persist(dataclasses.replace(projected, timing=lifetime))
            stored = evidence_store_module.item_to_record(evidence_id, store.load(evidence_id))
            return stored["schema"] == evidence_store_module.SCHEMA_VERSION and \
                stored["evidence"]["provenance"]["source"] == evidence_module.NATAL_PROJECTION_PROVENANCE.source

        weakened("a projected item converted to a lifetime window is stored under projection provenance without "
                 "require_projection_timing", evidence_module, "require_projection_timing", lambda item: None,
                 masquerade)
        fresh = natal.expected_item(owner, at, candidate, RuleReference(rule=one, version=2, variant="base"))
        plain = EvidenceStore(path)
        weakened("a plain store persists an untimed item without the verifier requirement", plain, "_require_untimed",
                 lambda item, candidate: None, lambda: bool(plain.persist(fresh)))
        plain.close()
        substitute = natal.kernel_chart(_z_chart("natal", Z_SUBSTITUTE))
        substituted = interpretation.apply_rule(substitute, three, 1).records[0]
        weakened("a substituted chart's record is projected without require_entity_chart", natal, "require_entity_chart",
                 lambda chart, candidate: None, lambda: bool(natal.project(store, substituted, substitute, owner, at)))
        quiet_store_owner = store.entities.persist(_z_person(_z_chart("natal", Z_QUIET)))
        quiet_chart = natal.kernel_chart(natal.entity_chart(store, quiet_store_owner, at))
        quiet = interpretation.apply_rule(quiet_chart, one, 1).records[0]
        weakened("a record that did not fire is refused only by expected_item without require_fired", natal,
                 "require_fired", lambda record: None,
                 lambda: natal.project(store, quiet, quiet_chart, quiet_store_owner, at), handed_to="does not fire")
        original_kinds = evidence_store_module.NATAL_PLACEMENT_KINDS
        evidence_store_module.NATAL_PLACEMENT_KINDS = ("planet_in_house", "planet_in_sign")
        try:
            weakened("a rule outside the natal placements is persisted without the kind check", store, "_require_untimed",
                     lambda item, chart_candidate: store._natal_verifier(item, chart_candidate),
                     lambda: bool(store.persist(fresh)))
        finally:
            evidence_store_module.NATAL_PLACEMENT_KINDS = original_kinds
        record = evidence_store_module.item_to_record(base, store.load(base))
        dated_shape = json.loads(json.dumps(record))
        dated_shape["evidence"]["timing"] = {"kind": "window", "label": "x", "start": "2010-01-01", "end": "2011-01-01"}
        weakened("a v4 record with dated timing is read without the v4 timing check", evidence_store_module,
                 "untimed_timing_from", lambda data: {"kind": "untimed_natal", "basis": "natal_placement"},
                 lambda: bool(evidence_store_module.item_from_record(dated_shape)))
        built = expected_graph(store, base)
        target = provenance_graph.evidence_node(base, projected)
        extra_timing = provenance_graph.timing_node(owner, at, TimingContext(
            kind=TimingKind.WINDOW, label="x", start="2010-01-01", end="2011-01-01"))
        both = provenance_graph.Graph(nodes=built.nodes + (extra_timing,), edges=built.edges + (provenance_graph.Edge(
            source=extra_timing, kind=provenance_graph.EdgeKind.DERIVES_FROM, target=target),))
        weakened("a graph with both nodes reproduces without the exactly-one check", provenance_graph, "untimed_timing",
                 lambda incoming, chart: UntimedNatal(basis=UntimedBasis.NATAL_PLACEMENT),
                 lambda: bool(provenance_graph.reproduce(both, base)))
        weakened("an untimed item is classified independent without withholds_independence", evidence_store_module,
                 "withholds_independence", lambda first, second: False,
                 lambda: store.classify(base, kp_id).dependency is DependencyClass.INDEPENDENT)
        weakened("another rule's untimed item is flagged conflicting when the rule identity is ignored",
                 evidence_store_module, "untimed_conflict",
                 lambda first, second: {first.polarity, second.polarity} == {Polarity.POSITIVE, Polarity.NEGATIVE},
                 lambda: store.classify(base, reading_b).conflicting is True)
        store.close()
    return {"classification": "negative_control", "refusals_verified": len(refused),
            "legitimate_reads_preserved": len(preserved), "controls_rejected": len(controls),
            "refused": sorted(refused), "preserved": sorted(preserved), "controls": sorted(controls)}


# --------------------------------------------------------------- Gate AA: ADR-0133 D2 activated, WP-I3 (ADR-0135)

#: The house each activated rule's condition places the 10th lord in, and its declared polarity (sourced_snapshot.json).
AA_HOUSE = {5: 1, 6: 1, 7: 2, 8: 3, 9: 4, 10: 5}
AA_POLARITY = {5: "positive", 6: "negative", 7: "positive", 8: "positive", 9: "positive", 10: "positive"}
AA_VARIANTS = ("jha-1982", "sharma-1999")
AA_PUBLISHED_CLAIMS = (("transcription_fidelity", "declared_by_author"), ("source_attribution", "declared_by_author"),
                       ("applicability_conditions", "not_assessed"), ("measured_performance", None))


def _aa_chart(provenance, asc_sign: int, lord_house: int) -> interpretation.SyntheticChart:
    """A synthetic chart with the given Lagna sign and the 10th lord placed in the given whole-sign house."""

    tenth = (asc_sign + 8) % 12 + 1
    lord = Y_SIGN_LORDS[tenth - 1]
    longitudes = {graha: 75.0 for graha in Y_GRAHAS}
    longitudes[lord] = ((asc_sign + lord_house - 2) % 12) * 30.0 + 17.5
    return interpretation.SyntheticChart(interpretation.ChartOrigin.from_snapshot(
        _y_snapshot(provenance, (asc_sign - 1) * 30.0 + 12.5, longitudes)), DataClass.SYNTHETIC)


def _aa_forged(item, sources, **content):
    record = {**rule_registry.content_record(item), **content}
    record["content_hash"] = hashlib.sha256(rule_registry.canonical(record)).hexdigest()
    return rule_registry.rule_from_record(record, sources)


def gate_aa_sourced_rule_application():
    """WP-I3: the twelve activated records of RUL 5 to 10 applied to synthetic charts only, every variant and every
    non-fire outcome kept, every claim state as published, every explanation stating that no human has verified the rule,
    and nothing else genuine admitted or persisted. Each refusing check, weakened, admits what it refuses (ADR-0135
    S1 to S10)."""

    refused, controls, preserved = {}, {}, {}
    Refusal = (interpretation.ApplicationError, interpretation_conditions.ConditionError, rule_registry.RegistryError,
               natal.ProjectionError)

    def refuses(label, action, reason):
        try:
            action()
        except Refusal as exc:
            if reason not in str(exc):
                fail(f"Gate AA: {label} was refused for another reason: {exc}")
            refused[label] = True
            return
        fail(f"Gate AA: not refused: {label}")

    def weakened(label, owner, name, replacement, action):
        original = getattr(owner, name)
        setattr(owner, name, replacement)
        try:
            outcome = action()
        except Refusal as exc:
            fail(f"Gate AA control {label!r} still refused, so the weakened check is not the one that refuses: {exc}")
        finally:
            setattr(owner, name, original)
        if not outcome:
            fail(f"Gate AA control {label!r} did not admit the violation")
        controls[label] = True

    sourced = rule_registry.sourced()
    pinned = rule_registry.pinned()
    if sourced.snapshot_sha256 != interpretation.ACTIVATED_SOURCED_SNAPSHOT or len(
            interpretation.ACTIVATED_SOURCED_RECORDS) != 12:
        fail("Gate AA: the activation does not name the pinned sourced publication and exactly twelve records")
    if {(item.rule.number, item.version, item.variant, item.content_hash) for item in sourced.rules()} != \
            interpretation.ACTIVATED_SOURCED_RECORDS:
        fail("Gate AA: the activated records are not exactly the sourced publication's twelve")
    preserved["the activation names exactly the pinned publication's twelve records"] = True
    kernel = calculate(BirthData(2021, 1, 28, 5, 40, 0.0, 13.0827, 80.2707, "UTC"), profile=PARASHARI_LAHIRI).snapshot
    provenance = kernel.provenance
    render, render_application = interpretation_explanation.render, interpretation_explanation.render_application
    rules = {number: RuleId.from_number(number) for number in AA_HOUSE}

    # ---- legitimate: every record, its claims, variants and outcome
    for number, house in AA_HOUSE.items():
        chart = _aa_chart(provenance, 1, house)
        applied = interpretation.apply_sourced(chart, rules[number], 1)
        if tuple(record.variant for record in applied.records) != AA_VARIANTS or applied.variants_disagree or any(
                not record.fired or record.claims != AA_PUBLISHED_CLAIMS or record.declared_polarity != AA_POLARITY[number]
                or record.registry_snapshot_sha256 != interpretation.ACTIVATED_SOURCED_SNAPSHOT
                for record in applied.records):
            fail(f"Gate AA: RUL-{number}'s two variants do not each fire, with their published claims, on its chart")
        lines = render_application(applied, chart)
        for record in applied.records:
            item = sourced.lookup(rules[number], 1, record.variant)
            source = [entry for entry in sourced.sources() if entry.id == item.citation.source][0]
            text = "\n".join(render(record, chart))
            if not (f"Statement, from the citation-only sourced publication: {item.statement}" in text and
                    item.citation.locator in text and source.edition in text and
                    source.witness_sha256 in text and interpretation_explanation.SOURCED_TEXT in text and
                    "transcription fidelity declared by author" in text and "applicability not assessed" in text and
                    interpretation_explanation.NON_CLAIM_TEXT in text and not Z_DATE.search(text)):
                fail(f"Gate AA: RUL-{number} {record.variant}'s explanation is not its statement, citation, source, "
                     f"claims and fixed sentences")
        if not any("are separate source readings; each is stated as its source gives it, and none is preferred" in line
                   for line in lines):
            fail(f"Gate AA: RUL-{number}'s variants are not stated as separate, unpreferred readings")
    preserved["each of the twelve records fires on its chart, with its published claims, citation and source"] = True
    verse = [sourced.lookup(rules[5], 1, variant).statement for variant in AA_VARIANTS]
    if verse[0] == verse[1]:
        fail("Gate AA: verse 109's two readings are expected to differ")
    first_house = _aa_chart(provenance, 1, 1)
    positive = interpretation.apply_sourced(first_house, rules[5], 1)
    negative = interpretation.apply_sourced(first_house, rules[6], 1)
    if not all(record.fired for record in positive.records + negative.records) or \
            {record.declared_polarity for record in positive.records + negative.records} != {"positive", "negative"}:
        fail("Gate AA: verse 109's positive and negative identities do not fire together and both stay kept")
    preserved["verse 109's positive and negative identities fire together, and both readings are kept"] = True

    # ---- legitimate: complete condition coverage, non-fire outcomes, determinism
    cases = 0
    for asc_sign in range(1, 13):
        for lord_house in range(1, 13):
            chart = _aa_chart(provenance, asc_sign, lord_house)
            for number, house in AA_HOUSE.items():
                applied = interpretation.apply_sourced_from(chart, sourced, rules[number], 1)
                cases += 1
                if [record.fired for record in applied.records] != [lord_house == house] * 2:
                    fail(f"Gate AA: RUL-{number} on Lagna sign {asc_sign}, 10th lord in house {lord_house}, disagrees "
                         f"with the closed form")
    preserved[f"{cases} applications agree with the closed form, fired and not fired alike"] = True
    real = interpretation.SyntheticChart(interpretation.ChartOrigin.from_snapshot(kernel), DataClass.SYNTHETIC)
    for number in AA_HOUSE:
        applied = interpretation.apply_sourced(real, rules[number], 1)
        if any(record.fired for record in applied.records) or len(applied.records) != 2 or not all(
                "the rule did not fire" in "\n".join(render(record, real)) for record in applied.records):
            fail(f"Gate AA: RUL-{number}'s non-fire outcome on a kernel chart is not kept and stated")
        again = interpretation.apply_sourced(real, rules[number], 1)
        if [interpretation.canonical(record) for record in applied.records] != [
                interpretation.canonical(record) for record in again.records] or \
                render_application(applied, real) != render_application(again, real):
            fail(f"Gate AA: RUL-{number}'s application is not byte-identical when repeated")
    preserved["on a kernel chart where no rule fires, every non-fire record is kept, stated and reproducible"] = True

    # ---- refusals
    chart = _aa_chart(provenance, 1, 1)
    record = interpretation.apply_sourced(chart, rules[5], 1).records[1]
    refuses("a sourced rule through the synthetic entry point", lambda: interpretation.apply_rule(chart, rules[5], 1),
            "not published by the evidence-pinned registry")
    refuses("a synthetic rule through the sourced entry point", lambda: interpretation.apply_sourced(
        chart, RuleId.from_number(1), 1), "not published by the sourced publication")
    item = sourced.lookup(rules[5], 1, "sharma-1999")
    other_variant = sourced.lookup(rules[5], 1, "jha-1982")
    partial = rule_registry.RuleRegistry((item,), interpretation.ACTIVATED_SOURCED_SNAPSHOT, sourced.sources())
    refuses("a registry holding one unchanged activated variant of a rule version, not both",
            lambda: interpretation.apply_sourced_from(chart, partial, rules[5], 1), "carries every activated variant")
    rewritten = _aa_forged(item, sourced.sources(), statement="A rewritten reading of verse 109.")
    rewritten_registry = rule_registry.RuleRegistry((other_variant, rewritten), interpretation.ACTIVATED_SOURCED_SNAPSHOT,
                                                    sourced.sources())
    refuses("a rewritten record under the activated publication", lambda: interpretation.apply_sourced_from(
        chart, rewritten_registry, rules[5], 1), "not one of the twelve records")
    republished = _aa_forged(item, sourced.sources(), version=2)
    republished_registry = rule_registry.RuleRegistry((republished,), interpretation.ACTIVATED_SOURCED_SNAPSHOT,
                                                      sourced.sources())
    refuses("a republished version", lambda: interpretation.apply_sourced_from(chart, republished_registry, rules[5], 2),
            "not one of the twelve records")
    other_snapshot = rule_registry.RuleRegistry(tuple(entry for entry in sourced.rules() if entry.rule == rules[5]),
                                                "0" * 64, sourced.sources())
    refuses("the activated records under another snapshot", lambda: interpretation.apply_sourced_from(
        chart, other_snapshot, rules[5], 1), "only from the publication ADR-0135 activates")
    tampered = _aa_forged(item, sourced.sources())
    object.__setattr__(tampered, "statement", "A statement changed after publication.")
    tampered_registry = rule_registry.RuleRegistry((other_variant, tampered), interpretation.ACTIVATED_SOURCED_SNAPSHOT,
                                                   sourced.sources())
    refuses("an activated record whose content was changed after publication", lambda: interpretation.apply_sourced_from(
        chart, tampered_registry, rules[5], 1), "does not match its content hash")
    unactivated = interpretation._record(rewritten, rewritten_registry, chart)
    real_sourced = rule_registry.sourced

    def verified_against_a_republication():
        rule_registry.sourced = lambda: rewritten_registry
        try:
            return render(unactivated, chart)
        finally:
            rule_registry.sourced = real_sourced

    refuses("a record of an unactivated republication, verified against that republication",
            verified_against_a_republication, "not one of the twelve records")
    synthetic = pinned.lookup(RuleId.from_number(1), 1, "base")
    synthetic_registry = rule_registry.RuleRegistry((synthetic,), interpretation.ACTIVATED_SOURCED_SNAPSHOT)
    refuses("a synthetic rule under the activated publication", lambda: interpretation.apply_sourced_from(
        chart, synthetic_registry, RuleId.from_number(1), 1), "not one of the twelve records")
    refuses("a chart not declared synthetic", lambda: interpretation.apply_sourced(
        interpretation.SyntheticChart(chart.origin, "real"), rules[5], 1), "only a chart declared synthetic")
    refuses("a sourced rule's evidence rule version", lambda: sourced.rule_version(rules[5], 1, "sharma-1999"),
            "is a genuine rule")
    refuses("a sourced rule's projected natal evidence", lambda: natal.expected_item(
        EntityId.from_number(1), ChartReference(1, "natal"), _z_chart("natal", Z_FIRING),
        RuleReference(rule=rules[5], version=1, variant="sharma-1999")), "not a published synthetic rule")
    claimed = _y_rehashed(record, claims=(("transcription_fidelity", "independently_checked"),) + record.claims[1:])
    refuses("a sourced record claiming independent verification", lambda: render(claimed, chart),
            "does not match the published rule")
    refuses("a sourced record verified against another chart", lambda: render(record, _aa_chart(provenance, 1, 2)),
            "not produced from this chart")
    renamed = _y_rehashed(record, variant="mishra")
    refuses("a sourced record naming an unpublished variant", lambda: render(renamed, chart), "does not publish")
    repinned = _y_rehashed(record, registry_snapshot_sha256=pinned.snapshot_sha256)
    refuses("a sourced record claiming the evidence-pinned registry", lambda: render(repinned, chart),
            "does not publish")
    applied = interpretation.apply_sourced(chart, rules[5], 1)
    missing = dataclasses.replace(applied, records=applied.records[:1])
    refuses("a sourced application missing a variant", lambda: render_application(missing, chart),
            "every published variant")

    # ---- controls: each refusing check, weakened alone
    weakened("a rewritten record is applied without require_activated_record", interpretation,
             "require_activated_record", lambda entry: None, lambda: bool(interpretation.apply_sourced_from(
                 chart, rewritten_registry, rules[5], 1).records))
    weakened("an application missing an activated variant is returned without require_complete_activation",
             interpretation, "require_complete_activation", lambda rule, version, entries: None,
             lambda: len(interpretation.apply_sourced_from(chart, partial, rules[5], 1).records) == 1)
    weakened("a record changed after publication is applied without require_content", interpretation,
             "require_content", lambda entry: None, lambda: bool(interpretation.apply_sourced_from(
                 chart, tampered_registry, rules[5], 1).records))
    weakened("an unactivated republication's record renders without sourced admission", interpretation,
             "admit_sourced", lambda entry, registry: None, lambda: bool(verified_against_a_republication()))
    weakened("another snapshot's records are applied without require_activated_snapshot", interpretation,
             "require_activated_snapshot", lambda registry: None, lambda: bool(interpretation.apply_sourced_from(
                 chart, other_snapshot, rules[5], 1).records))
    weakened("a claim of independent verification renders without the published-rule match", interpretation,
             "check_published", lambda entry: sourced.lookup(rules[5], 1, "sharma-1999"),
             lambda: "transcription fidelity independently checked" in "\n".join(render(claimed, chart)))
    weakened("a sourced application missing a variant renders without check_coverage", interpretation,
             "check_coverage", lambda entry: None, lambda: bool(render_application(missing, chart)))
    return {"classification": "negative_control", "refusals_verified": len(refused),
            "legitimate_reads_preserved": len(preserved), "controls_rejected": len(controls),
            "refused": sorted(refused), "preserved": sorted(preserved), "controls": sorted(controls)}


# --------------------------------------------------------------- Gate AB: the attested BPHS records in evidence, WP-I4 (ADR-0136)

#: Synthetic birth inputs (UTC, 13.0827 N, 80.2707 E), one for each (Lagna sign, house of the 10th lord), each found with
#: the Lagna and the 10th lord at least 2 degrees from a sign edge. The gate checks the kernel's recomputation of each.
AB_BIRTHS = {
    (1, 1): "1998-05-04T00:20:00", (1, 2): "2000-06-25T20:20:00", (1, 3): "2002-08-20T16:20:00",
    (1, 4): "2004-09-29T14:20:00", (1, 5): "2007-08-03T18:20:00", (1, 6): "2009-09-27T14:20:00",
    (1, 7): "2011-12-04T10:20:00", (1, 8): "2014-11-21T10:20:00", (1, 9): "1990-01-01T08:20:00",
    (1, 10): "1991-01-02T08:20:00", (1, 11): "1993-03-25T02:20:00", (1, 12): "1996-03-06T04:20:00",
    (2, 1): "2000-06-25T22:20:00", (2, 2): "2002-08-11T20:20:00", (2, 3): "2004-09-29T16:20:00",
    (2, 4): "2007-08-03T20:20:00", (2, 5): "2009-09-27T16:20:00", (2, 6): "2011-12-04T12:20:00",
    (2, 7): "2014-11-21T12:20:00", (2, 8): "1990-01-01T10:20:00", (2, 9): "1991-01-02T10:20:00",
    (2, 10): "1993-03-25T04:20:00", (2, 11): "1996-03-06T06:20:00", (2, 12): "1998-05-04T02:20:00",
    (3, 1): "1990-01-01T12:20:00", (3, 2): "1990-07-30T22:20:00", (3, 3): "1991-08-24T20:20:00",
    (3, 4): "1992-09-23T18:20:00", (3, 5): "1993-10-24T16:20:00", (3, 6): "1994-11-21T14:20:00",
    (3, 7): "1995-12-16T12:20:00", (3, 8): "1997-01-06T12:20:00", (3, 9): "1998-01-19T10:20:00",
    (3, 10): "1998-06-12T02:20:00", (3, 11): "1999-06-07T02:20:00", (3, 12): "2000-06-13T02:20:00",
    (4, 1): "1991-05-23T04:20:00", (4, 2): "1991-07-10T02:20:00", (4, 3): "1991-08-27T22:20:00",
    (4, 4): "1991-10-11T20:20:00", (4, 5): "1990-01-01T14:20:00", (4, 6): "1990-01-25T12:20:00",
    (4, 7): "1990-03-08T10:20:00", (4, 8): "1990-04-16T08:20:00", (4, 9): "1990-05-28T04:20:00",
    (4, 10): "1990-07-09T02:20:00", (4, 11): "1990-08-23T22:20:00", (4, 12): "1991-03-27T08:20:00",
    (5, 1): "1990-09-04T00:20:00", (5, 2): "1990-09-28T22:20:00", (5, 3): "1990-10-22T20:20:00",
    (5, 4): "1990-11-15T20:20:00", (5, 5): "1990-02-03T14:20:00", (5, 6): "1990-01-01T16:20:00",
    (5, 7): "1990-04-04T10:20:00", (5, 8): "1990-05-01T08:20:00", (5, 9): "1990-05-28T06:20:00",
    (5, 10): "1990-06-24T04:20:00", (5, 11): "1990-07-18T04:20:00", (5, 12): "1990-08-11T02:20:00",
    (6, 1): "1990-10-04T00:20:00", (6, 2): "1990-10-22T22:20:00", (6, 3): "1990-11-09T22:20:00",
    (6, 4): "1990-01-07T18:20:00", (6, 5): "1990-02-09T16:20:00", (6, 6): "1990-03-02T14:20:00",
    (6, 7): "1990-03-23T12:20:00", (6, 8): "1990-04-04T12:20:00", (6, 9): "1990-06-09T08:20:00",
    (6, 10): "1990-06-27T06:20:00", (6, 11): "1990-07-12T06:20:00", (6, 12): "1990-07-27T04:20:00",
    (7, 1): "1990-02-15T18:20:00", (7, 2): "1990-01-22T18:20:00", (7, 3): "1990-02-21T16:20:00",
    (7, 4): "1990-04-19T14:20:00", (7, 5): "1990-01-01T20:20:00", (7, 6): "1990-01-04T20:20:00",
    (7, 7): "1990-03-29T14:20:00", (7, 8): "1990-01-07T20:20:00", (7, 9): "1990-01-10T20:20:00",
    (7, 10): "1990-02-09T18:20:00", (7, 11): "1990-01-13T20:20:00", (7, 12): "1990-01-16T20:20:00",
    (8, 1): "1990-11-21T02:20:00", (8, 2): "1990-01-01T22:20:00", (8, 3): "1990-01-16T22:20:00",
    (8, 4): "1990-02-15T20:20:00", (8, 5): "1990-03-17T18:20:00", (8, 6): "1990-04-16T16:20:00",
    (8, 7): "1990-05-19T14:20:00", (8, 8): "1990-06-18T12:20:00", (8, 9): "1990-07-21T10:20:00",
    (8, 10): "1990-08-20T08:20:00", (8, 11): "1990-09-19T06:20:00", (8, 12): "1990-10-22T04:20:00",
    (9, 1): "1990-01-07T00:20:00", (9, 2): "1990-01-01T00:20:00", (9, 3): "1990-03-02T20:20:00",
    (9, 4): "1990-03-17T20:20:00", (9, 5): "1990-04-04T18:20:00", (9, 6): "1990-06-09T14:20:00",
    (9, 7): "1990-06-30T12:20:00", (9, 8): "1990-07-12T12:20:00", (9, 9): "1990-07-30T10:20:00",
    (9, 10): "1990-10-04T06:20:00", (9, 11): "1990-10-22T06:20:00", (9, 12): "1990-11-09T04:20:00",
    (10, 1): "1990-01-01T02:20:00", (10, 2): "1990-04-04T20:20:00", (10, 3): "1990-05-01T18:20:00",
    (10, 4): "1990-05-31T16:20:00", (10, 5): "1990-06-21T16:20:00", (10, 6): "1990-07-18T14:20:00",
    (10, 7): "1990-08-11T12:20:00", (10, 8): "1990-09-04T10:20:00", (10, 9): "1990-10-01T08:20:00",
    (10, 10): "1990-10-22T08:20:00", (10, 11): "1990-11-15T06:20:00", (10, 12): "1990-02-03T00:20:00",
    (11, 1): "1990-04-16T22:20:00", (11, 2): "1990-05-28T18:20:00", (11, 3): "1990-07-06T16:20:00",
    (11, 4): "1990-08-29T12:20:00", (11, 5): "1991-03-30T22:20:00", (11, 6): "1991-05-29T18:20:00",
    (11, 7): "1991-07-10T16:20:00", (11, 8): "1991-08-30T12:20:00", (11, 9): "1991-10-11T10:20:00",
    (11, 10): "1990-01-01T04:20:00", (11, 11): "1990-01-28T02:20:00", (11, 12): "1990-03-08T00:20:00",
    (12, 1): "1998-06-12T20:20:00", (12, 2): "1999-06-07T20:20:00", (12, 3): "2000-06-13T20:20:00",
    (12, 4): "1990-01-01T06:20:00", (12, 5): "1990-07-30T16:20:00", (12, 6): "1991-08-24T14:20:00",
    (12, 7): "1992-09-23T12:20:00", (12, 8): "1993-10-24T10:20:00", (12, 9): "1994-11-24T08:20:00",
    (12, 10): "1995-12-25T06:20:00", (12, 11): "1997-01-06T06:20:00", (12, 12): "1998-01-22T04:20:00",
}
#: What each attestation records the owner reviewed (ADR-0136 s9.1).
AB_ASPECTS = ("statement", "locator", "condition", "domain", "polarity", "machine_reading", "edition_differences")
#: The claim states ADR-0136 P2 approves for version 2.
AB_CLAIMS = (("transcription_fidelity", "independently_checked"), ("source_attribution", "independently_checked"),
             ("applicability_conditions", "not_assessed"), ("measured_performance", None))


def ab_adr_text(root: Path = ROOT) -> str:
    log = (root / "docs" / "DECISION_LOG.md").read_text(encoding="utf-8")
    start = log.index("## ADR-0136 - ")
    return log[start:log.index("\n## ADR", start + 10)]


def _ab_rehashed_record(record: dict, **changes) -> dict:
    changed = {**{name: value for name, value in record.items() if name != "content_hash"}, **changes}
    return {**changed, "content_hash": hashlib.sha256(rule_registry.canonical(changed)).hexdigest()}


def _ab_load(mutate):
    """The verified publication, loaded by rule_registry.verified() itself from a copy of the registry data whose
    verified snapshot `mutate` has changed, re-pinned so only the change is tested."""

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        directory = Path(folder) / "data"
        shutil.copytree(rule_registry.DATA_DIR, directory)
        path = directory / author_rule_registry.VERIFIED_SNAPSHOT_NAME
        data = json.loads(path.read_bytes())
        data["rules"] = mutate(data["rules"])
        raw = author_rule_registry.pretty(data)
        path.write_bytes(raw)
        (directory / rule_registry.VERIFIED_MANIFEST_NAME).write_bytes(
            author_rule_registry.manifest(raw, author_rule_registry.VERIFIED_SNAPSHOT_NAME))
        saved = (rule_registry.DATA_DIR, rule_registry.VERIFIED_PINNED_SNAPSHOT_SHA256, list(rule_registry._VERIFIED))
        rule_registry.DATA_DIR = directory
        rule_registry.VERIFIED_PINNED_SNAPSHOT_SHA256 = hashlib.sha256(raw).hexdigest()
        rule_registry._VERIFIED.clear()
        try:
            return rule_registry.verified()
        finally:
            rule_registry.DATA_DIR, rule_registry.VERIFIED_PINNED_SNAPSHOT_SHA256 = saved[0], saved[1]
            rule_registry._VERIFIED[:] = saved[2]


def _ab_project_all(folder: str):
    """A natal store with the 144 synthetic entity charts. Every admitted record is applied to each chart's kernel
    recomputation; a fired record is projected and stored, and an unfired one must be refused. Returns the store, the
    owners and, for each (Lagna sign, house, RUL, variant), the stored item's identifier or None."""

    store = natal.natal_store(Path(folder) / "evidence.sqlite")
    published = rule_registry.verified()
    for item in published.rules():
        if item.version == 2:
            store.register_rule(published.rule_version(item.rule, 2, item.variant))
    owners, outcome = {}, {}
    at = ChartReference(1, "natal")
    for key, when in sorted(AB_BIRTHS.items()):
        owner = store.entities.persist(_z_person(_z_chart("natal", when)))
        owners[key] = owner
        candidate = natal.entity_chart(store, owner, at)
        chart = natal.kernel_chart(candidate)
        facts = chart.chart()
        if (facts.ascendant_sign, facts.lordship(10).lord_house) != key:
            fail(f"Gate AB: the kernel recomputes {when} to {(facts.ascendant_sign, facts.lordship(10).lord_house)}, "
                 f"not {key}")
        for number in AA_HOUSE:
            for record in interpretation.apply_verified(chart, RuleId.from_number(number), 2).records:
                index = (*key, number, record.variant)
                if record.fired:
                    outcome[index] = natal.project(store, record, chart, owner, at)
                    continue
                try:
                    natal.expected_item(owner, at, candidate, RuleReference(rule=RuleId.from_number(number), version=2,
                                                                            variant=record.variant))
                except natal.ProjectionError as exc:
                    if "does not fire" not in str(exc):
                        fail(f"Gate AB: an unfired record {index} was refused for another reason: {exc}")
                    outcome[index] = None
                else:
                    fail(f"Gate AB: an unfired record {index} gave natal evidence")
    return store, owners, outcome


def _ab_plant(store, evidence_id: EvidenceId, item, rule: RuleVersion) -> EvidenceId:
    """Write an item, and the graph its own records justify, past persist(), as a forger with database access would."""

    candidate = natal.entity_chart(store, item.entity, ChartReference(1, "natal"))
    store._db.execute("INSERT INTO evidence_items (evidence_id, entity_id, recomputes, payload) VALUES (?, ?, NULL, ?)",
                      (evidence_id.value, item.entity.value, json.dumps(evidence_store_module.item_to_record(
                          evidence_id, item), sort_keys=True, separators=(",", ":"))))
    graph = provenance_graph.record_graph(evidence_id, item, candidate, None, rule, {})
    for node in graph.nodes:
        store._db.execute("INSERT OR IGNORE INTO graph_nodes (node_key, kind, payload) VALUES (?, ?, ?)",
                          provenance_graph.node_to_row(node))
    for edge in graph.edges:
        store._db.execute("INSERT OR IGNORE INTO graph_edges (source_key, kind, target_key, position) VALUES (?, ?, ?, ?)",
                          (edge.source.key, edge.kind.value, edge.target.key, edge.position))
    return evidence_id


def _ab_rows(store) -> tuple:
    return tuple(store._db.execute(query).fetchall() for query in (
        "SELECT evidence_id, payload FROM evidence_items ORDER BY evidence_id",
        "SELECT node_key, kind, payload FROM graph_nodes ORDER BY node_key",
        "SELECT source_key, kind, target_key, position FROM graph_edges ORDER BY source_key, kind, target_key"))


def gate_ab_verified_rule_evidence():
    """WP-I4: the twelve version-2 records of RUL 5 to 10, independently checked by the owner's human-review attestation,
    enter untimed natal evidence on synthetic charts only, with their history, variants, lineage and explanations kept,
    and nothing else genuine admitted. Each refusing check, weakened alone, admits what it refuses (ADR-0136 E1 to E12)."""

    refused, controls, preserved = {}, {}, {}
    Refusal = (StoreError, EvidenceModelError, natal.ProjectionError, interpretation.ApplicationError,
               rule_registry.RegistryError, ValueError)

    def refuses(label, action, reason):
        try:
            action()
        except Refusal as exc:
            if reason not in str(exc):
                fail(f"Gate AB: {label} was refused for another reason: {exc}")
            refused[label] = True
            return
        fail(f"Gate AB: not refused: {label}")

    def weakened(label, owner, name, replacement, action):
        # A class's own entry, so a staticmethod is restored as one.
        original = owner.__dict__[name] if isinstance(owner, type) and name in owner.__dict__ else getattr(owner, name)
        setattr(owner, name, replacement)
        try:
            outcome = action()
        except Refusal as exc:
            fail(f"Gate AB control {label!r} still refused, so the weakened check is not the one that refuses: {exc}")
        finally:
            setattr(owner, name, original)
        if not outcome:
            fail(f"Gate AB control {label!r} did not admit the violation")
        controls[label] = True

    sourced, published, pinned = rule_registry.sourced(), rule_registry.verified(), rule_registry.pinned()
    sources = published.sources()
    rules = {number: RuleId.from_number(number) for number in AA_HOUSE}
    pin = rule_registry.VERIFIED_PINNED_SNAPSHOT_SHA256
    unchanged = ("version", "certification", "declared_strength")

    # ---- legitimate: history and claim states (E1, E2)
    if rule_registry.SOURCED_PINNED_SNAPSHOT_SHA256 != interpretation.ACTIVATED_SOURCED_SNAPSHOT or \
            interpretation.ADMITTED_VERIFIED_SNAPSHOT != pin:
        fail("Gate AB: the citation-only pin or the verified pin is not the one ADR-0135 and ADR-0136 name")
    if tuple(item for item in published.rules() if item.version == 1) != sourced.rules() or \
            any(published.versions(rule) != (1, 2) for rule in rules.values()):
        fail("Gate AB: the verified publication does not keep the twelve citation-only records at version 1, exactly")
    second = [item for item in published.rules() if item.version == 2]
    if len(second) != 12 or {(item.rule.number, 2, item.variant, item.content_hash) for item in second} != \
            rule_registry.EVIDENCE_ADMITTED_RECORDS:
        fail("Gate AB: the version-2 records are not exactly the twelve ADR-0136 admits")
    for item in second:
        reviewed = published.lookup(item.rule, 1, item.variant)
        if {name: value for name, value in rule_registry.content_record(item).items() if name not in unchanged} != \
                {name: value for name, value in rule_registry.content_record(reviewed).items() if name not in unchanged} \
                or interpretation.claims_of(item) != AB_CLAIMS:
            fail(f"Gate AB: {item.rule} v2 {item.variant} differs from its version 1 in more than its claim states")
    preserved["version 1 is the citation-only publication byte for byte; version 2 differs only in claim states and "
              "declared strength"] = True

    # ---- legitimate: the attestations (E3)
    confirmations = json.loads((rule_registry.DATA_DIR / rule_registry.ATTESTATIONS_NAME).read_bytes())["confirmations"]
    adr = ab_adr_text()
    if [entry["id"] for entry in confirmations] != ["s2-exchange", "P1", "P2", "P3"] or any(
            entry["text"] not in adr or hashlib.sha256(entry["text"].encode("utf-8")).hexdigest() != entry["sha256"]
            for entry in confirmations):
        fail("Gate AB: the owner's confirmations are not the four recorded verbatim in ADR-0136, each with its SHA-256")
    hashes = tuple(entry["sha256"] for entry in confirmations)
    witness = {source.id: source.witness_sha256 for source in sources}
    attested = {(entry.rule, entry.version, entry.variant): entry for entry in published.attestations()}
    if set(attested) != {(item.rule, 2, item.variant) for item in second} or published.verifications():
        fail("Gate AB: the version-2 records, and nothing else, are not each attested once")
    for item in second:
        entry = attested[(item.rule, 2, item.variant)]
        rule_registry.require_unassisted(entry.ai_assistance)
        if (entry.verifier, entry.method, entry.ai_assistance, entry.reviewed, entry.reviewed_record, entry.source,
                entry.witness_sha256, entry.locator, entry.decision, entry.confirmations) != (
                "Project Owner", "human_review_attestation", "none", AB_ASPECTS,
                published.lookup(item.rule, 1, item.variant).content_hash, item.citation.source,
                witness[item.citation.source], item.citation.locator, "ADR-0136", hashes):
            fail(f"Gate AB: {item.rule} v2 {item.variant}'s attestation is not bound as ADR-0136 s9.1 requires")
    preserved["each version-2 record has one attestation, bound to the reviewed version 1, its source, witness and "
              "locator, and the owner's four confirmations"] = True

    # ---- legitimate: admission (E4)
    for item in second:
        spec = published.rule_version(item.rule, 2, item.variant).spec
        evidence_module.require_structural_reference(spec)
        if (spec.synthetic_reference, spec.provenance.schema_version, spec.knowledge_snapshot_hash, spec.content_hash,
                spec.data_class) != (False, "ace-rule-snapshot-v2", pin, item.content_hash, DataClass.SYNTHETIC):
            fail(f"Gate AB: {item.rule} v2 {item.variant}'s rule version is not the genuine, verified-pin form")
    for item in pinned.rules():
        spec = pinned.rule_version(item.rule, item.version, item.variant).spec
        if (spec.synthetic_reference, spec.provenance.schema_version, spec.knowledge_snapshot_hash) != (
                True, rule_registry.SNAPSHOT_SCHEMA, pinned.snapshot_sha256):
            fail(f"Gate AB: the synthetic rule version {item.rule} v{item.version} is not unchanged")
    if rule_registry.for_evidence(RuleId.from_number(1), 1, "base") is not pinned or \
            rule_registry.for_evidence(rules[5], 1, "sharma-1999") is not pinned or \
            rule_registry.for_evidence(rules[5], 2, "sharma-1999") is not published:
        fail("Gate AB: evidence does not resolve synthetic rules from the pinned registry and RUL 5 to 10 from the verified one")
    preserved["the twelve version-2 records, and every synthetic rule unchanged, are the rule versions evidence can name"] = True

    at = ChartReference(1, "natal")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder, \
            tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as again:
        store, owners, outcome = _ab_project_all(folder)

        # ---- legitimate: projection over every combination (E5)
        if len(outcome) != 1728 or any((evidence_id is not None) != (house == AA_HOUSE[number])
                                       for (_asc, house, number, _variant), evidence_id in outcome.items()):
            fail("Gate AB: projection does not store an item exactly when the rule fires, over the 1,728 checks")
        preserved["1728 checks: an untimed item is stored exactly when the rule fires, and refused when it does not"] = True

        # ---- legitimate: lineage, provenance and isolation (E6, E11)
        stored = sorted((key, evidence_id) for key, evidence_id in outcome.items() if evidence_id is not None)
        for (asc, house, number, variant), evidence_id in stored:
            item = store.load(evidence_id)
            lord = natal.kernel_chart(natal.entity_chart(store, owners[(asc, house)], at)).chart().lordship(10)
            fact = (f"house_lord_in_house (house {house}, lord_of 10): house_sign {lord.sign}, lord {lord.lord}, "
                    f"lord_house {lord.lord_house}")
            if [entry.fact for entry in item.lineage.inputs] != [fact] or item.rule != RuleReference(
                    rule=rules[number], version=2, variant=variant) or item.polarity.value != AA_POLARITY[number] or \
                    type(item.timing) is not UntimedNatal or item.data_class is not DataClass.SYNTHETIC or \
                    item.historical_performance is not None or item.measured_reliability is not None or any(
                    item.confidence.__getattribute__(name) is not None for name in evidence_module.CONFIDENCE_COMPONENTS):
                fail(f"Gate AB: the stored item for {(asc, house, number, variant)} is not its chart's certified evidence")
            if store.reproduce(evidence_id) != provenance_graph.recorded_fields(item):
                fail(f"Gate AB: {evidence_id}'s recorded graph does not reproduce it")
            nodes = [node.fields() for node in store.item_graph(evidence_id).nodes
                     if node.kind is provenance_graph.NodeKind.RULE]
            record = published.lookup(rules[number], 2, variant)
            if len(nodes) != 1 or (nodes[0]["knowledge_snapshot_hash"], nodes[0]["content_hash"]) != (
                    pin, record.content_hash) or (record.rule, 2, record.variant) not in attested:
                fail(f"Gate AB: {evidence_id}'s rule node does not resolve to its attested verified record")
        preserved["every stored item's facts are the kernel's, its graph reproduces, and its rule node resolves to the "
                  "attested record, its source and witness"] = True

        # ---- legitimate: variants and verse 109 (E7)
        for (asc, house, number, variant), evidence_id in stored:
            other = "jha-1982" if variant == "sharma-1999" else "sharma-1999"
            if outcome[(asc, house, number, other)] is None:
                fail(f"Gate AB: only one variant of RUL-{number} was stored on {(asc, house)}")
        for asc in range(1, 13):
            positive, negative = outcome[(asc, 1, 5, "sharma-1999")], outcome[(asc, 1, 6, "sharma-1999")]
            pair, readings = store.classify(positive, negative), store.classify(
                positive, outcome[(asc, 1, 5, "jha-1982")])
            if pair.conflicting or pair.dependency is DependencyClass.INDEPENDENT or readings.conflicting or \
                    readings.dependency is DependencyClass.INDEPENDENT:
                fail(f"Gate AB: verse 109's items on Lagna sign {asc} conflict or are independent")
        preserved["both variants are stored whenever a rule fires; verse 109's two effects are both kept, neither "
                  "conflicting nor independent"] = True

        # ---- legitimate: determinism (E8)
        second_store, _owners, outcome_again = _ab_project_all(again)
        if outcome_again != outcome or _ab_rows(second_store) != _ab_rows(store):
            fail("Gate AB: a second, independent run does not give byte-identical rows and graphs")
        second_store.close()

        # ---- legitimate: explanations (E9)
        render, render_application = interpretation_explanation.render, interpretation_explanation.render_application
        for number, house in AA_HOUSE.items():
            chart = natal.kernel_chart(natal.entity_chart(store, owners[(1, house)], at))
            applied = interpretation.apply_verified(chart, rules[number], 2)
            lines = render_application(applied, chart)
            if lines != render_application(interpretation.apply_verified(chart, rules[number], 2), chart) or not any(
                    "are separate source readings; each is stated as its source gives it, and none is preferred" in line
                    for line in lines):
                fail(f"Gate AB: RUL-{number}'s explanation is not deterministic or does not keep both readings")
            for record in applied.records:
                item = published.lookup(rules[number], 2, record.variant)
                source = [entry for entry in sources if entry.id == item.citation.source][0]
                text = "\n".join(render(record, chart))
                if not (f"Statement, from the verified sourced publication: {item.statement}" in text and
                        item.citation.locator in text and source.edition in text and source.witness_sha256 in text and
                        "Claims: transcription fidelity independently checked; source attribution independently checked; "
                        "applicability not assessed; measured performance none." in text and
                        f"Attestation: a human review attestation by Project Owner (ADR-0136) of version 1, content hash "
                        f"{attested[(item.rule, 2, item.variant)].reviewed_record}" in text and
                        "no transcription was made" in text and interpretation_explanation.VERIFIED_TEXT in text and
                        interpretation_explanation.NON_CLAIM_TEXT in text and
                        interpretation_explanation.SOURCED_TEXT not in text and not Z_DATE.search(text)):
                    fail(f"Gate AB: RUL-{number} v2 {record.variant}'s explanation is not its fixed, attested form")
        preserved["every version-2 explanation states its statement, citation, source, claims and attestation, from "
                  "fixed templates, deterministically"] = True
        preserved["two independent runs give byte-identical stored rows and graphs"] = True

        # ---- refusals: admission (E4)
        owner = owners[(1, 1)]
        candidate = natal.entity_chart(store, owner, at)
        chart = natal.kernel_chart(candidate)
        sharma, jha = published.lookup(rules[5], 2, "sharma-1999"), published.lookup(rules[5], 2, "jha-1982")
        refuses("a verified publication's version-1 record as a rule version in evidence",
                lambda: published.rule_version(rules[5], 1, "sharma-1999"), "is a genuine rule")
        refuses("a citation-only record as a rule version in evidence",
                lambda: sourced.rule_version(rules[5], 1, "sharma-1999"), "is a genuine rule")
        rewritten = _aa_forged(sharma, sources, statement="A rewritten statement of verse 109.")
        rewritten_registry = rule_registry.RuleRegistry((jha, rewritten), pin, sources)
        refuses("a rewritten version-2 record under the verified pin, as a rule version",
                lambda: rewritten_registry.rule_version(rules[5], 2, "sharma-1999"), "is a genuine rule")
        tampered = _aa_forged(sharma, sources)
        object.__setattr__(tampered, "statement", "A statement changed after publication.")
        tampered_registry = rule_registry.RuleRegistry((jha, tampered), pin, sources)
        refuses("a version-2 record changed after publication, as a rule version",
                lambda: tampered_registry.rule_version(rules[5], 2, "sharma-1999"), "not the verified publication's record")
        genuine_spec = published.rule_version(rules[5], 2, "sharma-1999").spec
        other_provenance = dataclasses.replace(genuine_spec.provenance, schema_version=rule_registry.SNAPSHOT_SCHEMA)
        refuses("a genuine rule version under another provenance", lambda: dataclasses.replace(
            genuine_spec, provenance=other_provenance), "synthetic structural references only")
        elsewhere = rule_registry.RuleRegistry((jha, sharma), "0" * 64, sources)
        refuses("an admitted record under another pin, as a rule version",
                lambda: elsewhere.rule_version(rules[5], 2, "sharma-1999"), "is a genuine rule")
        marked = RuleVersion(rule=rules[5], version=2, spec=dataclasses.replace(genuine_spec, synthetic_reference=True))
        refuses("a version-2 rule version registered as synthetic", lambda: store.register_rule(marked),
                "the synthetic marking differs")

        # ---- refusals: history (E1)
        records = json.loads((rule_registry.DATA_DIR / author_rule_registry.VERIFIED_SNAPSHOT_NAME).read_bytes())["rules"]
        first_sharma = [record for record in records if (record["rule"], record["version"], record["variant"]) ==
                        (5, 1, "sharma-1999")][0]
        third = _ab_rehashed_record(first_sharma, version=3)
        refuses("a third version in the verified publication", lambda: _ab_load(lambda rules_: rules_ + [third]),
                "versions 1 and 2 only")
        edited = _ab_rehashed_record(first_sharma, statement="An edited version 1.")
        refuses("an edited version-1 record in the verified publication", lambda: _ab_load(
            lambda rules_: [edited if record == first_sharma else record for record in rules_]),
            "the version 1 that was reviewed")
        refuses("a missing version-1 record in the verified publication", lambda: _ab_load(
            lambda rules_: [record for record in rules_ if record != first_sharma]), "the version 1 that was reviewed")
        extra = _ab_rehashed_record(first_sharma, variant="mishra", known_variants=["jha-1982", "mishra", "sharma-1999"])
        refuses("an extra version-1 record in the verified publication", lambda: _ab_load(
            lambda rules_: rules_ + [extra]), "version-1 records are not the citation-only publication's")
        second_sharma = [record for record in records if (record["rule"], record["version"], record["variant"]) ==
                         (5, 2, "sharma-1999")][0]
        stronger = _ab_rehashed_record(second_sharma, declared_strength="a stronger declared strength")
        refuses("a version 2 with another declared strength", lambda: _ab_load(
            lambda rules_: [stronger if record == second_sharma else record for record in rules_]),
            "not exactly the twelve ADR-0136 admits")

        # ---- refusals: claim states and the attestation (E2, E3)
        everything, attestations = published.rules(), published.attestations()
        mine = attested[(rules[5], 2, "sharma-1999")]

        def check(rules_=everything, verifications=(), attestations_=attestations):
            return rule_registry._require_verified(rules_, verifications, attestations_, sources)

        def replacing(old, new):
            return tuple(new if item is old else item for item in everything)

        refuses("a version 2 with its statement changed", lambda: check(replacing(sharma, rewritten)),
                "differs from the reviewed version 1")
        applicable = _aa_forged(sharma, sources, certification={
            "transcription_fidelity": "independently_checked", "source_attribution": "independently_checked",
            "applicability_conditions": "independently_checked", "measured_performance": None})
        refuses("a version 2 with applicability marked checked", lambda: check(replacing(sharma, applicable)),
                "its applicability is not assessed")
        refuses("a version 2 with a measured performance", lambda: _aa_forged(sharma, sources, certification={
            "transcription_fidelity": "independently_checked", "source_attribution": "independently_checked",
            "applicability_conditions": "not_assessed", "measured_performance": 0.5}), "measured performance is absent")
        refuses("a version 2 marked independently checked with neither an attestation nor a verification",
                lambda: check(attestations_=()), "marked independently checked with no independent verification")
        other = attested[(rules[6], 2, "sharma-1999")]
        refuses("an attestation naming another record's version 1", lambda: check(attestations_=tuple(
            dataclasses.replace(entry, reviewed_record=other.reviewed_record) if entry is mine else entry
            for entry in attestations)), "the version 1 that was reviewed")
        refuses("an attestation with another locator", lambda: check(attestations_=tuple(
            dataclasses.replace(entry, locator="chapter 26, verse 110, page 325") if entry is mine else entry
            for entry in attestations)), "source, witness or locator")
        refuses("an attestation with another witness", lambda: check(attestations_=tuple(
            dataclasses.replace(entry, witness_sha256="0" * 64) if entry is mine else entry for entry in attestations)),
            "source, witness or locator")
        refuses("an attestation of an unpublished variant", lambda: check(attestations_=attestations + (
            dataclasses.replace(mine, variant="mishra"),)), "names one published genuine rule, once")
        refuses("a record attested twice", lambda: check(attestations_=attestations + (mine,)),
                "names one published genuine rule, once")
        verification = rule_registry.Verification(rule=rules[5], version=2, variant="sharma-1999", verifier="x",
                                                  transcription_sha256=rule_registry.statement_digest(sharma.statement),
                                                  reviewed=rule_registry.VERIFIED_ASPECTS)
        refuses("a record both verified and attested", lambda: check(verifications=(verification,)),
                "both verified and attested")
        mistyped = dataclasses.replace(verification, transcription_sha256="0" * 64)
        refuses("a verification whose transcription does not match, with no attestation", lambda: check(
            verifications=(mistyped,), attestations_=tuple(entry for entry in attestations if entry is not mine)),
            "the independent transcription does not match")
        refuses("an attestation made with AI assistance", lambda: dataclasses.replace(mine, ai_assistance="assisted"),
                "without AI assistance")
        source_file = (rule_registry.DATA_DIR / rule_registry.ATTESTATIONS_NAME).read_bytes()
        altered = source_file.replace(b'"yes correctly captured', b'"yes, correctly captured', 1)

        def altered_attestations():
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as place:
                path = Path(place) / rule_registry.ATTESTATIONS_NAME
                path.write_bytes(altered)
                return rule_registry.load_attestations(path, hashlib.sha256(altered).hexdigest())

        refuses("a confirmation whose text no longer matches its SHA-256", altered_attestations,
                "its SHA-256 is not that of its text")
        shortened = json.loads(source_file)
        shortened["attestations"][0]["confirmations"] = shortened["attestations"][0]["confirmations"][:1]
        shortened_raw = author_rule_registry.pretty(shortened)

        def shortened_attestations():
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as place:
                path = Path(place) / rule_registry.ATTESTATIONS_NAME
                path.write_bytes(shortened_raw)
                return rule_registry.load_attestations(path, hashlib.sha256(shortened_raw).hexdigest())

        refuses("an attestation that does not name every confirmation", shortened_attestations,
                "names every one of the owner's recorded confirmations")

        # ---- refusals: application (E4, E5)
        refuses("a version-1 record through the verified entry point", lambda: interpretation.apply_verified(
            chart, rules[5], 1), "not one of the twelve version-2 records")
        refuses("a rewritten version-2 record through the verified entry point", lambda: interpretation.apply_verified_from(
            chart, rewritten_registry, rules[5], 2), "not one of the twelve version-2 records")
        refuses("a version-2 record changed after publication, applied", lambda: interpretation.apply_verified_from(
            chart, tampered_registry, rules[5], 2), "does not match its content hash")
        other_snapshot = rule_registry.RuleRegistry((jha, sharma), "0" * 64, sources)
        refuses("the version-2 records under another snapshot", lambda: interpretation.apply_verified_from(
            chart, other_snapshot, rules[5], 2), "only from the publication ADR-0136 admits")
        partial = rule_registry.RuleRegistry((sharma,), pin, sources)
        refuses("a registry holding one admitted variant of a rule version", lambda: interpretation.apply_verified_from(
            chart, partial, rules[5], 2), "carries every admitted variant")
        refuses("a chart not declared synthetic", lambda: interpretation.apply_verified(
            interpretation.SyntheticChart(chart.origin, "real"), rules[5], 2), "only a chart declared synthetic")
        first_record = interpretation._record(published.lookup(rules[5], 1, "sharma-1999"), published, chart)
        refuses("a version-1 record of the verified publication, rendered", lambda: render(first_record, chart),
                "not one of the twelve version-2 records")
        record = interpretation.apply_verified(chart, rules[5], 2).records[1]
        claimed = _y_rehashed(record, claims=(("transcription_fidelity", "declared_by_author"),) + record.claims[1:])
        refuses("a verified record with rehashed claim states", lambda: render(claimed, chart),
                "does not match the published rule")

        # ---- refusals: projection and evidence integrity (E6, E10)
        refuses("a version-1 record's natal evidence", lambda: natal.expected_item(
            owner, at, candidate, RuleReference(rule=rules[5], version=1, variant="sharma-1999")),
            "not a published synthetic rule or an admitted verified rule")
        substitute = natal.kernel_chart(_z_chart("natal", AB_BIRTHS[(2, 1)]))
        substituted = interpretation.apply_verified(substitute, rules[5], 2).records[1]
        refuses("a verified record made on a substituted chart", lambda: natal.project(
            store, substituted, substitute, owner, at), "not the certified kernel's recomputation")
        projected = store.load(outcome[(1, 1, 5, "sharma-1999")])
        first = projected.lineage.inputs[0]
        moved = dataclasses.replace(projected, lineage=dataclasses.replace(projected.lineage, inputs=(
            dataclasses.replace(first, fact=first.fact.replace("lord_house 1", "lord_house 4")),)))
        refuses("a forged fact in a verified item", lambda: store.persist(moved), "not its chart's certified natal evidence")
        refuses("a verified item relabelled to a rule that does not fire on its chart", lambda: store.persist(
            dataclasses.replace(projected, rule=RuleReference(rule=rules[7], version=2, variant="sharma-1999"))),
            "not its chart's certified natal evidence")
        refuses("a version-1 item presented in place of version 2", lambda: store.persist(dataclasses.replace(
            projected, rule=RuleReference(rule=rules[5], version=1, variant="sharma-1999"))), "is not registered")
        window = TimingContext(kind=TimingKind.WINDOW, label="a synthetic window", start="2010-01-01", end="2011-01-01")
        refuses("a verified item with dated timing", lambda: dataclasses.replace(projected, timing=window),
                "cannot carry the verified natal projection's provenance")
        forged_store = natal.natal_store(Path(again) / "forged.sqlite")
        forged_store.entities.persist(_z_person(_z_chart("natal", AB_BIRTHS[(1, 1)])))
        changed_row = evidence_store_module.rule_to_record(published.rule_version(rules[5], 2, "sharma-1999"))
        changed_row["rule_version"]["provenance"]["method"] = "a changed attestation"
        forged_store._db.execute("INSERT INTO registered_rule_versions (rule_id, version, variant, payload) VALUES "
                                 "(?, ?, ?, ?)", (rules[5].value, 2, "sharma-1999",
                                                  json.dumps(changed_row, sort_keys=True, separators=(",", ":"))))
        refuses("a registered version-2 row whose provenance was changed", lambda: forged_store.persist(projected),
                "differs from the pinned registry's publication")
        forged_store.close()

        # ---- refusals: genuine-rule evidence is untimed and kernel-verified, under the verified pin (E10; CEO H1, H2)
        disguised = dataclasses.replace(projected, timing=window, provenance=PROVENANCE)
        refuses("a dated item naming a version-2 rule, persisted under another provenance",
                lambda: store.persist(disguised), "untimed natal evidence only")
        registered = store.rule_version(projected.rule)
        planted = _ab_plant(store, EvidenceId.from_number(store.issued_count(EVD_FAMILY) + 50), disguised, registered)
        refuses("a planted dated row naming a version-2 rule, read", lambda: store.load(planted),
                "untimed natal evidence only")
        repinned = dataclasses.replace(registered, spec=dataclasses.replace(registered.spec, knowledge_snapshot_hash="0" * 64))
        repinned_store = natal.natal_store(Path(again) / "repinned.sqlite")
        repinned_store.entities.persist(_z_person(_z_chart("natal", AB_BIRTHS[(1, 1)])))
        repinned_store._db.execute("INSERT INTO registered_rule_versions (rule_id, version, variant, payload) VALUES "
                                   "(?, ?, ?, ?)", (rules[5].value, 2, "sharma-1999", json.dumps(
                                       evidence_store_module.rule_to_record(repinned), sort_keys=True,
                                       separators=(",", ":"))))
        repinned_id = _ab_plant(repinned_store, EvidenceId.from_number(60), projected, repinned)
        refuses("a version-2 row registered under another pin, read", lambda: repinned_store.load(repinned_id),
                "read only under the verified publication's pin")

        # ---- controls: each refusing check, weakened alone
        weakened("a version-1 record is a rule version without the admitted list", rule_registry,
                 "EVIDENCE_ADMITTED_RECORDS", rule_registry.EVIDENCE_ADMITTED_RECORDS | {
                     (5, 1, "sharma-1999", published.lookup(rules[5], 1, "sharma-1999").content_hash)},
                 lambda: published.rule_version(rules[5], 1, "sharma-1999").spec.synthetic_reference is False)
        weakened("a record changed after publication is a rule version without require_verified_record", rule_registry,
                 "require_verified_record", lambda item: None,
                 lambda: bool(tampered_registry.rule_version(rules[5], 2, "sharma-1999")))
        weakened("a genuine rule version under another provenance without require_structural_reference",
                 evidence_module, "require_structural_reference", lambda spec: None,
                 lambda: bool(dataclasses.replace(genuine_spec, provenance=other_provenance)))
        weakened("a third version loads without require_verified_history", rule_registry, "require_verified_history",
                 lambda publication, citation_only: None,
                 lambda: _ab_load(lambda rules_: rules_ + [third]).versions(rules[5]) == (1, 2, 3))
        weakened("a changed version 2 is accepted without require_attested", rule_registry, "require_attested",
                 lambda item, entry, genuine, sources_: None, lambda: check(replacing(sharma, rewritten)) is None)
        weakened("a record attested twice is accepted without require_single_check", rule_registry,
                 "require_single_check", lambda identity, genuine, checked, attested_: None,
                 lambda: check(attestations_=attestations + (mine,)) is None)
        weakened("an AI-assisted attestation is built without require_unassisted", rule_registry, "require_unassisted",
                 lambda value: None, lambda: bool(dataclasses.replace(mine, ai_assistance="assisted")))
        weakened("an altered confirmation loads without require_confirmation", rule_registry, "require_confirmation",
                 lambda entry: None, lambda: bool(altered_attestations()))
        weakened("a rewritten version 2 is applied without require_admitted_record", interpretation,
                 "require_admitted_record", lambda item: None,
                 lambda: bool(interpretation.apply_verified_from(chart, rewritten_registry, rules[5], 2).records))
        weakened("another snapshot's records are applied without require_admitted_snapshot", interpretation,
                 "require_admitted_snapshot", lambda registry: None,
                 lambda: bool(interpretation.apply_verified_from(chart, other_snapshot, rules[5], 2).records))
        weakened("an application missing an admitted variant is returned without require_complete_admission",
                 interpretation, "require_complete_admission", lambda rule, version, items: None,
                 lambda: len(interpretation.apply_verified_from(chart, partial, rules[5], 2).records) == 1)
        weakened("a changed version 2 is applied without require_content", interpretation, "require_content",
                 lambda item: None,
                 lambda: bool(interpretation.apply_verified_from(chart, tampered_registry, rules[5], 2).records))
        weakened("a dated genuine-rule item persists without _require_genuine_untimed", EvidenceStore,
                 "_require_genuine_untimed", staticmethod(lambda item: None),
                 lambda: store.load(store.persist(disguised)).timing == window)
        weakened("a version-2 row under another pin is read without _require_verified_pin", EvidenceStore,
                 "_require_verified_pin", staticmethod(lambda item, rule: None),
                 lambda: repinned_store.load(repinned_id) == projected)
        repinned_store.close()
        store.close()
    return {"classification": "negative_control", "refusals_verified": len(refused),
            "legitimate_reads_preserved": len(preserved), "controls_rejected": len(controls),
            "refused": sorted(refused), "preserved": sorted(preserved), "controls": sorted(controls)}


# --------------------------------------------------------------- Gate AC: the explanation boundary over verified evidence, WP-I5 (ADR-0137)

def _ac_world(folder: str):
    """A natal store with one synthetic-rule item (RUL-1 v1) and one item for each of the twelve verified version-2
    records, each on a synthetic entity chart the kernel recomputes."""

    store = natal.natal_store(Path(folder) / "evidence.sqlite")
    pinned, published = rule_registry.pinned(), rule_registry.verified()
    one = RuleId.from_number(1)
    store.register_rule(pinned.rule_version(one, 1, "base"))
    for item in published.rules():
        if item.version == 2:
            store.register_rule(published.rule_version(item.rule, 2, item.variant))
    at = ChartReference(1, "natal")
    owner = store.entities.persist(_z_person(_z_chart("natal", Z_FIRING)))
    chart = natal.kernel_chart(natal.entity_chart(store, owner, at))
    synthetic = natal.project(store, interpretation.apply_rule(chart, one, 1).records[0], chart, owner, at)
    verified = {}
    for number, house in AA_HOUSE.items():
        owner = store.entities.persist(_z_person(_z_chart("natal", AB_BIRTHS[(1, house)])))
        chart = natal.kernel_chart(natal.entity_chart(store, owner, at))
        for record in interpretation.apply_verified(chart, RuleId.from_number(number), 2).records:
            verified[(number, record.variant)] = natal.project(store, record, chart, owner, at)
    return store, synthetic, verified


def gate_ac_explanation_boundary_verified():
    """WP-I5: the explanation boundary states every rule exactly as the publication bound to its checked evidence gives
    it, for synthetic and verified rules alike, with citations and claim states, in separated layers, and refuses a
    caller's substituted content. Each refusing check, weakened alone, admits what it refuses (ADR-0137 B1 to B8)."""

    refused, controls, preserved = {}, {}, {}
    Refusal = (explanation_boundary.BoundaryError, StoreError, rule_registry.RegistryError)

    def refuses(label, action, reason):
        try:
            action()
        except Refusal as exc:
            if reason not in str(exc):
                fail(f"Gate AC: {label} was refused for another reason: {exc}")
            refused[label] = True
            return
        fail(f"Gate AC: not refused: {label}")

    def weakened(label, owner, name, replacement, action):
        original = getattr(owner, name)
        setattr(owner, name, replacement)
        try:
            outcome = action()
        except Refusal as exc:
            fail(f"Gate AC control {label!r} still refused, so the weakened check is not the one that refuses: {exc}")
        finally:
            setattr(owner, name, original)
        if not outcome:
            fail(f"Gate AC control {label!r} did not admit the violation")
        controls[label] = True

    pinned, published = rule_registry.pinned(), rule_registry.verified()
    sources = {source.id: source for source in published.sources()}
    attested = {(entry.rule, entry.version, entry.variant): entry for entry in published.attestations()}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        store, synthetic, verified = _ac_world(folder)

        # ---- legitimate: the twelve verified variants, from their own publication (B1, B3)
        for (number, variant), evidence_id in sorted(verified.items()):
            record = published.lookup(RuleId.from_number(number), 2, variant)
            source, entry = sources[record.citation.source], attested[(record.rule, 2, variant)]
            identity = f"{record.rule} v2 ({variant})"
            segments = [{"kind": kind, "evidence": evidence_id.value}
                        for kind in ("rule_statement", "rule_citation", "claim_states", "polarity", "timing")]
            candidate = _candidate((evidence_id,), segments)
            expected = (
                f"{identity}: {record.statement}",
                f"{identity} is cited to {record.citation.source}, {record.citation.locator} ({source.work}, "
                f"{source.edition}; witness SHA-256 {source.witness_sha256}).",
                f"{identity} claims: transcription fidelity independently checked; source attribution independently "
                f"checked; applicability not assessed; measured performance none. Independently checked by a human review "
                f"attestation by {entry.verifier} ({entry.decision}), with no transcription.")
            lines = explanation_boundary.render(candidate, store)
            if lines[:3] != expected or explanation_boundary.render(candidate, store, published) != lines:
                fail(f"Gate AC: RUL-{number} v2 {variant} does not render exactly from the verified publication")
        preserved["each of the twelve verified variants renders its statement, citation with edition and witness, and "
                  "claim states with the attestation, exactly from the verified publication"] = True

        # ---- legitimate: synthetic rules, unchanged (B1, B8)
        item = store.load(synthetic)
        fixture = pinned.lookup(item.rule.rule, item.rule.version, item.rule.variant)
        reference = f"{item.rule.rule} v{item.rule.version} ({item.rule.variant})"
        plain = _candidate((synthetic,), [{"kind": "rule_statement", "evidence": synthetic.value},
                                          {"kind": "rule_citation", "evidence": synthetic.value}])
        if explanation_boundary.render(plain, store, pinned) != (
                f"{reference}: {fixture.statement}",
                f"{reference} is cited to {fixture.citation.source}, {fixture.citation.locator}.") or \
                explanation_boundary.render(plain, store) != explanation_boundary.render(plain, store, pinned):
            fail("Gate AC: a synthetic rule's statement or citation is not rendered exactly as before")
        claims = explanation_boundary.render(_candidate((synthetic,), [{"kind": "claim_states", "evidence": synthetic.value}]), store)
        if not claims[0].endswith("It is a synthetic fixture rule with no interpretive meaning."):
            fail("Gate AC: a synthetic rule's claim states do not say it carries no interpretive meaning")
        preserved["a synthetic rule renders exactly as before, with or without the pinned registry supplied"] = True

        # ---- legitimate: mixed explanations (B6)
        first = verified[(5, "sharma-1999")]
        mixed = _candidate((synthetic, first), [
            {"kind": "rule_statement", "evidence": synthetic.value}, {"kind": "rule_statement", "evidence": first.value},
            {"kind": "claim_states", "evidence": first.value}])
        lines = explanation_boundary.render(mixed, store)
        if lines[0] != f"{reference}: {fixture.statement}" or \
                lines[1] != f"{RuleId.from_number(5)} v2 (sharma-1999): {published.lookup(RuleId.from_number(5), 2, 'sharma-1999').statement}":
            fail("Gate AC: a mixed explanation does not render each item from its own publication")
        preserved["one explanation over synthetic and verified items renders each from its own publication"] = True

        # ---- legitimate: separation and determinism (B5, B7)
        every = _candidate((first,), [
            {"kind": "rule_statement", "evidence": first.value}, {"kind": "rule_citation", "evidence": first.value},
            {"kind": "claim_states", "evidence": first.value}, {"kind": "polarity", "evidence": first.value},
            {"kind": "chart_fact", "evidence": first.value, "field": "planets"},
            {"kind": "calculated_input", "evidence": first.value, "index": 0}, {"kind": "timing", "evidence": first.value},
            {"kind": "uncertainty", "evidence": first.value, "field": "historical_performance"}, {"kind": "no_answer"}])
        layered = explanation_boundary.render_layers(every, store)
        if set(explanation_boundary.LAYER_OF) != set(explanation_boundary.SegmentKind) or [layer for layer, _line in layered] != [
                "interpretation", "interpretation", "interpretation", "interpretation", "fact", "fact", "fact",
                "limitation", "limitation", "limitation"] or layered[-1] != ("limitation", explanation_boundary.NON_PREDICTION_TEXT) \
                or tuple(line for _layer, line in layered[:-1]) != explanation_boundary.render(every, store) or \
                any(Z_DATE.search(line) for _layer, line in layered):
            fail("Gate AC: the layered output does not give each sentence its one fixed layer, ending without prediction")
        preserved["every sentence carries one fixed layer, fact, interpretation or limitation, and the output ends "
                  "with the non-prediction sentence"] = True
        if explanation_boundary.render_layers(every, store) != layered or explanation_boundary.render(mixed, store) != lines:
            fail("Gate AC: the boundary does not render byte-identically twice")
        preserved["the same candidate renders byte-identically twice"] = True

        # ---- legitimate: the limitation is true of dated and supplied-value evidence too (CEO finding F1)
        window = TimingContext(kind=TimingKind.WINDOW, label="a synthetic window", start="2010-01-01", end="2011-01-01")
        supplied = Supplied(value="0.4 as supplied", provenance=PROVENANCE)
        dated = store.persist(dataclasses.replace(
            item, timing=window, provenance=PROVENANCE, confidence=dataclasses.replace(
                item.confidence, rule_confidence=supplied),
            historical_performance=Performance(value="0.6 as supplied", sample_size=12, provenance=PROVENANCE)))
        recorded = _candidate((dated, first), [
            {"kind": "timing", "evidence": dated.value},
            {"kind": "uncertainty", "evidence": dated.value, "field": "rule_confidence"},
            {"kind": "uncertainty", "evidence": dated.value, "field": "historical_performance"},
            {"kind": "rule_statement", "evidence": dated.value}, {"kind": "rule_statement", "evidence": first.value},
            {"kind": "claim_states", "evidence": first.value}])
        stated = explanation_boundary.render_layers(recorded, store)
        if [layer for layer, _line in stated] != ["fact", "limitation", "limitation", "interpretation", "interpretation",
                                                  "interpretation", "limitation"] or \
                "2010-01-01 to 2011-01-01" not in stated[0][1] or "0.4 as supplied" not in stated[1][1] or \
                "0.6 as supplied over 12 cases" not in stated[2][1] or \
                stated[-1] != ("limitation", explanation_boundary.NON_PREDICTION_TEXT) or any(
                denial in explanation_boundary.NON_PREDICTION_TEXT for denial in (
                    "no event, timing window or confidence is stated", "no timing", "no confidence")):
            fail("Gate AC: a dated, supplied-value and verified explanation is not layered with a true limitation")
        preserved["a dated synthetic item with supplied confidence and performance, with a verified item, renders in "
                  "its layers under a limitation true of both"] = True

        # ---- legitimate: render_segment() renders a synthetic rule exactly as before (legacy output)
        statement_segment = explanation_boundary.Segment(kind=explanation_boundary.SegmentKind.RULE_STATEMENT,
                                                         evidence=synthetic)
        if explanation_boundary.render_segment(statement_segment, item, pinned) != f"{reference}: {fixture.statement}":
            fail("Gate AC: render_segment() does not render a synthetic rule's statement exactly as before")
        preserved["render_segment() renders a synthetic rule's statement exactly as before"] = True

        # ---- refusals
        statement_only = _candidate((first,), [{"kind": "rule_statement", "evidence": first.value}])
        refuses("a genuine rule's statement without its claim states", lambda: explanation_boundary.render(statement_only, store),
                "shown only with a claim_states segment")
        sharma = published.lookup(RuleId.from_number(5), 2, "sharma-1999")
        substituted = _aa_forged(sharma, published.sources(), statement="A substituted statement.")
        forged = rule_registry.RuleRegistry((substituted,), published.snapshot_sha256, published.sources())
        disclosed = _candidate((first,), [{"kind": "rule_statement", "evidence": first.value},
                                          {"kind": "claim_states", "evidence": first.value}])
        refuses("a supplied registry with substituted content for a verified rule",
                lambda: explanation_boundary.render(disclosed, store, forged), "publishes other content")
        claims_only = _candidate((first,), [{"kind": "claim_states", "evidence": first.value}])
        refuses("claim states admitted with a substituted registry", lambda: explanation_boundary.admit(
            explanation_boundary.parse(claims_only), store, forged), "publishes other content")
        forged_fixture = _forged_rule(fixture, statement="A substituted fixture statement.")
        fixture_registry = rule_registry.RuleRegistry((forged_fixture,), pinned.snapshot_sha256)
        refuses("a supplied registry with substituted content for a synthetic rule",
                lambda: explanation_boundary.render(plain, store, fixture_registry), "publishes other content")
        refuses("the evidence-pinned registry supplied for a verified item",
                lambda: explanation_boundary.render(disclosed, store, pinned), "is not registered")
        refuses("the verified publication supplied for a synthetic item",
                lambda: explanation_boundary.render(plain, store, published), "is not registered")
        refuses("a claim_states segment carrying text", lambda: explanation_boundary.render(_candidate((first,), [
            {"kind": "claim_states", "evidence": first.value, "text": "independently proven"}]), store), "carries exactly")
        verified_item = store.load(first)
        refuses("a genuine rule's statement through render_segment()", lambda: explanation_boundary.render_segment(
            explanation_boundary.Segment(kind=explanation_boundary.SegmentKind.RULE_STATEMENT, evidence=first),
            verified_item, None), "rendered only through render()")
        refuses("a genuine rule's claim states through render_segment()", lambda: explanation_boundary.render_segment(
            explanation_boundary.Segment(kind=explanation_boundary.SegmentKind.CLAIM_STATES, evidence=first),
            verified_item, None), "rendered only through render()")
        refuses("claim states of an item outside the scope", lambda: explanation_boundary.render(_candidate((synthetic,), [
            {"kind": "claim_states", "evidence": first.value}]), store), "not in the explanation's scope")
        complete = dict(explanation_boundary.LAYER_OF)
        explanation_boundary.LAYER_OF = {kind: layer for kind, layer in complete.items() if kind is not explanation_boundary.SegmentKind.CHART_FACT}
        try:
            refuses("a segment kind with no output layer", lambda: explanation_boundary.render_layers(every, store),
                    "has no output layer")

            # ---- controls: each refusing check, weakened alone
            weakened("a kind with no layer renders without layer_of", explanation_boundary, "layer_of",
                     lambda kind: explanation_boundary.Layer.FACT, lambda: bool(explanation_boundary.render_layers(every, store)))
        finally:
            explanation_boundary.LAYER_OF = complete
        weakened("a genuine statement renders outside render() without require_admitted_path", explanation_boundary,
                 "require_admitted_path", lambda segment, entry: None,
                 lambda: sharma.statement in explanation_boundary.render_segment(explanation_boundary.Segment(
                     kind=explanation_boundary.SegmentKind.RULE_STATEMENT, evidence=first), verified_item, None))
        weakened("a genuine statement renders without its claims without require_claims_disclosed", explanation_boundary,
                 "require_claims_disclosed", lambda explanation, items: None,
                 lambda: bool(explanation_boundary.render(statement_only, store)))
        weakened("a substituted registry is accepted without require_unsubstituted", explanation_boundary, "require_unsubstituted",
                 lambda mine, theirs: None, lambda: explanation_boundary.render(disclosed, store, forged) == explanation_boundary.render(
                     disclosed, store))
        weakened("a caller's substituted content reaches the output when resolution trusts the caller", explanation_boundary,
                 "_authoritative", lambda entry: forged.lookup(entry.rule.rule, entry.rule.version, entry.rule.variant),
                 lambda: "A substituted statement." in explanation_boundary.render(disclosed, store, forged)[0])
        store.close()
    return {"classification": "negative_control", "refusals_verified": len(refused),
            "legitimate_reads_preserved": len(preserved), "controls_rejected": len(controls),
            "refused": sorted(refused), "preserved": sorted(preserved), "controls": sorted(controls)}


# --------------------------------------------------------------- Gate AD: KP as the second analytical system, WP-K1 stage S1 (ADR-0139)

import engine.evidence.evidence_store as evidence_store_kp  # noqa: E402
from engine.kp import significators as kp_significators  # noqa: E402
from engine.kp.chart import kp_chart as kp_kernel  # noqa: E402
from engine.kp_interpretation import application as kp_application  # noqa: E402
from engine.kp_interpretation import conditions as kp_conditions  # noqa: E402
from engine.models.kp_chart import KpChart  # noqa: E402
from engine.projection import kp_natal  # noqa: E402

#: The KP interpretation and projection modules, and the Parashari ones, whose imports must never cross (ADR-0139 K7).
AD_KP_MODULES = ("engine/kp_interpretation/__init__.py", "engine/kp_interpretation/conditions.py",
                 "engine/kp_interpretation/application.py", "engine/projection/kp_natal.py")
AD_PARASHARI_PREFIXES = ("engine.parashari", "engine.interpretation", "engine.projection.natal")
AD_KP_PREFIXES = ("engine.kp_interpretation", "engine.projection.kp_natal")


def ad_imports(relative: str, root: Path = ROOT) -> set:
    tree = ast.parse((root / relative).read_text(encoding="utf-8"))
    return {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module} | \
        {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}


def ad_crossings(root: Path = ROOT) -> list:
    """Every import that crosses between the KP path and the Parashari path, in either direction (ADR-0139 K7)."""

    crossings = [(module, name) for module in AD_KP_MODULES for name in ad_imports(module, root)
                 if name.startswith(AD_PARASHARI_PREFIXES)]
    parashari = sorted(str(path.relative_to(root).as_posix()) for folder in ("engine/parashari", "engine/interpretation")
                       for path in (root / folder).glob("*.py")) + ["engine/projection/natal.py"]
    crossings += [(module, name) for module in parashari for name in ad_imports(module, root)
                  if name.startswith(AD_KP_PREFIXES)]
    return crossings


def _ad_origin(when: str) -> kp_application.KpOrigin:
    return kp_application.KpOrigin(local_datetime=when, timezone="UTC", latitude=13.0827, longitude=80.2707)


def _ad_independent(chart: KpChart) -> tuple:
    """K2's second recomputation: the 7th cusp's sub-lord's signification set, intersected with each group."""

    cusps = [cusp.longitude for cusp in chart.cusps]
    sub_lord = kp_significators.full_name(chart.cusps[6].chain.sub_lord)
    signified = kp_significators.signification_set(sub_lord, chart, cusps)
    return (bool(signified & kp_significators.PROMISE_HOUSES), bool(signified & kp_significators.DENY_HOUSES),
            sub_lord, tuple(sorted(signified)))


def gate_ad_kp_second_system():
    """WP-K1 stage S1: the two synthetic KP fixtures, evaluated by KP_SIGNIFICATOR_V1 on KP-kernel charts recomputed from
    their recorded origins, applied, projected into untimed KP evidence and explained, isolated from the Parashari path
    in both directions. Each refusing check, weakened alone, admits what it refuses (ADR-0139 s9.4)."""

    refused, controls, preserved = {}, {}, {}
    Refusal = (kp_application.KpApplicationError, kp_conditions.KpConditionError, kp_natal.KpProjectionError,
               StoreError, EvidenceModelError, rule_registry.RegistryError, interpretation_conditions.ConditionError,
               ValueError)

    def refuses(label, action, reason):
        try:
            action()
        except Refusal as exc:
            if reason not in str(exc):
                fail(f"Gate AD: {label} was refused for another reason: {exc}")
            refused[label] = True
            return
        fail(f"Gate AD: not refused: {label}")

    def weakened(label, owner, name, replacement, action, handed_to=None):
        """Weaken one check. The violation is then admitted, or, with `handed_to` (ADR-0152 F11, the Gates Y/Z
        semantics), refused only by that named later check, so the weakened check is still shown to refuse first."""

        original = owner.__dict__[name] if isinstance(owner, type) and name in owner.__dict__ else getattr(owner, name)
        setattr(owner, name, replacement)
        try:
            outcome = action()
        except Refusal as exc:
            if handed_to is None or handed_to not in str(exc):
                fail(f"Gate AD control {label!r} still refused, so the weakened check is not the one that refuses: {exc}")
            outcome = True
        else:
            if handed_to is not None:
                fail(f"Gate AD control {label!r}: expected the later check {handed_to!r} to refuse, but nothing did")
        finally:
            setattr(owner, name, original)
        if not outcome:
            fail(f"Gate AD control {label!r} did not admit the violation")
        controls[label] = True

    fixtures, pinned = rule_registry.kp_fixtures(), rule_registry.pinned()
    promise, denial = RuleId.from_number(11), RuleId.from_number(12)
    at = ChartReference(1, "natal")

    # ---- legitimate: the fixtures and the allocation (KD7; K11)
    if [(item.rule, item.polarity.value, dict(item.condition.parameters)["houses"]) for item in fixtures.rules()] != [
            (promise, "positive", (2, 7, 11)), (denial, "negative", (1, 6, 10, 12))] or \
            rule_registry.PINNED_SNAPSHOT_SHA256 != pinned.snapshot_sha256:
        fail("Gate AD: the KP fixture publication is not the two governed 7th-cusp fixtures, or the pinned snapshot moved")
    issued = rule_registry.read_history(rule_registry.DATA_DIR / rule_registry.HISTORY_NAME)
    first, later = adr0132_prefix(issued)
    if len(first) != ADR0132_ALLOCATIONS or sorted(item.rule.number for item in fixtures.rules()) != [11, 12] or \
            later_allocation_failures(later, fixtures, rule_registry.kp_sourced()):
        fail("Gate AD: the allocation history is not ADR-0132's ten followed by the two KP fixtures")
    preserved["the two KP fixtures are RUL 11 and 12, allocated after ADR-0132's ten, in their own publication"] = True

    # ---- legitimate: the battery (K1 to K4): 144 synthetic birth inputs, each chart computed by the KP kernel
    census, examples = {}, {}
    for key, when in sorted(AB_BIRTHS.items()):
        chart = kp_application.KpSyntheticChart(_ad_origin(when), DataClass.SYNTHETIC)
        facts = chart.chart()
        kp_conditions.require_kp_chart(facts)
        judgment = kp_significators.judge_marriage(facts)
        holds_promise, holds_denial, sub_lord, signified = _ad_independent(facts)
        expected = {(True, False): "PROMISED", (False, True): "DENIED", (True, True): "MIXED",
                    (False, False): "UNDETERMINED"}[(holds_promise, holds_denial)]
        if judgment.verdict != expected or judgment.sub_lord != sub_lord or tuple(judgment.signification_set) != signified:
            fail(f"Gate AD: judge_marriage and the independent recomputation disagree on {when}")
        fired = []
        for rule, holds in ((promise, holds_promise), (denial, holds_denial)):
            applied = kp_application.apply_kp_rule(chart, rule, 1)
            record = applied.records[0]
            evaluation = record.evaluations[0]
            if record.fired is not holds or dict(evaluation.facts) != {
                    "sub_lord": judgment.sub_lord, "signification_set": tuple(judgment.signification_set),
                    "verdict": judgment.verdict, "retrograde": judgment.retrograde_qualifier} or \
                    kp_application.verify(record, chart) != fixtures.lookup(rule, 1, "base"):
                fail(f"Gate AD: {rule} on {when} is not the certified answer, with its facts and retrograde qualifier")
            fired.append(record.fired)
        census[judgment.verdict] = census[judgment.verdict] + 1 if judgment.verdict in census else 1
        if judgment.verdict not in examples:
            examples[judgment.verdict] = when
    if sorted(census) != ["DENIED", "MIXED", "PROMISED", "UNDETERMINED"]:
        fail(f"Gate AD: the battery does not exhibit every verdict ({census}); none is manufactured")
    preserved["144 KP-kernel charts: every answer equals judge_marriage and the independent intersection, with the "
              "retrograde qualifier, and every verdict is exhibited"] = True
    preserved["promise fires alone on PROMISED, denial alone on DENIED, both on MIXED, neither on UNDETERMINED"] = True

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder, \
            tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as again:

        def projected_world(place):
            store = EvidenceStore(Path(place) / "evidence.sqlite", natal_verifier=natal.verify_natal_item,
                                  kp_verifier=kp_natal.verify_kp_item)
            for item in fixtures.rules():
                store.register_rule(fixtures.rule_version(item.rule, 1, item.variant))
            store.register_rule(pinned.rule_version(RuleId.from_number(1), 1, "base"))
            owners, stored = {}, {}
            for verdict in ("PROMISED", "DENIED", "MIXED", "UNDETERMINED"):
                owner = store.entities.persist(_z_person(_z_chart("natal", examples[verdict])))
                owners[verdict] = owner
                chart = kp_natal.kernel_chart(kp_natal.entity_chart(store, owner, at))
                for rule in (promise, denial):
                    record = kp_application.apply_kp_rule(chart, rule, 1).records[0]
                    if record.fired:
                        stored[(verdict, rule.number)] = kp_natal.project_kp(store, record, chart, owner, at)
            # One entity with an item from each system: the Parashari fixture fires on Z_FIRING, and so does the KP promise.
            both = store.entities.persist(_z_person(_z_chart("natal", Z_FIRING)))
            kp_chart_both = kp_natal.kernel_chart(kp_natal.entity_chart(store, both, at))
            parashari_both = natal.kernel_chart(natal.entity_chart(store, both, at))
            cross = (kp_natal.project_kp(store, kp_application.apply_kp_rule(kp_chart_both, promise, 1).records[0],
                                         kp_chart_both, both, at),
                     natal.project(store, interpretation.apply_rule(parashari_both, RuleId.from_number(1), 1).records[0],
                                   parashari_both, both, at))
            return store, owners, stored, cross

        store, owners, stored, cross = projected_world(folder)

        # ---- legitimate: KP evidence (K6)
        if sorted(stored) != [("DENIED", 12), ("MIXED", 11), ("MIXED", 12), ("PROMISED", 11)]:
            fail(f"Gate AD: the projected items are not exactly the fired records: {sorted(stored)}")
        for (verdict, number), evidence_id in sorted(stored.items()):
            item = store.load(evidence_id)
            candidate = kp_natal.entity_chart(store, owners[verdict], at)
            if item != kp_natal.expected_kp_item(owners[verdict], at, candidate, item.rule) or \
                    item.producing_system is not ProducingSystem.KP or \
                    item.timing != UntimedNatal(basis=UntimedBasis.KP_CUSP_SIGNIFICATION) or \
                    item.data_class is not DataClass.SYNTHETIC or \
                    store.reproduce(evidence_id) != provenance_graph.recorded_fields(item):
                fail(f"Gate AD: the KP item for {verdict}, RUL {number}, is not its chart's verified KP evidence")
        holder = kp_natal.kp_store(Path(folder) / "evidence.sqlite")
        if holder.kp_verifier is not kp_natal.verify_kp_item or holder.load(stored[("PROMISED", 11)]) != store.load(
                stored[("PROMISED", 11)]):
            fail("Gate AD: kp_store() does not hold the governed KP verifier and read the same verified item")
        holder.close()
        preserved["every fired KP record projects to an untimed KP item that loads verified and reproduces"] = True

        # ---- legitimate: relationships (K10)
        mixed = store.classify(stored[("MIXED", 11)], stored[("MIXED", 12)])
        if mixed.conflicting or mixed.dependency is DependencyClass.INDEPENDENT:
            fail("Gate AD: MIXED's two indications are netted as a conflict or called independent")
        parashari_chart = natal.kernel_chart(natal.entity_chart(store, owners["MIXED"], at))
        preserved["MIXED keeps both indications, neither conflicting with nor independent of the other"] = True

        # ---- legitimate: explanation (K8) and determinism (K9)
        promised = stored[("PROMISED", 11)]
        fixture = fixtures.lookup(promise, 1, "base")
        lines = explanation_boundary.render(_candidate((promised,), [
            {"kind": "rule_statement", "evidence": promised.value}, {"kind": "claim_states", "evidence": promised.value},
            {"kind": "timing", "evidence": promised.value}]), store)
        if lines != (f"{promise} v1 (base): {fixture.statement}",
                     f"{promise} v1 (base) claims: transcription fidelity not assessed; source attribution not assessed; "
                     f"applicability not assessed; measured performance none. It is a synthetic fixture rule with no "
                     f"interpretive meaning.",
                     f"{promised.value} {explanation_boundary.KP_UNTIMED_TEXT}"):
            fail(f"Gate AD: a KP item does not render from its own publication: {lines}")
        preserved["a KP item renders its statement, claim states and KP untimed sentence from its publication"] = True
        second, _owners, second_stored, second_cross = projected_world(again)
        if second_stored != stored or second_cross != cross or _ab_rows(second) != _ab_rows(store):
            fail("Gate AD: a second, independent run does not give byte-identical KP rows and graphs")
        second.close()
        preserved["two independent runs give byte-identical KP rows and graphs"] = True

        # ---- legitimate: isolation (K7)
        if ad_crossings():
            fail(f"Gate AD: an import crosses between the KP and the Parashari path: {ad_crossings()}")
        preserved["no import crosses between the KP path and the Parashari path, in either direction"] = True

        # ---- refusals: the KP evaluator, its scope and its input (K1, K2, K7)
        kp_facts = kp_application.KpSyntheticChart(_ad_origin(examples["MIXED"]), DataClass.SYNTHETIC).chart()
        promise_condition = fixtures.lookup(promise, 1, "base").condition
        refuses("a Parashari chart given to the KP evaluator", lambda: kp_conditions.evaluate(
            promise_condition, parashari_chart.chart()), "answered only from a KpChart")
        refuses("a KP chart given to the Parashari evaluator", lambda: interpretation_conditions.evaluate(
            pinned.lookup(RuleId.from_number(1), 1, "base").condition, kp_facts), "evaluated only from a certified")
        other_profile = dataclasses.replace(kp_facts, provenance=dataclasses.replace(
            kp_facts.provenance, profile_name=PARASHARI_LAHIRI.name))
        refuses("a KP chart under another profile", lambda: kp_conditions.evaluate(promise_condition, other_profile),
                "is computed under")
        tenth = pinned.lookup(RuleId.from_number(2), 1, "base").condition
        refuses("the tenth cusp's sub-lord", lambda: kp_conditions.evaluate(tenth, kp_facts),
                "only for the 7th cusp and one of its two certified groups")
        partial = rule_registry.Condition(kind="cusp_sublord_signifies", parameters=(("cusp", 7), ("houses", (2, 7))))
        refuses("a part of the promise group", lambda: kp_conditions.evaluate(partial, kp_facts),
                "only for the 7th cusp and one of its two certified groups")
        refuses("a Parashari rule through the KP entry point", lambda: kp_application.apply_kp_rule(
            kp_application.KpSyntheticChart(_ad_origin(examples["MIXED"]), DataClass.SYNTHETIC), RuleId.from_number(1),
            1), "not published by the KP fixture publication")
        mixed_chart = kp_application.KpSyntheticChart(_ad_origin(examples["MIXED"]), DataClass.SYNTHETIC)
        elsewhere = rule_registry.RuleRegistry(fixtures.rules(), "0" * 64)
        refuses("the KP fixtures under another pin", lambda: kp_application.apply_kp_from(mixed_chart, elsewhere, promise,
                                                                                         1), "only from the KP fixture")
        base = fixtures.lookup(promise, 1, "base")
        content = {**rule_registry.content_record(base), "synthetic": False}
        genuine = dataclasses.replace(base, synthetic=False,
                                      content_hash=hashlib.sha256(rule_registry.canonical(content)).hexdigest())
        genuine_registry = rule_registry.RuleRegistry((genuine,), rule_registry.KP_FIXTURE_PINNED_SNAPSHOT_SHA256)
        refuses("a genuine rule under the KP fixture pin", lambda: kp_application.apply_kp_from(
            mixed_chart, genuine_registry, promise, 1), "is not exactly a record of the KP fixture publication")
        parashari_registry = rule_registry.RuleRegistry((pinned.lookup(RuleId.from_number(1), 1, "base"),),
                                                        rule_registry.KP_FIXTURE_PINNED_SNAPSHOT_SHA256)
        refuses("a Parashari rule under the KP fixture pin", lambda: kp_application.apply_kp_from(
            mixed_chart, parashari_registry, RuleId.from_number(1), 1), "not published by the KP fixture publication")

        # CEO HOLD H1 on PR #75: a caller-supplied registry under the right label, with a substituted rule rehashed to
        # match itself, or with a variant set other than the authoritative publication's.
        def rehashed(item, **changes):
            changed = dataclasses.replace(item)
            for name, value in changes.items():
                object.__setattr__(changed, name, value)
            return dataclasses.replace(changed, content_hash=hashlib.sha256(rule_registry.canonical(
                rule_registry.content_record(changed))).hexdigest())

        substituted_rule = rehashed(base, polarity=fixtures.lookup(denial, 1, "base").polarity)
        substituted_registry = rule_registry.RuleRegistry((substituted_rule, fixtures.lookup(denial, 1, "base")),
                                                          rule_registry.KP_FIXTURE_PINNED_SNAPSHOT_SHA256)
        if rule_registry.content_hash(substituted_rule) != substituted_rule.content_hash:
            fail("Gate AD: the substituted rule is not self-consistently rehashed, so H1 is not exercised")
        refuses("a substituted KP rule rehashed to match itself, under the KP fixture pin", lambda:
                kp_application.apply_kp_from(mixed_chart, substituted_registry, promise, 1),
                "is not exactly a record of the KP fixture publication")
        extra_registry = rule_registry.RuleRegistry((*fixtures.rules(), rehashed(base, variant="extra", known_variants=("base", "extra"))),
                                                    rule_registry.KP_FIXTURE_PINNED_SNAPSHOT_SHA256)
        refuses("a registry adding a variant to a KP fixture, under the KP fixture pin", lambda:
                kp_application.apply_kp_from(mixed_chart, extra_registry, promise, 1),
                "carries exactly the KP fixture publication's variants")
        copied = rule_registry.RuleRegistry(fixtures.rules(), rule_registry.KP_FIXTURE_PINNED_SNAPSHOT_SHA256)
        if kp_application.apply_kp_from(mixed_chart, copied, promise, 1) != kp_application.apply_kp_rule(
                mixed_chart, promise, 1):
            fail("Gate AD: an exact copy of the KP fixture publication is not applied as the publication itself")
        preserved["a registry holding exactly the KP fixture publication's records applies as the publication"] = True
        tampered = dataclasses.replace(base)
        object.__setattr__(tampered, "statement", "A statement changed after publication.")
        tampered_registry = rule_registry.RuleRegistry((tampered,), rule_registry.KP_FIXTURE_PINNED_SNAPSHOT_SHA256)
        refuses("a KP fixture changed after publication", lambda: kp_application.apply_kp_from(
            mixed_chart, tampered_registry, promise, 1), "does not match its content hash")
        refuses("a KP chart not declared synthetic", lambda: kp_application.KpSyntheticChart(
            _ad_origin(examples["MIXED"]), "real"), "only a chart declared synthetic")
        record = kp_application.apply_kp_rule(mixed_chart, promise, 1).records[0]
        other_chart = kp_application.KpSyntheticChart(_ad_origin(examples["PROMISED"]), DataClass.SYNTHETIC)
        refuses("a KP record verified against another chart", lambda: kp_application.verify(record, other_chart),
                "not produced from this chart")
        draft = dataclasses.replace(record, claims=(("transcription_fidelity", "independently_checked"),) +
                                    record.claims[1:], record_sha256="")
        rehashed = dataclasses.replace(draft, record_sha256=kp_application.record_hash(draft))
        refuses("a KP record with rehashed claim states", lambda: kp_application.verify(rehashed, mixed_chart),
                "does not match the published rule")

        # ---- refusals: KP evidence (K6)
        projected = store.load(stored[("PROMISED", 11)])
        plain = EvidenceStore(Path(folder) / "evidence.sqlite")
        refuses("an untimed KP item read by a store without the KP verifier", lambda: plain.load(stored[("PROMISED", 11)]),
                "holding the KP verifier")
        plain.close()
        refuses("a store given a permissive KP verifier", lambda: EvidenceStore(
            Path(folder) / "evidence.sqlite", kp_verifier=lambda item, candidate: None), "only the governed")
        moved = dataclasses.replace(projected, chart_context=dataclasses.replace(projected.chart_context, houses=(7,)))
        refuses("a forged KP fact persisted directly", lambda: store.persist(moved),
                "not its chart's certified KP evidence")
        refuses("a KP item relabelled to the rule that does not fire on its chart", lambda: store.persist(
            dataclasses.replace(projected, rule=RuleReference(rule=denial, version=1, variant="base"),
                                polarity=Polarity.NEGATIVE)), "not its chart's certified KP evidence")
        refuses("a KP item on the Parashari basis", lambda: dataclasses.replace(
            projected, timing=UntimedNatal(basis=UntimedBasis.NATAL_PLACEMENT)), "Jataka, Parashari item on the D1 chart")
        refuses("a Parashari item on the KP basis", lambda: dataclasses.replace(
            projected, producing_system=ProducingSystem.PARASHARI), "Jataka, KP item on the D1 chart")
        window = TimingContext(kind=TimingKind.WINDOW, label="a synthetic window", start="2010-01-01", end="2011-01-01")
        refuses("a KP item with dated timing", lambda: dataclasses.replace(projected, timing=window),
                "cannot carry the verified")
        # CEO HOLD H2 on PR #75: the same item made dated under substituted provenance constructs, but is refused by
        # the rule identity it names, on write and on a checked read of a row written past persist.
        dated_kp = dataclasses.replace(projected, timing=window, provenance=PROVENANCE)
        refuses("a dated KP-fixture item under substituted provenance, persisted", lambda: store.persist(dated_kp),
                "is a KP identity")
        dated_row = evidence_store_kp.item_to_record(stored[("PROMISED", 11)], dated_kp)
        dated_row_id = EvidenceId.from_number(9_000_000_011)  # never issued here, so no later persist collides
        dated_row["id"] = dated_row_id.value
        store._db.execute("INSERT INTO evidence_items (evidence_id, entity_id, recomputes, payload) VALUES (?, ?, ?, ?)",
                          (dated_row_id.value, owners["PROMISED"].value, None,
                           json.dumps(dated_row, sort_keys=True, separators=(",", ":"))))
        refuses("a dated KP-fixture row written past persist, read", lambda: store.load(dated_row_id),
                "is a KP identity")
        legacy = dataclasses.replace(store.load(cross[1]), timing=window, provenance=PROVENANCE)
        legacy_id = store.persist(legacy)
        if store.load(legacy_id) != legacy:
            fail("Gate AD: a dated item naming a pinned fixture rule no longer persists and loads")
        preserved["dated evidence naming the pinned fixture rules persists and loads unchanged; only KP fixture "
                  "identities are restricted"] = True
        substitute = kp_application.KpSyntheticChart(_ad_origin(examples["MIXED"]), DataClass.SYNTHETIC)
        substituted = kp_application.apply_kp_rule(substitute, promise, 1).records[0]
        refuses("a KP record made on a substituted chart", lambda: kp_natal.project_kp(
            store, substituted, substitute, owners["PROMISED"], at), "not the entity chart's recorded birth input")
        promised_origin = kp_natal.kp_origin(kp_natal.entity_chart(store, owners["PROMISED"], at))
        elsewhere_chart = kp_application.KpSyntheticChart(dataclasses.replace(promised_origin, latitude=28.6139),
                                                          DataClass.SYNTHETIC)
        promised_record = kp_application.apply_kp_rule(kp_natal.kernel_chart(kp_natal.entity_chart(
            store, owners["PROMISED"], at)), promise, 1).records[0]
        refuses("a KP record verified against the same time at another latitude", lambda: kp_application.verify(
            promised_record, elsewhere_chart), "not produced from this chart")
        kinds = evidence_store_kp.KP_SIGNIFICATION_KINDS
        evidence_store_kp.KP_SIGNIFICATION_KINDS = ()
        try:
            refuses("an untimed KP item whose rule has a condition kind outside the KP significations",
                    lambda: store.persist(projected), "only KP signification conditions")
        finally:
            evidence_store_kp.KP_SIGNIFICATION_KINDS = kinds
        quiet_chart = kp_natal.kernel_chart(kp_natal.entity_chart(store, owners["UNDETERMINED"], at))
        quiet = kp_application.apply_kp_rule(quiet_chart, promise, 1).records[0]
        refuses("a KP record that did not fire", lambda: kp_natal.project_kp(store, quiet, quiet_chart,
                                                                             owners["UNDETERMINED"], at), "did not fire")
        refuses("a KP item and a Parashari item about one entity related as one", lambda: store.classify(*cross),
                "they are not related")

        # ---- refusals: the allocation and the fixture publication (K11)
        def later_check(planted):
            problems = later_allocation_failures(planted, fixtures, rule_registry.kp_sourced())
            if problems:
                raise ValueError(f"later allocations not bound to KP fixtures: {problems}")
            return True

        refuses("a later allocation bound to another key", lambda: later_check(
            {**later, 12: ("synthetic.kp.something-else", ProducingSystem.KP)}), "not bound to KP fixtures")
        refuses("a thirteenth allocation with no KP fixture", lambda: later_check(
            {**later, 13: ("sourced.parashari.extra", ProducingSystem.PARASHARI)}), "not bound to KP fixtures")
        swapped = {**first, 1: first[2], 2: first[1]}

        def prefix_check(planted):
            problems = provisional_publication_failures(pinned, rule_registry.sourced(), planted)
            if problems:
                raise ValueError(f"the first ten allocations changed: {problems}")
            return True

        refuses("a reordered allocation among the first ten", lambda: prefix_check(swapped), "the first ten allocations")
        uncertified = rule_registry.RuleRegistry((pinned.lookup(RuleId.from_number(2), 1, "base"),),
                                                 rule_registry.KP_FIXTURE_PINNED_SNAPSHOT_SHA256)
        refuses("a KP fixture publication with an uncertified condition", lambda: rule_registry.require_kp_fixtures(
            uncertified), "not a synthetic KP fixture on a certified KP condition")

        # ---- the KP locator format (ADR-0139 s12): checked by school; BPHS's format unchanged
        kp_source = rule_registry.AuthorizedSource(
            id="W-KP4", school=ProducingSystem.KP, work="Test KP work, written for these checks", edition="edition not stated",
            language="test", witness_url="https://example.invalid/kp-witness", witness_sha256="0" * 64,
            rights_basis="test fixture; contains no source text")

        def kp_cited(school, locator):
            rule_registry._require_authorized({"synthetic": False, "school": school, "citation": {
                "source": kp_source.id if school == "kp" else TEST_SOURCE["id"], "locator": locator}}, (kp_source, parashari_source))
            return True

        parashari_source = rule_registry.AuthorizedSource(**{**TEST_SOURCE, "school": ProducingSystem.PARASHARI})
        if not (kp_cited("kp", KP_P_LOCATOR) and kp_cited("parashari", TEST_LOCATOR)):
            fail("Gate AD: the approved KP locator, or a BPHS locator for its own school, is not accepted")
        preserved["the approved six-part KP locator is accepted for a KP source; BPHS's locator still for its school"] = True
        refuses("a KP source cited at a BPHS-shaped locator", lambda: kp_cited("kp", TEST_LOCATOR), "a genuine KP rule's locator")
        refuses("a KP locator with no PDF page", lambda: kp_cited("kp", KP_P_LOCATOR.rsplit("; ", 1)[0]),
                "a genuine KP rule's locator")
        refuses("a Parashari source cited at a KP locator", lambda: kp_cited("parashari", KP_P_LOCATOR),
                "names chapter, verse and page")

        # ---- controls: each refusing check, weakened alone
        # ADR-0152 F11: judge_marriage now guards the full profile itself, so with require_kp_chart weakened the
        # judgment's own guard is the later check that refuses; neither leaves an unguarded path.
        weakened("a KP chart under another profile is answered without require_kp_chart", kp_conditions,
                 "require_kp_chart", lambda chart: None,
                 lambda: bool(kp_conditions.evaluate(promise_condition, other_profile)),
                 handed_to="KP requires the complete kp_krishnamurti profile")
        weakened("the tenth cusp is answered without require_certified_condition", kp_conditions,
                 "require_certified_condition", lambda condition: dict(condition.parameters)["houses"],
                 lambda: bool(kp_conditions.evaluate(tenth, kp_facts)))
        weakened("the KP fixtures apply under another pin without require_fixture_publication", kp_application,
                 "require_fixture_publication", lambda registry: None,
                 lambda: bool(kp_application.apply_kp_from(mixed_chart, elsewhere, promise, 1).records))
        weakened("a genuine rule applies under the KP pin without require_published_fixture", kp_application,
                 "require_published_fixture", lambda item: None,
                 lambda: bool(kp_application.apply_kp_from(mixed_chart, genuine_registry, promise, 1).records))
        weakened("a substituted, rehashed KP rule applies under the KP pin without require_published_fixture",
                 kp_application, "require_published_fixture", lambda item: None,
                 lambda: kp_application.apply_kp_from(mixed_chart, substituted_registry, promise, 1).records[0]
                 .declared_polarity == "negative")
        weakened("a registry adding a variant applies without require_complete_fixture", kp_application,
                 "require_complete_fixture", lambda rule, version, supplied: fixtures.variants(rule, version),
                 lambda: bool(kp_application.apply_kp_from(mixed_chart, extra_registry, promise, 1).records))
        written = []
        weakened("a dated KP-fixture item persists without _require_kp_identity_untimed", EvidenceStore,
                 "_require_kp_identity_untimed", staticmethod(lambda item: None),
                 lambda: written.append(store.persist(dated_kp)) or store.load(written[0]) == dated_kp)
        # The row just written, with its graph recorded, is refused on every checked read once the check is restored.
        refuses("a dated KP-fixture item with its graph recorded, read", lambda: store.load(written[0]),
                "is a KP identity")
        weakened("a dated KP-fixture item with its graph recorded loads without _require_kp_identity_untimed",
                 EvidenceStore, "_require_kp_identity_untimed", staticmethod(lambda item: None),
                 lambda: store.load(written[0]) == dated_kp)
        weakened("a permissive KP verifier is held without require_governed_kp_verifier", evidence_store_kp,
                 "require_governed_kp_verifier", lambda verifier: None,
                 lambda: EvidenceStore(Path(folder) / "evidence.sqlite", kp_verifier=lambda item, candidate: None)
                 .kp_verifier is not None)
        weakened("a substituted chart projects without require_entity_origin", kp_natal, "require_entity_origin",
                 lambda chart, candidate: None,
                 lambda: bool(kp_natal.project_kp(store, substituted, substitute, owners["PROMISED"], at)))
        weakened("a KP source cited at a BPHS-shaped locator passes without require_locator", rule_registry,
                 "require_locator", lambda *arguments: None, lambda: kp_cited("kp", TEST_LOCATOR))
        weakened("a later allocation bound to another key passes without later_allocation_failures",
                 sys.modules[__name__], "later_allocation_failures", lambda planted, *publications: [],
                 lambda: later_check({**later, 12: ("synthetic.kp.something-else", ProducingSystem.KP)}))
        store.close()
    return {"classification": "negative_control", "refusals_verified": len(refused),
            "legitimate_reads_preserved": len(preserved), "controls_rejected": len(controls),
            "refused": sorted(refused), "preserved": sorted(preserved), "controls": sorted(controls),
            "verdicts_exhibited": dict(sorted(census.items()))}


#: The KP-P witness (Reader IV), fixed here independently of the registry files (docs/KP_VERIFICATION_WORKSHEET.md s2).
W_KP4_SHA256 = "c1de0f1da0ab1a2bd8471e13afb5e47d8d006b34659aa5bd76b7c2bcc70235db"
KP_P_KEY = "sourced.kp.seventh-cusp-sublord-promise"
KP_P_VARIANT = "kp-reader-iv"
WORKSHEET = ROOT / "docs" / "KP_VERIFICATION_WORKSHEET.md"


def ae_owner_texts() -> tuple:
    """The owner's s9 response and date clarification, read from the worksheet, not from the registry files."""

    text = WORKSHEET.read_text(encoding="utf-8")
    s9 = text[text.index("## 9. Signed owner response"):]
    signed = s9.split("```text\n", 1)[1].split("\n```", 1)[0]
    clarification = re.search(r"verbatim:\*\* `(.*?)`", s9).group(1)
    return signed, clarification


def gate_ae_kp_genuine_promise():
    """WP-K1 stage S2 (ADR-0139 s14): KP-P, the one genuine KP record, allocated, published citation-only and then attested,
    admitted from the KP verified publication only, applied on KP-kernel charts, projected into untimed KP evidence
    re-derived on every write and checked read under its pin, and explained with its claim states and the N2 disclosure.
    It fires on PROMISED and MIXED only; not firing claims nothing; the synthetic denial fixture stays synthetic. Each
    refusing check, weakened alone, admits what it refuses (ADR-0139 s13.1 X1 to X8)."""

    refused, controls, preserved = {}, {}, {}
    Refusal = (kp_application.KpApplicationError, kp_conditions.KpConditionError, kp_natal.KpProjectionError,
               StoreError, EvidenceModelError, rule_registry.RegistryError, explanation_boundary.BoundaryError, ValueError)

    def refuses(label, action, reason):
        try:
            action()
        except Refusal as exc:
            if reason not in str(exc):
                fail(f"Gate AE: {label} was refused for another reason: {exc}")
            refused[label] = True
            return
        fail(f"Gate AE: not refused: {label}")

    def weakened(label, owner, name, replacement, action):
        original = owner.__dict__[name] if isinstance(owner, type) and name in owner.__dict__ else getattr(owner, name)
        setattr(owner, name, replacement)
        try:
            outcome = action()
        except Refusal as exc:
            fail(f"Gate AE control {label!r} still refused, so the weakened check is not the one that refuses: {exc}")
        finally:
            setattr(owner, name, original)
        if not outcome:
            fail(f"Gate AE control {label!r} did not admit the violation")
        controls[label] = True

    def rehashed(item, **changes):
        changed = dataclasses.replace(item)
        for name, value in changes.items():
            object.__setattr__(changed, name, value)
        return dataclasses.replace(changed, content_hash=hashlib.sha256(rule_registry.canonical(
            rule_registry.content_record(changed))).hexdigest())

    kp_p, promise, denial = RuleId.from_number(13), RuleId.from_number(11), RuleId.from_number(12)
    citation_only, published, fixtures = rule_registry.kp_sourced(), rule_registry.kp_verified(), rule_registry.kp_fixtures()
    first, second = published.lookup(kp_p, 1, KP_P_VARIANT), published.lookup(kp_p, 2, KP_P_VARIANT)
    at = ChartReference(1, "natal")

    # ---- legitimate: allocation (X2) and the earlier publications unchanged (X6)
    issued = rule_registry.read_history(rule_registry.DATA_DIR / rule_registry.HISTORY_NAME)
    _ten, later = adr0132_prefix(issued)
    if issued.get(13) != (KP_P_KEY, ProducingSystem.KP) or sorted(issued) != list(range(1, 14)) or \
            sorted(later) != [11, 12, 13] or later_allocation_failures(later, fixtures, citation_only):
        fail("Gate AE: KP-P is not RUL 13, allocated after RUL 1 to 12 by the governed process")
    if (rule_registry.PINNED_SNAPSHOT_SHA256, rule_registry.SOURCED_PINNED_SNAPSHOT_SHA256,
            rule_registry.VERIFIED_PINNED_SNAPSHOT_SHA256, rule_registry.KP_FIXTURE_PINNED_SNAPSHOT_SHA256) != (
            "ea8d185ff0786e1c2d68b8010b45b9721367e8e55efca49a4c1a4b8402643d0d",
            "e5a9bfbc87d402391c31d24fcfad7c8b2db96d201e7dad1a15e9ffea175c4f91",
            "c13512a815788b605534889d861321a139fa19ec5f030684865e36a29a9c0f45",
            "5f3c6b50c7b589e76a291bae3f607647466ddf6cbe40eda5b5c3d8e37f3fde9f"):
        fail("Gate AE: an earlier publication's pin moved")
    preserved["KP-P is RUL 13, after RUL 1 to 12; every earlier publication keeps its pin"] = True

    # ---- legitimate: the two publications and the attestation (X1, X3)
    source = citation_only.sources()
    level_1, level_2 = first.certification, second.certification
    signed, clarification = ae_owner_texts()
    attestation = published.attestations()
    if citation_only.rules() != (first,) or len(source) != 1 or source[0].id != "W-KP4" or \
            source[0].witness_sha256 != W_KP4_SHA256 or not source[0].edition.startswith("edition not stated") or \
            (first.citation.source, first.citation.locator) != ("W-KP4", KP_P_LOCATOR) or \
            (level_1.transcription_fidelity, level_1.source_attribution, level_1.applicability_conditions,
             level_1.measured_performance) != (rule_registry.ClaimState.DECLARED_BY_AUTHOR,
                                               rule_registry.ClaimState.DECLARED_BY_AUTHOR,
                                               rule_registry.ClaimState.NOT_ASSESSED, None):
        fail("Gate AE: the citation-only publication is not KP-P version 1, cited at L4 of W-KP4, claims declared")
    if (second.condition.kind, dict(second.condition.parameters), second.polarity.value, second.domain.value,
            second.synthetic) != ("cusp_sublord_signifies", {"cusp": 7, "houses": (2, 7, 11)}, "positive", "jataka", False) or \
            (level_2.transcription_fidelity, level_2.source_attribution, level_2.applicability_conditions,
             level_2.measured_performance) != (rule_registry.ClaimState.INDEPENDENTLY_CHECKED,
                                               rule_registry.ClaimState.INDEPENDENTLY_CHECKED,
                                               rule_registry.ClaimState.NOT_ASSESSED, None) or \
            {name: value for name, value in rule_registry.content_record(second).items()
             if name not in ("version", "certification", "declared_strength")} != \
            {name: value for name, value in rule_registry.content_record(first).items()
             if name not in ("version", "certification", "declared_strength")}:
        fail("Gate AE: KP-P version 2 is not version 1 with checked transcription and attribution, applicability unassessed")
    if len(attestation) != 1 or (attestation[0].rule, attestation[0].version, attestation[0].variant, attestation[0].decision,
                                 attestation[0].reviewed, attestation[0].ai_assistance, attestation[0].reviewed_record,
                                 attestation[0].witness_sha256, attestation[0].locator) != (
            kp_p, 2, KP_P_VARIANT, "ADR-0139", ("statement", "locator", "condition", "domain", "polarity"), "none",
            first.content_hash, W_KP4_SHA256, KP_P_LOCATOR) or attestation[0].confirmations != tuple(
                hashlib.sha256(text.encode("utf-8")).hexdigest() for text in (signed, clarification)):
        fail("Gate AE: the attestation does not bind KP-P version 2 to version 1, W-KP4 at L4 and the owner's s9 texts")
    if rule_registry.KP_ADMITTED_RECORDS != {(13, 2, KP_P_VARIANT, second.content_hash)}:
        fail("Gate AE: the admitted list is not exactly KP-P version 2")
    preserved["the citation-only and attested publications, and the attestation, are KP-P's, bound to the owner's s9 texts"] = True

    # ---- legitimate: the battery (X5): KP-P fires exactly on PROMISED and MIXED
    census, examples = {}, {}
    for _key, when in sorted(AB_BIRTHS.items()):
        chart = kp_application.KpSyntheticChart(_ad_origin(when), DataClass.SYNTHETIC)
        facts = chart.chart()
        judgment = kp_significators.judge_marriage(facts)
        holds_promise, _holds_denial, _sub_lord, _signified = _ad_independent(facts)
        record = kp_application.apply_kp_verified(chart, kp_p, 2).records[0]
        fixture_record = kp_application.apply_kp_rule(chart, promise, 1).records[0]
        if record.fired is not (judgment.verdict in ("PROMISED", "MIXED")) or record.fired is not holds_promise or \
                record.evaluations != fixture_record.evaluations or \
                record.claims != kp_application.claims_of(second) or kp_application.verify(record, chart) != second:
            fail(f"Gate AE: KP-P on {when} does not fire exactly on PROMISED and MIXED, with the certified facts")
        census[judgment.verdict] = census.get(judgment.verdict, 0) + 1
        examples.setdefault(judgment.verdict, when)
    fired = census.get("PROMISED", 0) + census.get("MIXED", 0)
    if sorted(census) != ["DENIED", "MIXED", "PROMISED", "UNDETERMINED"]:
        fail(f"Gate AE: the battery does not exhibit every verdict: {census}")
    preserved["144 KP-kernel charts: KP-P fires exactly on PROMISED and MIXED, with RUL 11's certified evaluation"] = True

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        store = EvidenceStore(Path(folder) / "evidence.sqlite", natal_verifier=natal.verify_natal_item,
                              kp_verifier=kp_natal.verify_kp_item)
        store.register_rule(published.rule_version(kp_p, 2, KP_P_VARIANT))
        for item in fixtures.rules():
            store.register_rule(fixtures.rule_version(item.rule, 1, item.variant))
        owners, stored = {}, {}
        for verdict in ("PROMISED", "MIXED", "DENIED", "UNDETERMINED"):
            owners[verdict] = store.entities.persist(_z_person(_z_chart("natal", examples[verdict])))
            chart = kp_natal.kernel_chart(kp_natal.entity_chart(store, owners[verdict], at))
            record = kp_application.apply_kp_verified(chart, kp_p, 2).records[0]
            if record.fired:
                stored[verdict] = kp_natal.project_kp(store, record, chart, owners[verdict], at)
        mixed_chart = kp_natal.kernel_chart(kp_natal.entity_chart(store, owners["MIXED"], at))
        denial_item = kp_natal.project_kp(store, kp_application.apply_kp_rule(mixed_chart, denial, 1).records[0],
                                          mixed_chart, owners["MIXED"], at)

        # ---- legitimate: KP-P evidence, re-derived under its pin on write and checked read (X5; the safeguard)
        if sorted(stored) != ["MIXED", "PROMISED"]:
            fail(f"Gate AE: KP-P evidence is not exactly the PROMISED and MIXED charts': {sorted(stored)}")
        for verdict, evidence_id in sorted(stored.items()):
            item = store.load(evidence_id)
            version = store.rule_version(item.rule)
            if item != kp_natal.expected_kp_item(owners[verdict], at, kp_natal.entity_chart(store, owners[verdict], at),
                                                 item.rule) or item.rule.rule != kp_p or \
                    item.timing != UntimedNatal(basis=UntimedBasis.KP_CUSP_SIGNIFICATION) or \
                    item.polarity is not Polarity.POSITIVE or version.spec.synthetic_reference is not False or \
                    version.spec.knowledge_snapshot_hash != rule_registry.KP_VERIFIED_PINNED_SNAPSHOT_SHA256 or \
                    store.reproduce(evidence_id) != provenance_graph.recorded_fields(item):
                fail(f"Gate AE: the KP-P item for {verdict} is not its chart's verified genuine KP evidence")
        preserved["KP-P projects only on PROMISED and MIXED, as untimed KP evidence under the KP verified pin"] = True
        relation = store.classify(stored["MIXED"], denial_item)
        if relation.conflicting or relation.dependency is DependencyClass.INDEPENDENT:
            fail("Gate AE: MIXED's KP-P item and the synthetic denial fixture's item are netted or called independent")
        preserved["on MIXED, KP-P and the synthetic denial fixture are neither conflicting nor independent"] = True

        # ---- legitimate: explanation (N2; synthetic negatives never genuine denial evidence)
        lines = explanation_boundary.render(_candidate((stored["PROMISED"], denial_item), [
            {"kind": "rule_statement", "evidence": stored["PROMISED"].value},
            {"kind": "rule_citation", "evidence": stored["PROMISED"].value},
            {"kind": "claim_states", "evidence": stored["PROMISED"].value},
            {"kind": "timing", "evidence": stored["PROMISED"].value},
            {"kind": "claim_states", "evidence": denial_item.value}]), store)
        expected_lines = (
            f"{kp_p} v2 ({KP_P_VARIANT}): {second.statement}",
            f"{kp_p} v2 ({KP_P_VARIANT}) is cited to W-KP4, {KP_P_LOCATOR} ({source[0].work}, {source[0].edition}; "
            f"witness SHA-256 {W_KP4_SHA256}).",
            f"{kp_p} v2 ({KP_P_VARIANT}) claims: transcription fidelity independently checked; source attribution "
            f"independently checked; applicability not assessed; measured performance none. Independently checked by a "
            f"human review attestation by {attestation[0].verifier} (ADR-0139), with no transcription. "
            f"{explanation_boundary.KP_INFERENCE_TEXT}",
            f"{stored['PROMISED'].value} {explanation_boundary.KP_UNTIMED_TEXT}",
            f"{denial} v1 (base) claims: transcription fidelity not assessed; source attribution not assessed; "
            f"applicability not assessed; measured performance none. It is a synthetic fixture rule with no interpretive "
            f"meaning.")
        if lines != expected_lines or any("denied" in line.lower() for line in lines):
            fail(f"Gate AE: KP-P does not render from its publication with its claims and N2, or the denial fixture is "
                 f"not shown as synthetic: {lines}")
        layered = explanation_boundary.render_layers(_candidate((stored["PROMISED"],), [
            {"kind": "rule_statement", "evidence": stored["PROMISED"].value},
            {"kind": "claim_states", "evidence": stored["PROMISED"].value}]), store)
        if layered[-1] != (explanation_boundary.Layer.LIMITATION.value, explanation_boundary.NON_PREDICTION_TEXT):
            fail("Gate AE: a KP-P explanation does not end with the non-prediction limitation")
        preserved["KP-P renders with its citation, claim states, attestation and N2; the denial fixture stays synthetic"] = True

        # ---- refusals: admission and application (X4, X5)
        chart = kp_natal.kernel_chart(kp_natal.entity_chart(store, owners["MIXED"], at))
        refuses("KP-P version 1 through the verified entry point", lambda: kp_application.apply_kp_verified(
            chart, kp_p, 1), "carries exactly the admitted KP variants")
        repinned_registry = rule_registry.RuleRegistry((second,), citation_only.snapshot_sha256)
        refuses("KP-P version 2 under the citation-only pin", lambda: kp_application.apply_kp_verified_from(
            chart, repinned_registry, kp_p, 2), "only from the KP verified publication")
        flipped = rehashed(second, polarity=Polarity.NEGATIVE)
        flipped_registry = rule_registry.RuleRegistry((flipped,), rule_registry.KP_VERIFIED_PINNED_SNAPSHOT_SHA256)
        refuses("a substituted KP-P rehashed to match itself, under the KP verified pin", lambda:
                kp_application.apply_kp_verified_from(chart, flipped_registry, kp_p, 2),
                "is not the genuine KP record ADR-0139 admits")
        tampered = dataclasses.replace(second)
        object.__setattr__(tampered, "statement", "A statement changed after publication.")
        tampered_registry = rule_registry.RuleRegistry((tampered,), rule_registry.KP_VERIFIED_PINNED_SNAPSHOT_SHA256)
        refuses("KP-P changed after publication, its hash kept", lambda: kp_application.apply_kp_verified_from(
            chart, tampered_registry, kp_p, 2), "does not match its content hash")
        extra_registry = rule_registry.RuleRegistry(
            (second, rehashed(second, variant="extra", known_variants=(KP_P_VARIANT, "extra"))),
            rule_registry.KP_VERIFIED_PINNED_SNAPSHOT_SHA256)
        refuses("a registry adding a variant to KP-P", lambda: kp_application.apply_kp_verified_from(
            chart, extra_registry, kp_p, 2), "carries exactly the admitted KP variants")
        refuses("KP-P through the KP fixture entry point", lambda: kp_application.apply_kp_rule(chart, kp_p, 2),
                "not published by the KP fixture publication")
        record = kp_application.apply_kp_verified(chart, kp_p, 2).records[0]
        other = kp_application.KpSyntheticChart(_ad_origin(examples["PROMISED"]), DataClass.SYNTHETIC)
        refuses("a KP-P record verified against another chart", lambda: kp_application.verify(record, other),
                "not produced from this chart")
        draft = dataclasses.replace(record, claims=(("transcription_fidelity", "declared_by_author"),) + record.claims[1:],
                                    record_sha256="")
        rehashed_record = dataclasses.replace(draft, record_sha256=kp_application.record_hash(draft))
        refuses("a KP-P record with rehashed claim states", lambda: kp_application.verify(rehashed_record, chart),
                "does not match the published rule")
        quiet_chart = kp_natal.kernel_chart(kp_natal.entity_chart(store, owners["DENIED"], at))
        quiet = kp_application.apply_kp_verified(quiet_chart, kp_p, 2).records[0]
        refuses("an unfired KP-P record projected", lambda: kp_natal.project_kp(store, quiet, quiet_chart,
                                                                               owners["DENIED"], at), "did not fire")

        # ---- refusals: publications, locator and attestation (X1, X3)
        refuses("KP-P version 1 as a rule version in evidence", lambda: published.rule_version(kp_p, 1, KP_P_VARIANT),
                "published for citation")
        def forged_kp_sourced():
            """The citation-only publication authored with KP-P's group replaced by the denial group, loaded by
            kp_sourced() from a separate directory under its own pin, as the authoring process would publish it."""

            authored = json.loads(json.dumps(author_rule_registry.kp_sourced(rule_registry.DATA_DIR)))
            variant = authored["rules"][0]["versions"][0]["variants"][0]
            variant.update(condition={"kind": "cusp_sublord_signifies", "parameters": {"cusp": 7, "houses": [1, 6, 10, 12]}},
                           polarity="negative")
            history = json.loads((rule_registry.DATA_DIR / rule_registry.HISTORY_NAME).read_bytes())
            snapshot = author_rule_registry.publish({"rules": authored["rules"]}, history, authored["sources"], [])
            saved = (rule_registry.DATA_DIR, rule_registry.KP_SOURCED_PINNED_SNAPSHOT_SHA256)
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as place:
                directory = Path(place)
                (directory / author_rule_registry.KP_SOURCED_SNAPSHOT_NAME).write_bytes(snapshot)
                (directory / rule_registry.KP_SOURCED_MANIFEST_NAME).write_bytes(author_rule_registry.manifest(
                    snapshot, author_rule_registry.KP_SOURCED_SNAPSHOT_NAME))
                (directory / rule_registry.HISTORY_NAME).write_bytes(author_rule_registry.pretty(history))
                rule_registry.DATA_DIR = directory
                rule_registry.KP_SOURCED_PINNED_SNAPSHOT_SHA256 = hashlib.sha256(snapshot).hexdigest()
                try:
                    return rule_registry.kp_sourced()
                finally:
                    rule_registry.DATA_DIR, rule_registry.KP_SOURCED_PINNED_SNAPSHOT_SHA256 = saved

        refuses("a KP citation-only publication authoring the denial group", forged_kp_sourced,
                "KP-D and every other KP group stay deferred")
        other_witness = KP_P_LOCATOR.replace("W-KP4;", "W-KP3;", 1)
        refuses("a KP locator naming another witness than its source", lambda: rule_registry.require_locator(
            "kp", other_witness, "W-KP4"), "names its record's own source")
        unadmitted = rehashed(second, declared_strength="a declared strength changed after admission")
        refuses("a KP verified publication whose version 2 is not the admitted record", lambda:
                rule_registry.require_kp_verified_history(rule_registry.RuleRegistry(
                    (first, unadmitted), rule_registry.KP_VERIFIED_PINNED_SNAPSHOT_SHA256), citation_only),
                "not exactly those ADR-0139 admits")
        refuses("a KP attestation under the Parashari decision", lambda: dataclasses.replace(
            attestation[0], decision="ADR-0136"), "reviews exactly")
        refuses("a KP attestation made with AI assistance", lambda: dataclasses.replace(
            attestation[0], ai_assistance="assisted"), "without AI assistance")
        kp_file = (rule_registry.DATA_DIR / rule_registry.KP_ATTESTATIONS_NAME).read_bytes()
        altered = kp_file.replace(b"Signature: Prashant Kumar", b"Signature: P. Kumar", 1)

        def altered_attestations():
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as place:
                path = Path(place) / rule_registry.KP_ATTESTATIONS_NAME
                path.write_bytes(altered)
                return rule_registry.load_attestations(path, hashlib.sha256(altered).hexdigest(),
                                                       rule_registry.KP_ATTESTATION_DECISION)

        refuses("a KP confirmation whose text no longer matches its SHA-256", altered_attestations,
                "its SHA-256 is not that of its text")
        mixed_decisions = json.loads(kp_file)
        mixed_decisions["attestations"][0].update(decision="ADR-0136", reviewed=list(rule_registry.ATTESTED_ASPECTS))
        mixed_raw = author_rule_registry.pretty(mixed_decisions)

        def mixed_attestations():
            with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as place:
                path = Path(place) / rule_registry.KP_ATTESTATIONS_NAME
                path.write_bytes(mixed_raw)
                return rule_registry.load_attestations(path, hashlib.sha256(mixed_raw).hexdigest(),
                                                       rule_registry.KP_ATTESTATION_DECISION)

        refuses("a KP attestation file holding an attestation under another decision", mixed_attestations,
                "every attestation in this file is made under")
        refuses("KP-P changed after publication, as a rule version", lambda: tampered_registry.rule_version(
            kp_p, 2, KP_P_VARIANT), "is not the KP verified publication's record")
        refuses("the KP attestation file read under the Parashari decision", lambda: rule_registry.load_attestations(
            rule_registry.DATA_DIR / rule_registry.KP_ATTESTATIONS_NAME, rule_registry.KP_ATTESTATIONS_SHA256),
            "not an attestation file of this schema")

        # ---- refusals: evidence (the safeguard: recomputed under its pin on every write and checked read)
        projected = store.load(stored["PROMISED"])
        window = TimingContext(kind=TimingKind.WINDOW, label="a synthetic window", start="2010-01-01", end="2011-01-01")
        dated = dataclasses.replace(projected, timing=window, provenance=PROVENANCE)
        refuses("a dated KP-P item under substituted provenance, persisted", lambda: store.persist(dated),
                "is a KP identity")
        moved = dataclasses.replace(projected, chart_context=dataclasses.replace(projected.chart_context, houses=(7,)))
        refuses("a KP-P item with a forged fact, persisted", lambda: store.persist(moved),
                "not its chart's certified KP evidence")
        plain = EvidenceStore(Path(folder) / "evidence.sqlite")
        refuses("a KP-P item read by a store without the KP verifier", lambda: plain.load(stored["PROMISED"]),
                "holding the KP verifier")
        plain.close()
        registered = store.rule_version(projected.rule)
        repinned = dataclasses.replace(registered, spec=dataclasses.replace(registered.spec,
                                                                            knowledge_snapshot_hash="0" * 64))
        repinned_store = kp_natal.kp_store(Path(folder) / "repinned.sqlite")
        repinned_store.entities.persist(_z_person(_z_chart("natal", examples["PROMISED"])))
        repinned_store._db.execute("INSERT INTO registered_rule_versions (rule_id, version, variant, payload) VALUES "
                                   "(?, ?, ?, ?)", (kp_p.value, 2, KP_P_VARIANT, json.dumps(
                                       evidence_store_kp.rule_to_record(repinned), sort_keys=True, separators=(",", ":"))))
        repinned_id = _ab_plant(repinned_store, EvidenceId.from_number(70), projected, repinned)
        refuses("a KP-P row registered under another pin, read", lambda: repinned_store.load(repinned_id),
                "read only under the KP verified publication's pin")
        dated_id = _ab_plant(store, EvidenceId.from_number(9_000_000_013), dated, registered)
        refuses("a dated KP-P row written with its graph past persist, read", lambda: store.load(dated_id),
                "is a KP identity")
        refuses("a KP-P statement rendered outside render()", lambda: explanation_boundary.render_segment(
            explanation_boundary.Segment(kind=explanation_boundary.SegmentKind.RULE_STATEMENT, evidence=stored["PROMISED"]),
            projected, None), "rendered only through render()")
        refuses("a KP-P statement without its claim states", lambda: explanation_boundary.render(_candidate(
            (stored["PROMISED"],), [{"kind": "rule_statement", "evidence": stored["PROMISED"].value}]), store),
            "only with a claim_states segment")

        # ---- controls: each refusing check, weakened alone
        weakened("a substituted KP-P applies without require_kp_admitted_record", kp_application,
                 "require_kp_admitted_record", lambda item: None,
                 lambda: kp_application.apply_kp_verified_from(chart, flipped_registry, kp_p, 2).records[0]
                 .declared_polarity == "negative")
        weakened("KP-P under the citation-only pin applies without require_kp_verified_publication", kp_application,
                 "require_kp_verified_publication", lambda registry: None,
                 lambda: bool(kp_application.apply_kp_verified_from(chart, repinned_registry, kp_p, 2).records))
        weakened("an added variant applies without require_complete_kp_admission", kp_application,
                 "require_complete_kp_admission", lambda rule, version, supplied: (KP_P_VARIANT,),
                 lambda: bool(kp_application.apply_kp_verified_from(chart, extra_registry, kp_p, 2).records))
        weakened("the denial group loads as a KP genuine publication without require_kp_genuine", rule_registry,
                 "require_kp_genuine", lambda registry: None,
                 lambda: forged_kp_sourced().rules()[0].polarity is Polarity.NEGATIVE)
        weakened("KP-P changed after publication is a rule version without require_kp_verified_record", rule_registry,
                 "require_kp_verified_record", lambda item: None,
                 lambda: tampered_registry.rule_version(kp_p, 2, KP_P_VARIANT).spec.synthetic_reference is False)
        weakened("another witness's locator passes without require_kp_witness", rule_registry, "require_kp_witness",
                 lambda source, locator: None,
                 lambda: rule_registry.require_locator("kp", other_witness, "W-KP4") is None)
        weakened("a KP-P row under another pin is read without _require_kp_verified_pin", EvidenceStore,
                 "_require_kp_verified_pin", staticmethod(lambda item, rule: None),
                 lambda: repinned_store.load(repinned_id) == projected)
        weakened("a dated KP-P row is read without _require_kp_identity_untimed", EvidenceStore,
                 "_require_kp_identity_untimed", staticmethod(lambda item: None),
                 lambda: store.load(dated_id) == dated)
        repinned_store.close()
        store.close()
    return {"classification": "negative_control", "refusals_verified": len(refused),
            "legitimate_reads_preserved": len(preserved), "controls_rejected": len(controls),
            "refused": sorted(refused), "preserved": sorted(preserved), "controls": sorted(controls),
            "verdicts_exhibited": dict(sorted(census.items())), "kp_p_fired": fired}


import engine.evidence.factor_graph as factor_graph  # noqa: E402
import engine.evidence.factors as factors_model  # noqa: E402
import engine.interpretation.conditions as parashari_conditions  # noqa: E402

#: The independent read-set validator's own tables (ADR-0142 W2), written apart from the evaluators: the classical sign
#: lords, and KP's chain abbreviations.
AF_SIGN_LORDS = {1: "Mars", 2: "Venus", 3: "Mercury", 4: "Moon", 5: "Sun", 6: "Mercury", 7: "Venus", 8: "Mars",
                 9: "Jupiter", 10: "Saturn", 11: "Saturn", 12: "Jupiter"}
AF_KP_ABBREVIATIONS = {"Su": "Sun", "Mo": "Moon", "Ma": "Mars", "Me": "Mercury", "Ju": "Jupiter", "Ve": "Venus",
                       "Sa": "Saturn", "Ra": "Rahu", "Ke": "Ketu"}
AF_NINE = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu")


def af_parashari_reads(condition, chart) -> set:
    """What a Parashari condition reads, by the validator's own reading of the rule (W2): the Lagna's sign, and the
    graha the condition names, or the lord of the house it names, found from the validator's own sign-lord table."""

    parameters = dict(condition.parameters)
    if condition.kind == "house_lord_in_house":
        sign = (chart.ascendant_sign + parameters["lord_of"] - 2) % 12 + 1
        return {("ascendant_sign", "Lagna"), ("sidereal_position", AF_SIGN_LORDS[sign])}
    if condition.kind == "planet_in_house":
        return {("ascendant_sign", "Lagna"), ("sidereal_position", parameters["planet"])}
    return {("sidereal_position", parameters["planet"])}


def af_kp_reads(chart) -> set:
    """What KP_SIGNIFICATOR_V1 reads, by the validator's own reading of ADR-0078 (W2): every house's occupants and owner
    (all twelve cusps and the nine grahas' positions), the sub-lord's star lord and the node candidates (positions
    again), and the 7th cusp's sub-lord's motion."""

    sub_lord = AF_KP_ABBREVIATIONS[chart.cusps[6].chain.sub_lord]
    return {("placidus_cusp", str(number)) for number in range(1, 13)} | \
        {("sidereal_position", graha) for graha in AF_NINE} | {("motion", sub_lord)}


def af_perturb_parashari(chart, graha):
    """The chart with one graha moved by a sign, everywhere the chart records it."""

    def shift(value):
        return value % 12 + 1

    placements = tuple(dataclasses.replace(item, sign=shift(item.sign), house=shift(item.house)) if item.graha == graha
                       else item for item in chart.placements)
    lordships = tuple(dataclasses.replace(item, lord_sign=shift(item.lord_sign), lord_house=shift(item.lord_house))
                      if item.lord == graha else item for item in chart.lordships)
    return dataclasses.replace(chart, placements=placements, lordships=lordships)


def af_perturb_kp(chart, name, motion_only):
    """The chart with one body changed: its motion reversed, or (an outer body) moved half a circle."""

    def change(body):
        if body.name != name:
            return body
        if motion_only:
            return dataclasses.replace(body, speed_longitude=-body.speed_longitude, retrograde=not body.retrograde)
        return dataclasses.replace(body, longitude=(body.longitude + 180.0) % 360.0, chain=chart.cusps[0].chain)

    return dataclasses.replace(chart, bodies=tuple(change(body) for body in chart.bodies))


def af_read_set_failures(when, parashari_rules, kp_rules, parashari_read=None, kp_read=None) -> list:
    """Every disagreement, on one synthetic chart, between each evaluator's read-set and the independent validator, and
    every factor outside a read-set whose perturbation changes an evaluation (W2). Empty when complete and exact."""

    parashari_read = parashari_read or parashari_conditions.read_set
    kp_read = kp_read or kp_conditions.read_set
    failures = []
    chart = natal.kernel_chart(_z_chart("natal", when)).chart()
    for item in parashari_rules:
        for condition in (item.condition, *item.activation_conditions):
            produced = set(parashari_read(condition, chart))
            if produced != af_parashari_reads(condition, chart):
                failures.append(f"{when} {item.rule} v{item.version}: Parashari read-set {sorted(produced)}")
            evaluation = parashari_conditions.evaluate(condition, chart)
            for graha in AF_NINE:
                if ("sidereal_position", graha) not in produced and \
                        parashari_conditions.evaluate(condition, af_perturb_parashari(chart, graha)) != evaluation:
                    failures.append(f"{when} {item.rule}: {graha} is outside the read-set but changes the evaluation")
    kp_chart_value = kp_application.KpSyntheticChart(_ad_origin(when), DataClass.SYNTHETIC).chart()
    for item in kp_rules:
        produced = set(kp_read(item.condition, kp_chart_value))
        if produced != af_kp_reads(kp_chart_value):
            failures.append(f"{when} {item.rule} v{item.version}: KP read-set differs from the validator's")
        evaluation = kp_conditions.evaluate(item.condition, kp_chart_value)
        for body in kp_chart_value.bodies:
            outer = body.name not in AF_NINE
            if (outer or ("motion", body.name) not in produced) and kp_conditions.evaluate(
                    item.condition, af_perturb_kp(kp_chart_value, body.name, motion_only=not outer)) != evaluation:
                failures.append(f"{when} {item.rule}: {body.name} outside the read-set changes the evaluation")
    return failures


def gate_af_factor_dependencies():
    """CONVERGENCE WP-C1 (ADR-0142): the governed factor vocabulary; each evaluator's full read-set, equal to an independent
    validator's and complete under perturbation on 144 synthetic charts; the additive factor layer (graph version 2),
    recorded at creation and recomputed on every checked read; profile separation over one underlying factor; legacy rows
    fail-closed; a verified recomputation judged on its own factors. Version-1 graphs are untouched. Each refusing check,
    weakened alone, admits what it refuses (W1 to W8)."""

    refused, controls, preserved = {}, {}, {}
    Refusal = (factors_model.FactorError, StoreError, kp_conditions.KpConditionError,
               parashari_conditions.ConditionError, rule_registry.RegistryError, ValueError, KeyError)

    def refuses(label, action, reason):
        try:
            action()
        except Refusal as exc:
            if reason not in str(exc):
                fail(f"Gate AF: {label} was refused for another reason: {exc}")
            refused[label] = True
            return
        fail(f"Gate AF: not refused: {label}")

    def weakened(label, owner, name, replacement, action):
        original = owner.__dict__[name] if isinstance(owner, type) and name in owner.__dict__ else getattr(owner, name)
        setattr(owner, name, replacement)
        try:
            outcome = action()
        except Refusal as exc:
            fail(f"Gate AF control {label!r} still refused, so the weakened check is not the one that refuses: {exc}")
        finally:
            setattr(owner, name, original)
        if not outcome:
            fail(f"Gate AF control {label!r} did not admit the violation")
        controls[label] = True

    # ---- W1: the governed vocabulary
    vocabulary = factors_model.vocabulary()
    if vocabulary["underlying"] != sorted(["body.sun", "body.moon", "body.mars", "body.mercury", "body.jupiter", "body.venus",
                                           "body.saturn", "body.lunar_node", "angle.ascendant", "angle.midheaven"]) or \
            sorted(vocabulary["profile_kinds"]) != ["ascendant_sign", "motion", "placidus_cusp", "sidereal_position"] or \
            factors_model.derives_from(factors_model.ProfileFactor("sidereal_position", "Ketu")) != ("body.lunar_node",):
        fail("Gate AF: the factor vocabulary is not the governed table of ADR-0142 W1")
    preserved["the pinned vocabulary: ten underlying factors and four profile-factor kinds"] = True
    raw = factors_model.FACTOR_VOCABULARY_PATH.read_bytes()
    altered = raw + b"\n"  # the same table, one byte longer: only the pin can refuse it

    def altered_vocabulary():
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as place:
            path = Path(place) / factors_model.FACTOR_VOCABULARY_NAME
            path.write_bytes(altered)
            return factors_model.load_vocabulary(path, factors_model.FACTOR_VOCABULARY_SHA256) is not None

    refuses("an altered factor vocabulary", altered_vocabulary, "do not match the pinned hash")
    inconsistent = raw.replace(b'  "body.lunar_node",\n', b'', 1)  # Rahu and Ketu still derive from it

    def inconsistent_vocabulary():
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as place:
            path = Path(place) / factors_model.FACTOR_VOCABULARY_NAME
            path.write_bytes(inconsistent)
            return factors_model.load_vocabulary(path, hashlib.sha256(inconsistent).hexdigest()) is not None

    refuses("a vocabulary deriving from a factor it does not list, under its own pin", inconsistent_vocabulary,
            "derives from factors the vocabulary does not list")
    refuses("a factor the vocabulary does not list", lambda: factors_model.derives_from(
        factors_model.ProfileFactor("sidereal_position", "Uranus")), "not in the governed factor vocabulary")
    refuses("a factor set whose underlying factors are not its profile factors'", lambda: factors_model.FactorSet(
        "kp_krishnamurti", (factors_model.ProfileFactor("sidereal_position", "Saturn"),), ("body.mars",)),
        "exactly those its profile factors derive from")

    # ---- W2: read-sets against the independent validator, and completeness under perturbation, on 144 charts
    pinned, verified, kp_fixtures = rule_registry.pinned(), rule_registry.verified(), rule_registry.kp_fixtures()
    probe = natal.kernel_chart(_z_chart("natal", Z_FIRING)).chart()

    def evaluable(item):
        try:
            for condition in (item.condition, *item.activation_conditions):
                parashari_conditions.evaluate(condition, probe)
            return True
        except parashari_conditions.ConditionError:
            return False

    parashari_rules = [item for item in pinned.rules() if item.school is ProducingSystem.PARASHARI and evaluable(item)] + \
        [verified.lookup(RuleId.from_number(number), version, variant)
         for number, version, variant, _hash in sorted(rule_registry.EVIDENCE_ADMITTED_RECORDS)]
    kp_rules = list(kp_fixtures.rules()) + [rule_registry.kp_verified().lookup(RuleId.from_number(number), version, variant)
                                            for number, version, variant, _hash in sorted(rule_registry.KP_ADMITTED_RECORDS)]
    failures, checked = [], 0
    for _key, when in sorted(AB_BIRTHS.items()):
        failures += af_read_set_failures(when, parashari_rules, kp_rules)
        checked += 1
    if failures or checked != 144:
        fail(f"Gate AF: read-sets disagree with the validator or are incomplete: {failures[:5]}")
    preserved[f"144 charts x {len(parashari_rules)} Parashari and {len(kp_rules)} KP rules: every read-set equals the "
              f"independent validator's, and no factor outside it changes an evaluation"] = True
    kp_constant = {frozenset(set(kp_conditions.read_set(kp_rules[0].condition, kp_application.KpSyntheticChart(
        _ad_origin(when), DataClass.SYNTHETIC).chart())) - {("motion", name) for name in AF_NINE})
        for _key, when in sorted(AB_BIRTHS.items())}
    if len(kp_constant) != 1:
        fail("Gate AF: the KP read-set depends on which disjunct decides; the OR case is not read in full")
    preserved["the OR case: KP-P's read-set covers every disjunct on every chart, whichever decides"] = True
    def detected(parashari_read=None, kp_read=None):
        problems = af_read_set_failures(Z_FIRING, parashari_rules if parashari_read else [], kp_rules if kp_read else [],
                                        parashari_read=parashari_read, kp_read=kp_read)
        if problems:
            raise ValueError(f"read-set incomplete: {problems[0]}")
        return True

    refuses("a Parashari read-set that omits the lord it reads", lambda: detected(parashari_read=lambda condition, chart: tuple(
        factor for factor in parashari_conditions.read_set(condition, chart) if factor[0] != "sidereal_position")),
        "read-set incomplete")
    refuses("a KP read-set that omits a cusp", lambda: detected(kp_read=lambda condition, chart: tuple(
        factor for factor in kp_conditions.read_set(condition, chart) if factor != ("placidus_cusp", "11"))),
        "read-set incomplete")
    refuses("a KP read-set asked of a Parashari chart", lambda: kp_conditions.read_set(kp_rules[0].condition, probe),
            "only from a KpChart")

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        at = ChartReference(1, "natal")

        def world(place):
            store = EvidenceStore(Path(place) / "evidence.sqlite", natal_verifier=natal.verify_natal_item,
                                  kp_verifier=kp_natal.verify_kp_item)
            store.register_rule(pinned.rule_version(RuleId.from_number(1), 1, "base"))
            store.register_rule(rule_registry.kp_verified().rule_version(RuleId.from_number(13), 2, "kp-reader-iv"))
            store.register_rule(kp_fixtures.rule_version(RuleId.from_number(11), 1, "base"))
            owner = store.entities.persist(_z_person(_z_chart("natal", Z_FIRING)))
            parashari_chart = natal.kernel_chart(natal.entity_chart(store, owner, at))
            parashari_id = natal.project(store, interpretation.apply_rule(parashari_chart, RuleId.from_number(1), 1)
                                         .records[0], parashari_chart, owner, at)
            kp_chart_value = kp_natal.kernel_chart(kp_natal.entity_chart(store, owner, at))
            kp_id = kp_natal.project_kp(store, kp_application.apply_kp_verified(kp_chart_value, RuleId.from_number(13), 2)
                                        .records[0], kp_chart_value, owner, at)
            fixture_id = kp_natal.project_kp(store, kp_application.apply_kp_rule(kp_chart_value, RuleId.from_number(11), 1)
                                             .records[0], kp_chart_value, owner, at)
            return store, owner, parashari_id, kp_id, fixture_id

        store, owner, parashari_id, kp_id, fixture_id = world(folder)

        # ---- W3, W4: the factor layer recorded at creation and verified on read; version 1 untouched
        identity = {"entity": owner.value, "entity_revision": 1, "chart_label": "natal"}
        statuses = {name: EvidenceStore.factor_status(store, evidence_id) for name, evidence_id in (
            ("parashari", parashari_id), ("kp", kp_id))}
        owner_chart = natal.entity_chart(store, owner, at)
        if natal.expected_factor_set(store.load(parashari_id), owner_chart) != statuses["parashari"].factors or \
                kp_natal.expected_factor_set(store.load(kp_id), owner_chart) != statuses["kp"].factors or \
                factors_model.factor_set_from_record(factors_model.factor_set_record(statuses["kp"].factors)) != \
                statuses["kp"].factors:
            fail("Gate AF: a recorded factor set is not the governed function's recomputation, or does not round-trip")
        if not all(status.complete and status.graph_version == 2 for status in statuses.values()) or \
                statuses["kp"].factors.underlying != tuple(sorted(vocabulary["underlying"])) or \
                statuses["parashari"].factors.profile != "parashari_lahiri":
            fail(f"Gate AF: an item's factor layer is not recorded and verified: {statuses}")
        v1_kinds = {kind for (kind,) in store._db.execute("SELECT DISTINCT kind FROM graph_nodes").fetchall()}
        layer_kinds = {kind for (kind,) in store._db.execute("SELECT DISTINCT kind FROM factor_nodes").fetchall()}
        if layer_kinds != {item.value for item in factor_graph.FactorNodeKind} or v1_kinds & layer_kinds:
            fail("Gate AF: the factor layer is not separate from the version-1 graph")
        preserved["each untimed item's factor layer is recorded at creation, separate from its version-1 graph, and "
                  "recomputed on every checked read"] = True
        kp_layer, fixture_layer = EvidenceStore.factor_layer(store, kp_id), EvidenceStore.factor_layer(store, fixture_id)
        if set(kp_layer[0]) != set(fixture_layer[0]) or not store.factor_status(fixture_id).complete or \
                {edge for edge in kp_layer[1] if edge[1] == "derives_from"} != \
                {edge for edge in fixture_layer[1] if edge[1] == "derives_from"}:
            fail("Gate AF: two items sharing every factor node do not both read as factor-complete")
        preserved["two items sharing every factor node (KP-P and the KP promise fixture on one chart) both read "
                  "factor-complete: shared-node edges are accepted"] = True

        # ---- W5: profile separation over one underlying factor
        parashari_nodes, parashari_edges = EvidenceStore.factor_layer(store, parashari_id)
        kp_nodes, kp_edges = store.factor_layer(kp_id)
        lord = [factor.subject for factor in statuses["parashari"].factors.profile_factors
                if factor.kind == "sidereal_position"][0]
        lord_underlying = factors_model.derives_from(factors_model.ProfileFactor("sidereal_position", lord))[0]
        shared_key = factor_graph.underlying_key(identity, lord_underlying)
        profile_nodes = {name: {key for key, (kind, payload) in nodes.items() if kind == "profile_factor" and
                                json.loads(payload)["kind"] == "sidereal_position" and json.loads(payload)["subject"] == lord}
                         for name, nodes in (("parashari", parashari_nodes), ("kp", kp_nodes))}
        charts = {name: {key for key, (kind, _payload) in nodes.items() if kind == "profile_chart"}
                  for name, nodes in (("parashari", parashari_nodes), ("kp", kp_nodes))}
        frame = provenance_graph.chart_node(owner, at, "D1").key
        if shared_key not in parashari_nodes or shared_key not in kp_nodes or \
                len(profile_nodes["parashari"]) != 1 or len(profile_nodes["kp"]) != 1 or \
                profile_nodes["parashari"] == profile_nodes["kp"] or charts["parashari"] == charts["kp"] or \
                not all((frame, "derives_from", key) in edges for key, edges in
                        ((next(iter(charts["parashari"])), parashari_edges), (next(iter(charts["kp"])), kp_edges))):
            fail("Gate AF: one body under two profiles is not two profile factors over one underlying factor")
        preserved[f"{lord} under the Lahiri and KP ayanamshas: two profile factors and two profile charts, one underlying "
                  f"factor and one shared chart frame"] = True

        # ---- W6: legacy rows fail closed; a verified recomputation is judged on its own factors
        projected = store.load(parashari_id)
        registered = store.rule_version(projected.rule)
        legacy_id = _ab_plant(store, EvidenceId.from_number(9_000_000_101), projected, registered)
        legacy_status = store.factor_status(legacy_id)
        window = TimingContext(kind=TimingKind.WINDOW, label="a synthetic window", start="2010-01-01", end="2011-01-01")
        dated_id = store.persist(dataclasses.replace(projected, timing=window, provenance=PROVENANCE))
        dated_status = store.factor_status(dated_id)
        if store.load(legacy_id) != projected or legacy_status.complete or "before graph version 2" not in \
                legacy_status.reason or dated_status.complete or "dated" not in dated_status.reason:
            fail("Gate AF: a legacy or dated row does not read as before, reported factor-incomplete")
        preserved["a legacy row reads as before and is reported factor-incomplete; so is a dated row, with its reason"] = True
        candidate = natal.entity_chart(store, owner, at)
        recomputed_id = store.persist(natal.expected_item(owner, at, candidate, projected.rule, legacy_id))
        recomputed = store.factor_status(recomputed_id)
        if not recomputed.complete or recomputed.factors != statuses["parashari"].factors or \
                store.load(recomputed_id).recomputes != legacy_id:
            fail("Gate AF: a verified recomputation of a legacy row is not judged on its own factors")
        preserved["a verified recomputation of a legacy row is factor-complete, not penalized by its predecessor"] = True
        (Path(folder) / "again").mkdir()
        duplicate_store, _owner, duplicate_id, _kp, _fixture = world(Path(folder) / "again")
        if duplicate_store.factor_layer(duplicate_id) != store.factor_layer(parashari_id):
            fail("Gate AF: an identical item in another store does not record an identical factor layer")
        duplicate_store.close()
        preserved["an identical item records an identical factor layer (deterministic)"] = True

        # ---- refusals: forged factor rows, nodes and edges (W4)
        forged_store = EvidenceStore(Path(folder) / "forged.sqlite", natal_verifier=natal.verify_natal_item,
                                     kp_verifier=kp_natal.verify_kp_item)
        forged_store.register_rule(pinned.rule_version(RuleId.from_number(1), 1, "base"))
        forged_store.entities.persist(_z_person(_z_chart("natal", Z_FIRING)))
        true_set = statuses["parashari"].factors
        variants = {
            "missing": factors_model.factor_set(true_set.profile, [(factor.kind, factor.subject)
                                                                    for factor in true_set.profile_factors[1:]]),
            "extra": factors_model.factor_set(true_set.profile, [(factor.kind, factor.subject) for factor in
                                                                 true_set.profile_factors] + [("sidereal_position", "Moon"
                                                                 if lord != "Moon" else "Sun")]),
            "substituted": factors_model.factor_set(true_set.profile, [
                (factor.kind, ("Moon" if lord != "Moon" else "Sun") if factor.subject == lord else factor.subject)
                for factor in true_set.profile_factors]),
        }
        forged_ids = {}

        def plant(evidence_id, item, factor_set_value, drop_node=False):
            _ab_plant(forged_store, evidence_id, item, registered)
            forged_store._db.execute("INSERT INTO evidence_factor_sets (evidence_id, payload) VALUES (?, ?)", (
                evidence_id.value, json.dumps(factors_model.factor_set_record(factor_set_value), sort_keys=True,
                                              separators=(",", ":"))))
            nodes, edges = factor_graph.layer(identity, "D1", provenance_graph.input_node(owner, at, candidate).key,
                                              provenance_graph.chart_node(owner, at, "D1").key,
                                              provenance_graph.evidence_node(evidence_id, item).key, factor_set_value)
            for index, (key, (kind, payload)) in enumerate(sorted(nodes.items())):
                if not (drop_node and index == 0):
                    forged_store._db.execute("INSERT OR IGNORE INTO factor_nodes (node_key, kind, payload) VALUES "
                                             "(?, ?, ?)", (key, kind, payload))
            for source, kind, target in edges:
                forged_store._db.execute("INSERT OR IGNORE INTO factor_edges (source_key, kind, target_key) VALUES "
                                         "(?, ?, ?)", (source, kind, target))
            return evidence_id

        # The missing-node case first: a later forged row would record the shared node again.
        missing_node = plant(EvidenceId.from_number(9_000_000_211), projected, true_set, drop_node=True)
        refuses("a factor layer missing a node, read", lambda: forged_store.load(missing_node), "missing or differs")
        for number, (name, forged_set) in enumerate(sorted(variants.items())):
            forged_ids[name] = plant(EvidenceId.from_number(9_000_000_201 + number), projected, forged_set)
            refuses(f"a factor set with a {name} factor, read", lambda evidence_id=forged_ids[name]:
                    forged_store.load(evidence_id), "missing, extra or substituted")
        edged = plant(EvidenceId.from_number(9_000_000_221), projected, true_set)
        stray = factor_graph.layer(identity, "D1", "0" * 64, "0" * 64, provenance_graph.evidence_node(edged, projected).key,
                                   variants["extra"])[1]
        for source, kind, target in stray:
            if target == provenance_graph.evidence_node(edged, projected).key:
                forged_store._db.execute("INSERT OR IGNORE INTO factor_edges (source_key, kind, target_key) VALUES "
                                         "(?, ?, ?)", (source, kind, target))
        refuses("an extra factor edge into an item, read", lambda: forged_store.load(edged), "factor edges into it")
        dated_item = dataclasses.replace(projected, timing=window, provenance=PROVENANCE)
        dated_forged = plant(EvidenceId.from_number(9_000_000_231), dated_item, true_set)
        refuses("a factor set recorded for a dated item, read", lambda: forged_store.load(dated_forged),
                "only for an item an evaluator reports")

        # ---- refusals: an extra dependency into an internal node of a factor-complete item (CEO HOLD H1 on WP-C1)
        internal = {}
        for number, (label, node_kind) in enumerate((("profile factor", "profile_factor"), ("profile chart", "profile_chart"),
                                                     ("underlying factor", "underlying_factor"))):
            (Path(folder) / f"internal{number}").mkdir()
            internal_store, internal_owner, internal_id, _kp_id, _fixture_id = world(Path(folder) / f"internal{number}")
            nodes, _edges = EvidenceStore.factor_layer(internal_store, internal_id)
            node = sorted(key for key, (kind, _payload) in nodes.items() if kind == node_kind)[0]
            foreign = factor_graph.underlying_key(identity, "body.mercury" if lord != "Mercury" else "body.venus")
            internal_store._db.execute("INSERT INTO factor_edges (source_key, kind, target_key) VALUES (?, ?, ?)",
                                       (foreign, "derives_from", node))
            internal[label] = (internal_store, internal_id)
            refuses(f"an extra dependency into a {label} of a factor-complete item, read",
                    lambda pair=internal[label]: pair[0].load(pair[1]), "a missing or an extra dependency")

        # ---- controls: each refusing check, weakened alone
        for label, (internal_store, internal_id) in sorted(internal.items()):
            weakened(f"an extra dependency into a {label} is read without _require_factor_incoming", EvidenceStore,
                     "_require_factor_incoming", lambda self, evidence_id, nodes, edges: None,
                     lambda pair=(internal_store, internal_id): pair[0].factor_status(pair[1]).complete)
        for internal_store, _internal_id in internal.values():
            internal_store.close()
        weakened("an altered vocabulary loads under its own hash as the pin", factors_model, "FACTOR_VOCABULARY_SHA256",
                 hashlib.sha256(altered).hexdigest(), lambda: (lambda place: (
                     (Path(place) / "v.json").write_bytes(altered),
                     factors_model.load_vocabulary(Path(place) / "v.json", factors_model.FACTOR_VOCABULARY_SHA256))[1]
                     is not None)(tempfile.mkdtemp()))
        weakened("an unlisted factor is accepted without the vocabulary check", factors_model, "derives_from",
                 lambda factor: ("body.saturn",), lambda: factors_model.factor_set(
                     "kp_krishnamurti", [("sidereal_position", "Uranus")]).underlying == ("body.saturn",))
        for name in ("missing", "extra", "substituted"):
            weakened(f"a factor set with a {name} factor is read without _require_factors", EvidenceStore,
                     "_require_factors", lambda self, evidence_id, item: None,
                     lambda evidence_id=forged_ids[name]: forged_store.load(evidence_id) == projected)
        weakened("an extra factor edge is read without _require_factors", EvidenceStore, "_require_factors",
                 lambda self, evidence_id, item: None, lambda: forged_store.load(edged) == projected)
        weakened("a factor layer missing a node is read without _require_factors", EvidenceStore, "_require_factors",
                 lambda self, evidence_id, item: None, lambda: forged_store.load(missing_node) == projected)
        weakened("a dated item's factor set is read without _require_factors", EvidenceStore, "_require_factors",
                 lambda self, evidence_id, item: None, lambda: forged_store.load(dated_forged) == dated_item)
        forged_store.close()
        store.close()
    return {"classification": "negative_control", "refusals_verified": len(refused),
            "legitimate_reads_preserved": len(preserved), "controls_rejected": len(controls),
            "refused": sorted(refused), "preserved": sorted(preserved), "controls": sorted(controls),
            "read_set_charts": checked, "parashari_rules": len(parashari_rules), "kp_rules": len(kp_rules)}


import random  # noqa: E402

import engine.convergence.dependencies as convergence_dependencies  # noqa: E402
import engine.convergence.independence as independence  # noqa: E402


def ag_brute(units) -> dict:
    """The independent validator (ADR-0143 V2 to V5), written apart from engine/convergence: every subset by bitmask."""

    complete = sorted([unit for unit in units if unit.dependencies is not None], key=lambda unit: unit.unit)
    count = len(complete)

    def best(admissible):
        top = ()
        for mask in range(1 << count):
            chosen = [complete[index] for index in range(count) if mask >> index & 1]
            if all(admissible(first, second) for index, first in enumerate(chosen) for second in chosen[index + 1:]):
                names = tuple(unit.unit for unit in chosen)
                if len(names) > len(top) or (len(names) == len(top) and names < top):
                    top = names
        return top

    def own_independent(first, second):
        return first.system != second.system and first.origin != second.origin and \
            not (first.dependencies & second.dependencies)

    packing = best(lambda first, second: not (first.dependencies & second.dependencies))
    universe = sorted(set().union(*(unit.dependencies for unit in complete))) if complete else []
    hitting = None
    for mask in range(1, 1 << len(universe)) if complete else ():
        picked = tuple(universe[index] for index in range(len(universe)) if mask >> index & 1)
        if all(set(picked) & unit.dependencies for unit in complete) and \
                (hitting is None or (len(picked), picked) < (len(hitting), hitting)):
            hitting = picked
    classes = {"shared": 0, "independent": 0, "unknown": 0}
    ordered = sorted(units, key=lambda unit: unit.unit)
    for index, first in enumerate(ordered):
        for second in ordered[index + 1:]:
            if first.dependencies is None or second.dependencies is None:
                classes["unknown"] += 1
            elif first.dependencies & second.dependencies:
                classes["shared"] += 1
            elif own_independent(first, second):
                classes["independent"] += 1
            else:
                classes["unknown"] += 1
    by_name = {unit.unit: unit for unit in units}
    unknown = sum(1 for index, first in enumerate(packing) for second in packing[index + 1:]
                  if not own_independent(by_name[first], by_name[second]))
    return {"separation": len(packing), "packing": packing, "independence": len(best(own_independent)),
            "invalidating_set": hitting or (), "pair_classes": tuple(classes.items()), "unknown_in_packing": unknown}


def ag_matching(units) -> int:
    """An independent unit-capacity max-flow (augmenting paths) from factors to single-factor units."""

    edges = {unit.unit: sorted(unit.dependencies) for unit in units if unit.dependencies is not None}
    owner = {}

    def augment(name, seen):
        for factor in edges[name]:
            if factor in seen:
                continue
            seen.add(factor)
            if factor not in owner or augment(owner[factor], seen):
                owner[factor] = name
                return True
        return False

    return sum(1 for name in sorted(edges) if augment(name, set()))


def ag_unit(name, dependencies, system="kp", origin="origin-1", polarity="positive"):
    return independence.SupportUnit(unit=name, members=(name,), system=system, origin=origin, polarity=polarity,
                                    dependencies=None if dependencies is None else frozenset(dependencies))


def ag_agrees(units) -> list:
    """Every disagreement between the computation and the validator on one side, and every broken bound (V2 to V5)."""

    figures = independence.compute(units, independence.Cut.FACTOR)
    expected = ag_brute(units)
    problems = [f"{name}: {getattr(figures, name)!r} != {value!r}" for name, value in expected.items()
                if getattr(figures, name) != value]
    if figures.separation > len(figures.invalidating_set):
        problems.append("S exceeds the minimum hitting set's size")
    if figures.independence > max(figures.separation, 0) or figures.pair_total != len(units) * (len(units) - 1) // 2 or \
            sum(count for _name, count in figures.pair_classes) != figures.pair_total or \
            figures.independence_unestablished is not (figures.unknown_in_packing > 0):
        problems.append("a bound, the pair partition or the flag is broken")
    return problems


def gate_ag_independence_computation():
    """CONVERGENCE WP-C2 (ADR-0143): the exact independence computation (N; S, the maximum set packing; I, the H4-positive
    count; the lexicographically smallest minimum hitting set; exact pair classes) equal to an independent brute-force
    validator on hand-built and random batteries; incomplete units never raising S or I; correlation refused; each polarity
    alone; support units from checked store reads, recomputations, derivations and duplicates merged; the profile-separated
    shared root. Each refusing check, weakened alone, admits what it refuses (V1 to V13)."""

    refused, controls, preserved = {}, {}, {}
    Refusal = (independence.IndependenceError, StoreError, ValueError)

    def refuses(label, action, reason):
        try:
            action()
        except Refusal as exc:
            if reason not in str(exc):
                fail(f"Gate AG: {label} was refused for another reason: {exc}")
            refused[label] = True
            return
        fail(f"Gate AG: not refused: {label}")

    def weakened(label, owner, name, replacement, action):
        original = getattr(owner, name)
        setattr(owner, name, replacement)
        try:
            outcome = action()
        except Refusal as exc:
            fail(f"Gate AG control {label!r} still refused, so the weakened check is not the one that refuses: {exc}")
        finally:
            setattr(owner, name, original)
        if not outcome:
            fail(f"Gate AG control {label!r} did not admit the violation")
        controls[label] = True

    # ---- V1: isolation
    allowed = ("engine.evidence", "engine.convergence")
    for path in sorted((ROOT / "engine" / "convergence").glob("*.py")):
        imports = ad_imports(path.relative_to(ROOT).as_posix())
        if any(name.startswith("engine.") and not name.startswith(allowed) for name in imports):
            fail(f"Gate AG: {path.name} imports outside engine.evidence: {sorted(imports)}")
    preserved["engine/convergence imports only engine.evidence and the standard library"] = True

    # ---- V2 to V5: hand-built families with known answers, against the validator
    families = {
        "shared required factor (Jupiter and Saturn; Venus and Saturn)": (
            [ag_unit("A", {"jupiter", "saturn"}), ag_unit("B", {"venus", "saturn"})], 1, ("saturn",)),
        "a fan from one factor": ([ag_unit("A", {"m", "x"}), ag_unit("B", {"m", "y"}), ag_unit("C", {"m", "z"})], 1, ("m",)),
        "two disjoint chains": ([ag_unit("A", {"a", "b"}), ag_unit("B", {"c", "d"})], 2, ("a", "c")),
        "a diamond": ([ag_unit("A", {"a", "b"}), ag_unit("B", {"b", "c"}), ag_unit("C", {"c", "d"}),
                       ag_unit("D", {"d", "a"})], 2, ("a", "c")),
        "a chain of three": ([ag_unit("A", {"a", "b"}), ag_unit("B", {"b", "c"}), ag_unit("C", {"c", "d"})], 2, ("a", "c")),
    }
    for label, (units, separation, hitting) in families.items():
        figures = independence.compute(units, independence.Cut.FACTOR)
        if ag_agrees(units) or (figures.separation, figures.invalidating_set) != (separation, hitting):
            fail(f"Gate AG: {label}: S {figures.separation}, hitting set {figures.invalidating_set}")
    preserved["hand-built families (shared required factor S 1 {saturn}; fan; disjoint; diamond; chain, hitting set {a, c}) equal the "
              "validator and their known answers"] = True
    generator = random.Random(20261202)
    battery = 0
    for _case in range(240):
        universe = [f"f{index}" for index in range(generator.randint(2, 9))]
        units = [ag_unit(f"U{index:02d}", None if generator.random() < 0.15 else set(generator.sample(
            universe, generator.randint(1, min(4, len(universe))))), generator.choice(("kp", "parashari")),
            generator.choice(("origin-1", "origin-2"))) for index in range(generator.randint(1, 8))]
        problems = ag_agrees(units)
        if problems:
            fail(f"Gate AG: random case {_case} disagrees with the validator: {problems[:3]}")
        complete = [unit for unit in units if unit.dependencies is not None]
        if complete:
            alone = independence.compute(complete, independence.Cut.FACTOR)
            figures = independence.compute(units, independence.Cut.FACTOR)
            if (alone.separation, alone.independence) != (figures.separation, figures.independence):
                fail(f"Gate AG: random case {_case}: an incomplete unit changed S or I")
        battery += 1
    preserved[f"{battery} deterministic random families: S, I, the hitting set, pair classes and K equal the validator; "
              f"incomplete units never change S or I"] = True
    singles = [ag_unit(f"U{index}", {f"f{index % 4}"}) for index in range(7)]
    if not independence.compute(singles, independence.Cut.FACTOR).separation == ag_matching(singles) == 4:
        fail("Gate AG: on single-factor cases, max-flow does not equal the packing")
    preserved["single-factor cases: an independent max-flow equals the packing"] = True
    unavailable = independence.compute([ag_unit("A", None), ag_unit("B", None)], independence.Cut.FACTOR)
    if (unavailable.separation, unavailable.independence, unavailable.items, unavailable.unavailable) != (0, 0, 2, ("A", "B")):
        fail("Gate AG: an all-incomplete side does not give S = I = 0 with its units reported unavailable")
    preserved["an all-incomplete side gives S = I = 0, with N and the unavailable units reported"] = True
    pair = independence.compute([ag_unit("A", {"a"}, "kp", "origin-1"), ag_unit("B", {"b"}, "parashari", "origin-2")],
                                independence.Cut.FACTOR)
    same_origin = independence.compute([ag_unit("A", {"a"}, "kp"), ag_unit("B", {"b"}, "parashari")],
                                       independence.Cut.FACTOR)
    if (pair.independence, pair.independence_unestablished) != (2, False) or \
            (same_origin.separation, same_origin.independence, same_origin.independence_unestablished) != (2, 1, True):
        fail("Gate AG: I is not H4-positive only, or the flag is not raised on UNKNOWN pairs")
    preserved["I counts only H4-positive pairs: one shared origin keeps I at 1 and raises the flag, with S at 2"] = True

    # ---- refusals: the computation's inputs
    refuses("a correlation input", lambda: independence.compute(families["two disjoint chains"][0],
                                                                independence.Cut.FACTOR, correlations=(("A", "B", 0.9),)),
            "correlation input is refused")
    refuses("a null measured correlation", lambda: independence.compute(
        families["two disjoint chains"][0], independence.Cut.FACTOR, correlations=(("A", "B", 0.0),)),
        "correlation input is refused")
    mixed = [ag_unit("A", {"a"}), ag_unit("B", {"b"}, polarity="negative")]
    refuses("one side mixing polarities", lambda: independence.compute(mixed, independence.Cut.FACTOR), "one polarity")
    many = [ag_unit(f"U{index:02d}", {f"f{index}"}) for index in range(17)]
    refuses("more than sixteen units", lambda: independence.compute(many, independence.Cut.FACTOR),
            "more than 16 units")
    wide = [ag_unit(f"U{index:02d}", {f"f{index}a", f"f{index}b", f"f{index}c"}) for index in range(14)]
    refuses("a dependency universe above forty", lambda: independence.compute(wide, independence.Cut.FACTOR),
            "universe above 40")
    deep = [ag_unit(f"U{index:02d}", {f"f{index}a", f"f{index}b"}) for index in range(16)]
    refuses("a hitting-set search above its exact bound", lambda: independence.compute(deep, independence.Cut.FACTOR),
            "exact search bound")
    refuses("a unit listed twice", lambda: independence.compute([ag_unit("A", {"a"}), ag_unit("A", {"b"})],
                                                                independence.Cut.FACTOR), "appears once")
    def path_count_detected():
        and_case = families["shared required factor (Jupiter and Saturn; Venus and Saturn)"][0]
        if ag_matching(and_case) != ag_brute(and_case)["separation"]:
            raise ValueError("validator disagrees: a path count gives 2 where the packing is 1")
        return True

    refuses("a path count in place of the packing", path_count_detected, "validator disagrees")

    # ---- store-backed units (V9, V10)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        at = ChartReference(1, "natal")
        store = EvidenceStore(Path(folder) / "evidence.sqlite", natal_verifier=natal.verify_natal_item,
                              kp_verifier=kp_natal.verify_kp_item)
        store.register_rule(rule_registry.pinned().rule_version(RuleId.from_number(1), 1, "base"))
        store.register_rule(rule_registry.kp_verified().rule_version(RuleId.from_number(13), 2, "kp-reader-iv"))
        owner = store.entities.persist(_z_person(_z_chart("natal", Z_FIRING)))
        parashari_chart = natal.kernel_chart(natal.entity_chart(store, owner, at))
        parashari_id = natal.project(store, interpretation.apply_rule(parashari_chart, RuleId.from_number(1), 1).records[0],
                                     parashari_chart, owner, at)
        kp_chart_value = kp_natal.kernel_chart(kp_natal.entity_chart(store, owner, at))
        kp_id = kp_natal.project_kp(store, kp_application.apply_kp_verified(kp_chart_value, RuleId.from_number(13), 2)
                                    .records[0], kp_chart_value, owner, at)
        figures = {}
        for cut in independence.Cut:
            units = convergence_dependencies.support_units(store, (parashari_id, kp_id), cut)
            figures[cut] = independence.compute(units, cut)
        shared = set(convergence_dependencies.item_dependencies(store, parashari_id, independence.Cut.FACTOR)) & \
            set(convergence_dependencies.item_dependencies(store, kp_id, independence.Cut.FACTOR))
        if any((result.units, result.separation, result.independence) != (2, 1, 1) for result in figures.values()) or \
                not set(figures[independence.Cut.FACTOR].invalidating_set) <= shared or not shared:
            fail(f"Gate AG: a Parashari and a KP item reading one planet on one chart are not one line: {figures}")
        preserved["profile-separated shared root: a Parashari and a KP item on one chart give S 1 at both cuts, I 1, and "
                  "a hitting set of shared underlying factors"] = True
        graph_nodes = {node.kind: node.key for node in store.item_graph(parashari_id).nodes
                       if node.kind in (provenance_graph.NodeKind.INPUT, provenance_graph.NodeKind.DERIVED_CHART,
                                        provenance_graph.NodeKind.RULE)}
        factor_cut = convergence_dependencies.item_dependencies(store, parashari_id, independence.Cut.FACTOR)
        chart_cut = convergence_dependencies.item_dependencies(store, parashari_id, independence.Cut.CHART)
        profile_charts = {key for key, (kind, _payload) in EvidenceStore.factor_layer(store, parashari_id)[0].items()
                          if kind == "profile_chart"}
        if graph_nodes[provenance_graph.NodeKind.RULE] not in factor_cut or \
                {graph_nodes[provenance_graph.NodeKind.INPUT], graph_nodes[provenance_graph.NodeKind.DERIVED_CHART]} & \
                factor_cut or chart_cut != factor_cut | {graph_nodes[provenance_graph.NodeKind.INPUT],
                                                         graph_nodes[provenance_graph.NodeKind.DERIVED_CHART]} | \
                profile_charts | {convergence_dependencies.shared_origin_dependency(store.load(parashari_id))}:
            fail("Gate AG: the factor cut does not hold the rule and underlying factors only, or the chart cut does not "
                 "add exactly the origin, chart frame, profile charts and the entity's shared origin")
        preserved["the factor cut holds the underlying factors and the rule; the chart cut adds exactly the origin, the "
                  "chart frame, the profile charts and the entity's shared origin"] = True
        projected = store.load(parashari_id)
        registered = store.rule_version(projected.rule)
        legacy_id = _ab_plant(store, EvidenceId.from_number(9_000_000_301), projected, registered)
        candidate = natal.entity_chart(store, owner, at)
        recomputed_id = store.persist(natal.expected_item(owner, at, candidate, projected.rule, legacy_id))
        duplicate_id = store.persist(natal.expected_item(owner, at, candidate, projected.rule))
        merged = convergence_dependencies.support_units(store, (legacy_id, recomputed_id), independence.Cut.FACTOR)
        # A recomputation onto a revised entity record is not a duplicate (its chart reference differs): only the
        # recomputation link can make it one unit with its legacy predecessor.
        store.entities.append_revision(owner, _z_person(_z_chart("natal", Z_FIRING)), "a recorded correction (synthetic)")
        revised_at = ChartReference(2, "natal")
        revised_id = store.persist(natal.expected_item(owner, revised_at, natal.entity_chart(store, owner, revised_at),
                                                       projected.rule, legacy_id))
        linked = convergence_dependencies.support_units(store, (legacy_id, revised_id), independence.Cut.FACTOR)
        if len(linked) != 1 or linked[0].dependencies is None or len(linked[0].members) != 2:
            fail("Gate AG: a recomputation onto a revised record is not one complete unit with its legacy predecessor")
        # CEO HOLD on WP-C2: a KP item on revision 1 and the revised Parashari item on revision 2 are one entity's evidence.
        across = convergence_dependencies.support_units(store, (kp_id, legacy_id, revised_id), independence.Cut.FACTOR)
        across_figures = independence.compute(across, independence.Cut.FACTOR)
        if across_figures.independence != 1 or len({unit.origin for unit in across}) != 1 or \
                dict(across_figures.pair_classes)["independent"] != 0:
            fail(f"Gate AG: two revisions of one entity are classed independent: {across_figures}")
        preserved["two revisions of one entity are never independent: a KP item on revision 1 and a revised Parashari "
                  "item on revision 2 give I 1, with S counting the revision-specific factor nodes as the upper bound"] = True
        # CEO HOLD H2 on WP-C2: at the chart cut, every natal unit of one entity shares an origin, across revisions.
        shared_origin = f"origin:entity:{owner.value}"
        chart_across = independence.compute(convergence_dependencies.support_units(
            store, (kp_id, legacy_id, revised_id), independence.Cut.CHART), independence.Cut.CHART)
        if (chart_across.units, chart_across.separation, chart_across.independence, chart_across.invalidating_set,
                dict(chart_across.pair_classes)["shared"]) != (2, 1, 1, (shared_origin,), 1):
            fail(f"Gate AG: one entity's units on two revisions do not share an origin at the chart cut: {chart_across}")
        preserved["the chart cut across revisions: a KP item on revision 1 and a revised Parashari item on revision 2 give "
                  "S 1, I 1, a SHARED pair and the entity's shared origin as the single invalidating dependency"] = True
        weakened("one entity's revisions are separated at the chart cut without the shared origin", convergence_dependencies,
                 "shared_origin_dependency", lambda item: f"origin:{item.entity.value}:{item.chart.entity_revision}",
                 lambda: independence.compute(convergence_dependencies.support_units(
                     store, (kp_id, legacy_id, revised_id), independence.Cut.CHART), independence.Cut.CHART)
                 .separation == 2)
        weakened("two revisions of one entity are independent with a revision-specific origin", convergence_dependencies,
                 "unit_origin", lambda item: f"{item.entity.value}:{item.chart.entity_revision}",
                 lambda: independence.compute(convergence_dependencies.support_units(
                     store, (kp_id, legacy_id, revised_id), independence.Cut.FACTOR), independence.Cut.FACTOR)
                 .independence == 2)
        legacy_alone = convergence_dependencies.support_units(store, (legacy_id,), independence.Cut.FACTOR)
        duplicates = convergence_dependencies.support_units(store, (parashari_id, duplicate_id), independence.Cut.FACTOR)
        if len(merged) != 1 or merged[0].dependencies is None or len(merged[0].members) != 2 or \
                legacy_alone[0].dependencies is not None or len(duplicates) != 1 or \
                independence.compute(legacy_alone, independence.Cut.FACTOR).separation != 0:
            fail("Gate AG: a recomputation or a duplicate is not one unit, or a legacy row is not unavailable")
        preserved["a verified recomputation and its legacy row are one complete unit, also across an entity revision; a "
                  "duplicate is one unit; a legacy row alone is unavailable (S 0)"] = True
        again = convergence_dependencies.support_units(store, (parashari_id, kp_id), independence.Cut.FACTOR)
        if again != convergence_dependencies.support_units(store, (parashari_id, kp_id), independence.Cut.FACTOR) or \
                independence.compute(again, independence.Cut.FACTOR) != figures[independence.Cut.FACTOR]:
            fail("Gate AG: identical inputs do not give identical units and figures")
        preserved["determinism: identical inputs give identical units and figures"] = True
        refuses("a side read from something other than an evidence store", lambda: convergence_dependencies.support_units(
            object(), (parashari_id,), independence.Cut.FACTOR), "only from an evidence store")
        store.close()

    # ---- controls: each refusing check, weakened alone
    weakened("a correlation input is accepted without require_structural", independence, "require_structural",
             lambda correlations: None, lambda: independence.compute(families["two disjoint chains"][0],
                                                                     independence.Cut.FACTOR,
                                                                     correlations=(("A", "B", 0.0),)).separation == 2)
    weakened("a mixed-polarity side is computed without require_one_polarity", independence, "require_one_polarity",
             lambda units: None, lambda: independence.compute(mixed, independence.Cut.FACTOR).units == 2)
    weakened("seventeen units are computed without require_bounds", independence, "require_bounds",
             lambda units, universe: None, lambda: independence.compute(many, independence.Cut.FACTOR).separation == 17)
    weakened("a unit listed twice is computed without require_side", independence, "require_side", lambda units: None,
             lambda: independence.compute([ag_unit("A", {"a"}), ag_unit("A", {"b"})], independence.Cut.FACTOR) is not None)
    return {"classification": "negative_control", "refusals_verified": len(refused),
            "legitimate_reads_preserved": len(preserved), "controls_rejected": len(controls),
            "refused": sorted(refused), "preserved": sorted(preserved), "controls": sorted(controls),
            "random_battery": battery}


import engine.convergence.claims as convergence_claims  # noqa: E402
import engine.convergence.explanation as convergence_explanation  # noqa: E402
import engine.convergence.result as convergence_result  # noqa: E402

#: The fixture rules gate AH projects, by (RUL number, version, variant): RUL 1 and RUL 3 (Parashari) and RUL 11 and RUL 12
#: (KP) are synthetic and carry claims; RUL 13 version 2 is genuine (ADR-0139 s14) and carries none.
AH_RULES = ((1, 1, "base"), (3, 1, "reading-a"), (3, 1, "reading-b"), (11, 1, "base"), (12, 1, "base"),
            (13, 2, "kp-reader-iv"))
#: A chart on which RUL 1 fires and the KP fixture reading is PROMISED (RUL 11 fires, RUL 12 does not); synthetic.
AH_PROMISED = "1990-02-09T18:20:00"
#: Words a result's own sentences never use: the explanation's two fixed limitation texts state their absence.
AH_FORBIDDEN = re.compile(r"confiden|predict|probab|likel|score|accura|perform|percent|%", re.IGNORECASE)
AH_PROPOSITION = "synthetic.proposition-a"


def ah_store(path: Path) -> EvidenceStore:
    store = EvidenceStore(path, natal_verifier=natal.verify_natal_item, kp_verifier=kp_natal.verify_kp_item)
    for number, version, variant in AH_RULES:
        rule = RuleId.from_number(number)
        store.register_rule(rule_registry.for_evidence(rule, version, variant).rule_version(rule, version, variant))
    return store


def ah_project(store, owner, at=None) -> dict:
    """Every fired record of the AH rules on the owner's chart, projected: {(number, version, variant): EvidenceId}."""

    at = ChartReference(1, "natal") if at is None else at
    chart = natal.kernel_chart(natal.entity_chart(store, owner, at))
    found = {}
    for number in (1, 3):
        for record in interpretation.apply_rule(chart, RuleId.from_number(number), 1).records:
            if record.fired:
                found[(number, 1, record.variant)] = natal.project(store, record, chart, owner, at)
    kp_value = kp_natal.kernel_chart(kp_natal.entity_chart(store, owner, at))
    for number, version, apply in ((11, 1, kp_application.apply_kp_rule), (12, 1, kp_application.apply_kp_rule),
                                   (13, 2, kp_application.apply_kp_verified)):
        for record in apply(kp_value, RuleId.from_number(number), version).records:
            if record.fired:
                found[(number, version, record.variant)] = kp_natal.project_kp(store, record, kp_value, owner, at)
    return found


def ah_shape(figures) -> tuple:
    """A side's figures without its entity-specific names: two entities' identical charts have the same shape."""

    return (figures.cut, figures.items, figures.units, figures.separation, figures.independence,
            len(figures.invalidating_set), figures.pair_classes, figures.unknown_in_packing,
            figures.independence_unestablished)


def ah_publication(folder: Path, name: str, change) -> tuple:
    """A forged claim publication: the pinned one, changed by `change`, written with its own hash."""

    data = json.loads(convergence_claims.CLAIM_PUBLICATION_PATH.read_bytes())
    change(data)
    raw = json.dumps(data, indent=1, sort_keys=True).encode("utf-8")
    path = folder / name
    path.write_bytes(raw)
    return path, hashlib.sha256(raw).hexdigest()


def ah_key(kind: str, **identity) -> str:
    """A node key, transcribed apart from the engine: SHA-256 of the canonical kind and identity."""

    return hashlib.sha256(json.dumps({"identity": identity, "kind": kind}, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=True).encode("ascii")).hexdigest()


def ah_underlying(reads) -> set:
    """The underlying factors of a read-set, by the gate's own table (a lunar node is one body; a cusp is two angles)."""

    found = set()
    for kind, subject in reads:
        if kind == "ascendant_sign":
            found.add("angle.ascendant")
        elif kind == "placidus_cusp":
            found |= {"angle.ascendant", "angle.midheaven"}
        else:
            found.add("body.lunar_node" if subject in ("Rahu", "Ketu") else f"body.{subject.lower()}")
    return found


def ah_dependencies(store, owner, identity: tuple, cut) -> dict:
    """{key: (kind, name)} for one AH fixture item on the Z_FIRING chart, built from the gate's own read-set validator
    (gate AF's, written apart from the evaluators) and its own transcription of every node identity."""

    number, version, variant = identity
    published = rule_registry.for_evidence(RuleId.from_number(number), version, variant).lookup(
        RuleId.from_number(number), version, variant)
    if number in (11, 12):
        reads, profile = af_kp_reads(kp_application.KpSyntheticChart(_ad_origin(Z_FIRING), DataClass.SYNTHETIC).chart()), \
            "kp_krishnamurti"
    else:
        chart = natal.kernel_chart(_z_chart("natal", Z_FIRING)).chart()
        reads, profile = set().union(*(af_parashari_reads(condition, chart) for condition in (
            published.condition, *published.activation_conditions))), "parashari_lahiri"
    base = {"entity": owner.value, "entity_revision": 1, "chart_label": "natal"}
    place = f"{owner.value} revision 1, chart natal"
    spec = store.rule_version(RuleReference(rule=RuleId.from_number(number), version=version, variant=variant)).spec
    found = {ah_key("underlying_factor", **base, factor=name): ("underlying_factor", f"{name} ({place})")
             for name in ah_underlying(reads)}
    found[ah_key("rule", rule=f"RUL-{number:06d}", version=version, variant=variant, content_hash=published.content_hash,
                 knowledge_snapshot_hash=spec.knowledge_snapshot_hash)] = ("rule", f"RUL-{number:06d} v{version} {variant}")
    if cut is independence.Cut.CHART:
        found[ah_key("input", **base, local_datetime=Z_FIRING, timezone="UTC", timezone_source="synthetic fixture",
                     latitude=13.0827, longitude=80.2707, precision="second", origin_certainty="reported")] = (
            "birth_input", f"recorded birth input ({place})")
        found[ah_key("derived_chart", **base, varga="D1")] = ("chart_frame", f"chart frame ({place})")
        found[ah_key("profile_chart", **base, varga="D1", profile=profile)] = ("profile_chart", f"{profile} D1 ({place})")
        found[f"origin:entity:{owner.value}"] = ("shared_origin", f"shared origin of {owner.value}")
    return found


#: Every field of a result, of a side's figures and of a unit, stated here apart from the engine (CE9, CE11).
AH_RESULT_FIELDS = ("specification", "decision", "algorithm", "mode", "entity", "chart_label", "proposition", "cut", "support",
                    "opposition", "label", "answer", "disagreement", "excluded", "birth_data_certainty", "btr", "identity")
AH_FIGURE_FIELDS = ("cut", "polarity", "items", "units", "unavailable", "separation", "independence", "packing",
                    "invalidating_set", "pair_classes", "pair_total", "unknown_in_packing", "independence_unestablished")


def ah_plain(value):
    """A frozen value as canonical JSON data: every field of a dataclass or tuple, by the gate's own reading."""

    if isinstance(value, independence.Cut):
        return value.value
    if isinstance(value, tuple):
        return [ah_plain(item) for item in value]
    return value


def ah_record(result) -> dict:
    """The result's canonical record, transcribed apart from the engine's result_record."""

    def side(found):
        if found is None:
            return None
        return {"polarity": found.polarity,
                "figures": {name: ah_plain(getattr(found.figures, name)) for name in AH_FIGURE_FIELDS},
                "units": [{name: ah_plain(getattr(unit, name)) for name in ("unit", "members", "system", "rules", "dependencies")}
                          for unit in found.units],
                "dependencies": [[entry.key, entry.kind, entry.name] for entry in found.dependencies],
                "sharing": [[pair.first, pair.second, pair.relation, ah_plain(pair.shared)] for pair in found.sharing]}

    record = {name: ah_plain(getattr(result, name)) for name in AH_RESULT_FIELDS}
    record["support"], record["opposition"] = side(result.support), side(result.opposition)
    record["disagreement"] = [[pair.polarity, pair.first, pair.second, pair.answer, pair.reason] for pair in result.disagreement]
    return record


def ah_identity(store, result, items, compared) -> str:
    """The identity, transcribed apart from the engine: every element of DP-043 s5 (CE11)."""

    records, pins, versions, graph = {}, set(), {}, set()
    for value in items:
        item = store.load(value)
        records[value.value] = hashlib.sha256(json.dumps(evidence_store_module.item_to_record(value, item), sort_keys=True,
                                                         separators=(",", ":")).encode("utf-8")).hexdigest()
        pins.add(store.rule_version(item.rule).spec.knowledge_snapshot_hash)
    for value in compared:
        versions[value.value] = 2
        recorded = store.item_graph(value)
        nodes, edges = store.factor_layer(value)
        graph |= {node.key for node in recorded.nodes} | set(nodes) | {" ".join(edge) for edge in edges} | {
            f"{edge.source.key} {edge.kind.value} {edge.target.key}" for edge in recorded.edges}
    covered = {**ah_record(result), "identity": "", "inputs": {
        "records": records, "graph_versions": versions, "graph_keys": sorted(graph), "rule_publication_pins": sorted(pins),
        "claim_publication_pin": convergence_claims.CLAIM_PUBLICATION_SHA256,
        "factor_vocabulary_pin": factors_model.FACTOR_VOCABULARY_SHA256}}
    return hashlib.sha256(json.dumps(covered, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def gate_ah_convergence_result():
    """CONVERGENCE WP-C3 (ADR-0146): claims from a pinned publication, bound by rule identity and content hash, genuine ones
    only when owner-approved (none in V1); the result over checked reads, refusing items outside its reading scope,
    excluding the other mode and listing every item not compared; each polarity computed alone; disagreement capability per
    pair; the V1 vocabulary with strong convergence refused; the certainty qualifier; BTR absent; a deterministic identity;
    the explanation from the result only. Each refusing check, weakened alone, admits what it refuses (Y1 to Y14)."""

    refused, controls, preserved = {}, {}, {}
    Refusal = (convergence_result.ConvergenceError, convergence_claims.ClaimError, independence.IndependenceError,
               StoreError, ValueError)
    Cut, Mode, Label = independence.Cut, convergence_result.Mode, convergence_result.Label

    def refuses(label, action, reason):
        try:
            action()
        except Refusal as exc:
            if reason not in str(exc):
                fail(f"Gate AH: {label} was refused for another reason: {exc}")
            refused[label] = True
            return
        fail(f"Gate AH: not refused: {label}")

    def weakened(label, owner, name, replacement, action):
        original = getattr(owner, name)
        setattr(owner, name, replacement)
        try:
            outcome = action()
        except Refusal as exc:
            fail(f"Gate AH control {label!r} still refused, so the weakened check is not the one that refuses: {exc}")
        finally:
            setattr(owner, name, original)
        if not outcome:
            fail(f"Gate AH control {label!r} did not admit the violation")
        controls[label] = True

    # ---- Y13: isolation
    allowed = ("engine.evidence", "engine.convergence")
    for path in sorted((ROOT / "engine" / "convergence").glob("*.py")):
        imports = ad_imports(path.relative_to(ROOT).as_posix())
        if any(name.startswith("engine.") and not name.startswith(allowed) for name in imports):
            fail(f"Gate AH: {path.name} imports outside engine.evidence: {sorted(imports)}")
    preserved["engine/convergence (claims, result, explanation) imports only engine.evidence and the standard library"] = True

    # ---- Y1: the pinned claim publication
    published = convergence_claims.load_claims()
    raw = convergence_claims.CLAIM_PUBLICATION_PATH.read_bytes()
    if hashlib.sha256(raw).hexdigest() != convergence_claims.CLAIM_PUBLICATION_SHA256 or len(published) != 5 or \
            convergence_claims.OWNER_APPROVED_GENUINE != frozenset() or any(
                rule_registry.for_evidence(entry.rule, entry.version, entry.variant).lookup(
                    entry.rule, entry.version, entry.variant).synthetic is not True for entry in published.values()):
        fail("Gate AH: the claim publication is not the pinned five synthetic claims, with no genuine claim approved")
    if {(key[0].number, key[1], key[2]): entry.claim.proposition for key, entry in published.items()} != {
            (1, 1, "base"): AH_PROPOSITION, (3, 1, "reading-b"): AH_PROPOSITION, (11, 1, "base"): AH_PROPOSITION,
            (12, 1, "base"): AH_PROPOSITION, (3, 1, "reading-a"): "synthetic.proposition-b"}:
        fail("Gate AH: the published claims are not the five frozen by ADR-0146 s2")
    bound_entry = published[(RuleId.from_number(1), 1, "base")]
    if convergence_claims.claim_of(RuleId.from_number(1), 1, "base", bound_entry.content_hash) != bound_entry.claim or \
            convergence_claims.claim_of(RuleId.from_number(1), 1, "base", "0" * 64) is not None or \
            convergence_claims.claim_of(RuleId.from_number(2), 1, "base", bound_entry.content_hash) is not None:
        fail("Gate AH: a claim is read for another content hash or an unclaimed rule")
    preserved["the pinned claim publication holds the five synthetic claims frozen by ADR-0146 s2, each read only for its "
              "published rule's content hash; no genuine claim is approved"] = True

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder_name:
        folder = Path(folder_name)
        altered = folder / "altered.json"
        altered.write_bytes(raw + b"\n")
        refuses("an altered claim publication", lambda: convergence_claims.load_claims(altered),
                "do not match the pinned hash")
        if len(convergence_claims.load_claims(altered, hashlib.sha256(raw + b"\n").hexdigest())) != 5:
            fail("Gate AH: the altered publication is not refused by its pin alone")
        controls["the altered publication loads under its own pin, so the pin is what refuses it"] = True

        def unlisted(data):
            data["claims"][0]["proposition"] = "synthetic.proposition-z"

        def unbound(data):
            data["claims"][0]["content_hash"] = "0" * 64

        def unpublished(data):
            data["claims"][0]["version"] = 9

        def duplicate(data):
            data["claims"].append(dict(data["claims"][0]))

        genuine_rule = rule_registry.for_evidence(RuleId.from_number(13), 2, "kp-reader-iv").lookup(
            RuleId.from_number(13), 2, "kp-reader-iv")

        def genuine(data):
            data["claims"].append({**data["claims"][3], "rule": 13, "version": 2, "variant": "kp-reader-iv",
                                   "content_hash": genuine_rule.content_hash})

        forged = {name: ah_publication(folder, f"{name}.json", change) for name, change in (
            ("unlisted", unlisted), ("unbound", unbound), ("unpublished", unpublished), ("duplicate", duplicate),
            ("genuine", genuine))}
        refuses("an unlisted proposition, under its own pin", lambda: convergence_claims.load_claims(*forged["unlisted"]),
                "closed V1 vocabulary")
        refuses("a claim bound to another content hash, under its own pin",
                lambda: convergence_claims.load_claims(*forged["unbound"]), "another content hash")
        refuses("a claim on an unpublished rule version, under its own pin",
                lambda: convergence_claims.load_claims(*forged["unpublished"]), "names a published rule version")
        refuses("two claims on one rule version, under its own pin",
                lambda: convergence_claims.load_claims(*forged["duplicate"]), "carries one claim")
        refuses("a genuine rule's claim not approved by the owner, under its own pin",
                lambda: convergence_claims.load_claims(*forged["genuine"]), "needs the owner's approval")
        weakened("an unlisted proposition loads without require_vocabulary", convergence_claims, "require_vocabulary",
                 lambda claim: None, lambda: len(convergence_claims.load_claims(*forged["unlisted"])) == 5)
        weakened("an unbound claim loads without require_bound", convergence_claims, "require_bound",
                 lambda entry: rule_registry.for_evidence(entry.rule, entry.version, entry.variant).lookup(
                     entry.rule, entry.version, entry.variant),
                 lambda: len(convergence_claims.load_claims(*forged["unbound"])) == 5)
        weakened("an unapproved genuine claim loads without require_approved", convergence_claims, "require_approved",
                 lambda entry, rule: None, lambda: len(convergence_claims.load_claims(*forged["genuine"])) == 6)

        # ---- the store-backed analyses
        store = ah_store(folder / "evidence.sqlite")
        at = ChartReference(1, "natal")
        owner = store.entities.persist(_z_person(_z_chart("natal", Z_FIRING)))
        ids = ah_project(store, owner)
        if sorted(ids) != sorted(AH_RULES):
            fail(f"Gate AH: on the mixed fixture chart, not every AH rule fired: {sorted(ids)}")
        all_ids = tuple(ids.values())
        positive_ids = {ids[(1, 1, "base")], ids[(11, 1, "base")]}
        negative_ids = {ids[(3, 1, "reading-b")], ids[(12, 1, "base")]}
        conflict = convergence_result.converge(store, all_ids, owner, "natal", AH_PROPOSITION, Cut.FACTOR, Mode.SYNTHETIC)

        # Y4, Y5: conflict, each side computed alone and never netted
        sides = {"positive": (conflict.support, positive_ids), "negative": (conflict.opposition, negative_ids)}
        for polarity, (side, expected) in sides.items():
            alone = independence.compute(convergence_dependencies.support_units(store, tuple(sorted(
                expected, key=lambda value: value.value)), Cut.FACTOR), Cut.FACTOR)
            if side is None or side.polarity != polarity or side.figures != alone or \
                    {EvidenceId(member) for unit in side.units for member in unit.members} != expected or \
                    {unit.system for unit in side.units} != {"kp", "parashari"}:
                fail(f"Gate AH: the {polarity} side is not its own items' WP-C2 figures: {side}")
        if conflict.label != Label.CONFLICT.value or conflict.mode != "synthetic" or \
                not conflict.answer.startswith("Both polarities are supported"):
            fail(f"Gate AH: a mixed chart is not a conflict reported on both sides: {conflict.label}")
        preserved["conflict: on the mixed chart, the positive (RUL 1, RUL 11) and negative (RUL 3 reading-b, RUL 12) sides "
                  "are each their own items' WP-C2 figures, reported side by side and never netted"] = True
        figures = conflict.support.figures
        if (figures.items, figures.units, figures.separation, figures.independence, figures.cut) != (2, 2, 1, 1, Cut.FACTOR) or \
                not figures.invalidating_set or dict(figures.pair_classes)["shared"] != 1 or \
                figures.independence_unestablished:
            fail(f"Gate AH: the support side's figures are not N 2, S 1, I 1, a shared pair: {figures}")
        preserved["Y5: each side carries N, the bound pair (I 1 <= S 1), the cut, the minimal invalidating set, the pair "
                  "classes and the flag"] = True

        # Y2, Y3: exclusions, each listed with its reason
        excluded = dict(conflict.excluded)
        if excluded != {ids[(3, 1, "reading-a")].value: "not compared: its claim is 'synthetic.proposition-b', not "
                                                         "'synthetic.proposition-a'",
                        ids[(13, 2, "kp-reader-iv")].value: "a genuine item is excluded from a synthetic analysis"}:
            fail(f"Gate AH: the synthetic analysis does not list the incompatible and genuine items: {excluded}")
        preserved["Y2, Y3: an item claiming another proposition is listed as not compared, and a genuine item is excluded "
                  "from a synthetic analysis, each with its reason"] = True
        projected = store.load(ids[(1, 1, "base")])
        window = TimingContext(kind=TimingKind.WINDOW, label="a synthetic window", start="2010-01-01", end="2011-01-01")
        dated_id = store.persist(dataclasses.replace(projected, timing=window, provenance=PROVENANCE))
        with_dated = convergence_result.converge(store, all_ids + (dated_id,), owner, "natal", AH_PROPOSITION, Cut.FACTOR,
                                                 Mode.SYNTHETIC)
        if dict(with_dated.excluded).get(dated_id.value) != "not compared: V1 compares compatible untimed natal " \
                "propositions only" or with_dated.support.figures != conflict.support.figures:
            fail("Gate AH: a dated item on a claimed rule is compared, or changes the figures")
        preserved["Y2: a dated item on a claimed rule is not compared (V1 compares untimed natal propositions only) and "
                  "changes no figure"] = True
        original_claims = convergence_claims.claims

        def qualified():
            found = dict(original_claims())
            key = (RuleId.from_number(11), 1, "base")
            found[key] = dataclasses.replace(found[key], claim=dataclasses.replace(
                found[key].claim, qualifiers=("a synthetic qualifier",)))
            return found

        convergence_claims.claims = qualified
        try:
            narrowed = convergence_result.converge(store, all_ids, owner, "natal", AH_PROPOSITION, Cut.FACTOR,
                                                   Mode.SYNTHETIC)
        finally:
            convergence_claims.claims = original_claims
        if dict(narrowed.excluded).get(ids[(11, 1, "base")].value) != "not compared: V1 compares compatible untimed natal " \
                "propositions only" or {unit.system for unit in narrowed.support.units} != {"parashari"}:
            fail("Gate AH: a claim with other qualifiers is compared")
        preserved["Y2: a claim with qualifiers other than the proposition's is not compared"] = True
        genuine_result = convergence_result.converge(store, all_ids, owner, "natal", AH_PROPOSITION, Cut.FACTOR,
                                                     Mode.GENUINE)
        synthetic_reasons = {value for value, reason in genuine_result.excluded
                             if reason == "a synthetic item is excluded from a genuine analysis"}
        if genuine_result.mode != "genuine" or genuine_result.label != Label.INSUFFICIENT.value or \
                (genuine_result.support, genuine_result.opposition) != (None, None) or \
                synthetic_reasons != {value.value for key, value in ids.items() if key[0] != 13} or \
                dict(genuine_result.excluded).get(ids[(13, 2, "kp-reader-iv")].value) != \
                "not compared: its rule version carries no owner-approved claim" or \
                not genuine_result.answer.startswith("No reliable answer can be established: no compatible claimed evidence"):
            fail(f"Gate AH: a genuine analysis reads a synthetic item, or does not say why no answer: {genuine_result}")
        preserved["Y3, Y11: a genuine analysis reads no synthetic item, lists every one as excluded, lists the genuine item "
                  "as unclaimed, and says that no reliable answer can be established, and why"] = True

        # Y7: the vocabulary
        parashari_only = convergence_result.converge(store, (ids[(1, 1, "base")],), owner, "natal", AH_PROPOSITION,
                                                     Cut.FACTOR, Mode.SYNTHETIC)
        if parashari_only.label != Label.INSUFFICIENT.value or parashari_only.answer != \
                "No reliable answer can be established: fewer than two systems contribute.":
            fail("Gate AH: one system's support is not insufficient evidence")
        preserved["Y7: insufficient evidence when fewer than two systems contribute"] = True
        promised_owner = store.entities.persist(_z_person(_z_chart("natal", AH_PROMISED)))
        promised = ah_project(store, promised_owner)
        moderate = convergence_result.converge(store, tuple(promised.values()), promised_owner, "natal", AH_PROPOSITION,
                                               Cut.FACTOR, Mode.SYNTHETIC)
        if moderate.label != Label.MODERATE.value or moderate.opposition is not None or \
                {unit.system for unit in moderate.support.units} != {"kp", "parashari"} or \
                moderate.support.figures.independence != 1:
            fail(f"Gate AH: a promised chart with Parashari support is not moderate convergence: {moderate.label}")
        preserved["Y7: moderate convergence when one polarity has two systems and I < 2"] = True
        strong_units = [ag_unit("A", {"a"}, "kp", "origin-1"), ag_unit("B", {"b"}, "parashari", "origin-2")]
        strong = convergence_result.Side("positive", independence.compute(strong_units, Cut.FACTOR), tuple(
            convergence_result.SideUnit(unit.unit, unit.members, unit.system, ("RUL-hand",), tuple(sorted(
                unit.dependencies))) for unit in strong_units), tuple(convergence_dependencies.Dependency(
                    key, "hand", key) for key in ("a", "b")), convergence_result.pair_sharing(strong_units))
        refuses("strong convergence (I = 2) in V1", lambda: convergence_result.label_of(strong, None),
                "strong convergence (I >= 2) is not issued in V1")
        weakened("strong convergence is labelled without require_not_strong", convergence_result, "require_not_strong",
                 lambda figures: None, lambda: convergence_result.label_of(strong, None) is Label.MODERATE)

        # Y5: both cuts; Y10: identity
        chart_cut = convergence_result.converge(store, all_ids, owner, "natal", AH_PROPOSITION, Cut.CHART, Mode.SYNTHETIC)
        shared_origin = convergence_dependencies.shared_origin_dependency(projected)
        chart_units = convergence_dependencies.support_units(store, tuple(sorted(positive_ids, key=lambda value: value.value)),
                                                             Cut.CHART)
        if chart_cut.label != Label.CONFLICT.value or chart_cut.support.figures.cut is not Cut.CHART or \
                chart_cut.cut != "chart" or len(chart_cut.support.figures.invalidating_set) != 1 or \
                chart_cut.support.figures.separation != 1 or \
                any(shared_origin not in unit.dependencies for unit in chart_units):
            fail(f"Gate AH: the chart cut is not computed, or its units do not share the entity's origin: {chart_cut}")
        preserved["Y5: the chart cut gives each side's figures at that cut: S 1, every unit holding the entity's shared "
                  "origin, and a single-dependency minimal invalidating set"] = True
        again = convergence_result.converge(store, tuple(reversed(all_ids)), owner, "natal", AH_PROPOSITION, Cut.FACTOR,
                                            Mode.SYNTHETIC)
        other_proposition = convergence_result.converge(store, all_ids, owner, "natal", "synthetic.proposition-b",
                                                        Cut.FACTOR, Mode.SYNTHETIC)
        fewer = convergence_result.converge(store, all_ids[:-1], owner, "natal", AH_PROPOSITION, Cut.FACTOR, Mode.SYNTHETIC)
        identities = {conflict.identity, chart_cut.identity, other_proposition.identity, fewer.identity,
                      with_dated.identity, genuine_result.identity}
        pinned_claims = convergence_claims.CLAIM_PUBLICATION_SHA256
        convergence_claims.CLAIM_PUBLICATION_SHA256 = "0" * 64
        try:
            repinned = convergence_result.converge(store, all_ids, owner, "natal", AH_PROPOSITION, Cut.FACTOR,
                                                   Mode.SYNTHETIC)
        finally:
            convergence_claims.CLAIM_PUBLICATION_SHA256 = pinned_claims
        same_record = {**convergence_result.result_record(repinned), "identity": conflict.identity}
        if again != conflict or len(identities) != 6 or not re.fullmatch(r"[0-9a-f]{64}", conflict.identity) or \
                same_record != convergence_result.result_record(conflict) or repinned.identity == conflict.identity:
            fail("Gate AH: identical inputs do not give the identical result, or a changed cut, proposition, input, mode or "
                 "publication pin does not change the identity")
        preserved["Y10: identical inputs (in any order) give the identical result and identity; a changed cut, proposition, "
                  "input set or mode gives a different identity, and so does a changed claim-publication pin alone"] = True
        compared = {"conflict": (conflict, positive_ids | negative_ids), "chart cut": (chart_cut, positive_ids | negative_ids),
                    "genuine": (genuine_result, set()), "proposition-b": (other_proposition, {ids[(3, 1, "reading-a")]})}
        for case, (result, used) in compared.items():
            if convergence_result.result_record(result) != ah_record(result):
                fail(f"Gate AH: the {case} result's record is not every field of the result, as the gate states it")
            if ah_identity(store, result, all_ids, used) != result.identity:
                fail(f"Gate AH: the {case} result's identity is not the SHA-256 over every element of DP-043 s5")
        if {result.decision for result, _used in compared.values()} != {"ADR-0146; DP-043 2.0.0"} or \
                {result.specification for result, _used in compared.values()} != {"ace-convergence-result-v2"}:
            fail("Gate AH: the result does not name its specification version and the decision entry it implements")
        preserved["CE11: each identity equals the gate's own SHA-256 over every element of DP-043 s5: the specification, "
                  "decision entry and algorithm, the result, every item's record hash, the graph versions, nodes and edges, "
                  "and the rule, claim and vocabulary pins"] = True
        if other_proposition.label != Label.INSUFFICIENT.value or [unit.members for unit in other_proposition.support.units] \
                != [(ids[(3, 1, "reading-a")].value,)]:
            fail("Gate AH: proposition-b does not read only its own claim")
        preserved["the same evidence read for proposition-b compares only the item claiming it"] = True

        # Y8: uncertainty
        uncertain_owner = store.entities.persist(_z_person(dataclasses.replace(
            _z_chart("natal", Z_FIRING), origin_certainty=OriginCertainty.UNCERTAIN)))
        uncertain_ids = ah_project(store, uncertain_owner)
        uncertain = convergence_result.converge(store, tuple(uncertain_ids.values()), uncertain_owner, "natal",
                                                AH_PROPOSITION, Cut.FACTOR, Mode.SYNTHETIC)
        if conflict.birth_data_certainty != ((1, "reported"),) or uncertain.birth_data_certainty != ((1, "uncertain"),) or \
                (uncertain.label, ah_shape(uncertain.support.figures), ah_shape(uncertain.opposition.figures)) != \
                (conflict.label, ah_shape(conflict.support.figures), ah_shape(conflict.opposition.figures)) or \
                {conflict.btr, uncertain.btr} != {"absent"}:
            fail("Gate AH: the birth-data certainty is not an orthogonal qualifier, or BTR is not absent")
        preserved["Y8: the recorded birth-data certainty qualifies the result without changing its label or figures; BTR "
                  "is absent"] = True

        # Y9: decomposability
        record = convergence_result.result_record(conflict)
        names = set(record) | {key for side in ("support", "opposition") for key in record[side]} | \
            {key for side in ("support", "opposition") for key in record[side]["figures"]}
        if any(AH_FORBIDDEN.search(name) for name in names):
            fail(f"Gate AH: a result carries a confidence, prediction or performance field: {sorted(names)}")
        for side in (conflict.support, conflict.opposition):
            for unit in side.units:
                members = [store.load(EvidenceId(member)) for member in unit.members]
                if unit.rules != tuple(sorted({f"{item.rule.rule} v{item.rule.version} {item.rule.variant}"
                                               for item in members})) or \
                        {item.producing_system.value for item in members} != {unit.system}:
                    fail(f"Gate AH: unit {unit.unit} does not decompose into its items, system and rules")
            reachable = set().union(*(convergence_dependencies.item_dependencies(store, EvidenceId(member), Cut.FACTOR)
                                      for unit in side.units for member in unit.members))
            if not set(side.figures.invalidating_set) <= reachable:
                fail("Gate AH: an invalidating dependency is not one of the side's recorded dependencies")
        preserved["Y9: every result decomposes into units, items, systems, rules and invalidating dependencies, and has no "
                  "confidence, prediction or performance field"] = True

        # Y6: disagreement capability
        pairs = [(pair.polarity, pair.answer, pair.reason) for pair in conflict.disagreement]
        if pairs != [("positive", convergence_result.NOT_ESTABLISHED, "not separated at the cut"),
                     ("negative", convergence_result.NOT_ESTABLISHED, "not separated at the cut")]:
            fail(f"Gate AH: the conflict's disagreement capability is not 'not established' for each unseparated pair: {pairs}")
        disjoint = [ag_unit("A", {"a"}, "kp"), ag_unit("B", {"b"}, "parashari")]
        answers = {
            "separated, both systems with an opposite rule": convergence_result.disagreement_answers(
                "positive", disjoint, AH_PROPOSITION, Mode.SYNTHETIC),
            "sharing a dependency": convergence_result.disagreement_answers(
                "positive", [ag_unit("A", {"a"}, "kp"), ag_unit("B", {"a"}, "parashari")], AH_PROPOSITION, Mode.SYNTHETIC),
            "provenance unavailable": convergence_result.disagreement_answers(
                "positive", [ag_unit("A", None, "kp"), ag_unit("B", {"b"}, "parashari")], AH_PROPOSITION, Mode.SYNTHETIC),
            "no opposite rule in this mode": convergence_result.disagreement_answers(
                "positive", disjoint, AH_PROPOSITION, Mode.GENUINE),
            "no opposite rule on proposition-b": convergence_result.disagreement_answers(
                "positive", [ag_unit("A", {"a"}, "parashari"), ag_unit("B", {"b"}, "parashari")],
                "synthetic.proposition-b", Mode.SYNTHETIC),
            "one unit": convergence_result.disagreement_answers("positive", disjoint[:1], AH_PROPOSITION, Mode.SYNTHETIC),
        }
        expected_answers = {
            "separated, both systems with an opposite rule": (convergence_result.CAN_DISAGREE, "each system has an opposite rule"),
            "sharing a dependency": (convergence_result.NOT_ESTABLISHED, "not separated at the cut"),
            "provenance unavailable": (convergence_result.NOT_ESTABLISHED, "factor provenance unavailable"),
            "no opposite rule in this mode": (convergence_result.NOT_ESTABLISHED, "no rule of the opposite polarity"),
            "no opposite rule on proposition-b": (convergence_result.NOT_ESTABLISHED, "no rule of the opposite polarity"),
            "one unit": (convergence_result.NOT_APPLICABLE, "no comparable pair"),
        }
        for case, (answer, reason) in expected_answers.items():
            if len(answers[case]) != 1 or answers[case][0].answer != answer or reason not in answers[case][0].reason:
                fail(f"Gate AH: disagreement capability, {case}: {answers[case]}")
        preserved["Y6: 'could have disagreed' only when each system has an opposite rule and the units are separated; "
                  "otherwise 'not established' with its reason, or 'not applicable' with no pair"] = True

        empty = [("positive", convergence_result.NOT_APPLICABLE), ("negative", convergence_result.NOT_APPLICABLE)]
        one_sided = [(pair.polarity, pair.answer) for pair in moderate.disagreement]
        if [(pair.polarity, pair.answer) for pair in genuine_result.disagreement] != empty or one_sided != [
                ("positive", convergence_result.NOT_ESTABLISHED), ("negative", convergence_result.NOT_APPLICABLE)] or \
                sum("disagreement capability not applicable" in text for _layer, text in
                    convergence_explanation.render(genuine_result)) != 2:
            fail("Gate AH: a side with no comparable pair does not say that disagreement capability is not applicable")
        preserved["Y6: a side with no item, both sides absent included, says disagreement capability is not applicable, in "
                  "the result and the explanation"] = True

        # Y12: the explanation
        for result in (conflict, moderate, genuine_result, chart_cut):
            lines = convergence_explanation.render(result)
            own = [text for _layer, text in lines if text not in (convergence_explanation.STRUCTURAL_TEXT,
                                                                  explanation_boundary.NON_PREDICTION_TEXT)]
            if lines[-1] != (explanation_boundary.Layer.LIMITATION.value, explanation_boundary.NON_PREDICTION_TEXT) or \
                    {layer for layer, _text in lines} - {"fact", "limitation"} or \
                    any(AH_FORBIDDEN.search(text) for text in own) or result.identity not in lines[0][1] or \
                    not any(result.answer in text for _layer, text in lines):
                fail(f"Gate AH: the explanation of {result.label} is not FACT and LIMITATION sentences from the result, "
                     f"ending in the non-prediction text")
        if not any("It does not show the proposition false" in text for _layer, text in
                   convergence_explanation.render(conflict)):
            fail("Gate AH: the explanation states the invalidating set as the falsity of the proposition")
        preserved["Y12: each explanation is FACT and LIMITATION sentences from the result, states the invalidating set as "
                  "invalidation of recorded support, and ends in the non-prediction text"] = True

        # ---- CEO HOLD H3 (CE9; Q8 s8): full dependency membership, what each pair shares, and the named invalidating set
        sides = {"support": ((1, 1, "base"), (11, 1, "base")), "opposition": ((3, 1, "reading-b"), (12, 1, "base"))}
        known = {"support": {"angle.ascendant", "body.saturn"}, "opposition": {"angle.ascendant", "body.moon"}}
        for result, cut in ((conflict, Cut.FACTOR), (chart_cut, Cut.CHART)):
            record = convergence_result.result_record(result)
            lines = [text for _layer, text in convergence_explanation.render(result)]
            for name, (first, second) in sides.items():
                expected = {ids[key].value: ah_dependencies(store, owner, key, cut) for key in (first, second)}
                every = {**expected[ids[first].value], **expected[ids[second].value]}
                common = sorted(set(expected[ids[first].value]) & set(expected[ids[second].value]))
                factors = {every[key][1].split(" ")[0] for key in common if every[key][0] == "underlying_factor"}
                if factors != known[name] or len(common) != (2 if cut is Cut.FACTOR else 5):
                    fail(f"Gate AH: the known answer for the {name} side at the {cut.value} cut is not as stated: {common}")
                side = record[name]
                if {unit["unit"]: unit["dependencies"] for unit in side["units"]} != {
                        unit: sorted(dependencies) for unit, dependencies in expected.items()} or \
                        side["dependencies"] != [[key, *every[key]] for key in sorted(every)] or \
                        side["sharing"] != [[ids[first].value, ids[second].value, "shared", common]] or \
                        side["figures"]["invalidating_set"] != common[:1]:
                    fail(f"Gate AH: the {name} side at the {cut.value} cut does not serialize each unit's full dependency "
                         f"membership, everything the pair shares, and its invalidating set")
                labelled = {key: f"{every[key][0]} {every[key][1]} [{key}]" for key in every}
                invalidating = [text for text in lines if f"The {side['polarity']} side's minimal invalidating set has" in text]
                pair = [text for text in lines if text.startswith(f"Units {ids[first].value} and {ids[second].value} are shared")]
                if len(invalidating) != 1 or not invalidating[0].endswith(f"It is: {labelled[common[0]]}.") or \
                        len(pair) != 1 or not pair[0].endswith("; ".join(labelled[key] for key in common) + "."):
                    fail(f"Gate AH: the explanation does not name the {name} side's invalidating set and everything its pair "
                         f"shares at the {cut.value} cut")
                for unit, dependencies in expected.items():
                    held = [text for text in lines if text.startswith(f"Unit {unit} ")]
                    if len(held) != 1 or any(labelled[key] not in held[0] for key in dependencies):
                        fail(f"Gate AH: the explanation does not name every dependency of unit {unit}")
        preserved["H3: at both cuts, each unit's full dependency membership, everything each pair shares (two factors, or "
                  "five dependencies at the chart cut, beside one hitting dependency) and the invalidating set are in the "
                  "serialized result and named in the explanation, equal to the gate's own read-sets and key transcription"] = True
        text = " ".join(text for _layer, text in convergence_explanation.render(chart_cut))
        if any(value in text for value in (Z_FIRING, Z_FIRING[:10], "13.0827", "80.2707")):
            fail("Gate AH: the explanation carries recorded birth details; a birth input is named by entity, revision and chart")
        preserved["H3: a birth input is named by its entity, revision and chart only, never by its recorded details"] = True
        hand_units = (ag_unit("A", {"p", "q", "x"}, "kp"), ag_unit("B", {"p", "q", "y"}, "parashari"), ag_unit("C", None, "kp"))
        hand_side = convergence_result.Side(
            "positive", independence.compute(hand_units, Cut.FACTOR), tuple(convergence_result.SideUnit(
                unit.unit, unit.members, unit.system, ("RUL-hand",), None if unit.dependencies is None else
                tuple(sorted(unit.dependencies))) for unit in hand_units),
            tuple(convergence_dependencies.Dependency(key, "hand", f"hand {key}") for key in ("p", "q", "x", "y")),
            convergence_result.pair_sharing(hand_units))
        convergence_result.require_decomposed(hand_side)
        hand_lines = convergence_explanation.render(dataclasses.replace(conflict, support=hand_side, opposition=None))
        if [(pair.first, pair.second, pair.relation, pair.shared) for pair in hand_side.sharing] != [
                ("A", "B", "shared", ("p", "q")), ("A", "C", "unknown", None), ("B", "C", "unknown", None)] or \
                hand_side.figures.invalidating_set != ("p",) or \
                sum("what they share is unavailable" in text and layer == "limitation" for layer, text in hand_lines) != 2 or \
                not any(text.endswith("they share 2 recorded dependencies: hand hand p [p]; hand hand q [q].")
                        for _layer, text in hand_lines):
            fail(f"Gate AH: two units sharing several factors with one hitting dependency: {hand_side}")
        apart = convergence_result.pair_sharing((ag_unit("A", {"x"}, "kp"), ag_unit("B", {"y"}, "parashari")))
        if [(pair.relation, pair.shared) for pair in apart] != [("unknown", ())]:
            fail(f"Gate AH: a separated pair is not reported as sharing nothing: {apart}")
        preserved["H3: a hand-built pair sharing two dependencies beside one hitting dependency reports both; an unavailable "
                  "pair is unavailable, never empty; a separated pair shares nothing"] = True
        legacy_id = _ab_plant(store, EvidenceId.from_number(9_000_000_401), projected, store.rule_version(projected.rule))
        for cut in Cut:
            partial = convergence_result.converge(store, (legacy_id, ids[(11, 1, "base")]), owner, "natal", AH_PROPOSITION,
                                                  cut, Mode.SYNTHETIC)
            units = {unit.unit: unit.dependencies for unit in partial.support.units}
            if units[legacy_id.value] is not None or set(units[ids[(11, 1, "base")].value]) != set(
                    ah_dependencies(store, owner, (11, 1, "base"), cut)) or \
                    [(pair.relation, pair.shared) for pair in partial.support.sharing] != [("unknown", None)] or \
                    partial.support.figures.unavailable != (legacy_id.value,) or \
                    (partial.support.figures.separation, partial.support.figures.independence) != (1, 1) or \
                    not any(f"Unit {legacy_id.value} " in text and "factor provenance is unavailable" in text
                            for _layer, text in convergence_explanation.render(partial)):
                fail(f"Gate AH: a legacy unit's dependencies are not unavailable at the {cut.value} cut: {partial.support}")
        preserved["H3, CE15: a legacy factor-incomplete unit's dependencies and shared dependencies are unavailable (never "
                  "empty) at both cuts, and it raises neither S nor I"] = True
        original_catalogue = convergence_result.dependency_catalogue

        def incomplete(*arguments):
            found = dict(original_catalogue(*arguments))
            found.pop(sorted(found)[0])
            return found

        convergence_result.dependency_catalogue = incomplete
        try:
            refuses("a side whose catalogue omits a dependency", lambda: convergence_result.converge(
                store, all_ids, owner, "natal", AH_PROPOSITION, Cut.FACTOR, Mode.SYNTHETIC), "does not decompose")
            weakened("a side with an unnamed dependency is returned without require_decomposed", convergence_result,
                     "require_decomposed", lambda side: None, lambda: convergence_result.converge(
                         store, all_ids, owner, "natal", AH_PROPOSITION, Cut.FACTOR, Mode.SYNTHETIC).support is not None)
        finally:
            convergence_result.dependency_catalogue = original_catalogue
        refuses("a side that omits a pair", lambda: convergence_result.require_decomposed(
            dataclasses.replace(conflict.support, sharing=())), "does not decompose")
        refuses("a pair sharing a dependency no unit reads", lambda: convergence_result.require_decomposed(
            dataclasses.replace(hand_side, sharing=tuple(dataclasses.replace(pair, shared=("z",))
                                                         for pair in hand_side.sharing))), "does not decompose")
        refuses("an invalidating set outside the side's dependencies", lambda: convergence_result.require_decomposed(
            dataclasses.replace(hand_side, figures=dataclasses.replace(hand_side.figures, invalidating_set=("z",)))),
            "does not decompose")

        # ---- CEO HOLD H2 (Y1): what the public accessor returns cannot reach a later lookup
        forged_entry = convergence_claims.ClaimEntry(RuleId.from_number(13), 2, "kp-reader-iv", genuine_rule.content_hash,
                                                     bound_entry.claim)
        forged_key = (forged_entry.rule, forged_entry.version, forged_entry.variant)

        def tamper(mapping):
            mapping[forged_key] = forged_entry
            mapping.pop((RuleId.from_number(12), 1, "base"), None)
            key = (RuleId.from_number(11), 1, "base")
            mapping[key] = dataclasses.replace(mapping[key], claim=dataclasses.replace(
                mapping[key].claim, proposition="synthetic.proposition-b"))

        tamper(convergence_claims.claims())
        tamper(convergence_claims.load_claims())
        if convergence_claims.claims() != published or convergence_claims.claim_of(
                RuleId.from_number(13), 2, "kp-reader-iv", genuine_rule.content_hash) is not None or \
                convergence_result.converge(store, all_ids, owner, "natal", AH_PROPOSITION, Cut.FACTOR, Mode.GENUINE) != \
                genuine_result or convergence_result.converge(store, all_ids, owner, "natal", AH_PROPOSITION, Cut.FACTOR,
                                                              Mode.SYNTHETIC) != conflict:
            fail("Gate AH: a caller's change to the mapping the public accessor returned reached a later lookup")
        preserved["H2: inserting a genuine claim, removing a claim and changing a claim in the mapping claims() returned "
                  "changes no later lookup: the genuine analysis still admits nothing, and the synthetic result is identical"] = True
        live = convergence_claims.load_claims()

        def with_live_accessor():
            convergence_claims.claims()[forged_key] = forged_entry
            admitted = convergence_result.converge(store, all_ids, owner, "natal", AH_PROPOSITION, Cut.FACTOR, Mode.GENUINE)
            return admitted.support is not None and [unit.members for unit in admitted.support.units] == [
                (ids[(13, 2, "kp-reader-iv")].value,)]

        weakened("a live shared claims mapping admits an inserted genuine claim", convergence_claims, "claims",
                 lambda: live, with_live_accessor)

        # ---- refusals: the result's inputs
        other_owner = store.entities.persist(_z_person(_z_chart("natal", Z_SUBSTITUTE)))
        refuses("items of another entity than the reading scope", lambda: convergence_result.converge(
            store, all_ids, other_owner, "natal", AH_PROPOSITION, Cut.FACTOR, Mode.SYNTHETIC), "outside the reading scope")
        refuses("items of another chart than the reading scope", lambda: convergence_result.converge(
            store, all_ids, owner, "d9", AH_PROPOSITION, Cut.FACTOR, Mode.SYNTHETIC), "outside the reading scope")
        refuses("a proposition outside the closed vocabulary", lambda: convergence_result.converge(
            store, all_ids, owner, "natal", "synthetic.proposition-z", Cut.FACTOR, Mode.SYNTHETIC),
            "not in the closed proposition vocabulary")
        # ---- CEO HOLD H1 (CE4): correlation input is refused at the entry, whatever is excluded
        unmeasured = {"populated": (all_ids, Mode.SYNTHETIC), "genuine, with no claim": (all_ids, Mode.GENUINE),
                      "all excluded by the mode": ((ids[(13, 2, "kp-reader-iv")],), Mode.SYNTHETIC)}
        pair_names = (ids[(1, 1, "base")].value, ids[(11, 1, "base")].value)
        for case, (names, mode) in unmeasured.items():
            for kind, value in (("measured pair", ((*pair_names, 0.9),)), ("null measured pair", ((*pair_names, 0.0),)),
                                ("bare zero", 0.0), ("None", None), ("empty list", [])):
                refuses(f"a correlation input ({kind}) to a result ({case})", lambda: convergence_result.converge(
                    store, names, owner, "natal", AH_PROPOSITION, Cut.FACTOR, mode, correlations=value),
                    "correlation input is refused")
        weakened("a genuine analysis with nothing admitted accepts a null correlation without require_no_correlation",
                 convergence_result, "require_no_correlation", lambda correlations: None,
                 lambda: convergence_result.converge(store, all_ids, owner, "natal", AH_PROPOSITION, Cut.FACTOR, Mode.GENUINE,
                                                     correlations=((*pair_names, 0.0),)).label == Label.INSUFFICIENT.value)
        # CE4, V6: the computation itself refuses every correlation input; only the empty tuple is no input
        for kind, value in (("bare zero", 0.0), ("None", None), ("empty list", []), ("empty mapping", {}), ("empty set", set()),
                            ("empty string", ""), ("False", False)):
            refuses(f"a correlation input ({kind}) to the computation itself", lambda: independence.compute(
                disjoint, Cut.FACTOR, correlations=value), "correlation input is refused")
        if independence.compute(disjoint, Cut.FACTOR) != independence.compute(disjoint, Cut.FACTOR, ()) or \
                independence.compute(disjoint, Cut.FACTOR).separation != 2:
            fail("Gate AH: the computation with no correlation input, by default or as the empty tuple, is not the same")
        preserved["CE4, V6: the computation runs with no correlation input, by default or as the empty tuple, with equal "
                  "figures"] = True

        def truthiness(correlations):
            if correlations:
                raise independence.IndependenceError("correlation input is refused")

        weakened("the computation accepts a bare null measurement when require_structural tests truth", independence,
                 "require_structural", truthiness, lambda: independence.compute(
                     disjoint, Cut.FACTOR, correlations=0.0).separation == 2)
        refuses("a result with no evidence", lambda: convergence_result.converge(
            store, (), owner, "natal", AH_PROPOSITION, Cut.FACTOR, Mode.SYNTHETIC), "one or more evidence items")
        refuses("a result read from something other than an evidence store", lambda: convergence_result.converge(
            object(), all_ids, owner, "natal", AH_PROPOSITION, Cut.FACTOR, Mode.SYNTHETIC), "reads a store")

        # ---- controls: each refusing or excluding check, weakened alone
        weakened("items of another entity are read without require_scope", convergence_result, "require_scope",
                 lambda items, entity, chart_label: None, lambda: convergence_result.converge(
                     store, all_ids, other_owner, "natal", AH_PROPOSITION, Cut.FACTOR, Mode.SYNTHETIC).label ==
                 Label.CONFLICT.value)
        weakened("a genuine analysis reads synthetic items without mode_exclusion", convergence_result, "mode_exclusion",
                 lambda version, mode: None, lambda: convergence_result.converge(
                     store, all_ids, owner, "natal", AH_PROPOSITION, Cut.FACTOR, Mode.GENUINE).label ==
                 Label.CONFLICT.value)
        store.close()
    return {"classification": "negative_control", "refusals_verified": len(refused),
            "legitimate_reads_preserved": len(preserved), "controls_rejected": len(controls),
            "refused": sorted(refused), "preserved": sorted(preserved), "controls": sorted(controls),
            "claim_publication_checkout": publication_checkout()["claims"]}


def main():
    tee = support.start_transcript()
    preconditions = support.preflight()
    gates = {
        "A_entity_model_integrity": gate_a_entity_model_integrity(),
        "B_entity_store_refusals": gate_b_entity_store_refusals(),
        "C_event_model_integrity": gate_c_event_model_integrity(),
        "D_event_store_refusals": gate_d_event_store_refusals(),
        "E_event_class_registry": gate_e_event_class_registry(),
        "F_negative_controls": gate_f_negative_controls(),
        "G_ledger_integrity": gate_g_ledger_integrity(),
        "H_ledger_refusals": gate_h_ledger_refusals(),
        "I_holdout_leakage": gate_i_holdout_leakage(),
        "J_evidence_integrity": gate_j_evidence_integrity(),
        "K_evidence_refusals": gate_k_evidence_refusals(),
        "L_relationships_and_provenance": gate_l_relationships_and_provenance(),
        "M_registry_integrity": gate_m_registry_integrity(),
        "N_registry_refusals": gate_n_registry_refusals(),
        "O_snapshot_fails_closed": gate_o_snapshot_fails_closed(),
        "P_graph_integrity": gate_p_graph_integrity(),
        "Q_graph_refusals": gate_q_graph_refusals(),
        "R_graph_agreement": gate_r_graph_agreement(),
        "S_evidence_read_integrity": gate_s_evidence_read_integrity(),
        "T_relationship_integrity": gate_t_relationship_integrity(),
        "U_historical_rule_integrity": gate_u_historical_rule_integrity(),
        "V_genuine_rule_publication": gate_v_genuine_rule_publication(),
        "W_explanation_boundary": gate_w_explanation_boundary(),
        "X_provisional_sourced_publication": gate_x_provisional_sourced_publication(),
        "Y_rule_application": gate_y_rule_application(),
        "Z_untimed_natal_evidence": gate_z_untimed_natal_evidence(),
        "AA_sourced_rule_application": gate_aa_sourced_rule_application(),
        "AB_verified_rule_evidence": gate_ab_verified_rule_evidence(),
        "AC_explanation_boundary_verified": gate_ac_explanation_boundary_verified(),
        "AD_kp_second_system": gate_ad_kp_second_system(),
        "AE_kp_genuine_promise": gate_ae_kp_genuine_promise(),
        "AF_factor_dependencies": gate_af_factor_dependencies(),
        "AG_independence_computation": gate_ag_independence_computation(),
        "AH_convergence_result": gate_ah_convergence_result(),
    }
    report = {
        "schema": "evidence_foundations_v1_certification",
        "adr": "ADR-0115 s4; ADR-0116 s4; ADR-0119 s3, s5; ADR-0120 s4, s6; ADR-0121; ADR-0122 s4, s6; ADR-0124; ADR-0125; ADR-0127; ADR-0130; ADR-0132; ADR-0133; ADR-0134; ADR-0135; ADR-0136; ADR-0137; ADR-0139",
        "date": str(date.today()),
        "scope": ("Structural certification of the EVIDENCE foundations: the H0 entity model, append-only entity store "
                  "and ENT issuer (ADR-0114 WP-E1), and the H1 event model, append-only event store, separate "
                  "confirmation records, EVR issuer and seeded event-class vocabulary (ADR-0115 WP-E2), and the H2 "
                  "historical ledger, protected holdouts, pre-registered protocols and purpose-declared access log "
                  "(ADR-0116 WP-E3), and the H4 evidence model, append-only evidence store, EVD and RUL issuers, "
                  "provenance-checked joins, decomposable aggregates and structural relationship records "
                  "(ADR-0119 WP-E4), and the H5 interpretation rule registry, its hash-pinned fail-closed snapshot "
                  "and the governed RUL authoring process (ADR-0120 WP-E5; ADR-0121), and the provenance graph "
                  "recorded at evidence-creation time (ADR-0122 WP-E6); and, for INTERPRETATION work package WP-I1, the synthetic "
                  "application of Parashari fixture rules and its deterministic explanation (ADR-0133; gate Y), and the "
                  "untimed natal evidence projected from it (ADR-0134 WP-I2; gate Z), and the synthetic application of the "
                  "twelve activated provisional source records (ADR-0135 WP-I3; gate AA), and the untimed natal evidence of their "
                  "twelve attested version-2 records on synthetic charts (ADR-0136 WP-I4; gate AB), and the explanation boundary's "
                  "authoritative rendering of synthetic and verified evidence (ADR-0137 WP-I5; gate AC), and KP as a second, "
                  "isolated analytical system on two synthetic KP fixtures (ADR-0139 WP-K1 stage S1; gate AD)."),
        "reference": {
            "structure": "the model contracts of ADR-0114 s3, ADR-0115 s5, ADR-0116 s5, ADR-0119 s5, ADR-0120 s6 "
                         "and ADR-0122 s6, exercised on synthetic records",
            "event_classes": f"{REGISTRY_PATH} s3, read by this runner independently of the code",
        },
        "gates": gates,
        "explicit_non_claims": [
            "structural certification only: this is not astrological-calculation certification",
            "declares no production analytical input, and is served by no API",
            "makes no analytical claim: nothing here scores, weights, fits or computes confidence",
            "every record used is synthetic; no real personal data is certified or permitted",
            "the event-class seed is certified equal to the registry, not the registry's classes correct; the "
            "registry stays DRAFT and its origin column is carried, not ratified",
            "admissibility as validation input is a gate on system hypotheses and rejections only; H2 and H4 may add "
            "requirements",
            "SUPPORT_PATHS_V1 gates H and I still certify the H0 foundations; this artifact does not retire them",
            "the ledger's purpose check and leakage check cover reads through the ledger only: EventStore, "
            "EntityStore, the ledger's own database connection and direct SQLite access read protected events "
            "without a purpose and without a log entry, and no such read can be detected here",
            "the store draws the holdout seed and forbids refreezing any frozen event, but cannot stop a caller "
            "recording near-duplicate events to build a new eligible set",
            "no TEST record, performance measurement or validation-run result is certified: they need H5 and rule "
            "application",
            "rule-version references are synthetic structural references: not proof of registration or validation "
            "in a future real-rule registry, and they authorize no interpretation",
            "the evidence-pinned registry still publishes synthetic fixture rules only, with no interpretive meaning; "
            "the separately pinned sourced registry publishes provisional citation-only variants, with attribution "
            "and transcription author-declared, applicability unassessed, no human verification, no measured performance",
            "no genuine rule is projected into evidence except the twelve version-2 records of RUL 5 to 10 that ADR-0136 "
            "admits; the explanation boundary renders only trusted data and contains no LLM client, so no generated "
            "text is evaluated here",
            "gate AD (ADR-0139 WP-K1 stage S1) applies and projects two synthetic KP fixture rules, on the 7th cusp's "
            "sub-lord and its two certified groups only, to KP-kernel charts of synthetic birth inputs; no genuine KP rule "
            "is applied or admitted, the fixtures carry no interpretive meaning, and nothing is predicted",
            "gate AC (ADR-0137 WP-I5) certifies that the explanation boundary states each rule as the publication bound "
            "to its checked evidence gives it, with citations, claim states and fixed output layers; there is still no "
            "LLM client, so no generated text is evaluated, and the boundary is verified structurally",
            "gate AB (ADR-0136 WP-I4) projects the twelve attested version-2 records into untimed natal evidence on "
            "synthetic charts only: their transcription fidelity and source attribution are independently checked by "
            "the owner's human-review attestation, with no transcription; applicability is not assessed, no "
            "performance is measured, nothing is predicted, and no real person's chart is used",
            "gate Y (ADR-0133 WP-I1) evaluates synthetic Parashari fixture rules on synthetic charts and checks "
            "the application records and their rendering; no genuine rule is evaluated or applied, no record is persisted "
            "or projected into evidence, and the fixture rules carry no interpretive meaning",
            "RUL issuance is append-only against the base commit in CI; the gate cannot see allocations made in an "
            "unreviewed fork that was never merged",
            "gate AA (ADR-0135 WP-I3) applies the twelve activated, provisional, citation-only BPHS records (RUL 5 to 10) "
            "to synthetic charts only: S2-3 is unmet, no human has verified any transcription or attribution, applicability "
            "is not assessed, every claim state stays as published, and no sourced rule is persisted or projected into "
            "evidence",
            "gate Y's application records are never persisted; gate Z (ADR-0134 WP-I2) projects only fired synthetic "
            "Parashari fixture rules on synthetic charts into untimed natal evidence, re-derived from the entity chart by "
            "the certified kernel; every other evidence item is a synthetic record exercising the model, and no chart is "
            "interpreted",
            "confidence components and historical performance are carried as supplied or absent, never computed; "
            "measured reliability, cross-method and timing convergence are absent",
            "relationships are classified only from each item's own recorded inputs, derivation links and completeness "
            "statements; no convergence count or bound is computed, and CORRELATED is never assigned",
            "the store cannot verify that a producer's completeness statements are true; it only refuses to call a "
            "pair INDEPENDENT without them",
            "the provenance graph is recorded, not computed over: no path, independent count, cut, score, weight or "
            "ratio is computed, and relationship classification does not read it",
            "the graph records only what each item and the store's records state; it cannot show that a producer's "
            "recorded inputs are all it consumed, and records incompleteness where the producer states it",
            "no CORRELATED_WITH edge is recorded: correlation is measured, and nothing in EVIDENCE measures",
            "a persisted graph read refuses rows the items' stored records do not account for; it cannot detect a "
            "forged evidence record whose own graph rows were forged to agree with it",
            "a rule version recorded under another snapshot is read as history, because no earlier snapshot is archived "
            "to check it against: a forged row claiming another snapshot, with matching forged graph rows, is not detected",
            "a persisted relationship is checked against what the recorded items support; it shows agreement with the "
            "recorded structure, and does not show that two items are independent in fact",
            "the graph's node and edge kinds adopt the recording schema of docs/EVIDENCE_INDEPENDENCE_DESIGN.md s3 "
            "only (ADR-0122 D1); that document stays PROPOSED in every other respect",
        ],
        "environment": {"python": sys.version.split()[0]},
        "preconditions": preconditions,
        "result": "PASS",
    }
    out = support.emit(report, "EVIDENCE_FOUNDATIONS_V1_certification.json", "evidence_foundations", tee)
    print("=" * 60)
    print("EVIDENCE_FOUNDATIONS_V1 CERTIFICATION")
    print("=" * 60)
    for name, block in report["gates"].items():
        print(f"{name}: {block.get('mismatches', block.get('refusals_verified', block.get('controls_rejected')))}")
    print("archived:", out.relative_to(ROOT).as_posix())
    print("RESULT  : PASS")


if __name__ == "__main__":
    main()
