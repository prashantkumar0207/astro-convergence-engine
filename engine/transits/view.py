"""
Natal-relative transit view (TRANSIT_V1, ADR-0008).

A TransitView is the certified transit-moment snapshot annotated
with separations from a natal snapshot's points. Methodology
isolation: both snapshots MUST carry provenance and MUST have been
computed under the SAME CalculationProfile; mixing ayanamsas in a
natal-vs-transit comparison is astrologically meaningless and is
refused loudly. The natal provenance must equal the transit profile's
complete provenance field by field (ayanamsa, frame, house system,
node policy, ephemeris mode, time basis), not only its name; every
differing field is named (ADR-0152 D6, DP-040 3-A).
"""

from dataclasses import asdict, dataclass

from engine.astronomy.astronomy_snapshot import astronomy_snapshot, profile_provenance
from engine.astronomy.profile import CalculationProfile
from engine.models.provenance import Provenance


class TransitProfileError(ValueError):
    """Raised when natal and transit profiles do not match."""


@dataclass(frozen=True, slots=True)
class TransitContact:
    """Separation of one transiting body from one natal point."""

    transiting: str
    natal: str
    separation: float  # degrees in [0, 180]


@dataclass(frozen=True, slots=True)
class TransitView:
    """Transit positions with natal separations at one instant."""

    julian_day: float
    transit_longitudes: dict
    natal_longitudes: dict
    contacts: tuple
    provenance: Provenance
    #: The natal snapshot's provenance, which the view validates against ``profile`` (M-05, ADR-0111).
    natal_provenance: Provenance


def _separation(a: float, b: float) -> float:
    return abs(((a - b + 180.0) % 360.0) - 180.0)


def transit_view(
    natal_snapshot,
    julian_day: float,
    latitude: float,
    longitude: float,
    profile: CalculationProfile,
) -> TransitView:
    """
    Compute the transit snapshot at ``julian_day`` under ``profile``
    and relate it to ``natal_snapshot``.
    """

    natal_provenance = natal_snapshot.provenance
    if not isinstance(natal_provenance, Provenance):
        raise TransitProfileError("natal snapshot carries no provenance")
    actual, expected = asdict(natal_provenance), asdict(profile_provenance(profile))
    differing = [name for name in expected if actual[name] != expected[name]]
    if differing:
        raise TransitProfileError(
            f"natal and transit profiles must match in full: natal '{natal_provenance.profile_name}' vs transit "
            f"'{profile.name}'; differing provenance fields: "
            + ", ".join(f"{name}={actual[name]!r} (expected {expected[name]!r})" for name in differing)
        )

    moment = astronomy_snapshot(
        julian_day=julian_day,
        latitude=latitude,
        longitude=longitude,
        profile=profile,
    )

    from engine.astronomy.planet_collection import CANONICAL_GRAHAS

    transit_longitudes = {
        name: moment.sidereal_planets[name].longitude for name in CANONICAL_GRAHAS
    }
    natal_longitudes = {
        name: natal_snapshot.sidereal_planets[name].longitude
        for name in CANONICAL_GRAHAS
    }
    natal_longitudes["Ascendant"] = natal_snapshot.houses.ascendant

    contacts = tuple(
        TransitContact(
            transiting=transiting,
            natal=natal,
            separation=_separation(transit_longitudes[transiting], natal_value),
        )
        for transiting in transit_longitudes
        for natal, natal_value in natal_longitudes.items()
    )

    return TransitView(
        julian_day=julian_day,
        transit_longitudes=transit_longitudes,
        natal_longitudes=natal_longitudes,
        contacts=contacts,
        provenance=moment.provenance,
        natal_provenance=natal_provenance,
    )
