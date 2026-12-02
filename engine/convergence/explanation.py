"""The explanation of a CONVERGENCE result (ADR-0146 Y12; DP-043 s9; Charter AT13).

Every sentence is built from the result's own fields: its reading scope, figures, pair classes, exclusions, label, answer,
disagreement capability, birth-data certainty and BTR status. Sentences are FACT or LIMITATION, and the explanation always
ends with the explanation boundary's non-prediction text. Nothing here adds a claim, a rule, a calculation, a confidence, a
prediction or a performance figure.
"""

from __future__ import annotations

from engine.convergence.result import ConvergenceResult
from engine.evidence.explanation_boundary import NON_PREDICTION_TEXT, Layer

STRUCTURAL_TEXT = ("V1 is structural only: no correlation is measured, the figures say nothing about predictive accuracy, "
                   "and agreement is not independence.")


def _side_sentences(side) -> list:
    figures = side.figures
    systems = ", ".join(sorted({unit.system for unit in side.units}))
    lines = [(Layer.FACT, f"The {side.polarity} side has {figures.items} items in {figures.units} units from {systems}: "
                          f"structural separation S = {figures.separation} (an upper bound) and conservative independence "
                          f"I = {figures.independence} (a lower bound), at the {figures.cut.value} cut."),
             (Layer.FACT, f"The {side.polarity} side's minimal invalidating set has {len(figures.invalidating_set)} recorded "
                          f"dependencies: the fewest whose failure invalidates all of its recorded support. It does not show "
                          f"the proposition false."),
             (Layer.FACT, f"The {side.polarity} side's {figures.pair_total} unit pairs are " +
                          ", ".join(f"{count} {name}" for name, count in figures.pair_classes) + ".")]
    for unit in side.units:
        lines.append((Layer.FACT, f"Unit {unit.unit} ({unit.system}; {', '.join(unit.rules)}) holds "
                                  f"{', '.join(unit.members)}" + ("." if unit.dependencies_available else
                                                                  "; its factor provenance is unavailable.")))
    if figures.independence_unestablished:
        lines.append((Layer.LIMITATION, f"On the {side.polarity} side, independence is not established: "
                                        f"{figures.unknown_in_packing} of the separated pairs are of unknown relationship."))
    return lines


def render(result: ConvergenceResult) -> tuple:
    """(layer, sentence) pairs for one result, ending with the non-prediction text."""

    if not isinstance(result, ConvergenceResult):
        raise ValueError("only a ConvergenceResult is explained")
    lines = [(Layer.FACT, f"Reading scope: entity {result.entity}, chart {result.chart_label}; proposition "
                          f"{result.proposition}; a {result.mode} analysis at the {result.cut} cut; result "
                          f"{result.identity}.")]
    for side in (result.support, result.opposition):
        if side is not None:
            lines.extend(_side_sentences(side))
    lines.extend((Layer.FACT, f"{evidence} was {reason}.") for evidence, reason in result.excluded)
    lines.append((Layer.LIMITATION, f"{result.label.capitalize()}: {result.answer}"))
    for pair in result.disagreement:
        subject = f"Units {pair.first} and {pair.second}" if pair.first else f"The {pair.polarity} side"
        lines.append((Layer.LIMITATION, f"{subject}: disagreement capability {pair.answer} ({pair.reason})."))
    certainty = "; ".join(f"revision {revision}: {value}" for revision, value in result.birth_data_certainty) or "not recorded"
    lines.append((Layer.LIMITATION, f"Birth-data certainty, as recorded: {certainty}. It qualifies the result and does not "
                                    f"change it; birth-time rectification was {result.btr}."))
    lines.append((Layer.LIMITATION, STRUCTURAL_TEXT))
    lines.append((Layer.LIMITATION, NON_PREDICTION_TEXT))
    return tuple((layer.value, text) for layer, text in lines)


__all__ = ["STRUCTURAL_TEXT", "render"]
