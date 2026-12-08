---
name: adversarial-battle
description: Run multi-round adversarial blind reviews between a proposer and an isolated strict reviewer until explicit sign-off or a hard round limit. Use when auditing test cases, technical designs, scripts, specs, or major decisions, or when the user says "battle". NOT for simple fact lookups, routine rewrites, or open-ended brainstorming interviews.
---

# Adversarial Battle（多轮对抗盲审共识）

通过「提案方 vs 隔离上下文的严厉盲审方」多轮对抗迭代，消除单视角盲区与迎合滤镜，输出中性、经得起挑刺的最终方案。

## 触发与负面边界

- **适用**：测试用例评审、脚本与技术方案审查、规范/文档质检、重大决策利弊对抗。
- **不适用（NOT for）**：简单事实查询、无需对抗验证的日常文本润色、或纯需求访谈式梳理（访谈请用需求澄清类流程）。

## 核心铁律

1. **硬熔断上限**：默认 `Max Rounds = 3`；仅当用户显式要求时可放宽，但**绝对上限为 `5` 轮**。
2. **软收敛止损**：连续 2 轮未发现新的 `P0` / `P1` 实质性缺陷且仅剩措辞微调时，主动收敛结案。
3. **事实与假设分离**：严格区分「已核实事实」与「待核实假设」，禁止双方凭空脑补未提供的约束或数据。
4. **Review Packet 去偏红线**：发送给盲审方的待审包**仅允许包含**：
   - ① 任务目标与硬性约束；
   - ② 待审产物本体；
   - ③ 对应评分尺（按需加载 `references/rubrics.md`）。
   **严禁夹带**主 Agent 的自我辩护、结论倾向、情绪安抚或自我打分。

## 跨 CLI 执行协议（自动路由）

### 模式 A：当前环境支持原生隔离 Subagent
1. 主 Agent 整理去偏后的 Review Packet，派发独立子代理（严厉挑剔派）进行零滤镜盲审。
2. 收到盲审意见后，主 Agent 逐条表态：**认账并给出修改案** 或 **给出客观反驳依据**，将修改后的产物本体再次发回同一盲审子代理复审。
3. 循环直至盲审方给出「签字放行（APPROVED）」或触发熔断上限。

### 模式 B：当前环境不支持子代理，或子代理会继承父上下文
- **严禁在同一会话内进行“左右互搏式”角色扮演假盲审**（上下文锚定与自我迎合会让评审失效）。
- 自动切换为**跨会话人工交接协议**：
  1. 输出一个完整、可直接复制的「独立盲审交接包（Self-contained Review Packet）」，内含去偏产物、目标约束与 `references/rubrics.md` 中对应的评分尺；
  2. 引导用户新建一个空白隔离会话粘贴该交接包获取独立评审；
  3. 用户将外部评审意见带回本会话后，由主 Agent 逐条修订并生成下一轮交接包，直至外部评审签字放行或达到 `Max Rounds`。

## 结构化输出契约

### 1. 盲审方每轮输出格式
- **放行结论**：`签字放行（APPROVED）` 或 `打回修改（REJECTED）`
- **分级问题清单**：按 `P0（致命硬伤/必须改）`、`P1（明显短板/强烈建议改）`、`P2（可优化）` 逐条编号，注明具体位置与修改要求
- **签字放行条件**：明确列出必须全部满足的硬性条件

### 2. 达标放行后的最终交付格式
- **共识终稿**（或最终定稿清单）
- **关键变更摘要**（本轮 Battle 修复了哪些 P0/P1 核心隐患）
- **残余风险 / 待人确认项**（需要人类最终核实或拍板的事项）

### 3. 触发硬熔断（到达 `Max Rounds` 仍未放行）输出格式
- 立即停止循环，输出《未决分歧清单》，逐条列出：`分歧点 | 提案方依据 | 盲审方依据 | 风险对比 | 推荐拍板选项`，交由用户最终决策。
