"""WP-K1 stage S1 (ADR-0139): KP as the second analytical system, on two synthetic KP fixtures, isolated from the
Parashari path in both directions."""

import dataclasses
import hashlib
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
    assert (result["refusals_verified"], result["legitimate_reads_preserved"], result["controls_rejected"]) == (37, 11, 12)
    assert sorted(result["verdicts_exhibited"]) == ["DENIED", "MIXED", "PROMISED", "UNDETERMINED"]


def _rehashed(item, **changes):
    changed = dataclasses.replace(item)
    for name, value in changes.items():
        object.__setattr__(changed, name, value)
    return dataclasses.replace(changed, content_hash=hashlib.sha256(
        rule_registry.canonical(rule_registry.content_record(changed))).hexdigest())


def test_a_substituted_rehashed_rule_under_the_kp_pin_is_refused():
    """CEO HOLD H1 on PR #75: the right snapshot label and a self-consistent hash admit nothing by themselves."""

    fixtures = rule_registry.kp_fixtures()
    promise = fixtures.lookup(RuleId.from_number(11), 1, "base")
    flipped = _rehashed(promise, polarity=fixtures.lookup(RuleId.from_number(12), 1, "base").polarity)
    assert rule_registry.content_hash(flipped) == flipped.content_hash
    forged = rule_registry.RuleRegistry((flipped,), rule_registry.KP_FIXTURE_PINNED_SNAPSHOT_SHA256)
    chart = application.KpSyntheticChart(application.KpOrigin("2021-01-28T05:40:00", "UTC", 13.0827, 80.2707),
                                         DataClass.SYNTHETIC)
    with pytest.raises(application.KpApplicationError, match="not exactly a record of the KP fixture publication"):
        application.apply_kp_from(chart, forged, RuleId.from_number(11), 1)
    extra = rule_registry.RuleRegistry((promise, _rehashed(promise, variant="extra", known_variants=("base", "extra"))),
                                       rule_registry.KP_FIXTURE_PINNED_SNAPSHOT_SHA256)
    with pytest.raises(application.KpApplicationError, match="carries exactly the KP fixture publication's variants"):
        application.apply_kp_from(chart, extra, RuleId.from_number(11), 1)


def test_only_kp_fixture_identities_are_restricted_to_untimed_kp_evidence():
    """CEO HOLD H2 on PR #75: decided by the rule identity, so the pinned fixtures keep their dated evidence."""

    assert [number for number in range(1, 13) if rule_registry.kp_fixture_identity(RuleId.from_number(number))] == [11, 12]


def test_kp_p_is_rul_13_admitted_from_the_kp_verified_publication_only():
    """ADR-0139 s14 (stage S2): KP-P version 2 is the one admitted genuine KP record; version 1 never enters evidence."""

    verified = rule_registry.kp_verified()
    kp_p = RuleId.from_number(13)
    assert rule_registry.for_evidence(kp_p, 2, "kp-reader-iv") is verified
    assert verified.rule_version(kp_p, 2, "kp-reader-iv").spec.synthetic_reference is False
    with pytest.raises(rule_registry.RegistryError, match="published for citation"):
        verified.rule_version(kp_p, 1, "kp-reader-iv")


def test_kp_p_fires_on_promised_and_mixed_only():
    chart = application.KpSyntheticChart(application.KpOrigin("2021-01-28T05:40:00", "UTC", 13.0827, 80.2707),
                                         DataClass.SYNTHETIC)
    record = application.apply_kp_verified(chart, RuleId.from_number(13), 2).records[0]
    verdict = significators.judge_marriage(chart.chart()).verdict
    assert record.fired is (verdict in ("PROMISED", "MIXED"))


def test_gate_ae_passes_with_its_refusals_and_controls():
    result = certifier.gate_ae_kp_genuine_promise()
    assert (result["refusals_verified"], result["legitimate_reads_preserved"], result["controls_rejected"]) == (26, 6, 8)
    assert sorted(result["verdicts_exhibited"]) == ["DENIED", "MIXED", "PROMISED", "UNDETERMINED"]
