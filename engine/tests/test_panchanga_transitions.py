"""
PANCHANGA_TRANSITION_V1 (GAP-1) unit tests: ADR-0164 as ratified under ADR-0165.

Fast checks of the component's own contract. Certification is
`scripts/certify_panchanga_transitions.py` (gates A to L); these tests do not replace it.

- the frozen design values and the Gate F rates are present;
- the search core against synthetic functions whose transitions are known independently
  (an analytic solve followed by a walk over adjacent floats), with a negative control
  proving the comparison rejects a broken bracket side (mutant M14);
- every refusal class, including a stale provider state and a byte-altered ephemeris file
  (in a child process);
- one short real window against PANCHANGA_V1 evaluated directly.
"""

import math
import os
import shutil
import subprocess
import sys
import types
from pathlib import Path

import pytest
import swisseph as swe

from engine.astrology import panchanga_transitions as pt
from engine.astrology.longitude_utils import division_index, normalize_longitude
from engine.astrology.panchanga import karana_index, tithi_index, yoga_index
from engine.astronomy.ephemeris import initialize_ephemeris
from engine.astronomy.profile import KP_KRISHNAMURTI, PARASHARI_LAHIRI, CalculationProfile
from engine.astronomy.sidereal_planets import sidereal_planet_position

ROOT = Path(__file__).resolve().parents[2]
INF = math.inf
JD = 2451545.0


@pytest.fixture(scope="module", autouse=True)
def _ephemeris():
    initialize_ephemeris()


# ----------------------------------------------------------------------------- frozen values


def test_frozen_design_values():
    assert (pt.SUPPORT_LO, pt.SUPPORT_HI) == (2378497.5, 2597640.5)
    assert pt.ULP == 2.0 ** -31 == math.ulp(pt.SUPPORT_LO) == math.ulp(pt.SUPPORT_HI)
    assert pt.GRID_STEP_DAYS == 0.5
    assert pt.MAX_WINDOW_DAYS == 40.0
    assert pt.A_DEG == 1.0 / 3600.0
    assert pt.EPS_REF_DEG == 50.0 / 3600.0
    assert pt.B_CEILING == 1.0
    assert pt.TOL == 1e-10
    assert set(pt.CERTIFIED_PROFILES) == {"parashari_lahiri", "kp_krishnamurti"}


def test_gate_f_rates_are_frozen_and_ordered():
    keys = {(fn, p) for fn in ("E", "S") for p in ("parashari_lahiri", "kp_krishnamurti")}
    assert set(pt.R_MIN) == keys == set(pt.R_MAX)
    for key in keys:
        r_min, r_max = pt.R_MIN[key], pt.R_MAX[key]
        assert isinstance(r_min, float) and isinstance(r_max, float), f"{key} not frozen from Gate F"
        assert 0.0 < r_min < r_max


def test_band_and_envelope_formulas():
    r = 10.5
    assert pt.band_half_width(r) == math.nextafter(2.0 * pt.A_DEG / r, INF) + pt.ULP
    assert pt.envelope_half_width(r) == (pt.EPS_REF_DEG + 2.0 * pt.A_DEG) / r + pt.ULP
    assert pt.tau_max() == max(pt.envelope_half_width(v) for v in pt.R_MIN.values())


# ----------------------------------------------------------------------------- synthetic core


def _evaluator(mod, F):
    def evaluate(t):
        raw = normalize_longitude(F(t))
        return mod.Sample(t=t, e_raw=raw, karana=division_index(raw, 6.0, 60) + 1, s_raw=raw,
                          yoga=division_index(raw, 360.0 / 27.0, 27) + 1, tithi=division_index(raw, 12.0, 30) + 1)

    return evaluate


def _reference(F, inverse, t0, t1):
    """Karana transitions of F in [t0, t1): the analytic inverse, then a walk over adjacent floats."""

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


def _core_transitions(mod, F, t0, t1):
    st = mod._Core(_evaluator(mod, F), t0, t1, 0.001).search("E")
    return [(lo, hi) for j, lo, hi in st["found"] if t0 <= hi < t1]


def _linear(F0, rate):
    return (lambda t: F0 + rate * (t - JD)), (lambda v: JD + (v - F0) / rate)


_A = JD + 0.1 - 0.001   # the first grid instant of the fourth-root window (margin 0.001)

CASES = {
    "three roots in one grid cell": (*_linear(5.0, 40.0), JD + 0.1, JD + 1.1),
    "a boundary exactly at t0": (*_linear(6.0 - 1e-10, 11.0), JD, JD + 2.0),
    "a wrap through 360 degrees": (*_linear(350.0, 13.0), JD, JD + 3.0),
    # The first secant estimate lands a whole class past its target.
    "secant overshoot (fourth root)": (lambda t: 5.0 + 20.0 * max((t - _A) / 0.5, 0.0) ** 0.25,
                                       lambda v: _A + 0.5 * ((v - 5.0) / 20.0) ** 4, JD + 0.1, JD + 1.1),
}


@pytest.mark.parametrize("name", sorted(CASES))
def test_core_matches_independent_reference(name):
    F, inverse, t0, t1 = CASES[name]
    want = _reference(F, inverse, t0, t1)
    assert want, "the case must contain transitions"
    assert _core_transitions(pt, F, t0, t1) == want


def test_negative_control_broken_bracket_side_is_rejected():
    """Mutant M14 (side test K == j instead of K >= j) must disagree with the reference."""

    source = Path(pt.__file__).read_text(encoding="utf-8")
    old = "            if k >= j:\n                hi = x\n"
    assert source.count(old) == 1
    module = types.ModuleType("pt_m14")
    sys.modules["pt_m14"] = module
    exec(compile(source.replace(old, "            if k == j:\n                hi = x\n"), "pt_m14", "exec"), module.__dict__)
    F, inverse, t0, t1 = CASES["secant overshoot (fourth root)"]
    try:
        got = _core_transitions(module, F, t0, t1)
    except Exception:  # noqa: BLE001 - a crash is also a rejection
        return
    assert got != _reference(F, inverse, t0, t1)


def test_class_jump_of_two_is_a_pr1_violation():
    F = lambda t: 3.0 + 11.0 * (t - JD) + (7.0 if t >= JD + 0.2 else 0.0)  # noqa: E731
    with pytest.raises(pt.PR1ViolationError):
        pt._Core(_evaluator(pt, F), JD, JD + 1.0, 0.001).run(11.0, 11.0)


def test_overlapping_bands_are_refused():
    F = lambda t: 3.0 + 11.0 * (t - JD)  # noqa: E731
    with pytest.raises(pt.BandOverlapError):
        pt._Core(_evaluator(pt, F), JD, JD + 2.0, 0.001).run(0.0001, 0.0001)


def test_envelope_crossing_the_range_is_refused_not_truncated():
    F = lambda t: 6.0 - 1e-10 + 11.0 * (t - (pt.SUPPORT_HI - 0.0005))  # noqa: E731
    core = pt._Core(_evaluator(pt, F), pt.SUPPORT_HI - 0.01, pt.SUPPORT_HI - 0.0002, 0.0001)
    karana, yoga = core.run(10.49, 12.47)
    with pytest.raises(pt.PostSearchCoverageError):
        pt._post_search_guard(core.cache, (karana, yoga))


# ----------------------------------------------------------------------------- refusals


@pytest.mark.parametrize(
    "args, kwargs, error",
    [
        ((float("nan"), JD), {}, pt.NonFiniteWindowError),
        ((JD, float("inf")), {}, pt.NonFiniteWindowError),
        ((JD, JD), {}, pt.EmptyWindowError),
        ((JD, JD - 1.0), {}, pt.EmptyWindowError),
        ((JD, JD + 40.0001), {}, pt.WindowTooLongError),
        ((JD, JD + 1.0), {"strict": False}, pt.NonStrictRequestError),
        ((pt.SUPPORT_LO, pt.SUPPORT_LO + 1.0), {}, pt.PreSearchCoverageError),
        ((pt.SUPPORT_HI - 1.0, pt.SUPPORT_HI), {}, pt.PreSearchCoverageError),
    ],
)
def test_refusals(args, kwargs, error):
    with pytest.raises(error):
        pt.panchanga_transitions(*args, **kwargs)


def test_uncertified_and_forged_profiles_are_refused():
    custom = CalculationProfile(name="custom_lahiri", ayanamsa_mode=swe.SIDM_LAHIRI, house_system=b"P",
                                node_policy="mean")
    forged = CalculationProfile(name="parashari_lahiri", ayanamsa_mode=swe.SIDM_FAGAN_BRADLEY, house_system=b"P",
                                node_policy="mean")
    for profile in (custom, forged):
        with pytest.raises(pt.UncertifiedProfileError):
            pt.panchanga_transitions(JD, JD + 1.0, profile)


def test_stale_provider_state_is_refused(monkeypatch):
    monkeypatch.setattr(swe, "get_tid_acc", lambda: -25.8)
    with pytest.raises(pt.StaleProviderStateError):
        pt.panchanga_transitions(JD, JD + 1.0)


def test_byte_altered_ephemeris_file_is_refused(tmp_path):
    for name in ("sepl_18.se1", "semo_18.se1", "seas_18.se1"):
        shutil.copyfile(ROOT / name, tmp_path / name)
    target = tmp_path / "sepl_18.se1"
    data = bytearray(target.read_bytes())
    data[-1] ^= 0x01
    target.write_bytes(bytes(data))
    code = (
        "import sys\n"
        f"sys.path.insert(0, {str(ROOT)!r})\n"
        "from engine.astronomy.ephemeris import initialize_ephemeris\n"
        "from engine.astrology import panchanga_transitions as pt\n"
        "initialize_ephemeris()\n"
        "try:\n"
        "    pt.panchanga_transitions(2451545.0, 2451546.0)\n"
        "    print('ACCEPTED')\n"
        "except pt.ProviderIdentityError:\n"
        "    print('REFUSED')\n"
    )
    env = dict(os.environ, SE_EPHE_PATH=str(tmp_path))
    proc = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=300,
                          cwd=str(tmp_path))
    assert proc.stdout.strip().splitlines()[-1:] == ["REFUSED"], proc.stderr[-2000:]


# ----------------------------------------------------------------------------- one real window


def _classes(t, profile):
    sun = sidereal_planet_position(t, swe.SUN, profile.ayanamsa_mode, True).longitude
    moon = sidereal_planet_position(t, swe.MOON, profile.ayanamsa_mode, True).longitude
    return {"karana": karana_index(sun, moon), "tithi": tithi_index(sun, moon), "yoga": yoga_index(sun, moon)}


@pytest.mark.parametrize("profile, t0", [(PARASHARI_LAHIRI, 2451530.3), (KP_KRISHNAMURTI, 2380000.7)])
def test_short_real_window_against_panchanga_v1(profile, t0):
    t1 = t0 + 3.0
    result = pt.panchanga_transitions(t0, t1, profile)
    assert result.provenance["completeness"] == pt.COMPLETENESS_WORDING
    assert "path" not in repr(result.provenance["provider"]).lower()
    at_t0 = _classes(t0, profile)
    fn_of = {"karana": "E", "tithi": "E", "yoga": "S"}
    for kind in ("karana", "tithi", "yoga"):
        tl = getattr(result, kind)
        assert tl.index_at_t0 == at_t0[kind]
        assert tl.transitions, kind
        r_min = pt.R_MIN[(fn_of[kind], profile.name)]
        edges = [t0] + [tr.hi for tr in tl.transitions] + [t1]
        indices = [tl.index_at_t0] + [tr.new_index for tr in tl.transitions]
        for tr in tl.transitions:
            assert math.nextafter(tr.lo, INF) == tr.hi
            assert t0 <= tr.hi < t1
            assert (_classes(tr.lo, profile)[kind], _classes(tr.hi, profile)[kind]) == (tr.old_index, tr.new_index)
            w = math.nextafter(2.0 * pt.A_DEG / r_min, INF) + pt.ULP
            assert tr.band == (math.nextafter(tr.lo - w, -INF), math.nextafter(tr.hi + w, INF))
            assert tr.tau == (pt.EPS_REF_DEG + 2.0 * pt.A_DEG) / r_min + pt.ULP
        for a, b, want in zip(edges, edges[1:], indices):
            assert _classes(a + (b - a) / 2.0, profile)[kind] == want
    tithi_his = [tr.hi for tr in result.tithi.transitions]
    assert tithi_his == [tr.hi for tr in result.karana.transitions if tr.new_index % 2 == 1]


# ----------------------------------------------------------------------------- effective Delta T (s11.11 as clarified)
#
# CEO 7989883940: a user-defined Delta T (swe.set_delta_t_userdef) leaves the files and the tidal setting unchanged but
# shifts every UT position (zero moves the Moon by about 32 arcsec at 2000.0). The guard reads the effective Delta T at
# four distinct reference dates, before anything is computed and again after the request.


@pytest.fixture()
def automatic_delta_t():
    swe.set_delta_t_userdef(swe.DELTAT_AUTOMATIC)
    yield
    swe.set_delta_t_userdef(swe.DELTAT_AUTOMATIC)


def _signature(result):
    return (result.sun_at_t0, result.moon_at_t0,
            tuple((tl.index_at_t0, tl.classes_at_t0, tl.classes_at_end, tl.endpoint_in_band,
                   tuple((t.ordinal, t.lo, t.hi, t.band, t.envelope, t.flicker_observed)
                         for t in tl.transitions + tl.edge_bands))
                  for tl in (result.karana, result.tithi, result.yoga)))


def test_the_reference_dates_are_distinct_and_their_values_disjoint():
    dates = [jd for jd, _ in pt.DELTA_T_REFERENCES]
    values = sorted(seconds for _, seconds in pt.DELTA_T_REFERENCES)
    assert len(set(dates)) == len(dates) >= 3
    gaps = [b - a for a, b in zip(values, values[1:])]
    assert min(gaps) > 1e6 * pt.DELTA_T_TOLERANCE_S              # no constant can match two of them
    assert min(abs(v) for v in values) > 1e6 * pt.DELTA_T_TOLERANCE_S   # zero matches none


def test_the_reference_values_agree_with_the_independent_iae_table():
    """An independent transcription (IAE, `solar_return_references.DELTA_T`), within the 2 s allowance already used by
    `scripts/certify_solar_return.py` (DELTA_T_ALLOWANCE_SECONDS)."""

    sys.path.insert(0, str(ROOT))
    import solar_return_references as iae
    for jd, seconds in pt.DELTA_T_REFERENCES:
        table = iae.delta_t(jd)
        assert table is not None and abs(table - seconds) <= 2.0, (jd, seconds, table)


def test_the_pinned_provider_gives_the_reference_values_and_reading_them_changes_nothing(automatic_delta_t):
    pt._identity_before()
    before = (swe.get_tid_acc(), [swe.get_current_file_data(slot) for slot in range(5)])
    assert pt._delta_t_read()[0] == []
    assert (swe.get_tid_acc(), [swe.get_current_file_data(slot) for slot in range(5)]) == before


@pytest.mark.parametrize("seconds", [0.0] + [s for _, s in pt.DELTA_T_REFERENCES],
                         ids=["zero"] + [f"value-at-{jd}" for jd, _ in pt.DELTA_T_REFERENCES])
def test_a_delta_t_override_is_refused_before_anything_is_computed_and_its_clean_twin_is_accepted(seconds,
                                                                                                 automatic_delta_t):
    untouched = _signature(pt.panchanga_transitions(JD, JD + 1.0))
    swe.set_delta_t_userdef(seconds / 86400.0)
    with pytest.raises(pt.StaleProviderStateError, match="provider state: effective Delta T"):
        pt.panchanga_transitions(JD, JD + 1.0, KP_KRISHNAMURTI)
    with pytest.raises(pt.StaleProviderStateError, match="provider state: effective Delta T"):
        pt.panchanga_transitions(JD, JD + 1.0)
    swe.set_delta_t_userdef(swe.DELTAT_AUTOMATIC)                   # the clean twin
    assert _signature(pt.panchanga_transitions(JD, JD + 1.0)) == untouched


def test_a_delta_t_override_set_during_the_request_is_refused_by_the_post_check(monkeypatch, automatic_delta_t):
    untouched = _signature(pt.panchanga_transitions(JD, JD + 1.0))
    calls = [0]

    def hooked(*args, override, **kwargs):
        calls[0] += 1
        if override and calls[0] == 2:
            swe.set_delta_t_userdef(0.0)
        return sidereal_planet_position(*args, **kwargs)

    monkeypatch.setattr(pt, "sidereal_planet_position", lambda *a, **k: hooked(*a, override=True, **k))
    with pytest.raises(pt.StaleProviderStateError, match="changed during the request: effective Delta T"):
        pt.panchanga_transitions(JD, JD + 1.0)
    swe.set_delta_t_userdef(swe.DELTAT_AUTOMATIC)
    calls[0] = 0                                                    # the clean twin through the same hook
    monkeypatch.setattr(pt, "sidereal_planet_position", lambda *a, **k: hooked(*a, override=False, **k))
    assert _signature(pt.panchanga_transitions(JD, JD + 1.0)) == untouched


def test_negative_control_a_single_reference_date_accepts_a_constant_equal_to_its_value(monkeypatch,
                                                                                         automatic_delta_t):
    """Why several dates: with one date (mutant M21) a constant equal to that date's value passes the guard."""

    jd, seconds = pt.DELTA_T_REFERENCES[-1]
    swe.set_delta_t_userdef(seconds / 86400.0)
    with pytest.raises(pt.StaleProviderStateError):
        pt.panchanga_transitions(JD, JD + 1.0)
    monkeypatch.setattr(pt, "DELTA_T_REFERENCES", pt.DELTA_T_REFERENCES[-1:])
    pt.panchanga_transitions(JD, JD + 1.0)                          # accepted: the weakness the full set closes


def test_negative_control_without_the_guard_a_zero_override_moves_the_moon(automatic_delta_t):
    """The refusal matters: zero shifts the strict Moon at 2000.0 by tens of arcsec (no guard involved here)."""

    from engine.astronomy.ephemeris import calc_ut_checked
    clean = calc_ut_checked(JD, swe.MOON, swe.FLG_SWIEPH, strict=True)[0][0]
    swe.set_delta_t_userdef(0.0)
    shifted = calc_ut_checked(JD, swe.MOON, swe.FLG_SWIEPH, strict=True)[0][0]
    assert abs(shifted - clean) * 3600.0 > 20.0


def test_the_identity_record_carries_the_validated_snapshot_never_a_second_read(monkeypatch, automatic_delta_t):
    """CEO 7992631413 item 2: a second, unchecked read returned four zeros in simulation. Here the provider answers the
    pinned values to the first four reads and zero afterwards: the record must hold the four validated values."""

    pt._identity_before()
    real = swe.deltat_ex
    calls = [0]

    def answering(jd, flag):
        calls[0] += 1
        return real(jd, flag) if calls[0] <= len(pt.DELTA_T_REFERENCES) else 0.0

    monkeypatch.setattr(swe, "deltat_ex", answering)
    values = pt._effective_delta_t("provider state")
    assert values == [seconds for _jd, seconds in pt.DELTA_T_REFERENCES]
    assert calls[0] == len(pt.DELTA_T_REFERENCES)                   # one read per date, nothing after the check

    calls[0] = 0                                                    # negative control: the earlier second read

    def second_read(context):
        problems = pt._delta_t_read()[0]
        if problems:
            raise pt.StaleProviderStateError(context)
        return [swe.deltat_ex(jd, swe.FLG_SWIEPH) * 86400.0 for jd, _expected in pt.DELTA_T_REFERENCES]

    assert second_read("provider state") == [0.0] * len(pt.DELTA_T_REFERENCES)


def test_the_delta_t_check_is_internal_so_the_adr0166_scope_stays_thirteen():
    """CEO 7992631413 item 4: no new public callable in the module (C4 counts public engine callables)."""

    import ast
    tree = ast.parse((ROOT / "engine" / "astrology" / "panchanga_transitions.py").read_text(encoding="utf-8"))
    public = sorted(node.name for node in tree.body
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith("_"))
    assert public == ["band_half_width", "envelope_half_width", "panchanga_transitions", "provider_evaluator",
                      "tau_max"], public
