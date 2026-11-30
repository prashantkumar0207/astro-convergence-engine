<!--
Document status header - keep current on every edit.
-->
| Field | Value |
|---|---|
| Status | **OPEN. Prepared for the owner's human review (`ADR-0139` KD3, KD4); not yet filled in.** No genuine KP rule is published, verified or admitted until the owner completes it and explicitly authorizes activation (`ADR-0139` s9.1, stage S2). |
| Version | 0.1.0 |
| Owner | Project Owner (`ADR-0051` D4) |
| Last updated | 2026-11-30 |
| Review cadence | On each verifier entry, and on any change to a witness, a locator or a proposed record |

# KP human-review worksheet: the 7th cusp's sub-lord and its two groups (stage S2)

## 1. Purpose and limits

This worksheet prepares the owner's human-review attestation (`ADR-0136` s9.1, reused by `ADR-0139` KD4) for two proposed genuine KP
rules: the 7th cusp's sub-lord signifying the promise group (2, 7, 11), and the denial group (1, 6, 10, 12). It reuses the completed
research of `docs/KP_SIGNIFICATOR_SPEC.md` s19, `DP-030` s11 and `ADR-0080`; it adds only the witnesses' exact hashes and page locators.

- **KD4 distinction.** Two parts of the certified rule are ACE-defined inferences, not source statements (`ADR-0078`; the
  `KP_SIGNIFICATOR_V1` non-claims): (N1) applying the rule to a natal chart, since the denial passage is presented with a horary
  illustration; (N2) the aspect convention. The owner reviews them as inferences (s4.3). They are never marked independently checked.
- **Rights.** This repository is public. Record findings in your own words; copy no text, translation or page image into this file.
- Filling this in changes nothing by itself. Activation needs the completed attestation and an explicit authorization.

## 2. The witnesses

| | W-KP3 | W-KP4 |
|---|---|---|
| Work | K. S. Krishnamurti, *KP Reader III: Predictive Stellar Astrology* | K. S. Krishnamurti, *KP Reader IV: Marriage, Married Life and Children* |
| Copy | scanned reprint, file `J_KP reader_3_Predictive Stellar Astrology.pdf` | scanned reprint, file `J_KP reader_4_Marriage-married-Life-Children.pdf` |
| SHA-256 | `b3363f886dcc72743f910bc7fa43b03306de268d9bc84e747b252aacdd7e9354` | `c1de0f1da0ab1a2bd8471e13afb5e47d8d006b34659aa5bd76b7c2bcc70235db` |
| MD5 / SHA-1 | `d16b65be803a778f2c0ac260709282ad` / `3906f3a4a3f59f50bb3232a49030d053184bb68b` | `d47d8a7cdcf9d4701b2e16955375fa5c` / `5edd51a82f8cf23e4542d0f4d83c786d1b512eef` |
| Size, pages | 3,090,199 bytes; 554 PDF pages | 1,376,798 bytes; 284 PDF pages |
| Its OCR text | SHA-256 `df1645a33e196aeb96c7b6a3676049d4e0198673dc0d1c674da2b889fdf8ab60` (967,168 bytes) | SHA-256 `a467bdf00df54b74fe3996bccbd9409ba1479469ca4565f0329360f17e21e19c` (487,125 bytes) |
| Edition and printing | Not established: the copy's metadata names none; record it from the title page (s5) | Not established: as for W-KP3 |

The MD5 and SHA-1 of each file match those its host publishes for it. The PDF's own text layer is readable for W-KP3; for W-KP4 it is
not (a corrupted font encoding, as `KP_SIGNIFICATOR_SPEC.md` s19.0 records), so W-KP4's locators come from its OCR text, by printed page.

## 3. The passages

| # | Witness | Passage (identified by `KP_SIGNIFICATOR_SPEC.md` s19.4 and `DP-030` s11) | Locator |
|---|---|---|---|
| L1 | W-KP3 | the 7th cusp's sub-lord signifying 1, 6, 10 or 12: the marriage will not take place with the party (horary illustration, Q12); the OCR reads "or 12" as "0112" | PDF page 444; printed page not established |
| L2 | W-KP3 | why houses 2, 7 and 11 are examined for marriage (general marriage-timing discussion) | PDF page 313; printed page not established |
| L3 | W-KP4 | the same rationale, in the chapter "Time of Marriage" | printed page 70 |
| L4 | W-KP4 | the operative promise statement under "Is Marriage Promised?": the 7th cusp's sub-lord signifying 7, 2 or 11 | printed pages 121 to 122 (approximately, from the OCR's page markers) |
| L5 | W-KP4 | the operative denial statement: the sub-lord as lord of 1, 6, 10 and significator of 12 | printed pages 118 to 119 (approximately, from the OCR's page markers) |

## 4. Checks

Mark each **A** (agree), **D** (disagree) or **U** (unsure), and explain every D or U.

### 4.1 The proposed records, in ACE's own words

| Record | Condition | Polarity | Proposed statement | Cited to |
|---|---|---|---|---|
| KP-P | `cusp_sublord_signifies` (cusp 7, houses 2, 7, 11) | positive | When the sub-lord of the seventh cusp signifies the second, seventh or eleventh house, marriage is described as promised. | L2, L3, L4 |
| KP-D | `cusp_sublord_signifies` (cusp 7, houses 1, 6, 10, 12) | negative | When the sub-lord of the seventh cusp signifies the first, sixth, tenth or twelfth house, marriage is described as denied. | L1, L5 |

### 4.2 Source statements (independently reviewable)

| Check | KP-P | KP-D |
|---|---|---|
| T: each cited passage is at its locator in the pinned witness | | |
| C: the passage's condition is the 7th cusp's sub-lord signifying that group | | |
| P: the effect is favourable (KP-P) or adverse (KP-D) | | |
| I: the statement describes the passage fairly, adding nothing material | | |
| The groups are exactly 2, 7, 11 and 1, 6, 10, 12 | | |

### 4.3 ACE-defined inferences (reviewed as inferences; never marked independently checked)

| Inference | The owner's note |
|---|---|
| N1: applying the rule to a natal chart (the denial passage is a horary illustration) | |
| N2: the aspect convention used to decide signification (`ADR-0078`) | |
| MIXED (both groups signified) keeps both indications; UNDETERMINED fires neither (`ADR-0139` KD6) | |

## 5. Verifier record

| Field | Entry |
|---|---|
| Verifier's name | |
| Not Claude, and not any AI system | |
| Date or dates of the reading | |
| SHA-256 of each copy read, computed by the verifier | |
| Edition and printing of each witness, from its title page | |
| What was read | |
| Any AI assistance during the reading | |
| Overall | |
| Signature | |

## 6. What activation then needs (stage S2; not done here)

- **A locator format for KP sources.** The registry's genuine-rule locator is "chapter N, verse N, page N" (`LOCATOR_PATTERN`), shaped for
  BPHS; the Readers have no verses. Admitting KP-P and KP-D needs an owner-approved locator format for KP sources, with its own gate check.
- Two new genuine RUL identities, allocated by the governed authoring process; a citation-only publication, then the attested version;
  their admission list; and an explicit activation authorization, each before any genuine KP rule is applied or projected.

## Change history

| Version | Date | Change |
|---|---|---|
| 0.1.0 | 2026-11-30 | Prepared, unfilled, on `ADR-0139` KD3: witness hashes and locators added to the completed research. |
