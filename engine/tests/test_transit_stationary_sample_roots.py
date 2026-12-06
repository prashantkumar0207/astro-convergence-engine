"""
Stationary exact roots on grid samples (CEO HOLD H1, PR #81 comment 7452162163; ADR-0152 D7; frozen before the fix).

`find_crossings` promises every event in the CLOSED window. A station that touches the target is exactly one
direction-0 "tangent" event, never a crossing (frozen `test_transit_exact_roots.py` contract). That must hold when the
touching station falls exactly on a grid sample: the window start, the window end or an internal sample, with either
curvature sign. Before the fix, a touching station exactly at the window START with positive curvature produced no
event at all: the zero start speed was replaced by +1e-12, so no station was bracketed, and the zero-speed exact root
was then discarded on the assumption that the station pass held it.

Only the position function is replaced; the production grid, station isolation, bisection, tangent rule, exact-root
handling and emission all run. Expected events come from the closed form (the station instant is known exactly).
The nonstationary exact-root repair (D7) is kept and controlled here as well.
"""

from unittest.mock import patch

import pytest

from engine.astronomy.profile import PARASHARI_LAHIRI
from engine.transits.crossing import TIME_TOLERANCE_DAYS, find_crossings
from engine.transits.events import nakshatra_ingresses, sign_ingresses
from engine.transits.speeds import grid_step_days

BODY = "Mercury"
T = 2460927.5


def grid(jd_start, jd_end):
    step = grid_step_days(BODY)
    points, cursor = [jd_start], jd_start
    while cursor < jd_end:
        cursor = min(cursor + step, jd_end)
        points.append(cursor)
    return points


def parabola(target, t_station, curvature, gap=0.0):
    """Longitude target + gap + curvature (t - t_station)^2; speed is exactly 0.0 at t_station."""

    def state(at, body, offset, profile):
        dt = at - t_station
        return (target + gap + curvature * dt * dt) % 360.0, 2.0 * curvature * dt
    return state


def linear(target, speed, t_root):
    def state(at, body, offset, profile):
        return (target + speed * (at - t_root)) % 360.0, speed
    return state


def run(state, target, jd_start, jd_end, finder=None):
    with patch("engine.transits.crossing._state", state):
        if finder is None:
            return find_crossings(BODY, target, jd_start, jd_end, PARASHARI_LAHIRI)
        return finder(BODY, jd_start, jd_end, PARASHARI_LAHIRI)


def windows():
    """(label, station instant, jd_start, jd_end): the station exactly on the start, the end or an internal sample."""

    interior = grid(T - 0.3, T + 30.0)[2]
    return [
        ("start_ceo_window", T, T, T + 0.8),
        ("start_long_window", T, T, T + 30.0),
        ("end", T, T - 30.0, T),
        ("internal_sample", interior, T - 0.3, T + 30.0),
    ]


def assert_one_tangent(events, t_station):
    assert len(events) == 1, events
    event = events[0]
    assert event.kind == "tangent" and event.direction == 0
    assert abs(event.julian_day - t_station) <= TIME_TOLERANCE_DAYS
    assert event.residual_arcsec <= 1e-4


@pytest.mark.parametrize("curvature", [0.01, -0.01])
@pytest.mark.parametrize("label, t_station, jd_start, jd_end", windows())
def test_touching_station_on_a_sample_is_exactly_one_tangent(label, t_station, jd_start, jd_end, curvature):
    assert t_station in grid(jd_start, jd_end)
    assert_one_tangent(run(parabola(30.0, t_station, curvature), 30.0, jd_start, jd_end), t_station)


def test_the_ceo_reproduction_case_yields_the_tangent():
    """Mercury, L = 30 + 0.01 (t - T)^2, window [T, T + 0.8] (one grid step is 4.5 days): exactly one tangent at T."""

    assert grid(T, T + 0.8) == [T, T + 0.8]
    events = run(parabola(30.0, T, 0.01), 30.0, T, T + 0.8)
    assert_one_tangent(events, T)
    assert events[0].julian_day == T


@pytest.mark.parametrize("curvature", [0.01, -0.01])
@pytest.mark.parametrize("finder, boundary", [(sign_ingresses, 30.0), (nakshatra_ingresses, 40.0)])
def test_wrapped_tangent_at_window_start_has_no_entered_division(finder, boundary, curvature):
    events = run(parabola(boundary, T, curvature), None, T, T + 0.8, finder=finder)
    assert len(events) == 1, events
    assert events[0].kind == "tangent" and events[0].direction == 0
    assert events[0].entered_division is None
    assert abs(events[0].julian_day - T) <= TIME_TOLERANCE_DAYS


@pytest.mark.parametrize("curvature, gap", [(0.01, 1.0), (-0.01, -1.0), (0.01, 1e-3), (-0.01, -1e-3)])
@pytest.mark.parametrize("where", ["start", "end"])
def test_stationary_near_miss_on_an_endpoint_is_no_event_control(where, curvature, gap):
    jd_start, jd_end = (T, T + 30.0) if where == "start" else (T - 30.0, T)
    assert run(parabola(30.0, T, curvature, gap), 30.0, jd_start, jd_end) == ()


@pytest.mark.parametrize("speed", [1.5, -1.5])
@pytest.mark.parametrize("where", ["start", "end"])
def test_nonstationary_exact_root_on_an_endpoint_is_still_one_crossing_control(where, speed):
    jd_start, jd_end = (T, T + 0.8) if where == "start" else (T - 0.8, T)
    events = run(linear(30.0, speed, T), 30.0, jd_start, jd_end)
    assert len(events) == 1 and events[0].kind == "crossing"
    assert events[0].direction == (1 if speed > 0 else -1)
    assert events[0].julian_day == T


def test_touching_station_at_start_followed_by_a_real_crossing_reports_both():
    """The start tangent must not swallow, or be swallowed by, a later genuine crossing of the same target."""

    def state(at, body, offset, profile):
        dt = at - T
        # touches 30 at T (speed 0), rises, then falls back through 30 near T + 20
        longitude = 30.0 + 0.01 * dt * dt * (20.0 - dt) / 20.0
        speed = 0.01 * (2.0 * dt * (20.0 - dt) - dt * dt) / 20.0
        return longitude % 360.0, speed
    events = run(state, 30.0, T, T + 30.0)
    assert [event.kind for event in events] == ["tangent", "crossing"], events
    assert events[0].julian_day == T and events[0].direction == 0
    assert abs(events[1].julian_day - (T + 20.0)) <= TIME_TOLERANCE_DAYS and events[1].direction == -1
