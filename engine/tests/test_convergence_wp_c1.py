"""CONVERGENCE WP-C1 (ADR-0142): factor dependencies, graph version 2."""

import sys
from pathlib import Path

import pytest

from engine.evidence import factors
from engine.evidence.entity import DataClass
from engine.kp_interpretation import application, conditions

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import certify_evidence_foundations as certifier  # noqa: E402


def test_the_vocabulary_is_pinned_and_closed():
    assert factors.vocabulary()["schema"] == factors.FACTOR_VOCABULARY_SCHEMA
    with pytest.raises(factors.FactorError, match="not in the governed factor vocabulary"):
        factors.derives_from(factors.ProfileFactor("sidereal_position", "Uranus"))


def test_rahu_and_ketu_share_one_underlying_factor():
    pair = factors.factor_set("kp_krishnamurti", [("sidereal_position", "Rahu"), ("sidereal_position", "Ketu")])
    assert pair.underlying == ("body.lunar_node",)


def test_the_kp_read_set_covers_every_disjunct():
    chart = application.KpSyntheticChart(application.KpOrigin("2021-01-28T05:40:00", "UTC", 13.0827, 80.2707),
                                         DataClass.SYNTHETIC).chart()
    condition = certifier.rule_registry.kp_fixtures().rules()[0].condition
    read = set(conditions.read_set(condition, chart))
    assert {("placidus_cusp", str(number)) for number in range(1, 13)} <= read
    assert read == certifier.af_kp_reads(chart)


def test_gate_af_passes_with_its_refusals_and_controls():
    result = certifier.gate_af_factor_dependencies()
    assert result["read_set_charts"] == 144
    assert (result["refusals_verified"], result["legitimate_reads_preserved"], result["controls_rejected"]) == (16, 9, 11)
