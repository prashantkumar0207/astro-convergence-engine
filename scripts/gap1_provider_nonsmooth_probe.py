"""GAP-1 design evidence (ADR-0164 s11): the pinned provider's evaluated Sun and Moon are not smooth.

Read-only probe for correction C2 of the GAP-1 design. It changes nothing in the engine. It shows, on the
certified strict path (`sidereal_planet_position`, Lahiri):

1. staircase reversals: the sidereal Moon decreases between two adjacent floats and stays below the
   pre-step value for several later floats. A PANCHANGA_V1 boundary inside such a step makes the
   classifier change three times;
2. local statistics in three 4-day windows at h = 1e-5 day (shorter than the Moon's light time): the
   steps of (apparent - geometric) longitude for the Moon and the Sun. Raw `swe.calc_ut` is used for
   speed, after checking it is bit-identical to the certified path on every 100th sample;
3. a light-time plateau: the apparent Moon jumps between two adjacent floats, holds for exactly the
   Moon's light time, and jumps back. TRUEPOS (no light time) and Moshier have no such step;
4. history dependence: after any Moshier call, the FIRST strict Sun or Moon call returns a different
   value with a SWIEPH return flag, so strict mode cannot see it; the next call is clean, and any
   intervening SWIEPH call clears it. Sections 3 and 4 make Moshier calls, so they run last.

These are local windows, not a domain sweep. The output is deterministic for the pinned provider.
Exit 0 if every check runs; the numbers are evidence for the design, not a gate.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import swisseph as swe  # noqa: E402

from engine.astronomy.ephemeris import initialize_ephemeris  # noqa: E402
from engine.astronomy.sidereal_planets import sidereal_planet_position  # noqa: E402

LAHIRI = swe.SIDM_LAHIRI
F_SID = swe.FLG_SWIEPH | swe.FLG_SPEED | swe.FLG_SIDEREAL
F_APP = swe.FLG_SWIEPH
F_GEO = swe.FLG_SWIEPH | swe.FLG_TRUEPOS
J2000 = 2451545.0


def moon(t: float) -> float:
    return sidereal_planet_position(t, swe.MOON, LAHIRI, strict=True).longitude


def light_time_term(body: int, t: float) -> float:
    a = swe.calc_ut(t, body, F_APP)[0][0]
    g = swe.calc_ut(t, body, F_GEO)[0][0]
    return (a - g + 180.0) % 360.0 - 180.0


def bisect_floats(pred, a: float, b: float) -> tuple[float, float]:
    """Adjacent floats (a, b) with pred(a) false and pred(b) true; pred(a0) false, pred(b0) true."""
    while math.nextafter(a, math.inf) < b:
        m = (a + b) / 2
        if m <= a or m >= b:
            break
        if pred(m):
            b = m
        else:
            a = m
    return a, b


def plateau() -> None:
    lo, hi = J2000 + 2.50590, J2000 + 2.50602
    rate = (moon(hi) - moon(lo)) / (hi - lo)
    dev = lambda t: moon(t) - (moon(lo) + rate * (t - lo))  # noqa: E731
    on = lambda t: abs(dev(t)) > 1e-6  # noqa: E731
    mid = J2000 + 2.50596
    r0, r1 = bisect_floats(on, lo, mid)
    f0, f1 = bisect_floats(lambda t: not on(t), mid, hi)
    lt = swe.calc_ut(lo, swe.MOON, F_APP)[0][2] * 149597870.7 / 299792.458
    print("3. Light-time plateau (strict sidereal Moon):")
    print(f"   rise between adjacent floats UT {r0!r} -> {r1!r}: {moon(r1) - moon(r0):+.4e} deg")
    print(f"   fall between adjacent floats UT {f0!r} -> {f1!r}: {moon(f1) - moon(f0):+.4e} deg")
    print(f"   plateau length {(f1 - r1) * 86400:.4f} s; Moon light time {lt:.4f} s")
    for name, flags in (("TRUEPOS", F_SID | swe.FLG_TRUEPOS), ("Moshier", swe.FLG_MOSEPH | swe.FLG_SPEED | swe.FLG_SIDEREAL)):
        swe.set_sid_mode(LAHIRI)
        step = swe.calc_ut(r1, swe.MOON, flags)[0][0] - swe.calc_ut(r0, swe.MOON, flags)[0][0]
        print(f"   same two floats under {name}: step {step:+.4e} deg (no jump)")


def reversals() -> None:
    print("1. Adjacent-float reversals (strict sidereal Moon, near 1800):")
    t0 = 2378500.0
    for a, b in ((t0 + 0.00359, t0 + 0.00361), (t0 + 0.01376, t0 + 0.01378), (t0 + 0.02404, t0 + 0.02406)):
        da, db = light_time_term(swe.MOON, a), light_time_term(swe.MOON, b)
        x0, x1 = bisect_floats(lambda t: abs(light_time_term(swe.MOON, t) - da) > abs(light_time_term(swe.MOON, t) - db), a, b)
        m0 = moon(x0)
        k, t = 0, x1
        while moon(t) < m0 and k < 100000:
            t = math.nextafter(t, math.inf)
            k += 1
        print(f"   UT {x0!r} -> {x1!r}: {moon(x1) - m0:+.4e} deg; the next {k} floats stay below the pre-step value")


def window_stats(t0: float, days: float = 4.0, h: float = 1.0e-5, thr: float = 1.0e-10) -> None:
    swe.set_sid_mode(LAHIRI)
    n = int(days / h)
    for i in range(0, n, 100):  # bit-identity of the raw call against the certified path
        t = t0 + i * h
        assert swe.calc_ut(t, swe.MOON, F_SID)[0][0] == moon(t), "raw call differs from certified path"
    out = []
    for body, name in ((swe.MOON, "Moon"), (swe.SUN, "Sun")):
        prev = prevd = None
        steps = []
        for i in range(n):
            d = light_time_term(body, t0 + i * h)
            if prev is not None:
                dd = d - prev
                if prevd is not None and abs(dd - prevd) > thr:
                    steps.append(dd - prevd)
                else:
                    prevd = dd
            prev = d
        neg = sum(1 for s in steps if s < 0)
        big = max((abs(s) for s in steps), default=0.0)
        out.append(f"{name}: {len(steps)} steps ({neg} negative), max |step| {big:.3e} deg")
    print(f"   window UT {t0} + {days} d: " + "; ".join(out))


def history() -> None:
    print("4. History dependence (strict path; a Moshier call made just before):")
    t = 2378500.0035940525
    for body, name in ((swe.MOON, "Moon"), (swe.SUN, "Sun")):
        swe.calc_ut(J2000, swe.SUN, swe.FLG_SWIEPH)  # clear any earlier Moshier state first
        clean = sidereal_planet_position(t, body, LAHIRI, strict=True).longitude
        assert clean == sidereal_planet_position(t, body, LAHIRI, strict=True).longitude
        swe.calc_ut(J2000, swe.MOON, swe.FLG_MOSEPH)
        first = sidereal_planet_position(t, body, LAHIRI, strict=True).longitude
        second = sidereal_planet_position(t, body, LAHIRI, strict=True).longitude
        swe.calc_ut(J2000, swe.MOON, swe.FLG_MOSEPH)
        swe.calc_ut(J2000, swe.SUN, swe.FLG_SWIEPH)  # priming SWIEPH call
        primed = sidereal_planet_position(t, body, LAHIRI, strict=True).longitude
        print(f"   {name}: first call {first - clean:+.4e} deg from clean; second {second - clean:+.4e}; "
              f"after a priming SWIEPH call {primed - clean:+.4e}")


def main() -> int:
    initialize_ephemeris()
    reversals()
    print("2. Steps of (apparent - geometric) longitude, h = 1e-5 d, threshold 1e-10 deg:")
    for t0 in (2378500.0, J2000, 2597560.0):
        window_stats(t0)
    plateau()
    history()
    print("RESULT: evidence recorded (not a gate)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
