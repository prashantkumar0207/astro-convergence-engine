"""Derive reports/mudda_dasha_v1/freeze.json (ADR-0158 s5): MUDDA_DASHA_V1's known answers, worked in exact arithmetic from W1's
numbers, before any P5 code exists. It imports nothing from engine.

W1 is Balabhadra's Hayanaratna, ed. and tr. M. Gansten (Brill, 2020), CC BY 4.0. The numbers below are W1's (7.9, printed 841 to
847), cited with attribution; the 81 cells are the printed 847 table as read from the edition's text layer and checked against the
page image (ADR-0158 s3.2). The fragment and zero-duration cases (K5 to K7) are ACE conventions C1 and C2 (ADR-0158 s5.2), not W1.

    python reports/mudda_dasha_v1/derive_freeze.py           # write freeze.json
    python reports/mudda_dasha_v1/derive_freeze.py --check   # exit 1 unless freeze.json is exactly what this derives
"""

import json
import sys
from fractions import Fraction as F
from pathlib import Path

OUT = Path(__file__).resolve().parent / "freeze.json"

ORDER = ("Sun", "Moon", "Mars", "Rahu", "Jupiter", "Saturn", "Mercury", "Ketu", "Venus")
DAYS = (18, 30, 21, 54, 48, 57, 51, 21, 60)
MULTIPLIERS = (4, 8, 5, 7, 10, 6, 9, 5, 6)
CUMULATIVE = (18, 48, 69, 123, 171, 228, 279, 300, 360)

# Printed 847, column by column (period), each column's nine cells in its own order from the period's lord: "days;ghatis".
W1_TABLE = {
    "Sun": ("1;12", "2;24", "1;30", "2;6", "3;0", "1;48", "2;42", "1;30", "1;48"),
    "Moon": ("4;0", "2;30", "3;30", "5;0", "3;0", "4;30", "2;30", "3;0", "2;0"),
    "Mars": ("1;45", "2;27", "3;30", "2;6", "3;9", "1;45", "2;6", "1;24", "2;48"),
    "Rahu": ("6;18", "9;0", "5;24", "8;6", "4;30", "5;24", "3;36", "7;12", "4;30"),
    "Jupiter": ("8;0", "4;48", "7;12", "4;0", "4;48", "3;12", "6;24", "4;0", "5;36"),
    "Saturn": ("5;42", "8;33", "4;45", "5;42", "3;48", "7;36", "4;45", "6;39", "9;30"),
    "Mercury": ("7;39", "4;15", "5;6", "3;24", "6;48", "4;15", "5;57", "8;30", "5;6"),
    "Ketu": ("1;45", "2;6", "1;24", "2;48", "1;45", "2;27", "3;30", "2;6", "3;9"),
    "Venus": ("6;0", "4;0", "8;0", "5;0", "7;0", "10;0", "6;0", "9;0", "5;0"),
}


def text(value):
    value = F(value)
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def cell(value):
    days, ghatis = value.split(";")
    return F(int(days)) + F(int(ghatis), 60)


def rotation(lord):
    k = ORDER.index(lord)
    return ORDER[k:] + ORDER[:k]


def nakshatra_lord(n):
    return ORDER[(n - 3) % 9]


def misra(nakshatra, years):
    """W1 printed 845: (years + nakshatra - 2) mod 9 in the order, remainder 0 meaning Venus."""
    remainder = (years + nakshatra - 2) % 9
    return ORDER[8] if remainder == 0 else ORDER[remainder - 1]


def subperiods(lord, length):
    return [[sub, text(F(length) * MULTIPLIERS[ORDER.index(sub)] / 60)] for sub in rotation(lord)]


def year(nakshatra, years, fraction):
    """Ten periods (lord, kind, length) and each one's nine subperiods, ACE conventions C1 and C2 for the two fragments."""
    first = misra(nakshatra, years)
    l0 = DAYS[ORDER.index(first)]
    rows = [[first, "remaining", text((1 - fraction) * l0)]]
    rows += [[lord, "full", text(DAYS[ORDER.index(lord)])] for lord in rotation(first)[1:]]
    rows += [[first, "elapsed", text(fraction * l0)]]
    return [{"lord": lord, "kind": kind, "length": length, "subperiods": subperiods(lord, F(length))}
            for lord, kind, length in rows]


def derive():
    for lord, cells in W1_TABLE.items():
        for sub, value in zip(rotation(lord), cells):
            assert cell(value) == F(DAYS[ORDER.index(lord)] * MULTIPLIERS[ORDER.index(sub)], 60), (lord, sub, value)
        assert sum(cell(v) for v in cells) == DAYS[ORDER.index(lord)]
    assert [sum(DAYS[:k + 1]) for k in range(9)] == list(CUMULATIVE) and sum(MULTIPLIERS) == 60
    for n, lord in ((0, "Moon"), (1, "Mars"), (2, "Rahu"), (7, "Venus")):
        assert misra(4, n) == lord
    k2 = year(4, 7, F(40, 60))
    assert [r["length"] for r in k2] == ["20", "18", "30", "21", "54", "48", "57", "51", "21", "40"]
    k3 = year(4, 10, F(1, 4))
    assert [r["length"] for r in k3] == ["63/4", "54", "48", "57", "51", "21", "60", "18", "30", "21/4"]
    for case in (k2, k3, year(1, 1, F(0)), year(27, 118, F(1))):
        assert sum(F(r["length"]) for r in case) == 360
        for r in case:
            assert sum(F(s) for _sub, s in r["subperiods"]) == F(r["length"])
    return {
        "capability": "MUDDA_DASHA_V1",
        "record": "ADR-0158 s5",
        "witness": "W1, Balabhadra, Hayanaratna, ed. and tr. M. Gansten (Brill, 2020), CC BY 4.0; 7.9, printed 841 to 847",
        "order": list(ORDER), "days": list(DAYS), "multipliers": list(MULTIPLIERS), "cumulative": list(CUMULATIVE),
        "w1_table": [{"period": lord, "subperiod": sub, "days_ghatis": value}
                     for lord, cells in W1_TABLE.items() for sub, value in zip(rotation(lord), cells)],
        "misra_examples": [{"nakshatra": 4, "completed_years": n, "first_lord": lord}
                           for n, lord in ((0, "Moon"), (1, "Mars"), (2, "Rahu"), (7, "Venus"))],
        "known_years": [
            {"case": "K2", "source": "W1 printed 843 to 845, year 8 (Sun 18: s3.1)", "nakshatra": 4, "completed_years": 7,
             "fraction": "2/3", "periods": k2},
            {"case": "K3", "source": "DP-045 s10.2 worked example", "nakshatra": 4, "completed_years": 10, "fraction": "1/4",
             "periods": k3},
            {"case": "K5", "source": "C1: each fragment on its own length", "nakshatra": 4, "completed_years": 10,
             "fraction": "1/4", "periods": k3},
            {"case": "K6", "source": "C2: f = 0, the elapsed fragment of length zero", "nakshatra": 1, "completed_years": 1,
             "fraction": "0", "periods": year(1, 1, F(0))},
            {"case": "K7", "source": "C2: f = 1, the remaining fragment of length zero; Revati's end wraps to 0 degrees",
             "nakshatra": 27, "completed_years": 118, "fraction": "1", "periods": year(27, 118, F(1))},
        ],
        "baseline_births": [
            {"label": "B1", "local": "1950-03-14T06:30:15", "latitude": 28.61, "longitude": 77.21, "completed_years": 30},
            {"label": "B2", "local": "1987-11-02T18:05:42", "latitude": -33.87, "longitude": 151.21, "completed_years": 7},
            {"label": "B3", "local": "2001-07-21T00:00:01", "latitude": 51.51, "longitude": -0.13, "completed_years": 1},
            {"label": "B4", "local": "1923-01-29T12:00:00", "latitude": 40.71, "longitude": -74.01, "completed_years": 119},
            {"label": "B5", "local": "2030-05-05T23:59:59", "latitude": 0.0, "longitude": 0.0, "completed_years": 45},
            {"label": "B6", "local": "1999-12-31T23:30:00", "latitude": 59.91, "longitude": 10.75, "completed_years": 12},
            {"label": "B7", "local": "2000-02-29T04:20:00", "latitude": 19.08, "longitude": 72.88, "completed_years": 24},
        ],
        "baseline_rules": {"timezone": "UTC", "precision": "second", "certainty": "reported",
                           "nakshatra_lords_and_offsets": "exact", "fraction_tolerance": "1e-8",
                           "instant_tolerance_days": "4e-6"},
        "boundary_constructions": [
            {"label": "X1", "search_from": "1964-06-10T00:00:00", "latitude": 12.97, "longitude": 77.59, "completed_years": 20,
             "births": ["hour_straddle", "minute_straddle", "second_before_2s", "second_after_2s"]},
            {"label": "X2", "search_from": "2011-09-01T00:00:00", "latitude": -23.55, "longitude": -46.63, "completed_years": 9,
             "births": ["hour_straddle", "second_straddle", "second_before_2s", "second_after_2s"]},
            {"label": "X3", "search_from": "1931-02-14T00:00:00", "latitude": 55.75, "longitude": 37.62, "completed_years": 60,
             "births": ["minute_straddle", "second_before_2s", "second_after_2s"]},
        ],
        "boundary_rules": {
            "crossing": "the first Moon crossing of a nakshatra boundary after search_from (UTC), found by the validator",
            "hour_straddle": "local time = the whole hour nearest the crossing, precision hour",
            "minute_straddle": "local time = the whole minute nearest the crossing, precision minute",
            "second_straddle": "local time = the whole second nearest the crossing, precision second",
            "second_before_2s": "local time = the whole second at or below the crossing, less 2 s, precision second",
            "second_after_2s": "local time = the whole second at or above the crossing, plus 2 s, precision second",
            "timezone": "UTC", "certainty": "reported"},
    }


def main():
    content = json.dumps(derive(), indent=1, ensure_ascii=True) + "\n"
    if "--check" in sys.argv:
        if OUT.read_text(encoding="utf-8") != content:
            print("freeze.json differs from what derive_freeze.py derives")
            sys.exit(1)
        print("freeze.json is exactly what derive_freeze.py derives")
        return
    OUT.write_text(content, encoding="utf-8", newline="\n")
    print(f"wrote {OUT.name}")


if __name__ == "__main__":
    main()
