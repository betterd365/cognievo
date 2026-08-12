# Architecture Case Library

CogniEvo 的架构演化记录。

## 定位

这不是日志。这是一个可检索的**架构设计判断库**。

代码会过时，架构会被重构，但**为什么这样设计的判断**往往有更长的生命周期。这个库记录的不是「今天修了什么」，而是「为什么修、修了之后发现了什么、以后类似问题可以怎么办」。

## 索引

| # | Title | Category | Severity | Date |
|---|-------|----------|----------|------|
| [EV-0001](EV-0001-machine-cognition-missing-from-journal.md) | Machine Cognition Missing From Journal | Missing Layer + Boundary | ★ Verified → Reference | 2026-07-23 |
| [EV-0003](EV-0003-Observation-Signal-Density-Without-Evidence-Formation.md) | Observation Signal Density Without Evidence Formation | Missing Edge + Policy | — | 2026-07-27 |
| — | — | — | — | — |
| _(以下为待补录的历史案例)_ | | | | |
| EV-0002 | Truth ≠ Belief (Layer2评分问题) | Wrong Responsibility | — | Sprint 2B |
| EV-0004 | Memory Append-only (忘记相信过什么) | Memory + Missing Layer | — | Sprint 3A |

## 使用方式

触发任一 Trigger 后，先按 Category 或 Pattern 搜索已有案例：

```
grep -r "Category:.*Missing Layer" evolution_logs/
grep -r "Pattern:" evolution_logs/
```

如果找到匹配案例，优先复用其 General Principle，而不是从头分析。

## 成熟度统计

每月末运行 `evolution_logs/analyze.py`（待建）生成 Architecture Maturity 报表。
