"""Verified KP natal projection and the evidence store's KP verifier (ADR-0139 KD5; stage S1).

An untimed KP item has exactly one correct form for its chart and its rule, and expected_kp_item() builds it: the entity
chart's recorded birth input is recomputed by the KP kernel under KP_KRISHNAMURTI (engine.kp.chart.kp_chart), the KP
fixture rule's condition is evaluated on it by KP_SIGNIFICATOR_V1 (engine.kp_interpretation.conditions), and the rule
must fire. A rule that does not fire is not evidence of its opposite, and no item is made.

- verify_kp_item() is the store's KP verifier: on every persist and every checked read of an untimed KP item it rebuilds
  the expected item from the entity chart and refuses any difference.
- kp_store() opens an evidence store that holds it. A store without it refuses every untimed KP item.
- project_kp() turns one verified, fired KP application record into evidence, only if the record's chart is the entity
  chart's recorded birth input: a substituted chart is refused.

The timing is always UntimedNatal(KP_CUSP_SIGNIFICATION). It projects the synthetic KP fixture rules (stage S1) and KP-P,
the admitted genuine KP record, from the KP verified publication its rule version resolves to (stage S2, ADR-0139 s14.2),
each admitted by the checks of the publication its pin names. This
module imports nothing from engine.parashari, engine.interpretation or engine.projection.natal (ADR-0139 K7). Nothing here
predicts, scores or computes confidence, and every chart is synthetic.
"""

from __future__ import annotations

from dataclasses import fields
from pathlib import Path

import engine.evidence.rule_registry as rule_registry
from engine.evidence.entity import ChartCandidate, DataClass
from engine.evidence.evidence import (
    CONFIDENCE_COMPONENTS, KP_PROJECTION_PROVENANCE, CalculatedInput, ChartContext, ChartReference, Confidence, Domain,
    EvidenceItem, Lineage, ProducingSystem, RuleReference, UntimedBasis, UntimedNatal,
)
from engine.evidence.evidence_identifiers import EvidenceId, RuleId
from engine.evidence.evidence_store import EvidenceStore
from engine.evidence.identifiers import EntityId
from engine.kp_interpretation import application
from engine.evidence.factors import FactorSet, factor_set
from engine.kp_interpretation.conditions import KpEvaluation, evaluate, read_set


class KpProjectionError(ValueError):
    """A record, chart or item the KP natal projection refuses."""


def kp_origin(candidate: ChartCandidate) -> application.KpOrigin:
    """The KP kernel's input, exactly as the entity chart records it."""

    if type(candidate) is not ChartCandidate:
        raise KpProjectionError("a KP natal projection reads an entity's recorded ChartCandidate")
    origin = candidate.origin
    return application.KpOrigin(local_datetime=origin.local_datetime, timezone=origin.timezone,
                                latitude=float(origin.latitude), longitude=float(origin.longitude))


def kernel_chart(candidate: ChartCandidate) -> application.KpSyntheticChart:
    """The entity chart, as a synthetic KP chart recomputed from its recorded birth input."""

    return application.KpSyntheticChart(kp_origin(candidate), DataClass.SYNTHETIC)


def fact_text(evaluation: KpEvaluation) -> str:
    parameters = ", ".join(f"{name} {list(value) if isinstance(value, tuple) else value}"
                           for name, value in evaluation.parameters)
    facts = ", ".join(f"{name} {list(value) if isinstance(value, tuple) else value}" for name, value in evaluation.facts)
    return f"{evaluation.kind} ({parameters}): {facts}"


def expected_kp_item(entity: EntityId, chart: ChartReference, candidate: ChartCandidate,
                     rule: RuleReference, recomputes: EvidenceId | None = None) -> EvidenceItem:
    """The one untimed KP item the KP kernel and the authoritative published KP rule give for this chart."""

    registry = rule_registry.for_evidence(rule.rule, rule.version, rule.variant)
    try:
        published = registry.lookup(rule.rule, rule.version, rule.variant)
        version = registry.rule_version(rule.rule, rule.version, rule.variant)
        application.admit_published(published, registry)
    except (rule_registry.RegistryError, application.KpApplicationError) as exc:
        raise KpProjectionError(f"{rule.rule} v{rule.version} {rule.variant!r} is not a published, admitted KP rule: "
                                f"{exc}") from exc
    try:
        facts = kernel_chart(candidate).chart()
        evaluations = tuple(evaluate(condition, facts) for condition in (published.condition,
                                                                          *published.activation_conditions))
    except ValueError as exc:
        raise KpProjectionError(f"{rule.rule} cannot be applied to this chart: {exc}") from exc
    if not all(evaluation.holds for evaluation in evaluations):
        raise KpProjectionError(f"{rule.rule} v{rule.version} {rule.variant!r} does not fire on this chart; a rule that "
                                f"does not fire is not evidence of its opposite (ADR-0139 KD6)")
    first = dict(evaluations[0].facts)
    return EvidenceItem(
        entity=entity, domain=Domain.JATAKA, question=None, producing_system=ProducingSystem.KP, rule=rule,
        declared_strength=version.spec.declared_strength, measured_reliability=None,
        lineage=Lineage(inputs=tuple(CalculatedInput(fact=fact_text(evaluation), provenance=facts.provenance)
                                     for evaluation in evaluations), inputs_complete=True, derivations_complete=True),
        chart=chart, chart_context=ChartContext(varga="D1", planets=(first["sub_lord"],), houses=tuple(
            sorted(first["signification_set"])), signs=(), significators=(first["sub_lord"],)),
        timing=UntimedNatal(basis=UntimedBasis.KP_CUSP_SIGNIFICATION), polarity=published.polarity,
        confidence=Confidence(**{name: None for name in CONFIDENCE_COMPONENTS}), historical_performance=None,
        derived_from=(), recomputes=recomputes, provenance=KP_PROJECTION_PROVENANCE, data_class=DataClass.SYNTHETIC)


def expected_factor_set(item: EvidenceItem, candidate: ChartCandidate) -> FactorSet:
    """The full read-set of the item's KP rule on its entity chart, recomputed by the KP kernel (ADR-0142 W2, W4): the
    store records it on write and recomputes it on every checked read."""

    published = rule_registry.for_evidence(item.rule.rule, item.rule.version, item.rule.variant).lookup(
        item.rule.rule, item.rule.version, item.rule.variant)
    facts = kernel_chart(candidate).chart()
    read = {factor for condition in (published.condition, *published.activation_conditions)
            for factor in read_set(condition, facts)}
    return factor_set(facts.provenance.profile_name, read)


def verify_kp_item(item: EvidenceItem, candidate: ChartCandidate) -> None:
    """The evidence store's KP verifier: the item must be exactly expected_kp_item() for its entity, chart and rule."""

    if type(item) is not EvidenceItem or type(item.timing) is not UntimedNatal or \
            item.timing.basis is not UntimedBasis.KP_CUSP_SIGNIFICATION:
        raise KpProjectionError("the KP verifier checks untimed KP items only")
    # A recomputation's link is validated by the store (same entity, rule and system); its content is re-derived here.
    expected = expected_kp_item(item.entity, item.chart, candidate, item.rule, item.recomputes)
    differing = [field.name for field in fields(EvidenceItem)
                 if item.__getattribute__(field.name) != expected.__getattribute__(field.name)]
    if differing:
        raise KpProjectionError(f"the item differs from its chart's certified KP evidence in {', '.join(differing)}")


def kp_store(path: Path | str) -> EvidenceStore:
    """An evidence store that admits untimed KP items, each verified by verify_kp_item on write and on read."""

    return EvidenceStore(path, kp_verifier=verify_kp_item)


def entity_chart(store: EvidenceStore, entity: EntityId, chart: ChartReference) -> ChartCandidate:
    history = store.entities.history(entity)
    if chart.entity_revision > len(history):
        raise KpProjectionError(f"{entity} has no revision {chart.entity_revision}")
    _number, subject, _reason = history[chart.entity_revision - 1]
    found = [candidate for candidate in subject.charts if candidate.label == chart.chart_label]
    if len(found) != 1:
        raise KpProjectionError(f"{chart.chart_label!r} is not one chart of {entity}")
    return found[0]


def require_entity_origin(chart: application.KpSyntheticChart, candidate: ChartCandidate) -> None:
    if chart.origin.digest() != kp_origin(candidate).digest():
        raise KpProjectionError("the record's chart is not the entity chart's recorded birth input (ADR-0139 K1)")


def project_kp(store: EvidenceStore, record: application.KpApplicationRecord, chart: application.KpSyntheticChart,
               entity: EntityId, at: ChartReference) -> EvidenceId:
    """Persist the untimed KP evidence of one verified, fired KP application record, made on the entity chart."""

    if store.kp_verifier is not verify_kp_item:
        raise KpProjectionError("KP evidence is projected only into a store holding the KP verifier (kp_store)")
    try:
        application.verify(record, chart)
    except application.KpApplicationError as exc:
        raise KpProjectionError(f"the KP application record does not verify against its chart: {exc}") from exc
    if record.fired is not True:
        raise KpProjectionError("a rule that did not fire is not evidence of its opposite; nothing is projected "
                                "(ADR-0139 KD6)")
    candidate = entity_chart(store, entity, at)
    require_entity_origin(chart, candidate)
    reference = RuleReference(rule=RuleId(record.rule), version=record.version, variant=record.variant)
    return store.persist(expected_kp_item(entity, at, candidate, reference))


__all__ = ["KpProjectionError", "entity_chart", "expected_factor_set", "expected_kp_item", "fact_text", "kernel_chart", "kp_origin", "kp_store",
           "project_kp", "require_entity_origin", "verify_kp_item"]
