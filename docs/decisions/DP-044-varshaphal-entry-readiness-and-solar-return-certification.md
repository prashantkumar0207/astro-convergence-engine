<!--
Document status header - keep current on every edit.
-->
| Field | Value |
|---|---|
| Status | OWNER APPROVAL RECORDED in `ADR-0148` (O1 to O6, with the CEO conditions). The proposal text is retained as history; where it differs from `ADR-0148` s3 to s7 (window, tolerances, gates), that entry governs. |
| Version | 1.0.1 |
| Owner | Project Owner (`ADR-0051` D4) |
| Last updated | 2026-12-03 |
| Review cadence | On each owner or CEO decision taken on it |

# DP-044. VARSHAPHAL entry readiness and solar-return certification

Written under the CEO directive in PR #77 comment `7381182414`, at `main` =
`87da4265ab46fc37dc024cff86dee93dc217a9a6`. Decision readiness only: nothing is implemented or certified here, no phase is entered,
CONVERGENCE is not reopened, and the roadmap order and `ADR-0033` are unchanged. Every measurement below used synthetic inputs. No
protected holdout and no real record was touched.

**In one paragraph.** The solar-return calculation exists, and its crossing kernel is certified, but the return itself is not: no
gate runs `returns()`. The kernel is accurate. The function around it accepts wrong inputs silently. The shortest way to meet the
Q8 prerequisite is a separate, narrow module with refusals and an external time reference, certified as `SOLAR_RETURN_V1`, with no
kernel change. The owner already holds enough source material to do it. The VARSHAPHAL specification and its source choices remain
unmet, so phase entry is not yet possible.

## 1. Exact current capability and nonclaims

**Call chain:** `returns(body, natal_longitude, jd_start, jd_end, profile)` (`engine/transits/events.py:65`) calls
`find_crossings(..., kind="return")` (`engine/transits/crossing.py`), which calls `sidereal_planet_position`. That uses Swiss
Ephemeris with `FLG_SWIEPH | FLG_SPEED | FLG_SIDEREAL`, strict mode, 1800 to 2399. The Sun's grid step is 10.227 days, and bisection
runs to 1e-9 day with a 1e-4 arcsecond residual bound. The output is a `TransitEvent`: the Julian Day in UT, the residual and
provenance (M-05, `ADR-0111`). Profiles: `PARASHARI_LAHIRI` and `KP_KRISHNAMURTI`. UTC is treated as UT1 (at most 0.9 s). Civil-date
rendering is deferred (`ADR-0063`).

| Question | State at `87da426` |
|---|---|
| Is the kernel gated? | Yes. `TRANSIT_V1` gates A (residuals), C (oracle anchors), D (independent validator) and E (declared division) |
| Is `returns()` gated? | No. No gate imports it. It is declared `OVERCLAIM-TRANSIT-RETURNS` and is open in `docs/CERTIFICATION_REMEDIATION_BACKLOG.json` (`ADR-0099` s4 and s5: inspecting a delegation does not confer certification) |
| `DP-040` (gate, neutrality test or narrowing) | Open; `ADR-0102` s7 and `ADR-0107` left it open |
| Tests | One solar-return test, within 3 days; the declared-division and M-05 provenance tests |
| Production callers | None |
| Q8 s9's wording, "in no certification artifact" | Imprecise today: `returns()` is named in `TRANSIT_V1`'s scope, and gated by nothing |

**Measured on synthetic inputs:**

| Finding | Measurement |
|---|---|
| Kernel accuracy | Agrees with an independent solver on the same ephemeris to 4e-5 s. Targets 0, 1e-9, 180 and 359.999999999 are found with a residual of at most 1.2e-6 arcsecond |
| Uniqueness | 365 to 367 day windows starting 3 days after a return always held exactly one |
| Exact hits are lost (M-11, still live) | A window starting or ending exactly at the birth instant returns nothing. **New:** an exact hit on an interior grid sample is also lost (3 of 3) |
| Bad targets accepted | **New:** a NaN or infinite natal longitude yields 40 false "return" events. A NaN window yields nothing, silently. `True` is read as 1.0 degree, 640 and -80 are reduced silently |
| Profile mixing (M-06, still live) | A Lahiri natal Sun under the KP profile moves the return by 2.28 h in the case measured, silently |
| Sidereal against tropical return | 0.35 h in year 1, 9.69 h in year 30, 19.77 h in year 60 |
| True return against the constant year (365.25875 d) | -101 min at 30 years, -195 at 60, -335 at 100 |
| Birth time error | Carries over one to one; one minute is 0.226 degree of annual lagna in the case measured |
| Place | At one instant the lagna is 161.6 degrees at the birthplace and 100.5 at another place: the place rule is a real variant |

**Nonclaims.** ACE does not certify any solar return, Varsha Lagna, Muntha, Varshesh, Tajika aspect, Saham or Mudda period; it does
not reproduce any printed annual chart; it says nothing about predictive value.

## 2. Proposed minimal certification: `SOLAR_RETURN_V1`

**Shape.** One additive calculation-layer module (working name `engine/transits/solar_return.py`) that calls the certified
`find_crossings` directly and adds the missing rules. `crossing.py`, `events.py`, the kernel and the `TRANSIT_V1` artifact stay
byte-identical. `DP-040` is not selected, and the `returns()` overclaim stays open.

| Item | Proposed definition |
|---|---|
| Event | The instant the Sun's apparent geocentric sidereal longitude equals its natal value, direct, under the same convention as the natal chart (Lahiri as the engine's `FLG_SIDEREAL` gives it) |
| Profile | `PARASHARI_LAHIRI` only. KP, tropical, mean-ayanamsa and constant-year methods are refused and recorded as variants |
| Parent | A natal snapshot with complete provenance. Its Sun is recomputed and must match. A bare longitude, NaN, infinity or a bool is refused, and so is any provenance difference (closes M-06 here) |
| Year | `n` completed years, an integer from 1 to 120 (Varsha number `n + 1`). `n = 0` is the natal chart and is refused |
| Domain | Birth and return both within 1900 to 2100, strict ephemeris. Future times rest on predicted delta T, with no accuracy claim beyond it |
| Window | Plus or minus 4 days around birth + n x 365.256363004 days. At 8 days it is shorter than one grid step and the event lies far from both ends, so the lost-hit case cannot arise; the gate proves it |
| Refusal or ambiguity | Exactly one event, direct, kind `return`, residual at most 1e-4 arcsecond and within half a day of the estimate; anything else is refused, never repaired |
| Time scale | Output is Julian Day UT. No civil date. Non-existent or ambiguous local birth times are refused upstream, as today |
| Location | Not an input: the event is geocentric. The Varsha Lagna place is a separate decision (s3) |
| Uncertainty | A numeric birth-time half-width is required. The result carries the recomputed interval and the origin certainty; neither is ever narrowed (Charter AT14) |

**External references. All bounds are fixed in the ADR from the publishers' own statements before any comparison.**

| Reference | Pin | Independent of ACE? | What it tests |
|---|---|---|---|
| E1. Indian Astronomical Ephemeris 2027, Positional Astronomy Centre | SHA-256 `8a95f5e08c6fb88b5a33b4c74b66a3f01b877b2c24e8ef5142bbca2ec3bad9f9`. Daily Sun from PDF p. 25 (printed = PDF - 7); ayanamsa basis PDF p. 389 and true ayanamsa PDF p. 430; 15 sidereal ingress instants, PDF pp. 392 to 420 (even pages), to 0.1 min | Published independently. Whether it shares an ephemeris base is not clear from the pages read, and will be disclosed | The time of crossing a given sidereal longitude in 2027: the ingresses, and synthetic natal longitudes by inverse interpolation |
| E2. Meeus, *Astronomical Algorithms*, 2nd ed. 1998, ch. 25 and Appendix III | SHA-256 `eca5506c1384dbcee5409dfe04a33cecc6df55f688af41862baf51b9305bd436`. Printed p. 166 (PDF p. 174) states an error of at most 1 arcsecond, -2000 to +6000; aberration p. 167 | Yes: VSOP87, hand-transcribed twice, no Swiss Ephemeris | The whole birth-to-return interval, 1900 to 2100 |
| V1. Independent return finder | In repository; imports nothing from `engine.transits` | Finder only (shares the ephemeris); 1e-5 day | The finder |
| V2. `swetest` residual | Already pinned; Linux tier | No (same ephemeris) | Transcription only |

- **E1 provisional bound, about 10 s:** 3 s print rounding, plus published ayanamsa resolution, ephemeris, UT1 and a margin. The
  publication's two ayanamsa anchors (23°15'00" at 1956 and 23°51'25.53" at J2000) must be reconciled in the ADR first.
- **E2 provisional bound, 60 s:** two longitudes at 1 arcsecond each, plus precession rate and aberration (1 arcsecond is 24.35 s
  of the Sun's motion). Delta T is shared unless the ADR pins a second table; that is disclosed.
- **PyJHora is not a gate.** Read and run at 4.8.7 with pyswisseph 2.10.3.2, the same ephemeris as ACE. It returned a year or more
  wrong in several cases (for example Sun 359.29°: +730.5 d; Sun 270.87°, year 2: +365.25 d), and its year lord and Mudda
  use mean tropical years. It is a diagnostic at most.
- **Swiss Ephemeris and JPL comparison documents** are design references, not proof of a return time.
- **No engine output has been compared with E1 or E2.** Some E1 rows (two ingress times, the January Sun, monthly ayanamsa) were
  seen while locating tables; no comparison was made and no bound was chosen from them.

**Gates (frozen in the ADR before code):**
1. Convention and parent integrity.
2. Residuals.
3. E1.
4. E2.
5. Independent finder.
6. Wrap and boundaries:
   - 0/360 and one ULP either side;
   - a natal Sun exactly on a grid sample;
   - 29 February births;
   - `n` = 1 and 120;
   - the domain and ephemeris edges.
7. Uniqueness and window proof.
8. Uncertainty propagation.
9. Refusals.
10. Non-invasiveness: kernel and transit hashes unchanged, `TRANSIT_V1` gates equal.

**Negative controls that must be rejected:** tropical return, mean ayanamsa (up to 680 s), constant 365.25875 d year, KP profile, wrong
`n`, wrong parent. **Disclosed as undetectable:** geometric against apparent Sun (at most 0.37 s). **Mutation:** about 20 named mutants,
all killed, with equivalents stated. **Acceptance (SR1 to SR10):** one per gate, plus mutation, pytest with no skips, and CI 4/4.
A fresh synthetic holdout is frozen before implementation and used once.

## 3. Q8 s9 requirement map

| Requirement | State | Needed |
|---|---|---|
| CONVERGENCE exit | Met (`ADR-0147`) | None |
| Solar return certified | Not met | s2 |
| Varshaphal specification at H1 to H8 depth, sources named, variants recorded | Not met; no such document exists | A specification paper (after O1), with the decisions below |
| Component certification, each with CEO approval | Not started | Later packages |
| Tajika aspects isolated from Parashari drishti | Not started | School-isolated module; `ProducingSystem` has no Tajika member (PARASHARI, PYTHAGOREAN_NUMEROLOGY, BNN, NAKSHATRA_NADI, KP) |
| Mudda dasha against `docs/DASHA_CERTIFICATION_ROADMAP.md` s4 (`PROPOSED`) | Not started | Its findings H-04 to H-08 and the missing interval-membership rule must be addressed or ruled on first |
| Derived edges to the parent natal chart; exit test that they reduce the path count | Partly: `ParentLink` exists, but carries no revision or profile, and the graph parent node is entity and label only. `engine/convergence` keys shared origin on the entity alone, so a separate annual entity would not collapse with its natal parent | A Varshaphal-phase design item. CONVERGENCE V1 is single-entity by scope and is not reopened |

**Candidate sources, all already owner-supplied.** None is ratified as an authority. Readings below are Claude's and are not yet
independently checked.

| Witness | SHA-256 | State |
|---|---|---|
| Hāyanaratna, Gansten ed./tr., Brill 2020, CC BY 4.0 (printed = PDF - 15) | `d2c4eff162a9db71273e872e2e9dc7868095727d50679ea78b89e7f9367f4215` | Text read in the chapters named below |
| Tājika Nīlakaṇṭhī, Khemraj with Viśvanātha ṭīkā | `d082510024f88d564e305cb71fa0137e5b272e260abee47c348645d804fe8ddf` | Scan, not read |
| Tājika Nīlakaṇṭhī, Thakur Prasad, Hindi | `04f9201523f7cb520073f220f127ec2accedd1aec45c6eaad5455b9e47f18638` | Scan, not read |
| Tājika Nīlakaṇṭhī, Hindi | `574551493784f20d77294f8c36dc0fef1f306b0a428441c6eb19a627e77f5f78` | Scan, not read |
| Raman, *Varshaphal* (2nd-edition preface) | `2e87ca30eb64df4e68f038c2d48bd43827f7566a9ed84e89831e0c48612427e5` | Printed pp. 9 to 12 read: uses the constant-year table, age 23 as the 24th year |

**Pending decisions (Hāyanaratna printed pages; every contradiction is kept):**

| Component | What the source leaves open |
|---|---|
| Solar return (1.6, pp. 111 to 123) | The constant year 365;15,31,30 against the true Sun. Samarasiṃha and Nīlakaṇṭha correct to the true Sun; Balabhadra disputes the correction, then accepts the time only when the corrected Sun equals the natal Sun |
| Varsha Lagna | Place: the text uses ascensions for the place of birth (1.9, about PDF p. 158); the modern variant uses the current place. Ascendant and house method are not ACE-ratified |
| Muntha (5.1, pp. 423 to 429) | Counting elapsed years or elapsed plus one; carrying the ascendant's degrees or not |
| Varshesh (5.8, p. 457; triplicity rulers 5.7, p. 451) | Five candidates; aspect-to-lagna condition; the strength scheme; ties and the no-candidate case |
| Tajika aspects (2.1 to 2.3, pp. 161 to 181; 3.1, p. 251) | Aspect set and orbs (Sun 15, Moon 12, Mars 8, Mercury and Venus 7, Jupiter and Saturn 9 degrees); whether orbs are halved or added; which configurations are in V1 |
| Sahams (4.1 to 4.3, pp. 355 to 389) | Which list; the conflicting Fortune rule (p. 357); day and night reversal; the add-one-sign rule |
| Mudda dasha (7.9, pp. 841 to 859; 7.10; 7.11, p. 879) | Which of several schools; 360-day scaling against the true year; the seed count; interval membership |
| Natal provenance | The parent link's revision and profile; uncertainty inheritance; how annual evidence is timed |

## 4. Recommendation and owner decisions

**Recommended first package (confidence: high): `SOLAR_RETURN_V1` only.** It meets the calculation prerequisite without phase entry.
Two commits: design ADR with frozen bounds and gates, then the module, certifier, validators and artifact. The VARSHAPHAL specification
is a separate, later paper. Doing both at once, or gating `returns()` itself under `DP-040`, costs more: the second needs a kernel
fix and reopens `TRANSIT_V1`.

| # | Owner decision | Recommendation |
|---|---|---|
| O1 | Authorize `SOLAR_RETURN_V1`, design ADR first, as a pre-entry prerequisite and not phase entry | Yes |
| O2 | The event is the true sidereal return; the constant-year method is recorded as a variant, not built | Yes |
| O3 | Admit the IAE 2027 and Meeus witnesses as numeric references, with minimal numeric transcription only | Yes |
| O4 | Profile `PARASHARI_LAHIRI`; 1900 to 2100; `n` = 1 to 120 | Yes |
| O5 | An explicit birth-time half-width is mandatory | Yes |
| O6 | `SOLAR_RETURN_V1` satisfies Q8 s9's "solar return certified"; `DP-040` and the overclaim stay open | Yes |

**Missing sources.** None blocks the package. Optional, owner-supplied: one earlier volume of the Indian Astronomical Ephemeris (or
Indian Ephemeris), about 30 years before 2027, so a natal year and a return year are both published externally. The three Tājika
Nīlakaṇṭhī scans need a readable witness or OCR before the specification cites them.

**Not authorized by this paper:** implementation, certification, phase entry, real data, genuine claims, prediction, confidence,
acquisition, correspondence, merge.
