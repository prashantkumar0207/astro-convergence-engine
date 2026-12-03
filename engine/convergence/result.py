"""The CONVERGENCE result (ADR-0146 WP-C3; DP-043 s5, s6; Charter AT11, AT13).

converge() answers one reading scope (an entity and a chart label) for one proposition, at one cut, in one mode (genuine or
synthetic), from checked evidence reads only:

1. items outside the reading scope are refused;
2. items of the other mode are excluded and listed: a genuine analysis reads no synthetic item, and a synthetic result is
   marked synthetic and is never genuine;
3. items whose rule version carries no claim, or an incompatible one (V1 compares only equal proposition, domain, scope,
   untimed-natal timing class and qualifiers), are listed as not compared, with their reasons;
4. compatible items are split by polarity, and each side is computed on its own by WP-C2 (support_units, compute): nothing is
   netted;
5. "could have disagreed" is answered per pair of units on a side (DP-043 s6.3, as clarified): only when each unit's system
   has a rule of the opposite polarity on the proposition in this mode, and the units are separated at the cut. Otherwise
   disagreement capability is "not established", with its reason; with no comparable pair, "not applicable";
6. the label (DP-043 s6.4, amended): insufficient evidence, conflict or moderate convergence. Strong convergence (I >= 2) is
   refused in V1;
7. the recorded birth-data certainty is an orthogonal qualifier; BTR is absent;
8. the identity is a SHA-256 over every element of DP-043 s5.

Correlation input is refused at the entry, whatever is later excluded (CE4). Each side decomposes into its units, each unit's
named dependencies, and the dependencies each pair of units shares (CE9).

Nothing here predicts, scores, weights or computes confidence. The minimal invalidating set describes invalidation of recorded
support, never the falsity of the proposition.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
from dataclasses import dataclass
from enum import Enum
from itertools import combinations

import engine.evidence.evidence_store as evidence_store
import engine.evidence.factors as factors_model
import engine.evidence.rule_registry as rule_registry
from engine.convergence import claims as claims_model
from engine.convergence.dependencies import dependency_catalogue, support_units
from engine.convergence.independence import Cut, Figures, compute, pair_class
from engine.evidence.evidence import UntimedNatal
from engine.evidence.evidence_identifiers import EvidenceId
from engine.evidence.identifiers import EntityId

SPEC_VERSION = "ace-convergence-result-v2"
#: The decision entry and architecture this result implements: part of its identity (DP-043 s5).
DECISION = "ADR-0146; DP-043 2.0.0"
ALGORITHM_VERSION = "ace-independence-v1: exact set packing; H4-positive independence; lexicographic minimum hitting set"
CAN_DISAGREE, NOT_ESTABLISHED, NOT_APPLICABLE = "could have disagreed", "not established", "not applicable"


class ConvergenceError(ValueError):
    """An input or result this module refuses."""


class Mode(Enum):
    GENUINE = "genuine"
    SYNTHETIC = "synthetic"


class Label(Enum):
    INSUFFICIENT = "insufficient evidence"
    CONFLICT = "conflict"
    MODERATE = "moderate convergence"
    STRONG = "strong convergence"


@dataclass(frozen=True, slots=True)
class SideUnit:
    """One support unit. `dependencies` is its sorted dependency keys at the cut, or None when its factor provenance is
    unavailable."""

    unit: str
    members: tuple
    system: str
    rules: tuple
    dependencies: tuple | None


@dataclass(frozen=True, slots=True)
class PairSharing:
    """One pair of units on a side: its exact class and every dependency key the two share, or None when either unit's
    factor provenance is unavailable."""

    first: str
    second: str
    relation: str
    shared: tuple | None


@dataclass(frozen=True, slots=True)
class Side:
    """One polarity's side: its figures, its units, every dependency they read (named), and what each pair shares."""

    polarity: str
    figures: Figures
    units: tuple
    dependencies: tuple
    sharing: tuple


@dataclass(frozen=True, slots=True)
class PairAnswer:
    polarity: str
    first: str
    second: str
    answer: str
    reason: str


@dataclass(frozen=True, slots=True)
class ConvergenceResult:
    specification: str
    decision: str
    algorithm: str
    mode: str
    entity: str
    chart_label: str
    proposition: str
    cut: str
    support: Side | None
    opposition: Side | None
    label: str
    answer: str
    disagreement: tuple
    excluded: tuple
    birth_data_certainty: tuple
    btr: str
    identity: str


def require_no_correlation(correlations) -> None:
    """V1 is structural-only: any correlation input, a null measurement included, is refused before anything is read, so no
    exclusion can bypass the refusal (CE4; CEO HOLD H1 on WP-C3). Only the empty tuple is no input."""

    if type(correlations) is not tuple or correlations:
        raise ConvergenceError("correlation input is refused: V1 is structural-only, and measurement may only ever lower a "
                               "count (DP-043 C3; CE4)")


def require_decomposed(side: Side) -> None:
    """Every dependency a unit reads, a pair shares or the minimal invalidating set holds is named, and every pair of units
    is present (CE9; CEO HOLD H3 on WP-C3)."""

    read = {key for unit in side.units for key in unit.dependencies or ()}
    shared = {key for pair in side.sharing for key in pair.shared or ()}
    if {entry.key for entry in side.dependencies} != read or not (shared | set(side.figures.invalidating_set)) <= read or \
            len(side.sharing) != side.figures.pair_total:
        raise ConvergenceError(f"the {side.polarity} side does not decompose into its named dependencies and pairs (CE9)")


def require_scope(items: dict, entity: EntityId, chart_label: str) -> None:
    outside = sorted(value.value for value, item in items.items()
                     if item.entity != entity or item.chart.chart_label != chart_label)
    if outside:
        raise ConvergenceError(f"items outside the reading scope ({entity}, chart {chart_label!r}) are refused: {outside} "
                               f"(ADR-0146 Y11)")


def require_not_strong(figures: Figures) -> None:
    if figures.independence >= 2:
        raise ConvergenceError("strong convergence (I >= 2) is not issued in V1: one entity's natal evidence shares its "
                               "origin, and no measurement is admitted (ADR-0146 Y7)")


def mode_exclusion(version, mode: Mode) -> str | None:
    """Why an item of this rule version is excluded from an analysis in this mode, or None when it is read (ADR-0146 Y3):
    a genuine analysis reads no synthetic item, and a synthetic analysis reads no genuine item."""

    synthetic = version.spec.synthetic_reference is not False
    if (mode is Mode.GENUINE) is synthetic:
        return f"a {'synthetic' if synthetic else 'genuine'} item is excluded from a {mode.value} analysis"
    return None


def label_of(support: Side | None, opposition: Side | None) -> Label:
    if support is not None and opposition is not None:
        return Label.CONFLICT
    side = support if support is not None else opposition
    if side is None or len({unit.system for unit in side.units}) < 2:
        return Label.INSUFFICIENT
    require_not_strong(side.figures)
    return Label.MODERATE


def _opposing_systems(proposition: str, polarity: str, mode: Mode) -> set:
    """The systems with a claimed rule of the opposite polarity on the proposition, in this mode."""

    found = set()
    for entry in claims_model.claims().values():
        published = rule_registry.for_evidence(entry.rule, entry.version, entry.variant).lookup(
            entry.rule, entry.version, entry.variant)
        if entry.claim.proposition == proposition and published.polarity.value not in (polarity, "neutral") and \
                published.synthetic is (mode is Mode.SYNTHETIC):
            found.add(published.school.value)
    return found


def disagreement_answers(polarity: str, units: tuple, proposition: str, mode: Mode) -> tuple:
    """"Could have disagreed", per pair of units on one side (DP-043 s6.3; ADR-0142 s1 clarification)."""

    if len(units) < 2:
        return (PairAnswer(polarity, "", "", NOT_APPLICABLE, "no comparable pair on this side"),)
    opposing = _opposing_systems(proposition, polarity, mode)
    answers = []
    for first, second in combinations(sorted(units, key=lambda unit: unit.unit), 2):
        missing = sorted({first.system, second.system} - opposing)
        if missing:
            answers.append(PairAnswer(polarity, first.unit, second.unit, NOT_ESTABLISHED,
                                      f"no rule of the opposite polarity on this proposition for {', '.join(missing)}"))
        elif first.dependencies is None or second.dependencies is None:
            answers.append(PairAnswer(polarity, first.unit, second.unit, NOT_ESTABLISHED, "factor provenance unavailable"))
        elif not first.dependencies.isdisjoint(second.dependencies):
            answers.append(PairAnswer(polarity, first.unit, second.unit, NOT_ESTABLISHED, "not separated at the cut"))
        else:
            answers.append(PairAnswer(polarity, first.unit, second.unit, CAN_DISAGREE,
                                      "each system has an opposite rule, and the units are separated at the cut"))
    return tuple(answers)


def _classify(store, items: dict, proposition: str, mode: Mode) -> tuple:
    """Split the items into (positive ids, negative ids, excluded (id, reason))."""

    positive, negative, excluded = [], [], []
    for evidence_id, item in sorted(items.items(), key=lambda pair: pair[0].value):
        version = store.rule_version(item.rule)
        reason = mode_exclusion(version, mode)
        if reason is not None:
            excluded.append((evidence_id.value, reason))
            continue
        claim = claims_model.claim_of(item.rule.rule, item.rule.version, item.rule.variant, version.spec.content_hash)
        if claim is None:
            excluded.append((evidence_id.value, "not compared: its rule version carries no owner-approved claim"))
            continue
        if claim.proposition != proposition:
            excluded.append((evidence_id.value, f"not compared: its claim is {claim.proposition!r}, not {proposition!r}"))
            continue
        if type(item.timing) is not UntimedNatal or claim.qualifiers != () or \
                (claim.domain, claim.scope, claim.timing_class) != (claims_model.V1_DOMAIN, claims_model.V1_SCOPE,
                                                                    claims_model.V1_TIMING):
            excluded.append((evidence_id.value, "not compared: V1 compares compatible untimed natal propositions only"))
            continue
        if item.polarity.value == "positive":
            positive.append(evidence_id)
        elif item.polarity.value == "negative":
            negative.append(evidence_id)
        else:
            excluded.append((evidence_id.value, "not compared: a neutral item supports neither polarity"))
    return tuple(positive), tuple(negative), tuple(excluded)


def pair_sharing(units: tuple) -> tuple:
    """What each pair of a side's units shares: all of it, not only the dependency the minimal invalidating set picks."""

    return tuple(PairSharing(first=first.unit, second=second.unit, relation=pair_class(first, second).value,
                             shared=None if first.dependencies is None or second.dependencies is None
                             else tuple(sorted(first.dependencies & second.dependencies)))
                 for first, second in combinations(sorted(units, key=lambda unit: unit.unit), 2))


def _side(store, ids: tuple, polarity: str, cut: Cut, items: dict, correlations) -> tuple:
    if not ids:
        return None, ()
    units = support_units(store, ids, cut)
    figures = compute(units, cut, correlations)
    side_units = tuple(SideUnit(unit=unit.unit, members=unit.members, system=unit.system,
                                rules=tuple(sorted({f"{items[EvidenceId(member)].rule.rule} v"
                                                    f"{items[EvidenceId(member)].rule.version} "
                                                    f"{items[EvidenceId(member)].rule.variant}" for member in unit.members})),
                                dependencies=None if unit.dependencies is None else tuple(sorted(unit.dependencies)))
                       for unit in units)
    named = {}
    for evidence_id in ids:
        named.update(dependency_catalogue(store, evidence_id, cut))
    side = Side(polarity=polarity, figures=figures, units=side_units, dependencies=tuple(
        entry for _key, entry in sorted(named.items())), sharing=pair_sharing(units))
    require_decomposed(side)
    return side, units


def _certainty(store, items: dict, entity: EntityId, chart_label: str) -> tuple:
    revisions = sorted({item.chart.entity_revision for item in items.values()})
    history = store.entities.history(entity)
    found = []
    for revision in revisions:
        _number, subject, _reason = history[revision - 1]
        found.extend((revision, chart.origin_certainty.value) for chart in subject.charts if chart.label == chart_label)
    return tuple(found)


def _figures_record(figures: Figures) -> dict:
    return {"cut": figures.cut.value, "polarity": figures.polarity, "items": figures.items, "units": figures.units,
            "unavailable": list(figures.unavailable), "separation": figures.separation, "independence": figures.independence,
            "packing": list(figures.packing), "invalidating_set": list(figures.invalidating_set),
            "pair_classes": [list(pair) for pair in figures.pair_classes], "pair_total": figures.pair_total,
            "unknown_in_packing": figures.unknown_in_packing,
            "independence_unestablished": figures.independence_unestablished}


def _side_record(side: Side | None) -> dict | None:
    if side is None:
        return None
    return {"polarity": side.polarity, "figures": _figures_record(side.figures),
            "units": [{"unit": unit.unit, "members": list(unit.members), "system": unit.system, "rules": list(unit.rules),
                       "dependencies": None if unit.dependencies is None else list(unit.dependencies)}
                      for unit in side.units],
            "dependencies": [[entry.key, entry.kind, entry.name] for entry in side.dependencies],
            "sharing": [[pair.first, pair.second, pair.relation, None if pair.shared is None else list(pair.shared)]
                        for pair in side.sharing]}


def result_record(result: ConvergenceResult) -> dict:
    """The result as a canonical record, its identity included."""

    return {"specification": result.specification, "decision": result.decision, "algorithm": result.algorithm,
            "mode": result.mode,
            "entity": result.entity, "chart_label": result.chart_label, "proposition": result.proposition, "cut": result.cut,
            "support": _side_record(result.support), "opposition": _side_record(result.opposition), "label": result.label,
            "answer": result.answer,
            "disagreement": [[pair.polarity, pair.first, pair.second, pair.answer, pair.reason]
                             for pair in result.disagreement],
            "excluded": [list(entry) for entry in result.excluded],
            "birth_data_certainty": [list(entry) for entry in result.birth_data_certainty], "btr": result.btr,
            "identity": result.identity}


def _inputs(store, items: dict, compared: tuple) -> dict:
    """What the identity covers beyond the result itself (DP-043 s5): every input item and its record hash, the graph
    versions, the graph keys used, and every publication pin."""

    records, graph, pins = {}, set(), set()
    for evidence_id, item in items.items():
        records[evidence_id.value] = hashlib.sha256(json.dumps(evidence_store.item_to_record(evidence_id, item),
                                                               sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
        pins.add(store.rule_version(item.rule).spec.knowledge_snapshot_hash)
    versions = {}
    for evidence_id in compared:
        versions[evidence_id.value] = store.factor_status(evidence_id).graph_version
        for node in store.item_graph(evidence_id).nodes:
            graph.add(node.key)
        for edge in store.item_graph(evidence_id).edges:
            graph.add(f"{edge.source.key} {edge.kind.value} {edge.target.key}")
        nodes, edges = store.factor_layer(evidence_id)
        graph.update(nodes)
        graph.update(f"{source} {kind} {target}" for source, kind, target in edges)
    return {"records": dict(sorted(records.items())), "graph_versions": dict(sorted(versions.items())),
            "graph_keys": sorted(graph), "rule_publication_pins": sorted(pins),
            "claim_publication_pin": claims_model.CLAIM_PUBLICATION_SHA256,
            "factor_vocabulary_pin": factors_model.FACTOR_VOCABULARY_SHA256}


def _answer(label: Label, support: Side | None, opposition: Side | None, excluded: tuple) -> str:
    if label is Label.CONFLICT:
        return "Both polarities are supported; the disagreement is reported as a result and is not netted."
    if label is Label.MODERATE:
        side = support if support is not None else opposition
        return (f"The {side.polarity} reading is supported by {len({unit.system for unit in side.units})} systems; "
                f"independence is established for at most {side.figures.independence} line.")
    side = support if support is not None else opposition
    reason = "no compatible claimed evidence" if side is None else "fewer than two systems contribute"
    if excluded and side is None:
        reason += f" ({len(excluded)} items not compared or excluded)"
    return f"No reliable answer can be established: {reason}."


def converge(store, evidence_ids, entity: EntityId, chart_label: str, proposition: str, cut: Cut, mode: Mode,
             correlations=()) -> ConvergenceResult:
    """One CONVERGENCE result for one reading scope and proposition (ADR-0146 Y1 to Y12)."""

    require_no_correlation(correlations)
    if not isinstance(store, evidence_store.EvidenceStore) or not isinstance(entity, EntityId) or \
            not isinstance(cut, Cut) or not isinstance(mode, Mode):
        raise ConvergenceError("a result reads a store, for an entity, at a declared cut and mode")
    if proposition not in claims_model.PROPOSITIONS:
        raise ConvergenceError(f"{proposition!r} is not in the closed proposition vocabulary (ADR-0146 Y1)")
    ids = sorted(set(evidence_ids), key=lambda value: value.value)
    if not ids or not all(isinstance(value, EvidenceId) for value in ids):
        raise ConvergenceError("a result names one or more evidence items by their EVD identifiers")
    items = {value: store.load(value) for value in ids}
    require_scope(items, entity, chart_label)
    positive, negative, excluded = _classify(store, items, proposition, mode)
    support, support_units_found = _side(store, positive, "positive", cut, items, correlations)
    opposition, opposition_units_found = _side(store, negative, "negative", cut, items, correlations)
    label = label_of(support, opposition)
    disagreement = disagreement_answers("positive", support_units_found, proposition, mode) + \
        disagreement_answers("negative", opposition_units_found, proposition, mode)
    draft = ConvergenceResult(
        specification=SPEC_VERSION, decision=DECISION, algorithm=ALGORITHM_VERSION, mode=mode.value, entity=entity.value,
        chart_label=chart_label, proposition=proposition, cut=cut.value, support=support, opposition=opposition,
        label=label.value, answer=_answer(label, support, opposition, excluded), disagreement=disagreement,
        excluded=excluded, birth_data_certainty=_certainty(store, items, entity, chart_label), btr="absent", identity="")
    covered = {**result_record(draft), "inputs": _inputs(store, items, positive + negative)}
    identity = hashlib.sha256(json.dumps(covered, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
    return dataclasses.replace(draft, identity=identity)


__all__ = ["ALGORITHM_VERSION", "CAN_DISAGREE", "ConvergenceError", "ConvergenceResult", "DECISION", "Label", "Mode",
           "NOT_APPLICABLE", "NOT_ESTABLISHED", "PairAnswer", "PairSharing", "SPEC_VERSION", "Side", "SideUnit", "converge", "disagreement_answers",
           "label_of", "mode_exclusion", "pair_sharing", "require_decomposed", "require_no_correlation", "require_not_strong",
           "require_scope", "result_record"]
