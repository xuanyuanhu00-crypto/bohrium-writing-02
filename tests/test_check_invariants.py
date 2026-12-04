# -*- coding: utf-8 -*-
"""writing-02 润色不变量回归。

验收点（对应任务）：
  * 两句之间交换数字 -> 必须检出（句级多重集比对）；
  * 两句之间交换引用 -> 必须检出；
  * 负号丢失（-1.2 -> 1.2）-> 必须检出；
  * 否定范围变化（未评估 -> 评估了）-> WARNING 提示复核；
  * 限定强度变化（表明 -> 证实）-> WARNING 提示复核；
  * 拆句（一句变两句）-> WARNING 提示核对修改记录；
  * 正常最小编辑正例 -> 0 错误通过。

运行：python -m pytest tests/ -v   （仅依赖标准库）
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.abspath(os.path.join(HERE, "..", "scripts"))

ORIGINAL = (
    "研究甲报道认证效率达到 25.7%[3]，见图 2。\n"
    "研究乙在 85°C 湿热老化 1000 h 后效率保持率为 91.2%[1]，但未评估光照耦合效应。\n"
    "对照实验的效率变化为 -1.2%。\n"
    "结果表明界面钝化可抑制非辐射复合。\n"
)

MINIMAL_EDIT = (
    "研究甲报道其认证效率达 25.7%[3]，见图 2。\n"
    "研究乙在 85°C 湿热老化 1000 h 后的效率保持率为 91.2%[1]，但尚未评估光照耦合效应。\n"
    "对照实验的效率变化为 -1.2%。\n"
    "结果表明界面钝化可抑制非辐射复合。\n"
)

SWAP_NUMBERS = ORIGINAL.replace(
    "研究甲报道认证效率达到 25.7%", "研究甲报道认证效率达到 91.2%").replace(
    "效率保持率为 91.2%", "效率保持率为 25.7%")

SWAP_CITATIONS = ORIGINAL.replace(
    "25.7%[3]", "25.7%[1]").replace("91.2%[1]", "91.2%[3]")

SIGN_LOST = ORIGINAL.replace("-1.2%", "1.2%")

NEGATION_REMOVED = ORIGINAL.replace(
    "但未评估光照耦合效应", "并评估了光照耦合效应")

HEDGE_STRENGTHENED = ORIGINAL.replace("结果表明", "结果证实")

SENTENCE_SPLIT = ORIGINAL.replace(
    "研究甲报道认证效率达到 25.7%[3]，见图 2。",
    "研究甲报道了最新认证结果。其认证效率达到 25.7%[3]，见图 2。")


def run_check(tmp_path, polished, name="polished", original=ORIGINAL):
    orig = tmp_path / "orig.txt"
    pol = tmp_path / ("%s.txt" % name)
    orig.write_text(original, encoding="utf-8")
    pol.write_text(polished, encoding="utf-8")
    report = tmp_path / "report.json"
    proc = subprocess.run(
        [sys.executable, os.path.join(SCRIPTS, "check_invariants.py"),
         str(orig), str(pol), "--report", str(report)],
        capture_output=True, text=True)
    return proc, json.loads(report.read_text(encoding="utf-8"))


def test_citations_and_values_cannot_switch_paragraphs_when_one_sentence_splits(tmp_path):
    original = "Trial A reached 25% [1].\n\nTrial B reached 40% [2].\n"
    revised = "Trial A was evaluated. It reached 40% [2].\n\nTrial B reached 25% [1].\n"
    proc, report = run_check(tmp_path, revised, original=original)
    assert proc.returncode == 1
    assert "paragraph 1: citation moved or changed" in report["errors"]


def test_preserves_interval_pairs_and_flags_respective_values_reordering(tmp_path):
    original = "The windows were 7–28 d and 14–90 d. A and B reached 25% and 40%, respectively."
    revised = "The windows were 7–90 d and 14–28 d. A and B reached 40% and 25%, respectively."
    proc, report = run_check(tmp_path, revised, original=original)
    assert proc.returncode == 1
    assert any("numeric interval" in issue for issue in report["errors"])
    assert any("respective values changed order" in issue for issue in report["warnings"])


def test_respective_values_swap_without_changing_groups_fails(tmp_path):
    original = "The A and B groups reached 25% and 40%, respectively."
    revised = "The A and B groups reached 40% and 25%, respectively."
    proc, report = run_check(tmp_path, revised, original=original)
    assert proc.returncode == 1
    assert any("named groups kept their order" in issue for issue in report["errors"])


def test_minimal_edit_positive_case_passes(tmp_path):
    proc, rep = run_check(tmp_path, MINIMAL_EDIT)
    assert proc.returncode == 0, rep
    assert rep["error_count"] == 0
    assert rep["warning_count"] == 0


def test_numbers_swapped_between_sentences_detected(tmp_path):
    """全文数字多重集不变，仅两句互换：整体检查查不出，句级必须报错。"""
    proc, rep = run_check(tmp_path, SWAP_NUMBERS)
    assert proc.returncode == 1
    assert any("numeric value, sign or unit moved or changed" in e
               for e in rep["errors"]), rep["errors"]


def test_citations_swapped_between_sentences_detected(tmp_path):
    proc, rep = run_check(tmp_path, SWAP_CITATIONS)
    assert proc.returncode == 1
    assert any("citation moved or changed" in e
               for e in rep["errors"]), rep["errors"]


def test_negative_sign_loss_detected(tmp_path):
    proc, rep = run_check(tmp_path, SIGN_LOST)
    assert proc.returncode == 1
    assert any("-1.2" in e for e in rep["errors"]), rep["errors"]


def test_negation_scope_change_warns(tmp_path):
    proc, rep = run_check(tmp_path, NEGATION_REMOVED)
    assert proc.returncode == 0, "否定范围为 WARNING 级，不应阻断"
    assert any("negation" in w for w in rep["warnings"]), rep["warnings"]


def test_hedge_strength_change_warns(tmp_path):
    proc, rep = run_check(tmp_path, HEDGE_STRENGTHENED)
    assert proc.returncode == 0
    assert any("hedge" in w for w in rep["warnings"]), rep["warnings"]


def test_sentence_split_warns_for_changelog_recheck(tmp_path):
    proc, rep = run_check(tmp_path, SENTENCE_SPLIT)
    assert proc.returncode == 0
    assert any("sentence count changed" in w for w in rep["warnings"]), \
        rep["warnings"]


# 限定词删除：仅/分别 等限定条件丢失 -> WARNING 且带句号定位
QUALIFIER_LOST = (
    "研究甲报道认证效率达到 25.7%[3]，见图 2。\n"
    "两个样品分别在 85°C 湿热老化 1000 h 后效率保持率均为 91.2%[1]，但未评估光照耦合效应。\n"
    "对照实验的效率变化为 -1.2%。\n"
    "结果表明界面钝化可抑制非辐射复合。\n"
)
QUALIFIER_LOST_POLISHED = QUALIFIER_LOST.replace(
    "两个样品分别在 85°C 湿热老化 1000 h 后效率保持率均为 91.2%[1]",
    "两个样品在 85°C 湿热老化 1000 h 后效率保持率为 91.2%[1]")


def test_qualifier_loss_warns_with_sentence_location(tmp_path):
    """限定条件（分别/均）被删：WARNING 级，警告必须带句号定位。"""
    orig = tmp_path / "orig.txt"
    pol = tmp_path / "pol.txt"
    orig.write_text(QUALIFIER_LOST, encoding="utf-8")
    pol.write_text(QUALIFIER_LOST_POLISHED, encoding="utf-8")
    report = tmp_path / "report.json"
    proc = subprocess.run(
        [sys.executable, os.path.join(SCRIPTS, "check_invariants.py"),
         str(orig), str(pol), "--report", str(report)],
        capture_output=True, text=True)
    rep = json.loads(report.read_text(encoding="utf-8"))
    assert proc.returncode == 0, "限定条件为 WARNING 级，不应阻断"
    qual = [w for w in rep["warnings"] if "qualifier" in w]
    assert qual, rep["warnings"]
    assert any(w.startswith("s") and ":" in w for w in qual), qual


def test_hedge_warning_carries_sentence_id(tmp_path):
    """hedge 警告必须带句号定位（句数一致时）。"""
    proc, rep = run_check(tmp_path, HEDGE_STRENGTHENED)
    assert proc.returncode == 0
    hedge = [w for w in rep["warnings"] if "hedge" in w]
    assert hedge, rep["warnings"]
    assert any(w.startswith("s") and ":" in w for w in hedge), hedge
