# TAJIKA_ASPECT_V1 witness file: attribution and rights check

**Status:** evidence, published at the P3 design freeze (`ADR-0155` s5). Not a specification; `ADR-0155` s5 governs.

## Source and licence

Every rule value in `transcription_claude.json` is transcribed from W1: Balabhadra, *Hayanaratna: The Jewel of Annual
Astrology*, critical edition and translation by Martin Gansten (Brill, 2020), DOI `10.1163/9789004433717`, open access under the
Creative Commons Attribution 4.0 International licence (CC BY 4.0). The copy read has SHA-256
`d2c4eff162a9db71273e872e2e9dc7868095727d50679ea78b89e7f9367f4215`. No other witness is transcribed here.

## The file, unchanged

| File | SHA-256 | What it is |
|---|---|---|
| `transcription_claude.json` | `5e97ded61fc489c203fdcef0614202ad9c4aa919941d21800973e1f45cf5d696` | Claude's first transcription, sealed 2026-12-10 (`ADR-0155` s4) |

It is byte-identical to the hashed original: not edited, corrected or reformatted. `.gitattributes` keeps it from line-ending
conversion.

## Rights check

Checked field by field before publication, against the rule `ADR-0151` s7 set for P2's witness files.

**Present:**
- structured rule values: places, remainders, multipliers, divisors, points, orbs, limits and positions;
- locators and labels as printed;
- short descriptions of rules.

**Absent:** page images, scans, and material from W2 to W5.

**Disclosed:** the descriptions are condensed in Claude's words. A few single clauses follow the English translation's wording
closely; for example, T8's O1 rule and T9's future case. W1's CC BY 4.0 licence permits reuse with attribution, which this file
gives. The CEO may require a paraphrase; that would be a new file with its own hash, since this one is sealed.
