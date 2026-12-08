"""Workbook helpers for the Excel model: one place for colours, number formats, named ranges and the cell registry.

Colour rules (FAST / ICAEW Financial Modelling Code style)
    input        blue font on light yellow fill       - the only cells a user should type into
    formula      black font                           - calculation on the same sheet
    link         green font                           - formula that reads another sheet (directly or via a name)
    engine value grey font on grey fill               - numbers copied from the app's calculation (not formulas),
                                                         used only in clearly labelled comparison tables
The registry (Book.reg) records every input, KRX single value, engine-value range and structural constant so the
tests can check styles, the KRX rule and the "no hard-coded numbers in calculation sheets" rule.

KVI2 X1 (config/x1.yaml): one finishing pass (Book.finish, run by Book.close) gives every sheet the same look without
moving a cell - link colours decided after every name exists, header / total / result rows, light row lines, a 「전체
점검」 cell and a 「목차」 link in row 1, frozen panes, print settings, footer, zoom 85 and A1 selected. Number formats stay
in NUM (brackets for negatives, 「–」 for a zero amount). Excel words pass xl_text (no emoji, no internal words) and a
text over 60 characters is shortened in its cell, the full text going to Guide 「시트별 설명」.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime

import xlsxwriter
from xlsxwriter.utility import xl_col_to_name, xl_rowcol_to_cell

from src import display_terms  # KVI2 W2a: the ONE display term table (config/display_terms.yaml)
from src.report.wording import (  # KVI2 R3-10: visitor words in every text cell (no internal codes)
    plain,
    plain_formula,
    price_mask,
)
from src.workbench.display import ko, pair_first  # KVI2 W1: the Korean edition's term table (docs/glossary_ko.md section 6)

INPUT_FONT, INPUT_FILL = "#0000FF", "#FFF2CC"
LINK_FONT = "#008000"
ENGINE_FONT, ENGINE_FILL = "#7F7F7F", "#F2F2F2"
# KVI2 X1 palette (landing 03 mockup v9): dark header, warm total / result rows, light row lines
HEAD_FILL, HEAD_FONT = "#2F3640", "#FFFFFF"
HEAD_LIGHT = "#EEF0F2"  # a header row made of cross-sheet formulas keeps the green link font (light fill instead)
SUB_FONT = "#2F3640"
TOTAL_FILL, TOTAL_LINE = "#F6F4F0", "#CFCAC2"
RESULT_FILL, RESULT_FONT = "#FBEEE6", "#A8410F"
BODY_LINE = "#EBE8E3"
NOTE_FONT, UNIT_FONT = "#595959", "#767676"
WARN_FILL, ERR_FILL = "#FFF4E5", "#FDECEC"
OK_FILL, OK_TEXT, WARN_TEXT, ERR_TEXT = "#E8F3EC", "#1E6B3A", "#8A4B00", "#B42318"
MAIN_TAB, APPX_TAB = "#2F3640", "#BFBFBF"
APPENDIX = ("Scen_Calc", "Convergence", "Checks", "Diagnostics", "Judgements")

AMT = '#,##0_);(#,##0);"–"_)'  # 백만원 and 원: integer, (negative), 「–」 for zero, digits aligned with the bracket
NUM = {
    "mn": AMT,  # 백만원
    "won": AMT + ";@",  # 원 (per share, prices): looks the same; the text section 「@」 tells verify.unit_scan it is 원
    "int": "#,##0_);(#,##0)",
    "pct": "0.0%_);(0.0%)",
    "pct1": "0.0%_);(0.0%)",
    "pct2": "0.00%_);(0.00%)",  # discount-rate family only (Rf, MRP, SRP, Ke, Kd, WACC, g, RONIC)
    "pct3": "0.00%_);(0.00%)",  # X1: 0.000% is no longer used (the old pct3 cells are all discount rates)
    "x": '0.0"x"_);(0.0"x")',
    "ratio": "0.0000_);(0.0000)",
    "beta": "0.000_);(0.000)",
    "days": "0.0_);(0.0)",
    "year": "0",
    "yearA": '0"A"',
    "yearE": '0"E"',
    "date": "yyyy.mm.dd",  # KVI2 W1 item 19: Korean date notation (the value is unchanged)
    "sci": "0.0E+0",  # KVI2 X2 item 9: a tolerance-size difference on Checks (1.6E-11, not 0.0000000000163709)
    "text": "@",
    "gen": "General",
}
INPUT_NUM = {"mn": "#,##0_);(#,##0);0_)", "won": "#,##0_);(#,##0);0_);@"}  # an input shows its 0 (no dash)
PCT_KINDS = ("pct", "pct1", "pct2", "pct3")
# names whose % cells show two decimals (item 3)
RATE_NAMES = {
    "Rf", "Rf5", "Rf10", "RfOvr", "MRP", "MRP_Eff", "MrpOvr", "SRP", "SRP_Sel", "SRP_Eff", "SrpOvr", "SRP_1", "SRP_2",
    "SRP_3", "Ke", "Kd_Pre", "Kd_AT", "Kd_AA", "KdOverride", "WACC", "WaccCalc", "WaccOvr", "GEff", "GOvr", "GTermCfg",
    "GTerm_Sel", "RONIC", "RonicOverride", "ImpliedG_Exit",
}  # fmt: skip
RATE_LABEL = re.compile(r"^(세전 |세후 )?(WACC|가중평균자본비용|Ke|Kd|Rf|MRP|SRP|RONIC|영구성장률|무위험|할인율|규모위험|시장위험)")
# KVI2 W1 (T6 · T12, docs/glossary_ko.md section 6 pairing rule ①): the first mention on a sheet is 「한국어(약어)」 - written
# once per sheet, in write order, in a prose cell (title · note; row names too for 잉여현금흐름, item 8). Narrow cells (table
# heads, inputs, formula literals) keep the short word, so nothing a formula compares changes
PAIRS = {"WACC": ("title", "note"), "잉여현금흐름": ("title", "note", "label", "bold")}  # word -> roles (display.pair_first)

# ---------------------------------------------------------------- Excel words (item 16 · 17)
STATUS_WORD = {"✅": "확인", "🔸": "주의", "⚠️": "경고", "⚠": "경고"}
STATUS_FILL = {"확인": None, "주의": WARN_FILL, "경고": ERR_FILL}
# KVI2 W2a item 5: the Excel words live in the ONE display term table (config/display_terms.yaml, src/display_terms.py):
# phrases.excel (X1 XL_WORDS then X2 XL_PHRASES, longest first), codes (X2 XL_CODES) and rules.excel (the W2a terms)
XL_WORDS = display_terms.pairs("excel")
EMOJI = re.compile("[\U0001f300-\U0001faff☀-➿️]")
# KVI2 X2 item 8: internal codes shown on the sheets -> Korean. XL_CODES: a cell that IS the code (classification inputs,
# asset kinds, peer tiers) and the formula literals comparing it ("cash_like" in SUMIFS) change together, so every formula
# keeps its meaning; snake_case codes inside a longer text change too. XL_PHRASES: module / config references in source
# notes, specific first. Not here (frozen tests read them as values - 「예외(test_excel_p4b.py:69 · 188)」): the structure codes
# consolidated / sotp and the premium method / reason codes (neighbours, regression, band_table, rule_*, cv_*, warning)
XL_CODES = display_terms.codes()
SNAKE = {k: v for k, v in XL_CODES.items() if "_" in k}
# KVI2 W2a item 4 (config/w2a.yaml code_cells): the code cells frozen tests read and formulas compare keep their codes; the
# Korean a person reads is a display-only formula next to them (the tail of an IF on the code, the same words every sheet)
STRUCT_KO = '"SOTP(모회사 + 종속회사 지분)","연결 · 일반")'
STRUCT_RULE = " (규칙: 비지배지분 ≥ 10%, 또는 상장 종속회사이면서 이익률 차이 ≥ 5%p 또는 성장률 차이 ≥ 10%p이면 SOTP)"
PREM_METHOD_KO = (
    '"neighbours","시가총액 백분위가 가까운 거래 50건(이웃)",IF({c}="regression","분위 회귀","구간 표"))'
)
PREM_REASON_KO = (
    '"rule_market","KOSPI 규칙",IF({c}="rule_top_band","KOSDAQ 상위 구간 규칙",IF({c}="warning","회귀 채택 · 차이 경고",'
    'IF({c}="cv_adopted","회귀 채택","회귀 미채택"))))'
)
_SNAKE_RX = re.compile(r"(?<![A-Za-z0-9_])(" + "|".join(map(re.escape, SNAKE)) + r")(?![A-Za-z0-9_])")
_LIT = re.compile(r'"((?:[^"]|"")*)"')


def xl_text(s: str) -> str:
    """Excel-only words (the shared wording.plain() is not touched): no emoji, no internal words or codes. A frozen code
    (display_terms.frozen_codes - frozen tests read it, formulas compare it) passes as it is."""
    if s.strip() in display_terms.frozen_codes():
        return s
    if s.strip() in XL_CODES:
        return s.replace(s.strip(), XL_CODES[s.strip()])
    for a, b in XL_WORDS:
        if a in s:
            s = s.replace(a, b)
    s = ko(_SNAKE_RX.sub(lambda m: SNAKE[m.group(1)], s))  # KVI2 W1: the term table (idempotent)
    return display_terms.rewrite(s, "excel")  # KVI2 W2a: the W2a Excel words (display only, idempotent)


def xl_formula(f: str) -> str:
    """KVI2 X2 item 8: a string literal inside a formula that is one of XL_CODES -> its Korean word (the cells it is
    compared with carry the same word through xl_text)."""
    if '"' not in f:
        return f
    return _LIT.sub(lambda m: f'"{XL_CODES[m.group(1)]}"' if m.group(1) in XL_CODES else m.group(0), f)


LONG, SHORT = 60, 40  # item 15: a text over 60 characters is shortened to 40 (the full text goes to Guide)
_CUTS = (" (", "(", " — ", " – ", ". ", "; ", ": ", ", ", " / ", " · ", " → ", " + ", " = ")


def short_text(s: str, limit: int = SHORT) -> str:
    """The head of a long text, at most `limit` characters with 「…」: cut at the LAST separator that fits and leaves no
    bracket open (so 「SOTP = 모회사 사업 EV(DCF) + 상장 종속회사 지분…」, not 「SOTP = 모회사 사업 EV…」); when that head would be
    shorter than half the limit, cut at a space and close the open brackets after the 「…」."""
    s = s.strip()
    best = None
    for sep in _CUTS:
        i = s.find(sep, 6)
        while i != -1 and i <= limit - 1:
            head = s[:i]
            if head.count("(") == head.count(")") and head.count("[") == head.count("]") and (best is None or i > best):
                best = i
            i = s.find(sep, i + 1)
    if best is not None and best >= limit // 2:
        return s[:best].rstrip(" ,.;:·—–(/→+=") + "…"
    # X1 F17: no whole phrase of at least half the limit (「앱 계산 경고…」 said nothing) - cut at the last space that fits
    # and close the brackets left open after the 「…」 (「표 6. D/E 시점(5개 시점: 2021, 2022…)」)
    head = s[: limit - 1]
    if " " in head[limit // 2 :]:
        head = head.rsplit(" ", 1)[0]
    head = head.rstrip(" ,.;:·—–(/→+=")
    while True:
        opens = max(head.count("(") - head.count(")"), 0) + max(head.count("[") - head.count("]"), 0)
        if len(head) + 1 + opens <= limit:
            break
        head = head[:-1].rstrip(" ,.;:·—–(/→+=")
    close = ")" * max(head.count("(") - head.count(")"), 0) + "]" * max(head.count("[") - head.count("]"), 0)
    return head + "…" + close


def disp_width(s: str, size: float = 10) -> float:
    """Approximate Excel column units of a text in 맑은 고딕 (a Hangul / wide character ≈ 1.9, a narrow one ≈ 1.05)."""
    w = sum(1.9 if ord(ch) >= 0x1100 else 1.05 for ch in str(s))
    return w * size / 10


@dataclass
class Registry:
    inputs: list = field(default_factory=list)  # (sheet, cell)
    krx: list = field(default_factory=list)  # (sheet, cell, label) single KRX-derived values
    engine: list = field(default_factory=list)  # (sheet, first, last) engine-value ranges
    structural: list = field(default_factory=list)  # (sheet, cell) structural constants (0/1) on calc sheets
    names: dict = field(default_factory=dict)  # name -> (sheet, cell)
    checks: list = field(default_factory=list)  # (sheet, status cell, label, kind)
    datatables: list = field(default_factory=list)  # {"sheet", "first", "ref", "r1", "r2", "engine": {cell: value}}
    long_text: list = field(default_factory=list)  # X1: (sheet, cell, full text) shortened in the cell
    pairs: list = field(default_factory=list)  # KVI2 W1 T6 · T12: (sheet, cell, word) first mentions written with the pair
    sheet_check: dict = field(default_factory=dict)  # X1: sheet -> (check cell, link cell) in row 1
    fit_cut: list = field(default_factory=list)  # KVI2 X2 item 10: (sheet, cell, whole text, shortened text)
    report_kept: list = field(default_factory=list)  # X1 F19 cells kept for the report; KVI2 X2 item 7: always empty


class Book:
    def __init__(self, path, cached: dict | None = None):
        self.wb = xlsxwriter.Workbook(str(path))
        self.wb.set_calc_mode("auto")
        self.cached = cached or {}
        self.reg = Registry()
        self._fmt = {}
        self._key = {}  # id(format) -> (role, kind, extra): the finishing pass rebuilds formats from it
        self.sheets: dict[str, Sheet] = {}
        self.footer_left = ""  # set by build.write (company name · valuation date)
        self.price_mask = False  # KVI2 W2a item 7: public mode with example prices only (set by context.make_ctx)

    def fmt(self, role: str, kind: str = "gen", **extra):
        key = (role, kind, tuple(sorted(extra.items())))
        if key in self._fmt:
            return self._fmt[key]
        num = INPUT_NUM.get(kind) if role == "input" else None
        p = {"num_format": num or NUM.get(kind, kind), "font_name": "맑은 고딕", "font_size": 10, "valign": "vcenter"}
        if role == "input":
            p.update(font_color=INPUT_FONT, bg_color=INPUT_FILL, border=1, border_color="#BFBFBF")
        elif role == "link":
            p.update(font_color=LINK_FONT)
        elif role == "engine":
            p.update(font_color=ENGINE_FONT, bg_color=ENGINE_FILL)  # X1 36: grey fill only (no italic)
        elif role == "header":
            p.update(bold=True, bg_color=HEAD_FILL, font_color=HEAD_FONT, text_wrap=True)
        elif role == "header_light":
            p.update(bold=True, bg_color=HEAD_LIGHT, bottom=2, bottom_color=HEAD_FILL, text_wrap=True)
        elif role == "title":
            p.update(bold=True, font_size=14)
        elif role == "subtitle":
            p.update(bold=True, font_size=11, font_color=SUB_FONT)
        elif role == "note":
            p.update(font_color=NOTE_FONT, font_size=9)  # X1 36: no italic (Hangul italics read badly)
        elif role == "unit":
            p.update(font_color=UNIT_FONT, font_size=9)
        elif role == "label":
            pass
        elif role == "bold":
            p.update(bold=True)
        elif role == "wrap":
            p.update(text_wrap=True, valign="top")
        p.update(extra)
        f = self.wb.add_format(p)
        self._fmt[key] = f
        self._key[id(f)] = key
        return f

    def restyle(self, f, role: str | None = None, **over):
        """The format of `f` with another role and / or extra properties (None removes one). Formats made outside fmt()
        come back unchanged."""
        k = self._key.get(id(f)) if f is not None else ("label", "gen", ())
        if k is None:
            return f
        r0, kind, ex = k
        ex = dict(ex)
        for a, b in over.items():
            if b is None:
                ex.pop(a, None)
            else:
                ex[a] = b
        return self.fmt(role or r0, kind, **ex)

    def sheet(self, name: str, tab: str | None = None) -> Sheet:
        ws = self.wb.add_worksheet(name)
        ws.set_tab_color(APPX_TAB if name in APPENDIX else MAIN_TAB)  # X1 23: two tab colours (order unchanged)
        ws.hide_gridlines(2)
        s = Sheet(self, ws, name)
        self.sheets[name] = s
        return s

    def name(self, nm: str, sheet: str, cell: str):
        self.wb.define_name(nm, f"='{sheet}'!{abs_cell(cell)}" if " " in sheet else f"={sheet}!{abs_cell(cell)}")
        self.reg.names[nm] = (sheet, cell)

    def close(self):
        finish(self)
        self.wb.close()


def abs_cell(cell: str) -> str:
    m = re.fullmatch(r"\$?([A-Z]+)\$?(\d+)", cell)
    return f"${m.group(1)}${m.group(2)}" if m else cell


def a1(r: int, c: int, absolute: bool = False) -> str:
    return xl_rowcol_to_cell(r, c, row_abs=absolute, col_abs=absolute)


def col(c: int) -> str:
    return xl_col_to_name(c)


class Sheet:
    def __init__(self, book: Book, ws, name: str):
        self.book, self.ws, self.name = book, ws, name
        self.texts: dict[tuple[int, int], str] = {}  # X1: text of every string cell (finishing pass, Guide notes)
        self.roles: dict[tuple[int, int], str] = {}  # X1: the role a cell was written with
        self.row_kind: dict[int, str] = {}  # X1: rows styled as header / total / subtotal / result
        self.row_explicit: set[int] = set()  # X1 F14: rows marked by style_row (their style spans the whole row)
        self.head_span: dict[int, tuple[int, int]] = {}  # X1 F14: header row -> (first, last) styled columns
        self.period_cols: tuple[int, int] | None = None  # X1 37: first / last period column (one width)
        self.freeze: tuple[int, int] | None = None  # X1 10: (row, col) set by the sheet, else the first header row
        self.folds: list[tuple[int, int, int]] = []  # KVI2 X2 items 4 · 5: (title row, first, last) grouped rows
        self.paired: set[str] = set()  # KVI2 W1: words whose first mention on this sheet is written (PAIRS)

    # -- addressing
    def ref(self, r: int, c: int, absolute: bool = True) -> str:
        """Reference usable from another sheet."""
        return f"{self.name}!{a1(r, c, absolute)}"

    # -- writing
    def text(self, r, c, s, role="label", keep: bool = False, short: str | None = None, **kw):
        """A text cell. X1: Excel words (xl_text), a leading-space sub-row becomes an indent (33), a status emoji becomes a
        word with a light fill (17), a text over 60 characters is shortened unless keep=True (15; the whole text goes to
        Guide 「시트별 설명」, where the report draft reads it - X2 item 7)."""
        t = self._pair(r, c, xl_text(plain(str(s))), role)
        if self.book.price_mask:  # KVI2 W2a item 7: no example-price value in words (as the report's 별첨 2)
            t = price_mask(t)
        if c == 0 and t[:1] == " " and role in ("label", "bold"):
            n = len(t) - len(t.lstrip(" "))
            t = t.lstrip(" ")
            kw = {"indent": max(1, n // 2), **kw}
        if str(s).strip() in STATUS_WORD:
            fill = STATUS_FILL[t.strip()]
            if fill:
                kw = {"bg_color": fill, **kw}
        if role == "note" and c == 1 and len(t) <= 8:
            role = "unit"  # X1 36: the unit column in light grey
        if len(t) > LONG and not keep and self.name not in ("Guide",) and role not in ("title",):
            self.book.reg.long_text.append((self.name, a1(r, c), t))
            t = xl_text(short) if short else short_text(t)
        self.ws.write_string(r, c, t, self.book.fmt(role, "gen", **kw))
        self.texts[(r, c)] = t
        self.roles[(r, c)] = role
        if role == "header":
            self.row_kind.setdefault(r, "header")

    def _pair(self, r, c, t: str, role: str) -> str:
        """KVI2 W1: the first mention of a PAIRS word on this sheet as 「한국어(약어)」 (prose cells only)."""
        for word, roles in PAIRS.items():
            if word in self.paired:
                continue
            new, state = pair_first(t, word)
            if state == "seen":
                self.paired.add(word)
            elif state == "paired" and role in roles:
                t = new
                self.paired.add(word)
                self.book.reg.pairs.append((self.name, a1(r, c), word))
        return t

    def inp(self, r, c, value, kind="gen", name: str | None = None, krx: str | None = None):
        kind = self._rate_kind(r, kind, name)
        f = self.book.fmt("input", kind)
        if value is None:
            self.ws.write_blank(r, c, None, f)
        elif isinstance(value, (date, datetime)):
            self.ws.write_datetime(
                r, c, value if isinstance(value, datetime) else datetime(value.year, value.month, value.day), f
            )
        elif isinstance(value, str):
            t = xl_text(plain(value))
            self.ws.write_string(r, c, t, f)
            self.texts[(r, c)] = t
        else:
            self.ws.write_number(r, c, float(value), f)
        cell = a1(r, c)
        self.roles[(r, c)] = "input"
        self.book.reg.inputs.append((self.name, cell))
        if krx:
            self.book.reg.krx.append((self.name, cell, krx))
        if name:
            self.book.name(name, self.name, cell)
        return self.ref(r, c)

    def fx(self, r, c, formula: str, kind="gen", name: str | None = None, bold=False):
        formula = plain_formula(formula)  # KVI2 R3-10: the same words inside formula texts as in the cells they compare
        formula = xl_formula(formula)  # KVI2 X2 item 8: the Excel-only code words, as in the cells they compare
        kind = self._rate_kind(r, kind, name)
        role = "link" if self._is_link(formula) else "calc"
        f = self.book.fmt(role, kind, **({"bold": True} if bold else {}))
        cell = a1(r, c)
        cached = self.book.cached.get(f"{self.name}!{cell}")
        if cached is None:
            self.ws.write_formula(r, c, formula, f)
        else:
            self.ws.write_formula(r, c, formula, f, cached)
        self.roles[(r, c)] = role
        if name:
            self.book.name(name, self.name, cell)
        return self.ref(r, c)

    def const(self, r, c, value, kind="gen"):
        """Structural constant on a calculation sheet (0 / 1 opening values) - registered, black font."""
        self.ws.write_number(r, c, value, self.book.fmt("calc", kind))
        self.roles[(r, c)] = "calc"
        self.book.reg.structural.append((self.name, a1(r, c)))
        return self.ref(r, c)

    def eng(self, r, c, value, kind="gen"):
        kind = self._rate_kind(r, kind, None)
        f = self.book.fmt("engine", kind)
        if value is None or (isinstance(value, float) and value != value):
            self.ws.write_string(r, c, "n/a", f)
        elif isinstance(value, str):
            t = xl_text(plain(value))
            self.ws.write_string(r, c, t, f)
            self.texts[(r, c)] = t
        else:
            self.ws.write_number(r, c, float(value), f)
        self.roles[(r, c)] = "engine"
        return a1(r, c)

    def engine_range(self, r0, c0, r1, c1):
        self.book.reg.engine.append((self.name, a1(r0, c0), a1(r1, c1)))

    def check(self, r, c, formula: str, label: str, kind: str = "check"):
        """Status cell returning "OK" / "ERR" (kind check) or "OK" / "WARN" (kind warn) or info text."""
        self.fx(r, c, formula, "gen", bold=True)
        self.book.reg.checks.append((self.name, a1(r, c), label, kind))

    def row_key(self, r: int, nm: str):
        """KVI2 W2a item 3: a defined name on the column-A label cell of a row the report draft reads. The report finds
        the row by this name, never by the label text, so the label can follow the display term table (address as is)."""
        self.book.name(nm, self.name, a1(r, 0))

    def fold(self, title: int, first: int, last: int):
        """KVI2 X2 items 4 · 5: rows first..last become one outline group (level 1) saved collapsed, under the visible
        title row above them (its + button). Grouped, never just hidden (PwC 「group, don't hide」); addresses unchanged."""
        if last >= first:
            self.folds.append((title, first, last))

    def style_row(self, r: int, kind: str):
        """X1 7: mark row r as 'header', 'total', 'subtotal' or 'result' (the finishing pass styles the whole row)."""
        self.row_kind[r] = kind
        self.row_explicit.add(r)

    def _rate_kind(self, r: int, kind: str, name: str | None) -> str:
        """X1 3: % cells show one decimal; the discount-rate family (by name, or by the row label) two."""
        if kind not in PCT_KINDS:
            return kind
        if kind == "pct3" or (name and name in RATE_NAMES) or RATE_LABEL.search(self.texts.get((r, 0), "")):
            return "pct2"
        return "pct"

    def _is_link(self, formula: str) -> bool:
        if "!" in formula:
            return True
        names = self.book.reg.names
        for tok in re.findall(r"[A-Za-z_][A-Za-z0-9_.]*", formula):
            if tok in names and names[tok][0] != self.name:
                return True
        return False

    def widths(self, spec: dict[int, float]):
        for c, w in spec.items():
            self.ws.set_column(c, c, w)


# ---------------------------------------------------------------- the finishing pass (X1)

FREEZE_NAME_COL = ("WACC", "DCF", "Scen_Calc")
NO_FREEZE = ("Cover", "Guide", "Football")
NO_SHEET_CHECK = ("Cover", "Guide", "Checks")
WIDE_TEXT_OK = ("Cover", "Guide")  # their text column stays wide (a document page)
MAX_W = 40  # item 37 / 15: name and description columns at most 40 wide


def _cells(ws):
    for r in sorted(ws.table):
        for c in sorted(ws.table[r]):
            yield r, c, ws.table[r][c]


def _kind(cell) -> str:
    return cell.__class__.__name__


def finish(book: Book) -> None:
    """Every sheet: link colours, row styles, row lines, sheet check + 목차 link, freeze, print, footer, zoom, selection,
    widths. Guide also gets the style key and the long texts (Guide rows only grow downward)."""
    for s in book.sheets.values():
        _relink(book, s)
        _pct_digits(book, s)
    for s in book.sheets.values():
        if s.name not in ("Cover",):
            _rows(book, s)
        _sheet_check(book, s)
        _checks_formats(book, s)
        _view_print(book, s)
        _name_fit(book, s)
        _fold(s)
    g = book.sheets.get("Guide")
    if g is not None:
        guide_tail(book, g)


RATE_WORD = re.compile(r"WACC|RONIC|\bKe\b|\bKd\b|\bRf\b|MRP|SRP|영구성장률|무위험|할인율|규모위험|시장위험")


def _pct_digits(book: Book, s: Sheet) -> None:
    """X1 F15 (item 3): % cells the row-label rule left at one decimal although they show a discount rate move to two -
    a formula that is just a rate name (=GEff), a side table under a rate head (Inputs SRP quote table, read by its own
    head, not by the column-A label of the row it shares). The Scenarios RONIC / implied-g grids say pct3 where they are
    written. Only 0.0% -> 0.00%, never the other way."""
    ws = s.ws
    for r, c, cell in list(_cells(ws)):
        k = book._key.get(id(cell.format)) if cell.format is not None else None
        if not k or k[1] not in ("pct", "pct1") or k[0] == "header":
            continue
        rate = False
        if _kind(cell) == "Formula":
            m = re.fullmatch(r"=?\s*([A-Za-z_][A-Za-z0-9_]*)\s*", cell.formula)
            rate = bool(m and m.group(1) in RATE_NAMES)
        if not rate and any(isinstance(s.texts.get((r, j)), str) for j in range(2, c)):  # a side table
            r0 = r
            while r0 - 1 in ws.table and (ws.table[r0 - 1].get(c) is not None) and _is_value(ws.table[r0 - 1][c]):
                r0 -= 1
            head = " ".join(s.texts.get((rr, j), "") for rr in (r0 - 2, r0 - 1) for j in range(max(c - 4, 1), c + 1))
            rate = bool(RATE_WORD.search(head))
        if rate:
            ws.table[r][c] = cell._replace(format=book.fmt(k[0], "pct2", **dict(k[2])))


def _rc(cell: str) -> tuple[int, int]:
    """'C12' -> (row 11, column 2), zero-based."""
    m = re.fullmatch(r"([A-Z]+)(\d+)", cell)
    col = 0
    for ch in m.group(1):
        col = col * 26 + ord(ch) - 64
    return int(m.group(2)) - 1, col - 1


def _relink(book: Book, s: Sheet) -> None:
    """Item 5: a formula reading another sheet (directly or through a name) is green, otherwise black - decided once every
    name is defined (a name defined after the formula was written used to leave it black)."""
    ws = s.ws
    for r, c, cell in list(_cells(ws)):
        if _kind(cell) != "Formula" or s.roles.get((r, c)) not in ("calc", "link"):
            continue
        want = "link" if s._is_link(cell.formula) else "calc"
        if want != s.roles[(r, c)]:
            ws.table[r][c] = cell._replace(format=book.restyle(cell.format, want))
            s.roles[(r, c)] = want


def _last_col(ws, r: int) -> int:
    row = ws.table.get(r) or {}
    return max(row) if row else 0


def _is_value(cell) -> bool:
    return _kind(cell) in ("Number", "Formula", "Datetime")


def _is_input(book: Book, s: Sheet, r: int, c: int, cell) -> bool:
    """An input cell (blue on yellow) keeps its own style in every row pass - by its recorded role or by its format's
    role (inputs written straight to the worksheet, e.g. the data-table heads on Scenarios)."""
    if s.roles.get((r, c)) == "input":
        return True
    k = book._key.get(id(cell.format)) if cell is not None and cell.format is not None else None
    return bool(k) and k[0] == "input"


def _rows(book: Book, s: Sheet) -> None:
    """Items 7 · 22 · 36: header rows (dark fill, white bold, numbers' heads right-aligned), total / subtotal / result rows,
    one light line under every body row, a medium line over every subtitle; no vertical lines outside input cells."""
    ws = s.ws
    rows = sorted(ws.table)
    data_rows = {r for r in rows if any(_is_value(x) for x in ws.table[r].values())}
    # ---- header rows: from column A (when the body below has names) to the last header cell
    for r, kind in sorted(s.row_kind.items()):
        if r not in ws.table:
            continue
        last = _last_col(ws, r)
        below = ws.table.get(r + 1) or {}
        if kind == "header":
            first, last = _head_span(s, r, below)
            s.head_span[r] = (first, last)
            light = any(s.roles.get((r, c)) == "link" for c in ws.table[r] if first <= c <= last)  # frozen p4a: green
            for c in range(first, last + 1):
                cell = ws.table[r].get(c)
                right = c > 0 and c in below and _is_value(below[c])
                over = {"align": "right"} if right else {}
                if cell is None:
                    ws.write_blank(r, c, None, book.fmt("header_light" if light else "header", "gen", **over))
                    continue
                role = s.roles.get((r, c))
                if _is_input(book, s, r, c, cell):  # data-table heads inside a header row stay inputs
                    continue
                if light and role == "link":
                    f = book.restyle(cell.format, None, bold=True, bg_color=HEAD_LIGHT, bottom=2, bottom_color=HEAD_FILL,
                                     text_wrap=True, **over)  # fmt: skip
                else:
                    f = book.restyle(cell.format, "header_light" if light else "header", **over)
                ws.table[r][c] = cell._replace(format=f)
                s.roles[(r, c)] = "header"
            continue
        _style_row(book, s, r, kind, last)
    # ---- body lines (non-input cells of rows that hold numbers), subtitle lines
    for r in data_rows:
        span = s.head_span.get(r) if s.row_kind.get(r) == "header" else None
        if s.row_kind.get(r) == "header" and span is None:
            continue
        last = _last_col(ws, r)
        for c in range(0, last + 1):
            if span and span[0] <= c <= span[1]:
                continue  # the header part of a row that also holds another table's data (Inputs MRP row, F14)
            cell = ws.table[r].get(c)
            if cell is not None and _is_input(book, s, r, c, cell):
                continue
            if cell is None:
                ws.write_blank(r, c, None, book.fmt("label", "gen", bottom=1, bottom_color=BODY_LINE,
                                                    **_row_extra(s.row_kind.get(r), c)))  # fmt: skip
                continue
            ws.table[r][c] = cell._replace(format=book.restyle(cell.format, None, bottom=1, bottom_color=BODY_LINE))
    for (r, c), role in list(s.roles.items()):
        if role != "subtitle" or c != 0:
            continue
        span = max([_last_col(ws, rr) for rr in range(r, r + 4) if rr in ws.table] or [0])
        for cc in range(0, span + 1):
            cell = ws.table[r].get(cc)
            if cell is None:
                ws.write_blank(r, cc, None, book.fmt("label", "gen", top=2, top_color=SUB_FONT))
            elif not _is_input(book, s, r, cc, cell):
                ws.table[r][cc] = cell._replace(format=book.restyle(cell.format, None, top=2, top_color=SUB_FONT))


def _head_span(s: Sheet, r: int, below: dict) -> tuple[int, int]:
    """The columns a header row's style covers. A row marked by style_row (DCF period row) or made of header cells only:
    from column A (when the body below has names) to the last cell, as before. A row whose header cells head a side table
    while the left part holds another table's data (Inputs MRP row + the SRP quote table head, Forecast CAGR row + the
    achievement table head - X1 F14): from the first header cell of the run to the end of the row."""
    row = s.ws.table[r]
    heads = sorted(c for c in row if s.roles.get((r, c)) == "header")
    full = (0 if (0 in below or 0 in row) else min(row)), _last_col(s.ws, r)
    if r in s.row_explicit or not heads:
        return full
    first = heads[0]
    while first - 1 >= 0 and first - 1 in row and s.roles.get((r, first - 1)) == "header":
        first -= 1
    left_data = [c for c in row if c < first and (_is_value(row[c]) or s.roles.get((r, c)) == "input")]
    return (first, full[1]) if left_data else full


def _row_extra(kind: str | None, c: int) -> dict:
    if kind == "total":
        return {"bold": True, "bg_color": TOTAL_FILL, "top": 1, "top_color": TOTAL_LINE}
    if kind == "subtotal":
        return {"bold": True, "top": 1, "top_color": TOTAL_LINE}
    if kind == "result":
        return {"bold": True, "bg_color": RESULT_FILL, **({"font_color": RESULT_FONT} if c == 0 else {})}
    return {}


def _style_row(book: Book, s: Sheet, r: int, kind: str, last: int) -> None:
    """Total: bold, warm fill, thin top line. Subtotal: bold, thin top line. Result: bold, light orange fill, the name in
    dark orange (formula fonts keep the link / formula colour rule)."""
    ws = s.ws
    for c in range(0, last + 1):
        cell = ws.table[r].get(c)
        ex = _row_extra(kind, c)
        if cell is None:
            ws.write_blank(r, c, None, book.fmt("label", "gen", **ex))
            continue
        if _is_input(book, s, r, c, cell):
            continue
        if s.roles.get((r, c)) in ("calc", "link", "engine") and "font_color" in ex:
            ex = {k: v for k, v in ex.items() if k != "font_color"}
        ws.table[r][c] = cell._replace(format=book.restyle(cell.format, None, **ex))


def _free_cols(ws, r: int, start: int, n: int) -> int:
    """First column >= start with n empty cells in row r."""
    row = ws.table.get(r) or {}
    c = start
    while any((c + i) in row for i in range(n)):
        c += 1
    return c


def _title_end(s: Sheet) -> int:
    """The column after the row-1 title as Excel draws it (14 pt bold spills over empty cells)."""
    t = s.texts.get((0, 0)) or s.texts.get((0, 1)) or ""
    need, c, acc = disp_width(t, 14) + 2, 0, 0.0
    while acc < need and c < 30:
        w = (s.ws.col_info.get(c) or [8.43])[0] or 8.43
        # KVI2 X2 F8: the width the column will have after the X1 37 cap (_view_print), or a long title is cut by the cell
        acc += w if s.name in WIDE_TEXT_OK else min(w, MAX_W)
        c += 1
    return c


def _sheet_check(book: Book, s: Sheet) -> None:
    """Items 9 · 34 · 35: row 1 right of the title - 「전체 점검」 + =MasterCheck (OK / ERR, green), then a 「목차」 link to
    Guide. Never over an existing cell (Checks has its own in C3: only the link)."""
    if s.name in ("Cover", "Guide"):
        return
    ws = s.ws
    c0 = _free_cols(ws, 0, _title_end(s), 3)
    if s.name not in NO_SHEET_CHECK:
        ws.write_string(0, c0, "전체 점검", book.fmt("bold", "gen", align="right"))
        s.texts[(0, c0)] = "전체 점검"
        s.fx(0, c0 + 1, "=MasterCheck", "gen", bold=True)
        nm = book.reg.names.get("MasterCheck")
        mc = book.cached.get(f"{nm[0]}!{nm[1].replace('$', '')}") if nm else None
        if mc is not None and book.cached.get(f"{s.name}!{a1(0, c0 + 1)}") is None:
            # a sheet the recalculation does not cover (Judgements) still stores the model's OK / ERR, not 0
            cell = ws.table[0][c0 + 1]
            ws.table[0][c0 + 1] = cell._replace(value=mc)
        rng = a1(0, c0 + 1)
        status_colours(book, ws, f"{rng}:{rng}")
        link_c = c0 + 2
        book.reg.sheet_check[s.name] = (a1(0, c0 + 1), a1(0, link_c))
    else:
        link_c = c0
        book.reg.sheet_check[s.name] = (None, a1(0, link_c))
    ws.write_url(0, link_c, "internal:'Guide'!A1", book.fmt("label", "gen", font_color="#0563C1", underline=1), string="목차")
    s.texts[(0, link_c)] = "목차"


def status_colours(book: Book, ws, rng: str) -> None:
    """Item 35: OK / N/M light green, WARN / DIFF light orange, ERR light red (text contrast >= 4.5:1)."""
    ok = book.wb.add_format({"bg_color": OK_FILL, "font_color": OK_TEXT})
    warn = book.wb.add_format({"bg_color": WARN_FILL, "font_color": WARN_TEXT})
    err = book.wb.add_format({"bg_color": ERR_FILL, "font_color": ERR_TEXT})
    for v, f in (('"OK"', ok), ('"N/M"', ok), ('"ERR"', err), ('"WARN"', warn), ('"DIFF"', warn)):
        ws.conditional_format(rng, {"type": "cell", "criteria": "==", "value": v, "format": f})


def _first_header(s: Sheet) -> int | None:
    hs = [r for r, k in s.row_kind.items() if k == "header"]
    return min(hs) if hs else None


def _number_widths(ws) -> dict[int, float]:
    """Item 37: the width each column needs for its numbers as shown (digits + thousands commas + the bracket / 「_)」
    padding; % and x cells a few characters). Values: written numbers and the cached values of formulas."""
    need: dict[int, float] = {}
    for _r, c, cell in _cells(ws):
        k = _kind(cell)
        v = cell.number if k == "Number" else (getattr(cell, "value", None) if k == "Formula" else None)
        if not isinstance(v, (int, float)) or isinstance(v, bool) or v != v or abs(v) == float("inf"):
            continue
        f = cell.format.num_format if cell.format is not None else ""
        f = f if isinstance(f, str) else ""
        if "%" in f:
            w = len(f"{abs(v) * 100:,.2f}") + 3
        elif '"x"' in f or f.startswith("0.0"):
            w = len(f"{abs(v):,.4f}") + 2
        elif f.startswith("#,##0"):
            t = f"{abs(v):,.0f}"
            w = len(t) - 0.5 * t.count(",") + 2.5
        else:
            continue
        need[c] = max(need.get(c, 0), w + 1)
    return need


def _view_print(book: Book, s: Sheet) -> None:
    """Items 10 · 11 · 12 · 20 · 21 · 37 · 39."""
    ws = s.ws
    # 10 freeze: the sheet's own choice, else the first header row (+ the name column on period sheets)
    if not ws.panes and s.name not in NO_FREEZE:
        h = _first_header(s)
        row = (h + 1) if h is not None and h <= 12 else 2
        ws.freeze_panes(row, 1 if s.name in FREEZE_NAME_COL else 0)
    frow = ws.panes[0] if ws.panes else 1
    # 11 print: landscape A4, one page wide, header rows repeated, used range, narrow margins
    ws.set_landscape()
    ws.set_paper(9)
    ws.fit_to_pages(1, 1 if s.name == "Summary" else 0)  # KVI2 X2 item 1: the Summary prints on one page
    ws.set_margins(left=0.25, right=0.25, top=0.4, bottom=0.5)  # F13: 유니셈 public 41 -> 39 pages (Excel PDF)
    # repeat the frozen head rows; a sheet frozen far down (Forecast: its period table starts near row 48) repeats only
    # the title and note rows - otherwise those ~47 rows would fill every printed page
    ws.repeat_rows(0, max(frow - 1, 0) if frow <= 12 else 1)
    ws.print_area(0, 0, max(ws.dim_rowmax or 0, 0), max(ws.dim_colmax or 0, 0))
    # 12 footer (no creation date: the same inputs give the same file content)
    left = book.footer_left.replace("&", "&&")
    ws.set_footer(f"&L&8{left}&C&8&P / &N&R&8&A", margin=0.25)
    ws.set_zoom(85)  # 20
    # KVI2 X2 item 11: no green warning triangles for look-only warnings (a number stored as text such as a tolerance 「1」,
    # a formula unlike its neighbours, a range that leaves out a neighbour, a reference to an empty cell). Real calculation
    # errors (#REF! …, eval_error) keep their mark
    every = "A1:XFD1048576"
    ws.ignore_errors({"number_stored_as_text": every, "formula_differs": every, "formula_range": every,
                      "empty_cell_reference": every})  # fmt: skip
    ws.set_selection(0, 0, 0, 0)  # 21
    # 37 widths: one width for the period columns, name / description columns at most 40
    if s.period_cols:
        a, b = s.period_cols
        w = max(((ws.col_info.get(c) or [12])[0] or 12) for c in range(a, b + 1))
        ws.set_column(a, b, w)
    for c, need in _number_widths(ws).items():  # no 「####」: a column at least as wide as its longest number
        info = ws.col_info.get(c)
        cur = (info[0] if info and info[0] else 8.43) if info else 8.43
        if need > cur and not (info and info[2]):  # a hidden column stays hidden
            ws.set_column(c, c, min(need, MAX_W), info[1] if info else None)
    if s.name not in WIDE_TEXT_OK:
        for c, info in list(ws.col_info.items()):
            if info and info[0] and info[0] > MAX_W:
                ws.set_column(c, c, MAX_W)
    # 39 heights: a little taller title row, body rows 18 pt unless they wrap (Excel fits wrapped rows itself).
    # KVI2 X2 item 12: the appendix sheets and Guide (reference pages read rarely, printed long) keep Excel's own 15 pt,
    # so every sample prints in 40 pages or fewer (KG케미칼 42 -> 39, 제이오 41 -> 38)
    ws.set_row(0, 24)
    body = 15 if s.name in APPENDIX or s.name == "Guide" else 18
    for r, row in ws.table.items():
        if r == 0 or s.row_kind.get(r) == "header":
            continue
        wraps = any((s.roles.get((r, c)) == "wrap") for c in row)
        if not wraps and r not in ws.set_rows:
            ws.set_row(r, body)


FIT_SKIP = ("Cover", "Guide")  # document pages (wrapped text)
FIT_ROLES_SKIP = ("wrap", "title")  # a wrapped cell grows down; a title row has nothing on its right


FIT_W = (1.77, 0.922, 1.056, 0.743, 0.692, 0.787, 1.312)  # Hangul, digit, A-Z, a-z, space, ()[],.:;·, other
FIT_PAD = 2.0
# words a shortened name may say shorter (meaning kept; the whole text stays in Guide 「시트별 설명」)
# KVI2 W2a: the narrow forms of the display term table (「앱 계산값(대조용)」 -> 「앱 계산값」, 「규모위험프리미엄」 -> 「규모위험」)
FIT_ABBR = [("앱 계산값(대조용, ", "앱 계산값("), ("앱 계산값(대조용)", "앱 계산값"), ("규모위험프리미엄", "규모위험"), ("엑셀 계산 값", "엑셀 값"),
            ("엑셀 재계산 1주당", "엑셀 1주당")]  # fmt: skip
PAREN = re.compile(r"(?<=[^\s(])\([^()]*\)")  # a qualifier stuck to a word (「가치(원)」), not 「= (FY2025 − 1H25)」


def fit_width(t: str, bold: bool = False) -> float:
    """Column units a text needs (KVI2 X2 item 10): per-character widths fitted to the installed Excel's AutoFit on the
    RF sample (50 cells, least squares, residual -1.9 ~ +1.8), plus 2 units so it is never short; bold + 5 %."""
    def k(ch):
        if "가" <= ch <= "힣" or ord(ch) >= 0x1100 and not ch.isascii() and ch not in "−×≈↔Σ→·–—≥≤Δβ…":
            return 0
        if ch.isdigit():
            return 1
        if ch.isascii() and ch.isupper():
            return 2
        if ch.isascii() and ch.islower():
            return 3
        return 4 if ch == " " else 5 if ch in "()[],.:;·" else 6

    return (sum(FIT_W[k(ch)] for ch in t) + FIT_PAD) * (1.05 if bold else 1.0)


def _shorter(t: str, width: float, bold: bool) -> str:
    """A name that fits `width`, meaning kept as far as possible, 「…」 at the end (the X1 mark of a shortened cell):
    (1) leave out bracketed qualifiers stuck to a word, the shortest first (「앱 계산값 대조(선택 칸): 주당 가치(원, Gordon)」 keeps 「Gordon」),
    (2) then the shorter words of FIT_ABBR, (3) else the X1 short_text head."""
    def fits(h):  # and keeps at least half the text (「WACC(모델 사용, …)」 is not shortened to 「WACC…」)
        return fit_width(h + "…", bold) <= width and len(h) >= len(t) / 2

    cur = t
    groups = sorted(PAREN.findall(t), key=len)
    for g in groups:  # one group alone first (least said away)
        h = re.sub(r"\s{2,}", " ", t.replace(g, "", 1)).strip()
        if fits(h):
            return h + "…"
    for g in groups:
        cur = re.sub(r"\s{2,}", " ", cur.replace(g, "", 1)).strip()
        if fits(cur):
            return cur + "…"
    for a, b in FIT_ABBR:
        cur = cur.replace(a, b)
        if fits(cur):
            return cur + "…"
    for lim in range(min(len(t) - 1, LONG), 5, -1):
        h = short_text(t, lim)
        if fit_width(h, bold) <= width:
            return h
    return short_text(t, 6)


def _name_fit(book: Book, s: Sheet) -> None:
    """KVI2 X2 item 10: a text cell Excel cannot let spill over (its right neighbour holds something, the cell does not
    wrap) must fit its column: first the column widens up to MAX_W (a period column widens with all period columns,
    X1 37 one width); a text still wider is shortened by the X1 rule (meaning kept, the whole text to Guide
    「시트별 설명」, which the report draft reads - X2 item 7). Cell addresses never move."""
    if s.name in FIT_SKIP:
        return
    ws = s.ws
    cut = []  # (r, c, text, bold)
    for (r, c), t in s.texts.items():
        role = s.roles.get((r, c), "label")
        if role in FIT_ROLES_SKIP or not t:
            continue
        right = ws.table.get(r, {}).get(c + 1)
        if right is None or _kind(right) == "Blank":
            continue
        cut.append((r, c, t, role in ("bold", "header", "subtitle")))
    need: dict[int, float] = {}
    for _r, c, t, b in cut:
        need[c] = max(need.get(c, 0), fit_width(t, b))

    def width(c):
        info = ws.col_info.get(c)
        return info[0] if info and info[0] is not None else 8.43

    for c, n in need.items():
        info = ws.col_info.get(c)
        if info and info[2]:  # a hidden column stays hidden
            continue
        if n > width(c) and width(c) < MAX_W:
            w = min(n, MAX_W)
            pc = s.period_cols
            cols = range(pc[0], pc[1] + 1) if pc and pc[0] <= c <= pc[1] else [c]
            for cc in cols:
                ic = ws.col_info.get(cc)
                ws.set_column(cc, cc, max(w, width(cc)), ic[1] if ic else None)
    long_cells = {(sh, cell) for sh, cell, _t in book.reg.long_text}
    for r, c, t, b in cut:
        w = width(c)
        if fit_width(t, b) <= w:
            continue
        cell = ws.table[r][c]
        full = t
        if (s.name, a1(r, c)) in long_cells:  # already shortened (> 60): the Guide keeps the whole text
            full = next(x for sh, ce, x in book.reg.long_text if (sh, ce) == (s.name, a1(r, c)))
        else:
            book.reg.long_text.append((s.name, a1(r, c), t))
        h = _shorter(full, w, b)
        ws.write_string(r, c, h, cell.format)
        s.texts[(r, c)] = h
        book.reg.fit_cut.append((s.name, a1(r, c), full, h))


def _fold(s: Sheet) -> None:
    """KVI2 X2 items 4 · 5: write the outline groups after the row heights (set_row replaces a row's settings, so the
    height and format a row already has are carried over). Summary button above the group (outline_settings
    symbols_below=False): the + sits on the title row, which is marked collapsed."""
    if not s.folds:
        return
    ws = s.ws
    for title, a, b in s.folds:
        for r in range(a, b + 1):
            h, f = (ws.set_rows.get(r) or [None, None])[:2]
            ws.set_row(r, h, f, {"level": 1, "hidden": True})
        h, f = (ws.set_rows.get(title) or [None, None])[:2]
        ws.set_row(title, h, f, {"collapsed": True})
    ws.outline_settings(True, False, True, False)


CHECK_LABEL_KIND = [  # KVI2 X2 item 9: a Checks value whose kind its formula does not tell, by the row's words
    (re.compile(r"기간 열 수|연도"), "year"),
    (re.compile(r"주당|\(원\)|1주당|격자 최대 차이"), "won"),  # F14: a data-table grid difference is in 원
    (re.compile(r"수식 오류|표본 수|개수|주식수"), "int"),
    (re.compile(r"단위 점검"), "x"),
    (re.compile(r"WACC|RONIC|성장률|비율|비중|%"), "pct2"),
    (re.compile(r"EV|가치|차입금|백만원"), "mn"),
]
TOL = re.compile(r"^\d(\.\d+)?E-\d+$")


def _ref_kind(book: Book, formula: str) -> str | None:
    """The number kind of the cell a Checks formula reads: =Name, =Sheet!$A$1 or =INDEX(<range or name>, …)."""
    f = formula.lstrip("=").strip()
    m = re.match(r"INDEX\(([^,]+),", f)
    if m:
        f = m.group(1).split(":")[0]
    ref = None
    if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_.]*", f) and f in book.reg.names:
        sh, cell = book.reg.names[f]
        ref = (sh, (cell or "").split(":")[0])
    else:
        m = re.fullmatch(r"'?([A-Za-z_]+)'?!\$?([A-Z]+)\$?(\d+)", f)
        if m:
            ref = (m.group(1), m.group(2) + m.group(3))
    if not ref or not ref[1] or ref[0] not in book.sheets:
        return None
    r, c = _rc(ref[1].replace("$", ""))
    cell = (book.sheets[ref[0]].ws.table.get(r) or {}).get(c)
    k = book._key.get(id(cell.format)) if cell is not None and cell.format is not None else None
    if k and k[1] in ("yearA", "yearE"):  # a period header: a Checks value is a plain year (both columns the same)
        return "year"
    return k[1] if k and k[1] not in ("gen", "text") else None


def _checks_formats(book: Book, s: Sheet) -> None:
    """KVI2 X2 item 9: the Checks value / reference columns (D, E) were General (218448.9245, 0.118952603). Each number
    cell takes the kind of the cell its formula reads, else the kind its row's words say; a value against a tolerance
    such as 1E-9 shows as 0.0E+0. Text results (OK, 수렴, structure codes) are unchanged."""
    if s.name != "Checks":
        return
    ws = s.ws
    rows = sorted({_rc(cell)[0] for sh, cell, *_x in book.reg.checks if sh == "Checks"})
    for r in rows:
        label = s.texts.get((r, 1), "")
        basis = s.texts.get((r, 4), "")
        for c in (3, 4):
            cell = (ws.table.get(r) or {}).get(c)
            if cell is None or _kind(cell) != "Formula":
                continue
            k = book._key.get(id(cell.format)) if cell.format is not None else None
            if not k or k[1] != "gen":
                continue
            kind = "sci" if c == 3 and TOL.match(basis.strip()) else _ref_kind(book, cell.formula)
            if kind is None:
                kind = next((kd for rx, kd in CHECK_LABEL_KIND if rx.search(label)), None)
            if kind is None:
                continue
            ws.table[r][c] = cell._replace(format=book.fmt(k[0], kind, **dict(k[2])))


STYLE_KEY = [  # item 6: role, words, extra format of the sample cell
    ("input", "입력 — 바꿔도 되는 칸(파란 글씨 · 노란 바탕)", {}),
    ("calc", "같은 시트 계산(검정 글씨, 수식)", {}),
    ("link", "다른 시트 연결(초록 글씨, 수식)", {}),
    ("engine", "앱 계산값(회색 바탕, 수식 아님 — 대조용)", {}),
    ("check", "점검 칸(OK = 초록 바탕, WARN = 주황, ERR = 빨강)", {}),
    ("total", "합계 줄(굵게, 옅은 바탕, 위 가는 선)", {}),
    ("result", "결과 줄(굵게, 옅은 주황 바탕)", {}),
]
EXCEL_NOTE = (
    "민감도 표(데이터 표)는 Microsoft Excel에서 계산됩니다. 구글 시트 · LibreOffice에서는 비어 있거나 오류로 보일 수 있습니다."
)


# one symbol per line: a short line with 「=」 is a formula line, so the display rules (display_terms) leave its symbol
SYMBOL_NOTE = "\n".join([
    "Rf = 무위험수익률", "MRP = 시장위험프리미엄(Rm − Rf)", "SRP = 규모위험프리미엄", "Ke = 자기자본비용", "Kd = 타인자본비용",
    "βu = Unlevered Beta, βL = Levered Beta", "D&A = 감가상각비", "ΔNWC = 순운전자본 증가", "EBIT = 영업이익",
    "g = 영구성장률, t = 할인 연수",
    # KVI2 W2a item 22 (fresh-context review 26 · 45 ~ 48): abbreviations the sheets keep in narrow cells
    "RONIC = 신규투자수익률, ROIC = 투하자본수익률", "VWAP = 거래량 가중 평균 주가", "LTM = 최근 12개월", "CAGR = 연평균 성장률",
])  # fmt: skip


def judge_text(text) -> str:
    """KVI2 W2a item 16: a judgement-list text (Diagnostics G · 계산할 수 없는 항목) in the words the report's 별첨 2 writes
    (the report copies these cells): the Excel words, the 「n억」 sentences in report words, the report terms, then the
    item-17 digits (src/report/wording). The cell write (Sheet.text) passes it through the Excel words again (no change)."""
    from src.report.wording import digits, eok_words, report_plain, report_terms

    return digits(report_terms(report_plain(eok_words(xl_text(plain(str(text)))))))


def guide_tail(book: Book, g: Sheet) -> None:
    """Guide rows after the sheet map: the Excel note (24), the style key (6) and 「시트별 설명」 - every shortened text with
    its cell (15 · 30). Written last, below everything (no formula or name reads Guide)."""
    ws = g.ws
    r = (ws.dim_rowmax or 0) + 2
    ws.write_string(r, 1, "엑셀에서 여세요", book.fmt("bold", "gen"))
    ws.write_string(r, 2, EXCEL_NOTE, book.fmt("wrap", "gen"))
    g.texts[(r, 2)] = EXCEL_NOTE
    r += 2
    ws.write_string(r, 1, "서식 키", book.fmt("subtitle", "gen"))
    g.roles[(r, 1)] = "subtitle"
    g.texts[(r, 1)] = "서식 키"
    r += 1
    for role, words, _ex in STYLE_KEY:
        if role == "check":
            ws.write_string(r, 1, "OK", book.fmt("bold", "gen", bg_color=OK_FILL, font_color=OK_TEXT, align="center"))
        elif role == "total":
            ws.write_number(r, 1, 1234, book.fmt("calc", "mn", **_row_extra("total", 1)))
        elif role == "result":
            ws.write_number(r, 1, 1234, book.fmt("calc", "mn", **_row_extra("result", 1)))
        else:
            ws.write_number(r, 1, 1234, book.fmt(role, "mn"))
        ws.write_string(r, 2, words, book.fmt("label", "gen"))
        g.texts[(r, 2)] = words
        g.roles[(r, 1)] = f"key:{role}"
        r += 1
    # KVI2 W2a item 14 (decision ④): formula lines keep their symbols (Rf, SRP, D&A ...); each symbol is read here once.
    # Below the style key so no earlier Guide cell moves (the style key's example numbers keep their addresses)
    r += 1
    ws.write_string(r, 1, "용어(수식 기호)", book.fmt("bold", "gen"))
    g.texts[(r, 1)] = "용어(수식 기호)"
    ws.write_string(r, 2, SYMBOL_NOTE, book.fmt("wrap", "gen"))
    g.texts[(r, 2)] = SYMBOL_NOTE
    g.roles[(r, 2)] = "wrap"
    ws.set_row(r, 15 * (SYMBOL_NOTE.count("\n") + 1))
    r += 1
    long = book.reg.long_text
    if long:
        r += 1
        ws.write_string(r, 1, "시트별 설명", book.fmt("subtitle", "gen"))
        g.texts[(r, 1)] = "시트별 설명"
        ws.write_string(r, 2, "칸에는 줄인 글을 두고, 원래 글을 여기 모았습니다(시트 · 칸 · 원문).", book.fmt("note", "gen"))
        head, r = r, r + 1
        for sh, cell, t in long:
            ws.write_url(r, 1, f"internal:'{sh}'!{cell}", book.fmt("label", "gen", font_color="#0563C1", underline=1),
                         string=f"{sh}!{cell}")  # fmt: skip
            ws.write_string(r, 2, t, book.fmt("wrap", "gen"))
            g.texts[(r, 2)] = t
            g.roles[(r, 2)] = "wrap"
            r += 1
        # KVI2 X2 item 12: the list is a look-up (each cell links to its sheet), so it is grouped and collapsed like the
        # Forecast / Scenarios helper tables (the title stays visible, + opens it; collapsed rows do not print)
        for rr in range(head + 1, r):
            ws.set_row(rr, None, None, {"level": 1, "hidden": True})
        ws.set_row(head, None, None, {"collapsed": True})
        ws.outline_settings(True, False, True, False)
    ws.print_area(0, 0, r, 2)
