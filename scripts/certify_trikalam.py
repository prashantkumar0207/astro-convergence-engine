"""TRIKALAM_V1 CERTIFICATION RUNNER (ADR-0060: Rahu Kalam, Yamaganda, Gulika,
variant PYJHORA_TRIKALAM_V1).

Regenerates certification/TRIKALAM_V1_certification.json FROM SCRATCH on
every run; the stored JSON is never accepted as proof.

Scope: exactly one variant, `PYJHORA_TRIKALAM_V1` (ADR-0060 Decision).
Implementation of a second variant, and any Muhurta-specific consumption
of these periods, are explicitly NOT authorized and NOT certified here.

Gates, mirroring the panchanga/rise-set A-F template: A frozen-table/
convention integrity; B dense sweep (H1-H11 holdout) against an
independent reference; C all 21 weekday x element combinations pinned,
a genuine ULP battery at the exact sunrise weekday-rollover instant
(perturbation `ULP_EPSILON_DAYS`, not a coarse tolerance check, with its
own negative control proving it can fail), plus circumpolar edge cases;
D non-invasiveness of the reused certified module (`rise_set`, consumed,
never reimplemented); E the independent validator subprocess; F a genuine
external-oracle comparison against live PyJHora.

LOCAL-DAY CONTRACT (ADR-0152 D4; forensic finding F01). The window is now
computed for the query instant's local civil day in an explicit IANA zone:
daylight is the first sunrise at or after local 00:00 (fold=0), before the
next local day starts, paired with the first sunset after it; the weekday is
the local civil weekday rolled back before sunrise (PyJHora vedic_weekday).
Gate B re-derives that pairing independently from the civil date; Gate C
pins the weekday table and the sunrise rollover at ULP scale; Gate F gives
PyJHora the zone's TRUE UTC offset at local noon. The previous Gate F passed
tz=0 to PyJHora, which reproduces the same UT-midnight pairing defect (a
negative daylight at Tokyo and Sydney) and so could not detect it: a
shared-defect oracle, now removed. PyJHora's third return value is a JD of
LOCAL clock time, so Gate F converts PyJHora's local hours with the offset
it was given.

GATE F, HOW IT WORKS AND WHY ITS TOLERANCE IS NOT ZERO. Gate F calls
PyJHora's own `drik.sunrise`/`drik.sunset`/`drik.vaara` live (not the
string-formatting `trikalam()` convenience wrapper, whose default
`utils.to_dms(..., as_string=True)` output is not directly comparable),
applies the SAME frozen offset table this module uses, and compares the
resulting window against this engine's own `trikalam_period` in Julian
Day (UT). This was empirically probed during ADR-0060's implementation
(an isolated, throwaway, unpinned exploration venv, PyJHora 4.8.7 plus
its six undeclared runtime dependencies from `requirements-oracle.lock`'s
own discovery list) across several H1-H11 cases: this engine's `rise_set`
(`ADR-0054`: upper-limb disc, standard -50' refraction) and PyJHora's own
`sunrise`/`sunset` (`swe.BIT_HINDU_RISING`, a DIFFERENT Swiss Ephemeris
rise/set flag with no `.claude/rules/certification.md` VOLATILE-field
precedent for treating it as identical) agree to within roughly 4-8.5
minutes at the holdout's latitudes, not exactly - a small, explainable,
already-known-in-kind convention gap (this is the same class of "declared
convention" difference `ADR-0054` itself exists to make explicit, not
evidence of a transcription error). `GATE_F_TOLERANCE_DAYS` is set at 20
minutes: comfortably wider than the largest observed gap (H5 Reykjavik,
~8.4 minutes) while remaining far tighter than the ~1.5-hour-scale error
an actual offset-table transcription bug would produce (each table entry
differs from its neighbours by 0.125 x day-length, typically 60-100+
minutes) - the tolerance is chosen to catch a real defect, not to make
this gate unconditionally pass.

WHY THIS DOES NOT RECONCILE THE RISE/SET CONVENTION GAP. Reconciling
this engine's rise/set convention with PyJHora's `BIT_HINDU_RISING` flag
is out of this ADR's scope (ADR-0060 authorizes only the trikalam
variant work) and out of `ADR-0054`'s ratified rise/set convention set,
which this entry does not reopen.
"""

import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

sys.path.insert(0, str(ROOT / "scripts"))
import certification_support as support  # noqa: E402

import swisseph as swe  # noqa: E402

from datetime import datetime, timedelta  # noqa: E402
from zoneinfo import ZoneInfo  # noqa: E402

import validate_trikalam_holdout as validator  # noqa: E402
from engine.astrology.trikalam import (  # noqa: E402
    PERIOD_FRACTION,
    PYJHORA_TRIKALAM_V1,
    TrikalamElement,
    TrikalamStatus,
    _OFFSETS,
    trikalam_period,
)
from engine.astronomy.profile import KP_KRISHNAMURTI, PARASHARI_LAHIRI  # noqa: E402
from engine.astronomy.rise_set import RiseSetStatus, sunrise, sunset  # noqa: E402

try:
    from jhora.panchanga import drik as jhora_drik
    import importlib.metadata
    PYJHORA_VERSION = importlib.metadata.version("PyJHora")
except Exception as error:  # pragma: no cover
    print("TRIKALAM CERTIFICATION FAIL: PyJHora oracle unavailable:", error)
    sys.exit(3)

#: (engine profile, PyJHora ayanamsa mode string) - identical convention to
#: `certify_panchanga.py`/`certify_vimshottari.py`.
ORACLE_PROFILES = [
    (PARASHARI_LAHIRI, "LAHIRI"),
    (KP_KRISHNAMURTI, "KP"),
]

#: See module docstring "GATE F" section for the empirical justification.
GATE_F_TOLERANCE_DAYS = 20.0 / (24.0 * 60.0)

_ELEMENTS = (TrikalamElement.RAHU_KALAM, TrikalamElement.YAMAGANDA, TrikalamElement.GULIKA)
_JHORA_OPTION = {
    TrikalamElement.RAHU_KALAM: "raahu kaalam",
    TrikalamElement.GULIKA: "gulikai",
    TrikalamElement.YAMAGANDA: "yamagandam",
}

#: Same real-world holdout `certify_rise_set.py`/`certify_panchanga.py` use, each with its explicit IANA zone
#: (ADR-0152 D4: never inferred), plus summer-time cases on both longitude signs.
HOLDOUT = [
    {"id": case_id, "date": day, "lat": lat, "lon": lon, "tz": zone}
    for case_id, day, lat, lon, zone in validator._HOLDOUT_DATES
]

CIRCUMPOLAR_HOLDOUT = [
    {"id": case_id, "date": day, "lat": lat, "lon": lon, "tz": zone}
    for case_id, day, lat, lon, zone in validator._CIRCUMPOLAR_HOLDOUT
]

#: Gate F additions (ADR-0152 D4): the forensic Tokyo and San Francisco local-noon cases.
ORACLE_EXTRA = [
    {"id": "F1_tokyo_2025", "date": (2025, 3, 21), "lat": 35.6762, "lon": 139.6503, "tz": "Asia/Tokyo"},
    {"id": "F2_san_francisco_2025", "date": (2025, 3, 21), "lat": 37.7749, "lon": -122.4194,
     "tz": "America/Los_Angeles"},
]


def _local_jd(day, hour, minute, zone):
    return validator.jd_of(datetime(*day, hour, minute, tzinfo=ZoneInfo(zone)))


def _period(element, case, profile=PARASHARI_LAHIRI, hour=12, minute=0):
    return trikalam_period(element, _local_jd(case["date"], hour, minute, case["tz"]), case["lat"], case["lon"], 0.0,
                           profile, True, PYJHORA_TRIKALAM_V1, timezone=case["tz"])


def fail(message):
    print("TRIKALAM CERTIFICATION FAIL:", message)
    sys.exit(3)


def gate_a_convention_integrity():
    """The frozen table matches ADR-0060's transcription, exactly."""

    expected = {
        TrikalamElement.RAHU_KALAM: (0.875, 0.125, 0.75, 0.5, 0.625, 0.375, 0.25),
        TrikalamElement.GULIKA: (0.75, 0.625, 0.5, 0.375, 0.25, 0.125, 0.0),
        TrikalamElement.YAMAGANDA: (0.5, 0.375, 0.25, 0.125, 0.0, 0.75, 0.625),
    }
    table = _OFFSETS[PYJHORA_TRIKALAM_V1]
    for element, values in expected.items():
        if table[element] != values:
            fail(f"{element}: frozen offset table diverged from ADR-0060's transcription")
    if PERIOD_FRACTION != 0.125:
        fail("PERIOD_FRACTION changed from the ratified 1/8-day-part rule")

    return {
        "variant": PYJHORA_TRIKALAM_V1,
        "period_fraction": PERIOD_FRACTION,
        "offsets": {e.value: v for e, v in expected.items()},
    }


def gate_b_dense_sweep():
    """Holdout (H1-H11 plus summer-time cases), both certified profiles, all three elements, at local noon and a
    pre-sunrise local hour, engine vs an independent re-derivation of the local-day pairing from the civil date
    (never this module's `_OFFSETS` or its instant-to-date conversion). Every window must be positive and lie in
    its daylight."""

    independent_offsets = {
        TrikalamElement.RAHU_KALAM: (0.875, 0.125, 0.75, 0.5, 0.625, 0.375, 0.25),
        TrikalamElement.GULIKA: (0.75, 0.625, 0.5, 0.375, 0.25, 0.125, 0.0),
        TrikalamElement.YAMAGANDA: (0.5, 0.375, 0.25, 0.125, 0.0, 0.75, 0.625),
    }
    total_comparisons = 0
    mismatches = []
    for profile in (PARASHARI_LAHIRI, KP_KRISHNAMURTI):
        for case in HOLDOUT:
            zone = ZoneInfo(case["tz"])
            start = validator.jd_of(datetime(*case["date"], tzinfo=zone, fold=0))
            rise = sunrise(start, case["lat"], case["lon"], 0.0, profile, True)
            if rise.status != RiseSetStatus.OK:
                fail(f"{case['id']}: holdout sunrise unexpectedly not OK")
            set_ = sunset(rise.julian_day_ut, case["lat"], case["lon"], 0.0, profile, True)
            if set_.status != RiseSetStatus.OK or set_.julian_day_ut <= rise.julian_day_ut:
                fail(f"{case['id']}: holdout daylight unexpectedly not positive")
            daylight = set_.julian_day_ut - rise.julian_day_ut
            civil = datetime(*case["date"]).isoweekday() % 7
            for hour in (12, 3):
                query = _local_jd(case["date"], hour, 0, case["tz"])
                weekday = (civil - 1) % 7 if query < rise.julian_day_ut else civil
                for element in _ELEMENTS:
                    got = trikalam_period(element, query, case["lat"], case["lon"], 0.0, profile, True,
                                          PYJHORA_TRIKALAM_V1, timezone=case["tz"])
                    expected_start = rise.julian_day_ut + daylight * independent_offsets[element][weekday]
                    expected_end = expected_start + PERIOD_FRACTION * daylight
                    total_comparisons += 1
                    if got.status != TrikalamStatus.OK or got.weekday_index != weekday or \
                            abs(got.start_julian_day_ut - expected_start) > 1e-8 or \
                            abs(got.end_julian_day_ut - expected_end) > 1e-8 or \
                            not (rise.julian_day_ut <= got.start_julian_day_ut < got.end_julian_day_ut
                                 <= set_.julian_day_ut):
                        mismatches.append(f"{profile.name}/{case['id']}/{hour:02d}h/{element.value}: mismatch")

    if mismatches:
        fail(f"dense sweep mismatches: {mismatches}")
    return {"cases": len(HOLDOUT), "profiles": 2, "elements": 3, "query_hours": [12, 3],
            "comparisons": total_comparisons, "mismatches": 0, "windows_positive_and_contained": True}


#: ULP-scale epsilon (see engine/tests/test_trikalam.py's matching constant
#: for the derivation) - far above the double-precision floor at this JD
#: magnitude, far below the >=0.125-day-length discontinuity under test.
ULP_EPSILON_DAYS = 1e-9


def gate_c_boundary_ulp_and_circumpolar():
    """All 21 weekday x element combinations pinned against the frozen
    table (a full calendar week at local noon in Delhi); a genuine ULP
    battery at the exact sunrise weekday-rollover instant (perturbation
    ULP_EPSILON_DAYS, asserting the offset selection flips exactly there,
    with a real negative control proving the check can fail); circumpolar
    INDETERMINATE; and a few-ULP end overshoot capped at sunset rather than
    hidden (ADR-0152 D4)."""

    expected_offsets = {
        TrikalamElement.RAHU_KALAM: (0.875, 0.125, 0.75, 0.5, 0.625, 0.375, 0.25),
        TrikalamElement.GULIKA: (0.75, 0.625, 0.5, 0.375, 0.25, 0.125, 0.0),
        TrikalamElement.YAMAGANDA: (0.5, 0.375, 0.25, 0.125, 0.0, 0.75, 0.625),
    }
    delhi = {"lat": 28.6667, "lon": 77.2167, "tz": "Asia/Kolkata"}
    checked = 0
    for day_offset in range(7):
        case = dict(delhi, date=(2025, 3, 2 + day_offset))  # 2025-03-02 is a Sunday
        for element in _ELEMENTS:
            result = _period(element, case)
            if result.status != TrikalamStatus.OK or result.weekday_index != day_offset:
                fail(f"day_offset {day_offset}/{element.value}: weekday arithmetic assumption broke")
            daylight = result.sunset_julian_day_ut - result.sunrise_julian_day_ut
            expected_start = result.sunrise_julian_day_ut + daylight * expected_offsets[element][day_offset]
            if abs(result.start_julian_day_ut - expected_start) > 1e-8:
                fail(f"day_offset {day_offset}/{element.value}: did not pin to the frozen table")
            checked += 1

    for case in CIRCUMPOLAR_HOLDOUT:
        for element in _ELEMENTS:
            result = _period(element, case)
            if result.status != TrikalamStatus.INDETERMINATE:
                fail(f"{case['id']}/{element.value}: expected INDETERMINATE, got {result.status}")
            checked += 1

    # ULP battery at the exact local sunrise of a Saturday (2025-03-08, Delhi).
    rise = sunrise(_local_jd((2025, 3, 8), 0, 0, delhi["tz"]), delhi["lat"], delhi["lon"], 0.0, PARASHARI_LAHIRI,
                   True)
    if rise.status != RiseSetStatus.OK:
        fail("ULP battery: reference sunrise unexpectedly not OK")
    exact_sunrise = rise.julian_day_ut

    def at(instant):
        return trikalam_period(TrikalamElement.RAHU_KALAM, instant, delhi["lat"], delhi["lon"], 0.0, PARASHARI_LAHIRI,
                               True, PYJHORA_TRIKALAM_V1, timezone=delhi["tz"])

    before, at_boundary = at(exact_sunrise - ULP_EPSILON_DAYS), at(exact_sunrise)
    if before.status != TrikalamStatus.OK or at_boundary.status != TrikalamStatus.OK:
        fail("ULP battery: boundary instants unexpectedly not OK")
    if (before.weekday_index, at_boundary.weekday_index) != (5, 6):
        fail(f"ULP battery: weekday did not roll over across {ULP_EPSILON_DAYS} days at the exact sunrise instant")
    if before.sunrise_julian_day_ut != exact_sunrise or at_boundary.sunrise_julian_day_ut != exact_sunrise:
        fail("ULP battery: the two sides of sunrise did not share the local day's daylight")
    if abs(at_boundary.start_julian_day_ut - before.start_julian_day_ut) <= 0.02:
        fail("ULP battery: boundary crossing did not produce the expected discontinuity")
    checked += 2

    # Genuine negative control: break the rollback (always the pre-boundary weekday) and confirm the SAME check
    # would see no rollover.
    import engine.astrology.trikalam as trikalam_module

    real_weekday = trikalam_module._vedic_weekday
    trikalam_module._vedic_weekday = lambda local_day, query, sunrise_jd: before.weekday_index
    try:
        negative_control_caught = at(exact_sunrise).weekday_index == before.weekday_index
    finally:
        trikalam_module._vedic_weekday = real_weekday
    if not negative_control_caught:
        fail("ULP battery negative control: a deliberately broken rollback was NOT reproduced as expected")
    if at(exact_sunrise).weekday_index != at_boundary.weekday_index:
        fail("ULP battery negative control: restored behaviour no longer matches the genuine boundary result")
    checked += 1

    # Few-ULP overshoot of the end past sunset (offset 0.875 + 1/8 = 1): capped at sunset, never INDETERMINATE.
    capped = 0
    for case in HOLDOUT + ORACLE_EXTRA:
        sunday = datetime(2024, 1, 7)  # a Sunday
        for week in range(80):
            day = (sunday.year, sunday.month, sunday.day)
            probe = dict(case, date=day)
            result = _period(TrikalamElement.RAHU_KALAM, probe)
            if result.status != TrikalamStatus.OK or result.weekday_index != 0:
                fail(f"overshoot battery: {case['id']} {day} not an OK Sunday")
            daylight = result.sunset_julian_day_ut - result.sunrise_julian_day_ut
            if result.sunrise_julian_day_ut + daylight * 0.875 + 0.125 * daylight > result.sunset_julian_day_ut:
                if result.end_julian_day_ut != result.sunset_julian_day_ut:
                    fail(f"overshoot battery: {case['id']} {day} end not capped at sunset")
                capped += 1
            sunday += timedelta(days=7)
        if capped >= 3:
            break
    if capped < 3:
        fail(f"overshoot battery found only {capped} rounding overshoots, so the cap is not exercised")

    return {
        "weekday_element_combinations_checked": 21,
        "circumpolar_cases": len(CIRCUMPOLAR_HOLDOUT),
        "ulp_epsilon_days": ULP_EPSILON_DAYS,
        "ulp_boundary_checked": True,
        "ulp_negative_control_verified": True,
        "rounding_overshoots_capped": capped,
        "total_checks": checked,
    }


def gate_d_non_invasiveness():
    """The reused certified layer (rise/set) is consumed, not reimplemented: the daylight a result reports is
    exactly what `rise_set.sunrise`/`sunset` return for the local day; ayanamsa modes unchanged. (ADR-0152 D4:
    trikalam no longer consumes `panchanga.vara`, whose weekday is anchored to UT.)"""

    if PARASHARI_LAHIRI.ayanamsa_mode != swe.SIDM_LAHIRI:
        fail("PARASHARI_LAHIRI.ayanamsa_mode changed")
    if KP_KRISHNAMURTI.ayanamsa_mode != swe.SIDM_KRISHNAMURTI:
        fail("KP_KRISHNAMURTI.ayanamsa_mode changed")
    case = {"id": "D_delhi", "date": (2024, 1, 15), "lat": 28.6667, "lon": 77.2167, "tz": "Asia/Kolkata"}
    result = _period(TrikalamElement.RAHU_KALAM, case)
    import engine.astrology.trikalam as trikalam_module
    start = trikalam_module._local_midnight_jd(datetime(2024, 1, 15).date(), ZoneInfo(case["tz"]))
    rise = sunrise(start, case["lat"], case["lon"], 0.0, PARASHARI_LAHIRI, True)
    set_ = sunset(rise.julian_day_ut, case["lat"], case["lon"], 0.0, PARASHARI_LAHIRI, True)
    if (result.sunrise_julian_day_ut, result.sunset_julian_day_ut) != (rise.julian_day_ut, set_.julian_day_ut):
        fail("trikalam's daylight is not exactly the certified rise_set primitives' answer")
    if result.weekday_index != 1:
        fail("2024-01-15 at local noon must be Somavara (1)")
    return {"ayanamsa_modes_unchanged": True, "rise_set_consumed_not_reimplemented": True}


def gate_e_validator():
    result = subprocess.run(
        [sys.executable, str(ROOT / "validate_trikalam_holdout.py")],
        capture_output=True, text=True)
    if result.returncode != 0 or "TRIKALAM HOLDOUT VALIDATION PASS" not in result.stdout:
        fail(f"independent validator failed: {result.stdout}\n{result.stderr}")
    return {"result": "PASS"}


def _oracle_window(case, element, jhora_mode):
    """PyJHora's own sunrise, sunset and vaara for the case's local date, given the zone's TRUE UTC offset at
    local noon (ADR-0152 D4; never tz=0), with the frozen offset table applied inline. Returns (start, end) JD UT."""

    zone = ZoneInfo(case["tz"])
    tz_hours = datetime(*case["date"], 12, 0, tzinfo=zone).utcoffset().total_seconds() / 3600.0
    jhora_drik.set_ayanamsa_mode(jhora_mode)
    place = jhora_drik.Place("oracle_holdout", case["lat"], case["lon"], tz_hours)
    jd_local_noon = swe.julday(*case["date"], 12.0, swe.GREG_CAL)  # PyJHora reads the calendar date from it
    day_zero_ut = swe.julday(*case["date"], 0.0, swe.GREG_CAL)
    rise_hours = jhora_drik.sunrise(jd_local_noon, place)[0]
    set_hours = jhora_drik.sunset(jd_local_noon, place)[0]
    weekday = jhora_drik.vaara(jd_local_noon, place)
    rise_ut = day_zero_ut + (rise_hours - tz_hours) / 24.0
    set_ut = day_zero_ut + (set_hours - tz_hours) / 24.0
    daylight = set_ut - rise_ut
    start = rise_ut + daylight * _ORACLE_OFFSETS[element][weekday]
    return start, start + PERIOD_FRACTION * daylight, daylight, weekday


#: Retyped for the oracle comparison, never imported from engine.astrology.trikalam.
_ORACLE_OFFSETS = {
    TrikalamElement.RAHU_KALAM: (0.875, 0.125, 0.75, 0.5, 0.625, 0.375, 0.25),
    TrikalamElement.GULIKA: (0.75, 0.625, 0.5, 0.375, 0.25, 0.125, 0.0),
    TrikalamElement.YAMAGANDA: (0.5, 0.375, 0.25, 0.125, 0.0, 0.75, 0.625),
}


def gate_f_external_oracle():
    """Genuine external-oracle comparison: live PyJHora `sunrise`/`sunset`/`vaara` under each case's true UTC
    offset, with the frozen offset table applied inline, against this engine's `trikalam_period` at local noon.
    Covers H3 Sydney and H7 Tokyo, both longitude signs, summer time and the forensic Tokyo/San Francisco cases.
    The oracle's own daylight must be positive (a shared-defect oracle would not be). See the module docstring
    for the tolerance rationale."""

    mismatches = []
    comparisons = 0
    for profile, jhora_mode in ORACLE_PROFILES:
        for case in HOLDOUT + ORACLE_EXTRA:
            for element in _ELEMENTS:
                oracle_start, oracle_end, oracle_daylight, oracle_weekday = _oracle_window(case, element, jhora_mode)
                ours = _period(element, case, profile)
                comparisons += 1
                if oracle_daylight <= 0:
                    mismatches.append(f"{profile.name}/{case['id']}: the oracle's own daylight is not positive")
                elif ours.status != TrikalamStatus.OK or ours.weekday_index != oracle_weekday or \
                        abs(ours.start_julian_day_ut - oracle_start) > GATE_F_TOLERANCE_DAYS or \
                        abs(ours.end_julian_day_ut - oracle_end) > GATE_F_TOLERANCE_DAYS:
                    mismatches.append(
                        f"{profile.name}/{case['id']}/{element.value}: ours {ours.start_julian_day_ut} wd "
                        f"{ours.weekday_index} vs oracle {oracle_start} wd {oracle_weekday} "
                        f"(diff {abs((ours.start_julian_day_ut or 0) - oracle_start) * 1440.0:.2f} min)")

    if mismatches:
        fail(f"oracle mismatches beyond {GATE_F_TOLERANCE_DAYS * 1440.0:.1f}-minute tolerance: {mismatches}")

    # Negative control 1: a broken offset table is caught by the same comparison.
    import engine.astrology.trikalam as trikalam_module
    real_offsets = trikalam_module._OFFSETS
    probe_case = HOLDOUT[0]
    oracle_start, _end, _daylight, _weekday = _oracle_window(probe_case, TrikalamElement.RAHU_KALAM, "LAHIRI")
    broken_offsets = {PYJHORA_TRIKALAM_V1: dict(real_offsets[PYJHORA_TRIKALAM_V1])}
    broken_offsets[PYJHORA_TRIKALAM_V1][TrikalamElement.RAHU_KALAM] = (0.0,) * 7
    trikalam_module._OFFSETS = broken_offsets
    try:
        broken_result = _period(TrikalamElement.RAHU_KALAM, probe_case)
        table_caught = abs(broken_result.start_julian_day_ut - oracle_start) > GATE_F_TOLERANCE_DAYS
    finally:
        trikalam_module._OFFSETS = real_offsets
    if not table_caught:
        fail("negative control: a deliberately broken offset table was NOT caught by the oracle comparison")
    if trikalam_module._OFFSETS is not real_offsets:
        fail("negative control: _OFFSETS was not correctly restored")
    if abs(_period(TrikalamElement.RAHU_KALAM, probe_case).start_julian_day_ut - oracle_start) > GATE_F_TOLERANCE_DAYS:
        fail("negative control: restored table no longer agrees with the oracle")

    # Negative control 2 (F01): the old UT-midnight pairing, emulated here, is caught at H7 Tokyo by this oracle.
    tokyo = next(case for case in HOLDOUT if case["id"] == "H7_tokyo_2033")
    oracle_start, oracle_end, _daylight, _weekday = _oracle_window(tokyo, TrikalamElement.RAHU_KALAM, "LAHIRI")
    noon = _local_jd(tokyo["date"], 12, 0, tokyo["tz"])
    midnight_ut = int(noon - 0.5) + 0.5
    old_rise = sunrise(midnight_ut, tokyo["lat"], tokyo["lon"], 0.0, PARASHARI_LAHIRI, True).julian_day_ut
    old_set = sunset(midnight_ut, tokyo["lat"], tokyo["lon"], 0.0, PARASHARI_LAHIRI, True).julian_day_ut
    old_start = old_rise + (old_set - old_rise) * _ORACLE_OFFSETS[TrikalamElement.RAHU_KALAM][_weekday]
    if abs(old_start - oracle_start) <= GATE_F_TOLERANCE_DAYS:
        fail("negative control: the old UT-midnight pairing at H7 Tokyo was NOT caught by the true-offset oracle")

    return {
        "cases": len(HOLDOUT) + len(ORACLE_EXTRA),
        "profiles": len(ORACLE_PROFILES),
        "elements": [e.value for e in _ELEMENTS],
        "comparisons": comparisons,
        "mismatches": 0,
        "oracle_timezone": "true IANA UTC offset at local noon (never tz=0)",
        "tolerance_minutes": GATE_F_TOLERANCE_DAYS * 1440.0,
        "tolerance_rationale": "empirically observed rise/set convention gap between this "
                                "engine (ADR-0054: upper-limb disc, standard -50' refraction) "
                                "and PyJHora's own sunrise/sunset (swe.BIT_HINDU_RISING) is "
                                "roughly 4-8.5 minutes across the holdout's latitudes; a real "
                                "offset-table transcription bug would produce errors an order "
                                "of magnitude larger (60-100+ minutes)",
        "negative_control_verified": True,
        "ut_midnight_pairing_negative_control_verified": True,
    }


def main():
    tee = support.start_transcript()
    preconditions = support.preflight()
    report = {
        "schema": "trikalam_v1_certification",
        "adr": "ADR-0060",
        "date": str(date.today()),
        "scope": "Exactly one variant, PYJHORA_TRIKALAM_V1: Rahu Kalam, Yamaganda, "
                 "Gulika window computation for the query instant's local civil day in an "
                 "explicit IANA timezone (ADR-0152 D4 local-day contract) and location. "
                 "No Muhurta-specific consumption; no second variant; no inferred timezone.",
        "variant": PYJHORA_TRIKALAM_V1,
        "oracle": {
            "package": "PyJHora", "version": PYJHORA_VERSION,
            "function": "jhora.panchanga.drik.sunrise/sunset/vaara, ayanamsa "
                        "aligned per profile via drik.set_ayanamsa_mode "
                        "(same convention as certify_panchanga.py), Place timezone "
                        "= the case's true UTC offset at local noon (ADR-0152 D4)",
        },
        "gates": {
            "A_convention_integrity": gate_a_convention_integrity(),
            "B_dense_sweep": gate_b_dense_sweep(),
            "C_boundary_ulp_and_circumpolar": gate_c_boundary_ulp_and_circumpolar(),
            "D_non_invasiveness": gate_d_non_invasiveness(),
            "E_independent_validator": gate_e_validator(),
            "F_external_oracle": gate_f_external_oracle(),
        },
        "explicit_non_claims": [
            "a second Rahu Kalam/Yamaganda/Gulika variant (not authorized, ADR-0060 Consequences)",
            "any Muhurta-specific consumption of these periods (not authorized)",
            "reconciliation of this engine's rise/set convention with PyJHora's "
            "BIT_HINDU_RISING flag (out of ADR-0060's scope; see Gate F's tolerance_rationale)",
            "any other varga, dasha, panchanga classification, or certified layer",
        ],
        "environment": {"python": sys.version.split()[0]},
        "preconditions": preconditions,
        "result": "PASS",
    }
    out = support.emit(report, "TRIKALAM_V1_certification.json", "trikalam", tee)
    print("=" * 60)
    print("TRIKALAM_V1 CERTIFICATION")
    print("=" * 60)
    for name in ("A_convention_integrity", "B_dense_sweep", "C_boundary_ulp_and_circumpolar",
                 "D_non_invasiveness", "F_external_oracle"):
        print(f"{name}: {report['gates'][name]}")
    print("E_independent_validator: PASS")
    print("archived          :", out.relative_to(ROOT).as_posix())
    print("RESULT            : PASS")


if __name__ == "__main__":
    main()
