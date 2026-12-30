"""The GAP-1 upload decision (CEO 7978823918 item 2): may the oracle job upload the official run's outputs?

Only on a positive handoff from THIS invocation. The workflow makes a fresh nonce in its own step before the run and
passes it to the certifier, which writes `upload_handoff.json` last, and only after its screened manifest is final, in
the fresh directory it created. This script, run by the workflow with `if: always()`, uploads nothing unless:

- the certifier step ran to completion (outcome success or failure; never skipped or cancelled);
- the handoff carries this invocation's nonce and the SHA-256 of the manifest on disk;
- the directory holds exactly the files the manifest lists, plus the manifest and the handoff, as regular files whose
  SHA-256 matches the manifest.

Then it copies exactly those verified files into a fresh staging directory, re-verifies the copies, and reports
`upload=true`; the upload step takes the staging directory only. Stale content (a directory that existed before the run,
an interrupted or skipped run, a manifest without a handoff, a handoff from another invocation, an extra or altered file)
gives `upload=false`. A fresh failure that finished (for example a missing committed baseline, exit 3) is uploaded, and
the certifier's failing exit still fails the job: this step never turns a failure green.

Exit status: 0 when uploading, or when not uploading after a run that did not succeed (the job already fails); 1 when a
run that succeeded left no valid handoff, so that inconsistency fails the job. Standard library only; run with -I.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import re
import sys
from pathlib import Path

MANIFEST_NAME = "run_manifest.json"
HANDOFF_NAME = "upload_handoff.json"
HANDOFF_KEYS = {"handoff", "nonce", "manifest", "manifest_sha256"}
HANDOFF_LABEL = "PANCHANGA_TRANSITION_V1 upload"
NONCE = re.compile(r"[0-9a-f]{32}")
SHA256 = re.compile(r"[0-9a-f]{64}")
PLAIN_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")
COMPLETED = ("success", "failure")


def _regular(path):
    return path.is_file() and not path.is_symlink()


def verify(out_dir, nonce, run_outcome):
    """The verified files {name: bytes} of this invocation's output directory, or the reason there are none."""

    if run_outcome not in COMPLETED:
        return None, f"the certifier step did not run to completion (outcome {run_outcome or 'none'!r})"
    if not NONCE.fullmatch(nonce or ""):
        return None, "no valid nonce for this invocation"
    out = Path(out_dir) if out_dir else None
    if out is None or out.is_symlink() or not out.is_dir():
        return None, "the output directory does not exist (nothing was written by this invocation)"
    handoff_path = out / HANDOFF_NAME
    if not _regular(handoff_path):
        return None, "no upload handoff (the run was refused before writing, interrupted, or never finalized)"
    try:
        handoff = json.loads(handoff_path.read_bytes())
    except ValueError:
        return None, "the handoff is not valid JSON"
    if not isinstance(handoff, dict) or set(handoff) != HANDOFF_KEYS or handoff.get("handoff") != HANDOFF_LABEL \
            or handoff.get("manifest") != MANIFEST_NAME:
        return None, "the handoff is malformed"
    if not isinstance(handoff.get("nonce"), str) or not hmac.compare_digest(handoff["nonce"], nonce):
        return None, "the handoff is not from this invocation (nonce mismatch)"
    manifest_path = out / MANIFEST_NAME
    if not _regular(manifest_path):
        return None, "the manifest is missing"
    manifest_bytes = manifest_path.read_bytes()
    if not isinstance(handoff.get("manifest_sha256"), str) or not SHA256.fullmatch(handoff["manifest_sha256"]) \
            or hashlib.sha256(manifest_bytes).hexdigest() != handoff["manifest_sha256"]:
        return None, "the manifest is not the one the handoff names"
    try:
        listed = json.loads(manifest_bytes).get("files")
    except (ValueError, AttributeError):
        return None, "the manifest is not valid JSON"
    if not isinstance(listed, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in listed.items()):
        return None, "the manifest lists no files"
    for name, digest in listed.items():
        if not PLAIN_NAME.fullmatch(name) or name in (MANIFEST_NAME, HANDOFF_NAME) or not SHA256.fullmatch(digest):
            return None, f"the manifest lists an invalid entry ({name[:60]!r})"
    expected = set(listed) | {MANIFEST_NAME, HANDOFF_NAME}
    present = {entry.name for entry in out.iterdir()}
    if present != expected:
        extra, missing = sorted(present - expected), sorted(expected - present)
        return None, f"the directory does not hold exactly the listed files (extra {extra[:3]}, missing {missing[:3]})"
    files = {MANIFEST_NAME: manifest_bytes, HANDOFF_NAME: handoff_path.read_bytes()}
    for name, digest in listed.items():
        path = out / name
        if not _regular(path):
            return None, f"{name} is not a regular file"
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            return None, f"{name} does not match its manifest SHA-256"
        files[name] = data
    return files, None


def stage(files, stage_dir):
    """Copies the verified files into a fresh staging directory and re-verifies the copies. Returns the problem, or None."""

    target = Path(stage_dir) if stage_dir else None
    if target is None or not target.is_absolute():
        return "the staging directory must be an absolute path"
    if target.exists() or target.is_symlink():
        return "the staging directory already exists (only a fresh one is uploaded)"
    target.mkdir(parents=True)
    for name, data in sorted(files.items()):
        (target / name).write_bytes(data)
    if {entry.name for entry in target.iterdir()} != set(files):
        return "the staging directory does not hold exactly the verified files"
    for name, data in files.items():
        if hashlib.sha256((target / name).read_bytes()).digest() != hashlib.sha256(data).digest():
            return f"the staged copy of {name} differs"
    return None


def decide(out_dir, nonce, stage_dir, run_outcome):
    """(upload, reason, staged file names)."""

    files, problem = verify(out_dir, nonce, run_outcome)
    if problem is None:
        problem = stage(files, stage_dir)
    if problem:
        return False, problem, []
    return True, f"verified {len(files)} file(s) of this invocation", sorted(files)


def exit_status(upload, run_outcome):
    return 0 if upload or run_outcome != "success" else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--nonce", default="")
    parser.add_argument("--stage-dir", required=True)
    parser.add_argument("--run-outcome", default="")
    parser.add_argument("--github-output", default=os.environ.get("GITHUB_OUTPUT", ""))
    args = parser.parse_args(argv)
    try:
        upload, reason, names = decide(args.out_dir, args.nonce, args.stage_dir, args.run_outcome)
    except Exception as error:  # noqa: BLE001 - bounded: no upload, a type-only diagnostic
        upload, reason, names = False, f"the decision failed ({type(error).__name__})", []
    if args.github_output:
        with open(args.github_output, "a", encoding="utf-8") as handle:
            handle.write(f"upload={'true' if upload else 'false'}\n")
    print(f"GAP-1 upload: {'YES' if upload else 'NO'} - {reason}")
    for name in names:
        print(f"  {name}")
    return exit_status(upload, args.run_outcome)


if __name__ == "__main__":
    sys.exit(main())
