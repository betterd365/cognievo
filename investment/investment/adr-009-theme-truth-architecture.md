# ADR-009: Theme Truth Architecture

**Status:** Accepted (2026-07-22)
**Domain:** Investment Intelligence — Truth Assessment Layer
**Relationship:** ADR-007 (Belief Lifecycle) → ADR-008 (Evidence Layer) → ADR-009

## Four Design Constraints (2026-07-22, pre-implementation)

These constraints prevent architectural drift during Sprint 3A implementation:

### C1: Truth Confidence = Evidence Support Strength
Truth confidence does NOT represent objective truth probability. It measures:
"How strongly does the current evidence set support the theme state hypothesis?"

- ❌ Wrong: "Truth confidence 0.85 = AI infrastructure is definitely happening"
- ✅ Correct: "Truth confidence 0.85 = current evidence strongly supports the AI infrastructure capital diffusion hypothesis"

### C2: Every Truth MUST Have a Statement
A Truth is not a score. It is a claim about market state.
```json
{
  "truth_id": "T001",
  "theme_id": "AI_INFRA",
  "statement": "AI基础设施相关资产出现资金扩散现象",
  "confidence": 0.75
}
```
Without a statement, the system can never explain *what it thinks happened* — only how confident it is.

### C3: Simplified Truth Lifecycle
Truth lifecycle is simpler than Belief. No weakening state (that's a Belief concept).

```
Insufficient → Candidate → Established → Invalidated
```

`Invalidated` replaces `weakening`. When evidence stops supporting a truth, the truth is invalidated — not weakened.

### C4: Truth→Belief Queue Interface (defined now, consumed Sprint 3B)
Sprint 3A defines `TruthBeliefProposal` as the interface contract but does NOT consume it. This prevents Truth Assessment Service from directly calling Belief Lifecycle Service.

```python
@dataclass
class TruthBeliefProposal:
    truth_id: str
    proposed_belief_statement: str
    supporting_truth: str
    evidence_ids: list[str]
    created_at: str
```

## Context

We have two operational layers connected:

```
Evidence Store  ──(Sprint 2B)──→  Belief Lifecycle (Sprint 1B)
```

But the gap between them is architectural, not just a missing function call. Evidence says "this fact supports/contradicts theme X" — but multiple pieces of evidence do not automatically form a conclusion. Between "a fact may be relevant" and "we believe this" lies a deliberate assessment: **is there enough evidence to call this a market truth?**

Current flow (WRONG — bypasses assessment):

```
Evidence → BeliefLifecycleService.promote()  ← too direct
```

Target flow:

```
Evidence → TruthAssessment → ThemeTruth → BeliefLifecycleService → ThemeBelief
```

## Key Distinctions

### Evidence vs Truth vs Belief

| Layer | Answers | Confidence Means | Mutability |
|---|---|---|---|
| **Evidence** | "Why does this fact matter?" | Source reliability | Immutable |
| **Truth** | "Is the market fact established?" | Aggregation sufficiency | Assessed → Established |
| **Belief** | "What do we believe about it?" | Conviction strength | Lifecycle-managed |

### Truth Confidence vs Belief Confidence

- **Truth confidence**: How certain are we that the objective statement holds? Based on evidence quantity, consistency, source diversity. Range 0.0-1.0.
- **Belief confidence**: How strongly do we hold this conviction? Includes subjective factors (time horizon, risk preference). Range 0.0-1.0.

Example:
- 3 independent evidence sources for "institutional money flowing into AI infrastructure" → Truth confidence 0.72
- Based on this truth, we form Belief "AI infrastructure recovery cycle" → Belief confidence 0.55 (conservative starting)

## Decision

Introduce **ThemeTruth** as a first-class entity between Evidence and Belief.

### Sprint Split

Sprint 3 is split into two phases:

| Sprint | Name | Output |
|---|---|---|
| **3A** | **Theme Truth Assembly Layer** | Truth assessment from evidence aggregation |
| **3B** | **Theme Belief Formation Layer** | Truth → Belief transition via Lifecycle Service |

Sprint 3A does NOT create or modify Belief objects. It only assembles evidence into truth candidates.

### ThemeTruth Definition

A ThemeTruth object:
- **Statement**: Objective claim about a market pattern (e.g., "机构资金正在持续流入AI基础设施相关资产")
- **Supporting Evidence**: List of Evidence IDs that support this claim
- **Contradicting Evidence**: List of Evidence IDs that weaken this claim
- **Truth Confidence**: 0.0-1.0 — how well does evidence support this statement?
- **Status**: `insufficient_evidence` | `truth_candidate` | `established_truth`
- **Cross-source consistency**: Number of independent evidence sources supporting
- **Recency factor**: How fresh is the evidence base

### What ThemeTruth Is NOT

- NOT a belief (no conviction, no lifecycle stages like hypothesis/validated)
- NOT a recommendation (no trade signals)
- NOT a score (no rank, no priority over other truths)
- NOT a prediction (statement is about current facts, not future outcomes)

### Truth Lifecycle

```
           Evidence arrives
                 │
                 ▼
        ┌─────────────────┐
        │ Insufficient    │  < 2 independent evidence sources
        │ Evidence        │   OR low consistency
        └────────┬────────┘
                 │ Evidence accumulates
                 ▼
        ┌─────────────────┐
        │ Truth Candidate │  ≥ 2 sources, moderate consistency
        │                 │  0.3 ≤ confidence < 0.7
        └────────┬────────┘
                 │ Evidence strengthens
                 ▼
        ┌─────────────────┐
        │ Established     │  ≥ 3 sources, high consistency
        │ Truth           │  confidence ≥ 0.7
        └────────┬────────┘
                 │
                 ▼
        BeliefLifecycleService
        (creates or updates ThemeBelief)
```

### Truth Assessment Service API (V1)

```
assess_evidence(theme: str) → ThemeTruth
  - Aggregates all evidence for a theme
  - Calculates truth confidence from:
    * Evidence count
    * Cross-source diversity (how many different evidence types)
    * Temporal distribution (evidence spread over time)
    * Impact consistency (are most evidence positive or negative?)
  - Returns or updates ThemeTruth

list_truth_candidates() → list[ThemeTruth]
  - All truths with status='truth_candidate' or 'established_truth'

get_truth(theme: str) → ThemeTruth | None
  - Current truth assessment for a theme
```

### Truth → Belief Transition (Sprint 3B)

When a truth transitions to `established_truth`:
1. Truth Assessment Service fires an event or enqueues to a queue
2. Belief Lifecycle Service reads the queue
3. If no ThemeBelief exists for this theme → create Hypothesis
4. If ThemeBelief exists → optionally update confidence (deferred to Sprint 3B)

**Critical constraint**: Even at Sprint 3B, the truth → belief transition must be gated and reviewable. No automatic belief mutation without trace.

## Consequences

### Positive
- Clean separation: Evidence aggregation is separate from belief formation
- Explainable: Each truth traces to specific evidence and observations
- Safe: No automatic belief mutation in Sprint 3A
- Testable: Independent verification at each layer

### Negative
- Multiple hops: Evidence → Truth → Belief is slower than direct path
- More code: New entity, service, store, query
- Manual oversight needed for truth→belief transitions until Sprint 3B

### Invariants (must hold)
1. Truth Assessment Service must never call `ThemeBeliefStore.update()`
2. Truth must never contain stock recommendations or trade signals
3. Truth confidence must never be used as investment confidence
4. Evidence must never directly update or create Truth (Truth is a derived assessment, not a transformed evidence)

## Verification (Sprint 3A Proof Test)

### Theme Truth Formation Test

Simulate:
- Day 1: Single evidence (institution buy of one company) → Truth: **insufficient_evidence**
- Day 15: Second evidence (ETF inflow into same theme) → Truth: **truth_candidate**
- Day 30: Third evidence (northbound flow into multiple companies in theme) → Truth: **established_truth**

System can answer:
- "What truths have been established?"
- "What evidence supports truth X?"
- "How confident is this truth?"

System CANNOT answer:
- "Should I buy this stock?"
- "Will AI infrastructure go up?"
- No Belief objects were created or modified.
