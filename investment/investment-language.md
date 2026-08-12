# Investment Intelligence — Domain Language

**Version:** v1.0
**Date:** 2026-07-22
**Purpose:** Define a precise, unambiguous vocabulary for the Investment Intelligence domain. Every term in this document has exactly one meaning. All code, schema, design documents, and team communication must conform to these definitions.

---

## Core Pipeline Terms

### Observation

**Definition:** An unverified fact from the Kernel Observation Layer.

**Characteristics:**
- Raw data — may contain noise, errors, or gaps
- NOT yet validated by the Truth Layer
- Must answer: "What did the system see?"

**Examples:**
- `lhb: 浪潮信息 龙虎榜净买入1.56亿`
- `gateway: 某股票15:00成交量是5日均量的2.3倍`
- `news: "AI服务器订单同比增长40%"`

**NOT:** A belief, a conclusion, or an action trigger.

---

### Truth

**Definition:** A verified fact that has passed through the Kernel Truth Layer.

**Characteristics:**
- Cross-referenced across multiple Observation sources
- Has a confidence score (source reliability + consistency)
- Answers: "Is this fact real?"

**Examples:**
- ✅ `ETF资金连续3日净流入AI板块` (已验证)
- ❌ `龙虎榜显示机构买入` (单来源，未交叉验证 → 仍是Observation)

**Transition Rule:** Observation → Truth requires ≥2 independent sources or 1 high-confidence source with historical reliability ≥0.9.

---

### Hypothesis

**Definition:** A tentative, unvalidated forward-looking statement that explains observed Truths.

**Characteristics:**
- Formed when Truths suggest a pattern but lack sufficient evidence for a Belief
- Explicitly marked as "tentative" — confidence cannot exceed 0.5
- Has monitoring criteria: "What additional evidence would confirm or refute this?"
- Answers: "What might be happening?"

**Examples:**
- `Hypothesis: AI基础设施可能进入第二阶段扩张`
  - Supporting Truths: 龙虎榜买入, ETF流入, 产业数据改善
  - Waiting for: 公司订单确认, 北向资金, 财报验证

**NOT:** A Belief. A Hypothesis must be validated by additional evidence before it can become a Belief.

**Lifecycle:**
```
Hypothesis
  └── Evidence accumulates → Upgraded to Belief
  └── Contradictory evidence → Rejected/Archived
  └── No evidence for N days → Expired
```

---

### Belief

**Definition:** A validated, persistent, evidence-supported judgment about the investment landscape.

**Characteristics:**
- Upgraded from Hypothesis only after sufficient evidence accumulates
- Has confidence score (0.0–1.0), recency factor, and evidence chain
- Answers: "What do we know?"

**Examples:**
- `Belief: AI服务器需求进入持续增长周期 (confidence: 0.82)`
  - Evidence: 订单数据 ✓, 资本开支 ✓, 龙虎榜 ✓, 产业数据 ✓
  - Invalidation: 资本开支下降 >20%

**NOT:** An opinion. Every Belief has traceable evidence.

**Transition Rule:** Hypothesis → Belief requires:
- ≥3 independent evidence sources
- Consistent directional impact (no conflicting evidence)
- Minimum confidence threshold ≥0.6

---

### Evidence

**Definition:** A traceable record that explains WHY a Belief or Hypothesis exists.

**Characteristics:**
- Points to a specific Observation or Truth
- Has type, source, directional impact (positive/negative/neutral), weight, and recency
- Independently storable and queryable (shared across ThemeBelief, CompanyBelief, Hypothesis)
- Answers: "What supports this?"

**Examples:**
```json
{
  "evidence_type": "capital_flow",
  "source": "lhb",
  "impact": "positive",
  "weight": 0.75,
  "summary": "龙虎榜显示AI服务器板块净买入1.56亿"
}
```

**Invariant:** Every Belief must have ≥1 Evidence entry. Hypotheses should have ≥1 but this is not required.

---

### Investment Thesis

**Definition:** A structured investment judgment derived from a Theme Belief, mapped to one or more beneficiary companies with support degrees.

**Characteristics:**
- **Theme-first:** A Thesis belongs to a Theme, not a Company
- Maps to multiple companies with varying support degrees (0.0–1.0)
- Includes confidence, key assumptions, risk factors, and invalidation conditions
- Answers: "What investment opportunity exists in the market currently?"

**Examples:**
- `Thesis: AI服务器需求进入扩张周期`
  - Theme: 人工智能/算力基建
  - Beneficiaries: 中科曙光(0.83), 浪潮信息(0.71), 工业富联(0.55)
  - Confidence: 78%
  - Invalidates if: 资本开支下降 >20%

**NOT:** A stock recommendation. A Thesis is an opportunity statement from which stock-specific judgments can be derived.

**Schema Relationship:**
```
Theme Belief
     ↓
Investment Thesis (belongs to Theme, not Company)
     ↓
Company Support Degree (per-company mapping)
```

---

### Candidate

**Definition:** An entity currently worth investigating for potential investment.

**Characteristics:**
- Can be a company, a theme, or a sector
- Output of a screening process (e.g., V4 Layer1–3)
- NOT yet backed by a Thesis or Belief
- Lower commitment than any other term — "let's look at this"
- Answers: "What should we look at?"

**Examples:**
- `Candidate: 浪潮信息` (passed Layer1–3 screening, needs further analysis)
- `Candidate: AI服务器主题` (identified as active, needs belief formation)

**Distinction:** All entities with active Theses are Candidates, but not all Candidates have active Theses.

---

### Investment Opportunity

**Definition:** The intersection of Thesis + Timing + Portfolio Context.

**Characteristics:**
- Higher abstraction than Thesis
- A Thesis becomes an Opportunity when:
  1. A valid Thesis exists (Thesis)
  2. Timing is favorable (entry window open, technical confirmation positive)
  3. Portfolio Context permits it (risk limits, cash available, concentration ok)
- Answers: "Should we do something about this now?"

**Formula:**
```
InvestmentOpportunity = InvestmentThesis + TimingSignal + PortfolioFit
```

**NOT:** A buy/sell signal. The final decision belongs to the human investor.

| Component | Source | Example |
|---|---|---|
| Thesis | Theme Belief | AI服务器需求扩张 |
| Timing | V4 Layer3 / Technical | 站上MA5，量能放大 |
| Portfolio Fit | Portfolio Context | 仓位70%，现金充足，AI集中度<限制 |

---

### Decision

**Definition:** A human or system choice to act on (or not act on) an Investment Opportunity.

**Characteristics:**
- The point where analysis meets action
- Can be: enter, exit, increase, decrease, hold, or pass
- Always recorded with: what was decided, why (which Opportunity), when, and by whom
- Answers: "What did we choose to do?"

**Examples:**
- `Decision: 以当前价位建仓中科曙光，仓位15%`
- `Decision: 暂不操作，等待ETF资金确认流入`
- `Decision: 因资本开支数据不及预期，降低AI服务器主题confidence`

**NOT:** A prediction. A Decision is an action commitment, not a forecast.

---

### Outcome

**Definition:** The actual result of a Decision, measured after a defined period.

**Characteristics:**
- Quantifiable (PnL, return %, risk-adjusted metrics)
- Always associated with a specific Decision and Thesis
- Recorded for learning — feeds Belief update (review loop)
- Answers: "Was the decision correct?"

**Examples:**
- `Outcome: +8.3% return over 14 days, thesis partially validated`
- `Outcome: -2.1% loss, exit triggered by invalidation condition`
- `Outcome: 0% (no trade executed), opportunity expired`

**NOT:** A judgment of the system. Each Outcome is a data point for the learning loop, not a success/failure verdict.

---

### Review

**Definition:** A structured retrospective analysis of Outcomes against the Beliefs and Theses that generated them.

**Characteristics:**
- Periodic (daily, weekly, per-thesis lifecycle)
- Compares: Expected (from Thesis) vs Actual (Outcome)
- Updates: Belief confidence, Evidence weights, Decision patterns
- Answers: "What did we learn from what happened?"

**Examples:**
- `Review: AI服务器信仰验证 — 三个月前判断正确，confidence从0.72 → 0.82`
- `Review: 某Thsis提前失效 — invalidation condition触发正确，无仓位损失`
- `Review: 系统在估值偏高时段过于乐观 — 需要降低valuation_sense维度的默认权重`

**NOT:** A report. A Review produces **Belief updates**, not just documentation.

---

## Complete Lifecycle

```
Observation (raw data)
    ↓ Truth Layer
Truth (verified fact)
    ↓ Explanation
Hypothesis (tentative, ≤0.5 confidence)
    ↓ ≥3 independent evidence
Validated Belief (confidence ≥0.6)
    ↓ Theme/Company aggregation
Investment Thesis (theme-rooted opportunity)
    ↓ + Timing + Portfolio Context
Investment Opportunity (actionable form)
    ↓ Decision
Decision (enter/exit/hold)
    ↓ Time passes
Outcome (PnL, return, validation)
    ↓ Review
Review (belief confidence update, evidence weight adjustment)
    ↓
Feedback Loop → back to Observation
```

## Entity Relationship Summary

```
Observation (What did we see?)
    │ validated by
    ▼
Truth (Is it real?)
    │ explained by
    ▼
Hypothesis (What might be happening?) ← tentative, needs more evidence
    │ validated by
    ▼
Belief (What do we know?)
    │ ── Theme Belief (由Hypothesis升级而来)
    │ ── Company Belief (由Theme Belief + Evidence推导)
    │
    ▼
Investment Thesis (What opportunity exists?)
    │ mapped to
    ▼
Company Support Degree (Which stocks benefit? How much?)
    │
    + Timing + Portfolio Context
    │
    ▼
Investment Opportunity (Should we act on this now?)
```

---

## Common Terms — What They Are NOT

| Term | Common Misuse | Correct Definition |
|---|---|---|
| **Theme** | Synonym for Industry/Sector | A narrative or structural force driving returns across industries |
| **Industry** | Used interchangeably with Theme | A classification of business activity (GICS/SW) |
| **Sector** | Same as Theme | A broad economic grouping (e.g., Technology, Healthcare) |
| **Signal** | Same as Observation | A derivative of Observation filtered by a specific rule |
| **Score** | Same as Belief Confidence | A numerical rating from a formula, not a cognitive assessment |
| **Buy/Sell** | The output of the system | NOT an output — the system outputs Opportunities, not orders |

---

## Language Enforcement Rules

1. **Code:** Variable names must use domain terms exactly as defined (e.g., `hypothesis`, not `guess` or `speculation`)
2. **Logs:** Log messages must use domain language (e.g., `hypothesis_promoted_to_belief`, not `confidence_upgraded`)
3. **Reports:** Human-facing reports may use natural language but the underlying data model must conform
4. **Design Documents:** New documents must reference this glossary for any domain-specific terms
5. **Reviews:** Code reviews check for language drift — if someone writes `themes` when they mean `sectors`, flag it

---

## Version History

| Version | Date | Changes |
|---|---|---|
| v1.0 | 2026-07-22 | Initial definition. Added Hypothesis as intermediate stage between Truth and Belief. |
