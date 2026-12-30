"""ADR-0166 s2 (owner decision, Option A): the one definition of the Stage C exit-clause-2 suspension.

Stage C's exit clause 2 is suspended for exactly the thirteen GAP-1 `PANCHANGA_TRANSITION_V1` callables listed in
`CALLABLES`, while OPEN backlog findings citing `CITATION` track them, until GAP-1 is certified. The list is fixed here
literally. It is independent of the backlog, of any scan of the module and of any name prefix, so a fourteenth callable
can never qualify, however its finding is worded (CEO dispositions 7950182798 and 7951726145; Stage C design PASS).

`suspended()` returns the tracked set S and raises `ScopeViolation` on anything outside the scope. `closure()` states the
closure assertions both test files use. With S empty, every assertion is the original pre-ADR-0166 one.

Not a test module (no `test_` prefix), so pytest does not collect it; both Stage B and Stage C tests import it.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKLOG = ROOT / "docs" / "CERTIFICATION_REMEDIATION_BACKLOG.json"
CERTIFICATION_DIR = ROOT / "certification"

ARTIFACT = "PANCHANGA_TRANSITION_V1_certification.json"
CITATION = "ADR-0166 s2"
#: The citation as an exact token (CEO 7962708964 item 5): not a substring. "ADR-0166 s20", "ADR-0166 s2.1",
#: "XADR-0166 s2" and "ADR-0166 s2x" do not cite s2.
CITATION_TOKEN = re.compile(r"(?<![\w.-])" + re.escape(CITATION) + r"(?![\w.])")
DISPOSITION = "OPEN_REACHABILITY_FINDING"

#: Fixed literally (ADR-0166 s2). Never derived from the backlog, the module or a prefix.
CALLABLES = frozenset({
    "engine.astrology.panchanga_transitions._Core.bands",
    "engine.astrology.panchanga_transitions._Core.finish",
    "engine.astrology.panchanga_transitions._Core.locate",
    "engine.astrology.panchanga_transitions._Core.ordinal",
    "engine.astrology.panchanga_transitions._Core.run",
    "engine.astrology.panchanga_transitions._Core.sample",
    "engine.astrology.panchanga_transitions._Core.search",
    "engine.astrology.panchanga_transitions._Core.unwrap_grid",
    "engine.astrology.panchanga_transitions._Core.unwrapped",
    "engine.astrology.panchanga_transitions.band_half_width",
    "engine.astrology.panchanga_transitions.envelope_half_width",
    "engine.astrology.panchanga_transitions.provider_evaluator",
    "engine.astrology.panchanga_transitions.tau_max",
})
assert len(CALLABLES) == 13


class ScopeViolation(AssertionError):
    """A backlog state outside ADR-0166 s2's scope. Raised, never filtered out."""


def load_backlog(path: Path = BACKLOG) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def cites_citation(evidence) -> bool:
    """True only when `evidence` contains CITATION as an exact token."""

    return isinstance(evidence, str) and CITATION_TOKEN.search(evidence) is not None


def _open_entries(backlog: dict) -> list[dict]:
    """Every OPEN entry, from the raw list: duplicates are seen here, before any collapse into a dictionary."""

    entries = backlog.get("entries")
    if not isinstance(entries, list):
        raise ScopeViolation("the backlog has no entry list")
    return [entry for entry in entries if isinstance(entry, dict) and entry.get("status") == "OPEN"]


def suspended(backlog: dict | None = None) -> frozenset[str]:
    """S: the callables of OPEN entries citing `CITATION`. Raises on every scope violation:

    1. an OPEN entry citing `CITATION` whose callable is not in `CALLABLES` (a fourteenth name, or another module);
    2. an OPEN entry citing `CITATION` whose artifact is not `ARTIFACT` or whose disposition is not `DISPOSITION`;
    3. an OPEN entry for a member of `CALLABLES` without the citation or without the artifact;
    4. more than one OPEN entry for the same callable, counted in the raw list."""

    if backlog is None:
        backlog = load_backlog()
    problems: list[str] = []
    seen: dict[str, int] = {}
    tracked: set[str] = set()
    for entry in _open_entries(backlog):
        name = entry.get("callable")
        if not isinstance(name, str):
            continue
        seen[name] = seen.get(name, 0) + 1
        cites = cites_citation(entry.get("evidence", ""))
        if cites:
            if name not in CALLABLES:
                problems.append(f"{name} cites {CITATION} but is not one of its thirteen callables")
                continue
            if entry.get("artifact") != ARTIFACT:
                problems.append(f"{name} cites {CITATION} with artifact {entry.get('artifact')!r}, not {ARTIFACT}")
                continue
            if entry.get("disposition") != DISPOSITION:
                problems.append(f"{name} cites {CITATION} with disposition {entry.get('disposition')!r}")
                continue
            tracked.add(name)
        elif name in CALLABLES:
            problems.append(f"{name} is one of {CITATION}'s callables but its OPEN entry does not cite it")
    for name, count in sorted(seen.items()):
        if count > 1:
            problems.append(f"{name} has {count} OPEN entries")
    if problems:
        raise ScopeViolation("ADR-0166 s2 scope violated: " + "; ".join(problems))
    return frozenset(tracked)


def artifact_passes(certification_dir: Path = CERTIFICATION_DIR) -> bool:
    """`ARTIFACT` is present and its verdict is PASS (the reading `check_reachability.gated_members` applies)."""

    path = certification_dir / ARTIFACT
    if not path.exists():
        return False
    payload = json.loads(path.read_text(encoding="utf-8"))
    return (payload.get("result") or (payload.get("summary") or {}).get("result")) == "PASS"


def closure(errors: list[str], clause: dict, open_findings: dict, backlog: dict | None = None,
            certification_dir: Path = CERTIFICATION_DIR) -> frozenset[str]:
    """The closure assertions (Stage C design PASS). Raises AssertionError on any departure; returns S.

    - no exception outside S: errors, live-path uncovered and material UNKNOWN are all empty, for any callable;
    - exact reconciliation: the dead-path uncovered set equals S;
    - no other open finding: the open findings equal S;
    - outcome tied to S: clause 2 is satisfied exactly when S is empty;
    - normal closure restored on certification: a passing `ARTIFACT` requires S to be empty."""

    s = suspended(backlog)
    if artifact_passes(certification_dir) and s:
        raise AssertionError(f"{ARTIFACT} passes but {len(s)} {CITATION} findings are still OPEN: {sorted(s)}")
    assert errors == [], errors
    assert clause["live_path_uncovered"] == [], clause["live_path_uncovered"]
    assert clause["material_unknown"] == [], clause["material_unknown"]
    assert set(clause["dead_path_uncovered"]) == s, (sorted(clause["dead_path_uncovered"]), sorted(s))
    assert len(clause["dead_path_uncovered"]) == len(set(clause["dead_path_uncovered"]))
    assert set(open_findings) == s, (sorted(open_findings), sorted(s))
    assert clause["satisfied"] is (not s)
    return s
