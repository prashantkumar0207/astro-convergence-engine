"""CONVERGENCE WP-C2 (ADR-0143): the independence computation."""

import sys
from pathlib import Path

import pytest

from engine.convergence import independence

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import certify_evidence_foundations as certifier  # noqa: E402


def unit(name, dependencies, system="kp", origin="o1"):
    return independence.SupportUnit(name, (name,), system, origin, "positive",
                                    None if dependencies is None else frozenset(dependencies))


def test_a_shared_required_factor_is_one_line():
    figures = independence.compute([unit("A", {"jupiter", "saturn"}), unit("B", {"venus", "saturn"})],
                                   independence.Cut.FACTOR)
    assert (figures.separation, figures.invalidating_set) == (1, ("saturn",))


def test_incomplete_units_never_raise_separation():
    figures = independence.compute([unit("A", None), unit("B", None)], independence.Cut.FACTOR)
    assert (figures.separation, figures.independence, figures.items) == (0, 0, 2)


def test_correlation_input_is_refused():
    with pytest.raises(independence.IndependenceError, match="correlation input is refused"):
        independence.compute([unit("A", {"a"})], independence.Cut.FACTOR, correlations=(("A", "B", 0.0),))


def test_gate_ag_passes_with_its_refusals_and_controls():
    result = certifier.gate_ag_independence_computation()
    assert result["random_battery"] == 240
    assert (result["refusals_verified"], result["legitimate_reads_preserved"], result["controls_rejected"]) == (9, 10, 4)
