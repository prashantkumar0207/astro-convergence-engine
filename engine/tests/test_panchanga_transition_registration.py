"""ADR-0175: the GAP-1 certification registration, its reproducibility, and its negative controls.

`scripts/register_panchanga_transition_certification.py` writes `certification/PANCHANGA_TRANSITION_V1_certification.json`
from the verified F2 run (official CI replay 52677067534). These tests prove:
- the committed artifact reproduces byte for byte from the committed run evidence, and the ratified run report
  (SHA-256 ddc2852c...) is re-derived from the run record by the frozen certifier's own functions;
- every check of the generator refuses a real departure (R1 to R9), each on its own;
- the artifact covers exactly the thirteen ADR-0166 callables, and without it (or with it not PASS) exactly those
  thirteen are uncovered again, so the closed backlog entries are true only because of it;
- the scope-coverage gate's static evidence (S10) and the capability-state gate reject a wrong declaration or a
  missing registration of it.
"""

from __future__ import annotations

import copy
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import check_artifact_drift as drift  # noqa: E402
import check_capability_state as c2  # noqa: E402
import check_reachability as c4  # noqa: E402
import check_scope_coverage as c3  # noqa: E402
import coverage_static  # noqa: E402
import register_panchanga_transition_certification as reg  # noqa: E402

from engine.tests import adr0166_scope as scope  # noqa: E402

NAME = reg.ARTIFACT_NAME
ENTRY_POINT = "engine.astrology.panchanga_transitions.panchanga_transitions"


@pytest.fixture(scope="module")
def certifier():
    return reg.frozen_certifier()


@pytest.fixture(scope="module")
def inputs():
    return reg.read_inputs()


@pytest.fixture(scope="module")
def graph():
    return coverage_static.build_graph(ROOT)


@pytest.fixture(scope="module")
def artifact():
    return json.loads(reg.ARTIFACT.read_text(encoding="utf-8"))


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _repinned(inputs, change):
    """The run record changed by `change`, with R1's pin moved to it, so that the later checks are reached."""

    record = json.loads(inputs["run_record"])
    change(record)
    raw = (json.dumps(record, indent=1) + "\n").encode("utf-8")
    return dict(inputs, run_record=raw), dict(reg.PINS, run_record_sha256=_sha(raw))


def _refusal(inputs, pins, certifier) -> str:
    with pytest.raises(reg.RegistrationRefused) as caught:
        reg.derive(inputs, pins, certifier)
    return str(caught.value)


# ------------------------------------------------------------------------------------------------ reproducibility


def test_the_committed_artifact_reproduces_exactly(inputs, certifier):
    assert reg.render(reg.derive(inputs, certifier=certifier)) == reg.ARTIFACT.read_bytes()


def test_the_check_mode_passes_on_the_committed_tree():
    result = subprocess.run([sys.executable, "-B", str(ROOT / reg.GENERATOR)], capture_output=True, text=True, cwd=ROOT)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.startswith("PASS: certification/PANCHANGA_TRANSITION_V1_certification.json reproduces")


def test_the_ratified_report_is_re_derived_from_the_run_record(inputs, certifier):
    record = json.loads(inputs["run_record"])
    report = certifier.public_safe(certifier.run_report(record))[0]
    data = (json.dumps(report, indent=1) + "\n").encode("utf-8")
    assert _sha(data) == reg.PINS["run_report_sha256"] == \
        "ddc2852ce1883d1f7a749b3afc4e841469e7c33c219ec8a3259ff4a12cce9706"
    assert _sha(inputs["run_record"]) == reg.PINS["run_record_sha256"]


def test_the_artifact_states_the_f2_run_and_gate_l(artifact):
    assert artifact["result"] == "PASS" and artifact["adr"] == "ADR-0175"
    assert artifact["freeze_commit"] == reg.PINS["freeze_commit"]
    assert artifact["source"]["ci_run_id"] == "52677067534"
    assert artifact["source"]["head_sha"] == reg.PINS["head_sha"]
    assert list(artifact["gates"]) == [*reg.RUN_GATES, "holdout", "L"]
    assert all(block["result"] == "PASS" for block in artifact["gates"].values())
    assert artifact["gates"]["holdout"]["matches_record"] is True
    assert [job["conclusion"] for job in artifact["gates"]["L"]["jobs"]] == ["success"] * 4
    assert artifact["run"]["verdict"] == "PASS_PENDING_L" and artifact["run"]["runtime_seconds"] <= 2400
    assert [c["id"] for c in artifact["capabilities"]] == [
        "panchanga.tithi_transitions", "panchanga.karana_transitions", "panchanga.yoga_transitions"]


def test_the_registration_adds_one_evidence_file_and_no_rendered_report():
    tracked = drift.tracked_evidence()
    assert f"certification/{NAME}" in tracked
    assert not [path for path in tracked if path.startswith("reports/certification/") and "transition" in path]


# -------------------------------------------------------------------------------- negative controls: the generator


def test_r1_the_exact_uploaded_bytes_are_required(inputs, certifier):
    tampered = dict(inputs, run_record=inputs["run_record"] + b" ")
    assert "R1 " in _refusal(tampered, reg.PINS, certifier)


@pytest.mark.parametrize(("label", "change", "expected"), [
    ("private string", lambda r: r.update(python="C:\\Users\\someone\\python.exe"), "R2 "),
    ("verdict", lambda r: r.update(verdict="FAIL"), "R4 the run verdict"),
    ("official", lambda r: r.update(official={"result": "FAIL", "problems": ["x"]}), "R4 the official decision"),
    ("runtime", lambda r: r.update(runtime_seconds=2400.1), "R4 runtime"),
    ("run id", lambda r: r["ci"].update(run_id="52589206383"), "R4 the record is not the oracle job"),
    ("merge ref", lambda r: r["ci"].update(sha="2f82f5a37b99f1db0192cb681aaaf87cd0bbf4bc"), "R4 the record is not"),
    ("freeze", lambda r: r.update(freeze_commit="0" * 40), "R4 the run's freeze commit"),
    ("mode", lambda r: r.update(mode="DEVELOPMENT"), "R4 the run is not the official CI run"),
    ("gate fail", lambda r: r["gates"]["A"].update(result="FAIL"), "R5 gate A is not PASS"),
    ("gate missing", lambda r: r["gates"].pop("K"), "R5 the run's gates"),
    ("gate c cases", lambda r: r["gates"]["C"].update(cases=299), "R5 Gate C is not 300"),
    ("holdout replay", lambda r: r["holdout"].update(matches_record=False), "R6 the run's holdout is not a verified"),
    ("holdout aggregates", lambda r: r["holdout"].update(transitions=12740), "R6 the run's holdout aggregates differ"),
])
def test_each_record_check_refuses_on_its_own(inputs, certifier, label, change, expected):
    tampered, pins = _repinned(inputs, change)
    assert expected in _refusal(tampered, pins, certifier), label


def test_r3_a_report_that_is_not_the_ratified_one_refuses(inputs, certifier):
    tampered, pins = _repinned(inputs, lambda r: r["gates"]["B"].update(sweep_instants=450585))
    message = _refusal(tampered, pins, certifier)
    assert message.startswith("R3 ") and "R4" not in message and "R5" not in message


def test_r6_the_holdout_record_must_be_the_single_draw(inputs, certifier):
    tampered = dict(inputs, holdout_record=inputs["holdout_record"].replace(b"12739", b"12738"))
    assert "R6 the holdout record is not the single draw" in _refusal(tampered, reg.PINS, certifier)


@pytest.mark.parametrize(("key", "expected"), [("module", "R7 engine/astrology/panchanga_transitions.py"),
                                               ("certifier", "R7 scripts/certify_panchanga_transitions.py")])
def test_r7_the_frozen_code_must_be_on_disk(inputs, certifier, key, expected):
    tampered = dict(inputs, **{key: inputs[key] + b"\n"})
    assert expected in _refusal(tampered, reg.PINS, certifier)


@pytest.mark.parametrize("workflow_change", [
    lambda w: w.replace(reg.PINS["freeze_commit"], "0" * 40),
    lambda w: w.replace(f'GAP1_FREEZE_COMMIT: "{reg.PINS["freeze_commit"]}"', 'GAP1_FREEZE_COMMIT: ""'),
    lambda w: w + f'\n          GAP1_FREEZE_COMMIT: "{reg.PINS["freeze_commit"]}"\n',
])
def test_r7_the_ci_freeze_pin_must_be_exactly_p(inputs, certifier, workflow_change):
    tampered = dict(inputs, workflow=workflow_change(inputs["workflow"]))
    assert "R7 the CI freeze pin" in _refusal(tampered, reg.PINS, certifier)


def test_r9_a_declaration_that_disagrees_with_the_gates_refuses(inputs, certifier, monkeypatch):
    real_load = reg._load

    def load(name, relative):
        module = real_load(name, relative)
        declaration = module.ARTIFACT_DECLARATIONS[NAME]
        declaration["empty_exercises"] = {k: v for k, v in declaration["empty_exercises"].items() if k != "L"}
        return module

    monkeypatch.setattr(reg, "_load", load)
    assert "R9 " in _refusal(inputs, reg.PINS, certifier)


def test_the_check_mode_fails_on_a_tampered_artifact(tmp_path, monkeypatch, capsys):
    planted = tmp_path / NAME
    planted.write_bytes(reg.ARTIFACT.read_bytes().replace(b'"result": "PASS"', b'"result": "PASS "', 1))
    monkeypatch.setattr(reg, "ARTIFACT", planted)
    assert reg.main(["register"]) == 1
    assert "does not reproduce" in capsys.readouterr().out


# ----------------------------------------------------------------------- reachability: exactly the thirteen callables


def test_the_thirteen_are_covered_and_no_adr0166_finding_is_open(graph):
    report, errors, _graph = c4.build_report(ROOT, ROOT / "certification", graph)
    assert errors == []
    assert all(report["rows"][name]["status"] == "IN_USE_COVERED" for name in scope.CALLABLES)
    assert report["rows"][ENTRY_POINT]["covered"] is True
    assert report["exit_clause_2"]["satisfied"] is True
    assert scope.suspended() == frozenset()
    backlog = json.loads(c4.BACKLOG.read_text(encoding="utf-8"))
    closed = [e for e in backlog["entries"] if e.get("artifact") == NAME]
    assert {e["callable"] for e in closed} == scope.CALLABLES
    assert all(e["status"] == "CLOSED" and e["disposition"] == "RESOLVED_CERTIFIED" and "ADR-0175" in e["evidence"]
               for e in closed)


@pytest.mark.parametrize("variant", ["absent", "not PASS"])
def test_without_a_passing_artifact_exactly_the_thirteen_are_uncovered(graph, tmp_path, variant):
    planted = tmp_path / "certification"
    shutil.copytree(ROOT / "certification", planted)
    if variant == "absent":
        (planted / NAME).unlink()
    else:
        payload = json.loads((planted / NAME).read_text(encoding="utf-8"))
        payload["result"] = "FAIL"
        (planted / NAME).write_text(json.dumps(payload), encoding="utf-8")
    report, _errors, _graph = c4.build_report(ROOT, planted, graph)
    assert set(report["exit_clause_2"]["dead_path_uncovered"]) == scope.CALLABLES
    backlog = json.loads(c4.BACKLOG.read_text(encoding="utf-8"))
    errors = c4.evaluate(report, c4.open_findings(backlog))
    assert sorted(errors) == sorted(e for e in errors if e.startswith("R1 ")) and len(errors) == 13


# ------------------------------------------------------------------------- scope coverage and capability state


def test_s10_rejects_a_gate_the_static_reading_cannot_support(artifact, graph):
    assert c3.check_independent_evidence(NAME, artifact, graph) == []
    planted = copy.deepcopy(artifact)
    planted["capabilities"][0]["members"][0]["exercised_by"].append("E")
    errors = c3.check_independent_evidence(NAME, planted, graph)
    assert any(e.startswith(f"S10 {NAME} gate E declares {ENTRY_POINT}") for e in errors)


def test_s6_rejects_a_member_claiming_a_gate_the_artifact_lacks(artifact, graph):
    planted = copy.deepcopy(artifact)
    planted["capabilities"][1]["members"][1]["exercised_by"].append("Z")
    errors = c3.check_artifact(NAME, planted, {}, graph, ROOT)
    assert any(e.startswith("S6 ") and "unknown gate Z" in e for e in errors)


def test_the_capability_state_gate_requires_the_registration():
    text = (ROOT / "docs" / "ENGINE_STATUS.md").read_text(encoding="utf-8")
    assert c2.check(text) == []
    planted = text.replace('"MUDDA_DASHA_V1", "PANCHANGA_TRANSITION_V1", ', '"MUDDA_DASHA_V1", ', 1)
    assert planted != text
    errors = c2.check(planted)
    assert any(e.startswith("F18 ") and "PANCHANGA_TRANSITION_V1" in e for e in errors), errors
