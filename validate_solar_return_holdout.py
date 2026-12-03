"""Independent SOLAR_RETURN_V1 validator (ADR-0148 SR4, SR5, SR7; V1).

The finder below imports nothing from engine: it counts the Sun's revolutions from the birth in 10-day steps of the
tropical apparent longitude less the true ayanamsa, with no estimate of the return and no search window, then refines.
Same ephemeris files as the engine (that is disclosed); a different construction of the event and of the sidereal
longitude. The second transcription of the Meeus Earth series is here too, read separately from the page images.

    python validate_solar_return_holdout.py               # compare the production module with the references
    python validate_solar_return_holdout.py --references   # JSON of the independent results; the engine is never imported
"""

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import swisseph as swe  # noqa: E402

import solar_return_references as references  # noqa: E402

BOUND_DAYS = 1.5e-6  # ADR-0148 s5, V1

# Meeus, Appendix III, Earth L0 to L5, second reading (enlarged page images): column A, then B, then C.
SECOND_READING = (
    ("175347046 3341656 34894 3497 3418 3136 2676 2343 1324 1273 1199 990 902 857 780 753 505 492 357 317 284 271 243 "
     "206 205 202 156 132 126 115 103 102 102 99 98 86 85 85 80 79 75 74 74 70 62 61 57 56 56 52 52 51 49 41 41 39 37 "
     "37 36 36 33 30 30 25",
     "0 4.6692568 4.62610 2.7441 2.8289 3.6277 4.4181 6.1352 0.7425 2.0371 1.1096 5.233 2.045 3.508 1.179 2.533 4.583 "
     "4.205 2.920 5.849 1.899 0.315 0.345 4.806 1.869 2.458 0.833 3.411 1.083 0.645 0.636 0.976 4.267 6.21 0.68 5.98 "
     "1.30 3.67 1.81 3.04 1.76 3.50 4.68 0.83 3.98 1.82 2.78 4.39 3.47 0.19 1.33 0.28 0.49 5.37 2.40 6.17 6.04 2.57 "
     "1.71 1.78 0.59 0.44 2.74 3.16",
     "0 6283.0758500 12566.15170 5753.3849 3.5231 77713.7715 7860.4194 3930.2097 11506.7698 529.6910 1577.3435 5884.927 "
     "26.298 398.149 5223.694 5507.553 18849.228 775.523 0.067 11790.629 796.298 10977.079 5486.778 2544.314 5573.143 "
     "6069.777 213.299 2942.463 20.775 0.980 4694.003 15720.839 7.114 2146.17 155.42 161000.69 6275.96 71430.70 17260.15 "
     "12036.46 5088.63 3154.69 801.82 9437.76 8827.39 7084.90 6286.60 14143.50 6279.55 12139.55 1748.02 5856.48 1194.45 "
     "8429.24 19651.05 10447.39 10213.29 1059.38 2352.87 6812.77 17789.85 83996.85 1349.87 4690.48"),
    ("628331966747 206059 4303 425 119 109 93 72 68 67 59 56 45 36 29 21 19 19 17 16 16 15 12 12 12 12 11 10 10 9 9 8 6 6",
     "0 2.678235 2.6351 1.590 5.796 2.966 2.59 1.14 1.87 4.41 2.89 2.17 0.40 0.47 2.65 5.34 1.85 4.97 2.99 0.03 1.43 "
     "1.21 2.83 3.26 5.27 2.08 0.77 1.30 4.24 2.70 5.64 5.30 2.65 4.67",
     "0 6283.075850 12566.1517 3.523 26.298 1577.344 18849.23 529.69 398.15 5507.55 5223.69 155.42 796.30 775.52 7.11 "
     "0.98 5486.78 213.30 6275.96 2544.31 2146.17 10977.08 1748.02 5088.63 1194.45 4694.00 553.57 6286.60 1349.87 242.73 "
     "951.72 2352.87 9437.76 4690.48"),
    ("52919 8720 309 27 16 16 10 9 7 5 4 4 3 3 3 3 3 3 2 2",
     "0 1.0721 0.867 0.05 5.19 3.68 0.76 2.06 0.83 4.66 1.03 3.44 5.14 6.05 1.19 6.12 0.31 2.28 4.38 3.75",
     "0 6283.0758 12566.152 3.52 26.30 155.42 18849.23 77713.77 775.52 1577.34 7.11 5573.14 796.30 5507.55 242.73 529.69 "
     "398.15 553.57 5223.69 0.98"),
    ("289 35 17 3 1 1 1", "5.844 0 5.49 5.20 4.72 5.30 5.97", "6283.076 0 12566.15 155.42 3.52 18849.23 242.73"),
    ("114 8 1", "3.142 4.13 3.84", "0 6283.08 12566.15"),
    ("1", "3.14", "0"),
)
SECOND_SERIES = tuple(
    tuple(zip(*(tuple(float(word) for word in column.split()) for column in columns))) for columns in SECOND_READING)


def wrap(delta):
    return (delta + 180.0) % 360.0 - 180.0


def sidereal(jd_ut, body_flags=0):
    """Apparent longitude on the true equinox less the true ayanamsa, degrees. FLG_SIDEREAL is never used."""

    swe.set_sid_mode(swe.SIDM_LAHIRI)
    values, flags = swe.calc_ut(jd_ut, swe.SUN, swe.FLG_SWIEPH | body_flags)
    if flags & swe.FLG_MOSEPH:
        raise RuntimeError("ephemeris fallback")
    return (values[0] - swe.get_ayanamsa_ex_ut(jd_ut, swe.FLG_SWIEPH)[1]) % 360.0


def independent_return(birth, years, sun=sidereal, near=None):
    """The instant at which the Sun has advanced exactly 360 x years degrees since ``birth``."""

    natal = sun(birth)
    if near is None:
        at, longitude, advance, goal = birth, natal, 0.0, 360.0 * years
        while True:
            longitude_next = sun(at + 10.0)
            step = wrap(longitude_next - longitude)
            if advance + step >= goal:
                break
            at, longitude, advance = at + 10.0, longitude_next, advance + step
        revolutions_short = goal - advance
    else:
        at, longitude = near - 5.0, sun(near - 5.0)
        revolutions_short = -wrap(longitude - natal)
    low, high = at, at + 10.0
    while high - low > 5e-10:
        middle = 0.5 * (low + high)
        if wrap(sun(middle) - longitude) < revolutions_short:
            low = middle
        else:
            high = middle
        if middle in (low, high) and 0.5 * (low + high) in (low, high):
            break
    return 0.5 * (low + high)


def cases():
    """(birth, years, half-width seconds): the frozen holdout, with a seeded half-width each."""

    return [(birth, years, 43200.0 * references.holdout_fraction("half-width", index))
            for index, (birth, years) in enumerate(references.holdout_cases())]


def independent_results():
    results = []
    for birth, years, half in cases():
        central = independent_return(birth, years)
        lower, upper = birth - half / 86400.0, birth + half / 86400.0
        results.append({"birth": birth, "years": years, "half_width_seconds": half, "return": central,
                        "lower": independent_return(lower, years, near=central + lower - birth),
                        "upper": independent_return(upper, years, near=central + upper - birth)})
    return results


def main():
    swe.set_ephe_path(str(ROOT))
    identical = (references.transcription_sha256() == references.transcription_sha256(SECOND_SERIES)
                 and references.EARTH_L == SECOND_SERIES)
    results = independent_results()
    if "--references" in sys.argv[1:]:
        print(json.dumps({"engine_imported": any(name.split(".")[0] == "engine" for name in sys.modules),
                          "transcriptions_identical": identical,
                          "second_transcription_sha256": hashlib.sha256(repr(SECOND_SERIES).encode()).hexdigest(),
                          "results": results}))
        return 0

    from engine.astronomy.astronomy_snapshot import astronomy_snapshot  # SUBJECT
    from engine.transits.solar_return import solar_return  # SUBJECT

    failures, worst = [], 0.0
    if not identical:
        failures.append("the two Meeus transcriptions differ")
    for item in results:
        found = solar_return(astronomy_snapshot(item["birth"], 0.0, 0.0), 0.0, 0.0, item["years"],
                             item["half_width_seconds"], "reported")
        gap = abs(found.julian_day - item["return"])
        worst = max(worst, gap)
        if gap > BOUND_DAYS:
            failures.append((item["birth"], item["years"], gap))
        if not (found.return_interval[0] <= item["lower"] and item["upper"] <= found.return_interval[1]):
            failures.append((item["birth"], item["years"], "interval"))
    print("=" * 60)
    print("INDEPENDENT SOLAR RETURN VALIDATION")
    print("=" * 60)
    print(f"Returns cross-checked : {len(results)}")
    print(f"Worst gap / bound     : {worst / BOUND_DAYS:.4f} of {BOUND_DAYS} days")
    print(f"Transcriptions equal  : {identical}")
    if failures:
        print(f"FAILURES: {len(failures)}; first: {failures[:4]}")
        print("RESULT: FAIL")
        return 1
    print()
    print("RESULT: ALL INDEPENDENT SOLAR RETURN CASES PASSED")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    sys.exit(main())
