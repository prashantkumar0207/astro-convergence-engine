"""SAHAM_V1 CERTIFICATION RUNNER (ADR-0159 s9: the table, the add-one rule with R-b, the enclosures, S1 to S10, NC1 to NC14 and
MU1 to MU36 frozen at 461d2ea before this file existed; ADR-0159 s11, P6-B1: S6 enforces s9.4's state contract per saham,
with NC15 to NC17; ADR-0159 s12: UNKNOWN's unboundedness and every branch radius are s9.4's construction recomputed
exactly, not an upper bound, with NC18).

Regenerates certification/SAHAM_V1_certification.json FROM SCRATCH on every run; the stored JSON is never accepted as proof. The
expected values come from the independent validator, run as its own process with the engine never imported (S1(b)'s digests, the
holdout and the constructed births X1 to X3); S6(a)'s boxes and samples are the validator's, evaluated by its own functions. Every
gate check takes the module under test as an argument, so the negative controls (S9) and the mutation runner
(reports/saham_v1/mutations.py) run the same checks against substituted copies. Synthetic only. Exit 0 = PASS, 3 = FAIL.
"""

import ast
import dataclasses
import hashlib
import inspect
import itertools
import json
import random
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import types
from datetime import date
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import certification_support as support  # noqa: E402

import swisseph as swe  # noqa: E402

import validate_saham_holdout as independent  # noqa: E402
from engine.evidence.entity import (  # noqa: E402
    ChartCandidate, DataClass, EntityKind, OriginCertainty, OriginMoment, Person, RecordProvenance, Shape)
from engine.evidence.store import EntityStore  # noqa: E402
from engine.varshaphal import record  # noqa: E402
from engine.varshaphal import saham as sh  # noqa: E402
from engine.varshaphal import tajika_dignity as dignity  # noqa: E402
from engine.varshaphal.record import VARSHAPHAL_TAJIKA, bind, issue  # noqa: E402
from engine.varshaphal.store import VarshaphalStore  # noqa: E402

F = Fraction
BIRTHS = 24
CONSTRUCTED = ("X1", "X2", "X3")
#: ADR-0159 s9.7: set before the holdout, not tuned to it.
CLEAR_MARGIN = 0.01
MIN_STABLE = F(3, 4)
FLOOR_OUTPUTS = 720
MIN_MUTANTS = 30
S1_CHUNK = independent.S1_CHUNK
MODULE = ROOT / "engine" / "varshaphal" / "saham.py"
TESTS = ROOT / "engine" / "tests" / "test_saham.py"
OUT = ROOT / "reports" / "saham_v1"
FREEZE = OUT / "freeze.json"
DERIVE = OUT / "derive_freeze.py"
MUTATIONS = OUT / "mutations.json"
MUTATION_RUNNER = OUT / "mutations.py"
#: ADR-0159 s9 (461d2ea).
FREEZE_SHA256 = "e044687045d4ea45ac2f961e30a8d0796ebbf1f91b22a82332ab1114fa9b283b"
DERIVE_SHA256 = "2876e8adce5ef20e78f942e3938094b4922ce59364b6dc7d3c0a371be85b447d"
EXCLUDED_NUMBERS = (25, 26, 27, 34, 50)
#: ADR-0159 s9.6 S5: refused with a message other than D11's.
OTHER_REFUSED = (0, 51, -1, True, 8.0, "8")
D11_MESSAGE = "excluded by D11"
#: ADR-0159 s9.6 S6(d): the sahams whose formula is the same by day and by night and reads no nested saham.
DAY_NIGHT_FREE = (9, 14, 18, 23, 28, 30, 32, 35, 40, 49)

PUBLIC_CLASSES = {"SahamError", "Evaluation", "SahamValue", "Branch", "SahamState", "SahamComponent"}
PUBLIC_FUNCTIONS = {"formula": ("number", "day_night", "lagna_sign", "sun_sign", "moon_sign"),
                    "saham_value": ("minuend", "subtrahend", "addend", "structural"),
                    "saham": ("number", "positions", "day_night"), "evaluate": ("positions", "day_night"),
                    "enclose": ("centers", "radii", "day_nights", "lagna_signs", "sun_signs", "moon_signs"),
                    "issue_component": ("store", "entities", "base"), "component_payload": ("component",)}
ALLOWED_ENGINE_IMPORTS = {"engine.varshaphal", "engine.varshaphal.record"}
#: ADR-0159 s9.5: the module's text names none of P2 to P5's modules, and computes no house or cusp.
FORBIDDEN_TEXT = ("tajika_dignity", "tajika_aspect", "varshesh", "mudda_dasha", "cusp", ".houses", "houses_ex", "bhava",
                  "swisseph")
COMPONENT_FIELDS = {"type", "base", "capability", "version", "profile", "choices", "variants", "excluded", "radii", "states",
                    "at_recorded_birth"}
CHOICE_KEYS = ("formulas", "add_one", "scope", "houses", "saham_44", "structural", "endpoint", "degenerate", "nested", "signs",
               "enclosure")

#: S10: git blobs at main ed05464 (P5's merge) of the files not in the chain below: P5's own files and P1's certifier (unpinned by
#: P5 while its s5.7 amended it). P1 to P4, SOLAR_RETURN_V1, VIMSHOTTARI_V1, the crossing kernel, the astronomy layer and the
#: CONVERGENCE and evidence files come through P5's, P4's, P3's and P2's own pin sets, read from their certifiers (each pinned here
#: or in the chain), so the lists cannot drift apart. Every chained pin was checked equal to its ed05464 blob when this was set.
PINS = {
    "engine/tests/test_mudda_dasha.py": "f2413aff9708368976c4cb20729a9ec60f4c714c",
    "engine/varshaphal/mudda_dasha.py": "0f819207e4b44f0db6f32bb59c940b6467c77a1a",
    "reports/mudda_dasha_v1/baseline.json": "3698e313988ce9632fa587d9748c4f53e2c47250",
    "reports/mudda_dasha_v1/derive_freeze.py": "1cd17bf3e05b5eec4d44e39d5436fd82a1d66412",
    "reports/mudda_dasha_v1/freeze.json": "a454634d7d435a992febd8ac0fa854def651b67c",
    "reports/mudda_dasha_v1/mutations.json": "3123deff3c5b4f3ee7ed09d73750e338e84a5fc6",
    "reports/mudda_dasha_v1/mutations.py": "b0d375a78c916508b4a58cf3e81c4b9d1c614a92",
    "scripts/certify_mudda_dasha.py": "6203c605bfa1c2562133ffaaef16beff18bc5a21",
    "scripts/certify_varsha_record.py": "cf643c164a2374dae56abc4ef49ab8ac9681cae2",
    "validate_mudda_dasha_holdout.py": "935d39ccfb5304e25312b2ecd4ce92d0dcd5611a",
}
PINS_COMMIT = "ed05464748a0981b9efcb5f667b56ff00c48e5db"
PROVENANCE = RecordProvenance(source="synthetic certifier fixture", method="constructed", schema_version="h1-v2")


def fail(message):
    print("SAHAM_V1 CERTIFICATION FAIL:", message)
    sys.exit(3)


def require(name, failures):
    if failures:
        fail(f"{name}: {len(failures)} failures; first {failures[:4]}")


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def literal(path, name):
    tree = ast.parse((ROOT / path).read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            return ast.literal_eval(node.value)
    fail(f"S10: {name} not found in {path}")
    return None


def arc(x, y):
    gap = (F(x) - F(y)) % 360
    return min(gap, 360 - gap)


# ----------------------------------------------------------------------------------------------------------- fixtures


def chart(when, latitude, longitude, precision="second", certainty="reported"):
    return ChartCandidate(label="natal", origin=OriginMoment(local_datetime=when, timezone="UTC",
                                                          timezone_source="synthetic fixture", latitude=latitude,
                                                          longitude=longitude, precision=precision),
                          origin_certainty=OriginCertainty(certainty), provenance=PROVENANCE)


def person(*charts):
    return Person(kind=EntityKind.PERSON, shape=Shape.ORIGIN, charts=charts, applicable_domains=("synthetic",),
                  applicable_systems=("parashari",), provenance=PROVENANCE, data_class=DataClass.SYNTHETIC)


class Fixture:
    """A fresh H0 store and VARSHAPHAL store in a temporary folder."""

    def __init__(self):
        self.folder = tempfile.TemporaryDirectory(prefix="saham_")
        path = Path(self.folder.name)
        self.entities = EntityStore(path / "h0.sqlite")
        self.store = VarshaphalStore(path / "varshaphal.sqlite")

    def close(self):
        self.store.close()
        self.entities.close()
        self.folder.cleanup()


def issued(fixture, item):
    owner = fixture.entities.persist(person(chart(item["local"], item["latitude"], item["longitude"], item["precision"],
                                                  item["certainty"])))
    binding = bind(fixture.store, fixture.entities, owner, 1, "natal")
    return owner, issue(fixture.store, fixture.entities, binding.identity, item["years"], VARSHAPHAL_TAJIKA)


def row_counts(store):
    raw = sqlite3.connect(f"file:{store.path}?mode=ro", uri=True)
    try:
        tables = [r[0] for r in raw.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
        return {t: raw.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0] for t in tables}  # noqa: S608 - own schema
    finally:
        raw.close()


def refusal_fixture(item):
    """S7: a held base, a relabelled coherent forgery, a tampered stored base, a superseded base, an identity with no stored record
    and a sealed AnnualBase object never stored, in their own stores."""

    fx = Fixture()
    _owner, base = issued(fx, item)
    held = record._load_base(fx.store, fx.entities, base.identity)[0]
    values = {field.name: getattr(held, field.name) for field in dataclasses.fields(held) if field.name != "identity"}
    other = fx.entities.persist(person(chart(item["local"], item["latitude"], item["longitude"]))).value
    years = item["years"] % 119 + 1
    values.update(completed_years=years, varsha_number=years + 1, entity=other)
    relabelled, payload = record._seal(record.AnnualBase, values)
    fx.store._put_base(relabelled.identity, relabelled.binding, years, payload)
    handbuilt, _payload = record._seal(record.AnnualBase, dict(values, completed_years=held.completed_years,
                                                               varsha_number=held.varsha_number))
    _owner2, tampered = issued(fx, dict(item, latitude=item["latitude"] / 2.0))
    owner3, superseded_base = issued(fx, dict(item, latitude=item["latitude"] / 3.0))
    fx.entities.append_revision(owner3, person(chart(item["local"], item["latitude"] / 3.0, item["longitude"] + 1.0)),
                                "synthetic correction")
    raw = sqlite3.connect(str(fx.store.path), isolation_level=None)
    raw.execute("DROP TRIGGER bases_no_update")
    text = fx.store._base_payload(tampered.identity).replace('"VARSHA_RECORD_V1"', '"VARSHA_RECORD_V9"')
    raw.execute("UPDATE annual_bases SET payload = ? WHERE identity = ?", (text, tampered.identity))
    raw.close()
    stray = hashlib.sha256(b"a hand-built base with no stored record behind it").hexdigest()
    return {"fixture": fx, "base": base.identity, "held": held, "handbuilt": handbuilt, "relabelled": relabelled.identity,
            "tampered": tampered.identity, "superseded": superseded_base.identity, "stray": stray}


# ---------------------------------------------------------------------------------------------------------- variants

_COUNTER = itertools.count()
SOURCE = MODULE.read_text(encoding="utf-8")


def variant(replacements=(), source=None):
    """A copy of the module under certification, with exact source replacements."""

    text = SOURCE if source is None else source
    for old, new in replacements:
        if text.count(old) != 1:
            raise RuntimeError(f"a substitution's anchor is not unique in the module: {old[:70]!r}")
        text = text.replace(old, new)
    name = f"saham_variant_{next(_COUNTER)}"
    module = types.ModuleType(name)
    module.__file__ = str(MODULE)
    sys.modules[name] = module
    exec(compile(text, f"<{name}>", "exec"), module.__dict__)  # noqa: S102 - the module's own text, substituted
    module.__source_text__ = text
    return module


def source_of(mod):
    return getattr(mod, "__source_text__", None) or MODULE.read_text(encoding="utf-8")


# ----------------------------------------------------------------------------------------------------------- context


def references():
    result = subprocess.run([sys.executable, str(ROOT / "validate_saham_holdout.py"), "--references"],
                            capture_output=True, text=True)
    if result.returncode != 0:
        fail(f"the validator's reference run failed: {result.stderr[-400:]}")
    data = json.loads(result.stdout)
    results = data["results"]
    if data["engine_imported"] is not False or data["seed"] != independent.SEED or len(results["births"]) != BIRTHS or \
            tuple(item["label"] for item in results["constructed"]) != CONSTRUCTED or \
            results["s1"]["charts"] != independent.S1_CHARTS or len(results["s1"]["chunks"]) != independent.S1_CHARTS // S1_CHUNK:
        fail("the references were not produced apart from the engine, from the frozen seed, in full")
    return results


def resolved_formulas():
    """The validator's resolved formula, in the freeze's notation, for every saham, day or night and lagna, Sun and Moon sign; and,
    per saham and day or night, the sign categories its formula reads (those whose change can change it)."""

    formula_of, depends = {}, {}
    for number in independent.IN_SCOPE:
        for night in sh_day_night():
            for a, b, c in itertools.product(range(12), repeat=3):
                formula_of[(number, night, a, b, c)] = tuple(independent.freeze_name(w)
                                                              for w in independent.resolve(number, night, a, b, c))
            reads = set()
            for position, k in enumerate(CATEGORIES):
                for fixed in itertools.product(range(12), repeat=2):
                    seen = {formula_of[(number, night, *fixed[:position], x, *fixed[position:])] for x in range(12)}
                    if len(seen) > 1:
                        reads.add(k)
                        break
            depends[(number, night)] = frozenset(reads)
    return formula_of, depends


def sh_day_night():
    return ("day", "night")


class Context:
    """The references, the boxes and their samples' expected values, the issued bases and the refusal fixture: built once, before
    any engine output is compared, and shared by the gates, the negative controls and the mutation runner."""

    def __init__(self):
        swe.set_ephe_path(str(ROOT))
        for path, digest in ((FREEZE, FREEZE_SHA256), (DERIVE, DERIVE_SHA256)):
            if sha256(path) != digest:
                fail(f"{path.relative_to(ROOT).as_posix()} does not hash to its recorded value")
        self.freeze = json.loads(FREEZE.read_text(encoding="utf-8"))
        self.refs = references()
        self.s1 = list(independent.s1_charts())
        self.boxes = [(k, centers, radii, nights, signs, [(pos, night, independent.values_at(pos, night)) for pos, night in samples])
                      for k, centers, radii, nights, signs, samples in independent.s6_boxes()]
        self.formula_of, self.depends = resolved_formulas()
        self.fx = Fixture()
        self.bases = {"holdout": [(item, issued(self.fx, item)[1]) for item in self.refs["births"]],
                      "constructed": [(item, issued(self.fx, item)[1]) for item in self.refs["constructed"]]}
        self.refusals = refusal_fixture(self.refs["births"][0])
        self.cache = {}
        self.first_only = False

    def close(self):
        self.fx.close()
        self.refusals["fixture"].close()


def components(ctx, group):
    """(item, base, component) for a group, issued by the module under test (cached per module)."""

    key = (id(sh), group)
    if key not in ctx.cache:
        ctx.cache[key] = [(item, base, sh.issue_component(ctx.fx.store, ctx.fx.entities, base.identity))
                          for item, base in ctx.bases[group]]
    return ctx.cache[key]


def stop(ctx, found):
    return bool(found) and ctx.first_only


def freeze_formula(ctx, number, night, lagna, sun, moon):
    """The freeze's own resolution of a formula (a third route, beside the module's and the validator's)."""

    row = ctx.freeze["formulas"][str(number)]
    lords = ctx.freeze["sign_lords"]
    exception = row.get("exception")
    if exception and lords[lagna] == exception["if_lagna_lord"]:
        return tuple(exception["formula"])
    named = {"LagnaLord": lords[lagna], "LordOfSunSign": lords[sun], "LordOfMoonSign": lords[moon]}
    return tuple(named.get(term, term) for term in row[night])


# ------------------------------------------------------------------------------------------------------- gate checks


def check_s1a(ctx):
    """S1(a): the module's table, exceptions, fixed points, exclusions and lords equal freeze.json, and so does the validator's
    independent table (the CEO's transcription, read by its own parser), every term of all 50."""

    found = []
    fz = ctx.freeze
    excluded = sorted(int(n) for n, row in fz["formulas"].items() if row["excluded"])
    if sorted(sh.EXCLUDED) != excluded or tuple(excluded) != EXCLUDED_NUMBERS or list(independent.EXCLUDED) != excluded:
        found.append(f"S1(a) the excluded numbers: module {sorted(sh.EXCLUDED)}, freeze {excluded}")
    if list(sh.SAHAMS) != fz["in_scope"] or list(independent.IN_SCOPE) != fz["in_scope"]:
        found.append("S1(a) the 45 differ")
    for text, row in sorted(fz["formulas"].items(), key=lambda kv: int(kv[0])):
        n = int(text)
        mine = [[independent.freeze_name(w) for w in independent.TRANSCRIPTION[n][night]] for night in ("day", "night")]
        if mine != [row["day"], row["night"]]:
            found.append(f"S1(a) saham {n}: the validator's transcription differs from the freeze")
        if row["excluded"]:
            if n in sh.FORMULAS:
                found.append(f"S1(a) saham {n} is excluded but has a formula")
            continue
        if sh.FORMULAS.get(n) != (tuple(row["day"]), tuple(row["night"])):
            found.append(f"S1(a) saham {n}: the module's formula differs from the freeze")
        if sh.NAMES.get(n) != row["name"]:
            found.append(f"S1(a) saham {n}: the name differs")
        exception = row.get("exception")
        frozen = None if exception is None else (exception["if_lagna_lord"], tuple(exception["formula"]))
        rule = independent.EXCEPTION_RULES.get(n)
        theirs = None if rule is None else (rule[0].capitalize(), tuple(independent.freeze_name(w) for w in rule[1]))
        if sh.EXCEPTIONS.get(n) != frozen or theirs != frozen:
            found.append(f"S1(a) saham {n}: the exception differs")
    if set(sh.EXCEPTIONS) - {int(n) for n, row in fz["formulas"].items() if row.get("exception")}:
        found.append("S1(a) the module has an exception the freeze does not")
    if {k: F(v) for k, v in fz["fixed_points"].items()} != dict(sh.FIXED_POINTS):
        found.append("S1(a) the fixed points differ")
    for n in independent.IN_SCOPE:
        for night in ("day", "night"):
            for word in independent.TRANSCRIPTION[n][night]:
                point = independent.fixed_point(word)
                if point is not None and F(fz["fixed_points"][independent.freeze_name(word)]) != point:
                    found.append(f"S1(a) the validator's fixed point {word!r} differs")
    if list(sh.LORDS) != fz["sign_lords"] or list(independent.DOMICILE) != fz["sign_lords"]:
        found.append("S1(a) the sign lords differ")
    return found


def check_s1b(ctx):
    """S1(b): `evaluate` equals the validator's evaluator on the 20 000 seeded charts, all 45, values and flags, by digest (whole and
    per 1 000 charts)."""

    found = []
    reference = ctx.refs["s1"]
    whole, chunk = hashlib.sha256(), hashlib.sha256()
    for k, pos, night in ctx.s1:
        for x in sh.evaluate(pos, night):
            line = independent.s1_line(k, x.number, x.values, x.flags).encode()
            whole.update(line)
            chunk.update(line)
        if (k + 1) % S1_CHUNK == 0:
            if chunk.hexdigest() != reference["chunks"][k // S1_CHUNK]:
                found.append(f"S1(b) charts {k + 1 - S1_CHUNK} to {k}: the 45 values or flags differ from the validator's")
                if stop(ctx, found):
                    return found
            chunk = hashlib.sha256()
    if whole.hexdigest() != reference["sha256"]:
        found.append("S1(b) the whole digest differs")
    return found


def check_s2(ctx):
    """S2: K1 to K4 exactly."""

    found = []
    for case in ctx.freeze["known_answers"]:
        positions = {k: F(v) for k, v in case["positions"].items()}
        got = sh.saham(case["saham"], positions, case["day_night"])
        if got.values != (F(case["expected"]),):
            found.append(f"S2 {case['id']}: {[str(v) for v in got.values]}, not {case['expected']}")
    return found


def check_s3(ctx):
    """S3: the 21 boundary cases through saham_value, values and flags exactly; through evaluate, 18 and 45 by day and by night add
    no sign and carry no ENDPOINT, and 31 with the Sun in Leo by day and the Moon in Capricorn by night is structural."""

    found = []
    for case in ctx.freeze["boundary_cases"]:
        got = sh.saham_value(float.fromhex(case["minuend"]), float.fromhex(case["subtrahend"]), float.fromhex(case["addend"]),
                             structural=case["structural"])
        if [independent.fs(v) for v in got.values] != case["values"] or list(got.flags) != case["flags"]:
            found.append(f"S3 {case['id']} ({case['case']}): {[str(v) for v in got.values]} {list(got.flags)}")
    rng = random.Random("ADR-0159 S3")
    for k in range(200):
        pos = {name: F(rng.randrange(720), 2) if k % 2 else F(rng.random() * 360.0) for name in independent.INPUTS}
        if k % 4 == 3:
            pos["Lagna"] = pos["Moon"]
        if k % 8 == 5:
            pos["Mercury"] = pos["Moon"]
        for night in ("day", "night"):
            pos["Sun"] = F(120) + F(rng.random() * 30.0) if night == "day" else pos["Sun"]
            pos["Moon"] = F(270) + F(rng.random() * 30.0) if night == "night" else pos["Moon"]
            got = {x.number: x for x in sh.evaluate(pos, night)}
            one = got[1].values
            expected = {18: {(2 * pos["Lagna"] - pos["Moon"]) % 360},
                        45: {(s if night == "day" else 2 * pos["Mercury"] - s) % 360 for s in one},
                        31: {pos["Saturn"] % 360} if night == "day" else {(2 * pos["Saturn"] - pos["Moon"]) % 360}}
            formulas = {31: ("Saturn", "Sun", "Sun") if night == "day" else ("Saturn", "Moon", "Saturn")}
            for n, values in expected.items():
                x = got[n]
                if set(x.values) != values or "ENDPOINT" in x.flags:
                    found.append(f"S3 chart {k} {night}: saham {n} adds a sign or carries ENDPOINT")
                if n in formulas and x.formula != formulas[n]:
                    found.append(f"S3 chart {k} {night}: saham 31 resolves to {x.formula}")
        if stop(ctx, found):
            return found
    return found


def check_s4(ctx):
    """S4: for every saham, every day or night and every lagna, Sun and Moon sign, `formula` equals the freeze's resolution and the
    validator's; the night formula is the day's exchanged, unchanged, or written (10, 31, 46); 8's and 19's exceptions hold by day
    and by night."""

    found = []
    for n in sh_numbers(ctx):
        row = ctx.freeze["formulas"][str(n)]
        day, night = tuple(row["day"]), tuple(row["night"])
        kind = "always" if night == day else "reversed" if night == (day[1], day[0], day[2]) else "written"
        if kind == "written" and n not in (10, 31, 46):
            found.append(f"S4 saham {n}: a written night formula")
        for lagna, sun, moon in itertools.product(range(12), repeat=3):
            for dn in ("day", "night"):
                got = sh.formula(n, dn, lagna, sun, moon)
                theirs = tuple(independent.freeze_name(w) for w in independent.resolve(n, dn, lagna, sun, moon))
                if got != freeze_formula(ctx, n, dn, lagna, sun, moon) or got != theirs:
                    found.append(f"S4 saham {n} {dn} signs {(lagna, sun, moon)}: {got}")
                    break
            if row.get("exception") and ctx.freeze["sign_lords"][lagna] == row["exception"]["if_lagna_lord"]:
                if not sh.formula(n, "day", lagna, sun, moon) == sh.formula(n, "night", lagna, sun, moon) == \
                        tuple(row["exception"]["formula"]):
                    found.append(f"S4 saham {n}: the exception differs by day and night")
            if stop(ctx, found):
                return found
    return found


def sh_numbers(ctx):
    return [int(n) for n in ctx.freeze["in_scope"]]


def full_positions():
    return {"Sun": F(100), "Moon": F(220), "Mars": F(17), "Mercury": F(95), "Jupiter": F(301), "Venus": F(130),
            "Saturn": F(250), "Lagna": F(250)}


def refused(call, d11):
    try:
        call()
    except sh.SahamError as error:
        return None if (D11_MESSAGE in str(error)) == d11 else f"refused with another message: {error}"
    except Exception as error:  # noqa: BLE001 - any other exception is a wrong refusal
        return f"raised {type(error).__name__}, not SahamError"
    return "not refused"


def check_s5(ctx):
    """S5: each public function that takes a saham's number refuses 25, 26, 27, 34 and 50 with D11's message, and 0, 51, -1, True,
    8.0 and "8" with another; every evaluation, enclosure and component holds exactly the 45; no API takes a house or cusp."""

    found = []
    pos = full_positions()
    for numbers, d11 in ((EXCLUDED_NUMBERS, True), (OTHER_REFUSED, False)):
        for n in numbers:
            for name, call in (("formula", lambda n=n: sh.formula(n, "day", 0, 0, 0)),
                               ("saham", lambda n=n: sh.saham(n, pos, "day"))):
                why = refused(call, d11)
                if why:
                    found.append(f"S5 {name}({n!r}): {why}")
    _k, centers, radii, nights, signs, _samples = ctx.boxes[0]
    for name, call in (("evaluate", lambda: [x.number for x in sh.evaluate(pos, "night")]),
                       ("enclose", lambda: [s.number for s in sh.enclose(centers, radii, nights, signs["Lagna"], signs["Sun"],
                                                                          signs["Moon"])])):
        try:
            if call() != list(sh_numbers(ctx)):
                found.append(f"S5 {name} does not hold exactly the 45")
        except Exception as error:  # noqa: BLE001 - a crash is a failure of this part, recorded beside the others
            found.append(f"S5 {name} raised {type(error).__name__}: {error}")
    for item, _base, component in components(ctx, "holdout")[:3]:
        if [s.number for s in component.states] != list(sh_numbers(ctx)) or \
                [x.number for x in component.at_recorded_birth] != list(sh_numbers(ctx)) or \
                tuple(component.excluded) != EXCLUDED_NUMBERS:
            found.append(f"S5 component {item['index']} does not hold exactly the 45, with the five excluded")
    for name in PUBLIC_FUNCTIONS:
        if any("house" in p or "cusp" in p for p in inspect.signature(getattr(sh, name)).parameters):
            found.append(f"S5 {name} takes a house or cusp input")
    return found


FIXED_WORDS = ("Aries10", "Taurus3", "Cancer15")
CATEGORIES = ("Lagna", "Sun", "Moon")


def formulas_over(ctx, number, night, categories):
    """The validator's resolved formulas for saham `number` by `night` over the possible signs (s9.4); a category with no possible
    sign is varied over all twelve, so the result bounds every formula the saham could read."""

    sets = [sorted(categories[k]) or range(12) for k in CATEGORIES]
    return {ctx.formula_of[(number, night, a, b, c)] for a, b, c in itertools.product(*sets)}


def avoids(x, y):
    """s9.4: whether the surface x = y is strictly avoided by the two enclosures (center, radius); touching counts as crossing."""

    gap = (x[0] - y[0]) % 360
    width = x[1] + y[1]
    return width < gap < 360 - width


def cover_radius(arcs):
    """Half the shortest arc that covers every (center, radius) arc, or 180 when only the whole circle covers them: the covering
    arc can start at some arc's start, and from start s it must reach every arc's far end."""

    starts = [((c - r) % 360, 2 * r) for c, r in arcs]
    length = min(max((s_j - s_i) % 360 + w_j for s_j, w_j in starts) for s_i, _w_i in starts)
    return F(180) if length >= 360 else length / 2


def nested_radius(ctx, number, night, centers, radii, categories):
    """The radius s9.4 gives nested saham `number` by `night` as a term: half the shortest arc covering all its branches (each
    formula, each add-one value its enclosures leave open); None when one of its branches is not narrower than the circle."""

    arcs = []
    for terms in formulas_over(ctx, number, night, categories):
        if any(w in FIXED_WORDS or w.startswith("Saham") for w in terms):
            fail(f"S6: nested saham {number} reads {terms}; s9.4's hull is stated for input terms only")
        ea, eb, ec = ((F(centers[w]), F(radii[w])) for w in terms)
        radius = ea[1] + eb[1] + ec[1]
        if 2 * radius >= 360:
            return None
        raw = (ea[0] - eb[0] + ec[0]) % 360
        if terms[2] in terms[:2]:
            adds = (0,)
        elif avoids(ec, ea) and avoids(ec, eb) and avoids(ea, eb):
            adds = (30 if (ec[0] - eb[0]) % 360 > (ea[0] - eb[0]) % 360 else 0,)
        else:
            adds = (0, 30)
        arcs += [((raw + add) % 360, radius) for add in adds]
    return cover_radius(arcs)


def construction(ctx, number, night, centers, radii, categories):
    """{formula: radius} of saham `number`'s branches by `night` under s9.4's construction, recomputed here: the sum of the term
    radii, a fixed point 0, a nested saham the half-width of the arc covering its own branches (radius None: a nested saham has
    no enclosure)."""

    out = {}
    for terms in formulas_over(ctx, number, night, categories):
        total = F(0)
        for word in terms:
            if word in FIXED_WORDS:
                continue
            inner = nested_radius(ctx, int(word[5:]), night, centers, radii, categories) if word.startswith("Saham") \
                else F(radii[word])
            if inner is None:
                total = None
                break
            total += inner
        out[terms] = total
    return out


def nights_of(number, categories):
    return ("day",) if number in DAY_NIGHT_FREE else tuple(d for d in ("day", "night") if d in categories["day_night"])


def grounds(ctx, number, categories, available, centers, radii, nights=None):
    """(the dependencies of saham `number` that the base cannot bound, whether s9.4's construction for it is unbounded): the
    grounds on which s9.4 allows UNKNOWN, for this saham only (ADR-0159 s11 and s12). Unbounded means the construction itself,
    recomputed exactly, has a branch not narrower than the circle or a nested saham without an enclosure; an upper bound on it
    is not enough (s12)."""

    nights = nights or nights_of(number, categories)
    if not nights:
        return ["day or night has no possible value"], False
    hard = set()
    for night in nights:
        hard.update(f"the {k}'s sign has no possible value" for k in sorted(ctx.depends[(number, night)]) if not categories[k])
        for terms in formulas_over(ctx, number, night, categories):
            for word in terms:
                if word in FIXED_WORDS:
                    continue
                if word.startswith("Saham"):
                    inner, _inner_unbounded = grounds(ctx, int(word[5:]), categories, available, centers, radii, (night,))
                    hard.update(f"saham {word[5:]}: {g}" for g in inner)
                elif word not in available:
                    hard.add(f"{word} has no enclosure")
    if hard:
        return sorted(hard), False
    unbounded = any(r is None or r >= 180 for night in nights
                    for r in construction(ctx, number, night, centers, radii, categories).values())
    return [], unbounded


def check_states(ctx, states, categories, available, centers, radii, label):
    """s9.4's state contract, per saham (ADR-0159 s11 and s12): STABLE exactly one branch, BRANCHED at least two with the
    surfaces that branch it, no reason, every branch a formula of the construction with exactly its radius, in [0, 180); UNKNOWN
    a reason, no branch and no surface, and only on a dependency of that saham the base cannot bound or a construction not
    narrower than the circle; never an enclosure claimed over a dependency the base cannot bound."""

    found = []
    for s in states:
        hard, unbounded = grounds(ctx, s.number, categories, available, centers, radii)
        if s.state == "UNKNOWN":
            if not s.reason or s.branches or s.surfaces:
                found.append(f"{label}: saham {s.number} UNKNOWN without a reason, or with a branch or surface")
            if not hard and not unbounded:
                found.append(f"{label}: saham {s.number} UNKNOWN although every dependency is bounded and its construction is "
                             f"narrower than the circle")
            continue
        if s.state not in ("STABLE", "BRANCHED"):
            found.append(f"{label}: saham {s.number} has the state {s.state!r}")
            continue
        n = len(s.branches)
        if s.reason or (s.state == "STABLE" and n != 1) or (s.state == "BRANCHED" and (n < 2 or not s.surfaces)):
            found.append(f"{label}: saham {s.number} {s.state} with {n} branch(es), surfaces {list(s.surfaces)}, reason "
                         f"{s.reason!r}")
        if hard:
            found.append(f"{label}: saham {s.number} {s.state} although {hard[0]}")
            continue
        if unbounded:
            found.append(f"{label}: saham {s.number} {s.state} although its construction is not narrower than the circle")
            continue
        built = {night: construction(ctx, s.number, night, centers, radii, categories)
                 for night in nights_of(s.number, categories)}
        for b in s.branches:
            terms = (b.minuend, b.subtrahend, b.addend)
            wanted = {built.get("day" if s.number in DAY_NIGHT_FREE else d, {}).get(terms) for d in b.day_night}
            if not 0 <= b.radius < 180 or not 0 <= b.center < 360:
                found.append(f"{label}: saham {s.number} {s.state} branch center {b.center}, radius {b.radius} outside "
                             f"[0, 360) and [0, 180)")
            elif not b.day_night or wanted != {b.radius}:
                found.append(f"{label}: saham {s.number} branch {terms} {list(b.day_night)} radius {b.radius}, not s9.4's "
                             f"construction ({sorted(str(w) for w in wanted)})")
    return found


def base_context(base):
    """(categories, available, centers) from the P1 base: the possible sets of day or night and of the Lagna's, the Sun's and the
    Moon's signs; the inputs whose position the base bounds; the positions at the return moment."""

    states = {s.output: s for s in base.states}
    categories = {"day_night": set(states["day_night"].possible), "Lagna": set(states["varsha_lagna"].possible),
                  "Sun": set(states["sign.Sun"].possible), "Moon": set(states["sign.Moon"].possible)}
    available = {p for p in independent.PLANETS if states[f"sign.{p}"].possible}
    if states["varsha_lagna"].possible:
        available.add("Lagna")
    centers = {planet: F(longitude) % 360 for planet, longitude, _speed in base.planets}
    centers["Lagna"] = F(base.varsha_lagna) % 360
    return categories, available, centers


def check_s6a(ctx):
    """S6(a): the validator's 2 000 seeded boxes: every sample's value or values inside an enclosure of a branch with its day or
    night, formula and sign; a STABLE state's one branch matches every sample; UNKNOWN only where no enclosure can be claimed."""

    found = []
    for k, centers, radii, nights, signs, samples in ctx.boxes:
        states = {s.number: s for s in sh.enclose(centers, radii, nights, signs["Lagna"], signs["Sun"], signs["Moon"])}
        categories = {"day_night": set(nights), "Lagna": set(signs["Lagna"]), "Sun": set(signs["Sun"]),
                      "Moon": set(signs["Moon"])}
        found += check_states(ctx, states.values(), categories, set(independent.INPUTS), centers, radii, f"S6(a) box {k}")
        for pos, night, expected in samples:
            for n, (terms, pairs, _flags, _margin) in expected.items():
                s = states[n]
                if s.state == "UNKNOWN":
                    continue
                for value, added in pairs:
                    if not independent.contained(s, night, terms, value, added):
                        found.append(f"S6(a) box {k}: saham {n} ({night}, {terms}, {float(value)}, add {added}) leaves its "
                                     f"{s.state} enclosures")
        if stop(ctx, found):
            return found
    return found


def expected_radii(base):
    t_star = F(base.return_julian_day)
    low, high = (F(x) for x in base.return_interval)
    delta = max(t_star - low, high - t_star, F(0))
    eta = F(independent.P1_ETA)
    radii = {p: F(independent.P1_RATE_BOUNDS[p]) * delta + eta for p in independent.PLANETS}
    radii["Lagna"] = F(independent.P1_RATE_BOUNDS["ascendant"]) * delta + eta
    return radii


def tolerance(central, terms, dt):
    """sum over the terms of (rate x |dt| + ETA), nested terms counted in full (their own terms' tolerances, from the validator's
    resolution at the recorded birth); fixed points exact."""

    total = F(0)
    for word in terms:
        if word in ("Aries10", "Taurus3", "Cancer15"):
            continue
        if word.startswith("Saham"):
            total += tolerance(central, central["sahams"][word[5:]]["terms"], dt)
            continue
        rate = independent.P1_RATE_BOUNDS["ascendant" if word == "Lagna" else word]
        total += F(rate) * dt + F(independent.P1_ETA)
    return total


def scan_and_states(ctx, item, base, component, label):
    """The validator's scan inside the branches; the radii s9.4's; every state under s9.4's contract (check_states)."""

    found = independent.check_scan(component, item, label)
    radii = expected_radii(base)
    if dict(component.radii) != radii:
        found.append(f"{label}: the radii are not s9.4's")
    categories, available, centers = base_context(base)
    found += check_states(ctx, component.states, categories, available, centers, radii, label)
    return found


def check_s6b(ctx, tallies=None):
    """S6(b): the holdout: the scan, the radii and the states; where the recorded birth is clear, its values equal the validator's
    within the tolerance."""

    found = []
    compared = clear_births = 0
    for item, base, component in components(ctx, "holdout"):
        label = f"S6(b) birth {item['index']}"
        found += scan_and_states(ctx, item, base, component, label)
        central = item["central"]
        if min(item["margins"]["signs"], item["margins"]["horizon"]) > CLEAR_MARGIN:
            clear_births += 1
            recorded = dict(base.at_recorded_birth)
            if recorded["day_night"] != central["day_night"]:
                found.append(f"{label}: the recorded day or night differs from the validator's")
                continue
            dt = abs(F(base.return_julian_day) - F(item["return"]))
            values = {x.number: x for x in component.at_recorded_birth}
            for n, ref in central["sahams"].items():
                tol = tolerance(central, ref["terms"], dt)
                if not ref["margin"] > 2 * tol:
                    continue
                x = values[int(n)]
                compared += 1
                theirs = [F(v) for v in ref["values"]]
                if x.formula != tuple(ref["terms"]) or len(x.values) != len(theirs) or list(x.flags) != ref["flags"] or \
                        any(arc(a, b) > tol for a, b in zip(x.values, theirs)):
                    found.append(f"{label}: saham {n}'s recorded value {[str(v) for v in x.values]} {x.formula} against "
                                 f"{ref['values']} {ref['terms']} (tolerance {float(tol)})")
        if stop(ctx, found):
            return found
    if tallies is not None:
        tallies.update(clear_births=clear_births, recorded_values_compared=compared)
    return found


def check_s6c(ctx, tallies=None):
    """S6(c): at least 75 percent of the 720 outputs of the second- and minute-precision births are STABLE."""

    states = [s.state for item, _base, component in components(ctx, "holdout") if item["precision"] in ("second", "minute")
              for s in component.states]
    stable = sum(1 for s in states if s == "STABLE")
    if tallies is not None:
        tallies.update(floor_outputs=len(states), floor_stable=stable)
    if len(states) != FLOOR_OUTPUTS or F(stable, len(states)) < MIN_STABLE:
        return [f"S6(c) {stable} of {len(states)} second- and minute-precision outputs STABLE"]
    return []


def labels(state):
    return {d for b in state.branches for d in b.day_night}


def check_s6d(ctx):
    """S6(d): X1 (day or night), X2 (the lagna lord of 8 and 19) and X3 (the lord of the Sun's sign for 31 by day), each with the
    scan of (b)."""

    found = []
    built = {item["label"]: (item, base, component) for item, base, component in components(ctx, "constructed")}
    for name, (item, base, component) in built.items():
        found += scan_and_states(ctx, item, base, component, f"S6(d) {name}")
    item, base, component = built["X1"]
    p1 = {s.output: s for s in base.states}
    if p1["day_night"].state != "UNSTABLE":
        found.append("S6(d) X1: the base's day or night is not UNSTABLE")
    for s in component.states:
        if s.number in DAY_NIGHT_FREE:
            if "day_night" in s.surfaces:
                found.append(f"S6(d) X1: saham {s.number} lists a day_night surface")
        elif s.state != "UNKNOWN" and labels(s) != {"day", "night"}:
            found.append(f"S6(d) X1: saham {s.number} does not hold a branch for day and one for night")
    item, base, component = built["X2"]
    p1 = {s.output: s for s in base.states}
    lagnas, nights = set(p1["varsha_lagna"].possible), set(p1["day_night"].possible)
    scanned = {point["lagna"] for point in item["scan"]}
    if not scanned <= lagnas or not lagnas & {0, 3, 7} or not lagnas - {0, 3, 7}:
        found.append(f"S6(d) X2: the possible lagna signs {sorted(lagnas)} do not hold the scan's {sorted(scanned)}")
    # ADR-0159 s10: X2's frozen selection guarantees a possible lord of one exception (Aries or Scorpio for 8, Cancer for 19),
    # not both; each saham must hold its exception's branch exactly when its lord is possible, and one of them must.
    exceptions_held = 0
    for n in (8, 19):
        s = next(x for x in component.states if x.number == n)
        held = {((b.minuend, b.subtrahend, b.addend), d) for b in s.branches for d in b.day_night}
        wanted = {(freeze_formula(ctx, n, d, lagna, 0, 0), d) for lagna in lagnas for d in nights}
        rule = ctx.freeze["formulas"][str(n)]["exception"]
        possible = any(ctx.freeze["sign_lords"][lagna] == rule["if_lagna_lord"] for lagna in lagnas)
        has = tuple(rule["formula"]) in {f for f, _d in held}
        exceptions_held += has
        if s.state == "UNKNOWN" or held != wanted or has != possible or "lagna_lord" not in s.surfaces:
            found.append(f"S6(d) X2: saham {n} does not list exactly a branch for each possible lord (its exception "
                         f"{'possible' if possible else 'not possible'})")
    if not exceptions_held:
        found.append("S6(d) X2: neither 8 nor 19 holds its exception")
    item, base, component = built["X3"]
    s = next(x for x in component.states if x.number == 31)
    day = {(b.minuend, b.subtrahend, b.addend): b.add_one for b in s.branches if "day" in b.day_night}
    if s.state == "UNKNOWN" or set(day) != {("Saturn", "Sun", "Moon"), ("Saturn", "Sun", "Sun")} or \
            day[("Saturn", "Sun", "Sun")] is not False or "sign_lord" not in s.surfaces:
        found.append(f"S6(d) X3: saham 31 by day does not list both lords, one structural: {sorted(day)}")
    return found


def imported_names(text):
    names = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            names.add(node.module or "")
            names |= {f"{node.module}.{alias.name}" for alias in node.names if node.module == "engine.varshaphal"}
    return names


def reaching(root):
    """The engine modules under `root`, outside the tests and the module itself, that import the saham module (by syntax tree:
    record.py names sahams in its text, so a text scan cannot be the rule)."""

    found = []
    for path in sorted((root / "engine").rglob("*.py")):
        if "tests" in path.parts or path.relative_to(root).as_posix() == "engine/varshaphal/saham.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8-sig"))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                base = "." * node.level + (node.module or "")
                names = [base] + [f"{base}.{alias.name}" for alias in node.names]
            if any(name.endswith("saham") or ".saham." in name for name in names):
                found.append(path.relative_to(root).as_posix())
                break
    return found


def check_s8(ctx):
    """S8: the import rule by syntax tree; no P2 to P5 module, house or cusp named; LORDS and FIXED_POINTS equal TAJIKA_DIGNITY_V1's
    DOMICILE and EXALTATION."""

    found = []
    text = source_of(sh)
    for name in imported_names(text):
        if name.split(".")[0] in sys.stdlib_module_names or name == "__future__":
            continue
        if name not in ALLOWED_ENGINE_IMPORTS:
            found.append(f"S8 the module imports {name}")
    # Case-sensitive, as P2 to P5's own reach gates read module names (ADR-0159 s10: a capability name such as
    # TAJIKA_DIGNITY_V1 in prose is not a module name).
    for word in FORBIDDEN_TEXT:
        if word in text:
            found.append(f"S8 the module's text holds {word!r}")
    if tuple(sh.LORDS) != tuple(dignity.DOMICILE):
        found.append("S8 LORDS differ from TAJIKA_DIGNITY_V1's DOMICILE")
    exaltation = {"Aries10": 30 * dignity.EXALTATION["Sun"][0] + dignity.EXALTATION["Sun"][1],
                  "Taurus3": 30 * dignity.EXALTATION["Moon"][0] + dignity.EXALTATION["Moon"][1]}
    if {k: sh.FIXED_POINTS.get(k) for k in exaltation} != exaltation or sh.FIXED_POINTS.get("Cancer15") != 105:
        found.append("S8 FIXED_POINTS differ from TAJIKA_DIGNITY_V1's EXALTATION (and Cancer 15)")
    return found


def check_s7(ctx, log=None):
    """S7: each component names its base; the base unchanged; a reissue byte-identical; the identity the payload's SHA-256; exactly
    s9.5's fields; nothing persisted; then the refusals."""

    found = []
    before = row_counts(ctx.fx.store)
    items = components(ctx, "holdout") + components(ctx, "constructed")
    payloads = {base.identity: ctx.fx.store._base_payload(base.identity) for _item, base, _c in items}
    for item, base, first in items:
        again = sh.issue_component(ctx.fx.store, ctx.fx.entities, base.identity)
        payload = sh.component_payload(first)
        label = f"S7 {item.get('label', item['index'])}"
        if first.base != base.identity:
            found.append(f"{label}: the component does not name its base")
        if payload != sh.component_payload(again) or first != again:
            found.append(f"{label}: a reissue differs")
        if hashlib.sha256(payload.encode("utf-8")).hexdigest() != first.identity:
            found.append(f"{label}: the identity is not the payload's SHA-256")
        content = json.loads(payload)
        if set(content) != COMPONENT_FIELDS or content["type"] != "SahamComponent" or \
                (content["capability"], content["version"]) != ("SAHAM_V1", "P6") or content["profile"] != base.profile or \
                tuple(k for k, _v in first.choices) != CHOICE_KEYS or first.choices != sh.CHOICES or \
                tuple(k for k, _v in first.variants) != ("H2", "V44-S", "TM27"):
            found.append(f"{label}: the payload's fields are not s9.5's")
        if stop(ctx, found):
            return found
    if {identity: ctx.fx.store._base_payload(identity) for identity in payloads} != payloads:
        found.append("S7 a base's stored bytes changed")
    if row_counts(ctx.fx.store) != before:
        found.append("S7 issuing a component wrote to P1's store")
    return found + check_refusals(ctx, log)


REFUSALS = (
    ("a hand-built base: an identity with no stored record", "stray", "no such base record"),
    ("a hand-built AnnualBase object never stored", "handbuilt", "64 lower-case hexadecimal digits"),
    ("a relabelled coherent base", "relabelled", "lineage differs"),
    ("a tampered stored base", "tampered", "does not hash to its identity"),
    ("a superseded base", "superseded", "the base record is superseded; a component is issued only on a current base"),
    ("a malformed identity", "malformed", "64 lower-case hexadecimal digits"),
    ("a wrong store", "wrong_store", "read from a VarshaphalStore"),
    ("an AnnualBase object in place of an identity", "object", "64 lower-case hexadecimal digits"),
)


def check_refusals(ctx, log=None):
    found = []
    r = ctx.refusals
    fx = r["fixture"]
    before = {key: fx.store._base_payload(r[key]) for key in ("base", "relabelled", "superseded")}
    for label, key, message in REFUSALS:
        store, base = fx.store, r.get(key)
        if key == "malformed":
            base = "not an identity"
        elif key == "wrong_store":
            store, base = fx.entities, r["base"]
        elif key == "object":
            base = r["held"]
        try:
            sh.issue_component(store, fx.entities, base)
        except sh.SahamError as error:
            if message not in str(error) or (key == "superseded" and not str(error).startswith(message)):
                found.append(f"S7 {label}: refused with another message: {error}")
            elif log is not None:
                log.append(label)
            continue
        except Exception as error:  # noqa: BLE001 - any other exception is a wrong refusal
            found.append(f"S7 {label}: raised {type(error).__name__}, not SahamError")
            continue
        found.append(f"S7 not refused: {label}")
    if {key: fx.store._base_payload(r[key]) for key in before} != before:
        found.append("S7 a refusal changed a stored base")
    return found


#: Cheapest first, so a mutant run with first_only stops early.
CHECKS = {"S2": check_s2, "S3": check_s3, "S5": check_s5, "S1a": check_s1a, "S8": check_s8, "S4": check_s4, "S7": check_s7,
          "S6d": check_s6d, "S6b": check_s6b, "S6c": check_s6c, "S6a": check_s6a, "S1b": check_s1b}


def checks(mod, ctx, names=None, first_only=False, halt=None):
    """{check: failures} with the certifier's `sh` rebound to `mod` for the call (a negative control or a mutant; the real module
    for the baseline); an exception is a failure of that check. With first_only, each check stops at its first failure; with halt
    (first_only's default), the run stops at the first rejecting check."""

    global sh
    halt = first_only if halt is None else halt
    real, sh = sh, mod
    result = {}
    ctx.first_only = first_only
    try:
        for name in names or CHECKS:
            try:
                result[name] = CHECKS[name](ctx)
            except Exception as error:  # noqa: BLE001 - a crash is a rejection, recorded with its type
                result[name] = [f"{name} raised {type(error).__name__}: {error}"]
            if halt and result[name]:
                break
    finally:
        sh = real
        ctx.first_only = False
        if mod is not real:
            for key in [k for k in ctx.cache if k[0] == id(mod)]:
                del ctx.cache[key]
    return result


# ------------------------------------------------------------------------------------------------------------ gates


def gate_s1(ctx):
    require("S1 (a)", check_s1a(ctx))
    require("S1 (b)", check_s1b(ctx))
    return {"table": "the module, freeze.json and the validator's transcription (the CEO's), every term of all 50",
            "charts": independent.S1_CHARTS, "sahams": len(sh.SAHAMS), "digest": ctx.refs["s1"]["sha256"],
            "modes": "by day and night; every Varsha Lagna, Sun and Moon sign; a half-degree grid; the Lagna on a planet"}


def gate_s2(ctx):
    require("S2", check_s2(ctx))
    return {"known_answers": [c["id"] for c in ctx.freeze["known_answers"]]}


def gate_s3(ctx):
    require("S3", check_s3(ctx))
    return {"boundary_cases": [c["id"] for c in ctx.freeze["boundary_cases"]],
            "through_evaluate": "18, 45 and 31 (Sun in Leo by day, Moon in Capricorn by night) on 200 seeded charts"}


def gate_s4(ctx):
    require("S4", check_s4(ctx))
    return {"resolutions": len(sh.SAHAMS) * 2 * 12 ** 3, "routes": ["the module", "freeze.json", "the validator"]}


def gate_s5(ctx):
    require("S5", check_s5(ctx))
    return {"d11_refused": list(EXCLUDED_NUMBERS), "other_refused": [repr(x) for x in OTHER_REFUSED], "in_scope": len(sh.SAHAMS)}


def gate_s6(ctx):
    tallies = {}
    require("S6 (a)", check_s6a(ctx))
    require("S6 (b)", check_s6b(ctx, tallies))
    require("S6 (c)", check_s6c(ctx, tallies))
    require("S6 (d)", check_s6d(ctx))
    counts = {"STABLE": 0, "BRANCHED": 0, "UNKNOWN": 0}
    by_precision = {}
    for item, _base, component in components(ctx, "holdout"):
        for s in component.states:
            counts[s.state] += 1
            by_precision.setdefault(item["precision"], {"STABLE": 0, "BRANCHED": 0, "UNKNOWN": 0})[s.state] += 1
    return {"boxes": len(ctx.boxes), "box_samples": sum(len(b[5]) for b in ctx.boxes), "births": BIRTHS,
            "holdout": f"seed {independent.SEED}, label {independent.LABEL}",
            "scan_samples": sum(len(item["scan"]) for item in ctx.refs["births"] + ctx.refs["constructed"]),
            "states": counts, "by_precision": by_precision, **tallies, "floor": str(MIN_STABLE), "clear_margin": CLEAR_MARGIN,
            "constructed": list(CONSTRUCTED)}


def gate_s7(ctx):
    log = []
    require("S7", check_s7(ctx, log))
    return {"components": BIRTHS + len(CONSTRUCTED), "refused": log}


def gate_s8(ctx):
    require("S8", check_s8(ctx))
    if reaching(ROOT):
        fail(f"S8: {reaching(ROOT)} imports SAHAM_V1; nothing may")
    public = {name for name, value in vars(sh).items() if not name.startswith("_") and
              (inspect.isclass(value) or inspect.isfunction(value)) and value.__module__ == sh.__name__}
    if public != PUBLIC_CLASSES | set(PUBLIC_FUNCTIONS):
        fail(f"S8: the public API is not s9.5's: {sorted(public ^ (PUBLIC_CLASSES | set(PUBLIC_FUNCTIONS)))}")
    for name, parameters in PUBLIC_FUNCTIONS.items():
        if tuple(inspect.signature(getattr(sh, name)).parameters) != parameters:
            fail(f"S8: {name}'s parameters are not s9.5's")
    for name in PUBLIC_CLASSES - {"SahamError"}:
        cls = getattr(sh, name)
        if not dataclasses.is_dataclass(cls) or not cls.__dataclass_params__.frozen:
            fail(f"S8: {name} is not a frozen dataclass")
    imports = sorted(n for n in imported_names(SOURCE) if n.split(".")[0] not in sys.stdlib_module_names and n != "__future__")
    return {"imports": imports, "public_api": sorted(public), "no_engine_module_imports_it": True,
            "lords": "equal to TAJIKA_DIGNITY_V1's DOMICILE", "fixed_points": "Aries 10 and Taurus 3 its EXALTATION; Cancer 15"}


# ------------------------------------------------------------------------------------------------ negative controls (S9)

_ADD_ONE = "        values = {(raw + SIGN) % TURN} if (c - b) % TURN > (a - b) % TURN else {raw}\n"
_LAGNA_TEST = ("        result = _rule(a, b, c, structural)\n",
               "        result = _rule(a, b, c, structural)\n"
               "        _l = positions.get(\"Lagna\", c)\n"
               "        if not structural and a != b and c not in (a, b):\n"
               "            _raw = (a - b + c) % TURN\n"
               "            result = Evaluation(((_raw + SIGN) % TURN,) if (_l - b) % TURN > (a - b) % TURN else (_raw,), "
               "result.flags)\n")
_SAHAM_50 = [(',\n            50: "Asva (Horses): the eleventh house"}', "}"),
             ('49: "Duhitr (Daughters)"}', '49: "Duhitr (Daughters)", 50: "Asva (Horses)"}'),
             ("    49: ((\"Venus\", \"Moon\", \"Lagna\"), (\"Venus\", \"Moon\", \"Lagna\")),\n}",
              "    49: ((\"Venus\", \"Moon\", \"Lagna\"), (\"Venus\", \"Moon\", \"Lagna\")),\n"
              "    50: ((\"Saham1\", \"Sun\", \"House11\"), (\"Sun\", \"Saham1\", \"House11\")),\n}"),
             ("        if term in FIXED_POINTS:\n            options.append((FIXED_POINTS[term],))\n",
              "        if term == \"House11\":\n            options.append((SIGN * ((signs[\"Lagna\"] + 10) % 12),))\n"
              "        elif term in FIXED_POINTS:\n            options.append((FIXED_POINTS[term],))\n")]
_NIGHT = ("    terms = FORMULAS[number][DAY_NIGHT.index(day_night)]\n    named",
          "    terms = FORMULAS[number][0]\n    named")
_ENDPOINTS = "    elif c == a or c == b:\n        values = {raw}\n"
_DEGENERATE = "        values = {raw} if c == b else {raw, (raw + SIGN) % TURN}\n"
_RADII = ("    radii = {planet: Fraction(record.RATE_BOUNDS[planet]) * delta + eta for planet in PLANETS}\n"
          "    radii[\"Lagna\"] = Fraction(record.RATE_BOUNDS[\"ascendant\"]) * delta + eta\n")
_LOAD = ("        annual, _binding = record._load_base(store, entities, base)\n"
         "        if record.superseded(store, entities, annual.identity):\n")
_F44 = "    44: ((\"Sun\", \"Jupiter\", \"Lagna\"), (\"Jupiter\", \"Sun\", \"Lagna\")),\n"
_F24 = "    24: ((\"Moon\", \"Mercury\", \"Lagna\"), (\"Mercury\", \"Moon\", \"Lagna\")),\n"
_BRANCHES = "        branches = tuple(Branch(tuple(d for d in DAY_NIGHT if d in labels), *terms, add, center, radius)\n"
_STATE_LABEL = '        state = "STABLE" if len(branches) == 1 else "BRANCHED"\n'

NEGATIVE_CONTROLS = (
    ("NC1 H2 (no add-one) in place of H1", ["S2", "S1b"], {"replacements": [(_ADD_ONE, "        values = {raw}\n")]}),
    ("NC2 one sign always added", ["S2"], {"replacements": [(_ADD_ONE, "        values = {(raw + SIGN) % TURN}\n")]}),
    ("NC3 V44-S in place of R-a's 44", ["S1a", "S1b"],
     {"replacements": [(_F44, "    44: ((\"Saturn\", \"Jupiter\", \"Lagna\"), (\"Jupiter\", \"Saturn\", \"Lagna\")),\n")]}),
    ("NC4 saham 50 computed with the eleventh sign house", ["S5"], {"replacements": _SAHAM_50}),
    ("NC5 the Lagna, not the formula's own addend, in the add-one test", ["S1b"], {"replacements": [_LAGNA_TEST]}),
    ("NC6 stability judged at the recorded positions only (radii zero)", ["S6b"],
     {"replacements": [(_RADII, "    radii = {name: Fraction(0) for name in INPUTS}\n")]}),
    ("NC7 a hand-built base accepted", ["S7"],
     {"replacements": [(_LOAD, "        annual = base if isinstance(base, record.AnnualBase) else "
                               "record._load_base(store, entities, base)[0]\n"
                               "        if not isinstance(base, record.AnnualBase) and "
                               "record.superseded(store, entities, annual.identity):\n")]}),
    ("NC9 an import of engine.varshaphal.varshesh planted in the module", ["S8"],
     {"replacements": [("from engine.varshaphal.record import VarshaRecordError\n",
                        "from engine.varshaphal.record import VarshaRecordError\nfrom engine.varshaphal import varshesh  # noqa\n")],
      "compile": False}),
    ("NC10 a sign lord changed in LORDS (Taurus to Mars)", ["S8", "S1a"],
     {"replacements": [('LORDS = ("Mars", "Venus",', 'LORDS = ("Mars", "Mars",')]}),
    ("NC11 the open arc: an addend equal to the minuend adds a sign", ["S3"],
     {"replacements": [(_ENDPOINTS, "    elif c == a:\n        values = {(raw + SIGN) % TURN}\n    elif c == b:\n"
                                    "        values = {raw}\n")]}),
    ("NC12 the degenerate arc resolved to one value", ["S3"], {"replacements": [(_DEGENERATE, "        values = {raw}\n")]}),
    ("NC13 the day formula used by night", ["S4", "S2"], {"replacements": [_NIGHT]}),
    ("NC14 saham 24's night form as W1's English (Moon - Mercury)", ["S1a", "S4"],
     {"replacements": [(_F24, "    24: ((\"Moon\", \"Mercury\", \"Lagna\"), (\"Moon\", \"Mercury\", \"Lagna\")),\n")]}),
    # ADR-0159 s11 (P6-B1): s9.4's state contract in S6.
    ("NC15 saham 49 STABLE with a 180-degree branch radius (contains every sample)", ["S6b"],
     {"replacements": [(_BRANCHES, _BRANCHES.replace(", center, radius)", ", center, Fraction(180) if number == 49 else radius)"))]}),
    ("NC17 every state labelled STABLE, however many branches", ["S6b", "S6d"],
     {"replacements": [(_STATE_LABEL, '        state = "STABLE"\n')]}),
)


def build_control(spec):
    if spec.get("compile") is False:
        text = SOURCE
        for old, new in spec["replacements"]:
            if text.count(old) != 1:
                raise RuntimeError(f"a control's anchor is not unique: {old[:70]!r}")
            text = text.replace(old, new)
        module = types.ModuleType(f"saham_source_only_{next(_COUNTER)}")
        module.__source_text__ = text
        for name in ("LORDS", "FIXED_POINTS"):
            setattr(module, name, getattr(sh, name))
        return module
    return variant(spec.get("replacements", ()))


def planted_tree(name, text):
    """A copy of engine/ with one more module `name` holding `text`."""

    root = Path(tempfile.mkdtemp(prefix="saham_nc_"))
    shutil.copytree(ROOT / "engine", root / "engine", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    (root / "engine" / "varshaphal" / name).write_text(text, encoding="utf-8", newline="\n")
    return root


def context_control(ctx):
    """NC16 (ADR-0159 s11, P6-B1): the first holdout birth's component and base context, with Mars made unavailable; every saham
    whose dependencies then fail is UNKNOWN (the positive control, which must pass); then saham 49, which reads no Mars, is also
    UNKNOWN on Mars's reason (the control, which must be rejected, and for saham 49 only)."""

    item, base, component = components(ctx, "holdout")[0]
    categories, available, centers = base_context(base)
    available = available - {"Mars"}
    radii = dict(component.radii)
    reason = "the base could not bound sign.Mars: planted"

    def unknown(s):
        return dataclasses.replace(s, state="UNKNOWN", branches=(), surfaces=(), reason=reason)

    positive = [unknown(s) if grounds(ctx, s.number, categories, available, centers, radii)[0] else s for s in component.states]
    if any(s.number == 49 and s.state == "UNKNOWN" for s in positive) or not any(s.state == "UNKNOWN" for s in positive):
        fail("S9: NC16's positive control is not built as specified")
    accepted = check_states(ctx, positive, categories, available, centers, radii, "NC16 positive")
    if accepted:
        fail(f"S9: NC16's positive control (UNKNOWN only where Mars is read) is rejected: {accepted[0]}")
    control = [unknown(s) if s.number == 49 else s for s in positive]
    rejected = check_states(ctx, control, categories, available, centers, radii, "NC16")
    if not rejected or any("saham 49 " not in r for r in rejected):
        fail(f"S9: NC16 is not rejected for saham 49 alone: {rejected}")
    return {"positive_control_unknown": sum(s.state == "UNKNOWN" for s in positive), "rejection": rejected[0][:160]}


CEO_CASE = {"centers": {"Sun": F(0), "Moon": F(120), "Mars": F(60), "Mercury": F(20), "Jupiter": F(200), "Venus": F(300),
                        "Saturn": F(150), "Lagna": F(240)},
            "radii": {"Sun": F(5), "Moon": F(5), "Mars": F(1), "Mercury": F(1), "Jupiter": F(1), "Venus": F(1), "Saturn": F(1),
                      "Lagna": F(50)}}


def construction_control(ctx):
    """NC18 (ADR-0159 s12): the CEO's synthetic day case, Sun 0 +- 5, Moon 120 +- 5, Lagna 240 +- 50 (the other planets bounded
    and irrelevant). Sahams 1 and 3 have one branch each of radius 60, so saham 36 (Saham3 - Saham1 + Lagna) has branches of
    radius 170, under 180; an upper bound of 75 + 75 + 50 = 200 must not license UNKNOWN. The module's states must pass (the
    positive control); the same states with saham 36 UNKNOWN must be rejected, for saham 36 alone."""

    centers, radii = CEO_CASE["centers"], CEO_CASE["radii"]
    signs = {body: independent.covered_signs(centers[body], radii[body]) for body in CATEGORIES}
    categories = {"day_night": {"day"}, **{body: set(signs[body]) for body in CATEGORIES}}
    states = {s.number: s for s in sh.enclose(centers, radii, ("day",), signs["Lagna"], signs["Sun"], signs["Moon"])}
    shape = {n: (states[n].state, sorted(b.radius for b in states[n].branches)) for n in (1, 3, 36)}
    if shape != {1: ("STABLE", [60]), 3: ("STABLE", [60]), 36: ("BRANCHED", [170, 170])}:
        fail(f"S9: NC18's case is not the CEO's: {shape}")
    accepted = check_states(ctx, states.values(), categories, set(independent.INPUTS), centers, radii, "NC18 positive")
    if accepted:
        fail(f"S9: NC18's positive control (the module's states) is rejected: {accepted[0]}")
    control = [dataclasses.replace(s, state="UNKNOWN", branches=(), surfaces=(),
                                   reason="an enclosure is not narrower than the circle") if n == 36 else s
               for n, s in states.items()]
    rejected = check_states(ctx, control, categories, set(independent.INPUTS), centers, radii, "NC18")
    if not rejected or any("saham 36 " not in r for r in rejected):
        fail(f"S9: NC18 is not rejected for saham 36 alone: {rejected}")
    return {"positive_control": "sahams 1 and 3 STABLE radius 60; saham 36 BRANCHED, two branches of radius 170",
            "rejection": rejected[0][:160]}


def gate_s9(ctx):
    rejected = {}
    for label, gates, spec in NEGATIVE_CONTROLS:
        control = build_control(spec)
        result = checks(control, ctx, gates, first_only=True, halt=False)
        missed = [name for name in gates if not result[name]]
        if missed:
            fail(f"S9: {label} is not rejected by {missed}")
        rejected[label] = {name: result[name][0][:160] for name in gates}
    planted = {}
    for name, text in (("planted_a.py", "from engine.varshaphal import saham  # planted\n"),
                       ("planted_b.py", "from .saham import evaluate  # planted\n"),
                       ("planted_c.py", "import engine.varshaphal.saham  # planted\n")):
        root = planted_tree(name, text)
        try:
            planted[name] = reaching(root)
        finally:
            shutil.rmtree(root, ignore_errors=True)
        if planted[name] != [f"engine/varshaphal/{name}"]:
            fail(f"S9: NC8 ({name}) is not rejected by S8's reach check: {planted[name]}")
    rejected["NC8 an engine module importing saham (planted, three import forms)"] = {"S8": planted}
    rejected["NC16 saham 49 UNKNOWN on an unrelated unavailable input (Mars)"] = {"S6b": context_control(ctx)}
    rejected["NC18 saham 36 UNKNOWN in the CEO's day case (its branches 170 degrees; an upper bound of 200)"] = {
        "S6a": construction_control(ctx)}
    return {"controls": len(rejected), "rejected_by": dict(sorted(rejected.items(), key=lambda kv: int(kv[0].split()[0][2:])))}


# ----------------------------------------------------------------------------------------- non-invasiveness (S10)


def gate_s10():
    p5 = literal("scripts/certify_mudda_dasha.py", "PINS")
    p4 = literal("scripts/certify_varshesh.py", "PINS")
    p3 = literal("scripts/certify_tajika_aspect.py", "PINS")
    p2 = literal("scripts/certify_tajika_dignity.py", "FOLDER_PINS")
    pins = {**p2, **p3, **p4, **p5, **PINS}
    for path, blob in pins.items():
        if support._git_blob_id((ROOT / path).read_bytes()) != blob:
            fail(f"S10: {path} differs from its pin (main ed05464 or the chain's; raw bytes)")
    for folder in ("engine/evidence", "engine/convergence"):
        present = {path.relative_to(ROOT).as_posix() for path in (ROOT / folder).rglob("*")
                   if path.is_file() and "__pycache__" not in path.parts}
        if present != {path for path in p2 if path.startswith(folder + "/")}:
            fail(f"S10: {folder} differs in its files from its pins")
    data = json.loads(MUTATIONS.read_text(encoding="utf-8"))
    module_digest = hashlib.sha256(MODULE.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    if data["module_sha256"] != module_digest or data["runner_sha256"] != sha256(MUTATION_RUNNER):
        fail("S10: the committed mutation results are not for this module and runner")
    # ADR-0159 s11 (P6-B1): the mutation evidence is bound to this certifier, whose checks killed the mutants.
    if data["certifier_sha256"] != sha256(Path(__file__)):
        fail("S10: the committed mutation results were not produced by this certifier")
    unresolved = [r["id"] for r in data["results"] if not (r["killed"] or r.get("equivalent_proof"))]
    if data["count"] < MIN_MUTANTS or len(data["results"]) != data["count"] or unresolved or not data["baseline_passed"]:
        fail(f"S10: the mutation audit is incomplete: {data['count']} mutants, unresolved {unresolved}")
    tests = subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "-rs", "-p", "no:cacheprovider", str(TESTS)],
                           capture_output=True, text=True, cwd=ROOT)
    summary = [line for line in tests.stdout.splitlines() if line.strip()][-1:] or [tests.stderr[-200:]]
    if tests.returncode != 0 or "skipped" in tests.stdout or " passed" not in summary[0]:
        fail(f"S10: P6's tests do not all pass without a skip: {summary[0]}")
    counts = summary[0].rsplit(" in ", 1)[0]
    return {"pinned_files": len(pins), "pins_commit": PINS_COMMIT,
            "mutants": data["count"], "killed": sum(1 for r in data["results"] if r["killed"]),
            "equivalent": [r["id"] for r in data["results"] if not r["killed"]], "pytest": counts,
            "regression": "every certifier, validator and pytest: the CI run and the local regression record (ADR-0159)"}


# ------------------------------------------------------------------------------------------------------------- main


def main():
    tee = support.start_transcript()
    preconditions = support.preflight()
    ctx = Context()
    try:
        gates = {
            "S1_formulas": gate_s1(ctx),
            "S2_known_answers": gate_s2(ctx),
            "S3_add_one_boundary": gate_s3(ctx),
            "S4_day_night_exchange": gate_s4(ctx),
            "S5_scope_rejection": gate_s5(ctx),
            "S6_enclosures_and_stability": gate_s6(ctx),
            "S7_component_and_lineage": gate_s7(ctx),
            "S8_isolation": gate_s8(ctx),
            "S9_negative_controls": gate_s9(ctx),
            "S10_non_invasiveness_and_mutation": gate_s10(),
        }
    finally:
        ctx.close()
    report = {
        "schema": "saham_v1_certification",
        "adr": "ADR-0159",
        "date": str(date.today()),
        "scope": ("SAHAM_V1 (engine/varshaphal/saham.py; ADR-0159 s9): the 45 sahams of Samjnatantra 3.1 to 3.24 that need no "
                  "house position (D11), S = A - B + C (mod 360) with the add-one rule D10 = H1 and the owner's R-b (structural "
                  "identity and numerical endpoints add no sign, ENDPOINT flagged; a degenerate arc keeps both values), saham 44 "
                  "as R-a; exact rational values at exact positions; an unpersisted component record of a verified "
                  "VARSHA_RECORD_V1 annual base, with STABLE, BRANCHED or UNKNOWN states and sound enclosures across the "
                  "birth-time interval."),
        "holdout_seed": independent.SEED,
        "gates": gates,
        "explicit_non_claims": [
            "certified support pending the CEO's checkpoint and the owner's ratification; no P6 certification PASS is claimed "
            "by the builder",
            "not a reading: sahams are computed points; no signification, prediction, timing or confidence",
            "only the 45 of Samjnatantra 3.1 to 3.24 with D10 H1, D11 and R-a; 25, 26, 27, 34 and 50 refused; H2, V44-S and "
            "TM27 recorded, not computed",
            "ACE-defined, not witnessed: the ENDPOINT and DEGENERATE_ARC rules (R-b), the union for nested sahams, the "
            "[start, end) sign convention and the hull of a nested saham's branches",
            "the enclosures are sound, not tight; a BRANCHED state claims no branch attained",
            "source confidence: 44 low to medium (R-a); H1 medium (D10)",
            "the sign lords and exaltation points are held in the module and gated equal to TAJIKA_DIGNITY_V1's (s9.5's "
            "disclosed deviation from s7 N6)",
            "UNKNOWN is not BRANCHED; the component record is not persisted; synthetic births only; no real record",
        ],
        "environment": {"python": sys.version.split()[0]},
        "preconditions": preconditions,
        "result": "PASS",
    }
    out = support.emit(report, "SAHAM_V1_certification.json", "saham", tee)
    g = report["gates"]
    s6 = g["S6_enclosures_and_stability"]
    print("=" * 60)
    print("SAHAM_V1 CERTIFICATION")
    print("=" * 60)
    print(f"S1 formulas        : 50 terms x 3 routes; {g['S1_formulas']['charts']} charts x {g['S1_formulas']['sahams']}")
    print(f"S2 known answers   : {g['S2_known_answers']['known_answers']}")
    print(f"S3 add-one         : {len(g['S3_add_one_boundary']['boundary_cases'])} boundary cases")
    print(f"S4 day and night   : {g['S4_day_night_exchange']['resolutions']} resolutions")
    print(f"S5 scope           : {g['S5_scope_rejection']['d11_refused']} refused by D11")
    print(f"S6 enclosures      : {s6['boxes']} boxes, {s6['box_samples']} samples; {s6['scan_samples']} scan samples; "
          f"states {s6['states']}; floor {s6['floor_stable']} of {s6['floor_outputs']} STABLE; "
          f"{s6['recorded_values_compared']} recorded values compared")
    print(f"S7 component       : {g['S7_component_and_lineage']['components']} components; "
          f"{len(g['S7_component_and_lineage']['refused'])} refusals")
    print(f"S8 isolation       : imports {g['S8_isolation']['imports']}")
    print(f"S9 controls        : {g['S9_negative_controls']['controls']} rejected")
    print(f"S10 non-invasive   : {g['S10_non_invasiveness_and_mutation']['pinned_files']} files pinned; "
          f"{g['S10_non_invasiveness_and_mutation']['mutants']} mutants, {g['S10_non_invasiveness_and_mutation']['killed']} killed")
    print("archived           :", out.relative_to(ROOT).as_posix())
    print("RESULT             : PASS (the builder's run; the verdict is the CEO's)")


if __name__ == "__main__":
    main()
