"""Independent VARSHA_RECORD_V1 validator (ADR-0150 s4, R2 to R5).

The expected values below import nothing from engine. Positions are built another way than the engine builds them: the
tropical apparent longitude (and the tropical ascendant from Swiss Ephemeris houses) less the true Lahiri ayanamsa, where
the engine asks Swiss Ephemeris for sidereal values directly. The returns come from SOLAR_RETURN_V1's independent finder,
which counts revolutions and imports nothing from engine either. The value sets come from a dense scan, not from a
rate-bound proof: every quantity moves at most 0.5 degree between samples. Same ephemeris files as the engine; disclosed.

    python validate_varsha_record_holdout.py               # compare the production module with the references
    python validate_varsha_record_holdout.py --references   # JSON of the independent results; the engine is never imported
"""

import hashlib
import json
import math
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import swisseph as swe  # noqa: E402

import validate_solar_return_holdout as finder  # noqa: E402

#: ADR-0150 s4: the full SHA of the commit that froze the design.
SEED = "04c94be4afa070d316c73d9feaec2cb6e04e8d1d"
COUNT = 36
FIRST_BIRTH = 2415021.5  # 1900-01-02 0h UT
DOMAIN_END = 2488434.5
MEAN_SIDEREAL_YEAR = 365.256363004
PRECISIONS = ("second", "minute", "hour")
HALF_WIDTH = {"second": 1.0, "minute": 60.0, "hour": 3600.0}
CERTAINTIES = ("documented", "reported", "uncertain")
BODIES = (("Sun", swe.SUN), ("Moon", swe.MOON), ("Mars", swe.MARS), ("Mercury", swe.MERCURY), ("Jupiter", swe.JUPITER),
          ("Venus", swe.VENUS), ("Saturn", swe.SATURN))
#: ADR-0150 s3.4, transcribed: the scan step keeps every quantity under 0.5 degree a sample.
FASTEST = 1700.0 + 1.10
STEP_DAYS = 0.5 / FASTEST
CENTRAL_MARGIN = 0.01
OUTPUTS = ("muntha", "varsha_lagna", "day_night") + tuple(f"sign.{name}" for name, _body in BODIES)


def fraction(index, part):
    digest = hashlib.sha256(f"{SEED}:varsha:{index}".encode()).digest()
    return int.from_bytes(digest[8 * part:8 * part + 8], "big") / 2 ** 64


def cases():
    found = []
    for index in range(COUNT):
        years = 1 + min(118, int(fraction(index, 0) * 119))
        latitude = -60.0 + 120.0 * fraction(index, 1)
        longitude = -180.0 + 360.0 * fraction(index, 2)
        last = DOMAIN_END - (years + 1) * MEAN_SIDEREAL_YEAR - 3.0
        instant = FIRST_BIRTH + fraction(index, 3) * (last - FIRST_BIRTH)
        precision = PRECISIONS[index % 3]
        year, month, day, hours = swe.revjul(instant, swe.GREG_CAL)
        seconds = int(hours * 3600.0)
        hour, minute, second = seconds // 3600, seconds % 3600 // 60, seconds % 60
        if precision != "second":
            second = 0
        if precision == "hour":
            minute = 0
        local = f"{year:04d}-{month:02d}-{day:02d}T{hour:02d}:{minute:02d}:{second:02d}"
        birth = swe.julday(year, month, day, hour + minute / 60.0 + second / 3600.0, swe.GREG_CAL)
        found.append({"index": index, "local": local, "birth": birth, "years": years, "latitude": latitude,
                      "longitude": longitude, "precision": precision, "half_width_seconds": HALF_WIDTH[precision],
                      "certainty": CERTAINTIES[index % 3]})
    return found


def ayanamsa(jd):
    swe.set_sid_mode(swe.SIDM_LAHIRI)
    return swe.get_ayanamsa_ex_ut(jd, swe.FLG_SWIEPH)[1]


def planet(jd, body):
    values, flags = swe.calc_ut(jd, body, swe.FLG_SWIEPH)
    if flags & swe.FLG_MOSEPH:
        raise RuntimeError("ephemeris fallback")
    return (values[0] - ayanamsa(jd)) % 360.0


def ascendant(jd, latitude, longitude):
    return (swe.houses_ex(jd, latitude, longitude, b"P", 0)[1][0] - ayanamsa(jd)) % 360.0


def sign(value):
    return int(value // 30.0) % 12


def day_night(sun, rising):
    return "night" if (sun - rising) % 360.0 < 180.0 else "day"


def cusp_distance(value, width=30.0):
    rest = value % width
    return min(rest, width - rest)


def annual(jd, latitude, longitude):
    """{output: value} of the annual quantities at a return instant."""

    rising = ascendant(jd, latitude, longitude)
    longitudes = {name: planet(jd, body) for name, body in BODIES}
    found = {"varsha_lagna": sign(rising), "day_night": day_night(longitudes["Sun"], rising)}
    found.update({f"sign.{name}": sign(value) for name, value in longitudes.items()})
    return found, rising, longitudes


def scan(low, high):
    count = max(1, math.ceil((high - low) / STEP_DAYS))
    return [low + (high - low) * k / count for k in range(count + 1)]


def expected(case):
    birth, years, half = case["birth"], case["years"], case["half_width_seconds"] / 86400.0
    latitude, longitude = case["latitude"], case["longitude"]
    central = finder.independent_return(birth, years)
    following = finder.independent_return(birth, years + 1, near=central + MEAN_SIDEREAL_YEAR)
    low = finder.independent_return(birth - half, years, near=central - half)
    high = finder.independent_return(birth + half, years, near=central + half)
    values, rising, longitudes = annual(central, latitude, longitude)
    natal = ascendant(birth, latitude, longitude)
    sets = {output: set() for output in OUTPUTS}
    for t in scan(birth - half, birth + half):
        sets["muntha"].add((sign(ascendant(t, latitude, longitude)) + years) % 12)
    for u in scan(low, high):
        for output, value in annual(u, latitude, longitude)[0].items():
            sets[output].add(value)
    margins = {"muntha": cusp_distance(natal), "varsha_lagna": cusp_distance(rising),
               "day_night": cusp_distance((longitudes["Sun"] - rising) % 360.0, 180.0)}
    margins.update({f"sign.{name}": cusp_distance(value) for name, value in longitudes.items()})
    values["muntha"] = (sign(natal) + years) % 12
    return {**case, "return": central, "next_return": following, "return_low": low, "return_high": high,
            "ascendant": rising, "central": values, "central_margin": margins,
            "sets": {output: sorted(found, key=str) for output, found in sets.items()}}


def independent_results():
    return [expected(case) for case in cases()]


def compare(results):
    """The production module against the references (imported only here, after the references are computed)."""

    from engine.evidence.entity import (  # noqa: PLC0415 - SUBJECT
        ChartCandidate, DataClass, EntityKind, OriginCertainty, OriginMoment, Person, RecordProvenance, Shape)
    from engine.evidence.store import EntityStore  # noqa: PLC0415
    from engine.varshaphal import record  # noqa: PLC0415
    from engine.varshaphal.store import VarshaphalStore  # noqa: PLC0415

    provenance = RecordProvenance(source="synthetic holdout", method="ADR-0150 s4", schema_version="v1")
    failures, counts = [], {"STABLE": 0, "UNSTABLE": 0, "UNKNOWN": 0}
    with tempfile.TemporaryDirectory(prefix="varsha_") as folder:
        entities = EntityStore(Path(folder) / "h0.sqlite")
        store = VarshaphalStore(Path(folder) / "varshaphal.sqlite")
        try:
            for item in results:
                chart = ChartCandidate(label="natal", origin=OriginMoment(
                    local_datetime=item["local"], timezone="UTC", timezone_source="synthetic fixture",
                    latitude=item["latitude"], longitude=item["longitude"], precision=item["precision"]),
                    origin_certainty=OriginCertainty(item["certainty"]), provenance=provenance)
                owner = entities.persist(Person(
                    kind=EntityKind.PERSON, shape=Shape.ORIGIN, charts=(chart,), applicable_domains=("synthetic",),
                    applicable_systems=("parashari",), provenance=provenance, data_class=DataClass.SYNTHETIC))
                binding = record.bind(store, entities, owner, 1, "natal")
                base = record.issue(store, entities, binding.identity, item["years"], record.VARSHAPHAL_TAJIKA)
                label = f"case {item['index']}"
                if abs(base.return_julian_day - item["return"]) > finder.BOUND_DAYS or \
                        abs(base.next_return_julian_day - item["next_return"]) > finder.BOUND_DAYS:
                    failures.append(f"{label}: return")
                at_birth = dict(base.at_recorded_birth)
                for output in OUTPUTS:
                    if item["central_margin"][output] > CENTRAL_MARGIN and at_birth[output] != item["central"][output]:
                        failures.append(f"{label}: {output} at the recorded birth")
                for state in base.states:
                    counts[state.state] += 1
                    scanned = item["sets"][state.output]
                    if state.state == "STABLE" and list(state.values) != scanned:
                        failures.append(f"{label}: {state.output} STABLE {state.values}, scan {scanned}")
                    if state.state == "UNSTABLE" and sorted(state.values, key=str) != scanned:
                        failures.append(f"{label}: {state.output} UNSTABLE {state.values}, scan {scanned}")
                    if state.state == "UNKNOWN":
                        failures.append(f"{label}: {state.output} UNKNOWN ({state.reason})")
        finally:
            store.close()
            entities.close()
    return failures, counts


def main():
    swe.set_ephe_path(str(ROOT))
    results = independent_results()
    if "--references" in sys.argv[1:]:
        print(json.dumps({"engine_imported": any(name.split(".")[0] == "engine" for name in sys.modules),
                          "seed": SEED, "results": results}))
        return 0
    failures, counts = compare(results)
    print("=" * 60)
    print("INDEPENDENT VARSHA RECORD VALIDATION")
    print("=" * 60)
    print(f"Births cross-checked : {len(results)}")
    print(f"Output states        : {counts}")
    if failures:
        print(f"FAILURES: {len(failures)}; first: {failures[:4]}")
        print("RESULT: FAIL")
        return 1
    print()
    print("RESULT: ALL INDEPENDENT VARSHA RECORD CASES PASSED")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    sys.exit(main())
