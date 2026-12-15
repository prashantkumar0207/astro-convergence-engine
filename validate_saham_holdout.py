"""Independent SAHAM_V1 validator (ADR-0159 s9.6: S1, S4 and S6's references; s9.9's holdout and constructed births).

Imports nothing from engine. Every value is built by a route other than the engine's:
- the formulas: the CEO's second transcription (ADR-0159 s7), in its own wording, read by this file's own parser; the two exceptions
  as the CEO's form states them;
- the sign lords: P2's validator's domicile table; the fixed points parsed from the transcription's "<sign> d;mm";
- the add-one test: the forward-distance sum (C on the closed arc from B to A when the forward distances B to C and C to A add up
  to B to A), not the module's comparison;
- positions, returns, day or night and signs: VARSHA_RECORD_V1's independent validator;
- the holdout: the dense scan of the validator's own return interval for the birth-time interval (at least 20 samples, at most 30
  seconds apart), each sample's 45 values computed from its own positions.

    python validate_saham_holdout.py               # compare the production module with the references
    python validate_saham_holdout.py --references   # JSON of the independent results; the engine is never imported
"""

import hashlib
import json
import math
import random
import sys
import tempfile
from fractions import Fraction as F
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import swisseph as swe  # noqa: E402

import validate_tajika_aspect_holdout as aspect_validator  # noqa: E402
import validate_tajika_dignity_holdout as dignity_validator  # noqa: E402
import validate_varsha_record_holdout as annual_validator  # noqa: E402

SEED = "461d2eaadb743e33b95b5728f851d8c5d57ad609"
LABEL = "saham"
PLANETS = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
INPUTS = PLANETS + ("Lagna",)
SIGN_NAMES = ("aries", "taurus", "gemini", "cancer", "leo", "virgo", "libra", "scorpio", "sagittarius", "capricorn",
              "aquarius", "pisces")
DOMICILE = dignity_validator.TABLES["domicile"]
#: ADR-0150 s3.4 and s3.6, as stated there (asserted equal to P1's when the engine is compared).
P1_RATE_BOUNDS = {**aspect_validator.P1_RATE_BOUNDS, "ascendant": 1700.0}
P1_ETA = aspect_validator.P1_ETA
STEP_DAYS = 30.0 / 86400.0
MIN_SAMPLES = 20
S1_CHARTS = 20000
S1_CHUNK = 1000
S6_BOXES = 2000
FREEZE = ROOT / "reports" / "saham_v1" / "freeze.json"
FLAG_ORDER = ("DEGENERATE_ARC", "ENDPOINT")

#: The CEO's second transcription (ADR-0159 s7.1, SHA-256 72bc894e...03db8): each formula's three terms by day and by night, as
#: the form gives them (lower-cased; "ascendant" read as "lagna"; "saham N" kept). Generated from the private form, not from the
#: engine's table or freeze.json.
TRANSCRIPTION = {
    1: {"day": ('moon', 'sun', 'lagna'), "night": ('sun', 'moon', 'lagna')},
    2: {"day": ('sun', 'moon', 'lagna'), "night": ('moon', 'sun', 'lagna')},
    3: {"day": ('sun', 'moon', 'lagna'), "night": ('moon', 'sun', 'lagna')},
    4: {"day": ('jupiter', 'saham 1', 'lagna'), "night": ('saham 1', 'jupiter', 'lagna')},
    5: {"day": ('saham 2', 'saham 1', 'venus'), "night": ('saham 1', 'saham 2', 'venus')},
    6: {"day": ('saham 1', 'mars', 'lagna'), "night": ('mars', 'saham 1', 'lagna')},
    7: {"day": ('saturn', 'venus', 'lagna'), "night": ('venus', 'saturn', 'lagna')},
    8: {"day": ('mars', 'lagna lord', 'lagna'), "night": ('lagna lord', 'mars', 'lagna')},
    9: {"day": ('jupiter', 'saturn', 'lagna'), "night": ('jupiter', 'saturn', 'lagna')},
    10: {"day": ('jupiter', 'moon', 'sun'), "night": ('jupiter', 'sun', 'moon')},
    11: {"day": ('saturn', 'sun', 'lagna'), "night": ('sun', 'saturn', 'lagna')},
    12: {"day": ('saturn', 'sun', 'lagna'), "night": ('sun', 'saturn', 'lagna')},
    13: {"day": ('moon', 'venus', 'lagna'), "night": ('venus', 'moon', 'lagna')},
    14: {"day": ('jupiter', 'moon', 'lagna'), "night": ('jupiter', 'moon', 'lagna')},
    15: {"day": ('saturn', 'jupiter', 'lagna'), "night": ('jupiter', 'saturn', 'lagna')},
    16: {"day": ('moon', 'venus', 'lagna'), "night": ('venus', 'moon', 'lagna')},
    17: {"day": ('mars', 'mercury', 'lagna'), "night": ('mercury', 'mars', 'lagna')},
    18: {"day": ('lagna', 'moon', 'lagna'), "night": ('lagna', 'moon', 'lagna')},
    19: {"day": ('moon', 'lagna lord', 'lagna'), "night": ('lagna lord', 'moon', 'lagna')},
    20: {"day": ('jupiter', 'mars', 'lagna'), "night": ('mars', 'jupiter', 'lagna')},
    21: {"day": ('jupiter', 'mars', 'lagna'), "night": ('mars', 'jupiter', 'lagna')},
    22: {"day": ('jupiter', 'saturn', 'mercury'), "night": ('saturn', 'jupiter', 'mercury')},
    23: {"day": ('mercury', 'moon', 'lagna'), "night": ('mercury', 'moon', 'lagna')},
    24: {"day": ('moon', 'mercury', 'lagna'), "night": ('mercury', 'moon', 'lagna')},
    25: {"day": ('house 8', 'moon', 'saturn'), "night": ('house 8', 'moon', 'saturn')},
    26: {"day": ('house 9', 'lord of house 9', 'lagna'), "night": ('house 9', 'lord of house 9', 'lagna')},
    27: {"day": ('house 2', 'lord of house 2', 'lagna'), "night": ('house 2', 'lord of house 2', 'lagna')},
    28: {"day": ('venus', 'sun', 'lagna'), "night": ('venus', 'sun', 'lagna')},
    29: {"day": ('moon', 'saturn', 'lagna'), "night": ('saturn', 'moon', 'lagna')},
    30: {"day": ('moon', 'mercury', 'lagna'), "night": ('moon', 'mercury', 'lagna')},
    31: {"day": ('saturn', 'sun', "lord of the sun's sign"), "night": ('saturn', 'moon', "lord of the moon's sign")},
    32: {"day": ('venus', 'saturn', 'lagna'), "night": ('venus', 'saturn', 'lagna')},
    33: {"day": ('jupiter', 'mercury', 'lagna'), "night": ('mercury', 'jupiter', 'lagna')},
    34: {"day": ('saturn', 'moon', 'house 6'), "night": ('saturn', 'moon', 'house 6')},
    35: {"day": ('venus', 'mars', 'lagna'), "night": ('venus', 'mars', 'lagna')},
    36: {"day": ('saham 3', 'saham 1', 'lagna'), "night": ('saham 3', 'saham 1', 'lagna')},
    37: {"day": ('jupiter', 'saham 1', 'lagna'), "night": ('saham 1', 'jupiter', 'lagna')},
    38: {"day": ('jupiter', 'saham 1', 'lagna'), "night": ('saham 1', 'jupiter', 'lagna')},
    39: {"day": ('mars', 'saturn', 'mercury'), "night": ('saturn', 'mars', 'mercury')},
    40: {"day": ('mars', 'mercury', 'lagna'), "night": ('mars', 'mercury', 'lagna')},
    41: {"day": ('saturn', 'moon', 'lagna'), "night": ('moon', 'saturn', 'lagna')},
    42: {"day": ('mars', 'saturn', 'lagna'), "night": ('saturn', 'mars', 'lagna')},
    43: {"day": ('saham 1', 'mars', 'lagna'), "night": ('mars', 'saham 1', 'lagna')},
    44: {"day": ('sun', 'jupiter', 'lagna'), "night": ('jupiter', 'sun', 'lagna')},
    45: {"day": ('saham 1', 'mercury', 'mercury'), "night": ('mercury', 'saham 1', 'mercury')},
    46: {"day": ('aries 10;00', 'sun', 'lagna'), "night": ('taurus 3;00', 'moon', 'lagna')},
    47: {"day": ('cancer 15;00', 'saturn', 'lagna'), "night": ('saturn', 'cancer 15;00', 'lagna')},
    48: {"day": ('saham 1', 'saturn', 'lagna'), "night": ('saturn', 'saham 1', 'lagna')},
    49: {"day": ('venus', 'moon', 'lagna'), "night": ('venus', 'moon', 'lagna')},
    50: {"day": ('saham 1', 'sun', 'house 11'), "night": ('sun', 'saham 1', 'house 11')},
}
#: The CEO's form, special cases of 8 and 19: "If lagna lord is Mars, Jupiter - Mars + Lagna both day and night"; "If lagna lord is
#: Moon, Sun - Moon + Lagna both day and night".
EXCEPTION_RULES = {8: ("mars", ("jupiter", "mars", "lagna")), 19: ("moon", ("sun", "moon", "lagna"))}


def fs(value):
    value = F(value)
    return f"{value.numerator}/{value.denominator}" if value.denominator != 1 else str(value.numerator)


# ------------------------------------------------------------------------------------------------ reading the form


def house_term(word):
    return word.startswith("house ") or word.startswith("lord of house ")


EXCLUDED = tuple(sorted(n for n, row in TRANSCRIPTION.items() if any(house_term(w) for w in row["day"] + row["night"])))
IN_SCOPE = tuple(n for n in sorted(TRANSCRIPTION) if n not in EXCLUDED)


def fixed_point(word):
    """'aries 10;00' -> 10; None when the word is not a fixed point."""

    parts = word.split()
    if len(parts) != 2 or parts[0] not in SIGN_NAMES or ";" not in parts[1]:
        return None
    degrees, minutes = parts[1].split(";")
    return 30 * SIGN_NAMES.index(parts[0]) + int(degrees) + F(int(minutes), 60)


def freeze_name(word):
    """The freeze's notation for a word of the form (for S1(a)'s comparison and the branch labels)."""

    if word in ("sun", "moon", "mars", "mercury", "jupiter", "venus", "saturn"):
        return word.capitalize()
    if word == "lagna":
        return "Lagna"
    if word == "lagna lord":
        return "LagnaLord"
    if word == "lord of the sun's sign":
        return "LordOfSunSign"
    if word == "lord of the moon's sign":
        return "LordOfMoonSign"
    if word.startswith("saham "):
        return "Saham" + word.split()[1]
    if word.startswith("lord of house "):
        return "LordOfHouse" + word.split()[-1]
    if word.startswith("house "):
        return "House" + word.split()[1]
    point = fixed_point(word)
    if point is not None:
        sign, rest = word.split()
        return sign.capitalize() + str(int(rest.split(";")[0]))
    raise ValueError(f"an unread word of the form: {word!r}")


def resolve(number, day_night, lagna_sign, sun_sign, moon_sign):
    """The three words of a formula, the lords resolved to planets (lower case)."""

    rule = EXCEPTION_RULES.get(number)
    if rule and DOMICILE[lagna_sign].lower() == rule[0]:
        return rule[1]
    lords = {"lagna lord": DOMICILE[lagna_sign].lower(), "lord of the sun's sign": DOMICILE[sun_sign].lower(),
             "lord of the moon's sign": DOMICILE[moon_sign].lower()}
    return tuple(lords.get(word, word) for word in TRANSCRIPTION[number][day_night])


# --------------------------------------------------------------------------------------------------------- the rule


def forward(start, end):
    return (F(end) - F(start)) % 360


def rule(a, b, c, structural):
    """[(value, sign added)], flags: the add-one rule as a forward-distance sum (ADR-0159 s9.2)."""

    a, b, c = F(a) % 360, F(b) % 360, F(c) % 360
    raw = (a - b + c) % 360
    flags = []
    if a == b:
        flags.append("DEGENERATE_ARC")
    if not structural and c in (a, b):
        flags.append("ENDPOINT")
    if structural:
        return [(raw, False)], flags
    if a == b:
        return ([(raw, False)] if c == b else [(raw, False), ((raw + 30) % 360, True)]), flags
    if forward(b, c) + forward(c, a) == forward(b, a):
        return [(raw, False)], flags
    return [((raw + 30) % 360, True)], flags


def sign_of(x):
    return int(math.floor(F(x) / 30)) % 12


def values_at(positions, day_night, signs=None):
    """{n: (freeze-notation terms, [(value, added)], flags, margin)} for the 45, from exact positions of the seven planets and the
    Lagna. margin: the least arc distance between the formula's terms over its value combinations (non-structural pairs)."""

    pos = {k: F(v) % 360 for k, v in positions.items()}
    signs = signs or {body: sign_of(pos[body]) for body in ("Lagna", "Sun", "Moon")}
    found = {}

    def one(number):
        if number in found:
            return found[number]
        words = resolve(number, day_night, signs["Lagna"], signs["Sun"], signs["Moon"])
        options = []
        for word in words:
            point = fixed_point(word)
            if point is not None:
                options.append([point])
            elif word.startswith("saham "):
                options.append(sorted({v for v, _added in one(int(word.split()[1]))[1]}))
            elif word == "lagna":
                options.append([pos["Lagna"]])
            else:
                options.append([pos[word.capitalize()]])
        structural = words[2] in words[:2]
        pairs, flags, margin = set(), set(), math.inf
        for a, b, c in product(*options):
            got, fl = rule(a, b, c, structural)
            pairs.update(got)
            flags.update(fl)
            gaps = [(a, b)] + ([] if structural else [(c, a), (c, b)])
            margin = min([margin] + [float(min((x - y) % 360, (y - x) % 360)) for x, y in gaps])
        found[number] = (tuple(freeze_name(w) for w in words), sorted(pairs), [f for f in FLAG_ORDER if f in flags], margin)
        return found[number]

    for number in IN_SCOPE:
        one(number)
    return {n: found[n] for n in IN_SCOPE}


# ------------------------------------------------------------------------------------------------- S1 and S6(a) inputs


def s1_charts():
    """S1(b): (k, positions, day_night), seeded. A quarter sweep the signs of the Lagna, the Sun and the Moon; a quarter random;
    a quarter on a half-degree grid; a quarter with the Lagna placed on a planet."""

    rng = random.Random(f"{SEED}:{LABEL}:s1")
    for k in range(S1_CHARTS):
        mode = k % 4
        if mode == 2:
            pos = {name: F(rng.randrange(720), 2) for name in INPUTS}
        else:
            pos = {name: F(rng.random() * 360.0) for name in INPUTS}
        if mode == 0:
            q = k // 4
            pos["Lagna"] = F(30 * (q % 12) + rng.random() * 30.0)
            pos["Sun"] = F(30 * ((q // 12) % 12) + rng.random() * 30.0)
            pos["Moon"] = F(30 * ((q // 144) % 12) + rng.random() * 30.0)
        if mode == 3:
            pos["Lagna"] = pos[rng.choice(PLANETS)]
        yield k, pos, rng.choice(("day", "night"))


def s1_line(k, number, values, flags):
    return f"{k}:{number}:{','.join(fs(v) for v in values)}:{','.join(flags)}\n"


def s1_digests():
    """SHA-256 of every chart's 45 lines (values sorted, flags in order), whole and per chunk of S1_CHUNK charts."""

    whole, chunks, chunk = hashlib.sha256(), [], hashlib.sha256()
    for k, pos, day_night in s1_charts():
        for number, (_terms, pairs, flags, _margin) in values_at(pos, day_night).items():
            line = s1_line(k, number, sorted({v for v, _a in pairs}), flags).encode()
            whole.update(line)
            chunk.update(line)
        if (k + 1) % S1_CHUNK == 0:
            chunks.append(chunk.hexdigest())
            chunk = hashlib.sha256()
    return {"charts": S1_CHARTS, "sha256": whole.hexdigest(), "chunks": chunks}


def covered_signs(center, radius):
    low, high = F(center) - F(radius), F(center) + F(radius)
    if high - low >= 360:
        return list(range(12))
    return sorted({int(math.floor(x / 30)) % 12 for x in [low, high] + [F(30 * k) for k in range(-12, 25) if low <= 30 * k <= high]})


def s6_boxes():
    """S6(a): seeded boxes (centers, radii, day-or-night set) and their samples (positions, day or night), the signs of each sample
    from its own positions. Some boxes put the Lagna, or one planet, near another input, so that each surface is straddled."""

    rng = random.Random(f"{SEED}:{LABEL}:s6")
    planet_radii = [F(0), F(1, 10**6), F(1, 100), F(1, 2), F(2), F(5)]
    lagna_radii = [F(0), F(1, 100), F(1), F(5), F(20), F(60)]
    for k in range(S6_BOXES):
        centers = {name: F(rng.random() * 360.0) for name in INPUTS}
        radii = {name: rng.choice(planet_radii) for name in PLANETS}
        radii["Lagna"] = rng.choice(lagna_radii)
        roll = rng.random()
        if roll < 0.3:
            other = rng.choice(PLANETS)
            centers["Lagna"] = (centers[other] + F(rng.uniform(-1.0, 1.0)) * (radii["Lagna"] + radii[other])) % 360
        elif roll < 0.5:
            x, y = rng.sample(PLANETS, 2)
            centers[x] = (centers[y] + F(rng.uniform(-1.0, 1.0)) * (radii[x] + radii[y])) % 360
        nights = rng.choice((("day",), ("night",), ("day", "night")))
        samples = []
        for j in range(10):
            pos = {}
            for name in INPUTS:
                if j == 0:
                    t = F(0)
                elif j in (1, 2):
                    t = F(1 if j == 1 else -1)
                else:
                    t = F(rng.uniform(-1.0, 1.0))
                pos[name] = (centers[name] + t * radii[name]) % 360
            samples.append(pos)
        for x, y in [(a, b) for i, a in enumerate(INPUTS) for b in INPUTS[i + 1:]]:
            gap = (centers[y] - centers[x] + 180) % 360 - 180
            if abs(gap) <= radii[x] + radii[y]:
                meet = (centers[x] + gap * radii[x] / (radii[x] + radii[y])) % 360 if radii[x] + radii[y] else centers[x]
                pos = dict(samples[0])
                pos[x], pos[y] = meet, meet
                samples.append(pos)
        signs = {body: covered_signs(centers[body], radii[body]) for body in ("Lagna", "Sun", "Moon")}
        yield k, centers, radii, nights, signs, [(pos, rng.choice(nights)) for pos in samples]


# ------------------------------------------------------------------------------------------------------------ holdout


def births():
    return aspect_validator.births(seed=SEED, label=LABEL)


def scan_points(low, high):
    count = max(MIN_SAMPLES, math.ceil((high - low) / STEP_DAYS))
    return [low + (high - low) * k / count for k in range(count + 1)]


def annual_at(u, latitude, longitude):
    rising = annual_validator.ascendant(u, latitude, longitude)
    where = {name: annual_validator.planet(u, body) for name, body in aspect_validator.BODIES.items()}
    return rising, where, annual_validator.day_night(where["Sun"], rising)


def sample(u, latitude, longitude):
    rising, where, day_night = annual_at(u, latitude, longitude)
    pos = {**{name: F(value) for name, value in where.items()}, "Lagna": F(rising)}
    found = values_at(pos, day_night)
    return {"u": u, "day_night": day_night, "lagna": sign_of(rising), "sun": sign_of(where["Sun"]),
            "moon": sign_of(where["Moon"]),
            "sahams": {str(n): ["|".join(terms), [[fs(v), added] for v, added in pairs]]
                       for n, (terms, pairs, _flags, _margin) in found.items()}}


def interval(case):
    birth, years, half = case["birth"], case["years"], case["half_width_seconds"] / 86400.0
    finder = annual_validator.finder
    central = finder.independent_return(birth, years)
    low = finder.independent_return(birth - half, years, near=central - half)
    high = finder.independent_return(birth + half, years, near=central + half)
    return central, low, high


def expected(case):
    central, low, high = interval(case)
    lat, lon = case["latitude"], case["longitude"]
    rising, where, day_night = annual_at(central, lat, lon)
    pos = {**{name: F(value) for name, value in where.items()}, "Lagna": F(rising)}
    at = values_at(pos, day_night)
    margins = {"signs": min(annual_validator.cusp_distance(x) for x in (rising, where["Sun"], where["Moon"])),
               "horizon": annual_validator.cusp_distance((where["Sun"] - rising) % 360.0, 180.0)}
    return {**case, "return": central, "return_low": low, "return_high": high, "margins": margins,
            "central": {"day_night": day_night,
                        "sahams": {str(n): {"terms": list(terms), "values": [fs(v) for v, _a in pairs], "flags": flags,
                                            "margin": margin}
                                   for n, (terms, pairs, flags, margin) in at.items()}},
            "scan": [sample(u, lat, lon) for u in scan_points(low, high)]}


def local_of(jd):
    """The nearest whole hour UT to jd: (its Julian Day, its local string in UTC)."""

    whole = (math.floor((jd + 0.5) * 24.0 + 0.5)) / 24.0 - 0.5
    year, month, day, hours = swe.revjul(whole + 1e-9, swe.GREG_CAL)
    hour = int(math.floor(hours + 1e-6))
    return swe.julday(year, month, day, hour, swe.GREG_CAL), f"{year:04d}-{month:02d}-{day:02d}T{hour:02d}:00:00"


def construction_case(spec, jd, index):
    whole, local = local_of(jd)
    return {"index": index, "label": spec["id"], "local": local, "birth": whole, "years": spec["completed_years"],
            "latitude": spec["latitude"], "longitude": spec["longitude"], "precision": spec["precision"],
            "half_width_seconds": annual_validator.HALF_WIDTH[spec["precision"]], "certainty": spec["certainty"]}


def scan_of(case):
    _central, low, high = interval(case)
    return [annual_at(u, case["latitude"], case["longitude"]) for u in scan_points(low, high)]


def sun_entry(year, target):
    """The instant the validator's sidereal Sun reaches `target` degrees in `year` (bisection to 1e-9 day)."""

    lo, hi = swe.julday(year, 1, 1, 0.0, swe.GREG_CAL), swe.julday(year, 12, 31, 0.0, swe.GREG_CAL)
    step = lo
    while step < hi:
        a, b = annual_validator.planet(step, swe.SUN), annual_validator.planet(step + 5.0, swe.SUN)
        if (target - a) % 360 < (b - a) % 360:
            lo, hi = step, step + 5.0
            break
        step += 5.0
    while hi - lo > 1e-9:
        mid = (lo + hi) / 2
        if (annual_validator.planet(mid, swe.SUN) - annual_validator.planet(lo, swe.SUN)) % 360 < (target - annual_validator.planet(lo, swe.SUN)) % 360:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def constructions():
    """S6(d): X1 to X3 as freeze.json fixes their search."""

    specs = {item["id"]: item for item in json.loads(FREEZE.read_text(encoding="utf-8"))["constructions"]}
    found = []
    x1 = specs["X1"]
    start = swe.julday(2000, 3, 1, 0.0, swe.GREG_CAL)
    for k in range(x1["steps"]):
        case = construction_case(x1, start + k / 24.0, 100)
        if {night for _r, _w, night in scan_of(case)} == {"day", "night"}:
            found.append(case)
            break
    x2 = specs["X2"]
    start = swe.julday(2000, 6, 1, 0.0, swe.GREG_CAL)
    for k in range(x2["steps"]):
        case = construction_case(x2, start + k / 24.0, 101)
        signs = {sign_of(rising) for rising, _w, _n in scan_of(case)}
        if len(signs) >= 2 and signs & {0, 3, 7} and signs - {0, 3, 7}:
            found.append(case)
            break
    x3 = specs["X3"]
    for year in range(x3["years_searched"][0], x3["years_searched"][1] + 1):
        case = construction_case(x3, sun_entry(year, 120.0), 102)
        if {night for _r, _w, night in scan_of(case)} == {"day"}:
            found.append(case)
            break
    if [c["label"] for c in found] != ["X1", "X2", "X3"]:
        raise RuntimeError(f"a construction was not found: {[c['label'] for c in found]}")
    return found


def independent_results():
    return {"s1": s1_digests(), "births": [expected(case) for case in births()],
            "constructed": [expected(case) for case in constructions()]}


# ------------------------------------------------------------------------------------------------------------ compare


def within(value, center, radius):
    gap = (F(value) - F(center)) % 360
    return min(gap, 360 - gap) <= F(radius)


def contained(state, day_night, terms, value, added):
    return any(day_night in b.day_night and (b.minuend, b.subtrahend, b.addend) == tuple(terms) and b.add_one == added and
               within(value, b.center, b.radius) for b in state.branches)


def check_scan(component, item, label):
    failures = []
    states = {s.number: s for s in component.states}
    for s in states.values():
        if s.state == "UNKNOWN" and not s.reason:
            failures.append(f"{label}: saham {s.number} UNKNOWN without a reason")
    for point in item["scan"]:
        for n, (terms, pairs) in point["sahams"].items():
            s = states[int(n)]
            if s.state == "UNKNOWN":
                continue
            for value, added in pairs:
                if not contained(s, point["day_night"], terms.split("|"), F(value), added):
                    failures.append(f"{label}: saham {n} at {point['u']} ({point['day_night']}, {terms}, {value}) leaves "
                                    f"its {s.state} enclosures")
    return failures


def compare(results):
    """The production module against the references (imported only here, after the references are computed)."""

    from engine.evidence.entity import (  # noqa: PLC0415 - SUBJECT
        ChartCandidate, DataClass, EntityKind, OriginCertainty, OriginMoment, Person, RecordProvenance, Shape)
    from engine.evidence.store import EntityStore  # noqa: PLC0415
    from engine.varshaphal import record  # noqa: PLC0415
    from engine.varshaphal import saham as sh  # noqa: PLC0415
    from engine.varshaphal.store import VarshaphalStore  # noqa: PLC0415

    failures = []
    if dict(record.RATE_BOUNDS) != P1_RATE_BOUNDS or record.ETA != P1_ETA:
        failures.append("P1's rate bounds or ETA differ from the validator's statement")
    if tuple(sh.SAHAMS) != IN_SCOPE or tuple(sorted(sh.EXCLUDED)) != EXCLUDED:
        failures.append("the engine's scope differs from the transcription's")
    whole = hashlib.sha256()
    for k, pos, day_night in s1_charts():
        for v in sh.evaluate(pos, day_night):
            whole.update(s1_line(k, v.number, v.values, v.flags).encode())
    if whole.hexdigest() != results["s1"]["sha256"]:
        failures.append("S1(b): the engine's 45 values differ from the validator's on the seeded charts")
    counts = {"STABLE": 0, "BRANCHED": 0, "UNKNOWN": 0}
    provenance = RecordProvenance(source="synthetic holdout", method="ADR-0159 s9.9", schema_version="v1")
    with tempfile.TemporaryDirectory(prefix="saham_") as folder:
        entities = EntityStore(Path(folder) / "h0.sqlite")
        store = VarshaphalStore(Path(folder) / "varshaphal.sqlite")
        try:
            for item in results["births"] + results["constructed"]:
                chart = ChartCandidate(label="natal", origin=OriginMoment(
                    local_datetime=item["local"], timezone="UTC", timezone_source="synthetic fixture",
                    latitude=item["latitude"], longitude=item["longitude"], precision=item["precision"]),
                    origin_certainty=OriginCertainty(item["certainty"]), provenance=provenance)
                owner = entities.persist(Person(
                    kind=EntityKind.PERSON, shape=Shape.ORIGIN, charts=(chart,), applicable_domains=("synthetic",),
                    applicable_systems=("parashari",), provenance=provenance, data_class=DataClass.SYNTHETIC))
                binding = record.bind(store, entities, owner, 1, "natal")
                base = record.issue(store, entities, binding.identity, item["years"], record.VARSHAPHAL_TAJIKA)
                component = sh.issue_component(store, entities, base.identity)
                for s in component.states:
                    counts[s.state] += 1
                failures += check_scan(component, item, f"birth {item['index']}")
        finally:
            store.close()
            entities.close()
    return failures, counts


def main():
    swe.set_ephe_path(str(ROOT))
    results = independent_results()
    if "--references" in sys.argv[1:]:
        print(json.dumps({"engine_imported": any(name.split(".")[0] == "engine" for name in sys.modules),
                          "seed": SEED, "results": results}))
        return 0
    failures, counts = compare(results)
    print("=" * 60)
    print("INDEPENDENT SAHAM VALIDATION")
    print("=" * 60)
    print(f"S1(b) charts          : {results['s1']['charts']} x {len(IN_SCOPE)}")
    print(f"Births cross-checked  : {len(results['births'])} holdout, {len(results['constructed'])} constructed; samples "
          f"{sum(len(b['scan']) for b in results['births'] + results['constructed'])}")
    print(f"Component states      : {counts}")
    if failures:
        print(f"FAILURES: {len(failures)}; first: {failures[:4]}")
        print("RESULT: FAIL")
        return 1
    print()
    print("RESULT: ALL INDEPENDENT SAHAM CASES PASSED")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    sys.exit(main())
