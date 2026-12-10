"""ADR-0155 s5: derive reports/tajika_aspect_v1/freeze.json from the witness transcription and the speed scan.

Reads witness/transcription_claude.json (hash-checked against ADR-0155 s4) and acceleration_scan.json. Writes freeze.json:
the frozen places and kinds, the N3 rules (W1 printed 175's rows, with Samarasimha's two rows for the sextiles, D7), the orbs (D8),
the limits and conventions of s5.2 and s5.3, the speed bounds of s5.7, and A2's known-answer cases. Imports nothing from engine.

It checks, before writing, that the table-built N3 rules equal the verse rules of T6 at f = 0, 1/2, 1, ..., 30, and that the
places' values agree with the table's points at f = 0 wherever Tuka's rule keeps Samarasimha's value.

    python reports/tajika_aspect_v1/derive_freeze.py          # writes freeze.json
    python reports/tajika_aspect_v1/derive_freeze.py --check  # exit 1 unless freeze.json equals the derivation, byte for byte
"""

import ast
import hashlib
import json
import math
import re
import sys
from decimal import ROUND_CEILING, Decimal
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
WITNESS = HERE / "witness" / "transcription_claude.json"
SCAN = HERE / "acceleration_scan.json"
OUT = HERE / "freeze.json"
WITNESS_SHA256 = "5e97ded61fc489c203fdcef0614202ad9c4aa919941d21800973e1f45cf5d696"  # ADR-0155 s4
PLANETS = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")


def fs(value):
    value = F(value)
    return f"{value.numerator}/{value.denominator}" if value.denominator != 1 else str(value.numerator)


def formula(text, **names):
    """Evaluate a rule such as '45 - 3f/2' or '2(30 - f)' exactly, with only numbers, the given names, + - * / and brackets."""

    source = text.replace(" ", "")
    source = re.sub(r"(\d)([a-z(])", r"\1*\2", source)
    source = re.sub(r"\)([\d(a-z])", r")*\1", source)
    tree = ast.parse(source, mode="eval")

    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, int):
            return F(node.value)
        if isinstance(node, ast.Name) and node.id in names:
            return F(names[node.id])
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -ev(node.operand)
        if isinstance(node, ast.BinOp) and type(node.op) in (ast.Add, ast.Sub, ast.Mult, ast.Div):
            a, b = ev(node.left), ev(node.right)
            if isinstance(node.op, ast.Add):
                return a + b
            if isinstance(node.op, ast.Sub):
                return a - b
            return a * b if isinstance(node.op, ast.Mult) else a / b
        raise ValueError(f"not an allowed rule: {text}")

    return ev(tree)


def up2(value):
    """Round up to two significant figures, as an exact decimal string."""
    d = Decimal(repr(value))
    quantum = Decimal(1).scaleb(d.adjusted() - 1)
    return format(((d / quantum).to_integral_value(rounding=ROUND_CEILING) * quantum).normalize(), "f")


def derive():
    raw = WITNESS.read_bytes()
    if hashlib.sha256(raw).hexdigest() != WITNESS_SHA256:
        raise SystemExit("the witness file's SHA-256 differs from ADR-0155 s4's")
    w = json.loads(raw)
    t1, t3, t6 = w["T1_places"], w["T3_tuka_table"], w["T6_n3_tuka"]

    places = {p: {"kind": t1["kind"][p], "samarasimha_value": t1["samarasimha_value"][p]}
              for p in sorted(t1["kind"], key=int)}
    rules = {row[0]: row[1:] for row in t3["rows"]}
    for row in t3["samarasimha_rows"]:  # D7: Samarasimha's ratios for the two sextiles
        rules[row[0]] = row[1:]
    n3 = {str(r): (rules[str(r)] if str(r) in rules else None) for r in range(12)}  # [multiplier, divisor, points]
    if sorted(r for r, v in n3.items() if v is None) != sorted(t3["remainders_without_row"]):
        raise SystemExit("the remainders without a row differ from T3")

    verse = dict(t6["by_remainder_vamana_ratios"])
    verse.update(t6["by_remainder_samarasimha_ratios"])
    for r, row in n3.items():
        if row is None:
            continue
        multiplier, divisor, points = (F(x) for x in row)
        for k in range(61):
            f = F(k, 2)
            if points - multiplier * f / divisor != formula(verse[r], f=f):
                raise SystemExit(f"the table and the verse differ at r = {r}, f = {f}")
    # Where Tuka keeps Samarasimha's value (all but the squares, printed 178 n. 20), the table's points at f = 0 equal the place's.
    for r, row in n3.items():
        if row is not None and r not in ("3", "9"):
            if F(row[2]) != F(places[str(int(r) + 1)]["samarasimha_value"]):
                raise SystemExit(f"the points at r = {r} differ from Samarasimha's place value")

    scan = json.loads(SCAN.read_text(encoding="utf-8"))
    acceleration = {p: up2(2 * scan["planets"][p]["positional_acceleration"]) for p in PLANETS}
    departure = {p: up2(2 * scan["planets"][p]["speed_departure"]) for p in PLANETS}

    # A2's known answers (ADR-0155 s5.8). Longitudes are exact; speeds are synthetic dyadic floats, since W1 gives none.
    speeds = {"Sun": "1", "Moon": "13", "Mars": "1/2", "Mercury": "3/2", "Jupiter": "1/8", "Venus": "5/4", "Saturn": "1/16"}

    def pair(label, a, la, b, lb, value, strength, x=None, y=None, place=None, locator=""):
        return {"label": label, "locator": locator, "a": a, "longitude_a": la, "speed_a": speeds[a], "b": b, "longitude_b": lb,
                "speed_b": speeds[b], "value": value, "strength": strength, "x": x, "y": y, "place_a_to_b": place}

    configurations = [
        pair("E1", "Sun", "122", "Mars", "226", "ITTHASALA_ONGOING;Sun", "4/3", x="14", place=4, locator="printed 263, 271"),
        pair("E1-variant", "Sun", "136", "Mars", "226", "ITTHASALA_PERFECTED;Sun", "20", x="0", place=4, locator="printed 263"),
        pair("E2", "Moon", "323/10", "Saturn", "12739/60", "ITTHASALA_ONGOING;Moon", "719/36", x="1/60", place=7,
             locator="printed 265; W1 states perfected, the frozen 1/120 limit does not (disclosed)"),
        pair("E3", "Venus", "659/2", "Jupiter", "334", "ITTHASALA_CROSS_SIGN;Venus", None, y="9/2", place=2, locator="printed 267"),
        pair("E4", "Venus", "95", "Mars", "347", "ITTHASALA_FUTURE;Venus", None, x="12", place=9, locator="printed 267"),
        pair("E5", "Mercury", "77", "Jupiter", "256", "ISARAPHA;Mercury", "20/7", x="-1", place=7, locator="printed 275"),
        pair("E5-variant", "Mercury", "88", "Jupiter", "256", "NONE;Mercury", None, x="-12", place=7, locator="printed 275"),
    ]
    values = [
        {"label": "DP-045 s7.4 sextile", "aspecting": "5", "aspected": "72", "d": "67", "r": 2, "f": "7", "value": "92/3"},
        {"label": "DP-045 s7.4 trine", "aspecting": "5", "aspected": "132", "d": "127", "r": 4, "f": "7", "value": "69/2"},
        {"label": "printed 177 example", "aspecting": "5", "aspected": "165", "d": "160", "r": 5, "f": "10", "value": "0",
         "n2_value": w["T5_example_177"]["stated_value_easy_method"]},
    ]
    return {
        "adr": "ADR-0155 s5",
        "witness_sha256": WITNESS_SHA256,
        "places": places,
        "no_aspect_places": t1["no_aspect_places"],
        "n3_rules": n3,
        "n1_constants": w["T2_n1_constants"]["by_remainder"],
        "n2_rules": w["T4_n2_easy_method"]["by_remainder"],
        "vamana_sextile_rule": t6["by_remainder_vamana_ratios"]["2"],
        "orbs": w["T7_orbs"]["degrees"],
        "perfected_limit": w["T9_itthashala"]["perfected_limit_degrees"],
        "isarapha_limit": "1",
        "station_speed": "1/60",
        "relative_speed": "1/60",
        "acceleration_bounds": acceleration,
        "speed_departure_bounds": departure,
        "speed_scan": {"step_days": scan["step_days"], "sha256": hashlib.sha256(SCAN.read_bytes()).hexdigest()},
        "example_speeds": speeds,
        "known_configurations": configurations,
        "known_values": values,
    }


def render():
    return json.dumps(derive(), indent=1, sort_keys=True, ensure_ascii=True) + "\n"


def main():
    text = render()
    if "--check" in sys.argv[1:]:
        same = OUT.exists() and OUT.read_bytes() == text.encode("utf-8")
        print("freeze.json reproduces" if same else "freeze.json differs from the derivation")
        return 0 if same else 1
    OUT.write_bytes(text.encode("utf-8"))
    print(f"wrote {OUT.name}: sha256 {hashlib.sha256(text.encode('utf-8')).hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
