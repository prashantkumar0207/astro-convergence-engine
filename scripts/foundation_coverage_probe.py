"""
FOUNDATION provider-readiness probe: strict Swiss Ephemeris coverage (ADR-0163).

Measurement only. This script changes no engine file, certifies nothing
and is not a gate. It reproduces the readiness finding recorded in
ADR-0163 s3, so that an auditor can rerun it:

  1. the coverage each bundled file declares in its own header;
  2. the first and last instants (UT) at which the Sun and the Moon are
     computable in strict mode (`calc_ut_checked(..., strict=True)`),
     each probe in a fresh interpreter;
  3. the same edges after a failed out-of-range call, which shows that
     the upper edge depends on call history;
  4. Delta-T at the file edges, which converts the TT edges to UT.

Every probe that needs a clean Swiss Ephemeris state runs in its own
child process, because the library keeps internal file state between
calls. The output prints no machine path.

Usage (from the repository root):
    python scripts/foundation_coverage_probe.py
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

_CHILD = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
import swisseph as swe
from engine.astronomy.ephemeris import calc_ut_checked
FLAGS = swe.FLG_SWIEPH | swe.FLG_SPEED
BODIES = {"sun": swe.SUN, "moon": swe.MOON}
out = []
for item in json.loads(sys.argv[2]):
    body, jd = item
    try:
        calc_ut_checked(jd, BODIES[body], FLAGS, strict=True)
        out.append("OK")
    except Exception as exc:
        out.append(type(exc).__name__)
print(json.dumps(out))
"""


def _run(calls: list[tuple[str, float]]) -> list[str]:
    """Run `calls` in order in one fresh interpreter; return each outcome."""

    result = subprocess.run(
        [sys.executable, "-I", "-c", _CHILD, str(ROOT), json.dumps(calls)],
        capture_output=True, text=True, check=True,
    )
    return json.loads(result.stdout)


def _ok(body: str, jd: float, prior: tuple[str, float] | None = None) -> bool:
    calls = ([prior] if prior else []) + [(body, jd)]
    return _run(calls)[-1] == "OK"


def _edge(body: str, good: float, bad: float, prior=None, steps: int = 30) -> tuple[float, float]:
    """Bisect between a computable and a non-computable instant."""

    if not _ok(body, good, prior) or _ok(body, bad, prior):
        raise SystemExit(f"bracket invalid for {body}: {good} / {bad}")
    for _ in range(steps):
        mid = (good + bad) / 2.0
        if _ok(body, mid, prior):
            good = mid
        else:
            bad = mid
    return good, bad


def main() -> int:
    sys.path.insert(0, str(ROOT))
    import swisseph as swe
    from engine.astronomy.ephemeris import calc_ut_checked, initialize_ephemeris

    initialize_ephemeris()
    flags = swe.FLG_SWIEPH | swe.FLG_SPEED
    calc_ut_checked(2451545.0, swe.SUN, flags, strict=True)
    calc_ut_checked(2451545.0, swe.MOON, flags, strict=True)

    print("FOUNDATION coverage probe (ADR-0163); measurement only")
    print(f"pyswisseph {swe.version}")
    print("1. File-declared coverage (TT Julian Day):")
    for index in (0, 1):
        path, start, end, denum = swe.get_current_file_data(index)
        name = Path(path.replace("\\", "/")).name
        print(f"   {name}: start {start!r} end {end!r} DE{denum}")

    print("2. Delta-T at the 600-year block edges:")
    for tt in (2378496.5, 2597641.5):
        dt = swe.deltat(tt)
        print(f"   TT {tt}: Delta-T {dt * 86400:.3f} s; UT {tt - dt!r}")

    print("3. Strict edges (UT), fresh interpreter per probe (bisection, 30 steps):")
    lower, upper = {}, {}
    for body in ("sun", "moon"):
        lo_good, lo_bad = _edge(body, 2378497.0, 2378496.0)
        hi_good, hi_bad = _edge(body, 2597650.0, 2597652.0)
        lower[body], upper[body] = lo_good, hi_good
        print(f"   {body}: first OK {lo_good:.9f}; last OK {hi_good:.9f}")

    print("4. Upper edge after one failed call at UT 2597700.5 (same interpreter):")
    prior_fail = ("moon", 2597700.5)
    for body in ("sun", "moon"):
        good, bad = _edge(body, 2597640.5, 2597651.0, prior=(body, 2597700.5))
        print(f"   {body}: last OK {good:.9f}")
    sample = [2597645.5, 2597650.5, 2597641.0, 2597645.5]
    outcomes = _run([prior_fail] + [("moon", x) for x in sample])[1:]
    print(f"   moon after the failure, in this order: {list(zip(sample, outcomes))}")
    outcomes = _run([prior_fail, ("moon", 2597640.5)] + [("moon", x) for x in sample])[2:]
    print(f"   moon after the failure and one call at 2597640.5: {list(zip(sample, outcomes))}")

    print("5. Lower edge after one failed call at UT 2378400.5:")
    for body in ("sun", "moon"):
        good, bad = _edge(body, 2378497.0, 2378496.0, prior=(body, 2378400.5))
        print(f"   {body}: first OK {good:.9f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
