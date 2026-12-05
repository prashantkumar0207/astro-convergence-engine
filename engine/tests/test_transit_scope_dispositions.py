"""
TRANSIT_V1 overclaim dispositions (forensic finding F07; owner-ratified ADR-0152 D6: DP-040 1-B, 2-A, 3-A;
frozen before code).

1-B: `returns()` inherits `find_crossings` certification only through this committed neutrality proof, which
     covers the tangent case (a `kind="return"` call can yield `kind="tangent"` events).
2-A: `natal_conjunctions()` label/pair/order behaviour, including stable caller order for ties, is gated in
     TRANSIT_V1 (`G_natal_conjunctions`); the pytest twin is here.
3-A: `transit_view()` is gated directly (`H_natal_view`): full-profile guard, separation range and agreement with
     `engine.astronomy.aspects`, and the contact set.
"""

import dataclasses
import random
from unittest.mock import patch

import pytest
import swisseph as swe

from engine.astronomy.aspects import aspect
from engine.astronomy.astronomy_snapshot import astronomy_snapshot
from engine.astronomy.planet_collection import CANONICAL_GRAHAS
from engine.astronomy.profile import KP_KRISHNAMURTI, PARASHARI_LAHIRI
from engine.transits.crossing import find_crossings
from engine.transits.events import natal_conjunctions, returns
from engine.transits.view import TransitProfileError, _separation, transit_view

ORIGIN = 2460927.5


def test_returns_is_neutral_over_find_crossings():
    """ADR-0099 s5 neutrality: element-for-element equality with the delegate, real and synthetic, tangent included."""

    real = []
    for body, natal, start, days in (("Sun", 123.4, swe.julday(2024, 1, 1, 0.0), 400),
                                     ("Mercury", 355.0, swe.julday(2024, 3, 1, 0.0), 120),
                                     ("Moon", 10.0, swe.julday(2024, 1, 1, 0.0), 60),
                                     ("Saturn", 336.0, swe.julday(2023, 1, 1, 0.0), 900)):
        got = returns(body, natal, start, start + days, PARASHARI_LAHIRI)
        assert got == find_crossings(body, natal, start, start + days, PARASHARI_LAHIRI, kind="return")
        real.extend(got)
    assert len(real) >= 5

    def touching(at, body, offset, profile):
        dt = at - (ORIGIN + 3.3)
        return (60.0 + 0.01 * dt * dt) % 360.0, 0.02 * dt

    with patch("engine.transits.crossing._state", touching):
        got = returns("Mercury", 60.0, ORIGIN, ORIGIN + 10.0, PARASHARI_LAHIRI)
        delegate = find_crossings("Mercury", 60.0, ORIGIN, ORIGIN + 10.0, PARASHARI_LAHIRI, kind="return")
    assert got == delegate and [event.kind for event in got] == ["tangent"]


def test_natal_conjunctions_labels_pairs_and_order():
    start = swe.julday(2024, 1, 1, 0.0)
    points = {"Moon": 200.0, "Ascendant": 15.0, "Venus": 290.0}
    pairs = natal_conjunctions("Sun", points, start, start + 366, PARASHARI_LAHIRI)
    expected = sorted(((label, event) for label, longitude in points.items()
                       for event in find_crossings("Sun", longitude, start, start + 366, PARASHARI_LAHIRI,
                                                   kind="natal_conjunction")), key=lambda pair: pair[1].julian_day)
    assert pairs == tuple(expected) and len(pairs) == 3
    assert all(event.target_longitude == points[label] for label, event in pairs)
    assert [pair[1].julian_day for pair in pairs] == sorted(pair[1].julian_day for pair in pairs)


def test_natal_conjunction_ties_keep_caller_order():
    start = swe.julday(2024, 1, 1, 0.0)
    for order in (("Moon", "Lagna lord"), ("Lagna lord", "Moon")):
        points = {label: 200.0 for label in order}
        pairs = natal_conjunctions("Sun", points, start, start + 366, PARASHARI_LAHIRI)
        assert [label for label, _ in pairs] == list(order)
        assert pairs[0][1] == pairs[1][1]


def _natal(profile=PARASHARI_LAHIRI):
    return astronomy_snapshot(swe.julday(1985, 12, 21, 9.1667), 25.6, 85.1333, profile)


def test_view_contact_set_and_separation():
    natal = _natal()
    view = transit_view(natal, swe.julday(2025, 3, 21, 6.0), 28.6, 77.2, PARASHARI_LAHIRI)
    natal_points = list(CANONICAL_GRAHAS) + ["Ascendant"]
    assert [(contact.transiting, contact.natal) for contact in view.contacts] == [
        (transiting, natal_point) for transiting in CANONICAL_GRAHAS for natal_point in natal_points]
    for contact in view.contacts:
        natal_longitude = view.natal_longitudes[contact.natal]
        expected = aspect(0, view.transit_longitudes[contact.transiting], 1, natal_longitude).angle
        assert contact.separation == pytest.approx(expected, abs=1e-12)
        assert 0.0 <= contact.separation <= 180.0


def test_separation_agrees_with_hardened_aspects_including_unnormalised_inputs():
    rng = random.Random(40)
    for _ in range(50_000):
        a, b = rng.uniform(-720, 1080), rng.uniform(-720, 1080)
        assert _separation(a, b) == pytest.approx(aspect(0, a, 1, b).angle, abs=1e-9)
        assert 0.0 <= _separation(a, b) <= 180.0


@pytest.mark.parametrize("field, value", [
    ("profile_name", "kp_krishnamurti"), ("ayanamsa_mode", swe.SIDM_KRISHNAMURTI), ("frame", "tropical"),
    ("house_system", "W"), ("node_policy", "true"), ("ephemeris_mode", "moseph"), ("time_basis", "TT"),
])
def test_view_refuses_any_natal_provenance_field_that_differs(field, value):
    # Post-freeze correction (disclosed in REMEDIATION_RECORD v2): the frozen row used house_system "P", which is
    # PARASHARI_LAHIRI's own Placidus value and so altered nothing; "W" differs. Each row must really differ.
    natal = _natal()
    assert dataclasses.asdict(natal.provenance)[field] != value
    altered = dataclasses.replace(natal, provenance=dataclasses.replace(natal.provenance, **{field: value}))
    with pytest.raises(TransitProfileError, match=field):
        transit_view(altered, swe.julday(2025, 3, 21, 6.0), 28.6, 77.2, PARASHARI_LAHIRI)


def test_view_refuses_cross_profile_and_missing_provenance():
    with pytest.raises(TransitProfileError):
        transit_view(_natal(KP_KRISHNAMURTI), swe.julday(2025, 3, 21, 6.0), 28.6, 77.2, PARASHARI_LAHIRI)
    with pytest.raises(TransitProfileError):
        transit_view(dataclasses.replace(_natal(), provenance=None), swe.julday(2025, 3, 21, 6.0), 28.6, 77.2,
                     PARASHARI_LAHIRI)
