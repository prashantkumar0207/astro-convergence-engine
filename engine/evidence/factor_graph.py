"""The provenance graph's factor layer: graph version 2, additive (ADR-0142 W3, W5; DP-043 s4.2).

Version 1 (`provenance_graph`) records an item's origin, chart, evaluated facts, timing, rule and links. This layer adds,
in separate tables, what an item's evaluation depended on:

- UNDERLYING_FACTOR: one profile-independent factor of one entity chart (no profile in its identity);
- PROFILE_FACTOR: one profile factor of that chart, under one profile;
- PROFILE_CHART: the chart under one profile.

Edges, all recorded at evidence creation:
- the version-1 INPUT node    -DERIVES_FROM-> each UNDERLYING_FACTOR;
- the version-1 chart node    -DERIVES_FROM-> the PROFILE_CHART (the version-1 chart node is the shared frame of the origin);
- each UNDERLYING_FACTOR      -DERIVES_FROM-> each PROFILE_FACTOR derived from it;
- the PROFILE_CHART           -DERIVES_FROM-> each of its PROFILE_FACTORs;
- each PROFILE_FACTOR         -APPLIES_TO->   the version-1 EVIDENCE node.

The same body under two profiles is therefore two PROFILE_FACTOR nodes and one UNDERLYING_FACTOR node, and each profile's
chart is its own PROFILE_CHART under one shared frame. Nothing in version 1 is rewritten, re-keyed or re-read here.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from enum import Enum

from engine.evidence.factors import FactorSet, derives_from

DERIVES_FROM, APPLIES_TO = "derives_from", "applies_to"


class FactorNodeKind(Enum):
    UNDERLYING_FACTOR = "underlying_factor"
    PROFILE_FACTOR = "profile_factor"
    PROFILE_CHART = "profile_chart"


@dataclass(frozen=True, slots=True)
class FactorNode:
    kind: FactorNodeKind
    payload: str

    @property
    def key(self) -> str:
        return hashlib.sha256(canonical({"kind": self.kind.value, "identity": json.loads(self.payload)})
                              .encode("ascii")).hexdigest()


def canonical(data) -> str:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _node(node_kind: FactorNodeKind, /, **identity) -> FactorNode:
    return FactorNode(kind=node_kind, payload=canonical(identity))


def layer(chart_identity: dict, varga: str, input_key: str, chart_key: str, evidence_key: str,
          factors: FactorSet) -> tuple:
    """The factor layer of one item: (nodes, edges). `chart_identity` is the version-1 chart identity (entity, revision,
    chart label); the three keys are the version-1 INPUT, chart and EVIDENCE node keys the layer attaches to. Nodes are
    returned as {key: (kind value, payload)} and edges as a sorted tuple of (source key, kind, target key)."""

    nodes, edges = {}, set()

    def add(node: FactorNode) -> str:
        nodes[node.key] = (node.kind.value, node.payload)
        return node.key

    profile_chart = add(_node(FactorNodeKind.PROFILE_CHART, **chart_identity, varga=varga, profile=factors.profile))
    edges.add((chart_key, DERIVES_FROM, profile_chart))
    for name in factors.underlying:
        edges.add((input_key, DERIVES_FROM, add(_node(FactorNodeKind.UNDERLYING_FACTOR, **chart_identity, factor=name))))
    for factor in factors.profile_factors:
        key = add(_node(FactorNodeKind.PROFILE_FACTOR, **chart_identity, kind=factor.kind, subject=factor.subject,
                        profile=factors.profile))
        edges.add((profile_chart, DERIVES_FROM, key))
        for name in derives_from(factor):
            edges.add((_node(FactorNodeKind.UNDERLYING_FACTOR, **chart_identity, factor=name).key, DERIVES_FROM, key))
        edges.add((key, APPLIES_TO, evidence_key))
    return nodes, tuple(sorted(edges))


def underlying_key(chart_identity: dict, name: str) -> str:
    """The key of one underlying factor of one entity chart: the same for every profile."""

    return _node(FactorNodeKind.UNDERLYING_FACTOR, **chart_identity, factor=name).key


__all__ = ["APPLIES_TO", "DERIVES_FROM", "FactorNode", "FactorNodeKind", "canonical", "layer", "underlying_key"]
