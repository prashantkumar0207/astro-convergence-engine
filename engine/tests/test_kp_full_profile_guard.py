"""
KP full-profile boundary (forensic remediation 2026-12-05, Codex finding F11; frozen before the fix).

KP_CHAIN_V1 and KP_SIGNIFICATOR_V1 are certified under the complete KP_KRISHNAMURTI profile:
Krishnamurti ayanamsa, Placidus cusps, mean node, sidereal frame, strict Swiss ephemeris. A snapshot
or chart that keeps the profile *name* but differs in any other field must be refused before a KP
chart or judgment can be produced. The expected provenance is built here from the profile's declared
fields, not from the guard under test.

Positive control: the stock profile is accepted and its judgments are unchanged (the baseline
verdicts below are the pre-change values recorded by the forensic probe at dea7ea5).
"""

import dataclasses

import pytest
import swisseph as swe

from engine.astronomy.astronomy_snapshot import astronomy_snapshot
from engine.astronomy.profile import KP_KRISHNAMURTI, NODE_POLICY_MEAN
from engine.kp.chart import KpProfileError, kp_chart, kp_chart_from_snapshot
from engine.kp.significators import judge_marriage
from engine.kp_interpretation.conditions import KpConditionError, require_kp_chart
from engine.models.birth_data import BirthData
from engine.models.provenance import Provenance

#: The ratified KP profile, spelled out field by field (independent of the guard's own construction).
EXPECTED = Provenance(
    profile_name="kp_krishnamurti",
    ayanamsa_mode=swe.SIDM_KRISHNAMURTI,
    frame="sidereal",
    house_system="P",
    node_policy=NODE_POLICY_MEAN,
    ephemeris_mode="swieph",
)

LAT, LON = 41.7, 24.2


def _jd(day):
    return swe.julday(2018, 8, day, 4.75, swe.GREG_CAL)


#: Pre-change verdicts at dea7ea5 for the 13 forensic sample dates (Codex probe-output.json, kp_profile).
BASELINE_VERDICTS = {
    2: "MIXED", 4: "MIXED", 6: "MIXED", 8: "MIXED", 10: "MIXED", 12: "UNDETERMINED", 14: "MIXED",
    16: "MIXED", 18: "MIXED", 20: "MIXED", 22: "MIXED", 24: "DENIED", 26: "UNDETERMINED",
}


def test_stock_profile_accepted_and_provenance_is_complete():
    chart = kp_chart_from_snapshot(astronomy_snapshot(_jd(2), LAT, LON, KP_KRISHNAMURTI))
    assert chart.provenance == EXPECTED


def test_birthdata_entry_point_carries_complete_profile():
    chart = kp_chart(BirthData(1985, 12, 21, 14, 40, 0.0, 25.6, 85.1333, "Asia/Kolkata"))
    assert chart.provenance == EXPECTED
    require_kp_chart(chart)


@pytest.mark.parametrize("day", sorted(BASELINE_VERDICTS))
def test_stock_profile_verdicts_unchanged(day):
    chart = kp_chart_from_snapshot(astronomy_snapshot(_jd(day), LAT, LON, KP_KRISHNAMURTI))
    assert judge_marriage(chart).verdict == BASELINE_VERDICTS[day]


@pytest.mark.parametrize("day", sorted(BASELINE_VERDICTS))
def test_whole_sign_variant_refused_on_every_forensic_sample(day):
    variant = dataclasses.replace(KP_KRISHNAMURTI, house_system=b"W")
    with pytest.raises(KpProfileError, match="house_system"):
        kp_chart_from_snapshot(astronomy_snapshot(_jd(day), LAT, LON, variant))


@pytest.mark.parametrize("code", [b"W", b"E", b"K", b"O", b"R", b"C", b"B"])
def test_non_placidus_house_systems_refused(code):
    variant = dataclasses.replace(KP_KRISHNAMURTI, house_system=code)
    with pytest.raises(KpProfileError, match="house_system"):
        kp_chart_from_snapshot(astronomy_snapshot(_jd(2), LAT, LON, variant))


def test_unverified_ephemeris_policy_refused():
    variant = dataclasses.replace(KP_KRISHNAMURTI, strict_ephemeris=False)
    with pytest.raises(KpProfileError, match="ephemeris_mode"):
        kp_chart_from_snapshot(astronomy_snapshot(_jd(2), LAT, LON, variant))


@pytest.mark.parametrize("field, value", [
    ("frame", "tropical"),
    ("house_system", "W"),
    ("ephemeris_mode", "moseph"),
    ("time_basis", "TT"),
])
def test_snapshot_with_altered_provenance_field_refused(field, value):
    snapshot = astronomy_snapshot(_jd(2), LAT, LON, KP_KRISHNAMURTI)
    altered = dataclasses.replace(snapshot, provenance=dataclasses.replace(snapshot.provenance, **{field: value}))
    with pytest.raises(KpProfileError, match=field):
        kp_chart_from_snapshot(altered)


def test_existing_name_ayanamsa_node_refusals_still_hold():
    snapshot = astronomy_snapshot(_jd(2), LAT, LON, KP_KRISHNAMURTI)
    for field, value in (("profile_name", "parashari_lahiri"), ("ayanamsa_mode", swe.SIDM_LAHIRI),
                         ("node_policy", "true")):
        altered = dataclasses.replace(snapshot, provenance=dataclasses.replace(snapshot.provenance, **{field: value}))
        with pytest.raises(KpProfileError):
            kp_chart_from_snapshot(altered)


def _valid_chart():
    return kp_chart_from_snapshot(astronomy_snapshot(_jd(24), LAT, LON, KP_KRISHNAMURTI))


def test_condition_guard_refuses_chart_with_non_kp_house_system():
    chart = _valid_chart()
    require_kp_chart(chart)
    forged = dataclasses.replace(chart, provenance=dataclasses.replace(chart.provenance, house_system="W"))
    with pytest.raises(KpConditionError):
        require_kp_chart(forged)


def test_condition_guard_refuses_chart_without_provenance():
    chart = dataclasses.replace(_valid_chart(), provenance=None)
    with pytest.raises(KpConditionError):
        require_kp_chart(chart)


def test_judgment_refuses_missing_or_foreign_provenance():
    """K-7 (criteria v2.0.0): the public judgment refuses a chart with no provenance or a non-KP provenance."""

    chart = _valid_chart()
    assert judge_marriage(chart).verdict == "DENIED"
    with pytest.raises(KpProfileError):
        judge_marriage(dataclasses.replace(chart, provenance=None))
    for field, value in (("house_system", "W"), ("profile_name", "parashari_lahiri"), ("ephemeris_mode", "moseph")):
        with pytest.raises(KpProfileError, match=field):
            judge_marriage(dataclasses.replace(chart, provenance=dataclasses.replace(chart.provenance, **{field: value})))


def test_synthetic_fixture_marker_is_judged_but_never_public():
    """Hand-built rule-logic fixtures declare themselves; the marker is judged, never produced by the adapter, and
    refused at the interpretation boundary."""

    from engine.kp.chart import KP_SYNTHETIC_FIXTURE_PROVENANCE

    assert KP_SYNTHETIC_FIXTURE_PROVENANCE == dataclasses.replace(EXPECTED, ephemeris_mode="synthetic_fixture")
    chart = dataclasses.replace(_valid_chart(), provenance=KP_SYNTHETIC_FIXTURE_PROVENANCE)
    assert judge_marriage(chart).verdict == "DENIED"
    with pytest.raises(KpConditionError):
        require_kp_chart(chart)
    snapshot = astronomy_snapshot(_jd(2), LAT, LON, KP_KRISHNAMURTI)
    with pytest.raises(KpProfileError):
        kp_chart_from_snapshot(dataclasses.replace(snapshot, provenance=KP_SYNTHETIC_FIXTURE_PROVENANCE))


def test_whole_sign_judgment_unreachable_through_any_path():
    """The forensic changed verdict (DENIED -> MIXED at day 24) needs a whole-sign chart. The adapter refuses to
    build one, and a chart relabelled away from the full profile is refused by both downstream guards."""

    variant = dataclasses.replace(KP_KRISHNAMURTI, house_system=b"W")
    with pytest.raises(KpProfileError):
        kp_chart_from_snapshot(astronomy_snapshot(_jd(24), LAT, LON, variant))
    chart = _valid_chart()
    relabelled = dataclasses.replace(chart, provenance=dataclasses.replace(chart.provenance, house_system="W"))
    with pytest.raises(KpConditionError):
        require_kp_chart(relabelled)
    with pytest.raises(KpProfileError):
        judge_marriage(relabelled)
