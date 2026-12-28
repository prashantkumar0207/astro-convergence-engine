"""Gate C of PANCHANGA_TRANSITION_V1 (ADR-0164 s10.3; C0 s12 revision 4 under CEO disposition 7951726145): unit tests and
negative controls, run with a synthetic oracle adapter. PyJHora is never imported or run here; Gate C itself counts only
in the Linux oracle job. A gate that cannot fail is not evidence: every control below must be rejected, and each sits
next to an unperturbed twin that passes.

The synthetic model: Sun = 280 + 1 deg/day (t - T); a smooth E_s = e0 + 11 deg/day (t - T); the oracle's evaluated
E = E_s + frame + p_or(t) (frame -20 arcsec: the geometric convention); the engine's evaluated E = E_s + plateau(t).
"""

from __future__ import annotations

import ast
import copy
import hashlib
import math
import sys
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace as NS

import pytest
import swisseph as swe

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import certify_panchanga_transitions as cert  # noqa: E402

T = 2451545.0
AS = 1.0 / 3600.0
SEC = 1.0 / 86400.0
LAHIRI = "parashari_lahiri"
R_MIN = {fn: cert.pt.R_MIN[(fn, LAHIRI)] for fn in ("E", "S")}
SPAN = {"tithi": 12.0, "karana": 6.0, "yoga": 360.0 / 27.0}


class Scenario:
    def __init__(self, jd, e0, frame=-20 * AS, p_or=None, plateau=None, vm=12.0, vs=1.0, day=24.0, sun0=280.0):
        self.jd, self.e0, self.frame, self.vm, self.vs, self.day, self.sun0 = jd, e0, frame, vm, vs, day, sun0
        self.p_or = p_or or (lambda t: 0.0)
        self.plateau = plateau or (lambda t: 0.0)

    def sun(self, t):
        return (self.sun0 + (t - T)) % 360.0

    def moon_or(self, t):
        return (self.sun(t) + self.e0 + 11.0 * (t - T) + self.frame + self.p_or(t)) % 360.0

    def moon_eng(self, t):
        return (self.sun(t) + self.e0 + 11.0 * (t - T) + self.plateau(t)) % 360.0

    def at(self, t):
        return [t, self.moon_or(t), self.sun(t)]

    def record(self, i=0, profile=LAHIRI):
        jd = self.jd
        m, s = self.moon_or(jd), self.sun(jd)
        y, mo, d, jd_hours = swe.revjul(jd, swe.GREG_CAL)
        jd0 = swe.julday(y, mo, d, 0.0)
        rebuilt = cert.oracle_rebuild(m, s, self.vm, self.vs, self.day, jd_hours)
        oracle = {k: [rebuilt[k]["k"], rebuilt[k]["end"]] for k in ("tithi", "karana", "yoga")}
        return {"i": i, "jd": jd, "profile": profile, "errors": [], "before": [], "after_oracle": [],
                "after_sampling": [], "oracle": oracle,
                "inputs": {"m": m, "s": s, "vm": self.vm, "vs": self.vs, "L": self.day, "jd_hours": jd_hours},
                "direct": {"moon": [m, 0.0, 1.0, self.vm, 0.0, 0.0], "sun": [s, 0.0, 1.0, self.vs, 0.0, 0.0]},
                "rebuilt": rebuilt, "ymd": [y, mo, d], "jd0": jd0,
                "t_or": {k: jd0 + oracle[k][1] / 24.0 for k in oracle},
                "cd": [self.at(jd - cert.H_C_F), self.at(jd + cert.H_C_F)],
                "path": [self.at(jd + j * cert.H_R_F) for j in range(cert.R_POINTS[0], cert.R_POINTS[1] + 1)]}

    def crossing(self, kind, k):
        """The engine frame's smooth crossing of the end of element k, nearest jd."""

        b = k * SPAN[kind]
        if kind == "yoga":
            base, rate = 2 * self.sun0 + self.e0, 13.0
        else:
            base, rate = self.e0, 11.0
        n = round(((self.jd - T) * rate + base - b) / 360.0)
        return T + (b + 360.0 * n - base) / rate

    def engine(self, hi=None, shift=0, bias=0.0):
        rec = self.record()
        out = {}
        for kind, fn, _count in cert.C_KINDS:
            k = rec["oracle"][kind][0]
            t = hi[kind] if hi and kind in hi else self.crossing(kind, k)
            tau = cert.pt.envelope_half_width(R_MIN[fn])
            out[kind] = NS(transitions=(NS(old_index=k + shift, hi=t + bias, tau=tau),), edge_bands=())
        return NS(**out)

    def conv(self, kind, fn, hi):
        def eng(t):
            return [t, self.moon_eng(t), self.sun(t)]

        return {"eng": eng(hi), "eng_speed": [12.0, 1.0], "orc": self.at(hi), "orc_speed": [self.vm, self.vs],
                "eng_cd": [eng(hi - cert.H_C_F), eng(hi + cert.H_C_F)],
                "orc_cd": [self.at(hi - cert.H_C_F), self.at(hi + cert.H_C_F)], "problems": []}


def judge(sc, rec=None, engine=None):
    return cert.judge_case(rec or sc.record(), engine or sc.engine(), sc.conv, R_MIN)


def kind_failures(out, kind):
    return [f for f in out["failures"] if f.startswith(kind + ":")]


# CEO example (7943876010 / 7951170016): engine plateau 0.6884 arcsec on [T, T + 1.3553 s), so hi = T; jd = T.
PLATEAU = 0.6884 * AS


def ceo_example(**kw):
    return Scenario(T, 12.0 - 0.05 * AS, plateau=lambda t: PLATEAU if T <= t < T + 1.3553 * SEC else 0.0, **kw)


# ----------------------------------------------------------------------------------------------- fixed constants


def test_the_admission_thresholds_are_the_approved_constants():
    assert float(cert.Q_K_V) == pytest.approx(0.023611112, abs=1e-9)
    assert cert.Q_K_V == Fraction(1, 80) + Fraction(1, 90) + Fraction(1, 10 ** 9)
    assert float(Fraction(R_MIN["E"]) - cert.Q_R_OR) == pytest.approx(10.488988606, abs=1e-9)
    assert float(Fraction(R_MIN["S"]) - cert.Q_R_OR) == pytest.approx(12.470417879, abs=1e-9)
    assert cert.Q_D_MAX == Fraction(5, 4) and cert.Q_L_ADM == Fraction(1, 60) and cert.Q_EPS_TC == Fraction(1, 10 ** 9)
    assert cert.R_POINTS == (-1, 38) and 37 * cert.H_R_F < 1.25 <= 38 * cert.H_R_F
    assert cert.Q_ONE_S == Fraction(1, 86400)


def test_the_cases_are_fixed_seeded_and_balanced():
    cases = cert.gate_c_cases()
    assert cases == cert.gate_c_cases() and len(cases) == 300
    assert sum(p.name == LAHIRI for _i, _jd, p in cases) == 150
    assert all(cert.C_LO + 2.0 <= jd <= cert.C_HI - 4.0 for _i, jd, _p in cases)


# ----------------------------------------------------------------------------------------------- C2 strictness


def test_the_ceo_overshoot_example_passes_at_its_computed_allowance():
    out = judge(ceo_example(), engine=ceo_example().engine(hi={"tithi": T, "karana": T}))
    row = out["kinds"]["tithi"]
    assert out["failures"] == [], out["failures"]
    assert row["c2_residual_s"] == pytest.approx(1.39287, abs=1e-4)
    assert row["c2_allowance_s"] == pytest.approx(3.28182, abs=1e-3)
    assert row["r_cert"] == pytest.approx(11 - 1 / 60 - 1 / 60 - 1e-9, abs=1e-8)   # 10.966667 (7951170016)


def test_the_contract_variant_fails_c2():
    jd = T - 60 * SEC
    sc = Scenario(jd, 12.0 - 0.05 * AS, p_or=lambda t: AS if t == jd else (-AS if t == T else 0.0),
                  plateau=lambda t: PLATEAU if T <= t < T + 1.3553 * SEC else 0.0)
    out = judge(sc, engine=sc.engine(hi={"tithi": T, "karana": T}))
    row = out["kinds"]["tithi"]
    assert row["c2_residual_s"] == pytest.approx(5.75651, abs=1e-4)
    assert row["c2_residual_s"] > row["c2_allowance_s"]
    assert row["r_cert"] == pytest.approx(10.958333, abs=1e-6)
    assert any(f.startswith("tithi: C2:") for f in out["failures"])
    assert not kind_failures(out, "yoga")


def test_r_conv_is_recorded_and_never_widens_c2():
    out = judge(ceo_example(), engine=ceo_example().engine(hi={"tithi": T, "karana": T}))
    row = out["kinds"]["tithi"]
    assert row["r_conv_diagnostic_s"] > 0
    eps = row["eps_or_s"] + row["eps_tc_c0_s"]           # the approved s12.5 eps_tc, never a larger maximum
    assert row["eps_tc_exact_s"] <= row["eps_tc_c0_s"]
    assert row["c2_allowance_s"] == pytest.approx(eps + 1.0, abs=1e-9)


# ----------------------------------------------------------------------------------------------- admission B1 to B6


def tithi_at_six_degrees(vm):
    return Scenario(T, 6.0, frame=0.0, vm=vm)


def test_a_planted_speed_of_1_is_refused_by_b3_b4_and_b6():
    out = judge(tithi_at_six_degrees(2.0))
    adm = out["kinds"]["tithi"]["admission"]
    assert (adm["B3"], adm["B4"], adm["B6"]) == (False, False, False)
    assert any("tithi: admission refused" in f for f in out["failures"])


def test_a_planted_speed_of_14_5_is_refused_by_b4_alone():
    out = judge(tithi_at_six_degrees(15.5))
    adm = out["kinds"]["tithi"]["admission"]
    assert adm["B4"] is False and all(v for k, v in adm.items() if k != "B4")


def test_the_unplanted_twin_is_admitted():
    out = judge(tithi_at_six_degrees(12.0))
    assert all(out["kinds"]["tithi"]["admission"].values()), out["kinds"]["tithi"]
    assert not kind_failures(out, "tithi"), out["failures"]


def test_an_l_error_of_61_s_is_refused_and_59_s_is_not():
    bad = judge(ceo_example(day=24.0 + 61 / 3600), engine=ceo_example().engine(hi={"tithi": T, "karana": T}))
    assert any(f.startswith("B5") for f in bad["failures"])
    ok = judge(ceo_example(day=24.0 + 59 / 3600), engine=ceo_example().engine(hi={"tithi": T, "karana": T}))
    assert not any(f.startswith("B5") for f in ok["failures"])


def test_a_non_finite_input_is_refused():
    sc = ceo_example()
    rec = sc.record()
    rec["inputs"]["L"] = math.nan
    out = judge(sc, rec=rec)
    assert any(f.startswith("B1") for f in out["failures"])


# ----------------------------------------------------------------------------------------------- the CEO's precision control


def test_actual_separations_keep_secant_error_below_1e9_where_the_nominal_divisor_does_not():
    jd = 2451545.0
    pts = [[jd + j * cert.H_R_F, (100.0 + 11.0 * ((jd + j * cert.H_R_F) - jd)) % 360.0, 0.0]
           for j in range(cert.R_POINTS[0], cert.R_POINTS[1] + 1)]
    exact_err, nominal_err = 0.0, 0.0
    for p0, p1 in zip(pts, pts[1:]):
        dphi = cert.q_shortest(cert.q_phase(p0[1], p0[2], "E"), cert.q_phase(p1[1], p1[2], "E"))
        exact_err = max(exact_err, abs(float(dphi / (Fraction(p1[0]) - Fraction(p0[0]))) - 11.0))
        nominal_err = max(nominal_err, abs(float(dphi) / (1.0 / 30.0) - 11.0))
    assert exact_err <= 1e-9
    assert 1e-8 < nominal_err < 2e-7, nominal_err      # the CEO's control: up to 1.13e-7 deg/day
    r_cert, problems = cert.rate_certificate(pts, "E", jd)
    assert problems == []
    ideal = min(Fraction(11) - 2 * cert.Q_A_OR / (Fraction(b[0]) - Fraction(a[0])) - (Fraction(b[0]) - Fraction(a[0])) / 2
                for a, b in zip(pts, pts[1:])) - cert.Q_ROUND
    assert abs(float(r_cert - ideal)) <= 1e-9


def test_a_path_that_is_not_the_requested_grid_is_refused():
    sc = ceo_example()
    rec = sc.record()
    rec["path"] = rec["path"][:-1]
    out = judge(sc, rec=rec, engine=sc.engine(hi={"tithi": T, "karana": T}))
    assert any("rate path: not the requested grid" in f for f in out["failures"])


# ----------------------------------------------------------------------------------------------- provider and identity


def test_a_provider_problem_before_or_after_fails_the_case():
    sc = ceo_example()
    assert cert.PROVIDER_STAGES == ("before", "after_oracle", "after_sampling")
    for stage in cert.PROVIDER_STAGES:
        rec = sc.record()
        rec[stage] = ["body 1: return flags 4 are not the Swiss Ephemeris files (Moshier fallback)"]
        out = judge(sc, rec=rec, engine=sc.engine(hi={"tithi": T, "karana": T}))
        assert any(f.startswith(f"provider check {stage}") for f in out["failures"])
        del rec[stage]
        out = judge(sc, rec=rec, engine=sc.engine(hi={"tithi": T, "karana": T}))
        assert f"provider check {stage}: missing" in out["failures"]


def test_a_perturbed_identity_input_fails():
    sc = ceo_example()
    rec = sc.record()
    rec["oracle"]["tithi"][1] = math.nextafter(rec["oracle"]["tithi"][1], math.inf)
    out = judge(sc, rec=rec, engine=sc.engine(hi={"tithi": T, "karana": T}))
    assert any(f.startswith("tithi: identity") for f in out["failures"])
    rec = sc.record()
    rec["inputs"]["vm"] = math.nextafter(rec["inputs"]["vm"], math.inf)
    out = judge(sc, rec=rec, engine=sc.engine(hi={"tithi": T, "karana": T}))
    assert any(f.startswith("identity") for f in out["failures"])


def test_an_element_shift_fails_on_either_side():
    sc = ceo_example()
    out = judge(sc, engine=sc.engine(hi={"tithi": T, "karana": T}, shift=1))
    assert any("0 engine transitions" in f for f in kind_failures(out, "tithi"))
    rec = sc.record()
    rec["oracle"]["tithi"][0] += 1
    out = judge(sc, rec=rec, engine=sc.engine(hi={"tithi": T, "karana": T}))
    assert any("identity" in f for f in kind_failures(out, "tithi"))


def test_an_engine_raise_or_a_child_error_fails_the_case():
    sc = ceo_example()
    out = cert.judge_case(sc.record(), ValueError("refused"), sc.conv, R_MIN)
    assert any(f.startswith("engine raised") for f in out["failures"])
    rec = sc.record()
    rec["errors"] = ["ZeroDivisionError: float division by zero"]
    out = judge(sc, rec=rec, engine=sc.engine(hi={"tithi": T, "karana": T}))
    assert any(f.startswith("oracle child") for f in out["failures"])


# ----------------------------------------------------------------------------------------------- time bias


def small_distance():
    return Scenario(T, 12.0 - 0.5 * AS, frame=0.0)


def test_an_engine_bias_of_one_hour_fails_c1():
    sc = small_distance()
    out = judge(sc, engine=sc.engine(bias=3600 * SEC))
    assert any(f.startswith("tithi: C1") for f in out["failures"])


@pytest.mark.parametrize("seconds", [10.0, -10.0])
def test_an_engine_bias_of_ten_seconds_on_a_small_distance_fails_c2_not_c1(seconds):
    sc = small_distance()
    assert not judge(sc)["failures"], judge(sc)["failures"]
    out = judge(sc, engine=sc.engine(bias=seconds * SEC))
    fails = kind_failures(out, "tithi")
    assert any(f.startswith("tithi: C2") for f in fails) and not any(f.startswith("tithi: C1") for f in fails)


# ----------------------------------------------------------------------------------------------- wrap and ties


def test_the_wrap_through_360_matches_old_index_count():
    sc = Scenario(T, 359.5, frame=0.0)
    rec = sc.record()
    assert rec["oracle"]["tithi"][0] == 30 and rec["oracle"]["karana"][0] == 60
    out = judge(sc, rec=rec)
    assert not kind_failures(out, "tithi") and not kind_failures(out, "karana"), out["failures"]


def test_karana_at_exactly_six_degrees_is_judged_with_the_oracles_own_half():
    """The tie: E exactly 6 deg, so the oracle's karana remainder is exactly zero in its FIRST half (k = 1, d = 0,
    end = the midpoint = jd_hours), and it is judged, not raised. Separate from the zero tithi distance, which raises."""

    sc = Scenario(T, 6.0, frame=0.0)
    rec = sc.record()
    assert rec["inputs"]["m"] - rec["inputs"]["s"] == 6.0
    karana = rec["rebuilt"]["karana"]
    assert karana["half"] == 1 and karana["k"] == 1 and karana["d"] == 0.0
    assert karana["end"] == rec["inputs"]["jd_hours"]
    assert rec["rebuilt"]["tithi"]["d"] == 6.0               # the tithi distance is not zero: no exception
    assert rec["oracle"]["karana"][0] == 1
    out = judge(sc, rec=rec)
    assert not kind_failures(out, "karana"), out["failures"]
    assert out["kinds"]["karana"]["d"] == 0.0 and out["kinds"]["karana"]["result"] == "PASS"


@pytest.mark.parametrize("e0", [12.0, 0.0])
def test_a_phase_exactly_on_a_boundary_or_at_zero_fails(e0):
    sc = Scenario(T, e0, frame=0.0)
    m, s = sc.moon_or(T), sc.sun(T)
    assert (m - s) % 360 == e0
    with pytest.raises(ZeroDivisionError):  # as the oracle's own start-time division does; the child records it
        cert.oracle_rebuild(m, s, 12.0, 1.0, 24.0, 12.0)
    rec = ceo_example().record()
    rec["errors"] = ["ZeroDivisionError: float division by zero"]
    assert judge(ceo_example(), rec=rec)["failures"]


def test_the_rebuild_is_the_linear_model():
    rb = cert.oracle_rebuild(286.0, 280.0, 12.0, 1.0, 24.0, 12.0)
    assert rb["tithi"]["k"] == 1 and rb["tithi"]["end"] == pytest.approx(12.0 + 6.0 / 11.0 * 24.0, abs=1e-12)
    assert rb["yoga"]["k"] == math.ceil(((286.0 + 280.0) % 360) / (360 / 27))
    rb = cert.oracle_rebuild(289.0, 280.0, 12.0, 1.0, 24.0, 12.0)
    assert rb["karana"] == {"k": 2, "end": rb["tithi"]["end"], "half": 2, "d": 3.0, "V": 11.0}
    rb = cert.oracle_rebuild(283.0, 280.0, 12.0, 1.0, 24.0, 12.0)
    assert rb["karana"]["half"] == 1 and rb["karana"]["k"] == 1 and rb["karana"]["d"] == 3.0
    assert rb["karana"]["end"] == pytest.approx(12.0 + 3.0 / 11.0 * 24.0, abs=1e-12)


# ----------------------------------------------------------------------------------------------- provider checks in the child


class FakeSwe:
    SUN, MOON, FLG_SWIEPH, FLG_MOSEPH, GREG_CAL = 0, 1, 2, 4, 1

    def __init__(self, files, ret=2, tid=-25.936, aya=24.0, version="2.10.03", repair_tid=None):
        self.files, self.ret, self.tid, self.aya, self.version = files, ret, tid, aya, version
        self.repair_tid, self.calls = repair_tid, []
        self.delta_t_override = None                 # seconds; None = automatic (the pinned values)

    def deltat_ex(self, t, flag):                    # a read, not a calculation: not recorded in self.calls
        if self.delta_t_override is not None:
            return self.delta_t_override / 86400.0
        return dict(cert.pt.DELTA_T_REFERENCES)[t] / 86400.0

    def calc_ut(self, t, body, flags):
        self.calls.append(("calc_ut", self.tid))
        if self.repair_tid is not None:      # a calculation that resets a stale tidal setting (the CEO's synthetic)
            self.tid = self.repair_tid
        return (0.0, 0.0, 1.0, 0.0, 0.0, 0.0), self.ret

    def get_current_file_data(self, slot):
        return self.files[slot] if slot < len(self.files) else ("", 0.0, 0.0, 0)

    def get_tid_acc(self):
        return self.tid

    def get_ayanamsa_ut(self, t):
        return self.aya


@pytest.fixture()
def provider(tmp_path):
    files, sums, headers = [], {}, {}
    for name in ("sepl_18.se1", "semo_18.se1"):
        path = tmp_path / name
        path.write_bytes(name.encode())
        sums[name] = hashlib.sha256(name.encode()).hexdigest()
        headers[name] = [1.0, 2.0, 441]
        files.append((str(path), 1.0, 2.0, 441))
    cfg = {"swe_version": "2.10.03", "priming": 2451545.0, "checksums": sums, "headers": headers,
           "required": ["sepl_18.se1", "semo_18.se1"], "tid_acc": -25.936, "ayanamsa_probe": 2451545.0,
           "delta_t_refs": [list(r) for r in cert.pt.DELTA_T_REFERENCES], "delta_t_tol_s": cert.pt.DELTA_T_TOLERANCE_S,
           "ayanamsa_ref": {"LAHIRI": 24.0}, "oracle_flags": cert.ORACLE_FLAGS}
    drik = NS(PLANET_FLAGS=cert.ORACLE_FLAGS)
    const = NS(use_planet_speed_for_panchangam_end_timings=True, _TROPICAL_MODE=False, _DEFAULT_AYANAMSA_MODE="LAHIRI")
    return files, cfg, drik, const


def check(swe_mod, drik, const, cfg, snapshot=None):
    return cert.oracle_provider_check(swe_mod, drik, const, cfg, {}, T, "LAHIRI", snapshot)[0]


def test_the_child_provider_check_passes_the_pinned_state(provider):
    files, cfg, drik, const = provider
    assert check(FakeSwe(files), drik, const, cfg) == []


def test_the_child_provider_check_rejects_a_moshier_fallback(provider):
    _files, cfg, drik, const = provider
    problems = check(FakeSwe([], ret=4), drik, const, cfg)
    assert any("Moshier" in p for p in problems) and any("is not open" in p for p in problems)


def test_the_child_provider_check_rejects_wrong_flags(provider):
    files, cfg, _drik, const = provider
    problems = check(FakeSwe(files), NS(PLANET_FLAGS=cert.ORACLE_FLAGS & ~swe.FLG_TRUEPOS), const, cfg)
    assert any("PLANET_FLAGS" in p for p in problems)
    problems = check(FakeSwe(files), NS(PLANET_FLAGS=cert.ORACLE_FLAGS), NS(**dict(vars(const),
                     use_planet_speed_for_panchangam_end_timings=False)), cfg)
    assert any("use_planet_speed" in p for p in problems)


def test_the_child_provider_check_rejects_a_wrong_sidereal_mode(provider):
    files, cfg, drik, const = provider
    problems = check(FakeSwe(files, aya=24.0 + 2e-9), drik, const, cfg)
    assert any("ayanamsa" in p for p in problems)
    problems = check(FakeSwe(files), drik, NS(**dict(vars(const), _DEFAULT_AYANAMSA_MODE="TRUE_PUSHYA")), cfg)
    assert any("ayanamsa mode" in p for p in problems)


def test_the_child_provider_check_rejects_a_changed_file_version_or_tidal_setting(provider):
    files, cfg, drik, const = provider
    Path(files[0][0]).write_bytes(b"changed")
    assert any("SHA-256" in p for p in check(FakeSwe(files), drik, const, cfg))
    files2, cfg2, _d, _c = provider
    assert any("tidal" in p for p in check(FakeSwe(files2, tid=-23.8946), drik, const, cfg2))
    assert any("pyswisseph" in p for p in check(FakeSwe(files2, version="2.10.02"), drik, const, cfg2))


# ----------------------------------------------------------------------------------------------- the child, with a fake oracle


def fake_pyjhora(sc):
    """A stand-in with PyJHora's interface over the synthetic model (plumbing only; never the oracle's evidence)."""

    swe_mod = NS(SUN=swe.SUN, MOON=swe.MOON, FLG_SWIEPH=swe.FLG_SWIEPH, FLG_MOSEPH=swe.FLG_MOSEPH,
                 GREG_CAL=swe.GREG_CAL, revjul=swe.revjul, julday=swe.julday,
                 calc_ut=lambda t, body, flags: (((sc.moon_or(t) if body == swe.MOON else sc.sun(t)), 0.0, 1.0,
                                                  sc.vm if body == swe.MOON else sc.vs, 0.0, 0.0), swe.FLG_SWIEPH))
    const = NS(_MOON=swe.MOON, _SUN=swe.SUN)

    def ends(jd):
        jh = swe.revjul(jd, swe.GREG_CAL)[3]
        return cert.oracle_rebuild(sc.moon_or(jd), sc.sun(jd), sc.vm, sc.vs, sc.day, jh)

    drik = NS(PLANET_FLAGS=cert.ORACLE_FLAGS, Place=lambda *a, **k: "place", set_ayanamsa_mode=lambda mode: None,
              tithi=lambda jd, place: [ends(jd)["tithi"]["k"], None, ends(jd)["tithi"]["end"]],
              karana=lambda jd, place: (ends(jd)["karana"]["k"], None, ends(jd)["karana"]["end"]),
              yogam=lambda jd, place: [ends(jd)["yoga"]["k"], None, ends(jd)["yoga"]["end"]],
              sidereal_longitude=lambda jd, body: (sc.moon_or(jd) if body == swe.MOON else sc.sun(jd)) % 360.0,
              daily_moon_speed=lambda jd, place: sc.vm, daily_sun_speed=lambda jd, place: sc.vs,
              day_length=lambda jd, place: sc.day / 2, night_length=lambda jd, place: sc.day / 2)
    utils = NS(jd_to_gregorian=lambda jd: swe.revjul(jd, swe.GREG_CAL))
    return swe_mod, drik, const, utils


def test_the_child_collects_what_the_parent_judges(monkeypatch):
    sc = ceo_example()
    swe_mod, drik, const, utils = fake_pyjhora(sc)
    monkeypatch.setattr(cert, "oracle_provider_check", lambda *a: ([], {}))
    cfg = {"h_c": cert.H_C_F, "h_r": cert.H_R_F, "points": list(cert.R_POINTS),
           "cases": [{"i": 0, "jd": T, "profile": LAHIRI, "mode": "LAHIRI"}]}
    (rec,) = cert.oracle_child(cfg, swe_mod, drik, const, utils, cert.oracle_rebuild)
    assert rec["errors"] == []
    reference = sc.record()
    for key in ("oracle", "inputs", "rebuilt", "ymd", "jd0", "t_or", "cd", "path"):
        assert rec[key] == reference[key], key
    out = cert.judge_case(rec, sc.engine(hi={"tithi": T, "karana": T}), sc.conv, R_MIN)
    assert out["failures"] == [], out["failures"]


def test_the_child_program_compiles_and_carries_its_own_functions():
    code = cert.oracle_child_code()
    compile(code, "<gate C oracle child>", "exec")
    for name in ("def oracle_rebuild", "def oracle_provider_check", "def oracle_child", "set_ephe_path"):
        assert name in code


# ----------------------------------------------------------------------------------------------- venue, holdout, verdict


def test_gate_c_off_the_linux_oracle_job_is_not_run_or_fails_when_required(monkeypatch):
    monkeypatch.setattr(cert.sys, "platform", "win32")
    assert cert.gate_c_venue()
    assert cert.gate_c({}, require_oracle=False)["result"] == "NOT RUN"
    assert cert.gate_c({}, require_oracle=True)["result"] == "FAIL"


def test_the_holdout_record_is_aggregate_only(monkeypatch):
    monkeypatch.setattr(cert, "frozen_at", lambda commit: [])
    monkeypatch.setattr(cert, "holdout_windows", lambda commit: [])
    out = cert.holdout("0" * 40, {})
    assert set(out) <= set(cert.HOLDOUT_KEYS)
    assert not any(word in key for key in cert.HOLDOUT_KEYS for word in ("first", "window_", "instant_", "detail"))


FREEZE = "0123456789abcdef0123456789abcdef01234567"


def verified(**changes):
    held = {"result": "PASS", "freeze_commit": FREEZE, "windows": 100, "transitions": 9000, "midpoints": 9100,
            "instants_inside_a_band": 3, "failure_count": 0, "verified": True, "matches_record": True,
            "mode": "verification", "reason": []}
    held.update(changes)
    return held


def all_pass():
    gates = {k: {"result": "PASS"} for k in "ABDEFGHIJK"}
    gates["C"] = {"result": "PASS", "cases": cert.C_CASES, "failed_cases": 0, "failures": []}
    return gates


def test_the_run_verdict_never_reports_pass_while_gate_l_is_ci():
    gates = all_pass()
    assert cert.run_verdict(gates, verified()) == "PASS_PENDING_L"          # the complete positive control
    assert cert.run_verdict(gates, {"result": "NOT DRAWN"}) == "INCOMPLETE"
    assert cert.run_verdict(dict(gates, C={"result": "NOT RUN"}), verified()) == "INCOMPLETE"
    assert cert.run_verdict(dict(gates, C={"result": "FAIL"}), verified()) == "FAIL"
    assert cert.run_verdict(gates, {"result": "FAIL"}) == "FAIL"
    assert cert.run_verdict({k: v for k, v in gates.items() if k != "C"}, verified()) == "INCOMPLETE"
    assert cert.GATE_L["result"] == "PENDING (CI)"


def test_no_gate_is_keyed_l_in_the_run():
    source = Path(cert.__file__).read_text(encoding="utf-8")
    assert 'gates["L"]' not in source and "first_window" not in source


def test_judging_does_not_mutate_its_inputs():
    sc = ceo_example()
    rec = sc.record()
    before = copy.deepcopy(rec)
    judge(sc, rec=rec, engine=sc.engine(hi={"tithi": T, "karana": T}))
    assert rec == before


# ----------------------------------------------------------------------------------------------- CEO 7962708964 item 4: post-state


def test_a_stale_tidal_setting_after_the_calls_is_seen_before_any_repairing_call(provider):
    """The CEO's synthetic: a stale -25.8 that a priming calculation would reset to -25.936. The post-check observes
    first, so it sees -25.8 and rejects the change; the pre-check's priming is not repeated."""

    files, cfg, drik, const = provider
    swe_mod = FakeSwe(files, repair_tid=-25.936)
    pre, snapshot = cert.oracle_provider_check(swe_mod, drik, const, cfg, {}, T, "LAHIRI")
    assert pre == [] and snapshot["tid_acc"] == -25.936
    swe_mod.tid = -25.8                                     # changed by the oracle's calls
    swe_mod.calls.clear()
    post, state = cert.oracle_provider_check(swe_mod, drik, const, cfg, {}, T, "LAHIRI", snapshot)
    assert state["tid_acc"] == -25.8
    assert any("tidal acceleration -25.8" in p for p in post)
    assert any(p.startswith("provider state changed since the pre-check: tid_acc") for p in post)
    assert swe_mod.calls and swe_mod.calls[0] == ("calc_ut", -25.8)   # the only calculation came after the observation


def test_a_post_check_with_unchanged_state_passes_and_a_changed_file_slot_fails(provider):
    files, cfg, drik, const = provider
    swe_mod = FakeSwe(files)
    _pre, snapshot = cert.oracle_provider_check(swe_mod, drik, const, cfg, {}, T, "LAHIRI")
    assert check(swe_mod, drik, const, cfg, snapshot) == []
    swe_mod.files = list(reversed(files))
    assert any("changed since the pre-check: files" in p for p in check(swe_mod, drik, const, cfg, snapshot))
    swe_mod.files = files
    assert any("ayanamsa_mode" in p for p in check(swe_mod, drik, NS(**dict(vars(const), _DEFAULT_AYANAMSA_MODE="KP")),
                                                     cfg, snapshot))


def test_the_state_carries_file_names_never_paths(provider):
    files, cfg, drik, const = provider
    _pre, state = cert.oracle_provider_check(FakeSwe(files), drik, const, cfg, {}, T, "LAHIRI")
    assert [f[0] for f in state["files"][:2]] == ["sepl_18.se1", "semo_18.se1"]
    assert not cert.public_safe(state)[1]


def stateful_pyjhora(sc, change_at):
    """fake_pyjhora plus a provider whose tidal setting a named call changes (and a calculation would repair)."""

    swe_mod, drik, const, utils = fake_pyjhora(sc)
    box = {"tid": -25.936}
    calc = swe_mod.calc_ut

    def calc_ut(t, body, flags):
        return calc(t, body, flags)

    swe_mod.calc_ut = calc_ut
    swe_mod.get_tid_acc = lambda: box["tid"]
    swe_mod.get_current_file_data = lambda slot: ("", 0.0, 0.0, 0)
    swe_mod.get_ayanamsa_ut = lambda t: 24.0
    swe_mod.version = "2.10.03"
    swe_mod.deltat_ex = lambda t, flag: dict(cert.pt.DELTA_T_REFERENCES)[t] / 86400.0
    const.use_planet_speed_for_panchangam_end_timings, const._TROPICAL_MODE = True, False
    const._DEFAULT_AYANAMSA_MODE = "LAHIRI"
    original = getattr(drik, change_at)

    def changing(*a, **k):
        box["tid"] = -25.8
        return original(*a, **k)

    setattr(drik, change_at, changing)
    cfg = {"h_c": cert.H_C_F, "h_r": cert.H_R_F, "points": list(cert.R_POINTS), "swe_version": "2.10.03",
           "priming": T, "checksums": {}, "headers": {}, "required": [], "tid_acc": -25.936, "ayanamsa_probe": T,
           "delta_t_refs": [list(r) for r in cert.pt.DELTA_T_REFERENCES], "delta_t_tol_s": cert.pt.DELTA_T_TOLERANCE_S,
           "ayanamsa_ref": {"LAHIRI": 24.0}, "oracle_flags": cert.ORACLE_FLAGS,
           "cases": [{"i": 0, "jd": T, "profile": LAHIRI, "mode": "LAHIRI"}]}
    return swe_mod, drik, const, utils, cfg


@pytest.mark.parametrize("change_at, stage", [("karana", "after_oracle"), ("daily_moon_speed", "after_sampling")])
def test_the_child_observes_after_the_oracle_calls_and_after_the_sampling(change_at, stage):
    sc = ceo_example()
    swe_mod, drik, const, utils, cfg = stateful_pyjhora(sc, change_at)
    (rec,) = cert.oracle_child(cfg, swe_mod, drik, const, utils, cert.oracle_rebuild)
    assert rec["before"] == []
    assert any("tid_acc" in p for p in rec[stage])
    if stage == "after_sampling":
        assert rec["after_oracle"] == []
    out = cert.judge_case(rec, sc.engine(hi={"tithi": T, "karana": T}), sc.conv, R_MIN)
    assert any(f.startswith(f"provider check {stage}:") for f in out["failures"])


# ----------------------------------------------------------------------------------------------- structured diagnostics


SECRET = "C:\\Users\\someone\\private\\jhora\\panchanga\\drik.py"


class PathError(RuntimeError):
    pass


def test_a_synthetic_path_in_an_oracle_exception_does_not_survive():
    sc = ceo_example()
    swe_mod, drik, const, utils = fake_pyjhora(sc)

    def boom(jd, place):
        raise PathError(f'File "{SECRET}", line 690: float division by zero')

    drik.yogam = boom
    cfg = {"h_c": cert.H_C_F, "h_r": cert.H_R_F, "points": list(cert.R_POINTS),
           "cases": [{"i": 0, "jd": T, "profile": LAHIRI, "mode": "LAHIRI"}]}
    import unittest.mock as mock
    with mock.patch.object(cert, "oracle_provider_check", lambda *a: ([], {})):
        (rec,) = cert.oracle_child(cfg, swe_mod, drik, const, utils, cert.oracle_rebuild)
    assert rec["errors"] == ["exception PathError during oracle calls"]
    out = cert.judge_case(rec, sc.engine(), sc.conv, R_MIN)
    text = repr(out)
    assert "someone" not in text and "drik.py" not in text and "line 690" not in text


def test_an_engine_exception_message_never_reaches_the_record():
    sc = ceo_example()
    out = cert.judge_case(sc.record(), PathError(SECRET), sc.conv, R_MIN)
    assert out["failures"] == ["engine raised PathError"]


def test_the_oracle_child_launcher_withholds_stderr(monkeypatch):
    monkeypatch.setattr(cert.subprocess, "run", lambda *a, **k: NS(returncode=1, stdout="",
                                                                  stderr=f'Traceback (most recent call last):\n  File "{SECRET}"'))
    child, problems = cert.run_oracle_child({})
    assert child is None and len(problems) == 1
    assert "someone" not in problems[0] and "Traceback" not in problems[0] and "withheld" in problems[0]

    def timeout(*a, **k):
        raise cert.subprocess.TimeoutExpired("python", cert.ORACLE_CHILD_TIMEOUT_S)

    monkeypatch.setattr(cert.subprocess, "run", timeout)
    assert cert.run_oracle_child({})[1] == [f"oracle child timed out after {cert.ORACLE_CHILD_TIMEOUT_S} s"]


@pytest.mark.parametrize("text, code", [
    (SECRET, "windows_path"), ("D:/work/ace/x.json", "windows_path"), ("\\\\server\\share\\x", "unc_path"),
    ("/home/runner/work/ace/x.py", "posix_path"), ("/tmp/pytest-1/x", "posix_path"), ("/Users/someone/x", "posix_path"),
    ("lib/python3.11/site-packages/jhora", "user_dir"), ("see https://drive.example/x", "link"),
    ("mail someone@example.org", "email"), ('File "x.py", line 3, in f', "traceback"),
])
def test_public_safe_withholds_private_material(text, code):
    safe, withheld, _cut = cert.public_safe({"failures": [f"case 1: {text}"], text: 1})
    assert withheld == [code, code]
    assert text not in repr(safe)


def test_public_safe_keeps_ordinary_evidence_and_bounds_length():
    record = {"certifier": "scripts/certify_panchanga_transitions.py", "rate": "10.49 deg/day", "ratio": 0.5,
              "case_records": "reports/panchanga_transition_v1/gate_c_cases.json", "ok": True, "n": None}
    safe, withheld, cut = cert.public_safe(record)
    assert safe == record and withheld == [] and cut == 0
    safe, withheld, cut = cert.public_safe(["x" * 5000])
    assert withheld == [] and cut == 1 and len(safe[0]) < cert.PUBLIC_MAX_CHARS + 60


def _complete_gate_c(monkeypatch, tmp_path, note):
    """Gate C with 300 complete, passing case results (judging stubbed); `note` is planted in each written record."""

    cases = cert.gate_c_cases()
    swe.set_delta_t_userdef(swe.DELTAT_AUTOMATIC)
    cert.pt._identity_before()                  # primed by the real component before its entry points are stubbed
    monkeypatch.setattr(cert, "OUT", tmp_path)
    monkeypatch.setattr(cert, "gate_c_venue", lambda: [])
    monkeypatch.setattr(cert, "checksums", lambda: {})
    monkeypatch.setattr(cert.pt, "panchanga_transitions", lambda *a, **k: None)
    monkeypatch.setattr(cert.pt, "_identity_before", lambda: None)
    monkeypatch.setattr(cert.pt, "_identity_after", lambda before: None)
    monkeypatch.setattr(cert, "run_oracle_child", lambda cfg: ({"cases": [
        {"i": i, "jd": jd, "profile": p.name} for i, jd, p in cases], "setup": {}}, []))
    monkeypatch.setattr(cert, "judge_case", lambda rec, engine, conv, r_min: {
        "i": rec["i"], "jd": rec["jd"], "profile": rec["profile"], "failures": [],
        "kinds": {"tithi": {"result": "PASS", "note": note}}})
    rates = {(fn, p.name): (10.0, 20.0) for fn in ("E", "S") for p in cert.PROFILES}
    return cert.gate_c(rates, require_oracle=True)


def test_withheld_case_text_fails_gate_c_and_never_reaches_the_upload(monkeypatch, tmp_path):
    twin = _complete_gate_c(monkeypatch, tmp_path, "ordinary diagnostic")
    assert twin["result"] == "PASS" and twin["cases"] == cert.C_CASES, twin["failures"]
    out = _complete_gate_c(monkeypatch, tmp_path, f"exception text {SECRET}")
    assert out["result"] == "FAIL"
    assert out["failures"] == ["case records: 300 string(s) withheld as private (windows_path)"]
    written = (tmp_path / "gate_c_cases.json").read_text(encoding="utf-8")
    assert "someone" not in written and "[withheld: windows_path" in written


# ----------------------------------------------------------------------------------------------- precision (item 5)


def test_eps_tc_keeps_the_approved_bound_and_refuses_an_excess():
    c0 = Fraction(4, 10 ** 10)
    assert cert.eps_tc_bound(c0, Fraction(3, 10 ** 10)) == (c0, [])
    eps, problems = cert.eps_tc_bound(c0, Fraction(5, 10 ** 10))       # exact above the claimed: refuse, never enlarge
    assert eps == c0 and problems == ["the exact conversion residual exceeds the s12.5 eps_tc claimed (refused, not enlarged)"]
    assert cert.eps_tc_bound(Fraction(2, 10 ** 9), Fraction(1, 10 ** 10))[1] == ["eps_tc (s12.5) above the frozen 1e-9 day"]
    assert cert.eps_tc_bound(c0, None)[1] == ["the exact conversion residual is above the frozen 1e-9 day"]
    assert cert.eps_tc_bound(c0, Fraction(2, 10 ** 9))[1] == ["the exact conversion residual is above the frozen 1e-9 day"]


def test_an_exact_conversion_residual_above_the_claim_fails_the_kind(monkeypatch):
    monkeypatch.setattr(cert, "eps_tc_bound", lambda c0, exact: (c0, ["the exact conversion residual exceeds the s12.5 "
                                                                       "eps_tc claimed (refused, not enlarged)"]))
    out = judge(ceo_example(), engine=ceo_example().engine(hi={"tithi": T, "karana": T}))
    assert any("refused, not enlarged" in f for f in kind_failures(out, "tithi"))


def test_the_backward_and_forward_reach_are_proved_from_the_actual_path():
    out = judge(ceo_example(), engine=ceo_example().engine(hi={"tithi": T, "karana": T}))
    row = out["kinds"]["tithi"]
    assert row["admission"]["reach_back"] is True and row["admission"]["reach_forward"] is True
    rec = ceo_example().record()
    back, fwd = cert.path_reach(rec["path"], T)
    assert back == Fraction(T) - Fraction(rec["path"][0][0]) and fwd == Fraction(rec["path"][-1][0]) - Fraction(T)
    assert rec["path"][0][0] == T - cert.H_R_F                 # the first point is the representable jd - 1/30
    assert row["reach_back_days"] == float(back)


@pytest.mark.parametrize("side", ["reach_back", "reach_forward"])
def test_a_reach_short_of_the_certificate_is_refused(monkeypatch, side):
    tiny = Fraction(1, 10 ** 7)
    monkeypatch.setattr(cert, "path_reach", lambda path, jd: (tiny, Fraction(2)) if side == "reach_back"
                        else (Fraction(1, 30), tiny))
    out = judge(ceo_example(), engine=ceo_example().engine(hi={"tithi": T, "karana": T}))
    assert out["kinds"]["tithi"]["admission"][side] is False
    assert any(f"admission refused" in f and side in f for f in kind_failures(out, "tithi"))


def test_the_half_cell_predicate_is_gone():
    source = Path(cert.__file__).read_text(encoding="utf-8")
    assert "Q_H_R / 2" not in source


# ----------------------------------------------------------------------------------------------- item 2: completion and freeze


def test_a_zero_window_or_unverified_holdout_pass_cannot_reach_pass_pending_l():
    gates = all_pass()
    assert cert.run_verdict(gates, {"result": "PASS"}) == "FAIL"                 # a bare PASS is invalid evidence
    assert cert.run_verdict(gates, verified(windows=0)) == "FAIL"               # the CEO's synthetic
    assert cert.run_verdict(gates, verified(windows=99)) == "FAIL"
    assert cert.run_verdict(gates, verified(failure_count=1)) == "FAIL"
    assert cert.run_verdict(gates, verified(verified=False)) == "FAIL"
    assert cert.run_verdict(gates, verified(matches_record=False)) == "FAIL"
    assert cert.run_verdict(gates, verified(freeze_commit="HEAD")) == "FAIL"
    assert cert.run_verdict(gates, verified(mode="draw")) == "INCOMPLETE"       # a draw is not its verification


def test_a_gate_c_pass_short_of_300_clean_cases_is_invalid():
    gates = all_pass()
    assert cert.run_verdict(dict(gates, C=dict(gates["C"], cases=299)), verified()) == "FAIL"
    assert cert.run_verdict(dict(gates, C=dict(gates["C"], failed_cases=1)), verified()) == "FAIL"


def official(record=None, verdict="PASS_PENDING_L", drift=(), withheld=()):
    return cert.official_problems(record or {"runtime_seconds": 2000.0}, verdict, list(drift), list(withheld))


def test_the_official_run_requires_pass_pending_l_budget_drift_and_public_safety():
    assert official() == []                                                     # the complete positive control
    assert official(verdict="INCOMPLETE")                                       # all A-K PASS, NOT DRAWN
    assert official(verdict="FAIL")
    assert official({"runtime_seconds": 2400.0}) == []
    assert official({"runtime_seconds": 2400.1})
    assert official(drift=["run report: gates.C.cases: 300 -> 299"])
    assert official(withheld=["windows_path"])


def test_the_missing_holdout_with_gate_c_passing_fails_the_official_run():
    gates = all_pass()
    held = {"result": "FAIL", "reason": "official run: no committed holdout record"}
    verdict = cert.run_verdict(gates, held)
    assert verdict == "FAIL" and official(verdict=verdict)
    held = {"result": "NOT DRAWN"}
    verdict = cert.run_verdict(gates, held)
    assert verdict == "INCOMPLETE" and official(verdict=verdict)


def args_for(**kw):
    base = {"official": False, "freeze_commit": None, "seed_commit": None, "gate_f": False, "quick": False,
            "dev_reuse_gate_f": False, "dev_patch_rates": False, "dev_windows": 0, "holdout": False}
    base.update(kw)
    return NS(**base)


@pytest.mark.parametrize("flag", ["gate_f", "quick", "dev_reuse_gate_f", "dev_patch_rates", "dev_windows", "holdout"])
def test_the_official_run_refuses_development_modes_and_draws(monkeypatch, flag):
    monkeypatch.setattr(cert, "ci_oracle_job", lambda: [])
    seed, refusal = cert.resolve_seed(args_for(official=True, freeze_commit=FREEZE, **{flag: 4 if flag == "dev_windows"
                                                                                       else True}), FREEZE)
    assert seed is None and "official run refused" in refusal


@pytest.mark.parametrize("freeze", [None, "", "HEAD", "main", "gap1-candidate", FREEZE[:7], FREEZE.upper(), FREEZE + "0"])
def test_the_official_run_refuses_a_mutable_or_abbreviated_freeze(monkeypatch, freeze):
    monkeypatch.setattr(cert, "ci_oracle_job", lambda: [])
    seed, refusal = cert.resolve_seed(args_for(official=True, freeze_commit=freeze), None)
    assert seed is None and "full 40-hex" in refusal


def test_conflicting_seeds_are_refused(monkeypatch):
    monkeypatch.setattr(cert, "ci_oracle_job", lambda: [])
    other = "f" * 40
    assert "conflicting" in cert.resolve_seed(args_for(official=True, freeze_commit=FREEZE, seed_commit=other), None)[1]
    assert "conflicting" in cert.resolve_seed(args_for(official=True, freeze_commit=FREEZE), other)[1]
    assert "conflicting" in cert.resolve_seed(args_for(seed_commit=other), FREEZE)[1]
    assert "unreadable" in cert.resolve_seed(args_for(), False)[1]
    assert "unreadable" in cert.resolve_seed(args_for(), "abc1234")[1]
    assert cert.resolve_seed(args_for(official=True, freeze_commit=FREEZE, seed_commit=FREEZE), FREEZE) == (FREEZE, None)


def test_the_official_run_requires_the_actual_ci_oracle_job(monkeypatch):
    for var in ("GITHUB_ACTIONS", "GITHUB_JOB", "RUNNER_OS", "GITHUB_SHA"):
        monkeypatch.delenv(var, raising=False)
    assert "official run refused: venue" in cert.resolve_seed(args_for(official=True, freeze_commit=FREEZE), None)[1]
    # Linux with matching distribution metadata alone is not the job (the CEO's reproduction at 1807-24).
    monkeypatch.setattr(cert.sys, "platform", "linux")
    venue = cert.gate_c_venue()
    assert venue and all(v.startswith("venue:") for v in venue)
    head = cert.subprocess.run(["git", "-C", str(cert.ROOT), "rev-parse", "HEAD"], capture_output=True,
                               text=True).stdout.strip()
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("GITHUB_JOB", "oracle")
    monkeypatch.setenv("RUNNER_OS", "Linux")
    monkeypatch.setenv("GITHUB_SHA", head)
    assert cert.ci_oracle_job() == []
    monkeypatch.setenv("GITHUB_JOB", "hermetic")
    assert cert.ci_oracle_job() == ["venue: not the CI job `oracle`"]
    monkeypatch.setenv("GITHUB_JOB", "oracle")
    monkeypatch.setenv("GITHUB_SHA", "e" * 40)
    assert cert.ci_oracle_job() == ["venue: the checked-out HEAD is not the commit the CI run reports"]


def test_the_holdout_record_shape_is_validated():
    good = {k: v for k, v in verified().items() if k in cert.HOLDOUT_KEYS}
    assert cert.validate_holdout_record(good) == []
    for bad in (dict(good, windows=0), dict(good, windows=100.0), dict(good, windows=True), dict(good, failure_count=1),
                dict(good, result="FAIL"), dict(good, transitions=0), dict(good, freeze_commit="cff43e5"),
                dict(good, first="x"), {k: v for k, v in good.items() if k != "midpoints"}, [good]):
        assert cert.validate_holdout_record(bad), bad


# --- freeze identity and the committed record, in a throwaway repository (never this one's index or history)

def _git(repo, *args):
    import subprocess
    env = {k: v for k, v in __import__("os").environ.items() if not k.startswith("GIT_")}
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                           "-c", "commit.gpgsign=false", *args], capture_output=True, text=True, check=True,
                          env=env).stdout.strip()


@pytest.fixture()
def repo(tmp_path, monkeypatch):
    for k in [k for k in __import__("os").environ if k.startswith("GIT_")]:
        monkeypatch.delenv(k)
    r = tmp_path / "repo"
    r.mkdir()
    _git(r, "init", "-q", "-b", "main")
    (r / "a.txt").write_text("a\n", encoding="utf-8")
    _git(r, "add", "a.txt")
    _git(r, "commit", "-q", "-m", "a")
    first = _git(r, "rev-parse", "HEAD")
    _git(r, "checkout", "-q", "-b", "side")
    (r / "b.txt").write_text("b\n", encoding="utf-8")
    _git(r, "add", "b.txt")
    _git(r, "commit", "-q", "-m", "b")
    side = _git(r, "rev-parse", "HEAD")
    _git(r, "checkout", "-q", "main")
    monkeypatch.setattr(cert, "ROOT", r)
    monkeypatch.setattr(cert, "HOLDOUT_RECORD", r / "reports" / "panchanga_transition_v1" / "holdout_record.json")
    return r, first, side


def test_the_freeze_must_be_an_immutable_commit_at_or_behind_head(repo):
    r, first, side = repo
    assert cert.freeze_identity(first) == []
    assert cert.freeze_identity(side) == ["freeze: not HEAD or an ancestor of HEAD"]
    assert cert.freeze_identity("1" * 40) == ["freeze: not a commit in this repository"]
    for ref in ("HEAD", "main", "side", first[:12]):
        assert "not a full 40-hex" in cert.freeze_identity(ref)[0]


def _commit_record(r, rec):
    path = r / "reports" / "panchanga_transition_v1" / "holdout_record.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((json.dumps(rec, indent=1) + "\n").encode())
    _git(r, "add", "reports")
    _git(r, "commit", "-q", "-m", "record")
    return path


import json  # noqa: E402


def test_holdout_verification_positive_control_and_its_departures(repo, monkeypatch):
    r, first, side = repo
    rec = {k: v for k, v in verified(freeze_commit=first).items() if k in cert.HOLDOUT_KEYS}
    path = _commit_record(r, rec)
    fresh = dict(rec)
    monkeypatch.setattr(cert, "holdout", lambda freeze, rates: dict(fresh))
    out = cert.holdout_verify({}, first)
    assert out["result"] == "PASS" and out["verified"] is True and cert.holdout_problems(out) == []
    assert cert.run_verdict(all_pass(), out) == "PASS_PENDING_L"
    before = path.read_bytes()
    # the replay differs from the record (the same seed, different aggregates)
    fresh.update(transitions=rec["transitions"] - 1)
    assert cert.holdout_verify({}, first)["result"] == "FAIL"
    fresh.update(transitions=rec["transitions"])
    # a zero-window replay
    monkeypatch.setattr(cert, "holdout", lambda freeze, rates: dict(fresh, windows=0))
    assert cert.holdout_verify({}, first)["result"] == "FAIL"
    monkeypatch.setattr(cert, "holdout", lambda freeze, rates: dict(fresh))
    # the approved freeze conflicts with the record
    assert "conflicts" in " ".join(cert.holdout_verify({}, "2" * 40)["reason"])
    # the file on disk is not the committed record
    path.write_bytes(path.read_bytes().replace(b'"windows": 100', b'"windows": 100 '))
    assert "differs from HEAD" in " ".join(cert.holdout_verify({}, first)["reason"])
    path.write_bytes(before)
    assert path.read_bytes() == before                      # verification never writes the record


def test_an_uncommitted_or_non_ancestor_record_fails(repo, monkeypatch):
    r, first, side = repo
    monkeypatch.setattr(cert, "holdout", lambda freeze, rates: pytest.fail("evaluated an invalid record"))
    rec = {k: v for k, v in verified(freeze_commit=side).items() if k in cert.HOLDOUT_KEYS}
    _commit_record(r, rec)
    assert "not HEAD or an ancestor" in " ".join(cert.holdout_verify({}, side)["reason"])
    path = cert.HOLDOUT_RECORD
    path.write_bytes((json.dumps(dict(rec, freeze_commit=first), indent=1) + "\n").encode())
    assert "differs from HEAD" in " ".join(cert.holdout_verify({}, first)["reason"])


def test_a_draw_is_refused_when_a_record_exists_or_the_freeze_is_mutable(repo, monkeypatch):
    r, first, side = repo
    monkeypatch.setattr(cert, "holdout", lambda freeze, rates: pytest.fail("drew"))
    assert "not a full 40-hex" in cert.holdout_draw("HEAD", {})["reason"][0]
    _commit_record(r, {k: v for k, v in verified(freeze_commit=first).items() if k in cert.HOLDOUT_KEYS})
    assert "no redraw" in cert.holdout_draw(first, {})["reason"]


# ----------------------------------------------------------------------------------------------- item 1: Gate J


@pytest.fixture()
def j_repo(tmp_path, monkeypatch):
    for k in [k for k in __import__("os").environ if k.startswith("GIT_")]:
        monkeypatch.delenv(k)
    r = tmp_path / "j"
    for rel, text in {"engine/x.py": "x = 1\n", "scripts/certify_a.py": "print(1)\n",
                      "certification/A_certification.json": json.dumps({"date": "2026-12-01", "anti_fitting":
                                                                        {"modules_scanned": 265}}, indent=1) + "\n",
                      "reports/certification/A.report.md": "# A\n- Date: 2026-12-01\n- Anti-fitting scan: 265\n"}.items():
        (r / rel).parent.mkdir(parents=True, exist_ok=True)
        (r / rel).write_bytes(text.encode())
    _git(r, "init", "-q", "-b", "main")
    _git(r, "add", ".")
    _git(r, "commit", "-q", "-m", "base")
    return r, _git(r, "rev-parse", "HEAD")


def j(r, base, inventory=None):
    """Gate J in the synthetic repository: its test-only inventory path (no entry by default: every legacy evidence byte
    must then be unchanged), since the pinned base cannot exist there."""

    return cert.gate_j(root=r, base=base, consumed=("engine/x.py",), inventory=inventory if inventory is not None else {})


def test_gate_j_clean_tree_passes(j_repo):
    r, base = j_repo
    out = j(r, base)
    assert out["J1_pristine"] == [] and out["J2_regenerated_drift"] == [] and out["evidence_checked"] == 2


def test_gate_j_a_date_only_regeneration_passes_both_parts(j_repo):
    """The CEO's synthetic: date-only drift passed the existing check but failed the old J (which hashed working files
    after the runners regenerated them). J1 now reads the committed tree; J2 applies the drift check's volatile list."""

    r, base = j_repo
    a = r / "certification" / "A_certification.json"
    a.write_text(a.read_text(encoding="utf-8").replace("2026-12-01", "2026-12-23"), encoding="utf-8")
    md = r / "reports" / "certification" / "A.report.md"
    md.write_text(md.read_text(encoding="utf-8").replace("2026-12-01", "2026-12-23"), encoding="utf-8")
    out = j(r, base)
    assert out["J1_pristine"] == [] and out["J2_regenerated_drift"] == []


def test_gate_j_regenerated_substantive_drift_fails_j2_alone(j_repo):
    r, base = j_repo
    a = r / "certification" / "A_certification.json"
    a.write_text(a.read_text(encoding="utf-8").replace("265", "267"), encoding="utf-8")
    md = r / "reports" / "certification" / "A.report.md"
    md.write_text(md.read_text(encoding="utf-8").replace("265", "267"), encoding="utf-8")
    out = j(r, base)
    assert out["J1_pristine"] == []
    assert len(out["J2_regenerated_drift"]) == 2 and "modules_scanned: 265 -> 267" in out["J2_regenerated_drift"][0]


def test_gate_j_a_committed_change_to_certified_evidence_fails_j1_even_if_volatile(j_repo):
    r, base = j_repo
    a = r / "certification" / "A_certification.json"
    a.write_text(a.read_text(encoding="utf-8").replace("2026-12-01", "2026-12-23"), encoding="utf-8")
    _git(r, "commit", "-q", "-am", "date only, committed")
    out = j(r, base)
    assert out["J1_pristine"] == ["certification/A_certification.json: legacy bytes changed, and it is not in the inventory"]


def test_gate_j_a_changed_input_on_disk_fails_j1(j_repo):
    r, base = j_repo
    (r / "engine" / "x.py").write_bytes(b"x = 2\n")
    (r / "scripts" / "certify_a.py").write_bytes(b"print(2)\n")
    out = j(r, base)
    assert out["J1_pristine"] == ["engine/x.py: the file on disk differs from HEAD",
                                  "scripts/certify_a.py: the file on disk differs from HEAD"]


# ------------------------------------------------------------------ Gate J1 under the strict count reconciliation
#
# The owner's approval of strict Option A (CEO disposition 7980775960): J1's evidence-scope comparison is the strict
# standing rule of scripts/verify_count_reconciliation.py. Synthetic controls use Gate J's test-only inventory path; the
# production path (the pinned base and inventory) is exercised with the verifier's pins redirected to the synthetic
# repository, and its real pins are checked against this repository.

import verify_count_reconciliation as vcr  # noqa: E402

J_INV = {
    "certification/A_certification.json": {"path": "certification/A_certification.json", "line": 4,
                                           "old": '  "modules_scanned": 265', "new": '  "modules_scanned": 267'},
    "reports/certification/A.report.md": {"path": "reports/certification/A.report.md", "line": 3,
                                          "old": "- Anti-fitting scan: 265", "new": "- Anti-fitting scan: 267"},
}


def reconcile_j(r, only=None):
    for rel, e in J_INV.items():
        if only is not None and rel not in only:
            continue
        path = r / rel
        lines = path.read_bytes().split(b"\n")
        assert lines[e["line"] - 1] == e["old"].encode()
        lines[e["line"] - 1] = e["new"].encode()
        path.write_bytes(b"\n".join(lines))


def test_gate_j1_the_committed_exact_reconciliation_passes_and_j2_is_unchanged(j_repo):
    r, base = j_repo
    reconcile_j(r)
    _git(r, "commit", "-q", "-am", "reconcile")
    out = j(r, base, J_INV)
    assert out["J1_pristine"] == [] and out["J2_regenerated_drift"] == []
    # J2 unchanged: a stale regeneration (265 again) after the reconciliation is drift
    for rel in J_INV:
        (r / rel).write_bytes((r / rel).read_bytes().replace(b"267", b"265"))
    out = j(r, base, J_INV)
    assert out["J1_pristine"] == [] and len(out["J2_regenerated_drift"]) == 2


@pytest.mark.parametrize("departure", ["one_left_at_265", "extra_byte", "mode", "removed", "other_legacy_file"])
def test_gate_j1_rejects_every_departure_from_the_exact_reconciliation(j_repo, departure):
    r, base = j_repo
    if departure == "one_left_at_265":
        reconcile_j(r, only={"certification/A_certification.json"})
    else:
        reconcile_j(r)
    md = "reports/certification/A.report.md"
    if departure == "extra_byte":
        (r / md).write_bytes((r / md).read_bytes().replace(b"- Date: ", b"- Date:  "))
    elif departure == "removed":
        _git(r, "rm", "-q", "-f", md)
    elif departure == "other_legacy_file":
        (r / "certification" / "B_certification.json").write_bytes(b"{}\n")
        _git(r, "add", "certification/B_certification.json")
        _git(r, "commit", "-q", "-am", "B added")
        (r / "certification" / "B_certification.json").write_bytes(b"{ }\n")
    _git(r, "add", "-A")
    if departure == "mode":
        _git(r, "update-index", "--chmod=+x", md)
    _git(r, "commit", "-q", "-m", departure)
    base_now = _git(r, "rev-parse", "HEAD~1") if departure == "other_legacy_file" else base
    if departure == "other_legacy_file":            # B exists at the (new) base and its bytes changed
        out = j(r, base_now, {})
        assert out["J1_pristine"] == ["certification/B_certification.json: legacy bytes changed, and it is not in the "
                                      "inventory"]
        return
    out = j(r, base, J_INV)
    want = {"one_left_at_265": "line 3 is still 265", "extra_byte": "differs from the base other than by exactly line 3",
            "mode": "file mode changed (100644 -> 100755)", "removed": "a legacy evidence file was removed"}[departure]
    assert len(out["J1_pristine"]) == 1 and want in out["J1_pristine"][0], out["J1_pristine"]


def test_gate_j1_new_evidence_is_separately_governed(j_repo):
    r, base = j_repo
    reconcile_j(r)
    (r / "certification" / "NEW_certification.json").write_bytes(b"{}\n")
    _git(r, "add", "-A")
    _git(r, "commit", "-q", "-m", "reconcile + new evidence")
    assert j(r, base, J_INV)["J1_pristine"] == []


@pytest.fixture()
def pinned_j(j_repo, monkeypatch):
    """The production path of Gate J (no inventory argument), with the verifier's pins redirected to the synthetic
    repository: its base, its inventory digest, and an inventory of 2 entries (1 JSON, 1 report)."""

    r, base = j_repo
    inv = {"base": base, "from": 265, "to": 267, "entries": list(J_INV.values())}
    raw = (json.dumps(inv, indent=1) + "\n").encode()
    monkeypatch.setattr(vcr, "BASE", base)
    monkeypatch.setattr(vcr, "INVENTORY_SHA256", hashlib.sha256(raw).hexdigest())
    monkeypatch.setattr(vcr, "ENTRIES", 2)
    monkeypatch.setattr(vcr, "COMPOSITION", {"json": 1, "report": 1, "console": 0})
    (r / "scripts").mkdir(exist_ok=True)
    (r / "scripts" / "verify_count_reconciliation.py").write_bytes(Path(vcr.__file__).read_bytes())
    return r, base, raw


def test_gate_j_production_path_reads_the_pinned_inventory_from_head(pinned_j):
    r, base, raw = pinned_j
    run_j = lambda b=base: cert.gate_j(root=r, base=b, consumed=("engine/x.py",))  # noqa: E731
    reconcile_j(r)
    _git(r, "add", "-A")
    _git(r, "commit", "-q", "-m", "reconcile without the inventory")
    assert any("is not committed at HEAD" in f for f in run_j()["J1_pristine"])
    (r / "scripts" / "count_inventory.json").write_bytes(raw)
    _git(r, "add", "-A")
    _git(r, "commit", "-q", "-m", "inventory")
    assert run_j()["J1_pristine"] == []
    # the inventory as committed must hash to the pin
    (r / "scripts" / "count_inventory.json").write_bytes(raw.replace(b"\n", b"\n "))
    _git(r, "commit", "-q", "-am", "inventory re-serialised")
    out = run_j()["J1_pristine"]
    assert len(out) == 1 and "the strict standing rule refused (inventory SHA-256" in out[0] and "is not the pinned" in out[0]
    _git(r, "revert", "--no-edit", "HEAD")
    assert run_j()["J1_pristine"] == []
    # the verifier and the inventory on disk must equal HEAD
    (r / "scripts" / "verify_count_reconciliation.py").write_bytes(b"# edited\n")
    assert run_j()["J1_pristine"] == ["scripts/verify_count_reconciliation.py: the file on disk differs from HEAD"]
    _git(r, "checkout", "-q", "--", "scripts/verify_count_reconciliation.py")
    # Gate J's base must be the reconciliation's pinned base
    assert any("is not the reconciliation's pinned base" in f for f in run_j(b=_git(r, "rev-parse", "HEAD"))["J1_pristine"])


def test_gate_j_production_pins_are_the_reconciliations():
    """The real pins, in this repository: one base, the committed inventory hashing to the verifier's pin."""

    assert cert.GATE_J_BASE == vcr.BASE == "f920f14e4eb1f71203cf89aa71aa767a270aac07"
    raw = (ROOT / vcr.INVENTORY_PATH).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == vcr.INVENTORY_SHA256
    assert len(vcr.load_inventory(raw)) == 65
    assert cert.RECONCILIATION_FILES == ("scripts/verify_count_reconciliation.py", vcr.INVENTORY_PATH)


# ------------------------------------------------------------------ official failure paths (CEO 7965180455 item 2)


@pytest.fixture
def fresh(monkeypatch, tmp_path):
    """Module state an official invocation sets (its fresh output directory) restored after each test; the committed
    report directory is a decoy holding a stale report that must never reach the upload."""

    monkeypatch.setattr(cert, "RUN_OUT", None)
    monkeypatch.setattr(cert, "WRITTEN", {})
    decoy = tmp_path / "reports"
    decoy.mkdir()
    (decoy / "run_report.json").write_bytes(b'{"stale": "DECOY committed report"}\n')
    monkeypatch.setattr(cert, "OUT", decoy)
    monkeypatch.setattr(cert, "HOLDOUT_RECORD", decoy / "holdout_record.json")      # absent: no recorded freeze
    return tmp_path


NONCE = "0f1e2d3c4b5a69788796a5b4c3d2e1f0"            # the workflow's per-invocation nonce (CEO 7978823918 item 2)


def official_argv(out, nonce=NONCE):
    return ["--official", "--freeze-commit", FREEZE, "--out-dir", str(out)] + (["--handoff-nonce", nonce] if nonce else [])


def files_in(out):
    return {f.name: f.read_text(encoding="utf-8") for f in sorted(out.iterdir())}


def assert_nothing_private(captured, out):
    text = captured.out + captured.err + "".join(files_in(out).values() if out.exists() else [])
    assert "someone" not in text and SECRET not in text and "Traceback" not in text and "DECOY" not in text


SETUP_STAGES = [("read_recorded_freeze", "setup: the holdout record"),
                ("resolve_seed", "setup: the seed and the venue"),
                ("initialize_ephemeris", "setup: the ephemeris"),
                ("certify", "the certification run")]


@pytest.mark.parametrize("hook, stage", SETUP_STAGES)
def test_an_injected_setup_error_is_bounded_before_any_raw_text_escapes(monkeypatch, fresh, capsys, hook, stage):
    """The CEO's reproduction: an initialization error carrying a private path escaped raw before the official handler.
    Every stage is now inside it: a type-only diagnostic, a screened failure record, exit 3."""

    monkeypatch.setattr(cert, "ci_oracle_job", lambda: [])
    monkeypatch.setattr(cert, "initialize_ephemeris", lambda: None)
    monkeypatch.setattr(cert, "certify", lambda args, seed: 0)

    def boom(*a, **k):
        raise RuntimeError(f"cannot open {SECRET}")

    monkeypatch.setattr(cert, hook, boom)
    out = fresh / "official-out"
    assert cert.main(official_argv(out)) == 3
    captured = capsys.readouterr()
    assert_nothing_private(captured, out)
    assert f"uncaught RuntimeError during {stage}" in captured.out
    record = json.loads(files_in(out)["interim_run.json"])
    assert record["official"] == {"result": "FAIL", "problems": [f"uncaught RuntimeError during {stage}"]}
    assert set(files_in(out)) == {"interim_run.json", "run_manifest.json", "upload_handoff.json"}


def test_the_setup_error_twin_without_an_error_reaches_the_run(monkeypatch, fresh, capsys):
    monkeypatch.setattr(cert, "ci_oracle_job", lambda: [])
    monkeypatch.setattr(cert, "initialize_ephemeris", lambda: None)
    seen = []
    monkeypatch.setattr(cert, "certify",
                        lambda args, seed: seen.append(seed) or cert.write_manifest({"verdict": "PASS_PENDING_L"}) or 0)
    assert cert.main(official_argv(fresh / "official-out")) == 0 and seen == [FREEZE]


def finish(monkeypatch, fresh, ci, drift=None):
    """finish_record for a complete official run (A to K and C passing, the holdout verified), in a fresh directory."""

    if drift is not None:
        monkeypatch.setattr(cert, "report_drift", lambda report: list(drift))
    out = fresh / "official-out"
    assert cert.prepare_run_out(str(out)) is None
    record = {"component": "PANCHANGA_TRANSITION_V1", "mode": "OFFICIAL (the CI oracle job)", "ci": ci,
              "freeze_commit": FREEZE, "holdout": verified()}
    code = cert.finish_record(record, all_pass(), cert.time.time(), NS(official=True))
    return code, out


def test_a_private_string_only_in_the_ci_metadata_fails_the_official_run(monkeypatch, fresh, capsys):
    """The CEO's reproduction: a private string only in interim CI metadata was withheld but still returned official
    PASS, exit 0, because the decision preceded that check. The whole record is now screened before the decision."""

    code, out = finish(monkeypatch, fresh, {"run_id": "1", "sha": FREEZE, "job": f"oracle {SECRET}"}, drift=[])
    captured = capsys.readouterr()
    assert code == 3
    record = json.loads(files_in(out)["interim_run.json"])
    assert record["official"]["result"] == "FAIL" and record["verdict"] == "FAIL"
    assert record["official"]["problems"] == ["1 string(s) withheld as private from the written evidence"]
    assert_nothing_private(captured, out)


def test_the_ci_metadata_twin_without_a_private_string_passes(monkeypatch, fresh, capsys):
    code, out = finish(monkeypatch, fresh, {"run_id": "1", "sha": FREEZE, "job": "oracle"}, drift=[])
    assert code == 0, capsys.readouterr().out
    record = json.loads(files_in(out)["interim_run.json"])
    assert record["official"] == {"result": "PASS", "problems": []} and record["verdict"] == "PASS_PENDING_L"


def test_a_private_string_reaching_only_the_written_record_after_the_decision_still_fails(monkeypatch, fresh, capsys):
    """Defence in depth: should anything private enter the record after the decision, the record as written is
    re-screened and a PASS becomes FAIL."""

    real = cert.official_problems

    def late(record, verdict, drift, withheld):
        problems = real(record, verdict, drift, withheld)
        record["late_note"] = f"seen at {SECRET}"
        return problems

    monkeypatch.setattr(cert, "official_problems", late)
    code, out = finish(monkeypatch, fresh, {"run_id": "1", "sha": FREEZE, "job": "oracle"}, drift=[])
    assert code == 3
    record = json.loads(files_in(out)["interim_run.json"])
    assert record["official"] == {"result": "FAIL", "problems": ["1 string(s) withheld from the run record as written"]}
    assert_nothing_private(capsys.readouterr(), out)


def _baseline_repo(tmp_path, report=None):
    r = tmp_path / "baseline"
    r.mkdir()
    _git(r, "init", "-q", "-b", "main")
    (r / "README").write_bytes(b"x\n")
    if report is not None:
        path = r / cert.REPORT_COMMITTED
        path.parent.mkdir(parents=True)
        path.write_bytes(report)
    _git(r, "add", ".")
    _git(r, "commit", "-q", "-m", "base")
    return r


def test_a_missing_baseline_fails_the_official_run_and_keeps_the_fresh_report(monkeypatch, fresh, capsys):
    monkeypatch.setattr(cert, "ROOT", _baseline_repo(fresh))
    code, out = finish(monkeypatch, fresh, {"run_id": "1", "sha": FREEZE, "job": "oracle"})
    assert code == 3
    record = json.loads(files_in(out)["interim_run.json"])
    assert record["official"]["problems"] == [f"run report: {cert.REPORT_COMMITTED} is not committed at HEAD, so "
                                              "GAP-1 report drift cannot be assessed"]
    report = json.loads(files_in(out)["run_report.json"])            # the fresh report is kept for review
    assert report["gates"]["C"]["cases"] == cert.C_CASES and "ci" not in report
    assert_nothing_private(capsys.readouterr(), out)


def test_the_missing_baseline_twin_with_the_committed_report_passes(monkeypatch, fresh, capsys):
    first = fresh / "first"
    first.mkdir()
    code, out = finish(monkeypatch, first, {"run_id": "1", "sha": FREEZE, "job": "oracle"}, drift=[])
    assert code == 0
    monkeypatch.undo()                     # fresh state again, now with the reviewed report committed at HEAD
    monkeypatch.setattr(cert, "RUN_OUT", None)
    monkeypatch.setattr(cert, "WRITTEN", {})
    monkeypatch.setattr(cert, "ROOT", _baseline_repo(fresh, (out / "run_report.json").read_bytes()))
    code, again = finish(monkeypatch, fresh, {"run_id": "2", "sha": FREEZE, "job": "oracle"})
    assert code == 0, capsys.readouterr().out
    assert json.loads(files_in(again)["interim_run.json"])["official"] == {"result": "PASS", "problems": []}


def test_an_early_refusal_writes_only_fresh_screened_files(monkeypatch, fresh, capsys):
    """The CEO's reproduction: an unconditional upload could pick up a committed report after an early refusal. The
    official run writes only into the fresh directory it creates; a refusal leaves a refusal record and a manifest."""

    for var in ("GITHUB_ACTIONS", "GITHUB_JOB", "RUNNER_OS", "GITHUB_SHA"):
        monkeypatch.delenv(var, raising=False)
    out = fresh / "official-out"
    assert cert.main(official_argv(out)) == 2
    files = files_in(out)
    assert set(files) == {"interim_run.json", "run_manifest.json", "upload_handoff.json"}
    assert "official run refused: venue" in json.loads(files["interim_run.json"])["official"]["problems"][0]
    manifest = json.loads(files["run_manifest.json"])
    assert manifest["files"] == {"interim_run.json": hashlib.sha256(files["interim_run.json"].encode()).hexdigest()}
    assert (fresh / "reports" / "run_report.json").read_bytes() == b'{"stale": "DECOY committed report"}\n'
    assert_nothing_private(capsys.readouterr(), out)


@pytest.mark.parametrize("case", ["exists", "relative", "inside_repo", "missing", "no_nonce", "bad_nonce"])
def test_an_unfresh_output_directory_is_refused_and_nothing_is_written(monkeypatch, fresh, capsys, case):
    monkeypatch.setattr(cert, "ci_oracle_job", lambda: [])
    monkeypatch.setattr(cert, "initialize_ephemeris", lambda: None)
    monkeypatch.setattr(cert, "certify", lambda args, seed: 0)
    existing = fresh / "official-out"
    existing.mkdir()
    (existing / "run_report.json").write_bytes(b"left by an earlier invocation\n")
    inside = cert.ROOT / "reports" / "panchanga_transition_v1" / "official-out-never-created"
    never = fresh / "never-created"
    argv = {"exists": official_argv(existing), "relative": official_argv("relative-out"),
            "inside_repo": official_argv(inside), "missing": ["--official", "--freeze-commit", FREEZE, "--handoff-nonce", NONCE],
            "no_nonce": official_argv(never, nonce=None), "bad_nonce": official_argv(never, nonce="0f1e2d3c")}[case]
    assert cert.main(argv) == 2
    flag = "--handoff-nonce" if case.endswith("nonce") else "--out-dir"
    assert f"official run refused: {flag}" in capsys.readouterr().out
    assert files_in(existing) == {"run_report.json": "left by an earlier invocation\n"}
    assert not inside.exists() and not Path("relative-out").exists() and not never.exists() and cert.WRITTEN == {}


def test_the_manifest_lists_exactly_the_files_of_this_invocation(monkeypatch, fresh, capsys):
    code, out = finish(monkeypatch, fresh, {"run_id": "1", "sha": FREEZE, "job": "oracle"}, drift=[])
    files = {f.name: f.read_bytes() for f in out.iterdir()}
    manifest = json.loads(files.pop("run_manifest.json"))
    assert manifest["files"] == {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
    assert set(files) == {"interim_run.json", "run_report.json"}


# ------------------------------------------------------------------ the upload decision (CEO 7978823918 item 2)
#
# The CEO's reproduction: with the configured output folder pre-created holding a stale run_report.json, the certifier
# correctly exited 2 and wrote nothing, yet the workflow selected that folder unconditionally with always(). The upload
# now needs a positive handoff from this invocation (its nonce, its final manifest) and takes only verified, staged files.

import gap1_upload_decision as upload  # noqa: E402

WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"
FRESH_DIR = "${{ runner.temp }}/gap1-official-${{ github.run_id }}-${{ github.run_attempt }}"
STAGE_DIR = "${{ runner.temp }}/gap1-upload-${{ github.run_id }}-${{ github.run_attempt }}"


def step_text(text, name):
    step = text[text.index(f"- name: {name}"):]
    return step[:step.index("\n      - name:", 1)]


def workflow_upload(out, nonce, stage, outcome, tmp_path):
    """The workflow's decision step as run (its CLI and GITHUB_OUTPUT), then the upload step's own condition."""

    output = tmp_path / f"github_output_{outcome or 'none'}_{len(list(tmp_path.iterdir()))}"
    status = upload.main(["--out-dir", str(out), "--nonce", nonce, "--stage-dir", str(stage), "--run-outcome", outcome,
                          "--github-output", str(output)])
    lines = output.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1 and lines[0] in ("upload=true", "upload=false")
    return lines[0] == "upload=true", status


def official_run(monkeypatch, fresh, out, drift=None, nonce=NONCE):
    """The official entry point end to end, with the run itself replaced by finish_record on a complete record."""

    monkeypatch.setattr(cert, "ci_oracle_job", lambda: [])
    monkeypatch.setattr(cert, "initialize_ephemeris", lambda: None)
    if drift is not None:
        monkeypatch.setattr(cert, "report_drift", lambda report: list(drift))

    def certify(args, seed):
        record = {"component": "PANCHANGA_TRANSITION_V1", "mode": "OFFICIAL (the CI oracle job)",
                  "ci": {"run_id": "1", "sha": FREEZE, "job": "oracle"}, "freeze_commit": seed, "holdout": verified()}
        return cert.finish_record(record, all_pass(), cert.time.time(), args)

    monkeypatch.setattr(cert, "certify", certify)
    return cert.main(official_argv(out, nonce))


@pytest.mark.parametrize("stale", ["report_only", "with_an_earlier_handoff"])
def test_workflow_decision_pre_existing_output_uploads_nothing(monkeypatch, fresh, capsys, stale):
    out, stage = fresh / "official-out", fresh / "upload-stage"
    out.mkdir()
    (out / "run_report.json").write_bytes(b'{"stale": "left by an earlier invocation"}\n')
    if stale == "with_an_earlier_handoff":      # even a complete, self-consistent earlier output is not this invocation's
        manifest = json.dumps({"invocation": {}, "files": {"run_report.json": hashlib.sha256(
            b'{"stale": "left by an earlier invocation"}\n').hexdigest()}}).encode()
        (out / "run_manifest.json").write_bytes(manifest)
        (out / "upload_handoff.json").write_bytes(json.dumps({
            "handoff": upload.HANDOFF_LABEL, "nonce": "a" * 32, "manifest": "run_manifest.json",
            "manifest_sha256": hashlib.sha256(manifest).hexdigest()}).encode())
    before = files_in(out)
    assert official_run(monkeypatch, fresh, out, drift=[]) == 2               # refused: the directory existed
    assert files_in(out) == before                                           # nothing written
    go, status = workflow_upload(out, NONCE, stage, "failure", fresh)
    assert go is False and not stage.exists()
    assert status == 0                                                        # the job still fails: the run exited 2
    reason = upload.decide(out, NONCE, fresh / "probe", "failure")[1]
    assert ("no upload handoff" if stale == "report_only" else "nonce mismatch") in reason


@pytest.mark.parametrize("outcome", ["skipped", "cancelled", ""])
def test_workflow_decision_skipped_or_cancelled_run_uploads_nothing(monkeypatch, fresh, capsys, outcome):
    out, stage = fresh / "official-out", fresh / "upload-stage"
    if outcome == "cancelled":                  # even a complete, valid output of a run that did not finish
        assert official_run(monkeypatch, fresh, out, drift=[]) == 0
        assert upload.verify(out, NONCE, "success")[1] is None
    go, status = workflow_upload(out, NONCE, stage, outcome, fresh)
    assert go is False and not stage.exists() and status == 0


def test_workflow_decision_interrupted_run_uploads_nothing(monkeypatch, fresh, capsys):
    """An interruption mid-run (here after the report and the record) leaves fresh files but no handoff."""

    monkeypatch.setattr(cert, "ci_oracle_job", lambda: [])
    monkeypatch.setattr(cert, "initialize_ephemeris", lambda: None)

    def interrupted(args, seed):
        cert.write_public(cert.run_out() / "run_report.json", {"partial": True})
        cert.write_record({"component": "PANCHANGA_TRANSITION_V1"})
        raise KeyboardInterrupt

    monkeypatch.setattr(cert, "certify", interrupted)
    out, stage = fresh / "official-out", fresh / "upload-stage"
    with pytest.raises(KeyboardInterrupt):
        cert.main(official_argv(out))
    assert set(files_in(out)) == {"run_report.json", "interim_run.json"}
    go, status = workflow_upload(out, NONCE, stage, "failure", fresh)
    assert go is False and not stage.exists() and status == 0


def test_workflow_decision_a_finalized_manifest_without_its_handoff_uploads_nothing(monkeypatch, fresh, capsys):
    out, stage = fresh / "official-out", fresh / "upload-stage"
    assert official_run(monkeypatch, fresh, out, drift=[]) == 0
    (out / "upload_handoff.json").unlink()                                   # interrupted just before the handoff
    go, status = workflow_upload(out, NONCE, stage, "success", fresh)
    assert go is False and not stage.exists()
    assert status == 1                                                        # a successful run must hand off


def test_workflow_decision_fresh_missing_baseline_failure_is_uploaded_and_still_fails(monkeypatch, fresh, capsys):
    monkeypatch.setattr(cert, "ROOT", _baseline_repo(fresh))
    out, stage = fresh / "official-out", fresh / "upload-stage"
    assert official_run(monkeypatch, fresh, out) == 3                        # the failing exit is kept
    record = json.loads(files_in(out)["interim_run.json"])
    assert "is not committed at HEAD" in record["official"]["problems"][0]
    go, status = workflow_upload(out, NONCE, stage, "failure", fresh)
    assert go is True and status == 0                                          # uploaded; the job fails on the run's exit
    staged = {f.name: f.read_bytes() for f in stage.iterdir()}
    assert set(staged) == {"run_report.json", "interim_run.json", "run_manifest.json", "upload_handoff.json"}
    assert staged == {name: (out / name).read_bytes() for name in staged}
    assert json.loads(staged["run_report.json"])["gates"]["C"]["cases"] == cert.C_CASES
    assert_nothing_private(capsys.readouterr(), stage)


def test_workflow_decision_twin_a_passing_run_is_uploaded(monkeypatch, fresh, capsys):
    out, stage = fresh / "official-out", fresh / "upload-stage"
    assert official_run(monkeypatch, fresh, out, drift=[]) == 0
    go, status = workflow_upload(out, NONCE, stage, "success", fresh)
    assert go is True and status == 0
    manifest = json.loads((stage / "run_manifest.json").read_bytes())
    assert "run_manifest.json" not in manifest["files"] and set(manifest["files"]) == {"interim_run.json", "run_report.json"}


@pytest.mark.parametrize("tamper", ["extra_file", "altered_file", "other_nonce", "stage_exists", "altered_manifest"])
def test_workflow_decision_rejects_anything_not_verified(monkeypatch, fresh, capsys, tamper):
    out, stage = fresh / "official-out", fresh / "upload-stage"
    assert official_run(monkeypatch, fresh, out, drift=[]) == 0
    nonce = NONCE
    if tamper == "extra_file":
        (out / "run_report_old.json").write_bytes(b"{}\n")
    elif tamper == "altered_file":
        (out / "run_report.json").write_bytes((out / "run_report.json").read_bytes() + b" ")
    elif tamper == "other_nonce":
        nonce = "f" * 32
    elif tamper == "stage_exists":
        stage.mkdir()
        (stage / "run_report.json").write_bytes(b"stale\n")
    elif tamper == "altered_manifest":
        (out / "run_manifest.json").write_bytes((out / "run_manifest.json").read_bytes() + b"\n")
    go, status = workflow_upload(out, nonce, stage, "success", fresh)
    assert go is False and status == 1
    assert (not stage.exists()) if tamper != "stage_exists" else files_in(stage) == {"run_report.json": "stale\n"}


def test_the_handoff_is_refused_when_a_file_follows_the_final_manifest(monkeypatch, fresh, capsys):
    """Written only after the screened manifest is final: a later file (unlisted) means no handoff, and exit 3."""

    monkeypatch.setattr(cert, "ci_oracle_job", lambda: [])
    monkeypatch.setattr(cert, "initialize_ephemeris", lambda: None)
    monkeypatch.setattr(cert, "certify", lambda args, seed: cert.write_manifest({"verdict": "PASS_PENDING_L"})
                        or cert.write_record({"late": True}) or 0)
    out = fresh / "official-out"
    assert cert.main(official_argv(out)) == 3
    assert "upload_handoff.json" not in files_in(out)
    assert "handoff NOT written: the manifest does not list exactly the files written" in capsys.readouterr().out
    assert upload.decide(out, NONCE, fresh / "upload-stage", "failure")[0] is False


def test_a_rewritten_manifest_never_lists_itself(monkeypatch, fresh):
    assert cert.prepare_run_out(str(fresh / "official-out")) is None
    cert.write_record({"x": 1})
    cert.write_manifest({"verdict": "PASS_PENDING_L"})
    cert.write_record({"x": 2})
    cert.write_manifest({"verdict": "FAIL"})
    listed = json.loads((cert.RUN_OUT / "run_manifest.json").read_bytes())["files"]
    assert listed == {"interim_run.json": hashlib.sha256((cert.RUN_OUT / "interim_run.json").read_bytes()).hexdigest()}
    assert cert.write_handoff(NONCE) is None


def test_the_workflow_gates_the_upload_on_this_invocations_handoff():
    text = WORKFLOW.read_text(encoding="utf-8")
    prepare = step_text(text, "Prepare the GAP-1 invocation")
    assert "id: gap1_prepare" in prepare and "secrets.token_hex(16)" in prepare and '>> "$GITHUB_OUTPUT"' in prepare
    run = step_text(text, "GAP-1 PANCHANGA_TRANSITION_V1 certifier")
    assert "id: gap1_run" in run and f"GAP1_OUT: {FRESH_DIR}" in run and '--out-dir "$GAP1_OUT"' in run
    assert "GAP1_NONCE: ${{ steps.gap1_prepare.outputs.nonce }}" in run and '--handoff-nonce "$GAP1_NONCE"' in run
    assert "if:" not in run.split("run: |")[0].replace("GAP1_", "")          # the run itself is not forced by always()
    decide = step_text(text, "Decide the GAP-1 upload")
    assert "id: gap1_upload" in decide and "if: always()" in decide
    assert "python -I scripts/gap1_upload_decision.py" in decide
    assert "GAP1_RUN_OUTCOME: ${{ steps.gap1_run.outcome }}" in decide and f"GAP1_STAGE: {STAGE_DIR}" in decide
    assert "GAP1_NONCE: ${{ steps.gap1_prepare.outputs.nonce }}" in decide
    send = step_text(text, "Upload the GAP-1 run record")
    assert "if: always() && steps.gap1_upload.outputs.upload == 'true'" in send
    assert f"path: {STAGE_DIR}/" in send and "if-no-files-found: error" in send
    assert "gap1-official" not in send and "reports/panchanga_transition_v1" not in send
    # the order: nonce, run, decision, upload
    order = [text.index(f"- name: {n}") for n in ("Prepare the GAP-1 invocation", "GAP-1 PANCHANGA_TRANSITION_V1 certifier",
                                                "Decide the GAP-1 upload", "Upload the GAP-1 run record")]
    assert order == sorted(order)



# ----------------------------------------------------------------------------- oracle child: effective Delta T (CEO 7989883940)


@pytest.mark.parametrize("seconds", [0.0] + [s for _, s in cert.pt.DELTA_T_REFERENCES])
def test_the_child_provider_check_rejects_a_delta_t_override_at_the_pre_check(provider, seconds):
    files, cfg, drik, const = provider
    swe_mod = FakeSwe(files)
    assert check(swe_mod, drik, const, cfg) == []                     # the clean twin
    swe_mod.delta_t_override = seconds
    assert any(p.startswith("effective Delta T at JD") for p in check(swe_mod, drik, const, cfg))


def test_a_delta_t_override_set_by_the_oracle_calls_is_rejected_at_the_post_check(provider):
    files, cfg, drik, const = provider
    swe_mod = FakeSwe(files)
    pre, snapshot = cert.oracle_provider_check(swe_mod, drik, const, cfg, {}, T, "LAHIRI")
    assert pre == []
    swe_mod.delta_t_override = 0.0                                  # set by the oracle's own calls
    post = check(swe_mod, drik, const, cfg, snapshot)
    assert any(p.startswith("effective Delta T at JD") for p in post)
    assert any(p.startswith("provider state changed since the pre-check: delta_t_s") for p in post)
    swe_mod.delta_t_override = None                                 # the clean twin
    assert check(swe_mod, drik, const, cfg, snapshot) == []


def test_negative_control_without_delta_t_in_the_configuration_the_child_check_would_not_see_an_override(provider):
    files, cfg, drik, const = provider
    swe_mod = FakeSwe(files)
    swe_mod.delta_t_override = 0.0
    blind = dict(cfg, delta_t_refs=[])
    assert check(swe_mod, drik, const, blind) == []                   # what the guard closes
    assert check(swe_mod, drik, const, cfg) != []


# ----------------------------------------------------------------------------- CEO 7992631413 (fakes and stubs only)


@pytest.fixture()
def automatic_delta_t():
    swe.set_delta_t_userdef(swe.DELTAT_AUTOMATIC)
    cert.pt._identity_before()                                      # the component's own priming: a clean start
    yield
    swe.set_delta_t_userdef(swe.DELTAT_AUTOMATIC)


def _sig(k, sun=None):
    """A result signature with the real shape (CEO 8006559292 item 2): the Sun and the Moon, six finite floats each, and
    three timelines whose transitions are 8-tuples."""

    sun = tuple(sun) if sun is not None else (100.0 + k, 0.0001, 0.98, 1.01, -6e-06, -7e-06)
    moon = (200.0 + k, 5.1, 0.0026, 12.0, -0.17, 1.8e-05)

    def tl(i):
        return (i, (i,), (i + 1,), (False, False), ((i, i, i + 1, 2451545.25 + k, 2451545.2500001 + k,
                                                     (2451545.24 + k, 2451545.26 + k), (2451545.2 + k, 2451545.3 + k),
                                                     False),))

    return repr((sun, moon, tl(5), tl(10), tl(20)))


def _measured(context="provider state", offset=0.0374):
    """The Delta T pre-check's measured discrepancy, in the component's own message format."""

    return {"error": "StaleProviderStateError", "message": context + ": " + "; ".join(
        f"effective Delta T at JD {jd} is {exp + offset!r} s, not {exp!r} s" for jd, exp in cert.pt.DELTA_T_REFERENCES)}


def _gcov8_rows():
    n = cert.G_COV8_WINDOWS * len(cert.G_COV8_PROFILES)
    fresh = [{"ok": _sig(i)} for i in range(n)]
    after = {name: list(fresh) for name in cert.G_COV8_HISTORIES}
    neg = []
    for _case in range(1 + len(cert.pt.DELTA_T_REFERENCES)):
        for p in range(len(cert.G_COV8_PROFILES)):
            neg += [_measured(), fresh[p * cert.G_COV8_WINDOWS]]
    return fresh, after, neg


def test_gcov8_judgement_accepts_exactly_the_complete_battery():
    fresh, after, neg = _gcov8_rows()
    assert cert.gcov8_failures(fresh, after, neg, len(cert.pt.DELTA_T_REFERENCES)) == []


@pytest.mark.parametrize("damage", ["empty histories", "a 19-row history", "an empty history", "a missing history",
                                    "an extra history", "19 fresh rows", "a differing row", "a short battery",
                                    "an accepted override", "a differing clean twin", "a refused fresh row"])
def test_gcov8_judgement_rejects_incomplete_or_wrong_results(damage):
    """Empty and truncated histories passed before (CEO 7992631413 item 3)."""

    fresh, after, neg = _gcov8_rows()
    first = cert.G_COV8_HISTORIES[0]
    if damage == "empty histories":
        after = {}
    elif damage == "a 19-row history":
        after[first] = after[first][:19]
    elif damage == "an empty history":
        after[first] = []
    elif damage == "a missing history":
        del after[first]
    elif damage == "an extra history":
        after["another history"] = list(fresh)
    elif damage == "19 fresh rows":
        fresh = fresh[:19]
    elif damage == "a differing row":
        after[first][7] = {"ok": _sig(99)}
    elif damage == "a short battery":
        neg = neg[:-1]
    elif damage == "an accepted override":
        neg[0] = dict(fresh[0])
    elif damage == "a differing clean twin":
        neg[1] = {"ok": _sig(99)}
    elif damage == "a refused fresh row":
        fresh[3] = {"error": "StaleProviderStateError", "message": "x"}
        for name in after:
            after[name][3] = fresh[3]
    assert cert.gcov8_failures(fresh, after, neg, len(cert.pt.DELTA_T_REFERENCES)) != []


@pytest.mark.parametrize("truncate", [False, True])
def test_gate_g_wires_gcov8_through_the_exact_judgement(monkeypatch, truncate):
    fresh, after, neg = _gcov8_rows()
    if truncate:
        after[cert.G_COV8_HISTORIES[2]] = after[cert.G_COV8_HISTORIES[2]][:19]
    answers = iter([{"r": fresh}, {"r": after, "neg": neg}])
    monkeypatch.setattr(cert, "child", lambda *a, **k: next(answers))
    out = cert.gate_g(only={"G-COV-8"})["G-COV-8"]
    assert (out != []) is truncate


@pytest.fixture()
def run_out(tmp_path, monkeypatch):
    monkeypatch.setattr(cert, "RUN_OUT", tmp_path / "out")
    (tmp_path / "out").mkdir()
    return tmp_path / "out"


@pytest.mark.parametrize("flag", ["--gate-f", "--quick"])
@pytest.mark.parametrize("case", ["override before", "override left by Gate F", "clean twin"])
def test_standalone_gate_f_and_quick_apply_the_raw_checkpoints(monkeypatch, tmp_path, automatic_delta_t, flag, case):
    """Standalone --gate-f and --quick bypassed a rejecting checkpoint, wrote output and returned 0 (item 2)."""

    monkeypatch.setattr(cert, "RUN_OUT", None)
    calls = []

    def recording_gate_f(seed, quick=False):
        calls.append(quick)
        if case == "override left by Gate F":
            swe.set_delta_t_userdef(0.0)
        return {"failures": [], "census": {}, "rates": {}}, {}, []

    monkeypatch.setattr(cert, "gate_f", recording_gate_f)
    if case == "override before":
        swe.set_delta_t_userdef(0.0)
    out = tmp_path / "out"
    code = cert.main([flag, "--out-dir", str(out)])
    written = sorted(p.name for p in out.iterdir()) if out.exists() else []
    if case == "clean twin":
        assert code == 0 and calls == [flag == "--quick"] and written
    else:
        assert code == 3 and written == []
        assert calls == ([] if case == "override before" else [flag == "--quick"])


@pytest.mark.parametrize("case", ["override before the sweep", "override left by the sweep", "clean twin"])
def test_the_holdout_hourly_sweep_is_checked_before_and_after(monkeypatch, automatic_delta_t, capsys, case):
    swept = []
    monkeypatch.setattr(cert, "frozen_at", lambda commit: [])
    monkeypatch.setattr(cert, "holdout_windows", lambda commit: [("w", i) for i in range(100)])

    def engine(mod, windows):
        if case == "override before the sweep":
            swe.set_delta_t_userdef(0.0)
        return []

    def hourly(windows):
        swept.append(len(windows))
        if case == "override left by the sweep":
            swe.set_delta_t_userdef(0.0)
        return {}

    monkeypatch.setattr(cert, "run_engine", engine)
    monkeypatch.setattr(cert, "hourly", hourly)
    monkeypatch.setattr(cert, "check_a", lambda *a: [])
    monkeypatch.setattr(cert, "check_b", lambda *a: ([], 0))
    monkeypatch.setattr(cert, "check_d", lambda *a: ([], 0))
    out = cert.holdout("0" * 40, {})
    assert set(out) <= set(cert.HOLDOUT_KEYS)                       # aggregate-only on every path
    if case == "clean twin":
        assert swept == [100] and out["result"] == "PASS" and "raw provider state" not in capsys.readouterr().err
    else:
        assert out["result"] == "FAIL" and out["windows"] == 100 and out["failure_count"] > 0
        assert "raw provider state" in capsys.readouterr().err
        assert swept == ([] if case == "override before the sweep" else [100])


@pytest.mark.parametrize("case", ["override before", "override during Gate C", "clean twin"])
def test_gate_c_checks_raw_state_before_and_before_its_case_output_is_retained(monkeypatch, run_out,
                                                                               automatic_delta_t, case):
    oracle_calls = []
    monkeypatch.setattr(cert, "gate_c_venue", lambda: None)
    monkeypatch.setattr(cert, "gate_c_cases", lambda: [(0, 2451545.0, cert.PARASHARI_LAHIRI)])

    def oracle(cfg):
        oracle_calls.append(len(cfg["cases"]))
        if case == "override during Gate C":
            swe.set_delta_t_userdef(0.0)
        return {"cases": []}, []

    monkeypatch.setattr(cert, "run_oracle_child", oracle)
    if case == "override before":
        swe.set_delta_t_userdef(0.0)
    out = cert.gate_c({("E", "parashari_lahiri"): (1.0, 2.0), ("S", "parashari_lahiri"): (1.0, 2.0)}, True)
    retained = (run_out / "gate_c_cases.json").exists()
    assert out["result"] == "FAIL"                                  # a single unmatched case can never pass
    if case == "clean twin":
        assert oracle_calls == [1] and retained and not any("raw provider state" in f for f in out["failures"])
    else:
        assert not retained and any("raw provider state" in f for f in out["failures"])
        assert oracle_calls == ([] if case == "override before" else [1])


FREEZE = "1" * 40


@pytest.fixture()
def draw_fakes(tmp_path, monkeypatch):
    """A holdout record in a temporary folder, a valid preflight, and a recording window generator (no real draw)."""

    record = tmp_path / "holdout_record.json"
    monkeypatch.setattr(cert, "HOLDOUT_RECORD", record)
    monkeypatch.setattr(cert, "freeze_identity", lambda commit: [])
    monkeypatch.setattr(cert, "frozen_at", lambda commit: [])
    generated = []
    monkeypatch.setattr(cert, "holdout_windows", lambda commit: generated.append(commit) or [("w", i) for i in range(100)])
    monkeypatch.setattr(cert, "run_engine", lambda mod, windows: [])
    monkeypatch.setattr(cert, "hourly", lambda windows: {})
    monkeypatch.setattr(cert, "check_a", lambda *a: [])
    monkeypatch.setattr(cert, "check_b", lambda *a: ([], 0))
    monkeypatch.setattr(cert, "check_d", lambda *a: ([], 0))
    return record, generated


def _record(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _aggregate_only(rec):
    return set(rec) <= set(cert.HOLDOUT_KEYS) | {"state", "error"} and not any(
        isinstance(v, (list, dict)) for v in rec.values())


def test_a_provider_failure_after_the_sweep_consumes_the_single_attempt(draw_fakes, monkeypatch, automatic_delta_t):
    """CEO 7992631413 item 1: FAIL without a window count wrote no record, and a retry generated again."""

    record, generated = draw_fakes
    monkeypatch.setattr(cert, "hourly", lambda windows: swe.set_delta_t_userdef(0.0) or {})
    out = cert.holdout_draw(FREEZE, {})
    swe.set_delta_t_userdef(swe.DELTAT_AUTOMATIC)
    rec = _record(record)
    assert out["result"] == "FAIL" and generated == [FREEZE]
    assert rec["result"] == "FAIL" and rec["state"] == "failed" and rec["windows"] == 100 and _aggregate_only(rec)
    assert cert.validate_holdout_record(rec)                       # never verifies
    retry = cert.holdout_draw(FREEZE, {})
    assert retry["result"] == "FAIL" and "no redraw" in retry["reason"] and generated == [FREEZE]


@pytest.mark.parametrize("error", [RuntimeError("provider lost"), KeyboardInterrupt()])
def test_an_interrupted_draw_is_recorded_and_never_retried(draw_fakes, monkeypatch, error):
    record, generated = draw_fakes

    def failing(mod, windows):
        raise error

    monkeypatch.setattr(cert, "run_engine", failing)
    if isinstance(error, Exception):
        out = cert.holdout_draw(FREEZE, {})
        assert out["result"] == "FAIL" and "interrupted" in out["reason"][0]
    else:
        with pytest.raises(KeyboardInterrupt):
            cert.holdout_draw(FREEZE, {})
    rec = _record(record)
    assert rec["state"] == "interrupted" and rec["result"] == "FAIL" and rec["freeze_commit"] == FREEZE
    assert _aggregate_only(rec) and cert.validate_holdout_record(rec)
    assert cert.holdout_draw(FREEZE, {})["result"] == "FAIL" and generated == [FREEZE]


def test_an_incomplete_reservation_never_verifies_and_blocks_a_draw(draw_fakes, monkeypatch):
    """A process killed after the reservation leaves only the reservation: it refuses a retry and never verifies."""

    record, generated = draw_fakes
    cert._write_holdout_state({"result": "RESERVED", "freeze_commit": FREEZE, "state": "reserved"}, exclusive=True)
    with pytest.raises(FileExistsError):                            # the reservation is an exclusive create
        cert._write_holdout_state({"result": "RESERVED"}, exclusive=True)
    assert cert.validate_holdout_record(_record(record))
    assert cert.holdout_draw(FREEZE, {})["result"] == "FAIL" and generated == []
    monkeypatch.setattr(cert, "committed_holdout_record", lambda: [])   # even if it were committed, it fails
    verify = cert.holdout_verify({})
    assert verify["result"] == "FAIL" and verify["verified"] is False


def test_a_failed_preflight_reserves_nothing_and_generates_nothing(draw_fakes, monkeypatch):
    record, generated = draw_fakes
    monkeypatch.setattr(cert, "frozen_at", lambda commit: ["the module differs from the freeze commit"])
    assert cert.holdout_draw(FREEZE, {})["result"] == "FAIL"
    assert not record.exists() and generated == []


def test_a_passing_draw_records_exactly_the_aggregates_once(draw_fakes, monkeypatch):
    record, generated = draw_fakes
    aggregates = {"result": "PASS", "freeze_commit": FREEZE, "windows": 100, "transitions": 5000, "midpoints": 4000,
                  "instants_inside_a_band": 0, "failure_count": 0}
    calls = []
    monkeypatch.setattr(cert, "holdout", lambda freeze, rates: calls.append(freeze) or dict(aggregates))
    assert cert.holdout_draw(FREEZE, {})["result"] == "PASS"
    rec = _record(record)
    assert rec == aggregates and cert.validate_holdout_record(rec) == []
    assert cert.holdout_draw(FREEZE, {})["result"] == "FAIL" and calls == [FREEZE]


# ------------------------------------------------- CEO 8004759839 and 8005387085: G-COV-7 exact, M17 scoring (fakes only)


def _gcov7_rows():
    n = cert.G_COV7_INSTANTS
    fresh = [{"ok": _sig(i)} for i in range(n)]
    return fresh, {k: list(fresh) for k in cert.G_COV7_HISTORIES}, {k: n for k in cert.G_COV7_HISTORIES}


def _witness(ran=None):
    ran = ran or {}
    return {k: [cert.G_COV7_WITNESS[k]] * ran.get(k, 40) + [[["missing"]]] * (40 - ran.get(k, 40))
            for k in cert.G_COV7_HISTORIES}


def test_gcov7_histories_are_the_committed_probes_six_with_the_right_bodies():
    """CEO 8005387085: the old "refused strict sun" history called a strict MOON request. The specification now names
    the probe's six (s7): Moshier Sun, Moon, Mars, bodies 0-9, then a refused strict Sun and a refused strict Moon."""

    w = cert.G_COV7_WITNESS
    assert cert.G_COV7_HISTORIES == ("moshier sun", "moshier moon", "moshier mars", "moshier bodies 0-9",
                                     "refused strict sun", "refused strict moon")
    assert w["refused strict sun"] == [[swe.SUN, swe.FLG_SWIEPH | swe.FLG_SPEED, 2300000.0, "refused",
                                        "EphemerisFallbackError"]]
    assert w["refused strict moon"] == [[swe.MOON, swe.FLG_SWIEPH | swe.FLG_SPEED, 2300000.0, "refused",
                                         "EphemerisFallbackError"]]
    assert [r[0] for r in w["moshier bodies 0-9"]] == list(range(10))
    assert all(r[1] & swe.FLG_MOSEPH and r[3:] == ["returned", True] for k in w if k.startswith("moshier") for r in w[k])
    for name in cert.G_COV7_HISTORIES:
        assert f'"{name}":' in cert.CHILD                          # each is defined in the child program
    probe = (Path(cert.ROOT) / "scripts" / "gap1_provider_nonsmooth_probe.py").read_text(encoding="utf-8")
    assert "calc_ut_checked(2300000.0, b, swe.FLG_SWIEPH | swe.FLG_SPEED, strict=True)" in probe
    assert '"refused strict Sun": lambda: refuse(swe.SUN)' in probe and '"refused strict Moon": lambda: refuse(swe.MOON)' in probe


@pytest.mark.parametrize("wrong", ["the old moon-for-sun history", "a strict call that was not refused", "wrong flags",
                                   "a Moshier call without the Moshier return flag", "a missing body", "no witness"])
def test_a_history_that_did_not_run_as_specified_is_never_counted(wrong):
    fresh, after, _ran = _gcov7_rows()
    witness = _witness()
    name = "refused strict sun"
    if wrong == "the old moon-for-sun history":
        witness[name] = [[[swe.MOON, swe.FLG_SWIEPH, 2378400.5, "refused", "EphemerisFallbackError"]]] * 40
    elif wrong == "a strict call that was not refused":
        witness[name] = [[[swe.SUN, swe.FLG_SWIEPH | swe.FLG_SPEED, 2300000.0, "not refused", None]]] * 40
    elif wrong == "wrong flags":
        name = "moshier moon"
        witness[name] = [[[swe.MOON, swe.FLG_MOSEPH, 2451545.0, "returned", True]]] * 40
    elif wrong == "a Moshier call without the Moshier return flag":
        name = "moshier sun"
        witness[name] = [[[swe.SUN, swe.FLG_MOSEPH, 2451545.0, "returned", False]]] * 40
    elif wrong == "a missing body":
        name = "moshier bodies 0-9"
        witness[name] = [cert.G_COV7_WITNESS[name][:9]] * 40
    elif wrong == "no witness":
        witness = None
    ran = cert.gcov7_ran(witness)
    assert ran.get(name) in (0, None)
    problems, _ = cert.gcov7_judgement(fresh, after, ran)
    assert any(name in p and "ran as specified" in p for p in problems)


def test_gcov7_complete_clean_twin_passes_and_a_genuine_mismatch_fails():
    fresh, after, ran = _gcov7_rows()
    assert cert.gcov7_judgement(fresh, after, cert.gcov7_ran(_witness())) == ([], [])
    after[cert.G_COV7_HISTORIES[1]][17] = {"ok": _sig(99)}
    problems, mismatches = cert.gcov7_judgement(fresh, after, ran)
    assert problems == [] and mismatches == ["moshier moon: 1 of 40 successful first results differ from a fresh process"]


@pytest.mark.parametrize("damage", [
    "an empty map", "an empty map and no fresh rows", "a single history", "a 39-row history", "a 41-row history",
    "an extra history", "a missing ran record", "a history that ran 39 times", "a ran count given as True",
    "a refused fresh row", "a refused history row", "a malformed row", "fresh rows missing", "39 fresh rows",
])
def test_gcov7_incomplete_malformed_or_refused_evidence_fails_and_is_never_a_mismatch(damage):
    """The CEO's synthetic cases (CEO 8004759839) each returned zero failures before; so did the others here."""

    fresh, after, ran = _gcov7_rows()
    first = cert.G_COV7_HISTORIES[0]
    if damage == "an empty map":
        after, ran = {}, {}
    elif damage == "an empty map and no fresh rows":
        fresh, after, ran = [], {}, {}
    elif damage == "a single history":
        after, ran = {first: after[first]}, {first: 40}
    elif damage == "a 39-row history":
        after[first] = after[first][:39]
    elif damage == "a 41-row history":
        after[first] = after[first] + [{"ok": _sig(0)}]
    elif damage == "an extra history":
        after["none"] = list(fresh); ran["none"] = 40
    elif damage == "a missing ran record":
        del ran[first]
    elif damage == "a history that ran 39 times":
        ran[first] = 39
    elif damage == "a ran count given as True":
        ran[first] = True
    elif damage == "a refused fresh row":
        fresh[5] = {"error": "StaleProviderStateError", "message": "x"}
    elif damage == "a refused history row":
        after[first][5] = {"error": "StaleProviderStateError", "message": "x"}
    elif damage == "a malformed row":
        after[first][5] = {"ok": _sig(5), "note": "extra"}
    elif damage == "fresh rows missing":
        fresh = None
    elif damage == "39 fresh rows":
        fresh = fresh[:39]
    problems, mismatches = cert.gcov7_judgement(fresh, after, ran)
    assert problems != []
    if damage in ("a refused history row", "a malformed row"):
        assert mismatches == []


@pytest.mark.parametrize("case", ["clean twin", "a 39-row history", "an empty map", "a mislabelled history",
                                  "the child fails"])
def test_gate_g_wires_gcov7_through_the_witnessed_exact_judgement(monkeypatch, case):
    fresh, after, _ran = _gcov7_rows()
    witness = _witness()
    if case == "a 39-row history":
        after[cert.G_COV7_HISTORIES[4]] = after[cert.G_COV7_HISTORIES[4]][:39]
    elif case == "an empty map":
        after, witness = {}, {}
    elif case == "a mislabelled history":
        witness["refused strict sun"] = [[[swe.MOON, swe.FLG_SWIEPH, 2378400.5, "refused", "EphemerisFallbackError"]]] * 40
    calls = []

    def fake(scenario, mod_text=None, *a, **k):
        calls.append(scenario)
        if case == "the child fails":
            raise RuntimeError("child failed")
        return {"r": fresh} if len(calls) == 1 else {"r": after, "witness": witness, "tid": {}, "files": {}}

    monkeypatch.setattr(cert, "child", fake)
    out = cert.gate_g(only={"G-COV-7"})["G-COV-7"]
    assert (out == []) is (case == "clean twin"), out


# ---- M17 scoring (CEO 8005387085): value differences, credited losses, typed refusals and invalid runs, in isolation


STALE = _measured()
IDENTITY = {"error": "ProviderIdentityError", "message": "provider identity: an unpinned ephemeris file is open: x.se1"}


def _m17_evidence():
    """Production passing exactly; M17 succeeding on clean inputs, refused by the expected guard after every history
    with a stale tidal setting witnessed; and a restored-priming twin that succeeds and equals the fresh rows."""

    fresh, after, _ran = _gcov7_rows()
    names = cert.G_COV7_HISTORIES
    files = {k: [["semo_18.se1", "sepl_18.se1"]] * 40 for k in names}
    prod = {"fresh": fresh, "r": after, "witness": _witness(), "tid": {k: [-25.58] * 40 for k in names}, "files": files}
    m17 = {"fresh": list(fresh), "r": {k: [dict(STALE)] * 40 for k in names}, "witness": _witness(),
           "tid": {k: [-25.58] * 40 for k in names}, "files": {k: [[]] * 40 for k in names}}
    twin = {"r": {k: list(fresh) for k in names}, "witness": _witness(), "files": dict(files)}
    return prod, m17, twin


def test_m17_scores_a_caused_history_dependent_loss_as_a_separately_labelled_kill():
    prod, m17, twin = _m17_evidence()
    s = cert.m17_score(prod, m17, twin)
    assert s["valid"] and s["killed"] and s["by"].startswith("history-dependent loss of a required result")
    assert all(t == {"match": 0, "value_difference": 0, "credited_loss": 40, "typed_refusal": 0} for t in s["tally"].values())


def test_m17_genuine_value_difference_is_reported_as_a_value_difference():
    prod, m17, twin = _m17_evidence()
    m17["r"] = {k: list(prod["fresh"]) for k in cert.G_COV7_HISTORIES}
    m17["r"]["moshier moon"][4] = {"ok": _sig(99)}
    s = cert.m17_score(prod, m17, twin)
    assert s["killed"] and s["by"].startswith("value difference: 1 of 240")
    assert s["tally"]["moshier moon"]["value_difference"] == 1 and s["tally"]["moshier sun"]["match"] == 40


@pytest.mark.parametrize("case", ["blanket refusal (M17 refuses its clean inputs too)", "a failed clean twin",
                                  "the restored-priming twin still refused", "the restored-priming twin differs",
                                  "an arbitrary exception", "an unrelated identity failure",
                                  "no stale tidal setting witnessed", "M17 matches everywhere"])
def test_m17_never_credits_a_refusal_without_every_condition(case):
    prod, m17, twin = _m17_evidence()
    if case.startswith("blanket refusal"):
        m17["fresh"] = [dict(STALE)] * 40
    elif case == "a failed clean twin":
        m17["fresh"] = [dict(STALE)] * 40
        m17["r"] = {k: [dict(STALE)] * 40 for k in cert.G_COV7_HISTORIES}
    elif case == "the restored-priming twin still refused":
        twin["r"] = {k: [dict(STALE)] * 40 for k in cert.G_COV7_HISTORIES}
    elif case == "the restored-priming twin differs":
        twin["r"] = {k: [{"ok": _sig(99)}] * 40 for k in cert.G_COV7_HISTORIES}
    elif case == "an arbitrary exception":
        m17["r"] = {k: [{"error": "RuntimeError", "message": "boom"}] * 40 for k in cert.G_COV7_HISTORIES}
    elif case == "an unrelated identity failure":
        m17["r"] = {k: [dict(IDENTITY)] * 40 for k in cert.G_COV7_HISTORIES}
    elif case == "no stale tidal setting witnessed":
        m17["tid"] = {k: [cert.pt.PINNED_TID_ACC] * 40 for k in cert.G_COV7_HISTORIES}
    elif case == "M17 matches everywhere":
        m17["r"] = {k: list(prod["fresh"]) for k in cert.G_COV7_HISTORIES}
    s = cert.m17_score(prod, m17, twin)
    assert s["valid"] and not s["killed"], s["by"]
    assert sum(t["credited_loss"] + t["value_difference"] for t in s["tally"].values()) == 0


@pytest.mark.parametrize("case", ["production refused once", "production mismatch", "production witness missing",
                                  "M17 history missing", "M17 39 rows", "M17 malformed row", "M17 witness missing",
                                  "M17 tidal witness missing", "M17 fresh rows missing", "twin witness missing",
                                  "twin 39 rows", "a child failed"])
def test_m17_is_never_scored_on_invalid_or_incomplete_evidence(case):
    prod, m17, twin = _m17_evidence()
    first = cert.G_COV7_HISTORIES[0]
    if case == "production refused once":
        prod["r"][first][3] = dict(STALE)
    elif case == "production mismatch":
        prod["r"][first][3] = {"ok": _sig(99)}
    elif case == "production witness missing":
        prod["witness"] = _witness({first: 39})
    elif case == "M17 history missing":
        del m17["r"][first]
    elif case == "M17 39 rows":
        m17["r"][first] = m17["r"][first][:39]
    elif case == "M17 malformed row":
        m17["r"][first] = [dict(STALE, extra=1)] + m17["r"][first][1:]
    elif case == "M17 witness missing":
        m17["witness"] = _witness({"refused strict moon": 0})
    elif case == "M17 tidal witness missing":
        m17["tid"][first] = m17["tid"][first][:39]
    elif case == "M17 fresh rows missing":
        m17["fresh"] = None
    elif case == "twin witness missing":
        twin["witness"] = {}
    elif case == "twin 39 rows":
        twin["r"][first] = twin["r"][first][:39]
    elif case == "a child failed":
        twin = {"error": "RuntimeError"}
    s = cert.m17_score(prod, m17, twin)
    assert s["valid"] is False and s["killed"] is False and s["tally"] is None
    assert s["by"].startswith("NOT KILLED: invalid or incomplete evidence")


def test_m17_verdict_collects_production_m17_and_the_restored_priming_twin(monkeypatch):
    prod, m17, twin = _m17_evidence()
    calls = []

    def fake_collect(mod_text=None, restore_priming=False, fresh=True):
        calls.append((mod_text, restore_priming, fresh))
        return prod if mod_text is None else (twin if restore_priming else m17)

    monkeypatch.setattr(cert, "gcov7_collect", fake_collect)
    v = cert.m17_verdict("mutant text")
    assert calls == [(None, False, True), ("mutant text", False, True), ("mutant text", True, False)]
    assert v["killed"] and v["scoring"]["valid"] and v["by"].startswith("history-dependent loss")


# ---- CEO 8006559292: complete valid evidence (cause, result integrity, witness and process integrity), in isolation


def _unreadable_refusal(monkeypatch, bad_jd=2415020.5, value=None):
    """The component's actual refusal when one Delta T read is unreadable (OSError) or returns `value`."""

    real = swe.deltat_ex

    def flaky(jd, flag):
        if jd == bad_jd:
            if value is None:
                raise OSError("simulated unreadable read")
            return value
        return real(jd, flag)

    monkeypatch.setattr(swe, "deltat_ex", flaky)
    try:
        cert.pt.panchanga_transitions(2451545.0, 2451546.0, cert.PARASHARI_LAHIRI)
    except Exception as error:  # noqa: BLE001
        return {"error": type(error).__name__, "message": str(error)}
    finally:
        monkeypatch.setattr(swe, "deltat_ex", real)
    return None


def test_only_the_measured_delta_t_discrepancy_is_recognised(monkeypatch):
    assert cert.measured_delta_t_refusal(_measured())
    assert cert.measured_delta_t_refusal(_measured(offset=-30.0))
    unreadable = _unreadable_refusal(monkeypatch)                    # the component's own exception (OSError once)
    assert unreadable["error"] == "StaleProviderStateError" and "could not be read (OSError)" in unreadable["message"]
    assert not cert.measured_delta_t_refusal(unreadable)
    nonfinite = _unreadable_refusal(monkeypatch, value=float("nan"))
    assert nonfinite is not None and "nan" in nonfinite["message"]
    assert not cert.measured_delta_t_refusal(nonfinite)


@pytest.mark.parametrize("damage", ["an unreadable part among measured ones", "inf", "a reading within the tolerance",
                                    "the wrong pin", "a date that is not a reference", "parts out of order",
                                    "a repeated part", "extra text", "another prefix", "another class", "no parts",
                                    "an unrelated message with the same prefix", "an extra key"])
def test_anything_but_a_measured_discrepancy_is_refused_by_the_recogniser(damage):
    refs = cert.pt.DELTA_T_REFERENCES
    parts = [f"effective Delta T at JD {jd} is {exp + 0.0374!r} s, not {exp!r} s" for jd, exp in refs]
    row = {"error": "StaleProviderStateError", "message": None}
    if damage == "an unreadable part among measured ones":
        parts[0] = f"effective Delta T at JD {refs[0][0]} could not be read (OSError)"
    elif damage == "inf":
        parts[1] = f"effective Delta T at JD {refs[1][0]} is inf s, not {refs[1][1]!r} s"
    elif damage == "a reading within the tolerance":
        parts = [f"effective Delta T at JD {refs[0][0]} is {refs[0][1] + 1e-9!r} s, not {refs[0][1]!r} s"]
    elif damage == "the wrong pin":
        parts[0] = f"effective Delta T at JD {refs[0][0]} is 3.0 s, not 1.0 s"
    elif damage == "a date that is not a reference":
        parts[0] = f"effective Delta T at JD 2400000.5 is 3.0 s, not {refs[0][1]!r} s"
    elif damage == "parts out of order":
        parts = parts[::-1]
    elif damage == "a repeated part":
        parts = parts + parts[-1:]
    elif damage == "extra text":
        parts[2] = parts[2] + " (and more)"
    elif damage == "no parts":
        parts = [""]
    row["message"] = "provider state: " + "; ".join(parts)
    if damage == "another prefix":
        row["message"] = row["message"].replace("provider state: ", "provider state changed: ")
    elif damage == "another class":
        row["error"] = "ProviderIdentityError"
    elif damage == "an unrelated message with the same prefix":
        row["message"] = "provider state: effective Delta T unavailable"
    elif damage == "an extra key":
        row["detail"] = "x"
    assert not cert.measured_delta_t_refusal(row)


def test_an_unreadable_read_earns_no_m17_credit_and_is_no_gcov8_override(monkeypatch):
    unreadable = _unreadable_refusal(monkeypatch)
    prod, m17, twin = _m17_evidence()
    m17["r"] = {k: list(prod["fresh"]) for k in cert.G_COV7_HISTORIES}
    m17["r"]["moshier sun"][0] = unreadable
    s = cert.m17_score(prod, m17, twin)
    assert s["valid"] and not s["killed"] and s["tally"]["moshier sun"]["typed_refusal"] == 1
    m17["r"]["moshier sun"][0] = _measured()                         # the valid loss twin
    s = cert.m17_score(prod, m17, twin)
    assert s["killed"] and s["tally"]["moshier sun"]["credited_loss"] == 1
    fresh, after, neg = _gcov8_rows()
    neg[0] = unreadable
    assert any("not refused" in f for f in cert.gcov8_failures(fresh, after, neg, len(cert.pt.DELTA_T_REFERENCES)))


@pytest.mark.parametrize("bad", ["five Sun values", "seven Moon values", "a null payload", "a nan value", "an int value",
                                 "a bool for an index", "a missing timeline", "a 7-value transition", "not a literal",
                                 "a list for the Sun", "an empty string"])
def test_malformed_success_evidence_is_rejected(bad):
    good = _sig(0)
    assert cert.valid_signature(good)
    v = list(ast.literal_eval(good))
    if bad == "five Sun values":
        v[0] = v[0][:5]
    elif bad == "seven Moon values":
        v[1] = v[1] + (1.0,)
    elif bad == "a nan value":
        text = good.replace("100.0", "float('nan')", 1)
    elif bad == "an int value":
        v[0] = (100,) + v[0][1:]
    elif bad == "a bool for an index":
        v[2] = (True,) + v[2][1:]
    elif bad == "a missing timeline":
        v = v[:4]
    elif bad == "a 7-value transition":
        v[3] = v[3][:4] + ((v[3][4][0][:7],),)
    elif bad == "a list for the Sun":
        v[0] = list(v[0])
    if bad == "a null payload":
        text = None
    elif bad == "not a literal":
        text = "__import__('os')"
    elif bad == "an empty string":
        text = ""
    elif bad != "a nan value":
        text = repr(tuple(v))
    assert not cert.valid_signature(text)
    assert not cert._successful({"ok": text})


def test_malformed_matching_rows_fail_gcov7_and_gcov8_and_never_score_m17():
    five = (100.0, 0.0001, 0.98, 1.01, -6e-06)
    bad = [{"ok": _sig(i, sun=five)} for i in range(40)]
    problems, _ = cert.gcov7_judgement(bad, {k: list(bad) for k in cert.G_COV7_HISTORIES},
                                       cert.gcov7_ran(_witness()))
    assert any("refused or malformed" in p for p in problems)
    fresh, after, neg = _gcov8_rows()
    fresh = [{"ok": None}] * 20
    after = {k: list(fresh) for k in cert.G_COV8_HISTORIES}
    assert cert.gcov8_failures(fresh, after, neg, len(cert.pt.DELTA_T_REFERENCES))
    prod, m17, twin = _m17_evidence()
    m17["r"] = {k: list(prod["fresh"]) for k in cert.G_COV7_HISTORIES}
    m17["r"]["moshier sun"][0] = {"ok": _sig(0, sun=five)}           # was scored as a value difference
    s = cert.m17_score(prod, m17, twin)
    assert s["valid"] is False and s["killed"] is False
    prod, m17, twin = _m17_evidence()
    twin["r"]["moshier sun"][0] = {"ok": None}                       # a malformed restored-priming twin
    assert cert.m17_score(prod, m17, twin)["valid"] is False


@pytest.mark.parametrize("damage", ["an empty witness prepended", "41 entries", "an int instant", "1 for True",
                                    "a tuple for a list", "an extra witness key", "a missing witness key"])
def test_witnesses_must_be_exact_in_keys_length_position_and_type(damage):
    w = _witness()
    name = "moshier sun"
    if damage == "an empty witness prepended":
        w[name] = [[]] + w[name]
    elif damage == "41 entries":
        w[name] = w[name] + [w[name][0]]
    elif damage == "an int instant":
        w[name] = [[[0, 4, 2451545, "returned", True]]] * 40
    elif damage == "1 for True":
        w[name] = [[[0, 4, 2451545.0, "returned", 1]]] * 40
    elif damage == "a tuple for a list":
        w[name] = [[(0, 4, 2451545.0, "returned", True)]] * 40
    elif damage == "an extra witness key":
        w["another history"] = []
    elif damage == "a missing witness key":
        del w["refused strict moon"]
    ran = cert.gcov7_ran(w)
    assert ran.get(name) != 40
    fresh, after, _ = _gcov7_rows()
    problems, _ = cert.gcov7_judgement(fresh, after, ran)
    assert problems


def test_a_prepended_witness_no_longer_lets_row_zero_earn_credit():
    prod, m17, twin = _m17_evidence()
    m17["r"] = {k: list(prod["fresh"]) for k in cert.G_COV7_HISTORIES}
    m17["r"]["moshier sun"][0] = _measured()
    assert cert.m17_score(prod, m17, twin)["killed"]                   # the valid loss twin
    m17["witness"]["moshier sun"] = [[]] + m17["witness"]["moshier sun"]
    s = cert.m17_score(prod, m17, twin)
    assert s["valid"] is False and s["killed"] is False


@pytest.mark.parametrize("record", ["tid", "files", "witness"])
def test_every_m17_record_must_have_exactly_the_six_history_keys(record):
    prod, m17, twin = _m17_evidence()
    m17[record]["another history"] = []
    assert cert.m17_score(prod, m17, twin)["valid"] is False


@pytest.mark.parametrize("case", ["exit 0, one result line", "exit 3 after the result", "two result lines",
                                  "no result line", "a non-object result"])
def test_a_failed_or_ambiguous_child_is_never_used(monkeypatch, case):
    line = "CHILD-RESULT " + json.dumps({"r": [1]})
    out = {"exit 0, one result line": (0, line), "exit 3 after the result": (3, line),
           "two result lines": (0, line + "\n" + line), "no result line": (0, "nothing"),
           "a non-object result": (0, "CHILD-RESULT [1, 2]")}[case]
    monkeypatch.setattr(cert.subprocess, "run", lambda *a, **k: NS(returncode=out[0], stdout=out[1] + "\n", stderr=""))
    if case == "exit 0, one result line":
        assert cert.child("out['r'] = [1]\n") == {"r": [1]}
    else:
        with pytest.raises(RuntimeError):
            cert.child("out['r'] = [1]\n")
        assert "error" in cert.gcov7_collect(None)
        assert cert.gcov7_run(None)[0]
