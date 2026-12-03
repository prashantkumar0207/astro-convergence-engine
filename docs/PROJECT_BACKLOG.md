# Astro Convergence Engine — Project Backlog

## Status Legend

- [ ] Not Started
- [/] In Progress
- [x] Completed
- [!] Blocked

---

# Phase 0 — Repository Foundation

- [x] Repository recovered
- [x] Tier-0 Numerical Kernel
- [x] HLKG Career Domain
- [x] Documentation Framework
- [x] Schemas
- [x] Examples
- [x] Validation Framework
- [x] Git Repository Cleanup

---

# Phase 1 — Core Intelligence

## M1 — Question Engine
- [ ] Canonical Question Parser
- [ ] Question Validator
- [ ] Domain Resolver
- [ ] Alias Resolver
- [ ] Intent Classification
- [ ] Question Object Builder

## M2 — Knowledge Engine
- [ ] HLKG Loader
- [ ] Domain Registry Loader
- [ ] Question Registry Loader
- [ ] Relationship Graph Loader
- [ ] Validation Rules Loader

## M3 — Inference Engine
- [ ] Rule Selection
- [ ] Astrology System Selection
- [ ] Dependency Graph
- [ ] Execution Planner

## M4 — Prediction Engine
- [ ] Evidence Collection
- [ ] Prediction Generation
- [ ] Confidence Scoring
- [ ] Explanation Generator

---

# Phase 2 — Astrology Systems

- [ ] Parashari
- [ ] KP
- [ ] Jaimini
- [ ] Nadi
- [ ] Bhrigu Nandi Nadi
- [ ] Numerology
- [ ] Lal Kitab
- [ ] Transit Engine
- [ ] Dasha Engine
- [ ] Divisional Charts

---

# Phase 3 — Validation

- [ ] Benchmark Dataset
- [ ] Historical Case Testing
- [ ] Cross-System Validation
- [ ] Accuracy Metrics
- [ ] Regression Tests

---

# Phase 4 — API

- [ ] Backend API
- [ ] Authentication
- [ ] Session Management
- [ ] Result Storage

---

# Phase 5 — Frontend

- [ ] Dashboard
- [ ] Question Input
- [ ] Prediction View
- [ ] Evidence View
- [ ] Timeline

---

# Phase 6 — Production

- [ ] CI/CD
- [ ] Docker
- [ ] Monitoring
- [ ] Releases
- [ ] Documentation Freeze

---

# Nonblocking discoveries (`ADR-0144` point 7)

- [ ] **CONVERGENCE: factor-cut separation across entity revisions** (`ADR-0143` s6, narrowed by s7).
  - At the factor cut, S counts units on different revisions of one entity separately, because the ratified underlying-factor
    identity carries the revision. S stays an upper bound and I is correct.
  - The chart cut is resolved (s7: the entity's shared origin, S = 1).
  - The factor cut may remain revision-specific (the CEO's direction). Whether revisions should share underlying factors is
    for a later work package.
- [ ] **CONVERGENCE: a bare falsy correlation input at `compute`** (`ADR-0146` s5).
  - `independence.require_structural` tests truth, so `0.0`, `None` or an empty container passes `compute` and is ignored. It
    can raise no figure, and `converge` refuses it at its entry.
  - Tightening WP-C2's own check is for a later work package.
- [ ] **CONVERGENCE: the label and factor-incomplete units** (`ADR-0146` s5).
  - The frozen label rule counts the systems that contribute units. A legacy factor-incomplete unit never raises S or I (CE15),
    but it does count as its system's unit, so moderate convergence can rest on one. The result reports the unit as unavailable.
  - Whether it should count towards the label is a decision for the CEO and the owner. Nothing was changed.
