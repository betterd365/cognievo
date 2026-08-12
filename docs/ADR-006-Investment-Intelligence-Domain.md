# ADR-006: Investment Intelligence Domain

**Status:** Accepted (Freeze Period — Design Only, No Implementation)
**Date:** 2026-07-22
**Author:** Hermes (CogniEvo Architecture)
**Supersedes:** N/A
**Freeze Period:** 2026-07-14 → 2026-08-14 (Design Phase Only)

---

## Context

V4 Architecture defines a universal cognitive pipeline:
```
Observation → Truth → Belief → Decision → Execution
```

This pipeline is domain-agnostic by design. The current V4 system operates as a **stock screener** — a rule-based tool that filters A-shares, validates events, and scores candidates. However, the architecture's intent is to serve as a **cognitive platform** upon which domain-specific applications are built.

The first domain application is **Investment Intelligence** — a system that understands investment opportunities, generates investment judgments, and maintains investment cognition, rather than simply scoring stocks.

### Problem

Without an explicit Domain Application layer, the system risks:

1. **Tool confusion:** Investment Intelligence becomes conflated with the StockAnalyzer tool, leading to architecture erosion
2. **Belief fragmentation:** Investment theses, company beliefs, and theme beliefs have no canonical home
3. **Decision ambiguity:** The system generates stock scores but not actionable investment judgments
4. **Scope creep:** Investment logic bleeds into Kernel layers (Observation, Truth, Belief Engine, Decision Engine)

### Why Not Modify StockAnalyzer?

StockAnalyzer is a **tool** — one of many consumption endpoints. Investment Intelligence is a **cognitive system** that:

- Maintains persistent beliefs about companies and themes
- Tracks evidence chains (why we believe what we believe)
- Generates investment theses with explicit invalidation conditions
- Incorporates portfolio context into decision-making

Modifying StockAnalyzer to do this would be like upgrading a calculator to be an economist. The right architecture is to build the cognitive system on top of Kernel capabilities, leaving tools as tools.

---

## Decision

**Create the Investment Intelligence Domain as the first CogniEvo Domain Application.**

### Architecture Position

```
CogniEvo Kernel
│
├── Observation Layer (Universal — Domain Agnostic)
├── Truth Layer (Universal — Domain Agnostic)
├── Belief Engine (Universal — Domain Agnostic)
├── Decision Engine (Universal — Domain Agnostic)
│
└── Domain Applications
    │
    └── Investment Intelligence ← NEW
```

### Lifecycle

```
Capital Observation (from Kernel Observation Layer)
       ↓
Truth Evaluation (from Kernel Truth Layer)
       ↓
Theme Belief (Investment Domain State)
       ↓
Company Belief (Investment Domain State)
       ↓
Investment Thesis (Investment Domain State)
       ↓
Decision (from Kernel Decision Engine)
       ↓
Execution (from Kernel Execution Layer)
```

### What Investment Intelligence DOES

- **Understands investment opportunities** — synthesizes observations into structured beliefs about companies and themes
- **Generates investment judgments** — produces investment theses with confidence scores, evidence chains, and invalidation conditions
- **Maintains investment cognition** — tracks belief changes over time, logs evidence, updates confidence as new truths arrive

### What Investment Intelligence DOES NOT

- ❌ **Does NOT modify** Observation Layer
- ❌ **Does NOT modify** Truth Layer
- ❌ **Does NOT modify** Belief Engine Core
- ❌ **Does NOT modify** Decision Engine Core
- ❌ **Does NOT execute automatic trades**
- ❌ **Does NOT predict prices**
- ❌ **Does NOT replace investor judgment**

### Consumption Pattern

Investment Intelligence **consumes** Kernel capabilities exclusively:
- Observes → from Kernel Observation Layer
- Evaluates Truth → from Kernel Truth Layer
- Uses Belief Engine → updates Domain-specific beliefs as state
- Presents to Decision → fed into Kernel Decision Engine for final action

---

## Consequences

### Positive

1. Clear boundary between Kernel (universal cognitive infrastructure) and Domain (application-specific intelligence)
2. Investment logic has a canonical home independent of any single tool
3. Evidence-first belief system replaces opinion-based scoring
4. Portfolio context becomes a first-class concept
5. System can scale to other domains (enterprise analysis, industry research, business opportunity discovery) without Kernel redesign

### Negative

1. Added architectural complexity during freeze period (design overhead)
2. Existing V4 pipeline (Layer1→Layer3→Ranking→Execution) runs in parallel — dual maintenance risk
3. Evidence Integration introduces a new layer that must be designed carefully to avoid scope creep

### Neutral

- Sprint 0 (Domain Design) must complete before any implementation
- V4 Freeze is respected: no existing files are modified
- Schema Draft — not Schema Final — allows data-driven iteration post-08-14

---

## Compliance with V4 Invariants

| Invariant | Compliance |
|---|---|
| Observation does not directly modify Belief | ✅ Investment Intelligence routes through Truth Layer |
| Truth does not produce Action | ✅ Truth feeds Belief, not Decision |
| Learning only updates Belief | ✅ Evidence Integration updates Belief, not Decision |
| Execution does not modify Ranking | ✅ Execution is downstream of Decision |
| Decision is not responsible for Execution | ✅ Decision Engine is consumed, not owned |

---

## Related Decisions

- ADR-001: CogniEvo Kernel Architecture
- ADR-002: Belief Engine Design
- ADR-003: Decision Engine Principles
- ADR-004: Truth Layer Design
- ADR-005: V4 Architecture Freeze

## Appendix: Architecture Diagram (Conceptual)

```
                        ┌─────────────────────────────┐
                        │    Kernel Universal Layers   │
                        │  ┌──────┐ ┌─────┐ ┌──────┐ │
                        │  │Obser.│ │Truth│ │Belief│ │
                        │  │ Layer│ │Layer│ │Engine│ │
                        │  └──┬───┘ └──┬──┘ └──┬───┘ │
                        └─────┼────────┼───────┼─────┘
                              │        │       │
                    ┌─────────┴────────┴───────┘
                    │ Investment Intelligence Domain
              ┌─────┴──────────────────────────┐
              │  ┌──────────────────────────┐  │
              │  │ Evidence Integration     │  │
              │  │   Layer                  │  │
              │  └─────────┬────────────────┘  │
              │            │                    │
              │  ┌─────────┴────────────────┐  │
              │  │   Theme Belief Store     │  │
              │  └─────────┬────────────────┘  │
              │            │                    │
              │  ┌─────────┴────────────────┐  │
              │  │  Company Belief Store    │  │
              │  └─────────┬────────────────┘  │
              │            │                    │
              │  ┌─────────┴────────────────┐  │
              │  │ Investment Thesis Engine │  │
              │  └─────────┬────────────────┘  │
              │            │                    │
              │  ┌─────────┴────────────────┐  │
              │  │ Portfolio Context        │  │
              │  └──────────────────────────┘  │
              └────────────────────────────────┘
                        │
              ┌─────────┴────────┐
              │ Kernel Decision  │
              │ Engine           │
              └──────────────────┘
```
