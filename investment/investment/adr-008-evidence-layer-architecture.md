# ADR-008: Evidence Integration Layer Architecture

**Status:** Accepted (2026-07-22)
**Domain:** Investment Intelligence — Evidence Layer
**Relationship:** ADR-007 (ThemeBelief Lifecycle) → ADR-008

## Context

We have two operational layers:

- **Observation** (Sprint 2A): Raw capital market facts. "What happened?"
- **Belief** (Sprint 1B): Interpreted conviction. "What do we believe?"

Between them lies a gap. An Observation ("机构买入浪潮信息10亿") is a raw fact. A Belief ("AI基础设施需求恢复, confidence 0.78") is an interpreted position. Directly connecting them — Observation → Belief — would create a traditional quant pipeline where data directly drives conclusions.

We need an intermediate layer that captures *why* a fact matters to a cognitive context, without forming a conclusion.

## Decision

Introduce **Evidence** as a first-class layer between Observation and Belief.

### Three-Layer Invariant

```
Observation              →              Evidence                  →           Belief
"what happened?"         →      "why does this matter?"          →    "what do we believe?"
                           ↗                              ↗
                     No automatic                  No automatic
                     transformation                belief update
```

Each layer has its own store, its own lifecycle, and its own query interface. Forward references are by ID only — no layer directly instantiates objects in another layer.

### Evidence Definition

An Evidence object is:

- A **fact with cognitive context** — not a judgment, but a flagged observation
- It says: "this observation supports/contradicts theme X"
- It has `impact` (positive/negative/neutral) but **no numerical score**
- It references one or more **Observation IDs** for audit trail
- It optionally names a **theme/belief context** it supports
- It is **immutable** after creation (append-only)

### What Evidence Is NOT

- NOT a score (no `+20%`, no `priority`, no `rating`)
- NOT a belief (does not update confidence or status)
- NOT a recommendation
- NOT a trade signal

### Evidence Types (V1)

| Type | Description | Example |
|---|---|---|
| CAPITAL_FLOW | Institutional/ETF/northbound money movement | 机构净买入浪潮信息 |
| POLICY_CHANGE | Regulatory or government policy shift | 半导体补贴政策出台 |
| FINANCIAL_RESULT | Earnings, revenue, margin data | 中报超预期 |
| INDUSTRY_SIGNAL | Sector-level indicator | 全球芯片出货量回升 |
| COMPANY_EVENT | Corporate action (orders, products, mgmt) | 获得大额订单 |
| MARKET_STRUCTURE | Market-level structure change | 北向持仓集中度变化 |

### Impact Design

Impact is a **directional signal**, not a magnitude:
- `positive` — supports the theme hypothesis
- `negative` — contradicts the theme hypothesis
- `neutral` — relevant but direction unclear

This prevents the system from conflating "evidence importance" with "belief confidence". The Truth Engine (Sprint 3) is responsible for weighing evidence and updating belief confidence.

### Evidence Flow

```
Observation
    |
    ↓
EvidenceIntegrationService.create_evidence()
    |
    ↓
EvidenceStore (append-only)
    |
    ↓
    ├── Manual Review / API Query
    │
    └── Evidence Queue → BeliefLifecycleService (Sprint 3 boundary)
```

The Evidence Queue is a **future boundary**. In Sprint 2B, evidence is created and stored but does NOT automatically update beliefs. The BeliefLifecycleService reads from the queue on explicit triggers (manual review or future Truth Engine).

### Observation-Evidence Linker

The linker maps one or more Observations to an Evidence object. It operates on **entity-name overlap** and **explicit manual linking**. It does NOT perform theme classification — that is Sprint 3's responsibility.

```
Observation {entity: "浪潮信息"}
    ↓
Linker: "浪潮信息" is related to theme "AI基础设施"
    ↓
Evidence {supports: "AI基础设施", type: CAPITAL_FLOW, impact: positive}
```

## Consequences

### Positive
- Clean separation: Observability without pollution
- Audit trail: Every Evidence traces to source Observations
- Future-proof: Truth Engine reads from Evidence Queue without coupling
- Testable: Each layer independently verifiable

### Negative
- Higher upfront cost than direct Observation→Belief path
- Manual linking required until Truth Engine (Sprint 3)
- More files, more indirection

### Constraints
1. Evidence must never call `ThemeBeliefStore.update()`
2. Observation must never be created inside Evidence code
3. Impact must never contain a numerical magnitude
4. `supports` must be a string key (theme name/ID), not an object reference

## Verification

The Sprint 2B Proof Test must demonstrate:
1. Observations → Evidence conversion without belief modification
2. Evidence query: "what evidence supports this theme?"
3. Evidence audit: "which observations back this evidence?"
4. No evidence → belief automatic update path exists in code
