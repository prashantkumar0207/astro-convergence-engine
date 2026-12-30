"""
PANCHANGA_TRANSITION_V1 (GAP-1): tithi, karana and yoga transitions.

Design: ADR-0164 as ratified by the owner under ADR-0165 (Option 1 of s11, with R1 to R3,
s11.7 to s11.14), the coverage and provider-identity contract of ADR-0163 s6, and ADR-0162
s6.1 item 2.

What it computes. For a UT window [t0, t1) and a certified profile, every change of
PANCHANGA_V1's karana, tithi and yoga classification (ADR-0055), located to a pair of
adjacent floats (lo, hi), with:

- the representative hi (the first float the per-target bisection finds with K >= j);
- the uncertainty band Z_j = [RD(lo - w), RU(hi + w)], w = RU(2 A / r_min) + ulp (s11.8): under
  the stated premises, PANCHANGA_V1's class outside every band equals the reported timeline, and
  inside Z_j it is j-1 or j (it may flicker there, and the result says so);
- the reference-relative envelope [hi - tau_j, hi + tau_j], tau_j = (eps_ref + 2 A) / r_min + ulp
  (s10.3, s11.2 item 5). It is not an absolute astronomical accuracy claim.

The classifier is never copied: every class comes from PANCHANGA_V1's own `karana_index`,
`tithi_index` and `yoga_index` on `sidereal_planet_position(..., strict=True)`, the same call
PANCHANGA_V1 makes. Tithi transitions are derived from karana transitions (ADR-0164 s2).

Completeness is conditional (s11.9): "complete outside the reported bands, conditional on PR-1b
and PR-2 (ADR-0164 s11.9)". The certified rates below come from Gate F of
`scripts/certify_panchanga_transitions.py`; Gate K checks that they equal Gate F's output.

Not computed: local day, vara, daylight divisions (GAP-2); nakshatra transitions; any Muhurta
rule or U assignment. Nothing certified is changed: this module only consumes PANCHANGA_V1,
`sidereal_planet_position` and `calc_ut_checked`.
"""

from __future__ import annotations

import bisect
import hashlib
import math
import os
from dataclasses import dataclass, field
from typing import Callable

import swisseph as swe

from engine.astrology.panchanga import karana_index, tithi_index, yoga_index
from engine.astrology.longitude_utils import normalize_longitude
from engine.astronomy.ephemeris import calc_ut_checked
from engine.astronomy.profile import (
    CalculationProfile,
    DEFAULT_PROFILE,
    KP_KRISHNAMURTI,
    PARASHARI_LAHIRI,
)
from engine.astronomy.sidereal_planets import sidereal_planet_position

COMPONENT = "PANCHANGA_TRANSITION_V1"
VERSION = "1.0.0"

INF = math.inf

# ----------------------------------------------------------------------------- frozen design values

#: Supported UT range for the Sun and the Moon (ADR-0163 s6.2, provisional Sun and Moon contract).
SUPPORT_LO = 2378497.5
SUPPORT_HI = 2597640.5
#: One float step over all of the supported range (2^21 <= JD < 2^22).
ULP = 2.0 ** -31
assert math.ulp(SUPPORT_LO) == ULP and math.ulp(SUPPORT_HI) == ULP

GRID_STEP_DAYS = 0.5                 # s4 step 2; E and S move under 9 deg per step
MAX_WINDOW_DAYS = 40.0               # s6 resource bound
A_DEG = 1.0 / 3600.0                 # PR-1 (s11.2): 1 arcsec
EPS_REF_DEG = 50.0 / 3600.0          # s10.3: reference-relative budget
B_CEILING = 1.0                      # deg/day^2 (s10.1), justified in Gate F
TOL = 1e-10                          # PANCHANGA_V1's promote-up (ADR-0055 item 1)

KARANA_SPAN, KARANA_COUNT = 6.0, 60
YOGA_SPAN, YOGA_COUNT = 360.0 / 27.0, 27

#: The certified profiles (both use the default sidereal mode).
CERTIFIED_PROFILES = {PARASHARI_LAHIRI.name: PARASHARI_LAHIRI, KP_KRISHNAMURTI.name: KP_KRISHNAMURTI}

# ----------------------------------------------------------------------------- provider identity pins

PINNED_SWE_VERSION = "2.10.03"
#: name -> (SHA-256, header start TT, header end TT, DE number); ADR-0163 s6.2, CHECKSUMS.sha256.
PINNED_FILES = {
    "sepl_18.se1": ("ca1393ceab3a44fbc895887cf789c68819ae6a1cbc9b22225872dbe4ccd99a66",
                    2378496.5, 2597651.3591467496, 441),
    "semo_18.se1": ("1ca07bd67c24374d77226180c20a4f9996cba013697894810518e7eb582ca4f7",
                    2378487.555370702, 2597656.4574524714, 441),
}
REQUIRED_OPEN = ("sepl_18.se1", "semo_18.se1")
#: The tidal-acceleration setting the pinned files give (s11.11).
PINNED_TID_ACC = -25.936
PRIMING_INSTANT = 2451545.0
#: The effective Delta T, seconds, that `calc_ut` applies to a Swiss Ephemeris call (`swe.deltat_ex(jd, FLG_SWIEPH)`),
#: pinned from the pinned provider and files with automatic Delta T, at four distinct dates (1900.0, 1940.0, 1980.0 and
#: 2000.0 UT; s11.11 as clarified, CEO 7989883940). Any two expected values differ by at least 13.29 s and none is
#: within 1.95 s of zero, so no constant override (`swe.set_delta_t_userdef`), zero or a value matching one date
#: included, can match all four. Independently, each agrees with the IAE table (`solar_return_references.DELTA_T`)
#: within the existing 2 s allowance (largest 0.76 s, at 1900.0); the tests check both properties.
DELTA_T_REFERENCES = (
    (2415020.5, -1.9533257607576775),
    (2429629.5, 24.427761460718465),
    (2444239.5, 50.5387),
    (2451544.5, 63.8285),
)
#: 1e-6 s moves the Moon by under 1e-6 arcsec (it moves under 0.000178 deg/s), far inside A = 1 arcsec, and far below
#: the 13.29 s separation; it only absorbs rounding in the provider's own arithmetic.
DELTA_T_TOLERANCE_S = 1e-6

# ----------------------------------------------------------------------------- Gate F certified rates

#: deg/day, from Gate F over all of C on the h = 0.5 grid (s10.1 with s11.2 item 1), frozen from the full-domain run
#: of 2026-12-21 (`reports/panchanga_transition_v1/gate_f.json`; 438287 instants per profile):
#: r_min = min secant - B h / 2 - 2 A / h - 1e-9; r_max = max secant + B h / 2 + 2 A / h + 1e-9.
R_MIN = {
    ("E", "parashari_lahiri"): 10.490988606428864,
    ("E", "kp_krishnamurti"): 10.490988606428864,
    ("S", "parashari_lahiri"): 12.472417879342238,
    ("S", "kp_krishnamurti"): 12.472417879342238,
}
R_MAX = {
    ("E", "parashari_lahiri"): 14.640479808715035,
    ("E", "kp_krishnamurti"): 14.640479808715035,
    ("S", "parashari_lahiri"): 16.664443498984774,
    ("S", "kp_krishnamurti"): 16.664443498984774,
}

COMPLETENESS_WORDING = "complete outside the reported bands, conditional on PR-1b and PR-2 (ADR-0164 s11.9)"


def band_half_width(r_min: float) -> float:
    """w = RU(2 A / r_min) + ulp (s11.8)."""

    return math.nextafter(2.0 * A_DEG / r_min, INF) + ULP


def envelope_half_width(r_min: float) -> float:
    """tau_j = (eps_ref + 2 A) / r_min + ulp (s11.2 item 5)."""

    return (EPS_REF_DEG + 2.0 * A_DEG) / r_min + ULP


def tau_max() -> float:
    """The single conservative pre-guard and edge-search margin: the largest tau over E, S and both profiles."""

    return max(envelope_half_width(r) for r in R_MIN.values())


# ----------------------------------------------------------------------------- refusals


class TransitionRequestError(ValueError):
    """Base class: the request is refused; no partial result is ever returned."""


class NonFiniteWindowError(TransitionRequestError):
    pass


class EmptyWindowError(TransitionRequestError):
    pass


class WindowTooLongError(TransitionRequestError):
    pass


class NonStrictRequestError(TransitionRequestError):
    pass


class UncertifiedProfileError(TransitionRequestError):
    pass


class PreSearchCoverageError(TransitionRequestError):
    pass


class PostSearchCoverageError(TransitionRequestError):
    pass


class ProviderIdentityError(TransitionRequestError):
    pass


class StaleProviderStateError(TransitionRequestError):
    pass


class PR1ViolationError(TransitionRequestError):
    """A classification outside the band claims: a detected violation of PR-1 (s11.3, s11.8)."""


class BandOverlapError(TransitionRequestError):
    pass


class InternalConsistencyError(RuntimeError):
    """A self-check failed (s10.2); never a partial result."""


# ----------------------------------------------------------------------------- output


@dataclass(frozen=True)
class Transition:
    kind: str                      # "karana", "tithi" or "yoga"
    ordinal: int                   # cumulative target ordinal j (relative to the request's base)
    old_index: int
    new_index: int
    lo: float                      # adjacent floats, K(lo) < j <= K(hi)
    hi: float                      # the representative (instant)
    band: tuple[float, float]      # Z_j = [a_j, b_j], closed
    envelope: tuple[float, float]  # [hi - tau_j, hi + tau_j]
    tau: float
    flicker_observed: bool
    representative_outside_window: bool = False


@dataclass(frozen=True)
class KindTimeline:
    kind: str
    index_at_t0: int
    classes_at_t0: tuple[int, ...]     # one class, or (j-1, j) when t0 lies in a band
    classes_at_end: tuple[int, ...]    # at prev(t1), likewise
    transitions: tuple[Transition, ...]
    edge_bands: tuple[Transition, ...]
    endpoint_in_band: tuple[bool, bool]


@dataclass(frozen=True)
class TransitionResult:
    t0: float
    t1: float
    profile: str
    sun_at_t0: tuple[float, ...]       # the classifier inputs at t0 (six values each)
    moon_at_t0: tuple[float, ...]
    karana: KindTimeline
    tithi: KindTimeline
    yoga: KindTimeline
    provenance: dict = field(compare=False)


# ----------------------------------------------------------------------------- provider identity and state


def _sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _opened_files() -> dict:
    """The ephemeris files the provider actually has open, hashed (ADR-0163 s6.8)."""

    found = {}
    for slot in range(5):
        path, start, end, denum = swe.get_current_file_data(slot)
        if not path:
            continue
        name = os.path.basename(path)
        if name not in PINNED_FILES:
            raise ProviderIdentityError(f"provider identity: an unpinned ephemeris file is open: {name}")
        sha = _sha256(path)
        pin_sha, pin_start, pin_end, pin_de = PINNED_FILES[name]
        if sha != pin_sha:
            raise ProviderIdentityError(f"provider identity: {name} has SHA-256 {sha}, not the pinned value")
        if (start, end, denum) != (pin_start, pin_end, pin_de):
            raise ProviderIdentityError(f"provider identity: {name} header range {start}..{end} DE{denum} is not pinned")
        found[name] = {"sha256": sha, "header_tt": [start, end], "de": denum}
    missing = [name for name in REQUIRED_OPEN if name not in found]
    if missing:
        raise ProviderIdentityError(f"provider identity: required files not open after the probe calls: {missing}")
    return found


def _identity_before() -> dict:
    """Before each request: version, an unconditional discarded priming call, the tidal-acceleration state, the
    effective Delta T at the reference dates and the files actually opened (ADR-0163 s6.4, s6.8; ADR-0164 s11.3 H,
    s11.11 as clarified, CEO 7989883940). Nothing is computed for the request until all of these hold."""

    if swe.version != PINNED_SWE_VERSION:
        raise ProviderIdentityError(f"provider identity: pyswisseph {swe.version}, not {PINNED_SWE_VERSION}")
    calc_ut_checked(PRIMING_INSTANT, swe.SUN, swe.FLG_SWIEPH, strict=True)
    calc_ut_checked(PRIMING_INSTANT, swe.MOON, swe.FLG_SWIEPH, strict=True)
    tid = swe.get_tid_acc()
    if tid != PINNED_TID_ACC:
        calc_ut_checked(PRIMING_INSTANT, swe.SUN, swe.FLG_SWIEPH, strict=True)
        tid = swe.get_tid_acc()
        if tid != PINNED_TID_ACC:
            raise StaleProviderStateError(f"provider state: tidal acceleration {tid}, not {PINNED_TID_ACC}, after priming")
    delta_t = _effective_delta_t("provider state")
    files = _opened_files()
    return {"pyswisseph": swe.version, "tidal_acceleration": tid, "delta_t_s": delta_t, "files": files}


def _delta_t_read() -> tuple:
    """ONE read of the effective Delta T at every reference date, checked against its pin: (problems, values). The
    problems are fixed templates (empty when clean); the values are exactly the ones checked. Reading it changes no
    provider state (no calculation, no repair). Internal: not a public callable (ADR-0166 s2 scope, CEO 7992631413)."""

    problems, values = [], []
    for jd, expected in DELTA_T_REFERENCES:
        try:
            got = swe.deltat_ex(jd, swe.FLG_SWIEPH) * 86400.0
        except Exception as error:  # noqa: BLE001 - an unreadable state is a refusal, never a pass
            problems.append(f"effective Delta T at JD {jd} could not be read ({type(error).__name__})")
            values.append(None)
            continue
        values.append(got)
        if not (math.isfinite(got) and abs(got - expected) <= DELTA_T_TOLERANCE_S):
            problems.append(f"effective Delta T at JD {jd} is {got!r} s, not {expected!r} s")
    return problems, values


def _effective_delta_t(context: str) -> list:
    """Refuses unless the effective Delta T equals the pins at every reference date (a user-defined Delta T, zero
    included, or any other change of the conversion). Returns the validated snapshot itself, never a second read."""

    problems, values = _delta_t_read()
    if problems:
        raise StaleProviderStateError(f"{context}: " + "; ".join(problems))
    return values


def _identity_after(before: dict) -> None:
    """After the request: the same state and files, or the result is discarded."""

    tid = swe.get_tid_acc()
    if tid != PINNED_TID_ACC:
        raise StaleProviderStateError(f"provider state changed during the request: tidal acceleration {tid}")
    _effective_delta_t("provider state changed during the request")
    files = _opened_files()
    if files != before["files"]:
        raise ProviderIdentityError("provider identity changed during the request; the result is discarded")


# ----------------------------------------------------------------------------- evaluation


@dataclass(frozen=True)
class Sample:
    """One evaluated instant: raw (normalized) E and S, PANCHANGA_V1's classes, and the inputs."""

    t: float
    e_raw: float
    karana: int
    s_raw: float
    yoga: int
    tithi: int
    sun: tuple[float, ...] = ()
    moon: tuple[float, ...] = ()


def provider_evaluator(profile: CalculationProfile) -> Callable[[float], Sample]:
    """The real evaluator: PANCHANGA_V1's classification on the certified strict path."""

    mode = profile.ayanamsa_mode

    def evaluate(t: float) -> Sample:
        sun = sidereal_planet_position(t, swe.SUN, mode, True)
        moon = sidereal_planet_position(t, swe.MOON, mode, True)
        sun_lon, moon_lon = sun.longitude, moon.longitude
        return Sample(
            t=t,
            e_raw=normalize_longitude(moon_lon - sun_lon),
            karana=karana_index(sun_lon, moon_lon),
            s_raw=normalize_longitude(sun_lon + moon_lon),
            yoga=yoga_index(sun_lon, moon_lon),
            tithi=tithi_index(sun_lon, moon_lon),
            sun=(sun.longitude, sun.latitude, sun.distance, sun.speed_longitude, sun.speed_latitude, sun.speed_distance),
            moon=(moon.longitude, moon.latitude, moon.distance, moon.speed_longitude, moon.speed_latitude,
                  moon.speed_distance),
        )

    return evaluate


# ----------------------------------------------------------------------------- the search core

_FUNCTIONS = {
    "E": ("e_raw", "karana", KARANA_SPAN, KARANA_COUNT),
    "S": ("s_raw", "yoga", YOGA_SPAN, YOGA_COUNT),
}


def _raw(fn: str, s: Sample) -> float:
    """The raw (normalized) value of E or S; a direct field read, no dynamic dispatch."""

    return s.e_raw if fn == "E" else s.s_raw


def _cls(fn: str, s: Sample) -> int:
    """PANCHANGA_V1's class for E (karana) or S (yoga); a direct field read."""

    return s.karana if fn == "E" else s.yoga


class _Core:
    """The per-request search over one evaluator: grid, per-target bisection, bands, checks.

    Generic in the evaluator, so the certifier also runs it on synthetic functions whose
    answer is known independently (ADR-0164 s10.2 controls; mutants M12, M14, M19)."""

    def __init__(self, evaluate: Callable[[float], Sample], t0: float, t1: float, margin: float):
        self.evaluate_raw = evaluate
        self.t0, self.t1, self.margin = t0, t1, margin
        self.cache: dict[float, Sample] = {}
        lo = math.nextafter(t0 - margin, -INF)
        hi = math.nextafter(t1 + margin, -INF)
        grid = [lo]
        k = 1
        while t0 - margin + k * GRID_STEP_DAYS < hi:
            grid.append(t0 - margin + k * GRID_STEP_DAYS)
            k += 1
        grid.append(hi)
        self.grid = grid

    def planned_instants(self) -> list[float]:
        return list(self.grid)

    def sample(self, t: float) -> Sample:
        if t in self.cache:
            return self.cache[t]
        s = self.evaluate_raw(t)
        self.cache[t] = s
        return s

    # -- unwrapping and the cumulative ordinal (s10.2)

    def unwrap_grid(self, fn: str) -> list[float]:
        out = []
        prev = None
        for g in self.grid:
            raw = _raw(fn, self.sample(g))
            if prev is None:
                out.append(raw)
            else:
                out.append(out[-1] + ((raw - prev + 180.0) % 360.0 - 180.0))
            prev = raw
        return out

    def unwrapped(self, fn: str, t: float, gvals: list[float]) -> float:
        i = bisect.bisect_right(self.grid, t) - 1
        i = min(max(i, 0), len(self.grid) - 2)
        a, b = self.grid[i], self.grid[i + 1]
        pred = gvals[i] + (gvals[i + 1] - gvals[i]) * (t - a) / (b - a)
        raw = _raw(fn, self.sample(t))
        return raw + 360.0 * round((pred - raw) / 360.0)

    def ordinal(self, fn: str, t: float, gvals: list[float]) -> int:
        _, _, span, count = _FUNCTIONS[fn]
        c = _cls(fn, self.sample(t))
        value = self.unwrapped(fn, t, gvals)
        cycle = round((value - span * (c - 1) - span / 2.0) / 360.0)
        return cycle * count + (c - 1)

    # -- per-target bisection over floats (s10.2). The side of every evaluated instant is K(x) >= j,
    #    never a tolerance test. Candidates only propose instants: secant steps on the unwrapped value
    #    (accepted only strictly inside the bracket), then a gallop around the estimate, then bisection
    #    down to two adjacent floats.

    def locate(self, fn: str, j: int, lo: float, hi: float, gvals: list[float]) -> tuple[float, float]:
        _, _, span, count = _FUNCTIONS[fn]
        cycle, pos = divmod(j, count)
        theta = 360.0 * cycle + (span * pos - TOL if pos else 0.0)

        def probe(x):
            nonlocal lo, hi
            k = self.ordinal(fn, x, gvals)
            if k >= j:
                hi = x
            else:
                lo = x
            return k >= j

        def mid():
            x = lo + (hi - lo) / 2.0
            return x if lo < x < hi else math.nextafter(lo, INF)

        pts = [(lo, self.unwrapped(fn, lo, gvals) - theta), (hi, self.unwrapped(fn, hi, gvals) - theta)]
        x = None
        for _ in range(12):
            if math.nextafter(lo, INF) >= hi:
                return lo, hi
            (xa, fa), (xb, fb) = pts[-2], pts[-1]
            x = xb - fb * (xb - xa) / (fb - fa) if fb != fa else None
            if x is not None and not lo < x < hi and min(abs(x - lo), abs(x - hi)) < 64 * ULP:
                x = lo if abs(x - lo) <= abs(x - hi) else hi        # the estimate is at an end: gallop from it
                break
            if x is None or not lo < x < hi:
                x = mid()
            probe(x)
            pts.append((x, self.unwrapped(fn, x, gvals) - theta))
            if abs(x - xb) < 64 * ULP:
                break
        if x is not None and math.nextafter(lo, INF) < hi:
            right = x == hi
            d = ULP
            while math.nextafter(lo, INF) < hi:
                y = x - d if right else x + d
                if not lo < y < hi:
                    break
                if probe(y) != right:
                    break
                x, d = y, d * 4.0
        while math.nextafter(lo, INF) < hi:
            probe(mid())
        return lo, hi

    # -- phase 1: search one function

    def search(self, fn: str) -> dict:
        gvals = self.unwrap_grid(fn)
        gk = [self.ordinal(fn, g, gvals) for g in self.grid]
        found = []
        for i in range(len(self.grid) - 1):
            for j in range(gk[i] + 1, gk[i + 1] + 1):
                lo, hi = self.locate(fn, j, self.grid[i], self.grid[i + 1], gvals)
                found.append((j, lo, hi))
        found.sort()
        js = [f[0] for f in found]
        if js and js != list(range(js[0], js[0] + len(js))):
            raise InternalConsistencyError(f"{fn}: target ordinals are not consecutive: {js}")
        return {"fn": fn, "gvals": gvals, "found": found}

    # -- phase 2: brackets, bands and the closed-form count instants

    def bands(self, st: dict, r_min: float) -> None:
        fn, gvals, found = st["fn"], st["gvals"], st["found"]
        w = band_half_width(r_min)
        bands = []
        for j, lo, hi in found:
            if math.nextafter(lo, INF) != hi:
                raise InternalConsistencyError(f"{fn}: bracket for {j} is not two adjacent floats")
            k_lo, k_hi = self.ordinal(fn, lo, gvals), self.ordinal(fn, hi, gvals)
            if not k_lo < j <= k_hi:
                raise InternalConsistencyError(f"{fn}: bracket for {j} does not straddle it ({k_lo}, {k_hi})")
            if (k_lo, k_hi) != (j - 1, j):
                raise PR1ViolationError(f"{fn}: a class other than j-1 or j at the bracket of {j}: ({k_lo}, {k_hi})")
            bands.append((math.nextafter(lo - w, -INF), math.nextafter(hi + w, INF)))
        for (a1, b1), (a2, b2) in zip(bands, bands[1:]):
            if a2 <= b1:
                raise BandOverlapError(f"{fn}: two uncertainty bands overlap ({a1!r}..{b1!r} and {a2!r}..{b2!r})")
        st.update(w=w, tau=envelope_half_width(r_min), band_list=bands)

        # The closed-form count with each endpoint moved out of any band (s11.3), so that the count
        # instant prev(e*) lies strictly outside Z_j.
        def moved(e):
            for n, (a, b) in enumerate(bands):
                if a <= e <= b:
                    if found[n][2] >= e:
                        return a, True
                    return math.nextafter(math.nextafter(b, INF), INF), True
            return e, False

        (e0, in0), (e1, in1) = moved(self.t0), moved(self.t1)
        st["endpoint_in_band"] = (in0, in1)
        st["count_closed"] = (self.ordinal(fn, math.nextafter(e1, -INF), gvals)
                              - self.ordinal(fn, math.nextafter(e0, -INF), gvals))

    # -- phase 3: judge every evaluated instant, then build the output

    def finish(self, st: dict) -> dict:
        fn, gvals, found, bands = st["fn"], st["gvals"], st["found"], st["band_list"]
        _, cls, span, count = _FUNCTIONS[fn]
        t0, t1, w, tau = self.t0, self.t1, st["w"], st["tau"]
        # Inside a band the class is j-1 or j; outside every band, within the judged zone, it equals
        # the reported timeline (s11.3's G1-D2 self-check; s11.8 claims 1 and 2).
        judged_lo = self.grid[0] + w + 4 * ULP
        judged_hi = self.grid[-1] - w - 4 * ULP
        his = [f[2] for f in found]
        starts = [b[0] for b in bands]
        base = (found[0][0] - 1) if found else None
        inside = [[] for _ in found]
        outside = []
        for t in sorted(self.cache):
            k = self.ordinal(fn, t, gvals)
            n = bisect.bisect_right(starts, t) - 1
            if n >= 0 and t <= bands[n][1]:
                j = found[n][0]
                if k not in (j - 1, j):
                    raise PR1ViolationError(f"{fn}: class ordinal {k} inside the band of {j} at {t!r}")
                inside[n].append(k)
            elif judged_lo <= t <= judged_hi:
                outside.append((t, k))
        for t, k in outside:
            expected = (base + bisect.bisect_right(his, t)) if base is not None else outside[0][1]
            if k != expected:
                raise PR1ViolationError(f"{fn}: class ordinal {k} outside every band at {t!r}; the timeline says {expected}")
        flicker = [any(b < a for a, b in zip(ks, ks[1:])) for ks in inside]

        def make(n, outside_window):
            j, lo, hi = found[n]
            return Transition(
                kind=cls, ordinal=j, old_index=(j - 1) % count + 1, new_index=j % count + 1, lo=lo, hi=hi,
                band=bands[n], envelope=(hi - tau, hi + tau), tau=tau, flicker_observed=flicker[n],
                representative_outside_window=outside_window)

        members = [make(n, False) for n, (j, lo, hi) in enumerate(found) if t0 <= hi < t1]
        edges = [make(n, True) for n, (j, lo, hi) in enumerate(found)
                 if not t0 <= hi < t1 and bands[n][0] < t1 and bands[n][1] >= t0]
        if st["count_closed"] != len(members):
            raise InternalConsistencyError(f"{fn}: {len(members)} transitions; the closed form gives {st['count_closed']}")

        def classes_at(t):
            c = _cls(fn, self.sample(t))
            for n, (a, b) in enumerate(bands):
                if a <= t <= b:
                    j = found[n][0]
                    return c, ((j - 1) % count + 1, j % count + 1)
            return c, (c,)

        c0, at0 = classes_at(t0)
        _, at_end = classes_at(math.nextafter(t1, -INF))
        return {"found": found, "bands": bands, "members": members, "edges": edges, "index_at_t0": c0,
                "classes_at_t0": at0, "classes_at_end": at_end, "endpoint_in_band": st["endpoint_in_band"],
                "w": w, "tau": tau, "count": st["count_closed"]}

    def run(self, r_min_e: float, r_min_s: float) -> tuple[dict, dict]:
        se, ss = self.search("E"), self.search("S")
        self.bands(se, r_min_e)
        self.bands(ss, r_min_s)
        return self.finish(se), self.finish(ss)


def _derive_tithi(core: _Core, karana: dict) -> dict:
    """Tithi transitions are exactly the karana transitions to an odd karana index (s2)."""

    def to_tithi(tr: Transition, outside: bool) -> Transition:
        return Transition(
            kind="tithi", ordinal=tr.ordinal // 2, old_index=(tr.new_index - 1) // 2 if tr.new_index > 1 else 30,
            new_index=(tr.new_index + 1) // 2, lo=tr.lo, hi=tr.hi, band=tr.band, envelope=tr.envelope, tau=tr.tau,
            flicker_observed=tr.flicker_observed, representative_outside_window=outside)

    members = [to_tithi(t, False) for t in karana["members"] if t.new_index % 2 == 1]
    edges = [to_tithi(t, True) for t in karana["edges"] if t.new_index % 2 == 1]
    for tr in members + edges:
        if (core.sample(tr.lo).tithi, core.sample(tr.hi).tithi) != (tr.old_index, tr.new_index):
            raise InternalConsistencyError(f"tithi at the bracket of {tr.hi!r} is not ({tr.old_index}, {tr.new_index})")

    def pair(classes):
        if len(classes) == 1:
            return ((classes[0] + 1) // 2,)
        old, new = classes
        if new % 2 == 1:
            return ((old + 1) // 2, (new + 1) // 2)
        return ((new + 1) // 2,)

    # s11.3's endpoint flag for tithi: an endpoint (t0 or t1, the instants the karana count moves out of a band) lies
    # in a TITHI band, i.e. in the band of a karana transition to an odd karana index (60 -> 1 wraps to tithi 30 -> 1).
    # A karana band to an even index is not a tithi band, so the karana flag is not inherited.
    def in_tithi_band(e):
        return any(a <= e <= b and (j % 60 + 1) % 2 == 1
                   for (j, _lo, _hi), (a, b) in zip(karana["found"], karana["bands"]))

    return {"members": members, "edges": edges, "index_at_t0": core.sample(core.t0).tithi,
            "classes_at_t0": pair(karana["classes_at_t0"]), "classes_at_end": pair(karana["classes_at_end"]),
            "endpoint_in_band": (in_tithi_band(core.t0), in_tithi_band(core.t1))}


# ----------------------------------------------------------------------------- guards


def _validate(t0: float, t1: float, profile: CalculationProfile, strict: bool) -> None:
    if not (isinstance(t0, (int, float)) and isinstance(t1, (int, float)) and math.isfinite(t0) and math.isfinite(t1)):
        raise NonFiniteWindowError(f"the window ends must be finite numbers: {t0!r}, {t1!r}")
    if not t1 > t0:
        raise EmptyWindowError(f"the window is empty: t1 {t1!r} <= t0 {t0!r}")
    if t1 - t0 > MAX_WINDOW_DAYS:
        raise WindowTooLongError(f"the window is {t1 - t0} days, over the {MAX_WINDOW_DAYS}-day resource bound")
    if strict is not True:
        raise NonStrictRequestError("strict=False is refused: Moshier values are never accepted")
    name = profile.name if isinstance(profile, CalculationProfile) else None
    if name not in CERTIFIED_PROFILES or CERTIFIED_PROFILES[name] != profile:
        raise UncertifiedProfileError(f"profile {(profile if name is None else name)!r} is not certified for this component")


def _pre_search_guard(t0: float, t1: float, margin: float) -> None:
    """D_req = [t0 - m, t1 + m], m = tau_max + 4 ulp: every planned instant and every band or envelope
    the request could produce lies inside it (ADR-0163 s6.3; ADR-0164 s10.5, s11.14)."""

    lo, hi = t0 - margin - 4 * ULP, t1 + margin + 4 * ULP
    if lo < SUPPORT_LO:
        raise PreSearchCoverageError(f"coverage: the request needs UT {lo!r}, below the supported start {SUPPORT_LO}")
    if hi > SUPPORT_HI:
        raise PreSearchCoverageError(f"coverage: the request needs UT {hi!r}, above the supported end {SUPPORT_HI}")


def _post_search_guard(instants, timelines) -> None:
    """Every instant actually evaluated, every band and every envelope produced lies inside the range."""

    for t in instants:
        if not SUPPORT_LO <= t <= SUPPORT_HI:
            raise PostSearchCoverageError(f"coverage: an evaluated instant {t!r} lies outside the supported range")
    for tl in timelines:
        for tr in list(tl["members"]) + list(tl["edges"]):
            for x in (*tr.band, *tr.envelope):
                if not SUPPORT_LO <= x <= SUPPORT_HI:
                    raise PostSearchCoverageError(f"coverage: a produced band or envelope reaches {x!r}, outside the range")


# ----------------------------------------------------------------------------- public entry point


def _timeline(kind: str, d: dict) -> KindTimeline:
    return KindTimeline(kind=kind, index_at_t0=d["index_at_t0"], classes_at_t0=tuple(d["classes_at_t0"]),
                        classes_at_end=tuple(d["classes_at_end"]), transitions=tuple(d["members"]),
                        edge_bands=tuple(d["edges"]), endpoint_in_band=tuple(d["endpoint_in_band"]))


def panchanga_transitions(
    t0: float,
    t1: float,
    profile: CalculationProfile = DEFAULT_PROFILE,
    strict: bool = True,
) -> TransitionResult:
    """Every karana, tithi and yoga transition of PANCHANGA_V1 in the UT window [t0, t1).

    Refuses (never truncates) on a non-finite or empty window, a window over 40 days, strict=False,
    an uncertified profile, the coverage guards, a provider identity or state mismatch, a detected
    PR-1 violation or overlapping bands."""

    _validate(t0, t1, profile, strict)
    margin = tau_max()
    _pre_search_guard(t0, t1, margin)
    before = _identity_before()
    core = _Core(provider_evaluator(profile), t0, t1, margin)
    at_t0 = core.sample(t0)
    rates = {fn: R_MIN[(fn, profile.name)] for fn in ("E", "S")}
    karana, yoga = core.run(rates["E"], rates["S"])
    tithi = _derive_tithi(core, karana)
    _post_search_guard(core.cache, (karana, yoga, tithi))
    _identity_after(before)
    provenance = {
        "component": COMPONENT,
        "version": VERSION,
        "adr": "ADR-0164 (ratified under ADR-0165)",
        "profile": profile.name,
        "ayanamsa_mode": profile.ayanamsa_mode,
        "provider": before,
        "supported_range_ut": [SUPPORT_LO, SUPPORT_HI],
        "grid_step_days": GRID_STEP_DAYS,
        "A_deg": A_DEG,
        "eps_ref_deg": EPS_REF_DEG,
        "r_min": {fn: rates[fn] for fn in rates},
        "r_max": {fn: R_MAX[(fn, profile.name)] for fn in rates},
        "band_half_width": {"E": karana["w"], "S": yoga["w"]},
        "envelope_half_width": {"E": karana["tau"], "S": yoga["tau"]},
        "tau_max": margin,
        "evaluated_instants": len(core.cache),
        "completeness": COMPLETENESS_WORDING,
    }
    return TransitionResult(t0=t0, t1=t1, profile=profile.name, sun_at_t0=at_t0.sun, moon_at_t0=at_t0.moon,
                            karana=_timeline("karana", karana), tithi=_timeline("tithi", tithi),
                            yoga=_timeline("yoga", yoga), provenance=provenance)
