"""GAP-1 `PANCHANGA_TRANSITION_V1`: the certification registration generator (ADR-0175; ADR-0164 s7; ADR-0166 s2).

The frozen certifier (`scripts/certify_panchanga_transitions.py`, frozen at `4edfaa6`) writes only its run record and run
report. It cannot write `certification/PANCHANGA_TRANSITION_V1_certification.json`, and it must not change. This script
writes that artifact, and only that file, derived exclusively from the verified complete certification run at F2: the
official CI replay, run 52677067534 at head `b8aeea8`, which the CEO passed and the owner ratified (ADR-0175).

Inputs (all committed; nothing is read from the network, the CI service or the git history):
  reports/panchanga_transition_v1/official_run_52677067534.json   the exact screened run record that run uploaded
  reports/panchanga_transition_v1/holdout_record.json             the single draw's aggregate record (ADR-0173 s3)
  engine/astrology/panchanga_transitions.py, the frozen certifier the code the run certified (blob ids pinned at P)
  .github/workflows/ci.yml                                         the freeze pin the run used

Every input is checked against the evidence pinned below, and the run report that the owner ratified (SHA-256
`ddc2852c...`) is re-derived from the run record by the frozen certifier's own `run_report` and `public_safe`, byte for
byte. Any departure refuses: no artifact is written (fail closed). Nothing in the artifact is computed now: it has no
generation date, environment or timing of its own, so the same inputs always give the same bytes.

Usage:
  python scripts/register_panchanga_transition_certification.py           check: the committed artifact reproduces
  python scripts/register_panchanga_transition_certification.py --write   write it (refuses on any failed check)

Exit 0 = PASS, 1 = FAIL or refused.

It writes no `reports/certification/` file (unlike `certification_support.emit`), so it adds exactly one tracked
evidence file. It runs no gate, no oracle and no draw.
"""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

ARTIFACT_NAME = "PANCHANGA_TRANSITION_V1_certification.json"
ARTIFACT = ROOT / "certification" / ARTIFACT_NAME
RUN_RECORD = "reports/panchanga_transition_v1/official_run_52677067534.json"
HOLDOUT_RECORD = "reports/panchanga_transition_v1/holdout_record.json"
MODULE = "engine/astrology/panchanga_transitions.py"
CERTIFIER = "scripts/certify_panchanga_transitions.py"
WORKFLOW = ".github/workflows/ci.yml"
GENERATOR = "scripts/register_panchanga_transition_certification.py"

#: The verified F2 run (ADR-0174 s5, ADR-0175). Pinned from the run itself and its uploaded, manifest-verified files.
PINS = {
    "freeze_commit": "4edfaa69d36410e586eb4dc0cd0dd33196452ff6",          # P (ADR-0173 s2)
    "head_sha": "b8aeea81bfab96889998cd21a708145c1505eb6a",               # F2 (ADR-0174 s4)
    "merge_sha": "aef2ebf59ebc194df8fea0f7135a4d57096f0f17",              # refs/pull/89/merge: f920f14 + F2, F2's tree
    "run_id": "52677067534",
    "run_record_sha256": "e1b1104b8f7541460612577772fbd6bde7734d2c4e409729b66025e0eff04a7c",
    "run_report_sha256": "ddc2852ce1883d1f7a749b3afc4e841469e7c33c219ec8a3259ff4a12cce9706",   # ratified (ADR-0174 s3)
    "run_manifest_sha256": "d59895533c5f4e51602a73f09f33120e2c4ac8a9a5eb5190327c185d5a37b8e3",
    "holdout_record_sha256": "ef42749081bccb9a973baae083fee00985a28c0a7e5e6148869716344cefc405",  # ADR-0173 s3
    "module_blob": "79eef14b413401050ac5b8de222dfd823bf9ee51",             # P:engine/astrology/panchanga_transitions.py
    "certifier_blob": "6f9d75f90a77f3e51b91fef6a682d88bb3b359da",          # P:scripts/certify_panchanga_transitions.py
}

#: Gate L (ADR-0164 s8): 4 of 4 CI jobs green at the exact head. The conclusions of run 52677067534's jobs.
GATE_L_JOBS = (
    ("governance gate (identifier families, document structure)", "success"),
    ("no-oracle gate (network guard on a subset, see header) (3.11)", "success"),
    ("no-oracle gate (network guard on a subset, see header) (3.12)", "success"),
    ("oracle gate (PyJHora, hash-pinned)", "success"),
)

#: The gates of the run report, in the certifier's order. Exactly these, each PASS.
RUN_GATES = ("F", "A", "B", "D", "E", "H", "G", "I", "J", "K", "C")
GATE_C_CASES = 300

#: ADR-0164 s9, and the ADR-0164 s11.9 condition, stated in the artifact.
EXPLICIT_NON_CLAIMS = (
    "No local-day, vara or daylight division (GAP-2).",
    "No Muhurta rule and no U assignment.",
    "No nakshatra transitions (outside GAP-1's scope).",
    "No change to PANCHANGA_V1's classification or to TRANSIT_V1.",
    "No protected Muhurta material is used.",
    "The 50 arcsec reference budget is relative to the reference standard TRANSIT_V1 certifies, not an absolute "
    "astronomical accuracy claim.",
    "Completeness holds outside the reported uncertainty bands only, conditional on PR-1b and PR-2 (ADR-0164 s11.9).",
    "Not a production analytical input: no production path calls panchanga_transitions (certified support).",
)

SCOPE = ("Tithi, karana and yoga transition instants (ADR-0164 as ratified under ADR-0165), for windows of at most 40 "
         "days inside the supported coverage C, under the two certified profiles parashari_lahiri and kp_krishnamurti, "
         "with every reported instant enclosed by its uncertainty band. Certified from the official CI replay at F2.")


class RegistrationRefused(RuntimeError):
    """An input departs from the verified F2 run. Nothing is written."""


def git_blob_id(data: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def _load(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def frozen_certifier():
    """The frozen certifier, imported only to use its own report definition (`run_report`, `public_safe`)."""

    sys.path.insert(0, str(ROOT / "scripts"))
    import certify_panchanga_transitions as certifier  # noqa: E402 - the frozen certifier, read, never changed
    return certifier


def read_inputs(root: Path = ROOT) -> dict:
    return {
        "run_record": (root / RUN_RECORD).read_bytes(),
        "holdout_record": (root / HOLDOUT_RECORD).read_bytes(),
        "module": (root / MODULE).read_bytes(),
        "certifier": (root / CERTIFIER).read_bytes(),
        "workflow": (root / WORKFLOW).read_text(encoding="utf-8"),
    }


def _require(problems: list[str], condition: bool, message: str) -> None:
    if not condition:
        problems.append(message)


def verify(inputs: dict, pins: dict = PINS, certifier=None) -> dict:
    """Every check against the verified F2 run. Returns the parsed run record; raises RegistrationRefused listing every
    failed check."""

    certifier = certifier or frozen_certifier()
    problems: list[str] = []
    raw = inputs["run_record"]
    _require(problems, hashlib.sha256(raw).hexdigest() == pins["run_record_sha256"],
             "R1 the run record is not the exact file run 52677067534 uploaded (SHA-256 differs)")
    try:
        record = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise RegistrationRefused(f"R1 the run record is not JSON: {error}") from error
    if not isinstance(record, dict):
        raise RegistrationRefused("R1 the run record is not a JSON object")

    safe, withheld, cut = certifier.public_safe(record)
    _require(problems, not withheld and not cut and safe == record,
             f"R2 the run record is not public-safe as committed (withheld {withheld}, cut {cut})")

    report_bytes = (json.dumps(certifier.public_safe(certifier.run_report(record))[0], indent=1) + "\n").encode("utf-8")
    _require(problems, hashlib.sha256(report_bytes).hexdigest() == pins["run_report_sha256"],
             "R3 the run report derived from the run record is not the ratified report (SHA-256 differs)")

    _require(problems, record.get("component") == "PANCHANGA_TRANSITION_V1", "R4 component is not PANCHANGA_TRANSITION_V1")
    _require(problems, record.get("certifier") == CERTIFIER, "R4 the record names another certifier")
    _require(problems, record.get("mode") == "OFFICIAL (the CI oracle job)", "R4 the run is not the official CI run")
    _require(problems, record.get("verdict") == "PASS_PENDING_L", "R4 the run verdict is not PASS_PENDING_L")
    _require(problems, record.get("official") == {"result": "PASS", "problems": []},
             "R4 the official decision is not PASS with no problems")
    runtime = record.get("runtime_seconds")
    _require(problems, isinstance(runtime, (int, float)) and not isinstance(runtime, bool)
             and 0 < runtime <= certifier.RUN_BUDGET_S,
             f"R4 runtime {runtime!r} s is not within the {certifier.RUN_BUDGET_S} s budget")
    _require(problems, record.get("ci") == {"run_id": pins["run_id"], "sha": pins["merge_sha"], "job": "oracle"},
             "R4 the record is not the oracle job of run 52677067534 at the F2 merge ref")
    freeze = pins["freeze_commit"]
    _require(problems, record.get("freeze_commit") == freeze and record.get("source_revision") == freeze,
             "R4 the run's freeze commit or source revision is not P")
    _require(problems, (record.get("L") or {}).get("result") == "PENDING (CI)",
             "R4 Gate L inside the run is not PENDING (CI)")

    gates = record.get("gates")
    if not isinstance(gates, dict):
        raise RegistrationRefused("R5 the run record has no gates")
    _require(problems, list(gates) == list(RUN_GATES), f"R5 the run's gates are {list(gates)}, not {list(RUN_GATES)}")
    for name in RUN_GATES:
        _require(problems, (gates.get(name) or {}).get("result") == "PASS", f"R5 gate {name} is not PASS")
    gate_c = gates.get("C") or {}
    _require(problems, gate_c.get("cases") == GATE_C_CASES and gate_c.get("failed_cases") == 0,
             f"R5 Gate C is not {GATE_C_CASES} judged cases with none failed")
    _require(problems, not certifier.gate_c_problems(gate_c), "R5 the frozen certifier rejects Gate C")

    _require(problems, hashlib.sha256(inputs["holdout_record"]).hexdigest() == pins["holdout_record_sha256"],
             "R6 the holdout record is not the single draw's record (SHA-256 differs)")
    try:
        recorded = json.loads(inputs["holdout_record"].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise RegistrationRefused(f"R6 the holdout record is not JSON: {error}") from error
    _require(problems, not certifier.validate_holdout_record(recorded), "R6 the frozen certifier rejects the holdout record")
    held = record.get("holdout") or {}
    _require(problems, held.get("mode") == "verification" and held.get("verified") is True
             and held.get("matches_record") is True and held.get("result") == "PASS",
             "R6 the run's holdout is not a verified replay matching the record")
    _require(problems, isinstance(recorded, dict) and all(held.get(key) == value for key, value in recorded.items()),
             "R6 the run's holdout aggregates differ from the committed record")
    _require(problems, not certifier.holdout_problems(held), "R6 the frozen certifier rejects the run's holdout")

    _require(problems, git_blob_id(inputs["module"]) == pins["module_blob"],
             f"R7 {MODULE} is not the frozen module of P")
    _require(problems, git_blob_id(inputs["certifier"]) == pins["certifier_blob"],
             f"R7 {CERTIFIER} is not the frozen certifier of P")
    pin = re.findall(r'^\s*GAP1_FREEZE_COMMIT:\s*"([0-9a-f]*)"\s*$', inputs["workflow"], flags=re.M)
    _require(problems, pin == [freeze], f"R7 the CI freeze pin is {pin}, not exactly P")

    _require(problems, len(GATE_L_JOBS) == 4 and all(conclusion == "success" for _job, conclusion in GATE_L_JOBS),
             "R8 Gate L: not 4 of 4 CI jobs green")
    if problems:
        raise RegistrationRefused("; ".join(problems))
    return record


def derive(inputs: dict, pins: dict = PINS, certifier=None) -> dict:
    """The artifact, derived only from the verified run record (after `verify`) and the declarations."""

    record = verify(inputs, pins, certifier)
    gates = copy.deepcopy(record["gates"])
    gates["holdout"] = {key: value for key, value in record["holdout"].items() if key != "reason"}
    gates["L"] = {"result": "PASS", "requirement": "4 of 4 CI jobs green at the exact head (ADR-0164 s8)",
                  "ci_run_id": pins["run_id"], "head_sha": pins["head_sha"], "merge_sha": pins["merge_sha"],
                  "jobs": [{"job": job, "conclusion": conclusion} for job, conclusion in GATE_L_JOBS]}
    artifact = {
        "schema": "panchanga_transition_v1_certification",
        "adr": "ADR-0175",
        "component": record["component"],
        "design": record["design"],
        "date": record["date"],
        "scope": SCOPE,
        "freeze_commit": record["freeze_commit"],
        "certifier": record["certifier"],
        "pyswisseph": record["pyswisseph"],
        "completeness": record["completeness"],
        "source": {
            "derivation": "derived exclusively from the verified complete certification run at F2; nothing recomputed",
            "generator": GENERATOR,
            "ci_run_id": pins["run_id"], "head_sha": pins["head_sha"], "merge_sha": pins["merge_sha"],
            "run_record": RUN_RECORD, "run_record_sha256": pins["run_record_sha256"],
            "run_report_sha256": pins["run_report_sha256"], "run_manifest_sha256": pins["run_manifest_sha256"],
            "holdout_record": HOLDOUT_RECORD, "holdout_record_sha256": pins["holdout_record_sha256"],
            "module_blob": pins["module_blob"], "certifier_blob": pins["certifier_blob"],
        },
        "run": {"verdict": record["verdict"], "official": record["official"],
                "runtime_seconds": record["runtime_seconds"], "budget_seconds": 2400, "python": record["python"]},
        "gates": gates,
        "explicit_non_claims": list(EXPLICIT_NON_CLAIMS),
        "result": "PASS",
    }
    declarations = _load("capability_declarations", "scripts/capability_declarations.py")
    try:
        declarations.apply(artifact, ARTIFACT_NAME)
    except declarations.DeclarationError as error:
        raise RegistrationRefused(f"R9 {error}") from error
    artifact["_artifact_name"] = ARTIFACT_NAME
    return artifact


def render(artifact: dict) -> bytes:
    """The artifact's bytes, in `certification_support.emit`'s format (indent 1, trailing newline, LF)."""

    return (json.dumps(artifact, indent=1) + "\n").encode("utf-8")


def main(argv: list[str]) -> int:
    try:
        data = render(derive(read_inputs()))
    except RegistrationRefused as error:
        print(f"REFUSED: {error}")
        return 1
    if "--write" in argv:
        ARTIFACT.write_bytes(data)
        print(f"wrote certification/{ARTIFACT_NAME} ({len(data)} bytes, SHA-256 {hashlib.sha256(data).hexdigest()})")
        return 0
    try:
        committed = ARTIFACT.read_bytes()
    except OSError as error:
        print(f"FAIL: certification/{ARTIFACT_NAME} is not readable: {error}")
        return 1
    if committed != data:
        print(f"FAIL: certification/{ARTIFACT_NAME} does not reproduce from the verified F2 run")
        return 1
    print(f"PASS: certification/{ARTIFACT_NAME} reproduces exactly from the verified F2 run "
          f"({len(data)} bytes, SHA-256 {hashlib.sha256(data).hexdigest()})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
