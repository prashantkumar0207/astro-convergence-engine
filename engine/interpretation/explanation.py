"""Deterministic explanation of an application record (ADR-0133 I5; Q8 s7; H5 s3; ADR-0135; ACCEPTED).

render() takes a record and the chart it came from, and nothing else. There is no text input of any kind: the chart
is numbers only and is identified by its origin digest, so no caller or generated text can add a rule, generalise one,
change a calculated value or make a claim (CEO HOLD H1). The record is verified first (application.verify): its content
hash, the published rule it names, the chart's origin, and every evaluation recomputed from that chart (CEO HOLD H2).
Every sentence is then built from the verified record, the chart's certified facts and the registry that published the
rule (the evidence-pinned registry, or the sourced publication ADR-0135 activates), from fixed templates. A sourced
rule's explanation also states its source and that no human has verified it (S2-3 is unmet).

The fixed closing sentence states what the record is not: a prediction, a timing, a confidence or a measured
performance. There is no LLM client and no network access here.
"""

from __future__ import annotations

import engine.evidence.rule_registry as rule_registry
from engine.interpretation.application import (
    Application, ApplicationRecord, SyntheticChart, is_sourced, verify, verify_application,
)

#: The one sentence every explanation ends with.
NON_CLAIM_TEXT = ("This is not a prediction: no event, timing, window or confidence is stated, no performance has been "
                  "measured, and the chart is synthetic.")
#: The fixed sentence every sourced record's explanation carries (ADR-0135 S9; S2-3 unmet).
SOURCED_TEXT = ("This is a provisional, citation-only source rule: no human has verified its transcription or attribution "
                "(S2-3 is unmet), its applicability is not assessed, and it is applied here to a synthetic chart only, with "
                "whole-sign houses (ADR-0133 D3; ADR-0135).")
CLAIM_LABELS = {"transcription_fidelity": "transcription fidelity", "source_attribution": "source attribution",
                "applicability_conditions": "applicability", "measured_performance": "measured performance"}


def _pairs(pairs: tuple) -> str:
    return ", ".join(f"{name} {list(value) if isinstance(value, tuple) else value}" for name, value in pairs)


def _claim(value) -> str:
    return "none" if value is None else value.replace("_", " ")


def render(record: ApplicationRecord, chart: SyntheticChart) -> tuple:
    """The explanation of one record, verified against the chart it came from, sentence by sentence."""

    item = verify(record, chart)
    sourced = is_sourced(record.registry_snapshot_sha256)
    lines = [f"{record.rule} version {record.version}, variant {record.variant} ({record.key}), {record.school} school, "
             f"applied to the synthetic chart with origin digest {record.chart_origin_sha256}.",
             f"Statement, from the {'citation-only sourced publication' if sourced else 'evidence-pinned registry'}: "
             f"{item.statement}",
             f"Citation: {item.citation.source}, {item.citation.locator}."]
    if sourced:
        source = [entry for entry in rule_registry.sourced().sources() if entry.id == item.citation.source][0]
        lines.append(f"Source: {source.work}, {source.edition}; witness SHA-256 {source.witness_sha256}.")
    for index, evaluation in enumerate(record.evaluations):
        role = "Condition" if index == 0 else "Activation condition"
        lines.append(f"{role} {evaluation.kind} ({_pairs(evaluation.parameters)}): from {record.certified_input}, "
                     f"{_pairs(evaluation.facts)}; it {'holds' if evaluation.holds else 'does not hold'}.")
    lines.append(f"Outcome: the rule {'fired' if record.fired else 'did not fire'}; its declared polarity is "
                 f"{record.declared_polarity}.")
    lines.append("Claims: " + "; ".join(f"{CLAIM_LABELS[name]} {_claim(value)}" for name, value in record.claims) + ".")
    if sourced:
        lines.append(SOURCED_TEXT)
    lines.append(NON_CLAIM_TEXT)
    return tuple(lines)


def render_application(application: Application, chart: SyntheticChart) -> tuple:
    """Every variant's explanation, in the registry's order, and a statement of disagreement where there is one."""

    verify_application(application, chart)
    lines = []
    for record in application.records:
        lines.extend(render(record, chart))
    if is_sourced(application.records[0].registry_snapshot_sha256):
        lines.append(f"The variants {', '.join(record.variant for record in application.records)} are separate source "
                     f"readings; each is stated as its source gives it, and none is preferred.")
    if application.variants_disagree:
        variants = ", ".join(f"{record.variant} ({record.declared_polarity})" for record in application.records)
        lines.append(f"The variants disagree in polarity: {variants}. All are kept, and none is preferred.")
    return tuple(lines)
