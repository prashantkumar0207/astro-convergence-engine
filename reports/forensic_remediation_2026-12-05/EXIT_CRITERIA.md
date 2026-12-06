<!--
Document status header - keep current on every edit.
-->
| Field | Value |
|---|---|
| Status | PROPOSED - frozen before code for the owner-ratified bundle (PR #80 comments 7437908101 and 7437928539; recorded as `ADR-0152`). Criteria v1.x (KP and F03 only) are retained in s9 as history |
| Version | 2.1.0 |
| Owner | Project Owner (`ADR-0051` D4) |
| Last updated | 2026-12-05 |
| Review cadence | Until the CEO's delta checkpoint on the H1/H2 corrections (PR #81 comment 7452162163) |

# Forensic remediation 2026-12-05: frozen exit criteria for the ratified bundle (F11, D1 to D7)

Base: `main` `dea7ea53f265b44fe9cd89b564354526c7517a39`. P2 (`7607e3f3916cdf9251b49195ee9ab2d18146bffe`) is
untouched; O1 to O3 remain pending. Finding labels (F01 to F11) are the forensic register's input labels, not
repository identifiers. Every test named below is committed in the freeze commit before the code it tests, and
must fail on the code it replaces wherever it tests a defect. No expected failure counts as a pass: at
completion the full suite has zero skips and zero xfails.

## Common completion conditions

- C-1. Full `pytest`: zero failures, zero skips, zero xfails.
- C-2. Every affected certifier passes: KP chain, KP significator, sign convention, evidence foundations,
  current engine (Tier-0), transits, solar return, varsha record, trikalam, rise/set, panchanga, plus every other
  certifier unchanged. Artifacts differ from `dea7ea5` only in volatile fields, except the artifacts whose content
  this bundle changes by decision (TRANSIT_V1, TRIKALAM_V1, EVIDENCE_FOUNDATIONS_V1, SOLAR_RETURN_V1,
  VARSHA_RECORD_V1, KP_SIGNIFICATOR_V1 where its gate detail changes); each such change is enumerated in the
  remediation record.
- C-3. Governance and coverage gates: ADR numbering, retired identifiers, identifier families, artifact drift,
  reachability (C4), scope coverage.
- C-4. Named mutations listed per item, all killed, run by a committed-procedure runner whose output is recorded.
- C-5. Blob pins: only the enumerated changed files are re-pinned (s8), under `ADR-0152`, after regression; every
  other pinned blob is byte-identical to `dea7ea5`.
- C-6. Four-job CI on the pushed draft PR.

## 1. F11 KP full-profile boundary (retained, extended)

Entry paths audited: `kp_chart(BirthData)`, `kp_chart_from_snapshot`, `kp_interpretation.application`
(`KpSyntheticChart.chart()`), `kp_interpretation.conditions.evaluate`, and the public `judge_marriage`.

- K-1 to K-6, K-8: as v1.1.0 (`engine/tests/test_kp_full_profile_guard.py`).
- K-7 (replaces the v1.1.0 withdrawal). `judge_marriage` refuses a chart with no provenance or with any provenance
  other than the full KP profile. Hand-built rule-logic fixtures carry an explicit marker,
  `KP_SYNTHETIC_FIXTURE_PROVENANCE` (the KP profile with `ephemeris_mode="synthetic_fixture"`), which
  `judge_marriage` accepts and which the adapter never produces and `require_kp_chart` refuses. Tests:
  `test_judgment_refuses_missing_or_foreign_provenance`, `test_synthetic_fixture_marker_is_judged_but_never_public`.
- K-9. Evidence-foundations Gate AD's control "a KP chart under another profile is answered without
  require_kp_chart" is amended to name the later refusing check (`handed_to`), which proves layering instead of
  failing on it. Its other controls are unchanged.
- Mutations: M-K1 house system, M-K2 ephemeris mode, M-K3 condition guard name-only, M-K4 judgment guard removed,
  M-K5 judgment guard accepts `None`.

## 2. D1 Tier-0 fractional-second carry (lock amendment)

Rounding contract, frozen: the microsecond is Python `round((second mod 1) x 10^6)` on the binary float, as today.
When it is below 10^6 the conversion is exactly today's construction (bit-identical result). When it equals 10^6,
the original civil instant is resolved first, from the whole second and `fold` in the IANA zone, and one second of
elapsed time is then added in UTC; the returned local time is that instant in the zone. No input in [0, 60) is
refused for being near 60. No leap seconds: 60 stays invalid and is never produced.

Tests (`engine/tests/test_time_carry.py`):
- T0-1 reproduction: 22.9999999 converts and `calculate()` succeeds; UTC is the whole-second instant plus 1 s.
- T0-2 preservation: 200,000 seeded inputs that convert today give bit-identical `local_datetime` and
  `utc_datetime` (compared with an inline copy of the old formula), fields and `fold` included.
- T0-3 carries with hand-stated expected UTC: second to minute, minute to hour, 23:59:59.9999999 on 31 December
  to the next year, the New York spring-forward second before the gap (to 03:00 EDT), and both folds of the
  New York fall-back hour.
- T0-4 agreement: over an edge grid (seconds 0, 0.4999995, 0.9999994, 0.9999995, 59.9999994, 59.9999995,
  59.9999999; minute, day, year, DST gap and fold edges; an LMT-era date), every input validation accepts converts
  without error to an instant within [whole second, whole second + 1 s]; every DST-gap input is refused by
  validation.
- T0-5 no leap second: 60.0 is refused; no conversion yields second 60.
- Recertification: `certify_current_engine.py`, `test_tier0_certification.py` and
  `test_official_swetest_reference.py` pass with the Tier-0 artifact unchanged outside volatile fields.
- Mutations: M-T0-1 drop the carry, M-T0-2 carry in wall-clock time instead of elapsed time, M-T0-3 ignore `fold`
  when resolving, M-T0-4 truncate instead of round.

## 3. D2 KP proximity

- P-1 `nearest_boundary_arcsec` keeps its legacy value everywhere (legacy equivalence unchanged) and is labelled
  star, sub and sub-sub only.
- P-2 new `sign_boundary_arcsec` (distance to the nearer sign boundary) and `nearest_any_boundary_arcsec`
  (minimum of the two). At 29.999999 degrees: sign 0.0036 arcsec, nearest-any 0.0036, legacy 380.0036.
- P-3 independent exact (Fraction) recomputation of the sign distance over a seeded battery; lordships unchanged.
- P-4 consumer audit: no engine consumer reads either proximity field (recorded with the grep).
- Tests: `engine/tests/test_kp_chain_sign_boundary.py`. Mutations: M-P1 omit sign distance from the minimum,
  M-P2 measure only the lower sign edge.

## 4. D3 transit `entered_division`

Semantics, frozen: for `sign_ingress` and `nakshatra_ingress`, `entered_division` is the division the body is in
immediately after the event: for direction +1 the division beginning at the boundary, for direction -1 the
division ending at it (wrapping 1 to 12 or 27). For a tangent (direction 0) it is `None` (no entry). For every
other kind it is `None`. `declared_division` is unchanged (exact-boundary classification, `ADR-0065`).

- E-1 synthetic forward and retrograde crossings of all 12 sign and 27 nakshatra boundaries, including 0/360,
  checked against an independent after-event classification.
- E-2 tangent and plain-crossing semantics.
- E-3 the forensic Mercury case: JD UT 2460769.0196..., retrograde across 333;20: entered 25, declared 26.
- E-4 TRANSIT_V1 new gate `F_entered_division` (real ephemeris, forward and retrograde, wrap, negative control);
  docstrings of the model and events corrected.
- Tests: `engine/tests/test_transit_entered_division.py`. Mutations: M-E1 ignore direction, M-E2 no wrap,
  M-E3 tangent given a division.

## 5. D4 Trikalam local-day pairing

Contract, frozen (variant offsets and `PERIOD_FRACTION` unchanged):
- `trikalam_period` requires an explicit IANA `timezone` (keyword-only, no default); none is inferred.
- The local day is the civil date of the query instant in that zone; it starts at local 00:00 resolved with
  `fold=0`.
- Daylight: the first sunrise at or after the local day's start, which must fall before the next local day's start,
  paired with the first sunset after that sunrise.
- Weekday (PyJHora `vedic_weekday`): the civil weekday of the local date, rolled back one day if the query instant
  precedes that sunrise.
- The window is `sunrise + offset x daylight`, length `daylight / 8`. Status OK only if the daylight is strictly
  positive and the window lies within it; otherwise INDETERMINATE (polar or unavailable).

Tests (`engine/tests/test_trikalam_local_day.py`): Tokyo and San Francisco on 2025-03-21, H3 Sydney and
H7 Tokyo, both longitude signs, DST (New York and London in July), a pre-sunrise query, a local-midnight query,
polar day and night, a missing timezone (TypeError), an invalid timezone, and the negative control (rise and set
swapped by patching) refused rather than reported. Certifier: Gate B independent re-derivation with its own
local-day pairing; Gate F against live PyJHora with the true UTC offset (no tz=0), including H3, H7, both
signs and DST; holdout timezones named explicitly. Mutations: M-D4-1 UT-midnight pairing, M-D4-2 sunset searched
from the local midnight, M-D4-3 no weekday rollback, M-D4-4 no positivity check.

## 6. D5 H2 pre-selection exposure

Rule, frozen: an EVR served by any granted read whose purpose is selection, tuning, rectification or development,
before a freeze, is ineligible for that freeze. Exposure attaches to the EVR across revisions and corrections. A
refused (attempted) read, and an audit read, do not expose. The check and the freeze are one transaction. A
holdout that has a pre-freeze-exposed member (an older store) is reported by `leakage_findings` (finding L5) and is
disqualified for blind validation: protocol registration and protected-validation reads against it are refused.
Nothing is erased.

- Tests (`engine/tests/test_h2_pre_selection_exposure.py`): each excluded purpose refused; viewed-then-corrected
  refused; attempted-refused and audit reads eligible; untouched eligible; refusal is atomic (no set, holdout or
  protection rows); a legacy exposure is flagged L5 and disqualified with history intact.
- Certifier: evidence-foundations Gate I's clean path no longer reads for development before freezing (the
  read moves after the freeze, where it checks exclusion); Gates H and I gain the refusals and controls above.
- Mutations: M-H1 no eligibility check, M-H2 count refused reads, M-H3 per-revision exposure, M-H4 no
  disqualification.

## 7. D6 TRANSIT_V1 overclaims (DP-040 1-B, 2-A, 3-A)

- R-1 (1-B) `returns()` is `INHERITED_NEUTRALITY_PROVEN`, delegate `find_crossings`, with the committed neutrality
  test `engine/tests/test_transit_scope_dispositions.py::test_returns_is_neutral_over_find_crossings`,
  element-for-element equality including a tangent case.
- R-2 (2-A) TRANSIT_V1 gate `G_natal_conjunctions`: labels, (label, event) pairs, time order across targets and
  stable caller order for ties, with a negative control.
- R-3 (3-A) TRANSIT_V1 gate `H_natal_view`: full-profile guard (any differing provenance field refused, negative
  control), separation range [0, 180] and agreement with `engine.astronomy.aspects`, contact set equal to the
  9 x 10 cross product.
- R-4 the three backlog entries close; scope coverage reports 0 open transit overclaims.
- Mutations: M-R1 neutrality broken, M-R2 unstable tie order, M-R3 name-only view guard, M-R4 separation not folded.

## 8. D7 exact crossing roots and pins

- X-1 the frozen F03 tests (`engine/tests/test_transit_exact_roots.py`) pass with no xfail.
- X-2 the M-11 loss assertion is replaced, in `test_solar_return.py` and SOLAR_RETURN_V1 gate F, by positive
  completeness (the kernel reports the exact endpoint hit once) plus the unchanged solar-return refusal.
- X-3 enumerated re-pins (`certify_solar_return.py` SR10 and `certify_varsha_record.py` s3.1), only for files this
  bundle changes: `engine/transits/crossing.py`, `events.py`, `view.py`, `engine/models/transit_event.py`,
  `scripts/certify_transits.py`, `validate_transits_holdout.py` if changed, and `engine/evidence/ledger.py`.
- Mutations: M-T1 to M-T4 (s9).

## 10. v2.1.0: the CEO's HOLD residuals H1 and H2 (PR #81 comment 7452162163), frozen before code

The CEO audited `0ccefda` and held on two closure defects inside the existing D7 and D4 criteria. Under `ADR-0152`
(no new authority), only these two are corrected. Every other v2.0.0 criterion, result and pin is preserved. The
tests below are committed before the code. On `0ccefda` the defect cases fail (35) and the controls pass (27).

**H1 (D7, X-1). A touching station exactly on a grid sample is one direction-0 tangent.**
- *Rule:* at the window start, the window end or an internal sample, with either curvature sign, a station that
  touches the target yields exactly one direction-0 `tangent` event, never a crossing and never nothing. A
  zero-speed exact sample root that no bisected station covers belongs to the tangent rule. Where a bisected station
  already covers the instant, the existing event is kept (no duplicate, output unchanged).
- *Unchanged:* the nonstationary exact-root repair.
- *Tests:* `engine/tests/test_transit_stationary_sample_roots.py`:
  - start (the CEO's window `[T, T + 0.8]` and a long window), end and internal sample, curvature +/-;
  - the sign and nakshatra wrappers, with `entered_division` None;
  - stationary near-miss controls at both ends;
  - nonstationary exact-root controls at both ends;
  - a start tangent followed by a genuine crossing (both reported).
- *Mutation:* M-T5, zero-speed exact roots dropped (the `0ccefda` behaviour).

**H2 (D4). The query instant's civil date is never taken after moving the instant across a local midnight.**
- *Rule:* the local day is decided from the JD's exact binary value. A representable JD strictly before a local
  midnight is dated the earlier day. A JD at or after it is dated the new day. No rounding moves an instant across
  the boundary, and no tolerance is used.
- *Unchanged:* the weekday, offset and daylight policy.
- *Tests:* `engine/tests/test_trikalam_midnight_boundary.py`. Expected values come from exact integer/Fraction
  boundary arithmetic, independent of `trikalam.py`. The cases are:
  - the CEO's case (`nextafter(2461041.5, -inf)` in UTC);
  - midnights exactly representable as a JD: UTC, Asia/Tokyo, and Atlantic/Azores in summer (a DST-derived offset
    of 0);
  - midnights that are not representable: America/New_York EDT, Asia/Kolkata, Europe/London BST;
  - the exact midnight itself;
  - the last JD before and the first JD at or after each boundary;
  - a nine-step representable walk across each boundary;
  - full `trikalam_period` agreement with the same local day one hour away, for all three elements.
- *Mutation:* M-D4-7, millisecond rounding before dating (the `0ccefda` behaviour).

**Completion:**
- Every v2.0.0 common condition (C-1 to C-6) is re-run on the corrected head.
- `engine/transits/crossing.py` is re-pinned in SOLAR_RETURN_V1 gate J and VARSHA_RECORD_V1 R8. The historic
  `87da426`/`9ab7a52` blob is kept, and the superseded `0ccefda` blob is recorded.
- `engine/astrology/trikalam.py` is not pinned.

## 9. History: criteria v1.0.0 and v1.1.0

v1.0.0 froze K-1 to K-9 and T-1 to T-8 at commit `f0b2520`. v1.1.0 (commit `466c520`) withdrew the judgment guard
(now K-7 above) and held F03 for a decision (now D7). The v1.x count statement "11 MIXED, 2 UNDETERMINED,
1 DENIED" was wrong: the 13 dates are 10 MIXED, 2 UNDETERMINED and 1 DENIED. "Six F03 tests" are six test
functions with 13 parametrized cases, which is the 13 xfails.
