"""Closed KP condition evaluation (ADR-0139 s9.3; KP_SIGNIFICATOR_V1, ADR-0078).

One condition kind is answered: `cusp_sublord_signifies`, for the 7th cusp and exactly one of its two certified groups,
the promise group (2, 7, 11) or the denial group (1, 6, 10, 12). It holds when the 7th cusp's sub-lord's KP
signification set intersects the group, which is KP_SIGNIFICATOR_V1's own intersection semantics: PROMISED holds the
promise group only, DENIED the denial group only, MIXED both, UNDETERMINED neither. Every other cusp, house set or kind
is refused (ADR-0139 KD2).

The input must be a KpChart whose provenance records the complete KP_KRISHNAMURTI profile. A Parashari chart or fact is
refused (K7). Each evaluation records the facts it read, exactly as judge_marriage gives them: the sub-lord, the
signification set, the verdict and the retrograde qualifier.
"""

from __future__ import annotations

from dataclasses import dataclass

import engine.evidence.rule_registry as rule_registry
from engine.astronomy.profile import KP_KRISHNAMURTI
from engine.kp import significators
from engine.kp.chart import KpProfileError, require_kp_profile
from engine.models.kp_chart import KpChart

CERTIFIED_INPUT = "KP_SIGNIFICATOR_V1"
KIND = "cusp_sublord_signifies"


class KpConditionError(ValueError):
    """A condition or chart the KP evaluator refuses."""


@dataclass(frozen=True, slots=True)
class KpEvaluation:
    """One condition's answer for one KP chart, with the certified facts it read."""

    kind: str
    parameters: tuple
    facts: tuple
    holds: bool


def require_kp_chart(chart) -> None:
    if type(chart) is not KpChart:
        raise KpConditionError(f"a KP condition is answered only from a KpChart, never from {type(chart).__name__} "
                               f"(ADR-0139 K7)")
    try:
        require_kp_profile(chart.provenance)
    except KpProfileError as error:
        raise KpConditionError(f"a KP chart is computed under the complete {KP_KRISHNAMURTI.name} profile "
                               f"(ADR-0139 K1): {error}") from error


def require_certified_condition(condition: rule_registry.Condition) -> tuple:
    if not isinstance(condition, rule_registry.Condition) or condition.kind != KIND:
        raise KpConditionError(f"the KP evaluator answers {KIND} only (ADR-0139 KD2)")
    parameters = dict(condition.parameters)
    if (parameters["cusp"], parameters["houses"]) not in rule_registry.KP_CERTIFIED_CONDITIONS:
        raise KpConditionError(f"{KIND} is answered only for the 7th cusp and one of its two certified groups; "
                               f"refused: cusp {parameters['cusp']}, houses {parameters['houses']} (ADR-0139 KD2)")
    return parameters["houses"]


def evaluate(condition: rule_registry.Condition, chart: KpChart) -> KpEvaluation:
    """The condition's answer for this KP chart, from KP_SIGNIFICATOR_V1."""

    require_kp_chart(chart)
    houses = require_certified_condition(condition)
    judgment = significators.judge_marriage(chart)
    facts = (("sub_lord", judgment.sub_lord), ("signification_set", tuple(judgment.signification_set)),
             ("verdict", judgment.verdict), ("retrograde", judgment.retrograde_qualifier))
    return KpEvaluation(kind=KIND, parameters=tuple(sorted(condition.parameters)), facts=facts,
                        holds=bool(set(judgment.signification_set) & set(houses)))


#: Every profile factor KP_SIGNIFICATOR_V1 reads to decide the 7th cusp's sub-lord's significations, whichever disjunct
#: decides (DP-043 s3.3): every Placidus cusp (occupancy and ownership of all twelve houses) and every graha's sidereal
#: position (occupancy, star lords, node substitution). The sub-lord's motion is added per chart (its retrograde qualifier).
KP_READ_FACTORS = tuple(("placidus_cusp", str(number)) for number in range(1, 13)) + \
    tuple(("sidereal_position", graha) for graha in significators.KP_GRAHAS)


def read_set(condition: rule_registry.Condition, chart: KpChart) -> tuple:
    """The full read-set of one condition's evaluation on this chart, as (kind, subject) pairs (ADR-0142 W2). It is
    refused exactly where evaluate() is."""

    evaluate(condition, chart)
    judgment = significators.judge_marriage(chart)
    return tuple(sorted(set(KP_READ_FACTORS) | {("motion", judgment.sub_lord)}))


__all__ = ["CERTIFIED_INPUT", "KIND", "KP_READ_FACTORS", "KpConditionError", "KpEvaluation", "evaluate", "read_set",
           "require_certified_condition", "require_kp_chart"]
