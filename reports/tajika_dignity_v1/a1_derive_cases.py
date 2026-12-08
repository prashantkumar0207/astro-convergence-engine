"""ADR-0151 s12 (B1): expected outcomes of the discriminating constructed cases c7 to c12, derived before code from the
corrected enclosure and the old one, with the independent validator's routes only (the engine is never imported).

usage (from the P2 worktree root): python -B derive_cases.py <out.json>
"""
import json
import sys
from fractions import Fraction as F
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
import validate_tajika_dignity_holdout as v  # noqa: E402

assert not any(name.split(".")[0] == "engine" for name in sys.modules)

B = F(2.6)            # P1's Mercury bound (ADR-0150 s3.4), as the float 2.6
ETA = F(1e-6)         # P1's ETA (ADR-0150 s3.6), as the float 1e-6
SHORT, LONG = F(1, 2 ** 10), F(1, 2 ** 7)   # day offsets, exact in binary at any Julian day
CASES = (
    # name, longitude (float), recorded speed, t* - r0, r1 - t*, what it covers
    ("c7", 5.99, -2.0, LONG, SHORT, "retrograde, longer before t*: a hadda boundary above L"),
    ("c8", 30.01, -2.0, SHORT, LONG, "retrograde, longer after t*: a sign cusp below L"),
    ("c9", 6.01, 2.0, LONG, SHORT, "direct, longer before t*: a hadda boundary below L"),
    ("c10", 5.99, 2.0, SHORT, LONG, "direct, longer after t*: a hadda boundary above L"),
    ("c11", 0.01, -2.0, SHORT, LONG, "retrograde, longer after t*: wraps below 0"),
    ("c12", 359.99, -2.0, LONG, SHORT, "retrograde, longer before t*: wraps above 360"),
)


def text(x):
    return f"{x.numerator}/{x.denominator}" if x.denominator != 1 else str(x.numerator)


def state(sets):
    return "STABLE" if len(sets) == 1 else "UNKNOWN"


def over(low, high):
    r = v.interval("Mercury", low, high)
    return {"sets": r["sets"], "infimum": r["infimum"], "supremum": r["supremum"]}


out = {}
for name, longitude, speed, before, after, what in CASES:
    L, s = F(longitude), F(speed)
    radius = B * max(before, after) + ETA
    new = (L - radius, L + radius)
    old = (L - B * before - ETA, L + B * after + ETA)
    linear = sorted((L - s * before, L + s * after))          # L(r0), L(r1) at the recorded speed
    extreme = (L - B * before, L + B * before, L - B * after, L + B * after)   # admissible paths, either direction
    hull = (min(linear + [L, *extreme]), max(linear + [L, *extreme]))
    path = (min(linear + [L]), max(linear + [L]))
    n, o, h, p = over(*new), over(*old), over(*hull), over(*path)
    old_fails = []
    if not (old[0] <= path[0] and path[1] <= old[1]):
        old_fails.append("misses the linear trajectory")
    if not (old[0] <= hull[0] and hull[1] <= old[1]):
        old_fails.append("misses an admissible extreme")
    for k in ("hadda", "decan", "ninth_part"):
        if not set(h["sets"][k]) <= set(o["sets"][k]):
            old_fails.append(f"{k}: an admissible value is not possible")
        if state(o["sets"][k]) == "STABLE" and len(p["sets"][k]) > 1:
            old_fails.append(f"{k}: STABLE while the linear trajectory crosses")
    if not (o["infimum"] <= h["infimum"] and h["supremum"] <= o["supremum"]):
        old_fails.append("the strength enclosure misses an admissible strength")
    assert new[0] <= hull[0] and hull[1] <= new[1]
    for k in ("hadda", "decan", "ninth_part"):
        assert set(h["sets"][k]) <= set(n["sets"][k])
    assert n["infimum"] <= h["infimum"] and h["supremum"] <= n["supremum"]
    out[name] = {
        "covers": what, "planet": "Mercury", "longitude": longitude, "speed": speed,
        "t_star_minus_r0": text(before), "r1_minus_t_star": text(after),
        "enclosure": [text(new[0]), text(new[1])], "old_enclosure": [text(old[0]), text(old[1])],
        "linear_ends": [text(x) for x in linear], "admissible_hull": [text(hull[0]), text(hull[1])],
        "expected": {k: {"state": state(n["sets"][k]), "possible": n["sets"][k]} for k in ("hadda", "decan", "ninth_part")},
        "expected_strength": [text(n["infimum"]), text(n["supremum"])],
        "old_formula": {k: {"state": state(o["sets"][k]), "possible": o["sets"][k]} for k in ("hadda", "decan", "ninth_part")},
        "old_formula_fails": old_fails,
    }
json.dump(out, open(sys.argv[1], "w", encoding="utf-8"), indent=1)
for name, c in out.items():
    print(name, c["covers"])
    print("   new", {k: (x["state"], x["possible"]) for k, x in c["expected"].items()})
    print("   old", {k: (x["state"], x["possible"]) for k, x in c["old_formula"].items()}, "fails:", c["old_formula_fails"])
