"""External numeric references for SOLAR_RETURN_V1 (ADR-0148 s4). Verification only: no production module may import this.

Minimal numeric transcription of two owner-held witnesses (ADR-0148 O3):
  E1  Indian Astronomical Ephemeris 2027, SHA-256 in IAE_SHA256. DE405/LE405; a separate publication, not a separate
      theory from ACE's ephemeris.
  E2  J. Meeus, Astronomical Algorithms, 2nd ed. 1998, SHA-256 in MEEUS_SHA256. VSOP87, abridged; error not exceeding
      1 arcsecond, -2000 to +6000 (p. 166).
Standard library only; imports nothing from the engine and nothing from Swiss Ephemeris. The second, separate
transcription of the Meeus series is in validate_solar_return_holdout.py.
"""

import hashlib
import math

IAE_SHA256 = "8a95f5e08c6fb88b5a33b4c74b66a3f01b877b2c24e8ef5142bbca2ec3bad9f9"
MEEUS_SHA256 = "eca5506c1384dbcee5409dfe04a33cecc6df55f688af41862baf51b9305bd436"

#: ADR-0148 s6: the commit that introduced the frozen design. Every synthetic case is drawn from it.
HOLDOUT_SEED = "95cb54bed86f7fc84e37bf55d369314a9d197d3e"

# Meeus, Appendix III, Earth, L0 to L5 (printed pp. 418 to 420): A (1e-8 radian), B, C (radians, per Julian millennium).
_EARTH_L = (
"""175347046 0 0
3341656 4.6692568 6283.0758500
34894 4.62610 12566.15170
3497 2.7441 5753.3849
3418 2.8289 3.5231
3136 3.6277 77713.7715
2676 4.4181 7860.4194
2343 6.1352 3930.2097
1324 0.7425 11506.7698
1273 2.0371 529.6910
1199 1.1096 1577.3435
990 5.233 5884.927
902 2.045 26.298
857 3.508 398.149
780 1.179 5223.694
753 2.533 5507.553
505 4.583 18849.228
492 4.205 775.523
357 2.920 0.067
317 5.849 11790.629
284 1.899 796.298
271 0.315 10977.079
243 0.345 5486.778
206 4.806 2544.314
205 1.869 5573.143
202 2.458 6069.777
156 0.833 213.299
132 3.411 2942.463
126 1.083 20.775
115 0.645 0.980
103 0.636 4694.003
102 0.976 15720.839
102 4.267 7.114
99 6.21 2146.17
98 0.68 155.42
86 5.98 161000.69
85 1.30 6275.96
85 3.67 71430.70
80 1.81 17260.15
79 3.04 12036.46
75 1.76 5088.63
74 3.50 3154.69
74 4.68 801.82
70 0.83 9437.76
62 3.98 8827.39
61 1.82 7084.90
57 2.78 6286.60
56 4.39 14143.50
56 3.47 6279.55
52 0.19 12139.55
52 1.33 1748.02
51 0.28 5856.48
49 0.49 1194.45
41 5.37 8429.24
41 2.40 19651.05
39 6.17 10447.39
37 6.04 10213.29
37 2.57 1059.38
36 1.71 2352.87
36 1.78 6812.77
33 0.59 17789.85
30 0.44 83996.85
30 2.74 1349.87
25 3.16 4690.48""",
"""628331966747 0 0
206059 2.678235 6283.075850
4303 2.6351 12566.1517
425 1.590 3.523
119 5.796 26.298
109 2.966 1577.344
93 2.59 18849.23
72 1.14 529.69
68 1.87 398.15
67 4.41 5507.55
59 2.89 5223.69
56 2.17 155.42
45 0.40 796.30
36 0.47 775.52
29 2.65 7.11
21 5.34 0.98
19 1.85 5486.78
19 4.97 213.30
17 2.99 6275.96
16 0.03 2544.31
16 1.43 2146.17
15 1.21 10977.08
12 2.83 1748.02
12 3.26 5088.63
12 5.27 1194.45
12 2.08 4694.00
11 0.77 553.57
10 1.30 6286.60
10 4.24 1349.87
9 2.70 242.73
9 5.64 951.72
8 5.30 2352.87
6 2.65 9437.76
6 4.67 4690.48""",
"""52919 0 0
8720 1.0721 6283.0758
309 0.867 12566.152
27 0.05 3.52
16 5.19 26.30
16 3.68 155.42
10 0.76 18849.23
9 2.06 77713.77
7 0.83 775.52
5 4.66 1577.34
4 1.03 7.11
4 3.44 5573.14
3 5.14 796.30
3 6.05 5507.55
3 1.19 242.73
3 6.12 529.69
3 0.31 398.15
3 2.28 553.57
2 4.38 5223.69
2 3.75 0.98""",
"""289 5.844 6283.076
35 0 0
17 5.49 12566.15
3 5.20 155.42
1 4.72 3.52
1 5.30 18849.23
1 5.97 242.73""",
"""114 3.142 0
8 4.13 6283.08
1 3.84 12566.15""",
"""1 3.14 0""",
)

# Meeus, Appendix III, Earth R0, terms 1 to 3 (p. 420), 1e-8 AU. Enough for the aberration.
_EARTH_R0 = """100013989 0 0
1670700 3.0984635 6283.0758500
13956 3.05525 12566.15170"""


def _parse(text):
    return tuple(tuple(float(word) for word in line.split()) for line in text.split("\n"))


EARTH_L = tuple(_parse(text) for text in _EARTH_L)
EARTH_R0 = _parse(_EARTH_R0)

# Mean ayanamsa, arcseconds, powers of T in Julian centuries TT from J2000.0 (IAE 2027, PDF p. 389).
MEAN_AYANAMSA = (23 * 3600 + 51 * 60 + 25.53, 5028.796195, 1.1054348, 0.00007964, -0.00023857, -0.0000000383)

# Delta T, seconds, at 1900.0, 1901.0, ... 2024.0 (IAE 2027, PDF p. 445). 1993 is kept as printed.
DELTA_T = tuple(float(word) for word in """
-2.72 -1.54 -0.02 1.24 2.64 3.86 5.37 6.14 7.75 9.13
10.46 11.53 13.36 14.65 16.01 17.20 18.24 19.06 20.25 20.95
21.16 22.25 22.41 23.03 23.49 23.62 23.86 24.49 24.34 24.08
24.02 24.00 23.87 23.95 23.86 23.93 23.73 23.92 23.96 24.02
24.33 24.83 25.30 25.70 26.24 26.77 27.28 27.78 28.25 28.71
29.15 29.57 29.97 30.36 30.72 31.07 31.35 31.68 32.18 32.68
33.15 33.59 34.00 34.47 35.03 35.73 36.54 37.43 38.29 39.20
40.18 41.17 42.23 43.37 44.49 45.48 46.46 47.52 48.53 49.59
50.54 51.38 52.17 52.96 53.79 54.34 54.87 55.32 55.82 56.30
56.86 57.57 58.31 58.12 59.98 60.78 61.63 62.29 62.97 63.47
63.83 64.09 64.30 64.47 64.57 64.69 64.85 65.15 65.46 65.78
66.07 66.32 66.60 66.91 67.28 67.64 68.10 68.59 68.97 69.22
69.36 69.36 69.29 69.20 69.18""".split())

#: ADR-0148 s4: the 2028 rows are for 5h 29m I.S.T., which is 23:59 UT of the day before, plus delta T 69 s.
IAE_2028_TT_OFFSET_DAYS = (69.0 - 60.0) / 86400.0

#: Ingresses seen before the design freeze: development only.
EXPOSED_INGRESSES = 2

IAE_2027_SUN = {  # JD TT: apparent longitude (d, m, s), nutation in longitude (s); PDF pp. 25 to 39, odd
    2461461.5: (336, 8, 39.52, 11.85),
    2461462.5: (337, 8, 59.86, 11.8),
    2461463.5: (338, 9, 18.79, 11.8),
    2461464.5: (339, 9, 36.36, 11.83),
    2461468.5: (343, 10, 31.66, 12.04),
    2461469.5: (344, 10, 41.48, 12.04),
    2461470.5: (345, 10, 49.66, 12.0),
    2461471.5: (346, 10, 56.03, 11.92),
    2461482.5: (357, 9, 54.94, 11.65),
    2461483.5: (358, 9, 36.18, 11.67),
    2461484.5: (359, 9, 15.12, 11.62),
    2461485.5: (0, 8, 51.79, 11.51),
    2461504.5: (18, 55, 28.88, 10.43),
    2461505.5: (19, 54, 27.47, 10.45),
    2461506.5: (20, 53, 23.93, 10.53),
    2461507.5: (21, 52, 18.16, 10.64),
    2461508.5: (22, 51, 10.08, 10.76),
    2461509.5: (23, 49, 59.7, 10.86),
    2461510.5: (24, 48, 46.94, 10.9),
    2461511.5: (25, 47, 31.85, 10.88),
    2461512.5: (26, 46, 14.41, 10.8),
}
IAE_2028_SUN = {  # printed date as JD (5h 29m I.S.T.): apparent longitude (d, m, s); PDF pp. 431 to 434
    2461826.5: (335, 54, 7),
    2461827.5: (336, 54, 30),
    2461828.5: (337, 54, 51),
    2461829.5: (338, 55, 10),
    2461834.5: (343, 56, 17),
    2461835.5: (344, 56, 25),
    2461836.5: (345, 56, 30),
    2461837.5: (346, 56, 33),
    2461847.5: (356, 55, 14),
    2461848.5: (357, 54, 57),
    2461849.5: (358, 54, 38),
    2461850.5: (359, 54, 16),
    2461869.5: (18, 41, 11),
    2461870.5: (19, 40, 7),
    2461871.5: (20, 39, 1),
    2461872.5: (21, 37, 54),
    2461873.5: (22, 36, 44),
    2461874.5: (23, 35, 33),
    2461875.5: (24, 34, 20),
    2461876.5: (25, 33, 5),
    2461877.5: (26, 31, 49),
}
IAE_TRUE_AYANAMSA = {  # printed date as JD (5h 29m I.S.T.): (d, m, s); PDF p. 430
    2461823.5: (24, 15, 16.8),
    2461826.5: (24, 15, 17.1),
    2461829.5: (24, 15, 17.2),
    2461832.5: (24, 15, 17.3),
    2461835.5: (24, 15, 17.8),
    2461838.5: (24, 15, 18.5),
    2461841.5: (24, 15, 18.7),
    2461844.5: (24, 15, 18.7),
    2461847.5: (24, 15, 19.2),
    2461850.5: (24, 15, 19.7),
    2461853.5: (24, 15, 20.0),
    2461865.5: (24, 15, 21.2),
    2461868.5: (24, 15, 21.5),
    2461871.5: (24, 15, 21.5),
    2461874.5: (24, 15, 22.0),
    2461877.5: (24, 15, 22.6),
    2461880.5: (24, 15, 23.0),
}
IAE_INGRESSES = (  # sign entered (1 to 12), year, month, day, hour, minute (I.S.T.); PDF pp. 392 to 420, even
    # the book prints the day of the National (Saka) month; converted from that month's first day
    (10, 2027, 1, 14, 21, 10.4),
    (11, 2027, 2, 13, 10, 9.1),
    (12, 2027, 3, 15, 7, 0.1),
    (1, 2027, 4, 14, 15, 28.4),
    (2, 2027, 5, 15, 12, 19.7),
    (3, 2027, 6, 15, 18, 55.9),
    (4, 2027, 7, 17, 5, 48.9),
    (5, 2027, 8, 17, 14, 13.7),
    (6, 2027, 9, 17, 14, 10.6),
    (7, 2027, 10, 17, 26, 8.9),
    (8, 2027, 11, 16, 25, 58.6),
    (9, 2027, 12, 16, 16, 39.0),
    (10, 2028, 1, 14, 27, 24.1),
    (11, 2028, 2, 13, 16, 23.2),
    (12, 2028, 3, 14, 13, 15.1),
)


def holdout_fraction(label, index):
    """A number in [0, 1) that could not be known before the design commit existed."""

    digest = hashlib.sha256(f"{HOLDOUT_SEED}:{label}:{index}".encode()).digest()
    return int.from_bytes(digest[:8], "big") / 2.0 ** 64


def holdout_cases(count=48):
    """(birth JD UT, completed years), drawn over the whole certified domain (ADR-0148 s6)."""

    cases = []
    for index in range(count):
        start, last = 2415021.0, 2488434.5 - 376.0
        birth = start + (last - start) * holdout_fraction("E2-birth", index)
        most = min(120, int((2488434.5 - 10.0 - birth) / 365.256363004))
        cases.append((birth, 1 + int(most * holdout_fraction("E2-years", index))))
    return cases


def e1b_births():
    """Six births, JD TT, from 2027-01-14 to 2027-04-16."""

    first, last = 2461419.5, 2461511.5
    return [first + (last - first) * holdout_fraction("E1-B", index) for index in range(6)]


def delta_t(jd_ut):
    """Delta T, seconds, from the IAE table; None outside 1900.0 to 2024.0."""

    year = 2000.0 + (jd_ut - 2451544.5) / 365.25
    position = year - 1900.0
    if not 0.0 <= position <= len(DELTA_T) - 1:
        return None
    index = min(int(position), len(DELTA_T) - 2)
    return DELTA_T[index] + (position - index) * (DELTA_T[index + 1] - DELTA_T[index])


def earth_longitude(jde, series=EARTH_L):
    """Heliocentric longitude of the Earth, radians, mean equinox of date, continuous (Meeus 32.2)."""

    tau = (jde - 2451545.0) / 365250.0
    total = 0.0
    for power, terms in enumerate(series):
        total += sum(a * math.cos(b + c * tau) for a, b, c in terms) * tau ** power
    return total / 1e8


def mean_ayanamsa(jde):
    """Degrees."""

    century = (jde - 2451545.0) / 36525.0
    return sum(term * century ** power for power, term in enumerate(MEAN_AYANAMSA)) / 3600.0


def sidereal_sun(jde, series=EARTH_L):
    """Apparent sidereal Sun, degrees, continuous. Nutation cancels between the longitude and the true ayanamsa."""

    tau = (jde - 2451545.0) / 365250.0
    radius = sum(a * math.cos(b + c * tau) for a, b, c in EARTH_R0) / 1e8
    return (math.degrees(earth_longitude(jde, series)) + 180.0 - 20.4898 / radius / 3600.0 - mean_ayanamsa(jde))


def e2_return(birth_tt, completed_years, sun=sidereal_sun):
    """The return, JD TT, from the series alone. The longitude is continuous, so the years are counted, not assumed."""

    target = sun(birth_tt) + 360.0 * completed_years
    low, high = birth_tt, birth_tt + 366.5 * completed_years + 10.0
    while high - low > 1e-9:
        middle = 0.5 * (low + high)
        if sun(middle) < target:
            low = middle
        else:
            high = middle
    return 0.5 * (low + high)


def lagrange(points, x):
    """Lagrange interpolation through (x, y) points."""

    return sum(yi * math.prod((x - xj) / (xi - xj) for xj, _ in points if xj != xi) for xi, yi in points)


def _degrees(d, m, s):
    return d + m / 60.0 + s / 3600.0


def _four(table, x):
    keys = sorted(table)
    below = max(key for key in keys if key <= x)
    at = keys.index(below)
    return [keys[at + step] for step in (-1, 0, 1, 2)]


def e1_natal(birth_tt):
    """Sidereal Sun, degrees, from the IAE 2027 daily table: apparent less nutation, less the mean ayanamsa."""

    rows = _four(IAE_2027_SUN, birth_tt)
    points = [(jd, _degrees(*IAE_2027_SUN[jd][:3]) - IAE_2027_SUN[jd][3] / 3600.0) for jd in rows]
    points = [(jd, value + 360.0 if value < points[0][1] - 180.0 else value) for jd, value in points]
    return lagrange(points, birth_tt) - mean_ayanamsa(birth_tt)


def e1b_return(birth_tt):
    """The first return, JD TT, wholly inside IAE 2027."""

    target = e1_natal(birth_tt) % 360.0
    offset = IAE_2028_TT_OFFSET_DAYS

    def sun(jd):
        rows = _four(IAE_2028_SUN, jd - offset)
        longitudes = [(row + offset, _degrees(*IAE_2028_SUN[row])) for row in rows]
        longitudes = [(x, y + 360.0 if y < longitudes[0][1] - 180.0 else y) for x, y in longitudes]
        rows = _four(IAE_TRUE_AYANAMSA, jd - offset)
        ayanamsas = [(row + offset, _degrees(*IAE_TRUE_AYANAMSA[row])) for row in rows]
        return lagrange(longitudes, jd) - lagrange(ayanamsas, jd)

    def difference(jd):
        return (sun(jd) - target + 180.0) % 360.0 - 180.0

    middle = birth_tt + 365.256363004
    low, high = middle - 0.2, middle + 0.2
    if not difference(low) < 0.0 < difference(high):
        raise AssertionError("E1-B bracket")
    while high - low > 1e-9:
        centre = 0.5 * (low + high)
        low, high = (centre, high) if difference(centre) < 0.0 else (low, centre)
    return 0.5 * (low + high)


def ingress_jd_utc(row):
    """JD UTC of an IAE ingress. Hours above 24 continue the printed date; I.S.T. is UTC + 5h 30m."""

    _sign, year, month, day, hour, minute = row
    a = (14 - month) // 12
    y, m = year + 4800 - a, month + 12 * a - 3
    noon = day + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045
    return noon - 0.5 + (hour - 5.5) / 24.0 + minute / 1440.0


def transcription_sha256(series=EARTH_L):
    """Identity of a Meeus transcription, term for term."""

    return hashlib.sha256(repr(series).encode()).hexdigest()


def smoothness():
    """Largest departure of any tabulated run from smoothness, arcseconds: third differences of each run of four."""

    worst = {}
    for name, table, values in (
            ("IAE_2027_SUN", IAE_2027_SUN, lambda row: _degrees(*row[:3])),
            ("IAE_2028_SUN", IAE_2028_SUN, lambda row: _degrees(*row)),
            ("IAE_TRUE_AYANAMSA", IAE_TRUE_AYANAMSA, lambda row: _degrees(*row))):
        keys = sorted(table)
        largest = 0.0
        for at in range(len(keys) - 3):
            run = keys[at:at + 4]
            if len({b - a for a, b in zip(run, run[1:])}) != 1:
                continue
            y = [values(table[key]) for key in run]
            y = [value + 360.0 if value < y[0] - 180.0 else value for value in y]
            largest = max(largest, abs(y[3] - 3 * y[2] + 3 * y[1] - y[0]) * 3600.0)
        worst[name] = largest
    return worst
