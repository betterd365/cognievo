# Investment Intelligence — Sprint Plan

**Phase 0:** Domain Definition (2026-07-14 → 2026-07-22, Freeze Period — ✅ Complete)
**Phase 1:** Knowledge Persistence Layer (starting 2026-07-22 — Store only, no Engine)**
**Phase 2:** Capital Intelligence (Observation ingestion)
**Phase 3:** Theme Truth Engine (Hypothesis → Belief)
**Phase 3.5:** Evidence Integration (Evidence graph)
**Phase 4:** Company Intelligence
**Phase 5:** Investment Evaluation Engine

---

## Phase 0: Domain Definition (Current — Freeze Period)

**Goal:** Complete Domain Contract without modifying any V4 code
**Status:** ✅ Completed 2026-07-22

| Artifact | Path | Status |
|---|---|---|---|
| ADR-006: Investment Intelligence Domain | `docs/ADR-006-Investment-Intelligence-Domain.md` | ✅ |
| ADR-007: Belief Lifecycle Alignment | `docs/ADR-007-Belief-Lifecycle-Alignment.md` | ✅ |
| ADR-008: Validation Strategy | `docs/ADR-008-Investment-Intelligence-Validation-Strategy.md` | ✅ |
| Investment Language (Domain Glossary) | `investment/investment-language.md` | ✅ |
| Investment Domain Design v1.0 | `investment/investment-domain-design.md` | ✅ |
| Schema Draft (6 schemas) | `investment/schemas/*.json` | ✅ Draft |
| Sprint Plan | `investment/investment-intelligence-sprint-plan.md` | ✅ |
| Proof of Value Plan (90-Day) | `investment/proof-of-value-plan.md` | ✅ |
| Investment Intelligence Invariants | Included in Sprint Plan | ✅ |

**Note:** Schema are Draft, not Final. Real data access in Sprint 1 will inform field adjustments.

---

## Phase 1: Implementation (Starting 2026-07-22)

| Sprint | Name | Status |
|--------|------|--------|
| 1A | Knowledge Persistence Layer | ✅ Complete |
| 1B | Belief Lifecycle Layer | ✅ Complete |
| 1C | Cognition Query Layer | ✅ Complete |
| 2A | Capital Evidence Acquisition Layer | ✅ Complete |
| 2B | Evidence Integration Layer | ✅ Complete |
| 3A | Theme Truth Assembly Layer | ✅ Complete |
| 3B | Theme Belief Formation Layer | ✅ Complete |
| **3C** | **Cognition Loop Proof (AI基础设施)** | **✅ Complete (2026-07-22)** |
| 4 | Company Intelligence | Pending |
| 5 | Investment Evaluation Engine | Pending |

### Sprint 0: Domain Design
**Duration:** Icebox (Phase 0 — already complete)
**Deliverable:** `investment/investment-domain-design.md` + ADR-006 + `investment-language.md` + Schema Draft + Sprint Plan

### Core Pipeline (Reference for all Sprints)

All sprints conform to this lifecycle:

```
Observation (raw data from Kernel)
    ↓ validated by Truth Layer
Truth (verified fact)
    ↓ explained by
Hypothesis (tentative, ≤0.5 confidence, monitor conditions)
    ↓ validated by ≥3 independent evidence
Belief (validated, persistent, evidence-supported)
    ├── Theme Belief (top-down: what's happening in the market?)
    └── Company Belief (bottom-up: what's happening at this company?)
    ↓
Investment Thesis (theme-rooted, maps to beneficiary companies)
    ↓ + Timing + Portfolio Context
Investment Opportunity (actionable form)
    ↓
Human Decision (Kernel Decision Engine)
```

---

### Sprint 1A: Knowledge Persistence Layer — Store Foundation ✅ Complete (2026-07-22)
**Goal:** Persistent storage for investment domain entities — Store only, no Engine.

**Status:** ✅ PASS (Memory Proof Test — 90-day scenario validated)

**Principle:** The system's first capability is **memory**, not judgment. A Belief that exists for one day and disappears is worthless. A Belief that persists for 90 days, with version history and evidence chain, is the foundation of all future intelligence.

**Red Line:** Sprint 1A is restricted to **Store only**.
- ✅ Allowed: Schema, CRUD, Persistence, Versioning, History
- ❌ Forbidden: Truth Engine, Capital Intelligence, Theme Truth, Candidate Generator, Ranking, Report Generator, any V4 Pipeline modification

**Scope:**
- `ThemeBeliefStore` — create, read, update, query, archive
- `CompanyBeliefStore` — create, read, update, query, archive
- `InvestmentThesisStore` — create, read, update, query, archive
- `BeliefEvidenceStore` — immutable append-only
- `PortfolioContextStore` — snapshot read/write
- Version history for all Belief objects (confidence changes, status transitions)
- File-based persistence (JSON/JSONL) with `.knowledge/` directory under `/opt/projects/cognievo`

**Non-Goals:**
- No Belief update logic (Sprint 1B)
- No evidence → belief mapping (Sprint 2/3.5)
- No auto-generation of theses (Sprint 4/5)
- No integration with V4 pipeline
- No cron jobs, no scheduled tasks

**Schema Confirmation:**
- Sprint 1A will reveal field adjustments → update Schema Draft → promote to Schema v1.0
- Evidence schema is expected to stabilize first (it's the simplest)

**Completion Criteria:**
- All 4 stores (Theme, Company, Thesis, Evidence) can be created, read, updated, queried, and archived
- Version history is logged for every confidence/status change
- No analysis, no scoring, no recommendation logic exists anywhere in the code

---

### Sprint 1B: Belief Lifecycle Layer ✅ Complete (2026-07-22)
**Goal:** From Knowledge Persistence to **Living Memory** — controlled lifecycle management for Belief objects.

**Status:** ✅ PASS (Belief Lifecycle Proof Test — 11 tests, all passed)

**Architectural Principle:** Store → Service separation.
- `Store`: Pure persistence. CRUD, versioning, reconstruction. ZERO lifecycle logic.
- `Service`: Lifecycle actions. Calls Store underneath. Validates transitions, manages confidence, tracks decay.

**Key Insight:** Memory without lifecycle management is a data dump. Sprint 1B proves the system can maintain, correct, and retire its own beliefs.

**Red Line:** Store stays pure. All lifecycle decisions in Service. No Observation ingestion. No Capital Data.

**Scope (Service layer):**
- `promote_hypothesis()` — Hypothesis → ValidatedBelief (requires evidence threshold)
- `invalidate_belief()` — Any status → Invalidated (requires reason)
- `archive_belief()` — Any status → Archived
- `update_belief()` — Controlled confidence/evidence change
- `query_belief_history()` — Full version trail (delegates to Store)
- `belief_decay_tick()` — Time-based confidence decay without new evidence

**Non-Goals:**
- No automated promotion/demotion (Sprint 2+)
- No evidence accumulation engine (Sprint 2+)
- No Observation ingestion
- No Capital Data integration
- No Decision generation

**Completion Criteria:**
- Belief Lifecycle Proof Test PASS
- Full 90-day cycle: Hypothesis → Promote → Weaken → Invalidate → Archive
- Query shows WHY each transition happened
- Store remains pure (zero lifecycle logic)

---

### Sprint 1C: Cognition Query Layer ✅ Complete (2026-07-22)
**Goal:** Build the observation window — a human can see *what* the system believes, *why*, and *what changed*.

**Status:** ✅ PASS (Cognition Query Layer Proof Test — 4 tests, all passed)

**Architectural Principle:** Query layer is read-only. Zero side effects on Memory Layer.
- `Store`: Pure persistence. CRUD, versioning.
- `Service`: Lifecycle actions.
- `Query`: Read-only views, timelines, diffs. NO create/update/delete.

**Key Insight:** Sprint 1A/1B made CogniEvo capable of memory and lifecycle. Sprint 1C makes it *observable* — without this, adding Capital Data (Sprint 2) would create more data volume but no understanding improvement.

**Red Line:** Creates NO beliefs. Modifies NO beliefs. Does NOT ingest or analyze data. Read-only access to Memory Layer.

**Scope (Query layer — `knowledge/queries/` + `knowledge/views/`):**

| Capability | File | Answers |
|---|---|---|
| Cognitive Snapshot | `belief_query_service.py` | What does the system believe RIGHT NOW? |
| Belief Timeline | `belief_query_service.py` | Why does it believe that? (full trajectory) |
| Belief Diff | `belief_query_service.py` | What changed since yesterday? |
| Narrative View | `belief_query_service.py` | What evidence supports each transition? |

**Non-Goals:**
- No new Belief creation
- No Belief modification
- No Observation ingestion
- No Capital Data
- No analysis or scoring

**Completion Criteria:**
- ✅ Q1: I can see daily what the system believes
- ✅ Q2: I can know why it believes that (timeline + narrative)
- ✅ Q3: I can see yesterday vs today changes (belief diff)
- ✅ Zero beliefs created or modified by queries

---

### Sprint 2A: Capital Evidence Acquisition Layer ✅ Complete (2026-07-22)
**Goal:** Build the capital world fact-collection layer. Observation only — no investment cognition.

**Status:** ✅ PASS (Observation Integrity Test — 5 tests, all passed)

**Architectural Principle:** Observation ≠ Evidence ≠ Belief. External data enters as Observation, stays as Observation. No interpretation, no theme attribution, no recommendation.

**Key Insight:** This is CogniEvo's first contact with the real world. The entire system's integrity depends on keeping this layer pure — if observations bypass the Lifecycle Service and directly modify Beliefs, the system degenerates into a traditional quant pipeline.

**Red Line:** Observations do NOT create or modify Belief objects. No theme attribution. No flow direction judgment. No stock recommendations.

**Delivered:**

| Component | Path | Purpose |
|---|---|---|
| CapitalObservation Model | `capital/models/capital_observation.py` | Immutable fact — 15 observation types, 5 sources |
| ObservationStore | `capital/stores/capital_observation_store.py` | Append-only JSONL, thread-safe |
| BaseCollector | `capital/collectors/base_collector.py` | Abstract adapter interface |
| LonghuCollector | `capital/collectors/longhu_collector.py` | 龙虎榜 institutional flow |
| ETFCollector | `capital/collectors/etf_collector.py` | ETF fund flow |
| NorthboundCollector | `capital/collectors/northbound_collector.py` | 北向资金 (HK Connect) |
| CapitalNormalizer | `capital/normalizers/capital_normalizer.py` | Raw → Observation translation |
| ObservationQueryService | `capital/queries/observation_query_service.py` | Read-only query layer |

**Non-Goals (enforced by architecture):**
- ❌ Theme identification or attribution
- ❌ Capital flow direction judgment
- ❌ Stock recommendations
- ❌ Belief creation or modification
- ❌ Evidence generation (Sprint 2B)

**Completion Criteria:**
- ✅ External data → Observation pipeline verified
- ✅ Observation ≠ Belief (zero crossover in tests)
- ✅ Can query: "what capital facts happened?" by source, entity, date
- ✅ Cannot query: "what should I buy?" (no recommend/score/evaluate methods)
- ✅ Observation model has zero interpretative fields

---

### Sprint 2B: Evidence Integration Layer ✅ Complete (2026-07-22)
**Goal:** Bridge Observation → Evidence with cognitive context. Facts learn *why they matter*, but do not form conclusions.

**Status:** ✅ PASS (Evidence Trace Test — 7 tests, all passed)

**Architectural Principle:** Observation ≠ Evidence ≠ Belief. Evidence documents *why a fact matters* to a cognitive theme, but does NOT update Belief objects, generate scores, or make recommendations.

**Red Line:** Evidence must never call `ThemeBeliefStore.update()`. Impact is directional (positive/negative/neutral), never a numerical magnitude.

**ADR-008** documents the full architecture: `investment/adr-008-evidence-layer-architecture.md`

**Delivered:**

| Component | Path | Purpose |
|---|---|---|
| ADR-008 | `adr-008-evidence-layer-architecture.md` | Architectural decision record |
| InvestmentEvidence Model | `evidence/models/investment_evidence.py` | Fact with cognitive context — 6 types, 3 impacts |
| EvidenceStore | `evidence/stores/evidence_store.py` | Append-only JSONL, query by theme/type/observation |
| EvidenceIntegrationService | `evidence/services/evidence_integration_service.py` | Create + query evidence, no belief modification |
| ObservationEvidenceLinker | `evidence/linkers/observation_evidence_linker.py` | Observation → Evidence with entity→theme mapping |
| EvidenceQueryService | `evidence/queries/evidence_query_service.py` | Read-only query: theme evidence, observation trace, timeline |

**Non-Goals (enforced by architecture):**
- ❌ No automatic Belief update from evidence
- ❌ No numerical scores or ratings
- ❌ No stock/trade recommendations
- ❌ No theme classification (entity mapping is explicit, not AI-driven)

**Completion Criteria:**
- ✅ Observation → Evidence conversion with cognitive context
- ✅ Can answer: "What evidence supports theme X?"
- ✅ Can answer: "Which observations back this evidence?"
- ✅ Cannot answer: "Should I buy this stock?"
- ✅ Evidence ≠ Belief (zero crossover in tests)
- ✅ Evidence impact is directional only

---

### Sprint 3A: Theme Truth Assembly Layer ✅ Complete (2026-07-22)
**Goal:** Build the Evidence → Truth assessment pipeline. Truth answers "is the market fact established?" — not "what should we believe?"

**Status:** ✅ PASS (Truth Formation Integrity Test — 8 tests, all passed)

**Architectural Principle:** Truth ≠ Belief. Truth measures **evidence support strength** (C1), not objective truth probability or investment conviction. Every truth MUST have a **statement** (C2) — it's a claim about market state, not a score.

**Lifecycle (C3):** Insufficient Evidence → Truth Candidate → Established Truth → Invalidated (simpler than Belief — no weakening)

**Interface (C4):** `TruthBeliefProposal` defined but NOT consumed in Sprint 3A. Sprint 3B will implement the consumer.

**ADR-009** documents the full architecture: `investment/adr-009-theme-truth-architecture.md`

**Delivered:**

| Component | Path | Purpose |
|---|---|---|
| ADR-009 | `adr-009-theme-truth-architecture.md` | Architecture record with 4 pre-implementation constraints |
| ThemeTruth Model | `truth/models/theme_truth.py` | Claim about market state with statement, evidence support, lifecycle |
| TruthBeliefProposal | `truth/proposals/truth_belief_proposal.py` | Interface contract (defined, not consumed) |
| TruthStore | `truth/stores/truth_store.py` | Append-only JSONL, query by theme/status |
| TruthAssessmentService | `truth/services/truth_assessment_service.py` | Evidence aggregation, confidence calc, status determination |
| TruthQueryService | `truth/queries/truth_query_service.py` | Read-only: active truths, theme history, formatted landscape |

**Non-Goals (enforced by architecture):**
- ❌ No Belief creation or modification
- ❌ No stock mapping (Company Intelligence = Sprint 4)
- ❌ No weighted evidence-type scoring
- ❌ No stock recommendations or trade signals

**Completion Criteria:**
- ✅ 1 evidence → insufficient_evidence (conf ~0.27)
- ✅ 2 evidences (same source) → truth_candidate (conf ~0.47)
- ✅ 3 evidences (diverse sources, 30 days) → established_truth (conf ~0.74)
- ✅ Confidence = evidence support strength, interpretable in 4 components
- ✅ No belief modification (zero crossover)
- ✅ TruthBeliefProposal interface defined, status=pending

---

### Sprint 3B: Theme Belief Formation Layer ✅ Complete (2026-07-22)
**Goal:** Truth → Belief cognitive pipeline. System forms interpretative beliefs from established market truths.
**Status:** Complete

**Deliverables:**
- `belief_formation/models/belief_proposal.py` — BeliefProposal: cognitive boundary object (not message queue item)
- `belief_formation/queues/truth_belief_boundary.py` — TruthBeliefBoundary: append-only proposal store
- `belief_formation/services/belief_candidate_service.py` — Creates proposals, delegates belief creation to BeliefLifecycleService
- `belief_formation/traces/belief_trace_service.py` — Full belief → proposal → truth → evidence trace
- `belief_formation/tests/test_belief_formation_integrity.py` — 8/8 tests

**Three Boundary Constraints (reviewed 2026-07-22):**
1. **C1:** Proposal = Cognitive Boundary Object, not a message queue
2. **C2:** BeliefCandidateService proposes, does NOT directly create beliefs (delegates to BeliefLifecycleService)
3. **C3:** All truth_derived beliefs carry `source_truth_id` + `invalidation_conditions`

**Architecture additions:**
- `ThemeBelief.origin_type`: truth_derived, human_created, imported, learned
- `ThemeBelief.source_truth_id`: which truth generated this belief
- `BeliefProposal` lifecycle: pending → reviewable → accepted / rejected / expired
- Belief confidence = Truth confidence × (1 - gap_penalty) — independent computation
- Belief statement must differ from truth statement (cognitive meaning, not market observation)

**Proof Test results (8/8):**
1. ✅ Normal formation: Established truth → proposal accepted → ThemeBelief created
2. ✅ Insufficient scope: Single-source truth → proposal rejected
3. ✅ Full trace: belief → proposal → truth → evidence chain
4. ✅ Invalidation conditions preserved on all truth_derived beliefs
5. ✅ Red lines: No buy/sell/rank/predict, no auto-trade, no price targets
6. ✅ No direct Truth → Belief path (boundary enforced)
7. ✅ Belief statement ≠ truth statement
8. ✅ Compliance: system knows CAN vs CANNOT answer

**Complete pipeline (Sprint 1A → 3B):**
```
World → Observation → Evidence → Truth → Belief
                                            ↓
                                      origin_type: truth_derived
                                      invalidation_conditions: [...]
                                      confidence: independent of truth
```

---

### Sprint 4: Company Intelligence
**Goal:** Build the evidence layer that connects observations to hypotheses and beliefs — the system's reasoning backbone

**Tasks:**
- Implement Evidence → Hypothesis/Belief mapping rules:
  - Single evidence → which belief dimensions does it affect?
  - Evidence weight → how much does each evidence entry contribute to confidence?
  - Evidence conflict resolution (positive + negative evidence)
- Implement evidence chain management:
  - Evidence provenance (traceable from belief → evidence → observation)
  - Evidence deduplication across sources
  - Evidence consolidation (multiple same-source evidence → single stronger signal)
- Implement Hypothesis lifecycle management:
  - Hypothesis creation from aggregated Truths
  - Hypothesis upgrade to Belief (≥3 independent evidence, consistent impact, confidence ≥0.6)
  - Hypothesis expiration (no new evidence for N days)
  - Hypothesis rejection on contradictory evidence
- Implement confidence calculation from evidence:
  - Weighted evidence aggregation by type
  - Recency-weighted confidence
  - Source reliability weighting
- Implement belief freshness system:
  - Each belief has a `last_refresh` timestamp
  - Stale beliefs lose confidence over time
  - Re-evaluation triggers when new evidence arrives

**Why This Exists:**
Without Evidence Integration, beliefs are opinions. With it, the system can answer "Why do we believe X?" and "Should we still believe X?"

**Critical Design Points:**
- Evidence is independent of belief type (shared schema)
- The same evidence can simultaneously update a ThemeBelief AND a CompanyBelief
- Evidence weight must be computable, not hardcoded
- Recency decay must prevent infinite belief without refresh

---

### Sprint 4: Company Intelligence
**Goal:** Build the company belief system — the "bottom-up" view of individual stocks

**Tasks:**
- Implement company→theme mapping (which themes does this company participate in?)
- Implement company-level evidence aggregation
- Implement five-dimension company belief assessment:
  - Growth Assessment
  - Competitive Moat
  - Risk Assessment
  - Valuation Sense
  - Momentum Signal
- Implement company belief updates from both:
  - Direct evidence (company-specific observations)
  - Theme evidence (theme-level changes affect constituent companies)
- Implement company belief decay and staleness detection
- Implement belief history snapshots for traceability

**Integration Points:**
- Consume V4 Layer1 screening results as company candidates (filter, not source)
- Consume V4 Layer2/3 as evidence for company belief dimensions
- Knowledge Graph provides company→theme mappings

**Non-Goals:**
- No Investment Thesis generation yet (Sprint 5)
- No Portfolio Context integration (Sprint 5)

---

### Sprint 5: Investment Evaluation Engine (formerly Candidate Ranking)
**Goal:** Generate investment theses from Theme Beliefs, mapped to beneficiary companies, filtered through portfolio context

**Tasks:**
- Implement Investment Thesis generation from ThemeBelief:
  - Automatically propose thesis when theme belief confidence exceeds threshold
  - Generate constituent company mappings with support degrees
  - Generate key assumptions and invalidation conditions from belief dimensions
  - Calculate thesis confidence from belief confidence + evidence strength
- Implement beneficiary company scoring (support_degree):
  - Map Theme → companies via Knowledge Graph
  - Score each company's relevance to the Thesis (0.0–1.0)
  - Consider company-specific evidence from CompanyBelief
  - Rationale: "This company benefits because..."
- Implement risk factor identification:
  - Thesis-level risks (applies to all beneficiary companies)
  - Company-specific risks (per constituent, e.g., valuation, governance)
- Implement Portfolio Context integration:
  - Filter theses against current holdings (avoid over-concentration)
  - Check risk constraints before presenting to human
  - Prioritize theses by conviction + portfolio fit
- Implement Human Decision Augmentation interface:
  - Present thesis with: evidence chain, confidence, risks, invalidation conditions, constituent companies
  - Do NOT generate "buy/sell" signals — present opportunity with transparent reasoning
- Implement thesis lifecycle management:
  - Draft → Active → Monitoring → Invalidated/Expired/Archived
  - Automatic confidence updates as new evidence arrives
  - Invalidation triggers when conditions are met

**Output Format:**

```
╔══════════════════════════════════════════════╗
║ Investment Thesis                           ║
╠══════════════════════════════════════════════╣
║ Theme: AI服务器需求进入扩张周期              ║
║ Direction: Long                              ║
║ Confidence: 78%                              ║
╠══════════════════════════════════════════════╣
║ Core Logic:                                  ║
║ 全球算力基建投资加速，AI服务器作为核心受益   ║
║ 环节，产业链各环节均有机会                   ║
╠══════════════════════════════════════════════╣
║ Beneficiary Companies:                       ║
║ ① 中科曙光 (603019.SH)  支持度: 0.83       ║
║   理由：核心AI服务器供应商，市占率前二      ║
║ ② 浪潮信息 (000977.SZ)  支持度: 0.71       ║
║   理由：AI服务器出货量领先，受益最直接      ║
║ ③ 工业富联 (601138.SH)  支持度: 0.55       ║
║   理由：AI服务器代工，弹性较大              ║
╠══════════════════════════════════════════════╣
║ Evidence Chain:                             ║
║ ① 龙虎榜净买入1.56亿 (+0.12 confidence)    ║
║ ② AI服务器主题资本开支增长 (+0.08)         ║
║ ③ 产业数据同比+40% (+0.10)                 ║
╠══════════════════════════════════════════════╣
║ Key Assumptions:                            ║
║ [CRITICAL] 全球算力基建投资维持增长         ║
║ [IMPORTANT] 竞争格局不发生重大变化          ║
╠══════════════════════════════════════════════╣
║ Invalidation Conditions:                    ║
║ ⚠ 资本开支指引下调>20% → 降低confidence   ║
║ ⚠ 主要芯片厂商下修出货指引 → 退出          ║
╠══════════════════════════════════════════════╣
║ Risk: 竞争加剧(中), 估值偏高(中)            ║
║ Portfolio Fit: 仓位70%, AI集中度35%          ║
║ Position Sizing Hints: max 15% (aggregate)   ║
╚══════════════════════════════════════════════╝
```

---

## Investment Intelligence Invariants

The following invariants must hold at all times. They are the architectural constraints that prevent the system from degrading into a rule-based stock picker.

### Invariant 1: Observation Does NOT Produce Investment Advice

**Rule:**
```
❌ Observation → "Buy Stock"          [VIOLATION]
✅ Observation → Truth → Hypothesis → Belief → Decision   [CORRECT]
```

**Why:**
An observation (e.g., "LHB shows net inflow") is raw data. It must pass through Truth validation, then form a Hypothesis (tentative), then upgrade to Belief only with sufficient evidence, before any Investment Thesis can be generated. Direct observation→action paths bypass the cognitive pipeline and produce noisy signals.

**Enforcement:**
- No code path may connect an observation event to a decision output without passing through Hypothesis and Belief
- All investment theses must reference ≥1 belief entry (not a hypothesis)

---

### Invariant 2: Every Belief Must Have Evidence; Every Hypothesis Should

**Rule:**
```
belief_text: "AI增长"  (no evidence)        [VIOLATION for Belief]
belief_text: "AI增长" + evidence_ids: [...]  [CORRECT for Belief]
hypothesis_text: "AI可能增长" (no evidence)  [ALLOWED but temporary]
```

**Why:**
Evidence is the source of truth. Without it, a Belief is indistinguishable from random opinion. The system's value is in its reasoning trace — "we believe X because Y" — not in the belief itself. Hypotheses may start without evidence (they are speculations) but must acquire it to persist.

**Enforcement:**
- `CompanyBelief.evidence_ids` must be non-empty for beliefs with confidence ≥ 0.3
- `ThemeBelief.evidence_ids` must be non-empty for active beliefs
- Hypotheses with zero evidence expire after a short TTL (e.g., 7 days)
- No confidence path that does not flow through evidence weight calculation

---

### Invariant 3: Every Investment Thesis Must Have Invalidation Conditions

**Rule:**
```
❌ "看好AI"  (no exit condition)     [VIOLATION]
✅ "看好AI服务器增长，如果资本开支下降则降低confidence"   [CORRECT]
```

**Why:**
A thesis without an invalidation condition is not a thesis — it's a hope. The system must explicitly state "what would make this wrong" for every investment judgment. This prevents belief persistence past its useful life.

**Enforcement:**
- `InvestmentThesis.invalidation_conditions` must have ≥1 entry
- Invalidation conditions must be monitorable (not vague like "market changes")
- Automatic status change when invalidation conditions are detected

---

### Invariant 4: System Outputs Opportunities, NOT Guaranteed Returns

**Rule:**
```
❌ "XX股票必涨"                     [VIOLATION]
✅ "当前投资逻辑成立，confidence 78%，风险：xxx"   [CORRECT]
```

**Why:**
The system augments human decision-making; it does not replace it. Outputting deterministic predictions (a) creates false confidence, (b) erodes trust when predictions don't materialize, and (c) violates the Human Decision Augmentation principle.

**Enforcement:**
- All human-facing outputs must include confidence + risk factors
- No output may use absolute language ("will", "must", "guaranteed")
- Decision Engine must present theses as options, not commands

---

### Invariant 5: Beliefs Decay Without Fresh Evidence

**Rule:**
```
❌ belief created Day 1, same confidence on Day 365   [VIOLATION]
✅ confidence decays from 0.80 → 0.50 over 30 days without refresh   [CORRECT]
```

**Why:**
Markets change. A belief that was well-supported yesterday may be irrelevant tomorrow. Decay ensures the system self-corrects by reducing confidence in stale beliefs, forcing re-evaluation or eventual archival.

**Enforcement:**
- Each belief has a `last_observation_refresh` timestamp
- Confidence adjustment function includes recency factor
- Beliefs with confidence < 0.1 and no fresh evidence for > N days are archived

---

### Invariant 6: The System Has No Opinion (It Has Evidence-Based Assessments)

**Rule:**
```
❌ "我认为XX股票会涨"        [VIOLATION — human attribution]
✅ "基于当前证据，置信度75%，正向：资本流入，负向：竞争加剧"   [CORRECT — evidence-based]
```

**Why:**
The system does not have "opinions." It has assessments derived from evidence. This distinction matters because opinions are static and personal; assessments are dynamic and falsifiable.

**Enforcement:**
- All belief text should be framed as assessments ("evidence suggests..."), not assertions ("X is...")
- Confidence is always accompanied by evidence count and recency
- "Why" is always surfaceable ("Show me the evidence behind this belief")

---

## Sprint Dependency Graph

```
Sprint 1 (Memory Objects)
    │
    ▼
Sprint 2 (Capital Intelligence)
    │
    ▼
Sprint 3 (Theme Truth Engine) ──► Sprint 3.5 (Evidence Integration + Hypothesis Management) ──► Sprint 4 (Company Intelligence)
                                                                                                          │
                                                                                                          ▼
                                                                                             Sprint 5 (Investment Evaluation Engine)
```

Key dependency chains:

1. **Memory Objects must exist BEFORE** they can be populated (Sprint 1 → everything)
2. **Capital Intelligence must exist BEFORE** Theme/Company beliefs can receive evidence (Sprint 2 → Sprint 3/4)
3. **Theme Truth must exist BEFORE** Company Intelligence (beliefs contextualized by themes)
4. **Evidence Integration + Hypothesis Management is the critical path** — without it, beliefs are opinions and there is no validated upgrade path from hypothesis
5. **Company + Theme beliefs feed INTO** Investment Thesis generation (Sprint 4 → Sprint 5), but Thesis is rooted in Theme, not Company
6. **Portfolio Context is a late-stage filter** (Sprint 5 only)

---

## Phase C: Proof of Value (Immediately After Sprint 5)

**Goal:** Validate the system against ADR-008's 5 observable metrics over a 90-day bounded experiment.

**Experiment Scope:**
- 1 theme: AI Infrastructure
- ~10 companies (servers, optical, chips)
- Daily: Investment Opportunity Brief (AM) + Belief Review (PM)
- Weekly: Metrics dashboard against 5 success criteria

**Success Criteria (Minimum):**
1. ≥85% trading days with non-empty brief
2. ≥70% beliefs have complete evidence chains
3. ≥3 anticipations with ≥3 day lead
4. ≥1 error correction with full lifecycle
5. User reports reduced cognitive load

**Breakthrough Signal:** User says "I didn't know that" — system finds something beyond normal research flow.

**After PoV:**
- ✅ All minimum criteria met → Full implementation, expand to 3-5 themes
- ⚠️ Conditional → 30-day extension with adjustments
- ❌ Failed → Architecture review: what went wrong?

**Details:** See `investment/proof-of-value-plan.md`

### Sprint 3C: Cognition Loop Proof ✅ Complete (2026-07-22)

**Goal:** Real-market validation of Observation → Evidence → Truth → Belief pipeline on a single theme (AI基础设施).

**Theme Selected:** AI基础设施 — existing capital flow observations from 3 sources (longhu, ETF, northbound).

**Deliverables:**
- ✅ `cognition_loop/daily_cognition.py` — Daily pipeline script (observation → evidence → truth → belief → cognition snapshot)
- ✅ Belief evolution across multiple days (0.8375 → 0.8475 → 0.8508)
- ✅ Contradiction injection test (0.8508 → 0.8480 — belief weakens on negative signal)
- ✅ Full cognitive trace: belief → proposal → truth → evidence → observation
- ✅ Invalidation conditions stored with every truth_derived belief
- ✅ Cron job scheduled: daily at 16:00 weekdays

**Verification Results (5 Acceptance Criteria):**

| Criterion | Status | Evidence |
|---|---|---|
| 1. Trace Completeness | ✅ | `BeliefTraceService.trace_belief()` returns full chain |
| 2. Belief Evolution | ✅ | confidence 0.838→0.848→0.851 over 3 days |
| 3. Contradiction Handling | ✅ | confidence 0.851→0.848 after injecting negative signal |
| 4. Human Usefulness | ✅ | Cognition snapshot answers "what changed, why, when will it change?" in 3 minutes |
| 5. Decision Separation | ✅ | No buy/sell/rank/predict in any belief object |

**Key Learning:**
- Source diversity is the main confidence driver (evidence quantity plateaus quickly via sigmoid)
- Temporal spread contributes meaningful delta over multiple days
- The architecture DOES distinguish truth strength from belief strength (gap penalty works)
- Contradiction injection DOES lower belief confidence (not always reinforcing)

---

### Sprint 3D: Cognition Stability Run (In Progress — 10 Trading Days)

**Goal:** Validate cognitive stability — does CogniEvo know WHEN to believe vs. when NOT to believe?
Not a feature sprint. A **behavioral validation**.

**Activated:** 2026-07-22 | **Duration:** 10 trading days | **Status:** In Progress

#### Scope — 3 Themes

| Theme | Purpose | Existing Belief? | Expected Behavior |
|---|---|---|---|
| AI基础设施 | Persistence test | ✅ 0.85 | Strengthen/weaken with real signals, not fade |
| 机器人 | Weak signal test | ❌ | Observations exist but insufficient for Belief |
| 高股息 | Decay test | ❌ (will form) | Formed → then decays as attention shifts |

#### What We Build

- **Multi-theme daily pipeline** — single run handles all 3 themes
- **Theme classification** — observations auto-routed to 1 of 3 themes (or uncategorized)
- **Cognitive Gap** — per-belief list of "what I know I don't know yet"
- **Cognition State Report** — daily report comparing yesterday→today, not just today

#### Acceptance Criteria (10 Trading Days)

1. **Belief strengthens AND weakens** — e.g. 0.65→0.42 on contradiction
2. **Weak signals don't force Belief** — 机器人 stays Truth:Insufficient or wide gap
3. **Old beliefs can decay** — 高股息 confidence decreases over time
4. **System expresses Unknown** — Cognitive Gap: missing evidence types
5. **Human-readable cognitive change** — "yesterday believed X, today changed because Y"

#### Deliverables

- `cognition_loop/cognition_state.py` — Multi-theme daily state engine
- `cognition_loop/report_generator.py` — Cognition State Report
- `cognition_loop/data/state/` — Persistent state across days
- Cron: daily 16:00 multi-theme run

#### After Sprint 3D

If passed → **Sprint 4: Company Intelligence**.
But with different positioning: Company Truth/Company Belief are downstream of Theme Belief, not standalone stock picking.

## Phase D: Domain Pattern Generalization (Future)

- Apply the same Observation → Truth → Hypothesis → Belief → Thesis → Decision pattern to:
  - Business Domain (enterprise analysis, industry research)
  - Learning Domain (knowledge acquisition, belief formation)
  - Personal Domain (personal productivity, decision support)
- Each new domain needs its own ADR, Domain Design, Language, Schema Draft, and Proof of Value
