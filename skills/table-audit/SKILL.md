---
name: table-audit
description: Audit large spreadsheets and multi-sheet configuration tables (.xlsx, .xlsm, .csv, .tsv) using a two-phase zero-dependency Python probe and deterministic offline scanning. Use when inspecting config tables, checking table diffs, or writing data validation scripts. NOT for game feature test-case design, LQA UX checks, or Linux/ADB log triage (use game-qa-design instead).
---

# Table Audit（大表离线探针与 6 层扫雷）

面向多 Sheet 配置表与结构化数据表的确定性离线审计流程。**严禁将整张 Excel/CSV 原文塞入大模型上下文。**

## 触发与负面边界

- **适用**：`.xlsx` / `.xlsm` / `.csv` / `.tsv` 配置表结构探查、全量数据校验脚本编写、版本 Diff 夹带复核。
- **不适用（NOT for）**：策划案玩法测试用例拆解、海外 LQA 体验测试、前后端日志/ADB 排障（请转交 `game-qa-design`）。

## 严格只读与防破坏铁律

1. **严禁原地修改原文件**：`scripts/probe_table.py` 及任何后续生成的校验脚本必须以只读方式打开目标表，禁止调用保存/写回接口。
2. **输出物理隔离**：生成的临时校验脚本与扫描报告统一写入系统临时目录（Windows `%TEMP%\table-audit\` 或 Unix `/tmp/table-audit/`）或用户显式指定的隔离输出目录，**严禁写入 Git/SVN 版本库工作区**，防止误提交。

## 环境自检与格式降级

1. **检查 Python 3.8+**：运行 `python --version`。
   - 若本机**无 Python 环境**：禁止整表贴入上下文；引导用户导出目标表前 10 行表头 + 版本 Diff 文本片段后再做局部语义复核。
2. **格式处理**：
   - `.xlsx` / `.xlsm` / `.csv` / `.tsv`：直接由预置零第三方依赖脚本 `scripts/probe_table.py` 处理（无需 `openpyxl` 或 `pip`）。
   - `.xls`（旧版二进制格式）：脚本会明确拦截；引导用户先在表格软件中另存为 `.xlsx` 或 `.csv` 再扫描。

## 两阶段探针标准工作流

### Phase 1：原始结构预览（Preview）
运行探针预览各 Sheet 名称、合并单元格、连续空行熔断状态及前 N 行原始网格（不猜表头结构）：

```text
python scripts/probe_table.py "<文件路径>" --mode preview --preview-rows 10
```

*(若 Sheet 超过 20 个，默认仅列出 Sheet 名与前 3 行摘要，可用 `--sheet "<Sheet名>"` 指定单个 Sheet 深入预览。)*

**向用户/调用方确认 3 项 Schema 参数后再进 Phase 2**：
1. 英文字段名所在行号（`--header-row`）；
2. 真实数据起始行号（`--data-start-row`）；
3. 注释行前缀（如 `#` / `//`，`--comment-prefix`，无则留空）。

### Phase 2：全量流式列画像（Profile）
按确认后的行号跑全量流式统计，输出每列前 3 个非空样例、去重枚举（<= 10 种全列，> 10 种报类型分布与空值数）、全角标点/隐藏换行命中数、公式无缓存 `[FORMULA_NO_CACHE]`、错误值 `[EXCEL_ERROR]` 及日期序列号 `[DATE_SERIAL]`：

```text
python scripts/probe_table.py "<文件路径>" --mode profile --header-row <行号> --data-start-row <行号>
```

### Phase 3：定向全量校验与异常复核
1. 基于 Phase 2 画像与 `references/audit-rules.md` 的 6 层扫雷清单，在系统临时目录生成定向 Python 校验脚本并离线全量扫描；
2. 仅将脚本筛出的可疑异常行或小范围 Diff 交给 AI 做语义复核。

## 结构化输出契约

所有校验结果统一按以下 5 列输出，确保可直接用于提单定位：

`[严重度 P0/P1/P2] | [定位坐标 Sheet!Row:Col] | [命中规则] | [原始证据摘录] | [修复建议]`
