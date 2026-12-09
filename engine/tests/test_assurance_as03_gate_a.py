"""
ADR-0153 B (AS-03): TRANSIT_V1 Gate A judges every residual, frozen before the fix.

The original Gate A reduced the battery to one `max` and then compared it with the bound, so a NaN (in either order), a
negative value or -inf passed, and an empty battery crashed instead of being refused. The repaired gate requires every
residual to be finite, non-negative and within the existing bound before any aggregation, and refuses an empty battery.
The bound is unchanged.

The real gate runs here, with only its three event sources replaced by doubles. Importing the certifier must not need
the PyJHora oracle, which only Gate C uses (the ADR-0085 import structure, as in certify_d45.py).
"""

import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import certify_transits as certifier  # noqa: E402
from engine.transits.crossing import RESIDUAL_BOUND_ARCSEC  # noqa: E402

NAN, INF = float("nan"), float("inf")


def gate_with(monkeypatch, residuals):
    events = [types.SimpleNamespace(residual_arcsec=value) for value in residuals]
    monkeypatch.setattr(certifier, "sign_ingresses", lambda *args, **kwargs: list(events))
    monkeypatch.setattr(certifier, "nakshatra_ingresses", lambda *args, **kwargs: [])
    monkeypatch.setattr(certifier, "find_crossings", lambda *args, **kwargs: [])
    return certifier.gate_a_residuals()


@pytest.mark.parametrize("label, residuals", [
    ("NaN after a valid residual", [0.0, NAN]),
    ("NaN before a valid residual", [NAN, 0.0]),
    ("+inf", [0.0, INF]),
    ("-inf", [0.0, -INF]),
    ("a negative residual", [-1e-9, 0.0]),
    ("a finite residual over the bound", [0.0, RESIDUAL_BOUND_ARCSEC * 2]),
    ("an empty battery", []),
])
def test_gate_a_rejects(monkeypatch, label, residuals):
    with pytest.raises(SystemExit) as exit_info:
        gate_with(monkeypatch, residuals)
    assert exit_info.value.code == 3, label


@pytest.mark.parametrize("residuals", [[0.0], [0.0, RESIDUAL_BOUND_ARCSEC], [RESIDUAL_BOUND_ARCSEC / 2]])
def test_gate_a_accepts_zero_and_at_bound(monkeypatch, residuals):
    result = gate_with(monkeypatch, residuals)
    assert result["events"] == len(residuals)
    assert result["max_residual_arcsec"] == max(residuals)
    assert result["bound_arcsec"] == RESIDUAL_BOUND_ARCSEC
    assert result["negative_control_verified"] is True


def test_the_bound_is_unchanged():
    assert RESIDUAL_BOUND_ARCSEC == 1e-4
