<!--
Document status header - keep current on every edit.
-->
| Field | Value |
|---|---|
| Status | **PROPOSED. A record of candidate source witnesses only (`ADR-0130` s3).** Nothing here authorizes publication of any rule. |
| Version | 0.5.0 |
| Owner | Project Owner (`ADR-0051` D4) |
| Last updated | 2026-12-02 (s6: the permanent source-discovery directive, `ADR-0143`) |
| Review cadence | On any change to a witness, a locator or a rights decision |

# INTERPRETATION source witnesses

This records where source material for the first genuine rules comes from, what has and has not been checked, and what blocks
publication. It holds provenance, locators and hashes only. **It copies no source text, Sanskrit or English.**

Everything marked "read by Claude" below was read directly from the pinned file. Claude's reading is not independent
verification (`ADR-0130` s2.1; B4).

## 1. Witness W1: the Sharma edition, Volume I

| Field | Recorded | How established |
|---|---|---|
| Title page (PDF page 1) | *Maharshi Parasara's Brihat Parasara Hora Sastra*, Vol. I. Translation, commentary and annotation by Girish Chand Sharma. Sagar Publications, New Delhi | Read by Claude |
| Imprint (PDF page 2) | "© Publishers". First published 1994; reprinted 1995; reprint 1999. Published by Narinder Sagar for Sagar Publications | Read by Claude. This corrects the earlier "1994 (reprint 1998)". |
| The owner's copy | A PDF in the owner's Google Drive Books folder (`Brihat.pdf`), 20,110,607 bytes, 657 PDF pages. Its Drive link is deliberately not recorded here: this repository is public, and the link opens a copyrighted book. | Downloaded through the owner's link on 2026-11-20 |
| **Witness SHA-256** | `3c63c1a22d5fec46624dd0f865e4cf35c2ac63e61b84485622f81b4a8175c3af` | Computed from the download |
| Other digests | MD5 `2d37b3221c64b27251628644ff7664bd`; SHA-1 `58b8beb331e72a411cdc61ac7f6934c24b3103f1` | Computed |
| Provenance of the copy | Byte-identical to Internet Archive item `brihatparasarahorasastrawithenglishtranslationgirishchandsharmavolume1_547_G` (collections `digitallibraryindia`, `JaiGyan`), whose published MD5 and SHA-1 match. The PDF's own metadata names Internet Archive as its producer (2025-08-26) | Both files hashed and compared byte for byte |
| Chapter | **Chapter 26**, "Effects of the Bhava Lords" (Sanskrit colophon heading numbered 26), opening on printed page 275 (PDF page 283) | Read by Claude on the chapter's opening page. The contents page swaps the titles of chapters 26 and 27; its descriptions and page numbers are right. |
| Page offset | PDF page = printed page + 8 | Checked at printed pages 275, 325, 326, 327, 329 and 341 |
| Layers on each page | (a) the Sanskrit verse with its number; (b) Sharma's English translation; (c) Sharma's notes, for most verses, including example charts of named real people (printed page 327) | Read by Claude. Layer (c) is never used: ACE records are synthetic. |

### 1.1 Verified locators: the lord of the 10th house in houses 1 to 5

| Verse | The 10th lord placed in | Printed page | PDF page | Locator, in the registry's format |
|---|---|---|---|---|
| 109 | the 1st house | 325 | 333 | `chapter 26, verse 109, page 325` |
| 110 | the 2nd house | 325 (its translation ends, and its notes run, on 326) | 333 | `chapter 26, verse 110, page 325` |
| 111 | the 3rd house | 326 | 334 | `chapter 26, verse 111, page 326` |
| 112 | the 4th house | 326 | 334 | `chapter 26, verse 112, page 326` |
| 113 | the 5th house | 326 (its notes run on to 327) | 334 | `chapter 26, verse 113, page 326` |

Read by Claude, verse number and house in each. Verses 118 to 120 (the 10th lord in the 10th to 12th houses) were read on printed page
329, so the whole sequence of verses 109 to 120 lies on printed pages 325 to 329 (PDF pages 333 to 337), as the CEO reported. Verses 114
to 117 were not read and are outside the authorized five.

## 2. Other witnesses

| Witness | What was checked | Limit |
|---|---|---|
| X1: enjoylearningsanskrit.com, BPHS chapter 24 | The Sanskrit of verses 109 to 113, one house per verse | Numbers this chapter 24; W1 numbers it 26. The verse numbers agree. No edition named; "All rights reserved". A cross-check only. |
| X2: Brihat Jataka of Varahamihira, tr. N. Chidambaram Iyer, Madras, 1885 (Wellcome Collection `afmgm695`) | Title, imprint and rights read from the record | Public Domain Mark. It is not BPHS. |
| W1 Volume II and the Books folder, in the owner's Drive | **Not accessible.** Both redirect to Google sign-in, and the Drive connected to this session (another account) reports them not found | An account-permission restriction. Not needed for verses 109 to 113. |
| Earlier printed Sanskrit editions on the Internet Archive, including Bombay 1899 (Subodhini) and Khemraj 1923 | Listed by the archive's search only | Not opened, and not assessed for rights. Possible independent Sanskrit witnesses. |

Chapter and verse numbering differs between editions, so every locator names its edition.

## 3. Rights: what each layer is

| Layer | Status as recorded | Consequence for the repository |
|---|---|---|
| (a) The Sanskrit verses | A classical text, not the work of a modern author. Whether this edition's setting of it carries any edition right is not established here. | The owner decides (B1). |
| (b) Sharma's English translation | A modern translation; the imprint reads "© Publishers" (Sagar Publications), first published 1994 | Never reproduced or closely paraphrased in the repository. |
| (c) Sharma's notes | Modern commentary, same imprint | Never reproduced, and never a rule source. |
| The Internet Archive item's CC0 label | Applied by the uploader | **Not a rights basis.** It is not a licence from the rights holder. |

## 4. Blockers to publishing any genuine rule

| # | Blocker | State | Who resolves it |
|---|---|---|---|
| B1 | The rights basis: for example, rules stated in ACE's own words from the Sanskrit, citing W1 by locator and quoting nothing; or a licence from Sagar Publications; or a public-domain Sanskrit witness instead | **Open** | The owner |
| B2 | A witness pinned by its SHA-256 | **Hash recorded** (s1). The owner confirms W1, with this hash, as the witness | The owner |
| B3 | The locators of the passage read directly in W1 | **Read by Claude** for verses 109 to 113 (s1.1). Independent confirmation is part of B4. | Claude (done); the verifier |
| B4 | A named independent verifier, who is not Claude, who reads the verses at these locators and checks each rule's statement, locator, condition, domain and polarity, with their own transcription | **Open** | The owner |
| B5 | The rule count | **Five** (verses 109 to 113), as the owner's Stage 2 preparation authorization sets | Settled for preparation |
| B6 | Verse 109 states both favourable and adverse effects; a rule carries one polarity, with no mixed value | **Open**: one rule with one polarity, or one rule per effect | The owner, with the verifier |
| B7 | The criteria S2-1 to S2-3 cited in the owner's authorization are not defined in the repository | **Open**: their text is needed before the rules can be checked against them | The owner or the CEO |


## 5. Stage 2 provisional source publication (PR #67; not merged)

**Status: PROPOSED, subject to independent CEO review and separate owner merge authorization.** The
original independent human-verifier requirement is not fulfilled. ChatGPT is the temporary
owner-authorized builder and cannot independently certify its own implementation.

### 5.1 Previously fixed Stage 2 criteria (exact text)

- **S2-1:** Edition, publication information and rights basis verified.
- **S2-2:** Exact witness scan SHA-256 pinned; chapter, verse and page references checked directly.
- **S2-3:** Named non-Claude verifier independently checks transcription, conditions, polarity and interpretation.

S2-1: edition and publication facts checked; source-use policy restricts ACE to originally written
English descriptions and precise citations, without reproducing modern translation, commentary or
scanned pages. No publisher licence or blanket legal clearance is claimed. S2-2: two source
scans pinned, the locators inspected by AI. **S2-3: UNMET.** A proposed, strictly limited
AI-assisted exception would permit citation-only provisional publication, not human
certification, rule application or predictive performance claims. It does not declare S2-3 satisfied.

### 5.2 W2 and comparison

- W2: Pt. Devachandra Jha, Brihat Parashara Hora Shastra with Sudha commentary; Kashi Sanskrit
  Series 220, Chaukhamba Sanskrit Sansthan, third edition 1982.
- W2 owner-controlled PDF SHA-256:
  60f2407c3e924b3052ff2f92f912ad6c1c859eb9e9b9de9550d59664e4f8f54e.
- W2 locators: chapter 25, verses 109-113, printed page 136 (PDF page 168).
- W1 remains Sharma Volume I, SHA-256 3c63c1a22d5fec46624dd0f865e4cf35c2ac63e61b84485622f81b4a8175c3af;
  chapter 26, verses 109-113, printed pages 325-326, PDF pages 333-334.
- W1 verse 109 first line describes learning, fame, wealth and poetry; W2 instead describes
  learning and good qualities. Both describe childhood illness and later happiness and growth
  of resources. These are edition-specific readings, not one universal text.
- Verses 110-113 have separately cited readings; any unverified exact wording remains author-declared.
- Mishra Volume 1 page images were inspected: the examined house-lord chapter ends after the
  ninth-lord verses, closing at verses 104-107, without the corresponding tenth-lord sequence
  *in that chapter*. This does not establish absence elsewhere in the volumes.
- Original text, scans, copyrighted commentary and private Drive links are NOT published.

### 5.3 Fixed provisional publication scope

Five verses correspond to six single-polarity, grouped RUL identities, each with explicit
Sharma and Jha variants (12 records). Verse 109 is divided into positive and negative
outcomes with later-life and childhood qualifiers. No variant is automatically preferred.
Every RUL identity belongs to the original global append-only allocation history.
House counting and applicability remain unassessed: no rule is machine-applied.

All sourced records carry declared_by_author for transcription fidelity and source attribution,
not_assessed for applicability, and no measured performance. No verification attestation
is recorded. The original pinned synthetic snapshot and evidence boundaries remain unchanged;
a distinct pinned sourced snapshot is citation-only and cannot enter evidence, explanation
or prediction. INTERPRETATION remains unentered.

The Stage 2 package must maintain or strengthen Gate M and G1-G3, add Gate X refusals,
negative/mutation controls, pass CI, and undergo independent CEO review before any merge.

## 6. Reference access (`ADR-0140`)

- **The library.** The owner keeps a private reference library of primary and secondary astrology works, by school. It is read-only
  for ACE work: no file in it is modified, deleted, copied into a repository or committed.
- **What stays out of Git.** Machine paths, private Drive links and IDs, the PDFs, page images and source text. The repository records
  a witness by its SHA-256, its edition as the copy shows it ("not stated in the copy" when it shows none), and an exact locator.
- **Access and catalogue.** Access is configured per machine, outside the repository, read-only. A SHA-256 catalogue of every PDF is
  also kept outside Git, rehashing only new or changed files. A witness cited here must match its catalogue hash when it is read.
- **KP witnesses.** Readers III and IV (W-KP3, W-KP4) are recorded, with their hashes and locators, in `docs/KP_VERIFICATION_WORKSHEET.md`.
  KP locators use the six-part format of `ADR-0139` s12; BPHS locators keep `ADR-0130`'s.

- **Source discovery and acquisition (permanent owner directive, `ADR-0143`).**
  - Discovery of publicly available sources is permitted.
  - Every acquisition of material is owner-controlled.
  - No external correspondence, organizational verification requests, purchases, subscriptions or registrations are made.
  - Internal validation requirements are unchanged.

## 7. Source-first research (`ADR-0140`)

For every astrological calculation, interpretation, rule or methodology ACE adopts, in every school (Parashari, KP, Jaimini, Nadi,
Lal Kitab, Numerology, Muhurta, Prashna, Varshaphal and BTR):

1. **Primary sources first.** Consult the applicable primary works before AI knowledge or secondary sources.
2. **Compare where needed.** Compare editions, commentaries and competing methods.
3. **Record each source fully:**
   - its identity, edition and witness hash;
   - the exact locator;
   - its conditions, exceptions and context.
4. **Keep four kinds of claim apart:**
   - an explicit source statement;
   - an author's interpretation;
   - an ACE-defined inference;
   - an empirical finding.
5. **Preserve contradictions.** Contradictory teachings are kept, not reconciled arbitrarily.
6. **Keep the boundaries.** Schools stay separate, and so do domain architectures.
7. **Repetition is not corroboration.** Several books repeating one teaching are not independent evidence.
8. **Authority is not accuracy.** Textual authority is never evidence of predictive accuracy.
9. **Name the gaps.** Where the library is insufficient, record the specific missing source and the research gap.

Additional books never reopen a certified milestone by themselves. A material discrepancy they reveal is recorded here or in an
`OPEN_QUESTIONS.md` entry, for governed resolution.
