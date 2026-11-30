<!--
Document status header - keep current on every edit.
-->
| Field | Value |
|---|---|
| Status | **COMPLETED from the owner's recorded confirmations only: the s5.1 exchange and the owner's P1 (`ADR-0136` s8).** Verifier details the owner did not supply read "Not recorded" (P6). **S2-3 is recorded met for these twelve records in `ADR-0136` s10**, by human-review attestation, after its amended requirements were demonstrated. |
| Version | 0.4.0 |
| Owner | Project Owner (`ADR-0051` D4) |
| Last updated | 2026-11-29 |
| Review cadence | On each verifier entry, and on any change to a witness, a locator or a sourced record |

# S2-3 human-verification worksheet: RUL 5 to 10, all twelve variants

## 1. Purpose and limits

S2-3 (`ADR-0132` s1) reads: "Named non-Claude verifier independently checks transcription, conditions, polarity and
interpretation." This worksheet lets that verifier check each of the twelve published sourced records against the two pinned
witnesses and record the result. It covers exactly the records of the sourced publication pinned at
`e5a9bfbc87d402391c31d24fcfad7c8b2db96d201e7dad1a15e9ffea175c4f91` (see s6 for the binding).

- It is prepared by Claude, which is not the verifier. Everything below that describes the sources is an earlier AI reading
  (`docs/INTERPRETATION_SOURCE_WITNESSES.md`), to be checked, not relied on.
- Filling it in does not meet S2-3. Whether S2-3 is met is decided separately by the owner, in a decision entry, after
  CEO review.
- It changes no rule. A disagreement is recorded here; any correction would be a new rule version under separate
  authorization, never an edit of a published record.
- No genuine rule enters evidence on the strength of this worksheet. Projection needs its own authorization.
- **This repository is public.** Record findings in your own words. Do not copy into this file the Sanskrit of either
  edition, Sharma's English translation or notes, Jha's Hindi commentary, or any page image (`ADR-0132` s2). If you
  make your own transcription, keep it outside the repository; you may record its SHA-256 in s5.

## 2. The two witnesses

| | W1 | W2 |
|---|---|---|
| Edition | Girish Chand Sharma; Sagar Publications; first published 1994, reprint 1999 | Pt. Devachandra Jha; Kashi Sanskrit Series 220, Chaukhamba Sanskrit Sansthan, third edition 1982 |
| Work | Brihat Parasara Hora Sastra, Volume I | Brihat Parashara Hora Shastra, Sudha commentary |
| Source id | `W1-BPHS-Sharma-1999` (variant `sharma-1999`) | `W2-BPHS-Jha-1982` (variant `jha-1982`) |
| SHA-256 | `3c63c1a22d5fec46624dd0f865e4cf35c2ac63e61b84485622f81b4a8175c3af` | `60f2407c3e924b3052ff2f92f912ad6c1c859eb9e9b9de9550d59664e4f8f54e` |
| MD5 / SHA-1 | `2d37b3221c64b27251628644ff7664bd` / `58b8beb331e72a411cdc61ac7f6934c24b3103f1` | `5b86f2c94fdc7d12c6c16165870f9a1c` / `86d9104e728ade424e714dc1d92b5685a9fc0420` |
| File size | 20,110,607 bytes; 657 PDF pages | 265,235,238 bytes; 710 PDF pages |
| Chapter | 26 (house-lord effects) | 25 (house-lord effects) |
| PDF page | printed page + 8 | printed page + 32 |
| Verses 109 to 113 | printed pages 325 (109, 110) and 326 (111 to 113); PDF pages 333 and 334 | printed page 136; PDF page 168 |

**Confirm your copy before reading.** Compute its SHA-256 and compare it with the table: in PowerShell
`Get-FileHash <file> -Algorithm SHA256`; in Command Prompt `certutil -hashfile <file> SHA256`; on Linux or macOS
`sha256sum <file>`. A copy with any other hash is a different witness and must not be used for this worksheet. Go to
the **PDF page** (the viewer's page number), not the printed page number. Where to obtain each file is given to the owner
outside this repository, because both are scans of modern editions.

The chapter numbers differ between the editions (26 and 25); the verse numbers agree. Each locator below names its
edition.

## 3. How ACE reads every record

All twelve records have the same machine reading (`ADR-0133` D3; `PARASHARI_HOUSE_LORD_V1`). Check it once, in s4.6.

- Chart: the natal D1 chart, sidereal, Lahiri ayanamsa.
- Houses: whole-sign, counted from the Lagna's sign (the Lagna's sign is house 1).
- The 10th lord: the classical lord of the 10th sign from the Lagna (the seven classical lords; no Rahu or Ketu
  co-lordship).
- A record **fires** when the 10th lord occupies the house its verse names. There are no further conditions: no
  strength, dignity, aspect, conjunction or timing.
- Each record states one polarity, `positive` or `negative`, in domain `jataka`. Both variants of a rule are always
  given together, and neither is preferred.
- Every record's claims stay as published: transcription fidelity and source attribution `declared_by_author`,
  applicability `not_assessed`, no measured performance.

## 4. Checks, verse by verse

Mark each cell **A** (agree), **D** (disagree) or **U** (unsure), and explain every D or U in the notes below the
table.

As filled in on 2026-11-29: **A†** means agreed by the owner's recorded general confirmation (s5.1), entered by Claude from
that record, not a cell-by-cell entry by the verifier. **NC** means not separately confirmed: the confirmation does not
name that check, so nothing is inferred for it.

Updated the same day: **A‡** means agreed by the owner's P1 decision (`ADR-0136` s8): "Independent review confirmed for all twelve
variants, including locators, domain, conditions, polarity, interpretation and machine-reading conventions. No AI assistance was
used during source reading." It replaces every NC.

- **T, transcription and locator:** at this locator in this witness, the verse with this number is the one on the
  10th lord in the stated house, and the edition, chapter, verse and page are right.
- **C, condition:** the verse's condition is the 10th lord placed in that house, with no further condition that the
  record leaves out.
- **P, polarity:** the effect the record carries is favourable (`positive`) or adverse (`negative`) as recorded.
- **I, interpretation:** the record's statement and effect describe this edition's reading fairly, in ACE's own words,
  adding nothing and leaving out no material effect.

### 4.1 Verse 109: the 10th lord in the 1st house (RUL 5 and RUL 6)

| Record | Locator | PDF page | Polarity | ACE statement | ACE effect |
|---|---|---|---|---|---|
| RUL 5, W1 Sharma | `chapter 26, verse 109, page 325` | 333 | `positive` | Learning, public recognition, personal resources and poetic ability are described alongside happiness in later life and continuing growth of resources. | Favourable qualities and later-life prosperity, as stated by the Sharma witness. |
| RUL 5, W2 Jha | `chapter 25, verse 109, page 136` | 168 | `positive` | Learning and good qualities are described alongside happiness in later life and continuing growth of resources. | Favourable qualities and later-life prosperity, as stated by the Jha witness. |
| RUL 6, W1 Sharma | `chapter 26, verse 109, page 325` | 333 | `negative` | Illness during childhood is described, without a precise age, diagnosis or severity. | Adverse childhood health outcome, with no specific diagnosis. |
| RUL 6, W2 Jha | `chapter 25, verse 109, page 136` | 168 | `negative` | Illness during childhood is described, without a precise age, diagnosis or severity. | Adverse childhood health outcome, with no specific diagnosis. |

| Check | RUL 5 W1 | RUL 5 W2 | RUL 6 W1 | RUL 6 W2 |
|---|---|---|---|---|
| T | A‡ | A‡ | A‡ | A‡ |
| C | A† | A† | A† | A† |
| P | A† | A† | A† | A† |
| I | A† | A† | A† | A† |

Verse 109 states two effects, and ACE keeps both as separate single-polarity rules that fire together on the same placement: RUL 5 (`positive`, later-life prosperity) and RUL 6 (`negative`, childhood illness). Also check:

| Verse 109 check | W1 | W2 |
|---|---|---|
| The verse states both a favourable effect, for later life, and illness in childhood | A† | A† |
| Splitting it into one positive and one negative rule, each with its life-stage qualifier, is a fair reading | A† | A† |
| The first part differs between the editions as recorded (W1: learning, fame, wealth and poetry; W2: learning and good qualities), and the rest of the verse agrees | A† | A† |

Notes on verse 109:

> No omissions or discrepancies reported (s5.1). T, not named in s5.1, is confirmed by the owner's P1, which names the locators (`ADR-0136` s8).

### 4.2 Verse 110: the 10th lord in the 2nd house (RUL 7)

| Record | Locator | PDF page | Polarity | ACE statement | ACE effect |
|---|---|---|---|---|---|
| RUL 7, W1 Sharma | `chapter 26, verse 110, page 325` | 333 | `positive` | Resources, good character, recognition from a ruler, generosity and satisfaction involving the father are described. | Favourable resources, character, recognition and paternal relationship. |
| RUL 7, W2 Jha | `chapter 25, verse 110, page 136` | 168 | `positive` | Resources, good character, recognition from authority, generosity and happiness involving the father are described. | Favourable resources, character, recognition and paternal relationship. |

| Check | RUL 7 W1 | RUL 7 W2 |
|---|---|---|
| T | A‡ | A‡ |
| C | A† | A† |
| P | A† | A† |
| I | A† | A† |

ACE's two statements for verse 110 differ in wording. Check whether the two editions really differ here, or whether the difference is only ACE's wording:

| Verse 110 edition check | Finding |
|---|---|
| The editions agree, or differ, as ACE's statements suggest | A† (edition differences confirmed, s5.1) |

Notes on verse 110:

> No omissions or discrepancies reported (s5.1). T, not named in s5.1, is confirmed by the owner's P1, which names the locators (`ADR-0136` s8).

### 4.3 Verse 111: the 10th lord in the 3rd house (RUL 8)

| Record | Locator | PDF page | Polarity | ACE statement | ACE effect |
|---|---|---|---|---|---|
| RUL 8, W1 Sharma | `chapter 26, verse 111, page 326` | 334 | `positive` | Happiness associated with siblings and helpers, courage, effective speech and truthfulness are described. | Favourable family and personal qualities. |
| RUL 8, W2 Jha | `chapter 25, verse 111, page 136` | 168 | `positive` | Happiness associated with siblings and helpers, courage, effective speech and truthfulness are described. | Favourable family and personal qualities. |

| Check | RUL 8 W1 | RUL 8 W2 |
|---|---|---|
| T | A‡ | A‡ |
| C | A† | A† |
| P | A† | A† |
| I | A† | A† |

ACE's two statements for verse 111 are identical. Check whether the two editions really agree here:

| Verse 111 edition check | Finding |
|---|---|
| The editions agree, or differ, as ACE's statements suggest | A† (edition differences confirmed, s5.1) |

Notes on verse 111:

> No omissions or discrepancies reported (s5.1). T, not named in s5.1, is confirmed by the owner's P1, which names the locators (`ADR-0136` s8).

### 4.4 Verse 112: the 10th lord in the 4th house (RUL 9)

| Record | Locator | PDF page | Polarity | ACE statement | ACE effect |
|---|---|---|---|---|---|
| RUL 9, W1 Sharma | `chapter 26, verse 112, page 326` | 334 | `positive` | Contentment, attachment to the mother and possession of land, dwellings, vehicles and resources are described. | Favourable domestic, property and resource effects. |
| RUL 9, W2 Jha | `chapter 25, verse 112, page 136` | 168 | `positive` | Contentment, respect for the mother and possession of land, dwellings, vehicles and resources are described. | Favourable domestic, property and resource effects. |

| Check | RUL 9 W1 | RUL 9 W2 |
|---|---|---|
| T | A‡ | A‡ |
| C | A† | A† |
| P | A† | A† |
| I | A† | A† |

ACE's two statements for verse 112 differ in wording. Check whether the two editions really differ here, or whether the difference is only ACE's wording:

| Verse 112 edition check | Finding |
|---|---|
| The editions agree, or differ, as ACE's statements suggest | A† (edition differences confirmed, s5.1) |

Notes on verse 112:

> No omissions or discrepancies reported (s5.1). T, not named in s5.1, is confirmed by the owner's P1, which names the locators (`ADR-0136` s8).

### 4.5 Verse 113: the 10th lord in the 5th house (RUL 10)

| Record | Locator | PDF page | Polarity | ACE statement | ACE effect |
|---|---|---|---|---|---|
| RUL 10, W1 Sharma | `chapter 26, verse 113, page 326` | 334 | `positive` | Learning, cheerfulness, resources and sons are described. | Favourable learning, resources and offspring effects in the text's terms. |
| RUL 10, W2 Jha | `chapter 25, verse 113, page 136` | 168 | `positive` | Learning, cheerfulness, resources and sons are described. | Favourable learning, resources and offspring effects in the text's terms. |

| Check | RUL 10 W1 | RUL 10 W2 |
|---|---|---|
| T | A‡ | A‡ |
| C | A† | A† |
| P | A† | A† |
| I | A† | A† |

ACE's two statements for verse 113 are identical. Check whether the two editions really agree here:

| Verse 113 edition check | Finding |
|---|---|
| The editions agree, or differ, as ACE's statements suggest | A† (edition differences confirmed, s5.1) |

Notes on verse 113:

> No omissions or discrepancies reported (s5.1). T, not named in s5.1, is confirmed by the owner's P1, which names the locators (`ADR-0136` s8).

### 4.6 The machine reading (s3)

| Check | Finding |
|---|---|
| "The lord of the 10th in house N" in these verses means houses counted from the Lagna, which whole-sign houses give || A‡ |
| The seven classical lords are the right lords here (no Rahu or Ketu co-lordship) || A‡ |
| No further condition (strength, dignity, aspect, conjunction or timing) is stated in any of verses 109 to 113 || A‡ |

Notes:

> Not separately confirmed in s5.1 (the CEO's record listed the machine-reading conventions as not established); confirmed by the owner's P1 (`ADR-0136` s8).

## 5. Verifier record

| Field | Entry |
|---|---|
| Verifier's name | Project Owner (the public designation the CEO's record gives) |
| Not Claude, and not any AI system (yes or no) | The verifier is the project owner, a person; recorded by the CEO as the owner's own review |
| Relation to the project | Owner |
| Date or dates of the reading | Not recorded. The confirmation was given on 2026-11-29 |
| SHA-256 of the W1 copy read, computed by the verifier | Not recorded |
| SHA-256 of the W2 copy read, computed by the verifier | Not recorded |
| What was read: the Sanskrit verses, Sharma's English translation, Jha's Hindi commentary, or which combination | Not recorded |
| Any AI tool used during the reading (if yes, which and for what) | None: "No AI assistance was used during source reading" (P1, `ADR-0136` s8) |
| SHA-256 of the verifier's own transcription, if one was made (kept outside the repository) | None made: "I did not produce an independent transcription" (P3, `ADR-0136` s8) |
| Overall: every record agreed, or the records with a D or U | All twelve agreed, with no omissions or discrepancies reported (s5.1), including locators, domain and the machine reading (P1) |
| Signature (the verifier's own statement that the entries above are theirs) | Not recorded. The owner's recorded words are in s5.1 |

### 5.1 The owner's confirmation (verbatim, as the CEO recorded it)

The CEO recorded the following exchange, which took place in the ChatGPT CEO workspace on 29 November 2026, and directed that it
be recorded verbatim as the owner's explicit confirmation. The message that the owner's first statement answered is not part of
the record.

```text
Owner's initial statement:
"yes correctly captured"

CEO's subsequent question:
"Have you independently checked verses 109–113 in both the Sharma and Jha editions, and do you agree with all twelve rule variants, including their conditions, polarity, interpretation and edition differences, without any omissions or discrepancies?"

Owner's exact response:
"yes"
```

The CEO's record lists as not independently established: the exact reading dates; SHA-256 computed personally by the verifier;
whether any AI assistance was used during reading; whether the Sanskrit, the English translation or the Hindi commentary was read;
separate confirmation of the detailed machine-reading conventions; and a formal signature statement. None of these is inferred
here.

## 6. Binding: the records this worksheet covers

The sourced publication file `engine/evidence/rule_registry_data/sourced_snapshot.json` has file SHA-256
`e5a9bfbc87d402391c31d24fcfad7c8b2db96d201e7dad1a15e9ffea175c4f91`, the pin `ADR-0135` activates. Each record is identified by
its RUL, version, variant and content hash; `ADR-0135` s3 lists the same twelve.

| RUL | Version | Variant | Key | Content hash |
|---|---|---|---|---|
| 5 | 1 | `sharma-1999` | `sourced.parashari.tenth-lord-first-favourable` | `4fb9c4b4b31a823822f25977fd7dd083a47d226c048b0b817dc2d73fdc33d206` |
| 5 | 1 | `jha-1982` | `sourced.parashari.tenth-lord-first-favourable` | `e69ebccb01310a35fd2864985feeaafa167a294078a60767c74b993d55406d19` |
| 6 | 1 | `sharma-1999` | `sourced.parashari.tenth-lord-first-childhood-illness` | `f59705e911010c8a665f8a0fda9755c9ffa173190a9cc9bbbc6b2eff6ec4e660` |
| 6 | 1 | `jha-1982` | `sourced.parashari.tenth-lord-first-childhood-illness` | `1bf5416c4792e672a8da09f4637e490655fd5c91155f2ccd20b361efd62769a9` |
| 7 | 1 | `sharma-1999` | `sourced.parashari.tenth-lord-second-favourable` | `8a5bcffaae7dce55cb8f986ae40f34eb2e56684d98ac4e463d5aa150c6f68ff1` |
| 7 | 1 | `jha-1982` | `sourced.parashari.tenth-lord-second-favourable` | `32e77f6167987e9d0c4a8713b75b8b682a256dc0a0dd2c120379213bef193450` |
| 8 | 1 | `sharma-1999` | `sourced.parashari.tenth-lord-third-favourable` | `cc73ecfaac830b25de9944011fd41bd972bd1afe68e3fd39452447937285bc67` |
| 8 | 1 | `jha-1982` | `sourced.parashari.tenth-lord-third-favourable` | `b60ffc756173d42dfbbdc3dacafb03312aeec26fe5f0b850afc64027461db1af` |
| 9 | 1 | `sharma-1999` | `sourced.parashari.tenth-lord-fourth-favourable` | `05a7fef7d2cea36eca21e7d903d96cc5650e82de63ce1aca7d1084df5bd11558` |
| 9 | 1 | `jha-1982` | `sourced.parashari.tenth-lord-fourth-favourable` | `352902e1d73d8b39e41b3d4f67d272a3fe1112bf64faa0246f3329870ff521f3` |
| 10 | 1 | `sharma-1999` | `sourced.parashari.tenth-lord-fifth-favourable` | `385e57a83a9dc47e8424163fc88837dc2514858ff1f1b2bc5537e2762719c9e5` |
| 10 | 1 | `jha-1982` | `sourced.parashari.tenth-lord-fifth-favourable` | `f1441b778bb1668b97a04c79198e0eb16adc50d416980c610e0d39dc568e4a3f` |

## 7. What happens next

1. The verifier fills in s4 and s5, either by editing this file in a pull request or by sending the entries to Claude to
   record verbatim.
2. The CEO reviews the filled worksheet.
3. The owner decides, in a decision entry, whether S2-3 is met for some, all or none of the twelve records. Any
   disagreement leads, if the owner authorizes it, to a new rule version; the published records are never edited.
4. Projection of any genuine rule into evidence needs its own, separate authorization after that decision.

## Change history

| Version | Date | Change |
|---|---|---|
| 0.4.0 | 2026-11-29 | Status: S2-3 recorded met in `ADR-0136` s10. No entry changed. |
| 0.3.0 | 2026-11-29 | Completed from the owner's P1 and P3 (`ADR-0136` s8): T and s4.6 marked A‡; AI assistance none; no transcription made. Other unrecorded details stay "Not recorded" (P6). |
| 0.2.0 | 2026-11-29 | Partly completed from the owner's recorded confirmation (s5.1) only: C, P, I, verse 109 and the edition checks marked A†; T and s4.6 marked NC; unrecorded verifier details marked as such. |
| 0.1.0 | 2026-11-29 | Prepared, unfilled, on the owner's instruction after WP-I3 closed (PR #71). |
