"""Tests for engine.astrology.trikalam (ADR-0060, PYJHORA_TRIKALAM_V1; local-day contract ADR-0152 D4).

The local-day contract itself is frozen in test_trikalam_local_day.py. These tests keep ADR-0060's table pinning,
the independent-validator sweep, the 21 weekday x element combinations, the circumpolar refusal and the ULP
battery at the sunrise weekday rollover, each now under an explicit IANA timezone.
"""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from engine.astrology import trikalam as trikalam_module
from engine.astrology.trikalam import (
    PERIOD_FRACTION,
    PYJHORA_TRIKALAM_V1,
    TrikalamElement,
    TrikalamStatus,
    trikalam_period,
)
from engine.astronomy.profile import KP_KRISHNAMURTI, PARASHARI_LAHIRI
from engine.astronomy.rise_set import RiseSetStatus, sunrise, sunset

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import validate_trikalam_holdout as validator  # noqa: E402

_HOLDOUT = validator._HOLDOUT_DATES
_CIRCUMPOLAR = validator._CIRCUMPOLAR_HOLDOUT
_PROFILES = (PARASHARI_LAHIRI, KP_KRISHNAMURTI)
_ELEMENTS = (TrikalamElement.RAHU_KALAM, TrikalamElement.YAMAGANDA, TrikalamElement.GULIKA)
DELHI = (28.6667, 77.2167, "Asia/Kolkata")

#: Transcribed independently a THIRD time here, directly from ADR-0060's
#: quoted PyJHora source, to pin the frozen table against silent drift -
#: this is the "collected pinning test" Q8_CLOSURE_MATRIX.md s4 requires.
_EXPECTED_OFFSETS = {
    TrikalamElement.RAHU_KALAM: (0.875, 0.125, 0.75, 0.5, 0.625, 0.375, 0.25),
    TrikalamElement.GULIKA: (0.75, 0.625, 0.5, 0.375, 0.25, 0.125, 0.0),
    TrikalamElement.YAMAGANDA: (0.5, 0.375, 0.25, 0.125, 0.0, 0.75, 0.625),
}


def local_jd(day, hour, minute, zone_name):
    return validator.jd_of(datetime(*day, hour, minute, tzinfo=ZoneInfo(zone_name)))


def test_frozen_offset_table_matches_adr_0060_transcription():
    table = trikalam_module._OFFSETS[PYJHORA_TRIKALAM_V1]
    for element, expected in _EXPECTED_OFFSETS.items():
        assert table[element] == expected, element


def test_period_fraction_is_one_eighth():
    assert PERIOD_FRACTION == 0.125


@pytest.mark.parametrize("profile", _PROFILES, ids=lambda p: p.name)
def test_dense_sweep_matches_independent_validator(profile):
    for holdout_id, day, lat, lon, zone_name in _HOLDOUT:
        query = validator.local_noon_jd(day, zone_name)
        for element in _ELEMENTS:
            result = trikalam_period(element, query, lat, lon, 0.0, profile, True, PYJHORA_TRIKALAM_V1,
                                     timezone=zone_name)
            ref = validator.exact_trikalam(element.value, day, query, lat, lon, zone_name, 0.0, profile, True)
            assert result.status == TrikalamStatus.OK and ref.determinate, (holdout_id, element)
            assert result.weekday_index == ref.weekday_index
            assert abs(result.start_julian_day_ut - ref.start_julian_day_ut) <= validator.AGREEMENT_DAYS
            assert abs(result.end_julian_day_ut - ref.end_julian_day_ut) <= validator.AGREEMENT_DAYS


@pytest.mark.parametrize("holdout_id,day,lat,lon,zone_name", _HOLDOUT, ids=[h[0] for h in _HOLDOUT])
def test_period_is_one_eighth_of_a_positive_local_daylight(holdout_id, day, lat, lon, zone_name):
    for element in _ELEMENTS:
        result = trikalam_period(element, validator.local_noon_jd(day, zone_name), lat, lon, 0.0, PARASHARI_LAHIRI,
                                 True, PYJHORA_TRIKALAM_V1, timezone=zone_name)
        assert result.status == TrikalamStatus.OK
        daylight = result.sunset_julian_day_ut - result.sunrise_julian_day_ut
        assert daylight > 0
        assert result.end_julian_day_ut - result.start_julian_day_ut == pytest.approx(PERIOD_FRACTION * daylight,
                                                                                    abs=1e-8)
        assert result.sunrise_julian_day_ut <= result.start_julian_day_ut < result.end_julian_day_ut \
            <= result.sunset_julian_day_ut


def test_all_21_weekday_element_combinations_pin_to_the_frozen_table():
    """A calendar week from a known Sunday (2025-03-02), queried at local noon in Delhi: every weekday for every
    element, checking the offset actually used against the independently retyped table."""

    lat, lon, zone_name = DELHI
    for day_offset in range(7):
        day = (2025, 3, 2 + day_offset)
        result_by_element = {}
        for element in _ELEMENTS:
            result = trikalam_period(element, local_jd(day, 12, 0, zone_name), lat, lon, 0.0, PARASHARI_LAHIRI, True,
                                     PYJHORA_TRIKALAM_V1, timezone=zone_name)
            assert result.status == TrikalamStatus.OK and result.weekday_index == day_offset
            daylight = result.sunset_julian_day_ut - result.sunrise_julian_day_ut
            expected = result.sunrise_julian_day_ut + daylight * _EXPECTED_OFFSETS[element][day_offset]
            assert result.start_julian_day_ut == pytest.approx(expected, abs=1e-9)
            result_by_element[element] = result
        assert len({r.sunrise_julian_day_ut for r in result_by_element.values()}) == 1


@pytest.mark.parametrize("holdout_id,day,lat,lon,zone_name", _CIRCUMPOLAR, ids=[h[0] for h in _CIRCUMPOLAR])
def test_circumpolar_is_indeterminate(holdout_id, day, lat, lon, zone_name):
    for element in _ELEMENTS:
        result = trikalam_period(element, validator.local_noon_jd(day, zone_name), lat, lon, 0.0, PARASHARI_LAHIRI,
                                 True, PYJHORA_TRIKALAM_V1, timezone=zone_name)
        assert result.status == TrikalamStatus.INDETERMINATE
        assert result.start_julian_day_ut is None
        assert result.end_julian_day_ut is None
        assert result.weekday_index is None


def test_unknown_variant_raises():
    with pytest.raises(ValueError):
        trikalam_period(TrikalamElement.RAHU_KALAM, local_jd((2025, 3, 2), 12, 0, "Asia/Kolkata"), 28.6667, 77.2167,
                        variant="NOT_A_REAL_VARIANT", timezone="Asia/Kolkata")


def _delhi_sunrise(day=(2025, 3, 2)):
    lat, lon, zone_name = DELHI
    rise = sunrise(local_jd(day, 0, 0, zone_name), lat, lon, 0.0, PARASHARI_LAHIRI, True)
    assert rise.status == RiseSetStatus.OK
    return rise.julian_day_ut


def test_pre_sunrise_instant_mirrors_pyjhora_mixed_behaviour():
    """An instant an hour before a local day's sunrise uses that SAME local day's daylight for the window, and the
    PREVIOUS day's weekday (PyJHora vedic_weekday) to select the offset."""

    lat, lon, zone_name = DELHI
    day_rise = _delhi_sunrise()
    before_sunrise = day_rise - 1.0 / 24.0
    result = trikalam_period(TrikalamElement.RAHU_KALAM, before_sunrise, lat, lon, 0.0, PARASHARI_LAHIRI, True,
                             PYJHORA_TRIKALAM_V1, timezone=zone_name)
    assert result.status == TrikalamStatus.OK and result.local_date == "2025-03-02"
    assert result.weekday_index == 6, "expected Saturday (rolled back from Sunday)"
    assert result.sunrise_julian_day_ut == day_rise
    day_set = sunset(day_rise, lat, lon, 0.0, PARASHARI_LAHIRI, True)
    daylight = day_set.julian_day_ut - day_rise
    expected_start = day_rise + daylight * _EXPECTED_OFFSETS[TrikalamElement.RAHU_KALAM][6]
    assert result.start_julian_day_ut == pytest.approx(expected_start, abs=1e-9)


#: ULP-scale epsilon for the boundary battery below - roughly 86 microseconds
#: in JD-day units, comfortably above this magnitude's double-precision
#: floor (~2.5e-10 days near JD 2,460,000) so the test is not flaky, but far
#: smaller than any real-world tolerance (the discontinuity under test is a
#: weekday-offset jump of at least 0.125 x day-length, typically 60+ minutes).
_ULP_EPSILON_DAYS = 1e-9


def test_ulp_boundary_at_the_exact_sunrise_weekday_rollover():
    lat, lon, zone_name = DELHI
    exact_sunrise = _delhi_sunrise()
    before = trikalam_period(TrikalamElement.RAHU_KALAM, exact_sunrise - _ULP_EPSILON_DAYS, lat, lon, 0.0,
                             PARASHARI_LAHIRI, True, PYJHORA_TRIKALAM_V1, timezone=zone_name)
    at_boundary = trikalam_period(TrikalamElement.RAHU_KALAM, exact_sunrise, lat, lon, 0.0, PARASHARI_LAHIRI, True,
                                  PYJHORA_TRIKALAM_V1, timezone=zone_name)
    assert before.status == TrikalamStatus.OK and at_boundary.status == TrikalamStatus.OK
    assert before.weekday_index == 6, "1 ULP before sunrise must still be the rolled-back weekday (Saturday)"
    assert at_boundary.weekday_index == 0, "at/after sunrise must already be the new weekday (Sunday)"
    assert before.sunrise_julian_day_ut == at_boundary.sunrise_julian_day_ut == exact_sunrise
    assert abs(at_boundary.start_julian_day_ut - before.start_julian_day_ut) > 0.02


def test_negative_control_ulp_boundary_battery_actually_fails_on_a_broken_rollback(monkeypatch):
    lat, lon, zone_name = DELHI
    exact_sunrise = _delhi_sunrise()
    monkeypatch.setattr(trikalam_module, "_vedic_weekday", lambda local_day, query, rise: 6)
    broken_at = trikalam_period(TrikalamElement.RAHU_KALAM, exact_sunrise, lat, lon, 0.0, PARASHARI_LAHIRI, True,
                                PYJHORA_TRIKALAM_V1, timezone=zone_name)
    assert broken_at.weekday_index != 0, "negative control: broken rollback was NOT caught by the ULP boundary check"
    monkeypatch.undo()
    restored_at = trikalam_period(TrikalamElement.RAHU_KALAM, exact_sunrise, lat, lon, 0.0, PARASHARI_LAHIRI, True,
                                  PYJHORA_TRIKALAM_V1, timezone=zone_name)
    assert restored_at.weekday_index == 0


def test_negative_control_broken_offset_table_is_caught_by_independent_reference(monkeypatch):
    lat, lon, zone_name = DELHI
    day = (2025, 3, 2)
    query = validator.local_noon_jd(day, zone_name)
    broken_table = {
        PYJHORA_TRIKALAM_V1: {
            TrikalamElement.RAHU_KALAM: (0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0),  # wrong on purpose
            TrikalamElement.GULIKA: trikalam_module._OFFSETS[PYJHORA_TRIKALAM_V1][TrikalamElement.GULIKA],
            TrikalamElement.YAMAGANDA: trikalam_module._OFFSETS[PYJHORA_TRIKALAM_V1][TrikalamElement.YAMAGANDA],
        }
    }
    monkeypatch.setattr(trikalam_module, "_OFFSETS", broken_table)
    broken = trikalam_period(TrikalamElement.RAHU_KALAM, query, lat, lon, 0.0, PARASHARI_LAHIRI, True,
                             PYJHORA_TRIKALAM_V1, timezone=zone_name)
    ref = validator.exact_trikalam("rahu_kalam", day, query, lat, lon, zone_name, 0.0, PARASHARI_LAHIRI, True)
    assert abs(broken.start_julian_day_ut - ref.start_julian_day_ut) > validator.AGREEMENT_DAYS
    monkeypatch.undo()
    restored = trikalam_period(TrikalamElement.RAHU_KALAM, query, lat, lon, 0.0, PARASHARI_LAHIRI, True,
                               PYJHORA_TRIKALAM_V1, timezone=zone_name)
    assert abs(restored.start_julian_day_ut - ref.start_julian_day_ut) <= validator.AGREEMENT_DAYS


def test_validator_passes():
    assert validator._run()["mismatches"] == []
