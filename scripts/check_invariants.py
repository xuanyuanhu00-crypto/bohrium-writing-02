#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Machine check that polishing preserved semantic invariants.

Usage:
    python check_invariants.py <original.txt> <polished.txt> \
        [--term-table term_table.md] [--report report.json]

Checks (ERROR = must fix, WARNING = agent adjudicates):
  numbers      multiset of numeric tokens (with %, units, ranges, sci-notation)
               must be identical in original and polished.            [ERROR]
  citations    bracketed [12]/[1-3] and author-year markers conserved. [ERROR]
  figrefs      图N/表N/式(N)/Fig. N/Table N/Eq. (N)/Sec. N conserved.  [ERROR]
  abbrevs      Latin abbreviations (ALLCAPS >=2) conserved.            [ERROR]
  hedges       per-tier hedge-strength counts (zh+en); per-sentence
               differences carry the sentence id.                      [WARNING]
  negation     per-sentence negation-cue counts (未/没有/并非/not/no/...
               conserved); changes flag possible negation-scope drift. [WARNING]
  qualifiers   per-sentence condition-qualifier cue counts (仅/只/均/
               分别/同时/独立/only/each/respectively/independently...
               conserved); changes flag possible scope drift of the
               limiting condition.                                     [WARNING]
  term-table   banned variant forms must not appear in polished;
               canonical form must appear at least once if any variant
               appeared in the original.                               [ERROR]

Exit codes: 0 no ERROR; 1 ERROR found; 2 usage/IO error.
"""
import argparse
import json
import re
import sys
from collections import Counter
from itertools import groupby

from split_sentences import split_sentences

_NUM_RE = re.compile(
    r"[+\-−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:\s*[x×]\s*10\^?[-−]?\d+|[eE][+\-−]?\d+)?"
    r"\s*(?:%|％|‰|°C|°F|K|k?Da|[kKMGT]?(?:Hz|Pa|W|V|A|J|g|m|s|L|mol|bar|atm|eV)|"
    r"m[ms23]?|cm[ms23]?|mmol|mol/L|[muµ]M|mM|nM|pM|wt%|at%|vol%|mol%|h|min|s)?"
)
_RANGE_RE = re.compile(r"(?<![\d.])([+\-−]?\d+(?:\.\d+)?)\s*[-–—~～至到]\s*([+\-−]?\d+(?:\.\d+)?)(?![\d.])")
_BOUND_RE = re.compile(r"(?P<op>>=|<=|[≤≥<>]|不超过|不高于|不低于|不少于|至多|至少|超过|高于|低于|大于|小于|"
                       r"\b(?:at least|at most|no more than|no less than|not more than|not less than|greater than|less than)\b)\s*"
                       r"(?P<value>[+\-−]?\d+(?:\.\d+)?(?:\s*[%％])?)", re.I)
_BOUND_ALIASES = {"≥": ">=", "不低于": ">=", "至少": ">=", "at least": ">=",
                  "不少于": ">=", "no less than": ">=", "not less than": ">=",
                  "≤": "<=", "不超过": "<=", "不高于": "<=", "至多": "<=", "at most": "<=",
                  "no more than": "<=", "not more than": "<=",
                  "超过": ">", "高于": ">", "大于": ">", "greater than": ">",
                  "低于": "<", "小于": "<", "less than": "<"}
_CITE_BRACKET_RE = re.compile(r"\[[\d\s,\-–]+\]")
_CITE_AUTHORYEAR_RE = re.compile(
    r"\([A-Z][A-Za-z\-]+(?:\s+et\s+al\.?)?(?:\s+(?:and|&)\s+[A-Z][A-Za-z\-]+)?,?\s+\d{4}[a-z]?\)"
    r"|（[^（）()]{1,20}?[，,]\s*\d{4}[a-z]?）"
)
_FIGREF_RE = re.compile(
    r"(图|表|式|式\(|Fig\.?|Figure|Table|Eq\.?|Equation|Scheme|Section|Sec\.?|Chapter|Appendix|图版)"
    r"\s*\(?\s*([0-9]+(?:\.[0-9]+)?[a-zA-Z]?(?:[-–][0-9]+[a-zA-Z]?)?)"
)
_ABBREV_RE = re.compile(r"\b[A-Z][A-Z0-9\-]*[A-Z0-9]\b")

_HEDGE_TIERS_ZH = [
    ("prove", ["证实", "证明", "确定了", "揭示了"]),
    ("show", ["表明", "显示", "说明"]),
    ("suggest", ["提示", "初步表明", "暗示", "意味着"]),
    ("hedge", ["可能", "有望", "或许", "推测", "估计", "大约", "约", "近"]),
]
_HEDGE_TIERS_EN = [
    ("prove", ["demonstrate", "prove", "establish", "confirm", "determine"]),
    ("show", ["show", "indicate", "reveal", "find", "observe", "report"]),
    ("suggest", ["suggest", "imply", "hint"]),
    ("hedge", ["may", "might", "could", "possibly", "probably", "likely",
               "approximately", "about", "around", "roughly", "potential"]),
]


def _norm_num(tok):
    t = tok.strip().lower().replace(",", "").replace("％", "%").replace(" ", "")
    t = t.replace("×", "x").replace("^", "").replace("−", "-").lstrip("+")
    m = re.match(r"^(\d+(?:\.\d+)?)%$", t)
    if m:  # unify "5%" and "5 %" already handled; keep as-is
        pass
    return t


def extract_numbers(text):
    text = _RANGE_RE.sub(lambda m: f" {m[1]} {m[2]} ", text)
    return Counter(_norm_num(t) for t in _NUM_RE.findall(text) if t.strip())


def extract_bounds(text):
    return Counter(_BOUND_ALIASES.get(m["op"].lower(), m["op"]) + _norm_num(m["value"])
                   for m in _BOUND_RE.finditer(text))


def extract_ranges(text):
    # Citation ranges belong to citation checking, not numerical intervals.
    return Counter(tuple(map(_norm_num, pair))
                   for pair in _RANGE_RE.findall(_CITE_BRACKET_RE.sub("", text)))


def ordered_values(text):
    text = _CITE_BRACKET_RE.sub("", _CITE_AUTHORYEAR_RE.sub("", text))
    text = _RANGE_RE.sub(lambda match: f" {match[1]} {match[2]} ", text)
    return [_norm_num(token) for token in _NUM_RE.findall(text) if token.strip()]


def extract_citations(text):
    items = [re.sub(r"\s+", "", t) for t in _CITE_BRACKET_RE.findall(text)]
    items += [re.sub(r"\s+", "", t) for t in _CITE_AUTHORYEAR_RE.findall(text)]
    return Counter(items)


def extract_figrefs(text):
    label_map = {"figure": "fig", "fig.": "fig", "figures": "fig",
                 "equation": "eq", "eq.": "eq", "sec.": "sec", "chapter": "ch"}
    out = []
    for kind, num in _FIGREF_RE.findall(text):
        k = label_map.get(kind.lower().rstrip("."), kind.lower().rstrip("."))
        out.append("%s%s" % (k, num.replace("–", "-")))
    return Counter(out)


def extract_abbrevs(text):
    stop = {"A", "I"}
    return Counter(t for t in _ABBREV_RE.findall(text) if t not in stop)


# 否定线索：中文按长词优先消隐计数，避免“尚未”被“未”重复计数；
# 英文用词边界。刻意保持少量高频线索，误报由 WARNING 级人工裁决吸收。
_NEG_CUES_ZH = ["尚未", "并未", "并无", "并非", "没有", "不再", "不能",
                "无法", "难以", "未"]
_NEG_CUES_EN = ["not", "no", "never", "without", "neither", "nor"]


def negation_cue_count(text):
    n, tmp = 0, text
    for cue in _NEG_CUES_ZH:
        c = tmp.count(cue)
        n += c
        tmp = tmp.replace(cue, "\x00" * len(cue))
    low = text.lower()
    for cue in _NEG_CUES_EN:
        n += len(re.findall(r"\b%s\b" % cue, low))
    return n


def hedge_counts(text):
    counts = {}
    for tier, words in _HEDGE_TIERS_ZH:
        counts["zh:" + tier] = sum(text.count(w) for w in words)
    low = text.lower()
    for tier, words in _HEDGE_TIERS_EN:
        counts["en:" + tier] = sum(len(re.findall(r"\b%s(?:s|ed|ing)?\b" % re.escape(w), low))
                                   for w in words)
    return counts


# 限定条件线索：范围/分配/方式限定词。与否定线索同法：中文按长词优先消隐，
# 英文用词边界；计数变化仅提示复核限定范围，由 WARNING 级人工裁决。
_QUAL_CUES_ZH = ["仅", "只", "均", "分别", "各自", "同时", "独立", "共同",
                 "逐一", "任意", "所有", "全部"]
_QUAL_CUES_EN = ["only", "each", "respectively", "independently",
                 "simultaneously", "jointly", "all", "any"]


def qualifier_cue_count(text):
    n, tmp = 0, text
    for cue in sorted(_QUAL_CUES_ZH, key=len, reverse=True):
        c = tmp.count(cue)
        n += c
        tmp = tmp.replace(cue, "\x00" * len(cue))
    low = text.lower()
    for cue in _QUAL_CUES_EN:
        n += len(re.findall(r"\b%s\b" % cue, low))
    return n


def parse_term_table(path):
    """Parse markdown term table: | 概念 | 规范写法 | 其他写法(禁用) | 英文 | 缩写 | ... |"""
    rows = []
    try:
        with open(path, "r", encoding="utf-8") as f:
            lines = f.readlines()
    except OSError as exc:
        sys.stderr.write("error: cannot read term table: %s\n" % exc)
        sys.exit(2)
    for ln in lines:
        ln = ln.strip()
        if not ln.startswith("|") or set(ln) <= set("|-: "):
            continue
        cells = [c.strip() for c in ln.strip("|").split("|")]
        if len(cells) < 3 or cells[0] in ("概念", "concept", "---"):
            continue
        canonical = cells[1]
        variants = [v.strip() for v in re.split(r"[、/,;；]", cells[2]) if v.strip()]
        extra = [c for c in cells[3:5] if c and c not in ("—", "-", "无")]
        rows.append({"concept": cells[0], "canonical": canonical,
                     "variants": variants, "extra": extra})
    return rows


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("original")
    ap.add_argument("polished")
    ap.add_argument("--term-table", default=None)
    ap.add_argument("--report", default=None)
    args = ap.parse_args(argv[1:])

    try:
        orig = open(args.original, encoding="utf-8").read()
        pol = open(args.polished, encoding="utf-8").read()
    except (OSError, UnicodeDecodeError) as exc:
        sys.stderr.write("error: %s\n" % exc)
        return 2

    errors, warnings = [], []

    def diff_counter(name, a, b, level="ERROR"):
        for tok in sorted(set(a) | set(b)):
            if a.get(tok, 0) != b.get(tok, 0):
                msg = "%s: %r original=%d polished=%d" % (name, tok, a.get(tok, 0), b.get(tok, 0))
                (errors if level == "ERROR" else warnings).append(msg)

    diff_counter("number", extract_numbers(orig), extract_numbers(pol))
    diff_counter("numeric bound", extract_bounds(orig), extract_bounds(pol))
    diff_counter("numeric interval", extract_ranges(orig), extract_ranges(pol))
    diff_counter("citation", extract_citations(orig), extract_citations(pol))
    diff_counter("figref", extract_figrefs(orig), extract_figrefs(pol))
    diff_counter("abbrev", extract_abbrevs(orig), extract_abbrevs(pol))

    original_sentences, polished_sentences = split_sentences(orig), split_sentences(pol)
    original_paragraphs = [list(group) for _, group in groupby(original_sentences, key=lambda s: s["para"])]
    polished_paragraphs = [list(group) for _, group in groupby(polished_sentences, key=lambda s: s["para"])]
    if len(original_sentences) != len(polished_sentences):
        warnings.append("sentence count changed; recheck the edit log before claiming sentence-level preservation")
    if len(original_paragraphs) != len(polished_paragraphs):
        warnings.append("paragraph count changed; verify the source-to-revision paragraph mapping")

    aligned_sentences = 0
    for index, (before, after) in enumerate(zip(original_paragraphs, polished_paragraphs), 1):
        if len(original_paragraphs) != len(polished_paragraphs):
            break
        source, revised = (" ".join(s["text"] for s in group) for group in (before, after))
        if extract_numbers(source) != extract_numbers(revised):
            errors.append(f"paragraph {index}: numeric value, sign or unit moved or changed")
        if extract_citations(source) != extract_citations(revised):
            errors.append(f"paragraph {index}: citation moved or changed")
        if len(before) != len(after):
            warnings.append(f"paragraph {index}: sentence boundaries changed; check claim-to-citation and value pairing")
            continue
        for left, right in zip(before, after):
            aligned_sentences += 1
            if extract_numbers(left["text"]) != extract_numbers(right["text"]):
                errors.append(f"{left['id']}: numeric value, sign or unit moved or changed")
            if extract_bounds(left["text"]) != extract_bounds(right["text"]):
                errors.append(f"{left['id']}: numeric bound moved or changed")
            if extract_citations(left["text"]) != extract_citations(right["text"]):
                errors.append(f"{left['id']}: citation moved or changed")
            if (re.search(r"分别|各自|\brespectively\b", left["text"], re.I)
                    and ordered_values(left["text"]) != ordered_values(right["text"])):
                issue = f"{left['id']}: respective values changed order; recheck each group/value pair"
                warnings.append(issue)
                start_before = re.split(r"[+−-]?\d", left["text"], maxsplit=1)[0]
                start_after = re.split(r"[+−-]?\d", right["text"], maxsplit=1)[0]
                if " ".join(start_before.split()).casefold() == " ".join(start_after.split()).casefold():
                    errors.append(issue + " while the named groups kept their order")
            if negation_cue_count(left["text"]) != negation_cue_count(right["text"]):
                warnings.append(f"{left['id']}: negation cue count changed; recheck negation scope")
            if qualifier_cue_count(left["text"]) != qualifier_cue_count(right["text"]):
                warnings.append(f"{left['id']}: qualifier cue count changed; "
                                "recheck the scope of the limiting condition "
                                "(仅/只/均/分别/only/each/respectively...)")
            lho, lhp = hedge_counts(left["text"]), hedge_counts(right["text"])
            for tier in sorted(lho):
                if lho[tier] != lhp[tier]:
                    warnings.append(f"{left['id']}: hedge {tier}: original={lho[tier]} "
                                    f"polished={lhp[tier]} (adjudicate semantic drift)")

    # 全文 hedge 总计检查仅在句数不一致（无法句级定位）时运行；
    # 句数一致时由句级检查给出带句号的警告。
    if aligned_sentences < len(original_sentences):
        ho, hp = hedge_counts(orig), hedge_counts(pol)
        for tier in sorted(ho):
            if ho[tier] != hp[tier]:
                warnings.append("hedge %s: original=%d polished=%d (adjudicate semantic drift)"
                                % (tier, ho[tier], hp[tier]))

    if args.term_table:
        for row in parse_term_table(args.term_table):
            canon, variants = row["canonical"], row["variants"]
            if not canon:
                continue
            for v in variants:
                if v and v != canon and v in pol:
                    errors.append("term-table: banned variant %r of %r appears in polished (%d times)"
                                  % (v, canon, pol.count(v)))
            forms = [canon] + variants + row["extra"]
            if any(f and f in orig for f in forms) and canon not in pol:
                errors.append("term-table: canonical form %r of %r absent from polished"
                              % (canon, row["concept"]))

    report = {
        "original": args.original,
        "polished": args.polished,
        "term_table": args.term_table,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "errors": errors,
        "warnings": warnings,
    }
    out = json.dumps(report, ensure_ascii=False, indent=1)
    if args.report:
        with open(args.report, "w", encoding="utf-8") as f:
            f.write(out + "\n")
    sys.stdout.write(out + "\n")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
