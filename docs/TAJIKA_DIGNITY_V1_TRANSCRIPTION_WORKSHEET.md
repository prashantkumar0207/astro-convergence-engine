<!--
Document status header - keep current on every edit.
-->
| Field | Value |
|---|---|
| Status | **FROZEN** (`ADR-0151` s10). Both transcriptions agree in all 815 structured cells; O1 is owner-ratified (s9) and O2 and O3 CEO-approved (PR #80 comment `7456364206`). Both sealed files and the CEO's transcription are published unchanged in `reports/tajika_dignity_v1/witness/`, with their hashes and attribution. |
| Version | 0.5.0 |
| Owner | Project Owner (`ADR-0051` D4); second transcriber: ChatGPT as CEO (`ADR-0151` s1) |
| Last updated | 2026-12-06 (`ADR-0151` s11: the implementation reads these tables; G1 checks them cell by cell) |
| Review cadence | On the second transcription's arrival, at the reveal and reconciliation, and at the design freeze |

# TAJIKA_DIGNITY_V1: source locators and second-transcription worksheet (P2)

## 1. Purpose and limits

`DP-045` s12.2 requires every table P2 certifies to be transcribed twice, independently, before code. Gate G1 then requires the two to
be equal. The owner named the second transcriber: ChatGPT as CEO, working from the original witness and independently of Claude's
transcription (`ADR-0151` s1). This worksheet gives the locators, the form and the protocol. It does not give Claude's readings.

**Rights** (`ADR-0151` s7, the CEO's narrow clarification of `DP-045` s2.1).
- **Allowed:** structured transcriptions of W1's rule values enter the repository with CC BY 4.0 attribution: signs, planets, degrees,
  points and strength values, with locators and short descriptions in ACE's words.
- **Not allowed:** reproduced prose (source text or translation), page images, scans, or any material from W2 to W5.

This worksheet itself records only hashes, locators and ACE's own words.

## 2. The witness

| | W1 |
|---|---|
| Work | Balabhadra, *Hāyanaratna: The Jewel of Annual Astrology*, critical edition and translation by Martin Gansten |
| Edition | Brill, Sir Henry Wellcome Asian Series 19, 2020; open access, CC BY 4.0; ISBN 978-90-04-43371-7 (e-book) |
| SHA-256 of the copy Claude read | `d2c4eff162a9db71273e872e2e9dc7868095727d50679ea78b89e7f9367f4215` (rechecked 2026-12-05; equal to `DP-045` s2.1) |
| Pages | 1,045 PDF pages; printed page = PDF page - 15 (checked at printed 186 to 207 and 451 to 457) |
| Access | Open access. DOI `10.1163/9789004433717` (Brill); OAPEN library handle `20.500.12657/42540`; also listed in the Directory of Open Access Books. The CEO reads the original there, without any copy from Claude (`ADR-0143`). Record the SHA-256 of the copy used on the form. If it differs from the hash above, the same edition in another file is acceptable when its printed pages agree; the reconciliation states which copy each transcription used |

W1 is the only witness transcribed. It quotes the Tājika authorities verbatim, with verse numbers. W2 (Tājika Nīlakaṇṭhī, 1907 print)
and W5 (Raman, in copyright) are not transcribed for P2; W1 is not independent of W2 (`DP-045` s2.2).

## 3. Locators

Each row is one table of the form (s5). Where W1 prints a rule in more than one form (a verse in translation, an English table, a
Sanskrit table), each form is filled separately, as printed, without correction. Differences between forms are findings, not errors to
fix.

| Form key | Content | W1 printed pages | Authority quoted |
|---|---|---|---|
| `T1_domicile` | Sign rulers | 186 to 187 | Vāmana |
| `T2_exaltation` | Exaltation sign and degree; fall | 188 to 189 | Tājikayogasudhānidhi 4.16 |
| `T3_hadda` | Haddās (terms): five rulers and extents per sign | 188 to 191 | Saṃjñātantra 1.33 to 1.38 |
| `T4_decan` | Decan rulers; the two short rules; the name used for this dignity | 190 to 195 | Tājikālaṃkāra; Saṃjñātantra 1.30; Haribhaṭṭa |
| `T5_ninth_part` | Ninth-part (musallaha) starting signs; whose are the musallaha rulers | 194 to 197 | Tājikaratnamālā; Tājikayogasudhānidhi 4.6, 4.25; Saṃjñātantra 1.61 |
| `T6_friendship_F4` | Constant friends and enemies | 185 | Tājikasāra 73 |
| `T7_pancavargi` | The five dignities' values; every strength table and verse; exaltation strength; the divisor; the gradings | 186 to 187, 198 to 207 | Samarasiṃha; Grahajñābharaṇa; Saṃjñātantra 1.40; Tājikatilaka; Paddhatibhūṣaṇa 30, 31; Tājikasāra 74 to 76; Vāmana; Hillāja |
| `T8_triplicity_T1` | Triplicity rulers by day and by night | 451 to 453 | Tejaḥsiṃha (Daivajñālaṃkṛti 5.1); Maṇittha |
| `T9_stated_strengths` | Every strength figure W1 states for a planet | 204 to 207 | Balabhadra |

## 4. Protocol (blind, then revealed)

1. **Sealed first transcription.** Claude transcribed the tables of s3 from W1 before this worksheet was committed, and holds the file
   outside Git. Its SHA-256 is recorded in `ADR-0151` s3, with the SHA-256 of Claude's sealed reading notes. Neither file is shown to the
   second transcriber.
2. **Second transcription.** The CEO fills `docs/TAJIKA_DIGNITY_V1_TRANSCRIPTION_FORM.json` from W1 and returns it on the P2 pull request
   (a comment with the filled JSON), with the hash or description of the copy used. The CEO does not consult `DP-045` s7 and s8 while
   transcribing: they hold Claude's earlier readings of some of these tables (s6).
3. **Reveal.** Claude then commits the sealed files unchanged. Anyone can check them against the hashes in `ADR-0151` s3.
4. **Reconciliation.** A script compares the two transcriptions cell by cell. Every difference is settled against the printed page and
   recorded with its resolution and who confirmed it. Where W1's own forms disagree, the resolution and its reason are recorded.
5. **Freeze.** The reconciled tables, the settled G3 scheme, the references, the criteria, the negative controls and the holdout seed are
   frozen in `ADR-0151` before any P2 code.

## 5. The form

`docs/TAJIKA_DIGNITY_V1_TRANSCRIPTION_FORM.json`: every null is filled from the witness. Unreadable or ambiguous cells are written
`UNREADABLE: <why>`. A cell is never filled from another table, from memory or from `DP-045`.

## 6. Independence: what is and is not already exposed

`DP-045` (s7.1 to s7.3, s8.3 and s12.1), committed before this worksheet, states Claude's earlier readings of:
- the domicile rulers ("the classical scheme");
- the exaltation signs and degrees, with falls at the opposite points;
- every cell of the T1 triplicity table;
- the decan rule (Chaldean order from Mars) and the ninth-part rule (the standard navāṃśa), from which those cells follow;
- the F4 friendship groups;
- one set of twofold strength values per dignity, the exaltation-strength rule, the divisor and one grading;
- that Samarasiṃha names the fifth dignity triplicity;
- two of W1's strength statements (s12.1's G3 example).

So those cells are not blind for a reader of `DP-045`. Not stated anywhere in the repository:
- the haddā table;
- W1's printed tables as printed (English and Sanskrit), including their row labels;
- the Grahajñābharaṇa full values, the fourfold and fivefold schemes, and the Hillāja gradings;
- the decan and ninth-part verses as worded;
- W1's other strength statements.

The reconciliation reports which kind each disagreement or agreement falls in.

## 7. Second-transcriber record

| Field | Value |
|---|---|
| Transcriber | ChatGPT as ACE CEO |
| Copy used | The owner's library copy of W1. The CEO computed its SHA-256 independently: equal to s2 (6,020,289 bytes, 1,045 pages) |
| Date | 2026-12-05 |
| Returned at | PR #80 comment `7435933060`; its JSON block has SHA-256 `07e7bed50650a893ad64630fdef4a03f955a74c5051619c362a135c104b63657` |

## 8. Reconciliation record

Recorded in `ADR-0151` s8 (2026-12-05). The CEO's instruction (PR #80 comment `7436049343`) keeps Claude's sealed files outside Git until the owner decides O1. The sealed hashes were rechecked and are unchanged.

- **Result:** 815 structured cells compared; 815 agree; 0 differ. The comparison script's ability to fail is shown by 9 planted single-cell perturbations, all detected. The descriptive fields are consistent.
- **Independence:** 453 of the 815 cells were never stated in `DP-045`; the other 362 were exposed there (s6). One edition; both transcribers read the text layer.
- **Source discrepancies:** R1 to R10, with Claude's proposed resolutions for the CEO's approval (`ADR-0151` s8). Both transcriptions record R1 to R5; Claude found R6 and R7 against the page.
- **G3:** cannot be met as worded. The proposed replacement (known answers, W1's printed bounds, and the equality reading recorded as not satisfiable) waits on CEO approval.

## 8a. Freeze record

Recorded in `ADR-0151` s10 (2026-12-06). Each sealed file was checked against s7's rule (ratified in s9) and holds no barred
material. Both are published unchanged with the CEO's transcription, in `reports/tajika_dignity_v1/witness/`, with
`ATTRIBUTION.md`. The G1 reconciliation is reproducible there: `reconcile.py`, s8's script, byte-identical, and its output.
The resolved tables, the witness's own discrepancies and the frozen G3 answers are in `freeze.json`, from `derive_freeze.py`.
s8's statement that Mars has the highest supremum after Mercury is corrected in s10.2: it is Venus, 413/24.

## 8b. Implementation record

Recorded in `ADR-0151` s11 (2026-12-06). `engine/varshaphal/tajika_dignity.py` carries the resolved tables of
`freeze.json` as constants. G1 reruns `reconcile.py` and `derive_freeze.py`, hash-checked, and compares the engine's tables
with `freeze.json` cell by cell; one perturbed cell of each table is rejected. The witness files are unchanged. This
worksheet's content is unchanged: the tables, the witness and the reconciliation stand as frozen.

## 9. Change history

| Version | Date | Change |
|---|---|---|
| 0.1.0 | 2026-12-05 | Created under `ADR-0151`: locators, form and protocol. Claude's first transcription sealed outside Git. |
| 0.2.0 | 2026-12-05 | `ADR-0151` s7: the rights clarification; W1's public locators; the second transcription waits on page access. |
| 0.3.0 | 2026-12-05 | `ADR-0151` s8: second transcription received from the owner's library copy (the page-access wait is closed); s7 and s8 filled; reconciliation recorded. |
| 0.4.0 | 2026-12-06 | `ADR-0151` s10: frozen. The witness files published unchanged after the rights check; the freeze record (s8a). |
| 0.5.0 | 2026-12-06 | `ADR-0151` s11: the implementation record (s8b). No table, witness or reconciliation changed. |
