"""PANCHANGA_TRANSITION_V1 CERTIFICATION RUNNER (GAP-1; ADR-0164 as ratified under ADR-0165).

Gates A to K of ADR-0164 s8 as revised by s10.4, s11.3, s11.8, s11.10, s11.11, s11.13 and s11.14, mutants M1 to M22, and
the holdout (s10.7). Every check is recomputed on each run; no stored artifact is accepted as proof.

- Gate F derives the certified rates (r_min, r_max per function and profile) from secants of positions on the certified
  strict path over all of C, closes the dynamical bound B(g) (R3 form) over all of C, runs the stress, PR-2, census and
  non-plateau monitor checks, and M11's control. The module's frozen rates must equal Gate F's (Gate K).
- Gates A, B, D and E run the engine over the certification set (600 seeded 31-day windows, one per year, the profile
  alternating by year, plus the edge windows of C for both profiles) and check it against PANCHANGA_V1 independently.
- Gate C (the PyJHora oracle) follows C0 (s12) revision 4, with the CEO's technical PASS and binding interpretation
  (7951726145) and the owner's acceptance of PR-or-1 and P-or-T. It counts only in the actual CI oracle job (GitHub
  Actions, job `oracle`, Linux, HEAD = the run's commit), with PyJHora 4.8.7 from the hash-locked environment, run in its
  own interpreter; elsewhere it is NOT RUN (FAIL under --require-oracle or --official), so the run cannot PASS.
- Gates G (coverage, G-COV-1 to G-COV-8, partly in child processes), H (refusals and synthetic controls), I (M1 to M22),
  J (J1: consumed certified files and certifiers unchanged against f920f14, and certified evidence under the strict
  standing rule of the approved count reconciliation, 265 -> 267, all read from the committed tree; J2: regenerated
  evidence against HEAD outside the drift check's volatile fields) and K (provenance, formulas, frozen values).
- The holdout is separate from Gate L and recorded as aggregates only. `--holdout` draws it once (never in an official
  run), only at an immutable freeze at or behind HEAD whose module and certifier equal the files on disk, and writes the
  holdout record; later runs re-evaluate the committed record (the same seed and freeze; not a redraw). Gate L itself is
  CI (4 of 4 jobs green at the exact head) and is never evaluated inside the run, so the run's best verdict is
  PASS_PENDING_L. Everything written or printed passes public_safe() (no paths, links, addresses or tracebacks).

Usage:
  python scripts/certify_panchanga_transitions.py --gate-f          Gate F only; prints the certified rates
  python scripts/certify_panchanga_transitions.py [--seed-commit S] [--holdout] [--require-oracle]
                                                                    development: all runnable gates; interim record
  python scripts/certify_panchanga_transitions.py --official --freeze-commit <full id>
                                                                    the CI oracle job's run (no development flag)
Exit (development) 0 = no gate failed (PASS_PENDING_L or INCOMPLETE), 3 = FAIL, 2 = refused before running.
Exit (official) 0 only on PASS_PENDING_L with a verified 100-window holdout at the approved freeze, within 2,400 s, no GAP-1
report drift and nothing withheld; otherwise 3 (2 = refused before running).
"""

from __future__ import annotations

import argparse
import ast
import bisect
import functools
import hashlib
import importlib.metadata
import inspect
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import types
from datetime import date
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import swisseph as swe  # noqa: E402

from engine.astrology import panchanga_transitions as pt  # noqa: E402
from engine.astrology.longitude_utils import normalize_longitude  # noqa: E402
from engine.astrology.panchanga import karana_index, tithi_index, yoga_index  # noqa: E402
from engine.astronomy.ephemeris import EphemerisFallbackError, calc_ut_checked, initialize_ephemeris  # noqa: E402
from engine.astronomy.profile import KP_KRISHNAMURTI, PARASHARI_LAHIRI, CalculationProfile  # noqa: E402
from engine.astronomy.sidereal_planets import sidereal_planet_position  # noqa: E402

MODULE = ROOT / "engine" / "astrology" / "panchanga_transitions.py"
SOURCE = MODULE.read_text(encoding="utf-8")
OUT = ROOT / "reports" / "panchanga_transition_v1"
PROFILES = (PARASHARI_LAHIRI, KP_KRISHNAMURTI)
INF = math.inf
ULP = 2.0 ** -31

# Frozen design values, restated here independently of the module (Gate K compares them).
C_LO, C_HI = 2378497.5, 2597640.5
H = 0.5
A = 1.0 / 3600.0
A_NP = 0.10 / 3600.0
EPS_REF = 50.0 / 3600.0
B = 1.0
M3_CEILING = 0.02
PERT_PLANNING = 0.0618                 # deg/day^2, the per-rho transverse tidal bound before doubling (s10.1)
PR2 = 0.05
AU_KM, MU_EARTH = 149597870.7, 403503.2 * 86400.0 ** 2
GM_SUN = 0.01720209895 ** 2            # AU^3/day^2 (Gaussian gravitational constant)
LIGHT_KM_S = 299792.458
T_BOUNDARY, P_BOUNDARY = 2451547.5066857846, 365.2596312
CENSUS_K0 = (2451547.5059469896, 2451547.50594699, 5.8663e-6)
CENSUS_K170_ARCSEC = 0.6876
MONITOR_WINDOWS, MONITOR_STEP = 32, 1e-5
F_APP, F_GEO = swe.FLG_SWIEPH, swe.FLG_SWIEPH | swe.FLG_TRUEPOS
F_SID = swe.FLG_SWIEPH | swe.FLG_SPEED | swe.FLG_SIDEREAL


def fail(message):
    print("PANCHANGA_TRANSITION_V1 CERTIFICATION FAIL:", message)
    sys.exit(3)


def require(name, failures):
    if failures:
        fail(f"{name}: {len(failures)} failures; first {failures[:4]}")


def log(message):
    print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


def seeded(label: str) -> random.Random:
    return random.Random(int(hashlib.sha256(label.encode()).hexdigest(), 16))


def unwrap(values):
    out = [values[0]]
    for a, b in zip(values, values[1:]):
        out.append(out[-1] + ((b - a + 180.0) % 360.0 - 180.0))
    return out


# ================================================================================================================ Gate F


def positions(t, profile):
    sun = sidereal_planet_position(t, swe.SUN, profile.ayanamsa_mode, True)
    moon = sidereal_planet_position(t, swe.MOON, profile.ayanamsa_mode, True)
    return sun, moon


def rate_bounds(secants, b, h):
    """s10.1 with s11.2 item 1: the interval-wide bound for g from secants of the evaluated F."""

    return (min(secants) - b * h / 2.0 - 2.0 * A / h - 1e-9, max(secants) + b * h / 2.0 + 2.0 * A / h + 1e-9)


def sweep():
    """E and S on the h = 0.5 grid over all of C for each profile (certified strict path), and the Moon's
    tropical kinematic samples for the closure."""

    n = int((C_HI - C_LO) / H)
    grid = [C_LO + i * H for i in range(n + 1)]
    data = {}
    for profile in PROFILES:
        e_raw, s_raw, sun_dist = [], [], []
        for t in grid:
            sun, moon = positions(t, profile)
            e_raw.append(normalize_longitude(moon.longitude - sun.longitude))
            s_raw.append(normalize_longitude(sun.longitude + moon.longitude))
            sun_dist.append(sun.distance)
        data[profile.name] = {"E": unwrap(e_raw), "S": unwrap(s_raw), "sun_dist": sun_dist}
        log(f"Gate F sweep: {profile.name} done ({len(grid)} instants)")
    moon = []
    for t in grid:
        lon, lat, dist, vlon, vlat, vdist = calc_ut_checked(t, swe.MOON, swe.FLG_SWIEPH | swe.FLG_SPEED, strict=True)[0]
        b, r = math.radians(lat), dist * AU_KM
        f = (vdist * AU_KM * math.cos(b) - r * math.sin(b) * math.radians(vlat)) / (r * math.cos(b))
        moon.append((math.radians(vlon), MU_EARTH / r ** 3, f, vlon, abs(b), abs(math.radians(vlat)), abs(vdist / dist),
                     dist))
    log("Gate F sweep: Moon kinematic samples done")
    return grid, data, moon


def closure(moon, box):
    """B(g) and M3 over all of C (s10.1, s11.13 item 2, s11.14 item 1), nominal or under the nonlinear PR-2 box."""

    d = H / 2.0
    if box:
        kl, kf, m_hi, m_lo, kp = 1.0 + PR2, 1.0 + PR2, (1.0 - PR2) ** -3, (1.0 + PR2) ** -3, (1.0 + PR2) / (1.0 - PR2)
    else:
        kl, kf, m_hi, m_lo, kp = 1.0, 1.0, 1.0, 1.0, 1.0
    pert = math.radians(2 * PERT_PLANNING) * kp
    lo_l, hi_l = (2.0 - kl) ** 2, kl ** 2
    r1 = r2 = 0.0
    for lam, m, f, *_ in moon:
        fp = max(abs(lam * lam * a - m * c) for a in (lo_l, hi_l) for c in (m_hi, m_lo)) + pert + (kf * f) ** 2
        r1, r2 = max(r1, kf * abs(f) + fp * d), max(r2, fp)
    r1 += 0.5 * M3_CEILING * d * d
    r2 += M3_CEILING * d
    lam_max = max(x[3] for x in moon)
    b_max, bp_max = max(x[4] for x in moon), max(x[5] for x in moon)
    lam1 = math.radians((lam_max + B * d) * kl)
    bp1, b_int, rr, bp2 = bp_max * kl, 0.0, r1, 0.0
    for _ in range(200):
        b_int = b_max * kl + bp1 * d
        rr = r1 + math.tan(b_int) * bp1
        bp2 = 2.0 * rr * bp1 + lam1 ** 2 * math.sin(b_int) + pert
        nxt = bp_max * kl + bp2 * d
        if abs(nxt - bp1) < 1e-15:
            bp1 = nxt
            break
        bp1 = nxt
    mm = max(x[1] for x in moon) * m_hi * math.exp(3.0 * rr * d)
    m3 = 2.0 * lam1 * math.radians(B) + 3.0 * mm * rr + pert * (2.0 * lam1 + 2.0 * r1) + 2.0 * r1 * r2
    b_g = math.degrees(2.0 * r1 * lam1) + math.degrees(pert) + 0.002 + 0.002
    return {"R1": r1, "R2": r2, "sup_abs_r_dot_over_r": rr, "sup_abs_beta_dot": bp1, "sup_abs_beta_ddot": bp2,
            "sup_abs_beta_deg": math.degrees(b_int), "mu_r3_with_slack": mm, "M3": m3, "B_g": b_g,
            "lambda_dot_max_deg": lam_max, "closes": m3 <= M3_CEILING and b_g <= B}


def stress_and_pr2(grid, data):
    """The stress second differences at h_f = 0.25 with B + 4 A / h_f^2 (s11.3 item 2) around the 50 smallest secants
    and the 50 largest second differences, per function and profile; PR-2's speed check at the same sites (s11.3 item 1)."""

    hf, limit, failures, worst, pr2_worst = 0.25, B + 4.0 * A / 0.25 ** 2, [], 0.0, 0.0
    sites = set()
    for profile in PROFILES:
        for fn in ("E", "S"):
            v = data[profile.name][fn]
            sec = [(v[i + 1] - v[i]) / H for i in range(len(v) - 1)]
            d2 = [abs(v[i + 1] - 2 * v[i] + v[i - 1]) / H ** 2 for i in range(1, len(v) - 1)]
            for i in sorted(range(len(sec)), key=lambda i: sec[i])[:50]:
                sites.add((profile.name, fn, i))
            for i in sorted(range(len(d2)), key=lambda i: -d2[i])[:50]:
                sites.add((profile.name, fn, i + 1))
    by_name = {p.name: p for p in PROFILES}
    for name, fn, i in sorted(sites):
        profile = by_name[name]
        ts = [grid[i] - 0.5 + k * hf for k in range(7) if C_LO <= grid[i] - 0.5 + k * hf <= C_HI]
        vals = []
        for t in ts:
            sun, moon = positions(t, profile)
            vals.append(moon.longitude - sun.longitude if fn == "E" else moon.longitude + sun.longitude)
        vals = unwrap([normalize_longitude(x) for x in vals])
        for k in range(1, len(vals) - 1):
            dd = abs(vals[k + 1] - 2 * vals[k] + vals[k - 1]) / hf ** 2
            worst = max(worst, dd)
            if dd > limit:
                failures.append(f"{name} {fn} at {ts[k]}: |second difference| {dd:.4f} > {limit:.4f}")
        t = grid[i]
        for body in (swe.SUN, swe.MOON):
            delta = 0.05
            v0 = calc_ut_checked(t, body, swe.FLG_SWIEPH | swe.FLG_SPEED, strict=True)[0][3]
            lp = calc_ut_checked(t + delta, body, swe.FLG_SWIEPH, strict=True)[0][0]
            lm = calc_ut_checked(t - delta, body, swe.FLG_SWIEPH, strict=True)[0][0]
            cd = ((lp - lm + 180.0) % 360.0 - 180.0) / (2 * delta)
            rel = abs(cd - v0) / abs(v0)
            pr2_worst = max(pr2_worst, rel)
            if rel > 0.01:
                failures.append(f"PR-2: body {body} at {t}: speed {v0} vs central difference {cd}")
    return {"sites": len(sites), "limit_deg_day2": limit, "max_abs_second_difference": worst,
            "pr2_max_relative_speed_difference": pr2_worst, "failures": failures}


def ut_of_tt(tt):
    u = tt
    for _ in range(4):
        u = tt - swe.deltat(u)
    return u


def light_time_term(body, t, flags_extra=0):
    a = swe.calc_ut(t, body, F_APP | flags_extra)[0][0]
    g = swe.calc_ut(t, body, F_GEO | flags_extra)[0][0]
    return (a - g + 180.0) % 360.0 - 180.0


def bisect_floats(pred, a, b):
    while math.nextafter(a, INF) < b:
        m = a + (b - a) / 2.0
        if not a < m < b:
            m = math.nextafter(a, INF)
        if pred(m):
            b = m
        else:
            a = m
    return a, b


def census(pair_light_time="moon", ks=None):
    """The plateau census at every provider time boundary in C (s11.10 item 1; s11.13 item 1; R3 item 3)."""

    s = 1.0 / 86400.0
    dt = 0.01 * s

    def locate(period):
        rows = []
        for k in (ks if ks is not None else range(-201, 402)):
            u = ut_of_tt(T_BOUNDARY + k * period)
            if not C_LO <= u <= C_HI:
                continue
            xs = [u - 10 * s + q * dt for q in range(2001)]
            ym = [light_time_term(swe.MOON, x) for x in xs]
            st = [ym[q + 1] - ym[q] for q in range(2000)]
            med = sorted(st)[1000]
            an = [x - med for x in st]
            ys = [light_time_term(swe.SUN, x) for x in xs]
            ss = [ys[q + 1] - ys[q] for q in range(2000)]
            ms = sorted(ss)[1000]
            qs = max(range(2000), key=lambda q: abs(ss[q] - ms))
            body = swe.MOON if pair_light_time == "moon" else swe.SUN
            lt = swe.calc_ut(u, body, F_APP)[0][2] * AU_KM / LIGHT_KM_S
            best = None
            for q in sorted(range(2000), key=lambda q: -abs(an[q]))[:6]:
                r0 = int(q + lt / 0.01)
                for r in range(r0 - 2, r0 + 3):
                    if 0 <= r < 2000 and an[q] * an[r] < 0 and (best is None or abs(an[q]) > abs(an[best[0]])):
                        best = (q, r)
            rows.append({"k": k, "u": u, "xs": xs, "ym": ym, "med": med, "best": best, "sun_amp": ss[qs] - ms,
                         "sun_q": qs, "ys": ys})
        return rows

    rows = locate(P_BOUNDARY)
    paired = [r for r in rows if r["best"]]
    # Refit the cadence by least squares to the located rises (TT), then locate again with it.
    if len(paired) >= 2:
        kk = [r["k"] for r in paired]
        tts = [r["xs"][r["best"][0] + 1] + swe.deltat(r["xs"][r["best"][0] + 1]) for r in paired]
        mk, mt = sum(kk) / len(kk), sum(tts) / len(tts)
        p_fit = sum((k - mk) * (t - mt) for k, t in zip(kk, tts)) / sum((k - mk) ** 2 for k in kk)
    else:
        p_fit = P_BOUNDARY
    rows = locate(p_fit) if ks is None and abs(p_fit - P_BOUNDARY) > 0 else rows
    results, failures, sid_moon, sid_sun = [], [], 0.0, 0.0
    for r in rows:
        if not r["best"]:
            failures.append(f"boundary k={r['k']} (UT {r['u']:.6f}) has no paired plateau")
            continue
        q, rr = r["best"]
        xs, ym, med = r["xs"], r["ym"], r["med"]
        slope = med / dt
        amp0 = ym[q + 1] - ym[q] - med

        def edge(qq, amp):
            base_t, base_v = xs[qq], ym[qq]
            return bisect_floats(
                lambda t: (light_time_term(swe.MOON, t) - base_v - slope * (t - base_t)) * math.copysign(1.0, amp) > abs(amp) / 2,
                xs[qq], xs[qq + 1])

        lo, hi = edge(q, amp0)
        amp = light_time_term(swe.MOON, hi) - light_time_term(swe.MOON, lo)
        # The recorded liveness rise (ADR-0164 s11.13) is the apparent longitude's change between the adjacent floats.
        rise_app = swe.calc_ut(hi, swe.MOON, F_APP)[0][0] - swe.calc_ut(lo, swe.MOON, F_APP)[0][0]
        flo, fhi = edge(rr, ym[rr + 1] - ym[rr] - med)
        for t in (lo, hi):   # bit-identical on the certified path
            for flags in (F_APP, F_GEO):
                if calc_ut_checked(t, swe.MOON, flags, strict=True)[0][0] != swe.calc_ut(t, swe.MOON, flags)[0][0]:
                    failures.append(f"k={r['k']}: raw call differs from the certified path at {t!r}")
        for profile in PROFILES:
            swe.set_sid_mode(profile.ayanamsa_mode)
            sid = light_time_term(swe.MOON, hi, swe.FLG_SIDEREAL) - light_time_term(swe.MOON, lo, swe.FLG_SIDEREAL)
            sid_moon = max(sid_moon, abs(sid - amp))
            qs = r["sun_q"]
            ssid = (light_time_term(swe.SUN, xs[qs + 1], swe.FLG_SIDEREAL) - light_time_term(swe.SUN, xs[qs], swe.FLG_SIDEREAL))
            sid_sun = max(sid_sun, abs(ssid - (r["ys"][qs + 1] - r["ys"][qs])))
        lt_sun = swe.calc_ut(hi, swe.SUN, F_APP)[0][2] * AU_KM / LIGHT_KM_S / 86400.0
        results.append({"k": r["k"], "rise": [lo, hi], "fall": [flo, fhi], "moon_amplitude_deg": amp,
                        "moon_apparent_rise_deg": rise_app,
                        "sun_amplitude_deg": r["sun_amp"], "sun_interval_end": hi + lt_sun})
    a_p = max(abs(x["moon_amplitude_deg"]) + abs(x["sun_amplitude_deg"]) for x in results) if results else INF
    k0 = next((x for x in results if x["k"] == 0), None)
    k170 = next((x for x in results if x["k"] == 170), None)
    live0 = bool(k0) and tuple(k0["rise"]) == CENSUS_K0[:2] and abs(k0["moon_apparent_rise_deg"] - CENSUS_K0[2]) < 5e-11
    live170 = bool(k170) and abs(abs(k170["moon_amplitude_deg"]) * 3600 - CENSUS_K170_ARCSEC) < 5e-5
    if ks is not None:
        live0 = live0 or 0 not in ks
        live170 = live170 or 170 not in ks
    if not live0:
        failures.append(f"liveness k=0 not reproduced: {k0 and (k0['rise'], k0['moon_apparent_rise_deg'])}")
    if not live170:
        failures.append(f"liveness k=170 not reproduced: {k170 and k170['moon_amplitude_deg'] * 3600}")
    if a_p > A - A_NP:
        failures.append(f"A_P {a_p * 3600:.4f} arcsec exceeds A - A_NP = 0.90 arcsec")
    if sid_moon > 1e-9 or sid_sun > 1e-9:
        failures.append(f"sidereal and tropical plateau steps differ: Moon {sid_moon:.2e}, Sun {sid_sun:.2e} deg")
    return {"boundaries": len(rows), "paired": len(results), "period_fit_days": p_fit,
            "A_P_arcsec": a_p * 3600 if results else None,
            "moon_max_arcsec": max(abs(x["moon_amplitude_deg"]) for x in results) * 3600 if results else None,
            "sun_max_arcsec": max(abs(x["sun_amplitude_deg"]) for x in results) * 3600 if results else None,
            "sidereal_minus_tropical_max_deg": {"moon": sid_moon, "sun": sid_sun},
            "liveness": {"k0": live0, "k170": live170}, "intervals": results, "failures": failures}


class SlidingMedian:
    def __init__(self):
        self.window = []

    def add(self, x):
        bisect.insort(self.window, x)

    def remove(self, x):
        del self.window[bisect.bisect_left(self.window, x)]

    def median(self):
        return self.window[len(self.window) // 2]


def anomalies(series):
    """Step anomaly = step minus the median of the (up to) 101 neighbouring steps (s11.10 item 2)."""

    steps = [b - a for a, b in zip(series, series[1:])]
    n = len(steps)
    sm = SlidingMedian()
    out = []
    lo = hi = 0
    for i in range(n):
        while hi < min(n, i + 51):
            sm.add(steps[hi])
            hi += 1
        while lo < max(0, i - 50):
            sm.remove(steps[lo])
            lo += 1
        out.append(steps[i] - sm.median())
    return out


def monitor(seed_commit, intervals, threshold=A_NP / 2.0):
    """The non-plateau monitor (s11.10 item 2): 32 one-day windows at 1e-5 day, E and S, profiles alternating; steps
    touching a census plateau interval are not judged; fails if any judged anomaly exceeds A_NP / 2."""

    rng = seeded(f"{seed_commit}:monitor")
    spans = sorted((x["rise"][0], max(x["fall"][1], x["sun_interval_end"])) for x in intervals)
    windows, worst, failures, identity_checked = [], 0.0, [], 0
    for w in range(MONITOR_WINDOWS):
        profile = PROFILES[w % 2]
        start = rng.uniform(C_LO + 1.0, C_HI - 2.0)
        swe.set_sid_mode(profile.ayanamsa_mode)
        n = int(1.0 / MONITOR_STEP)
        ts = [start + i * MONITOR_STEP for i in range(n + 1)]
        e, s = [], []
        for i, t in enumerate(ts):
            sun = swe.calc_ut(t, swe.SUN, F_SID)[0]
            moon = swe.calc_ut(t, swe.MOON, F_SID)[0]
            if i % 100 == 0:
                cs, cm = positions(t, profile)
                if (cs.longitude, cm.longitude) != (sun[0], moon[0]):
                    failures.append(f"monitor raw call differs from the certified path at {t!r}")
                identity_checked += 1
                swe.set_sid_mode(profile.ayanamsa_mode)
            e.append(moon[0] - sun[0])
            s.append(moon[0] + sun[0])
        skip = set()
        for i in range(n):
            a, b = ts[i], ts[i + 1]
            j = bisect.bisect_right(spans, (b, INF)) - 1
            if j >= 0 and spans[j][1] >= a:
                skip.add(i)
        wmax = 0.0
        for name, series in (("E", unwrap([normalize_longitude(x) for x in e])), ("S", unwrap([normalize_longitude(x) for x in s]))):
            an = anomalies(series)
            judged = max((abs(x) for i, x in enumerate(an) if i not in skip), default=0.0)
            wmax = max(wmax, judged)
            if judged > threshold:
                failures.append(f"window {w} ({profile.name}, UT {start:.5f}) {name}: anomaly {judged * 3600:.5f} arcsec")
        worst = max(worst, wmax)
        windows.append({"start": start, "profile": profile.name, "skipped_steps": len(skip), "max_anomaly_arcsec": wmax * 3600})
    return {"seed_commit": seed_commit, "windows": windows, "max_anomaly_arcsec": worst * 3600,
            "threshold_arcsec": threshold * 3600, "identity_checked_samples": identity_checked, "failures": failures}


def monitor_controls():
    """Monitor liveness and M16 on a real series: the J2000 plateau window measured unexcluded, and an injected
    0.1-arcsecond unpaired jump detected; a data-derived threshold (M16) misses it."""

    swe.set_sid_mode(swe.SIDM_LAHIRI)
    t0 = 2451547.50594699 - 0.01
    ts = [t0 + i * MONITOR_STEP for i in range(2001)]
    d = [light_time_term(swe.MOON, t) for t in ts]
    plateau = max(abs(x) for x in anomalies(d))
    e = [swe.calc_ut(t, swe.MOON, F_SID)[0][0] - swe.calc_ut(t, swe.SUN, F_SID)[0][0] for t in ts]
    injected = [x + (0.1 / 3600.0 if i >= 1500 else 0.0) for i, x in enumerate(unwrap([normalize_longitude(v) for v in e]))]
    an = anomalies(injected)
    detects = max(abs(x) for x in an) > A_NP / 2.0
    m16_threshold = 1.5 * max(abs(x) for x in an)
    m16_detects = max(abs(x) for x in an) > m16_threshold
    return {"plateau_measured_deg": plateau, "plateau_within_1pct": abs(plateau - 5.866e-6) <= 0.01 * 5.866e-6,
            "injected_jump_detected": detects, "M16_killed": detects and not m16_detects}


def m11_control():
    """The CEO's synthetic (s10.1): the frozen procedure (secant minus a justified B h / 2) refuses it; M11 (B from sampled
    differences) accepts it."""

    def bump(x):
        return math.exp(1.0 - 1.0 / (1.0 - x * x)) if abs(x) < 1.0 else 0.0

    centre, half, depth, base = 100.125, 0.05, 12.0, 11.0

    def rate(t):
        return base - depth * bump((t - centre) / half)

    def F(t, n=4000):
        a = 99.0
        step = (t - a) / n
        acc = rate(a) + rate(t)
        for i in range(1, n):
            acc += (4 if i % 2 else 2) * rate(a + i * step)
        return acc * step / 3.0

    out = []
    for h, grid in ((0.25, (100.0, 100.25)), (0.5, (100.0, 100.5))):
        xs = [centre - half + i * (2 * half) / 20000 for i in range(20001)]
        b_true = max(abs(rate(x + 1e-7) - rate(x - 1e-7)) / 2e-7 for x in xs)
        secant = (F(grid[1]) - F(grid[0])) / h
        frozen = secant - b_true * h / 2.0
        sampled = [rate(g) for g in grid]
        b_mutant = 2.0 * abs(sampled[1] - sampled[0]) / h
        mutant = min(sampled) - b_mutant * h / 2.0
        out.append({"h": h, "B_true": b_true, "r_min_frozen": frozen, "r_min_M11": mutant})
    return {"cases": out, "frozen_refuses": all(c["r_min_frozen"] <= 0 for c in out),
            "M11_killed": all(c["r_min_frozen"] <= 0 < c["r_min_M11"] for c in out)}


def gate_f(seed_commit, quick=False):
    log("Gate F: sweep over all of C")
    grid, data, moon = sweep() if not quick else quick_sweep()
    rates, extremes = {}, {}
    for profile in PROFILES:
        for fn in ("E", "S"):
            v = data[profile.name][fn]
            sec = [(v[i + 1] - v[i]) / H for i in range(len(v) - 1)]
            r_min, r_max = rate_bounds(sec, B, H)
            imin = min(range(len(sec)), key=lambda i: sec[i])
            imax = max(range(len(sec)), key=lambda i: sec[i])
            rates[(fn, profile.name)] = (r_min, r_max)
            extremes[f"{fn}/{profile.name}"] = {"min_secant": sec[imin], "at_ut": grid[imin], "max_secant": sec[imax],
                                                "at_ut_max": grid[imax], "r_min": r_min, "r_max": r_max}
    nominal, box = closure(moon, False), closure(moon, True)
    r_moon_max = max(x[7] for x in moon)
    r_sun_min = min(min(data[p.name]["sun_dist"]) for p in PROFILES)
    b_max = max(x[4] for x in moon)
    p_derived = 3.0 * GM_SUN / ((r_sun_min - r_moon_max) ** 3 * math.cos(b_max))
    log("Gate F: stress and PR-2")
    stress = stress_and_pr2(grid, data)
    log("Gate F: plateau census")
    cen = census()
    log("Gate F: non-plateau monitor")
    mon = monitor(seed_commit, cen["intervals"])
    controls = monitor_controls()
    m11 = m11_control()
    failures = []
    for key, (r_min, _) in rates.items():
        if not r_min > 0:
            failures.append(f"r_min {key} = {r_min} is not positive")
    if not box["closes"]:
        failures.append(f"the R3 closure does not close under the PR-2 box: M3 {box['M3']:.5f}, B(g) {box['B_g']:.4f}")
    if p_derived > math.radians(PERT_PLANNING):
        failures.append(f"the derived tidal bound {math.degrees(p_derived):.5f} deg/day^2 exceeds the planning {PERT_PLANNING}")
    failures += stress["failures"] + cen["failures"] + mon["failures"]
    if not (controls["plateau_within_1pct"] and controls["injected_jump_detected"] and controls["M16_killed"]):
        failures.append(f"monitor controls: {controls}")
    if not (m11["frozen_refuses"] and m11["M11_killed"]):
        failures.append(f"M11 control: {m11}")
    taus = {f"{fn}/{p}": (EPS_REF + 2 * A) / r[0] + ULP for (fn, p), r in rates.items()}
    cen_out = {k: v for k, v in cen.items() if k != "intervals"}
    cen_out["boundaries_recorded"] = [{"k": x["k"], "rise": x["rise"], "fall": x["fall"],
                                       "moon_amplitude_deg": x["moon_amplitude_deg"],
                                       "sun_amplitude_deg": x["sun_amplitude_deg"]} for x in cen["intervals"]]
    return {
        "grid_instants": len(grid), "grid_step_days": H, "rates": {f"{fn}/{p}": list(r) for (fn, p), r in rates.items()},
        "secant_extremes": extremes, "closure_nominal": nominal, "closure_pr2_box": box,
        "tidal_bound_derived_deg_day2": math.degrees(p_derived), "tidal_bound_planning_deg_day2": PERT_PLANNING,
        "stress": {k: v for k, v in stress.items() if k != "failures"}, "census": cen_out,
        "monitor": {k: v for k, v in mon.items() if k != "failures"}, "monitor_controls": controls, "M11_control": m11,
        "tau": taus, "tau_max": max(taus.values()), "failures": failures,
    }, rates, cen["intervals"]


def quick_sweep():
    """Development only (--quick): one nodal cycle; never used for certification."""

    global C_HI
    hi = C_HI
    C_HI = 2451545.0 + 18.61 * 365.25
    lo = C_LO
    globals()["C_LO"] = 2451545.0
    try:
        return sweep()
    finally:
        C_HI = hi
        globals()["C_LO"] = lo


# ===================================================================================================== variants, helpers

_COUNTER = iter(range(1, 10 ** 6))


def variant(replacements=(), source=None):
    """A copy of the module under certification, with exact source replacements (negative controls and mutants)."""

    text = SOURCE if source is None else source
    for old, new in replacements:
        if text.count(old) != 1:
            raise RuntimeError(f"a substitution's anchor is not unique in the module: {old[:70]!r}")
        text = text.replace(old, new)
    name = f"panchanga_transitions_variant_{next(_COUNTER)}"
    module = types.ModuleType(name)
    module.__file__ = str(MODULE)
    sys.modules[name] = module
    exec(compile(text, f"<{name}>", "exec"), module.__dict__)  # noqa: S102 - the module's own text, substituted
    module.__source_text__ = text
    module.R_MIN.update(pt.R_MIN)
    module.R_MAX.update(pt.R_MAX)
    return module


def classes(t, profile):
    """PANCHANGA_V1's classes at t, computed independently of the component (karana, tithi, yoga)."""

    sun, moon = positions(t, profile)
    return (karana_index(sun.longitude, moon.longitude), tithi_index(sun.longitude, moon.longitude),
            yoga_index(sun.longitude, moon.longitude))


KINDS = (("karana", 0, 6.0, 60, "E"), ("tithi", 1, 12.0, 30, "E"), ("yoga", 2, 360.0 / 27.0, 27, "S"))


def kind_timelines(result):
    return {"karana": result.karana, "tithi": result.tithi, "yoga": result.yoga}


def signature(result):
    """A bit-exact canonical form of a result (G-COV-6 item 4, G-COV-7)."""

    parts = [result.sun_at_t0, result.moon_at_t0]
    for tl in (result.karana, result.tithi, result.yoga):
        parts.append((tl.index_at_t0, tl.classes_at_t0, tl.classes_at_end, tl.endpoint_in_band,
                      tuple((t.ordinal, t.old_index, t.new_index, t.lo, t.hi, t.band, t.envelope, t.flicker_observed)
                            for t in tl.transitions + tl.edge_bands)))
    return repr(tuple(parts))


# ===================================================================================================== certification set


def certification_windows():
    """s8: one 31-day window per year 1800 to 2399, its start seeded inside the year, the profile alternating by year,
    plus the edge windows touching C for both profiles."""

    rng = seeded("PANCHANGA_TRANSITION_V1 certification set (ADR-0164 s8)")
    m = pt.tau_max() + 8 * ULP
    out = []
    for year in range(1800, 2400):
        lo = max(swe.julday(year, 1, 1, 0.0), C_LO + m)
        hi = min(swe.julday(year + 1, 1, 1, 0.0), C_HI - m - 31.0)
        t0 = rng.uniform(lo, hi)
        out.append((t0, t0 + 31.0, PROFILES[year % 2]))
    for profile in PROFILES:
        out.append((C_LO + m, C_LO + m + 31.0, profile))
        out.append((C_HI - m - 31.0, C_HI - m, profile))
    return out


def run_engine(mod, windows):
    runs = []
    for t0, t1, profile in windows:
        try:
            runs.append((t0, t1, profile, mod.panchanga_transitions(t0, t1, profile)))
        except Exception as error:  # noqa: BLE001 - a refusal or crash is recorded and fails the gates
            runs.append((t0, t1, profile, error))
    return runs


def hourly(windows):
    """The independent sweep: PANCHANGA_V1 every hour across each window, plus prev(t0) and prev(t1)."""

    out = {}
    for t0, t1, profile in windows:
        ts = [math.nextafter(t0, -INF)]
        k = 0
        while t0 + k / 24.0 < t1:
            ts.append(t0 + k / 24.0)
            k += 1
        ts.append(math.nextafter(t1, -INF))
        out[(t0, t1, profile.name)] = [(t, classes(t, profile)) for t in ts]
    return out


# ===================================================================================================== gates A, B, D, E, K


def certified_band(lo, hi, r_min):
    w = math.nextafter(2.0 * A / r_min, INF) + ULP
    return (math.nextafter(lo - w, -INF), math.nextafter(hi + w, INF))


def check_a(mod, runs, rates, first_only=False):
    """Gate A: adjacent floats, PANCHANGA_V1's old class at lo and new class at hi, both in Z_j, the band recomputed,
    membership [t0, t1) for members and the edge-band rule for the rest (s10.4, s11.8, s11.14)."""

    failures, seen = [], {}
    for t0, t1, profile, res in runs:
        if isinstance(res, Exception):
            failures.append(f"{profile.name} [{t0}, {t1}): refused {type(res).__name__}: {res}")
            if first_only:
                return failures
            continue
        for kind, ci, span, count, fn in KINDS:
            tl = kind_timelines(res)[kind]
            r_min = rates[(fn, profile.name)][0]
            for tr in tl.transitions + tl.edge_bands:
                if math.nextafter(tr.lo, INF) != tr.hi:
                    failures.append(f"{kind} {tr.hi!r}: not adjacent floats")
                key = (profile.name, tr.lo)
                if key not in seen:
                    seen[key] = (classes(tr.lo, profile), classes(tr.hi, profile))
                c_lo, c_hi = seen[key]
                if (c_lo[ci], c_hi[ci]) != (tr.old_index, tr.new_index):
                    failures.append(f"{kind} {tr.hi!r}: PANCHANGA_V1 gives {c_lo[ci]}->{c_hi[ci]}, engine "
                                    f"{tr.old_index}->{tr.new_index}")
                band = certified_band(tr.lo, tr.hi, r_min)
                if tuple(tr.band) != band or not (band[0] <= tr.lo and tr.hi <= band[1]):
                    failures.append(f"{kind} {tr.hi!r}: band {tr.band} != recomputed {band}")
            for tr in tl.transitions:
                if not t0 <= tr.hi < t1 or tr.representative_outside_window:
                    failures.append(f"{kind} {tr.hi!r}: member outside [t0, t1)")
            for tr in tl.edge_bands:
                if t0 <= tr.hi < t1 or not (tr.band[0] < t1 and tr.band[1] >= t0) or not tr.representative_outside_window:
                    failures.append(f"{kind} {tr.hi!r}: edge band rule violated")
            if first_only and failures:
                return failures
    return failures


def check_a_endpoints(mod, runs, first_only=False):
    """Gate A's endpoint controls on real transitions: a window starting exactly at hi has it as a member, one ending
    at hi does not (M12); a window ending just after a_j, or starting at b_j, reports the edge band (M19, R3)."""

    failures = []
    picked = [r for r in runs if not isinstance(r[3], Exception) and C_LO + 3.0 < r[0] and r[1] < C_HI - 3.0][:8]
    for t0, t1, profile, res in picked:
        tr = res.karana.transitions[1]
        cases = [((tr.hi, tr.hi + 1.0), "member"), ((tr.hi - 1.0, tr.hi), "edge"),
                 ((tr.band[0] + 2 * ULP - 1.0, tr.band[0] + 2 * ULP), "edge"), ((tr.band[1], tr.band[1] + 1.0), "edge")]
        for (a, b), want in cases:
            try:
                out = mod.panchanga_transitions(a, b, profile).karana
            except Exception as error:  # noqa: BLE001
                failures.append(f"endpoint case [{a!r}, {b!r}): refused {type(error).__name__}: {error}")
                continue
            members = [t.hi for t in out.transitions]
            edges = [t.hi for t in out.edge_bands]
            ok = (tr.hi in members and tr.hi not in edges) if want == "member" else (tr.hi in edges and tr.hi not in members)
            if not ok:
                failures.append(f"endpoint case [{a!r}, {b!r}) wants {want} {tr.hi!r}: members {members[:2]}, edges {edges}")
            if first_only and failures:
                return failures
    return failures


def end_witness(mod, t0, t1, profile):
    """The extended witness for the end flag: the same request with t1 moved one float outward. The same t0 gives the same
    grid interior, and every band holding t1 (a_j <= t1 <= b_j) has a_j < t1+ and b_j >= t0, so the witness reports it."""

    return mod.panchanga_transitions(t0, math.nextafter(t1, INF), profile)


def _band_key(tr):
    return (tr.lo, tr.hi, tuple(tr.band), tr.old_index, tr.new_index)


def check_endpoint_flags(kind, tl, t0, t1, witness=None, verify=None):
    """s11.3's endpoint flags, observed: endpoint_in_band[i] must be True exactly when t0 (i = 0) or t1 (i = 1) lies in a
    band OF THIS KIND. For tithi that is a karana band to an odd index only; Gate B's count excuse relies on these
    flags, so a flag inherited from another kind is a failure, never a pass.

    The extended witness (end_witness: the same request, t1 one float outward) is required for every window and is
    compared with the request in both directions (CEO 7965180455 item 1, 7978823918 item 1):
    - every reported band must reappear unchanged in the witness;
    - every witness band must appear in the request, with one exception only: a band whose lower end is exactly t1
      (a_j == t1), which s11.14's half-open rule correctly leaves out of [t0, t1) although t1 lies in it. A witness band
      with a_j < t1 overlaps [t0, t1), so its absence from the request is a missing member or edge and is rejected; it
      never justifies a flag.

    t0: every band holding t0 is reported, so the reported bands decide it. t1: a reported band holding t1 decides it;
    otherwise only a witness band with a_j == t1 may, after independent verification by `verify` (adjacent floats,
    PANCHANGA_V1's classes at lo and hi, the band recomputed). The witness never adds to, or removes from, the request's
    own members and edges."""

    flags = tuple(tl.endpoint_in_band)
    where = f"{kind} [{t0!r}, {t1!r})"
    if len(flags) != 2 or not all(isinstance(f, bool) for f in flags):
        return [f"{where}: endpoint_in_band {flags!r} is not two booleans"]
    failures = []
    reported = list(tl.transitions) + list(tl.edge_bands)
    held0 = any(tr.band[0] <= t0 <= tr.band[1] for tr in reported)
    if flags[0] != held0:
        failures.append(f"{where}: endpoint_in_band[0] is {flags[0]}, but t0 {'lies' if held0 else 'does not lie'} "
                        f"in a reported {kind} band")
    if witness is None:
        return failures + [f"{where}: no extended witness for the end flag (fails closed)"]
    if isinstance(witness, Exception):
        return failures + [f"{where}: the extended witness was refused ({type_name(witness)})"]
    wtl = kind_timelines(witness)[kind]
    found = list(wtl.transitions) + list(wtl.edge_bands)
    keys = {_band_key(tr) for tr in found}
    lost = [tr.hi for tr in reported if _band_key(tr) not in keys]
    if lost:
        failures.append(f"{where}: the extended witness does not reproduce reported band(s) at {lost[:2]!r}")
    mine = {_band_key(tr) for tr in reported}
    absent = [tr for tr in found if _band_key(tr) not in mine]
    omitted = [tr.hi for tr in absent if tr.band[0] != t1]
    if omitted:
        failures.append(f"{where}: the request omits {len(omitted)} {kind} band(s) overlapping [t0, t1) that the "
                        f"extended witness reports, at {omitted[:2]!r} (only a band starting exactly at t1 may be absent)")
    held1 = any(tr.band[0] <= t1 <= tr.band[1] for tr in reported)
    source = "a reported"
    if not held1:
        starting = [tr for tr in absent if tr.band[0] == t1]
        for tr in starting:
            problems = verify(tr) if verify is not None else ["no independent verification"]
            failures += [f"{where}: witness band at {tr.hi!r}: {problem}" for problem in problems]
        held1 = bool(starting)
        source = "a reported, or a witness band starting exactly at t1,"
    if flags[1] != held1:
        failures.append(f"{where}: endpoint_in_band[1] is {flags[1]}, but t1 {'lies' if held1 else 'does not lie'} "
                        f"in {source} {kind} band")
    return failures


def check_b(mod, runs, sweeps, first_only=False, classes_fn=None):
    """Gate B: the hourly sweep. Outside every band the sweep's class equals the class the reported timeline implies; an
    instant inside Z_j passes if its class is j-1 or j (recorded); at most one transition per hour; the endpoint flags
    are observed and every window's members and edges are checked against its extended witness (no band overlapping
    [t0, t1) may be missing); the count equals the sweep's own cumulative count (s10.4, s11.3, s11.8, s11.14)."""

    classes_fn = classes_fn or classes
    failures, in_band = [], 0
    for t0, t1, profile, res in runs:
        if isinstance(res, Exception):
            failures.append(f"{profile.name} [{t0}, {t1}): refused {type(res).__name__}: {res}")
            if first_only:
                return failures, in_band
            continue
        sw = sweeps[(t0, t1, profile.name)]
        witness = []

        def get_witness():
            if not witness:
                try:
                    witness.append(end_witness(mod, t0, t1, profile))
                except Exception as error:  # noqa: BLE001 - a refused witness fails the flag check
                    witness.append(error)
            return witness[0]

        for kind, ci, span, count, fn in KINDS:
            tl = kind_timelines(res)[kind]
            trs = list(tl.transitions)
            allbands = sorted(list(tl.transitions) + list(tl.edge_bands), key=lambda t: t.hi)
            his = [t.hi for t in trs]
            his_all = [t.hi for t in allbands]
            for t, cl in sw[1:-1]:
                c = cl[ci]
                band = next((b for b in allbands if b.band[0] <= t <= b.band[1]), None)
                if band is not None:
                    in_band += 1
                    if c not in (band.old_index, band.new_index):
                        failures.append(f"{kind} {t!r}: class {c} inside the band of {band.hi!r}")
                    continue
                n = bisect.bisect_right(his_all, t)
                expected = allbands[n - 1].new_index if n else (allbands[0].old_index if allbands else tl.index_at_t0)
                if c != expected:
                    failures.append(f"{kind} {profile.name} {t!r}: sweep class {c}, timeline {expected}")
            for a, b in zip(sw[1:-1], sw[2:-1]):
                if sum(1 for h in his if a[0] < h <= b[0]) > 1:
                    failures.append(f"{kind}: more than one transition in the hour after {a[0]!r}")

            def verify(tr, ci=ci, fn=fn):
                problems = []
                if math.nextafter(tr.lo, INF) != tr.hi:
                    problems.append("not adjacent floats")
                c_lo, c_hi = classes_fn(tr.lo, profile)[ci], classes_fn(tr.hi, profile)[ci]
                if (c_lo, c_hi) != (tr.old_index, tr.new_index):
                    problems.append(f"PANCHANGA_V1 gives {c_lo}->{c_hi}, the witness {tr.old_index}->{tr.new_index}")
                if tuple(tr.band) != certified_band(tr.lo, tr.hi, mod.R_MIN[(fn, profile.name)]):
                    problems.append("the band is not the recomputed band")
                return problems

            failures += check_endpoint_flags(kind, tl, t0, t1, get_witness(), verify)
            steps = sum((b[1][ci] - a[1][ci]) % count for a, b in zip(sw, sw[1:]))
            if steps != len(trs) and not any(tl.endpoint_in_band):
                failures.append(f"{kind} {profile.name} [{t0}, {t1}): sweep counts {steps}, engine {len(trs)}")
            if sw[1][1][ci] != tl.index_at_t0:
                failures.append(f"{kind}: index at t0 {tl.index_at_t0} != PANCHANGA_V1 {sw[1][1][ci]}")
            if first_only and failures:
                return failures, in_band
    return failures, in_band


def check_d(mod, runs, first_only=False):
    """Gate D: PANCHANGA_V1 at the exact midpoint of every element interval equals the engine's index."""

    failures, n = [], 0
    for t0, t1, profile, res in runs:
        if isinstance(res, Exception):
            failures.append(f"{profile.name} [{t0}, {t1}): refused {type(res).__name__}")
            if first_only:
                return failures, n
            continue
        for kind, ci, span, count, fn in KINDS:
            tl = kind_timelines(res)[kind]
            edges = [t0] + [t.hi for t in tl.transitions] + [t1]
            before = [e for e in tl.edge_bands if e.hi < t0]
            idx = [before[-1].new_index if before else tl.index_at_t0] + [t.new_index for t in tl.transitions]
            for a, b, want in zip(edges, edges[1:], idx):
                m = a + (b - a) / 2.0
                n += 1
                got = classes(m, profile)[ci]
                if got != want:
                    failures.append(f"{kind} {profile.name} midpoint {m!r}: PANCHANGA_V1 {got}, engine {want}")
            if first_only and failures:
                return failures, n
    return failures, n


def check_e(runs, rates):
    """Gate E: every complete element within [span / r_max, span / r_min] (s3 with s10.1's rates); extremes reported."""

    failures, extremes = [], {}
    for t0, t1, profile, res in runs:
        if isinstance(res, Exception):
            continue
        for kind, ci, span, count, fn in KINDS:
            r_min, r_max = rates[(fn, profile.name)]
            lo_b, hi_b = span / r_max, span / r_min
            his = [t.hi for t in kind_timelines(res)[kind].transitions]
            for a, b in zip(his, his[1:]):
                d = b - a
                ex = extremes.setdefault(kind, [INF, 0.0])
                ex[0], ex[1] = min(ex[0], d), max(ex[1], d)
                if not lo_b <= d <= hi_b:
                    failures.append(f"{kind} {profile.name}: duration {d * 24:.4f} h outside [{lo_b * 24:.4f}, {hi_b * 24:.4f}] h")
    return failures, {k: {"min_h": v[0] * 24, "max_h": v[1] * 24} for k, v in extremes.items()}


def check_k(mod, runs, rates, gate_f_out):
    """Gate K: provenance computed from the identity values, the module's frozen rates equal Gate F's, every band and
    envelope recomputed, the wording rule (s10.3, s10.4, s11.8, s11.9)."""

    failures = []
    pins = {}
    for line in (ROOT / "CHECKSUMS.sha256").read_text().split("\n"):
        if line.strip():
            pins[line.split()[-1]] = line.split()[0]
    for key, (r_min, r_max) in rates.items():
        if mod.R_MIN.get(key) != r_min or mod.R_MAX.get(key) != r_max:
            failures.append(f"module rates {key}: {mod.R_MIN.get(key)}, {mod.R_MAX.get(key)} != Gate F {r_min}, {r_max}")
    if abs(mod.tau_max() - gate_f_out["tau_max"]) != 0:
        failures.append(f"tau_max {mod.tau_max()} != Gate F {gate_f_out['tau_max']}")
    frozen = {"SUPPORT_LO": C_LO, "SUPPORT_HI": C_HI, "GRID_STEP_DAYS": H, "A_DEG": A, "EPS_REF_DEG": EPS_REF,
              "B_CEILING": B, "MAX_WINDOW_DAYS": 40.0, "TOL": 1e-10}
    for name, value in frozen.items():
        if getattr(mod, name) != value:
            failures.append(f"frozen value {name} = {getattr(mod, name)}, not {value}")
    for t0, t1, profile, res in runs:
        if isinstance(res, Exception):
            continue
        pv = res.provenance
        for field in ("component", "version", "profile", "provider", "supported_range_ut", "grid_step_days", "A_deg",
                      "eps_ref_deg", "r_min", "r_max", "band_half_width", "envelope_half_width", "tau_max", "completeness"):
            if field not in pv:
                failures.append(f"provenance lacks {field}")
        files = pv["provider"]["files"]
        for name, rec in files.items():
            if rec["sha256"] != pins.get(name):
                failures.append(f"provenance hash of {name} {rec['sha256']} is not the file's pinned SHA-256")
            if "path" in json.dumps(rec).lower():
                failures.append("provenance carries a path")
        if sorted(files) != ["semo_18.se1", "sepl_18.se1"]:
            failures.append(f"provenance files {sorted(files)}")
        if pv["provider"]["pyswisseph"] != swe.version or pv["provider"]["tidal_acceleration"] != -25.936:
            failures.append("provenance provider version or tidal acceleration")
        if pv["completeness"] != "complete outside the reported bands, conditional on PR-1b and PR-2 (ADR-0164 s11.9)":
            failures.append("the completeness wording rule")
        for kind, ci, span, count, fn in KINDS:
            r_min = rates[(fn, profile.name)][0]
            tau = (EPS_REF + 2 * A) / r_min + ULP
            for tr in kind_timelines(res)[kind].transitions + kind_timelines(res)[kind].edge_bands:
                if tr.tau != tau or tr.envelope != (tr.hi - tau, tr.hi + tau):
                    failures.append(f"{kind} {tr.hi!r}: envelope half-width {tr.tau} != {tau}")
                if tuple(tr.band) != certified_band(tr.lo, tr.hi, r_min):
                    failures.append(f"{kind} {tr.hi!r}: band not recomputable")
    return failures


# ===================================================================================================== synthetic controls


def synthetic_evaluator(mod, F):
    from engine.astrology.longitude_utils import division_index

    def evaluate(t):
        v = F(t)
        raw = normalize_longitude(v)
        return mod.Sample(t=t, e_raw=raw, karana=division_index(raw, 6.0, 60) + 1, s_raw=raw,
                          yoga=division_index(raw, 360.0 / 27.0, 27) + 1, tithi=division_index(raw, 12.0, 30) + 1)

    return evaluate


def synthetic_reference(F, inverse, t0, t1):
    """Independent: the analytic inverse of each karana boundary, then a walk over adjacent floats (s10.2)."""

    from engine.astrology.longitude_utils import division_index

    def K(t):
        v = F(t)
        c = division_index(normalize_longitude(v), 6.0, 60) + 1
        return round((v - 6.0 * (c - 1) - 3.0) / 360.0) * 60 + (c - 1)

    out = []
    for j in range(K(math.nextafter(t0, -INF)) + 1, K(math.nextafter(t1, -INF)) + 1):
        cycle, pos = divmod(j, 60)
        t = inverse(360.0 * cycle + (6.0 * pos - 1e-10 if pos else 0.0))
        while K(t) >= j:
            t = math.nextafter(t, -INF)
        while K(t) < j:
            t = math.nextafter(t, INF)
        out.append((math.nextafter(t, -INF), t))
    return out


def synthetic_cases():
    """(F, analytic inverse, t0, t1). The fourth-root case puts the first secant estimate a whole class past its target,
    so a wrong bracket side (M14) produces a wrong bracket; the linear cases cover several roots per cell and t0."""

    jd = 2451545.0
    a = jd + 0.1 - 0.001                     # the first grid instant of the fourth-root window (margin 0.001)

    def lin(F0, rate):
        return (lambda t: F0 + rate * (t - jd)), (lambda v: jd + (v - F0) / rate)

    root4 = (lambda t: 5.0 + 20.0 * max((t - a) / 0.5, 0.0) ** 0.25), (lambda v: a + 0.5 * ((v - 5.0) / 20.0) ** 4)
    return {"three roots in a cell": (*lin(5.0, 40.0), jd + 0.1, jd + 1.1),
            "boundary exactly at t0": (*lin(6.0 - 1e-10, 11.0), jd, jd + 2.0),
            "a wrap through 360 deg": (*lin(350.0, 13.0), jd, jd + 3.0),
            "secant overshoot (fourth root)": (*root4, jd + 0.1, jd + 1.1)}


def check_synthetic(mod):
    """s10.2's controls through the module's own core: three roots in one cell, a window starting exactly at a boundary
    (M14, M12), the PR-1 violation and band-overlap refusals, and the post-search guard on a band crossing the range."""

    failures = []
    jd = 2451545.0
    for name, (F, inverse, t0, t1) in synthetic_cases().items():
        core = mod._Core(synthetic_evaluator(mod, F), t0, t1, 0.001)
        st = core.search("E")
        got = [(lo, hi) for j, lo, hi in st["found"] if t0 <= hi < t1]
        want = synthetic_reference(F, inverse, t0, t1)
        if got != want or not want:
            failures.append(f"synthetic {name}: engine {got[:3]} != reference {want[:3]}")
    F = lambda t: 3.0 + 11.0 * (t - jd) + (7.0 if t >= jd + 0.2 else 0.0)  # noqa: E731 - skips a class
    try:
        mod._Core(synthetic_evaluator(mod, F), jd, jd + 1.0, 0.001).run(11.0, 11.0)
        failures.append("a class jump of two was not refused as a PR-1 violation")
    except mod.PR1ViolationError:
        pass
    except Exception as error:  # noqa: BLE001
        failures.append(f"a class jump of two raised {type(error).__name__}, not PR1ViolationError")
    F = lambda t: 3.0 + 11.0 * (t - jd)  # noqa: E731
    try:
        mod._Core(synthetic_evaluator(mod, F), jd, jd + 2.0, 0.001).run(0.0001, 0.0001)
        failures.append("overlapping bands were not refused")
    except mod.BandOverlapError:
        pass
    except Exception as error:  # noqa: BLE001
        failures.append(f"overlapping bands raised {type(error).__name__}")
    # G-COV-3 item 3: a band or envelope crossing the range after execution refuses (never truncated; M9).
    F = lambda t: 6.0 - 1e-10 + 11.0 * (t - (C_HI - 0.0005))  # noqa: E731 - a transition 0.0005 d before the end
    core = mod._Core(synthetic_evaluator(mod, F), C_HI - 0.01, C_HI - 0.0002, 0.0001)
    e, s = core.run(10.49, 12.47)
    try:
        mod._post_search_guard(core.cache, (e, s))
        failures.append("a produced envelope crossing the supported range was not refused")
    except mod.PostSearchCoverageError:
        pass
    return failures


# ===================================================================================================== gate H


def check_h_delta_t(mod, messages):
    """Gate H, effective Delta T (s11.11 as clarified, CEO 7989883940), on the real provider in this process. A
    user-defined Delta T of zero, and a constant equal to the pinned value at EACH reference date in turn (which a
    single-date check accepts), are refused before anything is computed; an override set during the request is refused
    by the post-check. Each refusal has a clean twin: the same request with no override (after the override is reset to
    automatic, or through the same mid-request hook without the override) is accepted and equals the untouched result.
    The override is always reset to automatic, whatever happens."""

    failures = []
    jd = 2451545.0
    try:
        untouched = signature(mod.panchanga_transitions(jd, jd + 1.0))
    except Exception as error:  # noqa: BLE001
        return [f"Delta T controls: the untouched request raised {type(error).__name__}"]
    constants = [("zero", 0.0)] + [(f"the {jd_ref} value", seconds) for jd_ref, seconds in mod.DELTA_T_REFERENCES]
    for label, seconds in constants:
        try:
            swe.set_delta_t_userdef(seconds / 86400.0)
            mod.panchanga_transitions(jd, jd + 1.0)
            failures.append(f"Delta T override equal to {label}: not refused")
        except Exception as error:  # noqa: BLE001
            if type(error).__name__ != "StaleProviderStateError" or "provider state: effective Delta T" not in str(error):
                failures.append(f"Delta T override equal to {label}: {type(error).__name__}, not the pre-check refusal")
            messages[f"Delta T override equal to {label}"] = str(error)
        finally:
            swe.set_delta_t_userdef(swe.DELTAT_AUTOMATIC)
        try:
            if signature(mod.panchanga_transitions(jd, jd + 1.0)) != untouched:
                failures.append(f"Delta T clean twin of {label}: differs from the untouched result")
        except Exception as error:  # noqa: BLE001
            failures.append(f"Delta T clean twin of {label}: refused ({type(error).__name__})")
    real_spp = mod.sidereal_planet_position
    for override in (True, False):               # the mid-request override, then its clean twin through the same hook
        calls = [0]

        def hooked(*a, **k):
            calls[0] += 1
            if override and calls[0] == 2:
                swe.set_delta_t_userdef(0.0)
            return real_spp(*a, **k)

        try:
            mod.sidereal_planet_position = hooked
            r = mod.panchanga_transitions(jd, jd + 1.0)
            if override:
                failures.append("Delta T override set during the request: not refused by the post-check")
            elif signature(r) != untouched:
                failures.append("Delta T clean twin of the mid-request override: differs from the untouched result")
        except Exception as error:  # noqa: BLE001
            if not override:
                failures.append(f"Delta T clean twin of the mid-request override: refused ({type(error).__name__})")
            elif type(error).__name__ != "StaleProviderStateError" or "changed during the request: effective Delta T" \
                    not in str(error):
                failures.append(f"Delta T override set during the request: {type(error).__name__}, not the post-check")
            else:
                messages["Delta T override set during the request"] = str(error)
        finally:
            mod.sidereal_planet_position = real_spp
            swe.set_delta_t_userdef(swe.DELTAT_AUTOMATIC)
    return failures


def check_h(mod):
    """Gate H: every refusal with its own class and message (s6, s10.5, s11.3, s11.11 as clarified)."""

    failures, messages = [], {}
    custom = CalculationProfile(name="custom_lahiri", ayanamsa_mode=swe.SIDM_LAHIRI, house_system=b"P", node_policy="mean")
    forged = CalculationProfile(name="parashari_lahiri", ayanamsa_mode=swe.SIDM_FAGAN_BRADLEY, house_system=b"P",
                                node_policy="mean")
    jd = 2451545.0
    cases = [
        ("non-finite t0", lambda: mod.panchanga_transitions(float("nan"), jd), "NonFiniteWindowError"),
        ("infinite t1", lambda: mod.panchanga_transitions(jd, float("inf")), "NonFiniteWindowError"),
        ("t1 == t0", lambda: mod.panchanga_transitions(jd, jd), "EmptyWindowError"),
        ("t1 < t0", lambda: mod.panchanga_transitions(jd, jd - 1), "EmptyWindowError"),
        ("over 40 days", lambda: mod.panchanga_transitions(jd, jd + 40.0001), "WindowTooLongError"),
        ("strict=False", lambda: mod.panchanga_transitions(jd, jd + 1, strict=False), "NonStrictRequestError"),
        ("uncertified profile", lambda: mod.panchanga_transitions(jd, jd + 1, custom), "UncertifiedProfileError"),
        ("forged profile name", lambda: mod.panchanga_transitions(jd, jd + 1, forged), "UncertifiedProfileError"),
        ("D_req below C", lambda: mod.panchanga_transitions(C_LO, C_LO + 1), "PreSearchCoverageError"),
        ("D_req above C", lambda: mod.panchanga_transitions(C_HI - 1, C_HI), "PreSearchCoverageError"),
    ]
    for label, call, want in cases:
        try:
            call()
            failures.append(f"{label}: not refused")
        except Exception as error:  # noqa: BLE001
            if type(error).__name__ != want:
                failures.append(f"{label}: {type(error).__name__} ({error}), not {want}")
            messages[label] = str(error)
    real = swe.get_tid_acc
    try:
        swe.get_tid_acc = lambda: -25.8
        mod.panchanga_transitions(jd, jd + 1)
        failures.append("stale tidal acceleration: not refused")
    except Exception as error:  # noqa: BLE001
        if type(error).__name__ != "StaleProviderStateError":
            failures.append(f"stale tidal acceleration: {type(error).__name__}")
        messages["stale state"] = str(error)
    finally:
        swe.get_tid_acc = real
    failures += check_h_delta_t(mod, messages)
    if len(set(messages.values())) != len(messages):
        failures.append("two refusals share a message")
    return failures, sorted(messages)


# ===================================================================================================== gate G (child processes)

CHILD = r'''
import importlib.util, json, math, os, sys
sys.path.insert(0, ROOT)
import swisseph as swe
from engine.astronomy import ephemeris as eph
from engine.astronomy.profile import PARASHARI_LAHIRI, KP_KRISHNAMURTI
spec = importlib.util.spec_from_file_location("ptchild", MODULE_PATH)
pt = importlib.util.module_from_spec(spec)
sys.modules["ptchild"] = pt
spec.loader.exec_module(pt)
pt.R_MIN.update({tuple(k.split("|")): v for k, v in RATES_MIN.items()})
pt.R_MAX.update({tuple(k.split("|")): v for k, v in RATES_MAX.items()})
def sig(r):
    parts = [r.sun_at_t0, r.moon_at_t0]
    for tl in (r.karana, r.tithi, r.yoga):
        parts.append((tl.index_at_t0, tl.classes_at_t0, tl.classes_at_end, tl.endpoint_in_band,
                      tuple((t.ordinal, t.old_index, t.new_index, t.lo, t.hi, t.band, t.envelope, t.flicker_observed)
                            for t in tl.transitions + tl.edge_bands)))
    return repr(tuple(parts))
def request(t0, t1, prof="parashari_lahiri"):
    p = PARASHARI_LAHIRI if prof == "parashari_lahiri" else KP_KRISHNAMURTI
    try:
        return {"ok": sig(pt.panchanga_transitions(t0, t1, p))}
    except Exception as e:
        return {"error": type(e).__name__, "message": str(e)}
def raw(t, body):
    try:
        v, f = swe.calc_ut(t, body, swe.FLG_SWIEPH | swe.FLG_SPEED)
        return repr((v, f))
    except Exception as e:
        return "error " + type(e).__name__
def fail_above():
    try: eph.calc_ut_checked(2597700.5, swe.MOON, swe.FLG_SWIEPH, strict=True)
    except eph.EphemerisFallbackError: pass
def fail_below():
    try: eph.calc_ut_checked(2378400.5, swe.MOON, swe.FLG_SWIEPH, strict=True)
    except eph.EphemerisFallbackError: pass
def g7_moshier(bodies, flags):
    def run():
        seen = []
        for b in bodies:
            v, f = swe.calc_ut(2451545.0, b, flags)
            seen.append([b, flags, 2451545.0, "returned", bool(f & swe.FLG_MOSEPH)])
        return seen
    return run
def g7_refused(body):
    flags = swe.FLG_SWIEPH | swe.FLG_SPEED
    def run():
        try:
            eph.calc_ut_checked(2300000.0, body, flags, strict=True)
        except eph.EphemerisFallbackError:
            return [[body, flags, 2300000.0, "refused", "EphemerisFallbackError"]]
        return [[body, flags, 2300000.0, "not refused", None]]
    return run
G7_HISTORIES = {
    "moshier sun": g7_moshier([swe.SUN], swe.FLG_MOSEPH),
    "moshier moon": g7_moshier([swe.MOON], swe.FLG_MOSEPH | swe.FLG_SPEED),
    "moshier mars": g7_moshier([swe.MARS], swe.FLG_MOSEPH),
    "moshier bodies 0-9": g7_moshier(list(range(10)), swe.FLG_MOSEPH | swe.FLG_SPEED),
    "refused strict sun": g7_refused(swe.SUN),
    "refused strict moon": g7_refused(swe.MOON),
}
def g7_open_files():
    return sorted(os.path.basename(swe.get_current_file_data(s)[0]) for s in range(5) if swe.get_current_file_data(s)[0])
def g7_histories(inst, restore_priming=False):
    res = {"r": {}, "witness": {}, "tid": {}, "files": {}}
    for name, h in G7_HISTORIES.items():
        rows, seen, tids, files = [], [], [], []
        for t in inst:
            eph.calc_ut_checked(2451545.0, swe.SUN, swe.FLG_SWIEPH)
            seen.append(h())
            tids.append(swe.get_tid_acc())
            files.append(g7_open_files())
            if restore_priming:   # the restored-priming twin: the component's own two priming calls, before the request
                eph.calc_ut_checked(pt.PRIMING_INSTANT, swe.SUN, swe.FLG_SWIEPH, strict=True)
                eph.calc_ut_checked(pt.PRIMING_INSTANT, swe.MOON, swe.FLG_SWIEPH, strict=True)
            rows.append(request(t, t + 1.0))
        res["r"][name], res["witness"][name], res["tid"][name], res["files"][name] = rows, seen, tids, files
    return res
HISTORIES_TT_CLOSE = {
    "tt moshier moon": lambda: swe.calc(2451545.0, swe.MOON, swe.FLG_MOSEPH | swe.FLG_SPEED),
    "tt moshier bodies 0-9": lambda: [swe.calc(2451545.0, b, swe.FLG_MOSEPH | swe.FLG_SPEED) for b in range(10)],
    "close": lambda: swe.close(),
    "close then tt moshier moon": lambda: (swe.close(), swe.calc(2451545.0, swe.MOON, swe.FLG_MOSEPH)),
    "delta t override reset to automatic": lambda: (swe.set_delta_t_userdef(0.0),
                                                    swe.set_delta_t_userdef(swe.DELTAT_AUTOMATIC)),
}
eph.initialize_ephemeris()
out = {}
exec(SCENARIO)
print("CHILD-RESULT " + json.dumps(out))
'''


def child(scenario, module_text=None, env_extra=None, env_remove=()):
    path = MODULE
    tmp = None
    if module_text is not None:
        tmp = tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8")
        tmp.write(module_text)
        tmp.close()
        path = Path(tmp.name)
    code = (CHILD.replace("ROOT)", f"{str(ROOT)!r})").replace("MODULE_PATH", repr(str(path)))
            .replace("RATES_MIN.items()", repr({"|".join(k): v for k, v in pt.R_MIN.items()}) + ".items()")
            .replace("RATES_MAX.items()", repr({"|".join(k): v for k, v in pt.R_MAX.items()}) + ".items()")
            .replace("exec(SCENARIO)", "exec(" + repr(scenario) + ")"))
    env = dict(os.environ)
    for key in env_remove:
        env.pop(key, None)
    env.update(env_extra or {})
    try:
        proc = subprocess.run([sys.executable, "-c", code], cwd=tempfile.gettempdir(), env=env, capture_output=True,
                              text=True, timeout=1800)
    finally:
        if tmp:
            os.unlink(tmp.name)
    lines = [x for x in proc.stdout.splitlines() if x.startswith("CHILD-RESULT ")]
    if proc.returncode != 0 or len(lines) != 1:   # a failed or ambiguous child is never used (CEO 8006559292 item 3)
        raise RuntimeError(f"child failed or ambiguous: exit {proc.returncode}, {len(lines)} result line(s): "
                           f"{proc.stderr[-2000:]}")
    out = json.loads(lines[0][len("CHILD-RESULT "):])
    if not isinstance(out, dict):
        raise RuntimeError("child result is not an object")
    return out


def altered_copy(directory, alter="sepl_18.se1"):
    for name in ("sepl_18.se1", "semo_18.se1", "seas_18.se1"):
        shutil.copyfile(ROOT / name, Path(directory) / name)
    if alter:
        target = Path(directory) / alter
        data = bytearray(target.read_bytes())
        data[-1] ^= 0x01
        target.write_bytes(bytes(data))


#: G-COV-8's exact shape (CEO 7992631413): these five histories, 10 windows under each of the two profiles.
G_COV7_INSTANTS = 40
# The six histories of ADR-0164 s11.7: exactly those of the committed probe's battery (scripts/gap1_provider_nonsmooth_probe.py
# s7), each witnessed in the child by body, flags, instant and outcome (CEO 8005387085: "verify the actual histories").
_J2000, _BELOW = 2451545.0, 2300000.0
_MOSHIER, _MOSHIER_SPEED, _STRICT = swe.FLG_MOSEPH, swe.FLG_MOSEPH | swe.FLG_SPEED, swe.FLG_SWIEPH | swe.FLG_SPEED
G_COV7_WITNESS = {
    "moshier sun": [[swe.SUN, _MOSHIER, _J2000, "returned", True]],
    "moshier moon": [[swe.MOON, _MOSHIER_SPEED, _J2000, "returned", True]],
    "moshier mars": [[swe.MARS, _MOSHIER, _J2000, "returned", True]],
    "moshier bodies 0-9": [[b, _MOSHIER_SPEED, _J2000, "returned", True] for b in range(10)],
    "refused strict sun": [[swe.SUN, _STRICT, _BELOW, "refused", "EphemerisFallbackError"]],
    "refused strict moon": [[swe.MOON, _STRICT, _BELOW, "refused", "EphemerisFallbackError"]],
}
G_COV7_HISTORIES = tuple(G_COV7_WITNESS)


def _finite_float(x):
    return type(x) is float and math.isfinite(x)


def _int(x):
    return type(x) is int


@functools.lru_cache(maxsize=4096)
def valid_signature(text):
    """A result signature as the child's `sig` writes it (CEO 8006559292 item 2): the Sun and the Moon at t0, six finite
    floats each, then three timelines, each (index, classes at t0, classes at the end, two endpoint flags, transitions),
    every transition (ordinal, old, new, lo, hi, band, envelope, flicker) with finite floats. Anything else is malformed.
    Comparison stays bit-exact on the text."""

    if type(text) is not str:
        return False
    try:
        v = ast.literal_eval(text)
    except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError):
        return False
    if type(v) is not tuple or len(v) != 5:
        return False
    if not all(type(b) is tuple and len(b) == 6 and all(_finite_float(x) for x in b) for b in v[:2]):
        return False
    pair = lambda x: type(x) is tuple and len(x) == 2 and all(_finite_float(y) for y in x)  # noqa: E731
    for tl in v[2:]:
        if type(tl) is not tuple or len(tl) != 5 or not _int(tl[0]):
            return False
        if not all(type(c) is tuple and all(_int(y) for y in c) for c in tl[1:3]):
            return False
        if not (type(tl[3]) is tuple and len(tl[3]) == 2 and all(type(y) is bool for y in tl[3])):
            return False
        if type(tl[4]) is not tuple:
            return False
        for t in tl[4]:
            if not (type(t) is tuple and len(t) == 8 and all(_int(y) for y in t[:3]) and _finite_float(t[3])
                    and _finite_float(t[4]) and pair(t[5]) and pair(t[6]) and type(t[7]) is bool):
                return False
    return True


def _successful(row):
    """A successful result with valid success evidence (a well-formed signature; CEO 8006559292 item 2)."""

    return isinstance(row, dict) and set(row) == {"ok"} and valid_signature(row["ok"])


_DT_PART = re.compile(r"effective Delta T at JD (?P<jd>[0-9]+\.[0-9]+) is (?P<got>\S+) s, not (?P<exp>\S+) s")


def measured_delta_t_refusal(row, context="provider state"):
    """True only for the Delta T pre-check's specified MEASURED discrepancy (CEO 8006559292 item 1): a
    StaleProviderStateError whose message is `context: ` followed only by readings at reference dates, in reference
    order and each at most once, every reading finite and differing from its pin by more than the tolerance. An
    unreadable read, a nonfinite reading, or any other text never qualifies."""

    if not _typed_refusal(row) or row["error"] != "StaleProviderStateError":
        return False
    prefix = context + ": "
    if not row["message"].startswith(prefix):
        return False
    refs = {str(jd): (k, exp) for k, (jd, exp) in enumerate(pt.DELTA_T_REFERENCES)}
    order = []
    for part in row["message"][len(prefix):].split("; "):
        m = _DT_PART.fullmatch(part)
        if not m or m["jd"] not in refs:
            return False
        k, exp = refs[m["jd"]]
        if m["exp"] != repr(exp):
            return False
        try:
            got = float(m["got"])
        except ValueError:
            return False
        if not math.isfinite(got) or abs(got - exp) <= pt.DELTA_T_TOLERANCE_S:
            return False
        order.append(k)
    return bool(order) and order == sorted(set(order))


def _same_typed(a, b):
    """Equal in value AND type, recursively (True is not 1; 2451545.0 is not 2451545)."""

    if type(a) is not type(b):
        return False
    if type(a) in (list, tuple):
        return len(a) == len(b) and all(_same_typed(x, y) for x, y in zip(a, b))
    return a == b


def _typed_refusal(row):
    return (isinstance(row, dict) and set(row) == {"error", "message"} and isinstance(row["error"], str)
            and isinstance(row["message"], str))


def gcov7_ran(witness):
    """How many of the 40 positions each history ran exactly as specified (CEO 8006559292 item 3): the witness must have
    exactly the six history keys and exactly 40 entries per history, each equal in value and type to the specification
    at its own position. Otherwise that history counts as not run (None)."""

    if not isinstance(witness, dict) or sorted(witness) != sorted(G_COV7_HISTORIES):
        return {}
    out = {}
    for name in G_COV7_HISTORIES:
        seen = witness[name]
        if type(seen) is not list or len(seen) != G_COV7_INSTANTS:
            out[name] = None
            continue
        out[name] = sum(1 for w in seen if _same_typed(w, G_COV7_WITNESS[name]))
    return out


def gcov7_judgement(fresh, after, ran):
    """G-COV-7's judgement, exact (ADR-0164 s11.11 applied literally; CEO 8004759839). Returns (evidence problems,
    mismatches). The evidence must be complete before anything is compared: 40 successful fresh rows; exactly the six
    histories; each history ran 40 times as witnessed (body, flags, instant, outcome; a refused-strict history only when
    its strict call was refused); each history has 40 successful first results. A mismatch is a successful first result
    that differs from the fresh row at the same seeded position. Missing, extra, malformed or refused evidence is an
    evidence problem: it fails the check and is never a mismatch."""

    n = G_COV7_INSTANTS
    problems, mismatches = [], []
    if not isinstance(fresh, list) or len(fresh) != n:
        problems.append(f"fresh: {len(fresh) if isinstance(fresh, list) else 'no'} rows, not {n}")
        fresh_ok = False
    else:
        bad = sum(1 for x in fresh if not _successful(x))
        if bad:
            problems.append(f"fresh: {bad} of {n} requests refused or malformed")
        fresh_ok = not bad
    if not isinstance(after, dict) or sorted(after) != sorted(G_COV7_HISTORIES):
        problems.append(f"the histories are not exactly the {len(G_COV7_HISTORIES)} of G-COV-7: "
                        f"{sorted(after) if isinstance(after, dict) else 'none'}"[:160])
    for name in G_COV7_HISTORIES:
        count = ran.get(name) if isinstance(ran, dict) else None
        if count != n or isinstance(count, bool):
            problems.append(f"{name}: the history ran as specified {count if isinstance(count, int) else 'no'} of {n} times")
        rows = after.get(name) if isinstance(after, dict) else None
        if not isinstance(rows, list) or len(rows) != n:
            problems.append(f"{name}: {len(rows) if isinstance(rows, list) else 'no'} rows, not {n}")
            continue
        bad = sum(1 for x in rows if not _successful(x))
        if bad:
            problems.append(f"{name}: {bad} of {n} first results refused or malformed")
        if fresh_ok:
            differ = sum(1 for a, b in zip(rows, fresh) if _successful(a) and a != b)
            if differ:
                mismatches.append(f"{name}: {differ} of {n} successful first results differ from a fresh process")
    return problems, mismatches


def gcov7_instants():
    rng = seeded("PANCHANGA_TRANSITION_V1 G-COV-7")
    return [round(rng.uniform(C_LO + 1.0, C_HI - 3.0), 6) for _ in range(G_COV7_INSTANTS)]


def gcov7_collect(mod_text=None, restore_priming=False, fresh=True):
    """G-COV-7's raw evidence from real child processes: the fresh rows (optional) and, for each witnessed history at
    each of the 40 seeded instants, the first result, the witness, and the tidal setting and open files after the
    history. With `restore_priming`, the component's own two priming calls run after the history, before the request.
    A child that fails returns {"error": its type}."""

    inst = gcov7_instants()
    try:
        ev = {}
        if fresh:
            ev["fresh"] = child(f"out['r'] = [request(t, t + 1.0) for t in {inst!r}]\n", mod_text).get("r")
        ev.update(child(f"out.update(g7_histories({inst!r}, {bool(restore_priming)!r}))\n", mod_text))
    except Exception as error:  # noqa: BLE001 - a child that did not run is missing evidence, never a pass or a kill
        return {"error": type(error).__name__}
    return ev


def gcov7_run(mod_text=None):
    """G-COV-7 on one module text: (evidence problems, mismatches)."""

    ev = gcov7_collect(mod_text)
    if "error" in ev:
        return [f"G-COV-7 evidence could not be collected ({ev['error']})"], []
    return gcov7_judgement(ev.get("fresh"), ev.get("r"), gcov7_ran(ev.get("witness")))


# The expected guard refusal (ADR-0164 s11.11's mechanism): the Delta T pre-check's measured discrepancy, as recognised by
# measured_delta_t_refusal (CEO 8006559292 item 1).


def _history_block_problems(label, ev, with_tid):
    """Completeness of one witnessed-history block (six histories x 40 well-formed rows, every history run as
    specified, and with `with_tid` 40 finite tidal settings each)."""

    n = G_COV7_INSTANTS
    if not isinstance(ev, dict) or "error" in ev:
        return [f"{label}: evidence could not be collected ({ev.get('error') if isinstance(ev, dict) else 'none'})"]
    problems = []
    rows, ran, tid = ev.get("r"), gcov7_ran(ev.get("witness")), ev.get("tid")
    if not isinstance(rows, dict) or sorted(rows) != sorted(G_COV7_HISTORIES):
        return [f"{label}: the histories are not exactly the six of G-COV-7"]
    for key in ("witness", "tid", "files"):   # exact history keys in every record (CEO 8006559292 item 3)
        if key == "tid" and not with_tid:
            continue
        rec = ev.get(key)
        if not isinstance(rec, dict) or sorted(rec) != sorted(G_COV7_HISTORIES):
            problems.append(f"{label}: the {key} record does not have exactly the six history keys")
    files = ev.get("files")
    for name in G_COV7_HISTORIES:
        f = files.get(name) if isinstance(files, dict) else None
        if not (type(f) is list and len(f) == n and all(type(x) is list and all(type(y) is str for y in x) for x in f)):
            problems.append(f"{label}: {name}: no complete open-files witness")
    for name in G_COV7_HISTORIES:
        r = rows.get(name)
        if not isinstance(r, list) or len(r) != n or not all(_successful(x) or _typed_refusal(x) for x in r):
            problems.append(f"{label}: {name}: not {n} well-formed rows")
        if ran.get(name) != n:
            problems.append(f"{label}: {name}: the history ran as specified {ran.get(name)} of {n} times (missing witness)")
        if with_tid:
            t = tid.get(name) if isinstance(tid, dict) else None
            if not (type(t) is list and len(t) == n and all(_finite_float(x) for x in t)):
                problems.append(f"{label}: {name}: no complete tidal-setting witness")
    return problems


def m17_score(prod, m17, twin):
    """M17's score (CEO 8005387085, qualified Option 1, ratified by the owner; effective once recorded as an ADR).

    Requires complete, valid evidence before anything is scored: production passes G-COV-7 exactly (40 successful fresh
    rows, 6 x 40 successful matching first results, every history witnessed); M17's own fresh rows and history block
    are complete and well formed; the restored-priming twin block is complete. Then, per history and instant:
    - value difference: M17's first result succeeds and differs from the fresh row (a genuine mismatch);
    - credited loss (a history-dependent loss of a required result): M17 succeeds on the matched clean input, the normal
      component succeeds and matches after the witnessed history, M17's request alone returns the expected guard
      refusal caused by missing priming (measured_delta_t_refusal, with the stale tidal setting witnessed before the
      request), and the restored-priming twin succeeds and equals the fresh row;
    - typed refusal: any other refusal (identity, arbitrary exception, failed clean twin or failed causation): no credit;
    - match: M17 succeeds and equals the fresh row.
    Killed only on valid evidence with at least one value difference or credited loss."""

    n = G_COV7_INSTANTS
    problems = []
    if not isinstance(prod, dict) or "error" in prod:
        problems.append("production: evidence could not be collected")
    else:
        p, mm = gcov7_judgement(prod.get("fresh"), prod.get("r"), gcov7_ran(prod.get("witness")))
        problems += [f"production: {x}" for x in p + mm]
    mf = m17.get("fresh") if isinstance(m17, dict) else None
    if not (isinstance(mf, list) and len(mf) == n and all(_successful(x) or _typed_refusal(x) for x in mf)):
        problems.append(f"M17: not {n} well-formed fresh rows")
    problems += _history_block_problems("M17", m17, with_tid=True)
    problems += _history_block_problems("restored-priming twin", twin, with_tid=False)
    if problems:
        return {"valid": False, "killed": False, "problems": problems[:10], "tally": None,
                "by": f"NOT KILLED: invalid or incomplete evidence: {problems[0]}"[:160]}
    pf, pr = prod["fresh"], prod["r"]
    tally = {name: {"match": 0, "value_difference": 0, "credited_loss": 0, "typed_refusal": 0}
             for name in G_COV7_HISTORIES}
    refusals = {}
    for name in G_COV7_HISTORIES:
        for i in range(n):
            row, tw = m17["r"][name][i], twin["r"][name][i]
            if _successful(row):
                tally[name]["match" if row == pf[i] else "value_difference"] += 1
                continue
            credited = (measured_delta_t_refusal(row)          # the specified measured discrepancy only (8006559292)
                        and m17["tid"][name][i] != pt.PINNED_TID_ACC and _successful(mf[i])
                        and pr[name][i] == pf[i] and _successful(tw) and tw == pf[i])
            tally[name]["credited_loss" if credited else "typed_refusal"] += 1
            if not credited:
                key = f"{row['error']}: {row['message'][:70]}"
                refusals[key] = refusals.get(key, 0) + 1
    diffs = sum(t["value_difference"] for t in tally.values())
    credit = sum(t["credited_loss"] for t in tally.values())
    killed = bool(diffs or credit)
    if diffs:
        by = f"value difference: {diffs} of {n * len(G_COV7_HISTORIES)} first results differ from a fresh process"
    elif credit:
        by = (f"history-dependent loss of a required result (credited separately, CEO 8005387085): {credit} of "
              f"{n * len(G_COV7_HISTORIES)} cases; uncredited typed refusals: {sum(refusals.values())}")
    else:
        by = "NOT KILLED: no value difference and no credited loss"
    return {"valid": True, "killed": killed, "by": by[:160], "problems": [], "tally": tally,
            "uncredited_refusals": refusals}


def m17_verdict(mod_text):
    """M17 through G-COV-7 (Gate I): production evidence, M17's evidence and M17's restored-priming twin, scored by
    m17_score. Value differences, credited losses, typed refusals and invalid runs are reported separately."""

    score = m17_score(gcov7_collect(None), gcov7_collect(mod_text), gcov7_collect(mod_text, restore_priming=True,
                                                                                 fresh=False))
    return {"killed": score["killed"], "by": score["by"], "scoring": {k: v for k, v in score.items() if k != "by"}}


G_COV8_HISTORIES = ("tt moshier moon", "tt moshier bodies 0-9", "close", "close then tt moshier moon",
                    "delta t override reset to automatic")
G_COV8_WINDOWS = 10
G_COV8_PROFILES = ("parashari_lahiri", "kp_krishnamurti")


def gcov8_failures(fresh, after, neg, n_refs):
    """G-COV-8's judgement, exact: 20 fresh accepted rows; exactly the five histories, each with 20 rows equal to the
    fresh rows in order; and the full Delta T battery (zero and each reference value, under both profiles: the override
    refused by the pre-check, its clean twin equal to the fresh row). Anything missing, empty, truncated or extra fails."""

    n = G_COV8_WINDOWS * len(G_COV8_PROFILES)
    f = []
    fresh_ok = isinstance(fresh, list) and len(fresh) == n
    if not fresh_ok:
        f.append(f"fresh: {len(fresh) if isinstance(fresh, list) else 'no'} rows, not {n}")
    elif any(not _successful(x) for x in fresh):        # valid success evidence (CEO 8006559292 item 2)
        f.append("a fresh-process request refused or malformed")
    if not isinstance(after, dict) or sorted(after) != sorted(G_COV8_HISTORIES):
        f.append(f"the histories are not exactly the {len(G_COV8_HISTORIES)} of G-COV-8: "
                 f"{sorted(after) if isinstance(after, dict) else 'none'}"[:160])
    for name in G_COV8_HISTORIES:
        rows = after.get(name) if isinstance(after, dict) else None
        if not isinstance(rows, list) or len(rows) != n:
            f.append(f"{name}: {len(rows) if isinstance(rows, list) else 'no'} rows, not {n}")
            continue
        differ = sum(1 for a, b in zip(rows, fresh) if a != b) if fresh_ok else n
        if differ:
            f.append(f"{name}: {differ} of {n} first results differ from a fresh process")
    want = 4 * (1 + n_refs)
    if not isinstance(neg, list) or len(neg) != want:
        f.append(f"the Delta T battery has {len(neg) if isinstance(neg, list) else 'no'} rows, not {want}")
        return f
    for k, row in enumerate(neg):
        p = (k // 2) % 2
        if k % 2 == 0 and not measured_delta_t_refusal(row):   # the measured discrepancy only (8006559292 item 1)
            f.append(f"a Delta T override (case {k // 4}, {G_COV8_PROFILES[p]}) was not refused with the measured "
                     f"Delta T discrepancy: {str(row)[:80]}")
        if k % 2 == 1 and not (fresh_ok and row == fresh[p * G_COV8_WINDOWS]):
            f.append(f"the clean twin of Delta T case {k // 4} ({G_COV8_PROFILES[p]}) differs from the fresh result")
    return f


def gate_g(mod_text=None, only=None):
    """G-COV-1 to G-COV-8 (ADR-0163 s6.5, s6.8; ADR-0164 s10.9, s11.11 as clarified). Returns {check: failures}."""

    results = {}
    jd = 2451545.0
    inst = [C_LO, C_LO + 0.5, 2420000.25, jd, 2500000.75, C_HI - 0.5, C_HI]
    if only is None or "G-COV-1" in only:
        f = []
        try:
            ident = pt._identity_before()
            pins = {line.split()[-1]: line.split()[0] for line in (ROOT / "CHECKSUMS.sha256").read_text().split("\n") if line.strip()}
            for name, rec in ident["files"].items():
                if rec["sha256"] != pins[name] or rec["sha256"] != hashlib.sha256((ROOT / name).read_bytes()).hexdigest():
                    f.append(f"{name}: identity hash differs")
        except Exception as error:  # noqa: BLE001
            f.append(f"identity checks raised {type(error).__name__}: {error}")
        results["G-COV-1"] = f
    if only is None or "G-COV-2" in only:
        scen = (f"inst = {inst!r}\n"
                "for h in ('none', 'above', 'below'):\n"
                "    if h == 'above': fail_above()\n"
                "    if h == 'below': fail_below()\n"
                "    out[h] = [raw(t, b) for t in inst for b in (swe.SUN, swe.MOON)]\n")
        r = child(scen)
        f = []
        if not (r["none"] == r["above"] == r["below"]):
            f.append("the Sun and Moon at the supported edges differ across histories")
        for x in r["none"]:
            if x.startswith("error") or not int(x.rsplit(",", 1)[1].strip(" )")) & swe.FLG_SWIEPH:
                f.append(f"not Swiss Ephemeris: {x[:60]}")
        results["G-COV-2"] = f
    if only is None or "G-COV-3" in only:
        f = []
        for label, call, want in (("lower", lambda: pt.panchanga_transitions(C_LO + 0.0001, C_LO + 1), "below"),
                                  ("upper", lambda: pt.panchanga_transitions(C_HI - 1, C_HI - 0.0001), "above")):
            try:
                call()
                f.append(f"D_req crossing the {label} edge accepted")
            except pt.PreSearchCoverageError as error:
                if want not in str(error):
                    f.append(f"{label}: message {error}")
        f += [x for x in check_synthetic(pt) if "supported range" in x]
        results["G-COV-3"] = f
    if only is None or "G-COV-4" in only:
        # A guard using the header end admits instants the after-failure history refuses (ADR-0163 s3).
        r = child("fail_above()\nout['probe'] = [raw(t, swe.MOON) for t in (2597645.5, 2597650.5)]\n"
                  "out['strict'] = []\n"
                  "for t in (2597645.5, 2597650.5):\n"
                  "    fail_above()\n"
                  "    try: eph.calc_ut_checked(t, swe.MOON, swe.FLG_SWIEPH, strict=True); out['strict'].append('ok')\n"
                  "    except eph.EphemerisFallbackError: out['strict'].append('refused')\n")
        mutant_hi = 2597651.35
        admitted_by_mutant = [t for t in (2597645.5, 2597650.5) if t <= mutant_hi]
        admitted_by_real = [t for t in (2597645.5, 2597650.5) if t <= C_HI]
        f = []
        if not (admitted_by_mutant and "refused" in r["strict"]):
            f.append(f"the header-end mutant is not killed: {r}")
        if admitted_by_real:
            f.append("the real guard admits a history-dependent instant")
        results["G-COV-4"] = f
    with tempfile.TemporaryDirectory() as altered, tempfile.TemporaryDirectory() as empty:
        altered_copy(altered)
        if only is None or "G-COV-5" in only or "G-COV-6" in only:
            r = child("out['r'] = request(2451545.0, 2451546.0)\n", mod_text, env_extra={"SE_EPHE_PATH": altered})
            f = [] if r["r"].get("error") == "ProviderIdentityError" else [f"a byte-altered file was not refused: {r['r']}"]
            results["G-COV-5"] = f
        if only is None or "G-COV-6" in only:
            f = list(results.get("G-COV-5", []))
            r = child("out['r'] = request(2451545.0, 2451546.0)\n", mod_text, env_extra={"SE_EPHE_PATH": empty})
            if r["r"].get("error") != "EphemerisFallbackError":
                f.append(f"SE_EPHE_PATH naming an empty directory: {r['r']}")
            r = child(f"out['a'] = request(2451545.0, 2451546.0)\nswe.set_ephe_path({altered!r})\n"
                      "out['b'] = request(2451547.0, 2451548.0)\n", mod_text, env_remove=("SE_EPHE_PATH",))
            if "ok" not in r["a"] or r["b"].get("error") != "ProviderIdentityError":
                f.append(f"a third-party set_ephe_path between requests: {r}")
            scen = ("import tempfile\nreqs = [(2451545.3, 2451560.3), (2400000.7, 2400010.7), (2550000.1, 2550005.1)]\n"
                    "out['fresh'] = [request(*q) for q in reqs]\n"
                    "with tempfile.TemporaryDirectory() as e:\n"
                    "    swe.set_ephe_path(e); swe.calc_ut(2451545.0, swe.SUN, swe.FLG_SWIEPH); eph.initialize_ephemeris(force=True)\n"
                    "out['tier0'] = [request(*q) for q in reqs]\n"
                    "with tempfile.TemporaryDirectory() as e:\n"
                    "    swe.set_ephe_path(e)\n"
                    "eph.initialize_ephemeris(force=True)\n"
                    "out['rb'] = [request(*q) for q in reqs]\n"
                    "fail_above()\n"
                    "out['ra'] = [request(*q) for q in reqs]\n")
            r = child(scen, mod_text, env_remove=("SE_EPHE_PATH",))
            if not (r["fresh"] == r["tier0"] == r["rb"] == r["ra"]) or any("ok" not in x for x in r["fresh"]):
                f.append("outputs differ across process histories (order dependence)")
            r = child("out['r'] = request(2451545.0, 2451546.0)\n", mod_text, env_extra={"SE_EPHE_PATH": str(ROOT)})
            if "ok" not in r["r"]:
                f.append(f"SE_EPHE_PATH naming the pinned files: {r['r']}")
            results["G-COV-6"] = f
    if only is None or "G-COV-7" in only:
        problems, mismatches = gcov7_run(mod_text)     # exact (CEO 8004759839): evidence problems, then mismatches
        results["G-COV-7"] = problems + mismatches
    if only is None or "G-COV-8" in only:
        # CEO 7989883940: on real candidate requests under BOTH profiles, the first result after TT Moshier calls and
        # after swe.close() is bit-identical to a fresh process's; in a fresh process a user-defined Delta T (zero, or a
        # constant equal to any one reference value) is refused under both profiles, and its clean twin (the override
        # reset to automatic) is accepted and equals the fresh result.
        rng = seeded("PANCHANGA_TRANSITION_V1 G-COV-8")
        inst8 = [round(rng.uniform(C_LO + 1.0, C_HI - 3.0), 6) for _ in range(G_COV8_WINDOWS)]
        profs = G_COV8_PROFILES
        fresh = child(f"out['r'] = [request(t, t + 1.0, p) for p in {profs!r} for t in {inst8!r}]\n", mod_text)["r"]
        scen = (f"inst = {inst8!r}\nprofs = {profs!r}\nout['r'] = {{}}\n"
                "for name, h in HISTORIES_TT_CLOSE.items():\n"
                "    rows = []\n"
                "    for p in profs:\n"
                "        for t in inst:\n"
                "            eph.calc_ut_checked(2451545.0, swe.SUN, swe.FLG_SWIEPH); h(); rows.append(request(t, t + 1.0, p))\n"
                "    out['r'][name] = rows\n"
                "out['neg'] = []\n"
                "for v in [0.0] + [s for _j, s in pt.DELTA_T_REFERENCES]:\n"
                "    for p in profs:\n"
                "        swe.set_delta_t_userdef(v / 86400.0)\n"
                "        out['neg'].append(request(inst[0], inst[0] + 1.0, p))\n"
                "        swe.set_delta_t_userdef(swe.DELTAT_AUTOMATIC)\n"
                "        out['neg'].append(request(inst[0], inst[0] + 1.0, p))\n")
        r = child(scen, mod_text)
        results["G-COV-8"] = gcov8_failures(fresh, r.get("r"), r.get("neg"), len(pt.DELTA_T_REFERENCES))
    return results


# ===================================================================================================== gate I (mutants)


MUTANTS = {
    "M1": [("        members = [make(n, False) for n, (j, lo, hi) in enumerate(found) if t0 <= hi < t1]",
            "        members = [make(n, False) for n, (j, lo, hi) in enumerate(found) if t0 <= hi < t1][1:]")],
    "M2": [("                kind=cls, ordinal=j, old_index=(j - 1) % count + 1, new_index=j % count + 1, lo=lo, hi=hi,",
            "                kind=cls, ordinal=j, old_index=(j - 1) % count + 1, new_index=j % count + 1, lo=lo,"
            " hi=hi + (3 * tau if n == 1 else 0.0),")],
    "M3": [("GRID_STEP_DAYS = 0.5 ", "GRID_STEP_DAYS = 30.0 ")],
    "M4": [("            s_raw=normalize_longitude(sun_lon + moon_lon),",
            "            s_raw=normalize_longitude(sun_lon + moon_lon + 2 * swe.get_ayanamsa_ut(t)),"),
           ("            yoga=yoga_index(sun_lon, moon_lon),",
            "            yoga=yoga_index(sun_lon + swe.get_ayanamsa_ut(t), moon_lon + swe.get_ayanamsa_ut(t)),")],
    "M5": [('    members = [to_tithi(t, False) for t in karana["members"] if t.new_index % 2 == 1]',
            '    members = [to_tithi(t, False) for t in karana["members"] if t.new_index % 2 == 0]'),
           ('    edges = [to_tithi(t, True) for t in karana["edges"] if t.new_index % 2 == 1]',
            '    edges = [to_tithi(t, True) for t in karana["edges"] if t.new_index % 2 == 0]')],
    "M6": [("                lo, hi = self.locate(fn, j, self.grid[i], self.grid[i + 1], gvals)\n",
            "                if j % _FUNCTIONS[fn][3] == 0:\n                    continue\n"
            "                lo, hi = self.locate(fn, j, self.grid[i], self.grid[i + 1], gvals)\n")],
    "M7": [("    if strict is not True:\n", "    if False:\n")],
    "M8": [("    _pre_search_guard(t0, t1, margin)\n", "    pass\n")],
    "M9": [("                band=bands[n], envelope=(hi - tau, hi + tau), tau=tau, flicker_observed=flicker[n],",
            "                band=bands[n], envelope=(max(hi - tau, SUPPORT_LO), min(hi + tau, SUPPORT_HI)), tau=tau,"
            " flicker_observed=flicker[n],")],
    "M10": [("                band=bands[n], envelope=(hi - tau, hi + tau), tau=tau, flicker_observed=flicker[n],",
             "                band=bands[n], envelope=(hi - (lt := (EPS_REF_DEG + 2.0 * A_DEG) / abs(self.sample(hi).moon[3]"
             " - self.sample(hi).sun[3]) + ULP), hi + lt), tau=lt, flicker_observed=flicker[n],")],
    "M12": [("        members = [make(n, False) for n, (j, lo, hi) in enumerate(found) if t0 <= hi < t1]",
             "        members = [make(n, False) for n, (j, lo, hi) in enumerate(found) if t0 < hi <= t1]")],
    "M13": [("        sha = _sha256(path)\n", "        sha = PINNED_FILES[name][0]\n")],
    "M14": [("            if k >= j:\n                hi = x\n", "            if k == j:\n                hi = x\n")],
    "M15": [("        sha = _sha256(path)\n",
             "        sha = _sha256(os.path.join(__import__('engine.astronomy.ephemeris', fromlist=['x'])._initialized_path,"
             " name))\n")],
    "M17": [("    calc_ut_checked(PRIMING_INSTANT, swe.SUN, swe.FLG_SWIEPH, strict=True)\n"
             "    calc_ut_checked(PRIMING_INSTANT, swe.MOON, swe.FLG_SWIEPH, strict=True)\n"
             "    tid = swe.get_tid_acc()\n"
             "    if tid != PINNED_TID_ACC:\n"
             "        calc_ut_checked(PRIMING_INSTANT, swe.SUN, swe.FLG_SWIEPH, strict=True)\n"
             "        tid = swe.get_tid_acc()\n"
             "        if tid != PINNED_TID_ACC:\n"
             "            raise StaleProviderStateError(f\"provider state: tidal acceleration {tid}, not {PINNED_TID_ACC}, "
             "after priming\")\n",
             "    tid = swe.get_tid_acc()\n"),
            ("    tid = swe.get_tid_acc()\n    if tid != PINNED_TID_ACC:\n        raise StaleProviderStateError(f\"provider state"
             " changed during the request",
             "    tid = swe.get_tid_acc()\n    if False:\n        raise StaleProviderStateError(f\"provider state"
             " changed during the request")],
    "M19": [("        edges = [make(n, True) for n, (j, lo, hi) in enumerate(found)\n"
             "                 if not t0 <= hi < t1 and bands[n][0] < t1 and bands[n][1] >= t0]",
             "        edges = []")],
    # CEO 7989883940: the effective Delta T guard removed (the guard-removal control), reduced to one reference date
    # (the single-date check that accepts a constant equal to its own expected value), and its post-check removed.
    "M20": [("    delta_t = _effective_delta_t(\"provider state\")\n",
             "    delta_t = [s for _j, s in DELTA_T_REFERENCES]\n"),
            ("    _effective_delta_t(\"provider state changed during the request\")\n", "    pass\n")],
    "M21": [("    for jd, expected in DELTA_T_REFERENCES:\n        try:\n",
             "    for jd, expected in DELTA_T_REFERENCES[-1:]:\n        try:\n")],
    "M22": [("    _effective_delta_t(\"provider state changed during the request\")\n", "    pass\n")],
}


def gate_i(ctx):
    """Gate I: M1 to M22, each killed by the check named for it; M11, M16 and M18 are mutants of Gate F's procedures."""

    subset = ctx["windows"][:3]
    sweeps = ctx["sweeps"]
    rates = ctx["rates"]
    out = {}

    def runs_of(mod):
        return run_engine(mod, subset)

    def text_of(name):
        text = SOURCE
        for old, new in MUTANTS[name]:
            if text.count(old) != 1:
                raise RuntimeError(f"{name}: anchor not unique: {old[:60]!r}")
            text = text.replace(old, new)
        return text

    killers = {
        "M1": lambda m: check_b(m, runs_of(m), sweeps, True)[0],
        "M2": lambda m: check_a(m, runs_of(m), rates, True),
        "M3": lambda m: check_b(m, runs_of(m), sweeps, True)[0],
        "M4": lambda m: check_b(m, runs_of(m), sweeps, True)[0] or check_d(m, runs_of(m), True)[0],
        "M5": lambda m: check_b(m, runs_of(m), sweeps, True)[0],
        "M6": lambda m: check_b(m, runs_of(m), sweeps, True)[0],
        "M7": lambda m: check_h(m)[0],
        "M8": lambda m: check_h(m)[0],
        "M9": lambda m: check_synthetic(m),
        "M10": lambda m: check_k(m, runs_of(m), rates, ctx["gate_f"]),
        "M12": lambda m: check_a_endpoints(m, runs_of(m), True) or check_synthetic(m),
        "M14": lambda m: check_synthetic(m),
        "M19": lambda m: check_a_endpoints(m, runs_of(m), True),
        "M20": lambda m: check_h(m)[0],
        "M21": lambda m: check_h(m)[0],
        "M22": lambda m: check_h(m)[0],
    }
    for name, killer in killers.items():
        try:
            failures = killer(variant(MUTANTS[name]))
        except Exception as error:  # noqa: BLE001 - a crash in the check is a rejection
            failures = [f"raised {type(error).__name__}: {error}"]
        out[name] = {"killed": bool(failures), "by": (failures or ["NOT KILLED"])[0][:160]}
    for name, check in (("M13", "G-COV-5"), ("M15", "G-COV-6")):
        res = gate_g(text_of(name), only={check})
        failures = res[check]
        out[name] = {"killed": bool(failures), "by": (failures or ["NOT KILLED"])[0][:160]}
    out["M17"] = m17_verdict(text_of("M17"))
    out["M11"] = {"killed": ctx["gate_f"]["M11_control"]["M11_killed"], "by": "Gate F's M11 control (the CEO's synthetic)"}
    out["M16"] = {"killed": ctx["gate_f"]["monitor_controls"]["M16_killed"], "by": "Gate F's monitor control (injected jump)"}
    m18 = census(pair_light_time="sun", ks=[0, 170])
    out["M18"] = {"killed": bool(m18["failures"]), "by": (m18["failures"] or ["NOT KILLED"])[0][:160]}
    return dict(sorted(out.items(), key=lambda kv: int(kv[0][1:])))


# ===================================================================================================== gate J


GATE_J_BASE = "f920f14e4eb1f71203cf89aa71aa767a270aac07"
GATE_J_CONSUMED = ("engine/astrology/panchanga.py", "engine/astrology/longitude_utils.py", "engine/astrology/nakshatra.py",
                   "engine/astronomy/sidereal_planets.py", "engine/astronomy/ephemeris.py", "engine/astronomy/profile.py",
                   "engine/astronomy/rise_set.py", "engine/models/sidereal_planet_position.py", "engine/models/ayanamsa.py",
                   "engine/models/planet_position.py", "sepl_18.se1", "semo_18.se1", "seas_18.se1", "CHECKSUMS.sha256")


def _git(root, *args, stdin=None):
    return subprocess.run(["git", "-C", str(root), *args], input=stdin, capture_output=True, text=True, check=True).stdout


def tree_entries(root, rev):
    """{path: (mode, blob)} of a committed tree: never the working copy."""

    out = {}
    for line in _git(root, "ls-tree", "-r", rev).splitlines():
        meta, path = line.split("\t", 1)
        mode, _kind, oid = meta.split()
        out[path] = (mode, oid)
    return out


#: The approved count reconciliation's own files (strict Option A, CEO disposition 7980775960 and the owner's approval):
#: the verifier, whose pins define the change, and the inventory whose raw SHA-256 it pins.
RECONCILIATION_FILES = ("scripts/verify_count_reconciliation.py", "scripts/count_inventory.json")


def gate_j(root=None, base=GATE_J_BASE, consumed=GATE_J_CONSUMED, inventory=None):
    """Gate J (CEO 7962708964 item 1), two independent parts; both must pass.

    J1, pristine inputs, read from the COMMITTED tree at HEAD (never from the working copy, which the earlier runners in
    the same job regenerate):
    - the consumed certified files and every certifier that exists at f920f14 must equal f920f14's blobs and modes, and
      on disk, where no runner regenerates them, must equal HEAD;
    - every certified artifact and rendered report that exists at f920f14 is under the strict standing rule of the
      approved count reconciliation (verify_count_reconciliation.standing): present with its base mode, byte-identical
      to f920f14 with exactly its one inventoried line substituted 265 -> 267 (all 65), or byte-identical to f920f14 if
      not inventoried. New evidence paths are separately governed (J2 and their own certification);
    - the reconciliation's pins are those of its verifier: the base must be the pinned f920f14, the inventory is read
      from HEAD and must hash to the pinned SHA-256, and the verifier and the inventory on disk must equal HEAD.
    `inventory` ({path: entry}) is for this gate's tests in a synthetic repository only, where the pinned base cannot
    exist; certify() never passes it.
    J2, regenerated drift: every tracked evidence file, as regenerated in this job, against HEAD through
    check_artifact_drift's own comparison, outside its VOLATILE fields only (no other exemption). Unchanged."""

    import check_artifact_drift as drift
    import verify_count_reconciliation as vcr

    root = Path(root or ROOT)
    at_base, at_head = tree_entries(root, base), tree_entries(root, "HEAD")
    scripts = sorted(p for p in at_base if p.startswith("scripts/certify_") and p.endswith(".py"))
    evidence_paths = sorted(p for p in at_base if p.startswith(vcr.SCOPES))
    pristine = list(consumed) + scripts
    j1 = [f"{p}: committed at HEAD differs from {base[:7]}" for p in pristine if at_head.get(p) != at_base.get(p)]
    inputs = pristine + (list(RECONCILIATION_FILES) if inventory is None else [])
    missing = [p for p in inputs if not (root / p).is_file()]
    j1 += [f"{p}: missing on disk" for p in missing]
    present = [p for p in inputs if p not in missing]
    on_disk = _git(root, "hash-object", "--stdin-paths", stdin="\n".join(present)).split() if present else []
    j1 += [f"{p}: the file on disk differs from HEAD" for p, h in zip(present, on_disk) if (at_head.get(p) or ("", ""))[1] != h]
    try:
        if inventory is None:
            if base != vcr.BASE:
                raise vcr.Refused(f"Gate J's base {base[:7]} is not the reconciliation's pinned base {vcr.BASE[:7]}")
            if vcr.INVENTORY_PATH not in at_head:
                raise vcr.Refused(f"the pinned inventory {vcr.INVENTORY_PATH} is not committed at HEAD")
            by_path = vcr.load_inventory(vcr.blob(root, at_head[vcr.INVENTORY_PATH][1]))
            vcr.resolve(root, "HEAD")
        else:
            by_path = vcr.check_entries(list(inventory.values()))
        j1 += vcr.standing(root, by_path, "HEAD", base)
    except vcr.Refused as error:
        j1.append(f"certified evidence: the strict standing rule refused ({error})")
    saved = drift.ROOT
    drift.ROOT = root
    try:
        evidence = drift.tracked_evidence()
        j2 = [d for rel in evidence for d in (drift.check(rel) if rel.endswith(".json") else drift.check_text(rel))]
    finally:
        drift.ROOT = saved
    if not evidence:
        j2.append("no tracked evidence: regenerated drift cannot be assessed")
    return {"J1_pristine": j1, "J2_regenerated_drift": j2, "paths_checked": len(pristine) + len(evidence_paths),
            "evidence_checked": len(evidence)}


# ===================================================================================================== gate C (PyJHora oracle)
#
# ADR-0164 s10.3 under C0 (s12) revision 4: the CEO's technical PASS (7951726145) with its binding interpretation, and the
# owner's acceptance of PR-or-1 and P-or-T under it. Every bound is computed per case from that case's own values, in exact
# rational arithmetic from the float64 inputs (no rounding enters a comparison); only the fixed admission thresholds below
# are constants. No case is retried, replaced, excluded, remapped or re-seeded, and no bound changes after any case is seen.

PYJHORA_VERSION = "4.8.7"
#: C0 s12.1: SHA-256 of the three source files read, as installed from the pinned wheel.
PYJHORA_SOURCES = {
    "jhora/panchanga/drik.py": "7573c487e039a1a8b7cd99e40d671992217ee768a394a008c57cbcef143350ca",
    "jhora/const.py": "ae67512342ee810fa812625c67e594b4fa4cc23d4698ae048008703cb8e6d113",
    "jhora/utils.py": "8b592dc026887664780a1f9d26f8a2d0212d41b6fe6128785f4285914b97219b",
}
C_SEED_LABEL = "PANCHANGA_TRANSITION_V1 Gate C cases (ADR-0164 s10.3)"
C_CASES = 300                                                   # 150 per profile, alternating
C_MODES = {"parashari_lahiri": "LAHIRI", "kp_krishnamurti": "KP"}   # drik.set_ayanamsa_mode keys (C0 s12.2)
C_KINDS = (("tithi", "E", 30), ("karana", "E", 60), ("yoga", "S", 27))
ORACLE_FLAGS = swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_TRUEPOS | swe.FLG_SPEED    # drik.PLANET_FLAGS (C0 s12.3)
AYANAMSA_PROBE = 2451545.0
H_C_F = 0.025                       # central-difference half-step as requested (actual separations are used)
H_R_F = 1.0 / 30.0                  # rate-certificate step as requested (actual separations are used)
R_POINTS = (-1, 38)                 # whole cells: one back, 38 forward (1.25 x 30 = 37.5), points j = -1..38
Q = Fraction
Q_A = Q(1, 3600)                    # PR-1: A = 1 arcsec, engine frame
Q_A_OR = Q(1, 3600)                 # PR-or-1 (owner-accepted): A_or = 1 arcsec, oracle geometric frame
Q_B = Q(1)                          # deg/day^2
Q_H_C = Q(1, 40)                    # 0.025 day
Q_K_V = Q_B * Q_H_C / 2 + Q_A_OR / Q_H_C + Q(1, 10 ** 9)    # B4, fixed: 0.023611112 deg/day
Q_H_R = Q(1, 30)
Q_D_MAX = Q(5, 4)                   # B6: 1.25 day
Q_L_ADM = Q(60, 3600)               # B5: 60 s, in hours
Q_EPS_TC = Q(1, 10 ** 9)            # day, frozen (s10.3)
Q_R_OR = Q(1, 500)                  # B3: r_or = r_min - 0.002 deg/day
Q_ROUND = Q(1, 10 ** 9)             # the rate certificate's rounding term, as approved
Q_ONE_S = Q(1, 86400)               # C2's 1 s
Q_EPS_REF_SUM = Q(4372, 360000)     # s10.3's derived sum, 43.72 arcsec (R_conv diagnostic only)
Q_ULP = Q(ULP)
FULL_SHA = re.compile(r"[0-9a-f]{40}")
PROVIDER_STAGES = ("before", "after_oracle", "after_sampling")   # pre-check; post-checks after the calls and the sampling
RUN_BUDGET_S = 2400                 # s8: the 40-minute limit on the whole oracle-job run
ORACLE_CHILD_TIMEOUT_S = RUN_BUDGET_S


# ----------------------------------------------------------------------------------------------- public-safe evidence
#
# CEO 7961769461 items 6-7 and 7962708964 item 4: what this run writes (interim_run.json, gate_f.json, gate_c_cases.json:
# the CI upload) and prints may carry no private material, raw third-party source, local paths or holdout detail, on the
# failure paths too. Diagnostics are fixed templates (an exception's type name, never its text); every string that is
# written or printed passes public_safe() first. A string that looks like a path, a link, an e-mail address or a traceback
# is withheld and counted, and the count fails the run; an overlong string is cut to a fixed bound.

PUBLIC_MAX_CHARS = 600
_PRIVATE_PATTERNS = (
    ("windows_path", re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/]")),
    ("unc_path", re.compile(r"\\\\[^\\\s]")),
    ("posix_path", re.compile(r"(?<![\w.~-])/(?:home|Users|tmp|var|usr|opt|etc|root|mnt|media|srv|proc|private|Library|"
                              r"runner|github|workspace|work|__w)(?:/|\b)")),
    ("user_dir", re.compile(r"(?i)\b(?:AppData|site-packages|dist-packages|OneDrive)\b")),
    ("link", re.compile(r"(?i)\b(?:https?|file|ftp)://")),
    ("email", re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")),
    ("traceback", re.compile(r'Traceback \(most recent call last\)|File "[^"]*", line \d+')),
)


def type_name(error):
    """An exception's type name as a bounded identifier; its message is never used (it may carry paths or source)."""

    name = type(error).__name__
    return name if name.isidentifier() and len(name) <= 64 else "Exception"


def public_safe(obj):
    """Returns (copy, withheld, cut): every string (keys included) checked against _PRIVATE_PATTERNS and bounded."""

    withheld, cut = [], [0]

    def clean(x):
        if isinstance(x, str):
            for code, pattern in _PRIVATE_PATTERNS:
                if pattern.search(x):
                    withheld.append(code)
                    return f"[withheld: {code}, {len(x)} characters]"
            if len(x) > PUBLIC_MAX_CHARS:
                cut[0] += 1
                return x[:PUBLIC_MAX_CHARS] + f" [cut at {PUBLIC_MAX_CHARS} of {len(x)} characters]"
            return x
        if isinstance(x, dict):
            return {clean(str(k)): clean(v) for k, v in x.items()}
        if isinstance(x, (list, tuple)):
            return [clean(v) for v in x]
        if x is None or isinstance(x, (bool, int, float)):
            return x
        return clean(str(x))

    return clean(obj), withheld, cut[0]


def write_public(path, obj):
    """Writes `obj` as JSON after public_safe(); returns the withheld codes (empty: nothing private was found). Every
    file this invocation writes is listed in WRITTEN, for the run manifest."""

    safe, withheld, _cut = public_safe(obj)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (json.dumps(safe, indent=1) + "\n").encode("utf-8")
    path.write_bytes(data)
    WRITTEN[path.name] = hashlib.sha256(data).hexdigest()
    return withheld


#: Where this invocation writes its outputs. Development: the report directory. Official: a fresh directory that this
#: invocation creates (CEO 7965180455 item 2), so the CI upload can only carry files written, and screened, now.
RUN_OUT = None
WRITTEN = {}


def run_out():
    return RUN_OUT if RUN_OUT is not None else OUT


def prepare_run_out(path):
    """An official run's output directory: given, absolute, outside the repository, and not existing before this
    invocation, which creates it. Returns the problem, or None."""

    global RUN_OUT
    if not path:
        return "official run refused: --out-dir is required (a fresh directory for this invocation's outputs)"
    out = Path(path)
    if not out.is_absolute():
        return "official run refused: --out-dir must be an absolute path"
    root = ROOT.resolve()
    target = out.resolve()
    if target == root or root in target.parents:
        return "official run refused: --out-dir must lie outside the repository"
    if out.exists():
        return "official run refused: --out-dir already exists (only a fresh directory is uploaded)"
    out.mkdir(parents=True)
    RUN_OUT = out
    WRITTEN.clear()
    return None


MANIFEST_NAME = "run_manifest.json"
HANDOFF_NAME = "upload_handoff.json"
NONCE = re.compile(r"[0-9a-f]{32}")


def write_manifest(invocation):
    """Every other file of this invocation with its SHA-256 (file names only). Never lists itself, so a rewritten
    manifest carries no stale hash of an earlier manifest."""

    files = {name: digest for name, digest in sorted(WRITTEN.items()) if name != MANIFEST_NAME}
    return write_public(run_out() / MANIFEST_NAME, {"invocation": invocation, "files": files})


def write_handoff(nonce):
    """The positive handoff to the workflow's upload decision (CEO 7978823918 item 2), written last and only by an
    official invocation that created its fresh RUN_OUT, after the screened manifest is final: the manifest on disk is
    the one this invocation wrote last, it lists exactly the other files written, and the directory holds nothing else.
    It binds the workflow's per-invocation nonce to the manifest's SHA-256. Returns the problem, or None (written)."""

    if RUN_OUT is None or not NONCE.fullmatch(nonce or ""):
        return "no fresh output directory or no valid nonce"
    manifest = RUN_OUT / MANIFEST_NAME
    if MANIFEST_NAME not in WRITTEN or not manifest.is_file():
        return "no manifest was written"
    data = manifest.read_bytes()
    if hashlib.sha256(data).hexdigest() != WRITTEN[MANIFEST_NAME]:
        return "the manifest on disk is not the one this invocation wrote last"
    listed = json.loads(data).get("files")
    if listed != {name: digest for name, digest in WRITTEN.items() if name != MANIFEST_NAME}:
        return "the manifest does not list exactly the files written (a file was written after it)"
    present = sorted(entry.name for entry in RUN_OUT.iterdir())
    if present != sorted(WRITTEN) or not all((RUN_OUT / name).is_file() for name in present):
        return "the output directory holds files this invocation did not list"
    record = {"handoff": "PANCHANGA_TRANSITION_V1 upload", "nonce": nonce, "manifest": MANIFEST_NAME,
              "manifest_sha256": WRITTEN[MANIFEST_NAME]}
    safe, withheld, _cut = public_safe(record)
    if withheld or safe != record:
        return "the handoff did not pass the public-safety screen"
    (RUN_OUT / HANDOFF_NAME).write_bytes((json.dumps(record, indent=1) + "\n").encode("utf-8"))
    return None


def gate_c_cases():
    """C0 s12.10 item 1: 300 seeded instants, 150 per profile, from a standard-library generator independent of the
    engine, fixed before the first case. The margins keep the engine window [jd - 1, jd + 3), the rate path and the
    conversion's central differences inside C."""

    rng = seeded(C_SEED_LABEL)
    return [(i, rng.uniform(C_LO + 2.0, C_HI - 4.0), PROFILES[i % 2]) for i in range(C_CASES)]


def oracle_rebuild(m, s, vm, vs, L, jd_hours):
    """PyJHora 4.8.7's three end-time computations (C0 s12.6; drik 676-710, 975-1002, 1028-1046), operation for
    operation in float64, from the oracle's own inputs: m and s the normalized sidereal longitudes of the Moon and the
    Sun, vm and vs their longitude speeds, L = day_length + night_length (hours) and jd_hours = revjul(jd)[3].
    Self-contained: its source also runs in the oracle child. A zero distance raises, as the oracle does."""

    import math as _math

    total = ((1 * (m - s) + (1 - 1) * 180) % 360) % 360
    one = 360 / 30
    tit = _math.ceil(total / one)
    left = tit * one - total
    end = jd_hours + left / (vm - vs) * L
    start = end - (end - jd_hours) / (left / one)
    mid = 0.5 * (start + end)
    if jd_hours > mid:
        karana = {"k": int(tit) * 2 - 1 + 1, "end": end, "half": 2, "d": left}
    else:
        karana = {"k": int(tit) * 2 - 1, "end": mid, "half": 1, "d": left - 6.0}
    total_y = ((1 * (m + s) + (1 - 1) * 180) % 360) % 360
    one_y = 360 / 27
    yog = _math.ceil(total_y / one_y)
    left_y = yog * one_y - total_y
    end_y = jd_hours + left_y / (vm + vs) * 24
    return {"tithi": {"k": int(tit), "end": end, "d": left, "V": vm - vs},
            "karana": dict(karana, V=vm - vs),
            "yoga": {"k": int(yog), "end": end_y, "d": left_y, "V": vm + vs}}


def oracle_provider_check(swe_mod, drik_mod, const_mod, cfg, hashes, jd, mode_name, snapshot=None):
    """C0 s12.4 in the oracle child. Returns (problems, state); no problems is a pass.

    Pre-check (snapshot None): priming, the only repairing call, comes first; then the state is observed and checked.
    Post-check (snapshot = the pre-check's state), run once right after the three oracle calls and again right after the
    auxiliary sampling: the state is observed FIRST, before any ephemeris call of any kind (no priming, no calculation),
    checked against the pins, and any change from the pre-check state is rejected (CEO 7962708964 item 4). The return-flag
    probe runs only after that observation. `hashes` caches each file's SHA-256 (once per process, from its bytes). Only
    file names enter the state and the problems, never paths; every problem is a fixed template. The observed state
    includes the effective Delta T at the pinned reference dates (a read, never a repair), so an override is rejected at
    the pre-check and any change at either post-check (CEO 7989883940). Self-contained."""

    import hashlib as _hashlib
    import os as _os

    def observe():
        tid = swe_mod.get_tid_acc()                     # read before anything else can reset it
        slots = [swe_mod.get_current_file_data(slot) for slot in range(5)]
        state = {"tid_acc": tid,
                 "files": [[_os.path.basename(path)[:64] if path else "", start, end, denum]
                           for path, start, end, denum in slots],
                 "swe_version": swe_mod.version, "planet_flags": drik_mod.PLANET_FLAGS,
                 "speed_for_end_timings": const_mod.use_planet_speed_for_panchangam_end_timings,
                 "tropical": const_mod._TROPICAL_MODE, "ayanamsa_mode": const_mod._DEFAULT_AYANAMSA_MODE}
        state["delta_t_s"] = [swe_mod.deltat_ex(jd_ref, swe_mod.FLG_SWIEPH) * 86400.0
                              for jd_ref, _expected in cfg["delta_t_refs"]]     # a read: no calculation, no repair
        state["ayanamsa_at_probe"] = swe_mod.get_ayanamsa_ut(cfg["ayanamsa_probe"])
        return state, slots

    if snapshot is None:
        for body in (swe_mod.SUN, swe_mod.MOON):
            swe_mod.calc_ut(cfg["priming"], body, swe_mod.FLG_SWIEPH)
    state, slots = observe()
    problems = []
    if snapshot is not None:
        changed = sorted(k for k in set(state) | set(snapshot) if state.get(k) != snapshot.get(k))
        if changed:
            problems.append(f"provider state changed since the pre-check: {', '.join(changed)}")
    if state["swe_version"] != cfg["swe_version"]:
        problems.append(f"pyswisseph {str(state['swe_version'])[:16]}, not {cfg['swe_version']}")
    opened = set()
    for (path, start, end, denum), (name, *_rest) in zip(slots, state["files"]):
        if not path:
            continue
        if name not in cfg["checksums"]:
            problems.append(f"an ephemeris file outside CHECKSUMS.sha256 is open: {name}")
            continue
        if path not in hashes:
            with open(path, "rb") as handle:
                hashes[path] = _hashlib.sha256(handle.read()).hexdigest()
        if hashes[path] != cfg["checksums"][name]:
            problems.append(f"{name}: SHA-256 differs from CHECKSUMS.sha256")
        header = cfg["headers"].get(name)
        if header is not None and [start, end, denum] != header:
            problems.append(f"{name}: header {start}..{end} DE{denum} is not the pinned header")
        opened.add(name)
    for name in cfg["required"]:
        if name not in opened:
            problems.append(f"{name} is not open")
    if state["tid_acc"] != cfg["tid_acc"]:
        problems.append(f"tidal acceleration {state['tid_acc']!r}, not {cfg['tid_acc']}")
    for (jd_ref, expected), got in zip(cfg["delta_t_refs"], state["delta_t_s"]):
        if not abs(got - expected) <= cfg["delta_t_tol_s"]:            # zero, a constant, any changed conversion
            problems.append(f"effective Delta T at JD {jd_ref} is {got!r} s, not {expected!r} s")
    ref = cfg["ayanamsa_ref"][mode_name]
    if not abs(state["ayanamsa_at_probe"] - ref) <= 1e-9:
        problems.append(f"ayanamsa {state['ayanamsa_at_probe']!r} at the probe differs from the certifier's {mode_name} "
                        f"value {ref!r}")
    if state["planet_flags"] != cfg["oracle_flags"]:
        problems.append(f"drik.PLANET_FLAGS {state['planet_flags']}, not {cfg['oracle_flags']}")
    if state["speed_for_end_timings"] is not True:
        problems.append("use_planet_speed_for_panchangam_end_timings is not True")
    if state["tropical"] is not False:
        problems.append("the oracle is in tropical mode")
    if state["ayanamsa_mode"] != mode_name:
        problems.append(f"ayanamsa mode {str(state['ayanamsa_mode'])[:32]!r}, not {mode_name!r}")
    for body in (swe_mod.SUN, swe_mod.MOON):      # after the observation: never a repair before it
        _xx, ret = swe_mod.calc_ut(jd, body, drik_mod.PLANET_FLAGS)
        if not ret & swe_mod.FLG_SWIEPH or ret & swe_mod.FLG_MOSEPH:
            problems.append(f"body {body}: return flags {ret} are not the Swiss Ephemeris files (Moshier fallback)")
    return problems, state


def oracle_child(cfg, swe_mod, drik_mod, const_mod, utils_mod, rebuild):
    """C0 s12.2 to s12.6 for every case, in the oracle child: collection and provider checks only; the parent judges.
    A failure is recorded as a fixed template naming the exception type and the stage, never its text. Self-contained."""

    place = drik_mod.Place("ACE Gate C", 0.0, 0.0, 0.0, elevation=0.0)
    hashes = {}
    out = []
    for case in cfg["cases"]:
        jd, mode = case["jd"], case["mode"]
        rec = {"i": case["i"], "jd": jd, "profile": case["profile"], "errors": []}
        flags_seen = []

        def at(t):
            a, ra = swe_mod.calc_ut(t, swe_mod.MOON, drik_mod.PLANET_FLAGS)
            b, rb = swe_mod.calc_ut(t, swe_mod.SUN, drik_mod.PLANET_FLAGS)
            flags_seen.extend([ra, rb])
            return [t, a[0], b[0]]

        stage = "setup"
        try:
            stage = "ayanamsa mode"
            drik_mod.set_ayanamsa_mode(mode)
            stage = "pre-check"
            rec["before"], snapshot = oracle_provider_check(swe_mod, drik_mod, const_mod, cfg, hashes, jd, mode)
            stage = "oracle calls"
            t, k, y = drik_mod.tithi(jd, place), drik_mod.karana(jd, place), drik_mod.yogam(jd, place)
            stage = "post-check after the oracle calls"
            rec["after_oracle"], _ = oracle_provider_check(swe_mod, drik_mod, const_mod, cfg, hashes, jd, mode, snapshot)
            rec["oracle"] = {"tithi": [t[0], t[2]], "karana": [k[0], k[2]], "yoga": [y[0], y[2]]}
            stage = "auxiliary sampling"
            m = drik_mod.sidereal_longitude(jd, const_mod._MOON)
            s = drik_mod.sidereal_longitude(jd, const_mod._SUN)
            vm, vs = drik_mod.daily_moon_speed(jd, place), drik_mod.daily_sun_speed(jd, place)
            day = drik_mod.day_length(jd, place) + drik_mod.night_length(jd, place)
            jd_hours = utils_mod.jd_to_gregorian(jd)[3]
            xm, rm = swe_mod.calc_ut(jd, swe_mod.MOON, drik_mod.PLANET_FLAGS)
            xs, rs = swe_mod.calc_ut(jd, swe_mod.SUN, drik_mod.PLANET_FLAGS)
            flags_seen.extend([rm, rs])
            cd = [at(jd - cfg["h_c"]), at(jd + cfg["h_c"])]
            path = [at(jd + j * cfg["h_r"]) for j in range(cfg["points"][0], cfg["points"][1] + 1)]
            stage = "post-check after the auxiliary sampling"
            rec["after_sampling"], _ = oracle_provider_check(swe_mod, drik_mod, const_mod, cfg, hashes, jd, mode,
                                                             snapshot)
            stage = "record"
            rec["inputs"] = {"m": m, "s": s, "vm": vm, "vs": vs, "L": day, "jd_hours": jd_hours}
            rec["direct"] = {"moon": list(xm), "sun": list(xs)}
            rec["cd"], rec["path"] = cd, path
            rec["rebuilt"] = rebuild(m, s, vm, vs, day, jd_hours)
            ymd = swe_mod.revjul(jd, swe_mod.GREG_CAL)[:3]
            jd0 = swe_mod.julday(ymd[0], ymd[1], ymd[2], 0.0)
            rec["ymd"], rec["jd0"] = list(ymd), jd0
            rec["t_or"] = {kind: jd0 + rec["oracle"][kind][1] / 24.0 for kind in rec["oracle"]}
            bad = sorted({f for f in flags_seen if not f & swe_mod.FLG_SWIEPH or f & swe_mod.FLG_MOSEPH})
            if bad:
                rec["errors"].append(f"return flags {bad[:4]} are not the Swiss Ephemeris files (Moshier fallback)")
        except Exception as error:  # noqa: BLE001 - recorded as a fixed template; the parent fails the case
            name = type(error).__name__
            if not (name.isidentifier() and len(name) <= 64):
                name = "Exception"
            rec["errors"].append(f"exception {name} during {stage}")
        out.append(rec)
    return out


ORACLE_CHILD_MAIN = '''
import json, sys
import swisseph as swe
from jhora import const, utils
from jhora.panchanga import drik
cfg = json.loads(sys.stdin.read())
swe.set_ephe_path(cfg["ephe_path"])
{functions}
records = oracle_child(cfg, swe, drik, const, utils, oracle_rebuild)
print("GATE-C-CHILD " + json.dumps({{"setup": {{"planet_flags": drik.PLANET_FLAGS, "swe_version": swe.version}},
                                     "cases": records}}))
'''


def oracle_child_code():
    functions = "\n\n".join(inspect.getsource(f) for f in (oracle_rebuild, oracle_provider_check, oracle_child))
    return ORACLE_CHILD_MAIN.format(functions=functions)


# ----------------------------------------------------------------------------------------------- exact arithmetic


def q_phase(moon, sun, fn):
    """The evaluated phase, exactly: (Moon - Sun) or (Moon + Sun) mod 360 from two float64 longitudes."""

    return ((Q(moon) - Q(sun)) if fn == "E" else (Q(moon) + Q(sun))) % 360


def q_shortest(a, b):
    """The signed shortest angular difference b - a, exactly, in (-180, 180]."""

    d = (b - a) % 360
    return d - 360 if d > 180 else d


def central_difference(points, fn, t, a_eval):
    """cd at t from [(t-, moon, sun), (t+, moon, sun)] over the actual separation, with its per-case penalty
    B (a^2 + b^2) / (2 (a + b)) + 2 a_eval / (a + b), a = t - t-, b = t+ - t: the mean of |u - t| over [t-, t+] times B,
    plus the evaluated-phase term (C0 rev 4 B4 with the CEO's implementation precision)."""

    (tm, mm, sm), (tp, mp, sp) = points
    a, b = Q(t) - Q(tm), Q(tp) - Q(t)
    if not (a > 0 and b > 0):
        raise ValueError(f"central difference points do not bracket {t!r}")
    cd = q_shortest(q_phase(mm, sm, fn), q_phase(mp, sp, fn)) / (a + b)
    return cd, Q_B * (a * a + b * b) / (2 * (a + b)) + 2 * a_eval / (a + b)


def rate_certificate(path, fn, jd):
    """r_cert (C0 rev 4 C): the minimum over whole cells of the evaluated secant over the cell's actual representable
    separation, less 2 A_or / sep and B sep / 2 for that cell, less the rounding term. Returns (r_cert, problems): the
    path must be exactly the requested grid (its first point the representable jd - 1/30), increasing and inside C. The
    coverage the certificate needs is proved per kind from the actual reach (path_reach; CEO 7962708964 item 5)."""

    problems = []
    want = [jd + j * H_R_F for j in range(R_POINTS[0], R_POINTS[1] + 1)]
    ts = [p[0] for p in path]
    if ts != want:
        problems.append("rate path: not the requested grid")
        return None, problems
    if not all(C_LO <= t <= C_HI for t in ts):
        problems.append("rate path: outside C")
    lows = []
    for p0, p1 in zip(path, path[1:]):
        sep = Q(p1[0]) - Q(p0[0])
        if not sep > 0:
            problems.append("rate path: not increasing")
            return None, problems
        secant = q_shortest(q_phase(p0[1], p0[2], fn), q_phase(p1[1], p1[2], fn)) / sep
        lows.append(secant - 2 * Q_A_OR / sep - Q_B * sep / 2)
    return min(lows) - Q_ROUND, problems


def path_reach(path, jd):
    """The actual reach of the rate path around jd, exactly: (jd - t_first, t_last - jd), from the float64 instants."""

    return Q(jd) - Q(path[0][0]), Q(path[-1][0]) - Q(jd)


def eps_tc_bound(eps_tc_c0, eps_tc_exact):
    """C0 s12.5's eps_tc (the approved per-case bound, eps_tc_c0) is the one C1 and C2 use. Both conversion errors must
    be within the frozen 1e-9 day, and the exact residual may not exceed the allowance claimed: refuse rather than
    enlarge (CEO 7961769461 item 2, 7962708964 item 5). Returns (eps_tc, problems)."""

    problems = []
    if eps_tc_c0 > Q_EPS_TC:
        problems.append("eps_tc (s12.5) above the frozen 1e-9 day")
    if eps_tc_exact is None or eps_tc_exact > Q_EPS_TC:
        problems.append("the exact conversion residual is above the frozen 1e-9 day")
    elif eps_tc_exact > eps_tc_c0:
        problems.append("the exact conversion residual exceeds the s12.5 eps_tc claimed (refused, not enlarged)")
    return eps_tc_c0, problems


def _sec(x):
    return None if x is None else float(x * 86400)


def _finite(values):
    return all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in values)


# ----------------------------------------------------------------------------------------------- judging one case


def judge_case(rec, engine, conv_fn, r_min):
    """C0 s12.7 to s12.11 for one case. `rec` is the oracle child's record, `engine` the engine's strict result for
    [jd - 1, jd + 3) (or the exception it raised), `conv_fn(kind, fn, hi)` C2's conversion quantities at hi, and
    `r_min` the certified rate per function for the case's profile. Every failure is recorded; none is excused."""

    out = {"i": rec.get("i"), "jd": rec.get("jd"), "profile": rec.get("profile"), "kinds": {}, "failures": []}
    fail = out["failures"].append
    for error in rec.get("errors", []):
        fail(f"oracle child: {error}")
    for stage in PROVIDER_STAGES:
        if stage not in rec:
            fail(f"provider check {stage}: missing")
        for problem in rec.get(stage) or []:
            fail(f"provider check {stage}: {problem}")
    if isinstance(engine, Exception):
        fail(f"engine raised {type_name(engine)}")
    needed = ("oracle", "inputs", "direct", "rebuilt", "ymd", "jd0", "t_or", "cd", "path")
    if any(key not in rec for key in needed) or isinstance(engine, Exception):
        if not out["failures"]:
            fail("incomplete oracle record")
        return out
    jd = rec["jd"]
    inp = rec["inputs"]
    m, s, vm, vs, day, jd_hours = (inp[k] for k in ("m", "s", "vm", "vs", "L", "jd_hours"))
    if not _finite([jd, m, s, vm, vs, day, jd_hours, rec["jd0"]]):
        fail("B1: a non-finite oracle input")
        return out
    # The inputs are the oracle's own: PyJHora's functions equal the direct calls under drik.PLANET_FLAGS, exactly.
    direct = rec["direct"]
    if (m, s, vm, vs) != (direct["moon"][0] % 360.0, direct["sun"][0] % 360.0, direct["moon"][3], direct["sun"][3]):
        fail("identity: the oracle's inputs differ from the direct calls under drik.PLANET_FLAGS")
    try:
        rebuilt = oracle_rebuild(m, s, vm, vs, day, jd_hours)
    except ZeroDivisionError:
        fail("the oracle's distance is zero (it raises); the case cannot be judged")
        return out
    if rebuilt != rec["rebuilt"]:
        fail("identity: the child's rebuild differs from the parent's")
    ymd = list(swe.revjul(jd, swe.GREG_CAL)[:3])
    if rec["ymd"] != ymd or rec["jd0"] != swe.julday(ymd[0], ymd[1], ymd[2], 0.0):
        fail("conversion: the civil date or its 0h JD differs from the parent's")
    if abs(Q(day) - 24) > Q_L_ADM:
        fail(f"B5: L = {day!r} h is more than 60 s from 24 h")
    if not day > 0:
        fail("B2: L <= 0")
    rates, cds = {}, {}
    for fn in ("E", "S"):
        try:
            rates[fn], problems = rate_certificate(rec["path"], fn, jd)
            cds[fn] = central_difference(rec["cd"], fn, jd, Q_A_OR)
        except (ValueError, TypeError, IndexError, OverflowError) as error:
            rates[fn], problems = None, [f"rate path or central difference unusable: {type_name(error)}"]
        for problem in problems:
            fail(f"{fn}: {problem}")
    timelines = kind_timelines(engine)
    for kind, fn, count in C_KINDS:
        row = {}
        out["kinds"][kind] = row
        kfail = []
        try:
            _judge_kind(kind, fn, count, rec, rebuilt, timelines[kind], conv_fn, r_min, rates[fn], cds.get(fn), row,
                        kfail)
        except (ValueError, TypeError, KeyError, IndexError, OverflowError, ZeroDivisionError) as error:
            kfail.append(f"could not be judged: {type_name(error)}")
        row["result"] = "PASS" if not kfail else "FAIL"
        for item in kfail:
            fail(f"{kind}: {item}")
    return out


def _judge_kind(kind, fn, count, rec, rebuilt, timeline, conv_fn, r_min, r_cert, cd_pen, row, kfail):
    jd, inp = rec["jd"], rec["inputs"]
    k_or, h = rec["oracle"][kind]
    t_or = rec["t_or"][kind]
    row.update(k_or=k_or, t_or=t_or)
    if not (isinstance(k_or, int) and 1 <= k_or <= count):
        kfail.append(f"oracle element {k_or!r} outside 1..{count}")
        return
    if not _finite([h, t_or]):
        kfail.append("B1: a non-finite oracle end")
        return
    rb = rebuilt[kind]
    if k_or != rb["k"] or h != rb["end"]:
        kfail.append(f"identity: the oracle returned ({k_or}, {h!r}); the rebuild gives ({rb['k']}, {rb['end']!r})")
    if t_or != rec["jd0"] + h / 24.0:
        kfail.append("conversion: t_or is not julday(y, m, d, 0) + h / 24")
    if r_cert is None or cd_pen is None:
        kfail.append("no rate certificate or central difference")
        return
    d, v_f = rb["d"], rb["V"]
    if not _finite([d, v_f]):
        kfail.append("B1: a non-finite distance or speed")
        return
    V, dk = Q(v_f), Q(d)
    cd, pen = cd_pen
    lam = Q(inp["L"]) / 24 if kind != "yoga" else Q(1)
    span = 360 / Q(27) if kind == "yoga" else Q(12)
    phase = q_phase(inp["m"], inp["s"], fn)
    tithi_k = rebuilt["tithi"]["k"]
    if kind == "yoga":
        d_exact = rb["k"] * span - phase
    elif kind == "karana" and rb["half"] == 1:
        d_exact = tithi_k * span - phase - 6
    else:
        d_exact = tithi_k * span - phase
    # conversion (C0 s12.5) and the arithmetic around it, both exactly
    eps_tc_c0 = abs(Q(rec["jd0"]) + Q(inp["jd_hours"]) / 24 - Q(jd)) + Q(math.ulp(t_or))
    eps_tc_exact = abs(Q(t_or) - Q(jd) - dk / V * lam) + abs(dk - d_exact) / V if V > 0 else None
    row.update(eps_tc_c0_s=_sec(eps_tc_c0), eps_tc_exact_s=_sec(eps_tc_exact))
    eps_tc, tc_problems = eps_tc_bound(eps_tc_c0, eps_tc_exact)
    if tc_problems:
        kfail.extend(tc_problems)
        return
    # admission B2, B3, B4, B6 and the rate certificate's (B1 and B5 are checked above)
    delta_v = abs(V - cd) + pen
    v_lo = max(r_cert, V - delta_v)
    r_or = Q(r_min[fn]) - Q_R_OR
    offset = Q(t_or) - Q(jd)
    row.update(d=d, V=v_f, lam=float(lam), cd=float(cd), delta_V=float(delta_v), r_cert=float(r_cert),
               v_lo=float(v_lo), offset_days=float(offset))
    checks = {"B2": V > 0 and v_lo > 0 and r_cert > 0, "B3": V >= r_or, "B4": abs(V - cd) <= Q_K_V,
              "B6": 0 <= offset <= Q_D_MAX, "RC1": r_cert >= Q_A_OR / Q_H_R}
    checks["RC2"] = r_cert > 0 and (abs(dk) + Q_A_OR) / r_cert <= Q_D_MAX - Q_H_R
    # The certificate's coverage, from the actual reach (not the nominal step): backward to the earliest instant the
    # smooth crossing can precede jd, forward to the latest it can follow it.
    back, fwd = path_reach(rec["path"], jd)
    checks["reach_back"] = r_cert > 0 and back >= Q_A_OR / r_cert
    checks["reach_forward"] = r_cert > 0 and fwd >= (abs(dk) + Q_A_OR) / r_cert
    row.update(reach_back_days=float(back), reach_forward_days=float(fwd))
    row["admission"] = checks
    refused = [name for name, ok in checks.items() if not ok]
    if refused:
        kfail.append(f"admission refused: {', '.join(refused)}")
        return
    ad = abs(dk)
    eps_or = (ad / V) * abs(lam - 1) + Q_A_OR / V + (ad + Q_A_OR) * delta_v / (V * v_lo) \
        + Q_B * ((ad + Q_A_OR) / r_cert) ** 2 / (2 * v_lo)
    row["eps_or_s"] = _sec(eps_or)
    # matching (C0 s12.10 item 3): the unique transition, not an edge band, whose ending element is the oracle's
    matches = [tr for tr in timeline.transitions if tr.old_index == k_or]
    row["matches"] = len(matches)
    if len(matches) != 1:
        kfail.append(f"{len(matches)} engine transitions end element {k_or}; exactly one is required")
        return
    tr = matches[0]
    if not _finite([tr.hi, tr.tau]):
        kfail.append("B1: a non-finite engine value")
        return
    t_e, tau = Q(tr.hi), Q(tr.tau)
    c1_res, c1_allow = abs(t_e - Q(t_or)), tau + eps_or + eps_tc
    row.update(t_e=tr.hi, tau_s=_sec(tau), c1_residual_s=_sec(c1_res), c1_allowance_s=_sec(c1_allow))
    if c1_res > c1_allow:
        kfail.append(f"C1: |t_e - t_or| = {float(c1_res * 86400):.6f} s > {float(c1_allow * 86400):.6f} s")
    # C2 (s10.3, the ADR-0097 residual form): the conversion at hi, from this process
    conv = conv_fn(kind, fn, tr.hi)
    for problem in conv.get("problems", []):
        kfail.append(f"C2 conversion: {problem}")
    values = list(conv["eng"]) + list(conv["orc"]) + list(conv["eng_speed"]) + list(conv["orc_speed"]) \
        + [x for p in conv["eng_cd"] + conv["orc_cd"] for x in p]
    if not _finite(values):
        kfail.append("B1: a non-finite conversion value")
        return
    f_eng, f_or = q_phase(conv["eng"][1], conv["eng"][2], fn), q_phase(conv["orc"][1], conv["orc"][2], fn)
    sign = -1 if fn == "E" else 1
    f_prime = Q(conv["eng_speed"][0]) + sign * Q(conv["eng_speed"][1])
    v_h = Q(conv["orc_speed"][0]) + sign * Q(conv["orc_speed"][1])
    cd_e, pen_e = central_difference(conv["eng_cd"], fn, tr.hi, Q_A)
    cd_o, pen_o = central_difference(conv["orc_cd"], fn, tr.hi, Q_A_OR)
    conv_checks = {"F_prime_positive": f_prime > 0, "engine_speed_consistency": abs(f_prime - cd_e) <= Q_K_V,
                   "oracle_speed_consistency": abs(v_h - cd_o) <= Q_K_V}
    row["conversion_admission"] = conv_checks
    refused = [name for name, ok in conv_checks.items() if not ok]
    if refused:
        kfail.append(f"C2 admission refused: {', '.join(refused)}")
        return
    d_f = q_shortest(f_eng, f_or)
    dt_conv = d_f / f_prime
    c2_res, c2_allow = abs(t_e - (Q(t_or) + dt_conv)), eps_or + eps_tc + Q_ONE_S
    row.update(dF_arcsec=float(d_f * 3600), dt_conv_s=_sec(dt_conv), c2_residual_s=_sec(c2_res),
               c2_allowance_s=_sec(c2_allow))
    if c2_res > c2_allow:
        kfail.append(f"C2: |t_e - (t_or + dt_conv)| = {float(c2_res * 86400):.6f} s > {float(c2_allow * 86400):.6f} s")
    # R_conv: the smooth remainder, a diagnostic only. Never added to C2 and never excusing a failure (7951726145).
    delta_e, delta_o = abs(f_prime - cd_e) + pen_e, abs(v_h - cd_o) + pen_o
    over = Q_A / Q(r_min[fn]) + Q_ULP
    t_span = over + Q_EPS_REF_SUM / r_cert
    d_p = abs(f_prime - v_h) + delta_e + delta_o + 2 * Q_B * t_span
    m_v = min(Q_EPS_REF_SUM, abs(d_f) + Q_A + Q_A_OR + d_p * over)
    row["r_conv_diagnostic_s"] = _sec(d_p * over / f_prime + m_v * (d_p + Q_B * t_span + delta_e) / (f_prime * r_cert))


# ----------------------------------------------------------------------------------------------- the gate


def ci_oracle_job():
    """The actual CI oracle job (CEO 7962708964 item 2): a GitHub Actions run of the job `oracle` on a Linux runner,
    checked out at the commit the run reports. Linux and matching distribution metadata alone are not enough. These are
    the runner's own variables, not an attestation: the official evidence is the CI run itself, identified by its run id
    in the record."""

    env = os.environ
    problems = []
    if env.get("GITHUB_ACTIONS") != "true":
        problems.append("venue: not a GitHub Actions run")
    if env.get("GITHUB_JOB") != "oracle":
        problems.append("venue: not the CI job `oracle`")
    if env.get("RUNNER_OS") != "Linux":
        problems.append("venue: not a Linux runner")
    sha = env.get("GITHUB_SHA", "")
    head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    if not FULL_SHA.fullmatch(sha) or sha != head:
        problems.append("venue: the checked-out HEAD is not the commit the CI run reports")
    return problems


def gate_c_venue():
    """C0 s12.11 item 4: only the Linux oracle job counts, with PyJHora 4.8.7 from the hash-locked environment, whose
    installed sources must equal C0 s12.1's. Nothing is imported here."""

    if not sys.platform.startswith("linux"):
        return [f"venue: {sys.platform}; Gate C counts only in the Linux oracle job"]
    job = ci_oracle_job()
    if job:
        return job
    try:
        dist = importlib.metadata.distribution("PyJHora")
    except importlib.metadata.PackageNotFoundError:
        return ["PyJHora is not installed"]
    problems = [] if dist.version == PYJHORA_VERSION else [f"PyJHora {dist.version}, not {PYJHORA_VERSION}"]
    for rel, sha in PYJHORA_SOURCES.items():
        path = Path(dist.locate_file(rel))
        if not path.is_file():
            problems.append(f"{rel} is not installed")
        elif hashlib.sha256(path.read_bytes()).hexdigest() != sha:
            problems.append(f"{rel}: SHA-256 differs from C0 s12.1")
    return problems


def checksums():
    out = {}
    for line in (ROOT / "CHECKSUMS.sha256").read_text(encoding="utf-8").splitlines():
        if line.strip():
            sha, name = line.split()[:2]
            out[os.path.basename(name.lstrip("*"))] = sha
    return out


def conversion(profile, fn, hi):
    """C2's quantities at the engine's hi (C0 rev 4 C), evaluated in this process after every engine request: the
    engine frame through the certified evaluator, the oracle frame through Swiss Ephemeris under the oracle's flags in
    the same sidereal mode, each with a central difference over actual separations."""

    evaluate = pt.provider_evaluator(profile)
    problems = []

    def eng(t):
        sample = evaluate(t)
        return [t, sample.moon[0], sample.sun[0]], [sample.moon[3], sample.sun[3]]

    def orc(t):
        swe.set_sid_mode(profile.ayanamsa_mode, 0, 0)
        xm, rm = swe.calc_ut(t, swe.MOON, ORACLE_FLAGS)
        xs, rs = swe.calc_ut(t, swe.SUN, ORACLE_FLAGS)
        for ret in (rm, rs):
            if not ret & swe.FLG_SWIEPH or ret & swe.FLG_MOSEPH:
                problems.append(f"return flags {ret} are not the Swiss Ephemeris files (Moshier fallback)")
        return [t, xm[0], xs[0]], [xm[3], xs[3]]

    e0, e_speed = eng(hi)
    o0, o_speed = orc(hi)
    return {"eng": e0, "eng_speed": e_speed, "orc": o0, "orc_speed": o_speed,
            "eng_cd": [eng(hi - H_C_F)[0], eng(hi + H_C_F)[0]], "orc_cd": [orc(hi - H_C_F)[0], orc(hi + H_C_F)[0]],
            "problems": problems}


def run_oracle_child(cfg):
    """The oracle in its own interpreter (C0 s12.4): isolated mode, from the hash-locked environment."""

    try:
        proc = subprocess.run([sys.executable, "-I", "-c", oracle_child_code()], input=json.dumps(cfg),
                              capture_output=True, text=True, cwd=tempfile.gettempdir(), timeout=ORACLE_CHILD_TIMEOUT_S)
    except subprocess.TimeoutExpired:
        return None, [f"oracle child timed out after {ORACLE_CHILD_TIMEOUT_S} s"]
    lines = [line for line in proc.stdout.splitlines() if line.startswith("GATE-C-CHILD ")]
    if proc.returncode != 0 or len(lines) != 1:
        # Its stderr may carry tracebacks, paths or third-party source: counted, never recorded or printed.
        return None, [f"oracle child exited {proc.returncode} with {len(lines)} result lines "
                      f"(stderr withheld: {len(proc.stderr)} characters)"]
    try:
        return json.loads(lines[0][len("GATE-C-CHILD "):]), []
    except ValueError:
        return None, ["oracle child result line is not valid JSON"]


def gate_c(rates, require_oracle):
    venue = gate_c_venue()
    if venue:
        return {"result": "FAIL" if require_oracle else "NOT RUN", "reason": venue,
                "note": "C0 s12.11 item 4: only the Linux oracle job counts; elsewhere Gate C is NOT RUN and the run "
                        "cannot PASS (a skip is a failure where the oracle is required)"}
    cases = gate_c_cases()
    pre = raw_state_problems("before Gate C's raw calls", prime=True)
    if pre:
        return {"result": "FAIL", "cases": 0, "failed_cases": 0, "failures": pre, "seed_label": C_SEED_LABEL,
                "pyjhora": PYJHORA_VERSION, "note": "refused before the oracle and before any raw call"}
    engines = {}
    for i, jd, profile in cases:
        try:
            engines[i] = pt.panchanga_transitions(jd - 1.0, jd + 3.0, profile)
        except Exception as error:  # noqa: BLE001 - recorded; fails the case
            engines[i] = error
    aya_ref = {}
    for profile in PROFILES:
        swe.set_sid_mode(profile.ayanamsa_mode, 0, 0)
        aya_ref[C_MODES[profile.name]] = swe.get_ayanamsa_ut(AYANAMSA_PROBE)
    cfg = {"ephe_path": str(ROOT), "swe_version": pt.PINNED_SWE_VERSION, "priming": pt.PRIMING_INSTANT,
           "checksums": checksums(), "headers": {k: [v[1], v[2], v[3]] for k, v in pt.PINNED_FILES.items()},
           "required": list(pt.REQUIRED_OPEN), "tid_acc": pt.PINNED_TID_ACC, "ayanamsa_probe": AYANAMSA_PROBE,
           "delta_t_refs": [list(ref) for ref in pt.DELTA_T_REFERENCES], "delta_t_tol_s": pt.DELTA_T_TOLERANCE_S,
           "ayanamsa_ref": aya_ref, "oracle_flags": ORACLE_FLAGS, "h_c": H_C_F, "h_r": H_R_F, "points": list(R_POINTS),
           "cases": [{"i": i, "jd": jd, "profile": p.name, "mode": C_MODES[p.name]} for i, jd, p in cases]}
    child, problems = run_oracle_child(cfg)
    failures = list(problems)
    records = {}
    for rec in (child or {}).get("cases", []):
        if rec.get("i") in records:
            failures.append(f"case {rec.get('i')}: more than one oracle record")
        records[rec.get("i")] = rec
    results = []
    try:
        before = pt._identity_before()
        for i, jd, profile in cases:
            rec = records.get(i)
            if rec is None or rec.get("jd") != jd or rec.get("profile") != profile.name:
                results.append({"i": i, "jd": jd, "profile": profile.name, "kinds": {},
                                "failures": ["no matching oracle record (a skip is a failure)"]})
                continue
            r_min = {fn: rates[(fn, profile.name)][0] for fn in ("E", "S")}
            results.append(judge_case(rec, engines[i], lambda kind, fn, hi, p=profile: conversion(p, fn, hi), r_min))
        pt._identity_after(before)
    except Exception as error:  # noqa: BLE001 - provider identity or state lost while converting
        failures.append(f"conversion provider check: {type_name(error)}")
    failed = [r for r in results if r["failures"]]
    failures += [f"case {r['i']}: {f}" for r in failed for f in r["failures"]]
    post = raw_state_problems("after Gate C's conversions, before the case output is used or retained")
    if post:
        return {"result": "FAIL", "cases": len(results), "failed_cases": len(failed), "failures": (post + failures)[:20],
                "seed_label": C_SEED_LABEL, "pyjhora": PYJHORA_VERSION, "note": "case output not retained"}
    withheld = write_public(run_out() / "gate_c_cases.json", {"seed_label": C_SEED_LABEL, "cases": results})
    if withheld:
        failures.append(f"case records: {len(withheld)} string(s) withheld as private ({', '.join(sorted(set(withheld)))})")

    def worst(key):
        vals = [row.get(key) for r in results for row in r["kinds"].values() if row.get(key) is not None]
        return max(vals) if vals else None

    ratios = {name: max((row[res] / row[allow] for r in results for row in r["kinds"].values()
                         if row.get(res) is not None and row.get(allow)), default=None)
              for name, res, allow in (("C1", "c1_residual_s", "c1_allowance_s"),
                                       ("C2", "c2_residual_s", "c2_allowance_s"))}
    complete = (len(results) == C_CASES and sum(r["profile"] == PROFILES[0].name for r in results) == C_CASES // 2
                and sorted(r["i"] for r in results) == list(range(C_CASES)))
    return {"result": "PASS" if complete and not failures else "FAIL", "cases": len(results),
            "failed_cases": len(failed), "failures": failures[:20], "seed_label": C_SEED_LABEL,
            "pyjhora": PYJHORA_VERSION, "setup": (child or {}).get("setup"),
            "worst_residual_over_allowance": ratios, "max_r_conv_diagnostic_s": worst("r_conv_diagnostic_s"),
            "max_eps_tc_s": worst("eps_tc_exact_s"), "case_records": "reports/panchanga_transition_v1/gate_c_cases.json"}


# ===================================================================================================== holdout (s10.7)
#
# The holdout is not Gate L. Gate L is CI: 4 of 4 jobs green at the exact head (s8), evaluated outside this run. The
# holdout record holds aggregates and provenance only: no window, instant, profile or case detail is recorded, printed or
# returned (CEO dispositions 7950182798 and 7951726145).

HOLDOUT_RECORD = OUT / "holdout_record.json"
HOLDOUT_KEYS = ("result", "freeze_commit", "windows", "transitions", "midpoints", "instants_inside_a_band",
                "failure_count")


def holdout_windows(freeze_commit):
    """s8, s10.7: 100 windows, drawn once after the freeze, seeded by the SHA-256 of the freeze commit's identifier.
    Standard library only; nothing derived from engine output."""

    rng = random.Random(int(hashlib.sha256(freeze_commit.encode("ascii")).hexdigest(), 16))
    m = pt.tau_max() + 8 * ULP
    return [(t0, t0 + 31.0, PROFILES[rng.randrange(2)])
            for t0 in (rng.uniform(C_LO + m, C_HI - m - 31.0) for _ in range(100))]


def frozen_at(commit):
    """The module and this certifier on disk are byte-identical to `commit` (the holdout runs only on the freeze)."""

    out = []
    for rel in ("engine/astrology/panchanga_transitions.py", "scripts/certify_panchanga_transitions.py"):
        blob = subprocess.run(["git", "rev-parse", f"{commit}:{rel}"], cwd=ROOT, capture_output=True, text=True)
        now = subprocess.run(["git", "hash-object", rel], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
        if blob.returncode != 0 or blob.stdout.strip() != now:
            out.append(f"{rel} differs from the freeze commit {commit}")
    return out


def holdout(freeze_commit, rates):
    """Gates A, B and D's checks over the holdout windows. Aggregates only."""

    bad = frozen_at(freeze_commit)
    if bad:
        return {"result": "FAIL", "freeze_commit": freeze_commit, "reason": bad}
    windows = holdout_windows(freeze_commit)
    runs = run_engine(pt, windows)
    raw = raw_state_problems("before the holdout's hourly sweep")
    if not raw:
        sweeps = hourly(windows)
        raw = raw_state_problems("after the holdout's hourly sweep, before it is used")
    if raw:   # aggregate-only like every holdout result: the fixed-template state lines go to stderr, never the record
        print("\n".join(raw), file=sys.stderr)
        return {"result": "FAIL", "freeze_commit": freeze_commit, "windows": len(windows), "failure_count": len(raw)}
    fa = check_a(pt, runs, rates)
    fb, in_band = check_b(pt, runs, sweeps)
    fd, n_mid = check_d(pt, runs)
    failures = fa + fb + fd
    return {"result": "PASS" if not failures else "FAIL", "freeze_commit": freeze_commit, "windows": len(windows),
            "transitions": sum(len(tl.transitions) for *_, r in runs if not isinstance(r, Exception)
                               for tl in kind_timelines(r).values()),
            "midpoints": n_mid, "instants_inside_a_band": in_band, "failure_count": len(failures)}


HOLDOUT_WINDOWS = 100


def freeze_identity(commit):
    """The freeze must be an immutable identifier: a full 40-hex commit id (never a branch, tag, HEAD or an abbreviation),
    an existing commit, and HEAD or an ancestor of HEAD (CEO 7962708964 item 2). Returns the problems."""

    if not isinstance(commit, str) or not FULL_SHA.fullmatch(commit):
        return ["freeze: not a full 40-hex commit id (a mutable or abbreviated reference is refused)"]
    kind = subprocess.run(["git", "-C", str(ROOT), "cat-file", "-t", commit], capture_output=True, text=True)
    if kind.returncode != 0 or kind.stdout.strip() != "commit":
        return ["freeze: not a commit in this repository"]
    if subprocess.run(["git", "-C", str(ROOT), "merge-base", "--is-ancestor", commit, "HEAD"],
                      capture_output=True).returncode != 0:
        return ["freeze: not HEAD or an ancestor of HEAD"]
    return []


def validate_holdout_record(rec):
    """The recorded draw's shape: exactly the aggregate keys, a PASS over 100 windows with zero failures and positive
    counts, and a full freeze id. Anything else is invalid evidence (fail closed)."""

    if not isinstance(rec, dict) or set(rec) != set(HOLDOUT_KEYS):
        return ["holdout record: not exactly the aggregate keys"]

    def count(key):
        v = rec.get(key)
        return v if isinstance(v, int) and not isinstance(v, bool) else None

    problems = []
    if rec.get("result") != "PASS":
        problems.append("holdout record: result is not PASS")
    if count("windows") != HOLDOUT_WINDOWS:
        problems.append(f"holdout record: windows is not {HOLDOUT_WINDOWS}")
    if count("failure_count") != 0:
        problems.append("holdout record: failure_count is not 0")
    if not (count("transitions") or 0) > 0 or not (count("midpoints") or 0) > 0:
        problems.append("holdout record: transitions and midpoints must be positive counts")
    if count("instants_inside_a_band") is None or count("instants_inside_a_band") < 0:
        problems.append("holdout record: instants_inside_a_band is not a count")
    if not isinstance(rec.get("freeze_commit"), str) or not FULL_SHA.fullmatch(rec["freeze_commit"]):
        problems.append("holdout record: freeze_commit is not a full 40-hex commit id")
    return problems


def committed_holdout_record():
    """The record on disk must be the one committed at HEAD, byte for byte."""

    rel = HOLDOUT_RECORD.relative_to(ROOT).as_posix()
    head = subprocess.run(["git", "-C", str(ROOT), "show", f"HEAD:{rel}"], capture_output=True)
    if head.returncode != 0:
        return ["holdout record: not committed at HEAD"]
    if head.stdout != HOLDOUT_RECORD.read_bytes():
        return ["holdout record: the file on disk differs from HEAD"]
    return []


def _write_holdout_state(state, exclusive=False):
    """Writes the holdout record. `exclusive`: an atomic create that fails if any record exists (the reservation);
    otherwise an atomic replace (write a temporary file, then rename over the record)."""

    data = (json.dumps(state, indent=1) + "\n").encode()
    if exclusive:
        fd = os.open(HOLDOUT_RECORD, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o644)
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        return
    tmp = HOLDOUT_RECORD.with_name(HOLDOUT_RECORD.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, HOLDOUT_RECORD)


def holdout_draw(freeze_commit, rates):
    """The single draw at the freeze commit (`--holdout`; never in an official run), ADR-0164 s10.7 (CEO 7992631413).

    Preflight: no holdout record exists (no redraw), the freeze is an immutable commit at or behind HEAD, and the module
    and this certifier are byte-identical to it. Then the single attempt is RESERVED atomically (an exclusive create of the
    record) BEFORE any window is generated. Whatever follows, the record keeps the attempt, aggregates only: the PASS or
    FAIL aggregates, or an interrupted state; never a window, instant, profile or case. A retry is refused because the
    record exists, and a reservation, an interrupted record or a failed record never verifies (validate_holdout_record
    requires exactly the aggregate keys and a PASS)."""

    if HOLDOUT_RECORD.exists():
        return {"result": "FAIL", "reason": f"a holdout record already exists ({HOLDOUT_RECORD.name}); no redraw"}
    bad = freeze_identity(freeze_commit)
    if not bad:
        bad = frozen_at(freeze_commit)
    if bad:
        return {"result": "FAIL", "reason": bad}
    try:
        _write_holdout_state({"result": "RESERVED", "freeze_commit": freeze_commit, "state": "reserved"},
                             exclusive=True)
    except FileExistsError:
        return {"result": "FAIL", "reason": f"a holdout record already exists ({HOLDOUT_RECORD.name}); no redraw"}
    try:
        out = holdout(freeze_commit, rates)
    except BaseException as error:  # noqa: BLE001 - the attempt is consumed whatever happens; re-raised unless Exception
        _write_holdout_state({**{k: None for k in HOLDOUT_KEYS}, "result": "FAIL", "freeze_commit": freeze_commit,
                              "state": "interrupted", "error": type_name(error)})
        if not isinstance(error, Exception):
            raise
        return {"result": "FAIL", "mode": "draw", "freeze_commit": freeze_commit,
                "reason": [f"the draw was interrupted ({type_name(error)}); the single attempt is consumed"]}
    out["mode"] = "draw"
    rec = {k: out.get(k) for k in HOLDOUT_KEYS}
    rec["freeze_commit"] = freeze_commit
    if rec.get("result") != "PASS":
        rec["result"] = "FAIL"
        rec["state"] = "failed"
    _write_holdout_state(rec)
    return out


def holdout_verify(rates, expected_freeze=None):
    """Re-evaluates the recorded draw (the same seed and freeze; not a redraw, and nothing is written) and requires: a
    valid committed record, an immutable freeze at or behind HEAD that agrees with the approved one, the module and this
    certifier byte-identical to the freeze, and fresh aggregates equal to the record with A, B and D all passing over
    100 windows. Aggregates only."""

    try:
        recorded = json.loads(HOLDOUT_RECORD.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return {"result": "FAIL", "verified": False, "mode": "verification",
                "reason": [f"holdout record: unreadable ({type_name(error)})"]}
    problems = validate_holdout_record(recorded) + committed_holdout_record()
    freeze = recorded.get("freeze_commit") if isinstance(recorded, dict) else None
    problems += freeze_identity(freeze)
    if expected_freeze is not None and freeze != expected_freeze:
        problems.append("freeze: the recorded freeze conflicts with the approved freeze given to this run")
    if problems:
        return {"result": "FAIL", "verified": False, "mode": "verification", "reason": problems}
    fresh = holdout(freeze, rates)
    same = all(fresh.get(k) == recorded.get(k) for k in HOLDOUT_KEYS)
    ok = same and fresh["result"] == "PASS" and fresh.get("windows") == HOLDOUT_WINDOWS and fresh.get("failure_count") == 0
    out = {k: fresh.get(k) for k in HOLDOUT_KEYS}
    out.update(result="PASS" if ok else "FAIL", verified=ok, matches_record=same, mode="verification",
               reason=fresh.get("reason", []) if not ok else [])
    return out


def holdout_problems(held):
    """Why a holdout result cannot support PASS_PENDING_L (empty: it can)."""

    problems = []
    if held.get("result") != "PASS":
        problems.append(f"holdout {held.get('result')}")
    if held.get("mode") != "verification" or held.get("verified") is not True or held.get("matches_record") is not True:
        problems.append("holdout: not a verified replay of the committed draw")
    if held.get("windows") != HOLDOUT_WINDOWS or held.get("failure_count") != 0:
        problems.append(f"holdout: not {HOLDOUT_WINDOWS} windows with zero failures")
    if not isinstance(held.get("freeze_commit"), str) or not FULL_SHA.fullmatch(held["freeze_commit"]):
        problems.append("holdout: no full freeze id")
    return problems


def gate_c_problems(gate):
    """Why Gate C cannot support PASS_PENDING_L (empty: it can): 300 judged cases, none failed."""

    if gate.get("result") != "PASS":
        return [f"Gate C {gate.get('result')}"]
    if gate.get("cases") != C_CASES or gate.get("failed_cases") != 0 or gate.get("failures"):
        return [f"Gate C: not {C_CASES} cases with zero failures"]
    return []


# ===================================================================================================== records


REPORT_NAME = "run_report.json"
REPORT_COMMITTED = "reports/panchanga_transition_v1/run_report.json"   # the reviewed baseline, read from HEAD only
REPORT_VOLATILE = ("date", "source_revision", "python", "runtime_seconds", "engine_seconds_certification_set", "ci",
                   "official", "gates.C.seconds")


def run_report(record):
    """The deterministic part of the run record (GAP-1 report drift): the record less its volatile fields only (run
    metadata: date, revision, interpreter, timings, the CI run identity and the official-run decision)."""

    out = json.loads(json.dumps(record, default=str))
    for path in REPORT_VOLATILE:
        node, *rest = path.split(".")
        if not rest:
            out.pop(node, None)
            continue
        cur = out.get(node)
        for key in rest[:-1]:
            cur = cur.get(key) if isinstance(cur, dict) else None
        if isinstance(cur, dict):
            cur.pop(rest[-1], None)
    return out


def report_drift(report):
    """The regenerated run report against the one committed at HEAD, exactly (after public_safe). Absent is a failure:
    the first official run cannot pass this check, by design (its report is uploaded, reviewed and committed, and the
    next run at the new head must reproduce it)."""

    import check_artifact_drift as drift

    rel = REPORT_COMMITTED
    head = subprocess.run(["git", "-C", str(ROOT), "show", f"HEAD:{rel}"], capture_output=True, text=True)
    if head.returncode != 0:
        return [f"run report: {rel} is not committed at HEAD, so GAP-1 report drift cannot be assessed"]
    try:
        committed = json.loads(head.stdout)
    except ValueError:
        return ["run report: the committed report is not valid JSON"]
    safe, _withheld, _cut = public_safe(report)
    return [f"run report: {d}" for d in drift._differences(committed, safe)][:20]


def write_record(record):
    return write_public(run_out() / "interim_run.json", record)


# ===================================================================================================== main


def raw_provider_problems():
    """The state the certifier's raw provider calls depend on (Gate F's sweep, census and monitor, the independent hourly
    sweep, Gate C's conversion): the pinned tidal setting and the pinned effective Delta T, by both the flagged
    conversion `calc_ut` applies (`deltat_ex`, through the component's own check) and the unflagged `deltat` the
    certifier calls itself (CEO 7989883940). Observation only: nothing here calculates or repairs."""

    problems = []
    tid = swe.get_tid_acc()
    if tid != pt.PINNED_TID_ACC:
        problems.append(f"tidal acceleration {tid!r}, not {pt.PINNED_TID_ACC}")
    problems += pt._delta_t_read()[0]
    for jd, expected in pt.DELTA_T_REFERENCES:
        try:
            got = swe.deltat(jd) * 86400.0
        except Exception as error:  # noqa: BLE001 - unreadable is a failure
            problems.append(f"unflagged Delta T at JD {jd} could not be read ({type(error).__name__})")
            continue
        if not abs(got - expected) <= pt.DELTA_T_TOLERANCE_S:
            problems.append(f"unflagged Delta T at JD {jd} is {got!r} s, not {expected!r} s")
    return problems


def raw_state_problems(stage, prime=False):
    """The raw-call check at one stage, as fixed-template problems (empty: clean). With `prime`, the component's own
    unconditional priming and pre-check run first. Used before every phase of raw provider calls and after it, before its
    output is used or retained: in certify(), standalone --gate-f and --quick, both hourly paths (certification and
    holdout) and Gate C's case output (CEO 7989883940, 7992631413)."""

    try:
        if prime:
            pt._identity_before()
        problems = raw_provider_problems()
    except Exception as error:  # noqa: BLE001 - a refusal or an unreadable state is a failure
        problems = [f"{type(error).__name__}: {error}"]
    return [f"raw provider state {stage}: {p}" for p in problems[:5]]


def raw_checkpoint(gates, stage, prime=False):
    """certify()'s form of raw_state_problems: a bad state fails Gate H and ends the run (True)."""

    problems = raw_state_problems(stage, prime)
    if not problems:
        return False
    gates["H"] = {"result": "FAIL", "failures": problems}
    return True


def certify(args, seed_commit):
    started = time.time()
    record = {"component": "PANCHANGA_TRANSITION_V1", "certifier": "scripts/certify_panchanga_transitions.py",
              "design": "ADR-0164 as ratified under ADR-0165", "date": date.today().isoformat(),
              "source_revision": seed_commit, "python": sys.version.split()[0], "pyswisseph": swe.version,
              "mode": ("OFFICIAL (the CI oracle job)" if args.official else
                       "certification" if not args.dev_reuse_gate_f else
                       "DEVELOPMENT (stored Gate F reused; not evidence)")}
    if args.official:
        record["ci"] = {"run_id": os.environ.get("GITHUB_RUN_ID"), "sha": os.environ.get("GITHUB_SHA"),
                        "job": os.environ.get("GITHUB_JOB")}
        record["freeze_commit"] = args.freeze_commit
    withheld = []
    gates = {}
    if raw_checkpoint(gates, "before Gate F", prime=True):
        return finish_record(record, gates, started, args, withheld)
    if args.dev_reuse_gate_f:
        f = json.loads((OUT / "gate_f.json").read_text(encoding="utf-8"))
        rates = {tuple(k.split("/")): tuple(v) for k, v in f["rates"].items()}
    else:
        f, rates, _ = gate_f(seed_commit)
        if raw_checkpoint(gates, "after Gate F, before its output is retained"):
            return finish_record(record, gates, started, args, withheld)
        withheld += write_public(run_out() / "gate_f.json", f)
    gates["F"] = {"result": "PASS" if not f["failures"] else "FAIL", "failures": f["failures"][:20],
                  "rates": f["rates"], "tau_max": f["tau_max"]}
    frozen = all(pt.R_MIN.get(k) == v[0] and pt.R_MAX.get(k) == v[1] for k, v in rates.items())
    if not frozen:
        if not args.dev_patch_rates:
            gates["K"] = {"result": "FAIL", "failures": ["the module's frozen rates do not equal Gate F's output"]}
            return finish_record(record, gates, started, args, withheld)
        pt.R_MIN.update({k: v[0] for k, v in rates.items()})
        pt.R_MAX.update({k: v[1] for k, v in rates.items()})
        record["mode"] = "DEVELOPMENT (rates patched at runtime; not evidence)"
    windows = certification_windows()
    if args.dev_windows:
        windows = windows[:args.dev_windows]
        record["mode"] += f"; DEVELOPMENT subset of {args.dev_windows} windows"
    log(f"engine runs: {len(windows)} windows")
    t = time.time()
    runs = run_engine(pt, windows)
    engine_s = time.time() - t
    log(f"independent hourly sweep ({engine_s:.0f} s for the engine)")
    if raw_checkpoint(gates, "before the independent hourly sweep"):
        return finish_record(record, gates, started, args, withheld)
    sweeps = hourly(windows)
    if raw_checkpoint(gates, "after the independent hourly sweep, before it is used"):
        return finish_record(record, gates, started, args, withheld)
    fa = check_a(pt, runs, rates)
    fa += check_a_endpoints(pt, runs)
    n_tr = sum(len(tl.transitions) for *_, r in runs if not isinstance(r, Exception) for tl in kind_timelines(r).values())
    n_edge = sum(len(tl.edge_bands) for *_, r in runs if not isinstance(r, Exception) for tl in kind_timelines(r).values())
    flick = sum(tr.flicker_observed for *_, r in runs if not isinstance(r, Exception)
                for tl in kind_timelines(r).values() for tr in tl.transitions)
    gates["A"] = {"result": "PASS" if not fa else "FAIL", "failures": fa[:20], "windows": len(windows),
                  "transitions": n_tr, "edge_bands": n_edge, "flicker_observed": flick}
    fb, in_band = check_b(pt, runs, sweeps)
    gates["B"] = {"result": "PASS" if not fb else "FAIL", "failures": fb[:20],
                  "sweep_instants": sum(len(v) for v in sweeps.values()), "instants_inside_a_band": in_band}
    fd, n_mid = check_d(pt, runs)
    gates["D"] = {"result": "PASS" if not fd else "FAIL", "failures": fd[:20], "midpoints": n_mid}
    fe, extremes = check_e(runs, rates)
    gates["E"] = {"result": "PASS" if not fe else "FAIL", "failures": fe[:20], "duration_extremes": extremes}
    log("synthetic controls, refusals, coverage")
    fs = check_synthetic(pt)
    fh, refusals = check_h(pt)
    gates["H"] = {"result": "PASS" if not (fh or fs) else "FAIL", "failures": (fh + fs)[:20], "refusals": refusals,
                  "synthetic_controls": ("three roots in a cell, boundary at t0, a wrap through 360 deg, secant overshoot (fourth root), "
                                         "PR-1 violation, band overlap, range crossing")}
    g = gate_g()
    gates["G"] = {"result": "PASS" if not any(g.values()) else "FAIL", "checks": {k: v[:5] for k, v in g.items()}}
    log("mutants")
    ctx = {"windows": windows, "sweeps": sweeps, "rates": rates, "gate_f": f}
    mi = gate_i(ctx)
    if raw_checkpoint(gates, "after the mutants"):
        return finish_record(record, gates, started, args, withheld)
    gates["I"] = {"result": "PASS" if all(v["killed"] for v in mi.values()) and len(mi) == 22 else "FAIL", "mutants": mi}
    j = gate_j()
    fj = j["J1_pristine"] + j["J2_regenerated_drift"]
    gates["J"] = {"result": "PASS" if not fj else "FAIL", "J1_pristine": j["J1_pristine"][:20],
                  "J2_regenerated_drift": j["J2_regenerated_drift"][:20], "paths_checked": j["paths_checked"],
                  "evidence_checked": j["evidence_checked"], "base": "f920f14",
                  "evidence_rule": "J1: the strict standing rule of the count reconciliation, 265 -> 267 (65 lines)"}
    fk = check_k(pt, runs, rates, f)
    gates["K"] = {"result": "PASS" if not fk else "FAIL", "failures": fk[:20]}
    if args.holdout:
        log(f"holdout: the single draw at the freeze commit {seed_commit}")
        record["holdout"] = holdout_draw(seed_commit, rates)
    elif HOLDOUT_RECORD.exists():
        log("holdout: verifying the recorded draw (the same seed; no draw)")
        record["holdout"] = holdout_verify(rates, args.freeze_commit if args.official else None)
    elif args.official:
        record["holdout"] = {"result": "FAIL", "reason": "official run: no committed holdout record"}
    else:
        record["holdout"] = {"result": "NOT DRAWN", "reason": "drawn once, only after the freeze commit (s10.7)"}
    log("Gate C: the PyJHora oracle (C0 s12, revision 4)")
    t = time.time()
    gates["C"] = gate_c(rates, args.require_oracle or args.official)
    gates["C"]["seconds"] = round(time.time() - t, 1)
    if raw_checkpoint(gates, "after Gate C, before the record is written"):
        return finish_record(record, gates, started, args, withheld)
    record["engine_seconds_certification_set"] = round(engine_s, 1)
    return finish_record(record, gates, started, args, withheld)


GATE_L = {"result": "PENDING (CI)",
          "reason": "ADR-0164 s8: Gate L is 4 of 4 CI jobs green at the exact head; it is not evaluated inside this run"}


def run_verdict(gates, held):
    """FAIL if any gate or the holdout fails, or if a PASS is claimed on invalid evidence (a holdout that is not a
    verified 100-window replay, a Gate C short of 300 clean cases); PASS_PENDING_L only when Gates A to K all PASS and
    the holdout is a verified PASS (Gate L is CI, outside the run, so the run itself never reports PASS); otherwise
    INCOMPLETE (development only: an official run requires PASS_PENDING_L)."""

    results = [g.get("result") for g in gates.values()] + [held.get("result")]
    if "FAIL" in results:
        return "FAIL"
    if held.get("result") == "PASS" and held.get("mode") != "draw" and holdout_problems(held):
        return "FAIL"
    if gates.get("C", {}).get("result") == "PASS" and gate_c_problems(gates["C"]):
        return "FAIL"
    if set(gates) == set("ABCDEFGHIJK") and all(g.get("result") == "PASS" for g in gates.values()) \
            and not holdout_problems(held):
        return "PASS_PENDING_L"
    return "INCOMPLETE"


def official_problems(record, verdict, drift, withheld):
    """The official run (the CI oracle job) passes only on PASS_PENDING_L within the 40-minute budget, with nothing
    withheld as private from ANY output of the invocation and no GAP-1 report drift (CEO 7961769461 item 9, 7962708964
    item 2, 7965180455 item 2)."""

    problems = []
    if verdict != "PASS_PENDING_L":
        problems.append(f"verdict {verdict}; the official run requires PASS_PENDING_L")
    if not record["runtime_seconds"] <= RUN_BUDGET_S:
        problems.append(f"runtime {record['runtime_seconds']} s exceeds the {RUN_BUDGET_S} s budget")
    if withheld:
        problems.append(f"{len(withheld)} string(s) withheld as private from the written evidence")
    problems += drift
    return problems


def finish_record(record, gates, started, args, withheld=()):
    """Writes the run report, decides, and writes the run record and the manifest. For an official run every output is
    screened BEFORE the decision (the record, its CI metadata included, as well as the report and the gate files), and
    the decision is re-checked against the record as finally written; the fresh report is kept on every failure,
    including a missing baseline."""

    withheld = list(withheld)
    record["gates"] = gates
    record.setdefault("holdout", {"result": "NOT RUN", "reason": "the run stopped before the holdout"})
    record["L"] = dict(GATE_L)
    record["runtime_seconds"] = round(time.time() - started, 1)
    verdict = run_verdict(gates, record["holdout"])
    record["verdict"] = verdict
    record["completeness"] = pt.COMPLETENESS_WORDING
    report = run_report(record)
    withheld += write_public(run_out() / REPORT_NAME, report)
    if args.official:
        _safe, in_record, _cut = public_safe(record)
        withheld += in_record
        problems = official_problems(record, verdict, report_drift(report), withheld)
        record["official"] = {"result": "FAIL" if problems else "PASS", "problems": problems}
        if problems:
            record["verdict"] = verdict = "FAIL"
    final = write_record(record)
    if args.official and record["official"]["result"] == "PASS" and final:
        record["official"] = {"result": "FAIL",
                              "problems": [f"{len(final)} string(s) withheld from the run record as written"]}
        record["verdict"] = verdict = "FAIL"
        final = write_record(record)
    withheld += [w for w in final if not args.official]
    manifest = write_manifest({"mode": record.get("mode"), "verdict": verdict})
    if args.official and manifest and record["official"]["result"] == "PASS":
        record["official"] = {"result": "FAIL", "problems": [f"{len(manifest)} string(s) withheld from the manifest"]}
        record["verdict"] = verdict = "FAIL"
        write_record(record)
        write_manifest({"mode": record.get("mode"), "verdict": verdict})
    safe, _w, _c = public_safe(record)
    print(json.dumps({**{k: v["result"] for k, v in safe["gates"].items()}, "holdout": safe["holdout"]["result"],
                      "L": safe["L"]["result"]}))
    for k, v in safe["gates"].items():
        if v["result"] == "FAIL":
            print(k, json.dumps(v)[:3000])
    if args.official:
        print("official:", json.dumps(safe["official"])[:3000])
    if withheld:
        print(f"public safety: {len(withheld)} string(s) withheld as private ({', '.join(sorted(set(withheld)))})")
    print(f"PANCHANGA_TRANSITION_V1 CERTIFICATION {verdict} ({record['runtime_seconds']:.0f} s)")
    if args.official:
        return 0 if record["official"]["result"] == "PASS" else 3
    return 0 if verdict != "FAIL" else 3


DEV_FLAGS = (("--gate-f", "gate_f"), ("--quick", "quick"), ("--dev-reuse-gate-f", "dev_reuse_gate_f"),
             ("--dev-patch-rates", "dev_patch_rates"), ("--dev-windows", "dev_windows"), ("--holdout", "holdout"))


def resolve_seed(args, recorded):
    """The seed commit, or the reason the run is refused. Official: the approved full freeze id given by the workflow,
    no development mode and no draw, agreeing with --seed-commit and with the committed record. Otherwise: conflicting
    seeds are refused too."""

    if args.official:
        bad = [flag for flag, attr in DEV_FLAGS if getattr(args, attr)]
        if bad:
            return None, f"official run refused: {', '.join(bad)} (development modes and draws are never certification)"
        if not isinstance(args.freeze_commit, str) or not FULL_SHA.fullmatch(args.freeze_commit):
            return None, "official run refused: --freeze-commit must be the approved full 40-hex freeze id"
        venue = ci_oracle_job()
        if venue:
            return None, "official run refused: " + "; ".join(venue)
    if recorded is not None and not (isinstance(recorded, str) and FULL_SHA.fullmatch(recorded)):
        return None, "refused: the holdout record is unreadable or its freeze is not a full 40-hex commit id"
    claimed = [c for c in (args.freeze_commit, args.seed_commit, recorded) if c]
    if len(set(claimed)) > 1:
        return None, "refused: conflicting seeds (--freeze-commit, --seed-commit and the recorded freeze disagree)"
    if args.official:
        return args.freeze_commit, None
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    return (claimed[0] if claimed else head), None


def build_parser():
    parser = argparse.ArgumentParser()
    parser.add_argument("--gate-f", action="store_true", help="run Gate F alone and write gate_f.json")
    parser.add_argument("--quick", action="store_true", help="development only; never certification")
    parser.add_argument("--seed-commit", default=None)
    parser.add_argument("--freeze-commit", default=None, help="the approved full freeze id (required with --official)")
    parser.add_argument("--dev-reuse-gate-f", action="store_true", help="development only: reuse the stored gate_f.json")
    parser.add_argument("--dev-patch-rates", action="store_true", help="development only: patch unfrozen rates")
    parser.add_argument("--dev-windows", type=int, default=0, help="development only: a subset of windows")
    parser.add_argument("--holdout", action="store_true", help="the single holdout draw (only at the freeze commit)")
    parser.add_argument("--require-oracle", action="store_true",
                        help="Gate C must run (the Linux oracle job): FAIL, not NOT RUN, when it cannot")
    parser.add_argument("--official", action="store_true",
                        help="the CI oracle job's run: exit 0 only on a complete PASS_PENDING_L (implies --require-oracle)")
    parser.add_argument("--out-dir", default=None,
                        help="official: a fresh absolute directory outside the repository for this invocation's outputs")
    parser.add_argument("--handoff-nonce", default=None,
                        help="official: the workflow's fresh per-invocation nonce (32 lowercase hex) for the upload handoff")
    return parser


def read_recorded_freeze():
    try:
        return json.loads(HOLDOUT_RECORD.read_text(encoding="utf-8")).get("freeze_commit") \
            if HOLDOUT_RECORD.exists() else None
    except (OSError, ValueError, AttributeError):
        return False


def say(line):
    """Prints a line only after public_safe()."""

    print(public_safe([line])[0][0])


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.official:
        return official_main(args)
    if args.out_dir:
        problem = prepare_run_out(args.out_dir)
        if problem:
            print(problem.replace("official run refused", "refused"))
            return 2
    seed_commit, refusal = resolve_seed(args, read_recorded_freeze())
    if refusal:
        print(refusal)
        print("PANCHANGA_TRANSITION_V1 CERTIFICATION FAIL (refused before running)")
        return 2
    initialize_ephemeris()
    if args.gate_f or args.quick:
        problems = raw_state_problems("before Gate F", prime=True)
        if not problems:
            f, rates, intervals = gate_f(seed_commit, quick=args.quick)
            problems = raw_state_problems("after Gate F, before its output is used or retained")
        if problems:
            for line in problems:
                print(line)
            print("Gate F FAIL (provider state; nothing written)")
            return 3
        print(json.dumps({k: v for k, v in f.items() if k not in ("census",)}, indent=1, default=str)[:6000])
        print("census:", json.dumps({k: v for k, v in f["census"].items() if k != "boundaries_recorded"}, default=str))
        write_public(run_out() / ("gate_f_quick.json" if args.quick else "gate_f.json"), f)
        require("Gate F", f["failures"])
        print("Gate F PASS")
        return 0
    return certify(args, seed_commit)


def official_main(args):
    """The official run, bounded end to end (CEO 7965180455 item 2): its outputs go only to a fresh directory this
    invocation creates; a refusal writes a screened refusal record there; any error, in setup (the record, the seed, the
    ephemeris) or in the run, ends in a type-only diagnostic and a screened failure record, never a traceback. Once its
    fresh directory exists, the upload handoff is written last, after the final screened manifest (CEO 7978823918 item
    2); without it the workflow uploads nothing, and a run that would otherwise exit 0 exits 3."""

    code = official_body(args)
    if RUN_OUT is None:                    # refused before its fresh directory existed: nothing written, exit 2
        return code
    try:
        problem = write_handoff(args.handoff_nonce)
    except Exception as error:  # noqa: BLE001 - bounded
        problem = f"the handoff could not be written ({type_name(error)})"
    if problem:
        say(f"PANCHANGA_TRANSITION_V1 upload handoff NOT written: {problem}; nothing will be uploaded")
        return code or 3
    say("PANCHANGA_TRANSITION_V1 upload handoff written (the final screened manifest of this invocation)")
    return code


def official_body(args):
    if not NONCE.fullmatch(args.handoff_nonce or ""):
        say("official run refused: --handoff-nonce must be the workflow's fresh 32-hex nonce for this invocation")
        say("PANCHANGA_TRANSITION_V1 CERTIFICATION FAIL (refused before running; nothing written)")
        return 2
    try:
        problem = prepare_run_out(args.out_dir)
    except Exception as error:  # noqa: BLE001 - bounded
        problem = f"official run refused: --out-dir could not be created ({type_name(error)})"
    if problem:
        say(problem)
        say("PANCHANGA_TRANSITION_V1 CERTIFICATION FAIL (refused before running; nothing written)")
        return 2
    stage = "setup: the holdout record"
    try:
        recorded = read_recorded_freeze()
        stage = "setup: the seed and the venue"
        seed_commit, refusal = resolve_seed(args, recorded)
        if refusal:
            write_record({"component": "PANCHANGA_TRANSITION_V1", "verdict": "FAIL",
                          "official": {"result": "FAIL", "problems": [refusal]}})
            write_manifest({"mode": "OFFICIAL (refused before running)", "verdict": "FAIL"})
            say(refusal)
            say("PANCHANGA_TRANSITION_V1 CERTIFICATION FAIL (refused before running)")
            return 2
        stage = "setup: the ephemeris"
        initialize_ephemeris()
        stage = "the certification run"
        return certify(args, seed_commit)
    except Exception as error:  # noqa: BLE001 - official: a bounded diagnostic, never a traceback in the CI log
        diagnostic = f"uncaught {type_name(error)} during {stage}"
        try:
            write_record({"component": "PANCHANGA_TRANSITION_V1", "verdict": "FAIL",
                          "official": {"result": "FAIL", "problems": [diagnostic]}})
            write_manifest({"mode": "OFFICIAL (failed)", "verdict": "FAIL"})
        except Exception:  # noqa: BLE001 - the diagnostic below still prints
            pass
        say(f"PANCHANGA_TRANSITION_V1 CERTIFICATION FAIL ({diagnostic})")
        return 3


if __name__ == "__main__":
    sys.exit(main())
