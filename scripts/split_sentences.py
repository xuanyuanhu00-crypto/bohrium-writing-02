#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Split Chinese/English academic text into numbered sentences for sentence-level editing.

Usage:
    python split_sentences.py <input.txt> <output.json>

Output JSON:
    {"source": <path>, "count": N,
     "sentences": [{"id": "s0001", "para": 1, "text": "...", "trail": "..."}]}

Reassembly rule: concatenating (text + trail) over all sentences in order
reproduces the input file byte-for-byte (UTF-8). `trail` is the exact
whitespace that followed the sentence in the source, so polished sentences
can be reassembled without altering paragraph structure.

Protection before splitting: decimals, common English abbreviations
(et al., e.g., i.e., Fig., ...), bracketed numeric citations [12],
figure/table labels, and ellipsis are shielded so their internal periods
do not trigger a split.

Exit codes: 0 success; 2 usage/IO error.
"""
import json
import re
import sys

PH_OPEN = "\x00"
PH_CLOSE = "\x01"

# Patterns whose internal periods must not end a sentence.
# NB: use (?<![A-Za-z0-9]) rather than \b -- under Unicode matching CJK
# characters are word characters, so \b does not fire at a CJK/Latin seam
# (e.g. "据Fig." would otherwise split after "Fig.").
_PROTECT_PATTERNS = [
    r"\d+\.\d+",                                  # decimals 3.14
    r"(?<![A-Za-z0-9])(?:et al|e\.g|i\.e|cf|vs|viz|approx|ca|Dr|Prof|Mr|Ms|St|Jr|Sr|Inc|Ltd|No|nos)\.",
    r"(?<![A-Za-z0-9])(?:Fig|Figs|Eq|Eqs|Sec|Secs|Ch|App|Ref|Refs|Tab|Tabs|Alg|Def|Thm|Lem|Cor|Prop|Ex)\.",
    r"(?<![A-Za-z0-9])[A-Z]\.(?:[A-Z]\.)*",       # initials J. K.
    r"(?<![A-Za-z0-9])(?:U\.S|U\.K|a\.m|p\.m|etc)\.",
    r"\.\.\.|…",                                  # ellipsis
    r"\[[\d\s,\-–]+\]",                           # numeric citations [12], [1-3], [2, 5]
]

_PROTECT_RE = re.compile("|".join("(?:%s)" % p for p in _PROTECT_PATTERNS))

# Sentence-ending punctuation (full- and half-width).
_END_RE = re.compile(r"[。！？!?]|\.(?![0-9])")


def _protect(text):
    """Replace protected spans with placeholders, returning (new_text, spans)."""
    spans = []

    def _sub(m):
        spans.append(m.group(0))
        return "%s%d%s" % (PH_OPEN, len(spans) - 1, PH_CLOSE)

    return _PROTECT_RE.sub(_sub, text), spans


def _restore(text, spans):
    def _sub(m):
        return spans[int(m.group(1))]

    return re.sub(re.escape(PH_OPEN) + r"(\d+)" + re.escape(PH_CLOSE), _sub, text)


def split_sentences(text):
    """Return list of dicts with id/para/text/trail."""
    protected, spans = _protect(text)
    sentences = []
    para = 1
    buf = ""
    i = 0
    n = len(protected)
    while i < n:
        ch = protected[i]
        buf += ch
        m = _END_RE.match(protected, i)
        if m:
            # Absorb closing quotes/brackets immediately after the ender.
            j = i + 1
            while j < n and protected[j] in "”’\"')）】〉》』」]?":
                buf += protected[j]
                j += 1
            # Look ahead: end sentence only if next non-space char can start one.
            k = j
            while k < n and protected[k] in " \t":
                k += 1
            nxt = protected[k] if k < n else ""
            starts_new = (
                k >= n
                or nxt == "\n"
                or nxt == PH_OPEN
                or nxt.isupper()
                or nxt.isdigit()
                or nxt in "【\"'“‘（(#[-*"
                or "一" <= nxt <= "鿿"
            )
            ender_is_zh = buf.rstrip()[-1:] in "。！？"
            if starts_new or ender_is_zh:
                # Capture trailing whitespace (including newlines) as trail.
                t = j
                while t < n and protected[t] in " \t\r\n":
                    t += 1
                trail = protected[j:t]
                para_breaks = trail.count("\n\n") or (1 if trail.endswith("\n") and t < n and protected[t:t+1] == "\n" else 0)
                sentences.append({"text": buf, "trail": trail, "para": para})
                if "\n\n" in trail:
                    para += trail.count("\n\n")
                i = t
                buf = ""
                continue
            i = j
            continue
        if ch == "\n" and i + 1 < n and protected[i + 1] == "\n":
            # Blank line ends a paragraph even without terminal punctuation
            # (headings, display formulas, list items).
            j = i + 1
            while j < n and protected[j] in " \t\r\n":
                j += 1
            trail_start = len(buf) - 1
            sentences.append({"text": buf[:trail_start], "trail": protected[i + 1 - 1:j], "para": para})
            para += 1
            i = j
            buf = ""
            continue
        i += 1
    if buf.strip():
        sentences.append({"text": buf, "trail": "", "para": para})

    out = []
    for idx, s in enumerate(sentences, 1):
        text = _restore(s["text"], spans)
        trail = _restore(s["trail"], spans)
        # Split leading whitespace that belonged to the previous trail back out.
        m = re.match(r"^\s+", text)
        if m and out:
            out[-1]["trail"] += m.group(0)
            text = text[m.end():]
        out.append({"id": "s%04d" % idx, "para": s["para"], "text": text, "trail": trail})
    return out


def main(argv):
    if len(argv) != 3:
        sys.stderr.write("usage: split_sentences.py <input.txt> <output.json>\n")
        return 2
    src, dst = argv[1], argv[2]
    try:
        with open(src, "r", encoding="utf-8-sig") as f:
            text = f.read()
    except UnicodeDecodeError:
        sys.stderr.write("error: input is not valid UTF-8; fix encoding first (see edge-cases)\n")
        return 2
    except OSError as exc:
        sys.stderr.write("error: %s\n" % exc)
        return 2
    sentences = split_sentences(text)
    # Integrity check: text+trail concatenation must reproduce the source.
    rebuilt = "".join(s["text"] + s["trail"] for s in sentences)
    if rebuilt != text:
        sys.stderr.write("warning: lossless reassembly check failed; inspect sentences.json manually\n")
    with open(dst, "w", encoding="utf-8") as f:
        json.dump({"source": src, "count": len(sentences), "sentences": sentences},
                  f, ensure_ascii=False, indent=1)
    sys.stdout.write("split %d sentences -> %s\n" % (len(sentences), dst))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
