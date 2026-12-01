"""The interpretation rule registry: the H5 specification's rule record, read only from a pinned snapshot (ADR-0120).

- Rules are data (ADR-0112 D-3), inside engine/ (D-2), reached only through an immutable snapshot
  whose SHA-256 is pinned in this module (D-1). Loading checks the manifest, the pin, the bytes and
  the schema, and every mismatch fails closed. Nothing reads top-level knowledge/ (ADR-0030 clause 1).
- RUL identity (ADR-0121): the governed authoring process, scripts/author_rule_registry.py, is the
  only RUL issuer, recorded in a persistent, append-only allocation history. A snapshot publishes
  issued identities; it never allocates. Every published rule is checked against that history.
- The record (H5 s2): RUL identity and version; school, never inferred; a checkable citation; the
  statement in the source's terms, kept apart from the machine-applicable condition, which is data
  under a declared schema and never code; activation conditions; effect, polarity and domain; named
  variants, selected explicitly, with no default (ADR-0120 D4); and a certification level whose four
  claims are separate (H5 s4).
- Publication (ADR-0130, narrowly superseding ADR-0120 D1 and AC11): a rule not marked synthetic is published
  only if its citation names an authorized source of its own school, listed in a sourced snapshot, with a locator
  naming chapter, verse and page. The pinned snapshot lists no source, so every rule it publishes is a synthetic
  fixture rule. rule_version() refuses every genuine rule but one set: the twelve version-2 records of RUL 5 to 10 in
  the verified publication (ADR-0136), each bound by a human-review attestation, may become rule versions in evidence.
- Independent checks (H5 s4; ADR-0130; ADR-0136 s9.2): a genuine claim marked independently checked needs exactly
  one Verification, which pins the verifier's transcription, or exactly one Attestation, which records a human review
  bound to the reviewed record, its source references and the owner's confirmations, with no transcription.

Nothing here evaluates a condition, applies a rule, reads a chart, scores or divides.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from engine.evidence.entity import DataClass, RecordProvenance
from engine.evidence.evidence import (
    GENUINE_RULE_PROVENANCE_SCHEMA, Domain, Polarity, ProducingSystem, RuleSpec, RuleVersion,
)
from engine.evidence.evidence_identifiers import RUL_LAST, RuleId

#: A snapshot of rules alone. Its name is also the provenance schema of every projection rule_version() makes, so
#: it never changes: stored rule versions keep matching their publication (ADR-0124; ADR-0127).
SNAPSHOT_SCHEMA = "ace-rule-snapshot-v1"
#: A snapshot that also lists its authorized sources and independent verifications (ADR-0130).
SOURCED_SNAPSHOT_SCHEMA = "ace-rule-snapshot-v2"
assert SOURCED_SNAPSHOT_SCHEMA == GENUINE_RULE_PROVENANCE_SCHEMA
#: What an independent verifier reviews before a genuine rule's claims may be marked independently checked.
VERIFIED_ASPECTS = ("statement", "locator", "condition", "domain", "polarity")
#: A genuine rule's locator, in its edition: "chapter 24, verse 109, page 325" or "chapter 24, verses 109-110, page 325".
LOCATOR_PATTERN = re.compile(r"chapter [1-9][0-9]*, verses? [1-9][0-9]*(-[1-9][0-9]*)?, pages? [1-9][0-9]*(-[1-9][0-9]*)?")
#: A KP source's locator, in the six parts the owner approved (ADR-0139 s12): witness; edition; Reader; chapter, heading or
#: question; printed page; PDF page. The edition may be "edition not stated", as the copies show. BPHS keeps LOCATOR_PATTERN.
KP_LOCATOR_PATTERN = re.compile(r"W-KP[1-9][0-9]*; (edition not stated|edition [^;]+); Reader (I|II|III|IV|V|VI); [^;]+; "
                                r"printed pp?\. [1-9][0-9]*(-[1-9][0-9]*)?; PDF pp?\. [1-9][0-9]*(-[1-9][0-9]*)?")
_SHA256 = re.compile(r"[0-9a-f]{64}")
MANIFEST_SCHEMA = "ace-rule-snapshot-manifest-v1"
HISTORY_SCHEMA = "ace-rul-allocation-history-v1"
DATA_DIR = Path(__file__).resolve().parent / "rule_registry_data"
MANIFEST_NAME = "MANIFEST.json"
HISTORY_NAME = "allocation_history.json"
#: The pinned snapshot (ADR-0112 D-1). Changing the snapshot requires changing this pin, in a reviewed commit.
PINNED_SNAPSHOT_SHA256 = "ea8d185ff0786e1c2d68b8010b45b9721367e8e55efca49a4c1a4b8402643d0d"
#: A second, citation-only publication. Its pin and manifest never replace the synthetic evidence registry.
SOURCED_PINNED_SNAPSHOT_SHA256 = "e5a9bfbc87d402391c31d24fcfad7c8b2db96d201e7dad1a15e9ffea175c4f91"
SOURCED_MANIFEST_NAME = "SOURCED_MANIFEST.json"
#: The third publication (ADR-0136 s9.3 D1): the twelve sourced records at version 1, byte for byte, and at version 2
#: with independently checked claims. Its pin and manifest never replace the other two.
VERIFIED_PINNED_SNAPSHOT_SHA256 = "c13512a815788b605534889d861321a139fa19ec5f030684865e36a29a9c0f45"
VERIFIED_MANIFEST_NAME = "VERIFIED_MANIFEST.json"
#: The human-review attestations (ADR-0136 s9.1), a separately pinned file the authoring process generates.
ATTESTATION_SCHEMA = "ace-human-review-attestation-v1"
ATTESTATIONS_NAME = "attestations.json"
ATTESTATIONS_SHA256 = "a36c992eaa7bc352a75c84802dfb123f760e39f954bdcbc0e26b908d27d2e865"
ATTESTATION_METHOD = "human_review_attestation"
ATTESTATION_DECISION = "ADR-0136"
#: What the owner reviewed for each attested record (ADR-0136 s2; s8, P1).
ATTESTED_ASPECTS = ("statement", "locator", "condition", "domain", "polarity", "machine_reading", "edition_differences")
#: The synthetic KP fixture publication (ADR-0139 s9.2): two KP fixture rules on the 7th cusp's sub-lord, apart from the
#: evidence-pinned snapshot, whose hash is kept (ADR-0132 s3).
KP_FIXTURE_PINNED_SNAPSHOT_SHA256 = "5f3c6b50c7b589e76a291bae3f607647466ddf6cbe40eda5b5c3d8e37f3fde9f"
KP_FIXTURE_MANIFEST_NAME = "KP_FIXTURE_MANIFEST.json"
#: The KP condition KP_SIGNIFICATOR_V1 certifies: the 7th cusp, and exactly one of its two groups (ADR-0139 KD2).
KP_CERTIFIED_CONDITIONS = frozenset({(7, (2, 7, 11)), (7, (1, 6, 10, 12))})
#: The one condition a genuine KP rule may carry in stage S2: KP-P, the promise group (ADR-0139 s12, s14). KP-D is deferred.
KP_GENUINE_CONDITIONS = frozenset({(7, (2, 7, 11))})
#: The KP citation-only publication (ADR-0139 s14.2): KP-P version 1, claims declared by the author.
KP_SOURCED_PINNED_SNAPSHOT_SHA256 = "8ff67554e580a2d28e1af31c64e629568fc67381a95c519e54b7f696e069ada9"
KP_SOURCED_MANIFEST_NAME = "KP_SOURCED_MANIFEST.json"
#: The KP verified publication: KP-P version 1 byte for byte, and version 2, attested (ADR-0139 s14.2).
KP_VERIFIED_PINNED_SNAPSHOT_SHA256 = "b215d0e277d0b824cd47dee9b0a3f60eb221ad7a957e4cb9ae914d241650052f"
KP_VERIFIED_MANIFEST_NAME = "KP_VERIFIED_MANIFEST.json"
#: The KP human-review attestation file, separately pinned, under ADR-0139 (the owner's s9 response).
KP_ATTESTATIONS_NAME = "kp_attestations.json"
KP_ATTESTATIONS_SHA256 = "c31deffad78a42439e1712e13797c9e0d746784cec85f9c80b460fc8aa515d01"
KP_ATTESTATION_DECISION = "ADR-0139"
#: What the owner reviewed for KP-P (docs/KP_VERIFICATION_WORKSHEET.md s4.2): no machine reading or edition differences.
KP_ATTESTED_ASPECTS = ("statement", "locator", "condition", "domain", "polarity")
#: ADR-0139 s14.2: the only genuine KP record that may become a rule version in evidence, as (RUL number, version,
#: variant, content hash) under the KP verified pin.
KP_ADMITTED_RECORDS = frozenset({(13, 2, "kp-reader-iv", "2f425b74eabf5332dda72ff7438a7989a4afbe0a7dd21ac444b02ae4c8820be9")})
#: ADR-0136 s9.3 D2: the only genuine records that may become rule versions in evidence, as (RUL number, version,
#: variant, content hash) under the verified pin.
EVIDENCE_ADMITTED_RECORDS = frozenset({
    (5, 2, "jha-1982", "a1f7aea0fcc0041835ee3788e3a6c0e8c0d70c79001cbd34bb6e38a16663f0d7"),
    (5, 2, "sharma-1999", "9cb397ec21666ba73257c3c6bbe0c46329beed461a7c96ceb1f52c637e66a5fd"),
    (6, 2, "jha-1982", "182312c004eace1015d710656d6b713e2852c3f08db073eaab4fabc846f8091c"),
    (6, 2, "sharma-1999", "77543f4ac8b1de7c9290ee7cd0cb8649343c9cb7b9ad05930d9958d2969c69fa"),
    (7, 2, "jha-1982", "f61dad36a6265381df4269aa965f1936cc24d8275a7b2a325ba74c5c2a836b0d"),
    (7, 2, "sharma-1999", "e2b21857725ea323a868cb42b54c7ef7b075e90088d7f64d84906203fab04530"),
    (8, 2, "jha-1982", "69eb7bc1e219e4c44e28dc803afb8a1b4d030a8e9ea1983811532a581b7c353e"),
    (8, 2, "sharma-1999", "830da21f788daa4e86ea77a96c1fdb22e4f13cf5529926f757e31258662a4d6a"),
    (9, 2, "jha-1982", "8906a7aceb8835e8d8f41ae7986f27cfd36c024d68b26f2157ccf8d8ce2f344c"),
    (9, 2, "sharma-1999", "1e5d6eefa8dd2f731162a7c1eb9347e9ec5f99b6a77e475f5e3f6b45b0bb4cf7"),
    (10, 2, "jha-1982", "a027b63cfde7cc7ae14bddb3234665bd63d66eb0f53c4318ac4903c2f6bb0c7d"),
    (10, 2, "sharma-1999", "e7d67b5b9bab8665608424398e3927dfdb11ca507741800e56688e72eb38e1e9"),
})

PLANETS = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Rahu", "Ketu")
#: The declared condition schema: each kind, and the type of each parameter. A condition is data, never code.
CONDITION_SCHEMA = {
    "planet_in_house": {"planet": "planet", "house": "house"},
    "planet_in_sign": {"planet": "planet", "sign": "sign"},
    "house_lord_in_house": {"lord_of": "house", "house": "house"},
    "cusp_sublord_signifies": {"cusp": "house", "houses": "houses"},
}
RECORD_FIELDS = ("rule", "key", "version", "variant", "school", "citation", "statement", "condition",
                 "activation_conditions", "effect", "polarity", "domain", "known_variants", "certification",
                 "declared_strength", "synthetic", "content_hash")


class RegistryError(ValueError):
    """The pinned registry cannot be trusted, or a request is not for a registered rule."""


class ClaimState(Enum):
    """One H5 s4 claim's state. Each of the four claims is recorded on its own; none implies another."""

    NOT_ASSESSED = "not_assessed"
    DECLARED_BY_AUTHOR = "declared_by_author"
    INDEPENDENTLY_CHECKED = "independently_checked"


def _text(name: str, value) -> None:
    if not isinstance(value, str) or not value.strip():
        raise RegistryError(f"{name} must be non-empty text")


@dataclass(frozen=True, slots=True)
class Citation:
    """A source cited precisely enough to be checked by someone who owns the text (H5 s2; ADR-0120 AC10)."""

    source: str
    locator: str

    def __post_init__(self):
        _text("citation source", self.source)
        _text("citation locator", self.locator)


@dataclass(frozen=True, slots=True)
class Condition:
    """A machine-applicable condition: a declared kind and its typed parameters. Data only; nothing evaluates it."""

    kind: str
    parameters: tuple

    def __post_init__(self):
        if self.kind not in CONDITION_SCHEMA:
            raise RegistryError(f"condition kind {self.kind!r} is not in the declared schema")
        if not isinstance(self.parameters, tuple) or not all(
                isinstance(pair, tuple) and len(pair) == 2 for pair in self.parameters):
            raise RegistryError("condition parameters are (name, value) pairs")
        names = [name for name, _value in self.parameters]
        if sorted(names) != sorted(CONDITION_SCHEMA[self.kind]) or len(set(names)) != len(names):
            raise RegistryError(f"a {self.kind} condition takes exactly {sorted(CONDITION_SCHEMA[self.kind])}")
        for name, value in self.parameters:
            _typed(f"{self.kind}.{name}", CONDITION_SCHEMA[self.kind][name], value)


def _typed(name: str, kind: str, value) -> None:
    number = lambda item: not isinstance(item, bool) and isinstance(item, int) and 1 <= item <= 12
    if kind == "planet" and value not in PLANETS:
        raise RegistryError(f"{name} must name one of {PLANETS}")
    if kind in ("house", "sign") and not number(value):
        raise RegistryError(f"{name} must be a number from 1 to 12")
    if kind == "houses" and not (isinstance(value, tuple) and value and all(number(item) for item in value)
                                 and len(set(value)) == len(value)):
        raise RegistryError(f"{name} must be distinct numbers from 1 to 12")


@dataclass(frozen=True, slots=True)
class CertificationLevel:
    """H5 s4's four claims, kept apart. Measured performance is absent in WP-E5 (ADR-0120 AC3)."""

    transcription_fidelity: ClaimState
    source_attribution: ClaimState
    applicability_conditions: ClaimState
    measured_performance: None

    def __post_init__(self):
        for name in ("transcription_fidelity", "source_attribution", "applicability_conditions"):
            if not isinstance(self.__getattribute__(name), ClaimState):
                raise RegistryError(f"{name} is a ClaimState")
        if self.measured_performance is not None:
            raise RegistryError("measured performance is absent in WP-E5: nothing here measures a rule")


@dataclass(frozen=True, slots=True)
class RegistryRule:
    """One published rule version under one named variant."""

    rule: RuleId
    key: str
    version: int
    variant: str
    school: ProducingSystem
    citation: Citation
    statement: str
    condition: Condition
    activation_conditions: tuple
    effect: str
    polarity: Polarity
    domain: Domain
    known_variants: tuple
    certification: CertificationLevel
    declared_strength: str
    synthetic: bool
    content_hash: str

    def __post_init__(self):
        if not isinstance(self.rule, RuleId):
            raise RegistryError("a rule is identified by its RUL identifier")
        _text("key", self.key)
        if isinstance(self.version, bool) or not isinstance(self.version, int) or self.version < 1:
            raise RegistryError("a rule version is an integer from 1")
        _text("variant", self.variant)
        if not isinstance(self.school, ProducingSystem):
            raise RegistryError("a rule's school is a ProducingSystem, stated, never inferred")
        if not isinstance(self.citation, Citation):
            raise RegistryError("every rule carries a citation (ADR-0120 AC10)")
        _text("statement", self.statement)
        if not isinstance(self.condition, Condition):
            raise RegistryError("a rule's machine-applicable condition is a Condition")
        if not isinstance(self.activation_conditions, tuple) or \
                not all(isinstance(item, Condition) for item in self.activation_conditions):
            raise RegistryError("activation conditions are a tuple of Conditions")
        _text("effect", self.effect)
        if not isinstance(self.polarity, Polarity) or not isinstance(self.domain, Domain):
            raise RegistryError("a rule states its polarity and domain")
        if not isinstance(self.known_variants, tuple) or not self.known_variants or \
                self.variant not in self.known_variants or len(set(self.known_variants)) != len(self.known_variants):
            raise RegistryError("known variants are named, distinct, and include this record's variant")
        if not isinstance(self.certification, CertificationLevel):
            raise RegistryError("a rule carries its certification level")
        _text("declared_strength", self.declared_strength)
        if not isinstance(self.synthetic, bool):
            raise RegistryError("a rule is marked synthetic, true or false; a genuine rule is published only from an "
                                "authorized source (ADR-0130)")
        if self.content_hash != content_hash(self):
            raise RegistryError(f"{self.rule} v{self.version} {self.variant}: the content hash does not match the "
                                f"published content")


def _condition_record(condition: Condition) -> dict:
    return {"kind": condition.kind,
            "parameters": {name: (list(value) if isinstance(value, tuple) else value)
                           for name, value in condition.parameters}}


def _condition_from(data) -> Condition:
    data = _exact("condition", data, ("kind", "parameters"))
    if not isinstance(data["parameters"], dict):
        raise RegistryError("condition parameters are an object")
    return Condition(kind=data["kind"], parameters=tuple(sorted(
        (name, tuple(value) if isinstance(value, list) else value) for name, value in data["parameters"].items())))


def content_record(rule) -> dict:
    """The published content of a rule version: every field except its content hash, in canonical form."""

    certification = rule.certification
    identity: RuleId = rule.rule
    return {"rule": identity.number, "key": rule.key, "version": rule.version, "variant": rule.variant,
            "school": rule.school.value, "citation": {"source": rule.citation.source, "locator": rule.citation.locator},
            "statement": rule.statement, "condition": _condition_record(rule.condition),
            "activation_conditions": [_condition_record(item) for item in rule.activation_conditions],
            "effect": rule.effect, "polarity": rule.polarity.value, "domain": rule.domain.value,
            "known_variants": list(rule.known_variants),
            "certification": {"transcription_fidelity": certification.transcription_fidelity.value,
                              "source_attribution": certification.source_attribution.value,
                              "applicability_conditions": certification.applicability_conditions.value,
                              "measured_performance": None},
            "declared_strength": rule.declared_strength, "synthetic": rule.synthetic}


def canonical(data) -> bytes:
    return (json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode("ascii")


def content_hash(rule) -> str:
    return hashlib.sha256(canonical(content_record(rule))).hexdigest()


def _exact(name: str, data, expected) -> dict:
    if not isinstance(data, dict) or set(data) != set(expected):
        extra = sorted(set(data) - set(expected)) if isinstance(data, dict) else data
        raise RegistryError(f"{name} carries only its schema's fields; refused: {extra}")
    return data


@dataclass(frozen=True, slots=True)
class AuthorizedSource:
    """A source genuine rules may cite: one edition of one work, for one school, with its witness and rights basis."""

    id: str
    school: ProducingSystem
    work: str
    edition: str
    language: str
    witness_url: str
    witness_sha256: str
    rights_basis: str

    def __post_init__(self):
        for name in ("id", "work", "edition", "language", "witness_url", "rights_basis"):
            _text(f"source {name}", self.__getattribute__(name))
        if not isinstance(self.school, ProducingSystem):
            raise RegistryError("an authorized source names its school")
        if not isinstance(self.witness_sha256, str) or _SHA256.fullmatch(self.witness_sha256) is None:
            raise RegistryError("an authorized source pins its witness by SHA-256")


@dataclass(frozen=True, slots=True)
class Verification:
    """An independent verifier's review of one genuine rule version and variant (H5 s4; ADR-0130)."""

    rule: RuleId
    version: int
    variant: str
    verifier: str
    transcription_sha256: str
    reviewed: tuple

    def __post_init__(self):
        if not isinstance(self.rule, RuleId) or isinstance(self.version, bool) or not isinstance(self.version, int):
            raise RegistryError("a verification names a rule version")
        _text("verification variant", self.variant)
        _text("verifier", self.verifier)
        if not isinstance(self.transcription_sha256, str) or _SHA256.fullmatch(self.transcription_sha256) is None:
            raise RegistryError("a verification pins the verifier's transcription by SHA-256")
        if self.reviewed != VERIFIED_ASPECTS:
            raise RegistryError(f"a verification reviews exactly {list(VERIFIED_ASPECTS)}")


@dataclass(frozen=True, slots=True)
class Attestation:
    """One human review of one genuine rule version and variant, with no transcription (ADR-0136 s9.1)."""

    rule: RuleId
    version: int
    variant: str
    verifier: str
    method: str
    ai_assistance: str
    reviewed: tuple
    reviewed_record: str
    source: str
    witness_sha256: str
    locator: str
    decision: str
    confirmations: tuple

    def __post_init__(self):
        if not isinstance(self.rule, RuleId) or isinstance(self.version, bool) or not isinstance(self.version, int):
            raise RegistryError("an attestation names a rule version")
        for name in ("variant", "verifier", "source", "locator"):
            _text(f"attestation {name}", self.__getattribute__(name))
        if self.method != ATTESTATION_METHOD or self.decision not in ASPECTS_BY_DECISION:
            raise RegistryError(f"an attestation is a {ATTESTATION_METHOD} under {ATTESTATION_DECISION} or "
                                f"{KP_ATTESTATION_DECISION}")
        require_unassisted(self.ai_assistance)
        if self.reviewed != ASPECTS_BY_DECISION[self.decision]:
            raise RegistryError(f"an attestation reviews exactly {list(ASPECTS_BY_DECISION[self.decision])}")
        for name in ("reviewed_record", "witness_sha256"):
            value = self.__getattribute__(name)
            if not isinstance(value, str) or _SHA256.fullmatch(value) is None:
                raise RegistryError(f"an attestation pins its {name.replace('_', ' ')} by SHA-256")
        if not isinstance(self.confirmations, tuple) or not self.confirmations or \
                any(not isinstance(item, str) or _SHA256.fullmatch(item) is None for item in self.confirmations):
            raise RegistryError("an attestation names the owner's confirmations by SHA-256")


#: Each attestation decision and exactly what its reviews cover.
ASPECTS_BY_DECISION = {ATTESTATION_DECISION: ATTESTED_ASPECTS, KP_ATTESTATION_DECISION: KP_ATTESTED_ASPECTS}


def require_unassisted(ai_assistance) -> None:
    if ai_assistance != "none":
        raise RegistryError("an attestation records a review made without AI assistance (ADR-0136 s8, P1)")


def require_confirmation(entry: dict) -> None:
    _text("confirmation text", entry["text"])
    if hashlib.sha256(entry["text"].encode("utf-8")).hexdigest() != entry["sha256"]:
        raise RegistryError(f"confirmation {entry['id']!r}: its SHA-256 is not that of its text")


ATTESTATION_FIELDS = ("rule", "version", "variant", "verifier", "method", "ai_assistance", "reviewed", "reviewed_record",
                      "source", "witness_sha256", "locator", "decision", "confirmations")


def attestation_from_record(data) -> Attestation:
    data = _exact("an attestation", data, ATTESTATION_FIELDS)
    number = data["rule"]
    if isinstance(number, bool) or not isinstance(number, int) or not 1 <= number <= RUL_LAST:
        raise RegistryError(f"an attestation names an issued rule number: {number!r}")
    if not isinstance(data["reviewed"], list) or not isinstance(data["confirmations"], list):
        raise RegistryError("an attestation lists what was reviewed and the confirmations")
    return Attestation(**{**data, "rule": RuleId.from_number(number), "reviewed": tuple(data["reviewed"]),
                          "confirmations": tuple(data["confirmations"])})


def load_attestations(path: Path, pinned_sha256: str, decision: str = ATTESTATION_DECISION) -> tuple:
    """The pinned attestations: the file's bytes match the pin; every confirmation's SHA-256 is that of its exact text;
    every attestation names all of them. Anything else fails closed."""

    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise RegistryError(f"the attestations cannot be read: {exc}") from exc
    if hashlib.sha256(raw).hexdigest() != pinned_sha256:
        raise RegistryError("the attestations' bytes do not match the pinned hash; refusing to load")
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise RegistryError(f"the attestations are not valid JSON: {exc}") from exc
    data = _exact("the attestations", data, ("schema", "decision", "confirmations", "attestations"))
    if data["schema"] != ATTESTATION_SCHEMA or data["decision"] != decision or \
            not isinstance(data["confirmations"], list) or not isinstance(data["attestations"], list):
        raise RegistryError("not an attestation file of this schema")
    hashes = []
    for entry in data["confirmations"]:
        entry = _exact("a confirmation", entry, ("id", "text", "sha256"))
        require_confirmation(entry)
        hashes.append(entry["sha256"])
    attestations = tuple(attestation_from_record(record) for record in data["attestations"])
    if any(item.decision != decision for item in attestations):
        raise RegistryError(f"every attestation in this file is made under {decision}")
    if any(item.confirmations != tuple(hashes) for item in attestations):
        raise RegistryError("every attestation names every one of the owner's recorded confirmations (ADR-0136 s9.1)")
    return attestations


def statement_digest(statement: str) -> str:
    """The SHA-256 of a statement after the declared normalisation: Unicode NFC, whitespace collapsed."""

    return hashlib.sha256(unicodedata.normalize("NFC", " ".join(statement.split())).encode("utf-8")).hexdigest()


def source_from_record(data) -> AuthorizedSource:
    data = _exact("an authorized source", data, ("id", "school", "work", "edition", "language", "witness_url",
                                                 "witness_sha256", "rights_basis"))
    try:
        school = ProducingSystem(data["school"])
    except ValueError as exc:
        raise RegistryError(f"an authorized source names an unknown school: {exc}") from exc
    return AuthorizedSource(id=data["id"], school=school, work=data["work"], edition=data["edition"],
                            language=data["language"], witness_url=data["witness_url"],
                            witness_sha256=data["witness_sha256"], rights_basis=data["rights_basis"])


def verification_from_record(data) -> Verification:
    data = _exact("a verification", data, ("rule", "version", "variant", "verifier", "transcription_sha256", "reviewed"))
    number = data["rule"]
    if isinstance(number, bool) or not isinstance(number, int) or not 1 <= number <= RUL_LAST:
        raise RegistryError(f"a verification names an issued rule number: {number!r}")
    if not isinstance(data["reviewed"], list):
        raise RegistryError("a verification lists what it reviewed")
    return Verification(rule=RuleId.from_number(number), version=data["version"], variant=data["variant"],
                        verifier=data["verifier"], transcription_sha256=data["transcription_sha256"],
                        reviewed=tuple(data["reviewed"]))


def _require_authorized(data: dict, sources: tuple) -> None:
    """A rule not marked synthetic is published only if it cites an authorized source of its own school, at a locator
    naming chapter, verse and page. Checked before the rule is built, so an unauthorized one is refused for this."""

    if data["synthetic"] is not False:
        return
    citation = data["citation"]
    source = citation["source"] if isinstance(citation, dict) and "source" in citation else None
    listed = [item for item in sources if item.id == source]
    if not listed or listed[0].school.value != data["school"]:
        raise RegistryError("the registry publishes synthetic rules only, unless a rule cites an authorized source of "
                            "its own school (ADR-0120 D1, AC11; ADR-0130)")
    require_locator(data["school"], citation["locator"] if "locator" in citation else None, source)


def require_kp_witness(source: str, locator: str) -> None:
    """A KP locator's witness part names the record's own cited source (ADR-0139 s14.2)."""

    if locator.split(";", 1)[0] != source:
        raise RegistryError(f"a KP locator names its record's own source, {source!r}, as its witness: {locator!r} "
                            f"(ADR-0139 s14.2)")


def require_locator(school: str, locator, source: str | None = None) -> None:
    """A genuine rule's locator is in its school's format: a KP source's in the six approved parts (KP_LOCATOR_PATTERN;
    ADR-0139 s12), every other school's naming chapter, verse and page (LOCATOR_PATTERN; ADR-0130), unchanged."""

    if school == ProducingSystem.KP.value:
        if not isinstance(locator, str) or KP_LOCATOR_PATTERN.fullmatch(locator) is None:
            raise RegistryError(f"a genuine KP rule's locator names witness; edition; Reader; chapter, heading or question; "
                                f"printed page; PDF page: {locator!r} (ADR-0139 s12)")
        if source is not None:
            require_kp_witness(source, locator)
        return
    if not isinstance(locator, str) or LOCATOR_PATTERN.fullmatch(locator) is None:
        raise RegistryError(f"a genuine rule's locator names chapter, verse and page in its edition: {locator!r} "
                            f"(ADR-0130)")


def rule_from_record(data, sources: tuple = ()) -> RegistryRule:
    """Rebuild a published rule, refusing any key the schema does not define (no free text, no code). A rule not
    marked synthetic needs an authorized source among `sources`; with none, only synthetic rules are accepted."""

    data = _exact("a rule record", data, RECORD_FIELDS)
    _require_authorized(data, sources)
    citation = _exact("citation", data["citation"], ("source", "locator"))
    certification = _exact("certification", data["certification"],
                           ("transcription_fidelity", "source_attribution", "applicability_conditions",
                            "measured_performance"))
    number = data["rule"]
    if isinstance(number, bool) or not isinstance(number, int) or not 1 <= number <= RUL_LAST:
        raise RegistryError(f"a published rule number must be an issued integer: {number!r}")
    if not isinstance(data["activation_conditions"], list) or not isinstance(data["known_variants"], list):
        raise RegistryError("activation conditions and known variants are lists")
    try:
        school, polarity, domain = (ProducingSystem(data["school"]), Polarity(data["polarity"]),
                                    Domain(data["domain"]))
        states = [ClaimState(certification[name]) for name in
                  ("transcription_fidelity", "source_attribution", "applicability_conditions")]
    except ValueError as exc:
        raise RegistryError(f"a rule record names an unknown value: {exc}") from exc
    return RegistryRule(
        rule=RuleId.from_number(number), key=data["key"], version=data["version"], variant=data["variant"],
        school=school, citation=Citation(source=citation["source"], locator=citation["locator"]),
        statement=data["statement"], condition=_condition_from(data["condition"]),
        activation_conditions=tuple(_condition_from(item) for item in data["activation_conditions"]),
        effect=data["effect"], polarity=polarity, domain=domain, known_variants=tuple(data["known_variants"]),
        certification=CertificationLevel(transcription_fidelity=states[0], source_attribution=states[1],
                                         applicability_conditions=states[2],
                                         measured_performance=certification["measured_performance"]),
        declared_strength=data["declared_strength"], synthetic=data["synthetic"], content_hash=data["content_hash"])


def read_history(path: Path) -> dict:
    """The RUL allocation history: number -> (key, school). Contiguous from 1, unique, never reused (ADR-0121)."""

    try:
        data = json.loads(path.read_bytes())
    except (OSError, ValueError) as exc:
        raise RegistryError(f"the RUL allocation history cannot be read: {exc}") from exc
    data = _exact("the allocation history", data, ("schema", "allocations"))
    if data["schema"] != HISTORY_SCHEMA or not isinstance(data["allocations"], list):
        raise RegistryError("not an allocation history of this schema")
    bound, keys = {}, set()
    for position, entry in enumerate(data["allocations"], 1):
        entry = _exact("an allocation", entry, ("number", "key", "school"))
        if entry["number"] != position:
            raise RegistryError(f"allocation {position} records number {entry['number']}; numbers are issued once, "
                                f"in order, from 1, and never reused")
        if entry["key"] in keys:
            raise RegistryError(f"rule key {entry['key']!r} was issued twice")
        try:
            school = ProducingSystem(entry["school"])
        except ValueError as exc:
            raise RegistryError(f"allocation {position} names an unknown school") from exc
        keys.add(entry["key"])
        bound[position] = (entry["key"], school)
    return bound


class RuleRegistry:
    """The published rules of one verified snapshot. Construct only through load_registry or pinned()."""

    def __init__(self, rules: tuple, snapshot_sha256: str, sources: tuple = (), verifications: tuple = (),
                 attestations: tuple = ()):
        self._rules = {(item.rule, item.version, item.variant): item for item in rules}
        self.snapshot_sha256 = snapshot_sha256
        self._sources = tuple(sources)
        self._verifications = tuple(verifications)
        self._attestations = tuple(attestations)

    def attestations(self) -> tuple:
        return self._attestations

    def sources(self) -> tuple:
        return self._sources

    def verifications(self) -> tuple:
        return self._verifications

    def lookup(self, rule: RuleId, version: int, variant: str) -> RegistryRule:
        """The published rule for this exact identity, version and explicit variant; anything else is refused."""

        if not isinstance(rule, RuleId) or not isinstance(variant, str):
            raise RegistryError("a lookup names a RUL identifier, a version and an explicit variant")
        if (rule, version, variant) not in self._rules:
            raise RegistryError(f"{rule} version {version} variant {variant!r} is not registered")
        return self._rules[(rule, version, variant)]

    def rules(self) -> tuple:
        return tuple(self._rules[identity] for identity in sorted(self._rules))

    def versions(self, rule: RuleId) -> tuple:
        found = sorted({version for identity, version, _variant in self._rules if identity == rule})
        if not found:
            raise RegistryError(f"{rule} is not registered")
        return tuple(found)

    def variants(self, rule: RuleId, version: int) -> tuple:
        found = sorted(variant for identity, number, variant in self._rules if (identity, number) == (rule, version))
        if not found:
            raise RegistryError(f"{rule} version {version} is not registered")
        return tuple(found)

    def by_key(self, key: str) -> RuleId:
        found = {item.rule for item in self._rules.values() if item.key == key}
        if len(found) != 1:
            raise RegistryError(f"rule key {key!r} is not registered")
        return found.pop()

    def rule_version(self, rule: RuleId, version: int, variant: str) -> RuleVersion:
        """The evidence store's view of one published synthetic rule: what it must match exactly to register it. A genuine
        rule is published for citation only and is never projected, so no evidence can name it (ADR-0130). Every path
        into evidence, registration and every evidence read alike, goes through here and fails closed."""

        item = self.lookup(rule, version, variant)
        if item.synthetic is not True:
            return self._admitted_genuine(item)
        return RuleVersion(rule=item.rule, version=item.version, spec=RuleSpec(
            school=item.school, content_hash=item.content_hash, knowledge_snapshot_hash=self.snapshot_sha256,
            declared_strength=item.declared_strength, variant=item.variant,
            provenance=RecordProvenance(source="the pinned rule registry", method="published snapshot",
                                        schema_version=SNAPSHOT_SCHEMA),
            data_class=DataClass.SYNTHETIC))


    def _admitted_genuine(self, item: RegistryRule) -> RuleVersion:
        """A genuine rule's rule version: only one of the twelve version-2 records ADR-0136 admits, from the verified
        publication itself, identified as genuine by its provenance (P4(a)). Everything else is refused."""

        identity: RuleId = item.rule
        listed = (identity.number, item.version, item.variant, item.content_hash)
        if self.snapshot_sha256 == KP_VERIFIED_PINNED_SNAPSHOT_SHA256 and listed in KP_ADMITTED_RECORDS:
            require_kp_verified_record(item)
            return RuleVersion(rule=item.rule, version=item.version, spec=RuleSpec(
                school=item.school, content_hash=item.content_hash, knowledge_snapshot_hash=self.snapshot_sha256,
                declared_strength=item.declared_strength, variant=item.variant,
                provenance=RecordProvenance(source="the verified KP sourced publication",
                                            method="published snapshot; human-review attestation (ADR-0139)",
                                            schema_version=SOURCED_SNAPSHOT_SCHEMA),
                data_class=DataClass.SYNTHETIC, synthetic_reference=False))
        if self.snapshot_sha256 != VERIFIED_PINNED_SNAPSHOT_SHA256 or listed not in EVIDENCE_ADMITTED_RECORDS:
            raise RegistryError(f"{item.rule} version {item.version} variant {item.variant!r} is a genuine rule: "
                                f"published for citation and never projected into evidence until INTERPRETATION is "
                                f"entered (ADR-0130)")
        require_verified_record(item)
        return RuleVersion(rule=item.rule, version=item.version, spec=RuleSpec(
            school=item.school, content_hash=item.content_hash, knowledge_snapshot_hash=self.snapshot_sha256,
            declared_strength=item.declared_strength, variant=item.variant,
            provenance=RecordProvenance(source="the verified sourced publication",
                                        method="published snapshot; human-review attestation (ADR-0136)",
                                        schema_version=SOURCED_SNAPSHOT_SCHEMA),
            data_class=DataClass.SYNTHETIC, synthetic_reference=False))


def load_registry(directory: Path, pinned_sha256: str, manifest_name: str = MANIFEST_NAME,
                  attestations: tuple = ()) -> RuleRegistry:
    """Load and verify a snapshot. A missing file, a changed byte, a changed pin, a schema violation, an identity
    the history never issued, or a rebinding each fails closed (ADR-0120 AC5; ADR-0121)."""

    try:
        manifest = json.loads((directory / manifest_name).read_bytes())
    except (OSError, ValueError) as exc:
        raise RegistryError(f"the snapshot manifest cannot be read: {exc}") from exc
    manifest = _exact("the manifest", manifest, ("schema", "snapshot", "sha256"))
    if manifest["schema"] != MANIFEST_SCHEMA or not isinstance(manifest["snapshot"], str) or \
            "/" in manifest["snapshot"] or "\\" in manifest["snapshot"]:
        raise RegistryError("not a snapshot manifest of this schema")
    if manifest["sha256"] != pinned_sha256:
        raise RegistryError("the manifest's snapshot hash differs from the pinned hash; refusing to load")
    try:
        raw = (directory / manifest["snapshot"]).read_bytes()
    except OSError as exc:
        raise RegistryError(f"the pinned snapshot cannot be read: {exc}") from exc
    if hashlib.sha256(raw).hexdigest() != pinned_sha256:
        raise RegistryError("the snapshot's bytes do not match the pinned hash; refusing to load")
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise RegistryError(f"the snapshot is not valid JSON: {exc}") from exc
    sourced = isinstance(data, dict) and "sources" in data
    data = _exact("the snapshot", data, ("schema", "rules", "sources", "verifications") if sourced else ("schema", "rules"))
    if data["schema"] != (SOURCED_SNAPSHOT_SCHEMA if sourced else SNAPSHOT_SCHEMA) or \
            not isinstance(data["rules"], list) or not data["rules"]:
        raise RegistryError("not a rule snapshot of this schema")
    sources, verifications = (), ()
    if sourced:
        if not isinstance(data["sources"], list) or not isinstance(data["verifications"], list):
            raise RegistryError("a sourced snapshot lists its sources and verifications")
        sources = tuple(source_from_record(record) for record in data["sources"])
        verifications = tuple(verification_from_record(record) for record in data["verifications"])
        if len({item.id for item in sources}) != len(sources):
            raise RegistryError("an authorized source is listed once")
    rules = tuple(rule_from_record(record, sources) for record in data["rules"])
    if attestations:
        _require_verified(rules, verifications, attestations, sources)
    else:
        _require_verified(rules, verifications)
    issued = read_history(directory / HISTORY_NAME)
    identities = set()
    for item in rules:
        rule_id: RuleId = item.rule
        if rule_id.number not in issued:
            raise RegistryError(f"{item.rule} was never issued by the authoring process; a snapshot never allocates")
        binding = issued[rule_id.number]
        if binding != (item.key, item.school):
            raise RegistryError(f"{item.rule} is bound to {binding[0]!r} ({binding[1].value}) in the allocation "
                                f"history; the snapshot rebinds it to {item.key!r} ({item.school.value})")
        identity = (item.rule, item.version, item.variant)
        if identity in identities:
            raise RegistryError(f"{item.rule} version {item.version} variant {item.variant!r} is published twice")
        identities.add(identity)
    for rule in {item.rule for item in rules}:
        versions = sorted({item.version for item in rules if item.rule == rule})
        if versions != list(range(1, len(versions) + 1)):
            raise RegistryError(f"{rule}'s published versions are not 1..n: {versions}")
    return RuleRegistry(rules, pinned_sha256, sources, verifications, attestations)


def _require_verified(rules: tuple, verifications: tuple, attestations: tuple = (), sources: tuple = ()) -> None:
    """A genuine rule's claim marked independently checked needs a verification of that exact version and variant,
    whose transcription matches the published statement; a verification names a published genuine rule (H5 s4). Or,
    instead, exactly one human-review attestation that binds it (ADR-0136 s9.2): never both."""

    genuine = {(item.rule, item.version, item.variant): item for item in rules if item.synthetic is not True}
    checked = {}
    for entry in verifications:
        identity = (entry.rule, entry.version, entry.variant)
        if identity not in genuine or identity in checked:
            raise RegistryError(f"{entry.rule} v{entry.version} {entry.variant!r}: a verification names one published "
                                f"genuine rule, once")
        checked[identity] = entry
    attested = {}
    for entry in attestations:
        identity = (entry.rule, entry.version, entry.variant)
        require_single_check(identity, genuine, checked, attested)
        attested[identity] = entry
    for identity, item in genuine.items():
        if identity in attested:
            require_attested(item, attested[identity], genuine, sources)
            continue
        certification = item.certification
        claims = (certification.transcription_fidelity, certification.source_attribution,
                  certification.applicability_conditions)
        if ClaimState.INDEPENDENTLY_CHECKED not in claims:
            continue
        if identity not in checked:
            raise RegistryError(f"{item.rule} v{item.version} {item.variant!r} is marked independently checked with no "
                                f"independent verification (H5 s4; ADR-0130)")
        if checked[identity].transcription_sha256 != statement_digest(item.statement):
            raise RegistryError(f"{item.rule} v{item.version} {item.variant!r}: the independent transcription does not "
                                f"match the published statement (ADR-0130)")


def require_single_check(identity: tuple, genuine: dict, checked: dict, attested: dict) -> None:
    """An attestation names one published genuine rule, once, and never one that a verification also checks."""

    rule, version, variant = identity
    if identity not in genuine or identity in attested:
        raise RegistryError(f"{rule} v{version} {variant!r}: an attestation names one published genuine rule, once "
                            f"(ADR-0136 s9.1)")
    if identity in checked:
        raise RegistryError(f"{rule} v{version} {variant!r} is both verified and attested; a record has one independent "
                            f"check (ADR-0136 s9.2)")


def require_verified_record(item: RegistryRule) -> None:
    """The record is the verified publication's own, field for field: a record built or changed elsewhere is refused."""

    if item != verified().lookup(item.rule, item.version, item.variant):
        raise RegistryError(f"{item.rule} version {item.version} variant {item.variant!r} is not the verified "
                            f"publication's record (ADR-0136 s9.3 D2)")


def require_attested(item: RegistryRule, attestation: Attestation, genuine: dict, sources: tuple) -> None:
    """An attested record is a version 2 that differs from the version 1 that was reviewed only in its claim states and
    declared strength; its claims are those P2 approves; and the attestation names that version 1, the record's source,
    the source's witness and the record's locator (ADR-0136 s9.1, s9.2)."""

    identity: RuleId = item.rule
    first = (item.rule, 1, item.variant)
    reviewed = genuine[first] if first in genuine else None
    if item.version != 2 or reviewed is None or attestation.reviewed_record != reviewed.content_hash:
        raise RegistryError(f"{identity} v{item.version} {item.variant!r}: an attestation binds a version 2 to the "
                            f"version 1 that was reviewed, by its content hash (ADR-0136 s9.1)")
    unchanged = ("version", "certification", "declared_strength")
    if {name: value for name, value in content_record(item).items() if name not in unchanged} != \
            {name: value for name, value in content_record(reviewed).items() if name not in unchanged}:
        raise RegistryError(f"{identity} v2 {item.variant!r} differs from the reviewed version 1 in more than its claim "
                            f"states and declared strength (ADR-0136 s9.3 D1)")
    level = item.certification
    if (level.transcription_fidelity, level.source_attribution, level.applicability_conditions) != \
            (ClaimState.INDEPENDENTLY_CHECKED, ClaimState.INDEPENDENTLY_CHECKED, ClaimState.NOT_ASSESSED):
        raise RegistryError(f"{identity} v2 {item.variant!r}: an attested record's transcription fidelity and source "
                            f"attribution are independently checked and its applicability is not assessed (ADR-0136 P2)")
    witness = [source.witness_sha256 for source in sources if source.id == item.citation.source]
    if (attestation.source, attestation.locator) != (item.citation.source, item.citation.locator) or \
            witness != [attestation.witness_sha256]:
        raise RegistryError(f"{identity} v2 {item.variant!r}: the attestation's source, witness or locator is not the "
                            f"record's (ADR-0136 s9.1)")


def require_kp_verified_record(item: RegistryRule) -> None:
    """The record is the KP verified publication's own, field for field (ADR-0139 s14.2)."""

    if item != kp_verified().lookup(item.rule, item.version, item.variant):
        raise RegistryError(f"{item.rule} version {item.version} variant {item.variant!r} is not the KP verified "
                            f"publication's record (ADR-0139 s14.2)")


def admitted_identity(item: RegistryRule) -> tuple:
    """A record as EVIDENCE_ADMITTED_RECORDS lists it: (RUL number, version, variant, content hash)."""

    identity: RuleId = item.rule
    return identity.number, item.version, item.variant, item.content_hash


def require_verified_history(published: RuleRegistry, citation_only: RuleRegistry) -> None:
    """The verified publication keeps the citation-only publication's history: its version-1 records are those records
    exactly, every rule has versions 1 and 2 only, and its version-2 records are exactly the ones ADR-0136 admits
    (ADR-0136 E1, E2)."""

    first = tuple(item for item in published.rules() if item.version == 1)
    if first != citation_only.rules():
        raise RegistryError("the verified publication's version-1 records are not the citation-only publication's, "
                            "exactly (ADR-0136 E1)")
    for rule in {item.rule for item in published.rules()}:
        if published.versions(rule) != (1, 2):
            raise RegistryError(f"{rule} has versions {published.versions(rule)} in the verified publication; it has "
                                f"versions 1 and 2 only (ADR-0136 E1)")
    second = {admitted_identity(item) for item in published.rules() if item.version == 2}
    if second != EVIDENCE_ADMITTED_RECORDS:
        raise RegistryError("the verified publication's version-2 records are not exactly the twelve ADR-0136 admits")
    # Every admitted record is attested, and nothing else is: an admitted record is marked independently checked, which
    # _require_verified refuses without an attestation, and require_attested refuses an attestation of any version 1.


_PINNED: list = []
_VERIFIED: list = []
_KP_FIXTURES: list = []
_KP_VERIFIED: list = []


def require_kp_genuine(published: RuleRegistry) -> None:
    """A KP genuine publication lists its sources and holds genuine KP rules only, each on KP-P's condition: KP-D and any
    other group stay deferred (ADR-0139 s12, s14.2)."""

    if not published.sources() or not published.rules():
        raise RegistryError("a KP genuine publication lists its sources and at least one rule")
    for item in published.rules():
        parameters = dict(item.condition.parameters)
        if item.synthetic is not False or item.school is not ProducingSystem.KP or \
                item.condition.kind != "cusp_sublord_signifies" or item.activation_conditions or \
                (parameters["cusp"], parameters["houses"]) not in KP_GENUINE_CONDITIONS:
            raise RegistryError(f"{item.rule} is not a genuine KP rule on KP-P's condition; KP-D and every other KP group "
                                f"stay deferred (ADR-0139 s12)")


def require_kp_verified_history(published: RuleRegistry, citation_only: RuleRegistry) -> None:
    """The KP verified publication keeps the citation-only one's history: its version-1 records are those exactly, every
    rule has versions 1 and 2 only, and its version-2 records are exactly the admitted ones (ADR-0139 s14.2)."""

    if tuple(item for item in published.rules() if item.version == 1) != citation_only.rules():
        raise RegistryError("the KP verified publication's version-1 records are not the citation-only publication's, "
                            "exactly (ADR-0139 s14.2)")
    for rule in {item.rule for item in published.rules()}:
        if published.versions(rule) != (1, 2):
            raise RegistryError(f"{rule} has versions {published.versions(rule)} in the KP verified publication; it has "
                                f"versions 1 and 2 only (ADR-0139 s14.2)")
    if {admitted_identity(item) for item in published.rules() if item.version == 2} != KP_ADMITTED_RECORDS:
        raise RegistryError("the KP verified publication's version-2 records are not exactly those ADR-0139 admits")


def require_kp_fixtures(published: RuleRegistry) -> None:
    """The KP fixture publication holds synthetic KP rules only, each on a certified KP condition (ADR-0139 s9.2)."""

    if published.sources() or not published.rules():
        raise RegistryError("the KP fixture publication lists no source and at least one rule")
    for item in published.rules():
        parameters = dict(item.condition.parameters)
        if item.synthetic is not True or item.school is not ProducingSystem.KP or \
                item.condition.kind != "cusp_sublord_signifies" or item.activation_conditions or \
                (parameters["cusp"], parameters["houses"]) not in KP_CERTIFIED_CONDITIONS:
            raise RegistryError(f"{item.rule} is not a synthetic KP fixture on a certified KP condition (ADR-0139 s9.2)")


def sourced() -> RuleRegistry:
    """The separately pinned provisional publication. This is NEVER the evidence registry."""

    published = load_registry(DATA_DIR, SOURCED_PINNED_SNAPSHOT_SHA256, SOURCED_MANIFEST_NAME)
    if not published.sources() or any(item.synthetic for item in published.rules()):
        raise RegistryError("the separately pinned publication is not genuinely sourced")
    return published


def pinned() -> RuleRegistry:
    """The registry the evidence store uses: the snapshot under engine/, verified against the pin in this module."""

    if not _PINNED:
        _PINNED.append(load_registry(DATA_DIR, PINNED_SNAPSHOT_SHA256))
    return _PINNED[0]


def verified() -> RuleRegistry:
    """The verified publication (ADR-0136 s9.3 D1), with its attestations and its history checked. It is not the
    synthetic evidence registry: only its twelve admitted version-2 records reach evidence, through rule_version()."""

    if not _VERIFIED:
        attestations = load_attestations(DATA_DIR / ATTESTATIONS_NAME, ATTESTATIONS_SHA256)
        published = load_registry(DATA_DIR, VERIFIED_PINNED_SNAPSHOT_SHA256, VERIFIED_MANIFEST_NAME, attestations)
        if not published.sources() or any(item.synthetic for item in published.rules()):
            raise RegistryError("the verified publication is not genuinely sourced")
        require_verified_history(published, sourced())
        _VERIFIED.append(published)
    return _VERIFIED[0]


def kp_fixtures() -> RuleRegistry:
    """The synthetic KP fixture publication (ADR-0139 s9.2). Never the evidence-pinned registry."""

    if not _KP_FIXTURES:
        published = load_registry(DATA_DIR, KP_FIXTURE_PINNED_SNAPSHOT_SHA256, KP_FIXTURE_MANIFEST_NAME)
        require_kp_fixtures(published)
        _KP_FIXTURES.append(published)
    return _KP_FIXTURES[0]


def kp_sourced() -> RuleRegistry:
    """The KP citation-only publication (ADR-0139 s14.2). Never the evidence registry."""

    published = load_registry(DATA_DIR, KP_SOURCED_PINNED_SNAPSHOT_SHA256, KP_SOURCED_MANIFEST_NAME)
    require_kp_genuine(published)
    return published


def kp_verified() -> RuleRegistry:
    """The KP verified publication, with its attestations and history checked (ADR-0139 s14.2): only its admitted
    version-2 record reaches evidence, through rule_version()."""

    if not _KP_VERIFIED:
        attestations = load_attestations(DATA_DIR / KP_ATTESTATIONS_NAME, KP_ATTESTATIONS_SHA256, KP_ATTESTATION_DECISION)
        published = load_registry(DATA_DIR, KP_VERIFIED_PINNED_SNAPSHOT_SHA256, KP_VERIFIED_MANIFEST_NAME, attestations)
        require_kp_genuine(published)
        require_kp_verified_history(published, kp_sourced())
        _KP_VERIFIED.append(published)
    return _KP_VERIFIED[0]


def publishes(registry: RuleRegistry, rule: RuleId) -> bool:
    return any(item.rule == rule for item in registry.rules())


def kp_fixture_identity(rule: RuleId) -> bool:
    """Whether evidence resolves this RUL identity from the KP fixture publication: it publishes the rule and the
    evidence-pinned registry does not (ADR-0139 s9.2). Every version and variant of such an identity is KP evidence."""

    return not publishes(pinned(), rule) and publishes(kp_fixtures(), rule)


def kp_genuine_identity(rule: RuleId) -> bool:
    """Whether this RUL identity is a genuine KP rule: the KP citation-only publication publishes it and the
    evidence-pinned registry does not. Every version and variant of it is KP evidence (ADR-0139 s14.2)."""

    return not publishes(pinned(), rule) and publishes(kp_sourced(), rule)


def kp_admitted(rule: RuleId, version: int, variant: str) -> bool:
    """Whether this rule version is the genuine KP record ADR-0139 admits into evidence."""

    return (rule.number, version, variant) in {(number, published, name)
                                               for number, published, name, _hash in KP_ADMITTED_RECORDS}


def admitted(rule: RuleId, version: int, variant: str) -> bool:
    """Whether this rule version is one of the twelve genuine identities ADR-0136 admits into evidence."""

    return (rule.number, version, variant) in {(number, published, name)
                                               for number, published, name, _hash in EVIDENCE_ADMITTED_RECORDS}


def for_evidence(rule: RuleId, version: int, variant: str) -> RuleRegistry:
    """The publication evidence resolves this rule version from: the verified publication for exactly the twelve
    identities ADR-0136 admits, unless the synthetic registry publishes the rule; the synthetic registry for everything
    else, so every other lookup, and its refusal, is unchanged (ADR-0136 s9.3 D2)."""

    synthetic = pinned()
    if admitted(rule, version, variant) and not publishes(synthetic, rule):
        return verified()
    if kp_admitted(rule, version, variant) and not publishes(synthetic, rule):
        return kp_verified()
    if kp_fixture_identity(rule):
        return kp_fixtures()
    return synthetic


__all__ = ["CONDITION_SCHEMA", "Citation", "ClaimState", "CertificationLevel", "Condition", "RegistryError",
           "RegistryRule", "RuleRegistry", "content_hash", "content_record", "canonical", "load_registry", "pinned",
           "read_history", "rule_from_record", "PINNED_SNAPSHOT_SHA256", "DATA_DIR", "AuthorizedSource", "Verification",
           "LOCATOR_PATTERN", "SOURCED_SNAPSHOT_SCHEMA", "VERIFIED_ASPECTS", "source_from_record", "statement_digest",
           "verification_from_record", "SOURCED_PINNED_SNAPSHOT_SHA256", "SOURCED_MANIFEST_NAME", "sourced",
           "Attestation", "ATTESTED_ASPECTS", "ATTESTATION_SCHEMA", "ATTESTATIONS_NAME", "ATTESTATIONS_SHA256",
           "EVIDENCE_ADMITTED_RECORDS", "VERIFIED_MANIFEST_NAME", "VERIFIED_PINNED_SNAPSHOT_SHA256", "attestation_from_record",
           "for_evidence", "load_attestations", "publishes", "require_attested", "require_verified_history", "verified",
           "require_confirmation", "require_single_check", "require_unassisted", "require_verified_record",
           "admitted_identity", "admitted", "KP_CERTIFIED_CONDITIONS", "KP_FIXTURE_MANIFEST_NAME",
           "KP_FIXTURE_PINNED_SNAPSHOT_SHA256", "KP_LOCATOR_PATTERN", "require_locator", "kp_fixture_identity", "kp_fixtures", "require_kp_fixtures",
           "KP_GENUINE_CONDITIONS", "KP_SOURCED_PINNED_SNAPSHOT_SHA256", "KP_SOURCED_MANIFEST_NAME",
           "KP_VERIFIED_PINNED_SNAPSHOT_SHA256", "KP_VERIFIED_MANIFEST_NAME", "KP_ATTESTATIONS_NAME",
           "KP_ATTESTATIONS_SHA256", "KP_ATTESTATION_DECISION", "KP_ATTESTED_ASPECTS", "KP_ADMITTED_RECORDS",
           "ASPECTS_BY_DECISION", "require_kp_witness", "require_kp_verified_record", "require_kp_genuine",
           "require_kp_verified_history", "kp_sourced", "kp_verified", "kp_genuine_identity", "kp_admitted"]
