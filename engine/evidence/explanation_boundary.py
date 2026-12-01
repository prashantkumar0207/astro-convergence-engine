"""The explanation boundary (ADR-0130; ADR-0137; H5 s3; the Charter's "Complete product contract" s7 and AT13; Q8 s7).

An explanation is never accepted as text. It is a structured candidate that only names references: the evidence items
in scope, and for each segment a closed kind and, where the kind needs one, a closed field or an input index. There is
no free-text field anywhere in the contract, so generated text has nowhere to state a rule, apply one, or override a
calculated value.

A no-answer segment names its kind and nothing else, and renders one neutral abstention. A candidate never selects a
reason for not answering: every such reason would be a claim about the evidence or the question that the candidate
chose and the boundary cannot verify, so a candidate that offers one is refused.

- parse() reads a candidate strictly and fails closed: any key, kind, field or type the contract does not define is
  refused, as is any string where a reference is required.
- admit() resolves every reference through trusted data only: each item through the evidence store's checked reads
  (ADR-0124, ADR-0125, ADR-0127; ADR-0136 E10), and each rule through the publication bound to that checked item,
  rule_registry.for_evidence(), the same resolver the checked read uses: the evidence-pinned registry for a synthetic
  rule, the verified publication for the twelve admitted version-2 records (ADR-0137 B1). A registry a caller supplies is
  never a source: it must publish exactly the same record, or the explanation is refused as substituted content (B2).
  A genuine rule's statement is refused unless the same candidate states its claims (B4). Anything that does not
  resolve is refused.
- render() produces every sentence deterministically from that trusted data. Nothing in a candidate becomes text.
- render_layers() gives each sentence its one fixed layer, fact, interpretation or limitation, and ends with a fixed
  sentence stating that nothing is a prediction (B5). There is no prediction layer.
- render_segment() renders one segment of a synthetic rule's evidence, as before. It refuses every rule segment of a
  genuine rule: those render only inside render(), after checked admission and claim disclosure (CEO finding F2 on
  PR #74).

There is no LLM client and no network access here. A later LLM may only submit a candidate; what a user reads is
always what render() produces from the evidence and the registry.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

import engine.evidence.rule_registry as rule_registry
from engine.evidence.evidence import CONFIDENCE_COMPONENTS, EvidenceItem, UntimedNatal
from engine.evidence.evidence_identifiers import EvidenceId, IdentifierError
from engine.evidence.evidence_store import EvidenceStore
from engine.evidence.store import StoreError

EXPLANATION_SCHEMA = "ace-explanation-candidate-v1"


class BoundaryError(ValueError):
    """A candidate explanation the boundary refuses."""


class SegmentKind(Enum):
    RULE_STATEMENT = "rule_statement"
    RULE_CITATION = "rule_citation"
    CHART_FACT = "chart_fact"
    CALCULATED_INPUT = "calculated_input"
    TIMING = "timing"
    POLARITY = "polarity"
    UNCERTAINTY = "uncertainty"
    NO_ANSWER = "no_answer"
    CLAIM_STATES = "claim_states"


class Layer(Enum):
    """What a rendered sentence is (ADR-0137 B5; Q8 s7's exit criterion). Nothing is a prediction."""

    FACT = "fact"
    INTERPRETATION = "interpretation"
    LIMITATION = "limitation"


#: The one sentence a no-answer segment renders. It asserts nothing about the evidence, the rules or the question.
ABSTENTION_TEXT = "No answer is given."
#: The one timing sentence of an untimed natal item, after its EVD identifier (ADR-0134 U9). It states no date or window.
UNTIMED_TEXT = "states no period: it is an untimed natal placement."
#: The timing sentence of an untimed KP item (ADR-0139 KD5). It states no date or window.
KP_UNTIMED_TEXT = "states no period: it is an untimed natal KP cusp signification."
#: The disclosure every genuine KP rule's claim states carry (ADR-0139 s14.2; N2): what is ACE's, and what is never claimed.
KP_INFERENCE_TEXT = ("Its signification uses ACE's aspect convention (N2), an ACE-defined inference disclosed and not "
                     "independently checked; its applicability is not assessed, and where it does not fire it claims "
                     "nothing, no denial included.")
CHART_FIELDS = ("varga", "planets", "houses", "signs", "significators")
UNCERTAINTY_FIELDS = CONFIDENCE_COMPONENTS + ("historical_performance",)
#: Each kind's keys, exactly. Nothing else may appear in a segment.
SEGMENT_KEYS = {
    SegmentKind.RULE_STATEMENT: ("kind", "evidence"),
    SegmentKind.RULE_CITATION: ("kind", "evidence"),
    SegmentKind.CHART_FACT: ("kind", "evidence", "field"),
    SegmentKind.CALCULATED_INPUT: ("kind", "evidence", "index"),
    SegmentKind.TIMING: ("kind", "evidence"),
    SegmentKind.POLARITY: ("kind", "evidence"),
    SegmentKind.UNCERTAINTY: ("kind", "evidence", "field"),
    SegmentKind.NO_ANSWER: ("kind",),
    SegmentKind.CLAIM_STATES: ("kind", "evidence"),
}
#: The one layer of each kind's sentence. Total over SegmentKind; layer_of() refuses a kind it does not name.
LAYER_OF = {
    SegmentKind.CHART_FACT: Layer.FACT, SegmentKind.CALCULATED_INPUT: Layer.FACT, SegmentKind.TIMING: Layer.FACT,
    SegmentKind.RULE_STATEMENT: Layer.INTERPRETATION, SegmentKind.RULE_CITATION: Layer.INTERPRETATION,
    SegmentKind.POLARITY: Layer.INTERPRETATION, SegmentKind.CLAIM_STATES: Layer.INTERPRETATION,
    SegmentKind.UNCERTAINTY: Layer.LIMITATION, SegmentKind.NO_ANSWER: Layer.LIMITATION,
}
#: The sentence every layered explanation ends with. It is true whatever the segments state: a dated item's timing and
#: any supplied confidence or performance are restated as recorded, never computed here (CEO finding F1 on PR #74).
NON_PREDICTION_TEXT = ("This explanation issues no prediction: it restates recorded evidence and published rules, and any "
                       "timing, confidence or performance it states is carried as recorded, never computed by ACE, and "
                       "claims no predictive accuracy.")
#: The segment kinds that state a rule.
RULE_KINDS = (SegmentKind.RULE_STATEMENT, SegmentKind.RULE_CITATION, SegmentKind.CLAIM_STATES)
CLAIM_LABELS = (("transcription_fidelity", "transcription fidelity"), ("source_attribution", "source attribution"),
                ("applicability_conditions", "applicability"))
FIELDS = {SegmentKind.CHART_FACT: CHART_FIELDS, SegmentKind.UNCERTAINTY: UNCERTAINTY_FIELDS}
CANDIDATE_KEYS = ("schema", "scope", "segments")


@dataclass(frozen=True, slots=True)
class Segment:
    """One reference. `field` is one of the closed field names for its kind; it is never text to show."""

    kind: SegmentKind
    evidence: EvidenceId | None = None
    field: str | None = None
    index: int | None = None


@dataclass(frozen=True, slots=True)
class Explanation:
    scope: tuple
    segments: tuple


def _exact(name: str, data, keys: tuple) -> dict:
    if not isinstance(data, dict) or set(data) != set(keys):
        found = sorted(data) if isinstance(data, dict) else type(data).__name__
        raise BoundaryError(f"{name} carries exactly {list(keys)}; refused: {found}. A candidate holds references, "
                            f"never text (ADR-0130)")
    return data


def _evidence_id(value) -> EvidenceId:
    if not isinstance(value, str):
        raise BoundaryError("an evidence reference is an EVD identifier")
    try:
        return EvidenceId(value)
    except IdentifierError as exc:
        raise BoundaryError(f"not an EVD identifier: {value!r}") from exc


def parse(candidate) -> Explanation:
    """Read a candidate strictly. Every key, kind, field and type must be the contract's own; anything else fails."""

    data = _exact("a candidate explanation", candidate, CANDIDATE_KEYS)
    if data["schema"] != EXPLANATION_SCHEMA:
        raise BoundaryError("not a candidate explanation of this schema")
    if not isinstance(data["scope"], list) or not data["scope"]:
        raise BoundaryError("a candidate names the evidence in its scope")
    scope = tuple(_evidence_id(value) for value in data["scope"])
    if len(set(scope)) != len(scope):
        raise BoundaryError("each evidence item is in scope once")
    if not isinstance(data["segments"], list) or not data["segments"]:
        raise BoundaryError("a candidate has at least one segment")
    segments = []
    for raw in data["segments"]:
        if not isinstance(raw, dict) or "kind" not in raw or not isinstance(raw["kind"], str):
            raise BoundaryError("a segment names its kind")
        try:
            kind = SegmentKind(raw["kind"])
        except ValueError as exc:
            raise BoundaryError(f"an undeclared segment kind: {raw['kind']!r}") from exc
        raw = _exact(f"a {kind.value} segment", raw, SEGMENT_KEYS[kind])
        if kind is SegmentKind.NO_ANSWER:
            segments.append(Segment(kind=kind))
            continue
        evidence = _evidence_id(raw["evidence"])
        field = index = None
        if kind in FIELDS:
            if raw["field"] not in FIELDS[kind]:
                raise BoundaryError(f"a {kind.value} segment names one of {list(FIELDS[kind])}; refused: "
                                    f"{raw['field']!r}")
            field = raw["field"]
        if kind is SegmentKind.CALCULATED_INPUT:
            index = raw["index"]
            if isinstance(index, bool) or not isinstance(index, int) or index < 0:
                raise BoundaryError("a calculated-input segment names an input by its index")
        segments.append(Segment(kind=kind, evidence=evidence, field=field, index=index))
    return Explanation(scope=scope, segments=tuple(segments))


def _authoritative(item: EvidenceItem) -> rule_registry.RegistryRule:
    """The rule as the publication bound to this checked item publishes it (ADR-0137 B1)."""

    publication = rule_registry.for_evidence(item.rule.rule, item.rule.version, item.rule.variant)
    try:
        return publication.lookup(item.rule.rule, item.rule.version, item.rule.variant)
    except rule_registry.RegistryError as exc:
        raise BoundaryError(f"{exc}: a rule is explained only as the publication bound to its evidence publishes "
                            f"it") from exc


def require_unsubstituted(published: rule_registry.RegistryRule, supplied: rule_registry.RegistryRule) -> None:
    if supplied != published:
        raise BoundaryError(f"{published.rule} v{published.version} {published.variant!r}: the registry supplied publishes "
                            f"other content for it; a rule is explained only as its evidence's publication gives it "
                            f"(ADR-0137 B2)")


def _published(item: EvidenceItem, registry: rule_registry.RuleRegistry | None) -> rule_registry.RegistryRule:
    """The authoritative record. A registry the caller supplies is not a source: it must publish that same record."""

    published = _authoritative(item)
    if registry is not None:
        try:
            supplied = registry.lookup(item.rule.rule, item.rule.version, item.rule.variant)
        except rule_registry.RegistryError as exc:
            raise BoundaryError(f"{exc}: a rule is explained only as the pinned registry publishes it") from exc
        require_unsubstituted(published, supplied)
    return published


def require_claims_disclosed(explanation: Explanation, items: dict) -> None:
    """A genuine rule's statement is shown only with its claim states (ADR-0137 B4; H5 s4)."""

    disclosed = {segment.evidence for segment in explanation.segments if segment.kind is SegmentKind.CLAIM_STATES}
    for segment in explanation.segments:
        if segment.kind is SegmentKind.RULE_STATEMENT and _authoritative(items[segment.evidence]).synthetic is not True \
                and segment.evidence not in disclosed:
            raise BoundaryError(f"{segment.evidence} names a genuine rule: its statement is shown only with a claim_states "
                                f"segment for the same item (ADR-0137 B4)")


def admit(explanation: Explanation, store: EvidenceStore, registry: rule_registry.RuleRegistry) -> dict:
    """Resolve every reference through trusted data, or refuse. Returns the scope's items, read through the store's
    checked reads. Nothing is taken from the candidate but its references."""

    if not isinstance(explanation, Explanation):
        raise BoundaryError("only a parsed explanation is admitted")
    items = {}
    for evidence_id in explanation.scope:
        try:
            items[evidence_id] = store.load(evidence_id)
        except StoreError as exc:
            raise BoundaryError(f"{evidence_id} fails the evidence read checks: {exc}") from exc
    for segment in explanation.segments:
        if segment.kind is SegmentKind.NO_ANSWER:
            continue
        if segment.evidence not in items:
            raise BoundaryError(f"{segment.evidence} is not in the explanation's scope")
        item = items[segment.evidence]
        if segment.kind in (SegmentKind.RULE_STATEMENT, SegmentKind.RULE_CITATION, SegmentKind.CLAIM_STATES):
            _published(item, registry)
        if segment.kind is SegmentKind.CALCULATED_INPUT and segment.index >= len(item.lineage.inputs):
            raise BoundaryError(f"{segment.evidence} records no calculated input {segment.index}")
    require_claims_disclosed(explanation, items)
    return items


def _join(values) -> str:
    return ", ".join(str(value) for value in values) if values else "none recorded"


def _source_of(published: rule_registry.RegistryRule):
    sources = rule_registry.for_evidence(published.rule, published.version, published.variant).sources()
    found = [source for source in sources if source.id == published.citation.source]
    return found[0] if found else None


def _claims(published: rule_registry.RegistryRule) -> str:
    level = published.certification
    states = "; ".join(f"{label} {level.__getattribute__(name).value.replace('_', ' ')}" for name, label in CLAIM_LABELS)
    identity = f"{published.rule} v{published.version} ({published.variant})"
    if published.synthetic is True:
        return f"{identity} claims: {states}; measured performance none. It is a synthetic fixture rule with no " \
               f"interpretive meaning."
    attested = [entry for entry in rule_registry.for_evidence(published.rule, published.version, published.variant)
                .attestations() if (entry.rule, entry.version, entry.variant) == (published.rule, published.version,
                                                                                   published.variant)]
    sentence = f"{identity} claims: {states}; measured performance none."
    if attested:
        sentence += (f" Independently checked by a {attested[0].method.replace('_', ' ')} by {attested[0].verifier} "
                     f"({attested[0].decision}), with no transcription.")
    if published.school.value == "kp":
        sentence += f" {KP_INFERENCE_TEXT}"
    return sentence


def _rule_sentence(segment: Segment, item: EvidenceItem, registry: rule_registry.RuleRegistry | None) -> str:
    """The sentence of one rule segment, from the publication bound to the item."""

    reference = item.rule
    if segment.kind is SegmentKind.RULE_STATEMENT:
        published = _published(item, registry)
        return f"{reference.rule} v{reference.version} ({reference.variant}): {published.statement}"
    if segment.kind is SegmentKind.RULE_CITATION:
        published = _published(item, registry)
        source = None if published.synthetic is True else _source_of(published)
        extra = "" if source is None else f" ({source.work}, {source.edition}; witness SHA-256 {source.witness_sha256})"
        return f"{reference.rule} v{reference.version} ({reference.variant}) is cited to {published.citation.source}, " \
               f"{published.citation.locator}{extra}."
    return _claims(_published(item, registry))


def require_admitted_path(segment: Segment, item: EvidenceItem | None) -> None:
    """A genuine rule's segments render only inside render(), after checked admission and claim disclosure (F2)."""

    if segment.kind in RULE_KINDS and _authoritative(item).synthetic is not True:
        raise BoundaryError(f"{item.rule.rule} v{item.rule.version} {item.rule.variant!r} is a genuine rule: its sentences "
                            f"are rendered only through render(), after checked admission and claim disclosure "
                            f"(ADR-0137 B4)")


def _render_admitted(segment: Segment, item: EvidenceItem | None, registry: rule_registry.RuleRegistry | None) -> str:
    """Inside render() only, after admit(): a genuine rule's sentences come from _rule_sentence, every other one from
    render_segment()."""

    if segment.kind in RULE_KINDS and _authoritative(item).synthetic is not True:
        return _rule_sentence(segment, item, registry)
    return render_segment(segment, item, registry)


def render_segment(segment: Segment, item: EvidenceItem | None, registry: rule_registry.RuleRegistry | None) -> str:
    """One sentence, built only from the evidence item and the publication bound to it. A genuine rule's segments are
    refused here (require_admitted_path)."""

    if segment.kind is SegmentKind.NO_ANSWER:
        return ABSTENTION_TEXT
    reference = item.rule
    if segment.kind in RULE_KINDS:
        require_admitted_path(segment, item)
        return _rule_sentence(segment, item, registry)
    if segment.kind is SegmentKind.CHART_FACT:
        value = item.chart_context.__getattribute__(segment.field)
        shown = value if isinstance(value, str) else _join(value)
        return f"{segment.evidence} reads {segment.field} {shown} in chart {item.chart.chart_label}."
    if segment.kind is SegmentKind.CALCULATED_INPUT:
        calculated = item.lineage.inputs[segment.index]
        return f"{segment.evidence} uses {calculated.fact}, calculated under {calculated.provenance.profile_name}."
    if segment.kind is SegmentKind.TIMING and type(item.timing) is UntimedNatal:
        kp = item.timing.basis.value == "kp_cusp_signification"
        return f"{segment.evidence} {KP_UNTIMED_TEXT if kp else UNTIMED_TEXT}"
    if segment.kind is SegmentKind.TIMING:
        timing = item.timing
        return f"{segment.evidence} applies to the {timing.kind.value} period {timing.label}, {timing.start} to {timing.end}."
    if segment.kind is SegmentKind.POLARITY:
        return f"{segment.evidence} is recorded as {item.polarity.value}."
    if segment.field == "historical_performance":
        performance = item.historical_performance
        return f"{segment.evidence}: historical performance " + \
            ("is absent." if performance is None else f"is {performance.value} over {performance.sample_size} cases.")
    supplied = item.confidence.__getattribute__(segment.field)
    return f"{segment.evidence}: {segment.field} " + ("is absent." if supplied is None else f"is {supplied.value}.")


def render(candidate, store: EvidenceStore, registry: rule_registry.RuleRegistry | None = None) -> tuple:
    """Parse, admit and render a candidate. Every sentence returned comes from trusted data."""

    explanation = parse(candidate)
    items = admit(explanation, store, registry)
    return tuple(_render_admitted(segment, None if segment.evidence is None else items[segment.evidence], registry)
                 for segment in explanation.segments)


def layer_of(kind: SegmentKind) -> Layer:
    if kind not in LAYER_OF:
        raise BoundaryError(f"the {kind.value} kind has no output layer; every sentence is fact, interpretation or "
                            f"limitation (ADR-0137 B5)")
    return LAYER_OF[kind]


def render_layers(candidate, store: EvidenceStore, registry: rule_registry.RuleRegistry | None = None) -> tuple:
    """render(), with each sentence's one layer, ending with the fixed non-prediction sentence (ADR-0137 B5)."""

    explanation = parse(candidate)
    lines = render(candidate, store, registry)
    return tuple((layer_of(segment.kind).value, line) for segment, line in zip(explanation.segments, lines)) + \
        ((Layer.LIMITATION.value, NON_PREDICTION_TEXT),)


__all__ = ["ABSTENTION_TEXT", "EXPLANATION_SCHEMA", "BoundaryError", "Explanation", "Segment", "SegmentKind", "admit",
           "parse", "render", "render_segment", "KP_INFERENCE_TEXT", "Layer", "LAYER_OF", "NON_PREDICTION_TEXT", "layer_of", "render_layers",
           "require_claims_disclosed", "require_unsubstituted", "require_admitted_path", "RULE_KINDS"]
