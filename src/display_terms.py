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
# KVI2 W2b item 3: + 「로 -> 으로」 (규칙 Kd로 -> 규칙 타인자본비용으로; a word ending in ㄹ keeps 「로」, see agree())
PARTICLE = {"는": "은", "를": "을", "와": "과", "가": "이", "로": "으로"}
# KVI2 W2b item 3: the particle right after a word a rule wrote follows that word - (consonant form, vowel form); the
# particle must be followed by a non-Hangul character (or 서 · 써 for 「으로서 · 으로써」) so a word that merely starts with
# the same syllable (「이익」, 「가치」, 「로그」) is never read as a particle
PAIRS = (("은", "는"), ("을", "를"), ("과", "와"), ("이", "가"), ("으로", "로"))
_NEXT_PARTICLE = re.compile(r"(으로|로)(?=[서써]|[^가-힣]|$)|(은|는|을|를|과|와|이|가)(?=[^가-힣]|$)")


@lru_cache(maxsize=1)
def table() -> dict:
    return yaml.safe_load(PATH.read_text(encoding="utf-8"))


def terms() -> list[dict]:
    return list(table()["terms"])


def terms_for(scope: str) -> list[dict]:
    """The rows whose scope has `scope` (화면 · 엑셀 · 보고서): tests/test_w1.py reads the 화면 rows."""
    return [t for t in terms() if scope in t["scope"]]


def _final(ch: str) -> int:
    """The final-consonant index of a Hangul syllable (0 = none, 8 = ㄹ); -1 for any other character."""
    o = ord(ch) - 0xAC00
    return o % 28 if 0 <= o < 11172 else -1


def agree(word: str, rest: str) -> str:
    """`rest` (the text right after `word`) with its leading particle made to agree with the last syllable of `word`
    (KVI2 W2b item 3): 「타인자본비용」 + 「로 씁니다」 -> 「으로 씁니다」, 「이자부부채」 + 「은」 -> 「는」. A word that does not end
    in Hangul, or a `rest` without a leading particle, is returned unchanged."""
    if not word or not rest:
        return rest
    f = _final(word[-1])
    if f < 0:
        return rest
    m = _NEXT_PARTICLE.match(rest)
    if not m:
        return rest
    p = m.group(1) or m.group(2)
    for cons, vow in PAIRS:
        if p in (cons, vow):
            want = vow if f == 0 or (cons == "으로" and f == 8) else cons
            return want + rest[len(p):]
    return rest


def _sub(rx: re.Pattern, rep, line: str) -> str:
    """rx.sub(rep, line) with the particle after each replacement made to agree with the new word (agree). The fixes are
    made right to left on the result, so a longer particle (으로) never moves an earlier position."""
    out, ends, pos, n = [], [], 0, 0
    for m in rx.finditer(line):
        new = rep(m) if callable(rep) else m.expand(rep)
        out.append(line[pos : m.start()])
        n += m.start() - pos
        out.append(new)
        n += len(new)
        if new and new != m.group(0):
            ends.append((n, new))
        pos = m.end()
    if not out:
        return line
    out.append(line[pos:])
    res = "".join(out)
    for end, new in reversed(ends):
        j = end
        if res[end:end + 1] == "(":  # 「타인자본비용(하한 무위험수익률 전)로」: the particle after a bracket follows the word
            k = res.find(")", end)
            if k > 0 and "(" not in res[end + 1 : k]:
                j = k + 1
        rest = agree(new, res[j:])
        if rest != res[j:]:
            res = res[:j] + rest
    return res


def _rule(r: dict):
    """(pattern, replacement, symbol): a symbol rule (an abbreviation or code) leaves a formula line alone. A particle
    rule's replacement is a function (group 1 = the word, group 2 = the particle)."""
    rep = (lambda m: m.group(1) + PARTICLE[m.group(2)]) if r.get("particle") else r["to"]
    return re.compile(r["re"]), rep, bool(r.get("sym"))


@cache
def rules(scope: str) -> tuple:
    """The rewrite rules of a scope in order: "excel" · "report" as written; "screen" (KVI2 W2b) = the screen rules, then
    the Excel rules that are not marked `only: excel` (paths, config, app values, sheet sentence style)."""
    t = table()["rules"]
    if scope == "screen":
        rows = list(t.get("screen") or []) + [r for r in t.get("excel") or [] if r.get("only") != "excel"]
        return tuple(_rule(r) for r in rows)
    return tuple(_rule(r) for r in t.get(scope) or [])


@lru_cache(maxsize=1)
def frozen_codes() -> frozenset[str]:
    """Code values frozen tests read and formulas compare (a cell whose whole text is one of them is never rewritten)."""
    return frozenset(table().get("frozen_codes") or [])


@lru_cache(maxsize=65536)
def _rewrite_cached(text: str, scope: str) -> str:
    return _rewrite(text, scope)


def rewrite(text, scope: str):
    """`text` with the rules of `scope` applied in order (non-text passes). A symbol rule skips a formula line; a text
    that is a frozen code passes as it is; the particle after a rewritten word follows it (agree). Results are cached
    (KVI2 W2b: the screens draw the same texts many times)."""
    if not isinstance(text, str) or not text:
        return text
    return _rewrite_cached(text, scope)


def _rewrite(text, scope: str):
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
            line = _sub(rx, rep, line)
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
