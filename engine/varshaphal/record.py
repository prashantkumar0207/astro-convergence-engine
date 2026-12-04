"""
The VARSHAPHAL annual base record (VARSHA_RECORD_V1; ADR-0150; DP-045 s4, s5, s6, s11).

For a natal chart held in H0, a ``ParentBinding`` is written first: the chart's exact H0 reference, its natal instant and place,
the half-width its stated precision gives, its origin certainty, and the identity of the ``NatalParent`` that
SOLAR_RETURN_V1 issues for it. An ``AnnualBase`` is then issued for a completed year ``n``, from the binding only: no parent,
place, half-width or certainty is accepted at request time. Every issuance and every read re-derives the binding from the
bound H0 revision and refuses any difference.

The base record holds both certified returns, the annual chart at ``SR(n)`` (seven planets and the Varsha Lagna), day or night
(DN1, an ACE convention) and the Muntha (M1), and for each of these ten outputs whether it is proved STABLE, proved UNSTABLE,
or UNKNOWN across the birth-time interval. The proof bounds each quantity's rate of change; values at the interval ends alone
prove nothing. The outputs share one unknown birth instant, so combinations are reported only over joint cells.

It interprets nothing, predicts nothing and computes no confidence. It holds no house, lord, aspect, saham or period.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass, fields, is_dataclass

from engine.astronomy.astronomy_snapshot import astronomy_snapshot
from engine.astronomy.profile import PARASHARI_LAHIRI
from engine.core.julian_day import julian_day as _julian_day
from engine.core.validation import ValidationError, validate_birth_data
from engine.evidence.identifiers import EntityId
from engine.evidence.store import EntityStore, StoreError
from engine.models.birth_data import BirthData
from engine.services.time_service import utc_datetime
from engine.transits.solar_return import TIME_TOLERANCE_DAYS, SolarReturnError, natal_parent, solar_return
from engine.varshaphal.store import VarshaphalStore, VarshaRecordError

RECORD_VERSION = "VARSHA_RECORD_V1"
BINDING_VERSION = "VARSHAPHAL_PARENT_BINDING_V1"

#: ADR-0150 s3.6, frozen.
LATITUDE_LIMIT = 60.0
MIN_COMPLETED_YEARS = 1
MAX_COMPLETED_YEARS = 119
#: Stated record precision to half-width, seconds: one whole unit either side covers rounding and truncation. It is the
#: precision the record states, not the empirical accuracy of the clock or the record (ADR-0150 s3.2).
PRECISION_HALF_WIDTH = {"second": 1.0, "minute": 60.0, "hour": 3600.0}
ETA = 1e-6
W_MIN = 1e-9
TAU = TIME_TOLERANCE_DAYS
MAX_EVALUATIONS = 50000

PLANETS = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
#: Largest rate of each quantity, degrees a day (ADR-0150 s3.4). The ascendant's holds at latitudes within the limit only.
RATE_BOUNDS = {"Sun": 1.10, "Moon": 16.0, "Mars": 1.0, "Mercury": 2.6, "Jupiter": 0.30, "Venus": 1.6, "Saturn": 0.16,
               "ascendant": 1700.0}
OUTPUTS = ("muntha", "varsha_lagna", "day_night") + tuple(f"sign.{planet}" for planet in PLANETS)
STATES = ("STABLE", "UNSTABLE", "UNKNOWN")
MEMBERSHIP = ("before", "boundary_start", "in_year", "boundary_end", "after")

_LOCAL = re.compile(r"(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})")
_IDENTITY = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True, slots=True)
class VarshaphalProfile:
    """The conventions of a VARSHAPHAL record. Only the allow-listed instance is accepted."""

    name: str
    version: str
    base: str
    place: str
    houses: str
    day_night: str
    muntha: str
    first_year: int
    last_year: int
    latitude_limit: float


#: DP-045 D2 to D6 as ratified (ADR-0150 s1).
VARSHAPHAL_TAJIKA = VarshaphalProfile(
    name="VARSHAPHAL_TAJIKA", version="P1", base=PARASHARI_LAHIRI.name, place="birthplace", houses="sign",
    day_night="DN1", muntha="M1", first_year=MIN_COMPLETED_YEARS, last_year=MAX_COMPLETED_YEARS,
    latitude_limit=LATITUDE_LIMIT)


@dataclass(frozen=True, slots=True)
class ParentBinding:
    """A natal chart's exact H0 reference bound to its NatalParent identity, its half-width and its certainty."""

    identity: str
    entity: str
    revision: int
    chart_label: str
    parent_profile: str
    local_datetime: str
    timezone: str
    natal_julian_day: float
    natal_latitude: float
    natal_longitude: float
    precision: str
    half_width_seconds: float
    origin_certainty: str
    parent_identity: str
    binding_version: str


@dataclass(frozen=True, slots=True)
class OutputState:
    """One output across the birth-time interval: every value proved attained, every value possible, and the state."""

    output: str
    state: str
    values: tuple
    possible: tuple
    reason: str


@dataclass(frozen=True, slots=True)
class Cell:
    """An interval of return instants over which all ten outputs are proved to hold one value each."""

    start: float
    end: float
    values: tuple


@dataclass(frozen=True, slots=True)
class AnnualBase:
    """The annual base record of one bound natal chart and one completed year (DP-045 s4.2)."""

    identity: str
    binding: str
    entity: str
    revision: int
    chart_label: str
    parent_profile: str
    parent_identity: str
    completed_years: int
    varsha_number: int
    profile: str
    profile_version: str
    record_version: str
    half_width_seconds: float
    origin_certainty: str
    natal_julian_day: float
    natal_interval: tuple
    natal_ascendant: float
    return_julian_day: float
    return_interval: tuple
    next_return_julian_day: float
    next_return_interval: tuple
    planets: tuple
    varsha_lagna: float
    at_recorded_birth: tuple
    states: tuple
    cells: tuple


@dataclass(frozen=True, slots=True)
class AnnualLineage:
    """A base record's checked lineage: its binding and H0 reference, and its output keys."""

    base: str
    binding: str
    entity: str
    revision: int
    chart_label: str
    output_keys: tuple


_RECORDS = {cls.__qualname__: cls for cls in (ParentBinding, OutputState, Cell, AnnualBase)}


def _typed(value):
    kind = type(value)
    if kind is float:
        return ["float", value.hex()]
    if kind in (str, int, bool, type(None)):
        return [kind.__name__, value]
    if kind in (tuple, list):
        return [kind.__name__, [_typed(item) for item in value]]
    if is_dataclass(value) and kind.__qualname__ in _RECORDS and _RECORDS[kind.__qualname__] is kind:
        return [kind.__qualname__, {field.name: _typed(value.__getattribute__(field.name)) for field in fields(value)}]
    raise VarshaRecordError(f"a {kind.__name__} is no part of a VARSHAPHAL record")


def _untyped(node):
    if type(node) is not list or len(node) != 2 or type(node[0]) is not str:
        raise VarshaRecordError("a stored record is not in canonical typed form")
    tag, body = node
    if tag == "float" and type(body) is str:
        return float.fromhex(body)
    if tag == "int" and type(body) is int:
        return body
    if tag == "bool" and type(body) is bool:
        return body
    if tag == "str" and type(body) is str:
        return body
    if tag == "NoneType" and body is None:
        return None
    if tag in ("tuple", "list") and type(body) is list:
        items = [_untyped(item) for item in body]
        return tuple(items) if tag == "tuple" else items
    if tag in _RECORDS and type(body) is dict:
        cls = _RECORDS[tag]
        names = [field.name for field in fields(cls)]
        if cls in (ParentBinding, AnnualBase):
            names = names[1:]
        if sorted(body) != sorted(names):
            raise VarshaRecordError(f"a stored {tag} does not carry exactly its fields")
        values = {name: _untyped(body[name]) for name in names}
        return values if cls in (ParentBinding, AnnualBase) else cls(**values)
    raise VarshaRecordError("a stored record holds a value of no admitted type")


def _canonical(content) -> str:
    return json.dumps(content, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _content(cls, values: dict) -> str:
    """The payload of a sealed record: its fields, identity excluded, in canonical typed form."""

    return _canonical([cls.__qualname__, {name: _typed(value) for name, value in values.items()}])


def _seal(cls, values: dict):
    payload = _content(cls, values)
    return cls(identity=hashlib.sha256(payload.encode("utf-8")).hexdigest(), **values), payload


def _unseal(cls, identity: str, payload: str):
    try:
        node = json.loads(payload)
    except ValueError as exc:
        raise VarshaRecordError("a stored record is not JSON") from exc
    if type(node) is not list or len(node) != 2 or node[0] != cls.__qualname__:
        raise VarshaRecordError(f"a stored record is not a {cls.__qualname__}")
    values = _untyped(node)
    record, again = _seal(cls, values)
    if again != payload or record.identity != identity:
        raise VarshaRecordError(f"a stored {cls.__qualname__} is not its own canonical content")
    return record


def _require_identity(name: str, value) -> str:
    if type(value) is not str or _IDENTITY.fullmatch(value) is None:
        raise VarshaRecordError(f"{name} must be a record identity: 64 lower-case hexadecimal digits")
    return value


# ---------------------------------------------------------------------------------------------------------- binding


def _natal_instant(origin) -> tuple:
    match = _LOCAL.fullmatch(origin.local_datetime) if type(origin.local_datetime) is str else None
    if match is None:
        raise VarshaRecordError("the chart's local time is not a whole-second YYYY-MM-DDTHH:MM:SS (ADR-0150 D18)")
    if type(origin.precision) is not str or origin.precision not in PRECISION_HALF_WIDTH:
        raise VarshaRecordError(f"the chart's precision {origin.precision!r} has no declared half-width")
    year, month, day, hour, minute, second = (int(part) for part in match.groups())
    if (origin.precision == "minute" and second != 0) or (origin.precision == "hour" and (minute, second) != (0, 0)):
        raise VarshaRecordError(f"the chart's local time is not written at its stated precision {origin.precision!r}")
    instants = []
    for fold in (0, 1):
        data = BirthData(year, month, day, hour, minute, float(second), origin.latitude, origin.longitude,
                         origin.timezone, fold=fold)
        try:
            validate_birth_data(data)
        except ValidationError as exc:
            raise VarshaRecordError(f"the chart's birth input is refused: {exc}") from exc
        instants.append(_julian_day(utc_datetime(data)))
    if instants[0] != instants[1]:
        raise VarshaRecordError("the chart's local time is ambiguous (it occurs twice); refused, never guessed")
    return instants[0], PRECISION_HALF_WIDTH[origin.precision]


def _derive_binding(entities: EntityStore, entity, revision, chart_label) -> tuple:
    """The binding the bound H0 revision gives, and its payload. Every read and issuance compares against this."""

    if type(entities) is not EntityStore:
        raise VarshaRecordError("a binding is read from an H0 EntityStore")
    if type(entity) is not EntityId:
        raise VarshaRecordError("a binding names an ENT entity")
    if type(revision) is not int or revision < 1:
        raise VarshaRecordError("a binding names a revision: an integer from 1")
    if type(chart_label) is not str or not chart_label:
        raise VarshaRecordError("a binding names a chart label")
    try:
        history = entities.history(entity)
    except StoreError as exc:
        raise VarshaRecordError(f"no such H0 entity: {entity}") from exc
    except (ValueError, KeyError, TypeError) as exc:
        raise VarshaRecordError(f"the H0 record of {entity} does not read back: {exc}") from exc
    if revision > len(history):
        raise VarshaRecordError(f"{entity} has no revision {revision}")
    subject = history[revision - 1][1]
    if subject.parent is not None:
        raise VarshaRecordError(f"{entity} derives from another entity; V1 binds a root natal subject only")
    charts = [chart for chart in subject.charts if chart.label == chart_label]
    if len(charts) != 1:
        raise VarshaRecordError(f"{chart_label!r} is not one chart of {entity} at revision {revision}")
    chart = charts[0]
    origin = chart.origin
    natal_jd, half_width = _natal_instant(origin)
    latitude, longitude = float(origin.latitude), float(origin.longitude)
    if not -LATITUDE_LIMIT <= latitude <= LATITUDE_LIMIT:
        raise VarshaRecordError(f"latitude {latitude} is outside the P1 domain of +-{LATITUDE_LIMIT} degrees")
    try:
        parent = natal_parent(natal_jd, latitude, longitude)
    except SolarReturnError as exc:
        raise VarshaRecordError(f"SOLAR_RETURN_V1 refused the natal parent: {exc}") from exc
    return _seal(ParentBinding, {
        "entity": entity.value, "revision": revision, "chart_label": chart_label,
        "parent_profile": PARASHARI_LAHIRI.name, "local_datetime": origin.local_datetime, "timezone": origin.timezone,
        "natal_julian_day": natal_jd, "natal_latitude": latitude, "natal_longitude": longitude,
        "precision": origin.precision, "half_width_seconds": half_width,
        "origin_certainty": chart.origin_certainty.value, "parent_identity": parent.identity,
        "binding_version": BINDING_VERSION})


def bind(store: VarshaphalStore, entities: EntityStore, entity: EntityId, revision: int, chart_label: str) -> ParentBinding:
    """Write (or find, byte-identical) the binding of one H0 natal chart at one revision. Before any annual issuance."""

    if type(store) is not VarshaphalStore:
        raise VarshaRecordError("a binding is written to a VarshaphalStore")
    binding, payload = _derive_binding(entities, entity, revision, chart_label)
    store._put_binding(binding.identity, binding.entity, binding.revision, binding.chart_label, binding.parent_profile,
                       payload)
    return binding


def _load_binding(store: VarshaphalStore, entities: EntityStore, identity) -> ParentBinding:
    """A stored binding, re-derived from its H0 revision and found identical in every field."""

    if type(store) is not VarshaphalStore:
        raise VarshaRecordError("a binding is read from a VarshaphalStore")
    identity = _require_identity("binding", identity)
    stored = _unseal(ParentBinding, identity, store._binding_payload(identity))
    derived, _payload = _derive_binding(entities, _entity_id(stored.entity), stored.revision, stored.chart_label)
    differing = [field.name for field in fields(ParentBinding)
                 if _canonical(_typed(stored.__getattribute__(field.name))) !=
                 _canonical(_typed(derived.__getattribute__(field.name)))]
    if differing:
        differing = [name for name in differing if name != "identity"] or differing
        raise VarshaRecordError(f"the binding differs from its H0 record in: {', '.join(differing)}")
    return derived


def _entity_id(value) -> EntityId:
    try:
        return EntityId(value)
    except (TypeError, ValueError) as exc:
        raise VarshaRecordError(f"a binding names no ENT entity: {value!r}") from exc


# -------------------------------------------------------------------------------------------------------- stability


def _wrap(delta: float) -> float:
    return (delta + 180.0) % 360.0 - 180.0


def _width(quantity: str) -> float:
    return 180.0 if quantity == "delta" else 30.0


def _category(quantity: str, value: float):
    index = int(math.floor(value / _width(quantity))) % (2 if quantity == "delta" else 12)
    return ("night", "day")[index] if quantity == "delta" else index


def _distance(quantity: str, value: float) -> float:
    rest = value % _width(quantity)
    return min(rest, _width(quantity) - rest)


def _bound(quantity: str) -> float:
    if quantity == "delta":
        return RATE_BOUNDS["Sun"] + RATE_BOUNDS["ascendant"]
    if quantity == "natal_ascendant":
        return RATE_BOUNDS["ascendant"]
    return RATE_BOUNDS[quantity]


def _reachable(quantity: str, value: float, span: float) -> tuple:
    width = _width(quantity)
    low, high = value - ETA - span, value + ETA + span
    if high - low >= 360.0:
        return tuple(sorted({_category(quantity, width * k + width / 2.0) for k in range(int(360.0 / width))}))
    found = set()
    k = math.floor(low / width)
    while k * width <= high:
        found.add(_category(quantity, k * width + width / 2.0))
        k += 1
    return tuple(sorted(found))


class _Exhausted(Exception):
    """The evaluation budget of one partition is spent."""


def _partition(evaluate, quantities: tuple, start: float, end: float) -> tuple:
    """Cells and boundary intervals of [start, end] for every quantity, by the rate-bound proof (ADR-0150 s3.4).

    Returns (segments, failed): segments in order, each ("cell", lo, hi, {q: category}) or ("boundary", lo, hi,
    {q: category}, {q: reachable}); failed maps a quantity whose bound was contradicted to the reason."""

    memo, failed, segments = {}, {}, []

    def at(x):
        if x not in memo:
            if len(memo) >= MAX_EVALUATIONS:
                raise _Exhausted
            values, speeds = evaluate(x)
            for quantity, speed in speeds.items():
                if quantity in quantities and not abs(speed) <= _bound(quantity):
                    failed.setdefault(quantity, f"the speed of {quantity} exceeds its rate bound")
            memo[x] = values
        return memo[x]

    def visit(lo, hi, known, pending):
        va, vb = at(lo), at(hi)
        still = []
        for quantity in pending:
            if quantity in failed or (quantity == "delta" and ({"Sun", "ascendant"} & set(failed))):
                continue
            xa, xb, bound = va[quantity], vb[quantity], _bound(quantity)
            if not abs(_wrap(xb - xa)) <= bound * (hi - lo) + 2.0 * ETA:
                failed.setdefault(quantity, f"{quantity} moved faster than its rate bound")
                continue
            da, db = _distance(quantity, xa), _distance(quantity, xb)
            if _category(quantity, xa) == _category(quantity, xb) and da > ETA and db > ETA and \
                    bound * (hi - lo) < (da - ETA) + (db - ETA):
                known[quantity] = _category(quantity, xa)
            else:
                still.append(quantity)
        if not still:
            segments.append(("cell", lo, hi, dict(known)))
            return
        middle = lo + (hi - lo) / 2.0
        if hi - lo <= W_MIN or not lo < middle < hi:
            reach = {quantity: _reachable(quantity, va[quantity], _bound(quantity) * (hi - lo)) for quantity in still}
            segments.append(("boundary", lo, hi, dict(known), reach))
            return
        visit(lo, middle, dict(known), tuple(still))
        visit(middle, hi, dict(known), tuple(still))

    try:
        visit(start, end, {}, quantities)
    except _Exhausted:
        return None, {quantity: "the evaluation budget is exhausted" for quantity in quantities}
    for quantity in quantities:
        if quantity == "delta" and ({"Sun", "ascendant"} & set(failed)):
            failed.setdefault("delta", "a quantity it depends on failed its rate bound")
    return tuple(segments), failed


def _merge(segments: tuple) -> list:
    cells = []
    for segment in segments:
        if segment[0] != "cell":
            continue
        if cells and cells[-1][1] == segment[1] and cells[-1][2] == segment[3]:
            cells[-1][1] = segment[2]
        else:
            cells.append([segment[1], segment[2], segment[3]])
    return cells


def _sets(segments: tuple, quantity: str, attained_window) -> tuple:
    possible, attained = set(), set()
    for segment in segments:
        known = segment[3]
        if segment[0] == "cell":
            possible.add(known[quantity])
            if attained_window is None or (segment[1] < attained_window[1] and segment[2] > attained_window[0]):
                attained.add(known[quantity])
        elif quantity in known:
            possible.add(known[quantity])
        else:
            possible.update(segment[4][quantity])
    return possible, attained


def _state(output: str, possible: set, attained: set, reason: str | None) -> OutputState:
    if reason is not None:
        return OutputState(output, "UNKNOWN", tuple(sorted(attained)), tuple(sorted(possible)), reason)
    if len(possible) == 1:
        return OutputState(output, "STABLE", tuple(possible), tuple(possible), "")
    if possible == attained:
        return OutputState(output, "UNSTABLE", tuple(sorted(attained)), tuple(sorted(possible)), "")
    return OutputState(output, "UNKNOWN", tuple(sorted(attained)), tuple(sorted(possible)),
                       "a possible value is not proved attained by any birth in the interval")


_ANNUAL = PLANETS + ("ascendant", "delta")
_OUTPUT_OF = {"ascendant": "varsha_lagna", "delta": "day_night", **{planet: f"sign.{planet}" for planet in PLANETS}}


def _annual_values(julian_day: float, latitude: float, longitude: float) -> tuple:
    snapshot = astronomy_snapshot(julian_day, latitude, longitude, PARASHARI_LAHIRI)
    values = {planet: snapshot.sidereal_planets[planet].longitude for planet in PLANETS}
    values["ascendant"] = snapshot.houses.ascendant
    values["delta"] = (values["Sun"] - values["ascendant"]) % 360.0
    speeds = {planet: snapshot.sidereal_planets[planet].speed_longitude for planet in PLANETS}
    return values, speeds


def _natal_values(julian_day: float, latitude: float, longitude: float) -> tuple:
    return {"natal_ascendant": astronomy_snapshot(julian_day, latitude, longitude, PARASHARI_LAHIRI).houses.ascendant}, {}


def _muntha(natal_sign: int, completed_years: int) -> int:
    return (natal_sign + completed_years) % 12


def _stability(binding: ParentBinding, completed_years: int, first) -> tuple:
    """The ten output states and the joint cells (ADR-0150 s3.4, s3.5)."""

    latitude, longitude = binding.natal_latitude, binding.natal_longitude
    low, high = first.return_interval
    window = (low + 2.0 * TAU, high - 2.0 * TAU)
    annual, annual_failed = _partition(lambda x: _annual_values(x, latitude, longitude), _ANNUAL, low, high)
    natal, natal_failed = _partition(lambda x: _natal_values(x, latitude, longitude), ("natal_ascendant",),
                                     *first.natal_interval)

    states = {}
    for quantity in ("ascendant", "delta") + PLANETS:
        output = _OUTPUT_OF[quantity]
        if annual is None or quantity in annual_failed:
            states[output] = OutputState(output, "UNKNOWN", (), (), annual_failed[quantity])
            continue
        possible, attained = _sets(annual, quantity, window if window[0] < window[1] else (math.inf, -math.inf))
        states[output] = _state(output, possible, attained, None)
    if natal is None or "natal_ascendant" in natal_failed:
        states["muntha"] = OutputState("muntha", "UNKNOWN", (), (), natal_failed["natal_ascendant"])
    else:
        possible, attained = _sets(natal, "natal_ascendant", None)
        states["muntha"] = _state("muntha", {_muntha(sign, completed_years) for sign in possible},
                                  {_muntha(sign, completed_years) for sign in attained}, None)

    cells = ()
    if annual is not None and natal is not None and not annual_failed and not natal_failed:
        enclosures = {}

        def enclosure(t):
            if t not in enclosures:
                try:
                    parent = natal_parent(t, latitude, longitude)
                    enclosures[t] = solar_return(parent, completed_years, 0.0, binding.origin_certainty).return_interval
                except SolarReturnError as exc:
                    raise VarshaRecordError(f"SOLAR_RETURN_V1 refused a birth inside the natal interval: {exc}") from exc
            return enclosures[t]

        muntha_cells = [(enclosure(lo)[1], enclosure(hi)[0], _muntha(known["natal_ascendant"], completed_years))
                        for lo, hi, known in _merge(natal)]
        joint = []
        for lo, hi, known in _merge(annual):
            for m_lo, m_hi, muntha in muntha_cells:
                start, end = max(lo, m_lo, window[0]), min(hi, m_hi, window[1])
                if start < end:
                    values = {"muntha": muntha, **{_OUTPUT_OF[q]: known[q] for q in _ANNUAL}}
                    joint.append(Cell(start, end, tuple((output, values[output]) for output in OUTPUTS)))
        cells = tuple(joint)
    return tuple(states[output] for output in OUTPUTS), cells


def _at_recorded_birth(natal_ascendant: float, annual: dict, completed_years: int) -> tuple:
    found = {"muntha": None if _distance("natal_ascendant", natal_ascendant) <= ETA else
             _muntha(_category("natal_ascendant", natal_ascendant), completed_years)}
    for quantity in _ANNUAL:
        value = annual[quantity]
        found[_OUTPUT_OF[quantity]] = None if _distance(quantity, value) <= ETA else _category(quantity, value)
    return tuple((output, found[output]) for output in OUTPUTS)


# --------------------------------------------------------------------------------------------------------- issuance


def issue(store: VarshaphalStore, entities: EntityStore, binding: str, completed_years: int,
          profile: VarshaphalProfile) -> AnnualBase:
    """Issue (or reproduce, byte-identical) the annual base record of a binding and a completed year."""

    if profile is not VARSHAPHAL_TAJIKA:
        raise VarshaRecordError("the profile must be the certified VARSHAPHAL_TAJIKA")
    if type(completed_years) is not int or not MIN_COMPLETED_YEARS <= completed_years <= MAX_COMPLETED_YEARS:
        raise VarshaRecordError("completed_years must be an integer from 1 to 119")
    bound = _load_binding(store, entities, binding)
    try:
        parent = natal_parent(bound.natal_julian_day, bound.natal_latitude, bound.natal_longitude)
        if parent.identity != bound.parent_identity:
            raise VarshaRecordError("the recomputed parent's identity differs from the bound one")
        first = solar_return(parent, completed_years, bound.half_width_seconds, bound.origin_certainty)
        second = solar_return(parent, completed_years + 1, bound.half_width_seconds, bound.origin_certainty)
    except SolarReturnError as exc:
        raise VarshaRecordError(f"SOLAR_RETURN_V1 refused: {exc}") from exc
    if first.parent_identity != bound.parent_identity or second.parent_identity != bound.parent_identity:
        raise VarshaRecordError("a return does not carry the bound parent's identity")
    annual, _speeds = _annual_values(first.julian_day, bound.natal_latitude, bound.natal_longitude)
    snapshot = astronomy_snapshot(first.julian_day, bound.natal_latitude, bound.natal_longitude, PARASHARI_LAHIRI)
    natal_ascendant = parent.snapshot.houses.ascendant
    states, cells = _stability(bound, completed_years, first)
    base, payload = _seal(AnnualBase, {
        "binding": bound.identity, "entity": bound.entity, "revision": bound.revision, "chart_label": bound.chart_label,
        "parent_profile": bound.parent_profile, "parent_identity": bound.parent_identity,
        "completed_years": completed_years, "varsha_number": completed_years + 1, "profile": profile.name,
        "profile_version": profile.version, "record_version": RECORD_VERSION,
        "half_width_seconds": bound.half_width_seconds, "origin_certainty": bound.origin_certainty,
        "natal_julian_day": bound.natal_julian_day, "natal_interval": tuple(first.natal_interval),
        "natal_ascendant": natal_ascendant, "return_julian_day": first.julian_day,
        "return_interval": tuple(first.return_interval), "next_return_julian_day": second.julian_day,
        "next_return_interval": tuple(second.return_interval),
        "planets": tuple((planet, snapshot.sidereal_planets[planet].longitude,
                          snapshot.sidereal_planets[planet].speed_longitude) for planet in PLANETS),
        "varsha_lagna": snapshot.houses.ascendant,
        "at_recorded_birth": _at_recorded_birth(natal_ascendant, annual, completed_years),
        "states": states, "cells": cells})
    store._put_base(base.identity, base.binding, completed_years, payload)
    return base


def _load_base(store: VarshaphalStore, entities: EntityStore, base) -> tuple:
    if type(store) is not VarshaphalStore:
        raise VarshaRecordError("a base record is read from a VarshaphalStore")
    identity = _require_identity("base", base)
    record = _unseal(AnnualBase, identity, store._base_payload(identity))
    bound = _load_binding(store, entities, record.binding)
    if (record.entity, record.revision, record.chart_label, record.parent_profile, record.parent_identity) != \
            (bound.entity, bound.revision, bound.chart_label, bound.parent_profile, bound.parent_identity):
        raise VarshaRecordError("the base record's lineage differs from its binding's")
    return record, bound


def lineage(store: VarshaphalStore, entities: EntityStore, base: str) -> AnnualLineage:
    """A base record's checked lineage. Refused unless the base, its binding and the bound H0 chart all verify."""

    record, bound = _load_base(store, entities, base)
    return AnnualLineage(base=record.identity, binding=bound.identity, entity=bound.entity, revision=bound.revision,
                         chart_label=bound.chart_label,
                         output_keys=tuple(f"varsha:{record.identity}:{name}" for name in OUTPUTS + ("validity",)))


def superseded(store: VarshaphalStore, entities: EntityStore, base: str) -> bool:
    """True when the bound H0 entity has a revision later than the bound one. Nothing is written."""

    record, _bound = _load_base(store, entities, base)
    return len(entities.history(_entity_id(record.entity))) > record.revision


def membership(base: AnnualBase, julian_day: float) -> str:
    """Where an instant lies against the year [SR(n), SR(n + 1)). A boundary instant is never assigned to a year."""

    if type(base) is not AnnualBase:
        raise VarshaRecordError("membership is read from an AnnualBase")
    if type(julian_day) is not float or not math.isfinite(julian_day):
        raise VarshaRecordError("the instant must be a finite float Julian Day")
    (a_n, b_n), (a_next, b_next) = base.return_interval, base.next_return_interval
    if julian_day < a_n:
        return "before"
    if julian_day <= b_n:
        return "boundary_start"
    if julian_day < a_next:
        return "in_year"
    if julian_day <= b_next:
        return "boundary_end"
    return "after"
