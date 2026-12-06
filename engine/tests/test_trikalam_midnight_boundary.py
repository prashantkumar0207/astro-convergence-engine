"""
TRIKALAM local day at local midnight (CEO HOLD H2, PR #81 comment 7452162163; ADR-0152 D4; frozen before the fix).

ADR-0152 D4 fixes the local day as the civil date of the QUERY INSTANT in the explicit zone. A JD (UT) is an exact
binary value, and the instant it denotes must not be moved across a local midnight before its date is taken. Before
the fix, the JD was rounded to the nearest millisecond first, so math.nextafter(2461041.5, -inf), which is
2025-12-31 23:59:59.999960 UTC (one JD ULP, about 40.23 us, before midnight), was dated 2026-01-01 and paired with the
next day's daylight and weekday.

Expectations are independent of trikalam.py: every boundary here is computed with exact integer/Fraction arithmetic
from the zone's UTC offset, and the side of the boundary a JD lies on is decided by comparing exact values. A result
just before midnight must equal the result one hour before midnight (same local day), and one at or just after
midnight must equal the result one hour after (the next local day). No tolerance is used.
"""

import math
from datetime import date, datetime, timedelta, timezone
from fractions import Fraction
from zoneinfo import ZoneInfo

import pytest

from engine.astrology.trikalam import TrikalamElement, local_daylight, trikalam_period
from engine.astronomy.profile import PARASHARI_LAHIRI

UNIX_EPOCH_JD = Fraction(2440587.5)  # exactly representable


def exact_boundary(day: date, zone_name: str) -> Fraction:
    """Exact JD (UT) of local 00:00 (fold 0) on `day`, from integer seconds since the Unix epoch."""

    utc = datetime(day.year, day.month, day.day, tzinfo=ZoneInfo(zone_name), fold=0).astimezone(timezone.utc)
    seconds = (utc - datetime(1970, 1, 1, tzinfo=timezone.utc)) // timedelta(seconds=1)
    assert utc == datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=seconds)  # whole second
    return UNIX_EPOCH_JD + Fraction(seconds, 86_400)


def neighbours(boundary: Fraction):
    """(last representable JD strictly before the boundary, first representable JD at or after it)."""

    nearest = float(boundary)
    before = nearest if Fraction(nearest) < boundary else math.nextafter(nearest, -math.inf)
    after = nearest if Fraction(nearest) >= boundary else math.nextafter(nearest, math.inf)
    assert Fraction(before) < boundary <= Fraction(after)
    assert math.nextafter(before, math.inf) == after
    return before, after


# (label, local date whose midnight is probed, latitude, longitude, zone, boundary exactly representable?)
MIDNIGHTS = [
    ("utc_new_year", date(2026, 1, 1), 51.4779, 0.0, "UTC", True),
    ("tokyo_new_year", date(2026, 1, 1), 35.6762, 139.6503, "Asia/Tokyo", True),
    ("azores_summer_dst", date(2025, 7, 4), 37.7412, -25.6756, "Atlantic/Azores", True),
    ("new_york_edt", date(2025, 7, 4), 40.7128, -74.0060, "America/New_York", False),
    ("kolkata", date(2025, 3, 21), 22.5726, 88.3639, "Asia/Kolkata", False),
    ("london_bst", date(2025, 7, 4), 51.5074, -0.1278, "Europe/London", False),
]


def test_the_dst_control_really_is_a_dst_offset():
    moment = datetime(2025, 7, 4, tzinfo=ZoneInfo("Atlantic/Azores"))
    assert moment.dst() != timedelta(0) and moment.utcoffset() == timedelta(0)
    assert datetime(2025, 1, 4, tzinfo=ZoneInfo("Atlantic/Azores")).utcoffset() == timedelta(hours=-1)


@pytest.mark.parametrize("label, day, lat, lon, zone, exact", MIDNIGHTS)
def test_boundary_representability_is_as_labelled(label, day, lat, lon, zone, exact):
    boundary = exact_boundary(day, zone)
    assert (Fraction(float(boundary)) == boundary) is exact


def test_the_ceo_case_is_one_ulp_before_utc_midnight():
    jd = math.nextafter(2461041.5, -math.inf)
    assert jd == 2461041.4999999995
    microseconds = (Fraction(2461041.5) - Fraction(jd)) * 86_400 * 1_000_000
    assert Fraction(40) < microseconds < Fraction(41)
    assert local_daylight(jd, 51.4779, 0.0, 0.0, PARASHARI_LAHIRI, True, timezone="UTC")[0] == date(2025, 12, 31)


@pytest.mark.parametrize("label, day, lat, lon, zone, exact", MIDNIGHTS)
def test_instants_either_side_of_local_midnight_keep_their_civil_date(label, day, lat, lon, zone, exact):
    boundary = exact_boundary(day, zone)
    before, after = neighbours(boundary)
    assert local_daylight(before, lat, lon, 0.0, PARASHARI_LAHIRI, True, timezone=zone)[0] == day - timedelta(days=1)
    assert local_daylight(after, lat, lon, 0.0, PARASHARI_LAHIRI, True, timezone=zone)[0] == day
    if exact:
        assert after == float(boundary)  # the exact midnight itself belongs to the new day
        assert local_daylight(float(boundary), lat, lon, 0.0, PARASHARI_LAHIRI, True, timezone=zone)[0] == day


@pytest.mark.parametrize("element", tuple(TrikalamElement))
@pytest.mark.parametrize("label, day, lat, lon, zone, exact", MIDNIGHTS)
def test_window_just_before_midnight_is_that_days_window(label, day, lat, lon, zone, exact, element):
    """Same local day => same daylight pair, weekday (both pre-sunrise) and window as one hour earlier or later."""

    boundary = exact_boundary(day, zone)
    before, after = neighbours(boundary)
    hour = 1.0 / 24.0

    def result(jd):
        return trikalam_period(element, jd, lat, lon, 0.0, PARASHARI_LAHIRI, timezone=zone)

    early, late = result(before), result(after)
    reference_early, reference_late = result(float(boundary) - hour), result(float(boundary) + hour)
    assert early.local_date == (day - timedelta(days=1)).isoformat() == reference_early.local_date
    assert late.local_date == day.isoformat() == reference_late.local_date
    for got, reference in ((early, reference_early), (late, reference_late)):
        assert got.status == reference.status
        assert got.sunrise_julian_day_ut == reference.sunrise_julian_day_ut
        assert got.sunset_julian_day_ut == reference.sunset_julian_day_ut
        assert got.weekday_index == reference.weekday_index
        assert (got.start_julian_day_ut, got.end_julian_day_ut) == (reference.start_julian_day_ut,
                                                                    reference.end_julian_day_ut)
    assert early.sunrise_julian_day_ut != late.sunrise_julian_day_ut


@pytest.mark.parametrize("zone", ["UTC", "Asia/Tokyo", "America/New_York", "Asia/Kolkata"])
def test_microsecond_steps_across_midnight_switch_date_exactly_once(zone):
    """Walking representable JDs across the boundary, the date changes at the first JD >= the exact boundary."""

    day = date(2026, 1, 1)
    boundary = exact_boundary(day, zone)
    before, after = neighbours(boundary)
    jd = before
    for _ in range(4):
        jd = math.nextafter(jd, -math.inf)
    seen = []
    for _ in range(9):
        expected = day if Fraction(jd) >= boundary else day - timedelta(days=1)
        assert local_daylight(jd, 0.0, 0.0, 0.0, PARASHARI_LAHIRI, True, timezone=zone)[0] == expected
        seen.append(expected)
        jd = math.nextafter(jd, math.inf)
    assert seen.count(day - timedelta(days=1)) == 5 and seen.count(day) == 4
