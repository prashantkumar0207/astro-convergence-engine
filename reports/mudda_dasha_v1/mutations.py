"""The named mutants of ADR-0158 s5.11 (MU1 to MU32), each an exact source substitution in engine/varshaphal/mudda_dasha.py.

Each mutant is run two ways, and is killed if either rejects it:
- the certifier's gate checks M1 to M9 (scripts/certify_mudda_dasha.py `checks`, cheapest first, stopping at the first that
  rejects), in this process, against a copy of the module with the substitution (the references, bases and fixtures built once,
  before any mutant);
- pytest on engine/tests/test_mudda_dasha.py in a scratch git work tree (a detached checkout of the commit under audit), with the
  substituted file written in place and the original bytes restored and verified by hash afterwards.
The unmutated module must pass both first, with every check run. A mutant that survives is recorded with its equivalence proof,
or as a survivor.

    python -B reports/mudda_dasha_v1/mutations.py <scratch work tree> <out.json>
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

import certify_mudda_dasha as certifier  # noqa: E402

TREE = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
MODULE = "engine/varshaphal/mudda_dasha.py"
TESTS = "engine/tests/test_mudda_dasha.py"

_NAKSHATRA_LORD = "    return ORDER[(_nakshatra(nakshatra) - 3) % 9]"
_YEAR_LORD = "    return ORDER[(_years(completed_years) + _nakshatra(nakshatra) - 3) % 9]"
_F_B = ("            f_b = _clip((Fraction(annual.natal_julian_day) - Fraction(entry)) / (Fraction(exit_) - "
        "Fraction(entry)))\n")
_CORNERS = ("        for t_in in (Fraction(entry) - tau, Fraction(entry) + tau):\n"
            "            for t_out in (Fraction(exit_) - tau, Fraction(exit_) + tau):\n")
_CELLS = ("    return ((n0, (u0, min(u1, crossing + TAU)), entry, crossing, why_in),\n"
          "            (n1, (max(u0, crossing - TAU), u1), crossing, exit_, why_out)), \"\"\n")
_CHOICE = "    return (events[0] if offset <= 180 else events[-1]).julian_day, \"\"\n"
_LEVEL = ("    if any(point.state == \"ENCLOSED\" and point.low <= julian_day <= point.high for point in points):\n"
          "        return \"BOUNDARY\", None\n")

MUTANTS = (
    # tables
    ("MU1", "a day changed (the Sun's 10)", [("DAYS = (18, 30,", "DAYS = (10, 30,")]),
    ("MU2", "a multiplier changed (the Moon's 9)", [("MULTIPLIERS = (4, 8,", "MULTIPLIERS = (4, 9,")]),
    ("MU3", "Rahu and Ketu exchanged in the order",
     [('"Mars", "Rahu", "Jupiter", "Saturn", "Mercury", "Ketu", "Venus")',
       '"Mars", "Ketu", "Jupiter", "Saturn", "Mercury", "Rahu", "Venus")')]),
    ("MU4", "SCALE 59", [("SCALE = 60\n", "SCALE = 59\n")]),
    # lords
    ("MU5", "the nakshatra lord from Ashvini", [(_NAKSHATRA_LORD, _NAKSHATRA_LORD.replace("- 3)", "- 1)"))]),
    ("MU6", "Misra's n dropped", [(_YEAR_LORD, _YEAR_LORD.replace("(_years(", "(0 * _years("))]),
    ("MU7", "Misra plus one", [(_YEAR_LORD, _YEAR_LORD.replace("- 3)", "- 2)"))]),
    ("MU8", "the stepping reversed", [(_YEAR_LORD, _YEAR_LORD.replace("(_years(", "(-_years("))]),
    # hierarchy
    ("MU9", "the fragments exchanged", certifier._SWAP_FRAGMENTS[:2]),
    ("MU10", "the elapsed fragment (1 - f) L0", [("    subdivide(a, b, 0, l0, first)\n", "    subdivide(a, b, l0, -l0, first)\n")]),
    ("MU11", "subperiods from the Sun", certifier._FROM_SUN),
    ("MU12", "C1 replaced by the cut of the whole period", [certifier._CUT]),
    ("MU13", "a zero-length period dropped", [certifier._DROP_EMPTY]),
    # seed
    ("MU14", "f from the arc", [(_F_B, "            f_b = _clip(seed_b.seed_elapsed_fraction)\n")]),
    ("MU15", "f not clipped", [(_F_B, _F_B.replace("_clip((", "((")),
                               ("    return _clip(min(values)), _clip(max(values))\n", "    return min(values), max(values)\n")]),
    ("MU16", "t_in and t_out exchanged",
     [(_F_B, "            f_b = _clip((Fraction(annual.natal_julian_day) - Fraction(exit_)) / (Fraction(entry) - "
             "Fraction(exit_)))\n"),
      ("                values.append((Fraction(t) - t_in) / (t_out - t_in))\n",
       "                values.append((Fraction(t) - t_out) / (t_in - t_out))\n")]),
    ("MU17", "the classifier read at the window's start",
     [("    parent_b, seed_b = _classify(annual.natal_julian_day, latitude, longitude)\n",
       "    parent_b, seed_b = _classify(annual.natal_interval[0], latitude, longitude)\n")]),
    ("MU18", "the entry window searched forward only",
     [("float(NAK_SPAN * (nakshatra - 1)), around - BACK_DAYS, around + AHEAD_DAYS)",
       "float(NAK_SPAN * (nakshatra - 1)), around, around + AHEAD_DAYS)")]),
    # enclosures
    ("MU19", "TAU dropped from f's corners",
     [(_CORNERS, "        for t_in in (Fraction(entry), Fraction(entry)):\n"
                 "            for t_out in (Fraction(exit_), Fraction(exit_)):\n")]),
    ("MU20", "S0 at the recorded birth only",
     [("    s_lo = _sun(parent_lo)\n    s_hi = s_lo + (_sun(parent_hi) - s_lo) % YEAR\n",
       "    s_lo = _sun(parent_b)\n    s_hi = s_lo\n")]),
    ("MU21", "D at the nominal f only",
     [("            d_lo, d_hi = sorted((a + b * f_lo, a + b * f_hi))\n",
       "            d_lo = d_hi = a + b * (f_lo + f_hi) / 2\n")]),
    ("MU22", "TAU dropped from the instant",
     [("low = None if found is None else math.nextafter(found - TAU, -math.inf)", "low = found"),
      ("high = None if found is None else math.nextafter(found + TAU, math.inf)", "high = found")]),
    ("MU23", "the second cell dropped", [certifier._ONE_CELL]),
    ("MU24", "the cells not overlapped",
     [(_CELLS, _CELLS.replace("crossing + TAU", "crossing").replace("crossing - TAU", "crossing"))]),
    # solver
    ("MU25", "the first event always", [(_CHOICE, "    return events[0].julian_day, \"\"\n")]),
    ("MU26", "the last event always", [(_CHOICE, "    return events[-1].julian_day, \"\"\n")]),
    ("MU27", "D = 360 re-solved by the kernel",
     [("                elif d == YEAR:\n                    nominal = annual.next_return_julian_day\n", "")]),
    ("MU28", "the window's start at return_julian_day",
     [("    window = (annual.return_interval[0], annual.next_return_interval[1])\n",
       "    window = (annual.return_julian_day, annual.next_return_interval[1])\n")]),
    # record
    ("MU29", "the superseded check dropped",
     [("        if record.superseded(store, entities, annual.identity):\n", "        if False:\n")]),
    ("MU30", "[start, end] for locate", [("        if span.start <= x < span.end:\n", "        if span.start <= x <= span.end:\n")]),
    ("MU31", "a boundary enclosure treated as assigned",
     [(_LEVEL, ""), ("and points[k].high < julian_day < points[k + 1].low]", "and points[k].low <= julian_day < points[k + 1].low]")]),
    ("MU32", "the base's identity not named", [("base=annual.identity, capability=", "base=bound.identity, capability=")]),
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
        "schema": "mudda_dasha_v1_mutations",
        "adr": "ADR-0158 s5.11",
        "module": MODULE,
        "module_sha256": digest(source.replace(b"\r\n", b"\n")),
        "runner_sha256": digest(Path(__file__).read_bytes()),
        "certifier_sha256": digest((ROOT / "scripts" / "certify_mudda_dasha.py").read_bytes()),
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
