<!--
Document status header - keep current on every edit.
-->
| Field | Value |
|---|---|
| Status | **OPEN: awaiting the CEO's independent check at the P3 checkpoint** (`ADR-0155` s4). Claude's first transcription is sealed outside Git until the design freeze; only its SHA-256 is recorded in `ADR-0155` s4. |
| Version | 0.1.0 |
| Owner | Project Owner (`ADR-0051` D4); second transcription: the CEO's own check at the checkpoint (`DP-045` s12.2) |
| Last updated | 2026-12-10 (created under `ADR-0155`) |
| Review cadence | At the design freeze, and when the CEO returns the form |

# TAJIKA_ASPECT_V1: source locators and second-transcription worksheet (P3)

## 1. Purpose and limits

`DP-045` s12.2 requires every table and formula list P3 certifies to be transcribed twice. Claude reading twice guards against
misreading, not against a shared misunderstanding. The second transcription is the CEO's own check at the checkpoint: no Codex interface
is available in this session (`ADR-0155` s4). This worksheet gives the locators, the form and the protocol. It does not give Claude's
readings.

**Rights.** W1 is open access under CC BY 4.0. The structured values enter the repository at the freeze as data, with attribution
(`reports/tajika_aspect_v1/witness/ATTRIBUTION.md`). This worksheet holds locators and ACE's own words only: no page image.

## 2. The witness

| | W1 |
|---|---|
| Work | Balabhadra, *Hāyanaratna: The Jewel of Annual Astrology*, critical edition and translation by Martin Gansten |
| Edition | Brill, Sir Henry Wellcome Asian Series 19, 2020; open access, CC BY 4.0; ISBN 978-90-04-43371-7 (e-book) |
| SHA-256 of the copy Claude read | `d2c4eff162a9db71273e872e2e9dc7868095727d50679ea78b89e7f9367f4215` (rechecked 2026-12-10; equal to `DP-045` s2.1 and `ADR-0151` s2) |
| Pages | printed page = PDF page - 15 |
| Access | Open access from the publisher. If the CEO's file has another hash, record it on the form: the same edition in another file is acceptable if its printed pages agree |

## 3. Locators

Each key is one section of the form. Where W1 prints a rule in more than one form (a verse, an English table, a Sanskrit table), fill
what the key asks, as printed, without correction. A difference between forms is a finding, not an error to fix.

| Form key | Content | W1 printed pages |
|---|---|---|
| `T1_places` | Aspect places, counted inclusively; Samarasiṃha's and Vāmana/Haribhaṭṭa's values; the places without aspect; the four kinds | 161 to 165 |
| `T2_n1_constants` | The constant values by remainder and the difference column; the interpolation rule | 173 |
| `T3_tuka_table` | The table of remainders, multipliers, divisors and points, with Samarasiṃha's two rows | 174 to 175 |
| `T4_n2_easy_method` | Balabhadra's own method, by remainder | 175 to 177 |
| `T5_example_177` | The worked example without an aspect by place, and the value stated | 177 |
| `T6_n3_tuka` | Tuka's verse in translation: each remainder's rule, Samarasiṃha's two sextiles, the extent rule, Balabhadra's preference | 178 to 179 |
| `T7_orbs` | The orbs of light of the seven planets; any excluded body | 251 to 253 |
| `T8_orb_rules` | O1 (own orb, in front and behind); O2 (the swifter's orb in the strengths); O3 (twelve degrees); equality with the orb | 165 to 167, 181, 271, 275 |
| `T9_itthashala` | Swiftness; ongoing, perfected (with its limit in degrees) and the two future cases; different signs; ahead or behind; the two retrograde rules | 257 to 263 |
| `T10_examples` | Each example's planets and positions and the configuration W1 states | 263 to 267, 275 |
| `T11_strength` | The itthaśāla and īsarāpha twenty-point rules; the worked example's figures; the days-remaining rule | 271 to 275 |
| `T12_isarapha` | The one-degree rule; passing by less than a degree; Yādava's twelve degrees | 273 to 275 |

## 4. Protocol

1. **Sealed first transcription.** Claude transcribed the keys of s3 from W1 before this worksheet was committed. The file is held outside
   Git until the design freeze; its SHA-256 and size are recorded in `ADR-0155` s4. The freeze commit publishes it byte-identical, and the
   certifier checks the hash.
2. **The CEO's check.** The CEO fills `docs/TAJIKA_ASPECT_V1_TRANSCRIPTION_FORM.json` from W1 and returns it on the P3 pull request (a
   comment with the filled JSON), with the hash or description of the copy used. Done before reading
   `reports/tajika_aspect_v1/witness/`, `reports/tajika_aspect_v1/freeze.json`, `engine/varshaphal/tajika_aspect.py` or `DP-045` s7.4 to
   s7.6, it is a blind second transcription. Done after, it is a check, not a blind transcription. The CEO states which.
3. **Reconciliation.** `python reports/tajika_aspect_v1/reconcile.py <filled form>` compares every cell with Claude's transcription and
   lists each disagreement with its locator. A rule written in another but equal form (for example `45 - 3f/2` and `(90 - 3f)/2`) is
   compared by value at the 31 points `f = 0, 1, ..., 30`.
4. **A disagreement** is settled by the CEO's reading of W1 at the locator and recorded in a delta. It is never settled by changing a
   frozen value to make a gate pass.

## 5. What a cell holds

- Integers, or exact rationals written `n/d`. Degrees of arc unless stated.
- A rule as a formula in `f` (the remaining degrees after whole signs) or `d` (the whole difference), with `r` the whole signs.
- `null` where W1 does not settle the cell, with the reason in `notes`.

## Change history

| Version | Date | Change |
|---|---|---|
| 0.1.0 | 2026-12-10 | Created under `ADR-0155` s4. |
