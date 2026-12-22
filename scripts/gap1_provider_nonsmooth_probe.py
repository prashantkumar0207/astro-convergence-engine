"""GAP-1 design evidence (ADR-0164 s11): the pinned provider's evaluated Sun and Moon are not smooth.

Read-only probe for correction C2 of the GAP-1 design. It changes nothing in the engine. It shows, on the
certified strict path (`sidereal_planet_position`, Lahiri):

1. staircase reversals: the sidereal Moon decreases between two adjacent floats and stays below the
   pre-step value for several later floats. A PANCHANGA_V1 boundary inside such a step makes the
   classifier change three times;
2. local statistics in three 4-day windows at h = 1e-5 day (shorter than the Moon's light time): the
   steps of (apparent - geometric) longitude for the Moon and the Sun. Raw `swe.calc_ut` is used for
   speed, after checking it is bit-identical to the certified path on every 100th sample;
3. the plateau census (ADR-0164 s11.7, s11.10): the provider has time boundaries at a fixed TT cadence
   (365.2596312 d). At each of the 599 boundaries in C the apparent Moon has a plateau lasting its light
   time; each is located from the predicted instant (+-10 s), paired with its opposite edge one light
   time later, and its amplitude measured. Uses apparent minus geometric longitude only. The Sun's
   plateau at the same boundary is measured too, E = Moon - Sun and S = Moon + Sun are accounted
   alignment-free (|M| + |S|), and the sidereal plateau (Lahiri, Krishnamurti) is compared with the
   tropical one for the Moon (ADR-0164 s11.13) and for the Sun, at the Sun's own jump (s11.14);
4. the PR-2 box propagated nonlinearly (s11.13): over one nodal cycle on the h = 0.5 grid, longitude
   speed and rho'/rho x[0.95, 1.05], distance x[0.95, 1.05] so mu/r^3 x[1/1.05^3, 1/0.95^3], the worst
   corner at every sample; R1, R2 (the per-sample closure of sup |f'|), M3 and B(g). Correction R3
   (s11.14): the mu/r^3 term of f'' uses sup |r'/r| from r'/r = rho'/rho + tan(beta) beta', with sup
   |beta'| and sup |beta''| closed by the latitude equation, and mu/r^3 carries between-sample slack;
5. a light-time plateau in detail: the apparent Moon jumps between two adjacent floats, holds for
   exactly the Moon's light time, and jumps back. TRUEPOS (no light time) and Moshier have no such step;
6. history dependence: after any Moshier call, the FIRST strict Sun or Moon call returns a different
   value with a SWIEPH return flag, so strict mode cannot see it; the next call is clean, and any
   intervening SWIEPH call clears it;
7. its mechanism and a battery: the tidal-acceleration setting differs after a Moshier call, which
   changes Delta T before about 1955; 40 seeded instants x 6 histories, first call versus clean versus
   after one priming call. Sections 5 to 7 make Moshier calls, so they run last.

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
    print("5. Light-time plateau (strict sidereal Moon):")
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
    print("6. History dependence (strict path; a Moshier call made just before):")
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


T_BOUNDARY = 2451547.5066857846  # TT of the boundary located at J2000 + 2.5 (s11.7)
P_BOUNDARY = 365.2596312          # TT cadence, days


def ut_of_tt(tt: float) -> float:
    u = tt
    for _ in range(4):
        u = tt - swe.deltat(u)
    return u


def census() -> None:
    print("3. Plateau census at every provider time boundary in C (Moon, apparent minus geometric):")
    s = 1.0 / 86400.0
    rows, sid_diff, sun_sid_diff = [], [], []
    for k in range(-201, 402):
        u = ut_of_tt(T_BOUNDARY + k * P_BOUNDARY)
        if not (2378497.5 <= u <= 2597640.5):
            continue
        xs = [u - 10 * s + q * 0.01 * s for q in range(2001)]
        ys = [light_time_term(swe.MOON, x) for x in xs]
        st = [ys[q + 1] - ys[q] for q in range(2000)]
        med = sorted(st)[1000]
        an = [x - med for x in st]
        ysun = [light_time_term(swe.SUN, x) for x in xs]
        ssun = [ysun[q + 1] - ysun[q] for q in range(2000)]
        msun = sorted(ssun)[1000]
        qs = max(range(2000), key=lambda q: abs(ssun[q] - msun))
        sun_amp = ssun[qs] - msun
        for mode in (swe.SIDM_LAHIRI, swe.SIDM_KRISHNAMURTI):
            swe.set_sid_mode(mode)
            sid = [light_time_term_sid(swe.SUN, xs[i]) for i in (qs, qs + 1)]
            sun_sid_diff.append(abs((sid[1] - sid[0]) - (ysun[qs + 1] - ysun[qs])))
        lt = swe.calc_ut(u, swe.MOON, F_APP)[0][2] * 149597870.7 / 299792.458
        best = None
        for q in sorted(range(2000), key=lambda q: -abs(an[q]))[:6]:
            for r in range(int(q + lt / 0.01) - 2, int(q + lt / 0.01) + 3):
                if 0 <= r < 2000 and an[q] * an[r] < 0 and (best is None or abs(an[q]) > best[0]):
                    best = (abs(an[q]), q)
        if best:
            q = best[1]
            for mode in (swe.SIDM_LAHIRI, swe.SIDM_KRISHNAMURTI):
                swe.set_sid_mode(mode)
                sid = [light_time_term_sid(swe.MOON, xs[i]) for i in (q - 1, q, q + 1)]
                trop = [ys[i] for i in (q - 1, q, q + 1)]
                sid_diff.append(abs((sid[2] - 2 * sid[1] + sid[0]) - (trop[2] - 2 * trop[1] + trop[0])))
        rows.append((k, u, an[best[1]] if best else None, (xs[best[1] + 1] - u) / s if best else None, sun_amp))
    paired = [r for r in rows if r[2] is not None]
    amps = sorted(abs(r[2]) * 3600 for r in paired)
    top = max(paired, key=lambda r: abs(r[2]))
    offs = [r[3] for r in paired]
    print(f"   {len(rows)} boundaries, {len(paired)} paired plateaus; |amplitude| max {amps[-1]:.4f} arcsec "
          f"(k={top[0]}, UT {top[1]:.6f}), p99 {amps[int(.99 * len(amps))]:.4f}, p90 {amps[int(.9 * len(amps))]:.4f}, "
          f"median {amps[len(amps) // 2]:.4f}, min {amps[0]:.6f}")
    print(f"   above 0.5 arcsec: {sum(a > 0.5 for a in amps)}; above 0.75: {sum(a > 0.75 for a in amps)}; "
          f"rise offset from the predicted instant {min(offs):+.2f} to {max(offs):+.2f} s")
    sun_max = max(abs(r[4]) for r in rows)
    es = max(abs(r[2]) + abs(r[4]) for r in paired)
    print(f"   Sun plateau max {sun_max * 3600:.5f} arcsec; E and S, alignment-free max(|M| + |S|) = {es * 3600:.4f} arcsec "
          f"(pass limit A - A_NP = 0.90)")
    print(f"   sidereal minus tropical jump (Lahiri, Krishnamurti): Moon max {max(sid_diff):.1e} deg over "
          f"{len(sid_diff)} cases; Sun max {max(sun_sid_diff):.1e} deg over {len(sun_sid_diff)} cases, at the Sun's own "
          f"largest step in each window")


def light_time_term_sid(body: int, t: float) -> float:
    a = swe.calc_ut(t, body, F_APP | swe.FLG_SIDEREAL)[0][0]
    g = swe.calc_ut(t, body, F_GEO | swe.FLG_SIDEREAL)[0][0]
    return (a - g + 180.0) % 360.0 - 180.0


def pr2_box() -> None:
    from engine.astronomy.ephemeris import calc_ut_checked

    print("4. PR-2 box propagated nonlinearly through mu/r^3 (one nodal cycle, h = 0.5; Moon, strict):")
    au, mu = 149597870.7, 403503.2 * 86400.0 ** 2
    h, B, M3c = 0.5, 1.0, 0.02
    d = h / 2
    pert = math.radians(2 * 0.0618)
    flags = swe.FLG_SWIEPH | swe.FLG_SPEED
    samples = []
    for i in range(int(18.61 * 365.25 / h)):
        lon, lat, dist, vlon, vlat, vdist = calc_ut_checked(J2000 + i * h, swe.MOON, flags, strict=True)[0]
        b, r = math.radians(lat), dist * au
        f = (vdist * au * math.cos(b) - r * math.sin(b) * math.radians(vlat)) / (r * math.cos(b))
        samples.append((math.radians(vlon), mu / r ** 3, f, vlon, abs(b), abs(math.radians(vlat)), abs(vdist / dist)))
    lam_max = max(x[3] for x in samples)
    m_max = max(x[1] for x in samples)
    b_max, bp_max, rr_max = (max(x[k] for x in samples) for k in (4, 5, 6))
    print(f"   sampled: max lambda' {lam_max:.4f} deg/d, max mu/r^3 {m_max:.5f}, max |beta| {math.degrees(b_max):.4f} deg, "
          f"max |beta'| {bp_max:.5f}, max |r'/r| {rr_max:.5f} rad/d")
    for name, kl, kf, m_hi, m_lo, kp in (("nominal", 1.0, 1.0, 1.0, 1.0, 1.0),
                                         ("PR-2 box", 1.05, 1.05, 0.95 ** -3, 1.05 ** -3, 1.05 / 0.95)):
        lo_l, hi_l = ((2 - kl) ** 2, kl ** 2)
        R1 = R2 = 0.0
        for lam, m, f, *_ in samples:
            fp = max(abs(lam * lam * a - m * c) for a in (lo_l, hi_l) for c in (m_hi, m_lo)) + pert * kp + (kf * f) ** 2
            R1, R2 = max(R1, kf * abs(f) + fp * d), max(R2, fp)
        R1 += 0.5 * M3c * d * d
        R2 += M3c * d
        lam1, mm = math.radians((lam_max + B * d) * kl), m_max * m_hi
        f1_global = max(lam1 ** 2, mm) + pert * kp + R1 ** 2
        common = 2 * lam1 * math.radians(B) + 3 * mm * R1 + pert * kp * (2 * lam1 + 2 * R1)
        bg = math.degrees(2 * R1 * lam1) + math.degrees(pert) * kp + 0.004
        # R3: rho = r cos(beta) gives r'/r = rho'/rho + tan(beta) beta'. sup |beta'| and sup |beta''| come from
        # r beta'' + 2 r' beta' + r lambda'^2 sin(beta) cos(beta) = a_beta (fixed point, like R1 and L1).
        bp1 = bp_max * kl
        for _ in range(100):
            b_int = b_max * kl + bp1 * d
            Rr = R1 + math.tan(b_int) * bp1
            bp2 = 2 * Rr * bp1 + lam1 ** 2 * math.sin(b_int) + pert * kp
            bp1 = bp_max * kl + bp2 * d
        mm_r3 = mm * math.exp(3 * Rr * d)          # between-sample slack: |d ln(mu/r^3)/dt| <= 3 sup |r'/r|
        m3_r3 = (2 * lam1 * math.radians(B) + 3 * mm_r3 * Rr + pert * kp * (2 * lam1 + 2 * R1) + 2 * R1 * R2)
        print(f"   {name:9s}: R1 {R1:.5f}, R2 {R2:.5f}; M3 with the global |f'| bound {common + 2 * R1 * f1_global:.5f}, "
              f"R2's form (rho'/rho for r'/r, no slack) {common + 2 * R1 * R2:.5f}; B(g) {bg:.4f} (ceiling 1.0)")
        print(f"   {'':9s}  R3: sup |beta'| {bp1:.5f}, sup |beta''| {bp2:.5f}, sup |beta| {math.degrees(b_int):.4f} deg; "
              f"sup |r'/r| {Rr:.5f} (sampled max x{kl:g} {rr_max * kl:.5f}); mu/r^3 with slack {mm_r3:.5f}; "
              f"M3 {m3_r3:.5f} (ceiling 0.02)")


def battery() -> None:
    import hashlib
    import random
    from engine.astronomy.ephemeris import EphemerisFallbackError, calc_ut_checked

    print("7. Mechanism and battery (40 seeded instants x 6 histories; all six output values):")
    t18 = 2381000.0
    prime = lambda: swe.calc_ut(J2000, swe.SUN, swe.FLG_SWIEPH)  # noqa: E731
    prime()
    d0, a0 = swe.deltat(t18), swe.get_tid_acc()
    swe.calc_ut(J2000, swe.SUN, swe.FLG_MOSEPH)
    d1, a1 = swe.deltat(t18), swe.get_tid_acc()
    prime()
    print(f"   tidal acceleration {a0} after a file-based call, {a1} after a Moshier call; "
          f"Delta T at 1808 changes by {(d1 - d0) * 86400:+.4f} s")
    rng = random.Random(int(hashlib.sha256(b"gap1-moshier-battery").hexdigest(), 16))
    inst = [rng.uniform(2378498.0, 2597640.0) for _ in range(40)]

    def full(t, b):
        q = sidereal_planet_position(t, b, LAHIRI, strict=True)
        return (q.longitude, q.latitude, q.distance, q.speed_longitude, q.speed_latitude, q.speed_distance)

    def refuse(b):
        try:
            calc_ut_checked(2300000.0, b, swe.FLG_SWIEPH | swe.FLG_SPEED, strict=True)
        except EphemerisFallbackError:
            pass

    hist = {"Moshier Sun": lambda: swe.calc_ut(J2000, swe.SUN, swe.FLG_MOSEPH),
            "Moshier Moon": lambda: swe.calc_ut(J2000, swe.MOON, swe.FLG_MOSEPH | swe.FLG_SPEED),
            "Moshier Mars": lambda: swe.calc_ut(J2000, swe.MARS, swe.FLG_MOSEPH),
            "Moshier bodies 0-9": lambda: [swe.calc_ut(J2000, b, swe.FLG_MOSEPH | swe.FLG_SPEED) for b in range(10)],
            "refused strict Sun": lambda: refuse(swe.SUN),
            "refused strict Moon": lambda: refuse(swe.MOON)}
    for name, h in hist.items():
        n_first, worst, n_primed = 0, 0.0, 0
        years = set()
        for t in inst:
            for b in (swe.SUN, swe.MOON):
                prime()
                clean = full(t, b)
                h()
                first = full(t, b)
                if first != clean:
                    n_first += 1
                    worst = max(worst, abs(first[0] - clean[0]) * 3600)
                    years.add(round(2000 + (t - J2000) / 365.25))
                h()
                prime()
                n_primed += full(t, b) != clean
        print(f"   {name:20s}: first call differs {n_first}/80 (max {worst:.4f} arcsec; latest year "
              f"{max(years) if years else '-'}); after priming differs {n_primed}/80")


def main() -> int:
    initialize_ephemeris()
    reversals()
    print("2. Steps of (apparent - geometric) longitude, h = 1e-5 d, threshold 1e-10 deg:")
    for t0 in (2378500.0, J2000, 2597560.0):
        window_stats(t0)
    census()
    pr2_box()
    plateau()
    history()
    battery()
    print("RESULT: evidence recorded (not a gate)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
