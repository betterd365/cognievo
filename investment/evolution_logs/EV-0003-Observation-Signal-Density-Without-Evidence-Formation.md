EV-0003

Title:      Observation Signal Density Without Evidence Formation
Status:     Draft
Date:       2026-07-27
Category:   Missing Edge
Secondary:  Policy
Severity:   Medium (模式验证价值高)
Reusability: ★★★★★ (第一条 Edge 缺失案例，Policy 模式试验场)

──────────────────────────────────────────────
Architecture Case Library — Cognition Evolution Log
──────────────────────────────────────────────

Trigger
────────
2026-07-27 17:13 Cognitive Daily 重跑显示：
长鑫科技 24h 内出现 3 条独立 Observation：

  1. "长鑫上市前，高盛紧急召开电话会：中国DRAM产能有望翻倍"
  2. "高开471%，中一签赚2万！长鑫科技市值直冲3万亿，A股新股王诞生！"
  3. "长鑫，到底值多少钱？"

同时相关主题 DRAM、半导体出现高密度覆盖。
3 条 Observation 各自独立存储在 Observation Store 中，
认知链在 Observation 停止，没有进入 Evidence→Truth→Belief。

Friction
─────────
人脑可以看到一个清晰的"主题信号"正在形成：
  - 高盛 DRAM 产能翻倍预期
  - 长鑫上市市值 3 万亿
  - 新股王话题性
  - 与 AI 算力主题形成联动

但系统视角下，这些只是 3 条互不相干的新闻记录。
人必须在脑子中手动完成"密度→证据→Truth→Belief"的认知压缩。
系统有感知能力（Observation Pipeline 正常工作），
但缺少把感知压缩为认知单位的 Policy。

Trace
──────
人脑压缩链路：
  3 条 Observation
    ↓ (人脑自动完成)
  长鑫科技处于重大事件窗口
    ↓
  可能形成 AI/半导体主题的新子方向
    ↓
  评估是否调整信念

系统实际链路：
  3 条 Observation → Observation Store
    ↓ Edge-OE 缺失
  无 Evidence 生成
    ↓
  无 Truth 更新
    ↓
  AI Infrastructure Belief 不受影响

断点位置: Observation → Evidence Edge（Edge-OE）缺失。
Observation Store 中已有数据，但没有任何 Policy 定义
"什么样的 Observation 聚集值得转化为 Evidence"。

Root Cause
───────────
Observation Store 只存储、不分析。
系统缺少一条将 Observation 密度转化为 Evidence 的 Edge。
这不是 Node 缺失（Observation、Evidence 模块都存在），
而是 Edge 缺失——没有连接通道让数据从 Observation 流入 Evidence。

这条 Edge 缺失属于 Policy 层问题：
系统已经有了 Capability（观察、证据生成、Truth、Belief），
但缺少一条 Policy 定义"什么情况下应当把观察聚集识别为值得评估的信号"。

Category
────────
Primary:   Missing Edge      — Observation → Evidence 没有正式连接
Secondary: Policy             — 问题根因在 Policy 层，不在 Capability 层

Pattern
───────
Human recognizes information clustering,
Runtime only stores isolated observations.

→ 当用户可以在脑内看到系统无法表达的"主题信号"时，
  首先怀疑 Observation → Evidence Edge（Edge-OE），
  而不是更多或更好的 Observation。

Anti-pattern
─────────────
AP-001: 给 Cognitive Daily 增加"热点评分"
  → Dashboard ETL — 展示层不应该替代认知层的判断。
    新闻数量 × 权重 = 热点排名 只是把缺失 Edge 隐藏到展示层。
  → 已否决。

AP-002: 直接根据新闻密度创建 Decision
  → Observation → Decision 跳过 Evidence→Truth→Belief。
    这是典型的 Agent 幻觉行为。
  → 已否决。

AP-003: 并行写入两套 Store 来"同步"
  → 违反 Node 稳定、Edge 演化的原则。
    两个 Store 应该通过 Edge 连接，不是合并。
  → 已否决。

Rejected Alternatives
─────────────────────

Rejected Solution #1:
  在 Observation Pipeline 增加"实体密度检测"，直接产生 Evidence。

Rejected Because:
  这会绕过 Governance——密度检测的规则应该属于 Edge Policy，
  而不是硬编码到 Observation Pipeline 内部。
  Pipeline 的职责是采集和存储，不是判断和转化。

Rejected Solution #2:
  修改 Cognitive Daily 展示层，增加"热门实体 Top 5"。

Rejected Because:
  AP-001 (Dashboard ETL)。展示层不应承担认知层的转化职责。
  且"热门"缺乏 Policy 定义——什么是热门？多少条算高密度？
  多个主题的权重如何比较？这些问题应该在 Policy 层回答。

Rejected Solution #3:
  创建 Observation→Decision 快速通道（高密度直接触发交易信号）。

Rejected Because:
  严重违反 V4 Invariant（Truth does not produce Action／Observation cannot modify Belief）。
  即使 Observation 密度很高，也必须经过 Evidence→Truth→Belief→Decision 标准链路。
  跳过认知链等于信任噪音。

Solution
────────
本案例不生成 Fix（冻结期不修改 Runtime）。
但作为 Edge-OE Policy 的第一个设计输入：

1. Edge-OE (Observation → Evidence) 的设计必须回答：
   - 什么样的 Observation 聚集值得转化为 Evidence？
   - 多少时间窗口、多少条数、多少来源多样性？
   - Evidence 的 strength/confidence 如何从聚集特征推导？
   - Edge 的触发方式是 event-driven（每当有新 Observation 就评估），
     还是 schedule-driven（每小时/每日批量评估）？

2. 本案例作为 Edge-OE Policy 的天然测试输入：
   - entity: 长鑫科技
   - observation_count: 3
   - time_window: 24h
   - source_diversity: low（全 wallstreetcn）
   - related_topics: DRAM, Semiconductor, Memory, AI Infra
   - signal_type: theme_density
   - evidence_strength: medium
   - direction: positive

3. 验证实验（非侵入，冻结期可做）：
   创建 Observation Cluster Report（只读工具），输出：
     24h 高密度实体汇总
     → 人工判断"这个聚集是否值得进入 Evidence？"
     → 验证未来 Edge-OE 的规则设计

Result
──────
本案例明确验证了 ADR-011 的核心主张：
Capability 已经足够，问题在 Policy。

具体：
- Observation Capability ✅（数据采集正常）
- Evidence Capability ✅（模块存在）
- 连接 Policy ❌（没有 Edge-OE 定义什么情况下 Observation→Evidence）

这是 CogniEvo 从"Node 驱动"到"Edge 驱动"的转型中，
第一个完整的"Capability 工作、Policy 缺失"案例。

General Principle
─────────────────
当用户可以在脑内识别出系统无法表达的认知模式时，
首先检查 Edge（现有 Capability 之间的连接 Policy），
而不是新增 Node（更多 Capability）。

这个原则适用于任何有 Observation→Evidence 阶段的认知系统：
  • 投资研究：新闻密度→投资主题判断
  • 医疗诊断：症状聚集→鉴别诊断
  • 质量控制：缺陷模式→工艺改进
  • 社交网络：话题趋势→内容运营决策

──────────────────────────────────────────────
References
──────────
• ADR-011: Connected Cognition Architecture — Policy Specification (Section 2.3)
• Cognitive Daily 2026-07-27 (17:13 重跑)
• 长鑫科技 24h 3篇 Observation 证据链
• Protocol: cognitive-architecture/cognitive-evolution-loop — Fix Gate, Edge 优先原则
