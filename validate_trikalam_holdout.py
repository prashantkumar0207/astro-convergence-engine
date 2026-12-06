"""
Independent validator for engine.astrology.trikalam (ADR-0060, Gate E; local-day contract ADR-0152 D4).

A second, independently-coded reference for `PYJHORA_TRIKALAM_V1`'s
arithmetic: the offset table below is retyped directly from ADR-0060's
transcription, never imported from `engine.astrology.trikalam._OFFSETS`,
so a corruption of the module's own table is not self-confirming. Reuses
(does not re-derive) the already Tier-0-certified `rise_set.sunrise`/
`sunset`. The local-day pairing is re-derived here from the CIVIL DATE the
case names (never from the engine's instant-to-date conversion): local
00:00 (fold=0) in the case's explicit IANA zone, converted to a JD by POSIX
timestamp arithmetic (the engine uses Swiss Ephemeris's calendar
conversion), the first sunrise from there, the first sunset after it, and
the local civil weekday rolled back before sunrise. Every case names its
zone; none is inferred from longitude.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from engine.astronomy.profile import CalculationProfile, DEFAULT_PROFILE  # noqa: E402
from engine.astronomy.rise_set import RiseSetStatus, sunrise, sunset  # noqa: E402

_INDEPENDENT_OFFSETS = {
    "rahu_kalam": (0.875, 0.125, 0.75, 0.5, 0.625, 0.375, 0.25),
    "gulika": (0.75, 0.625, 0.5, 0.375, 0.25, 0.125, 0.0),
    "yamaganda": (0.5, 0.375, 0.25, 0.125, 0.0, 0.75, 0.625),
}
_PERIOD_FRACTION = 0.125

#: Agreement allowed between this reference and the engine, in days (~0.17 ms): the two convert local midnight to
#: a JD by different arithmetic, and the engine caps a few-ULP rounding overshoot of the window end at sunset.
AGREEMENT_DAYS = 2e-9


@dataclass(frozen=True)
class ExactTrikalamResult:
    determinate: bool
    start_julian_day_ut: float | None
    end_julian_day_ut: float | None
    weekday_index: int | None = None
    sunrise_julian_day_ut: float | None = None
    sunset_julian_day_ut: float | None = None


def jd_of(moment: datetime) -> float:
    """JD (UT) of an aware datetime, by POSIX timestamp arithmetic."""

    return 2440587.5 + moment.astimezone(timezone.utc).timestamp() / 86400.0


def local_noon_jd(day: tuple, zone_name: str) -> float:
    return jd_of(datetime(*day, 12, 0, tzinfo=ZoneInfo(zone_name)))


def exact_trikalam(
    element: str,
    day: tuple,
    query_jd: float,
    latitude: float,
    longitude: float,
    zone_name: str,
    elevation_m: float = 0.0,
    profile: CalculationProfile = DEFAULT_PROFILE,
    strict: bool = True,
) -> ExactTrikalamResult:
    """Independently re-derives `PYJHORA_TRIKALAM_V1`'s window for the local civil date `day` in `zone_name`."""

    zone = ZoneInfo(zone_name)
    start = jd_of(datetime(*day, tzinfo=zone, fold=0))
    next_start = jd_of(datetime.combine(date(*day) + timedelta(days=1), datetime.min.time(), tzinfo=zone))
    rise = sunrise(start, latitude, longitude, elevation_m, profile, strict)
    if rise.status != RiseSetStatus.OK or not (start <= rise.julian_day_ut < next_start):
        return ExactTrikalamResult(False, None, None)
    set_ = sunset(rise.julian_day_ut, latitude, longitude, elevation_m, profile, strict)
    if set_.status != RiseSetStatus.OK or set_.julian_day_ut <= rise.julian_day_ut:
        return ExactTrikalamResult(False, None, None)
    weekday = date(*day).isoweekday() % 7
    if query_jd < rise.julian_day_ut:
        weekday = (weekday - 1) % 7
    daylight = set_.julian_day_ut - rise.julian_day_ut
    window_start = rise.julian_day_ut + daylight * _INDEPENDENT_OFFSETS[element][weekday]
    window_end = window_start + _PERIOD_FRACTION * daylight
    return ExactTrikalamResult(True, window_start, window_end, weekday, rise.julian_day_ut, set_.julian_day_ut)


#: (id, local civil date, latitude, longitude, explicit IANA zone). The zones are named, never inferred (ADR-0152 D4).
_HOLDOUT_DATES = [
    ("H1_london_1823", (1823, 4, 17), 51.5074, -0.1278, "Europe/London"),
    ("H2_newyork_1900", (1900, 1, 1), 40.7128, -74.0060, "America/New_York"),
    ("H3_sydney_1946", (1946, 6, 14), -33.8688, 151.2093, "Australia/Sydney"),
    ("H4_delhi_1979", (1979, 11, 11), 28.6667, 77.2167, "Asia/Kolkata"),
    ("H5_reykjavik_1992", (1992, 2, 29), 64.1466, -21.9426, "Atlantic/Reykjavik"),
    ("H6_quito_2010", (2010, 7, 21), -0.1807, -78.4678, "America/Guayaquil"),
    ("H7_tokyo_2033", (2033, 9, 3), 35.6762, 139.6503, "Asia/Tokyo"),
    ("H8_mumbai_2077", (2077, 12, 3), 19.0760, 72.8777, "Asia/Kolkata"),
    ("H9_paris_2350", (2350, 1, 15), 48.8566, 2.3522, "Europe/Paris"),
    ("H10_boundary_moon_a", (2025, 3, 1), 28.6667, 77.2167, "Asia/Kolkata"),
    ("H11_boundary_moon_b", (2025, 3, 2), 28.6667, 77.2167, "Asia/Kolkata"),
    # ADR-0152 D4 additions: both longitude signs in summer time.
    ("D1_newyork_dst_2025", (2025, 7, 4), 40.7128, -74.0060, "America/New_York"),
    ("D2_london_bst_2025", (2025, 7, 4), 51.5074, -0.1278, "Europe/London"),
    ("D3_sydney_dst_2025", (2025, 1, 15), -33.8688, 151.2093, "Australia/Sydney"),
]

_CIRCUMPOLAR_HOLDOUT = [
    ("P1_svalbard_midnight_sun", (2024, 6, 21), 78.2232, 15.6267, "Arctic/Longyearbyen"),
    ("P2_svalbard_polar_night", (2024, 12, 21), 78.2232, 15.6267, "Arctic/Longyearbyen"),
]

_ELEMENTS = ("rahu_kalam", "yamaganda", "gulika")


def _run(fail_fast: bool = True) -> dict:
    from engine.astrology.trikalam import PYJHORA_TRIKALAM_V1, TrikalamElement, trikalam_period
    from engine.astronomy.profile import KP_KRISHNAMURTI, PARASHARI_LAHIRI

    mismatches = []
    comparisons = 0

    for profile in (PARASHARI_LAHIRI, KP_KRISHNAMURTI):
        for holdout_id, day, lat, lon, zone_name in _HOLDOUT_DATES:
            for hour in (12, 3):  # local noon, and a pre-sunrise local hour (weekday rollback)
                query = jd_of(datetime(*day, hour, 0, tzinfo=ZoneInfo(zone_name)))
                for element_name in _ELEMENTS:
                    element = TrikalamElement(element_name)
                    got = trikalam_period(element, query, lat, lon, 0.0, profile, True, PYJHORA_TRIKALAM_V1,
                                          timezone=zone_name)
                    ref = exact_trikalam(element_name, day, query, lat, lon, zone_name, 0.0, profile, True)
                    comparisons += 1
                    where = f"{profile.name}/{holdout_id}/{hour:02d}h/{element_name}"
                    if not ref.determinate:
                        mismatches.append(f"{where}: expected determinate, reference says indeterminate")
                        continue
                    if got.status.value != "ok" or got.weekday_index != ref.weekday_index or \
                            got.local_date != "%04d-%02d-%02d" % day or \
                            abs(got.start_julian_day_ut - ref.start_julian_day_ut) > AGREEMENT_DAYS or \
                            abs(got.end_julian_day_ut - ref.end_julian_day_ut) > AGREEMENT_DAYS:
                        mismatches.append(f"{where}: {got} != {ref}")
                    elif not (ref.sunrise_julian_day_ut <= got.start_julian_day_ut < got.end_julian_day_ut
                              <= ref.sunset_julian_day_ut):
                        mismatches.append(f"{where}: window not positive and inside its daylight")
            if fail_fast and mismatches:
                break

    for holdout_id, day, lat, lon, zone_name in _CIRCUMPOLAR_HOLDOUT:
        query = local_noon_jd(day, zone_name)
        for element_name in _ELEMENTS:
            element = TrikalamElement(element_name)
            got = trikalam_period(element, query, lat, lon, 0.0, PARASHARI_LAHIRI, True, PYJHORA_TRIKALAM_V1,
                                  timezone=zone_name)
            ref = exact_trikalam(element_name, day, query, lat, lon, zone_name, 0.0, PARASHARI_LAHIRI, True)
            comparisons += 1
            if ref.determinate != (got.status.value == "ok"):
                mismatches.append(
                    f"{holdout_id}/{element_name}: circumpolar determinacy mismatch: "
                    f"engine ok={got.status.value == 'ok'}, reference determinate={ref.determinate}"
                )

    return {
        "holdout_cases": len(_HOLDOUT_DATES) * 2 + len(_CIRCUMPOLAR_HOLDOUT),
        "comparisons": comparisons,
        "mismatches": mismatches,
    }


def main() -> int:
    result = _run()
    if result["mismatches"]:
        print("TRIKALAM HOLDOUT VALIDATION FAIL:")
        for m in result["mismatches"]:
            print(" -", m)
        return 3
    print(
        f"TRIKALAM HOLDOUT VALIDATION PASS: {result['holdout_cases']} cases, "
        f"{result['comparisons']} comparisons, 0 mismatches"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
