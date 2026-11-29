"""WP-I3 (ADR-0135): ADR-0133 D2 activated for synthetic testing. The twelve published records of RUL 5 to 10 are applied
to synthetic charts only, with every claim state as published and no human verification claimed (S2-3 unmet)."""

import dataclasses
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from engine.astronomy.profile import PARASHARI_LAHIRI
from engine.calculations.calculations import calculate
from engine.evidence import rule_registry
from engine.evidence.entity import DataClass
from engine.evidence.evidence_identifiers import RuleId
from engine.interpretation import application, explanation
from engine.models.birth_data import BirthData
from engine.parashari import house_lord

PROVENANCE = calculate(BirthData(2021, 1, 28, 5, 40, 0.0, 13.0827, 80.2707, "UTC"), profile=PARASHARI_LAHIRI).snapshot.provenance
LORDS = ("Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter")
HOUSE = {5: 1, 6: 1, 7: 2, 8: 3, 9: 4, 10: 5}
CLAIMS = (("transcription_fidelity", "declared_by_author"), ("source_attribution", "declared_by_author"),
          ("applicability_conditions", "not_assessed"), ("measured_performance", None))


def _chart(asc_sign, lord_house):
    lord = LORDS[(asc_sign + 8) % 12]
    longitudes = {graha: 75.0 for graha in house_lord.PLACED_GRAHAS}
    longitudes[lord] = ((asc_sign + lord_house - 2) % 12) * 30.0 + 17.5
    snapshot = SimpleNamespace(provenance=PROVENANCE, houses=SimpleNamespace(ascendant=(asc_sign - 1) * 30.0 + 12.5),
                               sidereal_planets={g: SimpleNamespace(longitude=v) for g, v in longitudes.items()})
    return application.SyntheticChart(application.ChartOrigin.from_snapshot(snapshot), DataClass.SYNTHETIC)


def test_the_activation_is_exactly_the_pinned_publications_twelve_records():
    sourced = rule_registry.sourced()
    assert sourced.snapshot_sha256 == application.ACTIVATED_SOURCED_SNAPSHOT
    assert {(item.rule.number, item.version, item.variant, item.content_hash) for item in sourced.rules()} == \
        application.ACTIVATED_SOURCED_RECORDS


@pytest.mark.parametrize("number", sorted(HOUSE))
def test_each_rule_fires_only_on_its_house_with_both_variants_and_published_claims(number):
    for lord_house in range(1, 13):
        applied = application.apply_sourced(_chart(3, lord_house), RuleId.from_number(number), 1)
        assert [record.variant for record in applied.records] == ["jha-1982", "sharma-1999"]
        assert [record.fired for record in applied.records] == [lord_house == HOUSE[number]] * 2
        assert all(record.claims == CLAIMS for record in applied.records)


def test_an_explanation_states_its_source_and_that_no_human_verified_it():
    chart = _chart(1, 1)
    applied = application.apply_sourced(chart, RuleId.from_number(5), 1)
    text = "\n".join(explanation.render_application(applied, chart))
    assert explanation.SOURCED_TEXT in text and "S2-3 is unmet" in text
    assert "chapter 26, verse 109, page 325" in text and "chapter 25, verse 109, page 136" in text
    assert "none is preferred" in text and "transcription fidelity declared by author" in text


def test_sourced_rules_stay_out_of_the_synthetic_path_and_out_of_evidence():
    chart = _chart(1, 1)
    with pytest.raises(application.ApplicationError, match="evidence-pinned registry"):
        application.apply_rule(chart, RuleId.from_number(5), 1)
    with pytest.raises(rule_registry.RegistryError, match="genuine rule"):
        rule_registry.sourced().rule_version(RuleId.from_number(5), 1, "sharma-1999")
    with pytest.raises(application.ApplicationError, match="sourced publication"):
        application.apply_sourced(chart, RuleId.from_number(1), 1)


def test_a_registry_missing_an_activated_variant_gives_no_application():
    sourced = rule_registry.sourced()
    partial = rule_registry.RuleRegistry((sourced.lookup(RuleId.from_number(5), 1, "sharma-1999"),),
                                         application.ACTIVATED_SOURCED_SNAPSHOT, sourced.sources())
    with pytest.raises(application.ApplicationError, match="carries every activated variant"):
        application.apply_sourced_from(_chart(1, 1), partial, RuleId.from_number(5), 1)


def test_a_sourced_record_claiming_independent_verification_is_refused():
    chart = _chart(1, 1)
    record = application.apply_sourced(chart, RuleId.from_number(5), 1).records[1]
    draft = dataclasses.replace(record, claims=(("transcription_fidelity", "independently_checked"),) + record.claims[1:],
                                record_sha256="")
    forged = dataclasses.replace(draft, record_sha256=application.record_hash(draft))
    with pytest.raises(application.ApplicationError, match="does not match the published rule"):
        explanation.render(forged, chart)


def test_gate_aa_passes_with_its_refusals_and_controls():
    root = Path(__file__).resolve().parents[2]
    sys.path[:0] = [str(root), str(root / "scripts")]
    import certify_evidence_foundations

    result = certify_evidence_foundations.gate_aa_sourced_rule_application()
    assert (result["refusals_verified"], result["legitimate_reads_preserved"], result["controls_rejected"]) == (17, 5, 7)
