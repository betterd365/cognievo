# ADR-007: Belief Lifecycle Alignment

**Status:** Accepted (Freeze Period — Domain Contract v1.0)
**Date:** 2026-07-22
**Author:** Hermes (CogniEvo Architecture)
**Supersedes:** N/A
**Related:** ADR-006 (Investment Intelligence Domain), ADR-001 (CogniEvo Kernel Architecture)

---

## Context

CogniEvo Kernel defines a universal cognitive lifecycle:

```
Observation → Hypothesis → Validated Belief → Decision → Outcome → Learning
```

Investment Intelligence (ADR-006) introduced its own domain-specific lifecycle:

```
Observation → Truth → Hypothesis → Theme Belief / Company Belief → Investment Thesis → Decision
```

These two lifecycle definitions are **semantically aligned** but have different surface forms. Over time, this divergence will cause:

1. **Confusion in kernel consumption** — If Investment Domain Beliefs don't follow the Kernel's expected lifecycle states, Kernel utilities (decay functions, reporting, review triggers) can't be reused
2. **State mismatch** — Kernel expects beliefs to progress through states (Hypothesis → Validated → Weakening → Invalidated → Archived), but the Domain may introduce incompatible states
3. **Analytics breakage** — Cross-domain analysis (e.g., "how many beliefs are active across all domains?") requires a unified state machine

### Principle

**The Domain Application must not reinvent Kernel lifecycle states.** Investment Intelligence Beliefs are a specialization of Kernel Beliefs, not a new concept. The lifecycle states are inherited, not redefined.

---

## Decision

**All Domain Beliefs (ThemeBelief, CompanyBelief) and Domain Hypotheses must conform to the unified CogniEvo Belief Lifecycle:**

```
Hypothesis (tentative, ≤0.5 confidence)
    │ ≥3 independent evidence, consistent impact
    ▼
Validated Belief (confidence ≥0.6)
    │ evidence decays, no refresh
    ▼
Weakening (confidence <0.4)
    │ contradictory evidence, or invalidation condition triggered
    ▼
Invalidated (confidence <0.1)
    │ no activity for N days post-invalidation
    ▼
Archived (not queryable by default, kept for audit)
```

### State Definitions

| State | Definition | Confidence Range | Evidence Required | Can Generate Thesis? |
|---|---|---|---|---|
| **Hypothesis** | Tentative explanation of observed Truths, pending validation | 0.0–0.5 | ≥1 | No |
| **Validated Belief** | Evidence-supported persistent judgment | 0.6–1.0 | ≥3 independent sources | Yes |
| **Weakening** | Previously validated belief losing support | 0.1–0.4 | N/A | No (flag for review) |
| **Invalidated** | Contradicted by evidence or conditions triggered | <0.1 | N/A | No |
| **Archived** | Frozen for audit, no longer active | N/A (historical) | N/A | No |

### Transition Rules

| From | To | Trigger |
|---|---|---|
| Hypothesis | Validated Belief | ≥3 independent evidence sources, consistent directional impact, confidence ≥0.6 |
| Hypothesis | Archived | No new evidence for TTL period (default: 7 days) |
| Validated Belief | Weakening | Evidence decay → confidence drops below 0.4, OR contradictory evidence reduces confidence by ≥0.3 |
| Weakening | Validated Belief | New evidence arrives, recovers confidence above 0.5 |
| Weakening | Invalidated | Contradictory evidence confirms the belief is wrong, OR invalidation condition triggers, OR confidence <0.1 |
| Invalidated | Archived | No re-evaluation for 14 days after invalidation |
| Invalidated | Weakening | New evidence reopens the question (rare — requires explicit human review) |

### What This Means for Investment Intelligence

1. **ThemeBelief.status** and **CompanyBelief.status** now use exactly these 5 states. No custom states.
2. **InvestmentThesis** has its own lifecycle (draft/active/monitoring/invalidated/expired/archived) — this is separate from Belief lifecycle. Thesis states are domain-specific because a Thesis is a different object (a judgment, not a belief).
3. **Hypothesis** is not stored as a separate schema — it IS the initial state of a ThemeBelief or CompanyBelief. When a Hypothesis upgrades to Validated Belief, it's the same entity with a state change, not a new object.
4. **Investment Opportunity** is not a stored entity — it's a computed intersection (Thesis + Timing + Portfolio Context). It has no lifecycle state.

### Lifecycle Diagram

```
                    ┌──────────┐
                    │Observation│
                    └─────┬────┘
                          │ Truth Layer
                    ┌─────┴─────┐
                    │Truth (fact)│
                    └─────┬─────┘
                          │
              ┌───────────┴───────────┐
              │      Hypothesis        │ ← initial state
              │    (confidence ≤0.5)   │
              └───────────┬───────────┘
                          │
              ┌───────────┴───────────┐
              │   Validated Belief     │ ← ≥3 evidence, ≥0.6 confidence
              │    (confidence 0.6+)   │
              └───────────┬───────────┘
                          │
                    ┌─────┴─────┐
                    │ Weakening  │ ← decay or contradiction
                    │ (conf <0.4)│
                    └─────┬─────┘
                          │
                  ┌───────┴───────┐
                  │  Invalidated   │ ← confirmed wrong
                  │  (conf <0.1)   │
                  └───────┬───────┘
                          │
                    ┌─────┴─────┐
                    │  Archived   │ ← frozen, audit only
                    └───────────┘
```

---

## Consequences

### Positive

1. **Kernel reuse** — All decay functions, confidence calculations, and review triggers work identically across domains
2. **Unified analytics** — "How many active beliefs?" is a cross-domain question with a single answer
3. **Clear upgrade path** — Hypothesis→Belief transition is explicitly defined and measurable
4. **No state drift** — 08-14 after Sprint 1, no one can accidentally invent custom states

### Negative

1. **InvestmentThesis has a separate lifecycle** — This is correct (thesis is a domain object, not a belief), but adds complexity for new contributors who might expect a single lifecycle
2. **Hypothesis as initial state** — Means the initial belief creation always creates a Hypothesis, never a Validated Belief. Sprint 1 implementation must enforce this.

### Neutral

- InvestmentThesis lifecycle (draft/active/monitoring/invalidated/expired/archived) stays domain-specific
- Investment Opportunity remains a computed intersection, not a stored entity

---

## Compliance Check

| Domain Object | Lifecycle | Compliant? |
|---|---|---|
| ThemeBelief | CogniEvo Unified (Hypothesis→Validated→Weakening→Invalidated→Archived) | ✅ |
| CompanyBelief | CogniEvo Unified | ✅ |
| BeliefEvidence | No lifecycle (immutable records) | ✅ |
| InvestmentThesis | Domain-specific (draft→active→monitoring→invalidated→expired→archived) | ✅ per ADR-006 |
| Investment Opportunity | Computed, no lifecycle | ✅ |
| Portfolio Context | Snapshot-based, no lifecycle | ✅ |
