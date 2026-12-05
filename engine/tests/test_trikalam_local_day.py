"""
Trikalam local-day daylight pairing (forensic finding F01; owner-ratified ADR-0152 D4; frozen before code).

Contract: an explicit IANA timezone is required (never inferred). The local day is the civil date of the query
instant in that zone, starting at local 00:00 (fold 0). Daylight is the first sunrise at or after that start (before
the next local day starts) paired with the first sunset after it. The weekday is the local civil weekday, rolled
back one day when the query precedes that sunrise (PyJHora vedic_weekday). Window = sunrise + offset x daylight,
length daylight / 8, OK only when daylight > 0 and the window lies within it. The PYJHORA_TRIKALAM_V1 offsets are
unchanged. Expected values here are computed with the test's own local-midnight resolution.
"""

from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest
import swisseph as swe

from engine.astrology.trikalam import (_OFFSETS, PERIOD_FRACTION, PYJHORA_TRIKALAM_V1, TrikalamElement,
                                       TrikalamStatus, trikalam_period)
from engine.astronomy.profile import PARASHARI_LAHIRI
from engine.astronomy.rise_set import RiseSetResult, RiseSetStatus, sunrise, sunset

ELEMENTS = tuple(TrikalamElement)
TABLE = {  # independently retyped from ADR-0060
    TrikalamElement.RAHU_KALAM: (0.875, 0.125, 0.75, 0.5, 0.625, 0.375, 0.25),
    TrikalamElement.GULIKA: (0.75, 0.625, 0.5, 0.375, 0.25, 0.125, 0.0),
    TrikalamElement.YAMAGANDA: (0.5, 0.375, 0.25, 0.125, 0.0, 0.75, 0.625),
}

CASES = [
    ("tokyo_2025-03-21", (2025, 3, 21), 35.6762, 139.6503, "Asia/Tokyo"),
    ("san_francisco_2025-03-21", (2025, 3, 21), 37.7749, -122.4194, "America/Los_Angeles"),
    ("H3_sydney_1946", (1946, 6, 14), -33.8688, 151.2093, "Australia/Sydney"),
    ("H7_tokyo_2033", (2033, 9, 3), 35.6762, 139.6503, "Asia/Tokyo"),
    ("new_york_dst_2025-07-04", (2025, 7, 4), 40.7128, -74.0060, "America/New_York"),
    ("london_bst_2025-07-04", (2025, 7, 4), 51.5074, -0.1278, "Europe/London"),
    ("kolkata_2025-03-21", (2025, 3, 21), 22.5726, 88.3639, "Asia/Kolkata"),
    ("quito_2010-07-21", (2010, 7, 21), -0.1807, -78.4678, "America/Guayaquil"),
    ("auckland_2025-01-15", (2025, 1, 15), -36.8485, 174.7633, "Pacific/Auckland"),
]


def jd_of(moment: datetime) -> float:
    utc = moment.astimezone(timezone.utc)
    return swe.julday(utc.year, utc.month, utc.day,
                      utc.hour + utc.minute / 60 + (utc.second + utc.microsecond / 1e6) / 3600, swe.GREG_CAL)


def local_jd(day, hour, minute, tz):
    return jd_of(datetime(*day, hour, minute, tzinfo=ZoneInfo(tz)))


def expected_daylight(day, lat, lon, tz):
    start = jd_of(datetime(*day, 0, 0, tzinfo=ZoneInfo(tz), fold=0))
    rise = sunrise(start, lat, lon, 0.0, PARASHARI_LAHIRI, True)
    assert rise.status == RiseSetStatus.OK
    set_ = sunset(rise.julian_day_ut, lat, lon, 0.0, PARASHARI_LAHIRI, True)
    assert set_.status == RiseSetStatus.OK
    return rise.julian_day_ut, set_.julian_day_ut


def civil_weekday(day):
    return date(*day).isoweekday() % 7  # 0 = Sunday


@pytest.mark.parametrize("case", CASES, ids=[case[0] for case in CASES])
@pytest.mark.parametrize("element", ELEMENTS)
def test_noon_window_is_positive_contained_and_an_eighth(case, element):
    _, day, lat, lon, tz = case
    rise, set_ = expected_daylight(day, lat, lon, tz)
    result = trikalam_period(element, local_jd(day, 12, 0, tz), lat, lon, 0.0, PARASHARI_LAHIRI, True,
                             PYJHORA_TRIKALAM_V1, timezone=tz)
    assert result.status == TrikalamStatus.OK
    daylight = set_ - rise
    assert daylight > 0
    assert result.sunrise_julian_day_ut == rise and result.sunset_julian_day_ut == set_
    assert result.local_date == "%04d-%02d-%02d" % day and result.timezone == tz
    assert result.weekday_index == civil_weekday(day)
    assert result.start_julian_day_ut == pytest.approx(rise + TABLE[element][civil_weekday(day)] * daylight, abs=1e-9)
    assert result.end_julian_day_ut - result.start_julian_day_ut == pytest.approx(daylight / 8, abs=1e-9)
    assert rise <= result.start_julian_day_ut < result.end_julian_day_ut <= set_ + 1e-12


@pytest.mark.parametrize("hour, minute", [(0, 0), (4, 0)])
def test_pre_sunrise_query_uses_same_local_day_and_rolled_back_weekday(hour, minute):
    day, lat, lon, tz = (2025, 3, 21), 35.6762, 139.6503, "Asia/Tokyo"
    rise, set_ = expected_daylight(day, lat, lon, tz)
    query = local_jd(day, hour, minute, tz)
    assert query < rise
    result = trikalam_period(TrikalamElement.RAHU_KALAM, query, lat, lon, timezone=tz)
    assert result.status == TrikalamStatus.OK and result.sunrise_julian_day_ut == rise
    assert result.weekday_index == (civil_weekday(day) - 1) % 7
    assert rise <= result.start_julian_day_ut < result.end_julian_day_ut <= set_


@pytest.mark.parametrize("day", [(2024, 6, 21), (2024, 12, 21)])
def test_polar_day_and_night_are_indeterminate(day):
    result = trikalam_period(TrikalamElement.RAHU_KALAM, local_jd(day, 12, 0, "Arctic/Longyearbyen"),
                             78.2232, 15.6267, timezone="Arctic/Longyearbyen")
    assert result.status == TrikalamStatus.INDETERMINATE
    assert result.start_julian_day_ut is None and result.end_julian_day_ut is None


def test_timezone_is_required_and_never_inferred():
    with pytest.raises(TypeError):
        trikalam_period(TrikalamElement.RAHU_KALAM, 2460756.0, 35.6762, 139.6503)


def test_unknown_timezone_is_refused():
    with pytest.raises(ValueError):
        trikalam_period(TrikalamElement.RAHU_KALAM, 2460756.0, 35.6762, 139.6503, timezone="Mars/Olympus")


def test_negative_control_swapped_rise_and_set_is_refused_not_reported():
    """If the paired 'sunset' precedes sunrise (the F01 failure shape), the result must not be OK."""

    day, lat, lon, tz = (2025, 3, 21), 35.6762, 139.6503, "Asia/Tokyo"
    rise, _ = expected_daylight(day, lat, lon, tz)

    def early_set(start, *args, **kwargs):
        return RiseSetResult(RiseSetStatus.OK, rise - 0.37, "set")

    with patch("engine.astrology.trikalam.sunset", early_set):
        result = trikalam_period(TrikalamElement.RAHU_KALAM, local_jd(day, 12, 0, tz), lat, lon, timezone=tz)
    assert result.status == TrikalamStatus.INDETERMINATE


def test_frozen_variant_table_unchanged():
    assert _OFFSETS[PYJHORA_TRIKALAM_V1] == TABLE and PERIOD_FRACTION == 0.125


def test_the_forensic_backward_windows_are_gone():
    """Codex's Tokyo and San Francisco local-noon cases, and the H3/H7 holdouts, now give positive windows."""

    for _, day, lat, lon, tz in CASES[:4]:
        result = trikalam_period(TrikalamElement.RAHU_KALAM, local_jd(day, 12, 0, tz), lat, lon, timezone=tz)
        assert result.status == TrikalamStatus.OK
        assert result.end_julian_day_ut - result.start_julian_day_ut > 0
        assert timedelta(days=result.end_julian_day_ut - result.start_julian_day_ut) > timedelta(minutes=60)


def test_rounding_overshoot_past_sunset_is_capped_not_hidden():
    """Added after the freeze (disclosed in REMEDIATION_RECORD v2): offset 0.875 + 1/8 = 1 ends exactly at sunset,
    and the two float roundings carry the computed end past sunset on a small share of real days (63 of 4380 sampled
    daylights). Those ordinary days must stay OK with the end capped at sunset, never be hidden as INDETERMINATE."""

    found = 0
    for _, _, lat, lon, tz in CASES:
        day = date(2024, 1, 7)  # a Sunday: Rahu Kalam offset 0.875
        for _ in range(160):
            key = (day.year, day.month, day.day)
            rise, set_ = expected_daylight(key, lat, lon, tz)
            daylight = set_ - rise
            if rise + daylight * 0.875 + 0.125 * daylight > set_:
                result = trikalam_period(TrikalamElement.RAHU_KALAM, local_jd(key, 12, 0, tz), lat, lon, timezone=tz)
                assert result.status == TrikalamStatus.OK and result.weekday_index == 0
                assert result.end_julian_day_ut == set_
                found += 1
            day += timedelta(days=7)
    assert found >= 2


def test_window_outside_its_daylight_is_refused_not_reported(monkeypatch):
    """Added after the freeze (disclosed in REMEDIATION_RECORD v2): with the frozen offsets (at most 0.875) a positive
    daylight always contains its window, so the containment check is a fail-closed guard. Patched with an offset
    that would carry the window past sunset, the result must be INDETERMINATE, never a reported window."""

    import engine.astrology.trikalam as trikalam_module

    broken = {PYJHORA_TRIKALAM_V1: dict(_OFFSETS[PYJHORA_TRIKALAM_V1])}
    broken[PYJHORA_TRIKALAM_V1][TrikalamElement.RAHU_KALAM] = (0.95,) * 7
    monkeypatch.setattr(trikalam_module, "_OFFSETS", broken)
    day, lat, lon, tz = (2025, 3, 21), 35.6762, 139.6503, "Asia/Tokyo"
    result = trikalam_period(TrikalamElement.RAHU_KALAM, local_jd(day, 12, 0, tz), lat, lon, timezone=tz)
    assert result.status == TrikalamStatus.INDETERMINATE and result.start_julian_day_ut is None


@pytest.mark.parametrize("weekday_day", range(23, 30))  # 2025-03-23 (Sunday) to 2025-03-29 (Saturday)
@pytest.mark.parametrize("element", ELEMENTS)
def test_swapped_pairing_refused_for_every_offset(element, weekday_day):
    """Added after the freeze (disclosed in REMEDIATION_RECORD v2): the F01 shape (a 'sunset' before sunrise) must be
    refused for every weekday offset, including 0.0 and 0.875, where a window check alone could pass."""

    day, lat, lon, tz = (2025, 3, weekday_day), 35.6762, 139.6503, "Asia/Tokyo"
    rise, _ = expected_daylight(day, lat, lon, tz)

    def early_set(start, *args, **kwargs):
        return RiseSetResult(RiseSetStatus.OK, rise - 0.37, "set")

    with patch("engine.astrology.trikalam.sunset", early_set):
        result = trikalam_period(element, local_jd(day, 12, 0, tz), lat, lon, timezone=tz)
    assert result.status == TrikalamStatus.INDETERMINATE and result.start_julian_day_ut is None
