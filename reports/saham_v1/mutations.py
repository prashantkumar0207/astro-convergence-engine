"""The named mutants of ADR-0159 s9.10 (MU1 to MU36), each an exact source substitution in engine/varshaphal/saham.py.

Each mutant is run two ways, and is killed if either rejects it:
- the certifier's gate checks S1 to S8 (scripts/certify_saham.py `checks`, cheapest first, stopping at the first that rejects), in
  this process, against a copy of the module with the substitution (the references, boxes, bases and fixtures built once, before
  any mutant);
- pytest on engine/tests/test_saham.py in a scratch git work tree (a detached checkout of the commit under audit), with the
  substituted file written in place and the original bytes restored and verified by hash afterwards.
The unmutated module must pass both first, with every check run. A mutant that survives is recorded with its equivalence proof,
or as a survivor.

    python -B reports/saham_v1/mutations.py <scratch work tree> <out.json>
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

import certify_saham as certifier  # noqa: E402

TREE = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
MODULE = "engine/varshaphal/saham.py"
TESTS = "engine/tests/test_saham.py"

_EXCEPTIONS = 'EXCEPTIONS = {8: ("Mars", ("Jupiter", "Mars", "Lagna")), 19: ("Moon", ("Sun", "Moon", "Lagna"))}'
_ENDPOINTS = certifier._ENDPOINTS
_AVOIDS = "        elif _avoids(ec, ea) and _avoids(ec, eb) and _avoids(ea, eb):\n"
_RADII = certifier._RADII


def row(number, day, night):
    def terms(t):
        return "(" + ", ".join(f'"{x}"' for x in t) + ")"
    return f"    {number}: ({terms(day)}, {terms(night)}),\n"


MUTANTS = (
    # table
    ("MU1", "1's terms exchanged", [(row(1, ("Moon", "Sun", "Lagna"), ("Sun", "Moon", "Lagna")),
                                     row(1, ("Sun", "Moon", "Lagna"), ("Moon", "Sun", "Lagna")))]),
    ("MU2", "9 reversed at night", [(row(9, ("Jupiter", "Saturn", "Lagna"), ("Jupiter", "Saturn", "Lagna")),
                                     row(9, ("Jupiter", "Saturn", "Lagna"), ("Saturn", "Jupiter", "Lagna")))]),
    ("MU3", "44 as V44-S", [(row(44, ("Sun", "Jupiter", "Lagna"), ("Jupiter", "Sun", "Lagna")),
                             row(44, ("Saturn", "Jupiter", "Lagna"), ("Jupiter", "Saturn", "Lagna")))]),
    ("MU4", "24's night as W1's English", [(row(24, ("Moon", "Mercury", "Lagna"), ("Mercury", "Moon", "Lagna")),
                                            row(24, ("Moon", "Mercury", "Lagna"), ("Moon", "Mercury", "Lagna")))]),
    ("MU5", "8's exception dropped", [(_EXCEPTIONS, 'EXCEPTIONS = {19: ("Moon", ("Sun", "Moon", "Lagna"))}')]),
    ("MU6", "19's exception dropped", [(_EXCEPTIONS, 'EXCEPTIONS = {8: ("Mars", ("Jupiter", "Mars", "Lagna"))}')]),
    ("MU7", "8 as TM27", [(_EXCEPTIONS, _EXCEPTIONS.replace('("Jupiter", "Mars", "Lagna")', '("Mars", "Jupiter", "Lagna")'))]),
    ("MU8", "10's night addend the Sun", [(row(10, ("Jupiter", "Moon", "Sun"), ("Jupiter", "Sun", "Moon")),
                                           row(10, ("Jupiter", "Moon", "Sun"), ("Jupiter", "Sun", "Sun")))]),
    ("MU9", "31's night subtrahend the Sun",
     [(row(31, ("Saturn", "Sun", "LordOfSunSign"), ("Saturn", "Moon", "LordOfMoonSign")),
       row(31, ("Saturn", "Sun", "LordOfSunSign"), ("Saturn", "Sun", "LordOfMoonSign")))]),
    ("MU10", "46's night point Aries 10", [(row(46, ("Aries10", "Sun", "Lagna"), ("Taurus3", "Moon", "Lagna")),
                                            row(46, ("Aries10", "Sun", "Lagna"), ("Aries10", "Moon", "Lagna")))]),
    ("MU11", "47's point Cancer 0", [('"Cancer15": Fraction(105)}', '"Cancer15": Fraction(90)}')]),
    ("MU12", "45's addend the Lagna", [(row(45, ("Saham1", "Mercury", "Mercury"), ("Mercury", "Saham1", "Mercury")),
                                        row(45, ("Saham1", "Mercury", "Lagna"), ("Mercury", "Saham1", "Lagna")))]),
    # rule
    ("MU13", "H2", [(certifier._ADD_ONE, "        values = {raw}\n")]),
    ("MU14", "one sign always", [(certifier._ADD_ONE, "        values = {(raw + SIGN) % TURN}\n")]),
    ("MU15", "the arc reversed (from A to B)",
     [(certifier._ADD_ONE, certifier._ADD_ONE.replace("(c - b) % TURN > (a - b) % TURN", "(c - a) % TURN > (b - a) % TURN"))]),
    ("MU16", "the arc open at A", [(_ENDPOINTS, "    elif c == a:\n        values = {(raw + SIGN) % TURN}\n    elif c == b:\n"
                                                "        values = {raw}\n")]),
    ("MU17", "the arc open at B", [(_ENDPOINTS, "    elif c == b:\n        values = {(raw + SIGN) % TURN}\n    elif c == a:\n"
                                                "        values = {raw}\n")]),
    ("MU18", "the Lagna as the test's addend", [certifier._LAGNA_TEST]),
    ("MU19", "the degenerate arc as one value", [(certifier._DEGENERATE, "        values = {raw}\n")]),
    ("MU20", "structural identity ignored", [("    structural = terms[2] in terms[:2]\n    values, flags = set(), set()\n",
                                              "    structural = False\n    values, flags = set(), set()\n")]),
    ("MU21", "ENDPOINT dropped", [('        flags.append("ENDPOINT")\n', "        pass\n")]),
    ("MU22", "a nested saham without its own add-one",
     [("            options.append(inner.values)\n",
       "            _t = _resolve(NESTED[term], day_night, signs.get(\"Lagna\"), signs.get(\"Sun\"), signs.get(\"Moon\"))\n"
       "            options.append(((positions[_t[0]] - positions[_t[1]] + positions[_t[2]]) % TURN,))\n")]),
    ("MU23", "360 not reduced", [("    raw = (a - b + c) % TURN\n    flags = []\n",
                                  "    raw = (a - b + c) % TURN or (a - b + c)\n    flags = []\n")]),
    ("MU24", "the day formula by night", [certifier._NIGHT]),
    # enclosure
    ("MU25", "ETA dropped from a radius", [(_RADII, _RADII.replace(" + eta", ""))]),
    ("MU26", "the Lagna's radius at the Sun's rate", [(_RADII, _RADII.replace('RATE_BOUNDS["ascendant"]', 'RATE_BOUNDS["Sun"]'))]),
    ("MU27", "touching counted as avoiding", [("    return w < d < TURN - w\n", "    return w <= d <= TURN - w\n")]),
    ("MU28", "C = B not tested", [(_AVOIDS, "        elif _avoids(ec, ea) and _avoids(ea, eb):\n")]),
    ("MU29", "A = B not tested", [(_AVOIDS, "        elif _avoids(ec, ea) and _avoids(ec, eb):\n")]),
    ("MU30", "a nested saham's hull without its second branch",
     [("                arcs = [(item[3], item[4]) for item in found if item[0] == night or free]\n",
       "                arcs = [(item[3], item[4]) for item in found if item[0] == night or free][:1]\n")]),
    ("MU31", "delta from one side only (the later)",
     [("    delta = max(t_star - low, high - t_star, Fraction(0))\n", "    delta = max(high - t_star, Fraction(0))\n")]),
    ("MU32", "day or night from the recorded birth only",
     [('    categories = {"day_night": set(states["day_night"].possible),',
       '    categories = {"day_night": {recorded["day_night"]} - {None},')]),
    # record
    ("MU33", "the superseded check dropped", [("        if record.superseded(store, entities, annual.identity):\n",
                                               "        if False:\n")]),
    ("MU34", "the base's identity not named", [("base=annual.identity, capability=", "base=_binding.identity, capability=")]),
    ("MU35", "saham 50 computed, not refused", certifier._SAHAM_50),
    ("MU36", "the lagna lord from the Moon's sign", [('    named = {"LagnaLord": lambda: LORDS[lagna_sign],',
                                                      '    named = {"LagnaLord": lambda: LORDS[moon_sign],')]),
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
        print("baseline", baseline_passed, baseline_pytest[1], {k: v[:2] for k, v in baseline_checks.items() if v}, flush=True)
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
                found = certifier.checks(mutant, ctx, first_only=True)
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
        "schema": "saham_v1_mutations",
        "adr": "ADR-0159 s9.10",
        "module": MODULE,
        "module_sha256": digest(source.replace(b"\r\n", b"\n")),
        "runner_sha256": digest(Path(__file__).read_bytes()),
        "certifier_sha256": digest((ROOT / "scripts" / "certify_saham.py").read_bytes()),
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
