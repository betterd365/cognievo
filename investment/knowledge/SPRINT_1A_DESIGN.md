# Sprint 1A — Knowledge Persistence Layer Design

**Status:** Design Contract (Pre-Implementation)
**Date:** 2026-07-22
**Phase:** Phase 1 — Knowledge Persistence Layer
**Principle:** Store only. No engine, no analysis, no scoring, no V4 modification.
**Priority:** Theme before Company.

---

## 1. Directory Structure

```
investment/
└── knowledge/
    ├── __init__.py
    │
    ├── models/
    │   ├── __init__.py
    │   ├── theme_belief.py        # ThemeBelief dataclass
    │   ├── company_belief.py      # CompanyBelief dataclass
    │   ├── investment_thesis.py   # InvestmentThesis dataclass
    │   ├── evidence.py            # BeliefEvidence dataclass
    │   ├── portfolio_context.py   # PortfolioContext dataclass
    │   └── belief_version.py      # Version/History record
    │
    ├── stores/
    │   ├── __init__.py
    │   ├── base_store.py          # Abstract base with CRUD + versioning
    │   ├── theme_belief_store.py  # ThemeBelief persistence
    │   ├── company_belief_store.py
    │   ├── investment_thesis_store.py
    │   ├── evidence_store.py      # Append-only immutable store
    │   └── portfolio_context_store.py
    │
    ├── history/
    │   ├── __init__.py
    │   └── version_log.py         # Standalone version history manager
    │
    ├── repositories/
    │   ├── __init__.py
    │   └── belief_repository.py   # Cross-entity queries (Theme→Company→Evidence)
    │
    └── tests/
        ├── __init__.py
        ├── test_theme_belief_store.py
        ├── test_company_belief_store.py
        ├── test_evidence_store.py
        ├── test_version_log.py
        └── test_90day_scenario.py  # 90-day belief evolution test
```

### Why this structure

| Layer | Responsibility | Allows | Disallows |
|---|---|---|---|
| `models/` | Data shapes, validation | Field types, defaults, serialization | Any business logic |
| `stores/` | CRUD + persistence | Read/write/query, file I/O | Cross-entity logic, analysis |
| `history/` | Version trail | Append-only changelog | Modifying past records |
| `repositories/` | Cross-entity composition | Evidence→Belief lookups | Scoring, ranking, recommendations |
| `tests/` | Correctness validation | Memory Proof Test | Mocking away persistence (test with real files) |

---

## 2. ThemeBelief Data Model v0.1

This is the **first and most important model**. All other beliefs reference it.

```python
@dataclass
class ThemeBelief:
    # Identity
    id: str                          # "theme_ai_infrastructure"
    name: str                        # "AI基础设施"

    # Core content
    statement: str                   # "AI基础设施进入扩张阶段"
    status: str                      # ADR-007 lifecycle: "hypothesis" | "validated_belief" | "strengthening" | "weakening" | "invalidated" | "archived"
    confidence: float                # 0.0 ~ 1.0

    # Relationships
    evidence_ids: list[str]          # References to BeliefEvidence entries
    parent_belief_id: str | None     # Cognitive hierarchy (e.g., "AI产业革命" parent), NOT industry classification
    related_entities: list[dict]     # [{"entity_type": "company", "id": "000977", "relevance": 0.83}]
                                     # Supports companies, ETFs, chains, indices — not limited to stocks

    # Lifecycle
    invalidation_conditions: list[dict]  # [{"condition_text": "资本开支下降", "effect": "abandon"}]

    # Metadata
    created_at: str                  # ISO 8601
    updated_at: str                  # ISO 8601
    version: int                     # Monotonic, incremented on each change
    history: list[BeliefVersion]     # Complete change trail
```

### Field Rationale

| Field | Why it's here | Why it's NOT elsewhere |
|---|---|---|
| `statement` | The belief itself — what do we actually believe? | Not a score, not a ticker |
| `status` | ADR-007 lifecycle state. Never domain-specific. | Not user-defined labels |
| `evidence_ids` | Evidence is 1st class; belief references it | Not embedded JSON (shared across entities) |
| `parent_belief_id` | Cognitive hierarchy (e.g., "AI产业革命" is parent of "AI基础设施") | NOT industry classification (e.g., "申万计算机") |
| `related_entities` | Entities affected by this belief. Type-generic (company, ETF, chain, index). | Not a stock watchlist, not a buy/sell rating |
| `invalidation_conditions` | ADR-007 requirement: every belief must have invalidation conditions | Not optional |
| `history` | Complete change trail for future Learning Engine | Not ephemeral (not log file only) |

### Fields Explicitly Excluded

| Field | Reason for Exclusion | Where it Belongs |
|---|---|---|
| `score` | Analysis output, not memory | Investment Evaluation Engine (Sprint 5) |
| `rank` | Comparative, not absolute | Investment Evaluation Engine (Sprint 5) |
| `priority` | Action-oriented | Investment Evaluation Engine (Sprint 5) |
| `target_price` | Prediction, not belief | Execution Planner (V4 tool) |
| `recommendation` | "Buy/Sell/Hold" | Human Decision, not system |

---

## 3. BeliefVersion — History Record

```python
@dataclass
class BeliefVersion:
    version: int                    # Monotonic version number
    timestamp: str                  # ISO 8601
    changed_by: str                 # Trigger source: "manual" | "evidence_added" | "decay" | "invalidation"

    # What changed
    previous_confidence: float | None
    new_confidence: float | None
    previous_status: str | None
    new_status: str | None

    # Why it changed
    change_reason: str              # Human-readable: "新增机构资金证据"
    evidence_added: list[str]       # Evidence IDs added in this change
    evidence_removed: list[str]     # Evidence IDs removed (decay)

    # Snapshot at this version (for point-in-time reconstruction)
    snapshot: dict                  # Full ThemeBelief dict at this version
```

### Key Design Decisions

1. **Immutable append-only** — Version records are never modified. Even corrections create a new version.
2. **Full snapshot per version** — Enables point-in-time queries. "What did we believe about AI Infrastructure on July 7?"
3. **evidence_added/removed** — Traces exactly which evidence drove each change. Future Learning Engine input.
4. **changed_by** — Distinguishes manual (human-verified) changes from automated ones (decay, invalidation).

---

## 4. Store API Contract v0.1

### BaseStore (Abstract)

```python
class BaseStore:
    """All stores inherit from this."""

    def create(self, obj: BaseModel) -> str:
        """Persist a new object. Returns its ID."""
        pass

    def get(self, obj_id: str) -> BaseModel | None:
        """Retrieve by ID. Returns None if not found."""
        pass

    def update(self, obj_id: str, changes: dict) -> BaseModel:
        """Apply changes, auto-increment version, log history.
        Returns the updated object."""
        pass

    def delete(self, obj_id: str) -> bool:
        """Hard delete. Use archive() for logical deletion."""
        pass

    def list(self, filters: dict | None = None) -> list[BaseModel]:
        """List objects with optional field filters (status, confidence_range, etc.)."""
        pass
```

### ThemeBeliefStore

```python
class ThemeBeliefStore(BaseStore):
    """Persistence for ThemeBelief objects."""

    # Inherited from BaseStore:
    # create(), get(), update(), delete(), list()

    # ThemeBelief-specific:
    def archive(self, theme_id: str) -> ThemeBelief:
        """Set status='archived'. Keeps the object queryable by default=False."""

    def get_history(self, theme_id: str) -> list[BeliefVersion]:
        """Return full version history for a theme, oldest first."""

    def get_at_date(self, theme_id: str, date: str) -> ThemeBelief | None:
        """Reconstruct belief state at a specific date from version history."""

    def list_by_status(self, status: str) -> list[ThemeBelief]:
        """Quick filter: list('validated_belief'), list('hypothesis'), etc."""

    # EXPLICITLY NOT INCLUDED:
    # evaluate()         → belongs to Theme Truth Engine
    # rank()             → belongs to Investment Evaluation Engine
    # recommend()        → belongs to Human Decision
    # score()            → belongs to Investment Evaluation Engine
```

### BeliefEvidenceStore

```python
class BeliefEvidenceStore:
    """Append-only immutable store for evidence.
    
    IMPORTANT: Store is PASSIVE. It accepts evidence data and persists it.
    It NEVER evaluates: weight, relevance, impact, or confidence impact.
    Those belong to Evidence Integration (Sprint 2+).
    """

    def add(self, evidence: BeliefEvidence) -> str:
        """Append a new evidence entry. NO validation of content — just persist."""

    def get(self, evidence_id: str) -> BeliefEvidence | None:
        """Retrieve by ID."""

    def list(self, filters: dict | None = None) -> list[BeliefEvidence]:
        """Filter by target_type, target_id, source, impact, date range."""

    def list_by_target(self, target_type: str, target_id: str) -> list[BeliefEvidence]:
        """Get all evidence for a specific entity."""

    # NO:
    # update()       → evidence is immutable — never modified after creation
    # delete()       → evidence is immutable — never deleted, not even errors
    # evaluate()     → Store does not judge evidence weight; that's Engine work
    # aggregate()    → belongs to Evidence Integration engine
    # auto_link()    → Store doesn't decide which belief this evidence supports
```

### BeliefRepository (Cross-Entity)

```python
class BeliefRepository:
    """Cross-entity queries. Composes data from multiple stores."""

    def get_theme_with_evidence(self, theme_id: str) -> dict:
        """Theme belief + its full evidence chain."""

    def get_company_with_themes(self, company_id: str) -> list[dict]:
        """Company belief + all themes that mention it."""

    def get_all_active_beliefs(self) -> list[dict]:
        """All validated beliefs with confidence > 0.6."""

    def get_belief_timeline(self, entity_type: str, entity_id: str) -> list[dict]:
        """Full timeline: what changed, when, why."""

    # NO evidence→belief mapping (Sprint 2+)
    # NO confidence correlation analysis (Sprint 3+)
    # NO scoring or ranking (Sprint 5)
```

---

## 5. Persistence Strategy

### Format: JSON Lines (`.jsonl`)

Each store writes to a JSONL file (one JSON object per line):

```
investment/.knowledge/
├── themes.jsonl
├── companies.jsonl
├── theses.jsonl
├── evidence.jsonl
├── portfolio.jsonl
└── versions/
    ├── theme_versions.jsonl
    ├── company_versions.jsonl
    └── thesis_versions.jsonl
```

### Why JSONL

| Criterion | JSONL | SQLite | Pickle |
|---|---|---|---|
| Human-readable in an emergency | ✅ | ❌ | ❌ |
| Git-diffable | ✅ | ❌ | ❌ |
| Append-only compatible | ✅ | ✅ | ❌ |
| Crash-safe (preserves past rows) | ✅ | ⚠️ | ❌ |
| Queries without loading all | ⚠️ (scan) | ✅ | ❌ |
| Schema migration cost | ✅ (add field = no-op) | ⚠️ | ❌ |

For Sprint 1A (few hundred objects max), JSONL is ideal. Upgrade to SQLite in Sprint 3+ when query performance matters.

### File Locking

- Use `fcntl.flock()` for write safety (prevent concurrent corruption)
- Reads are lock-free (read latest snapshot, then merge with versions log)

---

## 6. Memory Proof Test — 90-Day Belief Evolution

This is the **completion criteria** for Sprint 1A. Not "code compiles" — "can answer a 90-day question."

### Scenario Script

```python
def test_90day_belief_evolution():
    """Simulate a ThemeBelief evolving over 90 days."""

    # ── Day 1: Hypothesis forms ──
    theme = ThemeBelief(
        id="theme_ai_infrastructure",
        name="AI基础设施",
        statement="AI基础设施可能进入新一轮扩张",
        status="hypothesis",
        confidence=0.35,
        evidence_ids=["ev_001"],      # 政策支持
        invalidation_conditions=[...],
        ...
    )

    # ── Day 15: Additional evidence arrives ──
    store.add_evidence(ev_002)        # 机构开始净买入
    store.add_evidence(ev_003)        # ETF资金连续流入
    theme = store.update(theme.id, {
        "confidence": 0.60,
        "evidence_ids": ["ev_001", "ev_002", "ev_003"],
        "status": "validated_belief"
    })

    # ── Day 30: Trend strengthens ──
    store.add_evidence(ev_004)        # 服务器订单同比增长40%
    theme = store.update(theme.id, {
        "confidence": 0.78,
        "evidence_ids": ["ev_001", "ev_002", "ev_003", "ev_004"]
    })

    # ── Day 60: Contradictory evidence ──
    store.add_evidence(ev_005)        # 资本开支指引低于预期
    theme = store.update(theme.id, {
        "confidence": 0.55,
        "evidence_ids": ["ev_001", "ev_002", "ev_003", "ev_004", "ev_005"],
        "status": "weakening"
    })

    # ── Day 90: Invalidated ──
    store.add_evidence(ev_006)        # 财报验证需求不及预期
    theme = store.archive(theme.id)   # status → archived

    # ── Verification queries ──
    assert store.get_history(theme.id).length == 5   # 5 versions
    assert store.get_at_date(theme.id, "day_60").confidence == 0.55
    assert "资本开支" in store.get_history(theme.id)[3].change_reason
    assert store.list_by_status("archived") == [theme]

    print("✅ 90-day memory test passed")
    print("📖 Full timeline:")
    for v in store.get_history(theme.id):
        print(f"  v{v.version} [{v.timestamp}] {v.change_reason}")
        print(f"    confidence: {v.previous_confidence} → {v.new_confidence}")
```

### What This Proves

| Query | What It Proves |
|---|---|
| `get_history(theme).length == 5` | Every change was recorded |
| `get_at_date(day_60).confidence == 0.55` | Point-in-time reconstruction works |
| `"资本开支" in change_reason` | Each change is explainable |
| `list_by_status("archived")` | Lifecycle is complete |
| Printed timeline is human-readable | System can tell its own story |

### Sprint 1A Pass/Fail

```
✅ PASS: All 5 verification queries succeed
✅ PASS: Output is a readable belief life story
✅ PASS: No analysis/scoring/ranking logic exists anywhere
❌ FAIL: "资本开支" not found in change_reason
❌ FAIL: Any file contains the word "score", "rank", "recommend"
```

---

## 7. Immutable Fields

Some fields must never change after creation. Without this rule, history is rewriteable.

### ThemeBelief

| Field | Immutable? | Rationale |
|---|---|---|
| `id` | ✅ YES | Identity must be stable across time |
| `created_at` | ✅ YES | You can't change when a belief was born |
| `initial_statement` | ✅ YES | The original belief text — historical record |
| `name` | ✅ YES | Topic identity. If the topic changed, create a new belief |
| `statement` | ❌ No | Beliefs evolve as understanding deepens. History preserves old versions |
| `confidence` | ❌ No | Core mutable field — this is what evolution measures |
| `status` | ❌ No | ADR-007 lifecycle transitions |
| `evidence_ids` | ❌ No | Grows/shrinks as evidence accumulates or decays |
| `related_entities` | ❌ No | List evolves as understanding of scope changes |
| `invalidation_conditions` | ❌ No | Conditions can be refined as risks become clearer |

### BeliefEvidence

| Field | Immutable? | Rationale |
|---|---|---|
| All fields | ✅ YES | Evidence is a historical record. Never changed. Ever. |

### BeliefVersion

| Field | Immutable? | Rationale |
|---|---|---|
| All fields | ✅ YES | Version history is the truth source. Never rewritten. |

---

## 8. Memory Layer Invariants

These invariants must hold at all times. Violation = design bug.

### Invariant 1: Store Does Not Produce Cognition
```plain
Store → Analysis  ❌
Store → Store     ✅
```
A store receives data and persists it. It never evaluates, scores, ranks, recommends, or generates new beliefs. Any method whose name implies judgment (`score()`, `evaluate()`, `rank()`, `recommend()`, `prioritize()`) is forbidden in `stores/`.

### Invariant 2: Evidence Is Append-Only
```plain
Evidence.append()   ✅
Evidence.update()   ❌
Evidence.delete()   ❌
Evidence.modify()   ❌
```
Once persisted, an evidence entry is immutable. Even evidence added in error stays as a record (errors are learning inputs too). Correction creates new evidence, not modification of old.

### Invariant 3: Belief History Is Immutable
```plain
History.append()    ✅
History.rewrite()   ❌
History.purge()     ❌
```
The full version trail of every belief must survive indefinitely. Point-in-time queries depend on this. The Learning Engine depends on this.

### Invariant 4: Confidence Reflects Belief Strength, Not Investment Value
```plain
confidence ∈ [0, 1]   ↔   "How sure I am this belief is correct"
score ∈ [0, 100]       ↔   "How attractive is this investment"
```
A belief can have high confidence but zero investment value (e.g., "The market is entering a correction" — confident, but not actionable for a long position). Evaluation Engine (Sprint 5) bridges belief → opportunity.

### Invariant 5: Memory Object Cannot Generate Decisions
```plain
Memory Query → Human   ✅   (Repository serves data)
Memory → Decision      ❌   (No store/repo initiates action)
```
The Knowledge Persistence Layer is query-only at the output boundary. It does not push notifications, generate reports, or trigger trades. Humans and Engines consume its data; they don't receive unsolicited commands from it.

### Invariant 6: Schema Changes Are Forward-Only
```plain
new_field = None         ✅   (Add field, old records get None)
old_field.type = changed ❌   (Breaks deserialization of historical data)
```
When a field must change type, create a new field with a `_v2` suffix. Old records must always be deserializable. JSONL helps here (missing fields = None in modern Python dataclasses).

---

## 9. Implementation Order (First Session)

**Dependency order:** Evidence and Version are independent primitives → ThemeBelief depends on both → Repository composes → Store persists → Test validates.

```plain
Step 1  models/evidence.py           ──→  Evidence dataclass (simplest, no deps)
Step 2  models/belief_version.py     ──→  Version dataclass (no deps)
Step 3  models/theme_belief.py       ──→  ThemeBelief dataclass (depends on Evidence + Version)
Step 4  repositories/belief_repository.py  ──→  Cross-entity queries
Step 5  stores/theme_belief_store.py ──→  Persistence implementation (depends on models)
Step 6  tests/test_90day_scenario.py ──→  Memory Proof Test
```

Each step is pure Store. No engine at any point.
