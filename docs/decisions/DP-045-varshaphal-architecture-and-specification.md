<!--
Document status header - keep current on every edit.
-->
| Field | Value |
|---|---|
| Status | PROPOSED - decision paper and proposed specification. Decides nothing. Authorized by `ADR-0149` (pre-entry only). No implementation, phase entry, certification, registered rule or production schema follows from it. |
| Version | 1.1.0 |
| Owner | Project Owner (`ADR-0051` D4) |
| Last updated | 2026-12-04 |
| Review cadence | On each owner or CEO decision taken on it |

# DP-045. VARSHAPHAL architecture and specification (H1 to H8 depth)

Written under the owner authorization in PR #78 comment `7401640849` (`ADR-0149`), from `main` =
`9ab7a52782d6599a4d845063aeb11af1d14d9295`. It is the specification Q8 matrix s9's entry criterion asks for, at the depth of H1 to H8,
with classical sources named and variants recorded. It is a proposal. Each component below is a separate owner decision, taken
again at its own CEO checkpoint (s12.5). Nothing here admits a genuine claim, uses real data, predicts or computes confidence.

**In one paragraph.** VARSHAPHAL V1 is a structural calculation layer on the certified solar return. For a place-bound natal
parent and a completed year `n`, it produces an immutable annual base record (the annual chart, day or night, Muntha and lineage). Each
later package adds its own immutable component record linked to that base: the year lord, the Tajika aspect relations, the Sahams and the
Mudda periods. Every output carries its parent binding, revision, profile and inherited uncertainty. It interprets nothing. The readable sources agree on the frame and on several formulas. They disagree, often explicitly,
on many details, and those disagreements become the owner choices in s14. Three choices change results in ordinary cases (shown by the
worked examples): the numeric aspect method, the saham add-one rule, and the Mudda year scale. The recommended first package is the
annual record and parent binding (P1). Each later component waits for its own approval.

## Contents

1. Scope, authority and what this paper is not
2. Witnesses, readings and reconciliation (requirement e)
3. Architecture and domain boundaries
4. The annual record: inputs, outputs, lifecycle and conventions (requirement a)
5. Varsha Lagna, houses and day or night
6. Muntha
7. Tajika dignities, aspects and orbs
8. Varshesh (the year lord)
9. Sahams
10. Mudda dasha and the other period systems
11. Parent binding, evidence graph and path reduction (requirement c)
12. Certification plan (requirement d)
13. Implementation sequence
14. Consolidated owner decisions
15. Nonclaims and what is not authorized
16. Change history

## 1. Scope, authority and what this paper is not

**Authority and starting points.** Q8 matrix s9 (`ADR-0048`); Charter s1 (Varshaphal derives from the parent natal chart and the year, and
inherits its uncertainty) and AT11, AT14 and AT16; `ADR-0033` (roadmap order); `ADR-0140` and `ADR-0143` (sources); `ADR-0144` and `ADR-0145`
(continuity and delegation); `DP-044` s3 (the requirement map); `ADR-0148` (`SOLAR_RETURN_V1`, ratified in s13); H0 (shape B, parent
linkage); H4 (evidence); H5 (rule registry); H8 and `ADR-0147` (CONVERGENCE V1, not reopened); `docs/DASHA_CERTIFICATION_ROADMAP.md` s3 and s4
(`PROPOSED`) and its closures (`ADR-0053`, `ADR-0069` to `ADR-0073`).

**What "H1 to H8 depth" means here.** Every component has the same sections as those specifications: a definition, its inputs and outputs,
its invariants, its refusals and no-result rules, its provenance, its source variants with a recommendation, its gates, and the owner decisions
it needs. Formulas are stated exactly. A table is stated in full where it is short; otherwise its locator is given, and its transcription is a
gated artifact of the implementation package (s12.2).

**Scope of V1.** The annual record for one year, from the solar return to the next. Out of scope: the results (phala) chapters, and with them
every interpretive or predictive statement; monthly and daily revolutions (Hāyanaratna ch. 8); query charts for an unknown birth time
(Hāyanaratna 5.6, 7.10.1; the Charter requires the natal record); the twelve sahams beyond Saṃjñātantra's fifty; the sixteen configurations
beyond itthaśāla and īsarāpha; dexter and sinister aspects; twelve dignities, joys and sixfold strength; the conversion of sahams to ascensions.

**Labels used for every statement about a source** (`ADR-0140` s3):
- **[S]** an explicit source statement, at the locator given;
- **[E]** the modern editor's or translator's interpretation;
- **[A]** an ACE inference or definition, proposed here;
- **[U]** unverified: seen nowhere in a readable owner-held witness.

## 2. Witnesses, readings and reconciliation (requirement e)

### 2.1 Owner-held witnesses

All five are in the owner's read-only library and were rehashed on 2026-12-04. The hashes equal `DP-044` s3. Machine paths stay outside Git.

| Id | Witness | Edition | SHA-256 | Locator rule | Read for this paper |
|---|---|---|---|---|---|
| W1 | Balabhadra, *Hāyanaratna*, critical edition and translation by M. Gansten | Brill, Sir Henry Wellcome Asian Series 19, 2020, open access, CC BY 4.0; ISBN 978-90-04-43371-7 (e-book) | `d2c4eff162a9db71273e872e2e9dc7868095727d50679ea78b89e7f9367f4215` | printed page = PDF page - 15 | Text layer. 1.6, 1.8, 1.9, 2.1 to 2.5, 3.1 to 3.4, 4.1 to 4.5, 5.1 to 5.9, 7.1 to 7.3, 7.9 to 7.11, in full in the English |
| W2 | Nīlakaṇṭha, *Tājika Nīlakaṇṭhī*, with Viśvanātha's Sanskrit commentary | Khemrāja Śrīkṛṣṇadāsa, Śrīveṅkaṭeśvara Press, Bombay, saṃvat 1964 / śaka 1829 (title page) | `d082510024f88d564e305cb71fa0137e5b272e260abee47c348645d804fe8ddf` | printed page = PDF page - 8 in the pages read | Scan, no text layer. Read by Claude, from page images: Saṃjñātantra 1.62 to 1.66 (printed 28 to 29), 2.13 to 2.16 and the orb commentary (printed 36 to 37), 2.18 to 2.20 (printed 38, partly), 3.1 to 3.8 with the commentary on 3.5 (printed 61 to 62) |
| W3 | *Tājika Nīlakaṇṭhī*, Viśvanātha's commentary, Hindi translation by Sītārām Śarmā and Vāsudeva Gupta | Ṭhākur Prasād Pustak Bhaṇḍār | `04f9201523f7cb520073f220f127ec2accedd1aec45c6eaad5455b9e47f18638` | not established | Not read (scan) |
| W4 | *Tājika Nīlakaṇṭhī*, Hindi | not established from the file | `574551493784f20d77294f8c36dc0fef1f306b0a428441c6eb19a627e77f5f78` | not established | Not read (scan) |
| W5 | B. V. Raman, *Varshaphal or the Hindu Progressed Horoscope* (2nd-edition preface) | Raman Publications | `2e87ca30eb64df4e68f038c2d48bd43827f7566a9ed84e89831e0c48612427e5` | printed page numbers as on the page; the scan's order is not uniform (two PDF pages show printed 25) | Scan. Read from page images: contents, printed 9 to 12 (`DP-044`), 24, 25, 27 to 29 |

**Copyright.** W1 is CC BY 4.0 and is cited with attribution. W2 is a 1907 printing. W5 is in copyright and is only paraphrased here. No
page image, scan or transcription of any witness enters the repository.

### 2.2 Dependence between witnesses

- **W1 is not independent of W2.** Nīlakaṇṭha was the elder brother of Balabhadra's teacher (W1 printed 111), and W1 quotes his Saṃjñātantra and
  Varṣatantra verbatim, with verse numbers. Agreement between W1's quotation and W2's text is a check of transmission, not two pieces of evidence (`ADR-0140`: repetition
  is not independence).
- **W2's commentary is Viśvanātha's.** W1 (printed 365, n. 15, [E]) quotes Viśvanātha against the saham add-one rule. The part of W2's
  commentary on 3.5 that was read (printed 62) glosses the rule without objecting. Whether both are the same passage is not established (s9.3).
- **W5 is a modern derivative.** It reports the practice of one school and names its sources only generally. Its agreement with W1 or W2 is
  convergence of tradition, not confirmation.
- **No witness is evidence of predictive validity** (`ADR-0140`).

### 2.3 Reconciliation of the rules this specification depends on

| Rule | W1 (Hāyanaratna) | W2 (Khemraj, read directly) | W5 (Raman) | State |
|---|---|---|---|---|
| Year begins at the Sun's return to its natal sidereal longitude | 1.6, printed 111 to 123: true Sun, against the constant-year table [S] | Saṃjñātantra 1.16 quoted in W1; not reread in W2 | printed 9 to 12: constant-year table [S] | Decided for the event (`ADR-0148` O2) |
| Ascendant of the year computed for the place of birth | 1.9, printed 149 [S] | not read | not read | One witness only (s5.2) |
| Tajika judgement uses the sign chart; quadrant houses only for house results | 1.9, printed 156 and n. 87 [S][E] | not read | not read | One witness (s5.3) |
| Muntha advances one sign a year from the natal ascendant | 5.1, printed 423 to 427 (Samarasiṃha; Nīlakaṇṭha ST 1.66) [S] | ST 1.66, printed 29 [S] | printed 24, example [S] | Agree on the sign (s6) |
| Five year-lord candidates | 5.8, printed 457 to 459 [S] | ST 1.62, printed 28 [S] | printed 24 [S] | Agree (s8.1) |
| Lord must aspect the year ascendant; strongest wins; aspect breaks a strength tie | 5.8, printed 459 to 465 [S] | ST 1.63, printed 28 [S] | printed 24 and 27 (example) [S] | Agree |
| Tie or all weak: Muntha lord; none aspects: strongest | 5.8, printed 461 to 465, several different chains [S] | ST 1.64, printed 28 to 29 [S] | not stated in pages read | Conflict (s8.4) |
| Orbs: Sun 15, Moon 12, Mars 8, Mercury 7, Jupiter 9, Venus 7, Saturn 9 degrees | 3.1, printed 251 [S] | orb commentary, printed 36 [S] | not read | Agree (s7.5) |
| Aspect within one's own orb, before and behind, is full; beyond it, middling | 2.1, printed 167 (quoting ST 2.14) [S] | ST 2.14, printed 37 [S] | not read | Agree |
| Combined orb as half the sum of two planets' orbs | not found | not seen in the pages read | not read | [U] (s7.5) |
| Triplicity rulers, day and night table | 5.7, printed 451 to 453 (Tejaḥsiṃha, Maṇittha) [S]; a second scheme printed 455 to 457 [S] | not read | printed 25, table [S] | W1 table 1 = W5 (s7.2) |
| Saham of Fortune with the add-one rule | 4.2, printed 357 to 371 [S] (with the dispute) | ST 3.5 and commentary, printed 61 to 62 [S] | not read | Disputed (s9.3) |
| "Mudda" is the Gaurī school's nakshatra periods | 7.9, printed 841 to 847 [S] | not read | not named; W5's year periods are by deducted degrees (printed 27 to 28) | One witness names it (s10) |

### 2.4 Missing or inaccessible sources, and their consequence

| Missing | Exact need | Consequence if absent |
|---|---|---|
| A readable witness of the current-residence place rule | The text that tells the annual ascendant to be cast for the current place | That variant stays [U] and is not selectable (s5.2) |
| A readable witness of the combined-orb (half-sum) rule | The verse or commentary prescribing it | That variant stays [U] and is not selectable (s7.5) |
| Tājika Nīlakaṇṭhī, Varṣatantra 17.1 to 3, read in W2 | The deducted-degree period verses W1 quotes | The deducted-degree system rests on W1's quotation and W5; recorded as a variant only (s10.4) |
| A readable witness of Vimśottarī-proportional Mudda subperiods | The text prescribing proportional subperiods in a Mudda year | That variant stays [U]; the Gaurī multipliers (W1, with W1's own table) are the only witnessed form (s10.3) |
| W3 and W4 read, or W2 read beyond the pages listed | A second reading of the TN passages above | Every W2 reading above is one reader's (Claude's). The CEO, or Codex under the CEO, may check them (s12.2) |
| An independent printed annual chart for a synthetic or public-domain moment | A published chart with its ascendant, Muntha, year lord and periods | No external oracle exists for the composite. Components are gated by independent re-derivation and by the witnesses' own worked examples (s12.3) |

Only the owner acquires material (`ADR-0143` s2). Public discovery found nothing here that this paper relies on.

## 3. Architecture and domain boundaries

**Placement.** VARSHAPHAL is the Charter's second domain. Its V1 layer is calculation and structure only:

```
SOLAR_RETURN_V1 (certified)  ->  annual record (this paper)  ->  [later, separately authorized] rules, interpretation, evidence
        ^                               |
   NatalParent  <-  ParentBinding <- H0 chart (read only)    +-> lineage edges to the binding (s11)
```

**Modules (working names, nothing created by this paper).** One package, `engine/varshaphal/`, with one module per component. A
`VARSHAPHAL_TAJIKA` profile object holds every chosen variant from s14. A certified-profile allow-list is the only entry, as `ADR-0070` did for
dasha profiles.

**Isolation, gated** (Q8 s9; AT11):
- Tajika aspects never import or call `PARASHARI_DRISHTI_V1`, and Tajika decans never use the Parashari drekkana. W1 2.5 (printed 193 to 195) gives
  Chaldean-order decans, a different table.
- The package may import the certified Tier-0 positions, `SOLAR_RETURN_V1`, the certified Lahiri profile and, for the Mudda seed only, the
  certified nakshatra classifier. It imports nothing from the KP, interpretation or convergence packages.
- No KP, tropical, mean-ayanamsa or constant-year input is admitted. The parent's profile must equal the annual profile's base (`PARASHARI_LAHIRI`).

**School label.** Tajika is a school with its own rules (Charter s1: domains keep their own workflows). Whether it also becomes a
`ProducingSystem` member is decision D17. V1 recommends not, because V1 admits no evidence item, and the path-reduction test (s11.4) runs on the
structural API with a fixture system label, persisting nothing.

## 4. The annual record: inputs, outputs, lifecycle and conventions (requirement a)

### 4.1 Inputs

Annual issuance takes three inputs. It takes no parent object, place, half-width or origin certainty. Those come only from the persisted
binding (s11.1), so none can be substituted, resealed or narrowed at request time.

| Input | Type and rule |
|---|---|
| `binding` | The identifier of a `ParentBinding` (s11.1) in VARSHAPHAL's append-only binding store. It fixes the H0 entity, revision, chart label, profile, expected `NatalParent` identity and the authoritative half-width |
| `completed_years` | Integer `n`, 1 to 119 (s4.4). Varsha number `n + 1` |
| `profile` | A certified `VARSHAPHAL_TAJIKA` profile from the allow-list; any other object is refused. Its base must equal the binding's profile |

Issuance reads the H0 chart again at the bound revision (a checked read). It recomputes the `NatalParent` with `natal_parent()` and compares
its identity with the binding's stored expected identity. Any difference is refused (s11.1). Only then does it call `solar_return()` with the
binding's half-width and origin certainty. No place input exists in V1: the place is the parent's (s5.2).

### 4.2 Outputs: an annual base record and separate component records

P1 issues the base record. Each later package issues its own component record. Nothing is added to any record after issue.

**`AnnualBase` (P1, `VARSHA_RECORD_V1`)**

| Field | Content |
|---|---|
| Identity | SHA-256 of the typed content (the `ADR-0148` s10.1 form) of every field below |
| Lineage | Binding identifier and identity; H0 entity, revision and chart label; parent profile; expected parent identity; `n`; annual profile id; engine and rule versions |
| Validity | `SR(n)` and `SR(n + 1)` in Julian Day UT, each with its return interval from `SOLAR_RETURN_V1` (s4.5) |
| Annual chart | Sidereal longitudes and speeds of the seven planets at `SR(n)`; the Varsha Lagna; day or night (s5.4) |
| Muntha | Sign (and the degree, if D5 selects it) |
| Stability | For each categorical field above: `STABLE`, `UNSTABLE` or `UNKNOWN`, on the partition of s4.5 |

**Component records (P2 to P6), one per capability and version**

| Field | Content |
|---|---|
| Identity | SHA-256 of the typed content of every field below |
| Base | The `AnnualBase` identity it was computed from |
| Capability and version | For example `VARSHESH_V1`, with the profile choices it uses (from D7 to D15 and D19, as decided) |
| Content | The year lord (with the five candidates, every input and the deciding step), the aspects, the sahams or the Mudda periods, as s7 to s10 define them once frozen (s13) |
| Stability | Per categorical output, on the same partition as its base (s4.5) |

**Identity and validity rules:**
- The base record never names a component record, so issuing a component never changes the base's identity.
- A component is valid only with the exact base identity it names, and only while that base is not superseded (s4.3).
- A component not yet certified is **absent**, not empty. No placeholder field, null value or default is written for it, and no reader may
  present its absence as a result.
- A new component version is a new record with a new identity. The earlier one stays.

### 4.3 Lifecycle

- **Issued once, never edited**, for the base and for each component. The same inputs, profile and engine version reproduce the same record
  byte for byte (AT3 analogue).
- **Bound to one parent revision.** A new natal revision does not change an old record. A new binding and a new base record are issued for the
  new revision; the old base and its components are marked superseded. Nothing is deleted (H0's append-only rule).
- **Competing natal charts** (`ADR-0020` D3) each give their own binding and base record. Nothing selects one.
- **No recomputation in place.** A changed profile or rule version is a new record with a new identity.

### 4.4 Conventions

| Convention | V1 rule | Basis |
|---|---|---|
| Year | True sidereal solar return, `SOLAR_RETURN_V1` | `ADR-0148` O2 |
| Profile | `PARASHARI_LAHIRI` sidereal positions, true ayanamsa | `ADR-0148` O4 |
| Year range | `n` 1 to 119, so that `SR(n + 1)` exists inside `SOLAR_RETURN_V1`'s domain (1 to 120 years, 1900 to 2100). `n = 0` is the natal year, refused as there | [A] |
| Time | Julian Day UT; no civil date (`ADR-0063`) | Inherited |
| Interval ownership | `[start, end)` for the year and every period. `SR(n + 1)` belongs to the next year | `ADR-0071` precedent [A] |
| Place | The parent's place (s5.2) | W1 [S]; D2 |
| Houses | The sign chart for every Tajika rule; no quadrant cusps in V1 (s5.3) | W1 [S]; D3 |

### 4.5 Refusals and uncertainty

**Refused, never repaired:** any `SOLAR_RETURN_V1` refusal; an unknown binding; a parent whose recomputed identity differs from the binding's
(s11.1); `n` outside 1 to 119; a profile not on the allow-list; an ascendant the Tier-0 house routine cannot compute at the parent's latitude;
any NaN, infinity or wrong type.

**Uncertainty is propagated, never narrowed** (Charter AT14). Only the binding's half-width `h` is used (s11.1). Every P1 output is a function
of one unknown birth instant `t` in the natal interval `I_N = [t0 - h, t0 + h]`. The outputs are therefore correlated, and they are reported
together, never as independent sets.

**P1's boundary strategy:**

| Output | Interval examined | Decision surface (where its value can change) |
|---|---|---|
| Muntha sign | `I_N` | The natal ascendant at a sign cusp. Independent of the annual ascendant |
| Annual planet signs | The return interval of `SR(n)` | A planet at a sign cusp. The Sun's annual longitude equals its natal longitude by construction, so its sign follows the natal Sun over `I_N` |
| Varsha Lagna sign | The return interval of `SR(n)` | The annual ascendant at a sign cusp |
| Day or night (DN1) | The return interval of `SR(n)` | The Sun on the annual ascendant or descendant. This is a horizon crossing, and it can occur inside one sign |
| Validity | The return intervals of `SR(n)` and `SR(n + 1)` | Either boundary. An instant inside a boundary interval is `UNRESOLVED` for membership, never assigned to a year |

- **Partition.** P1 finds every crossing of these surfaces inside the intervals and maps each sub-interval of `I_N` to its return sub-interval
  through `SOLAR_RETURN_V1`. Each cell of the partition carries one value of every output. A combination is reported only if it occurs in one cell;
  none is formed across cells.
- **Three states.** `STABLE`: proved to take one value over the whole interval. `UNSTABLE`: proved to take each listed value, with its cells.
  `UNKNOWN`: enclosure cannot be proved, for example with no proven rate bound, or an ascendant the routine cannot compute somewhere in the
  interval. `UNKNOWN` is never shown as `STABLE`, and nothing is chosen.
- **What makes it a proof.** Values at the interval ends do not show that nothing changes in between. P1's design ADR names, for each surface,
  the bracketing method and the rate bound or monotonicity it relies on (for example, that the return instant increases with `t`), and makes
  that property a gated case. If the property fails or cannot be shown for an input, the output is `UNKNOWN`. P1 claims no enumeration it has
  not proved.
- **Later packages.** Each later design ADR lists its own decision surfaces before code: orb limits; haddā, decan and ninth-part boundaries;
  aspect places; perfection and station; strength ties; saham arcs and the add-one test; the Mudda seed and period boundaries. It refines the
  same partition of `I_N`, never treats a natal-derived input as independent, and otherwise reports `UNKNOWN`.
- No probability is attached.

## 5. Varsha Lagna, houses and day or night

### 5.1 Definition

The Varsha Lagna is the sidereal (Lahiri) ecliptic longitude of the ascendant at the instant `SR(n)` (Julian Day UT) for the place of the parent,
from the same certified Tier-0 house routine that gives the natal ascendant. It does not depend on a house system.

### 5.2 Place

| Variant | Source | Recommendation |
|---|---|---|
| P1. Place of birth | W1 1.9, printed 149: the true ascendant is found from the oblique ascensions of the place of birth, "not the ascensions for any other place" [S] | **V1** (confidence: high). The only witnessed option, and the one the place-bound parent already binds |
| P2. Current residence | Common modern practice [U]; no readable owner-held witness | Not selectable until witnessed (s2.4). It would add a place input with its own provenance and uncertainty |

### 5.3 Houses

W1 1.9 (printed 151 to 157) gives quadrant cusps with junctions, and says the house chart serves only house results; every other Tajika judgement
uses the sign chart (printed 156 and n. 87; [S] with [E]). V1 uses sign houses: the house of a body is its sign counted from the Varsha Lagna's sign.
Quadrant cusps, the house strength of W1 printed 157, and the five sahams that need a house cusp (s9.4) wait for decision D3.

### 5.4 Day or night of the revolution

Day or night decides several saham formulas, the triplicity lord and the Sun or Moon candidate for the year lord. **None of the pages read
defines it.** The options are ACE definitions [A]:

| Variant | Rule | Note |
|---|---|---|
| DN1 | Day when the Sun's ecliptic longitude lies in the half of the ecliptic above the horizon (from the descendant to the ascendant through the midheaven) | Uses only the annual chart. Exactly on the ascendant or descendant: refused as boundary |
| DN2 | Day between the certified sunrise and sunset (`RISE_SET_V1`) at the parent's place | Uses certified conventions (refraction, disc). Differs from DN1 near the horizon |

**Recommendation:** DN1, because it uses the same frame as the rules it feeds (confidence: medium). Either way, a
horizon crossing inside the return interval makes day or night `UNSTABLE`, or `UNKNOWN` where enclosure cannot be proved (s4.5).

### 5.5 Worked example (synthetic)

`SR(n)` at Julian Day 2460000.5 UT for a parent at 20.0 N, 77.2 E, with an ascendant of 102.0 degrees, gives a Varsha Lagna of Cancer 12°.
These numbers illustrate the record and are not computed. The certified kernel computes them in P1.

## 6. Muntha

### 6.1 Definition

`muntha_sign = (natal_ascendant_sign + n) mod 12`, with signs numbered 0 (Aries) to 11 (Pisces).

- **W1 5.1, printed 423 [S]:** Samarasiṃha divides the completed years by 12 and counts the remainder from the natal ascendant.
- **W1 printed 425 [S]:** Tājikamuktāvali adds one and counts inclusively. That is the same sign, so `DP-044`'s open point ("elapsed or elapsed
  plus one") is a counting convention, not a variant [A].
- **W2 ST 1.66, printed 29 [S]:** the Muntha moves one sign a year from one's natal ascendant.
- **W5 printed 24 [S]:** natal ascendant number plus completed years, reduced by 12.

### 6.2 Variants

| Variant | Rule | Source | Recommendation |
|---|---|---|---|
| M1 | Sign only | W1 printed 423 to 425; W5 printed 24 | **V1** (confidence: high) |
| M2 | Sign, carrying the natal ascendant's degree | W1 printed 427, Tājikasāra 126 as Nīlakaṇṭha reports it [S]; ST 1.66 second half [S] | Recorded; selectable only by D5 |
| M3 | Degree of the successive natal house cusps | W1 printed 427, an alternative reading [S] | Needs quadrant cusps; deferred |
| M4 | Monthly progression of 2.5 degrees a month | W1 printed 425 [S] | Monthly results are out of scope |

**Tie and no-result:** none. If the natal ascendant's sign is unstable under the natal uncertainty, Muntha is `UNSTABLE` with both signs.

**Worked example:** natal ascendant Leo (4), `n = 30`: `(4 + 30) mod 12 = 10`, Aquarius. Its lord, Saturn, is a year-lord candidate.

## 7. Tajika dignities, aspects and orbs

### 7.1 Sign rulers and exaltations

Domicile rulers as W1 printed 187 (the classical scheme). Exaltation signs and degrees as W1 printed 189 [S]: Sun Aries 10, Moon Taurus 3, Mars
Capricorn 28, Mercury Virgo 15, Jupiter Cancer 5, Venus Pisces 27, Saturn Libra 20. Falls are the opposite points.

### 7.2 Triplicity rulers

| Variant | Rule | Source |
|---|---|---|
| T1 | One table by day and by night: Aries Sun/Jupiter, Taurus Venus/Moon, Gemini Saturn/Mercury, Cancer Venus/Mars, Leo Jupiter/Sun, Virgo Moon/Venus, Libra Mercury/Saturn, Scorpio Mars/Venus, Sagittarius Saturn/Saturn, Capricorn Mars/Mars, Aquarius Jupiter/Jupiter, Pisces Moon/Moon | W1 printed 453 (Maṇittha; Tejaḥsiṃha, printed 451) [S]; W5 printed 25 shows the same table, read cell by cell [S] |
| T2 | Day or night ruler and a constant ruler, repeated every four signs; the stronger of the two | W1 printed 455 to 457 (Samarasiṃha's own; Tājikamuktāvali) [S]. Gansten calls the four-sign grouping a misunderstanding of the Perso-Arabic source (printed 451, n. 17) [E] |

**Recommendation:** T1 (confidence: medium-high). Two witnesses agree on it, and it needs no strength comparison to choose a ruler.

### 7.3 Haddā, decans and ninth-parts

- **Haddās (terms):** the table of W1 printed 189 to 191 (Saṃjñātantra 1.33 to 1.38) [S].
- **Decans:** Chaldean order, the first decan of Aries ruled by Mars, then the planets in weekday order (W1 printed 193 to 195, with n. 28) [S][E].
  This is not the Parashari drekkana, and the isolation gate checks it.
- **Ninth-parts (musallaha):** the standard navāṃśa (W1 printed 197) [S].

Each of these tables is transcribed twice, independently, before code (s12.2).

### 7.4 Aspect places and values

Aspect places are counted inclusively, the aspecting planet's sign being the first (W1 printed 161 to 165) [S]:

| Place | Kind | Samarasiṃha (W1 printed 161 to 163, 165) | Vāmana and Haribhaṭṭa (W1 printed 163 to 165) |
|---|---|---|---|
| 5th, 9th | Open friendship | 45 (three quarters) | 45 |
| 3rd | Secret friendship | 40 (less a third) | 15 (a quarter) |
| 11th | Secret friendship | 10 (one sixth) | 15 |
| 4th, 10th | Secret enmity | 15 (a quarter) | 30 (a half) |
| 7th | Open enmity | 60 (full) | 60 |
| 1st (same sign) | Full; good or evil by the planets' dignity (W1 printed 165) | 60 | 60 |

Places 2, 6, 8 and 12: no aspect.

**Numeric value of an aspect.** Let `d = (aspected - aspecting) mod 360`, `r = floor(d / 30)` and `f = d - 30r`.

| Variant | Rule | Source |
|---|---|---|
| N1 | `C[r] + (C[r+1] - C[r]) * f / 30`, with `C = [60, 0, 40, 15, 45, 0, 60, 0, 45, 15, 10, 0]` and `C[12] = C[0]` | Saṃjñātantra 2.11 to 12 as W1 printed 173 tabulates it [S] |
| N2 | Balabhadra's "easy method": by `r`, 1: `f/2`; 2: `f/2 + 15`; 3: `f/2 + 30`; 4: `(30 - f) * 3/2`; 5: `2f`; 6: `2(30 - f)`; 7: `3f/2`; 8, 9, 10: `(330 - d)/2`; 11: `2f`; 0: `2(30 - f)` | W1 printed 175 to 177 (Vāmana's ratios) [S] |
| N3 | Tuka (Tājikamuktāvali 40 to 41): only at aspect places; for 2 or 10 signs `15 - f/2`; 3 or 9, `30 - f`; 4 or 8, `45 - 3f/2`; 0 or 6, `60 - 2f`. By Samarasiṃha's ratios, 2 signs `40 - 4f/3` and 10 signs `10 - f/3` | W1 printed 179 [S]. Balabhadra calls it the most proper (printed 179) [S] |

W1 records that N1 can rank a separating aspect above an applying or exact one (printed 173, n. 17; [E]).

**Recommendation:** no default. The variants differ in ordinary cases (example below), so the choice is the owner's (D7). If a recommendation
is wanted: N3 with Samarasiṃha's ratios (confidence: low). It keeps aspects inside the aspect places (W1 printed 177 to 179), and Samarasiṃha's
values are the ones the Saṃjñātantra uses.

**Worked example.** With the aspecting planet at Aries 5° and the aspected at Gemini 12°: `d = 67`, `r = 2`, `f = 7`.
- N1: `40 - 25 * 7/30 = 34.17`.
- N2: `7/2 + 15 = 18.5`.
- N3 (Vāmana's ratios): `15 - 3.5 = 11.5`.
- N3 (Samarasiṃha's ratios): `40 - 28/3 = 30.67`.

At a trine with `d = 127` (`r = 4`, `f = 7`), N1, N2 and N3 all give 34.5.

### 7.5 Orbs (dīptāṃśa)

Orbs: Sun 15, Moon 12, Mars 8, Mercury 7, Jupiter 9, Venus 7, Saturn 9 degrees.
- W1 3.1, printed 251 [S] (Tejaḥsiṃha; Tājikasāra 88).
- W2 commentary, printed 36 [S]: the same values, read from the scan.
- W1 printed 253 [S]: one text gives Rāhu 12. V1 has no nodes in Tajika aspects.

| Variant | Rule | Source | Recommendation |
|---|---|---|---|
| O1 | An aspect is full within the aspecting planet's own orb, before or behind; beyond it, middling | ST 2.14: W2 printed 37 [S]; W1 printed 167 [S] | **V1** for "within orb" (confidence: medium) |
| O2 | Itthaśāla is measured within the swifter planet's orb | W1 printed 257, 263, 271 (its twenty-point strength divides by the swifter planet's orb) [S]; W2 commentary on 2.18 names the swifter planet's orb (printed 38, partly read) [S] | **V1** for itthaśāla and īsarāpha (confidence: medium) |
| O3 | Within 12 degrees for any pair | W1 printed 165 to 167 (Samarasiṃha, Vāmana), 261 (Tājikatilaka) [S] | Recorded |
| O4 | Within half the sum of the two orbs | [U] | Not selectable (s2.4) |

### 7.6 Itthaśāla and īsarāpha (the only configurations in V1)

- **Swifter and slower** come from true daily motion at `SR(n)` (W1 printed 257) [S].
- **Itthaśāla (applying):** the two planets are in aspect by place, the swifter is behind the slower in longitude, and the distance is within the
  swifter planet's orb (O2) (W1 printed 257 to 263) [S].
  - **Perfected:** the distance is at most half a minute of arc (W1 printed 261, Tājikayogasudhānidhi 6.7) [S].
  - **Future:** a planet at the end of a sign about to come within orb of a slower planet in the next sign. Samarasiṃha counts this as ongoing
    (W1 printed 261) [S]. V1 reports "ongoing" and "future" separately and does not merge them.
- **Īsarāpha (separating):** the swifter has passed the slower by at least one degree. Passing by less than a degree is still itthaśāla (W1
  printed 273 to 275) [S].
- **Retrogradation:**
  - a retrograde swifter planet behind the slower one gives no itthaśāla;
  - a retrograde slower planet ahead of the swifter one gives a variety of itthaśāla (W1 printed 263) [S].
- **Twenty-point strength:** itthaśāla `20 * (orb_swift - distance) / orb_swift`; īsarāpha `20 * distance / orb_swift` (W1 printed 271, 275) [S].
- **No result:** equal speeds (relative speed below a frozen threshold), or a station, gives `NO_RESULT`, and the reason is recorded.
  Applying or separating is never guessed.
- Ikkavāla to duruḥpha (the other fourteen configurations) are out of V1.

**Worked example (W1's own, printed 271):** Mars at Scorpio 16° (slower), Sun at Leo 2° (swifter, behind), square by place, distance 14 within
the Sun's 15: itthaśāla, strength `20 * 1/15 = 1;20` points. It is a known-answer case for the gate.

## 8. Varshesh (the year lord)

### 8.1 Candidates

Five candidates (W2 ST 1.62, printed 28; W1 5.8, printed 457 to 459; W5 printed 24) [S]. A planet may hold several candidacies.

| Candidate | Planet |
|---|---|
| 1 | Lord of the natal ascendant |
| 2 | Lord of the Varsha Lagna |
| 3 | Lord of the Muntha sign |
| 4 | Triplicity ruler of the Varsha Lagna, by day or night (s7.2) |
| 5 | By day, the lord of the Sun's sign; by night, the lord of the Moon's sign (W1 printed 457: "sun" means the ruler of its sign) |

### 8.2 Aspect to the Varsha Lagna

- **A candidate qualifies only if it aspects the Varsha Lagna** (ST 1.63) [S].
- **V1 rule [A]:** aspect by place, from the candidate's sign to the Varsha Lagna's sign (s7.4). A candidate in the Varsha Lagna's own sign aspects
  it (the first place, full).
- **"Greater aspect"** is the numeric value from the candidate to the Varsha Lagna's degree, by the method of D7.

### 8.3 Strength (pañcavargī)

W1 2.5, printed 199 to 203 [S] (Paddhatibhūṣaṇa 31; Tājikasāra 74 to 75):

| Dignity | In its own | In a friend's | In an enemy's |
|---|---|---|---|
| Domicile | 30 | 15 | 7;30 |
| Haddā | 15 | 7;30 | 3;45 |
| Decan | 10 | 5 | 2;30 |
| Ninth-part | 5 | 2;30 | 1;15 |

Exaltation adds up to 20: the distance from the fall in degrees, divided by 9 (W1 printed 199, Vāmana). The total divided by 4 is the
twenty-point (viṃśopaka) strength, at most 20. Up to 5 is powerless; up to 10 middling; up to 15 excellent (W1 printed
205, Tājikasāra 76) [S]. W1 also gives a fivefold friendship table (printed 203). Samarasiṃha names the fifth dignity triplicity, not decan
(printed 187); W1 notes the confusion (printed 193, n. 27) [E].

**Friendship scheme (D9)**, W1 2.4, printed 181 to 185 [S]:
- F1, threefold by aspect place: friend 3, 5, 9, 11; neutral 2, 6, 8, 12; enemy 1, 4, 7, 10 (Hillāja);
- F2, fivefold by aspect place: great friend 5, 9; friend 3, 11; neutral 2, 6, 8, 12; enemy 4, 10; great enemy 1, 7 (Tājikamuktāvali);
- F3, by measured aspect;
- F4, constant friends (Tājikasāra 73): Sun, Moon, Mars and Jupiter mutually friends; Mercury, Venus and Saturn mutually friends; the two groups enemies.

W1 leaves the choice to "one's own tradition" (printed 185) [S].

**Recommendation:** F4 (confidence: low). It does not depend on the year's own aspects, so a strength cannot change with the configuration it is
used to judge. The choice is the owner's.

### 8.4 Selection, ties and no result

| Variant | Rule chain | Source |
|---|---|---|
| L1 (Nīlakaṇṭha) | (1) the strongest candidate that aspects the Varsha Lagna; (2) equal strength: the greater aspect; (3) aspect and strength equal, or all weak: the Muntha lord; (4) none aspects: the strongest candidate | W2 ST 1.63 to 1.64, printed 28 to 29 [S] |
| L1a | L1, plus ST 1.65 "some say": with strength equal, the Sun-sign lord by day or the Moon-sign lord by night; and if the Moon is lord, the planet it forms itthaśāla with, or else the Moon's sign lord | W2 ST 1.65, printed 29 [S] |
| L2 (Tājikakaustubha) | Greatest aspect first, then strength, then most claims, then a fixed fallback ladder (Muntha lord, Sun or Moon lord, triplicity ruler, Moon, Moon's itthaśāla partner, ascendant lord) | W1 printed 461 [S] |
| L3 (Balabhadra's verdict) | No candidate aspects: of Yādava's, Tuka's and Gaṇeśa's fallbacks (Muntha lord, Varsha Lagna lord, the candidate that aspected the ascendant sign at birth), the strongest by sixfold strength; if equal, the Muntha lord | W1 printed 463 to 465 [S] |

- **Recommendation:** L1 (confidence: medium). It is the base text, read directly, and it always gives a result. L2 and L3 need sixfold strength
  or nativity aspects that V1 does not compute.
- **Every step is recorded.** The output names the step that decided.
- **The ladder's final line is excluded.** L2 ends "no ruler of the year: death is predicted" (W1 printed 461). It is a prediction, and V1 makes
  none; L1 makes it unreachable.
- **A candidate that is duruḥpha** (W1 printed 469): not applied in V1, because the configuration is out of scope. Recorded.

### 8.5 Worked example (synthetic; strengths assumed, not computed)

**Setup:** day revolution, Varsha Lagna Cancer 12°, natal ascendant Leo, `n = 30` (Muntha Aquarius, s6).

| Candidate | Planet | Position | Aspect to Cancer by place | Strength (assumed) |
|---|---|---|---|---|
| Natal ascendant lord | Sun | Gemini | None (Cancer is the 2nd) | 9.0 |
| Varsha Lagna lord | Moon | Pisces | 5th: yes | 8.2 |
| Muntha lord | Saturn | Libra 12° | 10th: yes | 11.5 |
| Triplicity ruler, Cancer by day (T1) | Venus | Taurus 12° | 3rd: yes | 11.5 |
| Lord of the Sun's sign by day | Mercury | Leo | None (Cancer is the 12th) | 7.0 |

**Step 2 breaks the Saturn and Venus tie on the numeric aspect to Cancer 12°:**
- Saturn: `d = 270`. N1 gives 15; N2 gives `(330 - 270)/2 = 30`.
- Venus: `d = 60`. N1 gives 40; N2 gives 15.

**The year lord is Venus under N1 and Saturn under N2.** This is why D7 is a real decision.

## 9. Sahams

### 9.1 General form

`S = (A - B) + C (mod 360)`, by day; at night `A` and `B` are exchanged where the formula says so. `C` is the Varsha Lagna unless another addend is
named (W1 printed 375, Tājikayogasudhānidhi 11.18) [S]. Keśava's "always add the ascendant" is rejected there.

### 9.2 Add-one rule (D10)

If `C` does not lie on the arc from `B` forward to `A`, add one sign. If it lies on that arc, add nothing (ST 3.5: W2 printed 61, with the
commentary on printed 62; W1 printed 357 to 359) [S].
- "Lies on the arc" is in the zodiacal direction, from the subtrahend's position to the minuend's (W1 printed 359) [S].
- `C` exactly equal to `A` or `B` is not defined by the sources. V1 computes both and reports `BOUNDARY` [A].

### 9.3 The dispute, kept

| Variant | Rule | Source |
|---|---|---|
| H1 (add one) | As s9.2 | Nīlakaṇṭha ST 3.5 (W2, W1); Samarasiṃha as Balabhadra reads him; Tejaḥsiṃha; Vāmana; Tājikamuktāvali 22 (W1 printed 359 to 371) [S] |
| H2 (no add-one) | `S = (A - B) + C` only | Haribhaṭṭa, Keśava, Gaṇeśa (W1 printed 371) [S]; Viśvanātha, as W1 printed 365 n. 15 quotes him [E]; Samarasiṃha's *Manuṣyajātaka* 4.7 reads "from the ascendant and the second" in every witness Gansten saw (printed 365 n. 15) [E] |

- **Witness note:** W2's commentary on 3.5 (printed 62), in the part read, glosses H1 without objecting. Gansten's quotation of Viśvanātha against H1
  was not located in W2. A full reading of W2's chapter 3 commentary is the check (s2.4).
- **Recommendation:** H1 (confidence: medium). It is the base verse as printed in the witness read, with its own commentary. H2 is kept as a variant.
- **Worked example (synthetic):** day, Sun 100° (Cancer 10°), Moon 220° (Scorpio 10°), Varsha Lagna 250° (Sagittarius 10°). Fortune is
  `Moon - Sun + Lagna = 120 + 250 = 370 = 10°`.
  - The lagna is not on the arc from 100° to 220°, so H1 gives 40° (Taurus 10°). H2 gives 10° (Aries 10°).
  - At night with the same positions: `Sun - Moon + Lagna = 240 + 250 = 130°`. The lagna lies on the arc from 220° forward to 100°, so both give
    Leo 10°.
- **Known-answer cases:** W1's own example (printed 359 to 363), by the Saṃjñātantra and Samarasiṃha methods, gives 11s 14° by day and 0s 10° by
  night. That is the first frozen known-answer case.

### 9.4 The fifty sahams of Saṃjñātantra 3.1 to 3.24

Transcribed from W1 printed 373 to 385. `X - Y` means "subtract Y from X". Each line is day / night ("always" where the text does not reverse);
`+ Z` is an addend other than the lagna. A second, independent transcription is required before code (s12.2).

| # | Saham | Formula |
|---|---|---|
| 1 | Puṇya (Fortune) | Moon - Sun / Sun - Moon |
| 2, 3 | Guru (Teacher); Vidyā (Knowledge) | Sun - Moon / Moon - Sun |
| 4 | Yaśas (Renown) | Jupiter - Fortune / Fortune - Jupiter |
| 5 | Mitra (Friends) | Teacher - Fortune / reverse, + Venus |
| 6 | Māhātmya (Greatness) | Fortune - Mars / reverse |
| 7 | Āśā (Hope) | Saturn - Venus / reverse |
| 8 | Sāmarthya (Ability) | Mars - lagna lord / reverse; if Mars is lagna lord, Jupiter - Mars always |
| 9 | Bhrātṛ (Brothers) | Jupiter - Saturn, no reversal stated |
| 10 | Gaurava (Honour) | Jupiter - Moon + Sun / Jupiter - Sun + Moon |
| 11, 12 | Rājya (Dominion); Pitṛ (Father) | Saturn - Sun / reverse |
| 13, 16 | Mātṛ (Mother); Jala (Water) | Moon - Venus / reverse |
| 14 | Putra (Children) | Jupiter - Moon, always |
| 15 | Jīvita (Life) | Saturn - Jupiter / reverse |
| 17 | Karma (Work) | Mars - Mercury / reverse |
| 18 | Roga (Illness) | Lagna - Moon, always |
| 19 | Manmatha (Desire) | Moon - lagna lord / reverse; if the Moon is lagna lord, Sun - Moon always |
| 20, 21 | Kali (Strife); Kṣamā (Forbearance) | Jupiter - Mars / reverse |
| 22 | Śāstra (Instruction) | Jupiter - Saturn / reverse, + Mercury |
| 23 | Bandhu (Kinsmen) | Mercury - Moon, always |
| 24 | Bhṛtya (Serfs) | Moon - Mercury / Mercury - Moon (the verse; W1's gloss at printed 379 reads the night form the other way; transcription point) |
| 25 | Mṛtyu (Death) | 8th house - Moon, + Saturn, always |
| 26 | Deśāntara (Foreign countries) | 9th house - lord of the 9th, always |
| 27 | Artha (Wealth) | 2nd house - lord of the 2nd, always (Keśava's reversal rejected, printed 381) |
| 28 | Paradāra (Others' wives) | Venus - Sun, always |
| 29 | Anyakarma (Others' work) | Moon - Saturn / reverse |
| 30 | Vaṇij (Trade) | Moon - Mercury, always |
| 31 | Kāryasiddhi (Success) | Saturn - Sun + lord of the Sun's sign / Saturn - Moon + lord of the Moon's sign |
| 32 | Vivāha (Marriage) | Venus - Saturn, always |
| 33 | Prasava (Birth) | Jupiter - Mercury / reverse |
| 34 | Santāpa (Affliction) | Saturn - Moon, + 6th house, always |
| 35 | Śraddhā (Faith) | Venus - Mars, always |
| 36 | Prīti (Love) | Knowledge - Fortune, always |
| 37, 38 | Bala (Force); Tanu (Body) | as Renown |
| 39 | Jāḍya (Dullness) | Mars - Saturn / reverse, + Mercury |
| 40 | Vyāpāra (Occupation) | Mars - Mercury, always |
| 41 | Jalapatana (Falling into water) | Saturn - Moon / reverse |
| 42 | Śatru (Enemy) | Mars - Saturn / reverse |
| 43 | Śaurya (Valour) | Fortune - Mars / reverse (the same as Greatness) |
| 44 | Upāya (Means) | Sun - Jupiter / reverse |
| 45 | Dāridrya (Poverty) | Fortune - Mercury / reverse, + Mercury |
| 46 | Mahattā (Dignity) | Sun's exaltation (Aries 10°) - Sun / Moon's exaltation (Taurus 3°) - Moon |
| 47 | Jalapatha (Travel by water) | Cancer 15° - Saturn / reverse |
| 48 | Bandhana (Imprisonment) | Fortune - Saturn / reverse |
| 49 | Duhitṛ (Daughters) | Venus - Moon, always |
| 50 | Aśva (Horses) | Fortune - Sun / reverse, + 11th house |

**Scope (D11).**
- **Recommendation:** V1 = the 45 that need no house cusp (confidence: medium). Sahams 25, 26, 27, 34 and 50 need a house position, and wait for D3.
- **Not in V1:** the further twenty-five (Yādava, Tājikamuktāvali, Hillāja; W1 printed 385 to 387) and the sahams of planets and houses (printed 391),
  some of which W1 itself calls corrupt (printed 391, n. 40).
- The add-one rule applies with the formula's own addend as the reference point (W1 printed 373, 379) [S].

## 10. Mudda dasha and the other period systems

### 10.1 Which system is "Mudda"

- W1 calls the Gaurī school's nakshatra periods mudda (7.9, printed 841 to 847: "another name for this same type of period is a mudda period")
  [S], with a book on muddas for the subperiods.
- W5's year periods (printed 27 to 28) are by deducted degrees (pātyāṃśa), a different system.
- Q8 s9 asks for "Mudda dasha as a new dasha system".

**Recommendation:** V1 = Gaurī mudda as W1 gives it (confidence: medium-high). The deducted-degree system is recorded as a later, separate
variant (s10.4).

### 10.2 Definition (Gaurī mudda, W1 printed 841 to 847)

- **Lords and order:** Sun, Moon, Mars, Rāhu, Jupiter, Saturn, Mercury, Ketu, Venus. Each rules three nakshatras, beginning with Kṛttikā.
- **Lengths:** 18, 30, 21, 54, 48, 57, 51, 21, 60 "days", 360 in all. These are the Vimśottarī years times three [A, arithmetic].
- **Year lord** [S]: Miśra's rule. With `N` the natal Moon's nakshatra (Aśvinī = 1), the first lord of year `n` is number `((n + N - 2) mod 9)` in
  the order above, where remainder 0 means Venus (W1 printed 845).
  - It agrees with W1's example: Rohiṇī (`N = 4`) gives the Moon in the first year (`n = 0`) and Venus in the eighth (`n = 7`).
- **Within the year** [S]:
  - the first lord's period is split by the natal Moon's elapsed and remaining part of its nakshatra;
  - the remaining part comes first, then the other eight lords in order;
  - the elapsed part comes last, so the year sums to 360 (W1 printed 843 to 845, example).
- **Subperiods** [S]: within a period of length `L`, each lord in order from the period's own gets `L * m / 60`, with `m` = Sun 4, Moon 8, Mars 5,
  Rāhu 7, Jupiter 10, Saturn 6, Mercury 9, Ketu 5, Venus 6 (W1 printed 845, the table on printed 847).
  - The multipliers sum to 60, so the subperiods sum to their period exactly.
  - They are not proportional to the periods (printed 845, n. 90) [E].

**Worked example (synthetic).** The natal Moon is in Rohiṇī (`N = 4`), a quarter of the way through it by the rule of D13, and `n = 10`.
- **First lord:** `(10 + 4 - 2) mod 9 = 3`, Mars.
- **The year's periods:**

| Lord | Mars (remaining) | Rāhu | Jupiter | Saturn | Mercury | Ketu | Venus | Sun | Moon | Mars (elapsed) |
|---|---|---|---|---|---|---|---|---|---|---|
| Days | 15.75 | 54 | 48 | 57 | 51 | 21 | 60 | 18 | 30 | 5.25 |

  They sum to 360.
- **Subperiods of the 21-day Mars period:** Mars 1.75, Rāhu 2.45, Jupiter 3.5, Saturn 2.1, Mercury 3.15, Ketu 1.75, Venus 2.1, Sun 1.4,
  Moon 2.8, summing to 21. They equal W1's table (printed 847: Mars 1;45, Rāhu 2;27). Under Y1, each boundary falls when the true Sun has moved
  the cumulative number of degrees from `SR(n)`.

### 10.3 Variants

| Id | Question | Options | Recommendation |
|---|---|---|---|
| D12 | Year scale: what a "day" is | Y1: one degree of the true Sun's motion from `SR(n)`. A period ends when the Sun has moved its cumulative days, which is W1 7.1's framework (printed 751) [S], so the year closes exactly at `SR(n + 1)`. Y2: civil days scaled by `(SR(n+1) - SR(n)) / 360`, which also closes the year [A]. Y3: 360 civil days, which leaves a gap before the next return [A]. Y4: 365;15,31,30 days (W1 printed 747; W5's 365 d 6 h 12 m 36 s) | **Y1** (confidence: medium): the source frame, and exact closure on the certified next return. Y2 differs from Y1 because the Sun's speed is not constant. The size of that difference is measured in P5, not assumed |
| D13 | Seed fraction | TF: elapsed time in the nakshatra, as W1's ghaṭīs (printed 843 to 845) [S]. AF: elapsed arc, the certified `seed_elapsed_fraction` (`ADR-0073`) [A] | **TF** (confidence: low-medium), the source's rule; it needs the certified crossing kernel for the Moon's nakshatra entry and exit. AF is simpler; the owner decides |
| D14 | Subperiods | G: the Gaurī multipliers [S]. P: Vimśottarī-proportional [U] | **G** (only witnessed form) |
| D15 | Depth | 2 levels (period, subperiod). A third level "by the same method" (Tājikayogasudhānidhi, for another system) is not claimed | **2** |

### 10.4 Recorded, not in V1

**Deducted-degree periods (pātyāṃśa)** (W1 7.1 to 7.2, printed 743 to 777, quoting Varṣatantra 17.1 to 3; W5 printed 27 to 29):
- the seven planets and the ascendant are ordered by degrees within their signs;
- each period is proportional to the difference from the previous entry;
- the year is 360 solar days or the constant year;
- equal degrees, signs included or not, and Yādava's house-based order are open (printed 745 to 777).

**Not in V1 either:** tāsīra, hour, haddā, natural, Balarāma (W1 7.3 to 7.6, 7.10), and W1 7.11's rule for choosing among systems by strength
(printed 879).

### 10.5 Dasha Roadmap s4 disposition for Mudda

| Item | Disposition |
|---|---|
| Seeding | The natal Moon's nakshatra from the certified classifier, with the `[start, end)` ownership of `ADR-0071` and its disclosure field. Year lord by Miśra's rule, gated against stepping by one lord a year |
| Hierarchy | Exact rational arithmetic (fractions of 360 and 60). Periods sum to the year and subperiods to their period with Fraction equality, as Vimśottarī's gate 1 |
| Boundaries in time | `[start, end)` for every period and subperiod, and an explicit membership function from the start. The year's last period ends at `SR(n + 1)`, owned by the next year |
| Calendar, time zone | No civil date (`ADR-0063`); Julian Day UT only. Time zones are resolved upstream (Tier-0), and nothing in the dasha layer reads local time |
| Boundary sensitivity | The seed's distance to the nakshatra boundary, in arcseconds (`ADR-0073` form), and `UNSTABLE` when the birth-time interval crosses it |
| Independence | An independent validator importing nothing from `engine`; W1's own examples as known answers (printed 749 to 751, 843 to 847); a protected synthetic holdout |
| Range | That of `SOLAR_RETURN_V1`: 1900 to 2100, `n` 1 to 119 |
| H-04 | The depth claimed (2) is the depth gated |
| H-05 | A frozen hermetic baseline of period instants. A mutated seed or year-lord anchor must fail it |
| H-06 | A profile allow-list. The multipliers and lengths are integers and the year scale is an enumerated choice, never a float |
| H-07 | The seed-boundary distance is measured to the owning nakshatra's boundary. Sign boundaries do not enter the seed |
| H-08 | The certified classifier's convention is used and disclosed, not a second copy of it |
| M-02 analogue | The holdout includes root-found births with the Moon near a nakshatra boundary |

## 11. Parent binding, evidence graph and path reduction (requirement c)

### 11.1 Persisted parent binding (D16)

**What H0 holds today.** `OriginMoment` holds a local date-time string, a time zone and its source, a place and a free-text `precision`.
`ChartCandidate` adds an origin certainty. `ParentLink` (shape B) holds the parent entity, the parent chart label and a derivation string.
H0 records no revision or profile in the link, no parent identity and no numeric uncertainty (`DP-044` s3). This paper changes none of it.

**Proposed for P1 (additive; H0's files, semantics and certification unchanged):** a `ParentBinding` record in VARSHAPHAL's own append-only
binding store, written **before** any annual issuance.

| Field | Content |
|---|---|
| H0 reference | Entity, revision and chart label, each confirmed by a checked H0 read when the binding is written. The entity must be a root subject (no `ParentLink`) in V1 |
| Profile | The parent profile (`PARASHARI_LAHIRI`) |
| Expected parent identity | The `NatalParent` identity that `natal_parent()` computes from that chart's origin at that revision |
| Half-width | Seconds, from a mapping table of H0 `precision` texts frozen in P1's design ADR. A precision text not in the table is refused, never guessed |
| Origin certainty | Copied from the `ChartCandidate`, never upgraded |
| Identity | SHA-256 of the typed content of the fields above |

**Rules:**
- **One binding per H0 reference and profile.** A second binding for the same reference with any other content is refused, so a parent cannot
  be resealed under an existing reference.
- **No update or delete.** The store offers no operation that changes or removes a record. A record changed outside the store no longer matches
  its own identity, and every read refuses it.
- **No request-time substitution.** Annual issuance takes the binding identifier only (s4.1). It accepts no parent, place, half-width or
  certainty, so none can be swapped in and no uncertainty can be narrowed. V1 offers no widening either.
- **Verification at every issuance.** The bound H0 chart is read again, the parent recomputed and its identity compared with the stored
  expected identity. A changed H0 record, kernel or profile gives a mismatch and a refusal. No signing is added. The identity is integrity
  against a held record, not authentication (`ADR-0148` s11).
- **Chart-level lineage is held by the binding.** H0's `ParentLink` is subject-level and names no revision, so V1 does not rely on it for
  annual lineage.

**The whole-second gap, and the derived moment.** H0's certified origin reader admits whole-second local times only (`ADR-0148` s10.2).
- **Natal side, D18(b):** P1 binds only natal origins the certified reader admits. The limit is declared before the holdout is drawn, so it is a
  declared domain, not a fitted one. Extending the reader, option (a), would be a separate H0 change with its own authorization.
- **Annual side:** the limit applies only to natal births, not to the derived moment. `SR(n)` and `SR(n + 1)` are kept in the `AnnualBase`
  record as Julian Day UT binary64 values, exactly as `SOLAR_RETURN_V1` returns them. They are never rounded, never written as an H0
  `OriginMoment` and never read back through H0's reader. V1 creates no H0 shape-B entity for the annual moment. A later phase that needs one
  would need an explicitly authorized, additive H0 storage contract for sub-second derived moments, decided then.

**R1 falsification tests.** Each case below must be refused, except the positive control.
- **Positive control:** an unchanged binding issues the base record, and a reissue is byte-identical.
- **Binding issuance:**
  - an unknown entity, revision or chart label;
  - an entity that has a `ParentLink`;
  - a precision text not in the table;
  - an origin outside the whole-second domain;
  - a profile not allowed;
  - a second binding for the same reference with another identity or half-width;
  - a stored half-width below the table's value.
- **Annual issuance:**
  - an unknown binding identifier;
  - a binding row altered in a test store (identity mismatch);
  - a bound H0 revision row altered in a test store, so the recomputed parent differs;
  - another entity's binding presented with this entity's chart;
  - a call that supplies a parent, place, half-width or certainty. The public signature has no such parameter, checked as `ADR-0148`'s
    gate A checks `solar_return`.
- **Correction:** after H0 revision 2 is appended, the revision-1 binding still verifies against revision 1. A base record for revision 2
  needs a new binding.

### 11.2 Derived evidence graph

- **The base record's lineage:** its binding, and through it the H0 entity, revision and chart, and `SOLAR_RETURN_V1`'s certified result.
- **Each component record's lineage:** its base identity, its rule and its profile (AT11).
- **No path to other systems.** The annual record is a derived moment (H0 s3, shape B in concept), never a new origin. In V1 it is held in
  VARSHAPHAL's stores, not as an H0 subject (s11.1).

### 11.3 Annual validity, timing and uncertainty

- **Validity:** each annual output is valid on `[SR(n), SR(n + 1))`, with both boundary intervals (s4.5). It is timed, unlike untimed natal
  evidence (H4 s13), and it is not a prediction: V1 issues no claim about events.
- **Uncertainty:** inherited from the natal record through the binding's half-width, and carried unchanged on one joint partition (s4.5). Annual
  outputs add no independent uncertainty source.

### 11.4 Path reduction (R7), structurally, without reopening CONVERGENCE V1

**What the certified code allows today** (read at `9ab7a52`):
- **`converge()`** refuses items outside one entity and one chart label (`result.py`, `require_scope`). The compatible claims are untimed natal
  only, so no annual item can enter a V1 reading.
- **The evidence store** refuses an item whose chart label is not a chart of its entity at its revision. An annual chart is not a chart of the
  native, so E1 as first drafted cannot be stored with existing checked records. (In that draft, an annual item named the native and used the
  annual chart as its chart.)
- **The independence count.** `dependencies.support_units` builds units from checked evidence reads, and `independence.compute` takes units and
  a cut. `unit_origin` is `entity:<ENT>` at either cut; `item_dependencies` adds the shared origin `origin:entity:<ENT>` at the chart cut only.
  Two units are independent only with different systems, different origins and disjoint, complete dependency sets. A changed label alone does
  not show two paths: unknown factors, a single system or a recorded link still prevent it.

**P1's R7 uses the structural API only.** It writes no annual evidence item and makes no claim. It registers no rule, adds no
`ProducingSystem` member (D17 stays deferred) and changes no natal result scope.
- **Natal units** come from `support_units` on a synthetic evidence store. Their items follow the existing synthetic natal pattern of the
  CONVERGENCE V1 tests (data class synthetic, existing registered rules).
- **Annual units** come from a P1 lineage resolver given an `AnnualBase` identity. It loads the base record, its binding and the bound H0
  chart by checked reads, verifies the binding as in s11.1, and returns a `SupportUnit`:
  - origin `entity:<bound ENT>`;
  - factor-cut dependencies: the base record's output keys (`varsha:<base identity>:<field>`);
  - chart cut: those keys plus `origin:entity:<bound ENT>`;
  - the system string is a fixture label, persisted nowhere.

  The origin is resolved from checked records, never taken from a supplied label. Where the resolver cannot resolve, it refuses.

**The fixture:**

| Node | Content |
|---|---|
| `ENT-A`, `ENT-B` | Two synthetic root natives in a test H0 store, each with one natal chart (`A1`, `B1`) at revision 1, with whole-second origins |
| `BND-A`, `BND-B` | Their bindings |
| `VAR-A`, `VAR-B` | Base records for `n = 30` from `BND-A` and `BND-B` |
| `EVD-1` | One synthetic, factor-complete natal item on `ENT-A`, chart `A1`, under a natal system, polarity support |

Edges: `VAR-A -> BND-A -> (ENT-A, 1, A1)`; `VAR-B -> BND-B -> (ENT-B, 1, B1)`; `EVD-1 -> (ENT-A, 1, A1)`. Every annual unit takes
`EVD-1`'s polarity (one side). Its system label differs from `EVD-1`'s unless a case states otherwise.

**Figures by case.** S is `separation`, I is `independence` and Pair is the pair class.

| Case | Units | Factor cut: S, I, Pair | Chart cut: S, I, Pair | Cause asserted |
|---|---|---|---|---|
| C1 reduction | `EVD-1`; resolver(`VAR-A`) | 2, **1**, UNKNOWN | **1**, **1**, SHARED | Factor cut: the same origin `entity:ENT-A`, with disjoint sets. Chart cut: the common key `origin:entity:ENT-A` |
| C2 fresh-root positive control | `EVD-1`; resolver(`VAR-B`) | 2, 2, INDEPENDENT | 2, 2, INDEPENDENT | Different systems, different origins, disjoint complete sets |
| C3 system control | `EVD-1`; resolver(`VAR-B`) with `EVD-1`'s system label | 2, 1, UNKNOWN | 2, 1, UNKNOWN | The same system only. It shows that C1's reduction is not caused by the system |
| C4 incomplete control | `EVD-1`; resolver(`VAR-B`) with dependencies withheld | 1, 1, UNKNOWN; 1 unavailable | the same | Unestablished, never counted as a reduction |

**Lineage controls.** Each case must be refused by the resolver or the harness, so the same entity label cannot stand in for proven lineage.
- **L-a:** a base record whose binding is missing from the binding store.
- **L-b:** `BND-A` carrying the expected identity of `ENT-B`'s parent (identity mismatch).
- **L-c:** a binding naming a chart label that is not a chart of `ENT-A` at revision 1, or a revision that does not exist.
- **L-d:** a unit hand-built with origin `entity:ENT-A` and no base record behind it. The harness admits an annual unit only if its origin
  and dependency keys equal resolver(base identity)'s, so a label alone gives nothing. The only variations it admits are C3's system label and
  C4's withheld dependencies, and both can only lower a count.
- **L-e:** resolver(`VAR-A`) relabelled with a fresh origin `entity:ENT-Z` (the first draft's negative control). It is refused because it
  differs from the resolver's output; it is not counted as 2.
- **L-f:** a binding to a subject that has a `ParentLink` (s11.1).

C1's reduction exists only through the derived link `VAR-A -> BND-A -> ENT-A`: L-a to L-c remove or corrupt that link, and each is refused.

**Later admission of annual evidence (D20, deferred).** Annual evidence items are out of V1. If a later phase admits them, the smallest additive
design found is a derived-chart reference in the evidence store: an item on the native may name an `AnnualBase` identity as its chart, checked
against the binding store, with natal items, `require_scope`, `unit_origin` and the CONVERGENCE files unchanged. It touches the certified
evidence store, so it needs its own authorization and recertification. E2 (a new derived entity, with `unit_origin` following parent links)
changes CONVERGENCE V1 and is not recommended. Nothing in P1 depends on D20.

**What this does not claim:** that natal and annual evidence are statistically dependent or independent by any measured amount, or any
correlation. It is a structural count only (`ADR-0147` s1). Whether R7 meets Q8 s9's exit wording is the CEO's and the owner's call at exit
(s12.5).

## 12. Certification plan (requirement d)

### 12.1 Capabilities, gates and dependencies (working names; one certificate each)

| Capability | Depends on | Gates (each measurable, each with a negative control) |
|---|---|---|
| `VARSHA_RECORD_V1` (binding, base record, Varsha Lagna, day or night, Muntha, stability, lineage) | `SOLAR_RETURN_V1`, Tier-0, H0 (read only) | R1 the binding and its falsification tests (s11.1); R2 ascendant equal to the certified Tier-0 routine at `SR(n)`, and to `swetest` on the Linux tier; R3 Muntha by an independent formula, all 12 × 12 sign and year cases; R4 day or night against DN1 at the annual ascendant, including a horizon crossing inside one sign; R5 the s4.5 partition against an independent validator: (i) Muntha `UNSTABLE` with the Varsha Lagna `STABLE`, and the reverse; (ii) a day or night change inside one sign of the Sun; (iii) an instant inside a return boundary interval `UNRESOLVED`; (iv) a failed rate or monotonicity property gives `UNKNOWN`, never `STABLE`; (v) no combination reported across cells; (vi) mutants that examine only interval ends, or only sign and nakshatra crossings, killed; R6 immutability, byte-identical reissue, and a base identity unchanged by any component; R7 path reduction, cases C1 to C4 and controls L-a to L-f (s11.4) |
| `TAJIKA_DIGNITY_V1` (rulers, exaltations, triplicities, haddā, decans, ninth-parts, pañcavargī) | none | G1 every table equal across two independent transcriptions; G2 decans differ from the Parashari drekkana wherever the tables differ (isolation control); G3 viṃśopaka equal to W1's worked statements (for example the Sun in Aries 17;30 and in Leo 16, printed 205, under the scheme W1 uses there) |
| `TAJIKA_ASPECT_V1` (places, numeric value, orbs, itthaśāla, īsarāpha) | `VARSHA_RECORD_V1` (base) | A1 the numeric method against an independent implementation over a dense grid of `d`; A2 W1's tables (printed 173 to 179) and its itthaśāla example (1;20, printed 271) as known answers; A3 orb membership at the orb ± one ULP; A4 retrograde and station rules; A5 isolation: no import of `PARASHARI_DRISHTI_V1`, and Parashari drishti values in its place rejected |
| `VARSHESH_V1` | `VARSHA_RECORD_V1`, `TAJIKA_DIGNITY_V1` (strength, triplicity D19, friendship D9), `TAJIKA_ASPECT_V1` | V1 the chain of D8 over a synthetic set reaching every step, each step's case asserted; V2 candidate multiplicity; V3 no-aspect and all-weak paths; V4 "death" never produced |
| `SAHAM_V1` | `VARSHA_RECORD_V1`, `TAJIKA_DIGNITY_V1` (lords) | S1 every formula against the second transcription and an independent evaluator; S2 W1's Fortune examples (printed 359 to 363) as known answers; S3 add-one boundary: `C` at `A`, at `B` and one ULP either side; S4 day and night exchange |
| `MUDDA_DASHA_V1` | `VARSHA_RECORD_V1`, the certified nakshatra classifier, `SOLAR_RETURN_V1` for `SR(n + 1)` | M1 exact sums; M2 Miśra's year lord equal to stepping; M3 W1's examples (printed 843 to 847 table, every cell) as known answers; M4 the year closes at `SR(n + 1)` (Y1 or Y2); M5 seed near nakshatra boundaries (root-found); M6 hermetic baseline (H-05); M7 membership `[start, end)` at every boundary |

**For every capability:**
- design ADR and holdout seed frozen before code (the `ADR-0148` pattern), with the open items of s13 decided there;
- its decision surfaces listed, and enclosure proved on the s4.5 partition or reported `UNKNOWN`;
- output as a component record linked to its base (s4.2), never an edit of the base;
- an independent validator importing nothing from `engine`;
- a named mutation audit, all killed and any equivalent stated;
- pytest with no skip;
- CI 4/4;
- every prior certifier, validator, drift and C2 to C4 gate equal;
- `SOLAR_RETURN_V1`, the kernel and the CONVERGENCE files byte-identical.

### 12.2 Independent transcription

Every table and formula list (s7.1 to 7.3, s7.5, s9.4, s10.2) is transcribed twice. Claude reading twice guards against misreading, not
against a shared misunderstanding (`ADR-0148` s9 disclosure). The second transcription is eligible Codex support under the CEO (`ADR-0145`) when
an interface exists, or the CEO's own check at the checkpoint. The transcription is the gated artifact, never edited after the freeze.

### 12.3 Protected synthetic holdout and negative controls

- **Holdout:** a seed frozen in each design ADR before code, generating synthetic births inside the domain (`n` spread over 1 to 119; latitudes
  where the ascendant is computable; some near sign, nakshatra and horizon boundaries, root-found). Expected values come only from the independent
  validator after the freeze, and the holdout is used once.
- **No real or book chart is used.** Printed example charts in W5 may be of real people, and are not admitted without an owner decision.
- **Negative controls that must be rejected:**
  - the constant-year chart in place of the true return;
  - current place in place of birthplace;
  - Parashari drishti or drekkana in place of the Tajika tables;
  - the other numeric aspect method;
  - O4 orbs;
  - T2 in place of T1;
  - no add-one in place of add-one (or the reverse);
  - Vimśottarī-proportional subperiods;
  - 360 civil days;
  - an arc seed in place of a time seed (or the reverse);
  - a resealed or substituted parent, or a narrowed half-width (s11.1);
  - a hand-built or relabelled annual unit (s11.4, L-d and L-e);
  - stability judged at the interval ends only (s4.5).

### 12.4 Boundary cases (each a gated case)

- Varsha Lagna at a sign cusp ± ULP.
- Sun exactly on the annual ascendant or descendant, and a horizon crossing inside the return interval within one sign.
- Natal ascendant at a sign cusp inside the natal interval (Muntha `UNSTABLE`, Varsha Lagna `STABLE`).
- An instant inside a return boundary interval.
- Two planets at equal longitude.
- `d` exactly at a sign boundary for N1, N2 and N3.
- Distance exactly equal to an orb.
- Relative speed zero.
- Saham addend equal to `A` or `B`.
- `n` a multiple of 12.
- Mudda seed at a nakshatra boundary ± ULP.
- A period boundary instant.
- `n` = 1 and 119.
- 29 February births.
- Latitudes where the ascendant fails.

### 12.5 Q8 checkpoints

- **Entry:** CEO approval and the owner's decision D1, on the bounded architecture (s3, s4, s11 to s13), with P1's decisions (s14, first
  table). Source conventions that belong to later packages do not block entry or P1.
- **Per package:** its own authorization and decisions (s14, second table), its design ADR freezing the open items of s13, a CEO checkpoint at
  its certificate, then owner ratification.
- **Exit:** every component certified, and R7's path-reduction test passing with its negative control.

## 13. Implementation sequence

Bounded and dependency-ordered. Each package is a separate authorization and checkpoint.

| Package | Content | Depends on | Decisions at its authorization | Still open, fixed at its pre-code freeze |
|---|---|---|---|---|
| P1 | `VARSHA_RECORD_V1`: binding (D16), base record, Varsha Lagna, day or night, Muntha, stability partition, R7 | `SOLAR_RETURN_V1`, Tier-0, H0 (read only) | D2 to D6, D16, D18 | The precision-to-half-width table; per surface, the bracketing method and its rate bound or monotonicity property; the holdout seed |
| P2 | `TAJIKA_DIGNITY_V1` | none | D9, D19 | The two transcriptions; the viṃśopaka scheme G3 uses |
| P3 | `TAJIKA_ASPECT_V1` | P1 | D7, D8 (orbs) | The chosen numeric method's exact angular geometry at sign boundaries; orb membership at equality; the relative-speed threshold for `NO_RESULT`; its decision surfaces |
| P4 | `VARSHESH_V1` | P1, P2 (strength, triplicity, friendship), P3 | D8 (chain) | L1's open case: no candidate aspects and the strongest are tied; the "all weak" threshold; its decision surfaces |
| P5 | `MUDDA_DASHA_V1` | P1 | D12 to D15 | The boundary solver for the chosen year scale; for TF, the Moon's nakshatra entry and exit found by a certified crossing kernel, or `UNKNOWN`; its decision surfaces |
| P6 | `SAHAM_V1` | P1, P2 (sign lords) | D10, D11 | The add-one comparison at equality; its decision surfaces |

**Nothing in s7 to s10 is frozen.** Those sections record the source rules and their variants. Each component's formulas, tie rules and
no-result rules are frozen only in its own design ADR, with the open items above stated there as pending choices.

P5 and P6 do not depend on P3 or P4 and could run beside them. **Recommended first package: P1** (confidence: high). Every later component
needs its record, lineage and uncertainty partition, and it carries Q8's exit test.

## 14. Consolidated owner decisions

None is decided here. Each is taken separately; approving the paper does not approve a component. **The owner is not asked to decide all of
them before P1.**

**Now: entry and P1**

| # | Decision | Options | Recommendation (confidence) |
|---|---|---|---|
| D1 | VARSHAPHAL entry on this paper's bounded architecture (s3, s4, s11 to s13). Later packages' conventions are decided at their own authorization | Enter; amend; defer | Enter after the CEO audit (medium) |
| D2 | Varsha place | P1 birthplace; P2 current place (not witnessed) | P1 (high) |
| D3 | Houses | Sign houses only; add quadrant cusps | Sign houses only in V1 (medium-high) |
| D4 | Day or night | DN1 ecliptic hemisphere; DN2 certified sunrise and sunset | DN1, as a proposed ACE convention; no witness read defines it (medium) |
| D5 | Muntha | M1 sign; M2 with degree | M1 (high) |
| D6 | Range | `n` 1 to 119 | Yes (high) |
| D16 | Persisted parent binding | A `ParentBinding` in VARSHAPHAL's append-only store, written before issuance, with the half-width policy; H0 unchanged (s11.1) | Yes (high) |
| D17 | Tajika as a `ProducingSystem` member | Now; later with evidence admission | Defer (medium) |
| D18 | R7 design and the whole-second gap | Annual units take the native's origin from the verified binding, by the structural API (s11.4). Natal origins: declared whole-second domain (b), or the reader extended (a) | Structural R7 (high); (b) (medium) |

**At each package's authorization, not now**

| # | Package | Decision | Options | Recommendation (confidence) |
|---|---|---|---|---|
| D7 | P3 | Numeric aspect method | N1; N2; N3 (Vāmana or Samarasiṃha ratios) | Owner's choice; if asked, N3 with Samarasiṃha's ratios (low) |
| D8 | P3, P4 | Orbs and year-lord chain | O1 with O2; O3. Chain L1; L1a; L2; L3 | O1 with O2 (medium); L1 (medium) |
| D9 | P2 | Friendship for strength | F1; F2; F3; F4 | F4 (low) |
| D10 | P6 | Saham add-one | H1; H2 | H1 (medium) |
| D11 | P6 | Saham scope | 45 of the 50; all 50 with D3; the 75 | The 45 (medium) |
| D12 | P5 | Mudda year scale | Y1; Y2; Y3; Y4 | Y1 (medium) |
| D13 | P5 | Mudda seed fraction | TF; AF | TF (low-medium) |
| D14 | P5 | Mudda subperiods | G; P | G (high: only witnessed) |
| D15 | P5 | Mudda depth | 2; 3 | 2 (high) |
| D19 | P2 | Triplicity table | T1; T2 | T1 (medium-high) |
| D20 | Later evidence admission, with D17 | Route for annual evidence items | Additive derived-chart reference in the evidence store; E2; none | Decide when evidence admission is proposed; E2 not recommended |

## 15. Nonclaims and what is not authorized

- **Nonclaims:** no annual chart, year lord, aspect, saham or period is computed or certified by this paper. Its numbers illustrate rules and
  were worked by hand from invented positions, or are the witnesses' own. No reading here is evidence of predictive validity. No genuine
  claim, real record, prediction or confidence is involved. `DP-040` and the legacy `returns()` overclaim stay open.
- **Not authorized:** implementation, calculations, tests, production schemas, certifications, registered rules, phase entry, merge, real data,
  roadmap change, acquisition, external contact, scratch deletion.

## 16. Change history

| Version | Date | Change |
|---|---|---|
| 1.0.0 | 2026-12-04 | Created under `ADR-0149` from the owner authorization in PR #78 comment `7401640849`. |
| 1.1.0 | 2026-12-04 | CEO HOLD H1 to H3 (PR #79 comment `7404478721`). H1: binding, authoritative half-width, P1 boundary strategy and annual instants (s4.1, s4.5, s11.1, s11.3, R1, R5). H2: structural R7 fixture and lineage controls (s11.4). H3: base and component records, package dependencies and decisions by package (s4.2, s4.3, s12.5, s13, s14). Source work (s2, s5 to s10) and component scope unchanged. |
