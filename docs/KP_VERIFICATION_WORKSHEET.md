<!--
Document status header - keep current on every edit.
-->
| Field | Value |
|---|---|
| Status | **OPEN. KP-P-only human-review worksheet (`ADR-0139` s12); partial owner responses recorded in s7, attestation not completed.** No genuine KP rule is published, verified or admitted until the owner completes it and explicitly authorizes activation. KP-D is deferred (s4.4). |
| Version | 0.3.1 |
| Owner | Project Owner (`ADR-0051` D4) |
| Last updated | 2026-11-30 (partial owner responses; source comparison requested) |
| Review cadence | On each verifier entry, and on any change to a witness, a locator or a proposed record |

# KP human-review worksheet: KP-P, the 7th cusp's sub-lord and the promise group (stage S2)

## 1. Purpose and limits

This packet prepares the owner's human-review attestation (`ADR-0136` s9.1, reused by `ADR-0139` KD4) for the one genuine KP rule
stage S2 may admit (`ADR-0139` s12): KP-P, the 7th cusp's sub-lord signifying the promise group (2, 7, 11). It reuses the completed research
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

Locators use the six-part KP format the owner approved (`ADR-0139` s12; `rule_registry.KP_LOCATOR_PATTERN`): witness; edition; Reader; chapter, heading or question; printed page; PDF page.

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

### 4.1 The proposed record, in ACE's own words

| Record | Condition | Polarity | Proposed statement | Source statement cited to | Inference |
|---|---|---|---|---|---|
| KP-P | `cusp_sublord_signifies` (cusp 7, houses 2, 7, 11) | positive | When the sub-lord of the seventh cusp signifies the second, seventh or eleventh house, marriage is described as promised. | L4 (operative, natal); L2, L3 (rationale) | N2 |

KP-P's citation, in the approved format, is L4's locator (s3). When KP-P does not fire, nothing is claimed: the absence of the promise
is never read as a denial (`ADR-0139` s12).

### 4.2 Source statements (independently reviewable)

| Check | KP-P |
|---|---|
| T: each cited passage (L2, L3, L4) is at its locator in the pinned witness | |
| C: L4's condition is the 7th cusp's sub-lord signifying 2, 7 or 11 | |
| P: L4's effect is favourable: marriage promised | |
| I: the statement describes L4 fairly, adding nothing material, its natal context included | |
| The group is exactly 2, 7, 11 | |

### 4.3 ACE-defined inference (reviewed as an inference; never marked independently checked)

| Inference | The owner's note |
|---|---|
| N2: the aspect convention used to decide signification (`ADR-0078`) | |
| KP-P not firing claims nothing; RUL 11 and 12 and the synthetic four-way judgment stay as certified (`ADR-0139` KD6, s12) | |

### 4.4 Deferred: KP-D and the denial passages (not reviewed for admission)

KP-D's natal activation is deferred (`ADR-0139` s12). The passages keep their distinct scopes for any future, separately certified work:
L1 is horary and concerns one party; L5 concerns significators' sub-lords; L6 is a separate candidate natal denial rule (4, 6, 10),
which would need its own certification. Nothing here reconciles them.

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

- The KP locator format is approved and implemented (`rule_registry.KP_LOCATOR_PATTERN`, checked by school by `require_locator`;
  gate AD). BPHS's format (`LOCATOR_PATTERN`) is unchanged.
- This worksheet completed and signed by the owner (s4, s5), with each copy's edition ("not stated in the copy" if so) and the rights basis.
- One new genuine RUL identity for KP-P, allocated by the governed authoring process; a citation-only publication, then the attested
  version; its admission; and an explicit activation authorization, each before KP-P is applied or projected.

## 7. Owner review responses (2026-11-30; partial, not an attestation)

The following responses are recorded verbatim from the owner's numbered review in the CEO chat.
They are owner feedback and governance directions, not a completed independent review, signature, or activation authorization.

```text
1 yes
2 yes
3 all 3 gives better confirmation and single will be confusing unless attached with other planets in dba where 2,7,11 all comes
4 yes
5 yes
6 check for other references added and get the majority ones which are concluding to a single decision 
7 yes
8 yes
9 not sure
10 yes

11 yes
12 may be but to get the historical evidence its difficult rather use the examples mentioned in the references 
13 check what is best for ace
14 yes
15 check whats best for ace
```

The numbered questions covered (1) source location, (2) L4 condition, (3) any-one versus all-three house combination,
(4) favourable polarity, (5) source fidelity, (6) KP-P activation, (7) KP-D deferral,
(8) no denial from absence, (9) ACE aspect convention, (10) unknown edition, (11) private reference use and non-reproduction policy,
(12) separate empirical validation, (13) S2 execution, (14) recording the decisions on GitHub, and (15) merge policy.

**CEO disposition (not additional owner attestations):**

- The owner's yes answers to 1, 2, 4 and 5 are retained as provisional review responses. Point 3 qualifies the proposed
  any-one-house interpretation for practical judgement; the exact meaning of the source is distinct from an ACE judgment
  or timing policy. Do not change a source rule to all-three or introduce a timing requirement without supporting evidence.
- Point 6 requests a targeted comparison of additional available KP references before deciding activation. Compare distinct
  sources and methods, preserve disagreements and dependencies, and do not treat numerical majority as proof or independence.
  Distinguish natal promise from dasha/bhukti/antara timing (if that is the intended DBA meaning), house aggregation,
  individual planet/cusp signification, and any separately supported conditions.
- Points 7 and 8 confirm deferral of KP-D and no denial from absence. Point 9 is unresolved; explain the exact certified
  aspect convention and compare its source support without silently changing the certified kernel.
- Points 10 and 11 approve recording unknown editions and private reference use with no source reproduction;
  they do not establish publisher permission or blanket legal clearance.
- Point 12 proposes published worked examples. Use them as traceable doctrine/application checks and exploratory historical
  cases where inputs and outcomes are available. They do not by themselves establish unbiased performance or replace
  independent holdouts and negative controls.
- Points 13 and 15 delegate a recommendation to the CEO, not unconditional activation or merge authorization.
  Point 14 authorizes this record. No rule allocation, publication, application, admission, or merge is authorized here.
- The separately requested personal reading details, date, verifier-computed witness hashes, AI-assistance declaration and
  signature were not supplied. Do not fill s4 or s5 as a completed independent attestation. The worksheet remains OPEN.
  Return a compact source-comparison packet and recommended scoped rule before requesting the final attestation and activation.

## Change history

| Version | Date | Change |
|---|---|---|
| 0.3.1 | 2026-11-30 | Recorded the owner's verbatim partial responses and CEO disposition; no attestation, rule activation or merge authorization inferred. |
| 0.3.0 | 2026-11-30 | KP-P only (`ADR-0139` s12): the checks, verifier record and activation steps cover KP-P alone; KP-D deferred, with L1, L5 and L6 kept in their distinct scopes; the approved KP locator format applied and implemented. |
| 0.2.0 | 2026-11-30 | Locators resolved against the rendered pages of the owner's reference copies (hashes recomputed and equal), in the CEO-recommended citation format. W-KP4's locators are corrected: L4 is printed p. 121 only; L5 concerns significators' sub-lords. New L6 is a natal denial passage on 4, 6 and 10. KP-D is reworded to L1's horary, single-party scope, with natal use an inference (N1). Edition and rights basis recorded as far as the copies show. |
| 0.1.0 | 2026-11-30 | Prepared, unfilled, on `ADR-0139` KD3: witness hashes and locators added to the completed research. |
