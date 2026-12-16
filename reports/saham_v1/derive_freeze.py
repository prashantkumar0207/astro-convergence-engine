"""Derive reports/saham_v1/freeze.json (ADR-0159 s9, the SAHAM_V1 design freeze). Imports nothing from engine.

The formula table is the reconciled one (ADR-0159 s7.3: Claude's and the CEO's transcriptions of all fifty formulas, 0
disagreements; s8: R-a for saham 44). Every value below is derived here in exact rational arithmetic from the stated inputs, by the
add-one rule of s9.2 written as a forward-distance sum (C lies on the closed forward arc from B to A when the forward distance from B
to C plus the forward distance from C to A equals the forward distance from B to A). W1's numbers are Martin Gansten's edition of
Balabhadra's Hayanaratna (CC BY 4.0), cited by printed page.

    python reports/saham_v1/derive_freeze.py           # rewrite freeze.json
    python reports/saham_v1/derive_freeze.py --check   # exit 1 unless freeze.json equals the derivation
"""

import json
import math
import sys
from fractions import Fraction as F
from pathlib import Path

OUT = Path(__file__).resolve().parent / "freeze.json"
TURN = F(360)
SIGN = F(30)

#: Names: DP-045 s9.4, ASCII (N9).
NAMES = {
    1: "Punya (Fortune)", 2: "Guru (Teacher)", 3: "Vidya (Knowledge)", 4: "Yasas (Renown)", 5: "Mitra (Friends)",
    6: "Mahatmya (Greatness)", 7: "Asa (Hope)", 8: "Samarthya (Ability)", 9: "Bhratr (Brothers)", 10: "Gaurava (Honour)",
    11: "Rajya (Dominion)", 12: "Pitr (Father)", 13: "Matr (Mother)", 14: "Putra (Children)", 15: "Jivita (Life)",
    16: "Jala (Water)", 17: "Karma (Work)", 18: "Roga (Illness)", 19: "Manmatha (Desire)", 20: "Kali (Strife)",
    21: "Ksama (Forbearance)", 22: "Sastra (Instruction)", 23: "Bandhu (Kinsmen)", 24: "Bhrtya (Serfs)", 25: "Mrtyu (Death)",
    26: "Desantara (Foreign countries)", 27: "Artha (Wealth)", 28: "Paradara (Others' wives)", 29: "Anyakarma (Others' work)",
    30: "Vanij (Trade)", 31: "Karyasiddhi (Success)", 32: "Vivaha (Marriage)", 33: "Prasava (Birth)", 34: "Santapa (Affliction)",
    35: "Sraddha (Faith)", 36: "Priti (Love)", 37: "Bala (Force)", 38: "Tanu (Body)", 39: "Jadya (Dullness)",
    40: "Vyapara (Occupation)", 41: "Jalapatana (Falling into water)", 42: "Satru (Enemy)", 43: "Saurya (Valour)",
    44: "Upaya (Means)", 45: "Daridrya (Poverty)", 46: "Mahatta (Dignity)", 47: "Jalapatha (Travel by water)",
    48: "Bandhana (Imprisonment)", 49: "Duhitr (Daughters)", 50: "Asva (Horses)"}

#: The reconciled table: (minuend, subtrahend, addend) by day and by night, after a night rule is expanded.
TABLE = {
    1: (("Moon", "Sun", "Lagna"), ("Sun", "Moon", "Lagna")),
    2: (("Sun", "Moon", "Lagna"), ("Moon", "Sun", "Lagna")),
    3: (("Sun", "Moon", "Lagna"), ("Moon", "Sun", "Lagna")),
    4: (("Jupiter", "Saham1", "Lagna"), ("Saham1", "Jupiter", "Lagna")),
    5: (("Saham2", "Saham1", "Venus"), ("Saham1", "Saham2", "Venus")),
    6: (("Saham1", "Mars", "Lagna"), ("Mars", "Saham1", "Lagna")),
    7: (("Saturn", "Venus", "Lagna"), ("Venus", "Saturn", "Lagna")),
    8: (("Mars", "LagnaLord", "Lagna"), ("LagnaLord", "Mars", "Lagna")),
    9: (("Jupiter", "Saturn", "Lagna"), ("Jupiter", "Saturn", "Lagna")),
    10: (("Jupiter", "Moon", "Sun"), ("Jupiter", "Sun", "Moon")),
    11: (("Saturn", "Sun", "Lagna"), ("Sun", "Saturn", "Lagna")),
    12: (("Saturn", "Sun", "Lagna"), ("Sun", "Saturn", "Lagna")),
    13: (("Moon", "Venus", "Lagna"), ("Venus", "Moon", "Lagna")),
    14: (("Jupiter", "Moon", "Lagna"), ("Jupiter", "Moon", "Lagna")),
    15: (("Saturn", "Jupiter", "Lagna"), ("Jupiter", "Saturn", "Lagna")),
    16: (("Moon", "Venus", "Lagna"), ("Venus", "Moon", "Lagna")),
    17: (("Mars", "Mercury", "Lagna"), ("Mercury", "Mars", "Lagna")),
    18: (("Lagna", "Moon", "Lagna"), ("Lagna", "Moon", "Lagna")),
    19: (("Moon", "LagnaLord", "Lagna"), ("LagnaLord", "Moon", "Lagna")),
    20: (("Jupiter", "Mars", "Lagna"), ("Mars", "Jupiter", "Lagna")),
    21: (("Jupiter", "Mars", "Lagna"), ("Mars", "Jupiter", "Lagna")),
    22: (("Jupiter", "Saturn", "Mercury"), ("Saturn", "Jupiter", "Mercury")),
    23: (("Mercury", "Moon", "Lagna"), ("Mercury", "Moon", "Lagna")),
    24: (("Moon", "Mercury", "Lagna"), ("Mercury", "Moon", "Lagna")),
    25: (("House8", "Moon", "Saturn"), ("House8", "Moon", "Saturn")),
    26: (("House9", "LordOfHouse9", "Lagna"), ("House9", "LordOfHouse9", "Lagna")),
    27: (("House2", "LordOfHouse2", "Lagna"), ("House2", "LordOfHouse2", "Lagna")),
    28: (("Venus", "Sun", "Lagna"), ("Venus", "Sun", "Lagna")),
    29: (("Moon", "Saturn", "Lagna"), ("Saturn", "Moon", "Lagna")),
    30: (("Moon", "Mercury", "Lagna"), ("Moon", "Mercury", "Lagna")),
    31: (("Saturn", "Sun", "LordOfSunSign"), ("Saturn", "Moon", "LordOfMoonSign")),
    32: (("Venus", "Saturn", "Lagna"), ("Venus", "Saturn", "Lagna")),
    33: (("Jupiter", "Mercury", "Lagna"), ("Mercury", "Jupiter", "Lagna")),
    34: (("Saturn", "Moon", "House6"), ("Saturn", "Moon", "House6")),
    35: (("Venus", "Mars", "Lagna"), ("Venus", "Mars", "Lagna")),
    36: (("Saham3", "Saham1", "Lagna"), ("Saham3", "Saham1", "Lagna")),
    37: (("Jupiter", "Saham1", "Lagna"), ("Saham1", "Jupiter", "Lagna")),
    38: (("Jupiter", "Saham1", "Lagna"), ("Saham1", "Jupiter", "Lagna")),
    39: (("Mars", "Saturn", "Mercury"), ("Saturn", "Mars", "Mercury")),
    40: (("Mars", "Mercury", "Lagna"), ("Mars", "Mercury", "Lagna")),
    41: (("Saturn", "Moon", "Lagna"), ("Moon", "Saturn", "Lagna")),
    42: (("Mars", "Saturn", "Lagna"), ("Saturn", "Mars", "Lagna")),
    43: (("Saham1", "Mars", "Lagna"), ("Mars", "Saham1", "Lagna")),
    44: (("Sun", "Jupiter", "Lagna"), ("Jupiter", "Sun", "Lagna")),
    45: (("Saham1", "Mercury", "Mercury"), ("Mercury", "Saham1", "Mercury")),
    46: (("Aries10", "Sun", "Lagna"), ("Taurus3", "Moon", "Lagna")),
    47: (("Cancer15", "Saturn", "Lagna"), ("Saturn", "Cancer15", "Lagna")),
    48: (("Saham1", "Saturn", "Lagna"), ("Saturn", "Saham1", "Lagna")),
    49: (("Venus", "Moon", "Lagna"), ("Venus", "Moon", "Lagna")),
    50: (("Saham1", "Sun", "House11"), ("Sun", "Saham1", "House11")),
}
#: D11: refused, never approximated; each needs a house position (ADR-0159 s2).
EXCLUDED = {25: "House8 (the eighth house)", 26: "House9 and LordOfHouse9 (the ninth house and its lord)",
            27: "House2 and LordOfHouse2 (the second house and its lord)", 34: "House6 (the sixth house)",
            50: "House11 (the eleventh house)"}
#: If the lagna lord is the named planet, this formula by day and by night (W1 printed 376 to 378; W2 printed 63 to 65).
EXCEPTIONS = {8: ("Mars", ("Jupiter", "Mars", "Lagna")), 19: ("Moon", ("Sun", "Moon", "Lagna"))}
#: Fixed points, degrees of sidereal longitude: the Sun's and the Moon's exaltations (equal to TAJIKA_DIGNITY_V1's certified
#: table, ADR-0159 s7 N6) and the middle of Cancer.
FIXED = {"Aries10": F(10), "Taurus3": F(33), "Cancer15": F(105)}
#: Sign lords, Aries (0) to Pisces (11), as TAJIKA_DIGNITY_V1 certifies them.
LORDS = ("Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter")
VARIANTS = {
    "H2": "No add-one: S = A - B + C only (Haribhatta, Kesava, Ganesa; Visvanatha as W1 printed 365 n. 15 quotes him); DP-045 "
          "s9.3. Recorded, not computed",
    "V44-S": "Saham 44 as Saturn - Jupiter by day, Jupiter - Saturn by night (W2's verse, commentary and example; W1's "
             "manuscript G); ADR-0159 s7.5 R-a. Recorded, not computed",
    "TM27": "Saham 8 as Mars - Jupiter when Mars is the lagna lord (Tajikamuktavali 27, quoted at W1 printed 376 to 377); "
            "ADR-0159 s7.4 N5. Another text's rule, not computed",
}


def text(x):
    x = F(x)
    return f"{x.numerator}/{x.denominator}" if x.denominator != 1 else str(x.numerator)


def forward(start, end):
    return (F(end) - F(start)) % TURN


def rule(a, b, c, structural=False):
    """(values, flags) by s9.2, written as a forward-distance sum."""

    a, b, c = F(a) % TURN, F(b) % TURN, F(c) % TURN
    raw = (a - b + c) % TURN
    flags = []
    if a == b:
        flags.append("DEGENERATE_ARC")
    if not structural and (c == a or c == b):
        flags.append("ENDPOINT")
    if structural:
        values = [raw]
    elif a == b:
        values = [raw] if c == b else [raw, (raw + SIGN) % TURN]
    else:
        on_arc = forward(b, c) + forward(c, a) == forward(b, a)
        values = [raw if on_arc else (raw + SIGN) % TURN]
    return sorted(set(values)), flags


def sexagesimal(signs, degrees, minutes):
    return SIGN * signs + degrees + F(minutes, 60)


def known_answers():
    """S2. K1 and K2: W1's example of Fortune by the Samjnatantra's method (printed 358 to 359, the Sanskrit and the English),
    which Samarasimha's method gives again (printed 360 to 362). K3 and K4: DP-045 s9.3's synthetic example."""

    sun, moon = sexagesimal(4, 8, 10), sexagesimal(6, 12, 10)
    cases = [
        ("K1", "W1 printed 358 to 359 (by day)", "day", {"Sun": sun, "Moon": moon, "Lagna": sexagesimal(8, 10, 0)},
         sexagesimal(11, 14, 0)),
        ("K2", "W1 printed 358 to 359 (by night)", "night", {"Sun": sun, "Moon": moon, "Lagna": sexagesimal(2, 14, 0)},
         sexagesimal(0, 10, 0)),
        ("K3", "DP-045 s9.3 (synthetic, by day)", "day", {"Sun": F(100), "Moon": F(220), "Lagna": F(250)}, F(40)),
        ("K4", "DP-045 s9.3 (synthetic, by night)", "night", {"Sun": F(100), "Moon": F(220), "Lagna": F(250)}, F(130)),
    ]
    found = []
    for ident, locator, day_night, positions, stated in cases:
        a, b, c = (positions[term] for term in TABLE[1][0 if day_night == "day" else 1])
        values, flags = rule(a, b, c)
        if values != [stated] or flags:
            raise SystemExit(f"{ident}: the rule gives {values} {flags}, the source states {stated}")
        h2 = (a - b + c) % TURN
        found.append({"id": ident, "locator": locator, "saham": 1, "day_night": day_night,
                      "positions": {k: text(v) for k, v in positions.items()}, "expected": text(stated),
                      "h2_would_give": text(h2), "h1_adds_a_sign": h2 != stated})
    return found


def ulp(x, toward):
    return math.nextafter(x, toward)


def boundary_cases():
    """S3: the addend at the arc's ends and one ULP either side (float inputs, compared exactly), the wrap at 0 and 360, the
    degenerate arc, and structural identity."""

    up, down = math.inf, -math.inf
    largest = ulp(360.0, 0.0)
    rows = [
        ("E1", "C at A", 200.0, 100.0, 200.0, False),
        ("E2", "C at B", 200.0, 100.0, 100.0, False),
        ("E3", "C one ULP beyond A (off the arc)", 200.0, 100.0, ulp(200.0, up), False),
        ("E4", "C one ULP inside A", 200.0, 100.0, ulp(200.0, down), False),
        ("E5", "C one ULP before B (off the arc)", 200.0, 100.0, ulp(100.0, down), False),
        ("E6", "C one ULP inside B", 200.0, 100.0, ulp(100.0, up), False),
        ("W1", "arc through 0: C at 0", 20.0, 350.0, 0.0, False),
        ("W2", "arc through 0: C at 355", 20.0, 350.0, 355.0, False),
        ("W3", "arc through 0: C opposite", 20.0, 350.0, 180.0, False),
        ("W4", "arc through 0: C at A", 20.0, 350.0, 20.0, False),
        ("W5", "arc through 0: C at the largest float below 360", 20.0, 350.0, largest, False),
        ("W6", "B at 0: C at the largest float below 360 (off the arc)", 100.0, 0.0, largest, False),
        ("W7", "A at 0: C at 2^-30, just past A (off the arc)", 0.0, 300.0, 2.0 ** -30, False),
        ("W8", "A at 0: C at the largest float below 360 (on the arc)", 0.0, 300.0, largest, False),
        ("W9", "the sum is 360: reduced to 0", 350.0, 10.0, 20.0, False),
        ("D1", "A = B, C elsewhere: both values", 123.25, 123.25, 10.0, False),
        ("D2", "A = B = C", 123.25, 123.25, 123.25, False),
        ("D3", "A = B at 0, C one ULP below 360", 0.0, 0.0, largest, False),
        ("T1", "structural C = A (saham 18)", 250.0, 100.0, 250.0, True),
        ("T2", "structural C = B (saham 45 by day)", 300.0, 50.0, 50.0, True),
        ("T3", "structural C = A with A = B numerically", 77.0, 77.0, 77.0, True),
    ]
    found = []
    for ident, what, a, b, c, structural in rows:
        values, flags = rule(a, b, c, structural)
        found.append({"id": ident, "case": what, "minuend": a.hex(), "subtrahend": b.hex(), "addend": c.hex(),
                      "structural": structural, "values": [text(v) for v in values], "flags": flags})
    return found


def constructions():
    """S6(d): the constructed births. The validator builds each from its own positions; the search is fixed here."""

    return [
        {"id": "X1", "surface": "day or night", "latitude": 20.0, "longitude": 77.2, "completed_years": 30,
         "precision": "hour", "certainty": "reported", "first_local": "2000-03-01T00:00:00", "step_hours": 1, "steps": 96,
         "select": "the first birth whose validator scan of its return interval shows both day and night"},
        {"id": "X2", "surface": "the lagna lord (sahams 8 and 19)", "latitude": 20.0, "longitude": 77.2, "completed_years": 30,
         "precision": "hour", "certainty": "reported", "first_local": "2000-06-01T00:00:00", "step_hours": 1, "steps": 96,
         "select": "the first birth whose validator scan shows two or more Varsha Lagna signs, one of them Aries, Cancer or "
                   "Scorpio (an exception's lord) and one not"},
        {"id": "X3", "surface": "the lord of the Sun's sign (saham 31 by day)", "latitude": 20.0, "longitude": 77.2,
         "completed_years": 20, "precision": "hour", "certainty": "reported", "years_searched": [2001, 2010],
         "select": "for each year in turn, the natal Sun's entry into Leo found by bisection, the birth at the nearest whole "
                   "hour UTC; the first whose validator scan shows day throughout its return interval"},
    ]


def freeze():
    return {
        "adr": "ADR-0159 s9", "capability": "SAHAM_V1",
        "formulas": {str(n): {"name": NAMES[n], "day": list(TABLE[n][0]), "night": list(TABLE[n][1]),
                              "excluded": n in EXCLUDED, **({"needs": EXCLUDED[n]} if n in EXCLUDED else {}),
                              **({"exception": {"if_lagna_lord": EXCEPTIONS[n][0], "formula": list(EXCEPTIONS[n][1])}}
                                 if n in EXCEPTIONS else {})} for n in range(1, 51)},
        "in_scope": [n for n in range(1, 51) if n not in EXCLUDED],
        "fixed_points": {k: text(v) for k, v in FIXED.items()},
        "sign_lords": list(LORDS),
        "variants": VARIANTS,
        "known_answers": known_answers(),
        "boundary_cases": boundary_cases(),
        "constructions": constructions(),
        "holdout": {"births": 24, "label": "saham", "seed": "the full SHA of the commit that adds ADR-0159 s9"},
    }


def main():
    content = json.dumps(freeze(), indent=1, sort_keys=True) + "\n"
    if "--check" in sys.argv[1:]:
        same = OUT.read_text(encoding="utf-8") == content
        print("freeze.json equals the derivation" if same else "freeze.json DIFFERS from the derivation")
        return 0 if same else 1
    OUT.write_text(content, encoding="utf-8", newline="\n")
    print(f"wrote {OUT.name}: {len(freeze()['in_scope'])} in scope, {len(freeze()['boundary_cases'])} boundary cases")
    return 0


if __name__ == "__main__":
    sys.exit(main())
