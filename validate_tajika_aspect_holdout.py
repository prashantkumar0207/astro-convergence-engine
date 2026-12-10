"""Independent TAJIKA_ASPECT_V1 validator (ADR-0155 s5.8: A1 to A4 and A6's references; s5.9's holdout).

The expected values below import nothing from engine. They are built by routes other than the engine's constants and the freeze
derivation's:
- the N3 rule from the transcription's T3 table rows (points - multiplier * f / divisor), with Samarasimha's two rows in place of the
  sextiles, as D7 ratifies; N1 from T2's constants and N2 from T4's formulas, for the controls and printed 177's example;
- the places, their kinds and Samarasimha's values from T1; the orbs from T7; the perfected limit from T9;
- the configuration from the longitude difference (lT - lS) mod 360 and the sign count, not the degrees within the signs;
- the value enclosure from the value at the interval's ends and at each band edge inside it (the value just after an edge, attained,
  and the limit just before it).
Positions and returns come from VARSHA_RECORD_V1's independent validator, which imports nothing from engine either. Speeds are Swiss
Ephemeris's reported sidereal speeds (Lahiri), the quantity the base stores, read here directly. The enclosures are checked by this
file's own statement of ADR-0155 s5.5's formulas, with its own copies of the bounds.

    python validate_tajika_aspect_holdout.py               # compare the production module with the references
    python validate_tajika_aspect_holdout.py --references   # JSON of the independent results; the engine is never imported
"""

import hashlib
import json
import math
import sys
import tempfile
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import swisseph as swe  # noqa: E402

import validate_varsha_record_holdout as annual_validator  # noqa: E402

#: ADR-0155 s5.9: the full SHA of the commit that froze the design.
SEED = "030e8e7e7d7c480d82689e413f8705bf354601a5"
LABEL = "tajika-aspect"
BIRTHS = 24
#: ADR-0150 s3.4 and s3.6 as stated there (asserted equal to P1's constants when the engine is compared).
P1_RATE_BOUNDS = {"Sun": 1.10, "Moon": 16.0, "Mars": 1.0, "Mercury": 2.6, "Jupiter": 0.30, "Venus": 1.6, "Saturn": 0.16}
P1_ETA = 1e-6
#: ADR-0155 s5.7's table, as stated there (asserted equal to the engine's when it is compared).
ACCELERATION = {"Sun": F("0.064"), "Moon": F("7.8"), "Mars": F("0.11"), "Mercury": F("2.8"), "Jupiter": F("1.6"),
                "Venus": F("0.32"), "Saturn": F("1.1")}
DEPARTURE = {"Sun": F("0.0001"), "Moon": F("0.0099"), "Mars": F("0.00026"), "Mercury": F("0.12"), "Jupiter": F("0.0063"),
             "Venus": F("0.0014"), "Saturn": F("0.00059")}
#: ADR-0155 s5.3: ACE conventions, not source values.
STATION = F(1, 60)
RELATIVE = F(1, 60)
#: ADR-0155 s5.8 A6(c).
LONGITUDE_MARGIN = 0.01
SPEED_MARGIN = 1e-4
#: A6(b): the Moon moves at most 0.05 degree between samples (its absolute rate is under P1's 16 degrees a day).
STEP_DAYS = 0.05 / 16.0
WITNESS = ROOT / "reports" / "tajika_aspect_v1" / "witness" / "transcription_claude.json"
FREEZE = ROOT / "reports" / "tajika_aspect_v1" / "freeze.json"
PLANETS = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
BODIES = {"Sun": swe.SUN, "Moon": swe.MOON, "Mars": swe.MARS, "Mercury": swe.MERCURY, "Jupiter": swe.JUPITER,
          "Venus": swe.VENUS, "Saturn": swe.SATURN}
SPEED_FLAGS = swe.FLG_SWIEPH | swe.FLG_SPEED | swe.FLG_SIDEREAL
#: The reasons with which the module withholds every value of a planet's outputs (no at-recorded value is then claimed).
PLANET_FAILURES = ("the base could not", "the recorded speed", "the recorded return")


def build_tables():
    claude = json.loads(WITNESS.read_text(encoding="utf-8"))
    t1 = claude["T1_places"]
    places = {int(p): F(v) for p, v in t1["samarasimha_value"].items()}
    kinds = {int(p): k for p, k in t1["kind"].items()}
    if set(places) != set(kinds) or set(places) & {int(p) for p in t1["no_aspect_places"]} or \
            set(places) | {int(p) for p in t1["no_aspect_places"]} != set(range(1, 13)):
        raise SystemExit("T1: the places with and without aspect do not partition the twelve")
    t3 = claude["T3_tuka_table"]
    if t3["columns"] != ["remainder", "multiplier", "divisor", "points"]:
        raise SystemExit("T3: unexpected columns")
    rows = {int(r): (F(m), F(dv), F(p)) for r, m, dv, p in t3["rows"]}
    vamana = dict(rows)
    for r, m, dv, p in t3["samarasimha_rows"]:
        rows[int(r)] = (F(m), F(dv), F(p))
    if set(rows) | {int(r) for r in t3["remainders_without_row"]} != set(range(12)):
        raise SystemExit("T3: the rows and the remainders without a row do not cover the twelve")
    n1 = [F(c) for c in claude["T2_n1_constants"]["by_remainder"]]
    orbs = {p: F(v) for p, v in claude["T7_orbs"]["degrees"].items()}
    perfected = F(claude["T9_itthashala"]["perfected_limit_degrees"])
    return {"places": places, "kinds": kinds, "rows": rows, "vamana_rows": vamana, "n1": n1, "orbs": orbs,
            "perfected": perfected}


TABLES = build_tables()
#: printed 273 to 275 (T12): the swifter ahead by one degree.
ISARAPHA_DEGREE = F(1)


# ------------------------------------------------------------------------------------------------------------ rules


def sign(x):
    return int(F(x) // 30)


def within(x):
    x = F(x)
    return x - 30 * sign(x)


def rule_value(r, f, rows=None):
    """points - multiplier * f / divisor for a remainder with a row; 0 for one without."""

    rows = TABLES["rows"] if rows is None else rows
    if r not in rows:
        return F(0)
    multiplier, divisor, points = rows[r]
    return points - multiplier * f / divisor


def n3(d, rows=None):
    d = F(d) % 360
    r = int(d // 30)
    return r, d - 30 * r, rule_value(r, d - 30 * r, rows)


def n1(d):
    """T2: C[r] + (C[r+1] - C[r]) f / 30, with C[12] = C[0] (Samjnatantra 2.11 to 12)."""

    d = F(d) % 360
    r = int(d // 30)
    f = d - 30 * r
    c = TABLES["n1"]
    return c[r] + (c[(r + 1) % 12] - c[r]) * f / 30


def n2(d):
    """T4: Balabhadra's easy method, each remainder's formula as transcribed."""

    d = F(d) % 360
    r = int(d // 30)
    f = d - 30 * r
    if r in (0, 6):
        return 2 * (30 - f)
    if r == 1:
        return f / 2
    if r == 2:
        return f / 2 + 15
    if r == 3:
        return f / 2 + 30
    if r == 4:
        return (30 - f) + (30 - f) / 2
    if r in (5, 11):
        return 2 * f
    if r == 7:
        return f + f / 2
    return (330 - d) / 2


def place(la, lb):
    return (sign(F(lb) % 360) - sign(F(la) % 360)) % 12 + 1


def aspect_point(la, lb):
    la, lb = F(la) % 360, F(lb) % 360
    d = (lb - la) % 360
    r, f, value = n3(d)
    p = place(la, lb)
    return {"d": d, "remainder": r, "f": f, "value": value, "place": p, "kind": TABLES["kinds"].get(p),
            "place_value": TABLES["places"].get(p), "remainder_place": "same" if r == p - 1 else "differs"}


def o1(planet, la, lb):
    la, lb = F(la) % 360, F(lb) % 360
    if place(la, lb) not in TABLES["places"]:
        return "NONE"
    return "FULL" if abs(within(lb) - within(la)) <= TABLES["orbs"][planet] else "MIDDLING"


def configuration(pa, la, va, pb, lb, vb):
    """s5.1 and s5.3, by the difference (lT - lS) mod 360 and the sign count."""

    la, lb, va, vb = F(la) % 360, F(lb) % 360, F(va), F(vb)
    reasons = []
    if abs(abs(va) - abs(vb)) < RELATIVE:
        reasons.append("equal_speeds")
    if abs(va) < STATION:
        reasons.append(f"station:{pa}")
    if abs(vb) < STATION:
        reasons.append(f"station:{pb}")
    if reasons:
        return {"planet_a": pa, "planet_b": pb, "value": "NO_RESULT", "label": "NO_RESULT", "swifter": None, "slower": None,
                "reasons": reasons, "x": None, "y": None, "strength": None}
    if abs(va) > abs(vb):
        s, ls, vs, t, lt, vt = pa, la, va, pb, lb, vb
    else:
        s, ls, vs, t, lt, vt = pb, lb, vb, pa, la, va
    orb = TABLES["orbs"][s]
    k = (sign(lt) - sign(ls)) % 12
    x = ((lt - ls) % 360 - 30 * k + 180) % 360 - 180
    reason = ""
    if k + 1 in TABLES["places"]:
        y = None
        if x > 0 and vs < 0:
            label, reason = "NONE", "retrograde swifter behind"
        elif 0 <= x <= TABLES["perfected"]:
            label = "ITTHASALA_PERFECTED"
        elif 0 < x <= orb:
            label = "ITTHASALA_ONGOING"
        elif x > 0:
            label = "ITTHASALA_FUTURE"
        elif x > -ISARAPHA_DEGREE:
            label = "ITTHASALA_PASSING"
        elif x >= -orb:
            label = "ISARAPHA"
        else:
            label = "NONE"
    else:
        y, x = 30 + x, None
        if 0 < y <= orb and vs < 0:
            label, reason = "NONE", "retrograde swifter behind"
        elif 0 < y <= orb:
            label = "ITTHASALA_CROSS_SIGN"
        else:
            label = "NONE"
    strength = None
    if label in ("ITTHASALA_PERFECTED", "ITTHASALA_ONGOING"):
        strength = 20 * (orb - x) / orb
    elif label == "ISARAPHA":
        strength = 20 * (-x) / orb
    value = f"{label};{s}" + (";slower_retrograde" if label.startswith("ITTHASALA") and vt < 0 else "")
    return {"planet_a": pa, "planet_b": pb, "value": value, "label": label, "swifter": s, "slower": t,
            "reasons": [reason] if reason else [], "x": x, "y": y, "strength": strength}


def value_range(low, high):
    """(remainders, infimum, attained, supremum, attained) of the N3 value over d in the closed [low, high], high - low < 360:
    the value at both ends, and at each band edge e inside (low, high] the value at e (attained) and the limit as d rises to e
    (not attained: each band owns [start, end))."""

    low, high = F(low), F(high)
    candidates = [(n3(low)[2], True), (n3(high)[2], True)]
    remainders = {n3(low)[0], n3(high)[0]}
    edge = 30 * (math.floor(low / 30) + 1)
    while edge <= high:
        before = int((edge - 30) % 360 // 30)
        candidates += [(n3(edge)[2], True), (rule_value(before, F(30)), False)]
        remainders |= {before, n3(edge)[0]}
        edge += 30
    inf = min(v for v, _ in candidates)
    sup = max(v for v, _ in candidates)
    return (sorted(remainders), inf, any(a for v, a in candidates if v == inf), sup,
            any(a for v, a in candidates if v == sup))


# ------------------------------------------------------------------------------------------------------------- cases


def fs(value):
    value = F(value)
    return f"{value.numerator}/{value.denominator}" if value.denominator != 1 else str(value.numerator)


def opt(value):
    return None if value is None else fs(value)


def nearest_floats(x):
    x = F(x)
    f = float(x)
    below = f if F(f) < x else math.nextafter(f, -math.inf)
    above = f if F(f) > x else math.nextafter(f, math.inf)
    return below, above


def spec(value):
    """An input written exactly: ("float", hex) for a float, ("exact", n/d) otherwise."""

    return ["float", value.hex()] if isinstance(value, float) else ["exact", fs(value)]


def exact_input(item):
    kind, text = item
    return F(float.fromhex(text)) if kind == "float" else F(text)


def config_record(c):
    return {"value": c["value"], "label": c["label"], "swifter": c["swifter"], "slower": c["slower"], "reasons": c["reasons"],
            "x": opt(c["x"]), "y": opt(c["y"]), "strength": opt(c["strength"])}


def a1_cases():
    """s5.8 A1: d = j/64 for j in 0 to 23039; 30k and its two neighbouring floats; the largest float below 360."""

    grid = [fs(n3(F(j, 64))[2]) for j in range(23040)]
    edges = []
    for k in range(12):
        for x in (float(30 * k), math.nextafter(float(30 * k), -math.inf), math.nextafter(float(30 * k), math.inf)):
            edges.append({"aspected": x.hex(), **{key: fs(v) if isinstance(v, F) else v for key, v in aspect_point(0, x).items()
                                                  if key in ("d", "remainder", "f", "value", "place", "remainder_place")}})
    top = math.nextafter(360.0, -math.inf)
    edges.append({"aspected": top.hex(), **{key: fs(v) if isinstance(v, F) else v for key, v in aspect_point(0, top).items()
                                            if key in ("d", "remainder", "f", "value", "place", "remainder_place")}})
    # The aspecting planet away from 0: each place with each remainder it can meet, both orders of the degrees.
    pairs = []
    for sa in range(12):
        for sb in range(12):
            for wa, wb in ((F(7, 2), F(41, 2)), (F(41, 2), F(7, 2))):
                la, lb = 30 * sa + wa, 30 * sb + wb
                point = aspect_point(la, lb)
                pairs.append({"aspecting": fs(la), "aspected": fs(lb),
                              **{k: fs(v) if isinstance(v, F) else v for k, v in point.items()},
                              "o1": {p: o1(p, la, lb) for p in PLANETS}})
    intervals = []
    for index in range(240):
        data = hashlib.sha256(f"{SEED}:tajika-aspect-interval:{index}".encode()).digest()
        low = 360.0 * int.from_bytes(data[:8], "big") / 2 ** 64
        high = low + (40.0 if index % 3 else 400.0 / 9) * int.from_bytes(data[8:16], "big") / 2 ** 64
        rem, inf, inf_a, sup, sup_a = value_range(F(low), F(high))
        intervals.append({"low": low.hex(), "high": high.hex(), "remainders": rem, "infimum": fs(inf), "infimum_attained": inf_a,
                          "supremum": fs(sup), "supremum_attained": sup_a})
    for k in range(12):  # intervals ending and starting exactly at band edges
        for low, high in ((F(30 * k - 5), F(30 * k)), (F(30 * k), F(30 * k + 5)), (F(30 * k), F(30 * k + 30))):
            rem, inf, inf_a, sup, sup_a = value_range(low, high)
            intervals.append({"low": float(low).hex(), "high": float(high).hex(), "remainders": rem, "infimum": fs(inf),
                              "infimum_attained": inf_a, "supremum": fs(sup), "supremum_attained": sup_a})
    return {"grid": grid, "edges": edges, "pairs": pairs, "intervals": intervals}


def a2_cases(freeze):
    """s5.8 A2: the rows in force at f = 0 to 29 and 30 - 2^-40; the known values; the known configurations."""

    rows = []
    for r in sorted(TABLES["rows"]):
        multiplier, divisor, points = TABLES["rows"][r]
        for f in [F(j) for j in range(30)] + [30 - F(1, 2 ** 40)]:
            rows.append({"d": fs(30 * r + f), "remainder": r, "value": fs(points - multiplier * f / divisor)})
    values = []
    for item in freeze["known_values"]:
        point = aspect_point(F(item["aspecting"]), F(item["aspected"]))
        mine = {"d": fs(point["d"]), "f": fs(point["f"]), "r": point["remainder"], "value": fs(point["value"])}
        stated = {k: item[k] for k in mine}
        values.append({"label": item["label"], "aspecting": item["aspecting"], "aspected": item["aspected"], **mine,
                       "agrees_with_freeze": mine == stated,
                       **({"n2_value": fs(n2(point["d"])), "n2_agrees": fs(n2(point["d"])) == item["n2_value"]}
                          if "n2_value" in item else {})})
    configurations = []
    for item in freeze["known_configurations"]:
        c = configuration(item["a"], F(item["longitude_a"]), F(item["speed_a"]), item["b"], F(item["longitude_b"]),
                          F(item["speed_b"]))
        mine = config_record(c)
        agrees = (mine["value"], mine["x"], mine["y"], mine["strength"]) == \
            (item["value"], item["x"], item["y"], item["strength"]) and place(F(item["longitude_a"]),
                                                                               F(item["longitude_b"])) == item["place_a_to_b"]
        configurations.append({"example": item["label"], "a": item["a"], "b": item["b"],
                               "inputs": [item["longitude_a"], item["speed_a"], item["longitude_b"], item["speed_b"]],
                               **mine, "agrees_with_freeze": agrees})
    return {"rows": rows, "values": values, "configurations": configurations}


def config_case(name, pa, la, va, pb, lb, vb, intended=None):
    c = configuration(pa, F(la), F(va), pb, F(lb), F(vb))
    if intended is not None and c["value"] != intended:
        raise SystemExit(f"constructed case {name}: the validator gives {c['value']}, the freeze's text {intended}")
    return {"name": name, "inputs": [pa, spec(la), spec(va), pb, spec(lb), spec(vb)], **config_record(c)}


def partner(planet):
    return PLANETS[(PLANETS.index(planet) + 1) % 7]


def a3_cases():
    """s5.8 A3: orb membership at equality and the next float, for every planet as swifter; O1 likewise; the limits."""

    cases, o1_cases = [], []
    for s in PLANETS:
        t = partner(s)
        orb = TABLES["orbs"][s]
        fast, slow = F(2), F(1, 2)
        ls = 33.0  # sign 1, degree 3
        lt = ls + 90 + float(orb)
        cases.append(config_case(f"{s} x=orb", s, ls, fast, t, lt, slow, f"ITTHASALA_ONGOING;{s}"))
        cases.append(config_case(f"{s} x>orb", s, ls, fast, t, math.nextafter(lt, math.inf), slow, f"ITTHASALA_FUTURE;{s}"))
        ls = 50.0  # sign 1, degree 20
        lt = ls + 90 - float(orb)
        cases.append(config_case(f"{s} x=-orb", s, ls, fast, t, lt, slow, f"ISARAPHA;{s}"))
        cases.append(config_case(f"{s} x<-orb", s, ls, fast, t, math.nextafter(lt, -math.inf), slow, f"NONE;{s}"))
        ls = 59.0  # sign 1, degree 29: the slower in the next sign, not by place
        lt = ls + float(orb)
        cases.append(config_case(f"{s} y=orb", s, ls, fast, t, lt, slow, f"ITTHASALA_CROSS_SIGN;{s}"))
        cases.append(config_case(f"{s} y>orb", s, ls, fast, t, math.nextafter(lt, math.inf), slow, f"NONE;{s}"))
        # The slower given first: the swifter is found by speed, not by order.
        cases.append(config_case(f"{s} x=orb, slower first", t, 33.0 + 90 + float(orb), slow, s, 33.0, fast,
                                 f"ITTHASALA_ONGOING;{s}"))
        for la, lb, intended in ((10.0, 130.0 + float(orb), "FULL"), (10.0, math.nextafter(130.0 + float(orb), math.inf),
                                                                       "MIDDLING"),
                                 (25.0, 145.0 - float(orb), "FULL"), (25.0, math.nextafter(145.0 - float(orb), -math.inf),
                                                                      "MIDDLING")):
            found = o1(s, F(la), F(lb))
            if found != intended:
                raise SystemExit(f"O1 {s}: the validator gives {found}, the freeze's text {intended}")
            o1_cases.append({"planet": s, "aspecting": la.hex(), "aspected": lb.hex(), "value": found,
                             "other_planet": t, "other_value": o1(t, F(la), F(lb))})
    s, t = "Moon", "Saturn"
    for name, c in (("1/120", TABLES["perfected"]), ("-1", F(-1)), ("0", F(0))):
        below, above = nearest_floats(F(100) + 180 + c)
        for tag, lt in (("exact", F(100) + 180 + c), ("below", below), ("above", above)):
            cases.append(config_case(f"x={name} {tag}", s, F(100), F(13), t, lt, F(1, 16)))
    return {"configurations": cases, "o1": o1_cases}


def a4_cases():
    """s5.8 A4: retrograde and station."""

    s, t = "Mars", "Jupiter"
    cases = [
        config_case("retrograde swifter behind, by place", s, F(40), F(-2), t, F(40 + 120 + 5), F(1, 2), f"NONE;{s}"),
        config_case("retrograde swifter behind, across signs", s, F(58), F(-2), t, F(63), F(1, 2), f"NONE;{s}"),
        config_case("retrograde swifter ahead", s, F(48), F(-2), t, F(40 + 120), F(1, 2), f"ISARAPHA;{s}"),
        config_case("retrograde swifter at x = 0", s, F(40), F(-2), t, F(160), F(1, 2), f"ITTHASALA_PERFECTED;{s}"),
        config_case("retrograde slower ahead", s, F(40), F(2), t, F(165), F(-1, 2),
                    f"ITTHASALA_ONGOING;{s};slower_retrograde"),
        config_case("retrograde slower, isarapha (no flag)", s, F(48), F(2), t, F(160), F(-1, 2), f"ISARAPHA;{s}"),
        config_case("equal speeds", s, F(40), F(1), t, F(165), F(1), "NO_RESULT"),
        config_case("equal absolute speeds, opposite directions", s, F(40), F(1), t, F(165), F(-1), "NO_RESULT"),
        config_case("station at 1/60 exactly", s, F(40), F(1), t, F(165), STATION, f"ITTHASALA_ONGOING;{s}"),
        config_case("station below 1/60", s, F(40), F(1), t, F(165), nearest_floats(STATION)[0], "NO_RESULT"),
        config_case("retrograde station below 1/60", s, F(40), F(1), t, F(165), -nearest_floats(STATION)[0], "NO_RESULT"),
        config_case("relative speed 1/60 exactly", s, F(40), 1 + RELATIVE, t, F(165), F(1), f"ITTHASALA_ONGOING;{s}"),
        config_case("relative speed below 1/60", s, F(40), nearest_floats(1 + RELATIVE)[0], t, F(165), F(1), "NO_RESULT"),
        config_case("two stations", s, F(40), F(0), t, F(165), F(1, 100), "NO_RESULT"),
        config_case("equal longitudes", s, F(123), F(2), t, F(123), F(1, 2), f"ITTHASALA_PERFECTED;{s}"),
    ]
    return {"configurations": cases}


# ---------------------------------------------------------------------------------------------------------- holdout


def digest(label, index, seed=SEED):
    return hashlib.sha256(f"{seed}:{label}:{index}".encode()).digest()


def births(seed=SEED, label=LABEL):
    """ADR-0150 s4's rules, drawn from the seed as P2 draws them (validate_tajika_dignity_holdout.births)."""

    found = []
    for index in range(BIRTHS):
        data = digest(label, index, seed)
        part = [int.from_bytes(data[8 * k:8 * k + 8], "big") / 2 ** 64 for k in range(4)]
        years = 1 + min(118, int(part[0] * 119))
        latitude = -60.0 + 120.0 * part[1]
        longitude = -180.0 + 360.0 * part[2]
        last = annual_validator.DOMAIN_END - (years + 1) * annual_validator.MEAN_SIDEREAL_YEAR - 3.0
        instant = annual_validator.FIRST_BIRTH + part[3] * (last - annual_validator.FIRST_BIRTH)
        precision = annual_validator.PRECISIONS[index % 3]
        year, month, day, hours = swe.revjul(instant, swe.GREG_CAL)
        seconds = int(hours * 3600.0)
        hour, minute, second = seconds // 3600, seconds % 3600 // 60, seconds % 60
        if precision != "second":
            second = 0
        if precision == "hour":
            minute = 0
        local = f"{year:04d}-{month:02d}-{day:02d}T{hour:02d}:{minute:02d}:{second:02d}"
        birth = swe.julday(year, month, day, hour + minute / 60.0 + second / 3600.0, swe.GREG_CAL)
        found.append({"index": index, "local": local, "birth": birth, "years": years, "latitude": latitude,
                      "longitude": longitude, "precision": precision,
                      "half_width_seconds": annual_validator.HALF_WIDTH[precision],
                      "certainty": annual_validator.CERTAINTIES[index % 3]})
    return found


def state_at(jd):
    """{planet: (longitude, speed)}: P1's validator's sidereal longitude; Swiss Ephemeris's reported sidereal speed."""

    swe.set_sid_mode(swe.SIDM_LAHIRI)
    found = {}
    for planet, body in BODIES.items():
        values, flags = swe.calc_ut(jd, body, SPEED_FLAGS)
        if flags & swe.FLG_MOSEPH:
            raise RuntimeError("ephemeris fallback")
        found[planet] = (annual_validator.planet(jd, body), values[3])
    return found


def outputs_at(where):
    """{output: value} of the 147 outputs, and {ordered pair: N3 value}, at one set of positions and speeds."""

    found, values = {}, {}
    for a in PLANETS:
        for b in PLANETS:
            if a == b:
                continue
            la, lb = F(where[a][0]), F(where[b][0])
            point = aspect_point(la, lb)
            found[f"place.{a}.{b}"] = point["place"]
            found[f"remainder.{a}.{b}"] = point["remainder"]
            found[f"o1.{a}.{b}"] = o1(a, la, lb)
            values[f"{a}.{b}"] = point["value"]
    for i, p in enumerate(PLANETS):
        for q in PLANETS[i + 1:]:
            found[f"configuration.{p}.{q}"] = configuration(p, F(where[p][0]), F(where[p][1]), q, F(where[q][0]),
                                                            F(where[q][1]))["value"]
    return found, values


def cusp(x):
    rest = float(F(x) % 30)
    return min(rest, 30.0 - rest)


def margins(where):
    """{output: (longitude margin, speed margin)}: the distance, at these positions, from every surface of s5.4."""

    found = {}
    lon = {p: F(where[p][0]) % 360 for p in PLANETS}
    for a in PLANETS:
        for b in PLANETS:
            if a == b:
                continue
            cusps = min(cusp(lon[a]), cusp(lon[b]))
            d = (lon[b] - lon[a]) % 360
            found[f"place.{a}.{b}"] = (cusps, math.inf)
            found[f"remainder.{a}.{b}"] = (cusp(d), math.inf)
            found[f"o1.{a}.{b}"] = (min(cusps, abs(float(abs(within(lon[b]) - within(lon[a])) - TABLES["orbs"][a]))), math.inf)
    for i, p in enumerate(PLANETS):
        for q in PLANETS[i + 1:]:
            vp, vq = F(where[p][1]), F(where[q][1])
            gap = abs(abs(vp) - abs(vq))
            speed = min(float(gap), float(abs(gap - RELATIVE)), float(abs(abs(vp) - STATION)), float(abs(abs(vq) - STATION)),
                        float(abs(vp)), float(abs(vq)))
            longitude = min(cusp(lon[p]), cusp(lon[q]))
            for s, t in ((p, q), (q, p)):  # either may be the swifter within the speed margin
                orb = TABLES["orbs"][s]
                x = within(lon[t]) - within(lon[s])
                for surface in (F(0), TABLES["perfected"], orb, -ISARAPHA_DEGREE, -orb, orb - 30):
                    longitude = min(longitude, abs(float(x - surface)))
            found[f"configuration.{p}.{q}"] = (longitude, speed)
    return found


def scan(low, high, central):
    count = max(1, math.ceil((high - low) / STEP_DAYS))
    return sorted({low + (high - low) * k / count for k in range(count + 1)} | {central})


def component_expected(case):
    birth, years, half = case["birth"], case["years"], case["half_width_seconds"] / 86400.0
    finder = annual_validator.finder
    central = finder.independent_return(birth, years)
    low = finder.independent_return(birth - half, years, near=central - half)
    high = finder.independent_return(birth + half, years, near=central + half)
    at_central = state_at(central)
    central_values, _central_n3 = outputs_at(at_central)
    sets = {output: set() for output in central_values}
    n3_range = {}
    reach = {p: [] for p in PLANETS}
    speeds = {p: [] for p in PLANETS}
    times = scan(low, high, central)
    for u in times:
        where = state_at(u)
        values, n3s = outputs_at(where)
        for output, value in values.items():
            sets[output].add(value)
        for pair, value in n3s.items():
            lo, hi = n3_range.get(pair, (value, value))
            n3_range[pair] = (min(lo, value), max(hi, value))
        for p in PLANETS:
            # Unwrapped about the central position: the enclosure must hold every scanned longitude.
            reach[p].append(at_central[p][0] + ((where[p][0] - at_central[p][0] + 180.0) % 360.0 - 180.0))
            speeds[p].append(where[p][1])
    return {**case, "return": central, "return_low": low, "return_high": high, "samples": len(times),
            "central": central_values, "margins": margins(at_central),
            "sets": {k: sorted(v) for k, v in sets.items()},
            "n3_range": {k: [fs(lo), fs(hi)] for k, (lo, hi) in n3_range.items()},
            "longitude_range": {p: [fs(F(min(v))), fs(F(max(v)))] for p, v in reach.items()},
            "speed_range": {p: [fs(F(min(v))), fs(F(max(v)))] for p, v in speeds.items()}}


def enclosures(base_planets, t_star, r0, r1):
    """ADR-0155 s5.5, stated here: Delta = max(t* - r0, r1 - t*); L +- (B Delta + ETA); v +- (A Delta + 2J + ETA); exact."""

    delta = max(F(t_star) - F(r0), F(r1) - F(t_star), F(0))
    found = {}
    for planet, longitude, speed in base_planets:
        radius = F(P1_RATE_BOUNDS[planet]) * delta + F(P1_ETA)
        spread = ACCELERATION[planet] * delta + 2 * DEPARTURE[planet] + F(P1_ETA)
        found[planet] = {"longitude": F(longitude), "radius": radius, "speed": F(speed), "spread": spread}
    return found


def independent_results():
    freeze = json.loads(FREEZE.read_text(encoding="utf-8"))
    return {"a1": a1_cases(), "a2": a2_cases(freeze), "a3": a3_cases(), "a4": a4_cases(),
            "births": [component_expected(case) for case in births()]}


# ----------------------------------------------------------------------------------------------------------- compare


def point_record(p):
    return {"d": fs(p.d), "remainder": p.remainder, "f": fs(p.f), "value": fs(p.value), "place": p.place,
            "remainder_place": p.remainder_place}


def engine_config(c):
    return {"value": c.value, "label": c.label, "swifter": c.swifter, "slower": c.slower, "reasons": list(c.reasons),
            "x": opt(c.x), "y": opt(c.y), "strength": opt(c.strength)}


def run_config(ta, inputs):
    pa, la, va, pb, lb, vb = inputs
    return engine_config(ta.configuration(pa, exact_input(la) if la[0] == "exact" else float.fromhex(la[1]),
                                          exact_input(va) if va[0] == "exact" else float.fromhex(va[1]),
                                          pb, exact_input(lb) if lb[0] == "exact" else float.fromhex(lb[1]),
                                          exact_input(vb) if vb[0] == "exact" else float.fromhex(vb[1])))


def check_a1(results, ta):
    failures = []
    a1 = results["a1"]
    for j, value in enumerate(a1["grid"]):
        if fs(ta.aspect_value(0, F(j, 64)).value) != value:
            failures.append(f"A1 grid d = {j}/64: {fs(ta.aspect_value(0, F(j, 64)).value)}, validator {value}")
            if len(failures) > 20:
                break
    for edge in a1["edges"]:
        got = point_record(ta.aspect_value(0.0, float.fromhex(edge["aspected"])))
        if got != {k: edge[k] for k in got}:
            failures.append(f"A1 edge {edge['aspected']}: {got}")
    for pair in a1["pairs"]:
        got = ta.aspect_value(F(pair["aspecting"]), F(pair["aspected"]))
        record_ = {**point_record(got), "kind": got.kind, "place_value": opt(got.place_value)}
        if record_ != {k: pair[k] for k in record_}:
            failures.append(f"A1 pair {pair['aspecting']} {pair['aspected']}: {record_}")
        if ta.place(F(pair["aspecting"]), F(pair["aspected"])) != pair["place"]:
            failures.append(f"A1 place {pair['aspecting']} {pair['aspected']}")
        for planet, value in pair["o1"].items():
            if ta.o1_class(planet, F(pair["aspecting"]), F(pair["aspected"])) != value:
                failures.append(f"A1 O1 {planet} {pair['aspecting']} {pair['aspected']}")
    for item in a1["intervals"]:
        r = ta.value_interval(float.fromhex(item["low"]), float.fromhex(item["high"]))
        got = {"remainders": list(r.remainders), "infimum": fs(r.infimum), "infimum_attained": r.infimum_attained,
               "supremum": fs(r.supremum), "supremum_attained": r.supremum_attained}
        if got != {k: item[k] for k in got}:
            failures.append(f"A1 interval {item['low']} {item['high']}: {got}")
    return failures


def check_a2(results, ta):
    failures = []
    a2 = results["a2"]
    for row in a2["rows"]:
        if fs(ta.aspect_value(0, F(row["d"])).value) != row["value"]:
            failures.append(f"A2(a) d = {row['d']}")
    for item in a2["values"]:
        got = ta.aspect_value(F(item["aspecting"]), F(item["aspected"]))
        if not item["agrees_with_freeze"] or item.get("n2_agrees") is False or \
                (fs(got.d), fs(got.f), got.remainder, fs(got.value)) != (item["d"], item["f"], item["r"], item["value"]):
            failures.append(f"A2 {item['label']}: engine {fs(got.value)}, validator {item['value']}")
    for item in a2["configurations"]:
        la, va, lb, vb = (F(v) for v in item["inputs"])
        got = engine_config(ta.configuration(item["a"], la, va, item["b"], lb, vb))
        expected = {k: item[k] for k in got}
        if not item["agrees_with_freeze"] or got != expected:
            failures.append(f"A2 {item['example']}: engine {got}, validator {expected}")
    return failures


def check_configurations(results, ta, key):
    failures = []
    for case in results[key]["configurations"]:
        got = run_config(ta, case["inputs"])
        if got != {k: case[k] for k in got}:
            failures.append(f"{key.upper()} {case['name']}: engine {got['value']}, validator {case['value']}")
    if key == "a3":
        for case in results["a3"]["o1"]:
            la, lb = float.fromhex(case["aspecting"]), float.fromhex(case["aspected"])
            if ta.o1_class(case["planet"], la, lb) != case["value"] or \
                    ta.o1_class(case["other_planet"], la, lb) != case["other_value"]:
                failures.append(f"A3 O1 {case['planet']} {case['aspecting']} {case['aspected']}")
    return failures


def check_component(component, item, label, counts, base, ta):
    """A6(b) and (c) for one component: states against the dense scan; the enclosures of s5.5 against every scanned longitude
    and speed; each value enclosure against s5.5 and every scanned N3 value; the at-recorded values; the configurations at the
    recorded birth."""

    failures = []
    order = [f"{kind}.{a}.{b}" for a in PLANETS for b in PLANETS if a != b for kind in ("place", "remainder", "o1")] + \
            [f"configuration.{p}.{q}" for i, p in enumerate(PLANETS) for q in PLANETS[i + 1:]]
    if [s.output for s in component.states] != order or [o for o, _v in component.at_recorded_birth] != order:
        return [f"{label}: the outputs are not s5.5's 147 in order"]
    r0, r1 = base.return_interval
    boxes = enclosures(base.planets, base.return_julian_day, r0, r1)
    failed = {}
    for planet, box in boxes.items():
        if abs(box["speed"]) > F(P1_RATE_BOUNDS[planet]) or not r0 <= base.return_julian_day <= r1:
            failed[planet] = True
        lo, hi = (F(v) for v in item["longitude_range"][planet])
        shift = 360 * round((box["longitude"] - lo) / 360)
        if 2 * box["radius"] < 360 and not box["longitude"] - box["radius"] <= lo + shift <= hi + shift <= \
                box["longitude"] + box["radius"]:
            failures.append(f"{label}: {planet} scanned longitudes {fs(lo)}..{fs(hi)} leave the enclosure")
        lo, hi = (F(v) for v in item["speed_range"][planet])
        if not box["speed"] - box["spread"] <= lo <= hi <= box["speed"] + box["spread"]:
            failures.append(f"{label}: {planet} scanned speeds {float(lo)}..{float(hi)} leave the speed enclosure "
                            f"{float(box['speed'])} +- {float(box['spread'])}")
    stored = {p: (F(lon) % 360, F(v)) for p, lon, v in base.planets}
    for value in component.values:
        pair = f"{value.aspecting}.{value.aspected}"
        point = aspect_point(stored[value.aspecting][0], stored[value.aspected][0])
        if (value.at_recorded, value.remainder, value.place, value.remainder_place) != \
                (point["value"], point["remainder"], point["place"], point["remainder_place"]):
            failures.append(f"{label}: {pair} N3 at the recorded longitudes {value.at_recorded}, validator {point['value']}")
        if value.state == "UNKNOWN":
            if not value.reason.startswith(PLANET_FAILURES):
                failures.append(f"{label}: {pair} value UNKNOWN with no planet failure: {value.reason}")
            continue
        spread = boxes[value.aspecting]["radius"] + boxes[value.aspected]["radius"]
        if 2 * spread >= 360:
            expected = (F(0), True, F(60), True)
        else:
            _rem, inf, inf_a, sup, sup_a = value_range(point["d"] - spread, point["d"] + spread)
            expected = (inf, inf_a, sup, sup_a)
        if (value.infimum, value.infimum_attained, value.supremum, value.supremum_attained) != expected:
            failures.append(f"{label}: {pair} value enclosure {value.infimum}..{value.supremum}, s5.5 gives "
                            f"{fs(expected[0])}..{fs(expected[2])}")
        lo, hi = (F(v) for v in item["n3_range"][pair])
        if not value.infimum <= lo <= hi <= value.supremum:
            failures.append(f"{label}: {pair} scanned N3 {fs(lo)}..{fs(hi)} leaves {value.infimum}..{value.supremum}")
    configurations = {(c.planet_a, c.planet_b): c for c in component.configurations}
    for i, p in enumerate(PLANETS):
        for q in PLANETS[i + 1:]:
            mine = config_record(configuration(p, stored[p][0], stored[p][1], q, stored[q][0], stored[q][1]))
            got = engine_config(configurations[(p, q)])
            if got != mine:
                failures.append(f"{label}: configuration {p} {q} at the recorded birth {got['value']}, validator {mine['value']}")
    recorded = dict(component.at_recorded_birth)
    base_recorded = dict(base.at_recorded_birth)
    for state in component.states:
        counts[state.state] += 1
        scanned = item["sets"][state.output]
        found = sorted(state.values)
        involved = state.output.split(".")[1:]
        planet_failed = any(p in failed for p in involved)
        if state.state == "STABLE" and found != scanned:
            failures.append(f"{label}: {state.output} STABLE {found}, scan {scanned}")
        if state.state == "UNSTABLE" and (found != scanned or not state.output.startswith("place.")):
            failures.append(f"{label}: {state.output} UNSTABLE {found}, scan {scanned}")
        if state.state == "UNKNOWN":
            no_claim = not state.possible and not state.values and \
                (planet_failed or state.reason.startswith(PLANET_FAILURES) or state.output.startswith("place."))
            if not no_claim and not set(found) <= set(scanned) <= set(state.possible):
                failures.append(f"{label}: {state.output} UNKNOWN not sound: attained {found}, scan {scanned}, "
                                f"possible {list(state.possible)}")
        longitude_margin, speed_margin = item["margins"][state.output]
        if longitude_margin <= LONGITUDE_MARGIN or speed_margin <= SPEED_MARGIN:
            continue
        mine = item["central"][state.output]
        if recorded[state.output] == mine:
            continue
        excused = False
        if recorded[state.output] is None:
            if planet_failed:
                excused = True
            elif state.output.startswith("place."):
                excused = any(base_recorded[f"sign.{p}"] is None for p in involved)
            elif state.output.startswith("configuration."):
                # s5.5: the at-recorded value is the ETA box's one value; its speeds spread by 2J + ETA either side.
                excused = speed_margin <= float(sum(2 * DEPARTURE[p] + F(P1_ETA) for p in involved))
        if not excused:
            failures.append(f"{label}: {state.output} at the recorded birth {recorded[state.output]}, validator {mine}")
    return failures


def check_constants(ta):
    failures = []
    record = ta.record
    if any(record.RATE_BOUNDS[p] != b for p, b in P1_RATE_BOUNDS.items()) or record.ETA != P1_ETA:
        failures.append("A6 the validator's copies of P1's bounds differ from P1's")
    if dict(ta.ACCELERATION_BOUNDS) != ACCELERATION or dict(ta.SPEED_DEPARTURE_BOUNDS) != DEPARTURE:
        failures.append("A6 the validator's copies of s5.7's bounds differ from the engine's")
    if (ta.STATION_SPEED, ta.RELATIVE_SPEED) != (STATION, RELATIVE):
        failures.append("A4 the validator's thresholds differ from the engine's")
    return failures


def compare(results):
    """The production module against the references (imported only here, after the references are computed)."""

    from engine.evidence.entity import (  # noqa: PLC0415 - SUBJECT
        ChartCandidate, DataClass, EntityKind, OriginCertainty, OriginMoment, Person, RecordProvenance, Shape)
    from engine.evidence.store import EntityStore  # noqa: PLC0415
    from engine.varshaphal import record  # noqa: PLC0415
    from engine.varshaphal import tajika_aspect as ta  # noqa: PLC0415
    from engine.varshaphal.store import VarshaphalStore  # noqa: PLC0415

    failures = check_constants(ta) + check_a1(results, ta) + check_a2(results, ta) + check_configurations(results, ta, "a3") + \
        check_configurations(results, ta, "a4")
    counts = {"STABLE": 0, "UNSTABLE": 0, "UNKNOWN": 0}
    provenance = RecordProvenance(source="synthetic holdout", method="ADR-0155 s5.9", schema_version="v1")
    with tempfile.TemporaryDirectory(prefix="tajika_aspect_") as folder:
        entities = EntityStore(Path(folder) / "h0.sqlite")
        store = VarshaphalStore(Path(folder) / "varshaphal.sqlite")
        try:
            for item in results["births"]:
                chart = ChartCandidate(label="natal", origin=OriginMoment(
                    local_datetime=item["local"], timezone="UTC", timezone_source="synthetic fixture",
                    latitude=item["latitude"], longitude=item["longitude"], precision=item["precision"]),
                    origin_certainty=OriginCertainty(item["certainty"]), provenance=provenance)
                owner = entities.persist(Person(
                    kind=EntityKind.PERSON, shape=Shape.ORIGIN, charts=(chart,), applicable_domains=("synthetic",),
                    applicable_systems=("parashari",), provenance=provenance, data_class=DataClass.SYNTHETIC))
                binding = record.bind(store, entities, owner, 1, "natal")
                base = record.issue(store, entities, binding.identity, item["years"], record.VARSHAPHAL_TAJIKA)
                component = ta.issue_component(store, entities, base.identity)
                failures += check_component(component, item, f"birth {item['index']}", counts, base, ta)
        finally:
            store.close()
            entities.close()
    if counts["STABLE"] < 2400:
        failures.append(f"A6(d) the holdout has {counts['STABLE']} STABLE, below the floor of 2400")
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
    print("INDEPENDENT TAJIKA ASPECT VALIDATION")
    print("=" * 60)
    print(f"A1 grid and edges    : {len(results['a1']['grid'])} + {len(results['a1']['edges'])}; "
          f"pairs {len(results['a1']['pairs'])}; intervals {len(results['a1']['intervals'])}")
    print(f"A2 to A4 cases       : {len(results['a2']['rows'])} rows, {len(results['a2']['values'])} values, "
          f"{len(results['a2']['configurations'])} configurations; A3 {len(results['a3']['configurations'])} + "
          f"{len(results['a3']['o1'])} O1; A4 {len(results['a4']['configurations'])}")
    print(f"Births cross-checked : {len(results['births'])}; samples {sum(b['samples'] for b in results['births'])}")
    print(f"Component states     : {counts}")
    if failures:
        print(f"FAILURES: {len(failures)}; first: {failures[:4]}")
        print("RESULT: FAIL")
        return 1
    print()
    print("RESULT: ALL INDEPENDENT TAJIKA ASPECT CASES PASSED")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    sys.exit(main())
