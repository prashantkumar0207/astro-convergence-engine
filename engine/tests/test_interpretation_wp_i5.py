"""WP-I5 (ADR-0137): the explanation boundary states each rule as the publication bound to its checked evidence gives
it, for synthetic and verified rules alike, and refuses a caller's substituted content."""

import sys
import tempfile
from pathlib import Path

import pytest

from engine.evidence import explanation_boundary as boundary
from engine.evidence import rule_registry
from engine.evidence.evidence_identifiers import RuleId

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import certify_evidence_foundations as certifier  # noqa: E402


def test_every_segment_kind_has_exactly_one_layer_and_no_kind_is_a_prediction():
    assert set(boundary.LAYER_OF) == set(boundary.SegmentKind)
    assert {layer.value for layer in boundary.Layer} == {"fact", "interpretation", "limitation"}


def test_a_verified_item_renders_from_its_own_publication_and_a_substitute_is_refused():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        store, synthetic, verified = certifier._ac_world(folder)
        first = verified[(6, "jha-1982")]
        candidate = certifier._candidate((first,), [{"kind": "rule_statement", "evidence": first.value},
                                                    {"kind": "claim_states", "evidence": first.value}])
        lines = boundary.render(candidate, store)
        record = rule_registry.verified().lookup(RuleId.from_number(6), 2, "jha-1982")
        assert lines[0] == f"RUL-000006 v2 (jha-1982): {record.statement}"
        assert "applicability not assessed" in lines[1] and "with no transcription" in lines[1]
        with pytest.raises(boundary.BoundaryError, match="is not registered"):
            boundary.render(candidate, store, rule_registry.pinned())
        with pytest.raises(boundary.BoundaryError, match="shown only with a claim_states segment"):
            boundary.render(certifier._candidate((first,), [{"kind": "rule_statement", "evidence": first.value}]), store)
        layered = boundary.render_layers(candidate, store)
        assert layered[-1] == ("limitation", boundary.NON_PREDICTION_TEXT)
        store.close()


def test_gate_ac_passes_with_its_refusals_and_controls():
    result = certifier.gate_ac_explanation_boundary_verified()
    assert (result["refusals_verified"], result["legitimate_reads_preserved"], result["controls_rejected"]) == (11, 7, 5)
