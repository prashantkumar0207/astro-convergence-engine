"""
Transit event model (TRANSIT_V1, ADR-0008; `declared_division` field,
H-02 fix Option 1, ADR-0065; `entered_division`, ADR-0152 D3).
"""

from dataclasses import dataclass

from engine.models.provenance import Provenance


@dataclass(frozen=True, slots=True)
class TransitEvent:
    """
    One longitude-crossing event.

    Attributes
    ----------
    body
        Canonical body name.
    target_longitude
        The sidereal longitude that was crossed, degrees.
    julian_day
        Event instant (UT Julian Day), refined by bisection to the
        certified tolerance (1e-6 day, Decision TR-A).
    direction
        +1 if the body crossed the target moving direct, -1 if
        retrograde, 0 for a tangent contact at a station (the body
        touched the target and reversed without crossing).
    residual_arcsec
        |certified longitude at julian_day - target| in arcseconds;
        certification requires <= 1e-4 arcsec for crossings.
    kind
        Event label: "crossing", "sign_ingress", "nakshatra_ingress",
        "return", "natal_conjunction", or "tangent".
    profile_name
        CalculationProfile that produced the positions.
    provenance
        The full provenance of that profile, as a snapshot under it carries (M-05, ADR-0111).
        ``profile_name`` is kept, and always equals ``provenance.profile_name``.
    declared_division
        H-02 fix (ADR-0065, DP-013 Option 1). For "sign_ingress" and
        "nakshatra_ingress" events, the sign (1-12) or nakshatra (1-27)
        the certified classifier assigns to the EXACT boundary
        `target_longitude`: the division that begins at the boundary,
        whatever the direction of motion (never subject to the
        root-finder's own residual). It is the entered division only for
        direct motion; use `entered_division` for the destination
        (ADR-0152 D3). `None` for every other `kind`.
    entered_division
        ADR-0152 D3. For "sign_ingress" and "nakshatra_ingress" crossings,
        the division the body occupies immediately after the event: the
        division beginning at the boundary for direction +1, the division
        ending at it for direction -1 (wrapping 1 <-> 12 or 27). `None`
        for a tangent (direction 0: the body touches the boundary and
        enters nothing) and for every other `kind`.
    """

    body: str
    target_longitude: float
    julian_day: float
    direction: int
    residual_arcsec: float
    kind: str
    profile_name: str
    provenance: Provenance
    declared_division: int | None = None
    entered_division: int | None = None
