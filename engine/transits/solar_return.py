"""
Sidereal solar return (SOLAR_RETURN_V1, ADR-0148).

The instant, ``completed_years`` sidereal years after a birth, at which the Sun's apparent geocentric sidereal
longitude equals its natal value, under PARASHARI_LAHIRI. Certified crossing kernel only; no interpretation,
no civil date, no annual chart (explicit non-claims).

Every rule refuses; nothing is retried, widened, clipped or substituted. The parent is a ``NatalParent``, issued by
``natal_parent()``: the natal snapshot, the place it was computed from and their identity (ADR-0148 s10.2, s11). Its
snapshot is recomputed in full and must be identical, and its identity must match. The identity is integrity against
the identity already held; it authenticates neither the issuer nor where the birth happened. The birth-time
half-width is mandatory, the return is solved again at both natal endpoints, and the interval is widened outward,
never narrowed.

Why the endpoints enclose: the sidereal Sun is strictly increasing over the domain, so the return instant is a
strictly increasing function of the birth instant. Why the window holds the return, and only it: ADR-0148 s3.
The run-time bracket enforces both.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, fields, is_dataclass

import swisseph as swe

from engine.astronomy.astronomy_snapshot import astronomy_snapshot, profile_provenance
from engine.astronomy.profile import PARASHARI_LAHIRI
from engine.astronomy.sidereal_planets import sidereal_planet_position
from engine.models.astronomy_snapshot import AstronomySnapshot
from engine.models.provenance import Provenance
from engine.transits.crossing import RESIDUAL_BOUND_ARCSEC, TIME_TOLERANCE_DAYS, find_crossings

#: The only profile V1 admits (ADR-0148 O4).
PROFILE = PARASHARI_LAHIRI

#: Closed domain, Julian Day UT: 1900-01-01 0h to 2101-01-01 0h.
DOMAIN_START_JD = 2415020.5
DOMAIN_END_JD = 2488434.5

MIN_COMPLETED_YEARS = 1
MAX_COMPLETED_YEARS = 120

#: Mean sidereal year, days. It places the window only; the returned instant never depends on it.
SIDEREAL_YEAR_DAYS = 365.256363004

#: Half-width of the search window, days. Ten days is under one kernel grid step (10.227 days).
WINDOW_HALF_DAYS = 5.0

#: The wrapped difference at each window end must be this small and of the right sign, degrees.
BRACKET_LIMIT_DEG = 10.0

#: Largest birth-time half-width, seconds: half a day, a wholly unknown time of day.
MAX_HALF_WIDTH_SECONDS = 43200.0

#: H0 origin certainties, carried and never upgraded.
ORIGIN_CERTAINTIES = ("documented", "reported", "uncertain")


class SolarReturnError(ValueError):
    """A solar-return request V1 refuses."""


@dataclass(frozen=True, slots=True)
class NatalParent:
    """
    A natal snapshot bound to the place it was computed from. Issued by ``natal_parent()`` only.

    Attributes
    ----------
    snapshot
        The PARASHARI_LAHIRI natal snapshot.
    natal_latitude, natal_longitude
        The place the snapshot was computed from, degrees.
    identity
        SHA-256 of the typed content of the three.
    """

    snapshot: AstronomySnapshot
    natal_latitude: float
    natal_longitude: float
    identity: str


@dataclass(frozen=True, slots=True)
class SolarReturn:
    """
    One solar return.

    Attributes
    ----------
    parent_identity
        The identity of the natal parent: SHA-256 of its snapshot and place.
    provenance
        The parent's provenance; the return has the same one.
    natal_julian_day, natal_sun_longitude
        The parent's instant (UT) and sidereal Sun, degrees.
    completed_years, varsha_number
        ``n`` and ``n + 1``.
    julian_day
        The return, Julian Day UT. It rests on Swiss Ephemeris delta T, predicted for the future.
    residual_arcsec
        Distance of the Sun from its natal longitude at ``julian_day``.
    half_width_seconds, origin_certainty
        As supplied.
    natal_interval
        The birth instants the half-width allows, Julian Day UT.
    return_interval
        Outward enclosure of the returns of every birth instant in ``natal_interval``, Julian Day UT.
    """

    parent_identity: str
    provenance: Provenance
    natal_julian_day: float
    natal_sun_longitude: float
    completed_years: int
    varsha_number: int
    julian_day: float
    residual_arcsec: float
    half_width_seconds: float
    origin_certainty: str
    natal_interval: tuple[float, float]
    return_interval: tuple[float, float]


def _finite(name: str, value) -> float:
    if type(value) is int:
        value = float(value)
    if type(value) is not float or not math.isfinite(value):
        raise SolarReturnError(f"{name} must be a finite number")
    return value


def _in_domain(name: str, julian_day: float) -> float:
    if not DOMAIN_START_JD <= julian_day <= DOMAIN_END_JD:
        raise SolarReturnError(f"{name} {julian_day!r} is outside the certified domain")
    return julian_day


def _wrap(delta: float) -> float:
    return -((-delta + 180.0) % 360.0 - 180.0)


def _sun(julian_day: float):
    position = sidereal_planet_position(
        julian_day, swe.SUN, PROFILE.ayanamsa_mode, strict=PROFILE.strict_ephemeris)
    return position.longitude, position.speed_longitude


def _typed(value):
    """Canonical content in which every value carries its exact type: 1, True, 1.0 and "1" all differ."""

    kind = type(value)
    if kind is float:
        return ["float", value.hex()]
    if kind in (str, int, bool, type(None)):
        return [kind.__name__, value]
    if kind in (tuple, list):
        return [kind.__name__, [_typed(item) for item in value]]
    if kind is dict and all(type(key) is str for key in value):
        return ["dict", {key: _typed(item) for key, item in value.items()}]
    if is_dataclass(value) and not isinstance(value, type):
        return [f"{kind.__module__}.{kind.__qualname__}",
                {field.name: _typed(value.__getattribute__(field.name)) for field in fields(value)}]
    raise SolarReturnError(f"a {kind.__name__} is no part of a natal snapshot")


def _same(left, right) -> bool:
    """Equal in content and in the exact type of every value."""

    return json.dumps(_typed(left), sort_keys=True) == json.dumps(_typed(right), sort_keys=True)


def _identity(snapshot: AstronomySnapshot, natal_latitude: float, natal_longitude: float) -> str:
    """SHA-256 of the typed content of the snapshot and its place."""

    content = {"snapshot": _typed(snapshot), "natal_latitude": _typed(natal_latitude),
               "natal_longitude": _typed(natal_longitude)}
    return hashlib.sha256(json.dumps(content, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _require_instant(julian_day) -> None:
    if type(julian_day) is not float:
        raise SolarReturnError("the parent's Julian Day must be a finite float")
    _in_domain("the birth", _finite("the parent's Julian Day", julian_day))


def _require_place(natal_latitude, natal_longitude) -> None:
    for name, value in (("natal_latitude", natal_latitude), ("natal_longitude", natal_longitude)):
        if type(value) is not float:
            raise SolarReturnError(f"{name} must be a finite float")
        _finite(name, value)
    if not -90.0 <= natal_latitude <= 90.0 or not -180.0 <= natal_longitude <= 180.0:
        raise SolarReturnError("the natal place is out of range")


def natal_parent(julian_day: float, natal_latitude: float, natal_longitude: float) -> NatalParent:
    """
    Compute the natal snapshot of an instant and place, and issue the parent that binds the two.

    The snapshot is always computed here: no function binds a place to a snapshot that already exists. Integer
    coordinates become floats here, and nowhere else.
    """

    natal_latitude = _finite("natal_latitude", natal_latitude)
    natal_longitude = _finite("natal_longitude", natal_longitude)
    _require_instant(julian_day)
    _require_place(natal_latitude, natal_longitude)
    snapshot = astronomy_snapshot(julian_day, natal_latitude, natal_longitude, PROFILE)
    return NatalParent(snapshot, natal_latitude, natal_longitude, _identity(snapshot, natal_latitude, natal_longitude))


def _require_identity(parent: NatalParent, snapshot: AstronomySnapshot) -> None:
    if not _same(parent.identity, _identity(snapshot, parent.natal_latitude, parent.natal_longitude)):
        raise SolarReturnError("the parent's identity is not that of its snapshot and place")


def _verified_parent(parent: NatalParent) -> AstronomySnapshot:
    """The parent's snapshot, recomputed from its own instant and place and found identical."""

    if type(parent) is not NatalParent:
        raise SolarReturnError("the parent must be a NatalParent")
    if type(parent.snapshot) is not AstronomySnapshot:
        raise SolarReturnError("the parent's snapshot must be an AstronomySnapshot")
    _require_place(parent.natal_latitude, parent.natal_longitude)
    if not _same(parent.snapshot.provenance, profile_provenance(PROFILE)):
        raise SolarReturnError("the parent's provenance is not exactly PARASHARI_LAHIRI's")
    _require_instant(parent.snapshot.julian_day)
    recomputed = astronomy_snapshot(
        parent.snapshot.julian_day, parent.natal_latitude, parent.natal_longitude, PROFILE)
    if not _same(parent.snapshot, recomputed):
        raise SolarReturnError("the parent's snapshot is not that of its own instant and place")
    _require_identity(parent, recomputed)
    return recomputed


def _require_bracket(before: float, after: float, speed_start: float, speed_end: float) -> None:
    if not (-BRACKET_LIMIT_DEG < before < 0.0 < after < BRACKET_LIMIT_DEG and speed_start > 0.0 and speed_end > 0.0):
        raise SolarReturnError("the return is not strictly bracketed by its window")


def _require_event(events: tuple, target: float, start: float, end: float):
    if len(events) != 1:
        raise SolarReturnError(f"the window holds {len(events)} events, not one")
    event = events[0]
    if not _same((event.body, event.kind, event.direction, event.target_longitude), ("Sun", "return", 1, target)):
        raise SolarReturnError("the event is not a direct return of the natal Sun")
    if not _same(event.provenance, profile_provenance(PROFILE)):
        raise SolarReturnError("the event's provenance is not the parent's")
    if not event.residual_arcsec <= RESIDUAL_BOUND_ARCSEC:
        raise SolarReturnError("the event's residual exceeds the certified bound")
    if not start < event.julian_day < end:
        raise SolarReturnError("the event is not inside its window")
    return event


def _solve(birth_jd: float, target: float, completed_years: int):
    """The one certified event whose Sun equals ``target``, ``completed_years`` sidereal years after ``birth_jd``."""

    estimate = birth_jd + completed_years * SIDEREAL_YEAR_DAYS
    start, end = estimate - WINDOW_HALF_DAYS, estimate + WINDOW_HALF_DAYS
    (longitude_start, speed_start), (longitude_end, speed_end) = _sun(start), _sun(end)
    _require_bracket(_wrap(longitude_start - target), _wrap(longitude_end - target), speed_start, speed_end)
    event = _require_event(find_crossings("Sun", target, start, end, PROFILE, kind="return"), target, start, end)
    _in_domain("the return", event.julian_day)
    return event


def _natal_interval(birth_jd: float, half_width_seconds: float) -> tuple[float, float]:
    if half_width_seconds == 0.0:
        return birth_jd, birth_jd
    days = half_width_seconds / 86400.0
    return (math.nextafter(birth_jd - days, -math.inf), math.nextafter(birth_jd + days, math.inf))


def _require_enclosure(return_interval: tuple[float, float], julian_day: float) -> None:
    if not return_interval[0] < julian_day < return_interval[1]:
        raise SolarReturnError("the return interval does not enclose the return")


def solar_return(
    parent: NatalParent,
    completed_years: int,
    half_width_seconds: float,
    origin_certainty: str,
) -> SolarReturn:
    """
    The sidereal solar return of ``parent`` after ``completed_years``.

    The parent's place verifies the parent and enters nothing else: the event is geocentric.
    Raises SolarReturnError for every request V1 does not certify.
    """

    half_width_seconds = _finite("half_width_seconds", half_width_seconds)
    if type(completed_years) is not int or not MIN_COMPLETED_YEARS <= completed_years <= MAX_COMPLETED_YEARS:
        raise SolarReturnError("completed_years must be an integer from 1 to 120")
    if not 0.0 <= half_width_seconds <= MAX_HALF_WIDTH_SECONDS:
        raise SolarReturnError("half_width_seconds must be from 0 to 43200")
    if type(origin_certainty) is not str or origin_certainty not in ORIGIN_CERTAINTIES:
        raise SolarReturnError("origin_certainty is not an H0 value")

    snapshot = _verified_parent(parent)
    birth_jd = snapshot.julian_day
    natal_sun = snapshot.sidereal_planets["Sun"].longitude
    event = _solve(birth_jd, natal_sun, completed_years)

    natal_interval = _natal_interval(birth_jd, half_width_seconds)
    ends = []
    for endpoint in natal_interval:
        _in_domain("a natal endpoint", endpoint)
        ends.append(_solve(endpoint, _sun(endpoint)[0], completed_years).julian_day)
    return_interval = (ends[0] - TIME_TOLERANCE_DAYS, ends[1] + TIME_TOLERANCE_DAYS)
    _require_enclosure(return_interval, event.julian_day)
    for endpoint in return_interval:
        _in_domain("a return endpoint", endpoint)

    return SolarReturn(
        parent_identity=parent.identity,
        provenance=snapshot.provenance,
        natal_julian_day=birth_jd,
        natal_sun_longitude=natal_sun,
        completed_years=completed_years,
        varsha_number=completed_years + 1,
        julian_day=event.julian_day,
        residual_arcsec=event.residual_arcsec,
        half_width_seconds=half_width_seconds,
        origin_certainty=origin_certainty,
        natal_interval=natal_interval,
        return_interval=return_interval,
    )
