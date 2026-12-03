"""Support units from checked evidence reads (ADR-0143 WP-C2; DP-043 s3.2, s3.3, s3.4).

Every read is a checked read of the evidence store: `load`, `factor_status`, `factor_layer`, `item_graph`, `rule_version`.
Nothing is read from a caller's description of the evidence.

- **Units.** Items linked by a recomputation or a derivation link, and duplicates (the same rule version, entity, chart and
  evaluated facts), are one unit. A unit never counts twice.
- **Completeness.** A unit is complete if any member's factor set is verified. A verified recomputation is judged on its own
  record, never penalized for an incomplete predecessor (ADR-0142 s1).
- **Dependency sets.** At the factor cut: each member's underlying-factor keys and its rule version's key. At the chart cut,
  additionally: the origin (input) key, the chart frame key, the profile-chart keys, and the entity's shared origin, so that
  every natal unit of one entity, at any revision, shares an origin there (DP-043 s3.4). Conventions (profiles) are never
  failure points at the factor cut, and the factor cut never holds the shared origin.
- **Derivation links.** They merge units. No factor-complete item carries a derivation link in V1 (the verified untimed
  items never do), so a derived item is always factor-incomplete here and its ancestors' dependencies are never needed
  (ADR-0143 s5).

This module imports only engine.evidence and the computation. It reads no system's code.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

import engine.evidence.provenance_graph as provenance_graph
from engine.convergence.independence import Cut, IndependenceError, SupportUnit
from engine.evidence.evidence_identifiers import EvidenceId
from engine.evidence.evidence_store import EvidenceStore


def unit_origin(item) -> str:
    """The origin H4 s10's INDEPENDENT is judged against: the entity (the native) whose charts the item reads. Every
    revision and every chart of one entity shares it, so two units about one entity are never independent, whatever their
    revision (CEO HOLD on WP-C2; ADR-0143 V4). This decides only the independence classification: the cuts, the
    dependency sets and every graph identity are unchanged."""

    return f"entity:{item.entity.value}"


def shared_origin_dependency(item) -> str:
    """The chart cut's entity-level shared dependency: every natal chart of one entity, at any revision, derives from the
    one native's origin, so at the chart cut all of them share it (DP-043 s3.4; CEO HOLD H2 on WP-C2). It is read from the
    checked item's entity. No graph node or identity is created or changed, and the factor cut does not hold it."""

    return f"origin:entity:{item.entity.value}"


def item_dependencies(store: EvidenceStore, evidence_id: EvidenceId, cut: Cut) -> frozenset | None:
    """One item's dependency set at the cut, or None when its factor provenance, or an ancestor's, is unavailable."""

    if not isinstance(cut, Cut):
        raise IndependenceError("a dependency set is taken at a declared cut: factor or chart")
    item = store.load(evidence_id)
    if not store.factor_status(evidence_id).complete:
        return None
    nodes, edges = store.factor_layer(evidence_id)
    kinds = {key: kind for key, (kind, _payload) in nodes.items()}
    keys = {key for key, kind in kinds.items() if kind == "underlying_factor"}
    keys.add(provenance_graph.rule_node(store.rule_version(item.rule)).key)
    if cut is Cut.CHART:
        keys |= {source for source, _kind, target in edges if target in kinds and kinds[target] in ("underlying_factor", "profile_chart")}
        keys |= {key for key, kind in kinds.items() if kind == "profile_chart"}
        keys.add(shared_origin_dependency(item))
    return frozenset(keys)


@dataclass(frozen=True, slots=True)
class Dependency:
    """One recorded dependency: its node key, its kind, and its name as the checked records give it."""

    key: str
    kind: str
    name: str


def dependency_catalogue(store: EvidenceStore, evidence_id: EvidenceId, cut: Cut) -> dict:
    """{key: Dependency} for one item's dependency set at the cut, or {} when its factor provenance is unavailable. Each is
    named from the checked read that puts its key in the set; nothing is inferred. A birth input is named by its entity,
    revision and chart only, never by its recorded details (CEO HOLD H3 on WP-C3)."""

    keys = item_dependencies(store, evidence_id, cut)
    if keys is None:
        return {}
    item = store.load(evidence_id)
    version = store.rule_version(item.rule)
    rule_key = provenance_graph.rule_node(version).key
    found = {rule_key: Dependency(rule_key, "rule", f"{item.rule.rule} v{item.rule.version} {item.rule.variant}")}
    nodes, _edges = store.factor_layer(evidence_id)
    for key, (kind, payload) in nodes.items():
        fields = json.loads(payload)
        if kind == "underlying_factor":
            found[key] = Dependency(key, kind, f"{fields['factor']} ({_chart_name(fields)})")
        elif kind == "profile_chart":
            found[key] = Dependency(key, kind, f"{fields['profile']} {fields['varga']} ({_chart_name(fields)})")
    for node in store.item_graph(evidence_id).nodes:
        if node.kind is provenance_graph.NodeKind.INPUT:
            found[node.key] = Dependency(node.key, "birth_input", f"recorded birth input ({_chart_name(node.fields())})")
        elif node.kind is provenance_graph.NodeKind.DERIVED_CHART:
            found[node.key] = Dependency(node.key, "chart_frame", f"chart frame ({_chart_name(node.fields())})")
    origin = shared_origin_dependency(item)
    found[origin] = Dependency(origin, "shared_origin", f"shared origin of {item.entity.value}")
    return {key: entry for key, entry in found.items() if key in keys}


def _chart_name(fields: dict) -> str:
    return f"{fields['entity']} revision {fields['entity_revision']}, chart {fields['chart_label']}"


def _duplicate_key(item) -> tuple:
    return (item.rule, item.entity, item.chart, tuple(calculated.fact for calculated in item.lineage.inputs))


def support_units(store: EvidenceStore, evidence_ids, cut: Cut) -> tuple:
    """The support units of one side, each from checked reads, sorted by name (ADR-0143 V9)."""

    if not isinstance(store, EvidenceStore):
        raise IndependenceError("support units are read only from an evidence store's checked reads")
    ids = sorted(set(evidence_ids), key=lambda value: value.value)
    if not ids or not all(isinstance(value, EvidenceId) for value in ids):
        raise IndependenceError("a side names one or more evidence items by their EVD identifiers")
    items = {value: store.load(value) for value in ids}
    parent = {value: value for value in ids}

    def find(value):
        while parent[value] != value:
            value = parent[value]
        return value

    def join(first, second):
        roots = sorted((find(first), find(second)), key=lambda value: value.value)
        parent[roots[1]] = roots[0]

    seen = {}
    for value, item in items.items():
        for link in item.derived_from + (() if item.recomputes is None else (item.recomputes,)):
            if link in items:
                join(value, link)
        key = _duplicate_key(item)
        if key in seen:
            join(value, seen[key])
        else:
            seen[key] = value
    groups = {}
    for value in ids:
        root = find(value)
        groups[root] = (groups[root] if root in groups else []) + [value]
    units = []
    for members in groups.values():
        members = sorted(members, key=lambda value: value.value)
        systems = {items[value].producing_system.value for value in members}
        polarities = {items[value].polarity.value for value in members}
        if len(systems) != 1 or len(polarities) != 1:
            raise IndependenceError("one unit is one system and one polarity")
        found = [item_dependencies(store, value, cut) for value in members]
        complete = [dependencies for dependencies in found if dependencies is not None]
        units.append(SupportUnit(unit=members[0].value, members=tuple(value.value for value in members),
                                 system=systems.pop(), origin=unit_origin(items[members[0]]), polarity=polarities.pop(),
                                 dependencies=frozenset().union(*complete) if complete else None))
    return tuple(sorted(units, key=lambda unit: unit.unit))


__all__ = ["Dependency", "dependency_catalogue", "item_dependencies", "shared_origin_dependency", "support_units",
           "unit_origin"]
