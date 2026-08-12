EV-0001

Title:      Machine Cognition Missing From Journal
Status:     Verified  →  Reference (待下周验证确认后晋升)
Date:       2026-07-23
Category:   Missing Layer
Secondary:  Boundary
Severity:   High
Reusability: ★★★★★

──────────────────────────────────────────────
Architecture Case Library — Cognition Evolution Log
──────────────────────────────────────────────

Trigger
────────
Growth Board 显示「本月认知变化：1天」。

Friction
─────────
每天 Belief 都在变化（AI基础设施 Belief 0.63→0.71），但 Journal
统计显示只有 1 天发生变化 —— 1:10 的严重失真。

系统每天都在演化，但报表说它几乎没有变化。
这种落差本身就是最强烈的架构信号。

Trace
──────
推送层: Growth Board → 本月认知变化: 1天
  ↓
存储层: cognitive_journals → check_cognition()
  ↓
查询层: reflection_q1 → 只有人工填写的数据
  ↓
认知层: Belief Review → 每天都在更新 belief_state.json
  ↓
观察层: Cognition Loop → 每天都有 Belief/Truth/Evidence 变化

断点位置: 机器认知（Belief/Truth/Evidence 变化）从认知层产生后，
          没有管道进入存储层 → Journal → 推送层。

Root Cause
───────────
Journal 的「认知变化」统计仅依赖人工 reflection_q1 字段。
Belief Review 和 Cognition Loop 的产出从未进入 Journal，
导致系统无法在报表中表达自己每天的认知演化。

Category
────────
Primary:   Missing Layer      — 缺少一个「机器认知自动记录层」
Secondary: Boundary           — 机器认知与人类反思的职责边界未分离

Pattern
───────
人类能推断系统有变化（「今天 Belief 涨了」），
但系统没有能力在报表中表达这一事实。

→ 当用户能感知到的信息，系统无法自我记录时，通常是 Missing Layer。

Anti-pattern
─────────────
在 Growth Board 统计层打补丁（如改为 count all decisions）。
或者更糟糕：自动写 reflection_q1，假装系统认知就是人类反思。

→ 补统计指标不解决信息流断点。自动覆盖反射层会破坏边界。

Rejected Alternatives
─────────────────────

Rejected Solution #1:
  让 generate_today_auto() 自动写入 reflection_q1。

Rejected Because:
  Human Reflection ≠ Machine Cognition。
  自动覆盖会混淆「系统改变了观点」和「你改变了观点」，
  这一层分离恰恰是 CogniEvo 最有价值的特征之一。

Rejected Solution #2:
  在 Growth Board 的 check_cognition() 中加入其他统计维度
  （比如 count belief_state entries），不动 Journal。

Rejected Because:
  不在根因层修复，而是让查询层绕路。问题在下游伪装成没问题，
  但认知层的产出仍然没有被记录 —— 会出现在其他环节。

Solution
────────
新增 system_cognition 字段（TEXT），作为机器认知的专属记录层。

具体修改：
  • DB:   cognitive_journals 表新增 system_cognition 列
  • API:  save_journal() 新增 system_cognition 参数
  • 自动: cognievo_journal.py 新增 generate_system_cognition()，
          从 cognition_loop state + belief_state.json + outcomes 表
          自动生成今日机器认知摘要
  • 展示: render_journal() 在「被验证」和「反思」之间插入
          🤖 今日系统认知 独立章节
  • 统计: Growth Board 拆为 System Cognition（机器）和
          Human Reflection（人类）两组独立指标

Result
───────
Journal 正式分离「系统认知」和「人类反思」为两层：

  机器认知 → system_cognition（自动）
  人类反思 → reflection_q1/q2/q3（人工）

Growth Board 分别统计：
  • System Cognition: Belief/Truth 更新天数、Evidence 增量
  • Human Reflection: 反思完成天数、连续反思天数

Verification
─────────────
下一周的 Growth Board 应该显示：
  • System Cognition > 0 天（如果有 cognition loop 运行）
  • Human Reflection 与以往持平或上升
  • 不再出现「认知变化 1 天」而实际每天都有的失真

验证状态: ⏳ 待观察（Next: 2026-07-24 ~ 2026-07-30）

General Principle
─────────────────
当机器产生新的认知时，应新增 Machine Cognition Layer 来承载，
而不是覆盖或借用 Human Reflection Layer。

机器认知和人类反思应该并行呈现、独立统计。
这一原则适用于任何需要「人—系统」协同认知的领域：
  • CRM: 系统分析结论 vs 销售直觉
  • 医疗: AI 诊断建议 vs 医生判断
  • 教育: 学习路径推荐 vs 教师经验

──────────────────────────────────────────────
References
──────────
• Protocol:  cognitive-architecture/cognitive-evolution-loop
• ADR:       （待关联 — 本次修正未创建正式 ADR）
• Code:      cognievo_journal.py :: generate_system_cognition()
• Code:      cognievo_growth.py :: check_system_cognition()
• Code:      cognievo_growth.py :: check_human_reflection()
• DB:        cognitive_journals.system_cognition (TEXT)
