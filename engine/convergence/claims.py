"""Claims: what each rule version asserts, so that items of two systems can be compared (ADR-0146 s2; DP-043 C9, s6.1).

A claim is the rule version's proposition (from a closed vocabulary), domain, scope, timing class and qualifiers. Claims are
published in `claim_publication.json`, pinned here by SHA-256, each bound to one rule version by its RUL number, version,
variant and content hash. They are never inferred from a rule's text.

This separate publication is the form DP-043 C9 takes in V1: adding a claim to a published rule as a new rule version would
move the pinned snapshots that the earlier gates preserve (ADR-0132 s3). A genuine rule carries a claim only when the owner
has approved that rule's claim by decision entry. None is approved in V1, so only synthetic fixture rules carry claims, and a
genuine analysis says that no reliable answer can be established, and why.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import engine.evidence.rule_registry as rule_registry
from engine.evidence.evidence_identifiers import RuleId

CLAIM_SCHEMA = "ace-claim-publication-v1"
CLAIM_PUBLICATION_NAME = "claim_publication.json"
CLAIM_PUBLICATION_PATH = Path(__file__).resolve().parent / CLAIM_PUBLICATION_NAME
#: The pinned claim publication. Changing it requires changing this pin, in a reviewed commit (ADR-0146 Y1).
CLAIM_PUBLICATION_SHA256 = "8c5ccaa0636e9d0355e1f1931ec1e021af9e913165cb114ad73fd6ca97efe7e3"
#: The closed proposition vocabulary of V1: synthetic propositions only.
PROPOSITIONS = ("synthetic.proposition-a", "synthetic.proposition-b")
#: What V1 compares: untimed natal propositions on the D1 chart (ADR-0142 s1).
V1_DOMAIN, V1_SCOPE, V1_TIMING = "jataka", "natal-d1", "untimed-natal"
#: Genuine rule versions whose claim the owner has approved, by (RUL number, version, variant): none in V1 (ADR-0146 s2).
OWNER_APPROVED_GENUINE = frozenset()


class ClaimError(ValueError):
    """A claim or claim publication this module refuses."""


@dataclass(frozen=True, slots=True)
class Claim:
    proposition: str
    domain: str
    scope: str
    timing_class: str
    qualifiers: tuple


@dataclass(frozen=True, slots=True)
class ClaimEntry:
    rule: RuleId
    version: int
    variant: str
    content_hash: str
    claim: Claim


def require_vocabulary(claim: Claim) -> None:
    if claim.proposition not in PROPOSITIONS or (claim.domain, claim.scope, claim.timing_class) != (V1_DOMAIN, V1_SCOPE,
                                                                                                   V1_TIMING) or \
            not isinstance(claim.qualifiers, tuple):
        raise ClaimError(f"a claim's proposition, domain, scope and timing class come from the closed V1 vocabulary: "
                         f"{claim!r} (ADR-0146 Y1)")


def require_bound(entry: ClaimEntry) -> rule_registry.RegistryRule:
    """The claim names a published rule version, by its content hash, in the publication evidence resolves it from."""

    try:
        published = rule_registry.for_evidence(entry.rule, entry.version, entry.variant).lookup(
            entry.rule, entry.version, entry.variant)
    except rule_registry.RegistryError as exc:
        raise ClaimError(f"{entry.rule} v{entry.version} {entry.variant!r}: a claim names a published rule version: "
                         f"{exc}") from exc
    if published.content_hash != entry.content_hash:
        raise ClaimError(f"{entry.rule} v{entry.version} {entry.variant!r}: the claim is bound to another content hash than "
                         f"the published rule's (ADR-0146 Y1)")
    return published


def require_approved(entry: ClaimEntry, published: rule_registry.RegistryRule) -> None:
    identity: RuleId = entry.rule
    if published.synthetic is not True and (identity.number, entry.version, entry.variant) not in OWNER_APPROVED_GENUINE:
        raise ClaimError(f"{entry.rule} v{entry.version} {entry.variant!r} is a genuine rule: its claim needs the owner's "
                         f"approval by decision entry, and none is approved in V1 (ADR-0146 s2)")


def load_claims(path: Path = CLAIM_PUBLICATION_PATH, pinned_sha256: str = CLAIM_PUBLICATION_SHA256) -> dict:
    """The pinned claims, keyed by (RuleId, version, variant). Anything altered, unlisted, unbound or unapproved fails
    closed."""

    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != pinned_sha256:
        raise ClaimError("the claim publication's bytes do not match the pinned hash; refusing to load (ADR-0146 Y1)")
    data = json.loads(raw)
    if not isinstance(data, dict) or set(data) != {"schema", "decision", "claims"} or data["schema"] != CLAIM_SCHEMA:
        raise ClaimError("not a claim publication of this schema")
    found = {}
    for record in data["claims"]:
        claim = Claim(proposition=record["proposition"], domain=record["domain"], scope=record["scope"],
                      timing_class=record["timing_class"], qualifiers=tuple(record["qualifiers"]))
        require_vocabulary(claim)
        entry = ClaimEntry(rule=RuleId.from_number(record["rule"]), version=record["version"], variant=record["variant"],
                           content_hash=record["content_hash"], claim=claim)
        require_approved(entry, require_bound(entry))
        key = (entry.rule, entry.version, entry.variant)
        if key in found:
            raise ClaimError(f"{entry.rule} v{entry.version} {entry.variant!r} carries one claim")
        found[key] = entry
    return found


def claims() -> dict:
    """The pinned claims, read and validated again on every call, in a mapping of the caller's own. Nothing is cached, so
    nothing a caller does to the mapping it receives can reach a later lookup (CEO HOLD H2 on WP-C3)."""

    return load_claims()


def claim_of(rule: RuleId, version: int, variant: str, content_hash: str) -> Claim | None:
    """The claim of one rule version with this content hash, or None when it carries none."""

    key = (rule, version, variant)
    published = claims()
    if key not in published or published[key].content_hash != content_hash:
        return None
    return published[key].claim


__all__ = ["CLAIM_PUBLICATION_NAME", "CLAIM_PUBLICATION_PATH", "CLAIM_PUBLICATION_SHA256", "CLAIM_SCHEMA", "Claim", "ClaimEntry",
           "ClaimError", "OWNER_APPROVED_GENUINE", "PROPOSITIONS", "V1_DOMAIN", "V1_SCOPE", "V1_TIMING", "claim_of", "claims",
           "load_claims", "require_approved", "require_bound", "require_vocabulary"]
