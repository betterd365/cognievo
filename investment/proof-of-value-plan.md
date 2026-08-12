# Proof of Value Plan — 90-Day Cognitive Validation

**Status:** Plan (Executable after Sprint 2)
**Date:** 2026-07-22
**Scope:** Single-theme validation (AI Infrastructure, ~10 companies)
**Purpose:** Prove that Investment Intelligence produces anticipatory, explainable, self-correcting judgments that reduce human cognitive load.

**Reference:** ADR-008 (Validation Strategy — 5 Observable Metrics)

---

## 1. Experimental Scope

### Chosen Theme: AI Infrastructure

**Why this theme:**
- High data availability (fund flows, orders, capex announcements)
- Multi-dimensional (stocks, ETFs, industry data, policy)
- Active market narrative — easy to observe consensus forming
- User already has domain expertise for validation

### Watchlist Companies

| Company | Sector | Role in Theme | Rationale |
|---|---|---|---|
| 中科曙光 | AI Server | Primary beneficiary | Core position in AI computing |
| 浪潮信息 | AI Server | Primary beneficiary | Largest AI server maker in China |
| 工业富联 | AI Server/Components | Supply chain | Major assembly partner |
| 紫光股份 | Networking | Network infrastructure | Switch/routing for AI clusters |
| 中际旭创 | Optical Module | High-speed interconnect | 800G/1.6T demand driver |
| 新易盛 | Optical Module | High-speed interconnect | Peer to 中际旭创 |
| 寒武纪 | AI Chip | Upstream | Domestic AI chip design |
| 海光信息 | AI Chip | Upstream | Domestic GPU/DCU |

**Optional (secondary watch):**
- 拓维信息 (昇腾生态)
- 神州数码 (分销 + 昇腾)

---

## 2. Daily Operating Model

### Morning (pre-market, ~09:00)

System produces **Investment Opportunity Brief** answering:

```
今日关注：
1. 当前核心 Belief 状态
   - AI基础设施 → Confidence: 0.82 ↑ (reason: 机构资金流入)
   - 新 Hypothesis: 机器人产业链 → Confidence: 0.35 (待验证)
2. 昨日关键变化
   - 资金: 龙虎榜净买入中科曙光 1.2亿
   - 产业: 无显著变化
3. 今日关注机会
   - 中科曙光: Thesis "AI服务器需求增长" → Confidence 0.80
   - (最多3个)
4. 失效风险提醒
   - 如果资本开支不及预期 → 降低 AI 信心
```

### User response (~10 min)

User reviews the brief and provides:
- **Agree/Disagree** with each belief
- **Correction** if system missed something
- **"I didn't know that"** if system surfaced something new

### Evening (post-market, ~17:00)

System produces **Belief Review**:

```
今日验证：
- 昨日判断: "机构资金流入AI服务器" → 今日龙虎榜确认 → 正确 ✅
- 今日新Observation: 光模块订单预期上调 → 形成新Hypothesis
- Confidence更新: AI 0.78 → 0.82 (+0.04)
- Total Beliefs: 3 active, 1 hypothesis, 0 weakening
```

---

## 3. Metric Tracking Mechanism

### Metric Dashboard

Tracked per day in a structured log:

| Date | Theme | Metric | Value | Evidence |
|---|---|---|---|---|
| D1 | AI Infra | Anticipation | Lead: +0d (baseline) | System formed Hypothesis on {date} |
| D15 | AI Infra | Explainability | 85% complete | 17/20 beliefs have evidence chains |
| D30 | AI Infra | Stability | 2 reversals, 100% justified | All 4 changes traceable to evidence |
| D45 | AI Infra | Error Correction | L2 achieved | Invalidated solar hypothesis archived |
| D60 | AI Infra | Cognitive Load | "Surfaced ETF flow I missed" | User logged "I didn't know" |

### Automated Metric Computation (Post-Sprint 3.5)

| Metric | Data Source | How to Compute |
|---|---|---|
| Anticipation | Hypothesis.created_at vs external timeline | first_observation_date vs market_consensus_date |
| Explainability | BeliefEvidence links | COUNT(evidence_ids with valid refs) / COUNT(total beliefs) |
| Belief Stability | Belief.confidence history | DIRECTION_CHANGES per 30d, EVIDENCE_CHECK per change |
| Error Correction | Belief.status transitions | % of invalidations with evidence trigger |
| Cognitive Load | User feedback log | Qualitative — logged by user |

---

## 4. Phase Schedule

### Phase 1: Baseline (Days 1-14)
**Goal:** Establish observation baseline, calibrate system

- System forms initial Hypothesis from existing data
- User logs current independent research time
- No expectation of anticipation — system is learning the theme landscape
- Metric focus: Explainability (can the system articulate its initial beliefs?)

### Phase 2: Operation (Days 15-60)
**Goal:** Continuous operation, metric collection

- System produces daily Brief + Review
- User provides feedback
- Metric focus: Anticipation, Stability, Error Correction
- First "I didn't know" moments expected in this phase

### Phase 3: Evaluation (Days 61-90)
**Goal:** Stabilize, measure, decide

- System beliefs should be stable and evidence-rich
- User should be able to reduce independent research
- Metric focus: Cognitive Load Reduction
- Final evaluation against success criteria

---

## 5. Success Criteria

### Minimum (Proof of Concept)

| Criterion | Condition | Evidence |
|---|---|---|
| 1. 90 days of stable judgment | System produces non-empty brief on ≥85% of trading days | Log |
| 2. ≥70% beliefs with complete evidence | EvidenceChainCompleteness ≥ 0.70 | Metric 2 |
| 3. ≥3 anticipations with ≥3 day lead | Anticipation metric met | Metric 1 |
| 4. ≥1 error correction (L2) | One belief completed full lifecycle | Metric 4 |
| 5. User reports reduced cognitive load | "This saved me time" ≥1x/week in last 30 days | Metric 5 |

### High Bar

| Criterion | Condition |
|---|---|
| 1. Anticipation | ≥5 anticipations with ≥7 day lead |
| 2. Explainability | ≥90% complete evidence chains |
| 3. Belief Stability | Every reversal justified by evidence |
| 4. Error Correction | L3 learning documented (system generalized from past error) |
| 5. Cognitive Load | User no longer independently scans for this theme |

### Breakthrough Signal

A single documented instance where the user says:

> "I didn't know that. The system found something I would never have found in my normal research flow."

This is the moment the system transitions from "tool" to "cognitive partner."

---

## 6. Failure Modes

| Failure Mode | Indicator | Response |
|---|---|---|
| **Lagging indicator** | All beliefs form after market consensus | Raise Observation sensitivity, check data gateway latency |
| **Noise-chasing** | Belief confidence oscillates >4x/30d | Increase evidence threshold for Hypothesis→Belief promotion |
| **Confirmation bias** | Belief confidence never drops despite contradictory evidence | Audit invalidation conditions, check decay function |
| **Evidenceless beliefs** | High confidence beliefs with zero evidence_ids | Enforce Schema validation at creation time |
| **User ignores output** | User stops reading Daily Brief for >5 consecutive days | Check signal-to-noise ratio, reduce output frequency |

---

## 7. Decision Gate (Day 90)

After 90 days, answer:

**"Should Investment Intelligence continue?"**

- **YES** — All minimum criteria met → Full implementation, expand to 3-5 themes
- **CONDITIONAL** — Some criteria met, others close → Continue PoV for 30 more days with adjustments
- **NO** — Most criteria failed → Architecture review: what went wrong?

---

## 8. Log Template

### Daily Log Entry

```json
{
  "date": "2026-07-22",
  "day_of_pov": 1,
  "theme": "AI基础设施",
  "belief_state": {
    "total_active": 2,
    "total_hypothesis": 1,
    "total_weakening": 0
  },
  "highlights": [
    {
      "type": "anticipation",
      "text": "系统在板块启动前3天形成Hypothesis",
      "lead_days": 3
    }
  ],
  "user_feedback": {
    "time_spent_minutes": 8,
    "found_new_info": true,
    "i_didnt_know_count": 1,
    "correction_count": 0,
    "agreement_rate": 0.80
  },
  "metrics_snapshot": {
    "explainability": 0.85,
    "belief_stability_justified_rate": 1.0,
    "error_correction_level": "L2"
  }
}
```

### Weekly Dashboard

```json
{
  "week": 1,
  "anticipation_count": 1,
  "anticipation_avg_lead_days": 3.0,
  "explainability": 0.85,
  "stability_reversals": 2,
  "stability_justified": 2,
  "error_corrections": 1,
  "i_didnt_know_count": 3,
  "user_time_avg_min": 8,
  "user_agreement_avg": 0.80
}
```
