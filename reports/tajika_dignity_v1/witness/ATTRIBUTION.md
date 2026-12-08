# TAJIKA_DIGNITY_V1 witness files: attribution and rights check

**Status:** evidence, published at the P2 design freeze (`ADR-0151` s10). Not a specification; `ADR-0151` s10 governs.

## Source and licence

Every rule value in these files is transcribed from W1: Balabhadra, *Hayanaratna: The Jewel of Annual Astrology*, critical
edition and translation by Martin Gansten (Brill, 2020), DOI `10.1163/9789004433717`, open access under the Creative Commons
Attribution 4.0 International licence (CC BY 4.0). The copy both transcribers read has SHA-256
`d2c4eff162a9db71273e872e2e9dc7868095727d50679ea78b89e7f9367f4215`. No other witness is transcribed here.

## The files, unchanged

| File | SHA-256 | What it is |
|---|---|---|
| `transcription_claude.json` | `52aaae0300521a6a4d923afd3f6a0d7cf5f2ef86ed62894ab2ce2dc7863476f2` | Claude's first transcription, sealed 2026-12-05 (`ADR-0151` s3) |
| `notes_claude.md` | `c57e2bf684af0ceb1f9dacf7e764809ccc95a8286cde637c661aef6bb2eb9e62` | Claude's sealed reading notes (`ADR-0151` s3) |
| `transcription_ceo.json` | `07e7bed50650a893ad64630fdef4a03f955a74c5051619c362a135c104b63657` | The CEO's second transcription: the JSON block of PR #80 comment `7435933060`, exactly, without the block's trailing newline |

Each file is byte-identical to the hashed original. None has been edited, corrected or reformatted. `.gitattributes` keeps
them from line-ending conversion.

## Rights check (`ADR-0151` s7, ratified in s9)

Each file was checked field by field against s7's rule before publication.

**Allowed, and all that is present:**
- structured rule values (signs, planets, degrees, points and strength values);
- locators;
- labels as printed;
- short descriptions in the transcribers' own words.

**Barred, and absent from every file:**
- reproduced prose (source text or translation);
- page images and scans;
- material from W2 to W5.

The only quotation in `notes_claude.md` is from ACE's own `DP-045`.
