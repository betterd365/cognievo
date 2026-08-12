# ADR-008: Investment Intelligence Validation Strategy

**Status:** Accepted (Freeze Period — Domain Contract v1.0)
**Date:** 2026-07-22
**Author:** Hermes (CogniEvo Architecture)
**Supersedes:** N/A
**Related:** ADR-006 (Investment Intelligence Domain), ADR-007 (Belief Lifecycle Alignment)

---

## Context

CogniEvo Kernel + Investment Intelligence Domain Application have been defined as an architecture. The question is no longer "does the design look right?" but:

> **How do we know when it's actually working?**

Traditional software evaluation (unit tests, integration tests, feature completion percentage) measures **implementation completeness**, not **cognitive effectiveness**. A perfectly implemented system that fails to produce useful judgments is a failure in its primary purpose.

Investment Intelligence is not a software product — it is the first proof that CogniEvo's Domain Pattern can produce a **real cognitive system** that:
1. Forms judgments about the market
2. Explains why it holds those judgments
3. Modifies judgments when evidence changes
4. Reduces the human's cognitive load

This ADR defines the validation strategy for that first proof.

### Core Principle

> **Investment Intelligence is validated not by code coverage, but by cognitive closure — the system demonstrates that its judgments are anticipatory, explainable, self-correcting, and useful to a human decision-maker.**

---

## Decision

The Validation Strategy is based on **5 Observable Metrics**, measured over a **90-day Proof of Value** cycle on a bounded scope (1 theme, ~10 companies).

### Metric 1: Anticipation — Can the system spot changes before market consensus?

**Definition:** The time delta between the system forming a Hypothesis/Belief and the market broadly recognizing the same narrative.

**Measurement:**
- Record `first_observation_date` — when the system's Observation/Truth first triggers a Hypothesis
- Record `market_consensus_date` — when the narrative becomes widely discussed (index movement, analyst reports, news volume spike)
- `AnticipationLead = market_consensus_date - first_observation_date`

**Target:**
- Minimum: ≥3 anticipations over 90 days with lead ≥3 days
- High bar: ≥5 anticipations with lead ≥7 days

**Counter-indicator:**
- System only forms beliefs *after* market consensus (lagging indicator) → FAIL

---

### Metric 2: Explainability — Does the system explain WHY, not just WHAT?

**Definition:** Every Belief, Thesis, and Opportunity must contain a traceable evidence chain.

**Measurement:**
- For each belief: does the `evidence_ids` array resolve to real `BeliefEvidence` entities?
- For each evidence entry: does `observation_id` link to a real `CapitalObservation`?
- `EvidenceChainCompleteness = complete_chains / total_beliefs`

**Target:**
- Minimum: 70% of beliefs have complete evidence chains
- High bar: 90%+, and the system can answer "why did you change your mind?" for any belief change

**Counter-indicator:**
- Beliefs with `confidence: 0.85` but zero evidence → FAIL

---

### Metric 3: Belief Stability — Does the system maintain coherent beliefs vs. chasing?

**Definition:** A good cognitive system doesn't change its core beliefs daily. Changes should be justified by evidence, not noise.

**Measurement:**
- Track `belief_volatility` — number of direction reversals (increase→decrease or vice versa) per belief per 30 days
- For each change, verify: is there a corresponding evidence event?
- `JustifiedChangeRatio = changes_with_evidence / total_changes`

**Target:**
- Minimum: 90% of belief changes have corresponding evidence
- Core beliefs (confidence >0.7) should have ≤2 reversals per 30 days
- High bar: every change can be traced to a specific Observation/Truth update

**Counter-indicator:**
- Beliefs oscillating without evidence (noise-chasing) → FAIL

---

### Metric 4: Error Correction — Does the system learn from mistakes?

**Definition:** The system should not just tolerate being wrong — it should detect and correct itself, and generalize from failures.

**Measurement (three levels):**

| Level | Behavior | Target |
|---|---|---|
| **L1: Detection** | Belief confidence drops when contradictory evidence arrives | 100% of contradictory evidence triggers confidence change |
| **L2: Correction** | Invalidated belief is archived; new belief may form | 100% of invalidations complete the lifecycle |
| **L3: Learning** | Similar patterns in the future are evaluated differently based on past outcomes | At least 1 documented instance per 90 days |

**Target:**
- Minimum: L1 detection for all contradictory evidence, L2 for all invalidations
- High bar: L3 learning documented and verifiable

**Counter-indicator:**
- Belief stays at `confidence: 0.8` despite clear contradictory evidence → FAIL

---

### Metric 5: Cognitive Load Reduction — Does the system reduce the human's work?

**Definition:** This is the ultimate metric. The system's output should replace information-gathering effort, not add to it.

**Measurement:**
- Baseline: estimate user's daily time spent on information gathering (news, fund flows, industry data, company research) *before* the system
- After stabilization (day 30+): measure daily time spent reviewing system output vs. independent research
- `CognitiveLoadRatio = system_review_time / independent_research_time`

**Target:**
- Minimum: User reports "the system surfaces things I would have missed" at least once per week
- High bar: User no longer needs to independently scan news/fund flows for the target theme — relies on system output, verifying only critical points

**Counter-indicator:**
- User spends same or more time researching because system output is unreliable → FAIL

---

### Composite Success Criteria

| Tier | Requirement |
|---|---|
| **Minimum (Proof of Concept)** | All 5 metrics meet minimum targets over 90 days |
| **Standard (Effective System)** | All metrics meet minimum + 2 metrics meet high bar |
| **High (Cognitive Breakthrough)** | All metrics meet high bar + ≥1 "I didn't know that" moment documented |

---

## Consequences

### Positive

1. **First proof has explicit success criteria** — no ambiguity about "is it working?"
2. **Metrics are behavioral, not technical** — they measure what the system *does*, not what it *is*
3. **Error correction metric prevents confirmation bias** — a system that only finds evidence for its existing beliefs will fail Metric 4
4. **90-day cycle is bounded** — low risk, high learnability

### Negative

1. **Requires manual logging** in early days (anticipation dates, "I didn't know that" moments)
2. **Cognitive load reduction is subjective** — relies on user self-reporting
3. **1-theme scope limits generalizability** — passing the 90-day test on AI Infrastructure doesn't guarantee success on other themes

### Neutral

- The 5 metrics can evolve as the system matures. This is v1 of the validation framework.

---

## Implementation Path

1. **Before Sprint 1 (Freeze Period):** Create `proof-of-value-plan.md` with concrete 90-day design
2. **Sprint 1 (Memory Objects):** Ensure schema stores all metadata needed for metrics (evidence_ids, observation_id, confidence history)
3. **Sprint 2 (Capital Intelligence):** Track first_observation_date for each Hypothesis
4. **Sprint 3.5 (Evidence Integration):** Build automated metric tracking
5. **Day 1 of PoV:** Start manually logging anticipation events and "I didn't know that" moments
6. **Day 90:** Review all 5 metrics against success criteria
