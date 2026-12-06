"""
KP proximity (forensic finding F06; owner-ratified ADR-0152 D2; frozen before code).

`nearest_boundary_arcsec` keeps its legacy value (star, sub and sub-sub boundaries only). The sign boundary is
reported separately (`sign_boundary_arcsec`), and `nearest_any_boundary_arcsec` is the minimum of both, for the
full-chain uncertainty. Lordships are unchanged. The sign distance is recomputed here with exact Fractions.
"""

import random
from fractions import Fraction

import pytest

from engine.kp.chain import kp_chain
from engine.kp.intervals import to_exact
from legacy import kp as legacy_kp


def exact_sign_arcsec(longitude) -> float:
    exact = to_exact(longitude) % 360
    offset = exact % 30
    return float(min(offset, 30 - offset) * 3600)


def test_forensic_counterexample_at_29_999999():
    chain = kp_chain(29.999999)
    assert chain.nearest_boundary_arcsec == pytest.approx(380.0036, abs=1e-6)
    assert chain.sign_boundary_arcsec == pytest.approx(0.0036, abs=1e-9)
    assert chain.nearest_any_boundary_arcsec == pytest.approx(0.0036, abs=1e-9)


@pytest.mark.parametrize("longitude", [0.0, 30.0, 90.0, 330.0, 359.9999999, 0.0000001, 15.0, Fraction(40, 3)])
def test_sign_distance_at_named_points(longitude):
    chain = kp_chain(longitude)
    assert chain.sign_boundary_arcsec == pytest.approx(exact_sign_arcsec(longitude), abs=1e-9)
    assert chain.nearest_any_boundary_arcsec == min(chain.nearest_boundary_arcsec, chain.sign_boundary_arcsec)


def test_seeded_battery_independent_and_legacy_unchanged():
    rng = random.Random(6)
    for _ in range(5000):
        longitude = rng.uniform(0, 360)
        chain = kp_chain(longitude)
        legacy = legacy_kp.chain(longitude)
        assert chain.nearest_boundary_arcsec == legacy["nearest_boundary_arcsec"]
        assert chain.sign_boundary_arcsec == pytest.approx(exact_sign_arcsec(longitude), abs=1e-9)
        assert chain.nearest_any_boundary_arcsec == min(chain.nearest_boundary_arcsec, chain.sign_boundary_arcsec)
        assert (chain.sign_lord, chain.nakshatra_lord, chain.sub_lord, chain.sub_sub_lord) == (
            legacy["SL"], legacy["NL"], legacy["SB"], legacy["SS"])


def test_sign_edge_is_flagged_where_the_legacy_field_is_not():
    """Near both sign edges the complete warning is small; the legacy star-level warning need not be."""

    for longitude in (29.9999999, 30.0000001, 59.9999999, 300.0000001):
        chain = kp_chain(longitude)
        assert chain.nearest_any_boundary_arcsec < 0.001
