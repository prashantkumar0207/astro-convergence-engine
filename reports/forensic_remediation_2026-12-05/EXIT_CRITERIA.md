<!--
Document status header - keep current on every edit.
-->
| Field | Value |
|---|---|
| Status | PROPOSED - frozen before code under the owner-authorized CEO directive on PR #80 (comment 7436605137); not ratified |
| Version | 1.1.0 |
| Owner | Project Owner (`ADR-0051` D4) |
| Last updated | 2026-12-05 |
| Review cadence | Until the remediation checkpoint is audited |

# Forensic remediation 2026-12-05: frozen exit criteria and controls

Base: `main` at `dea7ea53f265b44fe9cd89b564354526c7517a39`. P2 (`tajika-dignity-v1` at
`7607e3f3916cdf9251b49195ee9ab2d18146bffe`) is not touched. Finding labels (F01 to F11) are the input
forensic register's own labels. They are not repository identifiers.

These criteria, and the tests named here, are committed before any code change. The tests must fail on
the unchanged code where they test a defect (reproduction), and pass afterwards.

## 1. Repairs under existing ratified contracts

### 1.1 KP full-profile boundary (F11)

Contract: `ADR-0006` (KP chart under `KP_KRISHNAMURTI`) and `ADR-0078` (KP_SIGNIFICATOR_V1, Placidus).
The profile has five computed provenance fields that matter: Krishnamurti ayanamsa, Placidus (`P`),
mean node, sidereal frame and strict Swiss ephemeris. The default `time_basis` is also checked.

| # | Criterion | Test (`engine/tests/test_kp_full_profile_guard.py`) |
|---|---|---|
| K-1 | The stock profile is accepted, and the chart's provenance equals the profile, field by field | `test_stock_profile_accepted_and_provenance_is_complete`, `test_birthdata_entry_point_carries_complete_profile` |
| K-2 | Verdicts under the stock profile are unchanged on the 13 forensic dates | `test_stock_profile_verdicts_unchanged` |
| K-3 | The whole-sign variant is refused on all 13 forensic dates | `test_whole_sign_variant_refused_on_every_forensic_sample` |
| K-4 | Seven other house systems, unverified ephemeris and an altered frame, house system, ephemeris mode or time basis are refused, and the refusal names the field | `test_non_placidus_house_systems_refused`, `test_unverified_ephemeris_policy_refused`, `test_snapshot_with_altered_provenance_field_refused` |
| K-5 | The existing name, ayanamsa and node refusals still hold | `test_existing_name_ayanamsa_node_refusals_still_hold` |
| K-6 | The condition guard refuses a chart that isn't under the full profile, including one with no provenance | `test_condition_guard_refuses_*` |
| K-7 | Amended in v1.1.0 (s4). `judge_marriage` stays unguarded and its stock verdict is unchanged | `test_judgment_itself_is_not_a_profile_gate` |
| K-8 | The changed forensic judgment can't be reached through the adapter or the interpretation boundary | `test_whole_sign_judgment_unreachable_through_any_path` |
| K-9 | `certify_kp_chain.py`, `certify_kp_significator.py` and `certify_evidence_foundations.py` pass with artifacts unchanged outside volatile fields | Certifier runs |

Out of scope: a forged provenance that claims `P` over other cusps. Provenance is a declaration, not a
proof of how the snapshot was computed.

Named mutations, each of which must be killed:
- M-K1: drop the house-system comparison.
- M-K2: drop the ephemeris-mode comparison.
- M-K3: revert the condition guard to a name-only check.
- M-K4: withdrawn in v1.1.0 (s4).

### 1.2 Crossing completeness at exact sample roots (F03): held for decision in v1.1.0 (s4)

Contract: `find_crossings` docstring, "All events ... in [jd_start, jd_end]" (closed window), under
TRANSIT_V1 (`ADR-0008`). The tangent rule is unchanged.

| # | Criterion | Test (`engine/tests/test_transit_exact_roots.py`) |
|---|---|---|
| T-1 | A root exactly at the window start, or exactly at the window end, is reported once, in both directions | `test_root_exactly_at_window_*` |
| T-2 | A root exactly on an internal grid sample is reported once, in both directions | `test_root_exactly_on_internal_sample_is_reported_once` |
| T-3 | A root on a sample at the 0/360 wrap is reported once, for target 0 and target 360 | `test_wraparound_root_exactly_on_sample_at_zero_degrees` |
| T-4 | The sign and nakshatra wrappers inherit T-2 | `test_exact_internal_sample_root_through_sign_and_nakshatra_wrappers` |
| T-5 | A station that touches the target, on a sample or between samples, gives exactly one direction-0 tangent and no crossing | `test_station_touching_target_*` |
| T-6 | No false roots: a trajectory that never reaches the target, and an exact antipode on a sample, give nothing | `test_trajectory_that_never_reaches_target_has_no_false_root`, `test_antipode_exactly_on_samples_is_not_a_root` |
| T-7 | A multi-root event set equals an independent closed-form validator | `test_long_window_event_set_matches_independent_validator` |
| T-8 | Controls: an interior root is still reported once. Real-ephemeris certified timing is unchanged: `certify_transits.py` and `certify_solar_return.py` artifacts are unchanged outside volatile fields | `test_root_strictly_inside_is_reported_once_control`, certifier runs |

Named mutations, each of which must be killed:
- M-T1: drop exact sample roots again.
- M-T2: report an exact root at a station as a crossing.
- M-T3: report a shared-sample root from both adjacent pieces.
- M-T4: invert the direction of an exact root.

## 2. Items returned for decision before code

These need a contract, lock or normative change, so no code is written for them here.

- **Tier-0 time conversion (F05).** `time_service` is inside the formally locked Tier-0 pipeline (`ADR-0005`, `ADR-0034`).
- **KP proximity warning (F06).** Correcting it changes a field that is certified as equivalent to the legacy kernel.
- **Transit destination label (F02).** The current behaviour is the value `ADR-0065` ratified and its Gate E asserts.
- **Trikalam day pairing (F01).** Correct output needs a calendar or day-pairing convention. Gate B and Gate F share the defect, as common-mode references.
- **H2 pre-selection exposure (F04).** This needs a new normative eligibility rule.
- **The three TRANSIT_V1 overclaims (F07).** Each needs a DP-040 owner disposition.

## 3. Common gates

- Full `pytest`.
- The four governance and drift gates: `check_adr_numbering.py`, `check_retired_identifiers.py`, `check_identifier_families.py` and `check_artifact_drift.py`.
- The affected certifiers run on this host.
- CI only if the branch is pushed, which needs authorization.

## 4. Amendments after the freeze (v1.1.0)

Both amendments come from failures in existing certifiers. Neither changes an assertion that is kept.

1. **K-7 and M-K4 withdrawn.**
   - A guard inside `judge_marriage` made evidence-foundations Gate AD fail. Its control weakens `require_kp_chart` alone and expects that to admit an other-profile chart, and the new guard refused first.
   - The guard was also bypassable by design. The KP_SIGNIFICATOR_V1 certifier and tests judge synthetic charts with no provenance.
   - The guard was removed, and Gate AD was not changed. Enforcement is at the adapter, the only producer of computed KP charts, and at the interpretation boundary (`require_kp_chart`).
2. **F03 held for a decision.**
   - The kernel fix passed T-1 to T-7 and killed M-T1 to M-T4. It then broke existing pinned evidence: `engine/transits/crossing.py` is blob-frozen by `ADR-0148` SR10 (SOLAR_RETURN_V1 gate J) and by `ADR-0150` s3.1 (VARSHA_RECORD).
   - SOLAR_RETURN_V1 gate F, its pytest twin and SR6 assert the M-11 loss as a premise.
   - Re-pinning those blobs and changing that premise amends owner-ratified acceptance criteria, so it needs a decision first.
   - On this branch the six defect tests are marked strict `xfail` (`raises=AssertionError`). Each still runs and must fail, and its assertions are unchanged. The controls run as ordinary tests.
   - The fix is on local branch `forensic-remediation-f03-candidate`.
