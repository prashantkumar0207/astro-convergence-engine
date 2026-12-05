"""
Time Service

Converts BirthData local civil time to UTC using the IANA timezone
database (zoneinfo + tzdata), which correctly handles DST and
historical UTC-offset changes.

Remediates audit finding F-11: this module was previously dead
code while the live pipeline accepted fixed offsets that silently
ignore DST and history. It is now the live path
(engine.calculations.calculations.calculate).

Ambiguous local times (DST fall-back, occurring twice) are
disambiguated by BirthData.fold per PEP 495. Nonexistent local
times (DST gap) are rejected by engine.core.validation before this
service runs.

Fractional-second carry (ADR-0152 D1, Tier-0 lock amendment): the
microsecond is round((second mod 1) * 1e6) as before. When that rounds
to 1_000_000 (a second of the form n.9999995 or above), the civil
instant of the whole second n is resolved first, with its fold, and one
second of elapsed time is then added in UTC; the result is expressed in
the same zone. This carries across minute, hour, date and DST edges
instead of raising. Every input whose microsecond rounds below
1_000_000 is converted exactly as before. No leap second is modelled.
"""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from engine.models.birth_data import BirthData


def local_datetime(data: BirthData) -> datetime:
    """
    Build a timezone-aware local datetime from BirthData.
    """

    if not isinstance(data, BirthData):
        raise TypeError("data must be a BirthData instance.")

    microsecond = int(round((data.second % 1) * 1_000_000))
    if microsecond < 1_000_000:
        return datetime(
            year=data.year,
            month=data.month,
            day=data.day,
            hour=data.hour,
            minute=data.minute,
            second=int(data.second),
            microsecond=microsecond,
            tzinfo=ZoneInfo(data.timezone),
            fold=data.fold,
        )

    # ADR-0152 D1: resolve the whole second's civil instant (with fold) first, then carry one elapsed second in UTC.
    zone = ZoneInfo(data.timezone)
    whole = datetime(
        year=data.year,
        month=data.month,
        day=data.day,
        hour=data.hour,
        minute=data.minute,
        second=int(data.second),
        tzinfo=zone,
        fold=data.fold,
    )
    return (whole.astimezone(timezone.utc) + timedelta(seconds=1)).astimezone(zone)


def utc_datetime(data: BirthData) -> datetime:
    """
    Convert BirthData local birth time to UTC.
    """

    return local_datetime(data).astimezone(timezone.utc)
