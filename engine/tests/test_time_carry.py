"""
Tier-0 fractional-second carry (forensic finding F05; owner-ratified lock amendment ADR-0152 D1; frozen before code).

Contract: microsecond = round((second mod 1) * 1e6) as before. Below 1e6 the conversion is exactly the previous
construction. At 1e6 the civil instant of the whole second (with fold) is resolved first, then one second of
elapsed time is added in UTC. Nothing in [0, 60) is refused for being near 60; no leap seconds.
"""

import random
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from engine.calculations.calculations import calculate
from engine.core.validation import ValidationError, validate_birth_data
from engine.models.birth_data import BirthData
from engine.services.time_service import local_datetime, utc_datetime


def old_local(data):
    """Verbatim copy of the pre-amendment construction (dea7ea5)."""

    return datetime(year=data.year, month=data.month, day=data.day, hour=data.hour, minute=data.minute,
                    second=int(data.second), microsecond=int(round((data.second % 1) * 1_000_000)),
                    tzinfo=ZoneInfo(data.timezone), fold=data.fold)


def birth(y, mo, d, h, mi, s, tz="UTC", fold=0, lat=22.5726, lon=88.3639):
    return BirthData(y, mo, d, h, mi, s, lat, lon, tz, fold=fold)


def utc_iso(data):
    return utc_datetime(data).isoformat()


def test_reproduction_case_converts_and_calculates():
    data = birth(2013, 3, 6, 12, 57, 22.9999999, "Asia/Kolkata")
    validate_birth_data(data)
    assert utc_iso(data) == "2013-03-06T07:27:23+00:00"
    assert calculate(data).snapshot is not None


def test_existing_successful_conversions_are_bit_identical():
    rng = random.Random(20261205)
    zones = ("UTC", "Asia/Kolkata", "America/New_York", "Europe/London", "Australia/Sydney", "Asia/Tokyo")
    compared = 0
    for _ in range(200_000):
        second = rng.choice([rng.uniform(0, 60), rng.randrange(60) + rng.choice(
            [0.0, 0.5, 0.999999, 0.9999994, 0.123456789, 0.25])])
        if second >= 60:
            continue
        data = birth(rng.randrange(1900, 2100), rng.randrange(1, 13), rng.randrange(1, 29), rng.randrange(24),
                     rng.randrange(60), second, rng.choice(zones), rng.randrange(2))
        try:
            reference = old_local(data)
        except ValueError:
            continue
        got = local_datetime(data)
        assert (got, got.fold, got.tzinfo, got.utcoffset()) == (reference, reference.fold, reference.tzinfo,
                                                               reference.utcoffset())
        assert utc_datetime(data) == reference.astimezone(timezone.utc)
        compared += 1
    assert compared > 150_000


@pytest.mark.parametrize("args, expected_utc", [
    ((2025, 3, 9, 1, 30, 22.9999999, "America/New_York", 0), "2025-03-09T06:30:23+00:00"),
    ((2025, 6, 1, 10, 14, 59.9999999, "UTC", 0), "2025-06-01T10:15:00+00:00"),
    ((2025, 6, 1, 10, 59, 59.9999999, "UTC", 0), "2025-06-01T11:00:00+00:00"),
    ((2025, 12, 31, 23, 59, 59.9999999, "UTC", 0), "2026-01-01T00:00:00+00:00"),
    ((2025, 12, 31, 23, 59, 59.9999999, "Asia/Kolkata", 0), "2025-12-31T18:30:00+00:00"),
    # second before the spring-forward gap: 01:59:59 EST = 06:59:59Z, +1 s = 07:00:00Z = 03:00 EDT
    ((2025, 3, 9, 1, 59, 59.9999999, "America/New_York", 0), "2025-03-09T07:00:00+00:00"),
    # fall-back hour, first occurrence (EDT, fold 0): 05:59:59Z + 1 s
    ((2025, 11, 2, 1, 59, 59.9999999, "America/New_York", 0), "2025-11-02T06:00:00+00:00"),
    # fall-back hour, second occurrence (EST, fold 1): 06:59:59Z + 1 s
    ((2025, 11, 2, 1, 59, 59.9999999, "America/New_York", 1), "2025-11-02T07:00:00+00:00"),
])
def test_carry_across_second_minute_date_and_dst_edges(args, expected_utc):
    data = birth(*args)
    validate_birth_data(data)
    assert utc_iso(data) == expected_utc
    # Post-freeze correction (disclosed in REMEDIATION_RECORD v2): compare instants explicitly. PEP 495 makes any
    # inter-zone `==` involving a repeated (fold) local time False even for identical instants, so the frozen
    # `local == utc` comparison could never pass for the fall-back rows. Expected values are unchanged.
    local = local_datetime(data)
    assert local.tzinfo == ZoneInfo(args[6])
    assert local.astimezone(timezone.utc) == datetime.fromisoformat(expected_utc)
    assert local.timestamp() == datetime.fromisoformat(expected_utc).timestamp()


@pytest.mark.parametrize("fold, wall, offset_hours, wall_fold", [
    (0, (1, 0, 0), -5, 1),  # 01:59:59 EDT + 1 s = 01:00:00 EST (the repeated hour's second occurrence)
    (1, (2, 0, 0), -5, 0),  # 01:59:59 EST + 1 s = 02:00:00 EST
])
def test_fall_back_carry_wall_time_offset_and_fold(fold, wall, offset_hours, wall_fold):
    local = local_datetime(birth(2025, 11, 2, 1, 59, 59.9999999, "America/New_York", fold))
    assert (local.hour, local.minute, local.second, local.microsecond) == wall + (0,)
    assert local.utcoffset().total_seconds() == offset_hours * 3600 and local.fold == wall_fold


def test_spring_forward_carry_local_wall_time_is_after_the_gap():
    local = local_datetime(birth(2025, 3, 9, 1, 59, 59.9999999, "America/New_York"))
    assert (local.hour, local.minute, local.second, local.microsecond) == (3, 0, 0, 0)
    assert local.utcoffset().total_seconds() == -4 * 3600


EDGE_SECONDS = (0.0, 0.4999995, 0.9999994, 0.9999995, 59.9999994, 59.9999995, 59.9999999)
EDGE_TIMES = [
    (2024, 2, 29, 23, 59, "UTC", 0), (2025, 12, 31, 23, 59, "Asia/Kolkata", 0), (2025, 6, 30, 12, 0, "UTC", 0),
    (2025, 3, 9, 1, 59, "America/New_York", 0), (2025, 3, 9, 2, 30, "America/New_York", 0),
    (2025, 3, 9, 3, 0, "America/New_York", 0), (2025, 11, 2, 1, 59, "America/New_York", 0),
    (2025, 11, 2, 1, 59, "America/New_York", 1), (2025, 11, 2, 0, 59, "America/New_York", 1),
    (1890, 5, 5, 23, 59, "Europe/Amsterdam", 0), (1823, 4, 17, 3, 21, "Europe/London", 0),
]


@pytest.mark.parametrize("when", EDGE_TIMES)
@pytest.mark.parametrize("second", EDGE_SECONDS)
def test_validation_and_conversion_agree(when, second):
    y, mo, d, h, mi, tz, fold = when
    data = birth(y, mo, d, h, mi, second, tz, fold)
    try:
        validate_birth_data(data)
    except ValidationError as error:
        assert "Nonexistent local time" in str(error)
        assert (y, mo, d, h) == (2025, 3, 9, 2)
        return
    whole = datetime(y, mo, d, h, mi, int(second), tzinfo=ZoneInfo(tz), fold=fold).astimezone(timezone.utc)
    instant = utc_datetime(data)
    assert whole <= instant <= whole + timedelta(seconds=1)
    assert local_datetime(data).second < 60


def test_no_leap_second():
    with pytest.raises(ValidationError):
        validate_birth_data(birth(2016, 12, 31, 23, 59, 60.0))
    local = local_datetime(birth(2016, 12, 31, 23, 59, 59.9999999))
    assert (local.year, local.month, local.day, local.second) == (2017, 1, 1, 0)
