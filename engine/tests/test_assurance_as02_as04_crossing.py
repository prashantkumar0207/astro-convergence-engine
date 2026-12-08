"""
ADR-0153 B (AS-02, AS-04): frozen before the fix.

AS-02. `find_crossings` must refuse a non-finite target or window endpoint before any normalization or search, and must
never emit a non-finite event. A refusal is a `ValueError`; the search is never entered (the position function and the
grid are replaced by functions that fail the test if they are reached), so no unbounded infinite-window search runs.

AS-04. A station is a direction-0 "tangent" only when neither monotone piece beside it crosses the target. Where a piece
beside the station does cross (two close genuine roots), the crossings are the events and no tangent is added, however
close the extremum comes to the target. Exact tangents, within-tolerance contacts that do not cross, and every genuine
crossing are kept.

Only the position function is replaced, as in `test_transit_exact_roots.py`: the production grid, station isolation,
bisection, tangent rule and emission all run. Expected events come from closed forms written here (the roots of
base + c (t - t*)^2 = target), never from crossing.py. The one real-ephemeris control is the Mercury window AS-04 was
found on; its expected roots are the independent finder's, recorded in ADR-0153 s3.
"""

import math
from unittest.mock import patch

import pytest

from engine.astronomy.profile import PARASHARI_LAHIRI
from engine.transits.crossing import RESIDUAL_BOUND_ARCSEC, TIME_TOLERANCE_DAYS, find_crossings
from engine.transits.events import natal_conjunctions, returns, sign_ingresses

BODY = "Mercury"
T_STAR = 2462000.0
CURVATURE = 0.4
HALF = 0.5
NAN, INF = float("nan"), float("inf")


def quadratic(base, curvature, t_station=T_STAR):
    def state(at, body, offset, profile):
        dt = at - t_station
        return (base + curvature * dt * dt) % 360.0, 2.0 * curvature * dt
    return state


def wrapped(delta):
    return -((-delta + 180.0) % 360.0 - 180.0)


def closed_form(base, curvature, target, jd_start, jd_end, t_station=T_STAR):
    """Independent roots of base + c dt^2 = target (mod 360), with the motion sign at each root."""

    square = wrapped(target - base) / curvature
    if square <= 0.0:
        return []
    half_gap = math.sqrt(square)
    left, right = (-1, 1) if curvature > 0 else (1, -1)
    found = [(t_station - half_gap, left), (t_station + half_gap, right)]
    return [(at, direction) for at, direction in found if jd_start <= at <= jd_end]


def run(state, target, jd_start=T_STAR - HALF, jd_end=T_STAR + HALF):
    with patch("engine.transits.crossing._state", state):
        return find_crossings(BODY, target, jd_start, jd_end, PARASHARI_LAHIRI)


def assert_crossings(events, expected):
    assert [event.kind for event in events] == ["crossing"] * len(expected), events
    assert [event.direction for event in events] == [direction for _at, direction in expected], events
    for event, (at, _direction) in zip(events, expected):
        assert abs(event.julian_day - at) <= TIME_TOLERANCE_DAYS, (event, at)
        assert math.isfinite(event.residual_arcsec) and 0.0 <= event.residual_arcsec <= RESIDUAL_BOUND_ARCSEC


def assert_one_tangent(events):
    assert len(events) == 1, events
    assert events[0].kind == "tangent" and events[0].direction == 0
    assert abs(events[0].julian_day - T_STAR) <= TIME_TOLERANCE_DAYS


# ------------------------------------------------------------------------------------------------ AS-04 controls


def test_exact_tangent_is_one_tangent():
    assert_one_tangent(run(quadratic(151.0, CURVATURE), 151.0))


def test_contact_within_tolerance_that_does_not_cross_stays_one_tangent():
    target = 151.0 - 1e-8  # below the minimum: 3.6e-5 arcsec away, inside the bound, and never reached
    assert_one_tangent(run(quadratic(151.0, CURVATURE), target))


def test_no_contact_outside_tolerance_is_no_event():
    assert run(quadratic(151.0, CURVATURE), 151.0 - 1e-6) == ()


@pytest.mark.parametrize("base, curvature, target", [
    (151.0, CURVATURE, 151.00000001),     # the CEO's analytic example (minimum)
    (151.0, -CURVATURE, 150.99999999),    # its mirror (maximum)
])
def test_two_close_genuine_roots_are_two_crossings_and_no_tangent(base, curvature, target):
    expected = closed_form(base, curvature, target, T_STAR - HALF, T_STAR + HALF)
    assert len(expected) == 2
    assert_crossings(run(quadratic(base, curvature), target), expected)


@pytest.mark.parametrize("target", [151.0000001, 151.001])
def test_wider_pairs_are_two_crossings(target):
    expected = closed_form(151.0, CURVATURE, target, T_STAR - HALF, T_STAR + HALF)
    assert_crossings(run(quadratic(151.0, CURVATURE), target), expected)


@pytest.mark.parametrize("jd_start, jd_end", [
    (T_STAR - HALF, T_STAR + 1e-4),       # the station inside, its right root outside
    (T_STAR - 1e-4, T_STAR + HALF),       # the station inside, its left root outside
])
def test_one_root_in_a_truncated_window_is_one_crossing_and_no_tangent(jd_start, jd_end):
    target = 151.00000001
    expected = closed_form(151.0, CURVATURE, target, jd_start, jd_end)
    assert len(expected) == 1
    assert_crossings(run(quadratic(151.0, CURVATURE), target, jd_start, jd_end), expected)


@pytest.mark.parametrize("base, curvature, target", [
    (0.0, -CURVATURE, 359.99999999),      # a maximum on the 0/360 seam, the target just below it
    (359.99999999, CURVATURE, 0.0),       # a minimum just below the seam, the target on it
])
def test_close_roots_across_the_seam_are_two_crossings(base, curvature, target):
    expected = closed_form(base, curvature, target, T_STAR - HALF, T_STAR + HALF)
    assert len(expected) == 2
    assert_crossings(run(quadratic(base, curvature), target), expected)


def test_real_mercury_window_is_two_crossings_and_no_tangent():
    events = find_crossings(BODY, 247.15556047528463, 2462512.590106328, 2462512.890106328, PARASHARI_LAHIRI)
    assert_crossings(events, [(2462512.7397309523, -1), (2462512.740472293, 1)])


def test_returns_delegate_reports_the_two_close_crossings_only():
    with patch("engine.transits.crossing._state", quadratic(151.0, CURVATURE)):
        events = returns(BODY, 151.00000001, T_STAR - HALF, T_STAR + HALF, PARASHARI_LAHIRI)
    assert [event.kind for event in events] == ["return", "return"]
    assert [event.direction for event in events] == [-1, 1]


def test_natal_conjunctions_delegate_reports_the_two_close_crossings_only():
    with patch("engine.transits.crossing._state", quadratic(151.0, CURVATURE)):
        pairs = natal_conjunctions(BODY, {"Natal": 151.00000001, "Far": 10.0}, T_STAR - HALF, T_STAR + HALF,
                                   PARASHARI_LAHIRI)
    assert [label for label, _event in pairs] == ["Natal", "Natal"]
    assert [event.direction for _label, event in pairs] == [-1, 1]
    assert all(event.kind == "natal_conjunction" for _label, event in pairs)


def test_sign_ingress_classification_at_close_roots_has_no_tangent():
    with patch("engine.transits.crossing._state", quadratic(29.99999999, CURVATURE)):
        events = sign_ingresses(BODY, T_STAR - HALF, T_STAR + HALF, PARASHARI_LAHIRI)
    assert [(event.kind, event.direction, event.declared_division, event.entered_division) for event in events] == [
        ("sign_ingress", -1, 2, 1), ("sign_ingress", 1, 2, 2)]


# ------------------------------------------------------------------------------------------------ AS-02 controls


def _search_must_not_start(*_args, **_kwargs):
    raise AssertionError("the search started on a non-finite input")


@pytest.mark.parametrize("value", [NAN, INF, -INF])
@pytest.mark.parametrize("field", ["target", "jd_start", "jd_end"])
def test_non_finite_inputs_are_refused_before_any_search(field, value):
    arguments = {"target": 30.0, "jd_start": T_STAR - HALF, "jd_end": T_STAR + HALF}
    arguments[field] = value
    with patch("engine.transits.crossing._state", _search_must_not_start), \
            patch("engine.transits.crossing.grid_step_days", _search_must_not_start):
        with pytest.raises(ValueError):
            find_crossings(BODY, arguments["target"], arguments["jd_start"], arguments["jd_end"], PARASHARI_LAHIRI)


@pytest.mark.parametrize("value", [NAN, INF, -INF])
def test_delegates_refuse_non_finite_targets(value):
    with patch("engine.transits.crossing._state", _search_must_not_start), \
            patch("engine.transits.crossing.grid_step_days", _search_must_not_start):
        with pytest.raises(ValueError):
            returns(BODY, value, T_STAR - HALF, T_STAR + HALF, PARASHARI_LAHIRI)
        with pytest.raises(ValueError):
            natal_conjunctions(BODY, {"Natal": value}, T_STAR - HALF, T_STAR + HALF, PARASHARI_LAHIRI)
        with pytest.raises(ValueError):
            sign_ingresses(BODY, T_STAR - HALF, value, PARASHARI_LAHIRI)


def test_a_non_finite_position_never_becomes_an_event():
    def broken(at, body, offset, profile):
        return NAN, 1.0
    with pytest.raises(ValueError):
        run(broken, 30.0)


def test_finite_targets_still_normalize_and_an_empty_window_is_still_refused():
    state = quadratic(151.0, CURVATURE)
    plain = run(state, 151.001)
    assert len(plain) == 2
    for shifted in (151.001 + 360.0, 151.001 - 720.0):
        events = run(state, shifted)
        assert [(event.kind, event.direction) for event in events] == [(event.kind, event.direction) for event in plain]
        assert all(abs(a.julian_day - b.julian_day) <= TIME_TOLERANCE_DAYS for a, b in zip(events, plain))
    with pytest.raises(ValueError):
        run(state, 151.001, T_STAR, T_STAR)
