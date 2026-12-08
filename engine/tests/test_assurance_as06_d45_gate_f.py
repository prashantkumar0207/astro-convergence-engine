"""
ADR-0153 D (AS-06): VARGA_D45_V1 Gate F asserts its 36 internal boundary cases, frozen before the fix.

ADR-0077 s4 and s5 fix the promoted-up convention and name k = 13, 26, 29 in each of the twelve signs as a required test
set. At each, the division index must be k and the destination sign (4 * (sign % 3) + k) % 12, zero-based (the +0/+4/+8
movable/fixed/dual start). The original gate recorded these indices without asserting them, so a one-point corruption
passed. The real gate runs here; only the classifier, or the rule it reads, is replaced. The 36 sign-edge checks and the
72-case total stay.
"""

import dataclasses
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import certify_d45 as certifier  # noqa: E402

REAL_CLASSIFY = certifier.classify
WIDTH = 30.0 / 45.0


def corrupted(sign, k, index=None, destination=None):
    point = sign * 30.0 + k * WIDTH

    def classify(longitude, rule):
        result = REAL_CLASSIFY(longitude, rule)
        if longitude == point:
            changes = {}
            if index is not None:
                changes["division_index"] = index
            if destination is not None:
                changes["d_sign"] = destination
            result = dataclasses.replace(result, **changes)
        return result
    return classify


def test_the_unmodified_gate_passes_all_72_cases():
    result = certifier.gate_f_boundary_cases()
    assert result["cases_checked"] == 72 and result["mismatches"] == 0


@pytest.mark.parametrize("sign, k", [(0, 13), (11, 29), (4, 26)])
def test_an_index_only_corruption_fails_the_gate(monkeypatch, sign, k):
    destination = (4 * (sign % 3) + k) % 12
    monkeypatch.setattr(certifier, "classify", corrupted(sign, k, index=k - 1, destination=destination))
    with pytest.raises(SystemExit) as exit_info:
        certifier.gate_f_boundary_cases()
    assert exit_info.value.code == 3


@pytest.mark.parametrize("sign, k", [(0, 13), (11, 29), (4, 26)])
def test_a_destination_only_corruption_fails_the_gate(monkeypatch, sign, k):
    destination = (4 * (sign % 3) + k - 1) % 12
    monkeypatch.setattr(certifier, "classify", corrupted(sign, k, index=k, destination=destination))
    with pytest.raises(SystemExit) as exit_info:
        certifier.gate_f_boundary_cases()
    assert exit_info.value.code == 3


def test_the_reported_fault_fails_the_gate(monkeypatch):
    """The assurance finding: Aries k = 13 given index 12 and the preceding destination sign."""

    monkeypatch.setattr(certifier, "classify", corrupted(0, 13, index=12, destination=0))
    with pytest.raises(SystemExit):
        certifier.gate_f_boundary_cases()


def test_expectations_do_not_come_from_the_rule_table(monkeypatch):
    """A consistently shifted table, read by the real classifier, must still fail: the expectations are the frozen
    convention's, not the table's."""

    shifted = dataclasses.replace(certifier.D45_PARASHARA,
                                  start_sign=tuple((start + 1) % 12 for start in certifier.D45_PARASHARA.start_sign))
    monkeypatch.setattr(certifier, "D45_PARASHARA", shifted)
    with pytest.raises(SystemExit):
        certifier.gate_f_boundary_cases()
