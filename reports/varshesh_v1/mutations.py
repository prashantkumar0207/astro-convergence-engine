"""The named mutants of ADR-0156 s5.11 (M1 to M32) and s10 (M33), each an exact source substitution in
engine/varshaphal/varshesh.py.

Each mutant is run two ways, and is killed if either rejects it:
- the certifier's gate checks V1 to V6(f) (scripts/certify_varshesh.py `checks`), in this process, against a copy of the
  module with the substitution (the references, holdout bases and constructed cases built once, before any mutant);
- pytest on engine/tests/test_varshesh.py in a scratch git work tree (a detached checkout of the commit under audit), with
  the substituted file written in place and the original bytes restored and verified by hash afterwards.
The unmutated module must pass both first. A mutant that survives is recorded with its equivalence proof, or as a survivor.

    python -B reports/varshesh_v1/mutations.py <scratch work tree> <out.json>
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

import certify_varshesh as certifier  # noqa: E402

TREE = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
MODULE = "engine/varshaphal/varshesh.py"
TESTS = "engine/tests/test_varshesh.py"

_W_CHOOSE = "    strong = [planet for planet in planets if s[planet] > WEAK_LIMIT]\n    if not strong:\n"
_W_SET = "    if all(s[planet][0] <= WEAK_LIMIT for planet in planets):\n"
_H_ASPECT = "            if not (high > WEAK_LIMIT or strong_outside):\n"
_H_NONE = "            if not high > WEAK_LIMIT:\n                continue\n"
_OUTSIDE = "        strong_outside = any(s[planet][1] > WEAK_LIMIT for planet in planets if not flags[planet])\n"
_TIE_CHOOSE = "    if muntha_lord in tied:\n"
_TIE_SET = "            elif muntha_lord in top:\n"
_FLAG_SET = "in tajika_aspect.ASPECT_PLACES\n                                    for sign in chosen))\n"
_FLAG_TRACE = "        aspects[planet] = where in tajika_aspect.ASPECT_PLACES\n"
_WIDE_VALUE = ("            interval = tajika_aspect.value_interval(d - rho, d + rho)\n"
               "            wide_value[planet] = (interval.infimum, interval.supremum)\n")

MUTANTS = (
    # W
    ("M1", "the limit 4", [("WEAK_LIMIT = Fraction(5)", "WEAK_LIMIT = Fraction(4)")]),
    ("M2", "< for <= (a strength of exactly 5 is not weak)", [
        (_W_CHOOSE, _W_CHOOSE.replace("s[planet] > WEAK_LIMIT", "s[planet] >= WEAK_LIMIT")),
        (_W_SET, _W_SET.replace("<= WEAK_LIMIT", "< WEAK_LIMIT")),
        (_H_ASPECT, _H_ASPECT.replace("high > WEAK_LIMIT", "high >= WEAK_LIMIT")),
        (_H_NONE, _H_NONE.replace("high > WEAK_LIMIT", "high >= WEAK_LIMIT")),
        (_OUTSIDE, _OUTSIDE.replace("s[planet][1] > WEAK_LIMIT", "s[planet][1] >= WEAK_LIMIT"))]),
    ("M3", "W after step 1", [(
        _W_CHOOSE,
        "    _first = [planet for planet in aspecting if s[planet] == max(s[q] for q in aspecting)]\n"
        "    if len(_first) == 1:\n"
        "        return done(\"STRONGEST_ASPECTING\", _first[0])\n" + _W_CHOOSE)]),
    ("M4", "W dropped", [
        (_W_CHOOSE, "    strong = [planet for planet in planets if s[planet] > WEAK_LIMIT]\n    if False:\n"),
        (_W_SET, "    if False:\n"),
        (_H_ASPECT, "            if False:\n"),
        (_H_NONE, "            if False:\n                continue\n")]),
    # chain
    ("M5", "step 1 the weakest", [(
        "        top = max(s[planet] for planet in aspecting)\n", "        top = min(s[planet] for planet in aspecting)\n")]),
    ("M6", "a tie in step 1 broken by role order", [(
        "        if len(tied) == 1:\n            return done(\"STRONGEST_ASPECTING\", tied[0])\n",
        "        if len(tied) >= 1:\n            return done(\"STRONGEST_ASPECTING\", tied[0])\n")]),
    ("M7", "step 2 the smaller value", [(
        "        best = max(v[planet] for planet in tied)\n", "        best = min(v[planet] for planet in tied)\n")]),
    ("M8", "step 3 the first tied", [(
        "        return done(\"EQUAL_MUNTHA_LORD\", muntha_lord)\n", "        return done(\"EQUAL_MUNTHA_LORD\", greater[0])\n")]),
    ("M9", "step 4 over all candidates even when one aspects", [(
        "    if aspecting:\n        top = max(s[planet] for planet in aspecting)\n",
        "    if False:\n        top = max(s[planet] for planet in aspecting)\n")]),
    ("M10", "P4-T the Muntha lord unconditionally", [
        (_TIE_CHOOSE, "    if True:\n"), (_TIE_SET, "            elif True:\n")]),
    ("M11", "P4-T always no unique result", [
        (_TIE_CHOOSE, "    if False:\n"), (_TIE_SET, "            elif False:\n")]),
    # aspect
    ("M12", "place 2 an aspect place", [
        (_FLAG_SET, _FLAG_SET.replace("ASPECT_PLACES\n", "ASPECT_PLACES + (2,)\n")),
        (_FLAG_TRACE, _FLAG_TRACE.replace("ASPECT_PLACES\n", "ASPECT_PLACES + (2,)\n"))]),
    ("M13", "place 1 not an aspect place", [
        (_FLAG_SET, _FLAG_SET.replace("tajika_aspect.ASPECT_PLACES\n",
                                      "tuple(p for p in tajika_aspect.ASPECT_PLACES if p != 1)\n")),
        (_FLAG_TRACE, _FLAG_TRACE.replace("tajika_aspect.ASPECT_PLACES\n",
                                          "tuple(p for p in tajika_aspect.ASPECT_PLACES if p != 1)\n"))]),
    ("M14", "the place counted from the Varsha Lagna to the candidate", [
        ("tajika_aspect.place(30 * sign, 30 * lagna)", "tajika_aspect.place(30 * lagna, 30 * sign)"),
        ("tajika_aspect.place(30 * sign, 30 * lagna_sign)", "tajika_aspect.place(30 * lagna_sign, 30 * sign)")]),
    ("M15", "the N3 value from the Varsha Lagna to the candidate", [
        ("tajika_aspect.aspect_value(positions[planet], lagna).value", "tajika_aspect.aspect_value(lagna, positions[planet]).value"),
        ("        d = (lagna - positions[planet]) % 360\n", "        d = (positions[planet] - lagna) % 360\n")]),
    # candidates
    ("M16", "the natal sign taken as the Muntha sign", [
        ("found.add(candidates((muntha - years) % 12, lagna, muntha, day_night, sun, moon))",
         "found.add(candidates(muntha, lagna, muntha, day_night, sun, moon))"),
        ("roles = dict(candidates((muntha - annual.completed_years) % 12, lagna_sign,",
         "roles = dict(candidates(muntha, lagna_sign,")]),
    ("M17", "the triplicity's day and night exchanged", [(
        "tajika_dignity.triplicity_ruler(lagna, day_night)",
        "tajika_dignity.triplicity_ruler(lagna, \"night\" if day_night == \"day\" else \"day\")")]),
    ("M18", "the Sun's sign lord by night", [(
        "(\"day_night_lord\", lord[sun] if day_night == \"day\" else lord[moon])",
        "(\"day_night_lord\", lord[sun] if day_night == \"day\" else lord[sun])")]),
    ("M19", "the triplicity lord dropped (its role held by the natal-lagna lord)", [(
        "(\"triplicity_lord\", tajika_dignity.triplicity_ruler(lagna, day_night)),",
        "(\"triplicity_lord\", lord[natal]),")]),
    ("M20", "duplicate candidates not merged", [(
        "        if roles[role] not in order:\n            order.append(roles[role])\n",
        "        if True:\n            order.append(roles[role])\n")]),
    # uncertainty
    ("M21", "the strengths at the recorded birth only", [(
        "        wide_strength[planet] = (Fraction(p2.infimum), Fraction(p2.supremum))\n",
        "        wide_strength[planet] = (tajika_dignity.dignity(planet, positions[planet]).vimshopaka,) * 2\n")]),
    ("M22", "> for >= in the top-set test", [(
        "            if rest and not high > max(rest):\n", "            if rest and not high >= max(rest):\n")]),
    ("M23", "the H > 5 condition dropped", [
        (_H_ASPECT, "            if False:\n"), (_H_NONE, "            if False:\n                continue\n")]),
    ("M24", "ETA dropped from the recorded box", [
        ("near = tajika_dignity.interval_dignity(planet, positions[planet] - eta, positions[planet] + eta)",
         "near = tajika_dignity.interval_dignity(planet, positions[planet], positions[planet])"),
        ("close = tajika_aspect.value_interval(d - 2 * eta, d + 2 * eta)", "close = tajika_aspect.value_interval(d, d)")]),
    ("M25", "the ascendant's rate bound dropped", [(
        "    ascendant_radius = Fraction(record.RATE_BOUNDS[\"ascendant\"]) * delta + eta\n",
        "    ascendant_radius = eta\n")]),
    ("M26", "the candidate's rate bound dropped", [(
        "        rho = Fraction(record.RATE_BOUNDS[planet]) * delta + eta + ascendant_radius\n",
        "        rho = eta + ascendant_radius\n")]),
    ("M27", "the value intervals at the ends only", [(
        _WIDE_VALUE,
        "            _ends = [tajika_aspect.aspect_value(Fraction(0), (d + e) % 360).value for e in (-rho, rho)]\n"
        "            wide_value[planet] = (min(_ends), max(_ends))\n")]),
    ("M28", "the signs at the recorded birth only", [(
        "    wide = {name: set(base_states[name].possible) for name in record.OUTPUTS}\n",
        "    wide = {name: ({recorded[name]} if recorded.get(name) is not None else set(base_states[name].possible))\n"
        "            for name in record.OUTPUTS}\n")]),
    # record
    ("M29", "the superseded check dropped", [(
        "        if record.superseded(store, entities, annual.identity):\n", "        if False:\n")]),
    ("M30", "the P2 identity not linked", [(
        "dignity_component=dignity.identity,", "dignity_component=annual.identity,")]),
    ("M31", "the Muntha lord read as the Varsha Lagna's lord in W", [
        ("        return done(\"ALL_WEAK_MUNTHA_LORD\", muntha_lord)\n",
         "        return done(\"ALL_WEAK_MUNTHA_LORD\", roles[\"varsha_lagna_lord\"])\n"),
        ("        found.add(f\"ALL_WEAK_MUNTHA_LORD;{muntha_lord}\")\n",
         "        found.add(f\"ALL_WEAK_MUNTHA_LORD;{roles['varsha_lagna_lord']}\")\n")]),
    ("M32", "the trace omits the steps tried before the deciding step", [(
        "        return Choice(value, step, planet, distinct, aspecting, tuple(findings))\n",
        "        return Choice(value, step, planet, distinct, aspecting, tuple(findings[-1:]))\n")]),
    ("M33", "the pre-H1 joint role sets: a light with no possible sign empties every role (ADR-0156 s10, H1)", [(
        "        possible = _role_values(wide, years, k)\n        near = _role_values(narrow, years, k)\n",
        "        possible = {roles[k][1] for roles in wide_roles}\n        near = {roles[k][1] for roles in narrow_roles}\n")]),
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
        "schema": "varshesh_v1_mutations",
        "adr": "ADR-0156 s5.11",
        "module": MODULE,
        "module_sha256": digest(source.replace(b"\r\n", b"\n")),
        "runner_sha256": digest(Path(__file__).read_bytes()),
        "certifier_sha256": digest((ROOT / "scripts" / "certify_varshesh.py").read_bytes()),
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
