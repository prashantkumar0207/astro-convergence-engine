<!--
Document status header - keep current on every edit.
-->
| Field | Value |
|---|---|
| Status | PROPOSED - execution record of the owner-ratified remediation bundle (`ADR-0152`; PR #80 comments 7437908101 and 7437928539) for the CEO's consolidated certification checkpoint, and (s10) the v2.1.0 delta for the CEO's HOLD H1/H2 (PR #81 comment 7452162163); certifies nothing. v1.0.0 (decision requests) is retained in Appendix A |
| Version | 2.1.0 |
| Owner | Project Owner (`ADR-0051` D4) |
| Last updated | 2026-12-06 |
| Review cadence | Until the CEO's consolidated checkpoint and the owner's decision on the remediation PR |

# Forensic remediation 2026-12-05: execution record of the ratified bundle (F11, D1 to D7)

- **Base:** `main` `dea7ea53f265b44fe9cd89b564354526c7517a39` (re-verified with `git ls-remote` before commit).
- **Decision:** `ADR-0152` records the owner's ratification of the CEO disposition. Claude's v1 alternatives are not
  ratified where they differ (Appendix A keeps them as history).
- **Frozen criteria:** `EXIT_CRITERIA.md` v2.0.0, committed with its tests at `79369da` before any code. On the code it
  replaces (`466c520`) the frozen defect tests failed (202) and the controls and proofs passed (107).
- **Untouched:** P2 (`tajika-dignity-v1` at `7607e3f3916cdf9251b49195ee9ab2d18146bffe`), including its sealed files
  outside Git (SHA-256 re-verified unchanged: `transcription_claude.json` `52aaae03...76f2`, `notes_claude.md`
  `c57e2bf6...9e62`). O1 to O3 stay pending. No real data, no protected-holdout read, no prediction or confidence.
- **No PASS is claimed.** This record is evidence for the CEO's audit.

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

## 2. Implementation, item by item

Every item below is the CEO disposition as ratified. "Frozen tests" are the `EXIT_CRITERIA.md` v2.0.0 files; all pass.

### F11. KP full-profile boundary on every judgment entry path

- **Entry paths audited (all guarded):** `kp_chart(BirthData)` and `kp_interpretation.application` both reach
  `kp_chart_from_snapshot` (`require_kp_profile` after its three refusals); the interpretation boundary
  `require_kp_chart` (used by `evaluate`); and now the public `judge_marriage` itself (`engine/kp/significators.py`).
  No production path reaches a judgment without the full `kp_krishnamurti` provenance check.
- **Rule-logic fixtures:** `KP_SYNTHETIC_FIXTURE_PROVENANCE` (`engine/kp/chart.py`) is the KP provenance with
  `ephemeris_mode="synthetic_fixture"`. `judge_marriage` judges it; the adapter never produces it and
  `require_kp_chart` refuses it. The two synthetic builders (`scripts/certify_kp_significator.py`,
  `engine/tests/test_kp_significators.py`) now declare it instead of `provenance=None`.
- **Evidence-foundations Gate AD:** its control "a KP chart under another profile is answered without
  require_kp_chart" now names the later refusing check (`handed_to="KP requires the complete kp_krishnamurti
  profile"`), proving the layering instead of failing on it. Its other controls are unchanged (K-9).
- **Results:** `test_kp_full_profile_guard.py` 46 pass; M-K1 to M-K5 killed; `KP_SIGNIFICATOR_V1`, `KP_CHAIN_V1`
  and `SIGN_CONVENTION_V1` artifacts differ only in volatile fields (not committed).

### D1. Tier-0 fractional-second carry (narrow lock amendment)

- `engine/services/time_service.py` `local_datetime`: when the microsecond rounds below 1,000,000 the construction is
  exactly the old one. When it rounds to 1,000,000, the whole second is resolved in the IANA zone with its `fold`,
  one second of elapsed time is added in UTC, and the result is expressed in the same zone. Nothing in [0, 60) is
  refused for nearness to 60; no leap second.
- **Results:** `test_time_carry.py` 91 pass, including 200,000 seeded preservation inputs bit-identical to an inline
  copy of the old formula, the hand-stated carries (second, minute, year, spring-forward, both fall-back folds) and
  the edge grid. `certify_current_engine.py` PASS (anti-fitting 250 modules, 0 findings; 264 planet and 264 cusp
  comparisons; worst planet error 0.000179 arcsec); its artifact differs only in volatile fields.
  `pytest test_tier0_certification.py test_official_swetest_reference.py`: 5 passed (WSL, the CI command).
  M-T0-1 to M-T0-4 killed.

### D2. KP proximity: additive sign-boundary distance

- `KpChain.nearest_boundary_arcsec` keeps its legacy value and is documented as star, sub and sub-sub only.
  Additive `sign_boundary_arcsec` (distance to the nearer sign boundary) and `nearest_any_boundary_arcsec` (the
  minimum). At 29.999999 degrees: sign 0.0036, nearest-any 0.0036, legacy 380.0036 arcsec.
- **Consumer audit (P-4):** outside tests and the model, no engine module reads any of the three fields
  (`engine/kp/chain.py` writes them; `engine/models/dasha.py`, `engine/kp/intervals.py` and
  `engine/dasha/vimshottari.py` mention the legacy field in docstrings only). `engine/models/dasha.py` still describes
  H-07 as "open" in a docstring; it is left unchanged here (not part of this bundle) and is noted for a later
  records pass.
- **Results:** `test_kp_chain_sign_boundary.py` 11 pass (exact `Fraction` recomputation); legacy equivalence
  unchanged; `KP_CHAIN_V1` artifact volatile-only; M-P1, M-P2 killed. `docs/KP_CHAIN_SPEC.md` 1.1.0.

### D3. Transit `entered_division`

- `TransitEvent.entered_division` (additive, default `None`): direction +1 gives the division beginning at the
  boundary; -1 the one ending at it (wrapping 1 to 12 or 27); a tangent and every other kind give `None`.
  `declared_division` keeps its `ADR-0065` value; the docstrings that called it the division crossed "into" are
  corrected.
- **TRANSIT_V1 gate `F_entered_division`:** 59 real-ephemeris cases (4 retrograde, 3 across the 0/360 wrap), each
  checked against an independent classification 0.01 day after the event; negative control (a direction-blind
  `_entered`) rejected.
- **Results:** `test_transit_entered_division.py` 82 pass, including the forensic Mercury case (entered 25,
  declared 26). M-E1 to M-E3 killed.

### D4. TRIKALAM local-day contract

- `trikalam_period(..., *, timezone)` requires an explicit IANA zone. The local day is the query instant's civil date
  there, from local 00:00 (fold 0). Daylight is the first sunrise at or after that start (before the next local
  day), paired with the first sunset after it (`local_daylight`). The weekday is the local civil weekday, rolled
  back before sunrise. Status is OK only with positive daylight and a contained window; otherwise INDETERMINATE.
  Offsets and `PERIOD_FRACTION` are unchanged. `panchanga.vara` is no longer used by trikalam (the capability member
  is now `local_daylight`).
- **Rounding:** `end = start + daylight/8` can exceed the sunset by floating-point rounding (63 of 4,380 swept days,
  at most a few ULPs). The containment check allows 4 ULPs of the sunset and the reported end is capped at it. A
  sweep of 11,340 queries over 12 zones found 0 ordinary days reported INDETERMINATE.
- **Independent validator** (`validate_trikalam_holdout.py`, rewritten): its own timestamp arithmetic for the local
  day, holdout timezones named explicitly (H1 Europe/London, H2 America/New_York, H3 Australia/Sydney, H4/H8/H10/H11
  Asia/Kolkata, H5 Atlantic/Reykjavik, H6 America/Guayaquil, H7 Asia/Tokyo, H9 Europe/Paris), DST cases D1 New York
  2025-07-04, D2 London BST, D3 Sydney 2025-01-15, circumpolar cases in Arctic/Longyearbyen, queries at local 12:00
  and 03:00: PASS, 30 cases, 174 comparisons.
- **TRIKALAM_V1:** Gate B 14 cases x 2 profiles x 3 elements x 2 query hours = 168 comparisons, 0 mismatches,
  windows positive and contained. Gate C: 21 weekday/element combinations, 2 circumpolar cases, the ULP battery
  with its negative control, 3 rounding overshoots capped. Gate D: daylight equals the rise/set primitives. Gate F
  (live PyJHora 4.8.7, `Place` timezone = the case's true UTC offset at local noon, never tz=0): 16 cases, 96
  comparisons, 0 mismatches within 20 minutes, weekday equal, oracle daylight positive; negative controls (a broken
  offset table; the old UT-midnight pairing at H7) rejected.
- **Results:** `test_trikalam_local_day.py` 59 pass; `test_trikalam.py` 27 pass. M-D4-1 to M-D4-6 killed; M-D4-4a
  is a recorded equivalent mutant (s6).

### D5. H2 pre-selection exposure

- `engine/evidence/ledger.py`: `freeze_and_select` computes the last access number, then `_refuse_exposed` before any
  insert, in the same transaction. Exposure: a granted read whose purpose is in `EXCLUDED_FROM_PROTECTED`, at or
  before that access, that served the EVR (any revision). `leakage_findings` adds L5 for an already-frozen member
  exposed before its freeze. `_refuse_disqualified` refuses `register_protocol` and protected-validation reads
  against such a holdout. Nothing is erased.
- **Evidence-foundations:** Gate I's clean path freezes first and only then reads for development (checking that the
  protected entries are excluded). Gate I adds the L5 control (tuning read, freeze with the check disabled, L5
  flagged, registration refused "disqualified", `reproduces` still true): controls 10 to 12. Gate H adds the
  exposure refusals: refusals 64 to 67.
- **Results:** `test_h2_pre_selection_exposure.py` 10 pass; `test_evidence_foundations_gate_i.py` 14 pass.
  M-H1 to M-H4 killed. E1 to E4 mapping in s4.

### D6. DP-040 1-B, 2-A, 3-A

- **1-B:** `transits.returns` is `INHERITED_NEUTRALITY_PROVEN`, delegate `engine.transits.crossing.find_crossings`,
  neutrality test `engine/tests/test_transit_scope_dispositions.py::test_returns_is_neutral_over_find_crossings`
  (real and synthetic cases, tangent included).
- **2-A:** TRANSIT_V1 gate `G_natal_conjunctions`: 14 pairs against an independent merge, ties in 3 caller orders;
  the tie-reversing mutant rejected.
- **3-A:** TRANSIT_V1 gate `H_natal_view`: each of 7 provenance fields refused by name; cross-profile and missing
  provenance refused; 9 x 10 = 90 contacts; 50,090 separations against `engine.astronomy.aspects` (including 50,000
  random unnormalised pairs); controls (a name-only guard; an unfolded separation) rejected.
- The three backlog overclaims are CLOSED with `ADR-0152` D6 evidence. `check_scope_coverage.py`: 0 open tracked
  overclaims, 1 inherited claim. `c4_reachability.json` regenerated (388 in use and covered, 148 not in use,
  1 unknown); its diff is `local_daylight` added, `vara` no longer called by trikalam, `require_kp_profile` now
  called by `judge_marriage`, and `natal_conjunctions` and `transit_view` covered.
- **Gate correction (s5).** S5 needed a narrow correction for a capability whose only member is inherited.
- **Results:** `test_transit_scope_dispositions.py` 13 pass; M-R1 to M-R4 and M-S5 killed.

### D7. Exact crossing roots and enumerated re-pins

- `engine/transits/crossing.py`: an exact zero of the target difference on a sample instant (window end or grid
  sample), not at a station, is reported once with its direction; a stationary exact contact stays the tangent
  rule's.
- **SOLAR_RETURN_V1 gate F:** the M-11 loss assertion is replaced by positive completeness (the kernel reports
  `[(edge, 1, 0.0)]` once for each window end); the solar-return refusal is unchanged. Gate F accepted cases 13 to 15
  (the two completeness cases).
- **Re-pins** (only the enumerated changed blobs; each certifier keeps an `ADR_0152_REPINS` map of historic to
  current blob ids, so the `87da426` and `9ab7a52` lineage stays readable):

| Pin set | File | Historic blob | Current blob |
|---|---|---|---|
| SOLAR_RETURN_V1 gate J (SR10) | `engine/transits/crossing.py` | `4c041c9b` | `bccb817c` |
| | `engine/transits/events.py` | `622ab4a3` | `71d17829` |
| | `engine/transits/view.py` | `9929ab3a` | `6d105d77` |
| | `engine/models/transit_event.py` | `d811ce23` | `2d6edf32` |
| | `scripts/certify_transits.py` | `b7f3e2db` | `e26372e3` |
| VARSHA_RECORD_V1 R8 (`ADR-0150` s3.1) | `engine/evidence/ledger.py` | `44eb9928` | `99d3b210` |
| | `engine/transits/crossing.py` | `4c041c9b` | `bccb817c` |

  `validate_transits_holdout.py` did not change and is not re-pinned. Every other pinned blob is byte-identical to
  `dea7ea5` (both certifiers PASS: gate J "17 files identical", R8 "57 files identical").
- **Results:** `test_transit_exact_roots.py` 20 pass with no xfail; `test_solar_return.py` passes; SOLAR_RETURN_V1 and
  VARSHA_RECORD_V1 PASS. M-T1 to M-T4 killed. `docs/PROJECT_BACKLOG.md`'s M-11 sub-item is marked resolved.

## 3. Count reconciliation (F11)

- **13 dates, 13 verdicts.** The stock-profile verdicts on the 13 forensic dates are 10 MIXED, 2 UNDETERMINED and
  1 DENIED. v1's "11 MIXED, 2 UNDETERMINED, 1 DENIED" (which sums to 14) was a transcription error; the underlying
  run was 13 verdicts throughout.
- **6 F03 tests, 13 xfails.** v1's "six F03 defect tests" are six test functions; with parametrization they are 13
  cases, which were the 13 strict xfails. All 13 now pass with no xfail marker.

## 4. D5: CEO items E1 to E4 in the pushed record

| CEO item | Requirement | Where it is met |
|---|---|---|
| E1 | An EVR served by a granted selection, tuning, rectification or development read before the freeze is ineligible; exposure attaches across revisions and corrections; aggregate reads expose all they served; audit and refused reads do not | `engine/evidence/ledger.py` `_exposures` / `_refuse_exposed`; tests `test_each_excluded_purpose_makes_an_event_ineligible` (4 purposes), `test_an_aggregate_development_read_exposes_every_served_entry`, `test_exposure_survives_a_correction`, `test_refused_and_audit_reads_do_not_expose`; M-H2, M-H3 |
| E2 | `freeze_and_select` refuses in the same transaction, naming the exposed members | `_refuse_exposed` runs before any insert; the refusal names the EVRs and purposes; the per-purpose test asserts 0 rows in `eligible_sets`, `holdouts` and `protected_events` after refusal; Gate H refusals 64 to 67; M-H1 |
| E3 | `leakage_findings` reports an older store's pre-freeze exposure (L5); the holdout is disqualified for blind validation; nothing is erased | L5 finding; `_refuse_disqualified` in `register_protocol` and protected reads; tests `test_legacy_pre_freeze_exposure_is_flagged_and_disqualifies_the_holdout`, `test_legacy_protocol_registered_before_disqualification_cannot_read`; Gate I L5 control; M-H4 |
| E4 | Controls: viewed and corrected members refused, untouched eligible, post-lock control kept | the tests above plus `test_post_lock_exclusion_still_holds`; Gate I's clean path now freezes before its development read |

## 5. Gate correction: S5 and fully inherited capabilities

`scripts/check_scope_coverage.py` S5 reported `transits.returns` as a scope overclaim after the 1-B disposition. It
only accepted an ungated capability tracked by an OPEN backlog entry. No inherited claim had existed before
(`ADR-0107`: "None is"), so the path was never exercised by a real capability. `ADR-0099` s5 makes a committed
neutrality test the route by which a pure delegator inherits certification, and S9 verifies that test and the
delegate for each member.

- **Correction:** S5 also accepts an ungated capability when every member is `INHERITED_NEUTRALITY_PROVEN`. One
  non-inherited, ungated member keeps it an overclaim.
- **Controls** (`engine/tests/test_stage_b_coverage_gates.py`):
  - `test_s5_accepts_a_capability_whose_every_member_is_inherited` fails on the uncorrected gate (run and observed)
    and passes on the corrected one.
  - `test_s5_still_rejects_a_capability_mixing_an_inherited_and_an_untracked_member` and
    `test_s5_rejects_the_inherited_capability_once_its_disposition_is_dropped` pass on both.
  - Mutation M-S5 (`all` to `any`) is killed. The existing S9 controls (missing delegate, missing or invented test)
    are unchanged and pass.
- **Superseded "today" tests:** `test_c5_no_inherited_certification_is_claimed_today` and
  `test_c5_transit_delegators_claim_no_inherited_certification` asserted the pre-`ADR-0152` state. They are replaced
  by `test_c5_the_only_inherited_certification_is_returns_under_adr_0152` and
  `test_c5_transit_delegators_follow_adr_0152`.

This is a governance-gate change. It is disclosed here for the CEO to audit.

## 6. Post-freeze test changes (disclosed)

**Frozen files.** No expected value was changed.

1. `test_time_carry.py`:
   - The fall-back rows compared `local == utc`. Under PEP 495 an inter-zone `==` involving a fold time is always
     False, so those rows could never pass. They now compare `astimezone(utc)`, `timestamp()` and the zone.
   - Added `test_fall_back_carry_wall_time_offset_and_fold`, two cases: wall time, offset and fold after each carry.
2. `test_transit_scope_dispositions.py`: the house-system row used "P", which is `PARASHARI_LAHIRI`'s own value and
   so altered nothing. It now uses "W", and every row asserts that its value really differs.
3. `test_trikalam_local_day.py`, 36 to 59 cases. Added:
   - `test_rounding_overshoot_past_sunset_is_capped_not_hidden`;
   - `test_window_outside_its_daylight_is_refused_not_reported`;
   - `test_swapped_pairing_refused_for_every_offset` (7 weekdays x 3 elements). It was added after M-D4-4 (both
     positivity sites removed) and M-D4-6 (containment removed) survived the frozen set.

**Pre-existing tests and declarations amended because they asserted the superseded contract or state, found by the
full suite:

- `engine/astrology/sign_conventions.py`: `KpChain.sign_boundary_arcsec` declared `NOT_AN_INDEX`. SIGN_CONVENTION_V1's
  registry requires every sign-named model field to be declared, so the D2 field failed
  `test_every_sign_typed_field_is_declared` until declared. It is a distance in arcseconds, like `sign_lord` a
  non-index. No existing declaration changes; SIGN_CONVENTION_V1 is recertified (s8).
- `test_evidence_wp_e5.py::test_ac13_no_certified_rule_table_is_touched` diffs `engine/astrology`, `engine/astronomy`
  and `engine/knowledge/data` against `origin/main`. It now allows exactly the two `ADR-0152` files and proves
  independently that what AC13 protects is unchanged: the `_OFFSETS` table and `PERIOD_FRACTION` equal `origin/main`'s
  (AST comparison), and every existing sign declaration is identical with exactly one addition.
- `test_evidence_wp_e3.py::test_ac9_a_development_read_before_the_lock_is_not_a_leak` froze entries served by a
  pre-lock development read. Under D5 that freeze is refused. The read now serves only entries outside the frozen set
  (still no L1 to L4 leak), and freezing a served entry is asserted refused.
- `test_stage_b_coverage_gates.py::test_c3_command_line_fails_when_the_backlog_is_stripped` relied on the three real
  open overclaims; with them closed it became vacuous. It now plants the pre-`ADR-0152` open overclaim on the copies
  before stripping the backlog, so it still proves the command line fails S5.
- `.github/workflows/ci.yml`, step "Negative control, C2, C3 and C4 must each actually fail": its C3 probe stripped
  the backlog's open overclaims and expected C3 to fail. With none left open, the probe was vacuous and CI run
  `47567636766` (head `e911356`) failed it ("C3=0"). The probe now plants an open, untracked `transits.returns`
  overclaim on copies of the artifacts. It also requires an `S5 SCOPE OVERCLAIM` line in the output, as the C4 probe
  already does for its expected line.
  - Verified in WSL: the old probe exits 0 on the real tree (reproducing the failure), and the repaired step passes.
  - With `check_scope_coverage.py` disabled (exits 0 unconditionally), the repaired step fails. The gate was restored
    afterwards and its bytes verified.
**
- `test_trikalam.py`: rewritten for the explicit timezone. Its negative control patches `_vedic_weekday`.
- `test_kp_significators.py`: the synthetic marker.
- `test_evidence_foundations_gate_i.py`: controls 12, with the L5 label.
- `test_m05_transit_provenance.py`, `test_stage_c_exit_closure.py`: the overclaims are closed only by `ADR-0152`.
- `test_stage_b_coverage_gates.py`: the planted-overclaim controls, plus s5.

**Mutation set.** It was extended beyond the frozen list with M-D4-5 (no rounding cap), M-D4-6 (no containment),
M-D4-4a (equivalent, s7) and M-S5.

## 7. Named mutations

- **Runner:** `reports/forensic_remediation_2026-12-05/mutations_v2.py`, committed. Output:
  `mutations_v2.json`, committed.
- **Procedure:**
  1. Run on a scratch copy of this tree (a git work tree).
  2. Require the unmutated tree to pass every named test.
  3. Apply each mutation, run its named tests with `-x`, and restore the bytes, verified by hash.
- **Result:** the unmutated baseline passed every named test (455 passed). All 33 required mutations were killed: M-T0-1 to M-T0-4, M-K1 to M-K5, M-P1, M-P2, M-E1 to M-E3, M-D4-1 to M-D4-6, M-H1 to M-H4, M-R1 to M-R4, M-T1 to M-T4, M-S5. One equivalent mutant, M-D4-4a, survived as proved (`all_required_killed: true`, `required: 33`).
- **M-D4-4a is equivalent, not a kill.** It removes the `daylight > 0` check alone. When daylight <= 0,
  `end = start + daylight/8 <= start`, so the retained containment check `rise <= start < end <= ...` returns the same
  INDETERMINATE result for the same inputs. M-D4-4, which removes both enforcement sites, is killed.

## 8. Certifiers, artifacts and gates

- **Certifiers.** Every CI certifier passed in WSL Ubuntu 24.04 (Python 3.11.17; PyJHora 4.8.7 for the oracle tier):
  - base tier: current_engine, kp_chain, sign_convention, rise_set, kp_significator, parashari_yoga,
    evidence_foundations, solar_return, varsha_record;
  - oracle tier: d2, d3, d4, d7, d12, d16, d20, d24, d30, d40, d45, vimshottari, transits, parashari_drishti,
    panchanga, trikalam, support_paths, parashari_house_lord.

  The final run used a native WSL clone of `79369da` overlaid with this tree's changed files, with the committed
  artifacts restored first so each certifier regenerated its own. The Windows-mounted tree was too slow for SQLite and
  subprocess I/O. The regenerated artifacts were copied back. An earlier run, before the S5 and sign-declaration
  changes, also passed all 27.
- **Artifacts changed by decision (committed):**
  - `TRANSIT_V1`: gates F, G, H, the D6 dispositions, the scope text;
  - `TRIKALAM_V1`: gates B, C, D, F, the `local_daylight` member, the scope and oracle text;
  - `EVIDENCE_FOUNDATIONS_V1`: H 64 to 67, I 10 to 12;
  - `SOLAR_RETURN_V1`: gate F accepted 13 to 15;
  - `SIGN_CONVENTION_V1`: the declaration registry gains `KpChain.sign_boundary_arcsec` (not an index);
  - each artifact's console and report files.
- **Rendered reports:** each committed artifact's `.report.md` must render byte for byte from its JSON
  (`test_certification_evidence_agreement.py`). The first push restored `sign_convention.report.md` and
  `solar_return.report.md` as volatile-only while committing their JSON, so CI run `47567636766`'s no-oracle job
  failed that test on the date line. Both were re-rendered from the committed JSON with the certifiers' own
  `certification_support._render`; the test passes (11 pairs) and drift passes (85 of 85).
- **Every other artifact:** identical outside volatile fields. They were not committed. `VARSHA_RECORD_V1` and
  `KP_SIGNIFICATOR_V1` did not change substantively.
- **Governance and coverage gates:** ADR numbering, retired identifiers, identifier families, reachability, scope
  coverage and capability state all PASS. Artifact drift: before commit, it lists exactly the decision changes in the five artifacts above and their reports, and nothing else. After commit, CI regenerates and must match the committed decision artifacts outside volatile fields.
- **Full `pytest` (Windows):** 3005 passed, 0 failed, 0 skipped, 0 xfailed (`python -m pytest -q -rsxX`, Python 3.12.10, final tree before commit).

## 9. Not done

- No merge, no force-push, no scratch deletion, no real data, no protected-holdout exposure, no prediction or
  confidence, no Codex task, no P2 work.
- CI run IDs for the pushed head are reported in the PR #80 checkpoint and the handoff, not here.

## 10. v2.1.0 delta: the CEO's HOLD residuals H1 and H2 (PR #81 comment 7452162163)

The CEO audited `0ccefda` and held on two closure defects inside the existing D7 and D4 criteria. Under `ADR-0152`
(no new authority) only these two were corrected. Every other v2.0.0 implementation, result and pin above is
preserved. `EXIT_CRITERIA.md` s10 (v2.1.0) and its two test files were committed at `2726d05`, before the code.

**Reproduced against the actual code first** (`0ccefda` tree, Windows, Python 3.12.10):
- **H1:** the CEO's synthetic Mercury trajectory, `L = 30 + 0.01 (t - T)^2`, `T = 2460927.5`, window `[T, T + 0.8]`,
  returned `()` from `find_crossings`. Of the eight touching-station cases (start in the CEO's window and in a long window, end, internal sample; curvature +/-), only the start with positive curvature was lost. The other seven already gave one tangent through a bisected station.
- **H2:** `_instant(nextafter(2461041.5, -inf))` returned `2026-01-01 00:00:00+00:00`, so `local_daylight` dated the
  instant `2026-01-01` in UTC.
- **Frozen tests on the `0ccefda` code:** 35 failed (the defect cases) and 27 passed (the controls).

**Fixes (commit `521c9ca`):**
- **H1, `engine/transits/crossing.py`:** a zero-speed exact sample root is appended to the station list for the
  tangent rule instead of being dropped. The tangent rule's existing dedup (2 x `TIME_TOLERANCE_DAYS` against events
  already emitted) keeps a bisected station where one exists, so no duplicate is possible and the other seven cases
  are unchanged. The nonstationary exact-root repair is untouched (controlled at both ends, speed +/-1.5).
- **H2, `engine/astrology/trikalam.py` `_instant`:** the JD's exact binary value (`Fraction`) is converted to seconds
  and floored to the microsecond, instead of rounded to the nearest millisecond. Local midnights lie on whole seconds
  (zone offsets are whole seconds), so flooring never moves an instant across one. The weekday, offset and daylight
  policy are unchanged (`_OFFSETS` and `PERIOD_FRACTION` are still checked by WP-E5 AC13).
- **After the fix:** the CEO's H1 case gives exactly one `tangent`, direction 0, at `julian_day == T`. The H2 case
  gives `2025-12-31 23:59:59.999959+00:00`, dated `2025-12-31`. Both test files pass (62).

**Tests (frozen at `2726d05`):**
- `engine/tests/test_transit_stationary_sample_roots.py`:
  - touching stations at the start (two windows), the end and an internal sample, curvature +/-;
  - the sign and nakshatra wrappers at the start, with `entered_division` None;
  - stationary near-miss controls at both ends (no event);
  - nonstationary exact-root controls at both ends;
  - a start tangent followed by a genuine crossing (both reported).
- `engine/tests/test_trikalam_midnight_boundary.py`:
  - expectations from exact integer/Fraction boundary arithmetic, independent of `trikalam.py`;
  - UTC, Asia/Tokyo and Atlantic/Azores in summer (a DST-derived zero offset): midnights exactly representable as a JD;
  - America/New_York EDT, Asia/Kolkata, Europe/London BST: not representable;
  - the CEO's case;
  - the exact midnight;
  - the last JD before and the first at or after each boundary;
  - full `trikalam_period` equality with the same local day one hour away (all three elements);
  - a nine-step representable walk across four boundaries.

**Mutations (runner extended, committed):**
- Added: M-T5 (zero-speed exact roots dropped, the `0ccefda` behaviour) and M-D4-7 (millisecond rounding before
  dating, the `0ccefda` behaviour).
- M-T2 is re-anchored to the corrected lines. It still deletes the whole zero-speed branch.
- A nearest-microsecond rounding mutant was considered and not added. Rounding could only cross a boundary lying
  within 0.5 us after a representable JD. Near these dates a whole day is exactly 2^31 JD ULPs, so the gap is
  fixed by the zone offset alone, and every civil offset that is a multiple of 15 minutes gives a gap of 0, 1/3 or 2/3 of a JD ULP (40.23 us). Searches
  over modern and historical (LMT) offsets in five zones found no case, so that mutant is equivalent on real zone data.
  Flooring is correct by construction for any whole-second boundary.
- Result: the unmutated baseline passed every named test (517 passed). All 35 required mutations were killed, including M-T5,
  M-D4-7 and the re-anchored M-T2. M-D4-4a again survived as the proved equivalent (`all_required_killed: true`,
  `required: 35`, `mutations_v2.json`).

**Re-pin (only the enumerated changed blob):**

| Gate | File | Historic | Superseded (`0ccefda`) | Current |
|---|---|---|---|---|
| SOLAR_RETURN_V1 gate J (SR10) | `engine/transits/crossing.py` | `4c041c9b` | `bccb817c` | `b166b7ac` |
| VARSHA_RECORD_V1 R8 | `engine/transits/crossing.py` | `4c041c9b` | `bccb817c` | `b166b7ac` |

`ADR_0152_REPINS` keeps (historic, current). A new `ADR_0152_SUPERSEDED` map records `bccb817c`. Every other pin
is unchanged. `engine/astrology/trikalam.py` is not pinned.

**Certifiers, artifacts and gates:**
- **Certifiers.** All 27 CI certifiers and the Tier-0 pytest pair PASS. They ran in WSL Ubuntu 24.04 on the native clone, overlaid with this tree's changed files and with the committed artifacts restored first.
- **Artifacts.** `check_artifact_drift.py` PASS: 85 of 85 evidence files are identical to the committed versions outside volatile fields. No artifact changes substantively, so none is re-committed.
- **Governance and coverage gates.** All PASS: ADR numbering, retired identifiers, identifier families, reachability (388 / 148 / 1, unchanged), scope coverage, capability state.
- **Full pytest (Windows):** 3067 passed, 0 failed, 0 skipped, 0 xfailed (`python -m pytest -q -rsxX`, Python 3.12.10,
  at `521c9ca`): the v2.0.0 count of 3005 plus the 62 new tests.

## Appendix A. v1.0.0 text (history; decision requests now decided by `ADR-0152`)

### A2. Completed repair: KP full-profile boundary (F11)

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

### A3. Decisions requested, each with the evidence that it is a decision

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

### A4. Amendments to the frozen criteria

See `EXIT_CRITERIA.md` s4.

1. The `judge_marriage` guard and its mutation were withdrawn. Evidence-foundations Gate AD requires `require_kp_chart` to be the check that refuses, and the gate was not changed.
2. F03 was held for decision D7.

A third correction came from a gate, not from the criteria. The first guard used `getattr`, and the containment gate (`test_the_engine_getattr_dispatch_targets_only_the_repository`) flagged it as dynamic dispatch in an engine module. It was rewritten with `dataclasses.asdict`.

### A5. Unchanged lineage

**Engine changes on this branch:** `engine/kp/chart.py` and `engine/kp_interpretation/conditions.py` only.

**Unchanged:**
- The Tier-0 pipeline.
- `engine/transits/`.
- `engine/astrology/trikalam.py` and its frozen offset table.
- `engine/evidence/`.
- Every blob pinned by `certify_solar_return.py` and `certify_varsha_record.py`.

No certification artifact changes outside volatile fields.

### A6. Not done

- No push, PR, merge or CI. Pushing needs authorization.
- No decision-log entry and no state or handoff edit on this branch. These avoid conflicting with P2's unmerged ADR-0151 records, and the canonical records reconcile once the decisions are taken and the branch is authorized.
- No real data, no protected-holdout access, and no new P2 to P6 work.
