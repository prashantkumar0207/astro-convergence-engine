<!--
Document status header - keep current on every edit.
-->
| Field | Value |
|---|---|
| Status | PROPOSED - remediation execution record and decision requests under the owner-authorized CEO directive on PR #80 (comment 7436605137); decides nothing |
| Version | 1.0.0 |
| Owner | Project Owner (`ADR-0051` D4) |
| Last updated | 2026-12-05 |
| Review cadence | Until the CEO audit and the owner decisions below |

# Forensic remediation 2026-12-05: execution record and decisions requested

- **Base:** `main` `dea7ea53f265b44fe9cd89b564354526c7517a39`.
- **Untouched:**
  - P2 (`tajika-dignity-v1` at `7607e3f3916cdf9251b49195ee9ab2d18146bffe`) is not touched, including its sealed files.
  - The forensic register's finding labels (F01 to F11) are input labels, not repository identifiers.
- **Frozen criteria:** `EXIT_CRITERIA.md` (v1.0.0 was committed before any code; v1.1.0 discloses two amendments).

## 1. Input evidence

The forensic folder was accessible. Read-only copies were hashed (SHA-256):

| File | SHA-256 |
|---|---|
| `Project_health_register.md` | `50d96b69ca8f639c59022bc6539977add8579fcd02f77010f375f524a9bd9543` |
| `inventory.json` | `0b9310f3444a380f4ff2e122d6c2940ff332d037a0edc2ce35fcc497074483a2` |
| `probe.py` | `62e130d959d9b9716249acfc6951998600de27a1599e660b4e5fe088d6116f4e` |
| `probe-output.json` | `6f97aa5c6d6c7414fdc97db3688b1d13b1c59691e7e40fdc8b2c6c184fcd2ac5` |

Nothing requested was inaccessible.

**Probe rerun.**
- Only the 8 relevant probe functions were rerun: time, KP chain and dasha, KP profile, transit control, transit, daylight control, daylight and ledger.
- They ran from the unmodified, hash-checked `probe.py`, against a pristine detached `dea7ea5` worktree.
- Command: `python -B run_codex_probes.py before_probes.json`.
- All 8 outputs equal the recorded `probe-output.json`.

**Pinned environments.**

| Use | Environment |
|---|---|
| Probes and tests | Windows: Python 3.12.10, pyswisseph 2.10.3.2, pytest 9.1.1, tzdata 2025.2 |
| PyJHora oracle | WSL Ubuntu 24.04: Python 3.11.17, the `requirements-oracle.lock` install, pyjhora 4.8.7, pyswisseph 2.10.3.2, tzdata 2025.2 |

`swetest`-dependent certifiers (`certify_transits.py`, `certify_solar_return.py`, and Tier-0's `certify_current_engine.py`) can't run on this Windows host. CI is required for them.

## 2. Completed repair: KP full-profile boundary (F11)

**Change.**
- `engine/kp/chart.py` gains `KP_PROVENANCE = profile_provenance(KP_KRISHNAMURTI)` and `require_kp_profile()`.
  - This is field-by-field equality: Krishnamurti ayanamsa, Placidus, mean node, sidereal frame, strict Swiss ephemeris and time basis.
  - Every differing field is named in the refusal.
- `kp_chart_from_snapshot` calls `require_kp_profile` after its existing three refusals.
- `engine/kp_interpretation/conditions.py`: `require_kp_chart` now uses the same check. It previously checked the name only, and failed with an `AttributeError` when provenance was `None`.

**Entry points and dependents.**
- Every computed KP chart comes from `kp_chart_from_snapshot`, including:
  - `kp_chart(BirthData)`;
  - `kp_interpretation.application` (line 97);
  - the KP certifiers.
- The interpretation boundary (`require_kp_chart`, used by `evaluate`) also refuses a relabelled chart.
- `judge_marriage` stays unguarded (see amendment s4.1). Its own certifier judges hand-built charts with `provenance=None`, so a guard there is bypassable by design.

**Out of scope.** A false declaration, such as provenance `P` over other cusps, can't be detected by a declaration check.

**Results.**

| Evidence | Before (`dea7ea5`) | After |
|---|---|---|
| Codex KP case: whole-sign variant accepted | 13 of 13 | 0 of 13, each refused with `differing provenance fields: house_system='W'` |
| Stock-profile verdicts on the 13 dates | 11 MIXED, 2 UNDETERMINED, 1 DENIED | identical |
| `test_kp_full_profile_guard.py` | 27 defect tests fail ("DID NOT RAISE"), controls pass | 45 of 45 pass |
| Named mutations M-K1 to M-K3 | n/a | all killed |
| `certify_kp_chain`, `certify_kp_significator`, `certify_sign_convention`, `certify_evidence_foundations` | PASS | PASS. Artifacts identical outside volatile fields (`check_artifact_drift.py`: 85 of 85), so the regenerated artifacts were not committed |
| `reports/c4_reachability.json` | 386 in use and covered | 387 (the new `require_kp_profile`, covered). Regenerated with `--write`, diff reviewed |

## 3. Decisions requested, each with the evidence that it is a decision

### D1. Tier-0 time conversion (F05): owner decision, because the lock changes

**Reproduction.**
- `BirthData(..., second=22.9999999)` passes `validate_birth_data`.
- `calculate()` then raises `ValueError: microsecond must be in 0..999999` at `engine/services/time_service.py` (`local_datetime`).
- The failure threshold is a fractional part of at least 0.9999995 s, where it rounds to 1,000,000 µs.

**Affected paths.**
- Everything through `calculate()`: the natal snapshot, `kp_chart`, Vimshottari, Parashari drishti, house lord and yoga, `projection.natal` and `main`.
- Also `certify_current_engine.py`, so the change is inside the formally locked Tier-0 pipeline (`ADR-0005`, `ADR-0034`).
- `varshaphal.record` is whole-second (D18), and so are evidence `OriginMoment` values.

**Options.**
- **T-a' (recommended).** Keep the formula. Carry exactly the 1,000,000 µs case into the next whole second. Refuse when that second would be 60, so there is no minute, hour, date or DST carry.
  - Scratch evaluation: identical results on 183,191 of 183,191 currently working random inputs.
  - 22.9999999 becomes :23.000000.
  - 59.9999999 is refused, and so is 23:59:59.9999999.
  - `fold=1` is preserved, and 59.9999994 is unchanged.
- **T-b.** Refuse those inputs in validation.
- **T-c.** Truncate. This changes existing values and is not recommended.

**Recertification plan.**
1. Record a lock-amendment ADR first.
2. Change `time_service.py`, and `validation.py` for the refusal.
3. Add carry controls at the second, minute, date and DST (fold) edges, plus named mutations.
4. Run `certify_current_engine.py` in CI. The Tier-0 artifact must be unchanged outside volatile fields.
5. Run `test_tier0_certification.py`, `test_official_swetest_reference.py`, all certifiers, drift and four-job CI.

### D2. KP proximity warning (F06): CEO and owner

**Reproduction.** At 29.999999 degrees the API reports 380.0036 arcsec, but the sign boundary is 0.0036 arcsec away. The minimum omits the sign distance, although the docstring says "at any level".

**Why it is a decision.** `legacy/kp.py` computes it the same way, and `test_kp_legacy_equivalence.py` asserts equality. H-07 is open. There is no engine consumer.

**Options.**
- (a) Narrow the docstring and claim to star, sub and sub-sub. No value changes. Recommended now.
- (b) Include the sign distance. This changes values, breaks legacy equivalence, and needs KP_CHAIN_V1 recertification.
- (c) Add a separate sign-inclusive field.

### D3. Transit destination label (F02): owner, because a ratified contract is amended

**Reproduction.**
- Mercury under Lahiri, JD UT 2460769.0196457277, retrograde across 333;20 degrees.
- Positions before and after give nakshatra 26 then 25. ACE declares 26.
- The direct crossing at 2460777.0272 is correct.

**Why it is a decision.** `ADR-0065` ratified `declared_division` as the certified classifier applied to `target_longitude`, regardless of direction, and its Gate E asserts that equality. The model docstring, the `events.py` docstrings and spec Gate 2 say "crossing INTO".

**Options.**
- (a) Make `declared_division` direction-aware. Values change for retrograde events only, and Gate E changes.
- (b) Keep it as the boundary owner, correct the docstrings, and add an `entered_division` field. This is additive and changes no certified value. Recommended.
- (c) Both.

**Tangent events** (direction 0) would have entered division `None`.

**Controls either way.** Forward and retrograde at every sign and nakshatra boundary, including the 0/360 wrap, against an independent before/after classification.

### D4. Trikalam day pairing (F01): owner convention decision

**Mechanism.**
- `trikalam_period` searches sunrise and sunset separately from UT midnight. Further than about 90 degrees from Greenwich they belong to different daylight periods.
- PyJHora 4.8.7 searches both from local midnight (`jd_utc - tz/24`), so its pairing depends on the place's timezone.

**Evidence** (WSL oracle, `trikalam_oracle_probe.py`):

| Case | ACE Rahu window | PyJHora day length, tz=0 | PyJHora day length, true tz | Weekday tz=0 / true tz |
|---|---|---|---|---|
| Tokyo 2025-03-21 | -88.55 min, OK | -11.95 h | 12.03 h | 4 / 5 |
| San Francisco 2025-03-21 | -88.57 min, OK | -11.96 h | 12.06 h | 4 / 5 |
| Kolkata, London (controls) | +91.08, +91.95 min | positive | positive | 5 / 5 |
| H3 Sydney 1946 (certified holdout) | -105.59 min, OK | -14.24 h | 9.77 h | 4 / 5 |
| H7 Tokyo 2033 (certified holdout) | -83.63 min, OK | -11.30 h | 12.72 h | 5 / 6 |

**Gates B and F share the defect.**
- `certify_trikalam.py` Gate B re-derives the result with the same pairing.
- Gate F calls PyJHora with `Place(..., 0.0)`.
- So the current TRIKALAM_V1 certification passes on negative windows for H3 and H7.

**Options.**
- (a) Add an explicit timezone or UTC-offset input and pair from local midnight, as the pinned variant does. This is an API and contract change, with Gates B and F rerun at the true offset.
- (b) Pair the found sunrise with the next sunset, UT-only. This is a new pairing convention, and the weekday alignment differs from PyJHora.
- (c) An interim fail-closed rule: `INDETERMINATE` whenever sunset is not after sunrise. This removes wrong output but loses coverage at large longitudes, and H3 and H7 in Gates B and F must be amended.

**Recommendation:** (c) immediately, then (a). Both need approval, because they change certified outcomes and gates. The frozen offset tables are unaffected.

### D5. H2 pre-selection exposure (F04): owner, because a new normative rule is needed

**Independent reproduction** (`h2_repro.py`, synthetic only, no protected-validation read):
- Four confirmed events: one read for development, one read for tuning, one read for development and then corrected, and one untouched.
- `freeze_and_select` accepted and selected all four. Selection reproduces.
- After the lock, a development read is refused, so post-lock protection works.
- `leakage_findings` returns `[]`.

**The gap.**
- `ADR-0113` D1, and `ADR-0116` AC6 and AC9, cover the freeze, the selection and protection after the lock.
- No ratified rule makes earlier excluded-purpose exposure an eligibility criterion.
- `leakage_findings` inspects only reads made after the lock.

**Proposal** (not implemented):
- E1. A member is ineligible if any granted read for selection, tuning, rectification or development served its EVR before the freeze. Exposure attaches to the EVR across revisions, so a correction does not clear it. An aggregate read exposes every entry it served. Audit reads don't count.
- E2. `freeze_and_select` refuses such a set in the same transaction, naming the exposed members.
- E3. `leakage_findings` adds a finding for any already-frozen member that was exposed before its freeze, so older stores are detected.
- E4. Controls: development-viewed, tuning-viewed and viewed-then-corrected members are refused. Untouched members stay eligible. The existing post-lock control is kept.

A prototype check over the existing access log flagged exactly the three exposed events and not the untouched one.

**Note.** `engine/evidence/ledger.py` is blob-frozen by VARSHA_RECORD (`ADR-0150` s3.1), so implementing this also needs a re-pin there.

### D6. Three TRANSIT_V1 overclaims (F07): owner, per callable, under DP-040

Each is already `OPEN_SCOPE_OVERCLAIM` in `docs/CERTIFICATION_REMEDIATION_BACKLOG.json`, with disposition reserved to the owner.

| Callable | Assessment |
|---|---|
| `returns()` | A thin `find_crossings` wrapper. It inherits F03. F02 doesn't apply (no division) |
| `natal_conjunctions()` | The same as `returns()` |
| `transit_view()` | Snapshot-based, does not use `find_crossings`, and is unaffected by F02 and F03 |

None has an engine consumer beyond the capability declarations. No change was made.

### D7. Exact crossing roots (F03): owner, because ratified acceptance criteria change

**Reproduction.** A root exactly on a window endpoint or an internal grid sample is dropped (`d0 * d1 >= 0`), contrary to the closed-window docstring. This is the known M-11, plus internal samples.

**Candidate fix.**
- On local branch `forensic-remediation-f03-candidate`.
- Exact sample roots are collected once per instant. An exact root at a station is left to the tangent rule.
- It passes T-1 to T-7, including an independent closed-form event-set validator, and kills M-T1 to M-T4.

**Why it is held.**
- `engine/transits/crossing.py` is blob-frozen by SOLAR_RETURN_V1 gate J (`ADR-0148` SR10) and by VARSHA_RECORD (`ADR-0150` s3.1).
- SOLAR_RETURN_V1 gate F, its pytest twin and SR6 assert the M-11 loss as a premise.

**Requested.**
1. Approve the fix.
2. Re-pin the blob in both certifiers.
3. Change gate F's premise to "the kernel reports the exact hit, and `_solve` still refuses it".

Under the closed-window contract a root on a shared boundary between tiled windows is reported by both windows. Making windows half-open would be a separate contract amendment.

**On this branch.** The six F03 defect tests are strict `xfail` (`raises=AssertionError`). They still run and must fail. The controls run normally.

## 4. Amendments to the frozen criteria

See `EXIT_CRITERIA.md` s4.

1. The `judge_marriage` guard and its mutation were withdrawn. Evidence-foundations Gate AD requires `require_kp_chart` to be the check that refuses, and the gate was not changed.
2. F03 was held for decision D7.

A third correction came from a gate, not from the criteria. The first guard used `getattr`, and the containment gate (`test_the_engine_getattr_dispatch_targets_only_the_repository`) flagged it as dynamic dispatch in an engine module. It was rewritten with `dataclasses.asdict`.

## 5. Unchanged lineage

**Engine changes on this branch:** `engine/kp/chart.py` and `engine/kp_interpretation/conditions.py` only.

**Unchanged:**
- The Tier-0 pipeline.
- `engine/transits/`.
- `engine/astrology/trikalam.py` and its frozen offset table.
- `engine/evidence/`.
- Every blob pinned by `certify_solar_return.py` and `certify_varsha_record.py`.

No certification artifact changes outside volatile fields.

## 6. Not done

- No push, PR, merge or CI. Pushing needs authorization.
- No decision-log entry and no state or handoff edit on this branch. These avoid conflicting with P2's unmerged ADR-0151 records, and the canonical records reconcile once the decisions are taken and the branch is authorized.
- No real data, no protected-holdout access, and no new P2 to P6 work.
