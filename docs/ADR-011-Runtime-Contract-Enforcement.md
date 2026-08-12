# ADR-011: Runtime Contract Enforcement

**Status:** Accepted (2026-08-03, Validation Phase — 外部对抗性架构复核后采纳)
**Date:** 2026-08-03
**Author:** Hermes (CogniEvo Architecture) + 外部独立评审
**Supersedes:** N/A
**Related:** ADR-006 (Investment Intelligence Domain), ADR-007 (Belief Lifecycle Alignment), ADR-008 (Validation Strategy), CDOP Phase 2 五层不变式, V4 Handbook Principle 2 / Principle 4 / EIL 规则①⑤

---

## Context

CogniEvo 的架构约束长期只存在于文档层：

```
Before（文档约束，运行时无强制力）：
  Observation cannot directly update Belief
  Evidence required for Belief
  Decision requires Belief Context
```

但实际运行路径：

```
cron / python script
        ↓
   database INSERT/UPDATE
        ↓
     (绕过所有约束)
```

2026-07-15~07-16 的实证（cognievo.db，2026-08-03 复核确认）：

- **decision_evidences.observation_id 30 行全部 NULL** —— 证据与观察无关联，违反 EIL 规则①⑤
- **belief_snapshots 18 条 claim 全空**，confidence 硬编码（0.5/0.4/0.73 重复出现），belief_type 就是 topic 本身 —— Belief 从常量生成而非从 Evidence 集成，违反 Principle 2
- **verification_results 33 条 context 硬编码 belief_topic="macro"** —— 假验证
- **decisions #5-8 的 target_price/stop_loss/entry_price 全为 NULL**，状态却进入 WAITING_VERIFICATION —— 上游错误由下游承担
- **#5/#7 同实体、#6/#8 同实体连续两天重复创建** —— 无去重规则

结论：**架构不变式必须可执行（executable constraints），否则文档约束等于没有约束。**

---

## Decision

### 核心主张

> **Architecture invariants must be executable constraints.**
> 所有关键状态迁移必须走 Service Layer → Domain Rule Validation → Persistence。
> 禁止 cron/script 直接 SQL UPDATE。

### 强制路径

```
Service Layer (public API)
        ↓
Domain Rule Validation (guards, state machine, constraints)
        ↓
Persistence
```

### 禁止路径

```
cron / python script → SQL UPDATE / INSERT（绕过 Service）
```

### 实施清单（对应 P0-C / P0-A / P0-B）

| 层 | 机制 | 强制内容 |
|---|---|---|
| Belief Write Guard | 服务层 REJECT（非 WARNING） | claim 非空；evidence_count>0；confidence 非硬编码；source evidence 已关联；lifecycle status 合法 |
| Decision State Machine | 合法状态迁移表 | DRAFT→…→VERIFIED/FAILED/TIMEOUT；新增 VERIFICATION_BLOCKED / VERIFICATION_INVALID / MANUAL_REVIEW |
| Decision Creation Validation | 创建入口强校验 | stock domain: entry_price/target_price/stop_loss 必填，缺则拒绝创建（不让下游承担上游错误） |
| Evidence Trace | DB 层约束（非代码判断） | 新数据 observation_id NOT NULL；历史 legacy_unverifiable 不回填 |
| 跨层写保护 | 唯一入口 | belief_snapshots/belief_reviews 只能经 guard 函数写入，禁止模块直接 UPDATE |

### 保留的不变式（本次修复不触碰）

- EIL 三层分离 / Phase 2 五层不变式：Obs→Ev→Truth→Belief→Decision
- Principle 4（V1 冻结期）：Belief only Review, never auto-modify
- EIL 规则⑤：实体→主题映射用显式词典，绝不用 AI 分类
- CDOP Sprint 3.5：最小 Evidence 转换用人工可验证规则，非 LLM

---

## Consequences

**Positive:**
- 伪 Belief（空 claim / 硬编码 confidence）在写入时即被拒绝，认知污染停止扩散
- 缺 target/stop 的决策不再进入验证队列，历史 #5-8 被标记 VERIFICATION_INVALID（保存不确定性，不压缩成错误结论）
- 证据追溯变为数据库层约束，任何新代码绕过 guard 会直接报错而非静默污染

**Negative:**
- 现有调用方（stock_analysis._record_decision 等）必须适配新签名，否则写入失败
- 历史 30 条 decision_evidences 无法追溯 observation，只能标记 legacy_unverifiable（信息不可恢复，不编造）
- 短期内合法写入路径变窄（stock 决策必须带齐交易参数 + 证据链），可能降低自动决策记录频率 —— 这是有意为之：**没有足够认知支撑的决策本就不该被记录**

**Migration:**
- 历史 #5-8: status → VERIFICATION_INVALID, reason = missing_execution_criteria（保留 outcomes 四连败记录，不伪造 FAILED）
- 历史 decision_evidences: 标记 legacy_unverifiable，不回填 observation_id
- 新代码一律走 guard 函数

---

## References

- EV-0003 Observation-Signal-Density-Without-Evidence-Formation（Capability 已够、问题在 Policy 的首个实证）
- 外部对抗性架构复核（2026-08-03，独立 LLM 评审 + DB 实证）
- V4 Handbook: Principle 2, Principle 4, EIL 规则①⑤
- CDOP: Phase 2 五层不变式, Sprint 3.5
