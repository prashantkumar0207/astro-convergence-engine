"""Synthetic rule application (ADR-0133 I3, I4, I6, I7, I8, I9; ADR-0135; both ACCEPTED).

`apply_rule()` applies every published variant of one rule version, from the evidence-pinned registry, to one
synthetic chart. Each variant gives exactly one record, fired or not fired, and none is chosen over another (H5 s2,
s7). When the variants state different polarities, the application says so and keeps them all.

A rule fires when its condition and every one of its activation conditions hold (H5 s2).

`apply_rule()` refuses, fail closed, each by one named check:
- a rule version the evidence-pinned registry does not publish. Every genuine rule is in that case: genuine rules are
  published separately, for citation only (ADR-0132 s4), and ADR-0133 D2 is active only through `apply_sourced()`;
- a genuine rule, however it arrives (`require_synthetic`; ADR-0132 s4);
- a rule of another school (`require_school`): this package applies Parashari rules only (ADR-0133 I8);
- a rule whose content does not match its content hash (`require_content`);
- a condition kind that conditions.evaluate() does not answer (ADR-0133 I2);
- a chart that is not declared synthetic (`SyntheticChart`; ADR-0133 I7), or whose origin is not nine graha longitudes,
  a Lagna longitude and a calculation provenance (`ChartOrigin`).

A chart carries no caller text. It is identified by the digest of its origin, and its certified facts are always
recomputed from that origin by PARASHARI_HOUSE_LORD_V1, never taken from the caller (CEO HOLD H1, H2 on PR #69).

`apply_sourced()` (ADR-0135, WP-I3) is the one other entry point: ADR-0133 D2, activated for synthetic testing only. It
applies exactly the twelve published records of RUL 5 to 10 that ACTIVATED_SOURCED_RECORDS names, by RUL, version, variant
and content hash, from the sourced publication pinned at ACTIVATED_SOURCED_SNAPSHOT, to synthetic charts. Their claim
states stay as published, and nothing is persisted or projected into evidence (`rule_version()` still refuses them).
An application carries every activated variant of its rule version, by ADR-0135's list and never by the registry's
(`require_complete_activation`; S5).

`apply_verified()` (ADR-0136, WP-I4) applies, the same way, exactly the twelve version-2 records of RUL 5 to 10 that
rule_registry.EVIDENCE_ADMITTED_RECORDS names, from the verified publication pinned at ADMITTED_VERIFIED_SNAPSHOT, each
bound by a human-review attestation. They alone among genuine rules may be projected into untimed natal evidence
(engine/projection/natal.py), on synthetic charts only.

A record carries no event class, timing, window, issuance, confidence or performance field (I6). It is held in memory
and never persisted, and it is not an evidence item (ADR-0133 D6). Its content hash covers every other field (I9).
verify() and verify_application() check a record, or a whole application, against the chart it came from before
anything renders it: the record must name that chart's origin digest, and its evaluations must equal the ones the
certified function gives for that chart now.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, fields

import engine.evidence.rule_registry as rule_registry
import engine.parashari.house_lord as house_lord
from engine.evidence.entity import DataClass
from engine.evidence.evidence_identifiers import RuleId
from engine.models.provenance import Provenance
from engine.interpretation.conditions import CERTIFIED_INPUT, ConditionError, Evaluation, evaluate

RECORD_SCHEMA = "ace-application-record-v1"
APPLIED_SCHOOL = "parashari"
#: Every field of a record, exactly. check_shape() and gate Y hold the dataclass to this list (ADR-0133 I6).
RECORD_FIELDS = ("schema", "rule", "version", "variant", "key", "school", "registry_snapshot_sha256",
                 "rule_content_hash", "evaluations", "fired", "declared_polarity", "claims", "chart_origin_sha256",
                 "chart_provenance", "certified_input", "input_content_sha256", "data_class", "record_sha256")
#: Field names a record must never carry: each would make it a prediction or a measure of one (ADR-0133 I6).
FORBIDDEN_FIELDS = ("event_class", "timing", "window", "start", "end", "issuance", "issued", "confidence",
                    "performance", "probability", "score", "weight", "prediction")


#: ADR-0135 s3: the sourced publication D2's activation covers, pinned here, apart from the registry's own pin.
ACTIVATED_SOURCED_SNAPSHOT = "e5a9bfbc87d402391c31d24fcfad7c8b2db96d201e7dad1a15e9ffea175c4f91"
#: ADR-0135 s3: the twelve activated records, as (RUL number, version, variant, content hash). Nothing else genuine applies.
ACTIVATED_SOURCED_RECORDS = frozenset({
    (5, 1, "sharma-1999", "4fb9c4b4b31a823822f25977fd7dd083a47d226c048b0b817dc2d73fdc33d206"),
    (5, 1, "jha-1982", "e69ebccb01310a35fd2864985feeaafa167a294078a60767c74b993d55406d19"),
    (6, 1, "sharma-1999", "f59705e911010c8a665f8a0fda9755c9ffa173190a9cc9bbbc6b2eff6ec4e660"),
    (6, 1, "jha-1982", "1bf5416c4792e672a8da09f4637e490655fd5c91155f2ccd20b361efd62769a9"),
    (7, 1, "sharma-1999", "8a5bcffaae7dce55cb8f986ae40f34eb2e56684d98ac4e463d5aa150c6f68ff1"),
    (7, 1, "jha-1982", "32e77f6167987e9d0c4a8713b75b8b682a256dc0a0dd2c120379213bef193450"),
    (8, 1, "sharma-1999", "cc73ecfaac830b25de9944011fd41bd972bd1afe68e3fd39452447937285bc67"),
    (8, 1, "jha-1982", "b60ffc756173d42dfbbdc3dacafb03312aeec26fe5f0b850afc64027461db1af"),
    (9, 1, "sharma-1999", "05a7fef7d2cea36eca21e7d903d96cc5650e82de63ce1aca7d1084df5bd11558"),
    (9, 1, "jha-1982", "352902e1d73d8b39e41b3d4f67d272a3fe1112bf64faa0246f3329870ff521f3"),
    (10, 1, "sharma-1999", "385e57a83a9dc47e8424163fc88837dc2514858ff1f1b2bc5537e2762719c9e5"),
    (10, 1, "jha-1982", "f1441b778bb1668b97a04c79198e0eb16adc50d416980c610e0d39dc568e4a3f"),
})

#: ADR-0136 s9.3 D2: the verified publication whose admitted version-2 records apply, pinned here, apart from the
#: registry's own pin.
ADMITTED_VERIFIED_SNAPSHOT = "c13512a815788b605534889d861321a139fa19ec5f030684865e36a29a9c0f45"


class ApplicationError(ValueError):
    """A rule, chart, record or application this package refuses."""


def _finite(value) -> bool:
    return type(value) is float and abs(value) < 1e6


@dataclass(frozen=True, slots=True)
class _Body:
    longitude: float


@dataclass(frozen=True, slots=True)
class _Houses:
    ascendant: float


@dataclass(frozen=True, slots=True)
class _Snapshot:
    provenance: Provenance
    houses: _Houses
    sidereal_planets: dict


@dataclass(frozen=True, slots=True)
class ChartOrigin:
    """What a synthetic chart's certified facts are computed from: the Lagna's sidereal longitude, each of the nine
    grahas' sidereal longitudes in PLACED_GRAHAS order, and the calculation provenance. Numbers only: no text."""

    ascendant: float
    longitudes: tuple
    provenance: Provenance

    def __post_init__(self):
        if not _finite(self.ascendant):
            raise ApplicationError("a chart origin's Lagna longitude is a finite float")
        if not isinstance(self.longitudes, tuple) or tuple(
                pair[0] if isinstance(pair, tuple) and len(pair) == 2 else None
                for pair in self.longitudes) != house_lord.PLACED_GRAHAS or not all(
                _finite(value) for _graha, value in self.longitudes):
            raise ApplicationError(f"a chart origin gives a finite float longitude for exactly {house_lord.PLACED_GRAHAS}")
        if type(self.provenance) is not Provenance:
            raise ApplicationError("a chart origin carries its calculation Provenance")

    @classmethod
    def from_snapshot(cls, snapshot) -> "ChartOrigin":
        """The origin of a certified kernel snapshot, or of a synthetic one shaped like it."""

        return cls(ascendant=float(snapshot.houses.ascendant),
                   longitudes=tuple((graha, float(snapshot.sidereal_planets[graha].longitude))
                                    for graha in house_lord.PLACED_GRAHAS),
                   provenance=snapshot.provenance)

    def digest(self) -> str:
        """The deterministic identity of this origin: exact longitudes, in hexadecimal, and every provenance field."""

        data = {"ascendant": self.ascendant.hex(),
                "longitudes": [[graha, value.hex()] for graha, value in self.longitudes],
                "provenance": [[field.name, self.provenance.__getattribute__(field.name)]
                               for field in fields(Provenance)]}
        return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":"),
                                         ensure_ascii=True).encode("ascii")).hexdigest()

    def chart(self) -> house_lord.HouseLordChart:
        """The certified facts, recomputed from this origin by PARASHARI_HOUSE_LORD_V1."""

        return house_lord.house_lords_from_snapshot(_Snapshot(
            provenance=self.provenance, houses=_Houses(ascendant=self.ascendant),
            sidereal_planets={graha: _Body(longitude=value) for graha, value in self.longitudes}))


@dataclass(frozen=True, slots=True)
class SyntheticChart:
    """A chart origin, declared synthetic by its caller. It has no label and no other text (CEO HOLD H1)."""

    origin: ChartOrigin
    data_class: DataClass

    def __post_init__(self):
        if self.data_class is not DataClass.SYNTHETIC:
            raise ApplicationError("only a chart declared synthetic is applied (ADR-0113 s2 C3; ADR-0133 I7)")
        if type(self.origin) is not ChartOrigin:
            raise ApplicationError(f"a synthetic chart is a ChartOrigin, from which {CERTIFIED_INPUT} computes its facts")

    def chart(self) -> house_lord.HouseLordChart:
        origin: ChartOrigin = self.origin
        return origin.chart()


@dataclass(frozen=True, slots=True)
class ApplicationRecord:
    """One variant of one rule version applied to one synthetic chart."""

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
    chart_provenance: tuple
    certified_input: str
    input_content_sha256: str
    data_class: str
    record_sha256: str


@dataclass(frozen=True, slots=True)
class Application:
    """Every variant of one rule version, applied to one chart. `variants_disagree` is true when their polarities
    differ; every variant is kept either way."""

    rule: str
    version: int
    records: tuple
    variants_disagree: bool


def _evaluation_record(item: Evaluation) -> dict:
    return {"kind": item.kind, "parameters": [[name, list(value) if isinstance(value, tuple) else value]
                                              for name, value in item.parameters],
            "facts": [[name, value] for name, value in item.facts], "holds": item.holds}


def canonical(record: ApplicationRecord) -> bytes:
    """Every field except the record's own hash, in canonical form."""

    data = {name: record.__getattribute__(name) for name in RECORD_FIELDS if name != "record_sha256"}
    data["evaluations"] = [_evaluation_record(item) for item in record.evaluations]
    data["claims"] = [[name, value] for name, value in record.claims]
    data["chart_provenance"] = [[name, value] for name, value in record.chart_provenance]
    return (json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode("ascii")


def record_hash(record: ApplicationRecord) -> str:
    return hashlib.sha256(canonical(record)).hexdigest()


def claims_of(item: rule_registry.RegistryRule) -> tuple:
    """The four H5 s4 claims of a published rule, as the record carries them."""

    level = item.certification
    return (("transcription_fidelity", level.transcription_fidelity.value),
            ("source_attribution", level.source_attribution.value),
            ("applicability_conditions", level.applicability_conditions.value),
            ("measured_performance", None))


# --------------------------------------------------------------- admission

def require_synthetic(item: rule_registry.RegistryRule) -> None:
    if item.synthetic is not True:
        raise ApplicationError(f"{item.rule} version {item.version} variant {item.variant!r} is a genuine rule: published "
                               f"for citation only and never applied (ADR-0132 s4); ADR-0133 D2 is not active")


def require_school(item: rule_registry.RegistryRule) -> None:
    if item.school.value != APPLIED_SCHOOL:
        raise ApplicationError(f"{item.rule} belongs to the {item.school.value} school; WP-I1 applies Parashari rules "
                               f"only (ADR-0133 I8)")


def require_content(item: rule_registry.RegistryRule) -> None:
    if item.content_hash != rule_registry.content_hash(item):
        raise ApplicationError(f"{item.rule} version {item.version} variant {item.variant!r}: the content does not match "
                               f"its content hash")


def admit(item: rule_registry.RegistryRule) -> None:
    """Every check a published rule must pass before it is applied."""

    if type(item) is not rule_registry.RegistryRule:
        raise ApplicationError("only a published registry rule is applied")
    require_synthetic(item)
    require_school(item)
    require_content(item)


def require_activated_snapshot(registry: rule_registry.RuleRegistry) -> None:
    if registry.snapshot_sha256 != ACTIVATED_SOURCED_SNAPSHOT or \
            rule_registry.SOURCED_PINNED_SNAPSHOT_SHA256 != ACTIVATED_SOURCED_SNAPSHOT:
        raise ApplicationError(f"sourced rules are applied only from the publication ADR-0135 activates, pinned at "
                               f"{ACTIVATED_SOURCED_SNAPSHOT}; this registry is {registry.snapshot_sha256}")


def require_activated_record(item: rule_registry.RegistryRule) -> None:
    identity: RuleId = item.rule
    # The content hash covers every published field, the synthetic marking and the school included, so a record that
    # matches one of the twelve is that genuine Parashari record; require_content then binds the item to its hash.
    if (identity.number, item.version, item.variant, item.content_hash) not in ACTIVATED_SOURCED_RECORDS:
        raise ApplicationError(f"{item.rule} version {item.version} variant {item.variant!r} is not one of the twelve "
                               f"records ADR-0135 activates (RUL, version, variant and content hash)")


def require_complete_activation(rule: RuleId, version: int, items: tuple) -> None:
    """An application of an activated rule version carries every variant ADR-0135 activates for it, once each, in order
    (S5). The expected variants come from ACTIVATED_SOURCED_RECORDS, never from the registry supplied, so a registry
    holding only some of the activated records gives no application."""

    expected = tuple(sorted(variant for number, published, variant, _hash in ACTIVATED_SOURCED_RECORDS
                            if (number, published) == (rule.number, version)))
    supplied = tuple(item.variant for item in items)
    if supplied != expected:
        raise ApplicationError(f"an application of {rule} version {version} carries every activated variant, {expected}; "
                               f"the registry supplied gives {supplied}")


def admit_sourced(item: rule_registry.RegistryRule, registry: rule_registry.RuleRegistry) -> None:
    """Every check an activated sourced record must pass before it is applied (ADR-0135 S1)."""

    if type(item) is not rule_registry.RegistryRule:
        raise ApplicationError("only a published registry rule is applied")
    require_activated_snapshot(registry)
    require_activated_record(item)
    require_content(item)


def require_admitted_snapshot(registry: rule_registry.RuleRegistry) -> None:
    if registry.snapshot_sha256 != ADMITTED_VERIFIED_SNAPSHOT or \
            rule_registry.VERIFIED_PINNED_SNAPSHOT_SHA256 != ADMITTED_VERIFIED_SNAPSHOT:
        raise ApplicationError(f"verified rules are applied only from the publication ADR-0136 admits, pinned at "
                               f"{ADMITTED_VERIFIED_SNAPSHOT}; this registry is {registry.snapshot_sha256}")


def require_admitted_record(item: rule_registry.RegistryRule) -> None:
    identity: RuleId = item.rule
    if (identity.number, item.version, item.variant, item.content_hash) not in rule_registry.EVIDENCE_ADMITTED_RECORDS:
        raise ApplicationError(f"{item.rule} version {item.version} variant {item.variant!r} is not one of the twelve "
                               f"version-2 records ADR-0136 admits (RUL, version, variant and content hash)")


def require_complete_admission(rule: RuleId, version: int, items: tuple) -> None:
    """An application of an admitted rule version carries every variant ADR-0136 admits for it, once each, in order,
    from rule_registry.EVIDENCE_ADMITTED_RECORDS, never from the registry supplied."""

    expected = tuple(sorted(variant for number, published, variant, _hash in rule_registry.EVIDENCE_ADMITTED_RECORDS
                            if (number, published) == (rule.number, version)))
    supplied = tuple(item.variant for item in items)
    if supplied != expected:
        raise ApplicationError(f"an application of {rule} version {version} carries every admitted variant, {expected}; "
                               f"the registry supplied gives {supplied}")


def admit_verified(item: rule_registry.RegistryRule, registry: rule_registry.RuleRegistry) -> None:
    """Every check an admitted verified record must pass before it is applied (ADR-0136 s9.3 D2, D3)."""

    if type(item) is not rule_registry.RegistryRule:
        raise ApplicationError("only a published registry rule is applied")
    require_admitted_snapshot(registry)
    require_admitted_record(item)
    # Each admitted record is attested in the verified publication: rule_registry.verified() refuses to load otherwise.
    require_content(item)


def _evaluate_all(item: rule_registry.RegistryRule, chart: SyntheticChart) -> tuple:
    try:
        facts = chart.chart()
        return tuple(evaluate(condition, facts) for condition in (item.condition, *item.activation_conditions))
    except (ConditionError, house_lord.HouseLordProfileError) as exc:
        raise ApplicationError(f"{item.rule} version {item.version} variant {item.variant!r}: {exc}") from exc


def _record(item: rule_registry.RegistryRule, registry: rule_registry.RuleRegistry,
            chart: SyntheticChart) -> ApplicationRecord:
    evaluations = _evaluate_all(item, chart)
    origin: ChartOrigin = chart.origin
    provenance = origin.provenance
    draft = ApplicationRecord(
        schema=RECORD_SCHEMA, rule=item.rule.value, version=item.version, variant=item.variant, key=item.key,
        school=item.school.value, registry_snapshot_sha256=registry.snapshot_sha256,
        rule_content_hash=item.content_hash, evaluations=evaluations,
        fired=all(evaluation.holds for evaluation in evaluations), declared_polarity=item.polarity.value,
        claims=claims_of(item), chart_origin_sha256=origin.digest(),
        chart_provenance=tuple((field.name, provenance.__getattribute__(field.name)) for field in fields(provenance)),
        certified_input=CERTIFIED_INPUT, input_content_sha256=house_lord.rule_content_sha256(),
        data_class=DataClass.SYNTHETIC.value, record_sha256="")
    return ApplicationRecord(**{name: draft.__getattribute__(name) for name in RECORD_FIELDS if name != "record_sha256"},
                             record_sha256=record_hash(draft))


def apply_published(chart: SyntheticChart, registry: rule_registry.RuleRegistry, rule: RuleId,
                    version: int) -> Application:
    """Apply every published variant of one rule version from the given registry. apply_rule() is the entry point:
    it passes only the evidence-pinned registry."""

    if type(chart) is not SyntheticChart:
        raise ApplicationError("rules are applied only to a SyntheticChart (ADR-0133 I7)")
    if not isinstance(rule, RuleId):
        raise ApplicationError("a rule is named by its RUL identifier")
    try:
        items = tuple(registry.lookup(rule, version, variant) for variant in registry.variants(rule, version))
    except rule_registry.RegistryError as exc:
        raise ApplicationError(f"{rule} version {version} is not published by the evidence-pinned registry; genuine "
                               f"rules are citation-only (ADR-0132 s4) and ADR-0133 D2 is not active: {exc}") from exc
    for item in items:
        admit(item)
    records = tuple(_record(item, registry, chart) for item in items)
    return Application(rule=rule.value, version=version, records=records,
                       variants_disagree=len({record.declared_polarity for record in records}) > 1)


def apply_rule(chart: SyntheticChart, rule: RuleId, version: int) -> Application:
    """Apply every published variant of one rule version from the evidence-pinned registry to one synthetic chart."""

    return apply_published(chart, rule_registry.pinned(), rule, version)


def apply_sourced_from(chart: SyntheticChart, registry: rule_registry.RuleRegistry, rule: RuleId,
                       version: int) -> Application:
    """Apply every activated variant of one activated sourced rule version, read from the given registry. Each record
    is admitted (admit_sourced), and the variants must be exactly those ADR-0135 activates for the version
    (require_complete_activation). apply_sourced() is the entry point: it passes only the sourced publication."""

    if type(chart) is not SyntheticChart:
        raise ApplicationError("rules are applied only to a SyntheticChart (ADR-0133 I7; ADR-0135 S3)")
    if not isinstance(rule, RuleId):
        raise ApplicationError("a rule is named by its RUL identifier")
    try:
        items = tuple(registry.lookup(rule, version, variant) for variant in registry.variants(rule, version))
    except rule_registry.RegistryError as exc:
        raise ApplicationError(f"{rule} version {version} is not published by the sourced publication: {exc}") from exc
    for item in items:
        admit_sourced(item, registry)
    require_complete_activation(rule, version, items)
    records = tuple(_record(item, registry, chart) for item in items)
    return Application(rule=rule.value, version=version, records=records,
                       variants_disagree=len({record.declared_polarity for record in records}) > 1)


def apply_sourced(chart: SyntheticChart, rule: RuleId, version: int) -> Application:
    """Apply every variant of one activated sourced rule version to one synthetic chart (ADR-0133 D2; ADR-0135)."""

    return apply_sourced_from(chart, rule_registry.sourced(), rule, version)


def is_sourced(snapshot_sha256: str) -> bool:
    return snapshot_sha256 == ACTIVATED_SOURCED_SNAPSHOT


def apply_verified_from(chart: SyntheticChart, registry: rule_registry.RuleRegistry, rule: RuleId,
                        version: int) -> Application:
    """Apply every admitted variant of one admitted verified rule version, read from the given registry. Each record is
    admitted (admit_verified), and the variants must be exactly those ADR-0136 admits for the version
    (require_complete_admission). apply_verified() is the entry point: it passes only the verified publication."""

    if type(chart) is not SyntheticChart:
        raise ApplicationError("rules are applied only to a SyntheticChart (ADR-0133 I7; ADR-0136 s9.3 D6)")
    if not isinstance(rule, RuleId):
        raise ApplicationError("a rule is named by its RUL identifier")
    try:
        items = tuple(registry.lookup(rule, version, variant) for variant in registry.variants(rule, version))
    except rule_registry.RegistryError as exc:
        raise ApplicationError(f"{rule} version {version} is not published by the verified publication: {exc}") from exc
    for item in items:
        admit_verified(item, registry)
    require_complete_admission(rule, version, items)
    records = tuple(_record(item, registry, chart) for item in items)
    return Application(rule=rule.value, version=version, records=records,
                       variants_disagree=len({record.declared_polarity for record in records}) > 1)


def apply_verified(chart: SyntheticChart, rule: RuleId, version: int) -> Application:
    """Apply every variant of one admitted verified rule version to one synthetic chart (ADR-0136 s9.3 D3)."""

    return apply_verified_from(chart, rule_registry.verified(), rule, version)


def is_verified(snapshot_sha256: str) -> bool:
    return snapshot_sha256 == ADMITTED_VERIFIED_SNAPSHOT


def publication_of(snapshot_sha256: str) -> rule_registry.RuleRegistry:
    """The publication a record names by its snapshot: the citation-only sourced one, the verified one, or else the
    evidence-pinned registry."""

    if is_sourced(snapshot_sha256):
        return rule_registry.sourced()
    if is_verified(snapshot_sha256):
        return rule_registry.verified()
    return rule_registry.pinned()


# --------------------------------------------------------------- verification

def check_shape(record: ApplicationRecord) -> None:
    if type(record) is not ApplicationRecord or tuple(field.name for field in fields(ApplicationRecord)) != RECORD_FIELDS:
        raise ApplicationError("only an ApplicationRecord, with exactly its schema's fields, is accepted")


def check_hash(record: ApplicationRecord) -> None:
    if record.record_sha256 != record_hash(record):
        raise ApplicationError("the record does not match its content hash")


def check_identity(record: ApplicationRecord) -> None:
    if (record.schema, record.data_class, record.certified_input) != (RECORD_SCHEMA, DataClass.SYNTHETIC.value,
                                                                       CERTIFIED_INPUT):
        raise ApplicationError("the record's schema, data class or certified input is not this package's")
    if record.input_content_sha256 != house_lord.rule_content_sha256():
        raise ApplicationError(f"the record was produced from another {CERTIFIED_INPUT} content")


def check_published(record: ApplicationRecord) -> rule_registry.RegistryRule:
    sourced, verified = is_sourced(record.registry_snapshot_sha256), is_verified(record.registry_snapshot_sha256)
    registry = publication_of(record.registry_snapshot_sha256)
    try:
        item = registry.lookup(RuleId(record.rule), record.version, record.variant)
    except (rule_registry.RegistryError, ValueError) as exc:
        publisher = "sourced publication" if sourced else "verified publication" if verified else "evidence-pinned registry"
        raise ApplicationError(f"the record names a rule the {publisher} does not publish: {exc}") from exc
    if sourced:
        admit_sourced(item, registry)
    elif verified:
        admit_verified(item, registry)
    else:
        admit(item)
    if (record.registry_snapshot_sha256, record.rule_content_hash, record.key, record.school,
            record.declared_polarity, record.claims) != (registry.snapshot_sha256, item.content_hash, item.key,
                                                          item.school.value, item.polarity.value, claims_of(item)):
        raise ApplicationError("the record does not match the published rule")
    return item


def check_origin(record: ApplicationRecord, chart: SyntheticChart) -> None:
    """The record came from this chart: it names this chart's origin digest and provenance (CEO HOLD H2)."""

    if type(chart) is not SyntheticChart:
        raise ApplicationError("a record is verified only against the SyntheticChart it came from")
    origin: ChartOrigin = chart.origin
    provenance = tuple((field.name, origin.provenance.__getattribute__(field.name)) for field in fields(origin.provenance))
    if (record.chart_origin_sha256, record.chart_provenance) != (origin.digest(), provenance):
        raise ApplicationError("the record was not produced from this chart")


def check_evaluations(record: ApplicationRecord, item: rule_registry.RegistryRule, chart: SyntheticChart) -> None:
    """Every evaluation equals the one PARASHARI_HOUSE_LORD_V1 gives for this chart now, recomputed from its origin, so
    a record's facts can never be supplied by the record itself (CEO HOLD H2)."""

    if not isinstance(record.evaluations, tuple) or not all(type(item) is Evaluation for item in record.evaluations):
        raise ApplicationError("the record's evaluations are not Evaluations")
    if record.evaluations != _evaluate_all(item, chart):
        raise ApplicationError("the record's evaluations are not the chart's certified facts and answers")
    if record.fired is not all(evaluation.holds for evaluation in record.evaluations):
        raise ApplicationError("the record's outcome does not follow from its evaluations")


def verify(record: ApplicationRecord, chart: SyntheticChart) -> rule_registry.RegistryRule:
    """Check a record against itself, the pinned registry, the certified input and the chart it came from, and return
    the published rule it names. Anything that does not check is refused."""

    check_shape(record)
    check_hash(record)
    check_identity(record)
    item = check_published(record)
    check_origin(record, chart)
    check_evaluations(record, item, chart)
    return item


def check_coverage(application: Application) -> None:
    """Every published variant of the rule version is present, once, in the registry's order (ADR-0133 I3)."""

    registry = publication_of(application.records[0].registry_snapshot_sha256)
    variants = registry.variants(RuleId(application.rule), application.version)
    if tuple(record.variant for record in application.records) != variants:
        raise ApplicationError(f"an application carries every published variant of its rule version, in order: "
                               f"{variants}")


def verify_application(application: Application, chart: SyntheticChart) -> tuple:
    """Check a whole application against the chart it came from: its type, every record, one rule version, full
    variant coverage and the disagreement flag. Returns the published rules, one per record."""

    if type(application) is not Application or not isinstance(application.records, tuple) or not application.records:
        raise ApplicationError("only an Application with at least one record is accepted")
    items = tuple(verify(record, chart) for record in application.records)
    if any((record.rule, record.version) != (application.rule, application.version) for record in application.records):
        raise ApplicationError("an application's records are all of its one rule version")
    check_coverage(application)
    if application.variants_disagree is not (len({record.declared_polarity for record in application.records}) > 1):
        raise ApplicationError("the application's disagreement flag does not follow from its records")
    return items
