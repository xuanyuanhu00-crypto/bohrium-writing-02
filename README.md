# academic-polish：语义保持的学术语言润色 Skill

对中英文科研文本做**最小编辑**润色：修正语法、搭配、标点硬错误；术语表驱动全篇统一；限定词强度、数值、单位、引用编号、图表指向经脚本机检守恒；交付**润色后全文＋逐句修改记录＋术语表＋机检状态报告**，每处修改可回溯、可复核。

## 组成

| 文件 | 作用 |
|---|---|
| `SKILL.md` | Skill 本体：触发条件、守恒清单、七步工作流、诚实性规则 |
| `scripts/split_sentences.py` | 中英文分句编号，保护小数/缩写/引用标号，输出可无损重组的 sentences.json |
| `scripts/check_invariants.py` | 数值与单位、引用、图表指向、缩写、限定词强度、术语禁用写法的原文—改文守恒机检 |
| `assets/` | 修改记录与术语表模板 |
| `references/` | 修改类型标签体系、中英文语域规则、术语表规范、result.json 规范、异常处置 |
| `examples/` | 最小调用示例（示意输出，非正式案例结果） |

## 依赖

Python 3.8+（仅标准库）；PDF 输入需外部 `pdftotext`（poppler）或 Python 包 `pypdf` 之一，均无则状态记 partial。无网络依赖。

## 使用

1. 将 Skill 目录置于 Agent 的 Skill 扫描路径（Harbor 评测安装于 `/skills/weekly-skill`）。
2. 输入待润色文本与任务说明（Harbor：`/input/task.md` 与 `/input/case.json`，材料按案例提供）。
3. Agent 按 SKILL.md 工作流执行：识别任务 → 提取原文 → 术语表 → 分句编号 → 逐句最小编辑 → 机检守恒 → 回读校验 → 输出。
4. 输出（`/app/output`）：`polished.md`、`changelog.md`、`term_table.md`、`result.json`（含 case_id 与 output_contract 原样回填字段、状态、计数、机检结果、不确定性与需人工确认项）。

调用示例见 `examples/minimal-example.md`。

## 关键方法

- **最小编辑**：只改可给出类型与理由的错误；无硬错误且符合语域的句子记 `no-edit`，禁止整段推倒重写。
- **守恒机检**：脚本对原文与改文做多重集比对（数值/单位、引用标记、图表公式指向、缩写）与限定词分层计数（证实>表明>提示>可能；demonstrate>show>suggest>may），ERROR 必须修复，WARNING 逐条裁定。
- **术语表双通道**：润色时注入上下文约束生成，机检时脚本复核禁用写法残留。
- **无损重组**：分句保留原始尾随空白（trail），改后按原段落结构重组，段落数与顺序不变。
- **诚实性**：不新增材料外事实；未通过机检不得宣称已核对；缺失、冲突、无法判断分别标注。

## 适用范围与限制

- 适用：中英文期刊论文、学位论文、基金申请书、审稿回复、英文摘要的段落至全文润色；中译英后的语言清理。
- 限制：无文本层扫描件需 OCR 配合；LaTeX/公式/代码块跳过不润色；日文等第三语言段落不处理（标注缺口）；整段重写、改变结论强度的需求超出边界（状态 refused 并说明）。
- 脚本已在 Windows + Python 3 环境下完成端到端验证：分句保护（含 CJK/拉丁边界）、守恒机检的正反例均通过。

## 自查方法

```bash
python scripts/split_sentences.py <原文.txt> work/sentences.json     # 检查 count 与抽查切分
python scripts/check_invariants.py work/source.txt work/polished.txt \
    --term-table work/term_table.md --report work/invariants_report.json
# 退出码 0=无 ERROR；1=存在守恒违例；2=输入/环境错误
```

## 维护

版本 v1.0（2026-12-03）。修改类型标签见 `references/edit-types.md`；限定词词表与缩写保护表在脚本顶部常量中，可按学科扩展。脚本以退出码报告结果（0 通过 / 1 校验不通过 / 2 输入或环境错误），可纳入自动回归。
