"""KVI2 W2a: the ONE display term table of the products (config/display_terms.yaml) and the functions that read it.

Before W2a the same engine words were rewritten in three places that did not agree (the report's REPORT_TERMS, the Excel
writer's XL_WORDS / XL_CODES / XL_PHRASES, the banned lists of docs/glossary_ko.md · tests/test_rp1.py · config/rp1.yaml):
the Excel said 「SRP」 where the report said 「규모위험프리미엄」. Now the file config/display_terms.yaml is the machine-read
original and everything reads it through this module:

    terms() · terms_for(scope)   the table rows (use · narrow form · avoid · scope · English pair · meaning · basis)
    rewrite(text, scope)         the rewrite rules of a scope, in order: "excel" (a text cell of the workbook), "report" (a
                                 text of the report draft). Display only: engine texts, snapshots, defined names and code
                                 cells are never rewritten at the source
    pairs("excel") · codes()     the X1 / X2 Excel phrase swaps and code words (a code cell and the formula literal comparing
                                 it change together)
    banned(scope)                compiled banned rules of a scope (tests and the audit scans)
    glossary_md()                the markdown table of docs/glossary_ko.md section 6 (a test checks the document equals it)

The Korean screens read it from W2b; the W1 rows (T1~T14) are rewritten by src/workbench/display.ko (screens, Excel and
report alike) until then - their table rows live here. Rules are idempotent: no new word contains an old one
(tests/test_w2a.py checks it), so a text that passes twice (an Excel label the report copies) reads the same.
"""

from __future__ import annotations

import re
from functools import cache, lru_cache
from pathlib import Path

import yaml

PATH = Path(__file__).resolve().parents[1] / "config" / "display_terms.yaml"
FORMULA_LINE = re.compile(r"[=×÷]")  # decision ④: a line with = · × · ÷ under 70 characters keeps its symbols
# a particle after a new word that ends in a final consonant where the read-out abbreviation did not (SRP는 -> 규모위험프리미엄은)
PARTICLE = {"는": "은", "를": "을", "와": "과", "가": "이"}


@lru_cache(maxsize=1)
def table() -> dict:
    return yaml.safe_load(PATH.read_text(encoding="utf-8"))


def terms() -> list[dict]:
    return list(table()["terms"])


def terms_for(scope: str) -> list[dict]:
    """The rows whose scope has `scope` (화면 · 엑셀 · 보고서): tests/test_w1.py reads the 화면 rows."""
    return [t for t in terms() if scope in t["scope"]]


def _rule(r: dict):
    """(pattern, replacement, symbol): a symbol rule (an abbreviation or code) leaves a formula line alone. A particle
    rule's replacement is a function (group 1 = the word, group 2 = the particle)."""
    rep = (lambda m: m.group(1) + PARTICLE[m.group(2)]) if r.get("particle") else r["to"]
    return re.compile(r["re"]), rep, bool(r.get("sym"))


@cache
def rules(scope: str) -> tuple:
    """The rewrite rules of a scope (excel · report) in order."""
    return tuple(_rule(r) for r in table()["rules"].get(scope) or [])


@lru_cache(maxsize=1)
def frozen_codes() -> frozenset[str]:
    """Code values frozen tests read and formulas compare (a cell whose whole text is one of them is never rewritten)."""
    return frozenset(table().get("frozen_codes") or [])


def rewrite(text, scope: str):
    """`text` with the rules of `scope` applied in order (non-text passes). A symbol rule skips a formula line; a text
    that is a frozen code passes as it is."""
    if not isinstance(text, str) or not text or text.strip() in frozen_codes():
        return text
    rs = rules(scope)
    if not rs:
        return text
    out = []
    for line in text.split("\n"):
        formula = bool(FORMULA_LINE.search(line)) and len(line) < 70
        for rx, rep, sym in rs:
            if sym and formula:
                continue
            line = rx.sub(rep, line)
        out.append(line)
    return "\n".join(out)


def pairs(scope: str) -> list[tuple[str, str]]:
    """Plain (old, new) phrase swaps of a scope (Excel only: the X1 XL_WORDS then the X2 XL_PHRASES, longest first)."""
    return [(a, b) for a, b in table()["phrases"].get(scope) or []]


def codes() -> dict[str, str]:
    """Excel code words no frozen test reads: the code cell and the formula literal comparing it change together."""
    return dict(table()["codes"])


@cache
def banned(scope: str) -> tuple[re.Pattern, ...]:
    return tuple(re.compile(p) for p in table()["banned"].get(scope) or [])


def banned_words(scope: str) -> list[str]:
    return list(table()["banned_words"].get(scope) or [])


def glossary_md() -> str:
    """The table of docs/glossary_ko.md section 6, from the rows (the 쓰지 않는 말 column stays the second, test_w1)."""
    head = "| 쓰는 말 | 쓰지 않는 말 | 좁은 칸 꼴 | 뜻 | 영어(짝) | 근거 | 범위 |\n|---|---|---|---|---|---|---|"
    rows = [
        f"| {t['use']} | {t['avoid_text']} | {t['narrow'] or '—'} | {t['meaning']} | {t['en']} | {t['basis']} | "
        f"{' · '.join(t['scope'])} |"
        for t in terms()
    ]
    return head + "\n" + "\n".join(rows)
