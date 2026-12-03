"""SOLAR_RETURN_V1 (ADR-0148). Synthetic births only."""

import dataclasses
import math

import pytest
import swisseph as swe

import solar_return_references as references
import validate_solar_return_holdout as independent
from engine.astronomy.astronomy_snapshot import astronomy_snapshot, profile_provenance
from engine.astronomy.profile import KP_KRISHNAMURTI, PARASHARI_LAHIRI
from engine.astronomy.sidereal_planets import sidereal_planet_position
from engine.evidence.entity import OriginCertainty
from engine.transits import solar_return as module
from engine.transits.crossing import find_crossings
from engine.transits.solar_return import SolarReturnError, parent_identity, solar_return

BIRTH = swe.julday(1982, 11, 3, 4.5)
PLACE = (19.1, 72.9)
PARENT = astronomy_snapshot(BIRTH, *PLACE)


def call(**changes):
    arguments = {"parent": PARENT, "natal_latitude": PLACE[0], "natal_longitude": PLACE[1], "completed_years": 33,
                 "half_width_seconds": 120.0, "origin_certainty": "reported", **changes}
    return solar_return(**arguments)


def test_the_return_is_the_independent_one_and_carries_its_inputs():
    item = call()
    assert abs(item.julian_day - independent.independent_return(BIRTH, 33)) <= independent.BOUND_DAYS
    assert item.residual_arcsec <= 1e-4
    assert (item.completed_years, item.varsha_number, item.half_width_seconds, item.origin_certainty) == (33, 34, 120.0, "reported")
    assert item.natal_julian_day == BIRTH and item.natal_sun_longitude == PARENT.sidereal_planets["Sun"].longitude
    assert item.provenance == profile_provenance(PARASHARI_LAHIRI)
    assert item.parent_identity == parent_identity(PARENT, *PLACE)


@pytest.mark.parametrize("birth, years", references.holdout_cases()[:6])
def test_the_return_is_within_the_frozen_meeus_bound(birth, years):
    item = solar_return(astronomy_snapshot(birth, *PLACE), *PLACE, years, 0.0, "documented")
    expected = references.e2_return(birth + swe.deltat(birth), years) - swe.deltat(item.julian_day)
    assert abs(item.julian_day - expected) * 86400.0 <= 63.0


def test_the_interval_is_the_returns_of_the_natal_endpoints_widened_outward():
    item = call(half_width_seconds=3600.0)
    low, high = item.natal_interval
    assert low < BIRTH - 3600.0 / 86400.0 and high > BIRTH + 3600.0 / 86400.0
    for endpoint, bound, sign in ((low, item.return_interval[0], -1.0), (high, item.return_interval[1], 1.0)):
        assert bound - independent.independent_return(endpoint, 33) == pytest.approx(sign * 1e-6, abs=2e-9)
    assert call(half_width_seconds=0).natal_interval == (BIRTH, BIRTH)


def test_sensitivity_is_a_ratio_of_speeds_and_not_one():
    item = call(half_width_seconds=600.0)
    speed = [sidereal_planet_position(jd, swe.SUN, PARASHARI_LAHIRI.ayanamsa_mode).speed_longitude
             for jd in (BIRTH, item.julian_day)]
    measured = (item.return_interval[1] - item.return_interval[0] - 2e-6) / (item.natal_interval[1] - item.natal_interval[0])
    assert measured == pytest.approx(speed[0] / speed[1], abs=1e-6)


@pytest.mark.parametrize("changes, message", [
    ({"parent": None}, "AstronomySnapshot"),
    ({"parent": 216.9}, "AstronomySnapshot"),
    ({"parent": astronomy_snapshot(BIRTH, *PLACE, KP_KRISHNAMURTI)}, "provenance"),
    ({"parent": dataclasses.replace(PARENT, provenance=None)}, "provenance"),
    ({"parent": dataclasses.replace(PARENT, julian_day=math.nan)}, "finite"),
    ({"parent": dataclasses.replace(PARENT, julian_day=math.nextafter(BIRTH, 0.0))}, "not the snapshot"),
    ({"parent": dataclasses.replace(PARENT, julian_day=2415020.0)}, "domain"),
    ({"parent": dataclasses.replace(PARENT, provenance=dataclasses.replace(
        PARENT.provenance, ayanamsa_mode=True))}, "provenance"),
    ({"parent": dataclasses.replace(PARENT, ayanamsa=dataclasses.replace(PARENT.ayanamsa, mode=True))}, "not the snapshot"),
    ({"parent": dataclasses.replace(PARENT, ayanamsa=dataclasses.replace(
        PARENT.ayanamsa, value=PARENT.ayanamsa.value.hex()))}, "not the snapshot"),
    ({"parent": dataclasses.replace(PARENT, houses=dataclasses.asdict(PARENT.houses))}, "not the snapshot"),
    ({"parent": dataclasses.replace(PARENT, houses=dataclasses.replace(
        PARENT.houses, houses=list(PARENT.houses.houses)))}, "not the snapshot"),
    ({"parent": dataclasses.replace(PARENT, sidereal_planets=tuple(PARENT.sidereal_planets.items()))}, "not the snapshot"),
    ({"parent": dataclasses.replace(PARENT, sidereal_planets={**PARENT.sidereal_planets, 1: None})}, "no part of"),
    ({"parent": dataclasses.replace(PARENT, houses={1.0, 2.0})}, "no part of"),
    ({"parent": astronomy_snapshot(2448028, *PLACE)}, "finite float"),
    ({"natal_latitude": PLACE[0] + 1e-6}, "not the snapshot"),
    ({"natal_latitude": math.inf}, "finite"), ({"natal_latitude": 91.0}, "out of range"),
    ({"natal_longitude": True}, "finite"), ({"natal_longitude": 181.0}, "out of range"),
    ({"completed_years": 0}, "integer"), ({"completed_years": 121}, "integer"), ({"completed_years": 33.0}, "integer"),
    ({"completed_years": True}, "integer"),
    ({"half_width_seconds": None}, "finite"), ({"half_width_seconds": math.nan}, "finite"),
    ({"half_width_seconds": True}, "finite"), ({"half_width_seconds": -1e-9}, "43200"),
    ({"half_width_seconds": 43200.1}, "43200"),
    ({"origin_certainty": "certain"}, "H0"), ({"origin_certainty": OriginCertainty.REPORTED}, "H0"),
])
def test_refusals(changes, message):
    with pytest.raises(SolarReturnError, match=message):
        call(**changes)


def test_typed_content_separates_every_equal_value():
    values = [1, True, 1.0, "1", "0x1.0000000000000p+0", 0, False, 0.0, -0.0, None, "None", (1,), [1], {"a": 1}, {"a": True}]
    assert [module._same(left, right) for left in values for right in values].count(True) == len(values)
    assert module._same(PARENT, astronomy_snapshot(BIRTH, *PLACE))
    boolean = dataclasses.replace(PARENT, provenance=dataclasses.replace(PARENT.provenance, ayanamsa_mode=True))
    assert boolean == PARENT and not module._same(boolean, PARENT)
    assert parent_identity(boolean, *PLACE) != parent_identity(PARENT, *PLACE)


def test_every_changed_planet_of_the_parent_is_refused():
    for name, position in PARENT.sidereal_planets.items():
        changed = {**PARENT.sidereal_planets,
                   name: dataclasses.replace(position, longitude=math.nextafter(position.longitude, 400.0))}
        with pytest.raises(SolarReturnError, match="not the snapshot"):
            call(parent=dataclasses.replace(PARENT, sidereal_planets=changed))


@pytest.mark.parametrize("sign", [-1, 1])
def test_an_exact_hit_on_a_window_end_is_refused_not_lost(sign):
    """The kernel loses it (M-11); V1 never asks for it."""

    centre = BIRTH + 5 * module.SIDEREAL_YEAR_DAYS
    window = (centre - module.WINDOW_HALF_DAYS, centre + module.WINDOW_HALF_DAYS)
    exact = sidereal_planet_position(window[0] if sign < 0 else window[1], swe.SUN, swe.SIDM_LAHIRI).longitude
    assert find_crossings("Sun", exact, *window, PARASHARI_LAHIRI, kind="return") == ()
    with pytest.raises(SolarReturnError, match="not strictly bracketed"):
        module._solve(BIRTH, exact, 5)


def test_returns_outside_the_domain_are_refused_not_clipped():
    birth = module.DOMAIN_END_JD - 10 * module.SIDEREAL_YEAR_DAYS + 0.5
    with pytest.raises(SolarReturnError, match="the return .* outside"):
        solar_return(astronomy_snapshot(birth, *PLACE), *PLACE, 10, 0.0, "reported")
    birth = module.DOMAIN_START_JD + 0.1
    with pytest.raises(SolarReturnError, match="natal endpoint"):
        solar_return(astronomy_snapshot(birth, *PLACE), *PLACE, 10, 43200.0, "reported")


def test_the_frozen_constants_of_the_design():
    assert (module.PROFILE, module.DOMAIN_START_JD, module.DOMAIN_END_JD) == (PARASHARI_LAHIRI, 2415020.5, 2488434.5)
    assert (module.DOMAIN_START_JD, module.DOMAIN_END_JD) == (swe.julday(1900, 1, 1, 0.0), swe.julday(2101, 1, 1, 0.0))
    assert (module.MIN_COMPLETED_YEARS, module.MAX_COMPLETED_YEARS, module.MAX_HALF_WIDTH_SECONDS) == (1, 120, 43200.0)
    assert (module.SIDEREAL_YEAR_DAYS, module.WINDOW_HALF_DAYS, module.BRACKET_LIMIT_DEG) == (365.256363004, 5.0, 10.0)
    assert module.ORIGIN_CERTAINTIES == tuple(item.value for item in OriginCertainty)


@pytest.mark.parametrize("julian_day, admitted", [
    (2415020.5, True), (2488434.5, True),
    (math.nextafter(2415020.5, 0.0), False), (math.nextafter(2488434.5, math.inf), False)])
def test_the_domain_is_closed(julian_day, admitted):
    if admitted:
        assert module._in_domain("an instant", julian_day) == julian_day
    else:
        with pytest.raises(SolarReturnError, match="outside the certified domain"):
            module._in_domain("an instant", julian_day)


@pytest.mark.parametrize("ends", [
    (0.0, 1.0, 1.0, 1.0), (-1.0, 0.0, 1.0, 1.0), (1.0, -1.0, 1.0, 1.0), (-10.0, 1.0, 1.0, 1.0), (-1.0, 10.0, 1.0, 1.0),
    (-1.0, 1.0, 0.0, 1.0), (-1.0, 1.0, 1.0, -1.0), (math.nan, 1.0, 1.0, 1.0), (-1.0, 1.0, math.nan, 1.0)])
def test_the_bracket_is_strict(ends):
    module._require_bracket(-9.9, 9.9, 1e-9, 1e-9)
    with pytest.raises(SolarReturnError, match="not strictly bracketed"):
        module._require_bracket(*ends)


def test_a_sun_that_is_not_direct_at_a_window_end_is_refused(monkeypatch):
    real = module.sidereal_planet_position
    monkeypatch.setattr(module, "sidereal_planet_position", lambda *args, **kwargs: dataclasses.replace(
        real(*args, **kwargs), speed_longitude=-1.0))
    with pytest.raises(SolarReturnError, match="not strictly bracketed"):
        module._solve(BIRTH, PARENT.sidereal_planets["Sun"].longitude, 5)


@pytest.mark.parametrize("changes", [
    {"body": "Moon"}, {"kind": "longitude"}, {"direction": -1}, {"direction": 0}, {"direction": True}, {"target_longitude": 1.0}])
def test_an_event_that_is_not_the_direct_return_is_refused(changes):
    target = PARENT.sidereal_planets["Sun"].longitude
    centre = BIRTH + 5 * module.SIDEREAL_YEAR_DAYS
    window = (centre - module.WINDOW_HALF_DAYS, centre + module.WINDOW_HALF_DAYS)
    (event,) = find_crossings("Sun", target, *window, PARASHARI_LAHIRI, kind="return")
    assert module._require_event((event,), target, *window) is event
    with pytest.raises(SolarReturnError, match="not a direct return"):
        module._require_event((dataclasses.replace(event, **changes),), target, *window)


def test_the_wrap_is_half_open_at_minus_180():
    assert [module._wrap(value) for value in (0.0, 180.0, -180.0, 190.0, -190.0, 359.0)] == [
        0.0, 180.0, 180.0, -170.0, 170.0, -1.0]


def test_the_references_are_twice_transcribed_and_reproduce_the_books_example():
    assert references.EARTH_L == independent.SECOND_SERIES
    assert abs(references.earth_longitude(2448908.5) + 43.63484796) <= 1e-8
    assert [len(series) for series in references.EARTH_L] == [64, 34, 20, 7, 3, 1]


def test_the_holdout_seed_is_the_design_commit():
    assert references.HOLDOUT_SEED == "95cb54bed86f7fc84e37bf55d369314a9d197d3e"
    cases = references.holdout_cases()
    assert len(set(cases)) == 48 and all(1 <= years <= 120 for _birth, years in cases)
