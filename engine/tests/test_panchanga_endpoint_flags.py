"""PANCHANGA_TRANSITION_V1: s11.3's endpoint flags per kind (CEO dispositions 7962708964 item 3, 7965180455 item 1 and
7978823918 item 1).

The tithi timeline used to inherit the karana flags, so an endpoint at E = 6 deg (a karana band to index 2, which is not
a tithi transition) flagged a tithi band where the tithi has one class. The flags are now derived from tithi bands at the
specified endpoints, and Gate B observes them (check_endpoint_flags).

The end flag is evaluated at t1, while a band whose lower end is exactly t1 is correctly absent from [t0, t1) (s11.14).
Gate B therefore checks it independently at equality with an extended witness (the same request, t1 one float outward),
never by adding a phantom edge or relaxing the check. Both ends are tested, including the 360 -> 0 wrap, at equality and
one float either side, with flipped flags, and with the request's half-open membership unchanged.

The witness may justify the end flag only through a band that starts exactly at t1 (a_j == t1). A witness band with
a_j < t1 overlaps [t0, t1), so its absence from the request is a missing member or edge: Gate B rejects it, at the 12 deg
crossing and at the wrap, and at t0 too, instead of letting the witness excuse it (7978823918 item 1).
"""

from __future__ import annotations

import dataclasses
import math
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import certify_panchanga_transitions as cert  # noqa: E402

from engine.astrology import panchanga_transitions as pt  # noqa: E402
from engine.astrology.longitude_utils import division_index, normalize_longitude  # noqa: E402

JD = 2451545.0
INF = math.inf
LAHIRI = pt.CERTIFIED_PROFILES["parashari_lahiri"]
R = {"E": pt.R_MIN[("E", "parashari_lahiri")], "S": pt.R_MIN[("S", "parashari_lahiri")]}
FIXED = '"endpoint_in_band": (in_tithi_band(core.t0), in_tithi_band(core.t1))}'
INHERITED = '"endpoint_in_band": karana["endpoint_in_band"]}'
KIND_FN = {"karana": "E", "tithi": "E", "yoga": "S"}
KIND_CI = {"karana": 0, "tithi": 1, "yoga": 2}

# theta: the E value exactly at the endpoint; whether that karana boundary is also a tithi boundary.
THETAS = {6.0: False, 12.0: True, 354.0: False, 360.0: True}


def linear(theta, anchor):
    return lambda t: theta + 11.0 * (t - anchor)


def synthetic_classes(F):
    def classes(t, profile=None):
        raw = normalize_longitude(F(t))
        return (division_index(raw, 6.0, 60) + 1, division_index(raw, 12.0, 30) + 1,
                division_index(raw, 360.0 / 27.0, 27) + 1)
    return classes


def run(mod, F, t0, t1):
    """The engine's search, bands and derivation on a synthetic phase (E = S = F), as a result-shaped object."""

    core = mod._Core(cert.synthetic_evaluator(mod, F), t0, t1, mod.tau_max())
    karana, yoga = core.run(R["E"], R["S"])
    tithi = mod._derive_tithi(core, karana)
    return NS(karana=mod._timeline("karana", karana), tithi=mod._timeline("tithi", tithi),
              yoga=mod._timeline("yoga", yoga))


def verifier(F, kind):
    classes = synthetic_classes(F)

    def verify(tr):
        problems = []
        if math.nextafter(tr.lo, INF) != tr.hi:
            problems.append("not adjacent floats")
        if (classes(tr.lo)[KIND_CI[kind]], classes(tr.hi)[KIND_CI[kind]]) != (tr.old_index, tr.new_index):
            problems.append("classes")
        if tuple(tr.band) != cert.certified_band(tr.lo, tr.hi, R[KIND_FN[kind]]):
            problems.append("band")
        return problems
    return verify


def flags_check(mod, F, t0, t1, kind, res=None, witness="auto"):
    res = res or run(mod, F, t0, t1)
    w = run(mod, F, t0, math.nextafter(t1, INF)) if witness == "auto" else witness
    return cert.check_endpoint_flags(kind, getattr(res, kind), t0, t1, w, verifier(F, kind))


# ----------------------------------------------------------------------------------------------- kind derivation (7962708964)


@pytest.mark.parametrize("end", [0, 1], ids=["t0", "t1"])
@pytest.mark.parametrize("theta", sorted(THETAS))
def test_tithi_flags_come_from_tithi_bands_at_both_ends(theta, end):
    t0, t1 = JD, JD + 1.0
    F = linear(theta, t1 if end else t0)
    res = run(pt, F, t0, t1)
    assert res.karana.endpoint_in_band[end] is True and res.karana.endpoint_in_band[1 - end] is False
    assert res.tithi.endpoint_in_band[end] is THETAS[theta]
    assert res.tithi.endpoint_in_band[1 - end] is False
    if end == 0:
        assert (len(res.tithi.classes_at_t0) == 2) is THETAS[theta]
    for kind in ("karana", "tithi"):
        assert flags_check(pt, F, t0, t1, kind, res) == []


def test_wrap_is_a_tithi_band_with_classes_30_and_1():
    res = run(pt, linear(360.0, JD), JD, JD + 1.0)
    assert res.karana.classes_at_t0 == (60, 1)
    assert res.tithi.classes_at_t0 == (30, 1)
    assert res.tithi.endpoint_in_band == (True, False)


@pytest.mark.parametrize("end", [0, 1], ids=["t0", "t1"])
@pytest.mark.parametrize("theta", [6.0, 354.0])
def test_negative_control_inherited_karana_flags_are_rejected_by_the_gate(theta, end):
    """The original defect, restored as a mutant: the gate must reject it at both ends (and at the pre-wrap boundary)."""

    mutant = cert.variant([(FIXED, INHERITED)])
    t0, t1 = JD, JD + 1.0
    F = linear(theta, t1 if end else t0)
    res = run(mutant, F, t0, t1)
    assert res.tithi.endpoint_in_band[end] is True          # the inherited (wrong) flag
    failures = flags_check(mutant, F, t0, t1, "tithi", res)
    assert failures and f"endpoint_in_band[{end}] is True" in failures[-1]


def test_the_mutant_anchor_is_the_shipped_line():
    assert Path(pt.__file__).read_text(encoding="utf-8").count(FIXED) == 1
    assert cert.SOURCE.count(FIXED) == 1


def test_negative_control_malformed_flags_are_rejected():
    F = linear(12.0, JD)
    res = run(pt, F, JD, JD + 1.0)
    for bad in [(1, 0), (True,), ("True", False)]:
        assert cert.check_endpoint_flags("tithi", dataclasses.replace(res.tithi, endpoint_in_band=bad), JD, JD + 1.0,
                                         None, None)


# ----------------------------------------------------------------------------------------------- equality at t1 (7965180455)
#
# The CEO's reproduction: a linear 11 deg/day phase crossing a tithi boundary (12 deg, and the 360 -> 0 wrap) at
# JD 2451545, t0 = 2451544.9, and t1 = a_j, the outward lower end of that crossing's band (about 2451544.999947038).

T0 = 2451544.9


def band_start(theta):
    """a_j of the crossing at JD, from a window that holds the whole band (the request's own grid interior)."""

    F = linear(theta, JD)
    res = run(pt, F, T0, JD + 1.0)
    (tr,) = [t for t in res.tithi.transitions if abs(t.hi - JD) < 1e-3]
    return F, tr.band[0], tr


@pytest.mark.parametrize("theta", [12.0, 360.0], ids=["12deg", "wrap"])
def test_at_equality_the_true_end_flag_passes_with_no_member_or_edge(theta):
    F, a, tr = band_start(theta)
    # CEO 7978823918 gives a_j = 2451544.999947043 at the frozen rate (7965180455 quoted about 2451544.999947038 from
    # r_min 10.49). The engine's band agrees exactly.
    assert a == 2451544.999947043
    res = run(pt, F, T0, a)
    for kind in ("karana", "tithi"):
        tl = getattr(res, kind)
        assert tl.endpoint_in_band == (False, True)                 # t1 = a_j lies in the band
        assert tl.transitions == () and tl.edge_bands == ()         # and the band is correctly absent from [t0, t1)
        assert flags_check(pt, F, T0, a, kind, res) == []           # the extended witness confirms the flag
    before = (res.tithi.transitions, res.tithi.edge_bands)
    flags_check(pt, F, T0, a, "tithi", res)
    assert (res.tithi.transitions, res.tithi.edge_bands) == before   # membership unchanged: no phantom edge
    witness = run(pt, F, T0, math.nextafter(a, INF))
    assert [t.hi for t in witness.tithi.edge_bands] == [tr.hi] and witness.tithi.transitions == ()


@pytest.mark.parametrize("theta", [12.0, 360.0], ids=["12deg", "wrap"])
@pytest.mark.parametrize("step", [-1, 1], ids=["minus_1_float", "plus_1_float"])
def test_one_float_either_side_of_equality_passes(theta, step):
    F, a, tr = band_start(theta)
    t1 = math.nextafter(a, -INF if step < 0 else INF)
    res = run(pt, F, T0, t1)
    assert res.tithi.endpoint_in_band == (False, step > 0)
    if step > 0:
        assert [t.hi for t in res.tithi.edge_bands] == [tr.hi]       # a_j < t1: reported as an edge band, as before
    else:
        assert res.tithi.edge_bands == ()
    assert res.tithi.transitions == ()
    for kind in ("karana", "tithi"):
        assert flags_check(pt, F, T0, t1, kind, res) == []


@pytest.mark.parametrize("theta", [12.0, 360.0], ids=["12deg", "wrap"])
@pytest.mark.parametrize("step", [-1, 0, 1], ids=["minus_1_float", "equality", "plus_1_float"])
def test_a_flipped_end_flag_is_rejected(theta, step):
    F, a, tr = band_start(theta)
    t1 = a if step == 0 else math.nextafter(a, -INF if step < 0 else INF)
    res = run(pt, F, T0, t1)
    flipped = dataclasses.replace(res.tithi, endpoint_in_band=(False, not res.tithi.endpoint_in_band[1]))
    failures = cert.check_endpoint_flags("tithi", flipped, T0, t1, run(pt, F, T0, math.nextafter(t1, INF)),
                                         verifier(F, "tithi"))
    assert failures and "endpoint_in_band[1]" in failures[-1]


@pytest.mark.parametrize("theta", [12.0, 360.0], ids=["12deg", "wrap"])
def test_without_a_witness_the_equality_case_fails_closed_not_open(theta):
    F, a, tr = band_start(theta)
    res = run(pt, F, T0, a)
    assert cert.check_endpoint_flags("tithi", res.tithi, T0, a, None, None) == [
        f"tithi [{T0!r}, {a!r}): no extended witness for the end flag (fails closed)"]
    refused = cert.check_endpoint_flags("tithi", res.tithi, T0, a, ValueError("x"), None)
    assert refused and "refused (ValueError)" in refused[0]


@pytest.mark.parametrize("theta", [12.0, 360.0], ids=["12deg", "wrap"])
def test_a_witness_band_that_fails_independent_verification_is_rejected(theta):
    F, a, tr = band_start(theta)
    res = run(pt, F, T0, a)
    witness = run(pt, F, T0, math.nextafter(a, INF))
    bad = dataclasses.replace(witness.tithi.edge_bands[0], band=(a, witness.tithi.edge_bands[0].band[1] + 1e-6))
    forged = NS(karana=witness.karana, yoga=witness.yoga, tithi=dataclasses.replace(witness.tithi, edge_bands=(bad,)))
    failures = cert.check_endpoint_flags("tithi", res.tithi, T0, a, forged, verifier(F, "tithi"))
    assert any("the band" in f or "band" in f for f in failures)


def test_a_witness_that_does_not_reproduce_the_reported_bands_is_rejected():
    F = linear(12.0, JD)
    t0, t1 = T0, JD + 0.5                                           # the JD crossing is a member; t1 in no band
    res = run(pt, F, t0, t1)
    assert len(res.tithi.transitions) == 1
    empty = NS(karana=res.karana, yoga=res.yoga, tithi=dataclasses.replace(res.tithi, transitions=(), edge_bands=()))
    failures = cert.check_endpoint_flags("tithi", res.tithi, t0, t1, empty, verifier(F, "tithi"))
    assert failures and "does not reproduce" in failures[0]


@pytest.mark.parametrize("theta", [6.0], ids=["6deg_karana_only"])
def test_at_a_karana_only_band_start_the_tithi_flag_is_false_and_the_karana_flag_true(theta):
    F = linear(theta, JD)
    res = run(pt, F, T0, JD + 1.0)
    (tr,) = [t for t in res.karana.transitions if abs(t.hi - JD) < 1e-3]
    a = tr.band[0]
    res = run(pt, F, T0, a)
    assert res.karana.endpoint_in_band == (False, True) and res.tithi.endpoint_in_band == (False, False)
    for kind in ("karana", "tithi"):
        assert flags_check(pt, F, T0, a, kind, res) == []


# ----------------------------------------------------------------------------------------------- through Gate B itself


@pytest.fixture()
def synthetic_engine(monkeypatch):
    """The real entry point (pt.panchanga_transitions) over a synthetic phase: the provider and identity hooks only."""

    def install(F):
        monkeypatch.setattr(pt, "provider_evaluator", lambda profile: cert.synthetic_evaluator(pt, F))
        monkeypatch.setattr(pt, "_identity_before", lambda: {})
        monkeypatch.setattr(pt, "_identity_after", lambda before: None)
    return install


def sweep_of(F, t0, t1):
    classes = synthetic_classes(F)
    ts = [math.nextafter(t0, -INF)]
    k = 0
    while t0 + k / 24.0 < t1:
        ts.append(t0 + k / 24.0)
        k += 1
    ts.append(math.nextafter(t1, -INF))
    return {(t0, t1, LAHIRI.name): [(t, classes(t)) for t in ts]}


@pytest.mark.parametrize("theta", [12.0, 360.0], ids=["12deg", "wrap"])
@pytest.mark.parametrize("step", [-1, 0, 1], ids=["minus_1_float", "equality", "plus_1_float"])
def test_gate_b_passes_the_true_flag_and_rejects_a_flipped_one(synthetic_engine, theta, step):
    F, a, tr = band_start(theta)
    synthetic_engine(F)
    t1 = a if step == 0 else math.nextafter(a, -INF if step < 0 else INF)
    res = pt.panchanga_transitions(T0, t1, LAHIRI)
    good, _ = cert.check_b(pt, [(T0, t1, LAHIRI, res)], sweep_of(F, T0, t1), classes_fn=synthetic_classes(F))
    assert not [f for f in good if "endpoint_in_band" in f or "witness" in f], good
    flipped = dataclasses.replace(res, tithi=dataclasses.replace(
        res.tithi, endpoint_in_band=(False, not res.tithi.endpoint_in_band[1])))
    bad, _ = cert.check_b(pt, [(T0, t1, LAHIRI, flipped)], sweep_of(F, T0, t1), classes_fn=synthetic_classes(F))
    assert [f for f in bad if f.startswith("tithi") and "endpoint_in_band[1]" in f]


def test_gate_b_rejects_the_inherited_flag_mutant(synthetic_engine):
    F = linear(6.0, JD + 1.0)
    synthetic_engine(F)
    mutant = cert.variant([(FIXED, INHERITED)])
    mutant.provider_evaluator = lambda profile: cert.synthetic_evaluator(mutant, F)
    mutant._identity_before = lambda: {}
    mutant._identity_after = lambda before: None
    t0, t1 = JD, JD + 1.0
    res = mutant.panchanga_transitions(t0, t1, LAHIRI)
    bad, _ = cert.check_b(mutant, [(t0, t1, LAHIRI, res)], sweep_of(F, t0, t1), classes_fn=synthetic_classes(F))
    assert [f for f in bad if f.startswith("tithi") and "endpoint_in_band[1] is True" in f]


# ----------------------------------------------------------------------------------------------- omissions (7978823918 item 1)
#
# The CEO's reproduction: t0 = 2451544.9, t1 = nextafter(a_j, +inf), so a_j < t1 and the crossing's band overlaps
# [t0, t1) as a required edge. Removing only that edge, keeping the true end flag and leaving the extended witness intact
# used to pass Gate B, because the witness band holding t1 was accepted as the flag's justification.


def gate_b(F, t0, t1, res):
    failures, _ = cert.check_b(pt, [(t0, t1, LAHIRI, res)], sweep_of(F, t0, t1), classes_fn=synthetic_classes(F))
    return failures


def omitting(res, kind, **fields):
    return dataclasses.replace(res, **{kind: dataclasses.replace(getattr(res, kind), **fields)})


@pytest.mark.parametrize("theta", [12.0, 360.0], ids=["12deg", "wrap"])
@pytest.mark.parametrize("kind", ["tithi", "karana"])
def test_gate_b_rejects_a_missing_edge_one_float_past_the_band_start(synthetic_engine, theta, kind):
    F, a, tr = band_start(theta)
    synthetic_engine(F)
    t1 = math.nextafter(a, INF)
    res = pt.panchanga_transitions(T0, t1, LAHIRI)
    tl = getattr(res, kind)
    assert a < t1 and [t.hi for t in tl.edge_bands] == [tr.hi] and tl.endpoint_in_band == (False, True)
    assert gate_b(F, T0, t1, res) == []                                     # the intact result passes
    bad = gate_b(F, T0, t1, omitting(res, kind, edge_bands=()))            # the true end flag kept, witness intact
    assert [f for f in bad if f.startswith(kind) and "the request omits 1" in f and repr(tr.hi) in f], bad
    # the witness band holding t1 no longer justifies the flag: a_j < t1
    assert [f for f in bad if f.startswith(kind) and "endpoint_in_band[1] is True" in f], bad


@pytest.mark.parametrize("theta", [12.0, 360.0], ids=["12deg", "wrap"])
def test_gate_b_rejects_a_missing_member(synthetic_engine, theta):
    F = linear(theta, JD)
    synthetic_engine(F)
    t1 = JD + 0.5                                                           # the JD crossing is a member; t1 in no band
    res = pt.panchanga_transitions(T0, t1, LAHIRI)
    assert len(res.tithi.transitions) == 1 and res.tithi.endpoint_in_band == (False, False)
    assert gate_b(F, T0, t1, res) == []
    bad = gate_b(F, T0, t1, omitting(res, "tithi", transitions=()))
    assert [f for f in bad if f.startswith("tithi") and "the request omits 1" in f], bad


@pytest.mark.parametrize("theta", [12.0, 360.0], ids=["12deg", "wrap"])
def test_gate_b_rejects_a_missing_start_edge_even_with_the_start_flag_hidden(synthetic_engine, theta):
    F, a, tr = band_start(theta)
    synthetic_engine(F)
    t0 = math.nextafter(tr.hi, INF)                                         # hi < t0 <= b_j: an edge band at t0
    t1 = t0 + 0.5
    res = pt.panchanga_transitions(t0, t1, LAHIRI)
    assert [t.hi for t in res.tithi.edge_bands] == [tr.hi] and res.tithi.endpoint_in_band == (True, False)
    assert gate_b(F, t0, t1, res) == []
    bad = gate_b(F, t0, t1, omitting(res, "tithi", edge_bands=(), endpoint_in_band=(False, False)))
    assert [f for f in bad if f.startswith("tithi") and "the request omits 1" in f], bad


@pytest.mark.parametrize("theta", [12.0, 360.0], ids=["12deg", "wrap"])
@pytest.mark.parametrize("step", [-1, 0, 1], ids=["minus_1_float", "equality", "plus_1_float"])
def test_gate_b_preserves_equality_one_float_and_half_open_counts(synthetic_engine, theta, step):
    """Every Gate B check passes at a_j - 1 float, a_j and a_j + 1 float, with the half-open counts unchanged: no member,
    and an edge only once a_j < t1. Only at equality does a witness band (a_j == t1) decide the end flag."""

    F, a, tr = band_start(theta)
    synthetic_engine(F)
    t1 = a if step == 0 else math.nextafter(a, -INF if step < 0 else INF)
    res = pt.panchanga_transitions(T0, t1, LAHIRI)
    for kind in ("karana", "tithi"):
        tl = getattr(res, kind)
        assert (len(tl.transitions), len(tl.edge_bands)) == (0, 1 if step > 0 else 0)
        assert tl.endpoint_in_band == (False, step >= 0)
    assert gate_b(F, T0, t1, res) == []


def test_a_witness_band_starting_before_t1_never_justifies_the_flag():
    """Direct: a request missing its edge at a_j < t1 fails even when the flag matches the witness band."""

    F, a, tr = band_start(12.0)
    t1 = math.nextafter(a, INF)
    res = run(pt, F, T0, t1)
    missing = dataclasses.replace(res.tithi, edge_bands=())
    failures = cert.check_endpoint_flags("tithi", missing, T0, t1, run(pt, F, T0, math.nextafter(t1, INF)),
                                         verifier(F, "tithi"))
    assert any("the request omits 1 tithi band(s)" in f for f in failures)
    assert any("endpoint_in_band[1] is True" in f for f in failures)
    assert not any("witness band at" in f for f in failures)               # never "verified" as a justification
