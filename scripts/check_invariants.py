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
  hedges       per-tier hedge-strength counts (zh+en).                 [WARNING]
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

_NUM_RE = re.compile(
    r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:\s*[x×]\s*10\^?-?\d+|[eE][-+]?\d+)?"
    r"\s*(?:%|％|‰|°C|°F|K|k?Da|[kKMGT]?(?:Hz|Pa|W|V|A|J|g|m|s|L|mol|bar|atm|eV)|"
    r"m[ms23]?|cm[ms23]?|mmol|mol/L|[muµ]M|mM|nM|pM|wt%|at%|vol%|mol%|h|min|s)?"
)
_RANGE_RE = re.compile(r"\d+(?:\.\d+)?\s*[-–—~～至到]\s*\d+(?:\.\d+)?")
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
    t = t.replace("×", "x").replace("^", "")
    m = re.match(r"^(\d+(?:\.\d+)?)%$", t)
    if m:  # unify "5%" and "5 %" already handled; keep as-is
        pass
    return t


def extract_numbers(text):
    text = re.sub(_RANGE_RE, lambda m: " %s %s " % (
        m.group(0).split(re.findall(r"[-–—~～至到]", m.group(0))[0])[0].strip(),
        m.group(0).split(re.findall(r"[-–—~～至到]", m.group(0))[0])[-1].strip()), text)
    return Counter(_norm_num(t) for t in _NUM_RE.findall(text) if t.strip())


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


def hedge_counts(text):
    counts = {}
    for tier, words in _HEDGE_TIERS_ZH:
        counts["zh:" + tier] = sum(text.count(w) for w in words)
    low = text.lower()
    for tier, words in _HEDGE_TIERS_EN:
        counts["en:" + tier] = sum(len(re.findall(r"\b%s(?:s|ed|ing)?\b" % re.escape(w), low))
                                   for w in words)
    return counts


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
    diff_counter("citation", extract_citations(orig), extract_citations(pol))
    diff_counter("figref", extract_figrefs(orig), extract_figrefs(pol))
    diff_counter("abbrev", extract_abbrevs(orig), extract_abbrevs(pol))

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
