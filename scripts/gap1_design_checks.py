"""
GAP-1 design checks for corrections C1 and C2 of ADR-0164 (CEO HOLDs, PR #89).

Design evidence only. Standard library only: no engine import, no ephemeris,
no protected material. It is not a certification gate and certifies nothing.
It checks the frozen design rules on synthetic functions, where the right
answer is known independently:

  D2  the event representative and window membership: the inventory rule
      (padded grid, per-target ordinal bisection to adjacent floats,
      membership [t0, t1)) against an independent reference (analytic
      solve, then a walk over adjacent floats), on the CEO's counterexample,
      exact start and end, adjacent-float windows, two roots in one cell,
      the wrap and the top clamp; mutants M12 and M14 must be killed;
  D1  the hidden between-grid excursion: a sample-derived acceleration bound
      accepts a non-monotone function, the frozen procedure (a justified
      bound, then secant minus B h / 2) refuses it; mutant M11 is killed;
  D3  the arithmetic of the reference-relative angular budget and of the
      planning envelope, from published constants and the planning inputs;
  C2  correction C2 (ADR-0164 s11): under the bounded-perturbation premise
      PR-1 (the evaluated F is within A of a function g with g' >= r_min),
      every classifier change lies in the band [lo - w, hi + w],
      w = 2 A / r_min + ulp, checked by an exhaustive adjacent-float walk on
      the CEO's exact counterexample and on a reversal staircase; the premise
      monitor detects an injected 1-arcsecond plateau and measures the real
      5.866e-6 deg plateau (liveness); mutant M16 (a data-derived monitor
      threshold) is killed; the C2 closures of B, M3 and the budget;
  R1  refinement R1 (ADR-0164 s11.7 to s11.12): band claim (ii) (inside a
      band only the two adjacent classes occur); the separate plateau
      detector (pairing by the Moon's light time) finds plateaus and ignores
      a lone staircase step; mutant M18 (pairing by the Sun's light time) is
      killed; the non-plateau monitor fails on a real-size plateau unless
      census intervals are excluded, and still fires on a 0.1-arcsecond
      unpaired jump; the closure A_P + A_NP <= A;
  R2  correction R2 (ADR-0164 s11.13): a transition whose representative
      lies outside the window but whose band intersects it is reported as
      an edge band (mutant M19, membership only, is killed); the E/S plateau
      accounting; the PR-2 box closure (the global |f'| bound fails M3 under
      the nonlinear box, the R2 closure passes);
  R3  correction R3 (ADR-0164 s11.14): the M3 closure with sup |r'/r| from
      r'/r = rho'/rho + tan(beta) beta' and between-sample slack in mu/r^3;
      the edge-band search over [t0 - tau_max, t1 + tau_max) with the
      outward-rounded intersection rule, on the CEO's 66 endpoint cases
      (+-16 floats around both band endpoints), against an independent
      reference; R2's search (margin w, rule without outward rounding) is
      killed as a negative control; members-only counting is preserved.

Usage:  python scripts/gap1_design_checks.py      (exit 0 = all checks pass)
"""

from __future__ import annotations

import math
import sys

INF = math.inf
B_MAX_DEG, BP_MAX = 5.3021, 0.02465     # R3 planning inputs (probe section 4): sampled max |beta| (deg), |beta'| (rad/d)
FAILURES: list[str] = []


def check(label: str, condition: bool, detail: str = "") -> None:
    print(f"  {'PASS' if condition else 'FAIL'}  {label}" + (f"  ({detail})" if detail else ""))
    if not condition:
        FAILURES.append(label)


# ---------------------------------------------------------------- classifier
# Mirrors PANCHANGA_V1's rule for the synthetic checks: normalize to [0, 360),
# promote-up by `tol`, clamp to count - 1. The component will call the
# certified functions themselves; this copy exists only so the checks are
# self-contained.

def classify(value: float, span: float, count: int, tol: float) -> int:
    v = value % 360.0
    if v >= 360.0:
        v = 0.0
    index = int((v + tol) / span)
    return min(index, count - 1) + 1


def ordinal(F, t: float, span: float, count: int, tol: float) -> int:
    """Cumulative ordinal K(t) = count * cycle + (index - 1). The cycle is
    the one consistent with the classified index, so the unwrapped value
    only has to be right to within half a cycle."""

    value = F(t)
    c = classify(value, span, count, tol)
    cycle = round((value - span * (c - 1) - span / 2.0) / 360.0)
    return cycle * count + (c - 1)


# --------------------------------------------------------- the frozen rule

def inventory(F, t0: float, t1: float, h: float, span: float, count: int, tol: float,
              predicate: str = "ordinal") -> list[tuple[int, float, float]]:
    """Events (target ordinal, lo, hi) with hi in [t0, t1); lo, hi adjacent floats."""

    a = math.nextafter(t0, -INF)
    b = math.nextafter(t1, -INF)
    grid = [a]
    k = 1
    while t0 + k * h < b:
        grid.append(t0 + k * h)
        k += 1
    grid.append(b)
    events = []
    for g_lo, g_hi in zip(grid, grid[1:]):
        k_lo = ordinal(F, g_lo, span, count, tol)
        k_hi = ordinal(F, g_hi, span, count, tol)
        for j in range(k_lo + 1, k_hi + 1):
            lo, hi = g_lo, g_hi
            while math.nextafter(lo, INF) < hi:
                mid = lo + (hi - lo) / 2.0
                if not lo < mid < hi:
                    mid = math.nextafter(lo, INF)
                km = ordinal(F, mid, span, count, tol)
                if predicate == "ordinal":
                    right = km >= j
                else:  # mutant M14: only the "new index" counts as the right side
                    right = km == j
                if right:
                    hi = mid
                else:
                    lo = mid
            events.append((j, lo, hi))
    return [e for e in events if t0 <= e[2] < t1]


def reference(F0: float, rate: float, tref: float, t0: float, t1: float,
              span: float, count: int, tol: float) -> list[tuple[int, float, float]]:
    """Independent: for linear F, solve each boundary analytically, then walk
    adjacent floats to the exact first float at or beyond the target ordinal."""

    F = lambda t: F0 + rate * (t - tref)
    k_first = ordinal(F, math.nextafter(t0, -INF), span, count, tol)
    k_last = ordinal(F, math.nextafter(t1, -INF), span, count, tol)
    out = []
    for j in range(k_first + 1, k_last + 1):
        cycle, pos = divmod(j, count)
        value = 360.0 * cycle + (span * pos - tol if pos else 0.0)
        t = tref + (value - F0) / rate
        while ordinal(F, t, span, count, tol) >= j:
            t = math.nextafter(t, -INF)
        while ordinal(F, t, span, count, tol) < j:
            t = math.nextafter(t, INF)
        if t0 <= t < t1:
            out.append((j, math.nextafter(t, -INF), t))
    return out


def old_rule(F0: float, rate: float, tref: float, t0: float, t1: float, span: float) -> list[float]:
    """Mutant M12, the withdrawn inventory: boundary values in (F(t0), F(t1)]."""

    f0, f1 = F0 + rate * (t0 - tref), F0 + rate * (t1 - tref)
    first = math.floor(f0 / span) + 1
    return [k * span for k in range(first, math.floor(f1 / span) + 1)]


def d2_checks() -> None:
    print("D2  event representative and window membership")
    JD = 2451545.0
    ulp = math.nextafter(JD, INF) - JD
    cases = []

    # The CEO's counterexample: targets 6 and 12, F(t0) = 6, F(t1) = 12, monotone,
    # read here with an exact (tol = 0) classifier.
    rate = 12.0
    t0, t1 = JD, JD + 0.5
    cases.append(("CEO counterexample, tol 0", 6.0, rate, t0, t0, t1, 6.0, 60, 0.0))
    # The same with the certified 1e-10 promotion.
    cases.append(("CEO counterexample, tol 1e-10", 6.0, rate, t0, t0, t1, 6.0, 60, 1e-10))
    # A boundary exactly at the window end, and exactly at its start.
    cases.append(("boundary value reached exactly at t1", 0.5, rate, t0, t0, t0 + 11.5 / rate, 6.0, 60, 1e-10))
    cases.append(("boundary value reached exactly at t0", 12.0 - 1e-10, rate, t0, t0, t0 + 0.25, 6.0, 60, 1e-10))
    # Adjacent-float windows around an event.
    cases.append(("one-float window [t, t + ulp)", 6.0 - 1e-10, rate, t0, t0, t0 + ulp, 6.0, 60, 1e-10))
    cases.append(("two-float window ending at the event", 6.0 - 1e-10 - rate * ulp, rate, t0, t0, t0 + ulp, 6.0, 60, 1e-10))
    # Two karana roots in one 0.5-day cell (15 deg/day crosses 6 and 12 in one cell).
    cases.append(("two roots in one 0.5-day cell", 5.9, 15.0, t0, t0, t0 + 2.0, 6.0, 60, 1e-10))
    # Synthetic only (real E and S move at most about 7.4 deg per cell): three
    # roots in one cell, so a bisection midpoint lands on a third index.
    cases.append(("three roots in one cell (synthetic 40 deg/day)", 5.9, 40.0, t0, t0, t0 + 2.0, 6.0, 60, 1e-10))
    # The wrap (60 -> 1) and the top clamp just below 360; yoga's span too.
    cases.append(("wrap and top clamp, karana", 359.0, 14.0, t0, t0, t0 + 1.0, 6.0, 60, 1e-10))
    cases.append(("wrap, yoga span 40/3", 359.0, 16.0, t0, t0, t0 + 1.0, 360.0 / 27.0, 27, 1e-10))
    cases.append(("long window, 31 days", 3.0, 12.3, t0, t0, t0 + 31.0, 6.0, 60, 1e-10))

    for label, F0, r, tref, a, b, span, count, tol in cases:
        F = lambda t, F0=F0, r=r, tref=tref: F0 + r * (t - tref)
        got = inventory(F, a, b, 0.5, span, count, tol)
        ref = reference(F0, r, tref, a, b, span, count, tol)
        k_a = ordinal(F, math.nextafter(a, -INF), span, count, tol)
        k_b = ordinal(F, math.nextafter(b, -INF), span, count, tol)
        adjacent = all(math.nextafter(lo, INF) == hi for _, lo, hi in got)
        check(f"{label}: inventory equals reference", got == ref, f"{len(got)} event(s)")
        check(f"{label}: count equals K(prev t1) - K(prev t0)", len(got) == k_b - k_a)
        check(f"{label}: every bracket is two adjacent floats", adjacent)

    # The CEO's expected answer, stated independently: with an exact classifier
    # the event at F = 6 starts at t0 and belongs to [t0, t1); F = 12 is at t1
    # and does not.
    F = lambda t: 6.0 + 12.0 * (t - JD)
    got = inventory(F, JD, JD + 0.5, 0.5, 6.0, 60, 0.0)
    check("CEO counterexample: exactly the boundary 6, represented at t0",
          [(j % 60, hi) for j, _, hi in got] == [(1, JD)])
    check("M12 (old inventory (F(t0), F(t1)]) killed: it returns 12, not 6",
          old_rule(6.0, 12.0, JD, JD, JD + 0.5, 6.0) == [12.0])

    # M14: the "new index only" predicate mis-sides a third index (three roots in a cell).
    F = lambda t: 5.9 + 40.0 * (t - JD)
    good = inventory(F, JD, JD + 2.0, 0.5, 6.0, 60, 1e-10)
    bad = inventory(F, JD, JD + 2.0, 0.5, 6.0, 60, 1e-10, predicate="equality")
    check("M14 (third index treated as a side) killed", bad != good,
          f"ordinal {len(good)} events, mutant differs")


# --------------------------------------------------------------------- D1

def bump(x: float) -> float:
    """C-infinity compact bump on (-1, 1), maximum 1 at 0."""

    return math.exp(1.0 - 1.0 / (1.0 - x * x)) if abs(x) < 1.0 else 0.0


def d1_checks() -> None:
    print("D1  the hidden between-grid excursion (the CEO's synthetic)")
    centre, half, depth, base = 100.125, 0.05, 12.0, 11.0
    rate = lambda t: base - depth * bump((t - centre) / half)
    # F by numerical integration of the rate (fine Simpson), exact enough here.
    def F(t: float, n: int = 4000) -> float:
        a = 99.0
        hstep = (t - a) / n
        s = rate(a) + rate(t)
        for i in range(1, n):
            s += (4 if i % 2 else 2) * rate(a + i * hstep)
        return s * hstep / 3.0

    check("true rate at the midpoint is -1 (non-monotone)", abs(rate(centre) + 1.0) < 1e-12, f"{rate(centre):.6f}")
    killed = []
    for h, grid in ((0.25, (100.0, 100.25)), (0.5, (100.0, 100.5))):
        sampled = [rate(g) for g in grid]
        # Rejected method: doubled observed finite difference of sampled rates.
        b_obs = 2.0 * abs(sampled[1] - sampled[0]) / h
        r_min_rejected = min(sampled) - b_obs * h / 2.0
        # Frozen procedure: secant of F over the cell, minus a justified B h / 2.
        # For a synthetic function the justified B is its true sup |F''|,
        # computed analytically-dense here (the premises of the real bound do
        # not hold for it).
        xs = [centre - half + i * (2 * half) / 20000 for i in range(20001)]
        b_true = max(abs(rate(x + 1e-7) - rate(x - 1e-7)) / 2e-7 for x in xs)
        secant = (F(grid[1]) - F(grid[0])) / h
        r_min_frozen = secant - b_true * h / 2.0
        check(f"h={h}: the rejected sample-derived bound accepts it (the defect)", r_min_rejected > 0,
              f"r_min {r_min_rejected:.3f}")
        check(f"h={h}: the frozen procedure refuses it (r_min <= 0)", r_min_frozen <= 0,
              f"B {b_true:.1f} deg/d^2, r_min {r_min_frozen:.2f}")
        killed.append(r_min_rejected > 0 and r_min_frozen <= 0)
    check("M11 (B from sampled differences) killed: the control expects refusal, the mutant accepts",
          all(killed))


# --------------------------------------------------------------------- D3

def d3_checks() -> None:
    print("D3  reference-relative angular budget and the planning envelope")
    kappa = 20.49552                       # IAU 2009 constant of aberration, arcsec
    e = lambda T: 0.016708634 - 0.000042037 * T - 0.0000001267 * T * T   # T: Julian centuries from J2000
    e_max = max(e((year - 2000) / 100.0) for year in range(1800, 2401))
    beta_max = 5.4                         # deg, bound on lunar latitude
    sun = kappa / (1.0 - e_max)
    moon = kappa / ((1.0 - e_max) * math.cos(math.radians(beta_max)))
    light_time_moon = 1.36 / 86400.0 * 16.5 * 3600.0   # 1.36 s light time x 16.5 deg/day bound, arcsec
    ephemeris_rounding = 1.00
    total = sun + moon + light_time_moon + ephemeris_rounding
    print(f"    e_max 1800-2400 {e_max:.6f}; Sun {sun:.4f}\"; Moon {moon:.4f}\"; light time {light_time_moon:.4f}\"; "
          f"ephemeris/rounding {ephemeris_rounding:.2f}\"; sum {total:.4f}\"")
    check("two-body budget <= 50 arcsec, margin >= 5 arcsec", total <= 45.0, f"margin {50.0 - total:.2f}\"")

    # Planning envelope (planning inputs; Gate F recomputes everything).
    B = 1.0
    for name, sampled_min, sampled_max in (("E", 10.7409, 14.3928), ("S", 12.7229, 16.4194)):
        r_min = sampled_min - B * 0.5 / 2.0
        r_max = sampled_max + B * 0.5 / 2.0
        tau_s = 50.0 / 3600.0 / r_min * 86400.0
        print(f"    {name}: r_min {r_min:.4f}, r_max {r_max:.4f} deg/d; tau {tau_s:.1f} s")
        check(f"{name}: r_min > 0 with B = 1.0 and h = 0.5", r_min > 0)
    tau = math.ceil(50.0 / 3600.0 / (10.7409 - 0.25) * 86400.0)
    tithi_max_h = 12.0 / (10.7409 - 0.25) * 24.0
    karana_min_h = 6.0 / (14.3928 + 0.25) * 24.0
    print(f"    tau_GAP1 (planning) {tau} s; tithi max {tithi_max_h:.2f} h; karana min {karana_min_h:.2f} h")
    check("PF-8 L check: max tithi + 24.25 h + 2 tau <= 72 h", tithi_max_h + 24.25 + 2 * tau / 3600.0 <= 72.0,
          f"{tithi_max_h + 24.25 + 2 * tau / 3600.0:.2f} h")
    check("Gate B hourly sweep below the shortest karana", karana_min_h > 1.0)

    # The dynamical acceleration closure (ADR-0164 s10.1) with planning inputs
    # measured over one nodal cycle on the h = 0.5 grid (builder's run):
    # sampled max lambda' 15.3827 deg/d; per-sample Taylor closure of
    # |rho'/rho|: R1 = max_i(|f_i| + |f'_i| h/2) + M3 (h/2)^2 / 2 = 0.01892 rad/d,
    # with M3 = 0.02 rad/d^3. Gate F recomputes these over all of C.
    deg = math.degrees
    L1 = math.radians(15.3827 + B * 0.25)            # sampled max plus B * h/2 (fixed point in B)
    R1 = 0.01892
    P = math.radians(0.0618) * 2.0                   # transverse perturbation term, doubled
    b_moon = P + 2.0 * R1 * L1                       # |lambda''| <= |a_perp|/rho + 2 |rho'/rho| lambda'
    b_total = deg(b_moon) + 0.002 + 0.002 + 0.01      # Sun, frame terms, provider premise P4
    print(f"    B derived (planning inputs) {b_total:.4f} deg/d^2 against the ceiling {B}")
    check("dynamical B closes under the ceiling 1.0 deg/d^2", b_total <= B)


# --------------------------------------------------------------------- C2

def changes(F, centre: float, n: int, span: float, count: int, tol: float) -> list[tuple[float, float]]:
    """Every adjacent-float pair (x, y) within n floats of centre where K changes (exhaustive walk)."""

    t = centre
    for _ in range(n):
        t = math.nextafter(t, -INF)
    out, k_prev, x = [], ordinal(F, t, span, count, tol), t
    for _ in range(2 * n):
        y = math.nextafter(x, INF)
        k = ordinal(F, y, span, count, tol)
        if k != k_prev:
            out.append((x, y))
        k_prev, x = k, y
    return out


def band_holds(F, t0: float, t1: float, A: float, r_min: float, walk: int) -> tuple[bool, int, float]:
    """PR-1 band rule: every change found by the walk lies in [lo - w, hi + w]."""

    ev = inventory(F, t0, t1, 0.5, 6.0, 60, 1e-10)
    assert len(ev) == 1, ev
    _, lo, hi = ev[0]
    w = 2.0 * A / r_min + math.ulp(hi)
    ch = changes(F, hi, walk, 6.0, 60, 1e-10)
    inside = all(lo - w <= x and y <= hi + w for x, y in ch)
    return inside and len(ch) >= 1, len(ch), w


def monitor(samples: list[float], threshold: float, skip=lambda i: False) -> tuple[bool, float]:
    """Premise monitor: step anomaly = step minus the median of the 101 neighbouring steps. Steps for
    which skip(i) is true (those touching a census plateau interval) are not judged; no sample is
    removed, so no artificial gap step is created."""

    steps = [b - a for a, b in zip(samples, samples[1:])]
    worst = 0.0
    for i in range(len(steps)):
        if skip(i):
            continue
        nb = sorted(steps[max(0, i - 50):i + 51])
        worst = max(worst, abs(steps[i] - nb[len(nb) // 2]))
    return worst > threshold, worst


def c2_checks() -> None:
    print("C2  bounded-perturbation contract (PR-1): bands, monitor, M16, closures")
    JD = 2451545.0
    u = 2.0 ** -31
    # 1. The CEO's exact counterexample (PR #89 comment 7850117575).
    c, w4 = JD + 0.125 + 8 * u, 4 * u
    F = lambda t: 6.0 - 1e-10 + 11.0 * (t - (c - 6 * u)) - 1e-7 * bump((t - c) / w4)
    seq = [ordinal(F, c + i * u, 6.0, 60, 1e-10) for i in range(-8, 6)]
    flips = sum(1 for a, b in zip(seq, seq[1:]) if a != b)
    check("CEO counterexample reproduced: 3 classifier changes over i = -8..5, net 1",
          flips == 3 and seq[-1] - seq[0] == 1, f"K {seq}")
    ok, n, w = band_holds(F, JD, JD + 0.25, 1e-7, 11.0, 400)
    check("CEO counterexample: every change lies in the PR-1 band (A = 1e-7, r_min = 11)", ok and n == 3,
          f"{n} changes; band half-width {w / u:.1f} ulp")
    bad, n_bad, _ = band_holds(F, JD, JD + 0.25, 1e-9, 11.0, 400)
    check("negative control: with A understated (1e-9) the band check fails", not bad, f"{n_bad} changes")
    # 2. A reversal staircase like the provider's (steps of -5e-8 every 25 floats), all phases.
    r, step, period = 10.49, 5e-8, 25
    A = step / 2.0
    results = []
    for k in range(50):
        off = k * step / 50.0
        def F(t, off=off):
            m = round((t - JD) / u)
            e = step * ((m % period) / period - 0.5)
            return 6.0 - 1e-10 + r * (t - JD) - off + e
        results.append(band_holds(F, JD - 0.1, JD + 0.1, A, r, 300))
    flicker = sum(1 for ok, n, _ in results if n > 1)
    check("staircase, 50 phases: every change lies in its band", all(ok for ok, _, _ in results),
          f"{flicker} of 50 phases flicker (3 changes); band half-width {results[0][2] / u:.1f} ulp")
    check("staircase: the band rule is not vacuous (some phases do flicker)", flicker > 0)
    # 3. The premise monitor (h_m = 1e-5 d), its liveness control, and M16.
    A1 = 1.0 / 3600.0
    hm, n = 1e-5, 6000
    def series(amp: float) -> list[float]:
        out = []
        for i in range(n):
            t = i * hm
            e = 5e-8 * ((int(t / 0.01) % 2) - 0.5)            # staircase like the provider's
            e += amp if 0.03 <= t < 0.03 + 1.3553 / 86400 else 0.0   # light-time-length plateau
            out.append(12.0 * t + e)
        return out
    fired, worst = monitor(series(A1), A1 / 2)
    check("monitor detects an injected 1-arcsecond plateau (threshold A/2)", fired, f"anomaly {worst:.3e} deg")
    fired_live, worst_live = monitor(series(5.866e-6), A1 / 2)
    check("liveness: the real 5.866e-6 deg plateau is measured within 1% and stays below A/2",
          (not fired_live) and abs(worst_live - 5.866e-6) <= 0.01 * 5.866e-6, f"measured {worst_live:.4e} deg")
    data_threshold = 1.5 * monitor(series(A1), INF)[1]          # mutant M16: threshold from the sampled data
    check("M16 (data-derived monitor threshold) killed: the mutant passes the injected plateau",
          not monitor(series(A1), data_threshold)[0] and fired)
    # 4. Closures with P4 withdrawn (B now bounds g) and 5% inflation of the provider-sampled inputs (PR-2).
    for k in (1.0, 1.05):
        lam1 = math.radians((15.3827 + 0.25) * k)
        R1 = 0.01892 * k
        mu_r3 = 403503.2 * 86400.0 ** 2 / 356511.0 ** 3 * k
        pert2 = math.radians(2 * 0.0618) * k
        f1 = max(lam1 ** 2, mu_r3) + pert2 + R1 ** 2
        M3 = 2 * lam1 * math.radians(1.0) + 3 * mu_r3 * R1 + pert2 * (2 * lam1 + 2 * R1) + 2 * R1 * f1
        Bg = math.degrees(2 * R1 * lam1) + math.degrees(pert2) + 0.002 + 0.002
        check(f"inflation {k:.2f}: M3 <= 0.02 rad/d^3 and B(g) <= 1.0 deg/d^2", M3 <= 0.02 and Bg <= 1.0,
              f"M3 {M3:.5f}, B {Bg:.4f}")
    total = 43.72 + 1.0
    check("budget with the PR-1 line (1 arcsec): <= 50 arcsec, unchanged eps_ref", total <= 50.0, f"{total:.2f}\"")
    rg = 10.49 - 2 * A1 / 0.5 - 1e-9
    tau = (50.0 / 3600.0 + 2 * A1) / rg + u
    print(f"    E: r_min(g) {rg:.5f} deg/d; band <= {2 * (2 * A1 / rg + u) * 86400 + u * 86400:.2f} s; "
          f"tau_max {tau * 86400:.2f} s")
    check("PF-8 L check with tau_max", 12.0 / rg * 24.0 + 24.25 + 2 * tau * 24.0 <= 72.0)


# --------------------------------------------------------------------- R1

def pair_plateau(D: list[float], dt: float, width: float) -> tuple[float, int] | None:
    """Separate plateau detector: the largest step anomaly paired with an opposite-sign anomaly one
    `width` later (+-2 samples). Returns (amplitude, rise index) or None."""

    st = [b - a for a, b in zip(D, D[1:])]
    med = sorted(st)[len(st) // 2]
    an = [x - med for x in st]
    n = width / dt
    best = None
    for q in sorted(range(len(an)), key=lambda q: -abs(an[q]))[:6]:
        for r in range(int(q + n) - 2, int(q + n) + 3):
            if 0 <= r < len(an) and an[q] * an[r] < 0 and (best is None or abs(an[q]) > abs(best[0])):
                best = (an[q], q)
    return best


def r1_checks() -> None:
    print("R1  band semantics, separate plateau detection, M18, non-plateau monitor, PR-1 closure")
    JD = 2451545.0
    u = 2.0 ** -31
    # Band claim (ii) on the CEO's counterexample: inside the band only classes j-1 and j occur.
    c, w4 = JD + 0.125 + 8 * u, 4 * u
    F = lambda t: 6.0 - 1e-10 + 11.0 * (t - (c - 6 * u)) - 1e-7 * bump((t - c) / w4)
    (j, lo, hi), = inventory(F, JD, JD + 0.25, 0.5, 6.0, 60, 1e-10)
    w = 2.0 * 1e-7 / 11.0 + u
    t, seen = lo - w, set()
    while t <= hi + w:
        seen.add(ordinal(F, t, 6.0, 60, 1e-10))
        t = math.nextafter(t, INF)
    check("band claim (ii): inside Z_j only the classes j-1 and j occur", seen == {j - 1, j},
          f"classes {sorted(seen)}")
    # The separate plateau detector on apparent-minus-geometric samples (dt = 0.01 s, +-10 s window).
    dt, lt_moon, lt_sun = 0.01, 1.2145, 490.8

    def D(amp: float, stair: bool) -> list[float]:
        out = []
        for q in range(2001):
            x = -10.0 + q * dt
            v = -3.9e-3 + 1e-9 * x                         # smooth light-time term
            v += amp if 0.0 <= x < lt_moon else 0.0         # the plateau
            v += 5e-8 if (stair and x >= 4.0) else 0.0      # one staircase step, unpaired
            out.append(v)
        return out

    found = pair_plateau(D(0.6876 / 3600, True), dt, lt_moon)
    check("detector finds a 0.6876-arcsecond plateau beside a staircase step",
          found is not None and abs(found[0] * 3600 - 0.6876) < 1e-6,
          f"{found[0] * 3600:.4f} arcsec" if found else "none")
    small = pair_plateau(D(1.11e-4 / 3600, True), dt, lt_moon)
    check("detector finds the smallest census plateau (0.000111 arcsec) beside a larger staircase step",
          small is not None and abs(small[0] * 3600 - 1.11e-4) < 1e-9)
    check("detector specificity: a lone staircase step is not a plateau",
          pair_plateau(D(0.0, True), dt, lt_moon) is None)
    mutant = pair_plateau(D(0.6876 / 3600, True), dt, lt_sun)
    check("M18 (pairing by the Sun's light time) killed: the mutant misses the plateau",
          mutant is None and found is not None)
    # The non-plateau monitor (threshold A_NP / 2 = 0.05 arcsec) and census-interval exclusion.
    A, A_NP = 1.0 / 3600, 0.10 / 3600
    hm = 1e-5

    def series(plateau: float, jump: float) -> list[float]:
        out = []
        for q in range(6000):
            x = q * hm
            e = 5e-8 * ((int(x / 0.01) % 2) - 0.5)
            e += plateau if 0.03 <= x < 0.03 + 1.2145 / 86400 else 0.0
            e += jump if x >= 0.045 else 0.0
            out.append(12.0 * x + e)
        return out

    def touches(i: int) -> bool:  # step i spans samples i and i + 1
        a, b = i * hm, (i + 1) * hm
        return b >= 0.03 and a < 0.03 + 1.2145 / 86400

    fired_raw, _ = monitor(series(0.6876 / 3600, 0.0), A_NP / 2)
    fired_ex, worst_ex = monitor(series(0.6876 / 3600, 0.0), A_NP / 2, touches)
    fired_jump, worst_jump = monitor(series(0.6876 / 3600, 0.10 / 3600), A_NP / 2, touches)
    check("without census exclusion the non-plateau monitor fails on a real-size plateau", fired_raw)
    check("with census intervals excluded it passes the staircase", not fired_ex,
          f"worst {worst_ex * 3600:.5f} arcsec")
    check("with exclusion it still fires on a 0.1-arcsecond unpaired jump", fired_jump,
          f"{worst_jump * 3600:.4f} arcsec")
    check("closure: census A_P (0.6876) + A_NP (0.10) <= A (1 arcsec)", 0.6876 / 3600 + A_NP <= A,
          f"margin {(A - 0.6876 / 3600 - A_NP) * 3600:.4f} arcsec")

# --------------------------------------------------------------------- R2

def edge_bands(F, t0: float, t1: float, w: float) -> tuple[list, list]:
    """Correction R2's search: transitions found over [t0 - w, t1 + w); members have t0 <= hi < t1;
    edge bands are the non-members whose band [lo - w, hi + w] intersects [t0, t1)."""

    found = inventory(F, t0 - w, t1 + w, 0.5, 6.0, 60, 1e-10)
    members = [e for e in found if t0 <= e[2] < t1]
    edges = [e for e in found if not t0 <= e[2] < t1 and e[1] - w < t1 and e[2] + w >= t0]
    return members, edges


def r2_checks() -> None:
    print("R2  edge-band visibility (M19), E/S plateau accounting, PR-2 box closure")
    JD = 2451545.0
    u = 2.0 ** -31
    F = lambda t: 6.0 - 1e-10 + 11.0 * (t - JD)            # a transition at JD
    (_, lo, hi), = inventory(F, JD - 0.1, JD + 0.1, 0.5, 6.0, 60, 1e-10)
    w = 2.0 * 1e-7 / 11.0 + u                              # band half-width for A = 1e-7, r_min = 11
    # Window starting just after hi (hi outside), and one ending at lo (hi = t1 outside).
    for label, t0, t1 in (("start just after hi", hi + 2 * u, hi + 0.2), ("end at hi", hi - 0.2, hi)):
        members, edges = edge_bands(F, t0, t1, w)
        mutant = inventory(F, t0, t1, 0.5, 6.0, 60, 1e-10)  # M19: membership only
        check(f"{label}: the band intersects the window, the transition is reported as an edge band",
              not members and len(edges) == 1 and edges[0][2] == hi)
        check(f"{label}: M19 (membership only) killed: the mutant reports nothing", not mutant)
    members, edges = edge_bands(F, hi + w + 2 * u, hi + 0.2, w)
    check("a band ending before the window is not reported", not members and not edges)
    # E/S plateau accounting (probe section 3): alignment-free |M| + |S| against A - A_NP.
    moon, sun, a_np, A = 0.6876, 0.00208, 0.10, 1.0
    check("E/S: max(|M| + |S|) + A_NP <= A (census inputs)", moon + sun + a_np <= A,
          f"{moon + sun:.4f} + {a_np:.2f} = {moon + sun + a_np:.4f} arcsec")
    # PR-2 box closure (probe section 4 planning inputs): the global |f'| bound fails, R2 closes.
    lam1 = math.radians((15.3827 + 0.25) * 1.05)
    mm = 0.06647 * 0.95 ** -3
    pert = math.radians(2 * 0.0618) * 1.05 / 0.95
    R1, R2 = 0.02356, 0.02946
    common = 2 * lam1 * math.radians(1.0) + 3 * mm * R1 + pert * (2 * lam1 + 2 * R1)
    m3_global = common + 2 * R1 * (max(lam1 ** 2, mm) + pert + R1 ** 2)
    m3_r2 = common + 2 * R1 * R2
    bg = math.degrees(2 * R1 * lam1) + math.degrees(pert) + 0.004
    check("negative control: the global |f'| bound exceeds M3 = 0.02 under the nonlinear PR-2 box", m3_global > 0.02,
          f"M3 {m3_global:.5f}")
    check("R2's form (per-sample closure of sup |f'|; rho'/rho stood for r'/r, superseded by R3): "
          "M3 <= 0.02 and B(g) <= 1.0", m3_r2 <= 0.02 and bg <= 1.0, f"M3 {m3_r2:.5f}, B {bg:.4f}")


# --------------------------------------------------------------------- R3

def edge_bands_r3(F, t0: float, t1: float, w: float, margin: float) -> tuple[list, list]:
    """Correction R3's search: transitions found over [t0 - margin, t1 + margin), margin >= w + 4 ulp
    (tau_max in the design). Members have t0 <= hi < t1 and are the only ones counted. Edge bands are the
    non-members whose outward-rounded band [RD(lo - w), RU(hi + w)] intersects [t0, t1)."""

    found = inventory(F, t0 - margin, t1 + margin, 0.5, 6.0, 60, 1e-10)
    members = [e for e in found if t0 <= e[2] < t1]
    edges = [e for e in found if not t0 <= e[2] < t1
             and math.nextafter(e[1] - w, -INF) < t1 and math.nextafter(e[2] + w, INF) >= t0]
    return members, edges


def r3_checks() -> None:
    print("R3  M3 with sup |r'/r| and slack; edge bands on the CEO's 66 endpoint cases")
    # 1. M3 (probe section 4 planning inputs, one nodal cycle, h = 0.5, nonlinear PR-2 box).
    kl, kp, B, d = 1.05, 1.05 / 0.95, 1.0, 0.25
    lam1 = math.radians((15.3827 + B * d) * kl)
    mm = 0.06647 * 0.95 ** -3
    pert = math.radians(2 * 0.0618) * kp
    R1, R2 = 0.02356, 0.02946
    b_max, bp_max = math.radians(B_MAX_DEG), BP_MAX
    bp1 = bp_max * kl
    for _ in range(100):
        b_int = b_max * kl + bp1 * d
        Rr = R1 + math.tan(b_int) * bp1
        bp2 = 2 * Rr * bp1 + lam1 ** 2 * math.sin(b_int) + pert
        bp1 = bp_max * kl + bp2 * d
    mm_r3 = mm * math.exp(3 * Rr * d)
    m3_sub = 2 * lam1 * math.radians(B) + 3 * mm * R1 + pert * (2 * lam1 + 2 * R1) + 2 * R1 * R2
    m3 = 2 * lam1 * math.radians(B) + 3 * mm_r3 * Rr + pert * (2 * lam1 + 2 * R1) + 2 * R1 * R2
    check("sup |rho'/rho| does not bound |r'/r|: the tan(beta) beta' term makes sup |r'/r| exceed R1", Rr > R1,
          f"R1 {R1:.5f}, sup |r'/r| {Rr:.5f}")
    check("between-sample slack raises the mu/r^3 bound", mm_r3 > mm, f"{mm:.5f} -> {mm_r3:.5f}")
    check("R3 closure: M3 <= 0.02 with sup |r'/r| and slack (the substituted form understated it)",
          m3 <= 0.02 and m3 > m3_sub, f"M3 {m3:.5f}; substituted form {m3_sub:.5f}")
    # 2. Edge bands: the CEO's construction (PR #89, R2 review).
    JD = 2451545.0
    u = math.ulp(JD)                                     # one ulp over all of C (2^21 <= JD < 2^22)
    F0, rate = 6.0 - 1e-10, 11.0
    F = lambda t: F0 + rate * (t - JD)
    A, r_min = 1.0 / 3600.0, 10.49
    w = math.nextafter(2 * A / r_min, INF) + u
    tau_max = math.nextafter((50.0 / 3600.0 + 2 * A) / r_min, INF) + u
    check("tau_max >= w + 4 ulp (sufficient search margin)", tau_max >= w + 4 * u,
          f"w {w * 86400:.4f} s, tau_max {tau_max * 86400:.3f} s")
    (j, lo, hi), = reference(F0, rate, JD, JD - 0.1, JD + 0.1, 6.0, 60, 1e-10)
    a, b = math.nextafter(lo - w, -INF), math.nextafter(hi + w, INF)

    def expected(t0, t1):
        if t0 <= hi < t1:
            return [(j, lo, hi)], []
        return [], ([(j, lo, hi)] if a < t1 and b >= t0 else [])

    def step(x, k):
        for _ in range(abs(k)):
            x = math.nextafter(x, INF if k > 0 else -INF)
        return x

    cases = ([(2451544.9, step(a, k)) for k in range(-16, 17)]
             + [(step(b, k), 2451545.1) for k in range(-16, 17)])
    n_edge = sum(bool(expected(*c)[1]) for c in cases)
    miss_r2 = sum(edge_bands(F, *c, w) != expected(*c) for c in cases)
    miss_r3 = sum(edge_bands_r3(F, *c, w, tau_max) != expected(*c) for c in cases)
    miss_tight = sum(edge_bands_r3(F, *c, w, w + 4 * u) != expected(*c) for c in cases)
    count_ok = all(len(edge_bands_r3(F, *c, w, tau_max)[0]) == len(expected(*c)[0]) for c in cases)
    check("66 endpoint cases: R3 equals the independent reference (members and edge bands)",
          len(cases) == 66 and miss_r3 == 0, f"{n_edge} cases with an edge band; R3 misses {miss_r3}")
    check("the margin w + 4 ulp already suffices (the bound in the argument)", miss_tight == 0)
    check("members-only counting preserved on all 66 cases", count_ok)
    check("negative control: R2's search (margin w, no outward rounding) is killed", miss_r2 > 0,
          f"R2 misses {miss_r2} of 66")
    miss_margin = sum(edge_bands_r3(F, *c, w, w) != expected(*c) for c in cases)

    def unrounded(t0, t1):                               # R3's margin with R2's rule (no outward rounding)
        found = inventory(F, t0 - tau_max, t1 + tau_max, 0.5, 6.0, 60, 1e-10)
        return ([e for e in found if t0 <= e[2] < t1],
                [e for e in found if not t0 <= e[2] < t1 and e[1] - w < t1 and e[2] + w >= t0])

    miss_rule = sum(unrounded(*c) != expected(*c) for c in cases)
    check("each R2 defect alone is killed: margin w (outward rule) and the unrounded rule (margin tau_max)",
          miss_margin > 0 and miss_rule > 0, f"misses {miss_margin} and {miss_rule} of 66")
    t0, t1 = 2451544.9, 2451544.999947039
    check("the CEO's named case (t1 = 2451544.999947039): R3 reports the edge band, R2 does not",
          edge_bands_r3(F, t0, t1, w, tau_max) == expected(t0, t1) == ([], [(j, lo, hi)])
          and edge_bands(F, t0, t1, w) == ([], []))


def main() -> int:
    d2_checks()
    d1_checks()
    d3_checks()
    c2_checks()
    r1_checks()
    r2_checks()
    r3_checks()
    print("RESULT:", "PASS" if not FAILURES else f"FAIL ({len(FAILURES)}): {FAILURES}")
    return 0 if not FAILURES else 1


if __name__ == "__main__":
    sys.exit(main())
