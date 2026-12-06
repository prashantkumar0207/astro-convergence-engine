"""
Direction-aware `entered_division` (forensic finding F02; owner-ratified ADR-0152 D3; frozen before code).

`entered_division` is the division the body occupies immediately after a sign or nakshatra ingress: the division
beginning at the boundary when direct (+1), the one ending at it when retrograde (-1), wrapping at 0/360. A tangent
(direction 0) enters nothing (`None`); every other event kind carries `None`. `declared_division` keeps its ratified
ADR-0065 value (the classifier at the exact boundary). Expected values come from an independent classification of
the synthetic position just after the event, never from engine/transits/events.py.
"""

from fractions import Fraction
from unittest.mock import patch

import pytest
import swisseph as swe

from engine.astronomy.profile import PARASHARI_LAHIRI
from engine.transits.crossing import find_crossings
from engine.transits.events import nakshatra_ingresses, returns, sign_ingresses

BODY = "Mercury"
ORIGIN = 2460927.5
SIGN_BOUNDARIES = [float(30 * k) for k in range(12)]
NAKSHATRA_BOUNDARIES = [float(Fraction(40, 3) * k) for k in range(27)]


def linear(boundary, speed, t_root):
    def state(at, body, offset, profile):
        return (boundary + speed * (at - t_root)) % 360.0, speed
    return state


def independent_division(longitude, count):
    return int((longitude % 360.0) * count / 360.0) % count + 1


def events_at(finder, boundary, speed):
    """One crossing of `boundary` strictly inside a short window (no exact-sample root)."""

    t_root = ORIGIN + 0.123456
    with patch("engine.transits.crossing._state", linear(boundary, speed, t_root)):
        events = finder(BODY, ORIGIN - 0.2, ORIGIN + 0.45, PARASHARI_LAHIRI)
    hits = [event for event in events if abs(event.target_longitude - boundary % 360.0) < 1e-9]
    assert len(hits) == 1, (boundary, speed, events)
    return hits[0], (boundary + speed * 0.01) % 360.0


@pytest.mark.parametrize("speed", [1.0, -1.0])
@pytest.mark.parametrize("boundary", SIGN_BOUNDARIES)
def test_sign_entered_division_every_boundary_both_directions(boundary, speed):
    event, after = events_at(sign_ingresses, boundary, speed)
    assert event.direction == (1 if speed > 0 else -1)
    assert event.entered_division == independent_division(after, 12)
    assert event.declared_division == independent_division(boundary, 12)


@pytest.mark.parametrize("speed", [1.0, -1.0])
@pytest.mark.parametrize("boundary", NAKSHATRA_BOUNDARIES)
def test_nakshatra_entered_division_every_boundary_both_directions(boundary, speed):
    event, after = events_at(nakshatra_ingresses, boundary, speed)
    assert event.entered_division == independent_division(after, 27)


def test_wrap_retrograde_across_zero_enters_pisces_and_revati():
    sign, _ = events_at(sign_ingresses, 0.0, -1.0)
    nakshatra, _ = events_at(nakshatra_ingresses, 0.0, -1.0)
    assert (sign.entered_division, sign.declared_division) == (12, 1)
    assert (nakshatra.entered_division, nakshatra.declared_division) == (27, 1)


def test_tangent_enters_nothing():
    """A station touching a sign boundary: one direction-0 tangent, entered_division None."""

    def state(at, body, offset, profile):
        dt = at - (ORIGIN + 3.3)
        return (60.0 + 0.01 * dt * dt) % 360.0, 0.02 * dt

    with patch("engine.transits.crossing._state", state):
        events = [event for event in sign_ingresses(BODY, ORIGIN, ORIGIN + 10.0, PARASHARI_LAHIRI)
                  if event.target_longitude == 60.0]
    assert len(events) == 1 and events[0].direction == 0
    assert events[0].entered_division is None


def test_other_kinds_carry_no_entered_division():
    with patch("engine.transits.crossing._state", linear(123.0, 1.0, ORIGIN + 0.1)):
        plain = find_crossings(BODY, 123.0, ORIGIN - 0.2, ORIGIN + 0.45, PARASHARI_LAHIRI)
        back = returns(BODY, 123.0, ORIGIN - 0.2, ORIGIN + 0.45, PARASHARI_LAHIRI)
    assert [event.entered_division for event in plain + back] == [None, None]


def test_forensic_mercury_retrograde_case():
    start, stop = swe.julday(2025, 3, 10, 0.0), swe.julday(2025, 4, 18, 0.0)
    events = [event for event in nakshatra_ingresses("Mercury", start, stop, PARASHARI_LAHIRI)
              if abs(event.julian_day - 2460769.0196457277) < 1e-4]
    assert len(events) == 1
    assert (events[0].direction, events[0].declared_division, events[0].entered_division) == (-1, 26, 25)
