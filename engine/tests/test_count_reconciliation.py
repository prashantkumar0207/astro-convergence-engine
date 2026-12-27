"""The anti-fitting count reconciliation, 265 -> 267 (the owner's approval of strict Option A, CEO disposition
7980775960): scripts/verify_count_reconciliation.py and its pinned inventory.

- The real pins and the real evidence: the inventory hashes to the pin; the evidence in the index (equal to HEAD once
  committed; never the regenerated working copy) is f920f14's with exactly the 65 substitutions and nothing else, mode
  included; the base commit itself is rejected by both checks.
- Committed-tree controls in a throwaway repository (the functions take the base as a parameter for this; the command
  line never does): every departure from the exact substitutions fails, including each one-file reversion, a mode
  change and a removal; new evidence is outside the standing rule and outside the one-time check.
- The structural pins reject the CEO's counterexamples (0 entries, 64 entries, 268) on their own.
- The command line refuses without the pinned base, with another base or with other inventory bytes.
- Both CI jobs run the strict standing rule with the base available.
- The inventory is marked -text, so a checkout under core.autocrlf=true or =false keeps its pinned bytes; a control
  without that attribute line loses them under =true and is refused, so this check can fail.

Needs the pinned base f920f14 in this clone (the hermetic CI job fetches it before this gate). Without it the real-pin
tests fail; they never skip.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import verify_count_reconciliation as vcr  # noqa: E402

INVENTORY = ROOT / vcr.INVENTORY_PATH
WORKFLOW = ROOT / ".github" / "workflows" / "ci.yml"
COMMAND = "python scripts/verify_count_reconciliation.py --root . --inventory scripts/count_inventory.json --target HEAD --standing"


def run_git(root, *args, binary=False):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    done = subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                           "-c", "commit.gpgsign=false", "-c", "core.autocrlf=false", *args],
                          capture_output=True, check=True, env=env)
    return done.stdout if binary else done.stdout.decode("utf-8").strip()


def real_inventory():
    return vcr.load_inventory(INVENTORY.read_bytes())


# ----------------------------------------------------------------------------------------------- the real pins and evidence


def test_the_inventory_is_the_pinned_one():
    raw = INVENTORY.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == vcr.INVENTORY_SHA256 == \
        "ba7b3860c1b9621a898efff2dbe17c1ada2ef3b36127313c2904e8f49f5cd139"
    by_path = vcr.load_inventory(raw)
    assert len(by_path) == vcr.ENTRIES == 65
    assert {k: sum(vcr.kind_of(p) == k for p in by_path) for k in vcr.COMPOSITION} == {"json": 32, "report": 32,
                                                                                         "console": 1}
    assert (vcr.BASE, vcr.FROM, vcr.TO) == ("f920f14e4eb1f71203cf89aa71aa767a270aac07", 265, 267)


def index_entries(root):
    """{path: (mode, blob)} of the index under the evidence scopes (HEAD's, once committed)."""

    out = run_git(root, "ls-files", "-s", "-z", "--", *vcr.SCOPES)
    entries = {}
    for item in filter(None, out.split("\0")):
        meta, path = item.split("\t", 1)
        mode, oid, _stage = meta.split()
        entries[path] = (mode, oid)
    return entries


def test_the_evidence_is_the_base_with_exactly_the_65_substitutions():
    """An independent check of the applied change, on the index: every f920f14 evidence path present with its mode,
    the 65 inventoried files each the base bytes with exactly one line substituted, every other one byte-identical."""

    assert vcr.commit_id(ROOT, vcr.BASE) == vcr.BASE, "the pinned base must be present (CI fetches it)"
    by_path = real_inventory()
    base, index = vcr.tree(ROOT, vcr.BASE), index_entries(ROOT)
    substituted = unchanged = 0
    for path, (mode, oid) in base.items():
        assert path in index, f"{path}: removed"
        assert index[path][0] == mode, f"{path}: mode changed"
        data = run_git(ROOT, "cat-file", "blob", index[path][1], binary=True)
        if path in by_path:
            e = by_path[path]
            lines = run_git(ROOT, "cat-file", "blob", oid, binary=True).split(b"\n")
            assert lines[e["line"] - 1] == e["old"].encode()
            lines[e["line"] - 1] = e["new"].encode()
            assert data == b"\n".join(lines), f"{path}: not exactly line {e['line']} substituted"
            substituted += 1
        else:
            assert index[path][1] == oid, f"{path}: changed"
            unchanged += 1
    assert substituted == 65 and unchanged == len(base) - 65


def test_the_base_itself_fails_both_checks():
    """Real data: at f920f14 every inventoried line is still 265."""

    by_path = real_inventory()
    for check in (vcr.standing, vcr.reconcile):
        problems = check(ROOT, by_path, vcr.BASE)
        assert len(problems) == 65 and all("is still 265" in p for p in problems)


# ----------------------------------------------------------------------------------------------- committed-tree controls

FILES = {
    "certification/A_certification.json": b'{\n "date": "2026-12-01",\n "modules_scanned": 265,\n "findings": []\n}\n',
    "reports/certification/a.report.md": b"# A\n- Date: 2026-12-01\n- Anti-fitting scan: 265 production modules, 0 findings\n",
    "reports/certification/current_engine.console.txt": b"run\nok\nscan: 265 modules, 0 findings\n",
    "certification/ORACLE_ENVIRONMENT.json": b'{"python": "3.11"}\n',
}
ENTRIES = [
    {"path": "certification/A_certification.json", "line": 3, "old": ' "modules_scanned": 265,',
     "new": ' "modules_scanned": 267,'},
    {"path": "reports/certification/a.report.md", "line": 3,
     "old": "- Anti-fitting scan: 265 production modules, 0 findings",
     "new": "- Anti-fitting scan: 267 production modules, 0 findings"},
    {"path": "reports/certification/current_engine.console.txt", "line": 3, "old": "scan: 265 modules, 0 findings",
     "new": "scan: 267 modules, 0 findings"},
]
BY_PATH = vcr.check_entries(copy.deepcopy(ENTRIES))


@pytest.fixture()
def repo(tmp_path):
    r = tmp_path / "evidence"
    for rel, data in FILES.items():
        (r / rel).parent.mkdir(parents=True, exist_ok=True)
        (r / rel).write_bytes(data)
    run_git(r, "init", "-q", "-b", "main")
    run_git(r, "add", ".")
    run_git(r, "commit", "-q", "-m", "base")
    return r, run_git(r, "rev-parse", "HEAD")


def set_line(r, e, text):
    p = r / e["path"]
    lines = p.read_bytes().split(b"\n")
    lines[e["line"] - 1] = text.encode()
    p.write_bytes(b"\n".join(lines))


def commit(r, message, chmod=()):
    run_git(r, "add", "-A")
    for path in chmod:
        run_git(r, "update-index", "--chmod=+x", path)
    run_git(r, "commit", "-q", "--allow-empty", "-m", message)
    return run_git(r, "rev-parse", "HEAD")


def reconciled(r):
    for e in ENTRIES:
        set_line(r, e, e["new"])
    return commit(r, "reconcile")


def checks(r, target, base):
    return vcr.reconcile(r, BY_PATH, target, base), vcr.standing(r, BY_PATH, target, base)


def test_the_exact_reconciliation_passes_both_checks_and_the_base_fails_both(repo):
    r, base = repo
    once, standing = checks(r, base, base)
    assert len(once) == len(standing) == 3 and all("is still 265" in p for p in standing)
    rec = reconciled(r)
    assert checks(r, rec, base) == ([], [])
    (r / ENTRIES[0]["path"]).write_bytes(b"uncommitted\n")          # the working copy is never read
    assert checks(r, rec, base) == ([], [])


@pytest.mark.parametrize("i", range(len(ENTRIES)))
def test_each_one_file_reversion_after_the_reconciliation_fails(repo, i):
    r, base = repo
    reconciled(r)
    set_line(r, ENTRIES[i], ENTRIES[i]["old"])
    once, standing = checks(r, commit(r, f"revert {i}"), base)
    assert standing == [f"{ENTRIES[i]['path']}: line 3 is still 265 (all 3 substitutions are required)"]
    assert once == standing


DEPARTURES = {
    "266": lambda r: set_line(r, ENTRIES[0], ENTRIES[0]["old"].replace("265", "266")),
    "extra_byte_inventoried": lambda r: (r / ENTRIES[1]["path"]).write_bytes(
        (r / ENTRIES[1]["path"]).read_bytes().replace(b"- Date: ", b"- Date:  ")),
    "other_field": lambda r: (r / ENTRIES[0]["path"]).write_bytes(
        (r / ENTRIES[0]["path"]).read_bytes().replace(b'"findings": []', b'"findings": ["x"]')),
    "crlf": lambda r: (r / ENTRIES[1]["path"]).write_bytes((r / ENTRIES[1]["path"]).read_bytes().replace(b"\n", b"\r\n")),
    "legacy_outside_inventory": lambda r: (r / "certification/ORACLE_ENVIRONMENT.json").write_bytes(b'{"python": "3.12"}\n'),
    "removed": lambda r: (r / "certification/ORACLE_ENVIRONMENT.json").unlink(),
}


@pytest.mark.parametrize("name", sorted(DEPARTURES))
def test_every_other_byte_departure_fails_both_checks(repo, name):
    r, base = repo
    reconciled(r)
    DEPARTURES[name](r)
    once, standing = checks(r, commit(r, name), base)
    assert len(standing) == 1 and once == standing, standing


@pytest.mark.parametrize("path", [ENTRIES[0]["path"], "certification/ORACLE_ENVIRONMENT.json"],
                         ids=["inventoried", "not_inventoried"])
def test_a_mode_change_fails_both_checks(repo, path):
    r, base = repo
    reconciled(r)
    once, standing = checks(r, commit(r, "mode", chmod=(path,)), base)
    assert standing == [f"{path}: file mode changed (100644 -> 100755)"] and once == standing


def test_new_evidence_is_outside_the_standing_rule_and_the_one_time_check(repo):
    r, base = repo
    reconciled(r)
    (r / "certification/PANCHANGA_TRANSITION_V1_certification.json").write_bytes(b"{}\n")
    later = commit(r, "new GAP-1 evidence")
    once, standing = checks(r, later, base)
    assert standing == []
    assert once == ["certification/PANCHANGA_TRANSITION_V1_certification.json: added under the evidence scopes (not part "
                    "of the one-time reconciliation)"]
    (r / "certification/PANCHANGA_TRANSITION_V1_certification.json").write_bytes(b'{"x": 1}\n')
    assert vcr.standing(r, BY_PATH, commit(r, "new evidence changed"), base) == []     # J2's concern, not this rule's
    set_line(r, ENTRIES[2], ENTRIES[2]["old"])
    assert len(vcr.standing(r, BY_PATH, commit(r, "then a reversion"), base)) == 1


# ----------------------------------------------------------------------------------------------- structural pins


def pinned_inventory():
    return json.loads(INVENTORY.read_bytes())


# Each case names the pin that must refuse it: asserting only "refused" would let one pin silently stand in for another
# (the composition pin alone also rejects 0 and 64 entries, so the count pin is checked by its own reason).
STRUCTURAL = {
    "zero_entries": "inventory has 0 entries, not 65",
    "64_entries": "inventory has 64 entries, not 65",
    "to_268": "inventory is 265 -> 268, not the pinned 265 -> 267",
    "other_base": "inventory base is not the pinned base",
    "duplicate_path": "inventory lists a path twice",
    "bool_line": ": malformed entry",
    "two_substitutions": ": not a single 265 -> 267 substitution",
    "wrong_composition": "inventory composition {'json': 31, 'report': 32, 'console': 1} is not",
}


@pytest.mark.parametrize("case", list(STRUCTURAL))
def test_the_structural_pins_refuse_on_their_own(case):
    inv = pinned_inventory()
    if case == "zero_entries":
        inv["entries"] = []
    elif case == "64_entries":
        inv["entries"].pop()
    elif case == "to_268":
        inv["to"] = 268
        for e in inv["entries"]:
            e["new"] = e["old"].replace("265", "268")
    elif case == "other_base":
        inv["base"] = "0" * 40
    elif case == "duplicate_path":
        inv["entries"][1]["path"] = inv["entries"][0]["path"]
    elif case == "bool_line":
        inv["entries"][0]["line"] = True
    elif case == "two_substitutions":
        inv["entries"][0]["old"] += " 265"
        inv["entries"][0]["new"] += " 267"
    elif case == "wrong_composition":
        inv["entries"][0]["path"] = "reports/certification/not_in_scope.txt"
    with pytest.raises(vcr.Refused) as refused:
        vcr.check_inventory(inv)
    assert STRUCTURAL[case] in str(refused.value)
    with pytest.raises(vcr.Refused, match="is not the pinned"):
        vcr.load_inventory((json.dumps(inv, indent=1) + "\n").encode())


def test_the_pinned_inventory_re_serialised_is_refused():
    with pytest.raises(vcr.Refused, match="is not the pinned"):
        vcr.load_inventory(json.dumps(pinned_inventory()).encode())


# ----------------------------------------------------------------------------------------------- the command line


def cli(*args):
    done = subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / "verify_count_reconciliation.py"), *args],
                          capture_output=True, text=True)
    return done.returncode, done.stdout


def test_the_command_line_refuses_without_the_pinned_base(repo):
    r, _base = repo
    for mode in ([], ["--standing"]):
        code, out = cli("--root", str(r), "--inventory", str(INVENTORY), "--target", "HEAD", *mode)
        assert code == 2 and "the pinned base f920f14 is not available in this clone" in out


def test_the_command_line_refuses_another_base_and_other_inventory_bytes(tmp_path):
    code, out = cli("--root", str(ROOT), "--inventory", str(INVENTORY), "--target", vcr.BASE, "--base", "1" * 40)
    assert code == 2 and "--base is not the pinned base" in out
    other = tmp_path / "inventory.json"
    other.write_bytes(INVENTORY.read_bytes() + b"\n")
    code, out = cli("--root", str(ROOT), "--inventory", str(other), "--target", vcr.BASE, "--standing")
    assert code == 2 and "is not the pinned" in out


def test_the_command_line_rejects_the_unreconciled_base_on_real_data():
    for mode in ([], ["--standing"]):
        code, out = cli("--root", str(ROOT), "--inventory", str(INVENTORY), "--target", vcr.BASE, *mode)
        assert code == 1 and "FAIL" in out and "65 difference(s)" in out


# ----------------------------------------------------------------------------------------------- checkout bytes


def staged(path):
    return run_git(ROOT, "cat-file", "blob", f":{path}", binary=True)


def test_the_pinned_inventory_is_marked_minus_text():
    assert run_git(ROOT, "check-attr", "--cached", "text", "--", vcr.INVENTORY_PATH) == f"{vcr.INVENTORY_PATH}: text: unset"


@pytest.mark.parametrize("policy", ["true", "false"])
def test_a_checkout_under_either_autocrlf_keeps_the_pinned_inventory_bytes(tmp_path, policy):
    attributes = staged(".gitattributes")
    control = b"".join(line for line in attributes.splitlines(keepends=True)
                       if not line.startswith(vcr.INVENTORY_PATH.encode() + b" "))
    assert control != attributes
    results = {}
    for name, text in (("attributed", attributes), ("control", control)):
        source = tmp_path / f"{name}-source"
        (source / "scripts").mkdir(parents=True)
        run_git(source, "init", "-q")
        (source / ".gitattributes").write_bytes(text)
        (source / vcr.INVENTORY_PATH).write_bytes(staged(vcr.INVENTORY_PATH))
        run_git(source, "add", "-A")
        run_git(source, "commit", "-q", "-m", "inventory")
        clone = tmp_path / f"{name}-clone"
        run_git(tmp_path, "-c", f"core.autocrlf={policy}", "clone", "-q", "--no-hardlinks", str(source), str(clone))
        raw = (clone / vcr.INVENTORY_PATH).read_bytes()
        try:
            vcr.load_inventory(raw)
            results[name] = "loaded"
        except vcr.Refused:
            results[name] = "refused"
    assert results["attributed"] == "loaded"
    # The control shows the filter is active: without the attribute an autocrlf=true checkout is refused.
    assert results["control"] == ("refused" if policy == "true" else "loaded")


# ----------------------------------------------------------------------------------------------- both CI paths


def step(text, name):
    s = text[text.index(f"- name: {name}"):]
    return s[:s.index("\n      - name:", 1)] if "\n      - name:" in s[1:] else s


def job(text, name):
    start = text.index(f"\n  {name}:\n")
    nxt = [text.find(f"\n  {j}:\n", start + 1) for j in ("hermetic", "oracle", "governance")]
    ends = [n for n in nxt if n > start]
    return text[start:min(ends)] if ends else text[start:]


def test_both_ci_jobs_run_the_strict_standing_rule_with_the_base_available():
    text = WORKFLOW.read_text(encoding="utf-8")
    hermetic, oracle = job(text, "hermetic"), job(text, "oracle")
    fetch = "git fetch --no-tags origin f920f14e4eb1f71203cf89aa71aa767a270aac07"
    assert fetch in hermetic
    assert hermetic.index(fetch) < hermetic.index("- name: Default gate (engine/tests)")
    assert "fetch-depth: 0" in oracle.split("- name:")[0] + oracle.split("- name:")[1]
    for body, drift in ((hermetic, "- name: Assert regenerated artifacts did not drift"),
                        (oracle, "- name: Assert regenerated artifacts drifted only in the volatile fields")):
        rule = "- name: Count reconciliation, strict standing rule"
        assert body.count(rule) == 1 and body.index(rule) < body.index(drift)
        assert COMMAND in step(body, "Count reconciliation, strict standing rule")
    assert text.count("python scripts/check_artifact_drift.py") == 2          # J2's comparison, unchanged, in both jobs
