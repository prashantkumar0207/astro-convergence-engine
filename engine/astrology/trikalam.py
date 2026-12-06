"""
Rahu Kalam, Yamaganda, Gulika (ADR-0060): the PYJHORA_TRIKALAM_V1 variant.

Scope: DP-011 s2/ADR-0060 established that the weekday-to-eighth-part
assignment table for these three "tri kaalam" periods genuinely varies by
tradition, so it is a named, profile-selectable variant, never a silent
default - exactly the discipline already applied to ayanamsa and node
policy. Exactly one variant exists as of ADR-0060: `PYJHORA_TRIKALAM_V1`,
transcribed verbatim from PyJHora 4.8.7's `jhora.panchanga.drik.trikalam()`
(ADR-0060 Decision item 1). A second variant is explicitly NOT authorized
here (ADR-0060 Consequences) and would be additive, not a rewrite of this
one, since every table below is already keyed by variant identity.

Frozen rule (identical in kind for all three elements, this variant):
each period spans exactly 1/8 of the daylight (sunrise to the following
sunset), starting at `sunrise + offset[element][weekday] * daylight`,
where `weekday` is 0 (Sunday) through 6 (Saturday). The offsets and
`PERIOD_FRACTION` are unchanged since ADR-0060.

Local-day contract (ADR-0152 D4, which supersedes the UT-midnight pairing
recorded here before; forensic finding F01). The previous code queried
both sunrise and sunset from the UT midnight of the instant. East of
Greenwich that sunset could belong to the previous local day, giving a
"daylight" that ended before it began (negative windows at Tokyo and
Sydney, H3/H7); west of Greenwich the pair could straddle two local days.
Now:

  - The caller names an explicit IANA `timezone` (keyword-only, no
    default). None is inferred, from longitude or otherwise; an unknown
    zone raises ValueError.
  - The local day is the civil date of the query instant in that zone,
    starting at local 00:00 resolved with fold=0 (the query instant is
    resolved to the nearest millisecond; the float JD's own resolution is
    about 40 microseconds).
  - Daylight is the first sunrise at or after that start, which must fall
    before the next local day starts, paired with the first sunset after
    that sunrise (`engine.astronomy.rise_set`, the certified primitives).
  - The weekday is PyJHora's `vedic_weekday`: the civil weekday of the
    local date, rolled back one day when the query instant precedes that
    day's sunrise. It is computed here from the local date, not from
    `engine.astrology.panchanga.vara`, whose weekday is anchored to UT
    (a disclosed limitation of that module).
  - The result is OK only if the daylight is strictly positive and the
    window lies within it (an end computed a few ULPs past sunset by
    floating-point rounding is capped at sunset); otherwise INDETERMINATE (polar day or night, an
    unavailable event, or an impossible pairing), never a reported window.

PyJHora expresses the window in local decimal hours; this module reports
Julian Day (UT). The transcribed rule is the proportional offset
arithmetic, which is representation-independent.

NOT computed here: any Muhurta-specific consumption of these periods
(search, ranking, or otherwise) - ADR-0060 does not authorize it.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from datetime import timezone as _utc_zone
from enum import Enum
from fractions import Fraction
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import swisseph as swe

from engine.astronomy.profile import CalculationProfile, DEFAULT_PROFILE
from engine.astronomy.rise_set import RiseSetStatus, sunrise, sunset

#: Julian Day (UT) of the Unix epoch, 1970-01-01T00:00:00Z.
_UNIX_EPOCH_JD = 2440587.5

#: Floating-point allowance, in ULPs of the sunset JD, for the window's computed end (ADR-0152 D4).
_ROUNDING_ULPS = 4


class TrikalamElement(str, Enum):
    """The three periods `trikalam()` in PyJHora governs together."""

    RAHU_KALAM = "rahu_kalam"
    YAMAGANDA = "yamaganda"
    GULIKA = "gulika"


#: Variant identity (ADR-0060). A future alternate source table is a NEW
#: identity, never a silent edit to this one (DP-009: "a variant is a
#: decision to record, never a silent choice").
PYJHORA_TRIKALAM_V1 = "PYJHORA_TRIKALAM_V1"

#: Each period spans this fraction of the sunrise-to-sunset span, every
#: weekday, this variant (PyJHora 4.8.7: `end_time = start_time + 0.125 *
#: day_dur`, unconditionally).
PERIOD_FRACTION = 0.125

#: offsets[variant][element][weekday], weekday 0=Sunday..6=Saturday.
#: Transcribed verbatim from PyJHora 4.8.7 `jhora/panchanga/drik.py`,
#: `trikalam()`'s `offsets` dict (ADR-0060 Decision item 1). Frozen: do
#: not edit these numbers to "fix" or "improve" them - a changed source
#: is a new variant identity.
_OFFSETS: dict[str, dict[TrikalamElement, tuple[float, float, float, float, float, float, float]]] = {
    PYJHORA_TRIKALAM_V1: {
        TrikalamElement.RAHU_KALAM: (0.875, 0.125, 0.75, 0.5, 0.625, 0.375, 0.25),
        TrikalamElement.GULIKA: (0.75, 0.625, 0.5, 0.375, 0.25, 0.125, 0.0),
        TrikalamElement.YAMAGANDA: (0.5, 0.375, 0.25, 0.125, 0.0, 0.75, 0.625),
    }
}


class TrikalamStatus(str, Enum):
    """Outcome of a `trikalam_period` query."""

    OK = "ok"
    #: No sunrise within the query instant's local day, no following
    #: sunset, a non-positive daylight, or a window outside its daylight
    #: (ADR-0152 D4) - the window is not defined here, exactly as rise/set
    #: reports NO_RISE/NO_SET rather than guessing.
    INDETERMINATE = "indeterminate"


@dataclass(frozen=True)
class TrikalamResult:
    """
    Outcome of a `trikalam_period` query.

    Attributes
    ----------
    status
        `OK` with the remaining fields populated, or `INDETERMINATE`.
    variant
        The variant identity that produced this result (system/profile
        provenance, carried explicitly per ADR-0060 Consequences).
    element
        The requested period, or `None` if `INDETERMINATE`.
    start_julian_day_ut, end_julian_day_ut
        The period's window, Julian Day (UT), or `None`.
    weekday_index
        The weekday (0=Sunday..6=Saturday) used to select the offset, or
        `None`: the local civil weekday, rolled back before sunrise.
    sunrise_julian_day_ut, sunset_julian_day_ut
        The paired daylight (ADR-0152 D4), or `None` if not established.
    local_date
        The query instant's civil date in `timezone`, "YYYY-MM-DD".
    timezone
        The IANA zone the caller named.
    """

    status: TrikalamStatus
    variant: str
    element: TrikalamElement | None
    start_julian_day_ut: float | None
    end_julian_day_ut: float | None
    weekday_index: int | None
    sunrise_julian_day_ut: float | None = None
    sunset_julian_day_ut: float | None = None
    local_date: str | None = None
    timezone: str | None = None


def _zone(name) -> ZoneInfo:
    if not isinstance(name, str) or not name:
        raise ValueError(f"trikalam needs an explicit IANA timezone name; got {name!r}")
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as error:
        raise ValueError(f"unknown IANA timezone: {name!r}") from error


def _instant(julian_day_ut: float) -> datetime:
    """The UTC instant of a JD (UT), from the float's exact binary value, floored to the microsecond.

    Flooring never moves an instant across a boundary that lies on a whole microsecond, and every local midnight
    does (zone offsets are whole seconds). So a JD strictly before a local midnight keeps the earlier civil date
    and a JD at or after it the new one (ADR-0152 D4; CEO HOLD H2, PR #81 comment 7452162163). Rounding to the
    nearest millisecond, as before, could date an instant up to 0.5 ms before midnight as the next day.
    """

    seconds = (Fraction(julian_day_ut) - Fraction(_UNIX_EPOCH_JD)) * 86_400
    whole = math.floor(seconds)
    microseconds = math.floor((seconds - whole) * 1_000_000)
    return datetime(1970, 1, 1, tzinfo=_utc_zone.utc) + timedelta(seconds=whole, microseconds=microseconds)


def _local_midnight_jd(day: date, zone: ZoneInfo) -> float:
    """JD (UT) of local 00:00 (fold=0) on `day`, through Swiss Ephemeris's own calendar conversion."""

    utc = datetime(day.year, day.month, day.day, tzinfo=zone, fold=0).astimezone(_utc_zone.utc)
    return swe.julday(utc.year, utc.month, utc.day,
                      utc.hour + utc.minute / 60 + (utc.second + utc.microsecond / 1e6) / 3600, swe.GREG_CAL)


def local_daylight(julian_day_ut: float, latitude: float, longitude: float, elevation_m: float,
                   profile: CalculationProfile, strict: bool, *, timezone: str):
    """(local date, sunrise JD, sunset JD) for the query instant's local day (ADR-0152 D4). Either JD is `None`
    when it is not established: no sunrise before the next local day starts, or no following sunset."""

    zone = _zone(timezone)
    local_day = _instant(julian_day_ut).astimezone(zone).date()
    start = _local_midnight_jd(local_day, zone)
    next_start = _local_midnight_jd(local_day + timedelta(days=1), zone)
    rise = sunrise(start, latitude, longitude, elevation_m, profile, strict)
    if rise.status != RiseSetStatus.OK or not (start <= rise.julian_day_ut < next_start):
        return local_day, None, None
    set_ = sunset(rise.julian_day_ut, latitude, longitude, elevation_m, profile, strict)
    if set_.status != RiseSetStatus.OK:
        return local_day, rise.julian_day_ut, None
    return local_day, rise.julian_day_ut, set_.julian_day_ut


def _vedic_weekday(local_day: date, julian_day_ut: float, rise: float) -> int:
    """PyJHora `vedic_weekday`: the local civil weekday (0 = Sunday), rolled back one day before sunrise."""

    weekday = local_day.isoweekday() % 7
    return (weekday - 1) % 7 if julian_day_ut < rise else weekday


def trikalam_period(
    element: TrikalamElement,
    julian_day_ut: float,
    latitude: float,
    longitude: float,
    elevation_m: float = 0.0,
    profile: CalculationProfile = DEFAULT_PROFILE,
    strict: bool = True,
    variant: str = PYJHORA_TRIKALAM_V1,
    *,
    timezone: str,
) -> TrikalamResult:
    """Compute `element`'s window for the query instant's local day in the explicit IANA `timezone`, under
    `variant`'s frozen offset table (ADR-0060; local-day contract ADR-0152 D4)."""

    if variant not in _OFFSETS:
        raise ValueError(f"unknown trikalam variant: {variant!r}")

    local_day, rise, set_ = local_daylight(julian_day_ut, latitude, longitude, elevation_m, profile, strict,
                                           timezone=timezone)
    context = {"local_date": local_day.isoformat(), "timezone": timezone}
    indeterminate = TrikalamResult(status=TrikalamStatus.INDETERMINATE, variant=variant, element=None,
                                   start_julian_day_ut=None, end_julian_day_ut=None, weekday_index=None,
                                   sunrise_julian_day_ut=rise, sunset_julian_day_ut=set_, **context)
    if rise is None or set_ is None:
        return indeterminate
    daylight = set_ - rise
    if not daylight > 0.0:
        return indeterminate

    weekday = _vedic_weekday(local_day, julian_day_ut, rise)
    offset = _OFFSETS[variant][element][weekday]
    start = rise + daylight * offset
    end = start + PERIOD_FRACTION * daylight
    # Every frozen offset satisfies offset + PERIOD_FRACTION <= 1, so the exact window ends at or before sunset;
    # the two floating-point roundings above can carry `end` a few ULPs past it (63 of 4380 sampled daylights).
    # That artefact is capped at sunset; any larger excess is a real defect and is refused.
    if not (rise <= start < end <= set_ + _ROUNDING_ULPS * math.ulp(set_)):
        return indeterminate
    end = min(end, set_)

    return TrikalamResult(
        status=TrikalamStatus.OK,
        variant=variant,
        element=element,
        start_julian_day_ut=start,
        end_julian_day_ut=end,
        weekday_index=weekday,
        sunrise_julian_day_ut=rise,
        sunset_julian_day_ut=set_,
        **context,
    )
