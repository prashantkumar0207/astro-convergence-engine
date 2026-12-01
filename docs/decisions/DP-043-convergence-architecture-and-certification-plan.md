<!--
Document status header - keep current on every edit.
-->
| Field | Value |
|---|---|
| Status | OPEN - decision paper. Presents options and labelled recommendations for CONVERGENCE's architecture decisions, exit criteria and certification plan (`ADR-0141`). **DECIDES NOTHING.** No CONVERGENCE code is authorized by it. |
| Version | 1.0.0 |
| Owner | Project Owner (`ADR-0051` D4) |
| Last updated | 2026-12-01 |
| Review cadence | On each owner or CEO decision taken on it |

# DP-043. CONVERGENCE: architecture decisions and certification plan

Written under the owner's instruction of 2026-12-01 (`ADR-0141`): "proceeding with CONVERGENCE architecture decisions and
certification planning. CONVERGENCE implementation remains subject to approval of its architecture and fixed exit criteria."

## 1. Where CONVERGENCE stands

The Q8 matrix s8 (`ADR-0048`) and `ADR-0139` s6 set what CONVERGENCE needs:

| Requirement | State on 2026-12-01 |
|---|---|
| INTERPRETATION exit | Met (`ADR-0138`). |
| Two independently certified analytical systems | Met: Parashari (`ADR-0133` to `ADR-0138`) and KP (`ADR-0139`; PR #75, merged at `057cb62`). |
| The provenance graph populated and complete | Recorded at evidence creation for both systems since `ADR-0122`. Section 2 shows what it can and cannot yet express for CONVERGENCE. |
| The prerequisite seams (G1 audit M-04, M-05, M-09) | Resolved by PRs #44 to #46. |
| The independence design's s11 decisions | Open: C1 to C5 below. |
| H8 ratified; the independence design approved; the cut level and unknown-relationship policy decided | Open: C1, C2 and H1 below. |

**Scope of the first version: synthetic and structural.**
- **No data.** No real data, measured performance, confidence or prediction is permitted. CONVERGENCE V1 is therefore
  structural-only: it computes independence from the recorded graph, never from measurement.
- **BTR.** It produces a result with BTR absent (H8 s5).

## 2. What the WP-K1 evidence shows about the current graph

Four facts, each found in the code, constrain the design. None was visible before two systems' evidence existed.

| # | Finding | Consequence |
|---|---|---|
| G-A | An item's ASTRONOMICAL nodes are its **evaluated rule facts** (e.g. "house_lord_in_house (house 10, lord_of 10): …, lord Saturn, …"; "cusp_sublord_signifies (cusp 7, …): sub_lord Venus, …"), keyed by fact text and profile (`provenance_graph.astronomical_node`). They are not the underlying factors (Saturn's longitude, the 7th cusp). | The design's recommended **factor cut** cannot be computed as specified: two systems keyed on the same planet never share a factor node, so the lower bound would over-count. |
| G-B | A DERIVED_CHART node's identity is (entity, revision, chart label, varga), **without the calculation profile** (`IDENTITY_FIELDS`). The KP chart and the Parashari D1 chart of one birth are one node. | At the chart cut every natal item of one entity collapses to one path, across systems. This is conservative (never an over-count), but it is a unification the design's s3 forbids for astronomical facts. |
| G-C | The evidence store refuses to relate a KP item and a Parashari item ("they are not related", H4 s3; `ADR-0139` s10, K10). | CONVERGENCE cannot use the store's D6-c relationship classification across systems. It needs its own comparison, over checked reads and the graph. |
| G-D | No two systems' **genuine** rules share a conclusion. Parashari's admitted records are about the tenth lord's placement; KP-P is about marriage. No rule carries a governed topic: only free-text effect and domain. | Agreement across systems is undefined until claims are aligned. On today's genuine rules, the only honest result is insufficient evidence. |

## 3. The decisions

Each decision has options and a labelled recommendation. Every recommendation is a proposal.

### C1. The cut level (design s2, s11)

| Option | Effect |
|---|---|
| A | The factor cut as designed, after adding factor nodes (C6) |
| B | An **evaluated-fact cut** now: independence above the recorded evaluation facts. Disclosed as coarser than the factor cut; can over-count where two systems use one planet differently |
| C | The chart cut only: conservative; every natal item of one entity is one path (G-B), so cross-system convergence on one natal chart always reads 1 |

**Recommendation: A. The cut is always reported. The chart and rule cuts are available; the ephemeris cut is never offered.**
- **Default.** The factor cut is the default, and the only default that answers the user's question (design s2).
- **Until C6 is in place.** The factor cut is unavailable. A result then states "factor cut not computable" rather than silently
  falling back to option B.
- **Configurability.** Configurable per analysis among the offered cuts, always named in the output.

### C2. Unknown relationships (design s7)

| Option | Effect |
|---|---|
| Conservative | unknown pairs merge; with nothing measured, every lower bound is 1 |
| Reported | unknown pairs count separately; the unknown-pair count is reported |
| Tiered | structural disjointness at the cut counts; the unknown count is reported; a claim resting mostly on unmeasured pairs is flagged |

**Recommendation: tiered** (the design's own recommendation).
- **Flag threshold.** In V1 every cross-system pair is unmeasured, so every lower bound above 1 carries the flag. The threshold
  should be fixed now: flag when more than half the counted paths rest on unmeasured pairs.

### C3. Correlation threshold and minimum sample (design s6, s11)

**Recommendation: structural-only V1.** The only option open while no measured performance or real data is permitted.
- **No correlation input.** No `CORRELATED_WITH` edge is accepted. The threshold and minimum sample stay undecided until an H2
  ledger measurement is authorized.
- **The asymmetry rule is certified now.** Measurement may only lower the count. V1 must refuse any correlation input, and a gate
  must show that a null correlation cannot raise the count.

### C4. Persistence (design s11)

| Option | Effect |
|---|---|
| A | Rebuild on demand from the persisted provenance graph and checked reads; the result is a deterministic, hashed record, not stored |
| B | Persist each convergence result in a new append-only store |

**Recommendation: A.**
- **Why.** The graph is already persisted at creation (`ADR-0122`). A deterministic rebuild with a result hash is reproducible
  without a second store to protect.
- **When to revisit.** Persistence becomes a later decision once results must be cited over time.

### C5. What the user sees (design s5, s11)

**Recommendation: always the bound pair**, with:
- the cut;
- the minimum cut set;
- the unknown-pair count;
- the separate bound pair for conflicting evidence.

Showing only the lower bound hides the over-count risk that the bound pair exists to show.

### C6. Factor decomposition (new; G-A)

| Option | Effect |
|---|---|
| A | An additive graph amendment: each evaluated fact gains `DERIVES_FROM` edges from **factor nodes** (a body's sidereal position under its profile, a cusp, a house), recorded at creation from what the evaluator actually consumed. Earlier rows remain valid history without factor edges |
| B | Infer factors from fact text at convergence time |
| C | No factor nodes; adopt C1 option B permanently |

**Recommendation: A.**
- **The work.** It needs each evaluator (Parashari house-lord, KP signification) to report the factors it read, and a graph-schema
  amendment, each certified.
- **Why not B.** B is inference from text and is refused for the same reason the registry refuses free text.
- **Order.** This is the first implementation work package if CONVERGENCE is approved (WP-C1).

### C7. Chart identity across profiles (new; G-B)

**Recommendation: keep the chart node profile-less for now, and record it as a disclosed conservative unification.**
- **Why.** Both systems' charts do derive from one origin. The factor nodes of C6 carry the profile, so the factor cut separates
  them correctly.
- **The alternative.** Adding the profile to the chart identity would change every recorded graph key: a migration with no benefit
  at the recommended cut.

### C8. Cross-system comparison (new; G-C)

**Recommendation: CONVERGENCE compares items itself, never through `EvidenceStore.classify`.**
- **What it reads.** Checked reads (`store.load`) and checked graphs (`store.graph`) only.
- **How it relates items.** It relates two systems' items only through C9's claim alignment and C1's cut. The store's refusal stays:
  within-system D6-c classification and cross-system convergence are different questions.

### C9. Claim alignment (new; G-D)

| Option | Effect |
|---|---|
| A | A governed **claim key** on each rule version: a closed vocabulary of conclusions (e.g. `marriage.promise`, `career.status`) with a polarity, assigned in the registry by the authoring process, owner-approved per rule, never inferred from text. Two items agree when they share a claim key and polarity, and conflict when they share a key with opposite polarity |
| B | Align by domain alone: too coarse, every Jataka item would "agree" |
| C | Align by free-text effect: refused, inference from text |

**Recommendation: A.**
- **Existing rules.** Adding a claim key to a published rule is a new rule version, so RUL 1 to 13 are untouched until keyed
  versions are authored.
- **The honest V1 result.**
  - On genuine rules, CONVERGENCE V1 reports insufficient evidence for every conclusion, because no conclusion has rules from two
    systems.
  - The certification battery uses synthetic fixtures with shared claim keys.
  - A genuine cross-system result needs a genuine Parashari rule on a KP-P-aligned conclusion, or the reverse: a separate,
    source-first INTERPRETATION or KP work package.

### C10. The reporting vocabulary (H8 s4)

**Recommendation: structural definitions, with no numeric confidence:**

| Label | Definition |
|---|---|
| insufficient evidence | fewer than two systems contribute to the conclusion |
| conflict | both polarities are supported |
| strong convergence | one polarity only, from two or more systems, lower bound at least 2 at the reported cut, and not flagged under C2 |
| moderate convergence | one polarity only, from two or more systems, but lower bound 1 or flagged |
| unresolved birth-data uncertainty | the entity's origin certainty is below exact |

- **Conflict and agreement are reported together, never netted.** Conflict's own bound pair is reported beside agreement's.
- **Birth-data uncertainty.** This label reads the recorded origin certainty, never BTR.

## 4. H8's open questions and ratification

| H8 s7 question | Recommendation |
|---|---|
| Weights from historical performance; weighting before a sample exists | None in V1: no system is weighted; measured performance is not permitted |
| Whether an unmeasured system contributes | Yes, as a structural path, with "unmeasured" stated (C2's flag) |
| Reporting when systems disagree and none has a track record | Conflict, with each side's bound pair; no tie-break |
| Per-system detail by default | Yes: every result decomposes into its items, systems and rules (H8 s2) |

**H1. Ratifying H8.**
- **Recommendation.** Ratify `docs/H8_CONVERGENCE_SPEC.md` as amended by the decisions taken here, keeping its vocabulary and the
  Q8 exit criterion.
- **Already satisfied.** Its s6 "not satisfied" seams are resolved (PRs #44 to #46).
- **Approve the independence design** (`docs/EVIDENCE_INDEPENDENCE_DESIGN.md`) with C1 to C9.

## 5. Architecture (proposed)

**Package.** `engine/convergence/`, importing only `engine.evidence` (checked store reads, the provenance graph and the registry).
It imports nothing from `engine.parashari`, `engine.kp`, `engine.interpretation`, `engine.kp_interpretation` or `engine.projection`.
Each system's evidence is frozen before CONVERGENCE reads it (H8 s3).

**Steps:**

| Step | Does |
|---|---|
| select | the checked items of one entity, chart and claim key (C9) |
| graph | their checked graphs, merged |
| cut | the declared cut's node set (C1) |
| count | the maximum vertex-disjoint path count above the cut, by unit-capacity max-flow (design s4), separately for each polarity |
| explain | the minimum vertex cut (Menger) as the shared facts; whether the agreeing items could have disagreed (sources sharing no rule, and with different systems or facts above the cut) |
| report | a `ConvergenceResult`: the upper and lower bound per polarity, cut, minimum cut set, unknown-pair count and flag, label (C10), BTR absent, hashed; rendered by the explanation boundary as FACT and LIMITATION layers ending in the non-prediction text |

**Refusals:**
- any item not read through the checked store;
- any correlation input (C3);
- any real-data item;
- a cut not offered (C1);
- an item without a claim key (C9).

## 6. Fixed exit criteria (proposed; the Q8 matrix s8 made exact)

| # | Criterion |
|---|---|
| CE1 | The result reports the bound pair, names its cut and its minimum cut set, and states whether the agreeing sources could have disagreed (Q8 exit) |
| CE2 | The lower bound is the maximum vertex-disjoint path count above the cut, equal to an independent brute-force validator's on every battery graph |
| CE3 | The minimum cut set is minimal and equals the validator's minimum vertex cut size |
| CE4 | A measured null correlation cannot raise the count; any correlation input is refused in V1 |
| CE5 | Unknown pairs are counted and reported, never treated as independent (C2) |
| CE6 | Conflicts get their own bound pair and are never netted against agreement |
| CE7 | A result is produced with BTR absent |
| CE8 | Isolation: CONVERGENCE imports no system's code, and reads only checked, frozen evidence |
| CE9 | Explanation completeness: every result decomposes into its items, systems, rules and shared facts; it carries no confidence, prediction or performance |
| CE10 | Vocabulary coverage: every C10 label is produced by some battery case, and insufficient evidence for today's genuine rules |
| CE11 | Determinism: two independent runs give byte-identical results and hashes |
| CE12 | Every earlier gate preserved but for declared additions; mutation audit with no survivor; all certifiers, drift, C2 to C4, pytest with no skip; CI 4/4 |

## 7. Certification plan

**Gates** (the design's s12, made exact):
- a new gate on the independence computation over hand-built graphs: a chain, a fan from one factor, two disjoint chains, a
  diamond, a chart-cut collapse, a null correlation, unknown pairs, conflict beside agreement, and minimality of the minimum cut;
- a gate on results over store evidence: synthetic fixtures with shared claim keys across two systems, and every label;
- an isolation gate, by imports and input types.

**Validators.** An independent validator (brute-force minimum vertex cut over small graphs) is written apart from the
implementation. Every refusing check has a single-check control, and a mutation audit follows.

**Work packages, each with fixed criteria before code:**

| WP | Scope | CEO approval |
|---|---|---|
| WP-C1 | Factor nodes (C6): evaluators report the factors they read; the additive graph amendment; certified | at its exit |
| WP-C2 | The independence computation (CE2 to CE6) over hand-built graphs | the independence-computation checkpoint (Q8 matrix) |
| WP-C3 | Claim keys (C9), the result, vocabulary and explanation over store evidence (CE1, CE7 to CE11) | CONVERGENCE exit |

## 8. What the owner is asked to decide

1. C1 to C10 (or other options).
2. H1: ratify H8 as amended, and approve the independence design.
3. The fixed exit criteria CE1 to CE12.
4. Authorization of WP-C1, as the first CONVERGENCE work package, after CEO review.

## Change history

| Version | Date | Change |
|---|---|---|
| 1.0.0 | 2026-12-01 | Drafted after allocation (`9a7797d`), under `ADR-0141`. |
