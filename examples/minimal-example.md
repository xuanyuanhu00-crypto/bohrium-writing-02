# 最小调用示例（示意输出，非正式案例结果）

> 本示例仅用于说明接口与完整使用流程，输入为虚构片段，输出为**示例**，不冒充正式案例结果。

## 输入

`/input/task.md`（节选）：

```
任务：对以下稿件的摘要进行英文润色，目标文体为期刊论文摘要，保持全部数据、引用与限定词强度不变。
输出：润色后全文、逐句修改记录、术语表、result.json。
```

`/input/case.json`（节选）：

```json
{
  "case_id": "demo-000",
  "materials": {"manuscript": "materials/abstract.txt"},
  "output_contract": {"polished_text": "string", "changelog": "array", "status": "string"}
}
```

`materials/abstract.txt`（虚构示意输入）：

```
With the development of lithium ion batteries, the Li-ion battery anode materials has attracted more and more attention. In this work, a Zn-I2 battery was assembled and it shows a high capacity of 182 mAh g-1 at 0.5 A g-1 [12]. The results shows that the shuttle effect was suppressed, which suggest that the interlayer design is effective. As we all know, this is very important for practical applications.
```

## 调用流程

1. `python scripts/split_sentences.py work/source.txt work/sentences.json` → 5 句；
2. 建术语表（lithium-ion battery / LIB；zinc–iodine battery / Zn–I2）；
3. 逐句最小编辑并记录；重组为 work/polished.txt；
4. `python scripts/check_invariants.py work/source.txt work/polished.txt --term-table work/term_table.md` → 退出码 0；
5. 回读 4 条修改句，确认限定词强度与数据未漂移；
6. 写出 `/app/output/{polished.md, changelog.md, term_table.md, result.json}`。

## 示意输出（示例）

`polished.md`：

```
Lithium-ion battery (LIB) anode materials have attracted increasing attention. In this work, a zinc–iodine (Zn–I2) battery was assembled and delivered a capacity of 182 mAh g-1 at 0.5 A g-1 [12]. The results show that the shuttle effect was suppressed, suggesting that the interlayer design is effective. This suppression is relevant to practical applications.
```

`changelog.md`（节选）：

| 句ID | 位置 | 原文 | 改文 | 修改类型 | 理由 |
|---|---|---|---|---|---|
| s0001 | ¶1 | With the development of lithium ion batteries, the Li-ion battery anode materials has attracted more and more attention. | Lithium-ion battery (LIB) anode materials have attracted increasing attention. | chinglish; grammar; terminology | "With the development of" 为中式开头且主语冗余；"materials has" 主谓不一致；"Li-ion/lithium ion" 写法按术语表统一并补首次出现缩写 |
| s0002 | ¶1 | ...it shows a high capacity of 182 mAh g-1 at 0.5 A g-1 [12]. | ...delivered a capacity of 182 mAh g-1 at 0.5 A g-1 [12]. | tone-register; grammar | 完成实验用过去时；"high" 为空泛评价，容量数值本身已含信息；数值、单位与引用 [12] 原样保留 |
| s0003 | ¶1 | The results shows ... which suggest that ... | The results show ... suggesting that ... | grammar | 主谓一致两处；限定词 suggest 强度保持，未升级为 demonstrate |
| s0004 | ¶1 | As we all know, this is very important for practical applications. | This suppression is relevant to practical applications. | tone-register | 删除无据套话 "As we all know" 与空泛评价 "very important"；指代 "this" 明确为 "this suppression" |

`result.json`（节选）：

```json
{
  "case_id": "demo-000",
  "skill": "academic-polish",
  "skill_version": "1.0",
  "status": "success",
  "task": {"genre": "abstract", "language_direction": "en", "scope": "摘要"},
  "outputs": {"polished": "polished.md", "changelog": "changelog.md", "term_table": "term_table.md"},
  "counts": {"sentences_total": 5, "sentences_changed": 4,
             "edits_by_type": {"grammar": 4, "terminology": 2, "chinglish": 1, "tone-register": 3},
             "term_table_rows": 2},
  "verification": {"invariants_script": "scripts/check_invariants.py", "invariants_exit_code": 0,
                   "errors_remaining": 0, "warnings_adjudicated": [], "readback_done": true,
                   "readback_issues_found": 0},
  "sources": ["materials/abstract.txt ¶1", "term_table.md 第1-2行"],
  "uncertainty": [],
  "human_confirm": [],
  "material_gaps": [],
  "polished_text": "<同 polished.md 全文>",
  "changelog": ["<同 changelog.md 表格条目的结构化数组>"],
  "change_summary": "共 5 句，修改 4 句：语法 4 处、术语统一 2 处、中式英语 1 处、语气 3 处；数值 182 mAh g-1、0.5 A g-1 与引用 [12] 原样保留；suggest 限定强度未变。"
}
```
