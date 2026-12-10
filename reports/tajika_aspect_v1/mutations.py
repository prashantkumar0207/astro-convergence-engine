"""The named mutants of ADR-0155 s5.10 (M1 to M44), each an exact source substitution in engine/varshaphal/tajika_aspect.py.

Each mutant is run two ways, and is killed if either rejects it:
- the certifier's gate checks A0 to A6(f) (scripts/certify_tajika_aspect.py `checks`), in this process, against a copy of the
  module with the substitution (the references, holdout bases and constructed cases built once, before any mutant);
- pytest on engine/tests/test_tajika_aspect.py in a scratch git work tree (a detached checkout of the commit under audit),
  with the substituted file written in place and the original bytes restored and verified by hash afterwards.
The unmutated module must pass both first. A mutant that survives is recorded with its equivalence proof, or as a survivor.

    python -B reports/tajika_aspect_v1/mutations.py <scratch work tree> <out.json>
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

import certify_tajika_aspect as certifier  # noqa: E402

TREE = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
MODULE = "engine/varshaphal/tajika_aspect.py"
TESTS = "engine/tests/test_tajika_aspect.py"

_CLASSIFY_PLACE = (
    '        if PERFECTED_LIMIT < x <= orb:\n            return "ITTHASALA_ONGOING", ""\n')
_ISARAPHA = '        if -orb <= x <= -ISARAPHA_LIMIT:\n'
_CROSS = ('        if swifter_retrograde:\n            return "NONE", "retrograde swifter behind"\n'
          '        return "ITTHASALA_CROSS_SIGN", ""\n')
_SPREAD = "            spread = ACCELERATION_BOUNDS[planet] * delta + 2 * SPEED_DEPARTURE_BOUNDS[planet] + eta\n"

MUTANTS = (
    # N3
    ("M1", "r = 0: points 60 -> 61", [("{0: (2, 1, 60),", "{0: (2, 1, 61),")]),
    ("M2", "r = 2: slope 4/3 -> 1", [(" 2: (4, 3, 40),", " 2: (3, 3, 40),")]),
    ("M3", "r = 3: points 30 -> 31", [(" 3: (1, 1, 30),", " 3: (1, 1, 31),")]),
    ("M4", "r = 4: slope 3/2 -> 3", [(" 4: (3, 2, 45),", " 4: (3, 1, 45),")]),
    ("M5", "r = 6: points 60 -> 45", [(" 6: (2, 1, 60),", " 6: (2, 1, 45),")]),
    ("M6", "r = 8: slope 3/2 -> 1", [(" 8: (3, 2, 45),", " 8: (2, 2, 45),")]),
    ("M7", "r = 9: slope 1 -> 1/2", [(" 9: (1, 1, 30),", " 9: (1, 2, 30),")]),
    ("M8", "r = 10: points 10 -> 15", [("10: (2, 6, 10)}", "10: (2, 6, 15)}")]),
    ("M9", "a nonzero value at r = 1", [(
        "        return remainder, f, Fraction(0)\n",
        "        return remainder, f, Fraction(1) if remainder == 1 else Fraction(0)\n")]),
    ("M10", "f / 30 in place of f for r = 3", [(
        "    return remainder, f, points - Fraction(multiplier) * f / divisor\n",
        "    return remainder, f, points - Fraction(multiplier) * (f / 30 if remainder == 3 else f) / divisor\n")]),
    # geometry
    ("M11", "the remainder rounded, not floored", [(
        "    remainder = int(d // 30)\n    f = d - 30 * remainder\n",
        "    remainder = round(d / 30) % 12\n    f = d - 30 * remainder\n")]),
    ("M12", "d reversed (aspecting minus aspected)", [("    d = (b - a) % 360\n", "    d = (a - b) % 360\n")]),
    ("M13", "the bands right-closed", [(
        "    remainder = int(d // 30)\n    f = d - 30 * remainder\n",
        "    remainder = (math.ceil(d / 30) - 1) % 12\n    f = (d - 30 * remainder) % 360\n")]),
    ("M14", "the place counted from 0", [
        ("    return (_sign(b) - _sign(a)) % 12 + 1\n", "    return (_sign(b) - _sign(a)) % 12\n"),
        ("    where = (_sign(b) - _sign(a)) % 12 + 1\n", "    where = (_sign(b) - _sign(a)) % 12\n")]),
    # places
    ("M15", "the 3rd and 11th values swapped", [
        ("{1: Fraction(60), 3: Fraction(40),", "{1: Fraction(60), 3: Fraction(10),"),
        ("               10: Fraction(15), 11: Fraction(10)}", "               10: Fraction(15), 11: Fraction(40)}")]),
    ("M16", "the squares at 30", [
        (" 4: Fraction(15), 5: Fraction(45),", " 4: Fraction(30), 5: Fraction(45),"),
        ("               10: Fraction(15), 11: Fraction(10)}", "               10: Fraction(30), 11: Fraction(10)}")]),
    ("M17", "place 2 treated as an aspect place", [(
        "ASPECT_PLACES = (1, 3, 4, 5, 7, 9, 10, 11)", "ASPECT_PLACES = (1, 2, 3, 4, 5, 7, 9, 10, 11)")]),
    # orbs
    ("M18", "Mars's orb 7", [('"Mars": Fraction(8)', '"Mars": Fraction(7)')]),
    ("M19", "the slower's orb in a configuration", [(
        "    orb = ORBS[swifter]\n    k = (_sign(lt) - _sign(ls)) % 12\n",
        "    orb = ORBS[slower]\n    k = (_sign(lt) - _sign(ls)) % 12\n")]),
    ("M20", "the aspected's orb in O1", [("        orb, found = ORBS[a], set()\n", "        orb, found = ORBS[b], set()\n")]),
    ("M21", "orb membership exclusive at equality", [
        (_CLASSIFY_PLACE, '        if PERFECTED_LIMIT < x < orb:\n            return "ITTHASALA_ONGOING", ""\n'),
        (_ISARAPHA, "        if -orb < x <= -ISARAPHA_LIMIT:\n"),
        ("    if 0 < y <= orb:\n", "    if 0 < y < orb:\n"),
        ('    return "FULL" if abs(_within(b) - _within(a)) <= orb else "MIDDLING"\n',
         '    return "FULL" if abs(_within(b) - _within(a)) < orb else "MIDDLING"\n')]),
    # labels
    ("M22", "the perfected limit 1/60", [("PERFECTED_LIMIT = Fraction(1, 120)", "PERFECTED_LIMIT = Fraction(1, 60)")]),
    ("M23", "perfected excluding 0", [("        if 0 <= x <= PERFECTED_LIMIT:\n", "        if 0 < x <= PERFECTED_LIMIT:\n")]),
    ("M24", "PASSING dropped (to ISARAPHA)", [(
        '        if -ISARAPHA_LIMIT < x < 0:\n            return "ITTHASALA_PASSING", ""\n',
        '        if -ISARAPHA_LIMIT < x < 0:\n            return "ISARAPHA", ""\n')]),
    ("M25", "ISARAPHA at exactly one degree excluded", [(_ISARAPHA, "        if -orb <= x < -ISARAPHA_LIMIT:\n")]),
    ("M26", "ISARAPHA beyond the orb allowed", [(_ISARAPHA, "        if x <= -ISARAPHA_LIMIT:\n")]),
    ("M27", "FUTURE merged into ONGOING", [(
        '            return "ITTHASALA_FUTURE", ""\n', '            return "ITTHASALA_ONGOING", ""\n')]),
    # retrograde
    ("M28", "the retrograde-swifter rule dropped", [("        if x > 0 and swifter_retrograde:\n", "        if False:\n")]),
    ("M29", "the variety flag dropped", [(
        '    suffix = ";slower_retrograde" if label.startswith("ITTHASALA") and slower_retrograde else ""\n',
        '    suffix = ""\n')]),
    ("M30", "CROSS_SIGN allowed for a retrograde swifter", [(_CROSS, '        return "ITTHASALA_CROSS_SIGN", ""\n')]),
    ("M31", "CROSS_SIGN dropped", [(_CROSS, '        if swifter_retrograde:\n            return "NONE", '
                                           '"retrograde swifter behind"\n        return "NONE", ""\n')]),
    # speeds
    ("M32", "swiftness by signed speed", [("    if abs(va) > abs(vb):\n", "    if va > vb:\n")]),
    ("M33", "NO_RESULT at equality (<=)", [
        ("    if abs(abs(speed_a) - abs(speed_b)) < RELATIVE_SPEED:\n",
         "    if abs(abs(speed_a) - abs(speed_b)) <= RELATIVE_SPEED:\n"),
        ("        if abs(speed) < STATION_SPEED:\n", "        if abs(speed) <= STATION_SPEED:\n")]),
    ("M34", "the station test dropped", [("        if abs(speed) < STATION_SPEED:\n", "        if False:\n")]),
    ("M35", "the relative-speed test dropped", [(
        "    if abs(abs(speed_a) - abs(speed_b)) < RELATIVE_SPEED:\n", "    if False:\n")]),
    # strength
    ("M36", "the slower's orb in the strength", [(
        "        strength = 20 * (orb - x) / orb\n", "        strength = 20 * (ORBS[slower] - x) / ORBS[slower]\n")]),
    ("M37", "the isarapha strength as 20 (orb - |x|) / orb", [(
        "        strength = 20 * abs(x) / orb\n", "        strength = 20 * (orb - abs(x)) / orb\n")]),
    # stability
    ("M38", "ends-only possible sets", [(
        "    probes = points + [(a + b) / 2 for a, b in zip(points, points[1:])]\n", "    probes = [low, high]\n")]),
    ("M39", "the one-sided enclosure", [(
        "    wide = _Box(positions, delta, record.RATE_BOUNDS)\n",
        "    wide = _Box(positions, delta, record.RATE_BOUNDS)\n"
        "    for _p, (_l, _v) in positions.items():\n"
        "        _b = Fraction(record.RATE_BOUNDS[_p])\n"
        "        wide.longitude[_p] = (_l - _b * (t_star - Fraction(low_t)) - Fraction(record.ETA),\n"
        "                              _l + _b * (Fraction(high_t) - t_star) + Fraction(record.ETA))\n")]),
    ("M40", "ETA dropped", [(
        "        eta = Fraction(record.ETA)\n        self.longitude, self.speed = {}, {}\n",
        "        eta = Fraction(0)\n        self.longitude, self.speed = {}, {}\n")]),
    ("M41", "no speed enclosure", [(_SPREAD, "            spread = Fraction(0)\n")]),
    ("M42", "the speed departure 2J dropped", [(
        _SPREAD, "            spread = ACCELERATION_BOUNDS[planet] * delta + eta\n")]),
    # record
    ("M43", "the superseded check dropped", [(
        "        if record.superseded(store, entities, annual.identity):\n", "        if False:\n")]),
    ("M44", "places from per-planet possible sets only (no cells, so never UNSTABLE)", [(
        "    for cell in base.cells:\n", "    for cell in ():\n")]),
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
                passed, summary, _seconds = pytest_in_tree()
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
        "schema": "tajika_aspect_v1_mutations",
        "adr": "ADR-0155 s5.10",
        "module": MODULE,
        "module_sha256": digest(source.replace(b"\r\n", b"\n")),
        "runner_sha256": digest(Path(__file__).read_bytes()),
        "certifier_sha256": digest((ROOT / "scripts" / "certify_tajika_aspect.py").read_bytes()),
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
