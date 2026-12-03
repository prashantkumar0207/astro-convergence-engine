<!--
Document status header - keep current on every edit.
-->
| Field | Value |
|---|---|
| Status | OWNER APPROVAL RECORDED (s12). CEO PASS on v2.0.0 with four owner-approved clarifications; governing acceptance ADR and specification ratification pending before WP-C1 code. The proposal text is retained as history. Only WP-C1 implementation and certification are authorized after the governing record is made. |
| Version | 2.0.1 |
| Owner | Project Owner (`ADR-0051` D4) |
| Last updated | 2026-12-01 |
| Review cadence | On each owner or CEO decision taken on it |

# DP-043. CONVERGENCE: architecture, semantics and certification plan

Written under `ADR-0141`: "proceeding with CONVERGENCE architecture decisions and certification planning. CONVERGENCE implementation
remains subject to approval of its architecture and fixed exit criteria." Everything below is a proposal.

## 1. Where CONVERGENCE stands

| Requirement (Q8 matrix s8; `ADR-0139` s6) | State on 2026-12-01 |
|---|---|
| INTERPRETATION exit | Met (`ADR-0138`) |
| Two independently certified analytical systems | Met: Parashari (`ADR-0133` to `ADR-0138`) and KP (`ADR-0139`, merged at `057cb62`) |
| Provenance graph populated and complete | Recorded at creation since `ADR-0122`. It is not complete for CONVERGENCE: it holds no factor dependencies (s4) |
| The G1 audit seams M-04, M-05, M-09 | Resolved (PRs #44 to #46) |
| The independence design's s11 decisions; H8 ratified; the design approved | Open (s7, s8) |

**Retained from 1.0.0 (unchanged by the CEO's review):**
- a structural-only V1: no measurement, real data, confidence or prediction;
- school isolation;
- checked reads only;
- rebuild-on-demand;
- separate conflict reporting;
- a result with BTR absent.

**Normative constraints this paper keeps:**
- H8 s2 to s5, s10, s12, s14;
- H4 s10 and s11: UNKNOWN is never INDEPENDENT, and CORRELATED comes only from measurement;
- the independence principle (`ADR-0021` D5).

## 2. What the current graph can and cannot express (unchanged findings)

| # | Finding (from the code) | Consequence |
|---|---|---|
| G-A | ASTRONOMICAL nodes are evaluated rule facts, keyed by fact text and profile, not underlying factors | Two systems that read the same planet share no node; any count over them over-states separation |
| G-B | DERIVED_CHART identity has no profile: one birth's KP chart and Parashari D1 chart are one node | The shared origin and the profile-specific charts are not distinguished |
| G-C | The store refuses to relate a KP item and a Parashari item (H4 s3; `ADR-0139` s10) | CONVERGENCE relates items itself, over checked reads and graphs |
| G-D | No two systems' genuine rules share a conclusion, and no rule carries a governed proposition | Cross-system agreement is undefined until claims are aligned (s6) |

## 3. Support semantics (answers H1)

**3.1 Why paths are wrong.**
- **The counterexample.** Rule A requires Jupiter AND Saturn; rule B requires Venus AND Saturn. Vertex-disjoint paths can route
  Jupiter→A and Venus→B and return 2, though Saturn is mandatory for both: one wrong Saturn invalidates both.
- **The flaw.** A path is one way an item is reached; an item depends on all of its inputs at once.
- **The replacement.** Independence is therefore defined over each item's complete dependency set, not over paths.

**3.2 Support unit.** One or more checked evidence items treated as one contributor. Items are merged into one unit when they are:
- linked by a recorded derivation or recomputation (`derived_from`, `recomputes`);
- or duplicates: the same rule version, entity, chart and evaluated facts.

A unit never counts twice.

**3.3 Dependency set.** For a unit u and a declared cut c, D_c(u) is the set of graph nodes, of the kinds c counts (3.4), that u
transitively depends on.

| Condition | Treatment |
|---|---|
| AND (several conditions; activation conditions) | every factor any conjunct read is mandatory |
| OR within a condition (e.g. KP-P: the sub-lord signifies 2 or 7 or 11) | the **full read-set** of the evaluation is mandatory: every factor the evaluator read to decide the disjunction, satisfied disjuncts and not |
| Negated and absent facts | a factor read to establish an absence is in the read-set |
| A derived or recomputed item | its ancestors' dependency sets are in its own |

- **No minimal witness sets.** Taking only the minimal witness of a satisfied disjunct would shrink dependency sets and raise
  separation. That is not used: it needs a proof per evaluator that the unread disjuncts cannot change the outcome. It is recorded as
  a possible later decision.
- **One failure model throughout.** A unit is invalidated if any member of its dependency set fails.

**3.4 Cuts.** A cut names which node kinds count as shared failure points.

| Cut | Counts as shared | Effect |
|---|---|---|
| **factor** (default) | underlying factors (s4), rule versions, evidence ancestors | Two units sharing Saturn, a rule or an ancestor are not separated. Origin, charts and profile conventions are below the cut: recorded, disclosed, not counted |
| **chart** | the factor cut's kinds, plus the shared origin and profile-specific charts | Every natal unit of one entity shares the origin: separation is 1 |

- **Not offered.** The ephemeris cut, and a "rule only" cut that ignores shared factors.
- **Monotone.** A stricter cut counts more kinds, so separation can only fall.
- **Conventions.** An ayanamsa or house system is never a failure point at the factor cut. Counting a shared convention would make
  every same-profile pair dependent, and every pair of *different* conventions look separated: different conventions would
  manufacture separation. The CEO's H2 forbids exactly that.

**3.5 The three figures, never collapsed (answers H3).** For the units supporting one aligned proposition with one polarity:

| Figure | Definition | What it is |
|---|---|---|
| N, raw count | the number of checked items (and, separately, of units) | always reported; an over-count |
| S_c, structural separation | the maximum number of units whose dependency sets at cut c are pairwise disjoint (maximum set packing) | the **upper bound** on independence. Measurement can only lower it (design s6), so it is never a lower bound and never called "independent" |
| I, conservative independence | the maximum number of units that are pairwise **INDEPENDENT** in H4 s10's positive sense: different systems, complete recorded lineage and factors, disjoint inputs, no shared origin, no derivation path. UNKNOWN never counts | the **lower bound**. One unit counts as 1; none as 0 |

- **The bound pair** (Q8 exit criterion) is (I, S_c), at cut c. N is reported beside it, and N ≥ S_c ≥ I always.
- **On one entity's natal chart,** every pair shares the origin, so I ≤ 1 in V1. This is the honest consequence of H4 s10 and
  `ADR-0134` D6-c, not a defect.

**3.6 Pair classes, with exact denominators.** Over U units there are P = U(U−1)/2 pairs. Each pair has exactly one class:

| Class | When |
|---|---|
| DERIVED | a recorded derivation; it never survives into separate units, so it is reported as merged |
| SHARED | a shared dependency at cut c |
| INDEPENDENT | H4-positive |
| UNKNOWN | separated at c, but not H4-positive |
| CORRELATED | never in V1: no measurement |

- **What is reported.** The counts per class sum to P. The packing achieving S_c has P_S = S_c(S_c−1)/2 pairs, of which K are UNKNOWN.
- **Flag "independence unestablished".** Raised exactly when K > 0. In V1 it is raised whenever S_c ≥ 2.

**3.7 The minimal invalidating set.** The minimum hitting set of {D_c(u)}: the fewest shared factors whose failure invalidates every
supporting unit. This is the explanation the design's s9 asks for. Packing never exceeds it (S_c ≤ hitting size), and both are
reported.

**3.8 Computation, and where max-flow stays.**
- **Exact or refused.** Set packing and hitting set are exact. V1 refuses an analysis with more than 16 units per side rather than
  approximate.
- **Max-flow is kept only as a cross-check.** When every dependency set has exactly one element (single-factor cases),
  unit-capacity max-flow equals the packing, and the validator checks that equality.
- **Elsewhere,** max-flow is not used.

## 4. Factor identities and graph versioning (answers H2)

**4.1 Two factor layers.**

| Layer | Identity | Examples |
|---|---|---|
| **Underlying factor** (profile-independent) | entity, revision, chart origin, factor | Saturn's position at the instant; the lunar node axis (Rahu and Ketu are one factor); the ascendant; the midheaven |
| **Profile factor** | the underlying factor's identity, plus the profile | Saturn's sidereal longitude under KP_KRISHNAMURTI; the 7th Placidus cusp under KP; a whole-sign house under PARASHARI_LAHIRI |

- **Edges.** Each profile factor carries a `DERIVES_FROM` edge from its underlying factor, or factors: a cusp derives from the
  ascendant and midheaven.
- **Independence is counted at the underlying layer.** Two ayanamshas give two profile factors from one underlying factor, so they
  cannot manufacture separation.
- **The vocabulary is closed and governed.** The underlying factors and the profile-factor kinds are a hashed table, extended only by
  decision.

**4.2 Additive graph version 2.**
- **What it adds.** The node kinds UNDERLYING_FACTOR and PROFILE_FACTOR; a PROFILE_CHART node (chart under profile) deriving from the
  existing chart node; and their `DERIVES_FROM` edges.
- **History is not rewritten.** The existing chart node keeps its key and now means the shared chart frame of the origin. Every graph
  recorded under version 1 stays byte-identical.
- **Each evidence graph records its graph version.**

**4.3 Checked factor completeness.**
- **Recording.** At creation, each evaluator reports its read-set (3.3). The read-set is recorded as factor edges, with a
  factors-complete statement.
- **Checking.** On every write and checked read, the governed verifier recomputes the read-set from the kernel, as the natal and KP
  verifiers already re-derive items. Any difference, missing or extra, is refused.

**4.4 Legacy rows fail closed.**
- **Readable.** An item recorded under version 1 has no factors and stays readable exactly as before.
- **In CONVERGENCE.** It is factor-incomplete: its dependency set is "all": it shares with every unit, so it can raise N but never
  S or I.
- **Upgrade.** Only through a recomputation, which H4 s11 records as a new, linked item, never as an edit.

## 5. Result identity (deterministic)

A result's SHA-256 covers:
- the CONVERGENCE specification version and the decision entry it implements;
- the algorithm version;
- the graph schema version;
- the cut;
- the aligned proposition (s6);
- the entity, revision and chart;
- every contributing evidence ID with its record hash;
- every graph node and edge key used;
- the pin of every publication whose rule versions contribute, the KP fixtures and verified publications included.

Two runs on the same inputs give byte-identical results. Any changed input gives a different identity.

## 6. Claims, vocabulary and disagreement (answers H4)

**6.1 Claim alignment.** Each rule version carries an owner-approved claim, authored in the registry, never inferred from text:

| Part | Content |
|---|---|
| proposition | a closed vocabulary, e.g. `marriage.promised` |
| domain | jataka, prashna, … |
| scope | the entity and the chart class (natal D1) |
| timing class | untimed natal, or a dated window kind |
| qualifiers | e.g. the retrograde qualifier |

- **Compared only when compatible.** Two items are compared only when their proposition, domain, scope and timing class are equal and
  their qualifiers are compatible.
- **Incompatible items** are reported as not compared, never forced into agreement or conflict.
- **Polarity.** The same proposition with the same polarity supports; with opposite polarity, it conflicts.
- **Existing rules.** Adding a claim to a published rule is a new rule version, so RUL 1 to 13 are untouched.

**6.2 Synthetic never genuine.**
- **A genuine analysis** reads only items of genuine, admitted rule versions. Synthetic items are excluded and reported as excluded.
- **The certification battery** runs in a synthetic mode whose results are marked synthetic and cannot be presented as genuine.
- **Synthetic negatives** (e.g. RUL 12) are never genuine opposition.

**6.3 Could the sources have disagreed?** Different systems alone prove nothing. For each pair of supporting units, the answer is
"could have disagreed" only if both hold:
- each unit's system has an admitted rule of the **opposite** polarity on the same aligned proposition, evaluable on that chart;
- the two units are separated at the cut.

Otherwise the answer is "could not have disagreed: (reason)". On today's genuine rules every answer is "could not": no opposing rule
is certified for any proposition.

**6.4 Vocabulary (H8 s4), amended.**

| Label | Definition | V1 |
|---|---|---|
| insufficient evidence | fewer than two systems contribute genuine units to the proposition | produced (today's genuine rules) |
| conflict | both polarities have genuine units; each side reports its own (N, S, I), never netted | produced (synthetic mode) |
| moderate convergence | one polarity, from two or more systems, and I < 2 | produced (synthetic mode) |
| strong convergence | one polarity, from two or more systems, and I ≥ 2 | **unreachable in V1** (I ≤ 1 on one entity's chart); defined, and a gate proves it is not produced |

**Birth-data uncertainty is orthogonal.**
- Every result carries the origin's recorded certainty as a separate qualifier, never as a label in place of agreement or conflict.
- It never reads BTR.

## 7. The decisions (revised)

| # | Decision | Recommendation |
|---|---|---|
| C1 | Cut levels | Factor cut (default) and chart cut only, always reported; conventions never failure points at the factor cut (3.4) |
| C2 | Unknown relationships | No "tiered" counting. UNKNOWN pairs are separated structurally (they count in S) but never independent (never in I); per-class pair counts and the K-flag (3.6) |
| C3 | Correlation | Structural-only V1; any correlation input refused; threshold and minimum sample undecided until H2 measurement is authorized |
| C4 | Persistence | Rebuild on demand; the deterministic, hashed result identity of s5 |
| C5 | What the user sees | N, the bound pair (I, S_c), the cut, the minimal invalidating set, the pair classes and the flag, separately for each polarity; never one number; S never called independent or a lower bound |
| C6 | Factor decomposition | Two factor layers, graph version 2, checked completeness, legacy fail-closed (s4) |
| C7 | Chart identity | Keep the existing chart node as the shared frame; add profile charts additively (4.2) |
| C8 | Cross-system relation | CONVERGENCE relates items itself; the store's refusal stays |
| C9 | Claim alignment | Proposition, domain, scope, timing class and qualifiers (6.1) |
| C10 | Vocabulary | As 6.4: strong convergence defined but unreachable in V1; birth-data uncertainty orthogonal |
| C11 | Dependency semantics | Complete AND dependency sets; OR read-sets in full; set packing and hitting set; max-flow only as a cross-check (s3) |

**H1, H8.**
- **Recommendation.** Ratify `docs/H8_CONVERGENCE_SPEC.md` as amended by C1 to C11, and approve `docs/EVIDENCE_INDEPENDENCE_DESIGN.md`
  as amended by s3 and s4.
- **What this changes in them.**
  - The path count is replaced by set packing.
  - "Lower bound: path count" is replaced by "lower bound I, upper bound S".
  - The "tiered" counting is replaced by C2.

## 8. Fixed exit criteria (CONVERGENCE; amended)

| # | Criterion |
|---|---|
| CE1 | The result reports N and the bound pair (I, S_c), names its cut and minimal invalidating set, and answers "could have disagreed" per 6.3 |
| CE2 | S_c is the maximum set packing of complete dependency sets at c. It equals an independent brute-force validator on every battery case, the AND counterexample included (S = 1). Max-flow equals the packing on single-factor cases only |
| CE3 | The minimal invalidating set is a minimum hitting set, verified minimal by the validator; S_c ≤ its size |
| CE4 | Any correlation input is refused; a measured null correlation cannot raise any figure |
| CE5 | The pair classes partition the P pairs exactly. UNKNOWN never counts in I. CORRELATED never appears in V1. I counts only H4-positive INDEPENDENT pairs |
| CE6 | Each polarity has its own figures; nothing is netted |
| CE7 | A result is produced with BTR absent; birth-data uncertainty is an orthogonal qualifier |
| CE8 | Isolation: no system's code is imported; only checked, frozen evidence is read |
| CE9 | Every result decomposes into its units, items, systems, rules and shared factors, with no confidence, prediction or performance |
| CE10 | insufficient evidence, conflict and moderate convergence are each produced by a battery case. A gate proves strong convergence is not produced in V1 |
| CE11 | Determinism and identity: byte-identical results for identical inputs; the identity covers every element of s5 |
| CE12 | Every earlier gate preserved but for declared additions; mutation audit with no survivor; all certifiers, drift, C2 to C4, pytest with no skip; CI 4/4 |
| CE13 | Claims are compared only when compatible (6.1); incompatible claims are reported as not compared |
| CE14 | A genuine analysis reads no synthetic item; a synthetic-mode result is marked synthetic |
| CE15 | Legacy factor-incomplete units never raise S or I (4.4) |

**Mandatory adversarial cases** (each a gate case with a known answer; the work package in brackets):

| Case | Expected |
|---|---|
| shared required factor (A: Jupiter ∧ Saturn; B: Venus ∧ Saturn) | S = 1, hitting set {Saturn} (WP-C2) |
| profile-separated shared root (one body, two ayanamshas) | one underlying factor, S = 1 (WP-C1, WP-C2) |
| an OR condition reading a factor it did not use | the factor is in the dependency set (WP-C1) |
| incomplete legacy graph | depends on all; S and I unchanged by it (WP-C1, WP-C2) |
| duplicate and recomputed evidence | one unit (WP-C2) |
| incompatible claims (proposition, timing or scope differ) | not compared (WP-C3) |
| a synthetic negative beside a genuine positive | excluded from the genuine analysis (WP-C3) |
| a correlation input | refused (WP-C2) |

## 9. WP-C1 (factor nodes): measurable exit criteria, fixed before code

| # | Criterion |
|---|---|
| W1 | The closed factor vocabulary of 4.1 is a governed, hashed table, with a negative control for an unlisted factor |
| W2 | Each certified evaluator in use reports its full read-set (3.3): Parashari house-lord placement and KP signification. An independent read-set validator, written apart, agrees on all 144 synthetic charts for every certified rule, the OR case included |
| W3 | Graph version 2 is additive. Every version-1 graph and every existing gate's output (A to AE) is byte-identical, but for declared additions |
| W4 | Factors-complete items: the verifier recomputes the read-set on write and on checked read. A missing, extra or substituted factor is refused, and each check has a single-check control |
| W5 | Profile separation: the same body under two profiles gives two profile factors and one underlying factor; a gate shows the ayanamsa cannot separate them |
| W6 | Legacy fail-closed: a version-1 item reads as before and is reported factor-incomplete |
| W7 | No certified calculation lineage changes; no history is rewritten |
| W8 | A new gate with refusals and single-check controls; a mutation audit with no survivor; all certifiers, drift, C2 to C4, pytest with no skip; CI 4/4 |

WP-C2 (the computation; the independence-computation checkpoint) and WP-C3 (claims, result, vocabulary, explanation; CONVERGENCE
exit) get their own fixed criteria, drawn from s8, before code.

## 10. What the owner is asked to decide

1. C1 to C11.
2. Ratify H8 and approve the independence design, as amended.
3. CE1 to CE15 and the mandatory adversarial cases.
4. W1 to W8.
5. Authorization of WP-C1 after CEO review.

## 11. Resolution of the CEO's HOLD on 1.0.0

| HOLD | Defect in 1.0.0 | Resolution in 2.0.0 |
|---|---|---|
| H1 | Vertex-disjoint paths counted 2 for A = J ∧ S, B = V ∧ S | Complete AND dependency sets, OR read-sets in full (3.3); set packing and minimum hitting set (3.5, 3.7); max-flow only as a single-factor cross-check (3.8); CE2, CE3 and the validator amended |
| H2 | Profile-less factors; a migration risk | Underlying and profile factor layers (4.1); additive graph version 2 (4.2); checked completeness (4.3); legacy fail-closed (4.4); shared frame versus profile charts, without rewriting (4.2); conventions never manufacture separation (3.4) |
| H3 | Structural separation called a lower bound; "tiered" let UNKNOWN count | N, S_c (upper) and I (lower) kept apart (3.5); exact pair classes and denominators, and the K-flag (3.6); UNKNOWN never counts in I; C2, C5 and CE5 reconciled with H4 s10, s11 and D5 |
| H4 | Strong convergence promised but unreachable; claims aligned by key and polarity only | Strong convergence defined, proven not produced in V1 (6.4, CE10); alignment by proposition, domain, scope, timing and qualifiers (6.1, CE13); synthetic never genuine (6.2, CE14); birth-data uncertainty orthogonal (6.4, CE7); "could have disagreed" defined without assuming system difference (6.3) |
| Also | Identity and WP-C1 criteria | The result identity includes the specification, algorithm and graph versions and the exact evidence, graph and publication inputs (s5); W1 to W8 (s9); the mandatory adversarial cases (s8) |

## 12. Owner approval and CEO implementation boundary (2026-12-01)

The CEO issued PASS on DP-043 v2.0.0 at `de9db9abff8194554602eba4503e717fb2c396ab`, subject to the four clarifications below.
The owner replied verbatim: **"approved"** to the immediately preceding consolidated approval request. This approves the entire
request, including recording the decisions in GitHub. It is not a longer quotation attributed to the owner.

**Approved scope (the referenced request):**
1. Decisions C1–C11.
2. H8 ratification and the amended evidence independence design.
3. Exit criteria CE1–CE15 and all mandatory adversarial cases.
4. WP-C1 exit criteria W1–W8.
5. The four CEO clarifications below.
6. Implementation and certification of WP-C1.

Preserve all certified calculation lineage and existing evidence history. WP-C2 and WP-C3 remain subject to their respective
certification checkpoints. No merge, real-data application, prediction or confidence computation is authorized.

**CEO clarifications approved with the above request (control where the proposal differs):**

| Reference | Required clarification |
|---|---|
| s4.4 — Legacy evidence | Factor-incomplete rows cannot increase S or I, including when every row is incomplete. Report unavailable factor provenance explicitly. A verified recomputation must not inherit an irrecoverable unknown-factor penalty merely because it links to its historical predecessor. |
| s3.7–3.8 — Counting | A hitting set describes invalidation of recorded support, not proof that the underlying life-event proposition is false. Choose deterministic tie-breaking for equally optimal sets. |
| s6.1 — Claim alignment | Keep V1 comparison restricted to compatible untimed natal propositions. Future dated comparisons must consider actual temporal scope, not merely timing class. |
| s6.3 — Could have disagreed | Absence of a certified opposing rule means disagreement capability has not been established; it does not prove disagreement is impossible. Where no comparable pair exists, report not applicable. |

**Implementation boundary.** Before code, record this owner decision in the next governed ADR, ratify H8 and the independence design
with the accepted amendments, and reconcile the existing canonical execution-state and handoff records. Fix the WP-C1 design and
declared gate additions against W1–W8 without relaxing prior certification. Then execute WP-C1 only and return one consolidated
evidence packet for independent CEO exit audit. No other work package, merge, real-data use, rule allocation or predictive
capability is authorized by this approval. The proposal text of v2.0.0 is retained unchanged; this section records the decision,
and the ratified ADR and specifications will be the normative implementation authority.

## Change history

| Version | Date | Change |
|---|---|---|
| 2.0.1 | 2026-12-01 | Recorded the owner's exact approval response, the scope of the approved request, the four CEO clarifications and the WP-C1-only boundary (s12); no implementation. |
| 2.0.0 | 2026-12-01 | Consolidated revision for the CEO's architecture HOLD (H1 to H4): dependency-set semantics, factor layers and graph version 2, the three figures and the exact pair classes, claim alignment, the amended vocabulary, result identity, CE1 to CE15, W1 to W8 and the adversarial cases. |
| 1.0.0 | 2026-12-01 | Drafted after allocation (`9a7797d`), under `ADR-0141`. |
