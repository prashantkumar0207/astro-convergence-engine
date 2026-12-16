"""The VARSHAPHAL integrated phase-exit audit (ADR-0160 s4). Verification only: it certifies no capability, changes no
engine byte and writes only reports/varshaphal_exit/. Run as `python -m engine.tests.varshaphal_exit_audit`; it lives in
ADR-0099 s3's verification surface (engine/tests/), not collected by pytest (python_files = test_*.py). Every criterion and control is ADR-0160 s4.3's, frozen before this
file existed. Any failure exits 3.

It does not declare the phase exit: that is the CEO's approval and the owner's ratification (ADR-0160 s1).
"""

from __future__ import annotations

import ast
import dataclasses
import hashlib
import json
import re
import sqlite3
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import certification_support as support  # noqa: E402
import certify_varsha_record as p1  # noqa: E402  - P1's fixtures, R7 adapter and harness, and pins, unchanged
import engine.convergence.dependencies as convergence_dependencies  # noqa: E402
import engine.convergence.independence as independence  # noqa: E402
from engine.evidence import rule_registry  # noqa: E402
from engine.evidence.evidence import ChartReference, ProducingSystem  # noqa: E402
from engine.evidence.evidence_identifiers import RuleId  # noqa: E402
from engine.evidence.evidence_store import EvidenceStore  # noqa: E402
from engine.interpretation import application as interpretation  # noqa: E402
from engine.projection import natal  # noqa: E402
from engine.varshaphal import mudda_dasha, record, saham, tajika_aspect, tajika_dignity, varshesh  # noqa: E402
from engine.varshaphal.record import VARSHAPHAL_TAJIKA, bind, issue, lineage  # noqa: E402
from engine.varshaphal.store import VarshaphalStore, VarshaRecordError  # noqa: E402

OUT = ROOT / "reports" / "varshaphal_exit"

# ------------------------------------------------------------------------------------------------ frozen (s2, s4.3)

#: Capability -> (ratifying entry, its section heading, ratified head, gate prefixes required).
CAPABILITIES = {
    "SOLAR_RETURN_V1": ("ADR-0148", "### 13. SOLAR_RETURN_V1 ratified", "fd0c03b3c71eabc70909da247fb19daec6d87fd7",
                        tuple("ABCDEFGHIJ")),
    "VARSHA_RECORD_V1": ("ADR-0150", "### 13. VARSHA_RECORD_V1 ratified", "e9b7b17570f5c2b49584c3af0fb0b22b061f1853",
                         tuple(f"R{k}" for k in range(1, 9))),
    "TAJIKA_DIGNITY_V1": ("ADR-0151", "### 14. CEO PASS and owner ratification; normal merge of PR #80",
                          "979f93ca90bf4734b673b7e913408d40a43faeb6", tuple(f"G{k}" for k in range(1, 8))),
    "TAJIKA_ASPECT_V1": ("ADR-0155", "### 8. CEO PASS and owner ratification; normal merge of PR #84", "32a1b997239b7180674b5823bcab73a0d03ae49d",
                         tuple(f"A{k}" for k in range(0, 9))),
    "VARSHESH_V1": ("ADR-0156", "### 12. CEO PASS and owner ratification of P4 at `46190e8`", "46190e8ab20aeab87052cb1292ca7d104182d20f",
                    tuple(f"V{k}" for k in range(1, 9))),
    "MUDDA_DASHA_V1": ("ADR-0158", "### 8. CEO PASS and owner ratification of P5 at `4e09188`", "4e09188c0ab4e2eaf4ec201b367fa49add4085c4",
                       tuple(f"M{k}" for k in range(1, 12))),
    "SAHAM_V1": ("ADR-0159", "### 13. CEO final PASS and owner ratification of P6 at `c8730b9`", "c8730b92839f4286033f495d49365fa989cc8623",
                 tuple(f"S{k}" for k in range(1, 11))),
}

#: VX1(c): Git blobs of each component's module and validator at its ratified head (s4.3), read from Git when frozen.
RATIFIED_BLOBS = {
    "engine/transits/solar_return.py": ("SOLAR_RETURN_V1", "dc348cefad56968d0186417d08ad5a7a2bfc71aa"),
    "validate_solar_return_holdout.py": ("SOLAR_RETURN_V1", "4a1b964e3a2e84db90a459fc4ed73bf6cc6b94c6"),
    "engine/varshaphal/record.py": ("VARSHA_RECORD_V1", "5b098d1431951661b0adceda0e3c936cebde5c8c"),
    "engine/varshaphal/store.py": ("VARSHA_RECORD_V1", "17ffed5ed66fa1ff1c9b0da9a5ba3c16c44079c0"),
    "engine/varshaphal/__init__.py": ("VARSHA_RECORD_V1", "08c240cadeb78f5d40b171dbe23eb3ffa61096aa"),
    "validate_varsha_record_holdout.py": ("VARSHA_RECORD_V1", "2ec55fc1c6622d67c6c0b5ff980f6a8d8a44848d"),
    "engine/varshaphal/tajika_dignity.py": ("TAJIKA_DIGNITY_V1", "2840b7d9ff97899acf2fa3b7b1b19dd0a33dcc12"),
    "validate_tajika_dignity_holdout.py": ("TAJIKA_DIGNITY_V1", "ccb41f494e1585520146b25ea07f71c22c520268"),
    "engine/varshaphal/tajika_aspect.py": ("TAJIKA_ASPECT_V1", "57f7b6e88cfbcfee15dfb20ddef311c00a2c8f5f"),
    "validate_tajika_aspect_holdout.py": ("TAJIKA_ASPECT_V1", "aa083864e9458f8c129d9321b7401a33eaf6a09a"),
    "engine/varshaphal/varshesh.py": ("VARSHESH_V1", "64065b941a85537aa0a07687d10b34e47f2e8f21"),
    "validate_varshesh_holdout.py": ("VARSHESH_V1", "1674e04a77c21dff195d3d7f02f0f15a526b51bc"),
    "engine/varshaphal/mudda_dasha.py": ("MUDDA_DASHA_V1", "0f819207e4b44f0db6f32bb59c940b6467c77a1a"),
    "validate_mudda_dasha_holdout.py": ("MUDDA_DASHA_V1", "935d39ccfb5304e25312b2ecd4ce92d0dcd5611a"),
    "engine/varshaphal/saham.py": ("SAHAM_V1", "7c703f259e896638ea2a466f70bbeb52d7a56634"),
    "validate_saham_holdout.py": ("SAHAM_V1", "64cdaa344e3538aec13ab90da56e5ea8bd05923a"),
}
CROSSING = "engine/transits/crossing.py"
CROSSING_REPIN = "96435aeacf3b475dc2732d64042662d46748aa9b"

#: VX3(a): the transitive engine import closure of engine/varshaphal, 53 modules, and its frozen hash.
CLOSURE_HASH = "03d59b625d55e8afc3a389d95c7e346abf1d030439f072d1dd576fd730ab7f85"
CLOSURE_SIZE = 53
FORBIDDEN_PREFIXES = ("engine.parashari", "engine.kp", "engine.kp_interpretation", "engine.interpretation",
                      "engine.projection", "engine.convergence", "engine.astrology", "engine.knowledge", "engine.api")
FORBIDDEN_MODULES = ("engine.models.drishti", "engine.evidence.evidence", "engine.evidence.evidence_store")
DASHA_ONLY_IN = "engine.varshaphal.mudda_dasha"
MODULES = ("record", "store", "tajika_dignity", "tajika_aspect", "varshesh", "mudda_dasha", "saham")

#: s4.2, case W.
W_PLACE = (28.6, 77.2)
W_YEARS = 30
W_CENTER = "1990-05-17T09:00:00"
W_SAMPLES = (-3599, -2400, -1200, 0, 1200, 2400, 3599)
FIXTURE_SYSTEM = p1.FIXTURE_SYSTEM

COMPONENTS = (("TAJIKA_DIGNITY_V1", tajika_dignity), ("TAJIKA_ASPECT_V1", tajika_aspect), ("VARSHESH_V1", varshesh),
              ("MUDDA_DASHA_V1", mudda_dasha), ("SAHAM_V1", saham))
ERRORS = (VarshaRecordError, tajika_dignity.TajikaDignityError, tajika_aspect.TajikaAspectError, varshesh.VarsheshError,
          mudda_dasha.MuddaDashaError, saham.SahamError)


#: Record identities hash the natal parent's whole snapshot, whose Pluto differs by a few ULPs between hosts (ADR-0160
#: s5, F1). The report shows every refusal's text with each 64-hex identity written <identity>; every verdict, count and
#: figure is unchanged and compared.
IDENTITY = re.compile(r"\b[0-9a-f]{64}\b")


def shown(text):
    return None if text is None else IDENTITY.sub("<identity>", str(text))


class AuditFailure(Exception):
    pass


def fail(message):
    print("VARSHAPHAL EXIT AUDIT FAIL:", message)
    sys.exit(3)


def require(condition, message):
    if not condition:
        raise AuditFailure(message)


# ------------------------------------------------------------------------------------------------------------- VX1


def certificate_violations(folder: Path) -> list:
    found = []
    for capability, (adr, _heading, _head, gates) in CAPABILITIES.items():
        path = folder / f"{capability}_certification.json"
        if not path.is_file():
            found.append(f"{capability}: no certificate")
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        if data.get("result") != "PASS":
            found.append(f"{capability}: result {data.get('result')!r}")
        if data.get("adr") != adr:
            found.append(f"{capability}: adr {data.get('adr')!r}, not {adr}")
        present = {name.split("_")[0] for name in (data.get("gates") or {})}
        missing = [gate for gate in gates if gate not in present]
        if missing:
            found.append(f"{capability}: gates missing {missing}")
    return found


def blob_of(path: Path) -> set:
    """The Git blob of a checked-out file: its bytes as they are, and with CRLF read as LF (a file committed with CRLF,
    such as record.py, keeps them; a text file checked out on Windows gains them)."""

    data = path.read_bytes()
    return {support._git_blob_id(data), support._git_blob_id(data.replace(b"\r\n", b"\n"))}


def blob_violations(root: Path) -> list:
    found = []
    for path, (_capability, blob) in RATIFIED_BLOBS.items():
        target = root / path
        if not target.is_file() or blob not in blob_of(target):
            found.append(f"{path} differs from its ratified blob")
    return found


def gate_vx1() -> dict:
    found = certificate_violations(ROOT / "certification")
    log = (ROOT / "docs" / "DECISION_LOG.md").read_text(encoding="utf-8")
    for capability, (_adr, heading, _head, _gates) in CAPABILITIES.items():
        if heading not in log:
            found.append(f"{capability}: its ratifying section is absent")
    status = (ROOT / "docs" / "ENGINE_STATUS.md").read_text(encoding="utf-8")
    line = next((text for text in status.split("\n") if '"certified_support_not_declared"' in text), "")
    declared = set(json.loads("{" + line.strip().rstrip(",") + "}")["certified_support_not_declared"]) if line else set()
    found += [f"{capability}: not in certified_support_not_declared" for capability in CAPABILITIES
              if capability not in declared]
    found += blob_violations(ROOT)
    if p1.FROZEN_BLOBS.get(CROSSING) != CROSSING_REPIN:
        found.append("the crossing kernel's P1 pin is not its ADR-0153 re-pin")
    for path, blob in p1.FROZEN_BLOBS.items():
        if blob not in blob_of(ROOT / path):
            found.append(f"{path} differs from P1's pin")
    require(not found, f"VX1: {found}")
    # NC-1 and NC-2, on planted copies.
    with tempfile.TemporaryDirectory(prefix="vx1_") as folder:
        planted = Path(folder)
        for path in RATIFIED_BLOBS:
            (planted / path).parent.mkdir(parents=True, exist_ok=True)
            (planted / path).write_bytes((ROOT / path).read_bytes())
        target = planted / "engine/varshaphal/saham.py"
        data = bytearray(target.read_bytes())
        data[-2] = data[-2] ^ 1
        target.write_bytes(bytes(data))
        nc1 = blob_violations(planted)
        require(nc1 == ["engine/varshaphal/saham.py differs from its ratified blob"], f"NC-1 not rejected: {nc1}")
        certs = planted / "certification"
        certs.mkdir()
        for capability in CAPABILITIES:
            name = f"{capability}_certification.json"
            (certs / name).write_bytes((ROOT / "certification" / name).read_bytes())
        target = certs / "SAHAM_V1_certification.json"
        data = json.loads(target.read_text(encoding="utf-8"))
        target.write_text(json.dumps(dict(data, result="FAIL")), encoding="utf-8")
        nc2a = certificate_violations(certs)
        gates = dict(data["gates"])
        gates.pop(next(name for name in gates if name.startswith("S6_")))
        target.write_text(json.dumps(dict(data, gates=gates)), encoding="utf-8")
        nc2b = certificate_violations(certs)
        require(nc2a == ["SAHAM_V1: result 'FAIL'"], f"NC-2 (FAIL) not rejected: {nc2a}")
        require(nc2b == ["SAHAM_V1: gates missing ['S6']"], f"NC-2 (gate missing) not rejected: {nc2b}")
    return {"capabilities": {capability: {"adr": adr, "ratified_head": head, "gates": list(gates)}
                             for capability, (adr, _h, head, gates) in CAPABILITIES.items()},
            "ratified_blobs_equal": len(RATIFIED_BLOBS), "p1_frozen_blobs_equal": len(p1.FROZEN_BLOBS),
            "crossing_kernel": {"blob": CROSSING_REPIN, "lineage": "changed after fd0c03b only under ADR-0152 and "
                                                                     "ADR-0153; P1's re-pin"},
            "controls": {"NC-1": nc1, "NC-2": nc2a + nc2b}}


# ------------------------------------------------------------------------------------------------ issuance helpers


class Stores:
    """A fresh H0 store and VARSHAPHAL store."""

    def __init__(self, folder: Path, name: str, entities=None):
        self.entities = entities or p1.EntityStore(folder / f"{name}_h0.sqlite")
        self.store = VarshaphalStore(folder / f"{name}_varshaphal.sqlite")
        self.own_entities = entities is None

    def close(self):
        self.store.close()
        if self.own_entities:
            self.entities.close()


def local(offset: int) -> str:
    hour, minute, second = 9, 0, 0
    total = hour * 3600 + minute * 60 + second + offset
    return f"1990-05-17T{total // 3600:02d}:{total % 3600 // 60:02d}:{total % 60:02d}"


def chart_w(when: str, precision: str):
    return p1.chart(when, *W_PLACE, precision=precision)


def issue_all(stores: Stores, base_identity: str) -> dict:
    return {capability: module.issue_component(stores.store, stores.entities, base_identity)
            for capability, module in COMPONENTS}


def chain(stores: Stores, when: str, precision: str, years: int = W_YEARS):
    entity = stores.entities.persist(p1.person(chart_w(when, precision)))
    binding = bind(stores.store, stores.entities, entity, 1, "natal")
    base = issue(stores.store, stores.entities, binding.identity, years, VARSHAPHAL_TAJIKA)
    return entity, binding, base, issue_all(stores, base.identity)


# ------------------------------------------------------------------------------------------------------------- VX2


def refusal(call):
    try:
        call()
    except ERRORS as error:
        return shown(error)
    return None


_REISSUED, _RECOMPUTED = {}, {}


def reissued_by_engine(stores: Stores, capability: str, base: str):
    key = (str(stores.store.path), capability, base)
    if key not in _REISSUED:
        _REISSUED[key] = dict(COMPONENTS)[capability].issue_component(stores.store, stores.entities, base)
    return _REISSUED[key]


def resolve_component(stores: Stores, capability: str, component, fresh_folder: Path) -> str | None:
    """The audit's resolver for one component record: None if admitted, else the reason. Verification only. The engine's
    reissue and the base's recomputation are each computed once per store, capability and base, then compared."""

    try:
        reissued = reissued_by_engine(stores, capability, component.base)
    except ERRORS as error:
        return f"its base does not issue: {error}"
    if reissued != component:
        return "reissuing on its named base does not reproduce it"
    if capability == "VARSHESH_V1":
        if component.dignity_component != reissued_by_engine(stores, "TAJIKA_DIGNITY_V1", component.base).identity or \
                component.aspect_component != reissued_by_engine(stores, "TAJIKA_ASPECT_V1", component.base).identity:
            return "its dignity or aspect component is not its base's"
    annual, bound = record._load_base(stores.store, stores.entities, component.base)
    key = (str(stores.store.path), bound.entity, bound.revision, bound.chart_label, annual.completed_years)
    if key not in _RECOMPUTED:
        fresh = VarshaphalStore(fresh_folder / f"fresh_{len(_RECOMPUTED)}.sqlite")
        try:
            rebound = bind(fresh, stores.entities, p1.EntityId(bound.entity), bound.revision, bound.chart_label)
            rebased = issue(fresh, stores.entities, rebound.identity, annual.completed_years, VARSHAPHAL_TAJIKA)
        finally:
            fresh.close()
        _RECOMPUTED[key] = (rebound.identity, rebased.identity)
    if _RECOMPUTED[key] != (bound.identity, annual.identity):
        return "its base does not recompute from its H0 binding"
    return None


def resealed(stores_from: Stores, base, **changes):
    values = record._unseal(record.AnnualBase, base.identity, stores_from.store._base_payload(base.identity))
    return record._seal(record.AnnualBase, {**{field.name: getattr(values, field.name)
                                               for field in dataclasses.fields(values) if field.name != "identity"},
                                            **changes})


def recomputed(capability: str, component, **changes):
    module = dict(COMPONENTS)[capability]
    draft = dataclasses.replace(component, identity="", **changes)
    identity = hashlib.sha256(module.component_payload(draft).encode("utf-8")).hexdigest()
    return dataclasses.replace(draft, identity=identity)


def gate_vx2(folder: Path, w: dict) -> dict:
    hour, second = w["hour"], w["second"]
    found = []
    for name, (stores, entity, binding, base, components) in (("hour", hour), ("second", second)):
        for capability, component in components.items():
            if component.base != base.identity:
                found.append(f"{name} {capability}: base {component.base[:12]}")
        vsh = components["VARSHESH_V1"]
        if (vsh.dignity_component, vsh.aspect_component) != (components["TAJIKA_DIGNITY_V1"].identity,
                                                              components["TAJIKA_ASPECT_V1"].identity):
            found.append(f"{name} VARSHESH_V1 names other components")
        # (b) byte-identical reissue: the same stores, then fresh stores from the same H0 input.
        if issue(stores.store, stores.entities, binding.identity, W_YEARS, VARSHAPHAL_TAJIKA) != base or \
                issue_all(stores, base.identity) != components:
            found.append(f"{name}: reissue in the same stores differs")
        fresh = Stores(folder, f"vx2_fresh_{name}")
        try:
            _e, rebinding, rebase, recomponents = chain(fresh, W_CENTER, name)
            if (rebinding.identity, rebase, recomponents) != (binding.identity, base, components):
                found.append(f"{name}: reissue in fresh stores differs")
        finally:
            fresh.close()
        # (c) the edge chain.
        found_lineage = lineage(stores.store, stores.entities, base.identity)
        if (found_lineage.base, found_lineage.binding, found_lineage.entity, found_lineage.revision,
                found_lineage.chart_label) != (base.identity, binding.identity, entity.value, 1, "natal") or \
                found_lineage.output_keys != tuple(f"varsha:{base.identity}:{output}"
                                                   for output in record.OUTPUTS + ("validity",)):
            found.append(f"{name}: the lineage chain is not component -> base -> binding -> H0 natal chart")
        for capability, component in components.items():
            reason = resolve_component(stores, capability, component, folder)
            if reason:
                found.append(f"{name} {capability}: not admitted: {reason}")
    require(not found, f"VX2: {found}")

    stores, entity, binding, base, components = second
    controls = {}
    # NC-4: the base's binding absent from the store.
    lost = Stores(folder, "nc4", entities=stores.entities)
    try:
        db = sqlite3.connect(str(lost.store.path), isolation_level=None)
        db.execute("INSERT INTO annual_bases (identity, binding, completed_years, payload) VALUES (?, ?, ?, ?)",
                   (base.identity, binding.identity, W_YEARS, stores.store._base_payload(base.identity)))
        db.close()
        controls["NC-4"] = {capability: refusal(lambda module=module: module.issue_component(
            lost.store, lost.entities, base.identity)) for capability, module in COMPONENTS}
    finally:
        lost.close()
    # NC-5: an altered, resealed base in a separate store, with a valid binding.
    forged = Stores(folder, "nc5", entities=stores.entities)
    try:
        forged.store._put_binding(binding.identity, binding.entity, binding.revision, binding.chart_label,
                                  binding.parent_profile, stores.store._binding_payload(binding.identity))
        planets = tuple((planet, longitude + (1.0 if planet == "Mars" else 0.0), speed)
                        for planet, longitude, speed in base.planets)
        moved, payload = resealed(stores, base, planets=planets)
        forged.store._put_base(moved.identity, binding.identity, W_YEARS, payload)
        engine_outcome = {}
        resolver = {}
        for capability, module in COMPONENTS:
            try:
                made = module.issue_component(forged.store, forged.entities, moved.identity)
                engine_outcome[capability] = "issued (the store is the authority; ADR-0150 s2)"
                resolver[capability] = resolve_component(forged, capability, made, folder)
            except ERRORS as error:
                engine_outcome[capability] = shown(f"refused: {error}")
                resolver[capability] = "not reached: the engine refused"
        controls["NC-5"] = {"engine": engine_outcome, "resolver": resolver}
    finally:
        forged.close()
    # NC-6, NC-7, NC-8 against the resolver; the other base is the same binding's next year, in the same store.
    other = issue(stores.store, stores.entities, binding.identity, W_YEARS + 1, VARSHAPHAL_TAJIKA).identity
    controls["NC-6"] = {capability: resolve_component(stores, capability, recomputed(capability, component, base=other),
                                                      folder) for capability, component in components.items()}
    altered = {}
    for capability, component in components.items():
        states = list(component.states)
        states[0] = dataclasses.replace(states[0], reason=states[0].reason + " (altered)")
        altered[capability] = resolve_component(stores, capability,
                                                recomputed(capability, component, states=tuple(states)), folder)
    controls["NC-7"] = altered
    controls["NC-8"] = resolve_component(stores, "VARSHESH_V1", recomputed(
        "VARSHESH_V1", components["VARSHESH_V1"],
        dignity_component=tajika_dignity.issue_component(stores.store, stores.entities, other).identity), folder)
    # NC-3: the H0 entity revised; every component refuses the superseded base.
    entities = stores.entities
    entities.append_revision(entity, p1.person(chart_w(W_CENTER, "second")), "audit NC-3: a later revision")
    controls["NC-3"] = {capability: refusal(lambda module=module: module.issue_component(
        stores.store, stores.entities, base.identity)) for capability, module in COMPONENTS}
    for name, outcome in controls.items():
        values = outcome["resolver"] if name == "NC-5" else outcome
        values = values if isinstance(values, dict) else {"VARSHESH_V1": values}
        missing = [capability for capability, reason in values.items() if not reason]
        require(not missing, f"VX2 {name}: not rejected for {missing}")
    return {"cases": ["hour", "second"], "components_per_base": len(COMPONENTS),
            "edge_chain": "component -> base -> binding -> H0 entity revision 1, chart natal; 11 output keys",
            "controls": controls}


# ------------------------------------------------------------------------------------------------------------- VX3


def module_path(root: Path, name: str, overrides: dict):
    parts = Path(*name.split("."))
    for candidate in (parts / "__init__.py", parts.with_suffix(".py")):
        if candidate.as_posix() in overrides or (root / candidate).is_file():
            return candidate
    return None


def source(root: Path, relative: Path, overrides: dict) -> str:
    return overrides.get(relative.as_posix()) or (root / relative).read_text(encoding="utf-8-sig")


def imports_of(text: str, name: str, is_package: bool) -> list:
    found = []
    package = name if is_package else name.rsplit(".", 1)[0]
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            found += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package.split(".")[:len(package.split(".")) - (node.level - 1)]
                module = ".".join(base + ([node.module] if node.module else []))
            else:
                module = node.module
            found.append(module)
            found += [f"{module}.{alias.name}" for alias in node.names]
    return found


def closure(root: Path, starts: list, overrides: dict) -> set:
    seen, stack = set(), list(starts)
    while stack:
        name = stack.pop()
        if name in seen:
            continue
        relative = module_path(root, name, overrides)
        if relative is None:
            continue
        seen.add(name)
        parts = name.split(".")
        stack += [".".join(parts[:k]) for k in range(1, len(parts))]
        for found in imports_of(source(root, relative, overrides), name, relative.name == "__init__.py"):
            if found.split(".")[0] == "engine":
                stack.append(found)
    return seen


def isolation_violations(root: Path, overrides: dict) -> list:
    found = []
    starts = [f"engine.varshaphal.{module}" for module in MODULES]
    whole = closure(root, starts, overrides)
    digest = hashlib.sha256("\n".join(sorted(whole)).encode("utf-8")).hexdigest()
    if (len(whole), digest) != (CLOSURE_SIZE, CLOSURE_HASH):
        found.append(f"the closure is {len(whole)} modules, hash {digest[:16]}, not the frozen set")
    for name in sorted(whole):
        if name in FORBIDDEN_MODULES or any(name == prefix or name.startswith(prefix + ".")
                                            for prefix in FORBIDDEN_PREFIXES):
            found.append(f"the closure reaches {name}")
    for module in MODULES:
        start = f"engine.varshaphal.{module}"
        if start != DASHA_ONLY_IN and any(name.startswith("engine.dasha") for name in closure(root, [start], overrides)):
            found.append(f"{module} reaches engine.dasha")
    paths = sorted({path.relative_to(root).as_posix() for path in (root / "engine").rglob("*.py")} | set(overrides))
    for path in paths:
        parts = path.split("/")
        if "varshaphal" in parts or "tests" in parts or not path.startswith("engine/"):
            continue
        name = path[:-3].replace("/", ".").removesuffix(".__init__")
        if any(found_name.startswith("engine.varshaphal")
               for found_name in imports_of(source(root, Path(path), overrides), name, path.endswith("__init__.py"))):
            found.append(f"{path} imports engine.varshaphal")
    return found


def gate_vx3() -> dict:
    found = isolation_violations(ROOT, {})
    members = {member.value for member in ProducingSystem} | {member.name.lower() for member in ProducingSystem}
    if any("tajika" in member or "varsha" in member for member in members):
        found.append("ProducingSystem has a Tajika or Varshaphal member")
    require(not found, f"VX3: {found}")
    aspect = (ROOT / "engine/varshaphal/tajika_aspect.py").read_text(encoding="utf-8")
    saham_text = (ROOT / "engine/varshaphal/saham.py").read_text(encoding="utf-8")
    profile = (ROOT / "engine/astronomy/profile.py").read_text(encoding="utf-8")
    plants = {
        "NC-9": {"engine/varshaphal/tajika_aspect.py": aspect + "\nimport engine.parashari.drishti\n"},
        "NC-10": {"engine/astronomy/profile.py": profile + "\nimport engine.kp\n"},
        "NC-11": {"engine/varshaphal/saham.py": saham_text + "\nimport engine.dasha.tables\n"},
        "NC-12": {"engine/astronomy/planted_reach.py": "import engine.varshaphal.record\n"},
    }
    controls = {}
    for name, overrides in plants.items():
        controls[name] = isolation_violations(ROOT, overrides)
        require(controls[name], f"VX3 {name}: the planted tree was not rejected")
    require(any("reaches engine.parashari.drishti" in text for text in controls["NC-9"]), "NC-9: drishti not named")
    require(any("reaches engine.kp" in text for text in controls["NC-10"]), "NC-10: the transitive reach not named")
    require(any("saham reaches engine.dasha" in text for text in controls["NC-11"]), "NC-11: saham's reach not named")
    require(any("planted_reach.py imports engine.varshaphal" in text for text in controls["NC-12"]), "NC-12 not named")
    return {"closure_modules": CLOSURE_SIZE, "closure_sha256": CLOSURE_HASH,
            "forbidden_prefixes": list(FORBIDDEN_PREFIXES), "forbidden_modules": list(FORBIDDEN_MODULES),
            "engine_dasha_only_in": DASHA_ONLY_IN, "reverse_isolation": "no engine module outside VARSHAPHAL reaches it",
            "producing_system": sorted(member.value for member in ProducingSystem),
            "certificate_isolation_gates": ["TAJIKA_DIGNITY_V1 G2", "TAJIKA_ASPECT_V1 A5", "VARSHESH_V1 V5",
                                            "MUDDA_DASHA_V1 M8", "SAHAM_V1 S8"],
            "controls": controls}


# ------------------------------------------------------------------------------------------------------------- VX4


def categorical(base, components) -> dict:
    """artifact -> {output: state} for the base and the four components with categorical states."""

    found = {"VARSHA_RECORD_V1": {state.output: state for state in base.states}}
    for capability in ("TAJIKA_DIGNITY_V1", "TAJIKA_ASPECT_V1", "VARSHESH_V1", "MUDDA_DASHA_V1"):
        found[capability] = {state.output: state for state in components[capability].states}
    return found


def circular(a: Fraction, b: Fraction) -> Fraction:
    d = (a - b) % 360
    return min(d, 360 - d)


def in_branches(value, state) -> bool:
    return any(circular(Fraction(value) % 360, branch.center) <= branch.radius for branch in state.branches)


def contract_violations(label: str, base, components) -> list:
    found = []
    for artifact, states in categorical(base, components).items():
        for output, state in states.items():
            if state.state == "STABLE" and not (len(state.possible) == 1 and tuple(state.values) == tuple(state.possible)):
                found.append(f"{label} {artifact} {output}: STABLE without one possible value")
            elif state.state == "UNSTABLE" and len(state.possible) < 2:
                found.append(f"{label} {artifact} {output}: UNSTABLE with fewer than two values")
            elif state.state == "UNKNOWN" and not state.reason:
                found.append(f"{label} {artifact} {output}: UNKNOWN without a reason")
            elif state.state not in ("STABLE", "UNSTABLE", "UNKNOWN"):
                found.append(f"{label} {artifact} {output}: state {state.state}")
    for state in components["SAHAM_V1"].states:
        count = len(state.branches)
        if (state.state, count == 1, count >= 2, count == 0) not in (("STABLE", True, False, False),
                                                                    ("BRANCHED", False, True, False),
                                                                    ("UNKNOWN", False, False, True)) or \
                (state.state == "UNKNOWN" and not state.reason):
            found.append(f"{label} SAHAM_V1 {state.number}: {state.state} with {count} branches")
    return found


def containment(label: str, narrow_base, narrow, wide_base, wide, tally: dict, recorded_only=False) -> dict:
    """Per artifact, the violations of s4.3 VX4's containment rule (narrower attained within wider possible)."""

    found = {capability: [] for capability in ("VARSHA_RECORD_V1",) + tuple(dict(COMPONENTS))}
    wide_states = categorical(wide_base, wide)
    for artifact, states in categorical(narrow_base, narrow).items():
        for output, state in states.items():
            claim = wide_states[artifact][output]
            if claim.state == "UNKNOWN" and not claim.possible:
                tally["no_claim"] += 1
                continue
            tally["categorical"] += 1
            if not all(value in claim.possible for value in state.values):
                found[artifact].append(f"{label} {output}: {list(state.values)} not in {list(claim.possible)}")
    wide_saham = {state.number: state for state in wide["SAHAM_V1"].states}
    for value in narrow["SAHAM_V1"].at_recorded_birth:
        claim = wide_saham[value.number]
        if claim.state == "UNKNOWN":
            tally["no_claim"] += 1
            continue
        for item in value.values:
            tally["saham"] += 1
            if not in_branches(item, claim):
                found["SAHAM_V1"].append(f"{label} saham {value.number}: {float(item):.9f} in no branch")
    if recorded_only:
        return found
    wide_values = {(v.aspecting, v.aspected): v for v in wide["TAJIKA_ASPECT_V1"].values}
    for value in narrow["TAJIKA_ASPECT_V1"].values:
        claim = wide_values[(value.aspecting, value.aspected)]
        if claim.state == "UNKNOWN" or claim.infimum is None:
            tally["no_claim"] += 1
            continue
        tally["aspect_value"] += 1
        if not claim.infimum <= value.at_recorded <= claim.supremum:
            found["TAJIKA_ASPECT_V1"].append(f"{label} value {value.aspecting}.{value.aspected}: outside the enclosure")
    wide_strength = {s.planet: s for s in wide["TAJIKA_DIGNITY_V1"].strengths}
    for strength in narrow["TAJIKA_DIGNITY_V1"].strengths:
        claim = wide_strength[strength.planet]
        if claim.infimum is None or claim.supremum is None:
            tally["no_claim"] += 1
            continue
        tally["strength"] += 1
        if not Fraction(claim.infimum) <= Fraction(strength.at_recorded_longitude) <= Fraction(claim.supremum):
            found["TAJIKA_DIGNITY_V1"].append(f"{label} strength {strength.planet}: outside the enclosure")
    sample = dict(narrow["MUDDA_DASHA_V1"].at_recorded_birth)
    cells = [cell for cell in wide["MUDDA_DASHA_V1"].cells if cell.nakshatra == sample["nakshatra"]]
    if sample["cell"] is None or sample["fraction"] is None:
        tally["no_claim"] += 1
    elif not cells or cells[0].state != "ENCLOSED":
        found["MUDDA_DASHA_V1"].append(f"{label}: the wider component has no enclosed cell for nakshatra "
                                       f"{sample['nakshatra']}")
    else:
        claim = cells[0]
        tally["mudda_fraction"] += 1
        if not claim.fraction_low <= sample["fraction"] <= claim.fraction_high:
            found["MUDDA_DASHA_V1"].append(f"{label}: fraction outside [{claim.fraction_low}, {claim.fraction_high}]")
        own = narrow["MUDDA_DASHA_V1"].cells[sample["cell"]]
        for boundary in own.boundaries:
            wide_boundary = claim.boundaries[boundary.index]
            if boundary.nominal is None or wide_boundary.state != "ENCLOSED":
                tally["no_claim"] += 1
                continue
            tally["mudda_boundary"] += 1
            if not wide_boundary.low <= boundary.nominal <= wide_boundary.high:
                found["MUDDA_DASHA_V1"].append(f"{label}: boundary {boundary.index} outside its enclosure")
    return found


def merged(results: list) -> dict:
    out = {}
    for result in results:
        for artifact, items in result.items():
            out.setdefault(artifact, []).extend(items)
    return out


def non_vacuity(w: dict) -> list:
    found = []
    _s, _e, _b, base, components = w["hour"]
    if not any(state.state == "UNSTABLE" for state in base.states):
        found.append("the hour base has no UNSTABLE output")
    states = categorical(base, components)
    for capability in ("TAJIKA_DIGNITY_V1", "TAJIKA_ASPECT_V1", "VARSHESH_V1"):
        if all(state.state == "STABLE" for state in states[capability].values()):
            found.append(f"{capability} is STABLE everywhere at hour")
        realized = [len({tuple(categorical(sample[3], sample[4])[capability][output].values) for sample in w["samples"]})
                    for output in states[capability]]
        if max(realized) < 2:
            found.append(f"the samples realize one value of every {capability} output")
    if all(state.state == "STABLE" for state in components["SAHAM_V1"].states):
        found.append("SAHAM_V1 is STABLE everywhere at hour")
    mudda = components["MUDDA_DASHA_V1"]
    recorded = dict(mudda.at_recorded_birth)
    cell = mudda.cells[recorded["cell"]] if recorded["cell"] is not None else None
    if cell is None or cell.fraction_high <= cell.fraction_low or \
            not any(b.state == "ENCLOSED" and b.high > b.low for b in cell.boundaries):
        found.append("MUDDA_DASHA_V1's recorded cell has no width at hour")
    if len({dict(sample[4]["MUDDA_DASHA_V1"].at_recorded_birth)["fraction"] for sample in w["samples"]}) < 2:
        found.append("the samples' mudda fractions are all equal")
    return found


def collapse(annual):
    recorded = dict(annual.at_recorded_birth)
    states = tuple(state if recorded.get(state.output) is None else
                   record.OutputState(state.output, "STABLE", (recorded[state.output],), (recorded[state.output],), "")
                   for state in annual.states)
    rj, nj, nrj = annual.return_julian_day, annual.natal_julian_day, annual.next_return_julian_day
    cell = record.Cell(rj, rj, tuple((output, recorded.get(output)) for output in record.OUTPUTS))
    return dataclasses.replace(annual, states=states, natal_interval=(nj, nj), return_interval=(rj, rj),
                               next_return_interval=(nrj, nrj), cells=(cell,))


def gate_vx4(folder: Path, w: dict) -> dict:
    tally = {"categorical": 0, "saham": 0, "aspect_value": 0, "strength": 0, "mudda_fraction": 0, "mudda_boundary": 0,
             "no_claim": 0}
    found = []
    for name in ("second", "minute", "hour"):
        _s, _e, _b, base, components = w[name]
        found += contract_violations(name, base, components)
    for sample in w["samples"]:
        found += contract_violations(f"sample {sample[0]}", sample[3], sample[4])
    nesting = merged([containment(f"{narrow} in {wide}", w[narrow][3], w[narrow][4], w[wide][3], w[wide][4], tally,
                                  recorded_only=True)
                      for narrow, wide in (("second", "minute"), ("minute", "hour"), ("second", "hour"))])
    # (a) saham's nesting check is the shared recorded value within a branch at each precision.
    for name in ("second", "minute", "hour"):
        for value in w[name][4]["SAHAM_V1"].at_recorded_birth:
            claim = {state.number: state for state in w[name][4]["SAHAM_V1"].states}[value.number]
            if claim.state != "UNKNOWN" and not all(in_branches(item, claim) for item in value.values):
                nesting["SAHAM_V1"].append(f"{name} saham {value.number}: the recorded value in no branch")
    samples = merged([containment(f"sample {sample[0]}", sample[3], sample[4], w["hour"][3], w["hour"][4], tally)
                      for sample in w["samples"]])
    found += [item for items in nesting.values() for item in items] + [item for items in samples.values() for item in items]
    found += non_vacuity(w)
    require(not found, f"VX4: {found[:12]}")

    def sample_check(wide_base, wide_components):
        scratch = dict.fromkeys(tally, 0)
        return merged([containment(f"sample {sample[0]}", sample[3], sample[4], wide_base, wide_components, scratch)
                       for sample in w["samples"]])

    controls = {}
    # NC-13: the hour half-width replaced by 1 s for one issuance, in fresh stores.
    nc13 = Stores(folder, "nc13")
    try:
        with p1.swap("PRECISION_HALF_WIDTH", dict(record.PRECISION_HALF_WIDTH, hour=1.0)):
            _e, _b, base13, components13 = chain(nc13, W_CENTER, "hour")
    finally:
        nc13.close()
    caught = sample_check(base13, components13)
    controls["NC-13"] = {artifact: len(items) for artifact, items in caught.items()}
    missing = [artifact for artifact, count in controls["NC-13"].items() if not count]
    require(not missing, f"VX4 NC-13: not caught for {missing}")
    # NC-14: one component at a time, from the true hour base through a collapsing loader.
    stores, _e, _b, base, components = w["hour"]
    real = record._load_base
    nc14 = {}
    for capability, module in COMPONENTS:
        def loader(store, entities, identity, real=real):
            annual, bound = real(store, entities, identity)
            return collapse(annual), bound
        with p1.swap("_load_base", loader):
            mutated = module.issue_component(stores.store, stores.entities, base.identity)
        caught = sample_check(base, dict(components, **{capability: mutated}))
        nc14[capability] = len(caught[capability])
    controls["NC-14"] = nc14
    missing = [capability for capability, count in nc14.items() if not count]
    require(not missing, f"VX4 NC-14: not caught for {missing}")
    hour_base, hour_components = w["hour"][3], w["hour"][4]
    summary = {
        "precisions": {name: {"unstable_base_outputs": sorted(s.output for s in w[name][3].states if s.state != "STABLE"),
                              "non_stable": {capability: sum(1 for s in states.values() if s.state != "STABLE")
                                             for capability, states in categorical(w[name][3], w[name][4]).items()},
                              "saham_non_stable": sum(1 for s in w[name][4]["SAHAM_V1"].states if s.state != "STABLE")}
                       for name in ("second", "minute", "hour")},
        "samples": list(W_SAMPLES),
        "hour_mudda_fraction": [str(c.fraction_low) + " to " + str(c.fraction_high) for c in
                                hour_components["MUDDA_DASHA_V1"].cells if c.state == "ENCLOSED"],
        "comparisons": tally,
        "unstable_base_at_hour": sorted(s.output for s in hour_base.states if s.state == "UNSTABLE"),
    }
    return {"summary": summary, "controls": controls,
            "no_claim_rule": "an UNKNOWN with a failure reason and no possible set, or no enclosure, makes no claim; "
                             "it is counted, not tested"}


# ------------------------------------------------------------------------------------------------------------- VX5


def component_unit(found, component, capability, cut, polarity, system=FIXTURE_SYSTEM):
    keys = set(found.output_keys) | {f"component:{capability}:{component.identity}"}
    if capability == "VARSHESH_V1":
        keys |= {f"component:TAJIKA_DIGNITY_V1:{component.dignity_component}",
                 f"component:TAJIKA_ASPECT_V1:{component.aspect_component}"}
    if cut is independence.Cut.CHART:
        keys.add(f"origin:entity:{found.entity}")
    name = f"annual:{capability}:{component.identity}"
    return independence.SupportUnit(unit=name, members=(name,), system=system, origin=f"entity:{found.entity}",
                                    polarity=polarity, dependencies=frozenset(keys))


def admit_component(unit, component, capability, stores, cut, natal_system, folder):
    """The harness for a component unit: admitted only as the resolver's own output for a verified component."""

    if unit.unit != f"annual:{capability}:{component.identity}":
        raise VarshaRecordError("a component unit is named annual:<CAPABILITY>:<identity>")
    reason = resolve_component(stores, capability, component, folder)
    if reason:
        raise VarshaRecordError(f"the component is not admitted: {reason}")
    expected = component_unit(lineage(stores.store, stores.entities, component.base), component, capability, cut,
                              unit.polarity)
    if (unit.unit, unit.members, unit.origin) != (expected.unit, expected.members, expected.origin) or \
            (unit.dependencies is not None and unit.dependencies != expected.dependencies):
        raise VarshaRecordError("the unit differs from the resolver's output for its component")
    if unit.system not in (FIXTURE_SYSTEM, natal_system):
        raise VarshaRecordError("the unit's system is neither the fixture label nor the natal system")
    return unit


def figure(units, cut):
    found = independence.compute(units, cut)
    return {"separation": found.separation, "independence": found.independence,
            "pair_classes": {name: count for name, count in found.pair_classes if count},
            "unavailable": len(found.unavailable)}


def expected(separation, independence_, classes, unavailable=0):
    return {"separation": separation, "independence": independence_, "pair_classes": classes, "unavailable": unavailable}


EXPECTED = {
    "X1_factor": expected(2, 1, {"shared": 15, "unknown": 6}),
    "X1_chart": expected(1, 1, {"shared": 21}),
    "X2_factor": expected(2, 2, {"shared": 15, "independent": 6}),
    "X2_chart": expected(2, 2, {"shared": 15, "independent": 6}),
    "X3_factor": expected(2, 1, {"unknown": 1}),
    "X3_chart": expected(1, 1, {"shared": 1}),
    "X4_factor": expected(3, 2, {"shared": 30, "independent": 6, "unknown": 42}),
    "X4_chart": expected(2, 2, {"shared": 36, "independent": 6, "unknown": 36}),
    "NC-19_factor": expected(1, 1, {"unknown": 1}, 1),
    "NC-19_chart": expected(1, 1, {"unknown": 1}, 1),
}


def gate_vx5(folder: Path) -> dict:
    path = folder / "vx5"
    path.mkdir()
    evidence = EvidenceStore(path / "evidence.sqlite", natal_verifier=natal.verify_natal_item)
    store = VarshaphalStore(path / "varshaphal.sqlite")
    stores = Stores.__new__(Stores)
    stores.entities, stores.store, stores.own_entities = evidence.entities, store, False
    try:
        rule = RuleId.from_number(1)
        evidence.register_rule(rule_registry.for_evidence(rule, 1, "base").rule_version(rule, 1, "base"))
        entities = evidence.entities
        ent_a = entities.persist(p1.person(p1.chart(p1.FIRING, *p1.AH_PLACE)))
        ent_b = entities.persist(p1.person(p1.chart(p1.SUBSTITUTE, *p1.AH_PLACE)))
        at = ChartReference(1, "natal")
        kernel = natal.kernel_chart(natal.entity_chart(evidence, ent_a, at))
        fired = [item for item in interpretation.apply_rule(kernel, rule, 1).records if item.fired]
        evd = natal.project(evidence, fired[0], kernel, ent_a, at)
        bases, components = {}, {}
        for label, owner in (("A", ent_a), ("B", ent_b)):
            binding = bind(store, entities, owner, 1, "natal")
            bases[label] = issue(store, entities, binding.identity, p1.R7_YEARS, VARSHAPHAL_TAJIKA)
            components[label] = issue_all(stores, bases[label].identity)
        found = {label: lineage(store, entities, base.identity) for label, base in bases.items()}
        # NC-18's altered base: VAR-A's base with Mars moved one degree, resealed, in a separate store with A's binding.
        forged = Stores(path, "nc18", entities=entities)
        a_binding = record._load_base(store, entities, bases["A"].identity)[1]
        forged.store._put_binding(a_binding.identity, a_binding.entity, a_binding.revision, a_binding.chart_label,
                                  a_binding.parent_profile, store._binding_payload(a_binding.identity))
        holder = Stores.__new__(Stores)
        holder.entities, holder.store, holder.own_entities = entities, store, False
        moved_base, moved_payload = resealed(holder, bases["A"], planets=tuple(
            (planet, longitude + (1.0 if planet == "Mars" else 0.0), speed)
            for planet, longitude, speed in bases["A"].planets))
        forged.store._put_base(moved_base.identity, a_binding.identity, p1.R7_YEARS, moved_payload)
        altered_base = moved_base.identity
        figures, controls, natal_system = {}, {}, None

        def units_of(label, cut, polarity):
            made = [p1.admit(p1.adapter(found[label], cut, polarity), store, entities, cut, natal_system)]
            for capability, component in components[label].items():
                made.append(admit_component(component_unit(found[label], component, capability, cut, polarity),
                                            component, capability, stores, cut, natal_system, path))
            return made

        for cut in independence.Cut:
            natal_unit = convergence_dependencies.support_units(evidence, [evd], cut)[0]
            natal_system, polarity = natal_unit.system, natal_unit.polarity
            if natal_unit.origin != f"entity:{ent_a.value}" or natal_unit.dependencies is None:
                raise AuditFailure("VX5: EVD-1 is not a factor-complete natal unit on ENT-A")
            units_a, units_b = units_of("A", cut, polarity), units_of("B", cut, polarity)
            figures[f"X1_{cut.value}"] = figure([natal_unit] + units_a, cut)
            figures[f"X2_{cut.value}"] = figure([natal_unit] + units_b, cut)
            alone = [figure([natal_unit, unit], cut) for unit in units_a[1:]]
            if any(item != alone[0] for item in alone):
                raise AuditFailure(f"VX5: X3 differs between components at the {cut.value} cut: {alone}")
            figures[f"X3_{cut.value}"] = alone[0]
            figures[f"X4_{cut.value}"] = figure([natal_unit] + units_a + units_b, cut)
            # Controls.
            capability, component = "SAHAM_V1", components["A"]["SAHAM_V1"]
            honest = component_unit(found["A"], component, capability, cut, polarity)
            relabelled = dataclasses.replace(honest, origin=f"entity:{p1.EntityId.from_number(p1.UNUSED_NUMBER).value}")
            outcome = {}
            for name, unit, owner in (
                    ("NC-15", relabelled, component),
                    ("NC-16", dataclasses.replace(honest, dependencies=frozenset(
                        {f"component:{capability}:{component.identity}"} |
                        ({f"origin:entity:{ent_a.value}"} if cut is independence.Cut.CHART else set()))), component)):
                try:
                    admit_component(unit, owner, capability, stores, cut, natal_system, path)
                    outcome[name] = None
                except VarshaRecordError as error:
                    outcome[name] = shown(error)
            outcome["NC-15_counterfactual_independence"] = figure([natal_unit, relabelled], cut)["independence"]
            absent = recomputed(capability, component, base="b" * 64)
            try:
                admit_component(component_unit(found["A"], absent, capability, cut, polarity), absent, capability,
                                stores, cut, natal_system, path)
                outcome["NC-17"] = None
            except VarshaRecordError as error:
                outcome["NC-17"] = shown(error)
            moved = recomputed(capability, component, base=bases["B"].identity)
            try:
                admit_component(component_unit(found["A"], moved, capability, cut, polarity), moved, capability, stores,
                                cut, natal_system, path)
                outcome["NC-18"] = None
            except VarshaRecordError as error:
                outcome["NC-18"] = shown(error)
            try:
                made = saham.issue_component(forged.store, forged.entities, altered_base)
                admit_component(component_unit(lineage(forged.store, entities, altered_base), made, capability, cut,
                                               polarity), made, capability, forged, cut, natal_system, path)
                outcome["NC-18_altered_base"] = None
            except (VarshaRecordError, saham.SahamError) as error:
                outcome["NC-18_altered_base"] = shown(error)
            withheld = dataclasses.replace(honest, dependencies=None)
            admit_component(withheld, component, capability, stores, cut, natal_system, path)
            figures[f"NC-19_{cut.value}"] = figure([natal_unit, withheld], cut)
            controls[cut.value] = outcome
            for name in ("NC-15", "NC-16", "NC-17", "NC-18", "NC-18_altered_base"):
                require(outcome[name], f"VX5 {name} ({cut.value}): not refused")
        require(controls["factor"]["NC-15_counterfactual_independence"] == 2,
                "VX5 NC-15: the counterfactual is not the reduction the refusal protects")
        require(figures == EXPECTED, f"VX5: the figures are not s4.3's: {figures}")
        db = sqlite3.connect(str(path / "evidence.sqlite"))
        try:
            items = db.execute("SELECT COUNT(*) FROM evidence_items").fetchone()[0]
            rules = db.execute("SELECT COUNT(*) FROM registered_rule_versions").fetchone()[0]
        finally:
            db.close()
        require((items, rules) == (1, 1), f"VX3(c): the evidence store holds {items} items and {rules} rules")
    finally:
        if "forged" in locals():
            forged.close()
        store.close()
        evidence.close()
    return {"figures": figures, "expected_equal": True, "controls": controls,
            "evidence_store": {"items": items, "registered_rules": rules},
            "resolver": "verification-only, in this audit; nothing it makes is persisted"}


# ------------------------------------------------------------------------------------------------------------ main


def main():
    report = {"schema": "ace-varshaphal-exit-audit-v1", "adr": "ADR-0160", "frozen_in": "ADR-0160 s4",
              "phase_exit_declared": False}
    try:
        report["VX1"] = gate_vx1()
        report["VX3"] = gate_vx3()
        with tempfile.TemporaryDirectory(prefix="varshaphal_exit_") as name:
            folder = Path(name)
            w, opened = {}, []
            try:
                for precision in ("second", "minute", "hour"):
                    stores = Stores(folder, f"w_{precision}")
                    opened.append(stores)
                    entity, binding, base, components = chain(stores, W_CENTER, precision)
                    w[precision] = (stores, entity, binding, base, components)
                samples = []
                sample_stores = Stores(folder, "w_samples")
                opened.append(sample_stores)
                for offset in W_SAMPLES:
                    if offset == 0:
                        _s, entity, binding, base, components = w["second"]
                    else:
                        entity, binding, base, components = chain(sample_stores, local(offset), "second")
                    samples.append((offset, entity, binding, base, components))
                w["samples"] = samples
                report["VX4"] = gate_vx4(folder, w)
                report["VX2"] = gate_vx2(folder, w)
            finally:
                for stores in opened:
                    stores.close()
            report["VX5"] = gate_vx5(folder)
    except AuditFailure as error:
        fail(str(error))
    report["VX6"] = {
        "solar_return_external_reference": "SOLAR_RETURN_V1 gates C (IAE 2027) and D (Meeus VSOP87): PASS (VX1)",
        "tajika_aspects_never_through_parashari_drishti": "TAJIKA_ASPECT_V1 A5 (VX1) and VX3",
        "mudda_dasha_full_dasha_requirements": "MUDDA_DASHA_V1 M1 to M11 (VX1)",
        "derived_relationship_edges_to_the_parent_natal_chart": "VX2(c); VARSHA_RECORD_V1 R1 and R7 (VX1)",
        "exit_path_count": "VX5 X1 to X4 with NC-15 to NC-19; VARSHA_RECORD_V1 R7 (VX1)"}
    report["VX7"] = {"holdouts": "none drawn or read",
                     "branch_diff": "the audit script, its report, one CI step and the records (ADR-0160 s5)",
                     "not_verified_here": ["each certifier's regeneration (CI's same run and its drift gate)",
                                           "predictive validity, any interpretation or prediction",
                                           "statistical dependence of annual and natal evidence (a structural count only)",
                                           "issuer authentication of a coherent forgery (ADR-0150 s2)",
                                           "the classical sources beyond each package's own witnesses"]}
    report["VX8"] = ("no volatile field; CI reproduces this report byte for byte under Python 3.11 and 3.12. Record "
                     "identities are host-dependent (ADR-0160 s5, F1: the natal parent's identity hashes the whole snapshot, "
                     "whose Pluto differs by a few ULPs between hosts); refusal texts show them as <identity>")
    report["result"] = "PASS"
    OUT.mkdir(parents=True, exist_ok=True)
    text = json.dumps(report, indent=2, sort_keys=True, default=str) + "\n"
    (OUT / "exit_audit.json").write_text(text, encoding="utf-8", newline="\n")
    lines = ["VARSHAPHAL integrated exit audit (ADR-0160 s4): PASS",
             f"VX1 {len(CAPABILITIES)} capabilities certified at their ratified bytes ({len(RATIFIED_BLOBS)} blobs); "
             f"NC-1, NC-2 rejected",
             f"VX2 shared base lineage: {len(COMPONENTS)} components per base, reissue identical; NC-3 to NC-8 rejected",
             f"VX3 isolation: closure {CLOSURE_SIZE} modules {CLOSURE_HASH[:16]}; NC-9 to NC-12 rejected",
             f"VX4 propagation: {json.dumps(report['VX4']['summary']['comparisons'], sort_keys=True)}; "
             f"NC-13 {json.dumps(report['VX4']['controls']['NC-13'], sort_keys=True)}; "
             f"NC-14 {json.dumps(report['VX4']['controls']['NC-14'], sort_keys=True)}",
             "VX5 path count: " + "; ".join(f"{name} S{value['separation']} I{value['independence']}"
                                            for name, value in sorted(report["VX5"]["figures"].items())),
             "The phase exit is not declared (ADR-0160 s1)."]
    (OUT / "exit_audit.console.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
