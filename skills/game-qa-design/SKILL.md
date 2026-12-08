---
name: game-qa-design
description: Design game QA test cases, run overseas LQA UX/text audits, triage client-vs-server bugs with Linux/ADB commands, and audit isolated game-logic pseudocode. Use for feature design review, LQA checks, bug triage, or gameplay logic review. NOT for scanning full Excel/CSV configuration tables (use table-audit instead).
---

# Game QA Design（游戏 QA 业务设计与排障）

面向商业化手游、SLG 与海外多端发行的通用游戏 QA 实战指南。

## 触发与负面边界

- **适用**：策划案/玩法系统测试用例拆解、海外多语言 LQA 专项扫雷、前后端 Bug 定责与 Linux/ADB 排障、单段业务伪代码逻辑扫雷。
- **不适用（NOT for）**：全量 `.xlsx`/`.csv` 配置表扫描或导表 Diff 离线校验（请转交 `table-audit`）。

## 任务路由（按需加载 `references/`）

1. **策划案 / 玩法系统拆解 & 业务伪代码扫雷**
   - 读取 `references/testcase-framework.md`。
   - 先报总纲（主流程、边界数值、并发/跨点异常、外部耦合、非功能五层），再展开可执行用例；遇到购买/领奖/扣费伪代码，严格执行 6 步扫雷与 `count/num` 四连问。
2. **海外发行 / 多语言 LQA 专项**
   - 读取 `references/lqa-checklist.md`。
   - 覆盖长语种超框、RTL 镜像排版、字体三元组缺字、占位符/富文本闭合、UTC 与夏令时切换、海外支付与地区合规。
3. **前后端定责 & 日志/设备排障**
   - 读取 `references/triage-commands.md`。
   - 按 5 步低成本到高成本链路定责，输出可直接执行的 Linux/ADB 排查命令与提单证据清单。

## 结构化输出契约

- **用例拆解**：按 `[模块/维度] | [测试场景] | [前置与边界] | [预期结果]` 输出；
- **排障定责**：按 `疑似归属（前端/后端/配置表） | 排查步骤与命令 | 提单必备证据清单` 输出；
- **伪代码扫雷**：按 `[严重度 P0/P1/P2] | [行号/逻辑段] | [漏洞类型] | [攻击/异常路径] | [修复建议]` 输出。
