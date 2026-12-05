"""
Crossing completeness at exact sample roots (forensic remediation 2026-12-05, Codex finding F03;
frozen before the fix).

`find_crossings` promises every event in the CLOSED window [jd_start, jd_end]. A root that falls
exactly on a grid sample (either window endpoint or an internal sample) must be reported exactly once,
with the motion direction at that instant. A station that touches the target remains a single
direction-0 "tangent" event, never also a crossing, and a trajectory that never reaches the target
yields nothing.

Only the position function is replaced (as the forensic probe did): the production grid, station
isolation, bisection, tangent rule and event emission all run. The expected event set comes from an
independent closed-form validator (`analytic_linear_roots`), never from crossing.py.
"""

import math
from unittest.mock import patch

import pytest

from engine.astronomy.profile import PARASHARI_LAHIRI
from engine.transits.crossing import TIME_TOLERANCE_DAYS, find_crossings
from engine.transits.events import nakshatra_ingresses, sign_ingresses
from engine.transits.speeds import grid_step_days

#: Amended after the freeze (criteria v1.1.0): the kernel fix is held for a decision because
#: engine/transits/crossing.py is blob-frozen by ADR-0148 SR10 (SOLAR_RETURN_V1) and ADR-0150 s3.1
#: (VARSHA_RECORD), and SOLAR_RETURN_V1 gate F asserts the M-11 loss. Strict: each marked test must still
#: fail with an AssertionError on this kernel, so the defect stays demonstrated and any change turns the
#: suite red. The candidate fix, with these marks removed, is on local branch forensic-remediation-f03-candidate.
PENDING_DECISION = pytest.mark.xfail(strict=True, raises=AssertionError,
                                     reason="F03 exact-root fix awaits decision (crossing.py frozen by ADR-0148/ADR-0150)")

BODY = "Mercury"
ORIGIN = 2460927.5


def grid(jd_start, jd_end):
    """The sample instants, generated the way the window contract defines the grid."""

    step = grid_step_days(BODY)
    points, cursor = [jd_start], jd_start
    while cursor < jd_end:
        cursor = min(cursor + step, jd_end)
        points.append(cursor)
    return points


def linear(target, speed, t_root):
    def state(at, body, offset, profile):
        return (target + speed * (at - t_root)) % 360.0, speed
    return state


def analytic_linear_roots(target, speed, t_root, jd_start, jd_end):
    """Independent validator: every t in [jd_start, jd_end] with target + speed*(t - t_root) == target
    (mod 360), i.e. t = t_root + 360k/speed, with the motion sign as direction."""

    period = 360.0 / abs(speed)
    k_low = math.ceil((jd_start - t_root) / period - 1e-12)
    k_high = math.floor((jd_end - t_root) / period + 1e-12)
    direction = 1 if speed > 0 else -1
    return [(t_root + k * period, direction) for k in range(k_low, k_high + 1)]


def run(state, target, jd_start, jd_end, finder=None):
    with patch("engine.transits.crossing._state", state):
        if finder is None:
            return find_crossings(BODY, target, jd_start, jd_end, PARASHARI_LAHIRI)
        return finder(BODY, jd_start, jd_end, PARASHARI_LAHIRI)


def assert_matches(events, expected):
    assert len(events) == len(expected), (events, expected)
    for event, (t, direction) in zip(events, expected):
        assert abs(event.julian_day - t) <= TIME_TOLERANCE_DAYS
        assert event.direction == direction
        assert event.kind != "tangent"


@pytest.mark.parametrize("speed", [1.0, -1.0])
def test_root_strictly_inside_is_reported_once_control(speed):
    jd_start, jd_end = ORIGIN - 0.8, ORIGIN + 0.8
    events = run(linear(30.0, speed, ORIGIN), 30.0, jd_start, jd_end)
    assert_matches(events, analytic_linear_roots(30.0, speed, ORIGIN, jd_start, jd_end))


@PENDING_DECISION
@pytest.mark.parametrize("speed", [1.0, -1.0])
def test_root_exactly_at_window_start_is_reported_once(speed):
    jd_start, jd_end = ORIGIN, ORIGIN + 0.8
    events = run(linear(30.0, speed, ORIGIN), 30.0, jd_start, jd_end)
    assert_matches(events, analytic_linear_roots(30.0, speed, ORIGIN, jd_start, jd_end))
    assert events[0].julian_day == jd_start


@PENDING_DECISION
@pytest.mark.parametrize("speed", [1.0, -1.0])
def test_root_exactly_at_window_end_is_reported_once(speed):
    jd_start, jd_end = ORIGIN - 0.8, ORIGIN
    events = run(linear(30.0, speed, ORIGIN), 30.0, jd_start, jd_end)
    assert_matches(events, analytic_linear_roots(30.0, speed, ORIGIN, jd_start, jd_end))
    assert events[0].julian_day == jd_end


@PENDING_DECISION
@pytest.mark.parametrize("speed", [1.0, -1.0])
@pytest.mark.parametrize("index", [1, 2])
def test_root_exactly_on_internal_sample_is_reported_once(speed, index):
    jd_start, jd_end = ORIGIN - 0.3, ORIGIN + 30.0
    sample = grid(jd_start, jd_end)[index]
    assert jd_start < sample < jd_end
    events = run(linear(30.0, speed, sample), 30.0, jd_start, jd_end)
    assert_matches(events, analytic_linear_roots(30.0, speed, sample, jd_start, jd_end))
    assert events[0].julian_day == sample


@PENDING_DECISION
def test_wraparound_root_exactly_on_sample_at_zero_degrees():
    jd_start, jd_end = ORIGIN - 0.3, ORIGIN + 30.0
    sample = grid(jd_start, jd_end)[1]
    events = run(linear(0.0, 1.0, sample), 0.0, jd_start, jd_end)
    assert_matches(events, analytic_linear_roots(0.0, 1.0, sample, jd_start, jd_end))
    events = run(linear(0.0, 1.0, sample), 360.0, jd_start, jd_end)
    assert_matches(events, analytic_linear_roots(0.0, 1.0, sample, jd_start, jd_end))


@PENDING_DECISION
@pytest.mark.parametrize("speed", [1.0, -1.0])
def test_exact_internal_sample_root_through_sign_and_nakshatra_wrappers(speed):
    jd_start, jd_end = ORIGIN - 0.3, ORIGIN + 10.0
    sample = grid(jd_start, jd_end)[1]
    for finder, boundary in ((sign_ingresses, 30.0), (nakshatra_ingresses, 40.0)):
        events = run(linear(boundary, speed, sample), boundary, jd_start, jd_end, finder)
        at_sample = [event for event in events if event.julian_day == sample]
        assert len(at_sample) == 1
        assert at_sample[0].direction == (1 if speed > 0 else -1)


def tangent(target, t_station, curvature, gap):
    """A parabola with its extremum `gap` degrees from `target` at `t_station`."""

    def state(at, body, offset, profile):
        dt = at - t_station
        return (target + gap + curvature * dt * dt) % 360.0, 2.0 * curvature * dt
    return state


def test_station_touching_target_on_a_sample_is_one_tangent_not_a_crossing():
    jd_start, jd_end = ORIGIN - 0.3, ORIGIN + 30.0
    sample = grid(jd_start, jd_end)[2]
    events = run(tangent(30.0, sample, 0.01, 0.0), 30.0, jd_start, jd_end)
    assert len(events) == 1
    assert events[0].direction == 0 and events[0].kind == "tangent"


def test_station_touching_target_between_samples_is_one_tangent_control():
    jd_start, jd_end = ORIGIN - 0.3, ORIGIN + 30.0
    points = grid(jd_start, jd_end)
    between = 0.5 * (points[2] + points[3])
    events = run(tangent(30.0, between, 0.01, 0.0), 30.0, jd_start, jd_end)
    assert len(events) == 1
    assert events[0].direction == 0 and events[0].kind == "tangent"


@pytest.mark.parametrize("gap", [1.0, -1.0])
def test_trajectory_that_never_reaches_target_has_no_false_root(gap):
    jd_start, jd_end = ORIGIN - 0.3, ORIGIN + 30.0
    sample = grid(jd_start, jd_end)[2]
    curvature = 0.01 if gap > 0 else -0.01
    assert run(tangent(30.0, sample, curvature, gap), 30.0, jd_start, jd_end) == ()


def test_antipode_exactly_on_samples_is_not_a_root():
    jd_start, jd_end = ORIGIN - 0.3, ORIGIN + 30.0
    sample = grid(jd_start, jd_end)[1]
    # the body sits exactly on target + 180 at a sample and crosses it there; the target is never crossed
    # inside a window this short at speed 1 deg/day.
    assert run(linear(210.0, 1.0, sample), 30.0, jd_start, jd_start + 20.0) == ()


@PENDING_DECISION
@pytest.mark.parametrize("speed", [1.0, -1.0])
def test_long_window_event_set_matches_independent_validator(speed):
    """Many roots, one exactly on an internal sample, over several wraps (speed 1 deg/day, 800 days)."""

    jd_start, jd_end = ORIGIN - 0.3, ORIGIN + 800.0
    sample = grid(jd_start, jd_end)[3]
    events = run(linear(123.0, speed, sample), 123.0, jd_start, jd_end)
    expected = analytic_linear_roots(123.0, speed, sample, jd_start, jd_end)
    assert len(expected) == 3
    assert_matches(events, expected)
