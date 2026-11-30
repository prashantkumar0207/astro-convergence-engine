"""WP-K1 stage S1 (ADR-0139): KP as the second analytical system, on two synthetic KP fixtures, isolated from the
Parashari path in both directions."""

import sys
from pathlib import Path

import pytest

from engine.evidence import rule_registry
from engine.evidence.entity import DataClass
from engine.evidence.evidence_identifiers import RuleId
from engine.kp import significators
from engine.kp_interpretation import application, conditions

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import certify_evidence_foundations as certifier  # noqa: E402


def test_the_two_fixtures_are_rul_11_and_12_and_the_pinned_snapshot_is_unchanged():
    fixtures = rule_registry.kp_fixtures()
    assert [(item.rule.number, item.polarity.value) for item in fixtures.rules()] == [(11, "positive"), (12, "negative")]
    assert rule_registry.PINNED_SNAPSHOT_SHA256 == "ea8d185ff0786e1c2d68b8010b45b9721367e8e55efca49a4c1a4b8402643d0d"


def test_mixed_fires_both_fixtures_and_keeps_the_retrograde_qualifier():
    chart = application.KpSyntheticChart(application.KpOrigin("2021-01-28T05:40:00", "UTC", 13.0827, 80.2707),
                                         DataClass.SYNTHETIC)
    judgment = significators.judge_marriage(chart.chart())
    records = [application.apply_kp_rule(chart, RuleId.from_number(number), 1).records[0] for number in (11, 12)]
    assert judgment.verdict == "MIXED" and [record.fired for record in records] == [True, True]
    assert dict(records[0].evaluations[0].facts)["retrograde"] is judgment.retrograde_qualifier


def test_the_kp_evaluator_refuses_anything_but_the_seventh_cusp_and_a_kp_chart():
    chart = application.KpSyntheticChart(application.KpOrigin("2021-01-28T05:40:00", "UTC", 13.0827, 80.2707),
                                         DataClass.SYNTHETIC).chart()
    tenth = rule_registry.pinned().lookup(RuleId.from_number(2), 1, "base").condition
    with pytest.raises(conditions.KpConditionError, match="7th cusp"):
        conditions.evaluate(tenth, chart)
    with pytest.raises(conditions.KpConditionError, match="only from a KpChart"):
        conditions.evaluate(rule_registry.kp_fixtures().rules()[0].condition, object())


def test_no_import_crosses_between_the_kp_and_parashari_paths():
    assert certifier.ad_crossings() == []


def test_gate_ad_passes_with_its_refusals_and_controls():
    result = certifier.gate_ad_kp_second_system()
    assert (result["refusals_verified"], result["legitimate_reads_preserved"], result["controls_rejected"]) == (25, 8, 7)
    assert sorted(result["verdicts_exhibited"]) == ["DENIED", "MIXED", "PROMISED", "UNDETERMINED"]
