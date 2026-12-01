<!--
Document status header - keep current on every edit.
-->
| Field | Value |
|---|---|
| Status | **CLOSED for KP-P: the owner's attestation (s4, s5, s9) is complete and bound into the KP attestation file; KP-P (RUL 13) is published, attested and admitted under `ADR-0139` s14 and s15.** KP-D remains deferred (s4.4). |
| Version | 0.4.3 |
| Owner | Project Owner (`ADR-0051` D4) |
| Last updated | 2026-12-01 (stage S2 implemented, `ADR-0139` s15) |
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
| T: each cited passage (L2, L3, L4) is at its locator in the pinned witness | A (s7 point 1; s9 confirms personal reading and matching hashes) |
| C: L4's condition is the 7th cusp's sub-lord signifying 2, 7 or 11 | A (s7 point 2; s9 decision 1) |
| P: L4's effect is favourable: marriage promised | A (s7 point 4) |
| I: the statement describes L4 fairly, adding nothing material, its natal context included | A (s7 point 5) |
| The group is exactly 2, 7, 11 | A (s7 point 2; s9 decision 1 resolves point 3) |

### 4.3 ACE-defined inference (reviewed as an inference; never marked independently checked)

| Inference | The owner's note |
|---|---|
| N2: the aspect convention used to decide signification (`ADR-0078`) | Approved as a disclosed ACE inference, not independently checked (s9 decision 2) |
| KP-P not firing claims nothing; RUL 11 and 12 and the synthetic four-way judgment stay as certified (`ADR-0139` KD6, s12) | Approved (s7 point 8; s9 decision 5) |

### 4.4 Deferred: KP-D and the denial passages (not reviewed for admission)

KP-D's natal activation is deferred (`ADR-0139` s12). The passages keep their distinct scopes for any future, separately certified work:
L1 is horary and concerns one party; L5 concerns significators' sub-lords; L6 is a separate candidate natal denial rule (4, 6, 10),
which would need its own certification. Nothing here reconciles them.

## 5. Verifier record

| Field | Entry |
|---|---|
| Verifier's name | Prashant Kumar (owner's signed declaration, s9) |
| Not Claude, and not any AI system | Human owner; personal review declared (s9) |
| Date or dates of the reading | 2026-11-30 (30 November 2026, explicitly confirmed by owner in s9) |
| SHA-256 of each copy read, computed by the verifier | Owner declares personally computed and matched both witness SHA-256 hashes: YES (s9); matched values are those in s2. No separately pasted digest output supplied. |
| Edition and printing of each witness (from a title page, or "not stated in the copy", s2) | Not stated in either copy (s2; s7 point 10) |
| Rights basis for ACE's use (s2) | Owner authorizes private reference use, hashes, locators and independently worded rules; no copyrighted source pages or translations in Git, no publisher permission or blanket legal clearance claimed (s7 point 11). |
| What was read | Owner declares personal reading of L2 (Reader III PDF p.313), L3 (Reader IV PDF p.74), L4 (Reader IV PDF p.125), as specified in the approval prompt (s9). |
| Any AI assistance during the reading | NO, as expressly declared for the actual source review (s9). AI prepared the worksheet and separately audited sources; this is not a claim that the owner received no AI-generated project context. |
| Overall | Signed agreement and source-review declarations completed; date explicitly confirmed. Owner's conditional activation authorization is satisfied at the human-review boundary; governed implementation and certification remain pending. No predictive accuracy or applicability certification. |
| Signature | Prashant Kumar (typed signature supplied by owner, s9) |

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

## 8. Source comparison for KP-P (2026-12-01; for CEO audit; decides nothing)

This answers s7's points 3, 6, 9, 12, 13 and 15. It was read from the owner's reference library (`ADR-0140`):
- Every witness below was hashed from the library catalogue.
- Each key passage was confirmed on its rendered page.
- The matrix is in ACE's own words. Agreement is weighed by source and dependency, never by count.

### 8.1 Witnesses added (s2 has W-KP3, W-KP4)

| ID | Work (author) | SHA-256 | Kind |
|---|---|---|---|
| W-KP6 | *KP Reader VI: Horary Astrology* (K. S. Krishnamurti) | `b1350165cd3254af4e8c04601380e06d395d5420708c006cbd3d26be2b0cf5a8` | primary |
| W-AFB | *Astrology for Beginners*, Vols 1 to 6 (K. Subramaniam, the author's son) | `059dd17e7fd3025f29709420437d571508b883c44b8fa574b8c93bcbafcb29ed` | secondary, KSK school |
| W-EZ1 | *KP-Ezine* compilation, Feb 2007 to Dec 2010 (several authors) | `af752c5e9873ab35c3bcffd81d1049097a4bc66ab85a31597348cce4953744f5` | secondary |
| W-EZ2 | *KP-Ezine* compilation, Jan 2011 to Dec 2014 | `72d6e9dcbacc00696a7c4dde90fe380efe47f09103f4ab888d4042e843f6f728` | secondary |
| W-EZ3 | *KP-Ezine* compilation, Jan 2015 to Oct 2020 | `8da638e847a0418e1b20711c192c30d32f18b27d7a0941fd3f8a4bf44a0cc7be` | secondary |
| W-NAV | *KP Navaratnamala* 1 to 3 (K. P. Kuppu Ganapathi; E-zine articles) | `74966d89156ff00501bd01a509195962cf7a4bc80fd716608d6cddffc2e364cf` | secondary, depends on the E-zine |
| W-ASK | *Astro Secrets and KP*, Part 2 (M. P. Shanmugam) | `594372470d19614151555b5cf2eeb41736d62e76d3b1db7aa1eea7883995735b` | secondary |
| W-UT1 | *Astrology: Marriage and Relationships* (Umang Taneja) | `7def3e851573b05879f1402779849546e7ca917bf2802734b7147d5ed8c31ae0` | a separate method (Nadi-based) |
| W-UT2 | *Nadi Astrology: Accurate Predictive Methodology* (Umang Taneja, 2013) | `dcf17fb7b08e4b786fd232d3a552d3caa87294e5e5ad8abd0751fee2d2911ec2` | the same method; W-UT1 repeats its marriage chapter |

- **Editions.** None is stated beyond what the files show.
- **Unread.** Readers IV and V have unreadable text layers: IV was read by eye (s3), and V was not read (8.6).

### 8.2 Source matrix: natal promise, corroboration and timing

| # | Witness, locator | Context | Condition and logical operator | Extensions, exceptions | Depends on |
|---|---|---|---|---|---|
| M1 | W-KP4, Reader IV, ch. 38, printed p. 121 (L4) | natal | 7th cusp sub-lord signifies 7 **or** 2 **or** 11: promised | none on the page | primary |
| M2 | W-KP6, Reader VI, second-marriage rule, printed p. 165 | horary | second marriage: 7th CSL in a dual sign (or its star lord is) **and** signifies 2 **or** 11 | a different question | primary |
| M3 | W-AFB, printed p. 323 (PDF p. 327) | rule stated generally, illustrated on a horary query | 7th CSL signifies **any of** 2, 7, 11: promised | adds alternative routes (sub-sub-lord; Jupiter's aspect to the 7th CSL; Moon and Venus placements) and a fifth significator level (planets conjoined with or aspected by the significators) | KSK; family |
| M4 | W-EZ1, Vol 3 Issue 4 (May 2009), p. 4, Tin Win (PDF p. 1227) | natal doctrine | promise needs **any** of 2, 7, 11. Denial only when the 7th CSL signifies negatives with **none** of 2, 7, 11. Any marriage house means not denied, whatever negatives are present. Timing is in the DBA, agreeing with transit | cites Reader IV and Reader V; 5 and 8 noted as other views | KSK |
| M5 | W-EZ2, Aug 2012, p. 33, Tin Win Q&A (PDF p. 896) | natal doctrine | the 7th CSL needs **any** of 2, 7, 11. The DBA lords need 2, 7, 11 **with** the negatives weighed | | M4's author |
| M6 | W-EZ1, June 2007, S. S. Hiremath, translated (PDF p. 280) | natal case | any one or more of 2, 7, 11, **and 5, 8** | widens the group | independent author; a variant |
| M7 | W-EZ3, Apr 2020, p. 25, T. D. Kamalanabha Sarma (PDF p. 3339) | natal cases | any of 2, 7, 11 at **any** of the planet, star or sub level | a different signification method | a variant |
| M8 | W-NAV, printed p. 80 (PDF p. 162) | summary table | no marriage when connected with 6, 10, 1 (12, 4) and **not** with any of 2, 7, 11 | Jupiter transit usually in 2, 7 or 11 | E-zine |
| M9 | W-ASK, printed p. 226 (PDF p. 229) | natal timing | the dasa lord should be lord of 7, 2 or 11; Jupiter transit in any one of 2, 7, 11 | timing, not promise | KSK school |
| M10 | W-UT1 printed p. 10 to 12 (PDF pp. 13 to 15); W-UT2 printed pp. 141 to 143 | natal **timing** | marriage occurs in the DBA of planets signifying the **combination** 2, 7, 11 (planet, star and sub levels), timed by transits over cuspal degrees | Venus may give marriage without it; 8 and 12 as facilitators | Nadi method, not KSK's CSL rule |

### 8.3 Findings

1. **Any one or all three (point 3).**
   - Every passage that states a natal *promise* test on the 7th cusp's sub-lord uses **any one** of 2, 7, 11: M1 (primary), M3, M4, M5. No passage found requires all three for promise.
   - "All three" appears only as a **timing combination** for the period lords (M5, M10). Elsewhere it is a corroboration preference, never a promise condition.
   - The owner's point 3 matches the timing literature. It is not a promise rule.
2. **Three separate things.**
   - **Promise:** the 7th CSL signifies any of 2, 7, 11 (M1).
   - **Corroboration:** how many of the three are signified. This is descriptive; no source scores it.
   - **Timing:** the DBA lords, and transits, signify the combination (M4, M5, M9, M10).
   KP-P is the first only.
3. **MIXED.** M4 and M8 hold that a marriage house signified means not denied, whatever negatives are present. KP-P fires on MIXED, which is consistent with this, and nothing nets the two.
4. **Contradictions and variants, preserved:**
   - M6 adds houses 5 and 8.
   - M7 counts any level.
   - M3 adds other routes and a fifth significator level.
   - M10 is a different method.
   None is adopted.
5. **Dependencies.**
   - M4 and M5 share one author.
   - M3 is the author's son's restatement.
   - M8 compiles the E-zine.
   - W-UT1 repeats W-UT2.
   The only primary natal statement is M1. Its agreement with M3 to M5 is the KSK school restating itself, not independent corroboration.

### 8.4 The aspect convention (point 9; `ADR-0078` s3, s6; `DP-029` s13.1)

- **Where it acts.** Only when the 7th cusp's sub-lord is Rahu or Ketu. The node then takes the significations of:
  1. a planet in its sign;
  2. failing that, a planet aspecting its sign;
  3. failing that, its sign's lord.
  The aspect is whole-sign: every planet aspects the 7th sign from its own; Mars also the 4th and 8th, Jupiter the 5th and 9th, Saturn
  the 3rd and 10th. Other planets' significations never use aspect or conjunction.
- **Source support.**
  - Reader III's node order (conjunction, then aspect, then sign lord) is primary (`KP_SIGNIFICATOR_SPEC.md` s19.3).
  - The aspect *table* is inferred from Krishnamurti's usage (`DP-029` s13.1); no passage states it whole.
  - Reader IV printed p. 121 (L4's page) gives the node order **without** an aspect step: conjoined planet, then sign lord. This is a
    primary-source difference, preserved here.
- **ACE-defined parts:**
  - the whole-sign table;
  - same-sign conjunction with no orb;
  - the first-listed planet taken when several qualify;
  - the node replaced wholly by one substitute;
  - the other node excluded;
  - no fifth significator level (planets conjoined with or aspected by the significators), which M3 and Reader IV printed p. 118 list.
- **Practical effect** (gate AD's 144 synthetic charts, read-only scratch analysis, nothing changed):

  | Case | Charts |
  |---|---|
  | The sub-lord is a planet, so the convention is never consulted | 116 |
  | The sub-lord is a node, decided by a planet in its sign | 15 |
  | The sub-lord is a node, decided by the aspect step | 13 |
  | … of those 13, a different four-way verdict without the aspect step | 6 |
  | … of those 13, a different KP-P outcome without the aspect step | 2 |
  | Node charts where more than one planet qualified, so the first-listed tie-break decides | 10 of 28 |

  Examples, with Rahu as the 7th cusp's sub-lord:
  - **1998-01-19T10:20.** Mars and Jupiter both aspect Rahu's sign, and Mars, listed first, is taken. The verdict is MIXED, so KP-P fires.
    Going straight to the sign lord (Sun) would give UNDETERMINED, so KP-P would not fire.
  - **2000-06-25T22:20.** Saturn's aspect decides: MIXED. With the sign lord (Moon), the verdict would be PROMISED. KP-P fires either
    way.
- **Recommendation for N2.** Keep the certified convention unchanged for S2. It is certified and disclosed, and changing it would
  reopen `KP_SIGNIFICATOR_V1`. The owner reviews it as an ACE inference, with the Reader IV difference and the tie-break stated.

### 8.5 Published worked examples (point 12)

- **Candidates.** About 47 pages carry a marriage case with full birth data (date, time, place) and a stated outcome:
  - Taneja (W-UT1): 16;
  - the E-zine compilations: 27;
  - W-NAV: 2;
  - W-ASK: 2.
  Reader IV's charts are shown without full birth data where checked (ch. 35).
- **What they are.** Published, author-selected illustrations: suitable as **doctrine and application checks**, comparing ACE's
  computation with the author's stated sub-lord and significations. They are not an unbiased sample and not independent validation.
  Each also needs its birth data confirmed and its method identified (Taneja's cases are Nadi-method).
- **What they are not.** Independent historical validation needs cases chosen without regard to the outcome, recorded in the H2 ledger
  before analysis. Protected holdouts are untouched ledger events (`ADR-0116`). Neither is created by these examples.

### 8.6 Gaps

- Reader V (W-KP5, the cited source for "promise by the CSL, timing by the DBA and transits", M4) has an unreadable text layer, and its
  page numbering differs from the citation; the passage is not located.
- No KP source in the library states the whole aspect table.
- Folders 04 to 11 of the library are empty.

### 8.7 Recommendation (for the CEO's and the owner's decision)

- **KP-P, bounded.**
  - Natal only. KP-P fires when the 7th cusp's sub-lord's certified signification set (`ADR-0078`, unchanged) contains **any** of 2,
    7, 11.
  - Cited to M1 (L4), with L2 and L3 as rationale.
  - It states that marriage is described as promised. It never states timing, strength or denial.
  - Which of 2, 7, 11 are signified, and the retrograde qualifier, are shown as recorded facts, never scored.
  - MIXED fires KP-P with its negatives shown; UNDETERMINED or DENIED fires nothing and claims nothing.
- **Excluded from KP-P.** 5 and 8; the other routes; the fifth significator level; any-level signification; Nadi signification; all
  timing.
- **Future capability, separately certified (DBA).** Marriage timing:
  - Vimshottari dasa, bhukti and antara lords (their maha, antar and pratyantar timelines are already certified, `certify_vimshottari.py`) signifying the 2, 7, 11 combination, with
    negatives weighed;
  - transits and ruling planets.
  It needs its own decision, source matrix and certification; it is not part of S2.

## 9. Signed owner response (recorded 2026-12-01)

Owner's exact response to the CEO's seven-decision approval and attestation request:

```text
I approve all seven decisions.

Personally read the three reference pages: YES 

Date of reading: 30/1102026

AI assistance during the actual source review: NO

Personally computed and matched both witness SHA-256 hashes: YES

I authorize recording my actual responses in GitHub.

Signature: Prashant Kumar
```

The seven approved decisions, as presented to the owner:

1. Any one of houses 2, 7 or 11 for natal marriage promise.
2. Retain the existing aspect convention as a disclosed ACE inference.
3. Develop DBA marriage timing separately.
4. Use published examples for doctrine and calculation testing.
5. Accept S2 certification criteria X1–X8.
6. Authorize KP-P activation after completing human verification.
7. Keep PR #75 open until S2 completion and final CEO approval.

The approved X1–X8 are ADR-0139 s13.1 at `e584cc1f9457bf2df43cfb558a9ff4f7c4af82d5`, with the CEO's stated safeguards:
synthetic negative indications must never be presented as genuine verified denial evidence, and genuine KP-P evidence must be
recomputed under its authoritative publication on both writes and checked reads. The prior KP-D deferral and no-denial-from-absence
decisions remain in force.

**Owner's subsequent date clarification (2026-12-01), verbatim:** `**30 November 2026**  confirmed`

**CEO recording note:** the signed response and explicit date clarification resolve the methodological questions in s7 and s8 and complete
the owner's human-review attestation for bounded KP-P. The original malformed date is retained verbatim above, with the confirmed date
recorded in s5. The owner has expressly confirmed personal reading, no AI assistance during the actual source review, and personally
computing and matching both hashes. These are the owner's declarations, not CEO-observed execution. The conditional S2 authorization
in decision 6 is now effective at the owner-review boundary. Record final acceptance and activation in ADR-0139 before rule allocation
and implementation, preserving the owner's wording, approved X1–X8 and stated safeguards. This is not a certification PASS for the
unimplemented S2 capability, nor merge authorization. The earlier s7 responses remain historical evidence. No implementation or
certification change is made by this worksheet update.

## Change history

| Version | Date | Change |
|---|---|---|
| 0.4.3 | 2026-12-01 | Status only: the attestation is bound into `kp_attestations.json` and KP-P is implemented (`ADR-0139` s15). No response or attestation text changed. |
| 0.4.2 | 2026-12-01 | Recorded owner's explicit confirmation of 30 November 2026 as the reading date; completed the human-review attestation record without changing the original signed response. S2 implementation remains pending. |
| 0.4.1 | 2026-12-01 | Recorded signed owner approval of all seven decisions, source-review declarations and conditional S2 authorization; reading-date clarification pending, no activation. |
| 0.4.0 | 2026-12-01 | s8: the source comparison s7 asked for (ten passages across nine witnesses, dependencies and variants kept), the aspect convention's support and measured effect, the published-example inventory, gaps, and a recommended bounded KP-P. No attestation filled; nothing activated. |
| 0.3.1 | 2026-11-30 | Recorded the owner's verbatim partial responses and CEO disposition; no attestation, rule activation or merge authorization inferred. |
| 0.3.0 | 2026-11-30 | KP-P only (`ADR-0139` s12): the checks, verifier record and activation steps cover KP-P alone; KP-D deferred, with L1, L5 and L6 kept in their distinct scopes; the approved KP locator format applied and implemented. |
| 0.2.0 | 2026-11-30 | Locators resolved against the rendered pages of the owner's reference copies (hashes recomputed and equal), in the CEO-recommended citation format. W-KP4's locators are corrected: L4 is printed p. 121 only; L5 concerns significators' sub-lords. New L6 is a natal denial passage on 4, 6 and 10. KP-D is reworded to L1's horary, single-party scope, with natal use an inference (N1). Edition and rights basis recorded as far as the copies show. |
| 0.1.0 | 2026-11-30 | Prepared, unfilled, on `ADR-0139` KD3: witness hashes and locators added to the completed research. |
