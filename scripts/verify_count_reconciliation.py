"""The anti-fitting count reconciliation, 265 -> 267, in already-certified evidence: the strict standing rule and the
one-time check (the owner's approval of strict Option A under CEO disposition 7980775960; proposal reviewed under CEO
dispositions 7962708964 item 1, 7965180455 item 3 and 7978823918).

Cause: GAP-1 adds two scanned files (engine/astrology/panchanga_transitions.py and the GAP-1 certifier in
CERTIFIER_SOURCES), so the shared anti-fitting scan counts 267 modules where the committed evidence says 265. The
reconciliation changes exactly one line in each of 65 evidence files. Nothing else in any certified file changes; the
scan scope, check_artifact_drift.py and its VOLATILE list are untouched.

Everything that defines the approved change is pinned here, independently of any argument or file:
  BASE              the certified base commit, f920f14 (the full 40-hex id);
  FROM, TO          265 -> 267;
  INVENTORY_SHA256  the raw SHA-256 of scripts/count_inventory.json (65 entries: 32 JSON, 32 rendered reports, 1 console
                    line), each a path, a line number and the exact old and new text of that line;
  ENTRIES           65, with that composition.
An inventory whose bytes hash differently, a base other than the pin, or entries other than single 265 -> 267
substitutions are refused before any comparison (exit 2).

Two checks, kept distinct:
  standing   (Gate J1's evidence-scope rule, and CI in both jobs, at every checked head) every path that existed at the
             base under certification/ or reports/certification/ is present with its base file mode, and is
             byte-identical to the base with exactly its one inventoried line substituted (all 65 inventoried paths) or,
             if not inventoried, byte-identical to the base. An inventoried file left at, or reverted to, 265 fails; so
             does any other legacy byte or mode change, and any removal. Paths absent at the base (for example new GAP-1
             evidence) are not legacy: they are separately governed, by their own certification and decision and by J2,
             which is unchanged.
  reconcile  (one-time, default) the strict rule plus nothing added under those scopes: it verifies the reconciliation
             commit itself, and fails on any later commit that adds evidence, by design. It is not a standing gate.

Both read committed trees only (git objects), never the working copy, and need the pinned base present in the clone: a
shallow checkout without it is refused (exit 2), never passed. The functions take the base as a parameter only so that
Gate J's tests can exercise them in a synthetic repository; the command line and Gate J's production path always use
the pins.

Usage:
    python scripts/verify_count_reconciliation.py --root . --inventory scripts/count_inventory.json --target HEAD --standing
Exit 0: the check holds; 1: any difference outside it; 2: a refused inventory, base, target or git error.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

BASE = "f920f14e4eb1f71203cf89aa71aa767a270aac07"
FROM, TO = 265, 267
INVENTORY_SHA256 = "ba7b3860c1b9621a898efff2dbe17c1ada2ef3b36127313c2904e8f49f5cd139"
ENTRIES = 65
COMPOSITION = {"json": 32, "report": 32, "console": 1}
SCOPES = ("certification/", "reports/certification/")
INVENTORY_PATH = "scripts/count_inventory.json"


class Refused(Exception):
    """The inventory, base or target is not the pinned one, or git cannot supply it."""


def git(root, *args):
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True)
    if done.returncode != 0:
        raise Refused(f"git {args[0]} failed")
    return done.stdout


def commit_id(root, rev):
    done = subprocess.run(["git", "-C", str(root), "rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}"],
                          capture_output=True, text=True)
    if done.returncode != 0:
        return None
    return done.stdout.strip()


def tree(root, rev):
    """{path: (mode, blob id)} under the evidence scopes at a commit."""

    out = git(root, "ls-tree", "-r", "-z", rev, "--", *SCOPES).decode("utf-8")
    entries = {}
    for item in filter(None, out.split("\0")):
        meta, path = item.split("\t", 1)
        mode, _kind, oid = meta.split()
        entries[path] = (mode, oid)
    return entries


def blob(root, oid):
    return git(root, "cat-file", "blob", oid)


def kind_of(path):
    if path.startswith("certification/") and path.endswith(".json"):
        return "json"
    if path.startswith("reports/certification/") and path.endswith(".report.md"):
        return "report"
    if path == "reports/certification/current_engine.console.txt":
        return "console"
    return None


def load_inventory(raw):
    """The pinned inventory, or Refused. Every pin is checked independently of the others."""

    digest = hashlib.sha256(raw).hexdigest()
    if digest != INVENTORY_SHA256:
        raise Refused(f"inventory SHA-256 {digest[:12]}... is not the pinned {INVENTORY_SHA256[:12]}...")
    return check_inventory(json.loads(raw.decode("utf-8")))


def check_entries(entries):
    """Each entry a well-formed single FROM -> TO substitution on one line; returns {path: entry}."""

    if not isinstance(entries, list):
        raise Refused("inventory has no entry list")
    paths = [e.get("path") if isinstance(e, dict) else None for e in entries]
    if len(set(paths)) != len(paths) or None in paths:
        raise Refused("inventory lists a path twice, or an entry without a path")
    for e in entries:
        old, new, line = e.get("old"), e.get("new"), e.get("line")
        if not (isinstance(old, str) and isinstance(new, str) and isinstance(line, int) and not isinstance(line, bool)
                and line >= 1):
            raise Refused(f"{e.get('path')}: malformed entry")
        if old.count(str(FROM)) != 1 or old.replace(str(FROM), str(TO)) != new or str(TO) in old:
            raise Refused(f"{e['path']}: not a single {FROM} -> {TO} substitution")
    return {e["path"]: e for e in entries}


def check_inventory(inv):
    """The structural pins (also applied on their own, so each layer rejects a wrong inventory by itself)."""

    if not isinstance(inv, dict) or inv.get("base") != BASE:
        raise Refused("inventory base is not the pinned base")
    if inv.get("from") != FROM or inv.get("to") != TO:
        raise Refused(f"inventory is {inv.get('from')} -> {inv.get('to')}, not the pinned {FROM} -> {TO}")
    entries = inv.get("entries")
    if not isinstance(entries, list) or len(entries) != ENTRIES:
        raise Refused(f"inventory has {len(entries) if isinstance(entries, list) else 'no'} entries, not {ENTRIES}")
    by_path = check_entries(entries)
    counts = {k: sum(kind_of(p) == k for p in by_path) for k in COMPOSITION}
    if counts != COMPOSITION or any(kind_of(p) is None for p in by_path):
        raise Refused(f"inventory composition {counts} is not {COMPOSITION}")
    return by_path


def substituted(base_bytes, entry):
    """The base bytes with exactly the entry's line substituted, or None if the base line is not the entry's old text."""

    lines = base_bytes.split(b"\n")
    i = entry["line"] - 1
    if i >= len(lines) or lines[i] != entry["old"].encode("utf-8"):
        return None
    lines[i] = entry["new"].encode("utf-8")
    return b"\n".join(lines)


def resolve(root, target, base_arg=None):
    """The target commit id, with the pinned base required to be present. Refused otherwise."""

    if base_arg is not None and base_arg != BASE:
        raise Refused("--base is not the pinned base (the base is fixed in this verifier)")
    if commit_id(root, BASE) != BASE:
        raise Refused(f"the pinned base {BASE[:7]} is not available in this clone (fetch it; never pass without it)")
    head = commit_id(root, target)
    if head is None:
        raise Refused("the target is not a commit")
    return head


def standing(root, by_path, target, base=BASE):
    """The strict standing rule for the evidence scopes: every legacy path present with its base mode; every inventoried
    path exactly substituted; every other legacy path byte-identical. New paths are not judged here."""

    before, now = tree(root, base), tree(root, target)
    problems = []
    for path in sorted(by_path):
        if path not in before:
            problems.append(f"{path}: inventoried but absent at the base")
    for path, (mode, oid) in sorted(before.items()):
        if path not in now:
            problems.append(f"{path}: a legacy evidence file was removed")
            continue
        nmode, noid = now[path]
        if nmode != mode:
            problems.append(f"{path}: file mode changed ({mode} -> {nmode})")
            continue
        entry = by_path.get(path)
        if entry is None:
            if noid != oid:
                problems.append(f"{path}: legacy bytes changed, and it is not in the inventory")
            continue
        expected = substituted(blob(root, oid), entry)
        if expected is None:
            problems.append(f"{path}: line {entry['line']} at the base is not the inventory's old text")
        elif noid == oid:
            problems.append(f"{path}: line {entry['line']} is still {FROM} (all {len(by_path)} substitutions are required)")
        elif blob(root, noid) != expected:
            problems.append(f"{path}: differs from the base other than by exactly line {entry['line']}, {FROM} -> {TO}")
    return problems


def reconcile(root, by_path, target, base=BASE):
    """The one-time check of the reconciliation commit: the strict rule, and nothing added under the scopes."""

    before, now = tree(root, base), tree(root, target)
    problems = [f"{p}: added under the evidence scopes (not part of the one-time reconciliation)"
                for p in sorted(set(now) - set(before))]
    return problems + standing(root, by_path, target, base)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--inventory", required=True)
    ap.add_argument("--target", required=True, help="a commit (committed trees only; never the working copy)")
    ap.add_argument("--standing", action="store_true",
                    help="the strict standing rule (every checked head) instead of the one-time check")
    ap.add_argument("--base", default=None, help="optional; refused unless it is exactly the pinned base")
    args = ap.parse_args(argv)
    try:
        by_path = load_inventory(Path(args.inventory).read_bytes())
        target = resolve(args.root, args.target, args.base)
        problems = (standing if args.standing else reconcile)(args.root, by_path, target)
    except Refused as error:
        print(f"REFUSED: {error}")
        return 2
    except (OSError, ValueError, UnicodeDecodeError) as error:
        print(f"REFUSED: {type(error).__name__}")
        return 2
    check = "strict standing rule" if args.standing else "one-time reconciliation"
    if problems:
        print(f"FAIL ({check}): {len(problems)} difference(s)")
        for p in problems[:50]:
            print("  " + p)
        return 1
    print(f"PASS ({check}): base {BASE[:7]}, {FROM} -> {TO}, the pinned {ENTRIES}-entry inventory, target {target[:7]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
