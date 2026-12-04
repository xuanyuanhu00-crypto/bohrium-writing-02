---
name: academic-polish
description: 对中英文科研文本做语义保持的最小编辑润色：修正语法、搭配、标点硬错误，术语表驱动全篇统一，限定词强度、数据、单位、引用编号守恒，并交付逐句修改记录与机检报告。当用户要求润色论文、摘要、基金申请书、审稿回复、学位论文段落，或要求中英文学术语言修改、术语统一、Chinglish 清理、原文—改文对照清单时使用。不适用于：整段重写或创作新内容、文献阅读笔记与总结、脱离原文的纯翻译、非学术文本的通用写作。
---

# academic-polish：语义保持的学术语言润色

对给定学术文本执行**最小编辑**润色，交付四件产物：**润色后全文**（可直接使用）、**逐句修改记录**（原文—改文—类型—理由）、**术语表**（全篇统一的依据）、**机检与状态报告**（result.json）。设计目标对应四个问题：改得对（硬错误真正消除）、说得像（符合目标文体与语域）、没改坏（限定词强度、数据、单位、引用编号、图表指向原样保留）、讲得清（每处修改可复核、可回溯）。

## 最小编辑原则与守恒清单

只改必须改的，且每处修改能给出类型与理由。以下内容**禁止变动**，改后由脚本机检：

1. 数值、单位、百分比、区间、样本量、实验条件参数；
2. 引用编号 `[12]`、作者—年份引用 `(Author, 2020)`、图表公式指向（图 3、Table 2、Eq. (4)、式（5)）；
3. 限定词强度层级（证实/证明 > 表明/显示 > 提示/初步表明 > 可能/有望；demonstrate > show > suggest > may/might）；
4. 否定范围、条件句、量词（所有/部分/大多数；all/no/most）；
5. 作者的主张归属与论证顺序；不得新增原材料之外的事实、数据或引用。

语法、搭配、标点、术语统一、语气语域、冗余清理允许修改，标签体系见 `references/edit-types.md`；语气语域规则见 `references/style-guide-zh.md`（中文）与 `references/style-guide-en.md`（英文）。

## 工作流程（必须按序执行）

### 0. 识别任务与边界
- 读取任务说明：Harbor 运行时为 `/input/task.md` 与 `/input/case.json`；交互使用时为用户给出的文本与要求。
- 确认：原文路径或文本、**目标文体**（期刊论文/学位论文/基金申请书/审稿回复/英文摘要）、语言方向（中文润色/英文润色/中译英后润色）、指定章节范围、是否附术语表、output_contract 字段。**不凭文件名或领域标签假设内容**，以实际读入的文本为准。
- 若 case.json 含 output_contract，其字段必须原样出现在最终 `result.json` 中；case_id 必须回填。

### 1. 提取原文
- 纯文本/Markdown/LaTeX 片段：直接读入，存 `/app/work/source.txt`（交互使用：用户指定工作目录）。
- PDF：用 pdftotext（-layout）提取，缺失时回退 pypdf；疑似扫描件（低文本页占比 > 1/3）转 OCR 或将状态记 `partial` 并说明（见 `references/edge-cases.md`）。
- 编码混乱、公式与引用混杂、中英日混排等情形的处置见 `references/edge-cases.md`；所有情形先抢救可润色部分，不可处理部分明确标注，不得编造。

### 2. 建立术语表
- 合并任务方提供的术语表；扫描原文，抽取领域术语、缩写、同一概念的多种写法，按 `assets/term-table.template.md` 建档为 `work/term_table.md`（格式规范见 `references/term-table-format.md`）。
- 同一概念出现两种及以上写法且任务方未指定规范写法时，以**首次出现且信息最完整**的写法为默认规范，并将该冲突列入 result.json 的 `human_confirm`。
- 术语表内部冲突（两行规范写法互相矛盾）不得自行裁决，标注后按原文现状保留。

### 3. 分句编号
运行 `scripts/split_sentences.py work/source.txt work/sentences.json`，将原文切分为带编号、带段落位置、带原始尾随空白（`trail`，用于无损重组）的句子序列。脚本已保护小数点、常见英文缩写、`[12]` 引用与图表标号；切分结果抽查 3–5 句确认无误切，发现误切时手工修正 sentences.json 并在修改记录中注明。

### 4. 逐句最小编辑
- 优先生成任务要求的可编辑成稿。按语法与歧义、术语与体例、行文衔接的顺序处理已确认的问题。每段完成后保存改文和对应修改记录，对数据、限定词和引用做同段对照。
- 逐句对照 `references/edit-types.md` 的标签体系决定改与不改；**无硬错误且符合语域的句子保持原样**（`no-edit`），不为制造修改量而改写。
- 每处修改记录：句 ID、位置、原文、改文、修改类型（可多个）、理由。理由必须指出原文的具体问题与依据（规则、术语表、文体惯例），不接受"更通顺""更学术"一类空话。
- 改写后的句子用 `trail` 字段按原段落结构无损重组为 `work/polished.txt`；段落数与段落顺序不得改变。
- 中译英场景：先做语义对齐翻译，再走本流程；翻译引入的改动按 `translation` 类型单独标注（见 `references/edit-types.md`）。

### 5. 机检守恒
运行 `scripts/check_invariants.py work/source.txt work/polished.txt --term-table work/term_table.md --report work/invariants_report.json`。
保留同序句子的数值、符号、单位和引文。机检会检查句间错配；拆句或并句时，按修改清单逐条回查原句与对应的全部改句。
- 检查项：数值与单位多重集守恒（全文级 + 逐句级，句间对调数字可检出）、引用标记守恒（同上逐句级）、图表公式指向守恒、缩写守恒、限定词强度分层计数（句数一致时逐句给出带句号的定位）、限定条件线索逐句计数（仅/只/均/分别/同时/独立/only/each/respectively 等范围与分配限定词丢失或新增时警示限定范围漂移）、否定线索逐句计数（否定范围漂移警示）、术语表禁用写法残留。
- 出现 ERROR 必须逐条修复后重跑，直至通过；WARNING（限定词计数、否定线索计数、句数变化等启发式项）须由 Agent 逐条裁定：确认语义未漂移的在 result.json 说明，确认漂移的退回修复。拆句或并句导致句数变化时，修改记录必须能解释每一处拆分。

### 6. 回读校验

按段回看实际改稿。拆句或并句时，逐条核对该段的数值、引文和主张对应关系，并在修改记录指出原句和新句。`check_invariants.py` 会在段落边界一致时继续检查跨段数值与引文迁移，按端点对核对区间；遇到「分别 / respectively」数值换序时，按样品、条件、量值依次回查，判定是否真的换了对应对象。
对每条有修改的句子，脱离修改过程重新对照原文与改文，专查脚本覆盖不到的项：否定范围、条件句逻辑、量词、主张归属、术语专业含义偏移。发现漂移即退回第 4 步修复。双语任务对关键论断句（含数值或因果断言）做回译抽查。

### 7. 输出与状态
写入输出目录（Harbor：`/app/output`；交互使用：用户指定目录）：

| 文件 | 内容 |
|---|---|
| `polished.md` | 润色后完整文本，可继续编辑 |
| `changelog.md` | 逐句修改记录（模板 `assets/changelog.template.md`），含修改统计 |
| `term_table.md` | 本次使用的术语表全表 |
| `result.json` | 规范见 `references/output-contract.md`：case_id、output_contract 字段原样回填、status、计数、机检结果、不确定性、需人工确认项 |

状态取值 `success / partial / cannot_judge / refused`，部分完成也必须产出可用部分并标明覆盖范围与缺口。

## 诚实性硬规则
1. 不新增材料外事实、数据、引用；不确定的表述保留原文措辞并在 `uncertainty` 中说明。
2. 限定词强度只能保持或经任务方明示后调整；机检未通过的守恒项不得宣称"已核对"。
3. 材料缺失、冲突、无法判断分别写明原因，三者不得写成已完成。
4. 修改记录必须与实际改动一致：记录了的必须改了，改了的必须记录了。

## 异常处理速查
超长输入分批、编码混乱、公式/引用/代码混杂、中英日混排、LaTeX 片段保护、术语表内部冲突、目标文体不明、扫描件：见 `references/edge-cases.md`。

## 资源清单
- `scripts/split_sentences.py`：中英文分句编号（保护小数、缩写、引用标号），输出可无损重组的 sentences.json。
- `scripts/check_invariants.py`：数值/单位、引用、图表指向、缩写、限定词强度（句级定位）、限定条件线索（仅/只/均/分别/only/each/respectively 等）、否定线索、术语禁用写法的原文—改文守恒机检（含逐句级对调检测）。
- `assets/changelog.template.md`、`assets/term-table.template.md`：修改记录与术语表模板。
- `references/edit-types.md`：修改类型标签体系与理由写作规范。
- `references/style-guide-zh.md`、`references/style-guide-en.md`：中英文语气语域与高频错误规则。
- `references/term-table-format.md`：术语表格式、首次出现与冲突处理规范。
- `references/output-contract.md`：result.json 规范。
- `references/edge-cases.md`：异常与边缘情况处置。
- `examples/minimal-example.md`：最小调用示例（示意输出，非正式案例结果）。
