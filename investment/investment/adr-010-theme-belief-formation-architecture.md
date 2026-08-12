# ADR-010: Theme Belief Formation Architecture

**Status:** Accepted (2026-07-22)
**Domain:** Investment Intelligence — Belief Formation Layer
**Relationship:** ADR-009 (Truth Layer) → ADR-010 (Belief Formation)

## Context

Sprint 3A completed the Truth Layer (Evidence → Truth pipeline), giving CogniEvo the ability to assess "what market facts are being established." Sprint 3B builds the bridge from Truth to Belief — the system's first cognitive engine.

The core question is **not** "how to convert Truth into Belief." It is:

> *Under what conditions does an established market fact justify a change in the system's long-term world model?*

This distinction is the entire reason CogniEvo exists as an architecture.

## Three Pre-Implementation Boundary Constraints

Approved during architecture review (2026-07-22):

### Constraint 1: TruthBeliefProposal is a Cognitive Boundary Object, Not a Message Queue

A proposal is **a request for cognitive interpretation** — not a data processing task. This prevents the system from degenerating into an automated pipeline where `truth_engine.publish()` → `belief_service.consume()` with no cognitive guard.

| Wrong interpretation | Correct interpretation |
|---|---|
| "A pending data transformation job" | "A possible cognitive explanation request" |
| Processed automatically in FIFO order | Must be reviewed and accepted |
| Can be retried/batched like a message | Each is a unique cognitive artifact |

### Constraint 2: BeliefCandidateService Generates Candidates, Not Beliefs

The service does not "form" beliefs — it "proposes" them. Actual Belief creation goes through `BeliefLifecycleService.create_hypothesis()`, which is the only gateway to the Belief Store.

Flow:
```
Truth
  ↓
BeliefCandidateService ─→ Proposal (status: pending)
  ↓                          ↓ (if accepted)
BeliefLifecycleService ─→ ThemeBelief
```

### Constraint 3: truth_derived Beliefs Must Carry source_truth_id + invalidation_conditions

Every belief formed from the Truth pipeline must:
1. Record its `source_truth_id` (which truth generated it)
2. Carry explicit `invalidation_conditions` — scenarios under which the belief would weaken or be abandoned

This makes every belief falsifiable by design: "I believe this *because* of these conditions, and I will change my mind *if* these conditions fail."

---

## Decision

### 1. Three-Layer Invariant (Extended)

```
Truth Layer              Belief Layer
────────────             ────────────
"Market fact            "What we believe
 is established"         about the world"
                         
  Evidence                Cognitive model
  Support Strength        Interpretive
  Verifiable              Changeable
  Current state           Long-term view
```

**Truth does NOT directly modify Belief.** They communicate through a Proposal Boundary.

### 2. Architecture

```
ThemeTruth (from Sprint 3A)
    │
    ▼
TruthBeliefProposal Boundary ←── Cognitive boundary, not a message queue
    │ status: pending → reviewable → accepted / rejected / expired
    │
    ▼ (when accepted)
BeliefCandidateService
    │
    ├── Calls BeliefLifecycleService.create_hypothesis() for new beliefs
    └── OR calls update_confidence() for existing beliefs
    │
    ▼
ThemeBelief (from Sprint 1A/1B)
    │ origin_type: "truth_derived"
    │ source_truth_id: "T001"
    │ invalidation_conditions: [...]
    │ status: hypothesis → active → confirmed / abandoned
```

### 3. Proposal Lifecycle

```
pending ──→ reviewable ──→ accepted ──→ (consumed by Belief Lifecycle)
                │               │
                │               └─→ rejected
                │
                └───────────→ expired (timeout or truth invalidated)
```

- `pending`: Freshly created from a Truth promoting to Established
- `reviewable`: Validated as a reasonable cognitive candidate
- `accepted`: Approved for Belief creation or Belief update
- `rejected`: Determined to not warrant a Belief change
- `expired`: Stale (truth invalidated or TTL exceeded)

### 4. Belief Statement Must Differ from Truth Statement

Invariant enforced by the Candidate Service:

| Layer | Example | Expresses |
|---|---|---|
| Truth | "AI基础设施相关资产资金持续流入" | Market state |
| Belief | "AI基础设施可能进入新一轮产业投资周期" | Interpretation |

Belief states rely on a hypothesis about the world, not a repeat of observed facts.

### 5. Belief Confidence Is Independent

Belief confidence is **not** inherited from Truth confidence. They measure different things:

- **Truth confidence** (0.0–1.0): Evidence Support Strength — how well evidence establishes the market fact
- **Belief confidence** (0.0–1.0): Conviction Strength — how justified the interpretation is

A high-confidence Truth may produce a medium-confidence Belief because:
- Observed capital flow (high truth conf) ≠ industry cycle (needs additional verification)
- A single data type (capital flow) ≠ multi-dimensional confirmation
- Temporal recency may not imply trend durability

**Suggested formula** (for initial implementation):
```
Belief confidence = Truth confidence * (1 - gap_penalty)
where gap_penalty reflects missing evidence dimensions:
  - missing industry data: -0.15
  - missing company validation: -0.10
  - missing earnings confirmation: -0.10
  - single-dimensional evidence: -0.10
```

This is a heuristic, not a ML model. The gap penalty is explicit and explainable.

### 6. Belief Origin Type

New fields on ThemeBelief:
```python
origin_type: str         # truth_derived, human_created, imported, learned
source_truth_id: str | None  # which truth generated this belief
```

### 7. Truth → Belief Trace

The complete trace query must support:

```
Belief "AI基础设施投资周期"
  └── origin_type: truth_derived
      └── Truth "AI基础设施资金扩散" (T001)
          ├── Evidence E001: longhu, institution buy, 2026-07-22
          ├── Evidence E002: ETF inflow, 2026-08-06
          └── Evidence E003: northbound, 2026-08-21
```

System **can** answer: "Why do you believe this?"
System **cannot** answer: "Which stock should I buy?"

### 8. Sprint 3B Service API

```python
class BeliefCandidateService:
    # Proposal management
    def create_proposal_from_truth(truth: ThemeTruth) -> BeliefProposal
    def accept_proposal(proposal_id: str) -> ThemeBelief | None
    def reject_proposal(proposal_id: str, reason: str) -> None
    def expire_proposal(proposal_id: str) -> None

    # Belief creation (goes through BeliefLifecycleService)
    def _create_belief_from_proposal(proposal: BeliefProposal) -> ThemeBelief

    # Query
    def pending_proposals() -> list[BeliefProposal]
    def proposal_history(theme: str) -> list[BeliefProposal]

class BeliefTraceService:
    def trace(theme: str) -> dict  # belief → proposal → truth → evidence chain
    def trace_truth(truth_id: str) -> dict  # which beliefs came from this truth
```

**Red Lines (enforced at API level):**
- ❌ `auto_buy()` / `rank_stock()` / `predict_price()` — do not exist
- ❌ No direct Truth → Belief path (must go through Proposal Boundary)
- ❌ BeliefCandidateService does not own creation — delegates to BeliefLifecycleService

## Consequences

1. **Positive:** Belief changes are now traceable to specific Truth proposals, creating a complete cognitive audit trail
2. **Positive:** The proposal boundary provides a "gated transition" — safe intervention point before Belief mutation
3. **Positive:** origin_type enables future cognitive source diversity
4. **Risk:** Proposal accumulation — need TTL/expiry to prevent stale proposals from accumulating in pending state
5. **Risk:** If the confidence gap formula is too aggressive, few beliefs will be created; too lenient, Belief becomes a mirror of Truth
