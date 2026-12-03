"""CONVERGENCE WP-C3 (ADR-0146): claims, the result, its vocabulary and its explanation."""

import sys
from pathlib import Path

import pytest

from engine.convergence import claims, independence, result

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import certify_evidence_foundations as certifier  # noqa: E402


def unit(name, dependencies, system="kp", origin="o1"):
    return independence.SupportUnit(name, (name,), system, origin, "positive",
                                    None if dependencies is None else frozenset(dependencies))


def test_the_pinned_publication_holds_synthetic_claims_only():
    published = claims.load_claims()
    assert len(published) == 5 and claims.OWNER_APPROVED_GENUINE == frozenset()
    assert {entry.claim.proposition for entry in published.values()} == set(claims.PROPOSITIONS)


def test_an_altered_publication_is_refused(tmp_path):
    altered = tmp_path / "claims.json"
    altered.write_bytes(claims.CLAIM_PUBLICATION_PATH.read_bytes() + b"\n")
    with pytest.raises(claims.ClaimError, match="do not match the pinned hash"):
        claims.load_claims(altered)


def test_strong_convergence_is_refused_in_v1():
    units = [unit("A", {"a"}, "kp", "o1"), unit("B", {"b"}, "parashari", "o2")]
    side = result.Side("positive", independence.compute(units, independence.Cut.FACTOR),
                       tuple(result.SideUnit(u.unit, u.members, u.system, ("RUL-hand",), tuple(sorted(u.dependencies)))
                             for u in units), (), result.pair_sharing(units))
    with pytest.raises(result.ConvergenceError, match="strong convergence"):
        result.label_of(side, None)


def test_could_have_disagreed_needs_an_opposite_rule_and_separation():
    disjoint = [unit("A", {"a"}, "kp"), unit("B", {"b"}, "parashari")]
    assert result.disagreement_answers("positive", disjoint, "synthetic.proposition-a",
                                       result.Mode.SYNTHETIC)[0].answer == result.CAN_DISAGREE
    assert result.disagreement_answers("positive", disjoint, "synthetic.proposition-a",
                                       result.Mode.GENUINE)[0].answer == result.NOT_ESTABLISHED


def test_the_public_accessor_returns_a_detached_mapping():
    found = claims.claims()
    found.clear()
    assert len(claims.claims()) == 5


@pytest.mark.parametrize("value", [(("A", "B", 0.0),), (("A", "B", 0.9),), 0.0, None, []])
def test_correlation_input_is_refused_at_the_entry(value):
    with pytest.raises(result.ConvergenceError, match="correlation input is refused"):
        result.converge(None, (), None, "natal", "synthetic.proposition-a", independence.Cut.FACTOR, result.Mode.GENUINE, value)


@pytest.mark.parametrize("value", [0.0, None, [], {}, set(), "", False, (("A", "B", 0.0),)])
def test_the_computation_itself_refuses_every_correlation_input(value):
    units = [unit("A", {"a"}), unit("B", {"b"}, "parashari")]
    with pytest.raises(independence.IndependenceError, match="correlation input is refused"):
        independence.compute(units, independence.Cut.FACTOR, value)
    assert independence.compute(units, independence.Cut.FACTOR, ()) == independence.compute(units, independence.Cut.FACTOR)


def test_a_pair_reports_everything_it_shares_and_an_unavailable_pair_is_not_empty():
    sharing = result.pair_sharing((unit("A", {"p", "q", "x"}), unit("B", {"p", "q", "y"}, "parashari"), unit("C", None)))
    assert [(pair.relation, pair.shared) for pair in sharing] == [("shared", ("p", "q")), ("unknown", None), ("unknown", None)]


def test_gate_ah_passes_with_its_refusals_and_controls():
    outcome = certifier.gate_ah_convergence_result()
    assert (outcome["refusals_verified"], outcome["legitimate_reads_preserved"], outcome["controls_rejected"]) == (38, 25, 11)
