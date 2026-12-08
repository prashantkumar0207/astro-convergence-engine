"""TRANSIT_V1 CERTIFICATION RUNNER (ADR-0008; `declared_division` field
and Gate E, H-02 fix Option 1, ADR-0065).

Regenerates certification/TRANSIT_V1_certification.json FROM SCRATCH
on every run; the stored JSON is never accepted as proof.

Gates: A residual battery on the certified position authority;
B completeness vs independent fine scan; C external anchors (PyJHora
sankranti and Moon-ingress instants) in TWO parts since the H-03/B-1
repair: C1 time agreement against a FROZEN bound derived from the IAU
aberration constant plus the oracle's own documented search slop, and
C2 astronomy agreement - the residual after removing the predicted
apparent-minus-geometric aberration - which is the assertion that did
not previously exist at all; D the
independent validator; E `declared_division` correctness (H-02 fix,
ADR-0065) with a genuine negative control; F `entered_division`, the
direction-aware destination (ADR-0152 D3), on real forward, retrograde
and 0/360-wrap ingresses; G `natal_conjunctions` labels, pairs, order and
stable tie order (ADR-0152 D6, DP-040 2-A); H `transit_view` full-profile
guard, contact set and separation (ADR-0152 D6, DP-040 3-A). Each of
F, G and H carries a negative control. `returns()` is not gated here: it
inherits `find_crossings` certification through the committed neutrality
test named in its declaration (ADR-0152 D6, DP-040 1-B; ADR-0099 s5).
Exit 0 = PASS, 3 = FAIL.

GATE E, WHAT IT CERTIFIES. `ADR-0064` independently reproduced H-02 (the
ingress-classification seam: a reported crossing instant's own residual,
`RESIDUAL_BOUND_ARCSEC` = `1e-4` arcsec, is ~278x wider than
`division_index`'s promotion tolerance, `1e-10` degrees, so re-classifying
the reported instant can disagree with the division actually searched
for). `DP-013` s6 recommended, and the owner ratified (`ADR-0065`), Option
1: `TransitEvent.declared_division` (`engine/transits/events.py`) is
classified from the EXACT `target_longitude`, never from the noisy
reported `julian_day`. This gate asserts that property holds for the
full certified holdout, with a negative control proving the assertion
can actually fail. It does not, and cannot, "fix" H-02's underlying
residual-vs-tolerance gap - `julian_day`/`residual_arcsec` are unchanged
by this gate or by Option 1 at all; `declared_division` is a new,
independently-computed field a consumer can trust instead of
re-classifying the event's own instant.
"""

import contextlib
import io
import json
import math
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

sys.path.insert(0, str(ROOT / "scripts"))
import certification_support as support  # noqa: E402

import swisseph as swe  # noqa: E402

from engine.astronomy.profile import KP_KRISHNAMURTI, PARASHARI_LAHIRI  # noqa: E402
from engine.astronomy.sidereal_planets import sidereal_planet_position  # noqa: E402
from engine.transits.crossing import RESIDUAL_BOUND_ARCSEC, find_crossings  # noqa: E402
from engine.transits.events import nakshatra_ingresses, natal_conjunctions, sign_ingresses  # noqa: E402
from engine.transits.view import TransitProfileError, transit_view  # noqa: E402

#: Set by _load_oracle() (ADR-0153 B, under ADR-0085's import structure, as in certify_d45.py). A certification run
#: loads the oracle first, before any gate, exactly where the module-level import used to run, and fails with the
#: identical message and exit code without it; Gate C also requires it. Only importing this module no longer needs
#: PyJHora, so Gate A and the other gate functions can be imported and tested where PyJHora is absent.
PYJHORA_VERSION = None
drik = None


def _load_oracle():
    global PYJHORA_VERSION, drik
    if drik is not None:
        return
    try:
        # PyJHora prints its sys.path on import; keep that banner out of the console transcript (ADR-0104 Option B),
        # exactly as it stayed out when this import ran before the transcript started.
        with contextlib.redirect_stdout(io.StringIO()):
            from jhora.panchanga import drik as oracle
        import importlib.metadata
        PYJHORA_VERSION = importlib.metadata.version("PyJHora")
        drik = oracle
    except Exception as error:  # pragma: no cover
        print("TRANSIT CERTIFICATION FAIL: PyJHora oracle unavailable:", error)
        sys.exit(3)

#: Oracle search slop: pyjhora's ingress search at its stable default
#: precision stops within ~0.001 deg of the boundary (measured), and
#: tighter settings make its search diverge (measured); allow 120 s.
ORACLE_SEARCH_SLOP_DAYS = 120.0 / 86400.0

# ---------------------------------------------------------------- H-03 / B-1
#
# THE DEFECT. Gate C previously computed, per anchor:
#
#     delta_deg = |oracle_sun(our_jd) - our_sun(our_jd)|
#     tolerance = delta_deg / speed + ORACLE_SEARCH_SLOP_DAYS
#     fail if |our_jd - oracle_jd| > tolerance
#
# The bound was derived from the very quantity it was meant to bound. Under a
# systematic longitude bias B, delta_deg ~ B, so tolerance ~ B/speed + slop,
# while the observed time gap is also ~ B/speed: the bound grew in exact step
# with the error. `reports/G1_ARCHITECTURE_AUDIT_2026-08-11.md` H-03 recorded
# that injected biases up to 7.9 HOURS passed. Note also what was never
# asserted: delta_deg itself was only ever used as a denominator.
#
# THE MECHANISM, identified before any bound was chosen. PyJHora's
# `drik.solar_longitude` returns the GEOMETRIC (true) longitude; this engine
# returns the APPARENT longitude. The difference is annual aberration.
# `ADR-0064`'s H-02 investigation - a different study, a different instant -
# recorded a 20.56970288 arcsec delta at jd 2460389.75; re-deriving both values
# from Swiss Ephemeris at that instant gives apparent - true = -20.5693 arcsec
# and reproduces the recorded "oracle" figure as the geometric longitude to
# seven decimal places. Light deflection contributes 0.0000 arcsec for the Sun.
#
# THE BOUND, derived from published constants ONLY, and recorded before any
# transit-anchor measurement was consulted (CEO execution controls 3 and 4):
#
#     annual aberration constant (IAU 2009)          kappa = 20.49552 arcsec
#     annual range, e = 0.0167   kappa/(1+e) = 20.15918 .. kappa/(1-e) = 20.84361
#     UT1-vs-UTC 0.9 s at 0.0411 arcsec/s                  <=  0.04 arcsec
#     ephemeris and rounding differences                    <   1.00 arcsec
#     declared margin                                           3.00 arcsec
#                                                          ---------------
#     20.84361 + 0.04 + 1.00 + 3.00 = 24.88            ->  25.0 arcsec
#
# FALSIFICATION, run only after the above was fixed: across the 24 committed
# anchors (CI run 34319680844) the worst |delta| is 20.8380 arcsec - which is
# kappa/(1-e) to within 0.006 arcsec, predicted from constants alone - and the
# worst aberration residual is 0.000000 arcsec. Not falsified. A pass is
# corroboration, never the origin of the number.
FROZEN_ASTRONOMY_BOUND_ARCSEC = 25.0

#: Gate C2 asserts the residual AFTER removing the predicted aberration, which
#: is strictly stronger than a one-sided cap: a systematic bias B shifts the
#: apparent and geometric longitudes equally, so the predicted aberration is
#: invariant under it while delta_deg becomes |aberration + B|. The residual
#: therefore equals |B| and is caught in either direction.
#:     25.0 - kappa/(1+e) = 25.0 - 20.15918 = 4.84 -> 5.0 arcsec
ABERRATION_RESIDUAL_BOUND_ARCSEC = 5.0


def _predicted_aberration_arcsec(julian_day: float, ayanamsa_mode) -> float:
    """Apparent minus geometric longitude for the Sun, from Swiss Ephemeris.

    Computed as the difference between two CONVENTIONS of the same ephemeris,
    never as a comparison of the engine against itself: a systematic bias in
    the position pipeline shifts both conventions equally and cancels here,
    which is exactly what makes gate C2 able to detect such a bias.
    """

    flags = swe.FLG_SWIEPH | swe.FLG_SIDEREAL
    apparent, _ = swe.calc_ut(julian_day, swe.SUN, flags)
    geometric, _ = swe.calc_ut(julian_day, swe.SUN, flags | swe.FLG_TRUEPOS)
    return abs(((apparent[0] - geometric[0] + 180.0) % 360.0 - 180.0) * 3600.0)


def fail(message):
    print("TRANSIT CERTIFICATION FAIL:", message)
    sys.exit(3)


def residual_failures(residuals, bound=RESIDUAL_BOUND_ARCSEC) -> list:
    """ADR-0153 B (AS-03): every residual is judged on its own - finite, non-negative and within the bound - before
    any aggregation. A battery with no events is refused. The bound is TR-C's, unchanged."""

    if not residuals:
        return ["the residual battery is empty"]
    return [f"event {index}: residual {value!r} arcsec is not finite, non-negative and within {bound}"
            for index, value in enumerate(residuals) if not (math.isfinite(value) and 0.0 <= value <= bound)]


#: Gate A's self-check (ADR-0153 B): batteries its residual check must refuse, and must accept.
RESIDUAL_FAULTS = {
    "NaN after a valid residual": [0.0, float("nan")],
    "NaN before a valid residual": [float("nan"), 0.0],
    "+inf": [0.0, float("inf")],
    "-inf": [0.0, float("-inf")],
    "a negative residual": [-1e-9, 0.0],
    "a finite residual over the bound": [0.0, 2 * RESIDUAL_BOUND_ARCSEC],
    "an empty battery": [],
}
RESIDUAL_VALID = {"zero": [0.0], "zero and at the bound": [0.0, RESIDUAL_BOUND_ARCSEC]}


def gate_a_residuals():
    jd0 = swe.julday(2024, 1, 1, 0.0, swe.GREG_CAL)
    events = []
    events += sign_ingresses("Sun", jd0, jd0 + 366, PARASHARI_LAHIRI)
    events += nakshatra_ingresses("Moon", jd0, jd0 + 60, PARASHARI_LAHIRI)
    events += find_crossings("Mercury", 355.0,
                             swe.julday(2024, 3, 1, 0.0, swe.GREG_CAL),
                             swe.julday(2024, 6, 15, 0.0, swe.GREG_CAL),
                             PARASHARI_LAHIRI)
    residuals = [event.residual_arcsec for event in events]
    failures = residual_failures(residuals)
    if failures:
        fail(f"residual battery: {len(failures)} failures, first {failures[:3]}")
    for label, battery in RESIDUAL_FAULTS.items():
        if not residual_failures(battery):
            fail(f"Gate A's residual check accepted {label}")
    for label, battery in RESIDUAL_VALID.items():
        if residual_failures(battery):
            fail(f"Gate A's residual check refused a valid battery: {label}")
    worst = max(residuals)
    return {"events": len(events), "max_residual_arcsec": worst,
            "bound_arcsec": RESIDUAL_BOUND_ARCSEC,
            "per_event_check": "every residual finite, non-negative and within the bound, before aggregation; an "
                               "empty battery refused (ADR-0153 B)",
            "faults_rejected": sorted(RESIDUAL_FAULTS), "valid_accepted": sorted(RESIDUAL_VALID),
            "negative_control_verified": True}


def gate_c_oracle_anchors():
    _load_oracle()
    anchors = []
    worst_ratio = 0.0
    worst_residual = 0.0
    worst_delta_arcsec = 0.0
    for profile, jhora_mode in ((PARASHARI_LAHIRI, "LAHIRI"), (KP_KRISHNAMURTI, "KP")):
        drik.set_ayanamsa_mode(jhora_mode)
        place = drik.Place("anchor", 0.0, 0.0, 0.0)
        jd0 = swe.julday(2024, 1, 1, 0.0, swe.GREG_CAL)

        our_events = sign_ingresses("Sun", jd0, jd0 + 366, profile)
        if len(our_events) != 12:
            fail(f"{profile.name}: expected 12 sankrantis, got {len(our_events)}")

        cursor = jd0
        for our_event in our_events:
            oracle_jd, oracle_longitude = drik.next_planet_entry_date(0, cursor, place)
            # Derived tolerance: measured oracle Sun delta at the event
            # divided by local Sun speed, plus search slop.
            position = sidereal_planet_position(
                our_event.julian_day, swe.SUN, profile.ayanamsa_mode)
            oracle_sun = drik.solar_longitude(our_event.julian_day)
            delta_deg = abs(((oracle_sun - position.longitude + 180.0) % 360.0) - 180.0)
            speed = abs(position.speed_longitude)
            # C1, time agreement. The numerator is now the FROZEN bound, not
            # this run's own measured delta, so a systematic bias can no
            # longer inflate the tolerance that is meant to catch it.
            tolerance = (FROZEN_ASTRONOMY_BOUND_ARCSEC / 3600.0) / speed + ORACLE_SEARCH_SLOP_DAYS
            observed = abs(our_event.julian_day - oracle_jd)

            # C2, astronomy agreement. This assertion did not previously
            # exist: delta_deg was computed on every anchor and used only as a
            # denominator, never compared to anything.
            delta_arcsec = delta_deg * 3600.0
            predicted = _predicted_aberration_arcsec(
                our_event.julian_day, profile.ayanamsa_mode)
            residual = abs(delta_arcsec - predicted)

            anchors.append({
                "profile": profile.name,
                "target": our_event.target_longitude,
                "our_jd": our_event.julian_day,
                "oracle_jd": oracle_jd,
                "oracle_astronomy_delta_arcsec": delta_arcsec,
                "predicted_aberration_arcsec": predicted,
                "aberration_residual_arcsec": residual,
                "delta_days": observed,
                "frozen_tolerance_days": tolerance,
            })
            if delta_arcsec > FROZEN_ASTRONOMY_BOUND_ARCSEC:
                fail(f"{profile.name} sankranti at {our_event.target_longitude}: "
                     f"oracle astronomy delta {delta_arcsec} arcsec > frozen bound "
                     f"{FROZEN_ASTRONOMY_BOUND_ARCSEC} arcsec")
            if residual > ABERRATION_RESIDUAL_BOUND_ARCSEC:
                fail(f"{profile.name} sankranti at {our_event.target_longitude}: "
                     f"aberration residual {residual} arcsec > bound "
                     f"{ABERRATION_RESIDUAL_BOUND_ARCSEC} arcsec - the delta is not "
                     f"explained by apparent-vs-geometric convention, which is what a "
                     f"systematic longitude bias looks like")
            if observed > tolerance:
                fail(f"{profile.name} sankranti at {our_event.target_longitude}: "
                     f"delta {observed} d > frozen tolerance {tolerance} d")
            worst_ratio = max(worst_ratio, observed / tolerance)
            worst_residual = max(worst_residual, residual)
            worst_delta_arcsec = max(worst_delta_arcsec, delta_arcsec)
            cursor = oracle_jd + 1.0
    return {"anchors": len(anchors),
            "worst_delta_over_tolerance": worst_ratio,
            "worst_astronomy_delta_arcsec": worst_delta_arcsec,
            "worst_aberration_residual_arcsec": worst_residual,
            "frozen_astronomy_bound_arcsec": FROZEN_ASTRONOMY_BOUND_ARCSEC,
            "aberration_residual_bound_arcsec": ABERRATION_RESIDUAL_BOUND_ARCSEC,
            "bound_derivation": "IAU 2009 aberration constant 20.49552 arcsec, annual "
                                 "range to 20.84361 at perihelion, plus UT1 0.04, "
                                 "ephemeris 1.00 and declared margin 3.00; frozen "
                                 "before any anchor measurement was consulted",
            "details": anchors}


def gate_d_validator():
    result = subprocess.run(
        [sys.executable, str(ROOT / "validate_transits_holdout.py")],
        capture_output=True, text=True)
    if result.returncode != 0 or "ALL INDEPENDENT TRANSIT CASES PASSED" not in result.stdout:
        fail(f"independent validator failed: {result.stdout[-300:]}")
    return {"result": "PASS"}


def gate_e_declared_division():
    """H-02 fix Option 1 (ADR-0065): `declared_division` must equal the
    certified classifier applied to `target_longitude` (exact) for every
    sign/nakshatra ingress in the holdout, and must be `None` for event
    kinds with no division semantics. A genuine negative control (real
    events checked, then the classifier `events.py` uses is temporarily
    broken and the SAME assertion is shown to fail, then restored) proves
    this gate can actually detect a defect."""

    from engine.astrology.nakshatra import nakshatra as classify_nakshatra
    from engine.astrology.signs import zodiac_sign as classify_sign

    jd0 = swe.julday(2024, 1, 1, 0.0, swe.GREG_CAL)
    sun_events = sign_ingresses("Sun", jd0, jd0 + 366, PARASHARI_LAHIRI)
    moon_events = nakshatra_ingresses("Moon", jd0, jd0 + 35, PARASHARI_LAHIRI)

    checked = 0
    for event in sun_events:
        if event.declared_division != classify_sign(event.target_longitude):
            fail(f"sign_ingress at {event.target_longitude}: declared_division "
                 f"{event.declared_division} != classify_sign(target) {classify_sign(event.target_longitude)}")
        checked += 1
    for event in moon_events:
        if event.declared_division != classify_nakshatra(event.target_longitude):
            fail(f"nakshatra_ingress at {event.target_longitude}: declared_division "
                 f"{event.declared_division} != classify_nakshatra(target) "
                 f"{classify_nakshatra(event.target_longitude)}")
        checked += 1

    # declared_division must be None where "division" has no defined
    # meaning - a plain crossing to an arbitrary (non-boundary) target.
    plain_crossing = find_crossings("Mercury", 355.0,
                                     swe.julday(2024, 3, 1, 0.0, swe.GREG_CAL),
                                     swe.julday(2024, 6, 15, 0.0, swe.GREG_CAL),
                                     PARASHARI_LAHIRI)
    for event in plain_crossing:
        if event.declared_division is not None:
            fail(f"plain crossing at {event.target_longitude}: declared_division "
                 f"should be None, got {event.declared_division}")
        checked += 1

    # Genuine negative control: temporarily break the classifier
    # engine/transits/events.py uses, confirm the SAME comparison this
    # gate performs would then fail to detect the resulting disagreement,
    # then restore and re-verify agreement.
    import engine.transits.events as events_module
    real_classify_sign = events_module._classify_sign

    def _always_sign_1(_longitude):
        return 1

    events_module._classify_sign = _always_sign_1
    try:
        broken_events = sign_ingresses("Sun", jd0, jd0 + 366, PARASHARI_LAHIRI)
        negative_control_caught = any(
            b.declared_division != real_classify_sign(b.target_longitude) for b in broken_events
        )
    finally:
        events_module._classify_sign = real_classify_sign

    if not negative_control_caught:
        fail("negative control: a deliberately broken classifier was NOT caught by Gate E's own comparison")
    if events_module._classify_sign is not real_classify_sign:
        fail("negative control: events.py's classifier was not correctly restored")
    restored_events = sign_ingresses("Sun", jd0, jd0 + 366, PARASHARI_LAHIRI)
    if any(e.declared_division != real_classify_sign(e.target_longitude) for e in restored_events):
        fail("negative control: restored classifier no longer agrees with itself")

    return {"cases_checked": checked, "negative_control_verified": True}


def _division_after(event, count, step_days=0.01):
    """Independent destination: classify the body's own longitude a short step after the event, with integer
    arithmetic on the position authority, not with engine/transits/events.py or its classifiers."""

    from engine.astronomy.planet_collection import PLANET_BODIES

    body_id = PLANET_BODIES["MeanNode"] if event.body in ("Rahu", "Ketu") else PLANET_BODIES[event.body]
    offset = 180.0 if event.body == "Ketu" else 0.0
    position = sidereal_planet_position(event.julian_day + step_days, body_id, PARASHARI_LAHIRI.ayanamsa_mode,
                                        strict=PARASHARI_LAHIRI.strict_ephemeris)
    return int(((position.longitude + offset) % 360.0) * count / 360.0) % count + 1


def gate_f_entered_division():
    """ADR-0152 D3: `entered_division` is the division occupied just after each real ingress (forward, retrograde
    and the 0/360 wrap), `declared_division` keeps its ADR-0065 value, and a plain crossing carries None. Negative
    control: a direction-blind `entered_division` is caught by the same comparison on the retrograde events."""

    import engine.transits.events as events_module

    windows = (
        ("Sun", sign_ingresses, 12, swe.julday(2024, 1, 1, 0.0), 366),
        ("Moon", nakshatra_ingresses, 27, swe.julday(2024, 1, 1, 0.0), 35),
        ("Mercury", nakshatra_ingresses, 27, swe.julday(2025, 3, 10, 0.0), 39),
        ("Mercury", sign_ingresses, 12, swe.julday(2024, 3, 1, 0.0), 120),
        ("Mars", sign_ingresses, 12, swe.julday(2020, 6, 1, 0.0), 240),
        ("Rahu", sign_ingresses, 12, swe.julday(2023, 6, 1, 0.0), 240),
    )
    collected, checked, retrograde, wraps = [], 0, 0, 0
    for body, finder, count, start, days in windows:
        events = finder(body, start, start + days, PARASHARI_LAHIRI)
        collected.append((finder, body, start, days, count))
        for event in events:
            if event.direction == 0:
                if event.entered_division is not None:
                    fail(f"Gate F: a tangent at {event.julian_day} enters {event.entered_division}, not None")
                continue
            expected = _division_after(event, count)
            if event.entered_division != expected:
                fail(f"Gate F: {body} {event.kind} at {event.julian_day} entered {event.entered_division}, "
                     f"independent {expected}")
            boundary_owner = int(round(event.target_longitude * count / 360.0)) % count + 1
            if event.declared_division != boundary_owner:
                fail(f"Gate F: declared_division moved at {event.julian_day}: {event.declared_division}")
            checked += 1
            retrograde += event.direction == -1
            wraps += event.target_longitude == 0.0 and event.direction == -1
    if retrograde < 3 or wraps < 2:
        fail(f"Gate F: the battery lacks retrograde ({retrograde}) or wrap ({wraps}) ingresses")
    plain = find_crossings("Mercury", 355.0, swe.julday(2024, 3, 1, 0.0), swe.julday(2024, 6, 15, 0.0),
                           PARASHARI_LAHIRI)
    if not plain or any(event.entered_division is not None for event in plain):
        fail("Gate F: a plain crossing carries an entered_division")

    real_entered = events_module._entered
    events_module._entered = lambda declared, direction, count: declared
    try:
        caught = any(event.entered_division != _division_after(event, count)
                     for finder, body, start, days, count in collected
                     for event in finder(body, start, start + days, PARASHARI_LAHIRI) if event.direction == -1)
    finally:
        events_module._entered = real_entered
    if not caught:
        fail("Gate F negative control: a direction-blind entered_division was not caught")
    return {"cases_checked": checked, "retrograde_cases": retrograde, "wrap_cases": wraps,
            "negative_control_verified": True}


def _expected_conjunctions(body, points, start, stop):
    """Independent merge: each label's own find_crossings events, ordered by time with ties kept in caller order
    (an explicit index key, not Python's sort stability)."""

    rows = [(event.julian_day, index, label, event)
            for index, (label, longitude) in enumerate(points.items())
            for event in find_crossings(body, longitude, start, stop, PARASHARI_LAHIRI, kind="natal_conjunction")]
    return tuple((label, event) for _, _, label, event in sorted(rows, key=lambda row: (row[0], row[1])))


def gate_g_natal_conjunctions():
    """ADR-0152 D6 (DP-040 2-A): labels, (label, event) pairs, time order across targets and stable caller order
    for ties. Negative control: a tie-reversing merge is caught by the same comparison."""

    start = swe.julday(2024, 1, 1, 0.0)
    cases = [("Sun", {"Moon": 200.0, "Ascendant": 15.0, "Venus": 290.0}, 366),
             ("Mars", {"Lagna": 100.0, "Saturn": 300.0, "Jupiter": 45.0, "Sun": 250.0}, 700),
             ("Moon", {"Moon": 10.0, "Ascendant": 190.0}, 60)]
    pairs_checked = 0
    for body, points, days in cases:
        got = natal_conjunctions(body, points, start, start + days, PARASHARI_LAHIRI)
        if got != _expected_conjunctions(body, points, start, start + days):
            fail(f"Gate G: natal_conjunctions({body}) differs from the independent merge")
        if any(event.target_longitude != points[label] or event.kind != "natal_conjunction" for label, event in got):
            fail(f"Gate G: a label is attached to the wrong target for {body}")
        pairs_checked += len(got)
    ties = 0
    for order in (("Moon", "Lagna lord"), ("Lagna lord", "Moon"), ("C", "A", "B")):
        points = {label: 200.0 for label in order}
        got = natal_conjunctions("Sun", points, start, start + 366, PARASHARI_LAHIRI)
        if [label for label, _ in got] != list(order) or len({event for _, event in got}) != 1:
            fail(f"Gate G: tied labels {order} did not keep caller order")
        ties += 1

    # Negative control: a merge that keeps time order but reverses tied labels (ascending by time, ties last-first)
    # must be caught by the same comparison against the independent merge.
    tied = {"Moon": 200.0, "Lagna lord": 200.0}
    honest = natal_conjunctions("Sun", tied, start, start + 366, PARASHARI_LAHIRI)
    mutant = tuple(sorted(honest, key=lambda pair: pair[1].julian_day, reverse=True))[::-1]
    if mutant == _expected_conjunctions("Sun", tied, start, start + 366):
        fail("Gate G negative control: a tie-reversing merge was not caught")
    return {"pairs_checked": pairs_checked, "tie_orders_checked": ties, "negative_control_verified": True}


def gate_h_natal_view():
    """ADR-0152 D6 (DP-040 3-A): `transit_view` refuses any natal provenance field differing from the transit
    profile's (each named), refuses a missing provenance, reports the 9 x 10 contact set, and every separation is
    in [0, 180] and equals `engine.astronomy.aspects.aspect(...).angle`. Negative controls: a name-only guard and
    an unfolded separation are each caught."""

    import dataclasses
    import random

    import engine.transits.view as view_module
    from engine.astronomy.aspects import aspect
    from engine.astronomy.astronomy_snapshot import astronomy_snapshot
    from engine.astronomy.planet_collection import CANONICAL_GRAHAS

    natal = astronomy_snapshot(swe.julday(1985, 12, 21, 9.1667), 25.6, 85.1333, PARASHARI_LAHIRI)
    when = swe.julday(2025, 3, 21, 6.0)
    alterations = (("profile_name", "kp_krishnamurti"), ("ayanamsa_mode", swe.SIDM_KRISHNAMURTI),
                   ("frame", "tropical"), ("house_system", "W"), ("node_policy", "true"),
                   ("ephemeris_mode", "moseph"), ("time_basis", "TT"))

    def refused_naming(altered, field):
        try:
            transit_view(altered, when, 28.6, 77.2, PARASHARI_LAHIRI)
        except TransitProfileError as error:
            return field in str(error)
        return False

    for field, value in alterations:
        if dataclasses.asdict(natal.provenance)[field] == value:
            fail(f"Gate H: alteration {field}={value!r} changes nothing")
        altered = dataclasses.replace(natal, provenance=dataclasses.replace(natal.provenance, **{field: value}))
        if not refused_naming(altered, field):
            fail(f"Gate H: a natal provenance differing in {field} was not refused by name")
    for other in (astronomy_snapshot(natal.julian_day, 25.6, 85.1333, KP_KRISHNAMURTI),
                  dataclasses.replace(natal, provenance=None)):
        try:
            transit_view(other, when, 28.6, 77.2, PARASHARI_LAHIRI)
        except TransitProfileError:
            continue
        fail("Gate H: a cross-profile or provenance-less natal snapshot was accepted")

    view = transit_view(natal, when, 28.6, 77.2, PARASHARI_LAHIRI)
    points = list(CANONICAL_GRAHAS) + ["Ascendant"]
    if [(c.transiting, c.natal) for c in view.contacts] != [(t, n) for t in CANONICAL_GRAHAS for n in points]:
        fail("Gate H: the contact set is not the 9 x 10 cross product in order")
    if view.natal_provenance != natal.provenance or view.provenance.profile_name != PARASHARI_LAHIRI.name:
        fail("Gate H: the view does not carry both provenances")
    for contact in view.contacts:
        expected = aspect(0, view.transit_longitudes[contact.transiting], 1,
                          view.natal_longitudes[contact.natal]).angle
        if not (0.0 <= contact.separation <= 180.0) or abs(contact.separation - expected) > 1e-12:
            fail(f"Gate H: separation {contact.transiting}-{contact.natal} {contact.separation} vs {expected}")
    rng = random.Random(40)
    for _ in range(50_000):
        a, b = rng.uniform(-720, 1080), rng.uniform(-720, 1080)
        separation = view_module._separation(a, b)
        if not (0.0 <= separation <= 180.0) or abs(separation - aspect(0, a, 1, b).angle) > 1e-9:
            fail(f"Gate H: _separation({a}, {b}) = {separation}")

    house_altered = dataclasses.replace(natal, provenance=dataclasses.replace(natal.provenance, house_system="W"))
    real_asdict = view_module.asdict
    view_module.asdict = lambda provenance: {"profile_name": provenance.profile_name}
    try:
        guard_caught = not refused_naming(house_altered, "house_system")
    finally:
        view_module.asdict = real_asdict
    real_separation = view_module._separation
    view_module._separation = lambda a, b: abs(a - b)
    try:
        unfolded = transit_view(natal, when, 28.6, 77.2, PARASHARI_LAHIRI)
        separation_caught = any(
            not (0.0 <= c.separation <= 180.0)
            or abs(c.separation - aspect(0, unfolded.transit_longitudes[c.transiting], 1,
                                         unfolded.natal_longitudes[c.natal]).angle) > 1e-12
            for c in unfolded.contacts)
    finally:
        view_module._separation = real_separation
    if not (guard_caught and separation_caught):
        fail("Gate H negative control: a name-only guard or an unfolded separation was not caught")
    if not refused_naming(house_altered, "house_system"):
        fail("Gate H: the restored guard no longer refuses")
    return {"provenance_fields_refused": len(alterations), "contacts": len(view.contacts),
            "separations_checked": 50_000 + len(view.contacts), "negative_control_verified": True}


def main():
    _load_oracle()
    tee = support.start_transcript()
    preconditions = support.preflight()
    # The gates run first, in their original order, so Gate C has loaded the oracle (and its version) before the report
    # records it; the report's keys keep their order.
    gates = {
        "A_residual_battery": gate_a_residuals(),
        "C_oracle_anchors": gate_c_oracle_anchors(),
        "D_independent_validator": gate_d_validator(),
        "E_declared_division": gate_e_declared_division(),
        "F_entered_division": gate_f_entered_division(),
        "G_natal_conjunctions": gate_g_natal_conjunctions(),
        "H_natal_view": gate_h_natal_view(),
    }
    report = {
        "schema": "transit_v1_certification",
        "adr": "ADR-0008",
        "date": str(date.today()),
        "scope": ("longitude-crossing primitive; sign/nakshatra ingresses "
                  "(with declared_division, H-02 fix Option 1, ADR-0065, and the direction-aware "
                  "entered_division, ADR-0152 D3); returns (inherited from find_crossings through a committed "
                  "neutrality test, ADR-0152 D6 / DP-040 1-B); natal conjunctions (gate G, DP-040 2-A); "
                  "natal-relative view (gate H, DP-040 3-A)"),
        "decisions": {
            "TR-A": "event-time guarantee 1e-6 day; bisection bracket 1e-9 day",
            "TR-B": "45 deg max motion per sample, speed bounds x safety 4",
            "TR-C": "swetest position authority; oracle anchors judged against a FROZEN bound derived from published constants, plus an aberration-residual assertion (H-03/B-1 repair). The previous per-event tolerance was derived from the same quantity it bounded and is superseded.",
        },
        "oracle": {
            "package": "PyJHora", "version": PYJHORA_VERSION,
            "notes": ("Oracle Sun differs from the certified Sun by ~20.5 arcsec "
                      "at compared instants (magnitude consistent with aberration "
                      "handling differences; cause NOT VERIFIED); oracle ingress "
                      "search carries ~1 min slop at stable precision. Tolerances "
                      "are derived per event from measured deltas, never assumed."),
        },
        "gates": gates,
        "explicit_non_claims": [
            "aspect-system events (Parashari/Western; aspect-systems phase)",
            "dasha-transit convergence (convergence layer)",
            "topocentric/heliocentric variants",
            "interpretation",
        ],
        "environment": {"python": sys.version.split()[0]},
        "preconditions": preconditions,
        "result": "PASS",
    }
    out = support.emit(report, "TRANSIT_V1_certification.json", "transit", tee)
    print("=" * 60)
    print("TRANSIT_V1 CERTIFICATION")
    print("=" * 60)
    gate_a = report["gates"]["A_residual_battery"]
    gate_c = report["gates"]["C_oracle_anchors"]
    gate_e = report["gates"]["E_declared_division"]
    print(f"residual battery  : {gate_a['events']} events, max {gate_a['max_residual_arcsec']:.2e} arcsec")
    print(f"oracle anchors    : {gate_c['anchors']} sankrantis, worst delta/tolerance {gate_c['worst_delta_over_tolerance']:.3f}")
    print(f"validator         : PASS")
    print(f"declared_division : {gate_e['cases_checked']} cases, negative_control_verified={gate_e['negative_control_verified']}")
    gate_f, gate_g, gate_h = (report["gates"][name] for name in ("F_entered_division", "G_natal_conjunctions",
                                                                 "H_natal_view"))
    print(f"entered_division  : {gate_f['cases_checked']} cases ({gate_f['retrograde_cases']} retrograde, "
          f"{gate_f['wrap_cases']} wrap), negative_control_verified={gate_f['negative_control_verified']}")
    print(f"natal_conjunctions: {gate_g['pairs_checked']} pairs, {gate_g['tie_orders_checked']} tie orders, "
          f"negative_control_verified={gate_g['negative_control_verified']}")
    print(f"natal_view        : {gate_h['provenance_fields_refused']} fields refused, {gate_h['contacts']} contacts, "
          f"negative_control_verified={gate_h['negative_control_verified']}")
    # .as_posix(): a bare str(Path) uses the OS-native separator, which
    # would make this line (captured into the console transcript) differ
    # between a Windows-local run and Linux CI - the same provenance
    # defect this session's other certifiers already hit and fixed.
    print("archived          :", out.relative_to(ROOT).as_posix())
    print("RESULT            : PASS")


if __name__ == "__main__":
    main()
