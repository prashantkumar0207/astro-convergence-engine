"""WP-I4 (ADR-0136): the twelve version-2 records of RUL 5 to 10, independently checked by the owner's human-review
attestation, enter untimed natal evidence on synthetic charts only. The citation-only records stay out of evidence."""

import dataclasses
import sys
import tempfile
from pathlib import Path

import pytest

from engine.evidence import rule_registry
from engine.evidence.evidence import ChartReference, RuleReference, UntimedNatal
from engine.evidence.evidence_identifiers import RuleId
from engine.interpretation import application, explanation
from engine.projection import natal

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import certify_evidence_foundations as certifier  # noqa: E402

CLAIMS = (("transcription_fidelity", "independently_checked"), ("source_attribution", "independently_checked"),
          ("applicability_conditions", "not_assessed"), ("measured_performance", None))


def test_exactly_the_twelve_version_two_records_are_rule_versions_in_evidence():
    published = rule_registry.verified()
    admitted = {(item.rule.number, item.version, item.variant, item.content_hash)
                for item in published.rules() if item.version == 2}
    assert admitted == rule_registry.EVIDENCE_ADMITTED_RECORDS and len(admitted) == 12
    for item in published.rules():
        if item.version == 2:
            spec = published.rule_version(item.rule, 2, item.variant).spec
            assert (spec.synthetic_reference, spec.provenance.schema_version) == (False, "ace-rule-snapshot-v2")
        else:
            with pytest.raises(rule_registry.RegistryError, match="is a genuine rule"):
                published.rule_version(item.rule, 1, item.variant)
    for item in rule_registry.sourced().rules():
        with pytest.raises(rule_registry.RegistryError, match="is a genuine rule"):
            rule_registry.sourced().rule_version(item.rule, item.version, item.variant)


def test_version_one_is_the_citation_only_publication_and_version_two_changes_only_its_claims():
    published, sourced = rule_registry.verified(), rule_registry.sourced()
    assert tuple(item for item in published.rules() if item.version == 1) == sourced.rules()
    for item in published.rules():
        if item.version == 2:
            assert application.claims_of(item) == CLAIMS
            first = published.lookup(item.rule, 1, item.variant)
            kept = ("version", "certification", "declared_strength")
            assert {k: v for k, v in rule_registry.content_record(item).items() if k not in kept} == \
                {k: v for k, v in rule_registry.content_record(first).items() if k not in kept}


def test_each_attestation_binds_its_reviewed_record_and_the_owners_recorded_confirmations():
    published = rule_registry.verified()
    adr = certifier.ab_adr_text()
    for entry in published.attestations():
        first = published.lookup(entry.rule, 1, entry.variant)
        assert entry.reviewed_record == first.content_hash and entry.locator == first.citation.locator
        assert (entry.verifier, entry.ai_assistance, entry.decision) == ("Project Owner", "none", "ADR-0136")
    import json
    confirmations = json.loads((rule_registry.DATA_DIR / rule_registry.ATTESTATIONS_NAME).read_bytes())["confirmations"]
    assert [entry["id"] for entry in confirmations] == ["s2-exchange", "P1", "P2", "P3"]
    assert all(entry["text"] in adr for entry in confirmations)


def test_the_transcription_mechanism_is_unchanged():
    published = rule_registry.verified()
    item = published.lookup(RuleId.from_number(5), 2, "sharma-1999")
    others = tuple(entry for entry in published.attestations()
                   if (entry.rule, entry.version, entry.variant) != (item.rule, 2, item.variant))
    mismatched = rule_registry.Verification(rule=item.rule, version=2, variant=item.variant, verifier="x",
                                            transcription_sha256="0" * 64, reviewed=rule_registry.VERIFIED_ASPECTS)
    with pytest.raises(rule_registry.RegistryError, match="the independent transcription does not match"):
        rule_registry._require_verified(published.rules(), (mismatched,), others, published.sources())
    with pytest.raises(rule_registry.RegistryError, match="no independent verification"):
        rule_registry._require_verified(published.rules(), (), others, published.sources())


def test_a_verified_record_projects_into_untimed_evidence_on_a_kernel_chart():
    at = ChartReference(1, "natal")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        store = natal.natal_store(Path(folder) / "evidence.sqlite")
        published = rule_registry.verified()
        for item in published.rules():
            if item.version == 2:
                store.register_rule(published.rule_version(item.rule, 2, item.variant))
        owner = store.entities.persist(certifier._z_person(certifier._z_chart("natal", certifier.AB_BIRTHS[(1, 1)])))
        chart = natal.kernel_chart(natal.entity_chart(store, owner, at))
        applied = application.apply_verified(chart, RuleId.from_number(6), 2)
        ids = [natal.project(store, record, chart, owner, at) for record in applied.records]
        items = [store.load(evidence_id) for evidence_id in ids]
        assert [item.rule.variant for item in items] == ["jha-1982", "sharma-1999"]
        assert all(type(item.timing) is UntimedNatal and item.polarity.value == "negative" for item in items)
        text = "\n".join(explanation.render(applied.records[1], chart))
        assert explanation.VERIFIED_TEXT in text and "no transcription was made" in text
        with pytest.raises(natal.ProjectionError, match="admitted verified rule"):
            natal.expected_item(owner, at, natal.entity_chart(store, owner, at),
                                RuleReference(rule=RuleId.from_number(6), version=1, variant="sharma-1999"))
        with pytest.raises(Exception, match="cannot carry the verified natal projection's provenance"):
            dataclasses.replace(items[0], timing=certifier.TimingContext(
                kind=certifier.TimingKind.WINDOW, label="x", start="2010-01-01", end="2011-01-01"))
        store.close()


def test_gate_ab_passes_with_its_refusals_and_controls():
    result = certifier.gate_ab_verified_rule_evidence()
    assert (result["refusals_verified"], result["legitimate_reads_preserved"], result["controls_rejected"]) == (41, 8, 12)
