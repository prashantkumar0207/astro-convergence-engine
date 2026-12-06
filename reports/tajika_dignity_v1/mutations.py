"""The named mutants of ADR-0151 s10.10 (M01 to M40) and s12.3 (M41 to M48), each an exact source substitution in
engine/varshaphal/tajika_dignity.py. M01 to M40 keep their meaning; M34's anchor follows the amended text (s12.3).

Each mutant is run two ways, and is killed if either rejects it:
- the certifier's gate checks G1(d) to G5(e) (scripts/certify_tajika_dignity.py `checks`), in this process, against a copy of
  the module with the substitution (the references, holdout bases and constructed cases built once, before any mutant);
- pytest on engine/tests/test_tajika_dignity.py in a scratch git work tree (a detached checkout of the commit under audit),
  with the substituted file written in place and the original bytes restored and verified by hash afterwards.
The unmutated module must pass both first. A mutant that survives is recorded with its equivalence proof, or as a survivor.

    python -B reports/tajika_dignity_v1/mutations.py <scratch work tree> <out.json>
"""

import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import certify_tajika_dignity as certifier  # noqa: E402

TREE = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
MODULE = "engine/varshaphal/tajika_dignity.py"
TESTS = "engine/tests/test_tajika_dignity.py"

MUTANTS = (
    ("M01", "an Aries hadda ruler swapped", [(
        '(("Jupiter", 6), ("Venus", 6), ("Mercury", 8),', '(("Venus", 6), ("Jupiter", 6), ("Mercury", 8),')]),
    ("M02", "Mercury's Virgo extent 7 -> 6", [('(("Mercury", 7), ("Venus", 10),', '(("Mercury", 6), ("Venus", 11),')]),
    ("M03", "Leo's decans as the drekkana", [(
        '("Saturn", "Jupiter", "Mars"), ("Sun", "Venus", "Mercury")', '("Sun", "Jupiter", "Mars"), ("Sun", "Venus", "Mercury")')]),
    ("M04", "Virgo's ninth-part starting at Virgo", [(
        "NINTH_PART_START = (0, 9, 6, 3, 0, 9, 6, 3, 0, 9, 6, 3)", "NINTH_PART_START = (0, 9, 6, 3, 0, 5, 6, 3, 0, 9, 6, 3)")]),
    ("M05", "the ninth-part index rounded", [("int(degree * 3 // 10)", "round(degree * 3 / 10)")]),
    ("M06", "Mercury in the luminaries' group", [(
        'F4_GROUPS = (frozenset({"Sun", "Moon", "Mars", "Jupiter"}), frozenset({"Mercury", "Venus", "Saturn"}))',
        'F4_GROUPS = (frozenset({"Sun", "Moon", "Mars", "Jupiter", "Mercury"}), frozenset({"Venus", "Saturn"}))')]),
    ("M07", "own read as friend", [('        return "own"\n', '        return "friend"\n')]),
    ("M08", "hadda and decan values swapped", [(
        '           "hadda": (Fraction(15), Fraction(15, 2), Fraction(15, 4)),\n'
        '           "decan": (Fraction(10), Fraction(5), Fraction(5, 2)),',
        '           "hadda": (Fraction(10), Fraction(5), Fraction(5, 2)),\n'
        '           "decan": (Fraction(15), Fraction(15, 2), Fraction(15, 4)),')]),
    ("M09", "the enemy value 1/4 -> 1/8", [(
        'TWOFOLD = {"domicile": (Fraction(30), Fraction(15), Fraction(15, 2)),',
        'TWOFOLD = {"domicile": (Fraction(30), Fraction(15), Fraction(15, 4)),')]),
    ("M10", "divisor 5", [("DIVISOR = 4\n", "DIVISOR = 5\n")]),
    ("M11", "exaltation divisor 10", [("EXALTATION_DIVISOR = 9\n", "EXALTATION_DIVISOR = 10\n")]),
    ("M12", "the arc not folded", [("    return min(distance, 360 - distance)\n", "    return distance\n")]),
    ("M13", "the fall equal to the exaltation", [(
        "    fall = (30 * sign + degree + 180) % 360\n", "    fall = (30 * sign + degree) % 360\n")]),
    ("M14", "exaltation omitted", [("    exaltation = arc / EXALTATION_DIVISOR\n", "    exaltation = Fraction(0)\n")]),
    ("M15", "<= at hadda boundaries", [("        if degree < end:\n", "        if degree <= end:\n")]),
    ("M16", "a decan boundary owned by the earlier decan", [(
        "    decan = DECANS[sign][int(degree // 10)]\n", "    decan = DECANS[sign][max(0, math.ceil(degree / 10) - 1)]\n")]),
    ("M17", "the sign index rounded", [(
        "    sign = int(x // 30)\n    degree = x - 30 * sign\n", "    sign = min(11, round(x / 30))\n    degree = x - 30 * sign\n")]),
    ("M18", "360 accepted, unreduced", [("    if not 0 <= x < 360:\n", "    if not 0 <= x <= 360:\n")]),
    ("M19", "NaN and infinity accepted", [(
        "    if isinstance(value, float) and not math.isfinite(value):\n", "    if False:\n")]),
    ("M20", "a bool accepted", [(
        "    if type(value) is bool or not isinstance(value, (int, float, Fraction)):\n",
        "    if not isinstance(value, (int, float, Fraction)):\n")]),
    ("M21", "Rahu accepted", [(
        "    if type(planet) is not str or planet not in PLANETS:\n",
        '    if type(planet) is not str or planet not in PLANETS + ("Rahu",):\n')]),
    ("M22", "T1's day and night swapped", [(
        '    return TRIPLICITY_T1[sign][0 if day_night == "day" else 1]\n',
        '    return TRIPLICITY_T1[sign][1 if day_night == "day" else 0]\n')]),
    ("M23", "T2-style T1", [(
        '    return TRIPLICITY_T1[sign][0 if day_night == "day" else 1]\n',
        '    return TRIPLICITY_T1[sign % 4][0 if day_night == "day" else 1]\n')]),
    ("M24", "supremum ignoring left limits", [(
        '        for x, kind in ((a, "attained"), (c, "left_limit")):\n', '        for x, kind in ((a, "attained"),):\n')]),
    ("M25", "attained always true", [(
        '    return best, where, any(kind == "attained" for _x, kind in where)\n', "    return best, where, True\n")]),
    ("M26", "intervals by their ends", [(
        "    points = [low] + _surfaces_in(planet, low, high)\n", "    points = [low]\n")]),
    ("M27", "intervals ignoring interior (decan and ninth-part) breakpoints", [(
        "        points |= {base + 10, base + 20}\n        points |= {base + Fraction(10 * k, 3) for k in range(1, 9)}\n", "")]),
    ("M28", "no wrap past 360", [(
        "    while 360 * turn <= high:\n", "    while turn == math.floor(low / 360) and 360 * turn <= high:\n")]),
    ("M29", "the enclosure without its rate term", [("        rate = Fraction(bound)\n", "        rate = Fraction(0)\n")]),
    ("M30", "ETA dropped", [("    eta = Fraction(record.ETA)\n", "    eta = Fraction(0)\n")]),
    ("M31", "the base's failure ignored", [(
        '    if sign_state.state == "UNKNOWN" and not sign_state.possible:\n', "    if False:\n")]),
    ("M32", "the speed check removed", [("    elif not abs(speed) <= bound:\n", "    elif False:\n")]),
    ("M33", "t* outside the interval not checked", [("    elif not low_t <= t_star <= high_t:\n", "    elif False:\n")]),
    ("M34", "STABLE with nothing attained", [(
        '    return DignityState(output, "UNKNOWN", tuple(sorted(attained)), tuple(sorted(possible)),\n'
        '                        "a possible value is not proved attained by any birth in the interval", source)\n',
        '    return DignityState(output, "STABLE", tuple(sorted(possible))[:1], tuple(sorted(possible)), "", source)\n')]),
    ("M35", "domicile from the recorded point only", [(
        "    domicile_possible = {_domicile_label(planet, sign) for sign in sign_state.possible}\n"
        "    domicile_attained = {_domicile_label(planet, sign) for sign in sign_state.values}\n",
        '    domicile_possible = {_domicile_label(planet, dict(base.at_recorded_birth)[f"sign.{planet}"])}\n'
        "    domicile_attained = set(domicile_possible)\n")]),
    ("M36", "the triplicity's possible set taken from the cells only", [(
        "        state = _decide(output, possible, attained, None)\n", "        state = _decide(output, set(attained), attained, None)\n")]),
    ("M37", "a superseded base not refused", [(
        "        if record.superseded(store, entities, annual.identity):\n", "        if False:\n")]),
    ("M38", "the identity omitting the base", [(
        'for field in fields(value) if field.name != "identity"}', 'for field in fields(value) if field.name not in ("identity", "base")}')]),
    ("M39", "a non-canonical payload", [(
        '    return json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)\n',
        '    return json.dumps(content, sort_keys=False, separators=(",", ":"), ensure_ascii=True, allow_nan=False)\n')]),
    ("M40", "strength from the recorded point only", [(
        "        infimum, inf_attained = _extremum(candidates, min)\n        supremum_, sup_attained = _extremum(candidates, max)\n"
        "        strength = PlanetStrength(",
        "        infimum, inf_attained = _extremum(_near_candidates, min)\n"
        "        supremum_, sup_attained = _extremum(_near_candidates, max)\n        strength = PlanetStrength(")]),
    # ADR-0151 s12.3: A1's mutants.
    ("M41", "s10.6's old enclosure restored", [(
        "        radius = rate * max(Fraction(t_star) - Fraction(low_t), Fraction(high_t) - Fraction(t_star)) + eta\n"
        "        low, high = exact - radius, exact + radius\n",
        "        low = exact - rate * (Fraction(t_star) - Fraction(low_t)) - eta\n"
        "        high = exact + rate * (Fraction(high_t) - Fraction(t_star)) + eta\n")]),
    ("M42", "the radius from min, not max", [(
        "        radius = rate * max(Fraction(t_star) - Fraction(low_t), Fraction(high_t) - Fraction(t_star)) + eta\n",
        "        radius = rate * min(Fraction(t_star) - Fraction(low_t), Fraction(high_t) - Fraction(t_star)) + eta\n")]),
    ("M43", "the radius from the recorded speed instead of B", [(
        "        rate = Fraction(bound)\n", "        rate = abs(Fraction(speed))\n")]),
    ("M44", "the provenance dropped from DignityPoint", [(
        "                        exaltation_arc=arc, exaltation=exaltation, raw=raw, vimshopaka=raw / DIVISOR,\n"
        "                        source_selection=SOURCE_SELECTION)\n",
        "                        exaltation_arc=arc, exaltation=exaltation, raw=raw, vimshopaka=raw / DIVISOR,\n"
        "                        source_selection=None)\n")]),
    ("M45", "the provenance dropped from the component", [(
        "profile=annual.profile, choices=CHOICES, source_selection=SOURCE_SELECTION,\n",
        "profile=annual.profile, choices=CHOICES, source_selection=None,\n")]),
    ("M46", "the provenance dropped from PlanetStrength", [(
        '                                  _fraction_text(dignity(planet, exact % 360).vimshopaka), "", SOURCE_SELECTION)\n',
        '                                  _fraction_text(dignity(planet, exact % 360).vimshopaka), "", None)\n')]),
    ("M47", "the confidence relabelled high", [(
        '("source_selection_confidence", "low")', '("source_selection_confidence", "high")')]),
    ("M48", "the provenance attached to the triplicity", [(
        '    return None if output.startswith("triplicity.") else SOURCE_SELECTION\n', "    return SOURCE_SELECTION\n")]),
)

#: Survivors proved equivalent (none expected; filled only with a stated proof).
EQUIVALENT = {}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pytest_in_tree():
    started = time.time()
    result = subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", TESTS],
                            capture_output=True, text=True, cwd=TREE)
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    return result.returncode == 0, (lines[-1] if lines else result.stderr[-200:]), round(time.time() - started, 1)


def main():
    source = (ROOT / MODULE).read_bytes()
    if (TREE / MODULE).read_bytes() != source or (TREE / TESTS).read_bytes() != (ROOT / TESTS).read_bytes():
        raise SystemExit("the scratch work tree's module or tests differ from the audited ones")
    ctx = certifier.Context()
    try:
        baseline_checks = certifier.checks(certifier.variant(), ctx)
        baseline_pytest = pytest_in_tree()
        baseline_passed = not any(baseline_checks.values()) and baseline_pytest[0]
        print("baseline", baseline_passed, baseline_pytest[1], {k: len(v) for k, v in baseline_checks.items() if v}, flush=True)
        if not baseline_passed:
            raise SystemExit("the unmutated module does not pass")
        results = []
        target = TREE / MODULE
        for mutant_id, name, replacements in MUTANTS:
            text = source.decode("utf-8")
            for old, new in replacements:
                if text.count(old) != 1:
                    raise SystemExit(f"{mutant_id}: the anchor is not unique: {old[:60]!r}")
                text = text.replace(old, new)
            started = time.time()
            try:
                mutant = certifier.variant(source=text)
                found = certifier.checks(mutant, ctx)
            except Exception as error:  # noqa: BLE001 - a mutant that cannot load is killed at import
                found = {"import": [f"{type(error).__name__}: {error}"]}
            by_checks = sorted(k for k, v in found.items() if v)
            try:
                target.write_bytes(text.encode("utf-8"))
                passed, summary, seconds = pytest_in_tree()
            finally:
                target.write_bytes(source)
            if digest(target.read_bytes()) != digest(source):
                raise SystemExit("the scratch module was not restored")
            killed = bool(by_checks) or not passed
            entry = {"id": mutant_id, "name": name, "killed": killed, "by_checks": by_checks,
                     "first_failure": next((v[0][:200] for k, v in sorted(found.items()) if v), None),
                     "pytest_killed": not passed, "pytest": summary, "seconds": round(time.time() - started, 1),
                     "equivalent_proof": EQUIVALENT.get(mutant_id)}
            results.append(entry)
            print(mutant_id, "KILLED" if killed else "SURVIVED", by_checks, summary, flush=True)
    finally:
        ctx.close()
    report = {
        "schema": "tajika_dignity_v1_mutations",
        "adr": "ADR-0151 s10.10, s12.3",
        "module": MODULE,
        "module_sha256": digest(source.replace(b"\r\n", b"\n")),
        "runner_sha256": digest(Path(__file__).read_bytes()),
        "certifier_sha256": digest((ROOT / "scripts" / "certify_tajika_dignity.py").read_bytes()),
        "baseline_passed": True,
        "baseline_pytest": baseline_pytest[1],
        "count": len(results),
        "killed": sum(1 for r in results if r["killed"]),
        "survivors": [r["id"] for r in results if not r["killed"]],
        "results": results,
    }
    OUT.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{report['killed']} of {report['count']} killed; survivors {report['survivors']}")


if __name__ == "__main__":
    main()
