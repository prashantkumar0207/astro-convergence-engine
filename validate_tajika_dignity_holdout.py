"""Independent TAJIKA_DIGNITY_V1 validator (ADR-0151 s10.8, s10.9, amended by s12: G2, G3a, G3b, G4, G5).

The expected values below import nothing from engine, and the tables are derived by other routes than the engine's
constants and the freeze derivation's reading of the CEO's transcription:
- domicile rulers from Claude's transcription's English table (sign numbers per planet), inverted;
- exaltations from Claude's English table (zero-based sign numbers); the strength by Balabhadra's shorter-arc reading;
- haddas from Claude's Sanskrit table;
- decans from the Samjnatantra 1.30 rule (first, middle and third decans from Mars, the Sun and Venus, in weekday order);
- ninth-parts from the element rule as Claude transcribed it (each sign's first ninth-part), checked against the continuous count
  of 3;20 parts from Aries;
- relations from the two F4 groups as stated; the values from Paddhatibhusana 30 (hadda a half, decan a third, ninth-part a
  sixth of the domicile's);
- T1 from Tejahsimha's verse rule (Aries to Cancer as given, Leo to Scorpio with day and night exchanged, Sagittarius to Pisces
  constant).
Positions, returns and scans come from VARSHA_RECORD_V1's independent validator, which imports nothing from engine either.
The G5 enclosure is checked by this file's own statement of s12.1's formula, with its own copies of P1's bounds; the D9 provenance
by the SHA-256 of s12.2's canonical form.

    python validate_tajika_dignity_holdout.py               # compare the production module with the references
    python validate_tajika_dignity_holdout.py --references   # JSON of the independent results; the engine is never imported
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

#: ADR-0151 s10.9: the full SHA of the commit that froze the design (G4; the first G5 holdout, now exposed regression evidence).
SEED = "eb03f978654edf718bc5a2966eecbe0e1039b2b4"
#: ADR-0151 s12.4: the full SHA of the commit that froze amendment A1 (the fresh G5 holdout).
G5_SEED = "958f3d04073e7706c1c962f276875b07f855273e"
G5_LABEL = "tajika-component-a1"
#: ADR-0150 s3.4 and s3.6 as stated there (asserted equal to P1's constants when the engine is compared).
P1_RATE_BOUNDS = {"Sun": 1.10, "Moon": 16.0, "Mars": 1.0, "Mercury": 2.6, "Jupiter": 0.30, "Venus": 1.6, "Saturn": 0.16}
P1_ETA = 1e-6
#: ADR-0151 s12.2: the SHA-256 of SOURCE_SELECTION's canonical JSON.
SOURCE_SELECTION_SHA256 = "b231b5df34bf0137b2121240f8c6176e89f6945b26aca992b44e4a9b0aca2e89"
POINTS, BOUNDARY_POINTS, INTERVALS, BIRTHS = 200, 40, 60, 24
CENTRAL_MARGIN = 0.01
#: s10.6's reasons that withhold every value of an output (no at-recorded value is then claimed).
BASE_FAILURES = ("the base could not", "the recorded speed", "the recorded return")
WITNESS = ROOT / "reports" / "tajika_dignity_v1" / "witness" / "transcription_claude.json"
FREEZE = ROOT / "reports" / "tajika_dignity_v1" / "freeze.json"
SIGNS = ("Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius",
         "Pisces")
PLANETS = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
WEEKDAY = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
DIGNITIES = ("domicile", "hadda", "decan", "ninth_part")
#: Tajikasara 73 as stated (DP-045 s8.3): two groups, mutually friends, each the other's enemy.
GROUPS = ({"Sun", "Moon", "Mars", "Jupiter"}, {"Mercury", "Venus", "Saturn"})


def sexagesimal(text):
    whole, _, minutes = str(text).replace(" ", ";").partition(";")
    return F(int(whole)) + (F(int(minutes), 60) if minutes else 0)


def build_tables():
    claude = json.loads(WITNESS.read_text(encoding="utf-8"))
    domicile = [None] * 12
    for planet, numbers in claude["T1_domicile"]["table_english"].items():
        for number in numbers:
            domicile[int(number) - 1] = planet
    exaltation = {planet: 30 * int(cell["exaltation"][0]) + int(cell["exaltation"][1])
                  for planet, cell in claude["T2_exaltation"]["table_english"].items()}
    hadda = [[(ruler, int(extent)) for ruler, extent in claude["T3_hadda"]["table_sanskrit"][sign]] for sign in SIGNS]
    rule = claude["T4_decan"]["rule_ST_1_30"]
    starts = (rule["first_decans_from"], rule["middle_decans_from"], rule["third_decans_from"])
    decans = [[WEEKDAY[(WEEKDAY.index(start) + sign) % 7] for start in starts] for sign in range(12)]
    verse = claude["T7_pancavargi"]["twofold_verse_Paddhatibhusana_30"]
    domicile_values = [sexagesimal(v) for v in verse["domicile"]]
    values = {"domicile": domicile_values, "hadda": [v / 2 for v in domicile_values],
              "decan": [v / 3 for v in domicile_values], "ninth_part": [v / 6 for v in domicile_values]}
    divisor = int(claude["T7_pancavargi"]["full_values_Grahajnabharana"]["divisor"])
    start_sign = [SIGNS.index(claude["T5_ninth_part"]["start_sign"][sign]) for sign in SIGNS]
    if any(start_sign[s] != 9 * s % 12 for s in range(12)):
        raise SystemExit("the element rule and the continuous count disagree")
    tejahsimha = claude["T8_triplicity_T1"]["verse_Tejahsimha"]
    day, night = tejahsimha["from_Aries_day"], tejahsimha["from_Aries_night"]
    constant = tejahsimha["from_Sagittarius_constant"]
    triplicity = [(day[k], night[k]) for k in range(4)] + [(night[k], day[k]) for k in range(4)] + \
                 [(constant[k], constant[k]) for k in range(4)]
    return {"domicile": domicile, "exaltation": exaltation, "hadda": hadda, "decans": decans, "values": values,
            "divisor": divisor, "triplicity": triplicity, "ninth_start": start_sign}


TABLES = build_tables()


def relation(planet, ruler):
    if planet == ruler:
        return "own"
    return "friend" if any(planet in group and ruler in group for group in GROUPS) else "enemy"


def shorter_arc(planet, x):
    """Balabhadra: the distance between the fall and the planet, taken less than six signs."""
    fall = (TABLES["exaltation"][planet] + 180) % 360
    gap = abs(x - fall)
    return gap if gap <= 180 else 360 - gap


def rulers(x):
    sign = int(x // 30)
    degree = x - 30 * sign
    edge, hadda = 0, None
    for ruler, extent in TABLES["hadda"][sign]:
        edge += extent
        if degree < edge:
            hadda = ruler
            break
    ninth_sign = (TABLES["ninth_start"][sign] + int(degree * 3 // 10)) % 12
    return sign, {"domicile": TABLES["domicile"][sign], "hadda": hadda, "decan": TABLES["decans"][sign][int(degree // 10)],
                  "ninth_part": TABLES["domicile"][ninth_sign]}, ninth_sign


def evaluate(planet, x):
    x = F(x) % 360
    sign, found, ninth_sign = rulers(x)
    components = {}
    for name in DIGNITIES:
        rel = relation(planet, found[name])
        components[name] = {"ruler": found[name], "relation": rel,
                            "value": TABLES["values"][name][("own", "friend", "enemy").index(rel)]}
    arc = shorter_arc(planet, x)
    exaltation = arc / 9
    raw = sum(c["value"] for c in components.values()) + exaltation
    return {"planet": planet, "longitude": x, "sign": SIGNS[sign], "ninth_sign": SIGNS[ninth_sign], "components": components,
            "exaltation_arc": arc, "exaltation": exaltation, "raw": raw, "vimshopaka": raw / TABLES["divisor"]}


def labels(planet, x):
    e = evaluate(planet, x)
    return {name: f"{c['ruler']}:{c['relation']}" for name, c in e["components"].items()}


def surfaces(planet):
    found = set()
    for sign in range(12):
        edge = 0
        for _ruler, extent in TABLES["hadda"][sign]:
            edge += extent
            found.add(F(30 * sign + edge) % 360)
    found |= {F(10 * k, 3) % 360 for k in range(108)}
    peak = F(TABLES["exaltation"][planet])
    found |= {peak, (peak + 180) % 360}
    return sorted(found)


SURFACES = {planet: surfaces(planet) for planet in PLANETS}


def crossed(planet, low, high):
    found, turn = [], math.floor(low / 360)
    while 360 * turn <= high:
        found += [360 * turn + u for u in SURFACES[planet] if low < 360 * turn + u <= high]
        turn += 1
    return sorted(found)


def piece_strength(planet, inside, x):
    """The strength at x of the linear piece containing the point inside (x may be that piece's right end)."""
    e = evaluate(planet, inside)
    constant = sum(c["value"] for c in e["components"].values())
    return (constant + shorter_arc(planet, F(x) % 360) / 9) / TABLES["divisor"]


def interval(planet, low, high):
    low, high = F(low), F(high)
    sets = {name: set() for name in DIGNITIES}
    candidates = [(evaluate(planet, low)["vimshopaka"], True), (evaluate(planet, high)["vimshopaka"], True)]
    marks = [low] + crossed(planet, low, high)
    for a, c in zip(marks, marks[1:]):
        if a < c:
            middle = (a + c) / 2
            for name, label in labels(planet, middle).items():
                sets[name].add(label)
            candidates.append((piece_strength(planet, middle, c), False))
            candidates.append((evaluate(planet, c)["vimshopaka"], True))
    for name, label in labels(planet, high).items():
        sets[name].add(label)
    lowest = min(v for v, _ in candidates)
    highest = max(v for v, _ in candidates)
    return {"sets": {name: sorted(v) for name, v in sets.items()},
            "infimum": lowest, "infimum_attained": any(a for v, a in candidates if v == lowest),
            "supremum": highest, "supremum_attained": any(a for v, a in candidates if v == highest)}


def range_supremum(planet, start=F(0), end=F(360)):
    """The supremum over [start, end): each linear piece's left end (attained) and right-end limit, and every location."""
    marks = [start] + [u for u in SURFACES[planet] if start < u < end] + [end]
    best, where = None, set()
    for a, c in zip(marks, marks[1:]):
        middle = (a + c) / 2
        for x, kind in ((a, "attained"), (c, "left_limit")):
            value = piece_strength(planet, middle, x)
            if kind == "left_limit" and x < 360 and evaluate(planet, x)["vimshopaka"] == value:
                kind = "attained"
            if best is None or value > best:
                best, where = value, {(x % 360, kind)}
            elif value == best:
                where.add((x % 360, kind))
    where = sorted(where)
    return {"supremum": best, "where": where, "attained": any(kind == "attained" for _x, kind in where)}


# ---------------------------------------------------------------------------------------------------------- holdout


def digest(label, index, seed=SEED):
    return hashlib.sha256(f"{seed}:{label}:{index}".encode()).digest()


def unit(data, start):
    return int.from_bytes(data[start:start + 8], "big") / 2 ** 64


def internal(sign, kind):
    if kind == 0:
        edges, edge = [], 0
        for _ruler, extent in TABLES["hadda"][sign][:-1]:
            edge += extent
            edges.append(F(edge))
        return edges
    if kind == 1:
        return [F(10), F(20)]
    return [F(10 * k, 3) for k in range(1, 9)]


def nearest_floats(x):
    f = float(x)
    below = f if F(f) < x else math.nextafter(f, -math.inf)
    above = f if F(f) > x else math.nextafter(f, math.inf)
    return below, above


def holdout_points():
    found = []
    for index in range(POINTS):
        data = digest("tajika", index)
        x = 360.0 * unit(data, 8)
        found.append({"index": index, "planet": PLANETS[data[0] % 7], "input": ("float", x.hex()), "x": F(x)})
    for index in range(POINTS, POINTS + BOUNDARY_POINTS):
        data = digest("tajika", index)
        sign, kind = data[1] % 12, data[2] % 3
        edges = internal(sign, kind)
        exact = 30 * sign + edges[data[3] % len(edges)]
        below, above = nearest_floats(exact)
        side = data[4] % 3
        if side == 1:
            item = ("exact", f"{exact.numerator}/{exact.denominator}"), exact
        else:
            value = below if side == 0 else above
            item = ("float", value.hex()), F(value)
        found.append({"index": index, "planet": PLANETS[data[0] % 7], "input": item[0], "x": item[1]})
    return found


def holdout_intervals():
    found = []
    for index in range(INTERVALS):
        data = digest("tajika-interval", index)
        low = 360.0 * unit(data, 8)
        high = low + 12.0 * unit(data, 16)
        found.append({"index": index, "planet": PLANETS[data[0] % 7], "low": low.hex(), "high": high.hex()})
    return found


def births(seed=SEED, label="tajika-component"):
    """ADR-0150 s4's rules, drawn from a seed (ADR-0151 s10.9; the fresh G5 holdout, s12.4)."""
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


def surface_distance(planet, x, name):
    """Degrees from x to the nearest surface of one output (sign cusps belong to every output)."""
    x = F(x) % 360
    sign = int(x // 30)
    degree = x - 30 * sign
    edges = [F(0), F(30)]
    if name == "hadda":
        edge = 0
        for _ruler, extent in TABLES["hadda"][sign]:
            edge += extent
            edges.append(F(edge))
    elif name == "decan":
        edges += [F(10), F(20)]
    elif name == "ninth_part":
        edges += [F(10 * k, 3) for k in range(1, 9)]
    return float(min(abs(degree - e) for e in edges))


def component_expected(case):
    birth, years, half = case["birth"], case["years"], case["half_width_seconds"] / 86400.0
    latitude, longitude = case["latitude"], case["longitude"]
    finder = annual_validator.finder
    central = finder.independent_return(birth, years)
    low = finder.independent_return(birth - half, years, near=central - half)
    high = finder.independent_return(birth + half, years, near=central + half)
    values, rising, positions = annual_validator.annual(central, latitude, longitude)
    sets = {f"{name}.{planet}": set() for planet in PLANETS for name in DIGNITIES}
    sets["triplicity.varsha_lagna"] = set()
    strengths = {planet: [] for planet in PLANETS}
    reach = {planet: [] for planet in PLANETS}
    for u in annual_validator.scan(low, high):
        found, _rising, where = annual_validator.annual(u, latitude, longitude)
        for planet in PLANETS:
            for name, label in labels(planet, where[planet]).items():
                sets[f"{name}.{planet}"].add(label)
            strengths[planet].append(evaluate(planet, where[planet])["vimshopaka"])
            # Unwrapped about the central position: s12.1's enclosure must hold every scanned longitude.
            reach[planet].append(positions[planet] + ((where[planet] - positions[planet] + 180.0) % 360.0 - 180.0))
        sets["triplicity.varsha_lagna"].add(
            TABLES["triplicity"][found["varsha_lagna"]][0 if found["day_night"] == "day" else 1])
    central_values, margins = {}, {}
    for planet in PLANETS:
        for name, label in labels(planet, positions[planet]).items():
            central_values[f"{name}.{planet}"] = label
            margins[f"{name}.{planet}"] = surface_distance(planet, positions[planet], name)
    central_values["triplicity.varsha_lagna"] = TABLES["triplicity"][values["varsha_lagna"]][
        0 if values["day_night"] == "day" else 1]
    margins["triplicity.varsha_lagna"] = min(annual_validator.cusp_distance(rising),
                                             annual_validator.cusp_distance((positions["Sun"] - rising) % 360.0, 180.0))
    return {**case, "return": central, "return_low": low, "return_high": high, "central": central_values,
            "central_margin": margins, "sets": {k: sorted(v) for k, v in sets.items()},
            "strength_range": {p: [fs(min(v)), fs(max(v))] for p, v in strengths.items()},
            "longitude_range": {p: [fs(F(min(v))), fs(F(max(v)))] for p, v in reach.items()}}


def enclosure(longitude, t_star, r0, r1, bound, eta=P1_ETA):
    """ADR-0151 s12.1, stated here independently: [L - R, L + R], R = B max(t* - r0, r1 - t*) + ETA, exact; the full circle when
    2R >= 360. The bound is on the absolute rate, so no direction of motion enters."""
    L = F(longitude)
    radius = F(bound) * max(F(t_star) - F(r0), F(r1) - F(t_star)) + F(eta)
    low, high = L - radius, L + radius
    return (low, low + 360) if high - low >= 360 else (low, high)


def source_selection_ok(value):
    """s12.2's provenance: the canonical JSON of the value hashes to the frozen SHA-256."""
    if not isinstance(value, tuple):
        return False
    text = json.dumps([list(pair) for pair in value], sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(text.encode()).hexdigest() == SOURCE_SELECTION_SHA256


# ----------------------------------------------------------------------------------------------------------- output


def fs(value):
    value = F(value)
    return f"{value.numerator}/{value.denominator}" if value.denominator != 1 else str(value.numerator)


def point_record(e):
    return {"sign": e["sign"], "ninth_sign": e["ninth_sign"],
            "components": {k: {"ruler": c["ruler"], "relation": c["relation"], "value": fs(c["value"])}
                           for k, c in e["components"].items()},
            "exaltation_arc": fs(e["exaltation_arc"]), "exaltation": fs(e["exaltation"]), "raw": fs(e["raw"]),
            "vimshopaka": fs(e["vimshopaka"])}


def exact_input(spec):
    kind, text = spec
    return F(float.fromhex(text)) if kind == "float" else F(text)


def independent_results():
    freeze = json.loads(FREEZE.read_text(encoding="utf-8"))
    g3a = []
    for case in freeze["g3a_cases"]:
        x = F(case["longitude"])
        source = case["longitude_input"]
        if source.startswith("float") and F(float.fromhex(source.split()[1])) != x:
            raise SystemExit(f"G3a {case['label']}: the float input and the exact longitude differ")
        g3a.append({"label": case["label"], "planet": case["planet"], **point_record(evaluate(case["planet"], x))})
    def shown(s):
        return {"supremum": fs(s["supremum"]), "where": [[fs(x), k] for x, k in s["where"]], "attained": s["attained"]}

    suprema = {planet: shown(range_supremum(planet)) for planet in PLANETS}
    per_sign = {f"{planet} in {SIGNS[sign]}": shown(range_supremum(planet, F(30 * sign), F(30 * sign + 30)))
                for planet, sign in (("Sun", 0), ("Sun", 4), ("Mercury", 5))}
    points = [{"index": p["index"], "planet": p["planet"], "input": list(p["input"]),
               **point_record(evaluate(p["planet"], p["x"]))} for p in holdout_points()]
    intervals = []
    for item in holdout_intervals():
        r = interval(item["planet"], F(float.fromhex(item["low"])), F(float.fromhex(item["high"])))
        intervals.append({**item, "sets": r["sets"], "infimum": fs(r["infimum"]), "infimum_attained": r["infimum_attained"],
                          "supremum": fs(r["supremum"]), "supremum_attained": r["supremum_attained"]})
    return {"g3a": g3a, "suprema": suprema, "per_sign": per_sign, "points": points, "intervals": intervals,
            "decans": TABLES["decans"], "triplicity": [list(t) for t in TABLES["triplicity"]],
            "births": [component_expected(case) for case in births()],
            "births_a1": [component_expected(case) for case in births(G5_SEED, G5_LABEL)]}


def compare(results):
    """The production module against the references (imported only here, after the references are computed)."""

    from engine.evidence.entity import (  # noqa: PLC0415 - SUBJECT
        ChartCandidate, DataClass, EntityKind, OriginCertainty, OriginMoment, Person, RecordProvenance, Shape)
    from engine.evidence.store import EntityStore  # noqa: PLC0415
    from engine.varshaphal import record  # noqa: PLC0415
    from engine.varshaphal import tajika_dignity as td  # noqa: PLC0415
    from engine.varshaphal.store import VarshaphalStore  # noqa: PLC0415

    failures = []

    def as_record(d):
        return {"sign": td.SIGNS[d.sign], "ninth_sign": td.SIGNS[d.ninth_part_sign],
                "components": {k: {"ruler": getattr(d, k), "relation": getattr(d, f"{k}_relation"),
                                   "value": fs(getattr(d, f"{k}_value"))} for k in DIGNITIES},
                "exaltation_arc": fs(d.exaltation_arc), "exaltation": fs(d.exaltation), "raw": fs(d.raw),
                "vimshopaka": fs(d.vimshopaka)}

    freeze = json.loads(FREEZE.read_text(encoding="utf-8"))
    for case, mine in zip(freeze["g3a_cases"], results["g3a"]):
        source = case["longitude_input"]
        x = float.fromhex(source.split()[1]) if source.startswith("float") else F(case["longitude"])
        got = as_record(td.dignity(case["planet"], x))
        frozen = {k: case[k] for k in ("sign", "ninth_sign", "components", "exaltation_arc", "exaltation", "raw", "vimshopaka")}
        expected = {k: mine[k] for k in frozen}
        if not got == frozen == expected:
            failures.append(f"G3a {case['label']}")
    for point in results["points"]:
        got = as_record(td.dignity(point["planet"], exact_input(point["input"])))
        if got != {k: point[k] for k in got}:
            failures.append(f"G4 point {point['index']}")
    for item in results["intervals"]:
        r = td.interval_dignity(item["planet"], float.fromhex(item["low"]), float.fromhex(item["high"]))
        got = {"sets": {k: list(getattr(r, k)) for k in DIGNITIES}, "infimum": fs(r.infimum),
               "infimum_attained": r.infimum_attained, "supremum": fs(r.supremum), "supremum_attained": r.supremum_attained}
        if got != {k: item[k] for k in got}:
            failures.append(f"G4 interval {item['index']}")
    for planet, mine in results["suprema"].items():
        value, where, attained = td.supremum(planet)
        if {"supremum": fs(value), "where": [[fs(x), k] for x, k in where], "attained": attained} != mine:
            failures.append(f"G3b {planet}")
    if [list(row) for row in td.DECANS] != results["decans"]:
        failures.append("G2 decans differ from the ST 1.30 derivation")
    for sign in range(12):
        for k, dn in enumerate(("day", "night")):
            if td.triplicity_ruler(sign, dn) != results["triplicity"][sign][k]:
                failures.append(f"G4 triplicity {SIGNS[sign]} {dn}")

    if any(record.RATE_BOUNDS[p] != b for p, b in P1_RATE_BOUNDS.items()) or record.ETA != P1_ETA:
        failures.append("G5 the validator's copies of P1's bounds differ from P1's")
    counts = {"STABLE": 0, "UNSTABLE": 0, "UNKNOWN": 0}
    exposed = {"STABLE": 0, "UNSTABLE": 0, "UNKNOWN": 0}
    provenance = RecordProvenance(source="synthetic holdout", method="ADR-0151 s10.9, s12.4", schema_version="v1")
    with tempfile.TemporaryDirectory(prefix="tajika_") as folder:
        entities = EntityStore(Path(folder) / "h0.sqlite")
        store = VarshaphalStore(Path(folder) / "varshaphal.sqlite")
        try:
            for item, tally, kind in [(b, counts, "fresh") for b in results["births_a1"]] + \
                    [(b, exposed, "exposed") for b in results["births"]]:
                chart = ChartCandidate(label="natal", origin=OriginMoment(
                    local_datetime=item["local"], timezone="UTC", timezone_source="synthetic fixture",
                    latitude=item["latitude"], longitude=item["longitude"], precision=item["precision"]),
                    origin_certainty=OriginCertainty(item["certainty"]), provenance=provenance)
                owner = entities.persist(Person(
                    kind=EntityKind.PERSON, shape=Shape.ORIGIN, charts=(chart,), applicable_domains=("synthetic",),
                    applicable_systems=("parashari",), provenance=provenance, data_class=DataClass.SYNTHETIC))
                binding = record.bind(store, entities, owner, 1, "natal")
                base = record.issue(store, entities, binding.identity, item["years"], record.VARSHAPHAL_TAJIKA)
                component = td.issue_component(store, entities, base.identity)
                failures += check_component(component, item, f"{kind} birth {item['index']}", tally, base)
        finally:
            store.close()
            entities.close()
    if counts["STABLE"] < 500:
        failures.append(f"G5 the fresh holdout has {counts['STABLE']} STABLE, below the floor of 500")
    return failures, counts, exposed


def check_component(component, item, label, counts, base):
    """G5(b): states against the dense scan; strengths contain every scanned strength; the at-recorded values; each enclosure
    equals s12.1's formula from the base's stored values and holds every scanned longitude; s12.2's provenance."""
    failures = []
    planets = {name: (lon, speed) for name, lon, speed in base.planets}
    r0, r1 = base.return_interval
    for strength in component.strengths:
        if strength.state != "ENCLOSED":
            continue
        L = planets[strength.planet][0]
        low, high = enclosure(L, base.return_julian_day, r0, r1, P1_RATE_BOUNDS[strength.planet])
        if (F(strength.enclosure_low), F(strength.enclosure_high)) != (low, high):
            failures.append(f"{label}: {strength.planet} enclosure {strength.enclosure_low}..{strength.enclosure_high}, "
                            f"s12.1 gives {fs(low)}..{fs(high)}")
        lo, hi = (F(v) for v in item["longitude_range"][strength.planet])
        shift = 360 * round((F(L) - lo) / 360)
        if not low <= lo + shift <= hi + shift <= high:
            failures.append(f"{label}: {strength.planet} scanned longitudes {lo}..{hi} leave the enclosure")
    if not source_selection_ok(component.source_selection):
        failures.append(f"{label}: the component does not carry s12.2's provenance")
    for state in component.states:
        wanted = state.output.startswith("triplicity.")
        if (state.source_selection is None) != wanted or (not wanted and not source_selection_ok(state.source_selection)):
            failures.append(f"{label}: {state.output} provenance {state.source_selection!r}")
    if not all(source_selection_ok(s.source_selection) for s in component.strengths):
        failures.append(f"{label}: a strength does not carry s12.2's provenance")
    recorded = dict(component.at_recorded_birth)
    for state in component.states:
        counts[state.state] += 1
        scanned = item["sets"][state.output]
        found = sorted(state.values)
        if state.state == "STABLE" and found != scanned:
            failures.append(f"{label}: {state.output} STABLE {found}, scan {scanned}")
        if state.state == "UNSTABLE" and found != scanned:
            failures.append(f"{label}: {state.output} UNSTABLE {found}, scan {scanned}")
        if state.state == "UNKNOWN" and not (set(found) <= set(scanned) <= set(state.possible)):
            failures.append(f"{label}: {state.output} UNKNOWN not sound: attained {found}, scan {scanned}, "
                            f"possible {list(state.possible)}")
        excused = recorded[state.output] is None and state.reason.startswith(BASE_FAILURES)
        if item["central_margin"][state.output] > CENTRAL_MARGIN and not excused and \
                recorded[state.output] != item["central"][state.output]:
            failures.append(f"{label}: {state.output} at the recorded birth {recorded[state.output]}, "
                            f"validator {item['central'][state.output]}")
    for strength in component.strengths:
        low, high = (F(v) for v in item["strength_range"][strength.planet])
        if strength.state != "ENCLOSED" or not F(strength.infimum) <= low <= high <= F(strength.supremum):
            failures.append(f"{label}: {strength.planet} strength enclosure {strength.infimum}..{strength.supremum} "
                            f"misses the scanned {low}..{high}")
    return failures


def main():
    swe.set_ephe_path(str(ROOT))
    results = independent_results()
    if "--references" in sys.argv[1:]:
        print(json.dumps({"engine_imported": any(name.split(".")[0] == "engine" for name in sys.modules),
                          "seed": SEED, "g5_seed": G5_SEED, "results": results}))
        return 0
    failures, counts, exposed = compare(results)
    print("=" * 60)
    print("INDEPENDENT TAJIKA DIGNITY VALIDATION")
    print("=" * 60)
    print(f"G3a cases            : {len(results['g3a'])}")
    print(f"Holdout points       : {len(results['points'])}; intervals {len(results['intervals'])}")
    print(f"Births cross-checked : {len(results['births_a1'])} fresh (s12.4), {len(results['births'])} exposed")
    print(f"Component states     : fresh {counts}; exposed {exposed}")
    if failures:
        print(f"FAILURES: {len(failures)}; first: {failures[:4]}")
        print("RESULT: FAIL")
        return 1
    print()
    print("RESULT: ALL INDEPENDENT TAJIKA DIGNITY CASES PASSED")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    sys.exit(main())
