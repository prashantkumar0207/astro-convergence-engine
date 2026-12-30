<!--
Document status header - keep current on every edit.
-->
| Field | Value |
|---|---|
| Status | CURRENT - regenerate on every certified change. Reconciled against live repository evidence 2026-09-05 per `ADR-0093`. Section 6's machine-readable capability block is now mechanically enforced against live sources by `scripts/check_capability_state.py` (`ADR-0094`); **the prose in sections 1-5 is not machine-checked and remains a manual discipline.** |
| Version | 3.12.0 |
| Owner | TBD (see docs/OPEN_QUESTIONS.md Q1) |
| Last updated | 2026-12-30 (`ADR-0175`: `PANCHANGA_TRANSITION_V1` joins `certified_support_not_declared`; counts unchanged.) |
| Review cadence | TBD (see docs/OPEN_QUESTIONS.md Q1) |

# Consolidated engine status

Date: 2026-09-05
Authoritative commit: 27ba54f8ed42950c779c168ee1a1728200e10b18 (branch `dp032-d16-d27-d4-methodology-readiness`; the 2026-08-09 statement below was compiled against origin/main `61733f342c0cc9eabb71139d3fb90a365ede2118` and is superseded by this reconciliation, `ADR-0093`)
Purpose: the single current-state document for this project. Supersedes nothing; the per-phase ADR plans in `claude/` remain the decision record, and the repository's own certification artifacts remain the evidence. Every figure below was reproduced by execution on a fresh clone of origin/main, not copied from documentation.

## 1. How to verify everything in one sitting

Clone the repository, install the pinned dependencies (`pyswisseph==2.10.3.2`, `pytest==9.1.1`, `tzdata==2025.2`; PyJHora plus its dependencies only if you intend to run the oracle certifiers), then run the default gate, the independent holdout validators, the legacy gate, and the certification runners. The README lists every command. Current reproduced results (2026-09-05): **967 tests pass**; **22 registered validator sources** and **22 registered certifier sources** (`scripts/certification_support.py`'s `VALIDATOR_SOURCES` / `CERTIFIER_SOURCES`); the legacy gate passes 5 of 5. The oracle-tier and `swetest`-dependent runners cannot execute on a Windows host - a documented, permanent platform limitation, not a regression - so full-battery regeneration is confirmed in CI rather than locally. The stored certification JSON files are never accepted as proof; each runner rebuilds its artifact from scratch on every invocation.

## 2. Certified layers

The astronomical kernel is locked and Tier-0 certified. It runs strict Swiss Ephemeris with return-flag inspection so a silent Moshier fallback raises instead of returning mislabelled data, computes a fully sidereal frame including ascendant and cusps, resolves civil time through IANA zones with DST, fold, and historical-offset handling, and stamps every snapshot with provenance recording profile, ayanamsa, frame, house system, node policy, ephemeris mode, and time basis. Certification evidence is the frozen eleven-case holdout matrix run against the bundled swetest 2.10.03 binary under both ratified profiles, 528 comparisons, maximum error 0.000180 arcsecond.

Two calculation profiles are ratified by recorded human sign-off and are the only path to an ayanamsa: `parashari_lahiri` (Lahiri) and `kp_krishnamurti` (Krishnamurti). They are mechanically proven to drive the computation, differing by the expected 5.811 arcminutes. Cross-system reuse of a snapshot computed under the other profile is forbidden, and the KP, dasha, and Parashari layers each enforce that in code by rejecting foreign-profile snapshots.

Divisional charts: D1 Rashi with the documented whole-sign house rule, plus certified D9 Navamsa and D10 Dashamsa served by their own hard-wired production modules, never through the generic registry. **Nine further vargas are certified AND production-registered** through the Generic Varga registry under the `parashara` school key: D2 Hora (`ADR-0011`), D3 Drekkana (`ADR-0009`), D7 Saptamsa (`ADR-0011`), D12 Dwadasamsa (`ADR-0010`), D20 Vimsamsa (`ADR-0095`), D24 Siddhamsa (`ADR-0083`), D30 Trimsamsa (`ADR-0011`), D40 Khavedamsa (`ADR-0087`), and D45 Akshavedamsa (`ADR-0077`). Each carries its own ADR, dual-transcribed frozen rule table, dense sweep, ULP boundary battery, external oracle agreement or a disclosed corroboration gap, independent validator, and certification artifact. The sanctioned registry contents live in the single constant `engine.astrology.CERTIFIED_PRODUCTION_VARGAS`; every unregistered division still raises `UnsupportedVargaError` by design.

**Certified but NOT production-registered: D16 Shodasamsa (`ADR-0089`) and D4 Chaturthamsa (`ADR-0090`).** Both hold PASS certification artifacts (`certification/VARGA_D16_V1_certification.json`, `certification/VARGA_D4_V1_certification.json`), produced against standalone rules instantiated inside their own certifier scripts. Neither has a production module and neither appears in `CERTIFIED_PRODUCTION_VARGAS`, so `divisional_chart(snapshot, 16)` and `divisional_chart(snapshot, 4)` raise `UnsupportedVargaError`, correctly. **Both ARE wired into CI's oracle-tier job (`ADR-0096`)** and both hold genuine external-oracle agreement - PyJHora 4.8.7, 5,400 comparisons, 0 mismatches each. Corrected 2026-09-18: this paragraph previously said neither was wired into CI, which `ADR-0096` superseded. **CI execution is not registration**, and running a certifier in CI grants no production status. **Production implementation for both is a separate, not-yet-given authorization.** D20 followed exactly this path and has since been production-registered under `ADR-0095`. Certification is not registration, and this repository does not treat it as such.

The KP layer (`engine/kp/`) provides exact-rational lordship chains (sign lord, star lord, sub lord, sub-sub lord) and KP fact charts under the KP profile, proven equivalent to the certified legacy kernel with zero categorical mismatches across a 51,429-point sweep, 19,679 boundary points, an eleven-case chart holdout, and the 200-field transcribed fixture set.

The dasha layer (`engine/dasha/`) provides Vimshottari timelines to three levels with exact rational period arithmetic, school-explicit seeding, and the year-length convention as an explicit profile field rather than a hidden default. Certified against the external oracle by injecting the oracle's own Moon into this engine's timeline, isolating timeline mathematics from oracle astronomy: 1,782 comparisons, zero lord mismatches.

The transit layer (`engine/transits/`) finds longitude-crossing events by station-aware bisection on the certified position pipeline, so event instants inherit the Tier-0 certification. It covers sign and nakshatra ingresses, returns, and natal conjunctions, handles retrograde multiplicity with direction flags, and provides a profile-guarded natal-relative view. Under `ADR-0152` (in force on `main` since the PR #81 merge, `b375376`): an exact hit on a window end or grid sample is reported once (D7); ingress events carry an additive `entered_division` (D3); `returns()` is inherited with proven neutrality over `find_crossings`, and `natal_conjunctions()` and `transit_view()` are gated in `TRANSIT_V1` (D6). Under `ADR-0153` (CEO PASS and owner-ratified, s9; in force on `main` since the PR #82 merge, `ac0b989`): a non-finite target or window end is refused before any search and no non-finite event is emitted (AS-02); a station is reported as a tangent only when neither monotone piece beside it crosses the target (AS-04); and Gate A checks every residual before aggregation (AS-03).

The Parashari school layer (`engine/parashari/`) provides full graha drishti facts (`PARASHARI_DRISHTI_V1`, `ADR-0012`), the first module of the school-separated aspect architecture, and **Panch Mahapurusha yoga facts (`PARASHARI_YOGA_V1`, `ADR-0081`, `engine/parashari/mahapurusha_yoga.py`)** - the five named yogas only (Ruchaka, Bhadra, Hamsa, Malavya, Sasa), with their own certification artifact. `ADR-0086` records a certification-integrity qualification on that artifact's composition layer; any citation of `PARASHARI_YOGA_V1`'s certification must be read subject to it.

**KP significators are certified (`KP_SIGNIFICATOR_V1`, `ADR-0078`, with the certification-integrity repair recorded in `ADR-0079`).** This supersedes the earlier repository-wide non-claim on significators; four-step, ruling planets and horary remain unclaimed and unimplemented.

FOUNDATION capabilities are certified: rise and set with declared conventions (`RISE_SET_V1`, `ADR-0054`); panchanga classification - tithi, vara, nakshatra as a panchanga element, yoga, karana (`PANCHANGA_V1`, `ADR-0055`); and Rahu Kalam, Yamaganda and Gulika under the named seed variant `PYJHORA_TRIKALAM_V1` (`TRIKALAM_V1`, `ADR-0060`; under `ADR-0152` D4 the daylight is paired by the local day in an explicit IANA timezone). FOUNDATION was formally exited 2026-08-22 (`ADR-0068`).

**House lordship and whole-sign placement are certified support, not a production analytical input (`PARASHARI_HOUSE_LORD_V1`, `ADR-0133` D5, PROPOSED, `engine/parashari/house_lord.py`).** For a D1 chart under `parashari_lahiri` it gives each house's sign, its classical lord and the lord's sign and house, and each graha's sign and house, checked against an independent validator and PyJHora's house-owner table. Only INTERPRETATION's synthetic condition evaluation reads it, and it makes no interpretive claim.

**The sidereal solar return is certified support, not a production analytical input (`SOLAR_RETURN_V1`, `ADR-0148`, ratified in s13, `engine/transits/solar_return.py`).** For a verified `parashari_lahiri` natal parent it gives the return after 1 to 120 completed years, 1900 to 2100, with the interval the stated birth-time half-width allows, checked against an independent finder, the Indian Astronomical Ephemeris 2027 and Meeus (VSOP87). It is not the legacy `returns()` (whose scope overclaim `ADR-0152` D6 disposes of as inherited with proven neutrality), and it is no part of a Varshaphal chart.

**The VARSHAPHAL annual base record is certified support, not a production analytical input (`VARSHA_RECORD_V1`, `ADR-0150`, ratified in s13, `engine/varshaphal/`).** For a root natal chart held in H0 it binds the chart's exact reference, then gives for 1 to 119 completed years both solar returns, the signs of the seven planets and of the Varsha Lagna at the birthplace, day or night (DN1, an ACE convention) and the Muntha, each proved stable or unstable across the birth-time interval, or unknown. It interprets nothing, admits no annual evidence and is not Varshaphal reading.

**The Tajika dignities and the pancavargi strength are certified support, not a production analytical input (`TAJIKA_DIGNITY_V1`, `ADR-0151` s10 to s14, `engine/varshaphal/tajika_dignity.py`; CEO PASS and owner-ratified, s14; in force on `main` since the PR #80 merge, `a6e437b`).** For each of the seven planets it gives the domicile, hadda, decan and ninth-part rulers and their F4 relations, the exaltation strength and the vimshopaka exactly, from W1's tables as two independent transcriptions reconciled them, and the T1 triplicity ruler; on a verified `VARSHA_RECORD_V1` base it states whether each is proved stable across the birth-time interval, or unknown, with strength enclosures. F4's source selection is low-confidence (D9), carried on every friendship-dependent output as fixed provenance, not a computed confidence. It applies no grading, chooses no year lord and interprets nothing.

**The Tajika aspects are certified support, not a production analytical input (`TAJIKA_ASPECT_V1`, `ADR-0155` s5 and s6, `engine/varshaphal/tajika_aspect.py`; CEO PASS and owner-ratified, s8; in force on `main` with the merge of PR #84).** For two planets it gives the aspect place counted inclusively with Samarasimha's value and kind, and the numeric aspect value exactly by D7 (N3 with Samarasimha's sextile ratios) from the remainder of their longitude difference, with the place reported beside it; O1 by the aspecting planet's orb; and itthasala (perfected, ongoing, passing, future, cross-sign), isarapha or no result for a pair, by the swifter planet's orb (O2), with the twenty-point strengths. On a verified `VARSHA_RECORD_V1` base it states whether each of 147 outputs is proved stable across the birth-time interval, or unknown, with value enclosures. It chooses no year lord and no greater aspect (the chain is P4) and interprets nothing.

**The Tajika year lord (varshesh) is certified support, not a production analytical input (`VARSHESH_V1`, `ADR-0156` s5 to s11, `engine/varshaphal/varshesh.py`; CEO PASS and owner-ratified, s12; in force on `main` with the merge of PR #85).** On a verified `VARSHA_RECORD_V1` base it names the five year-lord candidates of W2 ST 1.62 (the natal-lagna, Varsha-Lagna, Muntha, triplicity and day-or-night lords) and chooses among them by the chain D8 = L1: every candidate at most 5 gives the Muntha lord (W, first); otherwise the strongest candidate aspecting the Varsha Lagna by place, a strength tie broken by the greater N3 aspect value and then by the Muntha lord; with no aspecting candidate, the strongest, a tie going to the Muntha lord only if it is among the tied strongest and otherwise to no unique result (P4-T). Strengths are `TAJIKA_DIGNITY_V1`'s (F4, low source-selection confidence) and aspects `TAJIKA_ASPECT_V1`'s. Each of its six outputs is proved stable across the birth-time interval or unknown with a sound possible set, every step tried is recorded, and the component names the P2 and P3 components it reads. It interprets nothing and predicts nothing.

**The Gauri mudda periods of the year are certified support, not a production analytical input (`MUDDA_DASHA_V1`, `ADR-0158` s5 to s7, `engine/varshaphal/mudda_dasha.py`; CEO PASS and owner-ratified, s8; in force on `main` from `ed05464`, `ADR-0159` s3).** On a verified `VARSHA_RECORD_V1` base it gives W1 7.9's ten periods and ninety subperiods: the year's first lord by Misra's rule from the natal Moon's nakshatra and the completed years; the first lord's remaining and elapsed fragments split by the time fraction of the natal Moon's course through its nakshatra (D13 TF, from the certified crossing kernel and VIMSHOTTARI_V1's classifier; never the arc fraction); subperiods by the Gauri multipliers over 60 (D14 G), each fragment on its own length (C1) and a zero-length span kept in place (C2), both ACE conventions; and a day as one degree of the true Sun's motion from SR(n) (D12 Y1), so the year closes at SR(n + 1). Weights are exact rationals; only instants are numerical, each with a sound enclosure across the birth-time interval in one or two seed cells. It interprets nothing and predicts nothing.

**The sahams are certified support, not a production analytical input (`SAHAM_V1`, `ADR-0159` s9 to s12, `engine/varshaphal/saham.py`; CEO final PASS and owner-ratified, s13; in force on `main` from `d0ae1f5`, `ADR-0160` s3).** On a verified `VARSHA_RECORD_V1` base it gives the 45 sahams of Samjnatantra 3.1 to 3.24 that need no house position (D11; 25, 26, 27, 34 and 50 are refused, never approximated), each S = A - B + C (mod 360) from the table reconciled from two independent transcriptions, saham 44 as W1 reads it (R-a, low-to-medium source confidence). One sign is added when the addend is off the closed arc from the subtrahend forward to the minuend (D10 = H1, medium confidence); by the owner's R-b, an addend that is by formula an end adds no sign, a numerical endpoint adds none and is flagged `ENDPOINT`, and a degenerate arc keeps both values (`DEGENERATE_ARC`), ACE-defined where unwitnessed. Values are exact rationals at the base's stored positions; across the birth-time interval each saham is `STABLE`, `BRANCHED` (every possible branch, each with a sound enclosure, none chosen) or `UNKNOWN` with its reason. It interprets nothing and predicts nothing.

**GAP-1 tithi, karana and yoga transitions are certified support, not a production analytical input (`PANCHANGA_TRANSITION_V1`, `ADR-0164` as ratified under `ADR-0165`, `engine/astrology/panchanga_transitions.py`; certification ratified by the owner, `ADR-0175`).** For a window of at most 40 days inside the supported coverage, under `parashari_lahiri` or `kp_krishnamurti`, it gives every tithi, karana and yoga transition as a bracket with an uncertainty band; it is complete outside the reported bands, conditional on PR-1b and PR-2 (`ADR-0164` s11.9). Certified from the official CI replay at F2 (`b8aeea8`, run `52677067534`: gates A to K and C PASS, the single holdout draw replayed and matching its record, 447.5 s of a 2,400 s budget, 4 of 4 CI jobs green). The artifact is written from that run by `scripts/register_panchanga_transition_certification.py`, because the frozen certifier writes only its run record and report. No production path calls it yet.

Sign conventions are explicit and enforced (`engine/astrology/sign.py` and `sign_conventions.py`). See the open-items section for what this did and deliberately did not change.

The legacy kernel (`legacy/`) remains untouched and continues to describe only itself. Its historical Tier-0 certification artifacts were verified byte-identical across every phase of development.

## 3. Explicit non-claims

*Corrected 2026-09-05 (`ADR-0093`). Two claims previously in this section had become false and are removed below rather than left standing: KP significators and yogas are now certified capabilities. The remainder of each sentence was true and is preserved.*

Nothing in the repository claims KP four-step, ruling planets, or horary. **KP significators are no longer a non-claim** - `KP_SIGNIFICATOR_V1` is certified (`ADR-0078`/`ADR-0079`); the frozen-and-independently-audited methodology that decision D-008 required was produced before implementation. No dasha system other than Vimshottari exists, and no depth beyond pratyantardasha. No fractional sputa drishti, no Jaimini rashi drishti, no Western aspects. **Yogas are no longer a blanket non-claim** - the five Panch Mahapurusha yogas are certified (`PARASHARI_YOGA_V1`, `ADR-0081`); no other yoga is claimed, computed, or implemented. **Strengths and interpretation of any kind remain non-claims**, and `engine/astrology/planet_strength.py` raises `NotImplementedError` by design rather than returning a placeholder that could masquerade as a computed value. No Bhrigu Nandi Nadi, no numerology, no evidence or convergence layer, no API surface beyond a demo endpoint, and no production application. Divisions outside the twelve served in production - D1, D9, D10 and the nine registered vargas - raise rather than compute; that includes D16 and D4, which are certified but deliberately not registered. Corrected 2026-09-18: previously stated as eleven served and eight registered, which contradicted section 2 of this same document and the machine-checked block in section 6 after D20's registration (`ADR-0095`).

## 4. Open items carried forward

Checkout bytes (`ADR-0153` A and s7): the ten raw-byte-pinned runtime publications (six rule-registry snapshots, two attestation files, the claim publication and the factor vocabulary) are `-text`, so they load under any `core.autocrlf` setting. Other raw-byte pins held by certifiers and records (D4's `varga_rules.py`, the support-path knowledge tables, the P2 module and records, the oracle lock and environment, the owner-rules text) are still rewritten by a `core.autocrlf=true` checkout; this is a documented limitation, not repaired, and certification runs on `core.autocrlf=false` checkouts.

Placidus house behavior above the polar circles remains NOT VERIFIED; it is exercised only to 64.1 degrees north, and a specification decision on expected behavior is required before a test can assert anything.

UTC is treated as UT1, bounded by 0.9 second and recorded in provenance. Delta-T-aware handling would remove the caveat.

The sign-index convention split is RESOLVED as of SIGN_CONVENTION_V1 (ADR-0012), which closed the documented convergence-layer prerequisite. Both conventions remain exactly as certified, varga outputs 0-based and rashi-level outputs 1-based, because renumbering would reopen locked behavior. What changed is that the split is now explicit and machine-enforced: an inert `Sign` value type carries the convention, every sign-carrying model exposes the opposite view additively, and `SIGN_FIELD_CONVENTIONS` is a declared registry whose completeness is a test gate. Adding a sign-typed field without declaring its convention fails the default gate, so the debt cannot grow again. Each declaration is proven by a discriminating witness rather than sampled.

Sidereal speeds are Swiss `FLG_SIDEREAL` outputs, adequate for retrograde flags but due review before high-precision speed work. Rahu and Ketu tradition variants for dignity, and the node-aspect variant for drishti, are recorded but not selected by any profile. The `scripts/` legacy certification pipeline still targets the historical packaging and is superseded by the current gates.

## 5. Working method that produced this state

Each phase followed the same discipline and it is worth preserving. An ADR-style plan is written and approved before any code exists, naming the classical source, the decisions requiring owner sign-off, and the certification gates. Implementation is additive; certified files are not modified. Every rule table is written as frozen literals and verified cell by cell against a second independent transcription plus a re-derivation from the classical statement. Every phase adds an independent validator whose reference implementation is built by a different construction from the production code and imports nothing from it. External oracles are used for what they can authoritatively provide and never as astronomical ground truth; where an oracle's own astronomy differs, the divergence is measured, recorded, and worked around rather than absorbed into a widened tolerance. Certified behavior is proven unchanged across every phase by SHA-256 sweeps over dense and ULP-adversarial output sets. Tests that encoded superseded expectations are replaced with the reason documented inline, never quietly deleted. Nothing is called certified without a regenerable artifact.
## 6. Machine-readable capability block

`scripts/check_capability_state.py` parses **only** the delimited block below, and compares it against
live authoritative sources: `engine.astrology.CERTIFIED_PRODUCTION_VARGAS` for registry membership,
the runner-regenerated `certification/*.json` result fields for certification evidence, and
`scripts/certification_support.py`'s `CERTIFIER_SOURCES`/`VALIDATOR_SOURCES` for the source registries.
It never parses the prose above, and it never reads a document's own committed history as evidence.

`certification/ENGINE_CAPABILITY_INVENTORY.json` is **excluded** from those live sources, together with
the other dated evidence files, because `ADR-0092` classifies it as frozen dated historical evidence and
not a current source of truth. That exclusion is asserted by a committed test, not merely intended.

Edit this block whenever certified capability changes; the prose above must be kept consistent with it
by hand, which the gate cannot check.

`declared_production_analytical_inputs` is C2 (`ADR-0099` s2 and s7): the union of the three declaring
lists. The gate requires it to equal live state, and requires every member to hold a PASS artifact that
gates its capability and cites an ACCEPTED decision entry.

<!-- CAPABILITY-BLOCK:BEGIN - machine-readable, parsed by scripts/check_capability_state.py. Do not edit the delimiters. -->
```json
{
  "declared_production_analytical_inputs": [
    "D1", "D2", "D3", "D7", "D9", "D10", "D12", "D20", "D24", "D30", "D40", "D45",
    "current_engine",
    "KP_CHAIN_V1",
    "KP_SIGNIFICATOR_V1",
    "PANCHANGA_V1",
    "PARASHARI_DRISHTI_V1",
    "PARASHARI_YOGA_V1",
    "RISE_SET_V1",
    "SIGN_CONVENTION_V1",
    "TRANSIT_V1",
    "TRIKALAM_V1",
    "VIMSHOTTARI_V1"
  ],
  "production_registered_vargas": [2, 3, 7, 12, 20, 24, 30, 40, 45],
  "dedicated_production_vargas": [1, 9, 10],
  "certified_not_registered_vargas": [4, 16],
  "not_certified_vargas": [27, 60],
  "certified_capabilities": [
    "current_engine",
    "KP_CHAIN_V1",
    "KP_SIGNIFICATOR_V1",
    "PANCHANGA_V1",
    "PARASHARI_DRISHTI_V1",
    "PARASHARI_YOGA_V1",
    "RISE_SET_V1",
    "SIGN_CONVENTION_V1",
    "TRANSIT_V1",
    "TRIKALAM_V1",
    "VIMSHOTTARI_V1"
  ],
  "certified_support_not_declared": ["MUDDA_DASHA_V1", "PANCHANGA_TRANSITION_V1", "PARASHARI_HOUSE_LORD_V1", "SAHAM_V1", "SOLAR_RETURN_V1", "SUPPORT_PATHS_V1", "TAJIKA_ASPECT_V1", "TAJIKA_DIGNITY_V1", "VARSHA_RECORD_V1", "VARSHESH_V1"],
  "certified_evidence_structure_not_calculation": ["EVIDENCE_FOUNDATIONS_V1"],
  "non_claims": [
    "planet_strength",
    "interpretation",
    "kp_four_step",
    "kp_ruling_planets",
    "horary",
    "sputa_drishti",
    "jaimini_rashi_drishti",
    "western_aspects",
    "bhrigu_nandi_nadi",
    "numerology"
  ],
  "counts": {
    "certifier_sources": 33,
    "validator_sources": 30
  }
}
```
<!-- CAPABILITY-BLOCK:END -->

## Change history

| Version | Date | Change |
|---|---|---|
| 3.11.0 | 2026-12-15 | Section 6: `SAHAM_V1` joins `certified_support_not_declared` (`ADR-0159` s9): the 45 sahams with D10 H1, D11, R-a and R-b, not a production analytical input. Counts 31/29 -> 32/30. Section 2 gains one paragraph. **Effective only on the CEO's checkpoint, the owner's ratification and the merge.** |
| 3.11.1 | 2026-12-16 | `SAHAM_V1`: CEO final PASS and owner ratification recorded (`ADR-0159` s13); in force on `main` with the merge of PR #87. No list or count changes. |
| 3.11.2 | 2026-12-16 | `SAHAM_V1` in force on `main` from the merge of PR #87, `d0ae1f5`, post-merge CI `49718404947` 4/4 (`ADR-0160` s3). No list or count changes. |
| 3.12.0 | 2026-12-30 | Section 6: `PANCHANGA_TRANSITION_V1` joins `certified_support_not_declared` (`ADR-0175`; `ADR-0164` s7): GAP-1's tithi, karana and yoga transitions, certified from the official CI replay at F2 (run `52677067534`), not a production analytical input. Counts unchanged (33/30): the registration generator is not a certifier source. Section 2 gains one paragraph. **Effective only on the CEO's review of the new report baseline, the owner's ratification and the merge.** |
| 3.11.3 | 2026-12-22 | `ADR-0166` s2: `counts.certifier_sources` 32 -> 33. GAP-1's certifier joins the anti-fitting scan before certification. `PANCHANGA_TRANSITION_V1` is **not** added to any capability list: it is uncertified until Gate C (`ADR-0164` s7). |
| 3.10.0 | 2026-12-13 | Section 6: `MUDDA_DASHA_V1` joins `certified_support_not_declared` (`ADR-0158` s5): the Gauri mudda periods with D12 Y1, D13 TF, D14 G and D15 2 and the conventions C1 and C2, not a production analytical input. Counts 30/28 -> 31/29. Section 2 gains one paragraph. **Effective only on the CEO's checkpoint, the owner's ratification and the merge.** |
| 3.10.1 | 2026-12-14 | `MUDDA_DASHA_V1`: CEO PASS and owner ratification recorded (`ADR-0158` s8); in force on `main` with the merge of PR #86. No list or count changes. |
| 3.10.2 | 2026-12-14 | `MUDDA_DASHA_V1` in force on `main` from the merge of PR #86, `ed05464`, post-merge CI `49343426964` 4/4 (`ADR-0159` s3). No list or count changes. |
| 3.9.0 | 2026-12-11 | Section 6: `VARSHESH_V1` joins `certified_support_not_declared` (`ADR-0156` s5): the Tajika year-lord candidates and the chain D8 = L1 with W and P4-T, not a production analytical input. Counts 29/27 -> 30/28. Section 2 gains one paragraph. **Effective only on the CEO's checkpoint, the owner's ratification and the merge.** |
| 3.9.1 | 2026-12-13 | `VARSHESH_V1`: CEO PASS and owner ratification recorded (`ADR-0156` s12); in force on `main` with the merge of PR #85. No list or count changes. |
| 3.8.1 | 2026-12-11 | `TAJIKA_ASPECT_V1`: CEO PASS and owner ratification recorded (`ADR-0155` s8); in force on `main` with the merge of PR #84. No list or count changes. |
| 3.8.0 | 2026-12-10 | Section 6: `TAJIKA_ASPECT_V1` joins `certified_support_not_declared` (`ADR-0155` s5.8, s6): the Tajika aspect places, the N3 value, O1 and the itthasala and isarapha configurations, not a production analytical input. Counts 28/26 -> 29/27. Section 2's P3 paragraph rewritten. **Effective only on the CEO's checkpoint, the owner's ratification and the merge.** |
| 3.7.5 | 2026-12-10 | `ADR-0154` closed (PR #83 merge `fbdf6c4`, post-merge CI `48303776963`). P3 `TAJIKA_ASPECT_V1` authorized under `ADR-0155`; not certified, no list or count changes. |
| 3.7.4 | 2026-12-09 | `ADR-0153` s10: the PR #82 merge (`ac0b989`, post-merge CI `48279033730`) reconciled; `ADR-0153` now reads in force on `main`. No list or count changes. |
| 3.7.3 | 2026-12-09 | `ADR-0153` s9: the CEO's PASS (PR #82 comment `7546516665`) and the owner's ratification and merge authorization. No list or count changes. Effective on the PR #82 merge. |
| 3.7.2 | 2026-12-08 | The PR #80 merge reconciled: `TAJIKA_DIGNITY_V1` in force on `main` since `a6e437b`. `ADR-0153` (AS-01 to AS-06, with the s7 amendment) recorded in section 2's transit paragraph and section 4's checkout note; effective on its merge, which is not authorized. No list or count changes. |
| 3.7.1 | 2026-12-08 | `ADR-0151` s14: the CEO's PASS (PR #80 comment `7509822315`) and the owner's ratification and merge authorization (comment `7509928567`). Section 2's paragraph names s14 and the D9 provenance. No list or count changes. Effective on the PR #80 merge. |
| 3.7.0 | 2026-12-06 | Section 6: `TAJIKA_DIGNITY_V1` joins `certified_support_not_declared` (`ADR-0151` s10.8, s11): the Tajika dignities, the pancavargi strength and the T1 triplicity, not a production analytical input. Counts 27/25 -> 28/26. Section 2 gains one paragraph. **Effective only on the CEO's checkpoint, the owner's ratification and the merge.** |
| 3.6.4 | 2026-12-06 | P2 branch integrated with `main` at `b375376` (owner authorization, 2026-12-06; `ADR-0151` s9). Header reconciled. Section 2 prose: `ADR-0152`'s "effective on the remediation merge" now reads in force on `main` (PR #81 merged). Both lineages issued a 3.6.2 row; both are kept as written. No list or count changes. Effective on `main` when this branch merges, which is not authorized. |
| 3.6.3 | 2026-12-06 | `ADR-0152` s5: the CEO's PASS (PR #81 comment `7453245739`) and the owner's ratification and merge authorization (comment `7453440312`). No list or count changes. Effective on the PR #81 merge. |
| 3.6.2 | 2026-12-05 | Sections 1 and 2 prose: `ADR-0152` (F11, D1 to D7) recorded for transits, trikalam and the `returns()` disposition. No list or count changes. Effective on the remediation merge, which is not authorized. |
| 3.6.2 | 2026-12-05 | PR #79 merged at `dea7ea5` (`ADR-0150` s14): `VARSHA_RECORD_V1`, ratified in `ADR-0150` s13, is in force on `main`. No list, count or prose changes. |
| 3.6.1 | 2026-12-05 | Section 2: `VARSHA_RECORD_V1` ratified (`ADR-0150` s13). No list or count changes. Effective on the PR #79 merge, which is not authorized. |
| 3.6.0 | 2026-12-04 | Section 6: `VARSHA_RECORD_V1` joins `certified_support_not_declared` (`ADR-0150` s8): the VARSHAPHAL annual base record, not a production analytical input. Counts 26/24 -> 27/25. Section 2 gains one paragraph. **Effective only on the CEO's PASS, the owner's ratification and the merge.** |
| 3.5.1 | 2026-12-04 | Section 2: `SOLAR_RETURN_V1` ratified (`ADR-0148` s13). No list or count changes. |
| 3.5.0 | 2026-12-03 | Section 6: `SOLAR_RETURN_V1` joins `certified_support_not_declared` (`ADR-0148` s8): the sidereal solar return, not a production analytical input. Counts 25/23 -> 26/24. Section 2 gains one paragraph. **Effective only on the CEO's PASS, the owner's ratification and the merge.** |
| 3.4.0 | 2026-11-26 | Section 6: `PARASHARI_HOUSE_LORD_V1` joins `certified_support_not_declared`. It certifies house lordship and whole-sign placement for INTERPRETATION's synthetic condition evaluation (`ADR-0133` D5) and is not a production analytical input. Counts 24/22 -> 25/23 for its certifier and validator. Section 2 gains one paragraph saying so. **Proposed with WP-I1 (`ADR-0133`, PROPOSED); it takes effect only on that PR's approval and merge.** |
| 3.3.0 | 2026-11-09 | Section 6 gains `certified_evidence_structure_not_calculation`: `EVIDENCE_FOUNDATIONS_V1` is structural certification of the EVIDENCE foundations (H0 and H1). It is not astrological-calculation certification, not a production analytical input, and in no declaring or support list (`ADR-0115` s4). Certifier count 23 -> 24. **Proposed with WP-E2; it takes effect only on that PR's approval and merge.** |
| 3.2.1 | 2026-11-05 | `certified_support_not_declared` ratified by the owner (`ADR-0109` s3A item 2). No list or count changes. |
| 3.2.0 | 2026-11-05 | Section 6 gains `certified_support_not_declared`: `SUPPORT_PATHS_V1` is certified support that `ADR-0099` s3 places in use, and is not a production analytical input. The declaring lists do not change. Certifier count 22 -> 23. **PROPOSED with the Stage C record, not ratified.** |
| 3.1.0 | 2026-11-04 | Section 6 gains `declared_production_analytical_inputs` (C2, `ADR-0099` s7, recorded by `ADR-0108`). No certified capability changes. |
| 2.4.0 | 2026-09-07 | **D20 Vimsamsa production implementation (`ADR-0095`).** `engine/astrology/varga_d20.py` created and registered; `CERTIFIED_PRODUCTION_VARGAS` grows 8 -> 9 divisions. The certifier was revised to certify the REGISTERED rule (gate D isolation -> non-invasiveness) and re-run: nine gates PASS, content hash `efd08cea...dac0` unchanged. Capability block: D20 moved from `certified_not_registered_vargas` to `production_registered_vargas`. Prose updated to match. D16 and D4 remain certified-but-unregistered. |
| 2.3.0 | 2026-09-07 | D20 Vimsamsa certified as a STANDALONE, unregistered rule under `ADR-0095` (`certification/VARGA_D20_V1_certification.json`, nine gates PASS). Capability block: D20 moved from `not_certified_vargas` to `certified_not_registered_vargas`; counts 22/21 -> 23/22 for the newly registered certifier and validator sources. Prose updated to match. D20 remains absent from `CERTIFIED_PRODUCTION_VARGAS`; production implementation and CI wiring remain unauthorized. |
| 2.2.1 | 2026-09-05 | Reproduced test count 937 -> 952, raised by the 15 controls committed with the B-1/B-2 gate remediation (second addendum to `ADR-0094`). No capability claim changed; the block itself is unchanged. |
| 2.2.0 | 2026-09-05 | Capability block gains `current_engine`, the Tier-0 astronomical-kernel certification (`ADR-0005`). The independent CEO audit of the gate found it silently excluded from the completeness universe (defect D-1) because it records its verdict at `summary.result` rather than at top level; the gate now reads both paths and the block accounts for it. Reproduced test count 919 -> 937, raised by the 18 new controls committed with the D-1/D-2/D-3 remediation. No other claim changed. |
| 2.1.0 | 2026-09-05 | Section 6 added: the delimited machine-readable capability block that `scripts/check_capability_state.py` parses, per `ADR-0094`. Additive; no claim in sections 1-5 changed except the reproduced test count, 898 -> 919, which the gate's own 21 committed negative controls raised. The block is the only machine-checked part of this document; the prose is not, and the status header now says so rather than implying whole-document enforcement. |
| 2.0.0 | 2026-09-05 | **Capability-state reconciliation against live repository evidence (`ADR-0093`).** MAJOR because two claims in section 3 were affirmatively false, not merely stale: the blanket "no yogas" non-claim (superseded by `PARASHARI_YOGA_V1`, `ADR-0081`) and the "Nothing in the repository claims KP significators" non-claim (superseded by `KP_SIGNIFICATOR_V1`, `ADR-0078`/`ADR-0079`); both are corrected in place with the still-true remainder of each sentence preserved. Registry list corrected from five vargas to the eight actually registered (D24, D40, D45 added). D16 and D4 recorded for the first time as certified but deliberately NOT production-registered. `RISE_SET_V1`, `PANCHANGA_V1`, `TRIKALAM_V1` and the FOUNDATION exit added. Counts corrected: 372 tests -> 898; eleven validators -> 21 registered validator sources; eleven certification runners -> 22 registered certifier sources. Date and authoritative commit updated. Planetary strength non-claim verified still true in code and preserved unchanged. |
| 1.0.0 | 2026-08-09 | Created as the single in-repository current-state document. |
