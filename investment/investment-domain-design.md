# Investment Intelligence Domain Design v1.0

**Status:** Draft (Freeze Period — Subject to Change)
**Date:** 2026-07-22
**Phase:** Phase 0 — Domain Definition (Design Only)

---

## 1. Domain Overview

Investment Intelligence is the first **Domain Application** built on CogniEvo Kernel. It transforms universal cognitive capabilities (Observation, Truth, Hypothesis, Belief, Decision) into investment-specific intelligence.

### Core Purpose

Transform raw market observations into structured investment beliefs, enabling human-in-the-loop investment decisions with transparent reasoning and explicit confidence.

### Domain Language

All domain terms used in this document are precisely defined in **`investment-language.md`**. Before writing code or extending this design, read that document first to ensure vocabulary alignment. Key terms: Observation → Truth → Hypothesis → Belief → Evidence → Investment Thesis → Candidate → Investment Opportunity.

### Design Principles

1. **Human Decision Augmentation** — The system informs, never replaces, the investor
2. **Evidence-First** — Every belief must have traceable evidence, not opinion
3. **Explicit Uncertainty** — Confidence scores, risk factors, and invalidation conditions are mandatory
4. **Domain Purity** — Investment Intelligence consumes Kernel capabilities; it does not modify them
5. **Composability** — Company beliefs, theme beliefs, and investment theses are independent, composable objects

---

## 2. Domain Boundary

### 🟢 IN SCOPE — Investment Intelligence IS responsible for

| Capability | Description |
|---|---|
| **Understanding Investment Opportunities** | Synthesize capital observations, industry truths, and technical signals into structured beliefs about companies and themes |
| **Generating Investment Judgments** | Produce investment theses with confidence scores, risk assessment, and invalidation conditions |
| **Maintaining Investment Cognition** | Track belief changes over time, log evidence provenance, update confidence as new truths arrive |
| **Evidence Chain Management** | Record why each belief exists, what supports it, and what would weaken it |
| **Portfolio Context Awareness** | Incorporate current holdings, exposure, and risk constraints into investment judgments |
| **Investment Memory** | Persistent storage of company beliefs, theme beliefs, and historical investment theses |

### 🔴 OUT OF SCOPE — Investment Intelligence IS NOT responsible for

| Non-Capability | Rationale |
|---|---|
| **Automatic Trading** | Belongs to Execution Layer; Investment Intelligence informs, does not execute |
| **Price Prediction** | Cognitive systems reason about value and opportunity, not price targets |
| **Replacing Investor Judgment** | Human Decision Augmentation — the investor always makes the final call |
| **Modifying Kernel Layers** | Observation, Truth, Belief Engine, Decision Engine are universal; Investment Intelligence consumes them |
| **Real-Time Market Making** | Designed for investment cadence (minutes to days), not HFT |
| **Generating "Buy/Sell" Signals** | Outputs investment theses with confidence, not binary trading signals |
| **Stock Screening** | Screening is a tool (StockAnalyzer); Investment Intelligence is a cognitive system |

### Boundary Enforcement

Any proposed feature that falls in the OUT OF SCOPE list must be rejected or routed to the appropriate Kernel layer. This boundary is enforced during design review and Sprint Planning.

---

## 3. Domain Architecture

### 3.1 Layer Architecture

```
┌──────────────────────────────────────────────────────┐
│              Kernel Consumption Layer                  │
│  (Observation Events → Truth Statements → Belief API) │
└─────────────────────────────────────────────────────┘
                        │
┌───────────────────────┴───────────────────────────────┐
│               Evidence Integration                      │
│  - Evidence collection & classification               │
│  - Evidence → Belief mapping                          │
│  - Confidence calculation from evidence strength      │
│  - Evidence decay & refresh                           │
└───────────────────────┬───────────────────────────────┘
                        │
┌───────────────────────┴───────────────────────────────┐
│               Theme Belief Store                        │
│  - Theme ontology & hierarchy                          │
│  - Per-theme beliefs with confidence                   │
│  - Theme-level evidence aggregation                    │
│  - Cross-theme correlation                             │
└───────────────────────┬───────────────────────────────┘
                        │
┌───────────────────────┴───────────────────────────────┐
│              Company Belief Store                       │
│  - Per-company beliefs (growth, risk, moat, etc.)     │
│  - Company → Theme mapping                             │
│  - Company-level evidence chains                       │
│  - Historical belief tracking                          │
└───────────────────────┬───────────────────────────────┘
                        │
┌───────────────────────┴───────────────────────────────┐
│            Investment Thesis Engine                     │
│  - Thesis generation from beliefs                      │
│  - Confidence calculation & risk assessment            │
│  - Invalidation condition definition                   │
│  - Thesis lifecycle (draft → active → expired)        │
└───────────────────────┬───────────────────────────────┘
                        │
┌───────────────────────┴───────────────────────────────┐
│              Portfolio Context                          │
│  - Current holdings & exposure                         │
│  - Risk aggregation across positions                   │
│  - Concentration limits                                │
│  - Thesis → Position reconciliation                    │
└────────────────────────────────────────────────────────┘
                        │
┌───────────────────────┴───────────────────────────────┐
│            Kernel Decision Consumption                  │
│  (Theses fed to Decision Engine for action routing)    │
└────────────────────────────────────────────────────────┘
```

### 3.2 Data Flow

```
Kernel Observation Event
        │
        ▼
Evidence Integration ────► Classifies observation
        │                    (capital flow, industry data,
        │                     technical signal, macro data)
        │
        ▼
Hypothesis Formation ────► Tentative explanation of observed Truths.
        │                    Remains Hypothesis until sufficient
        │                    evidence accumulates for Belief upgrade.
        │
        ▼
Theme Belief Store ────► Validated → upgrades to ThemeBelief
        │                    OR insufficient evidence → Hypothesis persists
        │
        ▼
Company Belief Store ───► Derived from Theme Belief + Company-specific evidence
        │
        ▼
Investment Thesis Engine ──► Generates/revisestheses from Theme Belief
        │                       Maps to beneficiary companies with support degrees.
        │                       Thesis belongs to Theme, not Company.
        │                       Answers: What opportunity exists? Who benefits? How much?
        │
        ▼
Portfolio Context ──────► Filters theses against
                                current holdings & risk limits
        │
        ▼
Kernel Decision Engine ──► Routes actionable theses
                                to Human Decision Augmentation
```

---

## 4. Core Entities

| Entity | Description | Status |
|---|---|---|
| CapitalObservation | A structured observation from Kernel Observation Layer (capital flow, price movement, volume anomaly) | Draft Schema |
| Hypothesis | A tentative forward-looking statement explaining observed Truths; waits for sufficient evidence before upgrading to Belief | Defined in Domain Language |
| ThemeBelief | A validated, persistent belief about an investment theme with confidence and evidence | Draft Schema |
| CompanyBelief | A validated, persistent belief about a specific company with multi-dimensional assessment | Draft Schema |
| BeliefEvidence | The evidence chain supporting a belief or hypothesis (source, type, impact, timestamp) | Draft Schema |
| InvestmentThesis | A theme-rooted investment judgment mapped to beneficiary companies with support degrees. Thesis belongs to Theme, not Company. | Draft Schema |
| PortfolioContext | Current holdings, exposure, and risk constraints for decision filtering | Draft Schema |

### Entity Relationship Diagram (Conceptual)

```
CapitalObservation ────provides──► BeliefEvidence
                                        │
                                        ▼
                                 Hypothesis (tentative)
                                        │
                            ┌───────────┴───────────┐
                            │    validated by        │
                            ▼   more evidence        ▼
                     ThemeBelief             CompanyBelief
                            │                       │
                            └───────────┬───────────┘
                                        │
                                        ▼
                               InvestmentThesis
                                    (Theme-rooted, not Company-rooted)
                                        │
                                        ▼
                               PortfolioContext
                                        │
                                        ▼
                               Decision Engine
```

---

## 5. Consumption Contracts

### From Kernel Observation Layer

- Capital flow events (LHB, northbound, margin)
- Price/volume anomaly events
- Market-wide macro signals
- Technical indicator events

### From Kernel Truth Layer

- Validated truth statements (industry trend confirmed, event verified)
- Cross-referenced data from multiple observation sources
- Truth confidence scores

### From Kernel Belief Engine

- Belief creation/update API
- Confidence calculation primitives
- Belief decay functions

### From Kernel Decision Engine

- Decision routing (when to notify human, when to defer)
- Decision history for feedback loop

---

## 6. Design Decisions

### D1: Evidence as a First-Class Entity
**Decision:** `BeliefEvidence` is a standalone schema, not embedded in `CompanyBelief` or `ThemeBelief`.
**Rationale:** Evidence is consumed by multiple belief types and must be independently trackable, queryable, and deduplicated.

### D2: Schema Draft, Not Final
**Decision:** All schema definitions in this document are draft versions.
**Rationale:** Actual data access patterns during Sprint 1 (Memory Objects) will reveal necessary field adjustments. Final schemas will be frozen after Sprint 1 implementation.

### D3: Theme Before Company
**Decision:** Theme Belief store precedes Company Belief store in the architecture.
**Rationale:** Company beliefs are contextualized by theme. A company's growth potential cannot be assessed without understanding the theme it operates in.

### D4: Portfolio Context as Late Filter
**Decision:** Portfolio Context operates between Thesis Engine and Decision Engine, not earlier.
**Rationale:** Theses should be evaluated on merit first; portfolio constraints are advisory filters applied before human decision.

### D5: No Modification to V4 Pipeline
**Decision:** The existing V4 stock screening pipeline (Layer1→Layer3→Ranking→Execution) continues in parallel as a tool.
**Rationale:** V4 Freeze period (until 08-14). Investment Intelligence is a separate cognitive layer, not a replacement for the screener.

### D6: Hypothesis as a First-Class Stage
**Decision:** The lifecycle includes `Hypothesis` as a distinct stage between Truth and Belief.
**Rationale:** Without Hypothesis, observations flow directly into Beliefs, skipping the critical validation step. Hypothesis forces the system to explicitly acknowledge uncertainty: "we think this might be happening, but we need more evidence." This prevents premature conviction and aligns with the CogniEvo principle of explicit uncertainty. Hypothesis also provides a natural garbage collection mechanism — hypotheses that fail to gather evidence expire without ever polluting the Belief store.

### D7: Investment Thesis Belongs to Theme, Not Company
**Decision:** `InvestmentThesis` is rooted in a `Theme` (via `theme_id`) and mapped to beneficiary companies via `constituent_companies[].support_degree`.
**Rationale:** The traditional Company→Thesis pattern implies a thesis is "about" a single stock. This misses the reality that most investment opportunities are thematic — a thesis about AI infrastructure benefits multiple stocks differently. By making Thesis a first-class theme object with company mappings, the system can answer "What opportunities exist?" rather than just "Which stocks look good?" This also enables portfolio-level reasoning — a single thesis can drive multiple positions, enabling concentration risk detection at the thesis level.

---

## 7. Quality Attributes

| Attribute | Target | Measure |
|---|---|---|
| Belief Persistence | 100% uptime for belief store | Read/write success rate |
| Evidence Traceability | Every belief has ≥1 evidence entry | Evidence count per belief |
| Thesis Invalidability | 100% of theses have invalidation conditions | Condition presence check |
| Confidence Calibration | Calibration curve slope ~1.0 | Brier score per confidence bucket |
| Domain Isolation | 0 lines changed in Kernel layers | Git diff on Kernel files |
| Human Notification | ≤2 proactive interruptions/day | Notification log count |

---

## 8. Risk Register

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Evidence Integration consumes too many Kernel observations | Medium | High | Implement evidence deduplication and decay |
| Beliefs drift from reality without ground truth | Medium | High | Implement belief freshness tracking and decay |
| Schema changes during Sprint 1 cause rework | High | Medium | Use Draft Schema explicitly; expect changes |
| Over-engineering in Phase 0 delays Sprint 1 | Low | Medium | Time-box design; prioritize executable schemas |
| Dual maintenance (V4 tool + Investment Domain) | Medium | Medium | Clear boundary; no feature duplication |

---

## 9. Glossary

This section is a quick reference. For the full domain language specification, see **`investment-language.md`**.

| Term | Definition |
|---|---|
| Domain Application | A cognitive system built on CogniEvo Kernel for a specific domain (e.g., investment) |
| Observation | An unverified fact from the Kernel Observation Layer |
| Truth | A verified fact that has passed through the Kernel Truth Layer |
| Hypothesis | A tentative forward-looking statement explaining observed Truths, pending sufficient evidence for Belief upgrade |
| Belief | A validated, persistent, evidence-supported judgment about the investment landscape |
| Evidence | A traceable record of why a belief or hypothesis exists (source, type, impact, weight) |
| Investment Thesis | A theme-rooted investment judgment mapped to beneficiary companies with support degrees |
| Candidate | An entity worth investigating for potential investment (lower commitment than Thesis) |
| Investment Opportunity | Thesis + Timing + Portfolio Context — the actionable form of a Thesis |
| Portfolio Context | Meta-cognition layer that knows what the investor currently holds and their risk constraints |
| Evidence Integration | The layer that classifies observations into evidence types and routes them to belief stores |
| Human Decision Augmentation | The principle that AI systems inform but never replace human judgment |

---

## 10. Validation Strategy

This Domain Contract includes a formal, external validation framework. The first proof is not "does the code run?" but "does the cognitive loop close?"

**Framework:**
- **ADR-008** — Defines 5 observable metrics: Anticipation, Explainability, Belief Stability, Error Correction, Cognitive Load Reduction
- **Proof of Value Plan** — 90-day bounded experiment on AI Infrastructure theme (8-10 companies)

**Key Question:** A user sitting in front of the system should be able to tell — within 90 days — whether it forms anticipatory, self-correcting judgments that reduce research time.

**Referenced Documents:**
- `docs/ADR-008-Investment-Intelligence-Validation-Strategy.md`
- `investment/proof-of-value-plan.md`
