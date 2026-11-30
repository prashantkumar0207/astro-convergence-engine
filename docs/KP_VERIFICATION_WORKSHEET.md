<!--
Document status header - keep current on every edit.
-->
| Field | Value |
|---|---|
| Status | **OPEN. Prepared for the owner's human review (`ADR-0139` KD3, KD4); not yet filled in.** No genuine KP rule is published, verified or admitted until the owner completes it and explicitly authorizes activation (`ADR-0139` s9.1, stage S2). |
| Version | 0.2.0 |
| Owner | Project Owner (`ADR-0051` D4) |
| Last updated | 2026-11-30 |
| Review cadence | On each verifier entry, and on any change to a witness, a locator or a proposed record |

# KP human-review packet: the 7th cusp's sub-lord and its two groups (stage S2)

## 1. Purpose and limits

This packet prepares the owner's human-review attestation (`ADR-0136` s9.1, reused by `ADR-0139` KD4) for two proposed genuine KP
rules on the 7th cusp's sub-lord: the promise group (2, 7, 11) and the denial group (1, 6, 10, 12). It reuses the completed research
(`docs/KP_SIGNIFICATOR_SPEC.md` s19, `DP-030` s11, `ADR-0080`) and adds only what KD3 asks: exact witness hashes, the editions as far as
the copies show them, and exact page locators, each checked against the rendered page (s3).

- **KD4 distinction.** Source statements (s4.2) are reviewed against the pages. ACE-defined inferences (s4.3) are reviewed as inferences
  and are never marked independently checked.
- **Rights.** This repository is public. It records hashes, locators and ACE's own words only: no source text, translation or page image.
- Filling this in changes nothing by itself. Activation needs the completed attestation and an explicit authorization.

## 2. The witnesses

| | W-KP3 | W-KP4 |
|---|---|---|
| Work | K. S. Krishnamurti, *KP Reader III: Predictive Stellar Astrology* | K. S. Krishnamurti, *KP Reader IV: Marriage, Married Life and Children* |
| Copy | reset reprint, file `J_KP reader_3_Predictive Stellar Astrology.pdf` | reset reprint, file `J_KP reader_4_Marriage-married-Life-Children.pdf` |
| SHA-256 | `b3363f886dcc72743f910bc7fa43b03306de268d9bc84e747b252aacdd7e9354` | `c1de0f1da0ab1a2bd8471e13afb5e47d8d006b34659aa5bd76b7c2bcc70235db` |
| MD5 / SHA-1 | `d16b65be803a778f2c0ac260709282ad` / `3906f3a4a3f59f50bb3232a49030d053184bb68b` | `d47d8a7cdcf9d4701b2e16955375fa5c` / `5edd51a82f8cf23e4542d0f4d83c786d1b512eef` |
| Size, pages | 3,090,199 bytes; 554 PDF pages | 1,376,798 bytes; 284 PDF pages |
| Page offset | printed page = PDF page - 13 (checked at PDF 313 and 444) | printed page = PDF page - 4 (checked at PDF 74, 80, 95, 109, 122, 125) |
| Edition and printing | **Not stated in the copy.** No imprint, edition or publisher page; the PDF metadata names only the OCR and typesetting software. The title page calls the author "Late", so it is a posthumous reprint. | **Not stated in the copy**, as for W-KP3 (title, contents and final pages checked). |

- **Identity.** Both hashes were recomputed on 2026-11-30 from the owner's private reference library and equal those above. They are the
  copies `docs/KP_SIGNIFICATOR_SPEC.md` s19 used (its host publishes the same MD5 and SHA-1).
- **What the pages are.** Both copies are retypeset from OCR, not page scans: a rendered page shows the OCR text itself, its errors
  included. W-KP3's text layer is readable. W-KP4's is not (a corrupted font encoding, `KP_SIGNIFICATOR_SPEC.md` s19.0), so every W-KP4
  locator here was read from the rendered page.
- **Rights basis.** These are reference copies for private reading. Neither copy states a licence. On the usual Indian term (the
  author's life plus sixty years; Krishnamurti died in 1972) the works are likely still in copyright. ACE's use is limited to identifying
  hashes, locators and statements in its own words. Whether that basis is sufficient is the owner's to confirm (s5).

## 3. The passages

Locators use the format proposed in s6: witness; edition; Reader; chapter, heading or question; printed page; PDF page.

| # | Locator | Context | What the passage does, in ACE's words |
|---|---|---|---|
| L1 | W-KP3; edition not stated; Reader III; the numbered questions that follow contents item 75 (printed p. 429), question 12 (why a marriage about to be settled was prevented; not itself listed in the contents); printed p. 431; PDF p. 444 | **horary**: the querist gives a number and the lagna is computed from it | If the 7th cusp's sub-lord signifies 1, 6, 10 or 12, the marriage will not take place **with the party in question**. It then refines the cause by further houses signified (2, 3, 4, 5; 1 with 6; 7). |
| L2 | W-KP3; edition not stated; Reader III; ch. 23 "Time of Marriage (K. P)"; printed p. 300; PDF p. 313 | general | Why houses 2, 7 and 11 are examined for marriage. Rationale only; it states no sub-lord rule. |
| L3 | W-KP4; edition not stated; Reader IV; ch. 21 "Time of Marriage"; printed p. 70; PDF p. 74 | general | The same rationale as L2. The promise conditions that follow on this page are traditional placements (of the Moon, Venus and Jupiter), not the sub-lord rule. |
| L4 | W-KP4; edition not stated; Reader IV; ch. 38 "When will I marry", heading "Is Marriage Promised?"; printed p. 121; PDF p. 125 | **natal** chart consultation | The operative promise statement: if the 7th cusp's sub-lord signifies 7, 2 or 11, marriage is promised. The same page restates the rationale. |
| L5 | W-KP4; edition not stated; Reader IV; ch. 37 "Will I marry"; printed p. 118; PDF p. 122 | consultation using ruling planets at the moment of judgement, choosing significators for timing | Concerns **each significator's** sub-lord, not the 7th cusp's: a significator whose sub-lord is lord of 1, 6 and 10 and significator of 12 is a sign that marriage cannot take place. |
| L6 | W-KP4; edition not stated; Reader IV; ch. 35 "Marriage Denial Grapes are Sour"; printed pp. 105-106; PDF pp. 109-110 | **natal** chart example | A natal denial rule on a **different group**: the 7th cusp's sub-lord deposited in the constellation of the significators of 4, 6 and 10, restated as connected with 4, 6 and 10. Its rationale (the 12th from 2, 7 and 11) would give 1, 6 and 10; the page does not reconcile the two. |

Notes on the passages:

- **OCR at L1.** The rendered page itself reads "10 0112" where "10 or 12" is meant. The reading "or 12" rests on the same passage's
  following sentences, which name 1, 6, 10 and 12 separately.
- **These earlier locators were wrong:**
  - L4 is printed p. 121 only; p. 122 continues the example and states no rule.
  - L5 is a different rule from the one this packet's earlier version (0.1.0) cited it for.
  - L6 was not in the earlier research's locators. It was found from W-KP4's contents while resolving L5.

## 4. Checks

Mark each **A** (agree), **D** (disagree) or **U** (unsure), and explain every D or U.

### 4.1 The proposed records, in ACE's own words

| Record | Condition | Polarity | Proposed statement | Source statement cited to | Inferences |
|---|---|---|---|---|---|
| KP-P | `cusp_sublord_signifies` (cusp 7, houses 2, 7, 11) | positive | When the sub-lord of the seventh cusp signifies the second, seventh or eleventh house, marriage is described as promised. | L4 (operative, natal); L2, L3 (rationale) | N2 |
| KP-D | `cusp_sublord_signifies` (cusp 7, houses 1, 6, 10, 12) | negative | In a horary judgement of a particular proposed marriage, when the sub-lord of the seventh cusp signifies the first, sixth, tenth or twelfth house, that marriage is described as not taking place with that party. | L1 only | N1, N2 |

KP-D's earlier wording ("marriage is described as denied", cited to L1 and L5) stated more than any passage does, so it is withdrawn:
- L1 is horary and concerns one party.
- L5 concerns significators' sub-lords.
- L6, the only natal denial passage, names 4, 6 and 10.

Any natal use of KP-D is therefore the ACE inference N1, never a source statement.

### 4.2 Source statements (independently reviewable)

| Check | KP-P | KP-D |
|---|---|---|
| T: each cited passage is at its locator in the pinned witness | | |
| C: the passage's condition is the 7th cusp's sub-lord signifying that group | | |
| P: the effect is favourable (KP-P) or adverse (KP-D) | | |
| I: the statement describes the passage fairly, adding nothing material, its context (s3) included | | |
| The groups are exactly 2, 7, 11 and 1, 6, 10, 12 | | |

### 4.3 ACE-defined inferences (reviewed as inferences; never marked independently checked)

| Inference | The owner's note |
|---|---|
| N1: applying KP-D to a natal chart, when L1 is a horary judgement about one party, and L6, the natal passage, names a different group (4, 6, 10) | |
| N2: the aspect convention used to decide signification (`ADR-0078`) | |
| MIXED (both groups signified) keeps both indications; UNDETERMINED fires neither (`ADR-0139` KD6) | |

## 5. Verifier record

| Field | Entry |
|---|---|
| Verifier's name | |
| Not Claude, and not any AI system | |
| Date or dates of the reading | |
| SHA-256 of each copy read, computed by the verifier | |
| Edition and printing of each witness (from a title page, or "not stated in the copy", s2) | |
| Rights basis for ACE's use (s2) | |
| What was read | |
| Any AI assistance during the reading | |
| Overall | |
| Signature | |

## 6. What activation then needs (stage S2; not done here)

- **A KP locator format, approved by the owner.** The registry's genuine-rule locator is "chapter N, verse N, page N" (`LOCATOR_PATTERN`,
  BPHS-shaped); the Readers have no verses.
  - The CEO's recommendation, used in s3, gives six parts, in order: witness; edition; Reader; chapter, heading or question; printed
    page; PDF page.
  - Proposed:
    - It would be a second, separately named pattern, checked by its own gate, applying to KP-school sources only.
    - `LOCATOR_PATTERN` and every BPHS citation stay unchanged.
    - The edition part may read "edition not stated", which is what the copies show.
- **Decisions on KP-D (s4.1):** whether N1 is accepted, given L6; or whether stage S2 admits KP-P alone and defers KP-D.
- Two new genuine RUL identities, allocated by the governed authoring process; a citation-only publication, then the attested version;
  their admission list; and an explicit activation authorization, each before any genuine KP rule is applied or projected.

## Change history

| Version | Date | Change |
|---|---|---|
| 0.2.0 | 2026-11-30 | Locators resolved against the rendered pages of the owner's reference copies (hashes recomputed and equal), in the CEO-recommended citation format. W-KP4's locators are corrected: L4 is printed p. 121 only; L5 concerns significators' sub-lords. New L6 is a natal denial passage on 4, 6 and 10. KP-D is reworded to L1's horary, single-party scope, with natal use an inference (N1). Edition and rights basis recorded as far as the copies show. |
| 0.1.0 | 2026-11-30 | Prepared, unfilled, on `ADR-0139` KD3: witness hashes and locators added to the completed research. |
