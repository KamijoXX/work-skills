# work-skills

100% 脱敏的通用职场、质量保障（QA）与工程方法论公开技能库，兼容主流 Agent CLI（Antigravity / Claude Code / Codex CLI 等）。

---

## 一、 安全边界与 NDA 知识抽象防火墙

本仓库与个人私有库保持**零重叠**，所有内容必须同时满足以下红线：

1. **100% 脱敏**：严禁出现任何真实公司名、项目代号、内部系统/工具名、真实表名或字段名、未上线排期、真实日志及个人隐私信息。
2. **NDA 知识抽象防火墙**：严禁将在职期间接触到的公司内部私有规范、独有导表标记、特定工具链参数或真实线上事故复盘“脱敏/抽象化”后回流至本公开库。本库仅沉淀行业公开通用方法论。
3. **只读单向流动**：
   - 公司环境仅允许对本公开库做**匿名 HTTPS 只读拉取**，禁止在办公机配置个人 GitHub 账号、SSH Key 或写权限 Token，物理杜绝反向 `push`。
   - 引入外部脚本前须先自查所在组织的外部开源代码/脚本安全规范，并在运行前人工过目脚本源码。
   - 严禁将公司内部真实配置表、策划案或日志“脱敏后”发送至外部公网 AI；真实业务数据仅在组织合规的内网环境处理。

---

## 二、 跨平台拉取与离线使用方式

以下命令均兼容 **Bash** 与 **Windows PowerShell 5.1**（不使用 `&&` 链式拼接）。

### 1. 整库匿名只读克隆

```text
git clone https://github.com/<owner>/work-skills.git
```

### 2. 单技能稀疏检出（需 Git >= 2.25，整目录拉取含 `references/` 与 `scripts/`）

将 `<skill-name>` 替换为具体技能目录名（如 `table-audit`）：

```text
git clone --filter=blob:none --no-checkout https://github.com/<owner>/work-skills.git work-skills
cd work-skills
git sparse-checkout set skills/<skill-name>
git checkout
```

### 3. 无 Git / 内网断外网合规离线兜底

若受限环境无 Git 或禁止访问外网（严禁私自挂代理绕过网络策略）：
- 在合规允许的前提下，通过内部认可的离线传输方式携带纯文本 `.md` 规范；
- 或直接将对应 `SKILL.md` 及 `references/*.md` 内容作为会话初始指令/本地参考文档按路径引用。

---

## 三、 技能索引

| 技能名 | 适用场景 | 负面边界（NOT for） |
| :--- | :--- | :--- |
| `adversarial-battle` | 测试用例、技术方案/脚本、文档规范、重大决策的多轮对抗盲审共识 | 简单事实查询、常规润色、纯访谈式理思路 |
| `table-audit` | `.xlsx` / `.xlsm` / `.csv` / `.tsv` 大表与多 Sheet 配置表的两阶段探针与 6 层离线扫雷 | 策划案玩法用例设计、海外 LQA 体验测试、Linux/ADB 设备排障 |
| `game-qa-design` | 策划案 5 步用例拆解、海外 LQA 专项扫雷、前后端 5 步定责/Linux·ADB 命令、业务伪代码 6 步扫雷 | 全量 Excel/CSV 配置表离线扫描（请转交 `table-audit`） |
