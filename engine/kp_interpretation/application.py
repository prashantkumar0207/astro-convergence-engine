"""Synthetic KP rule application (ADR-0139 stage S1; s9.2, s9.3).

`apply_kp_rule()` applies every published variant of one KP fixture rule version, from the KP fixture publication, to one
synthetic KP chart. Each variant gives one record, fired or not fired. When the 7th cusp's sub-lord signifies both
groups (MIXED), the promise and the denial fixtures both fire and both are kept: nothing nets them or prefers either.

A chart carries no caller text: it is its recorded origin (local time to the second, IANA timezone, latitude and
longitude), and its facts are always recomputed from that origin by the KP kernel under KP_KRISHNAMURTI (`kp_chart`),
never taken from the caller (ADR-0139 K1). verify() checks a record against the chart it came from before anything
uses it: its hash, the published rule it names, the chart's origin and every evaluation recomputed now.

Refused, each by one named check: a registry not labelled with the KP fixture publication's pin; a record that is not,
by identity and content hash, a record of the authoritative KP fixture publication (so a genuine rule, a rule of another
school, or a substituted rule rehashed to match itself, under the right label: CEO HOLD H1 on PR #75); a variant set
other than the authoritative publication's; changed content; a chart not declared synthetic; a non-KP condition or chart.
The authoritative publication is `rule_registry.kp_fixtures()`, loaded from its pinned files and checked to hold
synthetic KP fixtures only (`require_kp_fixtures`); a caller-supplied registry is trusted for nothing it does not match.
A record carries no event, timing, window, confidence or performance field, and is never persisted.

Stage S2 (ADR-0139 s14.2): `apply_kp_verified()` applies KP-P, the one genuine KP record ADR-0139 admits, from the KP verified
publication only. Each record is admitted by admit_kp_verified(): the KP verified pin; membership of KP_ADMITTED_RECORDS by
RUL, version, variant and content hash; its content bound to that hash; and the admitted variant set exactly. KP-P fires
exactly when the unchanged KP_SIGNIFICATOR_V1 signification set meets {2, 7, 11}, that is on PROMISED and MIXED. Not firing claims nothing: no denial is read from it. verify() checks a record
against the publication its pin names, the KP fixtures or the KP verified publication, and nothing else.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, fields

import engine.evidence.rule_registry as rule_registry
from engine.evidence.entity import DataClass
from engine.evidence.evidence_identifiers import RuleId
from engine.kp import significators
from engine.kp.chart import kp_chart
from engine.kp_interpretation.conditions import CERTIFIED_INPUT, KpConditionError, KpEvaluation, evaluate
from engine.models.birth_data import BirthData

RECORD_SCHEMA = "ace-kp-application-record-v1"
APPLIED_SCHOOL = "kp"
RECORD_FIELDS = ("schema", "rule", "version", "variant", "key", "school", "registry_snapshot_sha256",
                 "rule_content_hash", "evaluations", "fired", "declared_polarity", "claims", "chart_origin_sha256",
                 "certified_input", "input_content_sha256", "data_class", "record_sha256")
_LOCAL = re.compile(r"(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})")


class KpApplicationError(ValueError):
    """A KP rule, chart or record this package refuses."""


@dataclass(frozen=True, slots=True)
class KpOrigin:
    """What a synthetic KP chart is computed from: its recorded birth input, and nothing else."""

    local_datetime: str
    timezone: str
    latitude: float
    longitude: float

    def __post_init__(self):
        if not isinstance(self.local_datetime, str) or _LOCAL.fullmatch(self.local_datetime) is None:
            raise KpApplicationError("a KP origin records local time as YYYY-MM-DDTHH:MM:SS")
        if not isinstance(self.timezone, str) or not self.timezone:
            raise KpApplicationError("a KP origin records its IANA timezone")
        for name, bound in (("latitude", 90.0), ("longitude", 180.0)):
            value = self.__getattribute__(name)
            if type(value) is not float or abs(value) > bound:
                raise KpApplicationError(f"a KP origin's {name} is a float within ±{bound}")

    def birth_data(self) -> BirthData:
        year, month, day, hour, minute, second = (int(part) for part in _LOCAL.fullmatch(self.local_datetime).groups())
        return BirthData(year, month, day, hour, minute, float(second), self.latitude, self.longitude, self.timezone)

    def digest(self) -> str:
        record = {name: self.__getattribute__(name) for name in ("local_datetime", "timezone", "latitude", "longitude")}
        return hashlib.sha256(json.dumps(record, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()


@dataclass(frozen=True, slots=True)
class KpSyntheticChart:
    """A KP origin, declared synthetic by its caller. Its facts are always the KP kernel's recomputation of the origin."""

    origin: KpOrigin
    data_class: DataClass

    def __post_init__(self):
        if type(self.origin) is not KpOrigin:
            raise KpApplicationError("a KP chart is its recorded KpOrigin")
        if self.data_class is not DataClass.SYNTHETIC:
            raise KpApplicationError("only a chart declared synthetic is used (ADR-0139 K12)")

    def chart(self):
        origin: KpOrigin = self.origin
        return kp_chart(origin.birth_data())


@dataclass(frozen=True, slots=True)
class KpApplicationRecord:
    """One variant of one KP rule version applied to one synthetic KP chart."""

    schema: str
    rule: str
    version: int
    variant: str
    key: str
    school: str
    registry_snapshot_sha256: str
    rule_content_hash: str
    evaluations: tuple
    fired: bool
    declared_polarity: str
    claims: tuple
    chart_origin_sha256: str
    certified_input: str
    input_content_sha256: str
    data_class: str
    record_sha256: str


@dataclass(frozen=True, slots=True)
class KpApplication:
    """Every variant of one KP rule version, applied to one chart."""

    rule: str
    version: int
    records: tuple


def _evaluation_record(item: KpEvaluation) -> dict:
    return {"kind": item.kind, "parameters": [[name, list(value) if isinstance(value, tuple) else value]
                                              for name, value in item.parameters],
            "facts": [[name, list(value) if isinstance(value, tuple) else value] for name, value in item.facts],
            "holds": item.holds}


def canonical(record: KpApplicationRecord) -> bytes:
    data = {name: record.__getattribute__(name) for name in RECORD_FIELDS if name != "record_sha256"}
    data["evaluations"] = [_evaluation_record(item) for item in record.evaluations]
    data["claims"] = [[name, value] for name, value in record.claims]
    return (json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode("ascii")


def record_hash(record: KpApplicationRecord) -> str:
    return hashlib.sha256(canonical(record)).hexdigest()


def claims_of(item: rule_registry.RegistryRule) -> tuple:
    level = item.certification
    return (("transcription_fidelity", level.transcription_fidelity.value),
            ("source_attribution", level.source_attribution.value),
            ("applicability_conditions", level.applicability_conditions.value), ("measured_performance", None))


# --------------------------------------------------------------- admission

def require_fixture_publication(registry: rule_registry.RuleRegistry) -> None:
    if registry.snapshot_sha256 != rule_registry.KP_FIXTURE_PINNED_SNAPSHOT_SHA256:
        raise KpApplicationError(f"KP rules are applied only from the KP fixture publication, pinned at "
                                 f"{rule_registry.KP_FIXTURE_PINNED_SNAPSHOT_SHA256}, in stage S1 (ADR-0139 s9.1)")


def require_published_fixture(item: rule_registry.RegistryRule) -> None:
    """The record is, by identity and content hash, a record of the authoritative KP fixture publication, whatever the
    supplied registry says: the authoritative publication holds synthetic KP fixtures only (require_kp_fixtures), so
    this refuses a genuine rule, a rule of another school and a substituted rule rehashed to match itself (CEO HOLD H1
    on PR #75). require_content then binds the record's content to that hash."""

    try:
        published = rule_registry.kp_fixtures().lookup(item.rule, item.version, item.variant)
    except rule_registry.RegistryError as exc:
        raise KpApplicationError(f"{item.rule} version {item.version} variant {item.variant!r} is not exactly a record "
                                 f"of the KP fixture publication: {exc} (ADR-0139 s9.1, s9.2)") from exc
    if item.content_hash != published.content_hash:
        raise KpApplicationError(f"{item.rule} version {item.version} variant {item.variant!r} is not exactly a record "
                                 f"of the KP fixture publication: its content hash is not the published one; stage S1 "
                                 f"applies the two synthetic KP fixtures only (ADR-0139 s9.1, s9.2)")


def require_complete_fixture(rule: RuleId, version: int, supplied: tuple) -> tuple:
    """The supplied registry carries exactly the variants the authoritative KP fixture publication publishes for this
    rule version, no fewer and no more; the variants applied are the authoritative ones (CEO HOLD H1 on PR #75)."""

    try:
        expected = rule_registry.kp_fixtures().variants(rule, version)
    except rule_registry.RegistryError as exc:
        raise KpApplicationError(f"{rule} version {version} is not published by the KP fixture publication: {exc}") from exc
    if tuple(supplied) != tuple(expected):
        raise KpApplicationError(f"an application of {rule} version {version} carries exactly the KP fixture "
                                 f"publication's variants, {expected}; the registry supplied gives {tuple(supplied)}")
    return tuple(expected)


def require_content(item: rule_registry.RegistryRule) -> None:
    if item.content_hash != rule_registry.content_hash(item):
        raise KpApplicationError(f"{item.rule} version {item.version}: the content does not match its content hash")


def admit(item: rule_registry.RegistryRule, registry: rule_registry.RuleRegistry) -> None:
    if type(item) is not rule_registry.RegistryRule:
        raise KpApplicationError("only a published registry rule is applied")
    require_fixture_publication(registry)
    require_published_fixture(item)
    require_content(item)


def require_kp_verified_publication(registry: rule_registry.RuleRegistry) -> None:
    if registry.snapshot_sha256 != rule_registry.KP_VERIFIED_PINNED_SNAPSHOT_SHA256:
        raise KpApplicationError(f"genuine KP rules are applied only from the KP verified publication, pinned at "
                                 f"{rule_registry.KP_VERIFIED_PINNED_SNAPSHOT_SHA256} (ADR-0139 s14.2)")


def require_kp_admitted_record(item: rule_registry.RegistryRule) -> None:
    """The record is the admitted KP-P record, listed by RUL, version, variant and content hash, whatever the supplied
    registry says. The content hash covers every published field, so with require_content this binds the record to the
    authoritative one exactly."""

    identity: RuleId = item.rule
    if (identity.number, item.version, item.variant, item.content_hash) not in rule_registry.KP_ADMITTED_RECORDS:
        raise KpApplicationError(f"{item.rule} version {item.version} variant {item.variant!r} is not the genuine KP "
                                 f"record ADR-0139 admits (RUL, version, variant and content hash)")


def require_complete_kp_admission(rule: RuleId, version: int, supplied: tuple) -> tuple:
    """The supplied registry carries exactly the variants ADR-0139 admits for this rule version, taken from
    KP_ADMITTED_RECORDS, never from the registry supplied."""

    expected = tuple(sorted(variant for number, published, variant, _hash in rule_registry.KP_ADMITTED_RECORDS
                            if (number, published) == (rule.number, version)))
    if not expected or tuple(supplied) != expected:
        raise KpApplicationError(f"an application of {rule} version {version} carries exactly the admitted KP variants, "
                                 f"{expected}; the registry supplied gives {tuple(supplied)}")
    return expected


def admit_kp_verified(item: rule_registry.RegistryRule, registry: rule_registry.RuleRegistry) -> None:
    """Every check the admitted genuine KP record passes before it is applied (ADR-0139 s14.2)."""

    if type(item) is not rule_registry.RegistryRule:
        raise KpApplicationError("only a published registry rule is applied")
    require_kp_verified_publication(registry)
    require_kp_admitted_record(item)
    require_content(item)


def admit_published(item: rule_registry.RegistryRule, registry: rule_registry.RuleRegistry) -> None:
    """Admission by the publication the registry's pin names: the KP verified publication or the KP fixtures."""

    if registry.snapshot_sha256 == rule_registry.KP_VERIFIED_PINNED_SNAPSHOT_SHA256:
        admit_kp_verified(item, registry)
    else:
        admit(item, registry)


def _evaluate_all(item: rule_registry.RegistryRule, chart: KpSyntheticChart) -> tuple:
    try:
        facts = chart.chart()
        return tuple(evaluate(condition, facts) for condition in (item.condition, *item.activation_conditions))
    except (KpConditionError, ValueError) as exc:
        raise KpApplicationError(f"{item.rule} version {item.version} variant {item.variant!r}: {exc}") from exc


def _record(item: rule_registry.RegistryRule, registry: rule_registry.RuleRegistry,
            chart: KpSyntheticChart) -> KpApplicationRecord:
    evaluations = _evaluate_all(item, chart)
    origin: KpOrigin = chart.origin
    draft = KpApplicationRecord(
        schema=RECORD_SCHEMA, rule=item.rule.value, version=item.version, variant=item.variant, key=item.key,
        school=item.school.value, registry_snapshot_sha256=registry.snapshot_sha256, rule_content_hash=item.content_hash,
        evaluations=evaluations, fired=all(evaluation.holds for evaluation in evaluations),
        declared_polarity=item.polarity.value, claims=claims_of(item), chart_origin_sha256=origin.digest(),
        certified_input=CERTIFIED_INPUT, input_content_sha256=significators.rule_content_sha256(),
        data_class=DataClass.SYNTHETIC.value, record_sha256="")
    return dataclasses_replace_hash(draft)


def dataclasses_replace_hash(draft: KpApplicationRecord) -> KpApplicationRecord:
    return KpApplicationRecord(**{name: draft.__getattribute__(name) for name in RECORD_FIELDS if name != "record_sha256"},
                               record_sha256=record_hash(draft))


def apply_kp_from(chart: KpSyntheticChart, registry: rule_registry.RuleRegistry, rule: RuleId,
                  version: int) -> KpApplication:
    """Apply every published variant of one KP rule version from the given registry. apply_kp_rule() passes only the
    KP fixture publication."""

    if type(chart) is not KpSyntheticChart:
        raise KpApplicationError("KP rules are applied only to a KpSyntheticChart (ADR-0139 K7)")
    if not isinstance(rule, RuleId):
        raise KpApplicationError("a rule is named by its RUL identifier")
    try:
        supplied = registry.variants(rule, version)
    except rule_registry.RegistryError as exc:
        raise KpApplicationError(f"{rule} version {version} is not published by the KP fixture publication: {exc}") from exc
    variants = require_complete_fixture(rule, version, supplied)
    items = tuple(registry.lookup(rule, version, variant) for variant in variants)
    for item in items:
        admit(item, registry)
    return KpApplication(rule=rule.value, version=version, records=tuple(_record(item, registry, chart) for item in items))


def apply_kp_verified_from(chart: KpSyntheticChart, registry: rule_registry.RuleRegistry, rule: RuleId,
                           version: int) -> KpApplication:
    """Apply every admitted variant of the admitted genuine KP rule version, read from the given registry, each admitted
    by admit_kp_verified(). apply_kp_verified() passes only the KP verified publication."""

    if type(chart) is not KpSyntheticChart:
        raise KpApplicationError("KP rules are applied only to a KpSyntheticChart (ADR-0139 K7)")
    if not isinstance(rule, RuleId):
        raise KpApplicationError("a rule is named by its RUL identifier")
    try:
        supplied = registry.variants(rule, version)
    except rule_registry.RegistryError as exc:
        raise KpApplicationError(f"{rule} version {version} is not published by the KP verified publication: {exc}") from exc
    variants = require_complete_kp_admission(rule, version, supplied)
    items = tuple(registry.lookup(rule, version, variant) for variant in variants)
    for item in items:
        admit_kp_verified(item, registry)
    return KpApplication(rule=rule.value, version=version, records=tuple(_record(item, registry, chart) for item in items))


def apply_kp_verified(chart: KpSyntheticChart, rule: RuleId, version: int) -> KpApplication:
    """Apply KP-P, the admitted genuine KP rule version, to one synthetic KP chart (ADR-0139 s14.2)."""

    return apply_kp_verified_from(chart, rule_registry.kp_verified(), rule, version)


def apply_kp_rule(chart: KpSyntheticChart, rule: RuleId, version: int) -> KpApplication:
    """Apply every variant of one KP fixture rule version to one synthetic KP chart (ADR-0139 stage S1)."""

    return apply_kp_from(chart, rule_registry.kp_fixtures(), rule, version)


# --------------------------------------------------------------- verification

def publication_of(record: KpApplicationRecord) -> rule_registry.RuleRegistry:
    """The authoritative publication a record's pin names: the KP verified publication or the KP fixtures; no other."""

    if record.registry_snapshot_sha256 == rule_registry.KP_VERIFIED_PINNED_SNAPSHOT_SHA256:
        return rule_registry.kp_verified()
    return rule_registry.kp_fixtures()


def verify(record: KpApplicationRecord, chart: KpSyntheticChart) -> rule_registry.RegistryRule:
    """Check a record against itself, the KP fixture publication and the chart it came from; return its rule."""

    if type(record) is not KpApplicationRecord or tuple(field.name for field in fields(KpApplicationRecord)) != RECORD_FIELDS:
        raise KpApplicationError("only a KpApplicationRecord, with exactly its schema's fields, is accepted")
    if record.record_sha256 != record_hash(record):
        raise KpApplicationError("the record does not match its content hash")
    if (record.schema, record.data_class, record.certified_input, record.input_content_sha256) != (
            RECORD_SCHEMA, DataClass.SYNTHETIC.value, CERTIFIED_INPUT, significators.rule_content_sha256()):
        raise KpApplicationError("the record's schema, data class or certified input is not this package's")
    registry = publication_of(record)
    try:
        item = registry.lookup(RuleId(record.rule), record.version, record.variant)
    except (rule_registry.RegistryError, ValueError) as exc:
        raise KpApplicationError(f"the record names a rule its publication does not publish: {exc}") from exc
    admit_published(item, registry)
    if (record.registry_snapshot_sha256, record.rule_content_hash, record.key, record.school, record.declared_polarity,
            record.claims) != (registry.snapshot_sha256, item.content_hash, item.key, item.school.value,
                               item.polarity.value, claims_of(item)):
        raise KpApplicationError("the record does not match the published rule")
    if type(chart) is not KpSyntheticChart or record.chart_origin_sha256 != chart.origin.digest():
        raise KpApplicationError("the record was not produced from this chart")
    if record.evaluations != _evaluate_all(item, chart) or \
            record.fired is not all(evaluation.holds for evaluation in record.evaluations):
        raise KpApplicationError("the record's evaluations are not the chart's certified facts and answers")
    return item


__all__ = ["APPLIED_SCHOOL", "KpApplication", "KpApplicationError", "KpApplicationRecord", "KpOrigin",
           "KpSyntheticChart", "RECORD_FIELDS", "RECORD_SCHEMA", "admit", "apply_kp_from", "apply_kp_rule", "canonical",
           "claims_of", "record_hash", "admit_kp_verified", "admit_published", "apply_kp_verified",
           "apply_kp_verified_from", "publication_of", "require_complete_kp_admission", "require_kp_admitted_record",
           "require_kp_verified_publication", "require_complete_fixture", "require_content", "require_fixture_publication",
           "require_published_fixture", "verify"]
