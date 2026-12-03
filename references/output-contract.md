# result.json 规范

每个案例在输出目录（Harbor：`/app/output`）写一份 `result.json`。顶层字段如下；若 `/input/case.json` 声明了 `output_contract`，其全部字段**原样回填**，与下表字段并列，不得改名或省略。

```json
{
  "case_id": "<来自 case.json，原样回填>",
  "skill": "academic-polish",
  "skill_version": "1.0",
  "status": "success | partial | cannot_judge | refused",
  "status_reason": "<status 非 success 时必填：缺失什么、为何无法判断或拒绝>",
  "task": {
    "genre": "journal-article | thesis | grant-proposal | review-response | abstract | other",
    "language_direction": "zh | en | zh2en",
    "scope": "<处理的章节范围，如 摘要+引言 / 全文>"
  },
  "inputs": {
    "source_files": ["<实际读入的文件路径>"],
    "term_table_provided": true
  },
  "outputs": {
    "polished": "polished.md",
    "changelog": "changelog.md",
    "term_table": "term_table.md"
  },
  "counts": {
    "sentences_total": 0,
    "sentences_changed": 0,
    "edits_by_type": {"grammar": 0, "punctuation": 0, "collocation": 0,
                       "terminology": 0, "tone-register": 0, "concision": 0,
                       "chinglish": 0, "sentence-structure": 0, "translation": 0},
    "term_table_rows": 0
  },
  "verification": {
    "invariants_script": "scripts/check_invariants.py",
    "invariants_exit_code": 0,
    "errors_remaining": 0,
    "warnings_adjudicated": ["<每条 WARNING 的裁定结论：确认无漂移/已退回修复>"],
    "readback_done": true,
    "readback_issues_found": 0
  },
  "sources": ["<事实与依据的来源定位：源文件+段落，或 术语表行号>"],
  "uncertainty": ["<保留原文措辞的不确定表述及原因>"],
  "human_confirm": ["<术语裁决、材料冲突、目标文体存疑等需人工确认项>"],
  "material_gaps": ["<材料缺失项：未提供的章节、无法提取的页面等>"],
  "change_summary": "<一段中文概述本次润色的主要修改类别与数量>"
}
```

## 状态判定

- `success`：指定范围全部处理，机检 ERROR 为 0，WARNING 全部裁定，回读完成；
- `partial`：部分章节/部分情形未处理（超长截断、扫描页、缺术语表），`material_gaps` 列明缺口，已处理部分可用；
- `cannot_judge`：无法判断如何正确处理（目标文体不明且无法推断、术语表内部冲突未裁决），正文保持原样交付并说明；
- `refused`：任务超出润色边界（要求整段重写、要求改变结论强度、要求编造数据），说明理由。

## 一致性要求

- `counts` 必须与 changelog.md 实际条目一致；
- `verification.invariants_exit_code` 必须是脚本真实退出码；未运行不得填 0；
- `uncertainty`、`human_confirm`、`material_gaps` 无内容时给空数组，不得省略字段。
