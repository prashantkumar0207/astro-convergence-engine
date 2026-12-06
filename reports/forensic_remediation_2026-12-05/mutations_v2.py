"""Named mutations for criteria v2.0.0 and v2.1.0 (ADR-0152 bundle; v2.1.0 adds M-T5 and M-D4-7 for CEO HOLD H1/H2). Each mutation edits one file in a scratch COPY of the
remediation tree (a git work tree: the coverage-graph tests list tracked files), runs the named frozen test file(s),
and restores the original bytes (verified by hash). The unmutated tree must pass every named test first.
Usage: python -B mutations_v2.py <tree> <out.json> [prefix]"""
import hashlib, json, subprocess, sys
from pathlib import Path
WT = Path(sys.argv[1]).resolve(); OUT = Path(sys.argv[2]).resolve(); SEL = sys.argv[3] if len(sys.argv) > 3 else ""
T0 = "engine/tests/test_time_carry.py"; KP = "engine/tests/test_kp_full_profile_guard.py"
KPS = "engine/tests/test_kp_significators.py"; P = "engine/tests/test_kp_chain_sign_boundary.py"
E = "engine/tests/test_transit_entered_division.py"; D4 = "engine/tests/test_trikalam_local_day.py"
D4b = "engine/tests/test_trikalam.py"; H = "engine/tests/test_h2_pre_selection_exposure.py"
R = "engine/tests/test_transit_scope_dispositions.py"; X = "engine/tests/test_transit_exact_roots.py"
SR = "engine/tests/test_solar_return.py"
XS = "engine/tests/test_transit_stationary_sample_roots.py"; MB = "engine/tests/test_trikalam_midnight_boundary.py"
S5 = "engine/tests/test_stage_b_coverage_gates.py::test_s5_still_rejects_a_capability_mixing_an_inherited_and_an_untracked_member"
TS = "engine/services/time_service.py"; CR = "engine/transits/crossing.py"
M = [
 # D1
 ("M-T0-1 drop the carry", TS, "    if microsecond < 1_000_000:\n", "    if True:\n        microsecond = min(microsecond, 999_999)\n", [T0]),
 ("M-T0-2 carry in wall-clock time", TS,
  "    return (whole.astimezone(timezone.utc) + timedelta(seconds=1)).astimezone(zone)\n",
  "    return whole + timedelta(seconds=1)\n", [T0]),
 ("M-T0-3 ignore fold when resolving", TS, "        tzinfo=zone,\n        fold=data.fold,\n    )\n    return (",
  "        tzinfo=zone,\n        fold=0,\n    )\n    return (", [T0]),
 ("M-T0-4 truncate instead of round", TS, "    microsecond = int(round((data.second % 1) * 1_000_000))\n",
  "    microsecond = int((data.second % 1) * 1_000_000)\n", [T0]),
 # F11
 ("M-K1 drop house-system comparison", "engine/kp/chart.py", "if actual[name] != expected[name]]",
  "if name != 'house_system' and actual[name] != expected[name]]", [KP]),
 ("M-K2 drop ephemeris-mode comparison", "engine/kp/chart.py", "if actual[name] != expected[name]]",
  "if name != 'ephemeris_mode' and actual[name] != expected[name]]", [KP]),
 ("M-K3 condition guard name-only", "engine/kp_interpretation/conditions.py", "        require_kp_profile(chart.provenance)\n",
  "        if chart.provenance is None or chart.provenance.profile_name != 'kp_krishnamurti':\n            raise KpProfileError('name')\n", [KP]),
 ("M-K4 judgment guard removed", "engine/kp/significators.py",
  "    if chart.provenance != KP_SYNTHETIC_FIXTURE_PROVENANCE:\n        require_kp_profile(chart.provenance)\n", "", [KP]),
 ("M-K5 judgment guard accepts None", "engine/kp/significators.py",
  "    if chart.provenance != KP_SYNTHETIC_FIXTURE_PROVENANCE:\n",
  "    if chart.provenance is not None and chart.provenance != KP_SYNTHETIC_FIXTURE_PROVENANCE:\n", [KP]),
 # D2
 ("M-P1 omit sign distance from the minimum", "engine/kp/chain.py",
  "        nearest_any_boundary_arcsec=min(legacy_arcsec, sign_arcsec),\n", "        nearest_any_boundary_arcsec=legacy_arcsec,\n", [P]),
 ("M-P2 measure only the lower sign edge", "engine/kp/chain.py",
  "    sign_arcsec = float(min(sign_offset, 30 - sign_offset) * 3600)\n", "    sign_arcsec = float(sign_offset * 3600)\n", [P]),
 # D3
 ("M-E1 ignore direction", "engine/transits/events.py", "    if direction == -1:\n        return (declared - 2) % count + 1\n",
  "    if direction == -1:\n        return declared\n", [E]),
 ("M-E2 no wrap", "engine/transits/events.py", "        return (declared - 2) % count + 1\n", "        return declared - 1\n", [E]),
 ("M-E3 tangent given a division", "engine/transits/events.py",
  "    if direction == 1:\n        return declared\n", "    if direction in (0, 1):\n        return declared\n", [E]),
 # D4
 ("M-D4-1 UT-midnight pairing", "engine/astrology/trikalam.py",
  "    start = _local_midnight_jd(local_day, zone)\n", "    start = int(julian_day_ut - 0.5) + 0.5\n", [D4, D4b]),
 ("M-D4-2 sunset searched from the local midnight", "engine/astrology/trikalam.py",
  "    set_ = sunset(rise.julian_day_ut, latitude,", "    set_ = sunset(start - 1.0, latitude,", [D4, D4b]),
 ("M-D4-3 no weekday rollback", "engine/astrology/trikalam.py",
  "    return (weekday - 1) % 7 if julian_day_ut < rise else weekday\n", "    return weekday\n", [D4, D4b]),
 ("M-D4-4 no positivity check (both enforcement sites removed)", "engine/astrology/trikalam.py",
  [("    if not daylight > 0.0:\n        return indeterminate\n", ""),
   ("    if not (rise <= start < end <= set_ + _ROUNDING_ULPS * math.ulp(set_)):\n",
    "    if not (end <= set_ + _ROUNDING_ULPS * math.ulp(set_)):\n")], None, [D4, D4b]),
 ("M-D4-4a positivity check alone removed (equivalent: start < end enforces it)", "engine/astrology/trikalam.py",
  "    if not daylight > 0.0:\n        return indeterminate\n", "", [D4, D4b]),
 ("M-D4-6 no containment check", "engine/astrology/trikalam.py",
  "    if not (rise <= start < end <= set_ + _ROUNDING_ULPS * math.ulp(set_)):\n        return indeterminate\n", "", [D4, D4b]),
 ("M-D4-5 no rounding cap (strict containment)", "engine/astrology/trikalam.py",
  "set_ + _ROUNDING_ULPS * math.ulp(set_)):", "set_):", [D4, D4b]),
 # D5
 ("M-H1 no eligibility check", "engine/evidence/ledger.py", "            self._refuse_exposed(members, last_access)\n", "", [H]),
 ("M-H2 count refused reads", "engine/evidence/ledger.py", '"SELECT access_number, purpose, served FROM access_log WHERE granted = 1 AND access_number <= ? "',
  '"SELECT access_number, purpose, served FROM access_log WHERE granted IN (0, 1) AND access_number <= ? "', [H]),
 ("M-H3 per-revision exposure", "engine/evidence/ledger.py",
  "    wanted = set(members)\n", "    wanted = set(members) if False else set()\n", [H]),
 ("M-H4 no disqualification", "engine/evidence/ledger.py",
  "        exposed = _holdout_exposures(self._db, holdout)\n        if exposed:\n", "        exposed = []\n        if exposed:\n", [H]),
 # D6
 ("M-R1 neutrality broken", "engine/transits/events.py",
  '        body, natal_longitude, jd_start, jd_end, profile, kind="return",\n    )\n',
  '        body, natal_longitude, jd_start, jd_end, profile, kind="return",\n    )[:1]\n', [R]),
 ("M-R2 unstable tie order", "engine/transits/events.py",
  "    events.sort(key=lambda pair: pair[1].julian_day)\n", "    events.sort(key=lambda pair: (pair[1].julian_day, pair[0]))\n", [R]),
 ("M-R3 name-only view guard", "engine/transits/view.py",
  "    differing = [name for name in expected if actual[name] != expected[name]]\n",
  "    differing = [name for name in ('profile_name',) if actual[name] != expected[name]]\n", [R]),
 ("M-R4 separation not folded", "engine/transits/view.py",
  "    return abs(((a - b + 180.0) % 360.0) - 180.0)\n", "    return abs(a - b)\n", [R]),
 # D7
 ("M-T1 drop exact sample roots", CR, "                    exact_roots.add(instant)\n", "                    pass\n", [X, SR]),
 ("M-T2 exact root at a station reported as crossing", CR,
  "        if speed_event == 0.0:\n            stations.append((event_jd, lon_event))  # a stationary exact contact is the tangent rule's\n"
  "            continue\n", "", [X]),
 ("M-T3 shared-sample root reported from both pieces", CR, [("    exact_roots = set()\n", "    exact_roots = []\n"),
  ("exact_roots.add(instant)", "exact_roots.append(instant)"), ("sorted(exact_roots)", "exact_roots")], None, [X]),
 ("M-T4 inverted exact-root direction", CR, "            direction=1 if speed_event > 0 else -1,\n            residual_arcsec=abs(diff(lon_event)) * 3600.0,",
  "            direction=-1 if speed_event > 0 else 1,\n            residual_arcsec=abs(diff(lon_event)) * 3600.0,", [X, SR]),
 # v2.1.0 H1 (D7): a zero-speed exact sample root no bisected station covers is dropped (the 0ccefda behaviour)
 ("M-T5 zero-speed exact roots dropped", CR,
  "            stations.append((event_jd, lon_event))  # a stationary exact contact is the tangent rule's\n", "", [XS]),
 # v2.1.0 H2 (D4): the JD is rounded to the nearest millisecond before its civil date is taken (the 0ccefda behaviour)
 ("M-D4-7 millisecond rounding before dating", "engine/astrology/trikalam.py",
  "    seconds = (Fraction(julian_day_ut) - Fraction(_UNIX_EPOCH_JD)) * 86_400\n    whole = math.floor(seconds)\n"
  "    microseconds = math.floor((seconds - whole) * 1_000_000)\n"
  "    return datetime(1970, 1, 1, tzinfo=_utc_zone.utc) + timedelta(seconds=whole, microseconds=microseconds)\n",
  "    milliseconds = round((julian_day_ut - _UNIX_EPOCH_JD) * 86_400_000)\n"
  "    return datetime(1970, 1, 1, tzinfo=_utc_zone.utc) + timedelta(milliseconds=milliseconds)\n", [MB]),
 # D6 gate correction (S5 accepts a capability only when EVERY member is inherited; ADR-0099 s5)
 ("M-S5 any inherited member covers the capability", "scripts/check_scope_coverage.py",
  "            inherited = all(isinstance(member, dict)", "            inherited = any(isinstance(member, dict)", [S5]),
]
# Baseline: every named test must pass on the unmutated tree, so that no kill comes from an already-failing test.
_named = sorted({test for *_, tests in M for test in tests})
_base = subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", *_named], cwd=WT,
                       capture_output=True, text=True)
BASELINE = {"passed": _base.returncode == 0, "summary": _base.stdout.strip().splitlines()[-1] if _base.stdout.strip() else ""}
print("baseline", BASELINE, flush=True)
assert BASELINE["passed"], "the unmutated tree fails a named test; no mutation result would be meaningful"
#: Provably equivalent mutant, recorded rather than counted as a kill: when daylight <= 0, end = start + daylight/8
#: <= start, so the retained `start < end` containment check already returns INDETERMINATE with the same result.
EQUIVALENT = ("M-D4-4a",)
EQUIVALENT_PROOF = ("daylight <= 0 implies end = start + PERIOD_FRACTION * daylight <= start, so the retained "
                    "containment check `rise <= start < end <= ...` refuses the same inputs with the same result")
results = []
for name, rel, old, new, tests in M:
    if SEL and not name.startswith(SEL):
        continue
    path = WT / rel; original = path.read_bytes(); digest = hashlib.sha256(original).hexdigest()
    text = original.decode("utf-8")
    if isinstance(old, list):
        mutated = text
        for before, after in old:
            assert mutated.count(before) == 1, (name, before)
            mutated = mutated.replace(before, after)
        old, new = text, mutated
    if text.count(old) != 1:
        results.append({"mutation": name, "file": rel, "killed": None, "summary": f"pattern count {text.count(old)}"})
        print(results[-1]); continue
    mutated = text.replace(old, new)
    try:
        path.write_bytes(mutated.encode("utf-8"))
        run = subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", *tests], cwd=WT,
                             capture_output=True, text=True)
        tail = run.stdout.strip().splitlines()[-1] if run.stdout.strip() else run.stderr[-200:]
        results.append({"mutation": name, "file": rel, "tests": tests, "killed": run.returncode != 0, "summary": tail})
    finally:
        path.write_bytes(original)
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
    print(results[-1], flush=True)
required = [r for r in results if not r["mutation"].startswith(EQUIVALENT)]
equivalent = [r for r in results if r["mutation"].startswith(EQUIVALENT)]
OUT.write_text(json.dumps({"baseline": BASELINE, "all_required_killed": all(r["killed"] for r in required), "required": len(required),
                           "equivalent_mutants": [{"mutation": r["mutation"], "survived": not r["killed"],
                                                   "proof": EQUIVALENT_PROOF} for r in equivalent],
                           "count": len(results), "results": results}, indent=1) + "\n", encoding="utf-8", newline="\n")
print("all_required_killed", all(r["killed"] for r in required), len(required), "equivalent", len(equivalent))
