"""TAJIKA_DIGNITY_V1 freeze derivation (ADR-0151 s10): the reconciled tables and the frozen expected answers, before code.

Reads the CEO's second transcription as committed (PR #80 comment 7435933060, SHA-256 07e7bed5...3657) and applies the resolutions
R1 to R10 the CEO approved (PR #80 comment 7456364206). Writes the frozen tables, the G3a known answers (every component shown, so
a reader can check each by hand), the G3b suprema (each labelled attained or a one-sided limit), the G2 decan cells and the
reachability matrix of dignity states. Exact rational arithmetic throughout. Imports nothing from engine; written before any P2
engine code exists.

    python derive_freeze.py <transcription_ceo.json> <out.json>
"""

import hashlib
import json
import math
import sys
from fractions import Fraction as F

EXPECTED_SHA256 = "07e7bed50650a893ad64630fdef4a03f955a74c5051619c362a135c104b63657"
SIGNS = ("Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces")
PLANETS = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
DIGNITIES = ("domicile", "hadda", "decan", "ninth_part")
RELATIONS = ("own", "friend", "enemy")


def sexagesimal(text):
    """'7;30' -> 15/2; 30 -> 30. Representation only."""
    if isinstance(text, int):
        return F(text)
    whole, _, minutes = str(text).partition(";")
    return F(int(whole)) + (F(int(minutes), 60) if minutes else 0)


def load(path):
    raw = open(path, "rb").read()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != EXPECTED_SHA256:
        raise SystemExit(f"the CEO transcription's SHA-256 is {digest}, not {EXPECTED_SHA256}")
    return json.loads(raw.decode("utf-8")), digest


def tables(t):
    """The reconciled reading, with R1 to R10 applied. Every value is read from the transcription; nothing is typed here."""
    domicile = tuple(t["T1_domicile"]["verse"][s] for s in SIGNS)
    exaltation = {p: (SIGNS.index(s), int(d)) for p, (s, d) in t["T2_exaltation"]["verse"].items()}
    # R2: Mercury's Virgo hadda is 7 degrees, as in all three hadda forms; p205's "first six" stays a documented contrary reading.
    hadda = {s: tuple((r, int(e)) for r, e in t["T3_hadda"]["table_english"][s]) for s in SIGNS}
    for s in SIGNS:
        if sum(e for _, e in hadda[s]) != 30:
            raise SystemExit(f"hadda extents of {s} do not sum to 30")
    decans = {s: tuple(t["T4_decan"]["table_english"][s]) for s in SIGNS}
    # R6: the ninth-part follows the rule (start sign by element), not note 35.
    ninth_start = {s: SIGNS.index(t["T5_ninth_part"]["start_sign"][s]) for s in SIGNS}
    # R4: the seven planets only; Rahu is dropped from every row and is never a subject.
    friends = {p: frozenset(x for x in t["T6_friendship_F4"]["table_english"][p]["friends"] if x != "Rahu") for p in PLANETS}
    # R1: the verses govern: hadda 15/7;30/3;45 and decan 10/5/2;30 (the p202/p203 twofold labels are reversed).
    verse = t["T7_pancavargi"]["twofold_verse_Tajikasara_74_75"]
    twofold = {"domicile": tuple(sexagesimal(v) for v in verse["Domicile"]),
               "hadda": tuple(sexagesimal(v) for v in verse["Hadda"]),
               "decan": tuple(sexagesimal(v) for v in verse["Decan"]),
               "ninth_part": tuple(sexagesimal(v) for v in verse["Ninth-part"])}
    divisor = int(t["T7_pancavargi"]["divisor_Paddhatibhusana_31"])
    exaltation_divisor = int(t["T7_pancavargi"]["exaltation_rule_Vamana"]["divisor_degrees"])
    triplicity = {s: tuple(t["T8_triplicity_T1"]["table_english"][s]) for s in SIGNS}
    return {"domicile": domicile, "exaltation": exaltation, "hadda": hadda, "decans": decans, "ninth_start": ninth_start,
            "friends": friends, "twofold": twofold, "divisor": divisor, "exaltation_divisor": exaltation_divisor,
            "triplicity": triplicity}


class Model:
    def __init__(self, tb):
        self.tb = tb

    def relation(self, planet, ruler):
        return "own" if planet == ruler else ("friend" if ruler in self.tb["friends"][planet] else "enemy")

    def lords(self, x):
        """Categorical lords at x in [0, 360), [start, end) ownership."""
        s = int(x // 30)
        d = x - 30 * s
        acc, hadda = 0, None
        for ruler, extent in self.tb["hadda"][SIGNS[s]]:
            acc += extent
            if d < acc:
                hadda = ruler
                break
        decan = self.tb["decans"][SIGNS[s]][int(d // 10)]
        ninth_sign = (self.tb["ninth_start"][SIGNS[s]] + int(d * 3 // 10)) % 12
        return {"sign": s, "domicile": self.tb["domicile"][s], "hadda": hadda, "decan": decan,
                "ninth_sign": ninth_sign, "ninth_part": self.tb["domicile"][ninth_sign]}

    def arc(self, planet, x):
        s, deg = self.tb["exaltation"][planet]
        fall = (30 * s + deg + 180) % 360
        d = (x - fall) % 360
        return min(d, 360 - d)

    def categorical(self, planet, lords):
        out = {}
        for k in DIGNITIES:
            rel = self.relation(planet, lords[k])
            out[k] = (lords[k], rel, self.tb["twofold"][k][RELATIONS.index(rel)])
        return out

    def evaluate(self, planet, x):
        x = F(x) % 360
        lords = self.lords(x)
        cat = self.categorical(planet, lords)
        arc = self.arc(planet, x)
        exalt = arc / self.tb["exaltation_divisor"]
        raw = sum(v for _, _, v in cat.values()) + exalt
        return {"planet": planet, "longitude": x, "sign": SIGNS[lords["sign"]], "ninth_sign": SIGNS[lords["ninth_sign"]],
                "components": cat, "exaltation_arc": arc, "exaltation": exalt, "raw": raw,
                "vimshopaka": raw / self.tb["divisor"]}

    def breakpoints(self, planet):
        pts = set()
        for s in range(12):
            base = 30 * s
            pts.add(F(base))
            acc = 0
            for _, e in self.tb["hadda"][SIGNS[s]]:
                acc += e
                if acc < 30:
                    pts.add(F(base + acc))
            pts |= {F(base + 10), F(base + 20)}
            pts |= {F(base) + F(10 * k, 3) for k in range(1, 9)}
        s, deg = self.tb["exaltation"][planet]
        ex = F(30 * s + deg)
        pts |= {ex, (ex + 180) % 360}
        return sorted(pts)

    def pieces(self, planet):
        pts = self.breakpoints(planet)
        return list(zip(pts, pts[1:] + [F(360)]))

    def supremum(self, planet, low=F(0), high=F(360)):
        """Supremum over [low, high): each piece is linear, so its left end (attained) and right-end limit decide."""
        best, where = None, []
        for a, b in self.pieces(planet):
            if b <= low or a >= high:
                continue
            a2, b2 = max(a, low), min(b, high)
            mid = (a2 + b2) / 2
            const = sum(v for _, _, v in self.categorical(planet, self.lords(mid)).values())
            for x, kind in ((a2, "attained"), (b2, "left_limit")):
                v = (const + self.arc(planet, x % 360) / self.tb["exaltation_divisor"]) / self.tb["divisor"]
                if kind == "left_limit" and x < high and self.evaluate(planet, x)["vimshopaka"] == v:
                    kind = "attained"
                if best is None or v > best:
                    best, where = v, [(x % 360, kind)]
                elif v == best and (x % 360, kind) not in where:
                    where.append((x % 360, kind))
        attained = any(kind == "attained" for _, kind in where)
        return best, sorted(set(where)), attained


def ulp_neighbours(x):
    """The nearest floats strictly below and strictly above the exact value x (x need not be a float)."""
    f = float(x)
    below = f if F(f) < x else math.nextafter(f, -math.inf)
    above = f if F(f) > x else math.nextafter(f, math.inf)
    if below < 0:
        below = math.nextafter(360.0, 0.0)
    return below, above


def fstr(v):
    return f"{v.numerator}/{v.denominator}" if v.denominator != 1 else str(v.numerator)


def record(m, planet, x, label, source):
    e = m.evaluate(planet, x)
    return {"label": label, "planet": planet, "longitude": fstr(F(x) % 360), "longitude_input": source,
            "sign": e["sign"], "ninth_sign": e["ninth_sign"],
            "components": {k: {"ruler": r, "relation": rel, "value": fstr(v)} for k, (r, rel, v) in e["components"].items()},
            "exaltation_arc": fstr(e["exaltation_arc"]), "exaltation": fstr(e["exaltation"]), "raw": fstr(e["raw"]),
            "vimshopaka": fstr(e["vimshopaka"])}


def discrepancies(t):
    """The witness's own disagreements (R1 to R10), with the raw cells as transcribed and the resolution the CEO approved."""
    t7, t9 = t["T7_pancavargi"], t["T9_stated_strengths"]["statements"]
    rahu_rows = {p: v["friends"] for p, v in t["T6_friendship_F4"]["table_english"].items() if "Rahu" in v["friends"]}
    return [
        {"id": "R1", "raw": {"twofold_table_english_p203": t7["twofold_table_english_p203"],
                             "twofold_table_sanskrit_p202": t7["twofold_table_sanskrit_p202"],
                             "twofold_verse_Tajikasara_74_75": t7["twofold_verse_Tajikasara_74_75"],
                             "twofold_verse_Paddhatibhusana_30": t7["twofold_verse_Paddhatibhusana_30"],
                             "full_values_Grahajnabharana": t7["full_values_Grahajnabharana"]},
         "resolution": "the verses govern: hadda 15, 7;30, 3;45 and decan 10, 5, 2;30; the p202/p203 twofold row labels are reversed"},
        {"id": "R2", "raw": {"hadda_Virgo_verse": t["T3_hadda"]["verse"]["Virgo"][0],
                             "hadda_Virgo_table_english": t["T3_hadda"]["table_english"]["Virgo"][0],
                             "hadda_Virgo_table_sanskrit": t["T3_hadda"]["table_sanskrit"]["Virgo"][0],
                             "printed_205": "first six degrees (W1 note 35 contrasts the seven of the table)"},
         "resolution": "7 degrees; six is kept as a documented contrary reading"},
        {"id": "R3", "raw": {"fivefold_great_enemy_row": t7["fivefold_table_english_p203"][-1], "verse_rule": "30/16 = 1;52;30"},
         "resolution": "recorded only: the fivefold scheme is not used"},
        {"id": "R4", "raw": {"F4_table_rows_with_Rahu_as_friend": rahu_rows, "F4_verse": t["T6_friendship_F4"]["verse"]},
         "resolution": "the seven planets only; Rahu is retained as a discrepancy and no node is introduced"},
        {"id": "R5", "raw": {"name_in_five_dignities": t["T4_decan"]["name_in_five_dignities"]},
         "resolution": "the fifth dignity is the decan; the D19 T1 triplicity is a separate table, not a pancavargi component"},
        {"id": "R6", "raw": {"ninth_part_start_Virgo": t["T5_ninth_part"]["start_sign"]["Virgo"],
                             "note_35": "places one of Mercury's ninth-parts in Virgo at 13;20 to 16;40"},
         "resolution": "the rule: 13;20-16;40 Taurus (Venus), 16;40-20 Gemini (Mercury), 26;40-30 Virgo (Mercury); note 35 not followed"},
        {"id": "R7", "raw": {"note_36": "Mercury in Virgo's last ninth-part said to be in Saturn's terms"},
         "resolution": "by the hadda table 26;40-28 is Mars's and 28-30 Saturn's; note 36 is not a new rule"},
        {"id": "R8", "raw": {"rule_Haribhatta": t["T4_decan"]["rule_Haribhatta"], "rule_ST_1_30": t["T4_decan"]["rule_ST_1_30"]},
         "resolution": "the decan table, derived independently from the ST 1.30 weekday-order rule; Haribhatta's formula is not implemented"},
        {"id": "R9", "raw": {"exaltation_rule_Vamana": t7["exaltation_rule_Vamana"],
                             "exaltation_rule_Balabhadra": t7["exaltation_rule_Balabhadra"]},
         "resolution": "arc = min(d, 360 - d), d the distance from the fall; strength arc / 9; exactly 180 gives 20"},
        {"id": "R10", "raw": {k: t7[k] for k in sorted(t7) if k.startswith("grading")},
         "resolution": "gradings retained as source context only; no P4 decision or interpretation"},
        {"id": "T9", "raw": t9, "resolution": "statements recorded; G3 per O2 (G3a, G3b, G3c); no expected value uses 17;30 or 16"},
    ]


def main():
    t, digest = load(sys.argv[1])
    tb = tables(t)
    m = Model(tb)
    cases, matrix = [], {}
    # (1) every planet x dignity x state, first piece in zodiac order, at the piece's midpoint (a mechanical rule).
    for p in PLANETS:
        for k in DIGNITIES:
            for rel in RELATIONS:
                found = None
                for a, b in m.pieces(p):
                    mid = (a + b) / 2
                    lords = m.lords(mid)
                    if m.relation(p, lords[k]) == rel:
                        found = mid
                        break
                key = f"{p}.{k}.{rel}"
                if found is None:
                    rulers = sorted({r for s in SIGNS for r, _ in tb["hadda"][s]}) if k == "hadda" else None
                    matrix[key] = {"reachable": False,
                                   "why": (f"{p} rules no hadda: the hadda rulers are {', '.join(rulers)} only"
                                           if k == "hadda" and rel == "own" else "no piece of the zodiac gives it")}
                else:
                    matrix[key] = {"reachable": True}
                    cases.append(record(m, p, found, f"state {key}", "exact rational: the first such piece's midpoint"))
    # (2) exaltation: at the exaltation degree (arc 180), at the fall (arc 0), and one float ULP either side of the exaltation degree.
    for p in PLANETS:
        s, deg = tb["exaltation"][p]
        ex = F(30 * s + deg)
        fall = (ex + 180) % 360
        cases.append(record(m, p, ex, f"exaltation {p} at its exaltation degree (arc 180)", "exact"))
        cases.append(record(m, p, fall, f"exaltation {p} at its fall (arc 0)", "exact"))
        below, above = ulp_neighbours(ex)
        cases.append(record(m, p, F(below), f"exaltation {p} one ULP below its exaltation degree", f"float {below.hex()}"))
        cases.append(record(m, p, F(above), f"exaltation {p} one ULP above its exaltation degree", f"float {above.hex()}"))
    # (3) every hadda, decan and ninth-part boundary of Aries (for Mars) and of Virgo (for Mercury), with both cusps.
    for p, s in (("Mars", 0), ("Mercury", 5)):
        base = F(30 * s)
        bounds, acc = {F(0), F(30)}, 0
        for _, e in tb["hadda"][SIGNS[s]]:
            acc += e
            bounds.add(F(acc))
        bounds |= {F(10), F(20)} | {F(10 * k, 3) for k in range(1, 9)}
        for b in sorted(bounds):
            x = (base + b) % 360
            below, above = ulp_neighbours(base + b)
            for value, how in ((F(below), f"float {below.hex()}"), (x, "exact"), (F(above), f"float {above.hex()}")):
                cases.append(record(m, p, value, f"boundary {SIGNS[s]} {fstr(b)} for {p}", how))
    # (4) the cases R1, R2 and R6 decide: Mercury at Virgo 3, 6;30 and 15.
    for d in (F(3), F(13, 2), F(15)):
        cases.append(record(m, "Mercury", 150 + d, f"resolution Mercury Virgo {fstr(d)} (R1, R2, R6)", "exact"))
    # G3b: global suprema, and G3c: the Sun in Aries and in Leo, Mercury in Virgo.
    suprema = {}
    for p in PLANETS:
        v, where, attained = m.supremum(p)
        suprema[p] = {"supremum": fstr(v), "decimal": float(v), "where": [(fstr(x), kind) for x, kind in where],
                      "attained": attained}
    per_sign = {}
    for p, s in (("Sun", 0), ("Sun", 4), ("Mercury", 5)):
        v, where, attained = m.supremum(p, F(30 * s), F(30 * s + 30))
        per_sign[f"{p} in {SIGNS[s]}"] = {"supremum": fstr(v), "decimal": float(v),
                                          "where": [(fstr(x), kind) for x, kind in where], "attained": attained}
    # G2: Tajika decans against the Parashari drekkana lords (D3: the 1st, 5th and 9th signs' lords).
    g2 = []
    for s in range(12):
        for i in range(3):
            tajika = tb["decans"][SIGNS[s]][i]
            parashari = tb["domicile"][(s + 4 * i) % 12]
            g2.append({"sign": SIGNS[s], "decan": i + 1, "tajika": tajika, "parashari_drekkana_lord": parashari,
                       "differ": tajika != parashari})
    out = {
        "schema": "tajika_dignity_v1_freeze",
        "source_sha256": digest,
        "tables": {
            "domicile": list(tb["domicile"]),
            "exaltation": {p: [SIGNS[s], d] for p, (s, d) in tb["exaltation"].items()},
            "hadda": {s: [list(x) for x in tb["hadda"][s]] for s in SIGNS},
            "decans": {s: list(tb["decans"][s]) for s in SIGNS},
            "ninth_part_start": {s: SIGNS[tb["ninth_start"][s]] for s in SIGNS},
            "friends_F4": {p: sorted(tb["friends"][p]) for p in PLANETS},
            "twofold": {k: [fstr(v) for v in vs] for k, vs in tb["twofold"].items()},
            "divisor": tb["divisor"], "exaltation_divisor": tb["exaltation_divisor"],
            "triplicity_T1": {s: list(tb["triplicity"][s]) for s in SIGNS},
        },
        "witness_discrepancies": discrepancies(t),
        "reachability": matrix,
        "g3a_cases": cases,
        "g3b_suprema": suprema,
        "g3c_per_sign_suprema": per_sign,
        "g2_decans": g2,
        "counts": {"g3a_cases": len(cases), "reachable_states": sum(1 for v in matrix.values() if v["reachable"]),
                   "unreachable_states": sorted(k for k, v in matrix.items() if not v["reachable"]),
                   "g2_cells_differ": sum(1 for c in g2 if c["differ"]), "g2_cells_agree": sum(1 for c in g2 if not c["differ"])},
    }
    with open(sys.argv[2], "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, ensure_ascii=True)
        fh.write("\n")
    print(json.dumps(out["counts"], indent=1))
    for p, v in suprema.items():
        print(f"{p:8s} {v['supremum']:>10s} = {v['decimal']:.6f} attained={v['attained']} where={v['where']}")
    for k, v in per_sign.items():
        print(f"{k:18s} {v['supremum']:>10s} = {v['decimal']:.6f} attained={v['attained']} where={v['where']}")


if __name__ == "__main__":
    main()
