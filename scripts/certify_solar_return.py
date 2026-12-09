"""SOLAR_RETURN_V1 CERTIFICATION RUNNER (ADR-0148, design frozen at 95cb54b before this file existed).

Regenerates certification/SOLAR_RETURN_V1_certification.json FROM SCRATCH on every run; the stored JSON is never
accepted as proof. Gates A to J are the run-time part of SR1 to SR10. Every bound is ADR-0148 s5's, derived from the
references' own statements before any engine output was compared. Synthetic only. Exit 0 = PASS, 3 = FAIL.
"""

import dataclasses
import hashlib
import inspect
import json
import math
import shutil
import stat
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import certification_support as support  # noqa: E402

import swisseph as swe  # noqa: E402

import solar_return_references as references  # noqa: E402
import validate_solar_return_holdout as independent  # noqa: E402
from engine.astronomy.astronomy_snapshot import astronomy_snapshot, profile_provenance  # noqa: E402
from engine.astronomy.profile import KP_KRISHNAMURTI, PARASHARI_LAHIRI  # noqa: E402
from engine.astronomy.sidereal_planets import sidereal_planet_position  # noqa: E402
from engine.evidence.entity import OriginCertainty  # noqa: E402
from engine.transits import solar_return as production  # noqa: E402
from engine.transits.crossing import RESIDUAL_BOUND_ARCSEC, find_crossings  # noqa: E402
from engine.transits.solar_return import NatalParent, SolarReturnError, natal_parent, solar_return  # noqa: E402

# ADR-0148 s5, frozen.
E1A_BOUND_SECONDS = 61.0
E1B_BOUND_SECONDS = 31.0
E2_BOUND_SECONDS = 63.0
DELTA_T_ALLOWANCE_SECONDS = 2.0
FINDER_BOUND_DAYS = 1.5e-6
SWETEST_BOUND_ARCSEC = 0.5
# Third differences of four tabulated rows: 8 x half the print resolution, plus the Sun's and nutation's own motion.
SMOOTHNESS_ARCSEC = {"IAE_2027_SUN": 0.25, "IAE_2028_SUN": 4.1, "IAE_TRUE_AYANAMSA": 1.2}
EXAMPLE_25B = (2448908.5, -43.63484796, 1e-8)

PLACE = (28.6, 77.2)
DAY = 86400.0

#: Git blobs at main 87da426 (SR10), with the enumerated ADR-0152 and ADR-0153 re-pins (see ADR_0152_REPINS and
#: ADR_0153_REPINS): the kernel,
#: its models, and TRANSIT_V1's certifier and validator.
FROZEN_BLOBS = {
    "engine/transits/crossing.py": "96435aeacf3b475dc2732d64042662d46748aa9b",
    "engine/transits/events.py": "71d178295812b4ca65793dc92f04291696579bf3",
    "engine/transits/speeds.py": "8f32729aa92bf726dec37e2d427ba2e465055b3f",
    "engine/transits/view.py": "6d105d774d81426c3e8a88796e9e75268a1975f8",
    "engine/transits/__init__.py": "4d730b4e2a9cd3c4ad1018d98ca1134d3ef5889a",
    "engine/models/transit_event.py": "2d6edf3239e4e6b3dc525da30ab2accd1fabe48a",
    "engine/models/astronomy_snapshot.py": "52887a1032a4ca94f1b35fcd266beda6ff38a45c",
    "engine/models/provenance.py": "8b7fc0331e7c4e73359b8f2306b828c112eafbde",
    "engine/astronomy/astronomy_snapshot.py": "5c597ec15a26de334e292ecac667c7ee4fb257b4",
    "engine/astronomy/sidereal_planets.py": "a9c4af0de1c21076629bbd9c4c70be14da275257",
    "engine/astronomy/ephemeris.py": "4e2bf2c9f12fed0de9e48bbb537be6c87c6ebba4",
    "engine/astronomy/profile.py": "dccfeb0ea6555f69fd41696c7e36d6a77d702649",
    "engine/astronomy/ayanamsa.py": "7880f5ebd9bd605545d8984eb89ea3430ce5c22b",
    "engine/astronomy/planet_collection.py": "1fd911171fb6b28130267f7aca599578dba99be5",
    "engine/astronomy/house_positions.py": "ffaf70974f5ab7d18914b0d1dd99d44d885c20f8",
    "scripts/certify_transits.py": "db70b65fb7b5ae170a2ed915b032392cec5bf18d",
    "validate_transits_holdout.py": "a734986a40f37d813fd2d5bd0e3e23b84c7d3730",
}

#: ADR-0152 D7 / X-3: the enumerated re-pins, made after regression; the historic SR10 lineage (main 87da426) is kept here.
#: (historic pin, current pin); only these files changed, every other pin above is unchanged.
ADR_0152_REPINS = {
    "engine/transits/crossing.py": ("4c041c9b1cbe74de3421b4e4c9595928c92119b3", "b166b7ac63d55d4477e33289fa142c55fa6b0728"),
    "engine/transits/events.py": ("622ab4a3d16af23554c5824c1fba5f413b70a90f", "71d178295812b4ca65793dc92f04291696579bf3"),
    "engine/transits/view.py": ("9929ab3a7aada9f5476dcb6ef07f65282b38ab1e", "6d105d774d81426c3e8a88796e9e75268a1975f8"),
    "engine/models/transit_event.py": ("d811ce23c501e0abb5d534312413a1bf912339f4", "2d6edf3239e4e6b3dc525da30ab2accd1fabe48a"),
    "scripts/certify_transits.py": ("b7f3e2dbae68311a5e807043a26ec9c8bf29d75c", "e26372e3220ca86d7c8417f4c9a1e476681c7595"),
}

#: Pins superseded within ADR-0152, kept for lineage: crossing.py's first ADR-0152 re-pin (0ccefda) was replaced
#: by the CEO HOLD H1 correction (PR #81 comment 7452162163: a touching station exactly on the window start).
ADR_0152_SUPERSEDED = {
    "engine/transits/crossing.py": ("bccb817cab8e2c3c73c8e805cc7ffe9db56c4b51",),
}

#: ADR-0153 s5 (AS-02 to AS-05): the enumerated re-pins, made after regression; the ADR-0152 pins they replace are the
#: prior pins here.
#: (prior pin, current pin); only these files changed, every other pin above is unchanged.
ADR_0153_REPINS = {
    "engine/transits/crossing.py": ("b166b7ac63d55d4477e33289fa142c55fa6b0728", "96435aeacf3b475dc2732d64042662d46748aa9b"),
    "scripts/certify_transits.py": ("e26372e3220ca86d7c8417f4c9a1e476681c7595", "db70b65fb7b5ae170a2ed915b032392cec5bf18d"),
}


def fail(message):
    print("SOLAR_RETURN_V1 CERTIFICATION FAIL:", message)
    sys.exit(3)


def parent_at(julian_day, place=PLACE):
    return natal_parent(julian_day, *place)


def run(birth, years, half=0.0, certainty="reported"):
    return solar_return(parent_at(birth), years, half, certainty)


def resealed(parent):
    """The same content with an identity computed for it: coherent, whatever the content is."""

    return dataclasses.replace(parent, identity=production._identity(
        parent.snapshot, parent.natal_latitude, parent.natal_longitude))


def with_snapshot(parent, **changes):
    return dataclasses.replace(parent, snapshot=dataclasses.replace(parent.snapshot, **changes))


#: Known-answer places (CEO H1): the latitude one step up gives the identical snapshot at the first two, and either
#: coordinate does at the third.
KNOWN_PLACES = ((10.0, 77.2), (20.0, 77.2), (0.0, 0.0))
RANDOM_PLACES = 300


def random_places():
    for index in range(RANDOM_PLACES):
        digest = hashlib.sha256(f"{references.HOLDOUT_SEED}:place:{index}".encode()).digest()
        yield (-60.0 + 120.0 * int.from_bytes(digest[:8], "big") / 2 ** 64,
               -180.0 + 360.0 * int.from_bytes(digest[8:16], "big") / 2 ** 64)


def one_step_changes(latitude, longitude):
    for value in (math.nextafter(latitude, math.inf), math.nextafter(latitude, -math.inf)):
        yield (value, longitude)
    for value in (math.nextafter(longitude, math.inf), math.nextafter(longitude, -math.inf)):
        yield (latitude, value)
    if latitude == 0.0:
        yield (-latitude, longitude)
    if longitude == 0.0:
        yield (latitude, -longitude)


def holdout():
    return [(birth, years, half, run(birth, years, half)) for birth, years, half in independent.cases()]


def table_delta_t(*instants):
    """Delta T of each instant, seconds: the IAE table when it covers all of them, else Swiss Ephemeris (shared)."""

    values = [references.delta_t(jd) for jd in instants]
    if all(value is not None for value in values):
        return values, "IAE table"
    return [swe.deltat(jd) * DAY for jd in instants], "Swiss Ephemeris (shared with the engine)"


def e2_gap_seconds(birth, years, return_ut):
    (natal, returned), source = table_delta_t(birth, return_ut)
    expected = references.e2_return(birth + natal / DAY, years) - returned / DAY
    return (return_ut - expected) * DAY, source


def expect_refused(label, message, call, log):
    try:
        call()
    except SolarReturnError as error:
        if message not in str(error):
            fail(f"{label}: refused with another message: {error}")
        log.append(label)
        return
    fail(f"not refused: {label}")


class swap:  # noqa: N801 - a context manager, used like a function
    """Temporarily replace a name in the module under certification."""

    def __init__(self, name, value):
        self.name, self.value = name, value

    def __enter__(self):
        self.real = getattr(production, self.name)
        setattr(production, self.name, self.value)

    def __exit__(self, *_):
        setattr(production, self.name, self.real)


def leaf_variants(value, path="parent"):
    """(path, copy with that one leaf changed) for every leaf of a snapshot."""

    if dataclasses.is_dataclass(value):
        for field in dataclasses.fields(value):
            for where, changed in leaf_variants(getattr(value, field.name), f"{path}.{field.name}"):
                yield where, dataclasses.replace(value, **{field.name: changed})
    elif isinstance(value, dict):
        for key, item in value.items():
            for where, changed in leaf_variants(item, f"{path}[{key}]"):
                yield where, {**value, key: changed}
        yield f"{path} without one entry", dict(list(value.items())[1:])
    elif isinstance(value, tuple):
        for index, item in enumerate(value):
            for where, changed in leaf_variants(item, f"{path}[{index}]"):
                yield where, value[:index] + (changed,) + value[index + 1:]
    elif type(value) is float:
        yield path, math.nextafter(value, math.inf)
    elif type(value) is int:
        yield path, value + 1
    elif isinstance(value, str):
        yield path, value + "x"
    else:
        fail(f"no variant for a {type(value).__name__} leaf at {path}")


def typed_aliases(value, path="parent"):
    """(path, copy with one value replaced by one of another type that plain equality or JSON could take for it)."""

    if dataclasses.is_dataclass(value):
        yield f"{path} as a dictionary", {field.name: value.__getattribute__(field.name) for field in dataclasses.fields(value)}
        for field in dataclasses.fields(value):
            for where, changed in typed_aliases(value.__getattribute__(field.name), f"{path}.{field.name}"):
                yield where, dataclasses.replace(value, **{field.name: changed})
    elif isinstance(value, dict):
        yield f"{path} as pairs", tuple(value.items())
        for key, item in value.items():
            for where, changed in typed_aliases(item, f"{path}[{key}]"):
                yield where, {**value, key: changed}
    elif isinstance(value, tuple):
        yield f"{path} as a list", list(value)
        for index, item in enumerate(value):
            for where, changed in typed_aliases(item, f"{path}[{index}]"):
                yield where, value[:index] + (changed,) + value[index + 1:]
    elif type(value) is float:
        yield f"{path} as hexadecimal text", value.hex()
        yield f"{path} as a float subclass", FloatAlias(value)
        if value.is_integer():
            yield f"{path} as an integer", int(value)
            yield f"{path} with the sign of zero changed" if value == 0.0 else f"{path} as text", \
                -value if value == 0.0 else str(value)
    elif type(value) is int:
        yield f"{path} as a float", float(value)
        if value in (0, 1):
            yield f"{path} as a boolean", bool(value)
    elif isinstance(value, str):
        yield f"{path} as a text subclass", TextAlias(value)


class FloatAlias(float):
    """Equal to its float, and not a float by type."""


class TextAlias(str):
    """Equal to its text, and not text by type."""


def place_binding(birth, base_years, identities):
    """A changed place is refused while the identity is kept, whether or not it gives the identical snapshot (s10.2)."""

    known, colliding, changed_places, premises = 0, 0, 0, 0
    for place in KNOWN_PLACES + tuple(random_places()):
        parent = parent_at(birth, place)
        item = solar_return(parent, base_years, 0.0, "reported")
        if place in KNOWN_PLACES and item.parent_identity != parent.identity:
            fail("gate A: the result does not carry its parent's identity")
        for other in one_step_changes(*place):
            changed = dataclasses.replace(parent, natal_latitude=other[0], natal_longitude=other[1])
            collides = production._same(parent.snapshot, astronomy_snapshot(birth, *other, PARASHARI_LAHIRI))
            expect_refused(f"{place} at {other}", "parent's identity" if collides else "not that of its own instant",
                           lambda: solar_return(changed, base_years, 0.0, "reported"), [])
            changed_places += 1
            colliding += collides
            known += collides and place in KNOWN_PLACES
            if not collides:
                continue
            # A coherent issuance for the neighbouring place is a distinct parent: accepted, with another identity.
            issued = parent_at(birth, other)
            if issued.identity == parent.identity or issued != resealed(changed):
                fail("gate A: a distinct issuance shares an identity, or a coherent replacement differs from it")
            found = solar_return(issued, base_years, 0.0, "reported")
            if dataclasses.replace(found, parent_identity=item.parent_identity) != item or found == item:
                fail("gate A: a distinct issuance changes more than the identity, or not the identity")
            if place in KNOWN_PLACES:
                identities.add(issued.identity)
    for place, other in (((10.0, 77.2), (math.nextafter(10.0, math.inf), 77.2)),
                         ((20.0, 77.2), (math.nextafter(20.0, math.inf), 77.2)),
                         ((0.0, 0.0), (-0.0, 0.0)), ((0.0, 0.0), (0.0, -0.0))):
        if not production._same(parent_at(birth, place).snapshot, parent_at(birth, other).snapshot):
            fail(f"gate A: the known collision of {place} and {other} is no collision; the premise changed")
        premises += 1
    if colliding <= known or colliding < 100:
        fail(f"gate A: only {colliding} colliding one-step changes; the identity check is not exercised")
    return changed_places, premises


def gate_a_convention_and_parent():
    birth = swe.julday(1990, 5, 17, 6.25)
    parent = parent_at(birth)
    base = run(birth, 30, 600.0)
    if base.provenance != profile_provenance(PARASHARI_LAHIRI) or base.provenance != parent.snapshot.provenance:
        fail("gate A: the result's provenance is not the parent's")
    if not production._same(parent.snapshot, astronomy_snapshot(birth, *PLACE, PARASHARI_LAHIRI)):
        fail("gate A: the issuer did not compute the snapshot of the instant and place")
    identity = parent.identity
    if base.parent_identity != identity or resealed(parent) != parent:
        fail("gate A: the result does not carry the parent's identity")

    def call(value):
        return solar_return(value, 30, 600.0, "reported")

    refused, coherent, identities = [], [], {identity}
    for where, changed in leaf_variants(parent):
        expect = ("provenance" if where.startswith("parent.snapshot.provenance") else
                  "parent's identity" if where == "parent.identity" else "not that of its own instant")
        expect_refused(where, expect, lambda: call(changed), refused)
        if where == "parent.identity":
            continue
        identities.add(resealed(changed).identity)
        if not where.startswith("parent.natal_"):  # a changed place resealed is a distinct parent: place_binding()
            expect_refused(where, expect, lambda: call(resealed(changed)), coherent)
    if len(identities) != len(refused):
        fail("gate A: two different parents share an identity")
    aliases = []
    for where, changed in typed_aliases(parent):
        expect_refused(where, "", lambda: call(changed), aliases)
        if type(changed) is not NatalParent or where == "parent.identity as a text subclass":
            continue
        try:
            sealed = resealed(changed)
        except SolarReturnError:
            continue
        expect_refused(where, "", lambda: call(sealed), coherent)
        if sealed.identity in identities:
            fail(f"gate A: {where} shares an identity")
        identities.add(sealed.identity)
    if "parent.snapshot.provenance.ayanamsa_mode as a boolean" not in aliases:
        fail("gate A: the boolean ayanamsa mode was not among the aliases")
    whole = parent_at(birth, (28, 77))
    if whole != parent_at(birth, (28.0, 77.0)) or type(whole.natal_latitude) is not float:
        fail("gate A: an integer place is not normalized at issuance")
    for label, changes in (("an integer latitude in a parent", {"natal_latitude": 28}),
                           ("an integer longitude in a parent", {"natal_longitude": 77})):
        expect_refused(label, "finite float", lambda: call(dataclasses.replace(whole, **changes)), aliases)
        expect_refused(label, "finite float", lambda: call(resealed(dataclasses.replace(whole, **changes))), coherent)
    day = dataclasses.replace(parent, snapshot=astronomy_snapshot(int(birth), *PLACE, PARASHARI_LAHIRI))
    expect_refused("an integer birth", "finite float", lambda: call(resealed(day)), aliases)

    class Derived(NatalParent):
        """A NatalParent by inheritance, not by type."""

    for label, message, value in (
            ("a bare snapshot", "must be a NatalParent", parent.snapshot),
            ("a subclass of NatalParent", "must be a NatalParent",
             Derived(parent.snapshot, parent.natal_latitude, parent.natal_longitude, parent.identity)),
            ("a tuple of the fields", "must be a NatalParent", (parent.snapshot, *PLACE, parent.identity)),
            ("a parent of a parent", "must be an AstronomySnapshot", dataclasses.replace(parent, snapshot=parent)),
            ("no identity", "parent's identity", dataclasses.replace(parent, identity=None)),
            ("an empty identity", "parent's identity", dataclasses.replace(parent, identity="")),
            ("an upper-case identity", "parent's identity", dataclasses.replace(parent, identity=identity.upper())),
            ("another instant's identity", "parent's identity",
             dataclasses.replace(parent, identity=parent_at(birth + 1.0).identity)),
            ("another place's identity", "parent's identity",
             dataclasses.replace(parent, identity=parent_at(birth, (28.0, 77.0)).identity))):
        expect_refused(label, message, lambda: call(value), refused)
    # No public path binds a place to a snapshot that already exists.
    public = {name: tuple(inspect.signature(value).parameters) for name, value in vars(production).items()
              if inspect.isfunction(value) and value.__module__ == production.__name__ and not name.startswith("_")}
    if public != {"natal_parent": ("julian_day", "natal_latitude", "natal_longitude"),
                  "solar_return": ("parent", "completed_years", "half_width_seconds", "origin_certainty")}:
        fail(f"gate A: the public functions are not the ratified ones: {public}")
    expect_refused("issuing from a snapshot", "finite float", lambda: natal_parent(parent.snapshot, *PLACE), refused)
    changed_places, known_collisions = place_binding(birth, 30, identities)
    if call(parent) != base or run(birth, 30, 600.0) != base:
        fail("gate A: the unchanged parent is not accepted with the same result")
    for other in (run(birth, 31, 600.0), run(birth, 30, 0.0), run(birth, 30, 600.0, "documented")):
        if other.parent_identity != identity:
            fail("gate A: the parent's identity depends on something that is not the parent")
    kp = dataclasses.replace(parent, snapshot=astronomy_snapshot(birth, *PLACE, KP_KRISHNAMURTI))
    expect_refused("a KP parent", "provenance", lambda: call(resealed(kp)), [])
    if sorted(production.ORIGIN_CERTAINTIES) != sorted(member.value for member in OriginCertainty):
        fail("gate A: the origin certainties are not H0's")
    return {"parent_changes_refused": len(refused), "typed_aliases_refused": len(aliases),
            "resealed_changes_refused": len(coherent), "one_step_places_refused": changed_places,
            "identity_decides_at_least": 100, "known_place_collisions": known_collisions, "distinct_issuance_accepted": True,
            "distinct_identities": len(identities), "kp_parent_refused": True,
            "profile": base.provenance.profile_name}


def gate_b_event():
    results = holdout()
    worst = max(item.residual_arcsec for _birth, _years, _half, item in results)
    if len(results) != 48 or worst > RESIDUAL_BOUND_ARCSEC:
        fail(f"gate B: {len(results)} returns, worst residual {worst}")
    for birth, years, _half, item in results:
        position = sidereal_planet_position(item.julian_day, swe.SUN, PARASHARI_LAHIRI.ayanamsa_mode)
        off = abs(independent.wrap(position.longitude - item.natal_sun_longitude)) * 3600.0
        if position.speed_longitude <= 0 or off > RESIDUAL_BOUND_ARCSEC:
            fail(f"gate B: {birth} {years}: the Sun is not on its natal longitude, moving direct")
        if (item.completed_years, item.varsha_number) != (years, years + 1):
            fail("gate B: the year is not the one asked for")
    with tempfile.TemporaryDirectory(prefix="swetest_") as folder:
        binary = Path(folder) / "swetest"
        shutil.copy2(ROOT / "swetest", binary)
        binary.chmod(binary.stat().st_mode | stat.S_IXUSR)
        largest = 0.0
        for _birth, _years, _half, item in results:
            for jd in (item.natal_julian_day, item.julian_day):
                out = subprocess.run([str(binary), f"-edir{ROOT}", f"-bj{jd:.9f}", "-ut", "-p0", "-eswe", "-sid1", "-fl",
                                      "-head"], capture_output=True, text=True, check=True).stdout
                largest = max(largest, abs(independent.wrap(float(out.strip()) - item.natal_sun_longitude)) * 3600.0)
    if largest > SWETEST_BOUND_ARCSEC:
        fail(f"gate B: swetest differs by {largest} arcsec")
    return {"returns": len(results), "residual_bound_arcsec": RESIDUAL_BOUND_ARCSEC, "residuals_within_bound": True,
            "swetest_positions": 2 * len(results), "swetest_bound_arcsec": SWETEST_BOUND_ARCSEC,
            "swetest_worst_arcsec": round(largest, 3)}


def gate_c_iae():
    smooth = references.smoothness()
    for name, limit in SMOOTHNESS_ARCSEC.items():
        if smooth[name] > limit:
            fail(f"gate C: the transcribed {name} rows are not smooth ({smooth[name]} arcsec)")
    ingresses = []
    for row in references.IAE_INGRESSES:
        expected = references.ingress_jd_utc(row)
        event = production._solve(expected - production.SIDEREAL_YEAR_DAYS, 30.0 * (row[0] - 1), 1)
        ingresses.append((event.julian_day - expected) * DAY)
    blind = ingresses[references.EXPOSED_INGRESSES:]
    if len(blind) != 13 or max(map(abs, blind)) > E1A_BOUND_SECONDS:
        fail(f"gate C, E1-A: {[round(gap, 1) for gap in blind]} s")
    gaps = []
    for birth_tt in references.e1b_births():
        item = run(birth_tt - swe.deltat(birth_tt), 1)
        gaps.append((item.julian_day + swe.deltat(item.julian_day) - references.e1b_return(birth_tt)) * DAY)
    if len(gaps) != 6 or max(map(abs, gaps)) > E1B_BOUND_SECONDS:
        fail(f"gate C, E1-B: {[round(gap, 1) for gap in gaps]} s")
    return {"E1A_bound_seconds": E1A_BOUND_SECONDS, "E1A_blind": len(blind),
            "E1A_worst_seconds": round(max(map(abs, blind)), 2),
            "E1A_development_seconds": [round(gap, 2) for gap in ingresses[:references.EXPOSED_INGRESSES]],
            "E1B_bound_seconds": E1B_BOUND_SECONDS, "E1B_birth_to_return": len(gaps),
            "E1B_worst_seconds": round(max(map(abs, gaps)), 2),
            "witness_sha256": references.IAE_SHA256,
            "independence": "separate publication and computation; DE405/LE405, the same JPL ephemeris family as ACE's"}


def gate_d_meeus():
    jde, expected, allowance = EXAMPLE_25B
    if abs(references.earth_longitude(jde) - expected) > allowance:
        fail("gate D: example 25.b is not reproduced")
    if references.EARTH_L != independent.SECOND_SERIES:
        fail("gate D: the two Meeus transcriptions differ")
    sources, worst = {}, 0.0
    for birth, years, _half, item in holdout():
        gap, source = e2_gap_seconds(birth, years, item.julian_day)
        sources[source] = sources.get(source, 0) + 1
        worst = max(worst, abs(gap))
        if abs(gap) > E2_BOUND_SECONDS:
            fail(f"gate D: birth {birth}, {years} years: {gap} s > {E2_BOUND_SECONDS} s")
    delta_t = {year: abs(swe.deltat(2451544.5 + (year - 2000) * 365.25) * DAY - value)
               for year, value in enumerate(references.DELTA_T, start=1900)}
    over = {year: gap for year, gap in delta_t.items() if gap > DELTA_T_ALLOWANCE_SECONDS}
    if over:
        fail(f"gate D: delta T differs from the IAE table by more than {DELTA_T_ALLOWANCE_SECONDS} s: {over}")
    return {"bound_seconds": E2_BOUND_SECONDS, "returns": sum(sources.values()), "worst_seconds": round(worst, 2),
            "delta_t_sources": sources, "terms_twice_transcribed": sum(len(series) for series in references.EARTH_L),
            "delta_t_years": len(delta_t), "delta_t_worst_seconds": round(max(delta_t.values()), 2),
            "delta_t_worst_year": max(delta_t, key=delta_t.get), "witness_sha256": references.MEEUS_SHA256,
            "independence": "VSOP87, a different theory; no Swiss Ephemeris input; constants fitted to JPL DE200"}


def gate_e_independent_finder():
    result = subprocess.run([sys.executable, str(ROOT / "validate_solar_return_holdout.py"), "--references"],
                            capture_output=True, text=True)
    if result.returncode != 0:
        fail(f"gate E: the validator failed: {result.stderr[-400:]}")
    payload = json.loads(result.stdout)
    if payload["engine_imported"] or not payload["transcriptions_identical"]:
        fail("gate E: the independent finder imported the engine, or the transcriptions differ")
    worst, geometric_rejected = 0.0, 0
    produced = holdout()
    if len(payload["results"]) != len(produced) or len(produced) != 48:
        fail("gate E: the case sets differ")
    for reference, (birth, years, half, item) in zip(payload["results"], produced):
        if (reference["birth"], reference["years"], reference["half_width_seconds"]) != (birth, years, half):
            fail("gate E: the case sets differ")
        tolerance = production.TIME_TOLERANCE_DAYS
        gaps = (item.julian_day - reference["return"], item.return_interval[0] + tolerance - reference["lower"],
                item.return_interval[1] - tolerance - reference["upper"])
        worst = max(worst, *map(abs, gaps))
        geometric = independent.independent_return(
            birth, years, sun=lambda jd: independent.sidereal(jd, swe.FLG_TRUEPOS), near=item.julian_day)
        geometric_rejected += abs(geometric - reference["return"]) > FINDER_BOUND_DAYS
    if worst > FINDER_BOUND_DAYS:
        fail(f"gate E: worst gap {worst} d > {FINDER_BOUND_DAYS} d")
    if not geometric_rejected:
        fail("gate E: the geometric Sun is not distinguished in any case")
    standalone = subprocess.run([sys.executable, str(ROOT / "validate_solar_return_holdout.py")],
                                capture_output=True, text=True)
    if standalone.returncode != 0 or "ALL INDEPENDENT SOLAR RETURN CASES PASSED" not in standalone.stdout:
        fail(f"gate E: {standalone.stdout[-300:]}")
    return {"returns": len(produced), "interval_ends": 2 * len(produced), "bound_days": FINDER_BOUND_DAYS,
            "worst_within_one_percent_of_bound": worst < 0.01 * FINDER_BOUND_DAYS,
            "engine_imported_by_finder": False, "geometric_sun_rejected_cases": geometric_rejected}


def gate_f_boundaries():
    checked, refused = [], []
    year = production.SIDEREAL_YEAR_DAYS
    # A birth with the Sun on 0/360, found by the independent finder so that the target below is not the module's own.
    start = swe.julday(1985, 4, 8, 0.0)
    low, high = start, start + 10.0
    while high - low > 1e-9:
        middle = 0.5 * (low + high)
        low, high = (middle, high) if independent.wrap(independent.sidereal(middle)) < 0.0 else (low, middle)
    birth = 0.5 * (low + high)
    for target in (0.0, math.nextafter(0.0, 1.0), math.nextafter(360.0, 0.0), 1e-9):
        event = production._solve(birth, target, 17)
        reference = independent.independent_return(birth, 17)
        if event.residual_arcsec > RESIDUAL_BOUND_ARCSEC or abs(reference - event.julian_day) > FINDER_BOUND_DAYS:
            fail(f"gate F: target {target!r}")
        checked.append(f"target {target!r}")
    for label, jd in (("the Sun just below 360", birth - 1e-8), ("the Sun just above 0", birth + 1e-8)):
        item = run(jd, 40)
        if abs(item.julian_day - independent.independent_return(jd, 40)) > FINDER_BOUND_DAYS:
            fail(f"gate F: {label}")
        checked.append(label)
    for label, jd, years in (("a 29 February birth, 1 year", swe.julday(2000, 2, 29, 3.0), 1),
                             ("a 29 February birth, 100 years", swe.julday(1996, 2, 29, 23.9), 100),
                             ("120 years", swe.julday(1905, 7, 1, 12.0), 120),
                             ("a birth at the domain start", production.DOMAIN_START_JD, 1)):
        item = run(jd, years)
        if abs(item.julian_day - independent.independent_return(jd, years)) > FINDER_BOUND_DAYS:
            fail(f"gate F: {label}")
        checked.append(label)
    end = production.DOMAIN_END_JD
    last = end - 50 * year
    for _ in range(4):  # a birth whose return is 1e-5 day before the domain end
        last += end - 1e-5 - independent.independent_return(last, 50)
    item = run(last, 50)
    if not end - 1e-3 < item.return_interval[1] <= end:
        fail("gate F: the last admissible return is not near the domain end")
    checked.append("a return at the domain end")
    expect_refused("a return past the domain end", "the return ", lambda: run(last + 1e-2, 50), refused)
    expect_refused("a return interval past the domain end", "return endpoint",
                   lambda: run(last + (end - item.julian_day) - 5e-7, 50), refused)
    expect_refused("a birth before the domain", "the birth",
                   lambda: run(math.nextafter(production.DOMAIN_START_JD, 0.0), 1), refused)
    expect_refused("a birth after the domain", "the birth",
                   lambda: run(math.nextafter(end, math.inf), 1), refused)
    expect_refused("a natal endpoint before the domain", "natal endpoint",
                   lambda: run(production.DOMAIN_START_JD + 0.1, 1, 43200.0), refused)
    ordinary = swe.julday(1970, 1, 1, 0.0)
    widest = run(ordinary, 10, 43200.0)
    if widest.natal_interval != (math.nextafter(ordinary - 0.5, -math.inf), math.nextafter(ordinary + 0.5, math.inf)):
        fail("gate F: the natal interval of the widest half-width")
    if run(ordinary, 10, 0.0).natal_interval != (ordinary, ordinary) or run(ordinary, 10, 0).half_width_seconds != 0.0:
        fail("gate F: the natal interval of a zero half-width")
    checked += ["half-width 43200", "half-width 0"]
    expect_refused("a half-width beyond 43200", "half_width_seconds",
                   lambda: run(ordinary, 10, math.nextafter(43200.0, math.inf)), refused)
    for years in (0, 121):
        expect_refused(f"{years} completed years", "completed_years", lambda: run(ordinary, years), refused)
    # ADR-0152 D7 replaces the M-11 loss premise. The kernel now reports an exact hit on a window end (positive
    # completeness: exactly one direct event at that endpoint, zero residual); SOLAR_RETURN_V1 still refuses an
    # endpoint hit as not strictly bracketed rather than report it (unchanged refusal).
    for label, sign in (("start", -1), ("end", 1)):
        centre = ordinary + 3 * year
        edge = centre + sign * production.WINDOW_HALF_DAYS
        exact = sidereal_planet_position(edge, swe.SUN, PARASHARI_LAHIRI.ayanamsa_mode).longitude
        reported = find_crossings("Sun", exact, centre - production.WINDOW_HALF_DAYS,
                                  centre + production.WINDOW_HALF_DAYS, PARASHARI_LAHIRI, kind="return")
        if [(event.julian_day, event.direction, event.residual_arcsec) for event in reported] != [(edge, 1, 0.0)]:
            fail(f"gate F: the kernel did not report the exact hit on the window {label} exactly once: {reported}")
        checked.append(f"the kernel reports an exact hit on the window {label} once (ADR-0152 D7)")
        expect_refused(f"an exact hit on the window {label}", "not strictly bracketed",
                       lambda: production._solve(ordinary, exact, 3), refused)
    return {"accepted": checked, "refused": refused}


def gate_g_containment_and_uniqueness():
    tau = 0.1011  # Julian millennia either side of J2000.0: 1898.9 to 2101.1
    amplitude = speed = 0.0
    for power, terms in enumerate(references.EARTH_L):
        for a, _b, c in terms:
            if c == 0.0 and power <= 1:
                continue
            amplitude += abs(a) * tau ** power
            speed += abs(a) * (abs(c) * tau ** power + (power * tau ** (power - 1) if power else 0.0))
    to_degrees = 180.0 / math.pi / 1e8
    rate = references.EARTH_L[1][0][0] * to_degrees / 365250.0 - references.MEAN_AYANAMSA[1] / 3600.0 / 36525.0
    minimum_speed = rate - speed * to_degrees / 365250.0 - 0.001  # margin: aberration, ayanamsa curvature, truncation
    drift = 120 * abs(rate * production.SIDEREAL_YEAR_DAYS - 360.0)
    departure = 2.0 * (amplitude * to_degrees + 2.0 / 3600.0) + drift  # plus truncation 1 arcsec and aberration 1 arcsec
    contained_days = departure / minimum_speed
    if not 0.0 < minimum_speed or not contained_days < production.WINDOW_HALF_DAYS:
        fail(f"gate G: containment {contained_days} d, minimum speed {minimum_speed}")
    if 2.0 * production.WINDOW_HALF_DAYS >= 10.227 or 360.0 / 1.03 < 340.0:
        fail("gate G: the window is not below one kernel grid step, or returns are too close")
    speeds = [sidereal_planet_position(jd, swe.SUN, PARASHARI_LAHIRI.ayanamsa_mode).speed_longitude
              for jd in range(int(swe.julday(1899, 1, 1, 0.0)), int(swe.julday(2102, 1, 1, 0.0)))]
    if not 0.95 < min(speeds) <= max(speeds) < 1.03:
        fail(f"gate G: speeds {min(speeds)} to {max(speeds)}")
    for birth, years, _half, item in holdout():
        steps = max(1, math.ceil((item.julian_day - birth) / 10.0))
        at = [birth + (item.julian_day - birth) * k / steps for k in range(steps + 1)]
        longitudes = [independent.sidereal(jd) for jd in at]
        advance = sum(independent.wrap(b - a) for a, b in zip(longitudes, longitudes[1:]))
        if abs(advance - 360.0 * years) > 1e-6:
            fail(f"gate G: {birth}: the Sun advanced {advance} degrees in {years} years")
    return {"containment_days_proved": round(contained_days, 3), "window_half_days": production.WINDOW_HALF_DAYS,
            "minimum_speed_proved_deg_per_day": round(minimum_speed, 4),
            "engine_speed_range": [round(min(speeds), 4), round(max(speeds), 4)], "engine_speed_days": len(speeds),
            "revolutions_counted": 48}


def gate_h_uncertainty():
    enclosed, largest, one_to_one = 0, 0.0, 0
    for birth, years, half, item in holdout():
        low, high = item.natal_interval
        if item.half_width_seconds != half or item.origin_certainty != "reported":
            fail("gate H: the half-width or the certainty was not carried unchanged")
        if not low <= birth - half / DAY or not high >= birth + half / DAY:
            fail("gate H: the natal interval is narrower than the half-width")
        for k in range(21):
            at = min(high, max(low, low + (high - low) * k / 20.0))
            returned = independent.independent_return(at, years, near=item.julian_day + at - birth)
            if not item.return_interval[0] <= returned <= item.return_interval[1]:
                fail(f"gate H: {birth}: the return of {at} is outside the interval")
            enclosed += 1
        if item.return_interval[1] - item.return_interval[0] < (high - low) * 0.95 / 1.03:
            fail("gate H: the return interval is narrower than the smallest speed ratio allows")
        small = run(birth, years, 600.0)
        measured = (small.return_interval[1] - small.return_interval[0] - 2 * production.TIME_TOLERANCE_DAYS) / (
            small.natal_interval[1] - small.natal_interval[0])
        speed = [sidereal_planet_position(jd, swe.SUN, PARASHARI_LAHIRI.ayanamsa_mode).speed_longitude
                 for jd in (birth, small.julian_day)]
        largest = max(largest, abs(measured - speed[0] / speed[1]))
        one_to_one += abs(speed[0] / speed[1] - 1.0) < 1e-6
    if largest > 1e-3:
        fail(f"gate H: sensitivity differs from the ratio of speeds by {largest}")
    if one_to_one == 48:
        fail("gate H: the sensitivity is one to one in every case, so the ratio is not tested")
    for certainty in production.ORIGIN_CERTAINTIES:
        if run(birth, 1, 60.0, certainty).origin_certainty != certainty:
            fail("gate H: the certainty was changed")
    return {"birth_instants_enclosed": enclosed, "sensitivity_is_the_ratio_of_speeds_to": 1e-3,
            "outward_allowance_days": production.TIME_TOLERANCE_DAYS}


def wrong_methods():
    """Methods that are not the certified event. Each must leave a frozen bound (SR9)."""

    def tropical(jd):
        return swe.calc_ut(jd, swe.SUN, swe.FLG_SWIEPH)[0][0]

    def mean_ayanamsa(jd):
        swe.set_sid_mode(swe.SIDM_LAHIRI)
        return (swe.calc_ut(jd, swe.SUN, swe.FLG_SWIEPH)[0][0]
                - swe.get_ayanamsa_ex_ut(jd, swe.FLG_SWIEPH | swe.FLG_NONUT)[1]) % 360.0

    def kp_mixed(natal):
        def sun(jd):
            if jd == natal:
                return independent.sidereal(jd)
            swe.set_sid_mode(swe.SIDM_KRISHNAMURTI)
            return swe.calc_ut(jd, swe.SUN, swe.FLG_SWIEPH | swe.FLG_SIDEREAL)[0][0]
        return sun

    return {
        "tropical return": lambda b, n, r: independent.independent_return(b, n, sun=tropical),
        "mean ayanamsa": lambda b, n, r: independent.independent_return(b, n, sun=mean_ayanamsa),
        "constant 365.25875-day year": lambda b, n, r: b + n * 365.25875,
        "KP ayanamsa with a Lahiri natal Sun":
            lambda b, n, r: independent.independent_return(b, n, sun=kp_mixed(b), near=r),
        "wrong number of years": lambda b, n, r: independent.independent_return(b, n + 1),
        "parent one day late": lambda b, n, r: independent.independent_return(b + 1.0, n),
    }


def gate_i_refusals_and_controls():
    refused, controls, weakened = [], {}, []
    birth = swe.julday(1975, 9, 3, 11.0)
    parent = parent_at(birth)

    def call(parent=parent, years=20, half=60.0, certainty="reported"):
        return solar_return(parent, years, half, certainty)

    first = call()
    for label, message, arguments in (
            ("issuing for a NaN birth", "Julian Day", (math.nan, *PLACE)),
            ("issuing for an infinite birth", "Julian Day", (math.inf, *PLACE)),
            ("issuing for a boolean birth", "Julian Day", (True, *PLACE)),
            ("issuing for an integer birth", "Julian Day", (int(birth), *PLACE)),
            ("issuing before the domain", "the birth", (math.nextafter(production.DOMAIN_START_JD, 0.0), *PLACE)),
            ("issuing for a NaN latitude", "natal_latitude", (birth, math.nan, PLACE[1])),
            ("issuing for a boolean longitude", "natal_longitude", (birth, PLACE[0], True)),
            ("issuing for a text latitude", "natal_latitude", (birth, "28.6", PLACE[1])),
            ("issuing for a latitude out of range", "natal place", (birth, 90.5, PLACE[1])),
            ("issuing for a longitude out of range", "natal place", (birth, PLACE[0], -180.5))):
        expect_refused(label, message, lambda: natal_parent(*arguments), refused)
    for label, message, arguments in (
            ("a dictionary parent", "NatalParent", {"parent": {"julian_day": birth}}),
            ("no parent", "NatalParent", {"parent": None}),
            ("a bare longitude", "NatalParent", {"parent": 133.0}),
            ("a parent without provenance", "provenance", {"parent": with_snapshot(parent, provenance=None)}),
            ("a NaN birth", "Julian Day", {"parent": with_snapshot(parent, julian_day=math.nan)}),
            ("an infinite birth", "Julian Day", {"parent": with_snapshot(parent, julian_day=math.inf)}),
            ("a boolean birth", "Julian Day", {"parent": with_snapshot(parent, julian_day=True)}),
            ("another instant's parent", "own instant", {"parent": with_snapshot(parent, julian_day=birth + 1.0)}),
            ("a NaN latitude", "natal_latitude", {"parent": dataclasses.replace(parent, natal_latitude=math.nan)}),
            ("a boolean longitude", "natal_longitude", {"parent": dataclasses.replace(parent, natal_longitude=True)}),
            ("a text latitude", "natal_latitude", {"parent": dataclasses.replace(parent, natal_latitude="28.6")}),
            ("a latitude out of range", "natal place", {"parent": dataclasses.replace(parent, natal_latitude=90.5)}),
            ("a longitude out of range", "natal place", {"parent": dataclasses.replace(parent, natal_longitude=-180.5)}),
            ("a fractional year", "completed_years", {"years": 20.0}),
            ("a boolean year", "completed_years", {"years": True}),
            ("a negative year", "completed_years", {"years": -1}),
            ("a NaN half-width", "half_width_seconds", {"half": math.nan}),
            ("an infinite half-width", "half_width_seconds", {"half": math.inf}),
            ("a negative half-width", "half_width_seconds", {"half": -1.0}),
            ("a boolean half-width", "half_width_seconds", {"half": True}),
            ("no half-width", "half_width_seconds", {"half": None}),
            ("an unknown certainty", "origin_certainty", {"certainty": "certain"}),
            ("no certainty", "origin_certainty", {"certainty": None})):
        expect_refused(label, message, lambda: call(**arguments), refused)

    event = production._solve(birth, parent.snapshot.sidereal_planets["Sun"].longitude, 20)
    forged = (
        ("no event", "0 events", ()),
        ("two events", "2 events", (event, event)),
        ("a retrograde event", "direct return", (dataclasses.replace(event, direction=-1),)),
        ("another kind of event", "direct return", (dataclasses.replace(event, kind="tangent"),)),
        ("another body's event", "direct return", (dataclasses.replace(event, body="Moon"),)),
        ("another target's event", "direct return", (dataclasses.replace(event, target_longitude=1.0),)),
        ("another profile's event", "event's provenance",
         (dataclasses.replace(event, provenance=profile_provenance(KP_KRISHNAMURTI)),)),
        ("a residual over the bound", "residual", (dataclasses.replace(event, residual_arcsec=2e-4),)),
        ("a NaN residual", "residual", (dataclasses.replace(event, residual_arcsec=math.nan),)),
        ("an event outside the window", "inside its window",
         (dataclasses.replace(event, julian_day=event.julian_day + 6.0),)))
    for label, message, events in forged:
        with swap("find_crossings", lambda *_a, _events=events, **_k: _events):
            expect_refused(label, message, call, refused)
    for label, message, changes in (
            ("a boolean direction", "direct return", {"direction": True}),
            ("an event's boolean ayanamsa mode", "event's provenance",
             {"provenance": dataclasses.replace(event.provenance, ayanamsa_mode=True)})):
        with swap("find_crossings", lambda *_a, _changes=changes, **_k: (dataclasses.replace(event, **_changes),)):
            expect_refused(label, message, lambda: production._solve(birth, event.target_longitude, 20), refused)
    with swap("find_crossings", lambda *_a, **_k: (event,)):
        if production._solve(birth, event.target_longitude, 20) is not event:
            fail("gate I: the unforged event is not accepted")
    with swap("_natal_interval", lambda jd, _half: (jd + 0.1, jd + 0.2)):
        expect_refused("an interval that does not enclose the return", "does not enclose", call, refused)
    real_sun = production._sun
    with swap("_sun", lambda jd: (133.0, 1.0)):
        expect_refused("a Sun that does not move", "not strictly bracketed", call, refused)
    with swap("_sun", lambda jd: (real_sun(jd)[0], -real_sun(jd)[1])):
        expect_refused("a Sun moving backwards", "not strictly bracketed", call, refused)
    for offset in (8.0, -8.0, 180.0):
        expect_refused(f"a target {offset} degrees away", "not strictly bracketed",
                       lambda: production._solve(birth, (event.target_longitude + offset) % 360.0, 20), refused)

    produced = holdout()
    for label, method in wrong_methods().items():
        gaps = [abs(e2_gap_seconds(b, n, method(b, n, item.julian_day))[0]) for b, n, _h, item in produced]
        # the gap is measured against the right parent and the right year
        controls[label] = {"rejected_by_E2": sum(gap > E2_BOUND_SECONDS for gap in gaps), "of": len(gaps)}
        if not controls[label]["rejected_by_E2"]:
            fail(f"gate I: {label} is within the E2 bound in every case")

    def admits(label, name, replacement, action):
        with swap(name, replacement):
            try:
                action()
            except SolarReturnError as error:
                fail(f"gate I: weakening {label} still refuses: {error}")
        weakened.append(label)

    def off_target():
        with swap("find_crossings", lambda _b, target, *_a, **_k: (dataclasses.replace(event, target_longitude=target),)):
            return production._solve(birth, event.target_longitude + 8.0, 20)

    def outside_window():
        with swap("find_crossings", lambda *_a, **_k: (dataclasses.replace(event, julian_day=event.julian_day + 6.0),)):
            return production._solve(birth, event.target_longitude, 20)

    def shifted_interval():
        with swap("_natal_interval", lambda jd, _half: (jd + 0.1, jd + 0.2)):
            return call()

    elsewhere = dataclasses.replace(parent, natal_latitude=PLACE[0] + 1.0)
    ten = parent_at(birth, (10.0, 77.2))
    neighbour = dataclasses.replace(ten, natal_latitude=math.nextafter(10.0, math.inf))
    expect_refused("another place's parent", "own instant", lambda: call(elsewhere), refused)
    expect_refused("a neighbouring place with the identity kept", "parent's identity", lambda: call(neighbour), refused)
    expect_refused("an unbracketed event", "not strictly bracketed", off_target, refused)
    admits("the bracket", "_require_bracket", lambda *_a: None, off_target)
    admits("the window", "_require_event", lambda events, *_a: events[0], outside_window)
    admits("the parent check", "_verified_parent", lambda value: value.snapshot, lambda: call(elsewhere))
    admits("the identity check", "_require_identity", lambda *_a: None, lambda: call(neighbour))
    admits("the place check", "_require_place", lambda *_a: None, lambda: call(resealed(dataclasses.replace(
        parent_at(birth, (28.0, 77.0)), natal_latitude=28))))
    admits("the typed comparison", "_same", lambda left, right: left == right, lambda: call(with_snapshot(
        parent, provenance=dataclasses.replace(parent.snapshot.provenance, ayanamsa_mode=True))))
    admits("the finite check", "_finite", lambda _name, value: value, lambda: call(half=True))
    admits("the interval", "_require_enclosure", lambda *_a: None, shifted_interval)
    if production.find_crossings is not find_crossings or call() != first:
        fail("gate I: the module was not restored")
    return {"refusals": len(refused), "refused": refused, "negative_controls": controls, "weakened_guards": weakened}


def gate_j_non_invasiveness():
    for path, (_prior, current) in ADR_0153_REPINS.items():
        if FROZEN_BLOBS[path] != current:
            fail(f"J: {path}'s pin disagrees with its ADR-0153 re-pin")
    for path, blob in FROZEN_BLOBS.items():
        data = (ROOT / path).read_bytes().replace(b"\r\n", b"\n")
        if support._git_blob_id(data) != blob:
            fail(f"gate J: {path} differs from its pin (main 87da426 lineage; ADR-0152 re-pins)")
    result = subprocess.run([sys.executable, str(ROOT / "validate_transits_holdout.py")], capture_output=True, text=True)
    if result.returncode != 0 or "ALL INDEPENDENT TRANSIT CASES PASSED" not in result.stdout:
        fail("gate J: the TRANSIT_V1 validator does not pass")
    source = (ROOT / "engine" / "transits" / "solar_return.py").read_text(encoding="utf-8")
    import engine.transits.events as legacy

    real_returns = legacy.returns

    def unreachable(*_a, **_k):
        raise AssertionError("the legacy returns() was called")

    legacy.returns = unreachable
    try:
        run(swe.julday(1990, 5, 17, 6.25), 30, 600.0)
    finally:
        legacy.returns = real_returns
    if "engine.transits.events" in source or "solar_return_references" in source:
        fail("gate J: the module reaches the legacy returns() or the reference data")
    return {"files_identical_to_main": len(FROZEN_BLOBS), "transit_validator": "PASS", "legacy_returns_not_called": True}


def main():
    tee = support.start_transcript()
    preconditions = support.preflight()
    swe.set_ephe_path(str(ROOT))
    report = {
        "schema": "solar_return_v1_certification",
        "adr": "ADR-0148",
        "date": str(date.today()),
        "scope": ("SOLAR_RETURN_V1 (engine/transits/solar_return.py): for a verified natal parent (a PARASHARI_LAHIRI "
                  "snapshot, the place it was computed from and their identity; ADR-0148 s10.2, s11), the "
                  "instant 1 to 120 completed sidereal years later at which the Sun's apparent geocentric sidereal "
                  "longitude equals its natal value, 1900 to 2100, with the return interval of the stated birth-time "
                  "half-width."),
        "holdout_seed": references.HOLDOUT_SEED,
        "gates": {
            "A_convention_and_parent": gate_a_convention_and_parent(),
            "B_event": gate_b_event(),
            "C_iae_2027": gate_c_iae(),
            "D_meeus_vsop87": gate_d_meeus(),
            "E_independent_finder": gate_e_independent_finder(),
            "F_boundaries": gate_f_boundaries(),
            "G_containment_and_uniqueness": gate_g_containment_and_uniqueness(),
            "H_uncertainty": gate_h_uncertainty(),
            "I_refusals_and_controls": gate_i_refusals_and_controls(),
            "J_non_invasiveness": gate_j_non_invasiveness(),
        },
        "explicit_non_claims": [
            "certified support, not a production analytical input: no ratified entry serves it (ADR-0148 s8)",
            "the parent's identity is integrity against an identity already held: it authenticates neither the issuer nor "
            "where the birth happened, and a coherent replacement record is a distinct parent (ADR-0148 s11)",
            "place binding (SR1, s10.2) is pending the CEO's PASS and the owner's ratification of the capability",
            "not the legacy returns(): its TRANSIT_V1 overclaim stays open, and DP-040 is not decided",
            "no Varsha Lagna, Muntha, Varshesh, Tajika aspect, Saham or Mudda dasha; VARSHAPHAL is not entered",
            "no KP, tropical, mean-ayanamsa or constant-year return; those are recorded variants",
            "no civil date or local time is rendered; the output is Julian Day UT",
            "no accuracy is claimed for predicted delta T, or for UT1 against UTC beyond 0.9 second",
            "the apparent and geometric Sun differ by at most 0.37 s, which the external references cannot resolve",
            "IAE 2027 is a separate publication, not an independent ephemeris theory",
            "synthetic births only; no real record, no interpretation, no prediction, no confidence",
        ],
        "environment": {"python": sys.version.split()[0]},
        "preconditions": preconditions,
        "result": "PASS",
    }
    out = support.emit(report, "SOLAR_RETURN_V1_certification.json", "solar_return", tee)
    gates = report["gates"]
    print("=" * 60)
    print("SOLAR_RETURN_V1 CERTIFICATION")
    print("=" * 60)
    print(f"parent            : {gates['A_convention_and_parent']['parent_changes_refused']} changes refused; "
          f"{gates['A_convention_and_parent']['one_step_places_refused']} one-step places refused")
    print(f"events            : {gates['B_event']['returns']} returns; "
          f"swetest worst {gates['B_event']['swetest_worst_arcsec']} arcsec")
    print(f"IAE 2027          : ingresses {gates['C_iae_2027']['E1A_worst_seconds']} s of {E1A_BOUND_SECONDS}; "
          f"birth-to-return {gates['C_iae_2027']['E1B_worst_seconds']} s of {E1B_BOUND_SECONDS}")
    print(f"Meeus VSOP87      : {gates['D_meeus_vsop87']['worst_seconds']} s of {E2_BOUND_SECONDS}")
    print("independent finder: PASS")
    print(f"boundaries        : {len(gates['F_boundaries']['accepted'])} accepted, "
          f"{len(gates['F_boundaries']['refused'])} refused")
    print(f"containment       : {gates['G_containment_and_uniqueness']['containment_days_proved']} d "
          f"of {production.WINDOW_HALF_DAYS}")
    print(f"uncertainty       : {gates['H_uncertainty']['birth_instants_enclosed']} birth instants enclosed")
    print(f"refusals          : {gates['I_refusals_and_controls']['refusals']}; "
          f"{len(gates['I_refusals_and_controls']['negative_controls'])} controls rejected; "
          f"{len(gates['I_refusals_and_controls']['weakened_guards'])} weakened guards shown")
    print(f"non-invasiveness  : {gates['J_non_invasiveness']['files_identical_to_main']} files identical")
    print("archived          :", out.relative_to(ROOT).as_posix())
    print("RESULT            : PASS")


if __name__ == "__main__":
    main()
