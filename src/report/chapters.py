"""KVI2 RP1: the chapters of the report draft (config/rp1.yaml toc), written from the Excel model and the company config.

    write(C)   표지 · 목차 · Ⅰ ~ Ⅹ · 별첨 1 ~ 4 in order (C = Ctx: the config, the Excel model, the number registry, the doc)

Number rule (as before): every number is an Excel cell through C.n / C.c (Reg.num) or a registered literal through C.L
(dates, codes, chapter references). C.f(template, **parts) registers the fixed words of a sentence template and puts in
parts that are already registered. A number the Excel does not have is left out (the list 「엑셀에 없어 뺀 숫자」 is in
reports/rp1_report.md). Sentences that depend on the numbers (config/rp1.yaml auto_sentences) are written only when their
condition holds.
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

from docx.oxml.ns import qn

from src.report import docfmt
from src.report.build import (
    CHECK_KO,
    MEMO_KEY,
    PRICE_WAIT,
    WITHHELD,
    _srp_cite_summary,
)
from src.report.docfmt import Row
from src.report.josa import J
from src.report.wording import (
    EOK_ANY,
    OPCASH_WORDS,
    basis_word,
    date_ko,
    eok_words,
    prem_method,
    prem_reason,
    report_structure,
    structure_words,
)
from src.report.wording import PRICE_TXT as _PRICE_TXT

# ---------------------------------------------------------------- the table of contents (= config/rp1.yaml toc, tested)
TOC = [
    ("Ⅰ", "평가결과 요약", []),
    ("Ⅱ", "평가의 개요", ["평가대상회사", "평가의 목적 및 이용자", "평가기준일 및 보고서 작성일", "업무의 범위"]),
    ("Ⅲ", "정보의 원천", []),
    ("Ⅳ", "평가대상회사의 개요", ["일반 사항", "과거 실적의 분석", "최근 주식 발행 및 거래"]),
    ("Ⅴ", "평가방법", ["적용한 평가방법 및 선택 근거", "적용하지 않은 평가방법 및 그 사유", "가치의 조정", "평가방법의 전제조건"]),
    ("Ⅵ", "수익가치의 산정(현금흐름할인법)", ["추정기간 및 계속기업 가정", "매출액의 추정", "영업이익의 추정",
                                     "감가상각비 · CAPEX · 순운전자본 및 법인세의 추정", "추정손익 및 잉여현금흐름", "할인율의 산정",
                                     "영구현금흐름의 산정", "주식가치의 산정"]),
    ("Ⅶ", "상대가치에 의한 검토(유사회사 배수)", []),
    ("Ⅷ", "민감도 분석", []),
    ("Ⅸ", "종합의견", []),
    ("Ⅹ", "평가의 한계", []),
    ("별첨 1", "가치평가업무의 가정과 제약조건", []),
    ("별첨 2", "추가 검토가 필요한 항목", []),
    ("별첨 3", "외부평가업무 가이드라인 점검항목 대조 및 엑셀 모델 점검 결과", []),
    ("별첨 4", "평가자 작성란", []),
]  # fmt: skip
CIRCLED = "①②③④⑤⑥"
GUIDE = {  # 별첨 4: the guide line of each person-written box (MEMO_KEY order)
    "평가방법 선택 근거·채택·가중치": "시가 · 자산가치 · 수익가치 · 상대가치 중 무엇을 채택하고 어떤 가중치를 적용하는지, 배당할인법 · "
    "순자산가치를 주된 방법으로 사용하지 않는 이유를 평가자가 작성합니다(Ⅴ-1 · Ⅴ-2). 자동 문장은 넣지 않습니다",
    "정상화 조정(비경상 손익)": "과거 이익에 일회성 손익 · 영업 외 항목이 있는지, 추정 출발점이나 유사회사 배수(특히 PER)에 정상화가 "
    "필요한지 평가자가 판단하여 작성합니다(Ⅵ-3). 이 모델은 정상화 조정을 하지 않았습니다",
    "우발채무·비영업자산 명세 확인": "소송 · 지급보증 · 약정 등 우발채무와 비영업자산 분류(특히 '기타 금융자산')를 주석으로 확인하여 "
    "주식가치 조정 필요 여부를 작성합니다(Ⅵ-8)",
    "DLOM·경영권 프리미엄 조정 여부와 근거": "이 산정은 시장성 할인(DLOM)과 경영권 프리미엄을 주식가치에 적용하지 않았습니다. 평가 "
    "목적상 조정이 필요한지, 경영권 프리미엄 통계를 어떻게 사용할지 평가자가 작성합니다(Ⅴ-3)",
    "주요 가정의 합리성": "성장 경로 · 이익률 · 영구성장률 · 할인율(시장위험프리미엄 · 규모위험프리미엄 · 베타) · 신규투자수익률 · "
    "주식가치 조정 항목이 각각 왜 합리적인지, 외부 자료 · 과거 실적과 어떻게 비교되는지 평가자가 작성합니다(Ⅵ). 자동 문장은 넣지 "
    "않습니다",
    "평가상 한계 보완": "자동 항목 외에 평가자가 아는 한계(정보 비대칭, 산업 위험, 모델 단순화 등)를 덧붙입니다(Ⅹ)",
}
ASSUMPTIONS = [  # 별첨 1 (mock-up page 13, the sentences as they are)
    "평가결과는 평가기준일 현재, 본 보고서에 기술한 목적에 한하여 유효합니다.",
    "공시 자료(DART) · 금리(한국은행 ECOS) · 시세 집계(한국거래소)는 신뢰할 수 있는 원천에서 입수하였으나, 그 정확성과 완전성을 "
    "검증하는 절차는 수행하지 않았습니다.",
    "추정은 정해진 규칙에 따른 것이며, 미래의 실적이 추정과 일치함을 보증하지 않습니다. 추정과 실제 결과 사이에는 중요한 차이가 "
    "발생할 수 있습니다.",
    "재무제표에 대한 감사 · 검토 절차를 수행하지 않았으며, 자산의 실재성 · 소유권 · 담보 제공 여부를 확인하지 않았습니다.",
    "본 보고서는 투자 권유가 아니며, 다른 목적으로 이용하거나 제3자에게 배포할 수 없습니다.",
]
# 별첨 2: a value carrying a market price is not written in the public mode before the person types the prices
PRICE_TXT = _PRICE_TXT  # KVI2 W2a item 7: one list for the report and the Excel (src/report/wording.py)
PRICE_LEFT = re.compile(r"(시가|종가|VWAP)\D{0,8}\d")
NEED_PRICE = "시세 입력 필요"
# item 16: the alternative 「3년 평균 기준」 keeps its start margin to the end (no convergence toward the peer margin,
# src/valuation/company_dcf.py forecast: conv = 0 without v2), so a lower start margin and growth can still give a higher
# value (the engine result is right -> a footnote, reports/rp1_report.md)
START_PATH_NOTE = (  # KVI2 R6-2c3: the alternative does not take the recent results either (company_dcf.forecast)
    "「기본 경로」 항목의 다른 선택(3년 평균 기준)은 영업이익률을 유사회사 쪽으로 수렴시키지 않고 3년 평균 영업이익률을 끝까지 "
    "유지하며 최근 실적도 반영하지 않으므로, 이익률 · 성장률이 기본 경로보다 낮아도 1주당 가치가 높게 나올 수 있습니다."
)


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v


def _year(v) -> int | None:
    """A FS_Hist period head that is a year (2021, 2021.0, '2021')."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return int(f) if 1990 <= f <= 2100 and f == int(f) else None


class Ctx:
    """What every chapter needs: the config, the Excel model, the registry, the document and short helpers."""

    def __init__(self, cfg: dict, m, R, D, xlsx: Path):
        from src.report.engagement import example_label, price_date, price_source, price_wait, sub_example
        from src.workbench.display import INPUT_LABEL_LONG

        self.cfg, self.m, self.R, self.D, self.xlsx = cfg, m, R, D, xlsx
        self.cap = cfg["excel"]["forecast_type"] == "scenario_capex"  # RF: its own engine path
        self.auto = isinstance(cfg.get("report"), dict)
        tgt = cfg["meta"]["target"] if self.cap else cfg["target"]
        self.tgt = tgt
        self.name, self.code, self.market = tgt["name"], tgt["stock_code"], tgt["market"]
        self.asof, self.bs = cfg["meta"]["as_of"], cfg["meta"]["bs_date"]
        self.basis = basis_word(cfg["meta"].get("fs_div"))
        self.wait = price_wait(cfg)
        self.ex_label = example_label(cfg)
        self.psrc = price_source(cfg)
        self.pdate = price_date(cfg)
        self.subex = sub_example(cfg)
        self.sotp_rf = m.val("StructureChoice") == "sotp"
        self.sotp_kg = "DiagSotpTable" in m.names
        self.names = [v for v, _ in m.rng("ScenNames")[0]]
        self.bi = self.names.index(cfg["excel"]["scenario_labels"]["base"])
        self.grid = m.rng("ScenGridPS")
        self.srp = [r[0] for r in m.rng("SRP_List")]
        self.ps = {str(r[0][0]): r for r in m.rng("PeerSummary") if "보완 전" not in str(r[0][0])}
        self.inp_hold = "DiagHeadline" in m.names and INPUT_LABEL_LONG in str(m.val("DiagHeadline"))
        hl = str(m.val("DiagHeadline")) if "DiagHeadline" in m.names else ""
        self.hold = "보류" in hl and not self.inp_hold
        self.hold_reasons = (
            [r[0][0].strip().replace("사유: ", "") for r in m.rng("DiagGuardTable")[1:] if r[0][0]] if self.hold else []
        )
        b = self.grid[self.bi][0][0]
        self.nonpos = not self.inp_hold and _num(b) and round(b) <= 0  # RP1F: a per-share value of 0 or less
        self.pref = _num(self.v("PrefIssued")) and self.v("PrefIssued") > 0
        sub = cfg["nci"]["subsidiary"]["name"] if self.cap else ""
        self.struct = (
            f"SOTP: 모회사 사업 현금흐름할인법 + 상장 종속회사({sub}) 지분 시가 + 모회사 순현금 · 비영업자산"
            if self.sotp_rf
            else structure_words(cfg)
        )
        self.struct_report = self.struct if self.sotp_rf else report_structure(cfg)  # KVI2 W2a item 16
        self.kind = {"06": "반기보고서", "12": "사업보고서"}.get(self.bs[5:7], "분기보고서")
        self.fc = _Sheet(m, "Forecast")
        self.rank = [r for r in m.rng("DiagRankTable") if r[0][0] not in (None, "")] if "DiagRankTable" in m.names else []
        self.rank = [r for r in self.rank if isinstance(r[5][0], (int, float)) or r[1][0]]
        other = [r for r in m.rng("DiagOtherTable") if r[0][0] not in (None, "")] if "DiagOtherTable" in m.names else []
        self.post = [r for r in other if r[0][0] == "기준일 뒤 주요 공시"]
        # KVI2 W2b item 11: the Excel cell now says 「평가자 작성란」 (the term table E5); the old word stays for old workbooks
        self.other = [r for r in other if r[0][0] not in ("보고서 서술 칸", "평가자 작성란", "기준일 뒤 주요 공시")]
        self.n_review = len(self.rank) + len(self.other)

    # ------------------------------------------------------------ numbers and words
    def v(self, key):
        return self.m.val(key) if key in self.m.names else None

    def has(self, key) -> bool:
        return key in self.m.names

    def n(self, key, fmt: str) -> str:
        return self.R.num(self.m.val(key), fmt, self.m.addr(key))

    def c(self, cell, fmt: str) -> str:
        return self.R.num(cell[0], fmt, cell[1])

    def L(self, text) -> str:
        return self.R.lit(text)

    def f(self, template: str, **parts) -> str:
        """A sentence template: its fixed words registered (digits of chapter references etc.), parts already registered."""
        self.R.lit(re.sub(r"\{\w+\}", " ", template))
        return template.format(**parts)

    def dk(self, iso: str, table: bool = False) -> str:
        """A date as the report writes it (2026년 9월 30일, or 2026.09.30 in a table), registered."""
        self.L(iso)
        return self.L(date_ko(iso, table=table))

    def cell(self, sh: str, r: int, c: int):
        ws = self.m.wb[sh]
        return (self.m._cell(sh, ws.cell(r, c)), f"{sh}!{ws.cell(r, c).coordinate}")

    def rows_of(self, name: str) -> list:
        return self.m.rng(name) if name in self.m.names else []

    def base_ps(self):
        """(value, address) of the base per-share value: base scenario, first SRP column (Scenarios A-1)."""
        return self.grid[self.bi][0]

    def grid_lo_hi(self):
        nums = [cell for row in self.grid for cell in row if _num(cell[0])]
        return min(nums, key=lambda x: x[0]), max(nums, key=lambda x: x[0])

    def peer_n(self):
        """The number of included peers (Excel cell) or None."""
        for key in ("BetaPubN",):
            if self.has(key) and _num(self.v(key)):
                return self.m.val(key), self.m.addr(key)
        ws = self.m.wb["WACC"]
        for r in range(3, 12):
            if str(ws.cell(r, 1).value or "").startswith(("포함 유사회사 수", "선정 유사회사 수")) and _num(ws.cell(r, 3).value):
                return self.cell("WACC", r, 3)
        return None

    def peer_names(self) -> list[str]:
        ws = self.m.wb["Inputs"]
        start = next((r for r in range(1, ws.max_row + 1) if str(ws.cell(r, 1).value or "").startswith("표 P.")), None)
        out = []
        if start:
            for r in range(start + 2, ws.max_row + 1):
                nm = ws.cell(r, 1).value
                if not nm:
                    break
                if ws.cell(r, 3).value in (1, 1.0, "1"):
                    out.append(str(nm))
            return out
        ws = self.m.wb["Peers"]
        head = next((r for r in range(1, 10) if ws.cell(r, 1).value == "회사"), None)
        if head:
            for r in range(head + 1, ws.max_row + 1):
                nm = ws.cell(r, 1).value
                if not nm:
                    break
                if ws.cell(r, 3).value in (1, 1.0, "1"):
                    out.append(str(nm))
        return out

    def review_line(self) -> str:
        """The open review items (cover, Ⅰ): their count, or that the RF path does not rank them."""
        if self.n_review:
            return self.f("추가 검토가 필요한 항목 {n}개가 남아 있습니다(별첨 2).", n=self.L(str(self.n_review)))
        return self.L("추가 검토 항목은 이 모델 구조에서 자동으로 계산하지 않았습니다(별첨 2).")

    def op_cash(self):
        """The DiagSensTable row of the operating-cash alternative (customer funds) with a positive amount, or None."""
        op = next((r for r in self.rows_of("DiagSensTable") if str(r[0][0]).startswith("영업용 현금")), None)
        return op if op and _num(op[1][0]) and op[1][0] > 0 else None

    def hold_words(self) -> str:
        """「자동 결과 보류(사유: …)」 (RP1F item 8), registered."""
        return self.L("자동 결과 보류" + (f"(사유: {'; '.join(self.hold_reasons)})" if self.hold_reasons else ""))

    def price_line(self) -> str:
        """The price kind (cover notice, Ⅰ and Ⅹ)."""
        if self.wait:
            return self.L("시세는 실제 종가가 아닌 예시 입력값이며, 시세가 필요한 값은 「시세 입력 필요」로 표시하였습니다.")
        if self.psrc is None:
            return self.L("시세는 한국거래소 통계정보의 평가기준일 값입니다.")
        return self.L(
            f"시세는 사용자가 입력한 값입니다(시세 날짜 {self.pdate})." if self.pdate else "시세는 사용자가 입력한 값입니다."
        )


def _name_row(m, nm: str, rows=None) -> int | None:
    """KVI2 W2a item 3: the row of a defined name the Excel writer put on a row the report reads (Sheet.row_key / a
    value cell), or None (also when it is outside `rows`, the window the report searched by label before W2a)."""
    if nm not in m.names:
        return None
    r = int(re.sub(r"[A-Z$]", "", m.names[nm][1]))
    return r if rows is None or r in rows else None


class _Sheet:
    """The Forecast block: period columns (head row = the row above the period-number row), row numbers by row key (the
    defined names RowFc_<key> of src/excel/sheets_forecast.forecast_rows — KVI2 W2a item 3: never by the label text),
    explicit / fade flags."""

    def __init__(self, m, sheet: str):
        self.m, self.sh = m, sheet
        ws = m.wb[sheet]
        self.hr = _name_row(m, "RowFc_k") - 1
        self.cols = [c for c in range(4, ws.max_column + 1) if ws.cell(self.hr, c).value]
        self.labels = {str(ws.cell(self.hr, c).value): c for c in self.cols}
        self.keys = {nm[len("RowFc_"):]: _name_row(m, nm) for nm in m.names if nm.startswith("RowFc_")}
        er = self.keys.get("explicit")
        self.explicit = [c for c in self.cols if er and ws.cell(er, c).value == 1] or self.cols[:7]
        self.fade = [c for c in self.cols if c not in self.explicit]

    def head(self, c: int) -> str:
        return str(self.m.wb[self.sh].cell(self.hr, c).value)

    def row(self, key: str) -> int | None:
        """The row of a Forecast row key (sheets_layout FC_ROWS / FC_TAIL_MAIN: rev, g, ebit, nopat, fcff …)."""
        return self.keys.get(key)

    def get(self, r: int, c: int):
        ws = self.m.wb[self.sh]
        return (ws.cell(r, c).value, f"{self.sh}!{ws.cell(r, c).coordinate}")


# ================================================================ write
def write(C: Ctx) -> None:
    cover(C)
    contents(C)
    summary(C)
    overview(C)
    sources(C)
    company(C)
    methods(C)
    dcf_basis(C)
    dcf_table(C)
    discount_rate(C)
    terminal(C)
    equity(C)
    relative(C)
    sensitivity(C)
    opinion(C)
    limits(C)
    annex1(C)
    annex2(C)
    annex3(C)
    annex4(C)


# ---------------------------------------------------------------- 표지 · 목차 (item 3)
def cover(C: Ctx) -> None:
    D, L = C.D, C.L
    docfmt.spacer(D.d, 4)
    docfmt.badge(D.d, "자동 생성 초안 · 평가자 검토 전")
    docfmt.cover_title(D.d, L(f"{C.name} ({C.market} {C.code})"), ["주식가치", "평가보고서"])
    docfmt.bar(D.d)
    docfmt.para(D.d, "", after=10)
    today = date.today().isoformat()
    D.kv(
        [
            ("평가기준일", C.dk(C.asof)),
            ("재무 기준일", C.dk(C.bs) + L(f" ({C.kind}, {C.basis})")),
            ("보고서 작성일", C.dk(today)),
            ("작성", "Korea Valuation Insights(KVI) 자동 계산 초안"),
        ],
        widths=(4.2, 9.0),
    )
    docfmt.spacer(D.d, 12)  # the notice sits low on the cover and still fits a third line (RP1 page check)
    docfmt.box(
        D.d,
        [
            (D.w("이 보고서는 공시 자료와 정해진 규칙으로 계산한 "), False),
            (C.L("가정 하의 추정 1주당 가치"), True),
            (D.w(C.f("입니다. {price} 투자 권유가 아니며, 거래 · 공시 목적의 평가의견서가 아닙니다. ", price=C.price_line())
                 + C.review_line()), False),
        ],
    )  # fmt: skip
    docfmt.page_break(D.d)


def contents(C: Ctx) -> None:
    D = C.D
    docfmt.para(D.d, "목차", size=15, bold=True, color=docfmt.INK, after=10)
    entries = []
    for no, title, secs in TOC:
        line = " · ".join(f"{k}. {s}" for k, s in enumerate(secs, 1))
        entries.append((C.L(no + ("." if not no.startswith("별첨") else ".")), D.w(title), C.L(D.w(line)) if line else ""))
    docfmt.toc(D.d, entries)
    docfmt.page_break(D.d)


def heading(C: Ctx, k: int) -> None:
    no, title, _ = TOC[k]
    C.D.h(C.L(f"{no}. {title}"))


def section(C: Ctx, k: int, j: int) -> None:
    C.D.h(C.L(f"{j}. {TOC[k][2][j - 1]}"), level=2)


def small(C: Ctx, text: str) -> None:
    C.D.h(C.L(text), level=3)


# ---------------------------------------------------------------- Ⅰ 평가결과 요약 (item 4)
def _rel_rows(C: Ctx):
    """(name, PeerSummary row) in the mock-up's order: EV/EBITDA, EV/Sales, PBR, PER."""
    return [(k, C.ps[k]) for k in ("EV/EBITDA", "EV/Sales", "PBR", "PER") if k in C.ps]


def _wide(row) -> bool:
    """q75 / q25 > 3 (config/rp1.yaml VII_review)."""
    q25, q75 = row[3][0], row[5][0]
    return _num(q25) and _num(q75) and q25 > 0 and q75 / q25 > 3


def summary(C: Ctx) -> None:
    from src.workbench.display import INPUT_LABEL_LONG

    D, L = C.D, C.L
    heading(C, 0)
    lo, hi = C.grid_lo_hi()
    # RP1F item 8 (config/rp1.yaml rp1f.hold_display): a non-positive value is 「0 이하」 with the value under it; a held
    # company says so right under the large figure; the range in the sentence form (no table brackets)
    big_sub = ""
    if C.inp_hold:
        big = L(INPUT_LABEL_LONG)
    elif C.nonpos:
        big = L("0 이하")
        big_sub = C.f("계산값 {v}", v=C.c(C.base_ps(), "won_s"))
    else:
        big = C.c(C.base_ps(), "won")
    if C.hold:
        big_sub += (L(" · ") if big_sub else "") + C.hold_words()
    D.paired = set()
    docfmt.headline(
        D.d,
        D.w(C.L("1주당 가치 (현금흐름할인법, 기본 시나리오)")),
        big,
        D.w(C.f("범위 {lo} ~ {hi}", lo=C.c(lo, "won_s"), hi=C.c(hi, "won_s"))),
        D.w(C.f("비관 ~ 낙관 시나리오 × 규모위험프리미엄 {a} ~ {b}", a=C.c(C.srp[0], "pct2"), b=C.c(C.srp[-1], "pct2"))),
        D.w(big_sub),
    )
    docfmt.para(D.d, "", size=4, after=4)
    fade_end = C.fc.head(C.fc.fade[-1]) if C.fc.fade else None
    term = C.L(f"{int(fade_end[:4]) + 1}년 이후") if fade_end else C.L("영구")
    docfmt.kpi(
        D.d,
        [
            (D.w("영업가치", cell=True), C.n("EV_930", "mn"), "백만원"),
            (D.w("주식가치", cell=True), C.n("Equity", "mn"), "백만원"),
            (D.w("가중평균자본비용(WACC)", cell=True), C.n("WaccCalc", "pct2"), "기본 시나리오"),
            ("영구성장률", C.n("GEff", "pct1"), term),
            (
                "영구현금흐름 비중",
                C.L("N/M") if not (_num(C.v("EV_930")) and C.v("EV_930") > 0) else C.n("TVShare", "pct1"),
                "영업가치 대비",
            ),
        ],
    )
    if C.inp_hold:
        D.note(
            L(
                "입력 데이터 이상으로 아래 장의 현금흐름할인법 숫자는 틀릴 수 있는 보류 전 계산값이며, 원문 재무상태표를 "
                "확인할 필요가 있습니다."
            )
        )  # fmt: skip (RP1F: report sentence, the screen band words stay)
    if C.hold:
        D.note(L("아래 장의 현금흐름할인법 숫자는 참고용 계산값이며, 보류 사유와 확인할 항목은 별첨 2에 있습니다."))

    small(C, "평가방법별 1주당 가치")
    held = C.hold or C.nonpos
    rows = [
        Row(
            [L("현금흐름할인법"), L("—") if C.inp_hold else C.c(lo, "num0"),
             L(INPUT_LABEL_LONG) if C.inp_hold else C.c(C.base_ps(), "num0"), L("—") if C.inp_hold else C.c(hi, "num0"),
             L("보류(참고용 계산값)") if held else L("결론에 반영")],
            role="result",
        )
    ]  # fmt: skip
    for k, r in _rel_rows(C):
        use = "교차 검토" if k == "EV/EBITDA" else ("참고 (범위 넓음)" if _wide(r) else "참고")
        rows.append(Row([C.f("상대가치 {k} (유사회사 {n}곳)", k=L(k), n=C.c(r[2], "int")), C.c(r[7], "num0"),
                         C.c(r[8], "num0"), C.c(r[9], "num0"), L(use)]))  # fmt: skip
    if C.has("Block_q1") and not C.wait:
        rows.append(Row([L("지배 블록 1주당 가격(경영권 프리미엄 참고)"), C.n("Block_q1", "num0"), C.n("Block_q2", "num0"),
                         C.n("Block_q3", "num0"), L("참고(지분 전체에 곱하지 않음)")]))  # fmt: skip
    rows.append(Row([L("순자산가치 (장부)"), "—", C.n("NavPerShare", "num0"), "—", L("참고")]))
    D.tbl(
        [("평가방법", "t"), ("하단", "n"), ("기준값", "n"), ("상단", "n"), ("반영 여부", "t")],
        rows,
        unit="원",
        widths=[5.6, 2.2, 2.2, 2.2, 4.4],
        note_cols=(4,),
        src=C.f("(출처: DART 사업보고서 · 반기보고서, 한국은행 ECOS, KVI 분석) 기준값은 현금흐름할인법의 경우 기본 시나리오 · "
                "규모위험프리미엄 {s}, 상대가치의 경우 유사회사 배수의 중앙값이며, 하단 · 상단은 시나리오와 규모위험프리미엄({s} ~ {t}) "
                "조합의 최저 · 최고값(현금흐름할인법)과 1사분위 · 3사분위(상대가치)입니다.", s=C.c(C.srp[0], "pct2"),
                t=C.c(C.srp[-1], "pct2")),
    )  # fmt: skip

    small(C, "평가결과 관련 주요 사항")
    for head, text in key_points(C):
        D.b(text, head=head)
    small(C, "주요 가정 및 평가의 한계")
    for text in assumption_lines(C):
        D.b(text)
    docfmt.page_break(D.d)


def consistency(C: Ctx):
    """I_consistency: (dcf text, EV/EBITDA median text, gap % text) or None."""
    ev = C.ps.get("EV/EBITDA")
    b = C.base_ps()
    if not ev or not _num(ev[8][0]) or not _num(b[0]) or ev[8][0] == 0 or C.inp_hold:
        return None
    gap = abs(b[0] / ev[8][0] - 1)
    return C.c(b, "ps"), C.c(ev[8], "ps"), C.R.derived(gap, "pct1", [b[1], ev[8][1]])


def _comp(C: Ctx) -> dict:
    """The DiagCompTable rows by their first word (general path only): cash, nonop, debt, nci, equity."""
    out = {}
    for r in C.rows_of("DiagCompTable"):
        lab = str(r[0][0] or "")
        # KVI2 W2a: 「− 이자부부채」 is the Excel label in the display term table's words (「− 총차입금」 before W2a)
        for key, word in (("cash", ("+ 현금성",)), ("nonop", ("+ 비영업",)), ("debt", ("− 총차입금", "− 이자부부채")),
                          ("nci", ("− 비지배",)), ("ev", ("영업가치",)), ("equity", ("= 주식가치",))):  # fmt: skip
            if lab.startswith(word) and key not in out and _num(r[1][0]):
                out[key] = r
    return out if {"cash", "nonop", "debt", "ev"} <= set(out) else {}


def src_under(C: Ctx, text: str) -> None:
    """A source line written after Doc.tbl / Doc.kv already closed the table (RP1F page check): the blank spacer paragraph
    those put after a table has no keep_with_next, so Word kept the last row with the spacer and moved the source line
    alone to the next page. The spacer goes; the source line follows the table's last row directly."""
    body = C.D.d.element.body
    kids = [el for el in body if el.tag != qn("w:sectPr")]
    if len(kids) >= 2 and kids[-1].tag == qn("w:p") and not "".join(kids[-1].itertext()).strip() and kids[-2].tag == qn("w:tbl"):
        body.remove(kids[-1])
    C.D.src(text)


def _neg_fcf_years(C: Ctx) -> list[str]:
    r = C.fc.row("fcff")
    if not r:
        return []
    return [C.fc.head(c) for c in C.fc.explicit if _num(C.fc.get(r, c)[0]) and C.fc.get(r, c)[0] < 0]


def _periods(C: Ctx, labels: list[str], cell: bool = False) -> str:
    """Period labels for a sentence: three or more running periods as 「first ~ last」, otherwise joined with 「 · 」."""
    heads = [C.fc.head(c) for c in C.fc.explicit]
    idx = [heads.index(x) for x in labels if x in heads]
    if len(labels) >= 3 and len(idx) == len(labels) and idx == list(range(idx[0], idx[0] + len(idx))):
        return C.D.w(labels[0], cell=cell) + " ~ " + C.D.w(labels[-1], cell=cell)
    return " · ".join(C.D.w(y, cell=cell) for y in labels)


def _margin_drop(C: Ctx) -> bool:
    rv, re_ = C.fc.row("rev"), C.fc.row("ebit")
    if not rv or not re_ or len(C.fc.explicit) < 2:
        return False
    a, z = C.fc.explicit[0], C.fc.explicit[-1]
    v = [C.fc.get(rv, a)[0], C.fc.get(re_, a)[0], C.fc.get(rv, z)[0], C.fc.get(re_, z)[0]]
    if not all(_num(x) for x in v) or v[0] <= 0 or v[2] <= 0:
        return False
    return v[3] / v[2] - v[1] / v[0] < -0.03


def _loss_path(C: Ctx) -> bool:
    """The loss path of an automatic draft: its margin path starts from the last-12-month margin (forecast.v2_start)."""
    return (C.cfg.get("forecast") or {}).get("v2_start") == "ltm"


def _m0_word(C: Ctx) -> tuple[str, str]:
    """What the Excel cell M0V2 is, in (table words, sentence words): the 5-year median, the value a person confirmed, or on
    the loss path the last-12-month margin the path starts from (KVI2 R6-2c3: it was called the 5-year median in all three)."""
    if (C.cfg.get("overrides") or {}).get("normal_margin") is not None:
        return "평가자 확정값", "평가자가 확정한 정상 영업이익률"
    if _loss_path(C):
        return "최근 12개월", "최근 12개월 영업이익률"
    return "최근 5년 중앙값", "정상 영업이익률"


def _cagr_word(C: Ctx) -> tuple[str, str]:
    """The revenue CAGR in (sentence words, table words) by the years it is really taken over (params.cagr_years: an automatic
    draft moves the start year for a short history or a year before the business - KVI2 R6-2c3). Five years when not set."""
    cy = (C.cfg.get("params") or {}).get("cagr_years") or []
    n = int(cy[1]) - int(cy[0]) if len(cy) == 2 else 5
    if n == 1:
        return f"{int(cy[1])}년 매출액 성장률(전년 대비)", f"{int(cy[1])}년, 전년 대비"
    return f"과거 {n}년 매출액 연평균 성장률", f"최근 {n}년 연평균"


def _recent_a(C: Ctx) -> bool:
    """KVI2 R6-2c3 rule A is in this model: the rest of the base year from the half-year growth (Forecast RecentRevOn = 1)."""
    return C.has("RecentRevOn") and C.v("RecentRevOn") == 1 and C.has("H1Growth") and C.has("H1RevPrev")


def _recent_b(C: Ctx) -> bool:
    """KVI2 R6-2c3 rule B is in this model with a weight above 0 (Forecast RecentWeightSel, LtmMargin)."""
    return C.has("RecentWeightSel") and C.has("LtmMargin") and _num(C.v("RecentWeightSel")) and C.v("RecentWeightSel") > 0


def key_points(C: Ctx) -> list[tuple[str, str]]:
    """Ⅰ 「평가결과 관련 주요 사항」 ①②③ (config/rp1.yaml I_consistency · I_nonop · I_margin_capex)."""
    out = []
    cs = consistency(C)
    if cs:
        out.append(("평가방법 간 결과의 일관성", C.f("현금흐름할인법에 의한 1주당 가치 {a} EV/EBITDA 유사회사 배수 중앙값 기준 {b} {g} "
                                                 "차이입니다.", a=J(cs[0], "은"), b=J(cs[1], "과"), g=cs[2])))  # fmt: skip
    cp = _comp(C)
    if cp and "equity" in cp and _num(cp["equity"][1][0]) and cp["equity"][1][0] > 0:
        cash, nonop, ev = cp["cash"][1][0], cp["nonop"][1][0], cp["ev"][1][0]
        if cash + nonop >= 0.5 * cp["equity"][1][0]:
            tail = (
                "현금성자산({cash}백만원)과 함께 영업가치({ev}백만원)를 크게 웃돕니다. 따라서 비영업자산의 범위와 평가 방법이 결과에 "
                "미치는 영향이 큽니다(Ⅵ-8)."
                if cash + nonop > ev
                else "현금성자산({cash}백만원)과 함께 주식가치의 큰 부분을 차지합니다. 비영업자산의 범위와 평가 방법을 함께 검토할 필요가 "
                "있습니다(Ⅵ-8)."
            )
            out.append(("비영업자산의 높은 비중", C.f("비영업자산 {nonop}백만원이 주식가치의 {share}를 차지하며, " + tail,
                        nonop=C.c(cp["nonop"][1], "mn"), share=C.c(cp["nonop"][2], "pct1"), cash=C.c(cp["cash"][1], "mn"),
                        ev=C.c(cp["ev"][1], "mn"))))  # fmt: skip
    neg = _neg_fcf_years(C)
    if _margin_drop(C) or neg:
        down = True  # the title says 「하락」 only when the sentence does (KVI2 R6-2c3: it reads the table's first and last margins)
        if _recent_b(C) and _num(C.v("PlanFirstMargin")) and _num(C.v("PlanLastMargin")):
            # KVI2 R6-2c3: the first margin is the one the table uses (recent results in it), not the normal margin
            down = C.v("PlanLastMargin") < C.v("PlanFirstMargin")
            way = "낮아지는" if down else "높아지는"
            first = C.f("영업이익률은 {a} {fm}에서 {end}년 {lm}로 " + way + " 것으로 가정하였고", a=_period(C, C.fc.explicit[0]),
                        fm=C.n("PlanFirstMargin", "pct_s"), end=C.n("ExplicitEnd", "year"), lm=C.n("PlanLastMargin", "pct_s"))  # fmt: skip
        elif C.has("M0V2") and C.has("MarginConvAmt"):
            down = not (_num(C.v("MarginConvAmt")) and C.v("MarginConvAmt") > 0)
            first = C.f("영업이익률은 " + _m0_word(C)[1] + " {m0}에서 {end}년까지 {d}만큼 유사회사 수준 쪽으로 이동하는 것으로 가정하였고",
                        m0=C.n("M0V2", "pct_s"), end=C.n("ExplicitEnd", "year"), d=C.n("MarginConvAmt", "pp1"))  # fmt: skip
        else:
            first = C.L("추정 마지막 해의 영업이익률이 첫해보다 낮아지는 것으로 가정하였고")
        n_avg = len((C.cfg.get("params") or {}).get("avg_years") or [0, 0, 0])  # 3, or 2 for a short record (KVI2 R6-2c3: 폰드그룹)
        cap = (C.f(", CAPEX는 매출액의 {r}(최근 " + str(n_avg) + "년 평균)를 적용하였습니다", r=C.n("CapexRatio", "pct1"))
               if C.has("CapexRatio") and not C.cap else "")  # fmt: skip
        tail = C.f(". 이에 따라 {y} 잉여현금흐름이 음수입니다(Ⅵ-3 · 4).", y=C.L(_periods(C, neg))) if neg else C.L("(Ⅵ-3 · 4).")
        if not cap:  # without the CAPEX clause the margin clause ends the sentence
            first = first.replace("가정하였고", "가정하였습니다")
        word = "영업이익률 하락" if down else "영업이익률"
        out.append((word + (" 및 CAPEX 가정" if cap else " 가정"), first + cap + tail))
    return out


def _top_categories(C: Ctx, k: int) -> list[str]:
    out = []
    for r in C.rank:
        cat = str(r[1][0] or "").strip()
        if cat and cat not in out:
            out.append(cat)
        if len(out) == k:
            break
    return out


def assumption_lines(C: Ctx) -> list[str]:
    """Ⅰ 「주요 가정 및 평가의 한계」: price kind · the practice comparison of the discount rate · preferred shares ·
    the open review items."""
    out = [C.price_line()]
    dtg = C.rows_of("DT_G")
    if dtg and C.has("SRP_Cite"):
        out.append(C.f("할인율은 무위험수익률 국고채 {t}년 · 규모위험프리미엄 {s}를 기준으로 하였습니다. 실무에서 주로 사용하는 국고채 10년을 "
                       "적용하면 {a}, 외부평가의견서 인용 수준의 규모위험프리미엄({c})을 적용하면 {b}입니다(Ⅵ-6).",
                       t=C.n("RfTenor", "int"), s=C.c(C.srp[0], "pct2"), a=C.c(dtg[1][0], "ps"), c=C.n("SRP_Cite", "pct2"),
                       b=C.c(dtg[0][-1], "ps")))  # fmt: skip
    if C.pref:
        out.append(C.f("우선주(발행 {p}주에서 자기주식 {t}주를 뺀 주식)를 보통주와 동일한 권리로 보아 유통주식수에 포함하였습니다(Ⅵ-8).",
                       p=C.n("PrefIssued", "int"), t=C.n("PrefTreasury", "int")))  # fmt: skip
    cats = _top_categories(C, 2)
    out.append((C.L(" · ".join(cats) + " 등 ") if cats else "") + C.review_line())
    return out


# ---------------------------------------------------------------- Ⅱ 평가의 개요 · Ⅲ 정보의 원천 (item 5)
def overview(C: Ctx) -> None:
    from src.report.engagement import engagement

    D, L = C.D, C.L
    eng = engagement(C.cfg)
    heading(C, 1)
    section(C, 1, 1)
    D.kv([("회사명", L(C.name)), ("시장 · 종목코드", L(f"{C.market} {C.code}"))])  # W2a item 16: structure once (Ⅱ-4)
    section(C, 1, 2)
    D.p(C.f("본 평가의 목적은 「{p}」이며, 이용자는 이 참고용 초안을 읽는 사람입니다. 본 보고서를 다른 목적으로 이용하거나 제3자에게 "
            "배포할 수 없습니다.", p=L(eng["report_purpose"])))  # fmt: skip
    if eng["evaluator"]:
        D.p(C.f("평가자: {e}", e=L(eng["evaluator"])))
    section(C, 1, 3)
    D.kv(
        [
            ("평가기준일", C.dk(C.asof)),
            ("재무 기준일", C.dk(C.bs) + L(f" ({C.kind}, {C.basis})")),
            ("보고서 작성일", C.dk(date.today().isoformat())),
        ]
    )
    section(C, 1, 4)
    price = C.ex_label or (C.psrc if C.psrc else "한국거래소 통계정보(평가기준일 값)")
    D.kv(
        [
            (
                "가치 기준",
                L("1주당 가치 추정(가치산정, 가정 하의 예시)이며, K-IFRS 1113 및 자본시장법상의 공정가치(공정가액)가 아닙니다."),
            ),
            ("평가 전제", L(eng["premise"])),
            ("평가 구조", L(C.struct_report)),  # KVI2 W2a item 16: report words, once in chapter Ⅱ
            ("시세 입력", L(price)),
            (
                "작성 방식",
                L(
                    "가정을 바꾸면 1주당 가치까지 다시 계산되는 엑셀 모델의 계산값을 자동으로 옮긴 초안이며, 판단 문단은 "
                    "별첨 4 평가자 작성란에 작성합니다."
                ),
            ),
            ("하지 않은 것", L("감사 · 실사 · 자산 소유권 확인, 경영진 면담")),
        ]
    )


def sources(C: Ctx) -> None:
    D, L = C.D, C.L
    heading(C, 2)
    fs = C.m.wb["FS_Hist"]
    rce = sorted({str(fs.cell(6, j).value) for j in range(3, fs.max_column + 1)
                  if fs.cell(6, j).value and str(fs.cell(6, j).value).isdigit()})  # fmt: skip
    if C.psrc is None:
        price = "한국거래소 통계정보(평가기준일 값)"
    else:
        price = ("주가 미입력(" + PRICE_WAIT + ")") if C.wait else C.psrc
    rows = [
        [L("재무제표"), L("DART 정기보고서(접수번호 " + ", ".join(rce) + ")"), C.dk(C.bs, table=True)],
        [L("금리"), L("한국은행 ECOS 817Y002(국고채 5년 010200001 · 10년 010210000, 회사채 3년 AA- 010300000 · BBB- 010320000)"),
         C.dk(C.asof, table=True)],
        [L("시세(종가 · 20거래일 VWAP)"), L(price), C.dk(C.asof, table=True)],
        [L("베타 회귀 · 시가총액 백분위"), L("한국거래소 통계정보(평가기준일 집계)"), C.dk(C.asof, table=True)],
        [L("유사회사 재무"), L("DART 정기보고서"), C.dk(C.bs, table=True)],
        [L("외부평가의견서 관행"), L("KVI 외부평가의견서 집계(무위험수익률 만기 · 규모위험프리미엄 인용 · 스팩 합병 추정 달성률)"), "—"],
        [L("경영권 프리미엄"), L("경영권 프리미엄 통계(KIND 공시 집계, 510건)" if C.has("Block_q1") else WITHHELD), "—"],
        [L("엑셀 모델"), L(C.xlsx.name), C.dk(C.asof, table=True)],
    ]  # fmt: skip
    D.tbl([("자료", "t"), ("원천", "t"), ("기준일", "t")], rows, widths=[3.6, 10.6, 2.4],
          src="(출처: KVI 분석) 한국거래소 시세 원자료는 약관에 따라 보고서에 싣지 않고 평가기준일 값 · 집계값만 사용하였습니다.")  # fmt: skip


# ---------------------------------------------------------------- Ⅳ 평가대상회사의 개요 (item 6)
EMOJI = re.compile(r"\s*[✅🔸⚠️]+️?")


class _Hist:
    """FS_Hist: the last five fiscal years, the half-year column of the balance-sheet date, rows by label."""

    def __init__(self, C: Ctx):
        self.C = C
        ws = C.m.wb["FS_Hist"]
        self.ws = ws
        fy = [(c, _year(ws.cell(5, c).value)) for c in range(3, ws.max_column + 1)]
        self.fy = [(c, y) for c, y in fy if y][-5:]
        tag = f"1H{C.bs[2:4]}A" if C.bs[5:7] == "06" else None
        self.half = next((c for c in range(3, ws.max_column + 1) if tag and str(ws.cell(5, c).value) == tag), None)

    def row(self, key: str) -> int | None:
        """The row of an FS_Hist account key (revenue, operating_income, dna, capex_ppe, total_debt …), by its defined
        name RowFs_<key> (KVI2 W2a item 3)."""
        return _name_row(self.C.m, f"RowFs_{key}", range(7, 32))

    def get(self, r: int, c: int):
        return self.C.cell("FS_Hist", r, c)


def _ratio_rows(C: Ctx) -> tuple[dict, dict]:
    """The Forecast 「기초 비율」 table: {year: column} from its head row (2023A ...) and {key: row} for the rows the report
    reads (capex · dna · dio · nopat), by defined name inside the table's window (KVI2 W2a item 3: not by label text)."""
    ws = C.m.wb["Forecast"]
    for r in range(3, 40):
        heads = {c: str(ws.cell(r, c).value or "") for c in range(3, 9)}
        yrs = {int(h[:4]): c for c, h in heads.items() if re.fullmatch(r"20\d\dA", h)}
        if len(yrs) >= 2:
            win = range(r + 1, r + 14)
            labs = {k: _name_row(C.m, nm, win) for k, nm in RATIO_NAMES.items()}
            return yrs, {k: v for k, v in labs.items() if v}
    return {}, {}


RATIO_NAMES = {"capex": "CapexRatio", "dna": "DnaRatio", "dio": "DIO", "nopat": "RowRatio_nopat"}


def _margin_cells(C: Ctx) -> dict:
    """{year: (value, address)} of the Forecast row 「영업이익률 FY2021~2025」 (auto drafts), found by its defined name."""
    r = _name_row(C.m, "RowFc_margin_hist", range(20, 45))
    if not r:
        return {}
    mt = re.search(r"FY(\d{4})~(\d{4})", str(C.m.wb["Forecast"].cell(r, 1).value))
    if not mt:
        return {}
    yrs = list(range(int(mt.group(1)), int(mt.group(2)) + 1))
    out = {}
    for k, y in enumerate(yrs):
        cell = C.cell("Forecast", r, 3 + k)
        if _num(cell[0]):
            out[y] = cell
    return out


def _peer_ltm(C: Ctx, key: str):
    """The Peers 「대상 LTM 지표」 value of revenue / op, by its defined name PeerLtm_<key> (KVI2 W2a item 3)."""
    r = _name_row(C.m, f"PeerLtm_{key}", range(4, 14))
    if r:
        cell = C.cell("Peers", r, 3)
        return cell if _num(cell[0]) else None
    return None


def company(C: Ctx) -> None:
    D, L = C.D, C.L
    heading(C, 3)
    section(C, 3, 1)
    facts = ((C.cfg.get("draft_meta") or {}).get("facts")) or {}
    rows = [("회사명 · 종목코드", L(f"{C.name} ({C.market} {C.code})"))]
    if C.tgt.get("induty_code"):
        rows.append(("업종", L(f"한국표준산업분류 {C.tgt['induty_code']}")))
    acc = facts.get("acc_mt")
    rows.append(("결산월 · 재무 기준", L((f"{acc}월 · " if acc else "") + f"{C.basis}재무제표")))
    if C.has("CommonIssued"):
        sh = C.f("보통주 {a}주 · 우선주 {b}주 · 자기주식 보통주 {c}주 · 우선주 {d}주", a=C.n("CommonIssued", "int"),
                 b=C.n("PrefIssued", "int"), c=C.n("CommonTreasury", "int"), d=C.n("PrefTreasury", "int"))  # fmt: skip
        rows.append((C.L(f"주식 수 ({date_ko(C.bs, table=True)})"), sh))
    more, rcepts = fact_rows(C)
    rows += more
    rows.append(("주요 사업", L("사업보고서 「사업의 내용」 참조")))
    D.kv(rows)
    src_under(C, C.L(f"(출처: DART 사업보고서 · {C.kind}" + (", 접수번호 " + ", ".join(rcepts) if rcepts else "") + ")"))

    section(C, 3, 2)
    history(C)
    section(C, 3, 3)
    recent_shares(C)


def rating_sentence(rating: str, source: str) -> str:
    """RP1F: a hand-written rating note of a config (JW: 「나이스신용평가 2026-04-27 기업신용평가(반기보고서 …). 이전 BBB+(한신평
    2025-04)」) as a report sentence - receipt number named, short names and dates written out."""
    src = source.replace("한신평", "한국신용평가")
    src = re.sub(r"(\d{4})-(\d{2})-(\d{2})", lambda m: f"{m[1]}년 {int(m[2])}월 {int(m[3])}일", src)
    src = re.sub(r"(\d{4})-(\d{2})(?!\d)", lambda m: f"{m[1]}년 {int(m[2])}월", src)
    src = re.sub(r"\((반기보고서|사업보고서|분기보고서) (\d{14})\)", r", \1 접수번호 \2", src)
    main, _, prev = src.partition(". 이전 ")
    out = f"신용등급은 {rating}({main.strip().rstrip('.')})"
    if prev:
        grade, _, where = prev.strip().rstrip(".").partition("(")
        out += f"이며, 이전 등급은 {grade.strip()}" + (f"({where}" if where else "")
    return out + "입니다."


def fact_rows(C: Ctx) -> tuple[list, list[str]]:
    """RP1F item 2: the facts no other chapter has, as rows of the 일반 사항 table read from structured values (the
    company config) - 보고부문 and 상장 종속회사; the receipt numbers go to the source line. Facts written elsewhere
    (preferred shares Ⅵ-8 · Ⅹ, credit rating and cost of debt Ⅵ-6, filings after the balance-sheet date Ⅳ-3, peers Ⅵ-6)
    are not repeated. RF (its own hand-built model): its two segments and its listed subsidiary from the RF config."""
    L = C.L
    if C.cap:
        sub = C.cfg["nci"]["subsidiary"]
        rows = [
            ("보고부문", L(f"2개 부문 — 모회사(패키지 사업) · 종속회사 {sub['name']}")),
            ("상장 종속회사", C.f("{n} (KOSDAQ 474610) — 모회사 지분율 {s}, 위임 포함 의결권 {v}로 사실상 지배하여 연결",
                                n=L(sub["name"]), s=C.n("Stake", "pct1"),
                                v=C.R.num(sub["voting_with_proxy"], "pct1", "config:nci.subsidiary.voting_with_proxy",
                                          "config"))),
        ]  # fmt: skip
        return rows, [L("20260814001631")]
    st = C.cfg.get("structure") or {}
    segs = [x.get("name") for x in st.get("segments") or []]
    if len(segs) <= 1:
        seg = "단일 부문" + (f"({segs[0]})" if segs and segs[0] not in (None, "전체") else "")
    else:
        seg = f"{len(segs)}개 부문 — " + " · ".join(str(x) for x in segs)
    listed = [x for x in st.get("subsidiaries") or [] if x.get("listed")]
    names = [f"{x['name']}({x['stock_code']})" if x.get("stock_code") else str(x["name"]) for x in listed]
    # the scope list repeats the same companies as 「name(code, 지분 …)」: one entry per company (stock code or name)
    have = " ".join(names)
    for x in st.get("listed_subs_in_scope") or []:
        t = str(x.get("name", x) if isinstance(x, dict) else x)
        code = re.search(r"(?<!\d)\d{6}(?!\d)", t)
        if (code.group(0) if code else t.split("(")[0]) not in have:
            names.append(t)
            have += " " + t
    if not names and st.get("listed_subsidiary") and isinstance(st.get("subsidiary"), dict):
        names = [str(st["subsidiary"].get("name") or st["subsidiary"].get("stock_code"))]
    rows = [("보고부문", L(seg)), ("상장 종속회사", L(" · ".join(names) if names else "없음"))]
    guard = (((C.cfg.get("draft_meta") or {}).get("facts")) or {}).get("structure_guard") or {}
    rc = str(guard.get("scope_rcept") or "")
    return rows, ([L(rc)] if rc.isdigit() else [])


def history(C: Ctx) -> None:
    D, L = C.D, C.L
    H = _Hist(C)
    yrs, labs = _ratio_rows(C)
    margins = _margin_cells(C)
    ltm_rev, ltm_op = _peer_ltm(C, "revenue"), _peer_ltm(C, "op")
    D.p(L(f"평가대상회사의 최근 5개 사업연도 {C.basis} 기준 주요 재무지표는 다음과 같습니다."))
    rows = []

    def line(label, r, fmt="mn", ltm=None, role=None):
        if not r:
            return None
        cells = [H.get(r, c) for c, _ in H.fy]
        if not any(_num(x[0]) for x in cells):
            return None
        row = Row([L(label)] + [C.c(x, fmt) for x in cells] + [C.c(ltm, fmt) if ltm else "—"], role=role)
        rows.append(row)
        return cells

    rev = line("매출액", H.row("revenue"), ltm=ltm_rev, role="sub")
    line("영업이익", H.row("operating_income"), ltm=ltm_op, role="sub")
    if margins and all(y in margins for _, y in H.fy):
        rows.append(Row([L("영업이익률")] + [C.c(margins[y], "pct1") for _, y in H.fy] + ["—"], role="indent"))
    for label, key, fmt in (("CAPEX ÷ 매출액", "capex", "pct1"), ("감가상각비 ÷ 매출액", "dna", "pct1"),
                            ("재고자산 회전일수", "dio", "day0")):  # fmt: skip
        r = labs.get(key)
        if r and yrs:
            vals = [C.c(C.cell("Forecast", r, yrs[y]), fmt) if y in yrs else "—" for _, y in H.fy]
            rows.append(Row([L(label)] + vals + ["—"]))
    debt_r = H.row("total_debt")
    debt = line("이자부부채", debt_r, ltm=H.get(debt_r, H.half) if debt_r and H.half else None)
    lease_r = H.row("lease_liabilities")
    line("리스부채", lease_r, ltm=H.get(lease_r, H.half) if lease_r and H.half else None)
    heads = [("구분", "t")] + [(L(f"{y}년"), "n") for _, y in H.fy] + [(L(f"LTM ({date_ko(C.bs, table=True)[:7]})"), "n")]
    D.tbl(heads, rows, unit="백만원", widths=[3.4] + [2.1] * len(H.fy) + [2.7], actual=(len(H.fy) + 1,),
          src=C.L(f"(출처: DART 사업보고서 · {C.kind}({C.basis}), KVI 분석)"))  # fmt: skip
    for head, text in history_points(C, H, rev, debt, yrs, labs, margins):
        D.b(text, head=head)


def history_points(C, H, rev, debt, yrs, labs, margins) -> list[tuple[str, str]]:
    """Ⅳ-2 three lines (config/rp1.yaml IV_history)."""
    L, out = C.L, []
    if rev:
        nums = [x for x in rev if _num(x[0])]
        lo, hi = min(nums, key=lambda x: x[0]), max(nums, key=lambda x: x[0])
        vals = [x[0] for x in rev]
        k = 0
        for i in range(len(vals) - 1, 0, -1):
            if _num(vals[i]) and _num(vals[i - 1]) and vals[i] < vals[i - 1]:
                k += 1
            else:
                break
        tail = L(f"였으며, {H.fy[len(vals) - k][1]}년 이후 {k}년 연속 감소하였습니다.") if k >= 2 else L("였습니다.")
        out.append(("매출액", C.f("최근 5년 매출액은 {lo} ~ {hi}백만원 범위", lo=C.c(lo, "mn"), hi=C.c(hi, "mn")) + tail))
    if margins and C.has("PeerMarginV2") and _num(C.v("PeerMarginV2")):
        ms = [margins[y] for _, y in H.fy if y in margins]
        lo, hi = min(ms, key=lambda x: x[0]), max(ms, key=lambda x: x[0])
        peer = C.v("PeerMarginV2")
        word = "보다 높은 수준입니다." if lo[0] > peer else ("보다 낮은 수준입니다." if hi[0] < peer else " 전후 수준입니다.")
        # KVI2 R6-2c3: rates in a sentence the sentence way (「−13.9%」, not the table bracket)
        out.append(("영업이익률", C.f("영업이익률은 {lo} ~ {hi} 범위로, 유사회사 중앙값({p})" + word, lo=C.c(lo, "pct_s"),
                                     hi=C.c(hi, "pct_s"), p=C.n("PeerMarginV2", "pct_s"))))  # fmt: skip
    big = []
    r = labs.get("capex")  # KVI2 W2a item 3: by key (defined name CapexRatio), not the label text
    if r:
        big = [y for y, c in sorted(yrs.items()) if _num(C.cell("Forecast", r, c)[0]) and C.cell("Forecast", r, c)[0] >= 0.2]
    jump = None
    if debt:
        for i in range(1, len(debt)):
            a, b = debt[i - 1][0], debt[i][0]
            if _num(a) and _num(b) and a > 0 and b > 2 * a:
                jump = (H.fy[i][1], debt[i])
    if big or jump:
        text = (
            C.f(
                "{y}에 CAPEX가 매출액의 20% 이상 집행되었" + ("고" if jump else "습니다."), y=L(" · ".join(f"{y}년" for y in big))
            )
            if big
            else ""
        )  # fmt: skip (RP1F: no sentence ends on 「~고.」)
        if jump:
            text += (", " if text else "") + C.f("{y}년" + ("에는" if text else "에") + " 이자부부채가 {d}백만원으로 늘었습니다.",
                                                 y=L(str(jump[0])), d=C.c(jump[1], "mn"))  # fmt: skip
        out.append(("대규모 투자 및 이자부부채 증가" if big and jump else "대규모 투자 연도" if big else "이자부부채 증가", text))
    return out


def recent_shares(C: Ctx) -> None:
    D, L = C.D, C.L
    rows = []
    issue = [r for r in C.other if "증권" in str(r[1][0]) or "발행" in str(r[0][0])]
    if issue:
        for r in issue:
            rows.append([L("희석증권 · 유상증자 · 사채"), L(f"{r[1][0]} — {r[2][0]}"), L("DART 공시 목록")])
    else:
        rows.append([L("희석증권 · 유상증자 · 사채"), L("검토 범위 밖(확인하지 않음)"), "—"])
    for r in C.post:
        title, text = str(r[1][0]), str(r[2][0])
        if "건(제목만" in title + text:  # the engine's summary line repeats the rows above it
            continue
        mt = re.match(r"(20\d{2})(\d{2})(\d{2}) 접수번호 (\d{14})", text)  # RP1F: the receipt number -> source column
        if mt:
            text = date_ko(f"{mt[1]}-{mt[2]}-{mt[3]}") + " 접수" + text[mt.end() :]
        text = re.sub(
            r" — 재무상태표\(\d+/\d+\) 뒤 사건, 반영 여부 판단$",
            ". 재무상태표일 뒤 사건으로, 가치 반영 여부는 평가자가 판단합니다.",
            text,
        )
        rows.append([L("재무기준일 이후 공시"), L(f"{title} — {text}"), L(f"DART {mt[4]}" if mt else "DART 공시 목록")])
    if C.cap:  # RF: the 2026 share events (hand-built config; receipt numbers in the source column)
        rows.append([L("주식 발행 · 소각"), L("주주배정 유상증자 납입(2026-06-26) · 무상증자 1:1(신주 상장 2026-08-18) · "
                                           "자기주식 소각(2026-09-11)"), L("DART 20260710000266 · 20260908900177")])  # fmt: skip
    ev = (C.cfg.get("bridge") or {}).get("post_bs_event") if not (C.auto or C.cap) else None
    if ev:  # JW (hand-built config): the event without its amount (not an Excel cell), receipt number to the source column
        rc = re.search(r"\((\d{14})\)", ev)
        desc = re.sub(r"\s*[\d.,]+억(?:원)?|\(\d{14}\)", "", EMOJI.sub("", ev.split(":")[0])).strip()
        rows.append([L("재무기준일 이후 공시"), L(desc + " — 재무상태표일 뒤 사건으로, 가치에는 반영하지 않았습니다."),
                     L(f"DART {rc[1]}" if rc else "DART 공시 목록")])  # fmt: skip
    evs = (C.cfg.get("report") or {}).get("events") or []  # P7-U1: disclosure reviews of the work screen
    for e in evs:
        if e["mark"] != "해당 없음":
            rows.append([L("공시 검토(작업 화면)"), L(f"{e['date']} {e['title']} — 가치 영향 {e['tags']} · {e['mark']}"),
                         L(f"DART {e['rcept_no']}")])  # fmt: skip
    if evs:
        na = sum(1 for e in evs if e["mark"] == "해당 없음")
        rows.append(
            [L("공시 검토(작업 화면)"), L(f"검토 {len(evs)}건 중 해당 없음 {na}건. 가치는 다시 계산하지 않았습니다"), "—"]
        )
    rows.append([L("재무기준일 이전 2년간 지분 거래"), L("검토 범위 밖(확인하지 않음)"), "—"])
    D.tbl([("구분", "t"), ("검토 결과", "t"), ("출처", "t")], rows, widths=[3.8, 9.6, 3.2])


# ---------------------------------------------------------------- Ⅴ 평가방법 (item 7)
def methods(C: Ctx) -> None:
    D, L = C.D, C.L
    heading(C, 4)
    section(C, 4, 1)
    D.p(L("평가대상회사는 계속기업으로서 영업현금흐름을 창출하고 있어, 미래 현금흐름을 직접 반영하는 현금흐름할인법을 주된 평가방법으로 "
          "적용하였습니다. 유사회사 배수에 의한 상대가치는 결과의 교차 검토에 사용하였습니다. 평가방법별 역할과 적용 방식은 다음과 "
          "같습니다."))  # fmt: skip
    fc = C.fc
    period = C.f("주된 평가방법. 추정기간 {a} ~ {b}년, 수렴 구간 {c} ~ {d}년, 영구현금흐름", a=L(D.w(fc.head(fc.explicit[0]))),
                 b=C.n("ExplicitEnd", "year"), c=L(fc.head(fc.fade[0])[:4]) if fc.fade else "—",
                 d=L(fc.head(fc.fade[-1])[:4]) if fc.fade else "—")  # fmt: skip
    rows = [Row([L("현금흐름할인법"), period, C.c(C.base_ps(), "won")], role="result")]
    if "EV/EBITDA" in C.ps:
        rows.append(Row([L("상대가치 (유사회사 배수)"), L("교차 검토. EV/EBITDA를 중심으로, EV/Sales · PER · PBR은 참고"),
                         C.c(C.ps["EV/EBITDA"][8], "won")]))  # fmt: skip
    rows.append(
        Row([L("순자산가치 (장부)"), L("참고. 지배주주지분 장부금액 ÷ 유통주식수(재평가 없음)"), C.n("NavPerShare", "won")])
    )
    D.tbl([("평가방법", "t"), ("역할 · 적용 방식", "t"), ("1주당 가치", "n")], rows, widths=[3.8, 10.2, 2.6], note_cols=(1,))
    D.p(L("평가방법의 채택 여부와 가중치는 평가자가 판단합니다(별첨 4-①)."))
    section(C, 4, 2)
    D.b(L("배당정책 · 배당성향에 대한 검토가 필요한 방법으로, 본 평가에서는 산정하지 않았으며 채택 여부는 평가자 판단 항목으로 남겼습니다."),
        head="배당할인법")  # fmt: skip
    D.b(L("자산 재평가 자료가 없어 장부 순자산가치를 참고로만 제시하였습니다."), head="자산 접근법(재평가 순자산)")
    if C.wait:
        D.b(L("주가 미입력: 평가대상회사의 시장가격은 비교 기준으로 사용하지 않았으며, 시장가격이 필요한 값(경영권 거래 1주당 가격 · "
              "시장가격이 전제하는 가정)은 「시세 입력 필요」로 표시하였습니다."), head="시장가격")  # fmt: skip
    elif C.psrc is None:
        D.b(C.f("한국거래소 통계정보의 평가기준일 종가 {c} · 20거래일 VWAP {v}은 비교 기준으로만 사용하였습니다.",
                c=C.n("Close", "won"), v=C.n("VWAP20", "won")), head="시장가격")  # fmt: skip
    else:
        D.b(C.f("사용자가 입력한 시세(종가 {c} · 20거래일 VWAP {v}{d})는 비교 기준으로만 사용하였습니다.", c=C.n("Close", "won"),
                v=C.n("VWAP20", "won"), d=L(f", 시세 날짜 {C.pdate}") if C.pdate else ""), head="시장가격")  # fmt: skip
    section(C, 4, 3)
    D.p(L("경영권 프리미엄과 시장성 할인(DLOM)은 적용하지 않았으며, 적용 여부는 평가자 판단 항목입니다(별첨 4-④). 경영권 거래 프리미엄 통계는 "
          "참고로만 제시합니다."))  # fmt: skip
    block(C)
    section(C, 4, 4)
    half = "검토 · 미감사" if C.kind != "사업보고서" else "감사"
    D.b(C.f("평가기준일은 {a}이며, 재무 정보는 {b} {k}({basis}, {h})를 사용하였습니다. 현금성자산 · 비영업자산 · 이자부부채 · 비지배지분은 "
            "{b} 장부금액이며, 영업가치만 평가기준일까지 이월하였습니다.", a=C.dk(C.asof), b=C.dk(C.bs), k=L(C.kind),
            basis=L(C.basis), h=L(half)), head="평가기준일 및 재무 기준")  # fmt: skip
    D.b(L("평가대상회사가 현재의 사업을 계속 영위한다고 가정하였습니다."), head="계속기업 가정")


def block(C: Ctx) -> None:
    """Ⅴ-3: the control premium DB rule and the block prices (reference, old 5.3)."""
    D, L = C.D, C.L
    if not C.has("Block_q1"):
        D.note(L(WITHHELD + "."))
        return
    text = C.f("경영권 프리미엄 통계(KIND 공시 집계, 510건)는 {m} 적용하였습니다({r}). ", m=J(L(prem_method(C.v("PremMethod"))), "을"),
               r=L(prem_reason(C.v("PremReason"))))  # fmt: skip
    text += C.f("평가기준일 시가총액 백분위는 {p}입니다"
                + ".", p=C.n("Prem_Pct", "days"))  # fmt: skip
    if C.wait:
        text += L(" 20거래일 VWAP와 블록 1주당 가격은 " + PRICE_WAIT + "합니다.")
    else:
        text += C.f(" 20거래일 VWAP는 {v}입니다.", v=C.n("VWAP20", "won"))
    D.p(text)
    if not C.wait:
        D.tbl([("분위", "t"), ("프리미엄", "n"), ("블록 1주당 가격", "n")],
              [[L(q), C.n(f"PremQ{i + 1}", "pct1"), C.n(f"Block_q{i + 1}", "num0")]
               for i, q in enumerate(("1사분위", "중앙값", "3사분위"))],
              unit="원", widths=[4.0, 3.0, 3.6],
              src="(출처: 경영권 프리미엄 통계(KIND 공시 집계)) 관찰된 경영권 거래 프리미엄(시너지 · 과다지급 포함)이며, 지분 전체 가치에 "
                  "곱하지 않습니다(별첨 4-④).")  # fmt: skip


# ---------------------------------------------------------------- Ⅵ-1 ~ 4 추정의 기초 (item 8)
def _period(C: Ctx, c: int) -> str:
    """A Forecast period head in report words (2H26E -> 2026년 하반기, 2027E -> 2027년), registered."""
    return C.L(C.D.w(C.L(C.fc.head(c)), cell=True))


def _fy(C: Ctx, c: int) -> str:
    return C.L(C.fc.head(c)[:4])


def _growth_path(C: Ctx):
    """(first growth cell, first year whose growth equals GEff or None)."""
    fc = C.fc
    r = fc.row("g")
    if not r or not C.has("GEff"):
        return None, None
    first = fc.get(r, fc.explicit[0])
    g = C.v("GEff")
    reach = next((c for c in fc.explicit if _num(fc.get(r, c)[0]) and abs(fc.get(r, c)[0] - g) < 1e-9), None)
    return first, reach


def dcf_basis(C: Ctx) -> None:
    D, L, fc = C.D, C.L, C.fc
    heading(C, 5)
    section(C, 5, 1)
    text = C.f("추정기간은 {a}부터 {b}년까지입니다", a=_period(C, fc.explicit[0]), b=C.n("ExplicitEnd", "year"))
    if fc.fade:
        text += C.f(". 이후 {c} ~ {d}년을 수렴 구간으로 하여 매출액 성장률을 영구성장률로 유지하고 재투자율을 영구성장률 ÷ "
                    "신규투자수익률로 맞추었으며, {e}년 이후는 영구성장률 {g}의 영구현금흐름을 적용하였습니다",
                    c=_fy(C, fc.fade[0]), d=_fy(C, fc.fade[-1]), e=L(str(int(fc.head(fc.fade[-1])[:4]) + 1)),
                    g=C.n("GEff", "pct1"))  # fmt: skip
    else:
        text += C.f(". 이후는 영구성장률 {g}의 영구현금흐름을 적용하였습니다", g=C.n("GEff", "pct1"))
    D.p(
        text
        + L(". 현금흐름은 각 기간의 중간 시점에 발생한다고 보아 연중 할인하였으며, 평가대상회사는 계속기업으로 가정하였습니다.")
    )

    section(C, 5, 2)
    first, reach = _growth_path(C)
    if C.cap:
        D.p(L("모회사 매출액은 사용자가 확정한 시나리오의 2026년 매출액과 연도별 성장률을 적용하였습니다. 증권사 열은 "
              "증권사 추정치에서 종속회사 단순 가정을 뺀 파생값으로 참고용입니다."))  # fmt: skip
    elif first and _recent_a(C) and len(fc.explicit) > 1 and C.has("G0_Sel"):
        # KVI2 R6-2c3 rule A: the rest of the base year on its own (reported half-year growth and the start growth), then the
        # path from the start growth. 「조정(상승)」 or 「체감」 by the start growth - the first row's growth is the whole
        # year's (reported half + the rest), not the start of the path
        raw = C.v("H1Rev") / C.v("H1RevPrev") - 1 if _num(C.v("H1Rev")) and _num(C.v("H1RevPrev")) and C.v("H1RevPrev") else None
        cut = raw is not None and abs(raw - C.v("H1Growth")) > 1e-9
        yr = fc.get(fc.row("year"), fc.explicit[0])  # the base year as a cell (the head of this column reads 「2H26E」)
        half = C.f("{y}년 상반기", y=C.c(yr, "year"))
        text = C.f(
            "{a} 매출액은 전년 같은 기간 매출액에 {h} 증가율"
            + (("({lo} ~ +{hi} 범위로 제한한 {y})" if C.v("RecentClipHi") > 0 else "({lo} ~ {hi} 범위로 제한한 {y})") if cut else "({y})")
            + "과 출발 성장률({g0})의 평균을 적용하였습니다. 이에 따른 {fy}년 연간 매출액 성장률은 {g1}입니다. {n}년부터는 출발 성장률에서",
            a=_period(C, fc.explicit[0]), h=half, y=C.n("H1Growth", "pct_s"), g0=C.n("G0_Sel", "pct_s"),
            lo=C.n("RecentClipLo", "pct0_s") if cut else "", hi=C.n("RecentClipHi", "pct0_s") if cut else "",
            fy=C.c(yr, "year"), g1=C.c(first, "pct_s"), n=_fy(C, fc.explicit[1]),
        )  # fmt: skip
        up = C.v("G0_Sel") < C.v("GEff")
        if reach:
            text += C.f(
                " {y}년에 영구성장률({g}) 수준에 도달하도록 직선으로 " + ("조정(상승)하였습니다." if up else "체감시켰습니다."),
                y=_fy(C, reach), g=C.n("GEff", "pct1"),
            )  # fmt: skip
        else:
            text += L(" 추정기간 동안 영구성장률 쪽으로 " + ("조정(상승)하였습니다." if up else "체감시켰습니다."))
        if C.has("PlanHistCAGR"):
            text += C.f(" " + _cagr_word(C)[0] + "은 {h}입니다.", h=C.n("PlanHistCAGR", "pct_s"))
        D.p(text)
    elif first:
        text = C.f("매출액은 {a} 성장률 {g0}에서 출발하여", a=_period(C, fc.explicit[0]), g0=C.c(first, "pct1"))
        # RP1F review: a path that rises to the perpetual growth rate is 「조정(상승)」, not 「체감」
        up = _num(first[0]) and first[0] < C.v("GEff")
        if reach:
            text += C.f(
                " {y}년에 영구성장률({g}) 수준에 도달하도록 직선으로 " + ("조정(상승)하였습니다." if up else "체감시켰습니다."),
                y=_fy(C, reach), g=C.n("GEff", "pct1"),
            )  # fmt: skip
        else:
            text += L(" 추정기간 동안 영구성장률 쪽으로 " + ("조정(상승)하였습니다." if up else "체감시켰습니다."))
        if C.has("PlanHistCAGR"):
            text += C.f(" " + _cagr_word(C)[0] + "은 {h}입니다.", h=C.n("PlanHistCAGR", "pct_s"))
        D.p(text)
    scenario_table(C)
    plan_reference(C)

    section(C, 5, 3)
    if C.has("M0V2") and C.has("PeerMarginV2") and C.has("ConvShare"):
        # KVI2 R6-2c3: what M0V2 is (5-year median · confirmed by a person · the loss path's last-12-month margin), then the
        # recent results (rule B) when they are in the model - the first-period margin is the one the table uses
        share = "ConvShareOverride" if C.has("ConvShareOverride") else "ConvShare"
        kind = _m0_word(C)[0]
        if kind == "최근 12개월":
            D.p(C.f("영업이익률은 최근 12개월 영업이익률 {m0}를 첫 값으로 하여, {end}년까지 유사회사 영업이익률 중앙값({peer}) 쪽으로 "
                    "차이의 {s}만큼 이동({d})하도록 가정하였습니다(적자 경로). 수렴 구간과 영구현금흐름에는 이동 후의 이익률을 적용하였습니다.",
                    m0=C.n("M0V2", "pct_s"), end=C.n("ExplicitEnd", "year"), peer=C.n("PeerMarginV2", "pct1"),
                    s=C.n(share, "pct0"), d=C.n("MarginConvAmt", "pp1")))  # fmt: skip
        else:
            if _recent_b(C) and _num(C.v("PlanFirstMargin")):
                D.p(C.f("영업이익률은 최근 12개월 {l}와 정상 영업이익률 {m0}의 차이를 {w} 반영한 {fm}에서 시작하여, {e}년까지 정상 영업이익률 "
                        "경로로 옮겨 가는 것으로 가정하였습니다.", l=C.n("LtmMargin", "pct_s"), m0=C.n("M0V2", "pct_s"),
                        w=C.n("RecentWeightSel", "pct0"), fm=C.n("PlanFirstMargin", "pct_s"), e=C.n("RecentEnd", "year")))  # fmt: skip
            elif C.has("RecentWeightSel") and C.has("LtmMargin"):  # a person set the weight to 0
                D.p(C.f("최근 실적 반영 비율을 {w}로 확정하여, 최근 12개월 영업이익률({l})은 추정에 반영하지 않았습니다.",
                        w=C.n("RecentWeightSel", "pct0"), l=C.n("LtmMargin", "pct_s")))  # fmt: skip
            src = "평가자가 확정한 {m0}이며" if kind == "평가자 확정값" else "최근 5년 영업이익률 중앙값 {m0}이며"
            D.p(C.f("정상 영업이익률은 " + src + ", {end}년까지 유사회사 영업이익률 중앙값({peer}) 쪽으로 "
                    "차이의 {s}만큼 이동({d})하도록 가정하였습니다. 수렴 구간과 영구현금흐름에는 이동 후의 이익률을 적용하였습니다.",
                    m0=C.n("M0V2", "pct1"), end=C.n("ExplicitEnd", "year"), peer=C.n("PeerMarginV2", "pct1"),
                    s=C.n(share, "pct0"), d=C.n("MarginConvAmt", "pp1")))  # fmt: skip
    elif C.cap:
        D.p(L("모회사 정상 영업이익률은 사용자가 확정한 시나리오의 값을 적용하였습니다."))
    elif C.has("HistMargin"):
        D.p(C.f("정상 영업이익률은 최근 3년 평균 영업이익률 {m}를 적용하였습니다.", m=C.n("HistMargin", "pct1")))
    cand = C.rows_of("DiagCandTable")
    if cand and not C.cap:
        D.p(L("정상 영업이익률 후보별 1주당 가치는 다음과 같습니다(참고로 표시하며, 기본값은 바꾸지 않았습니다)."))
        rows = []
        for r in cand:
            base = _num(r[3][0]) and abs(r[3][0]) < 0.5
            rows.append(
                Row(
                    [L(r[0][0]), C.c(r[1], "pct1"), C.c(r[2], "num0"), L("—") if base else C.c(r[3], "num0")],
                    role="result" if base else None,
                )
            )  # fmt: skip (RP1F item 9: the base row's difference 「—」)
        D.tbl([("후보", "t"), ("영업이익률", "n"), ("1주당 가치", "n"), ("기본 대비", "n")], rows, unit="원",
              widths=[9.4, 2.4, 2.4, 2.4], src="(출처: KVI 분석) 굵은 줄이 기본값입니다.")  # fmt: skip
    conv = next(  # KVI2 R6-2c3: 「최근 실적 반영 비율」 is in the same category - the convergence-share row only
        (r for r in C.rank if str(r[1][0]).strip() == "이익률 수렴" and "수렴 비율" in str(r[2][0]) and "100%" in str(r[3][0])),
        None,
    )
    if conv:
        # a % change against a base of 0 or less turns its sign around: the % is shown only when both go the same way
        same = _num(conv[5][0]) and _num(conv[6][0]) and (conv[5][0] < 0) == (conv[6][0] < 0)
        D.p(C.f("(참고) 유사회사 이익률 쪽으로의 수렴 비율을 100%로 하면 1주당 가치가 {d}(" + ("기본 대비 {r}, " if same else "") + "별첨 2).",
                d=C.c(conv[5], "dwon_v"), r=C.c(conv[6], "dpct") if same else ""), size=8.5)  # fmt: skip
    D.p(L("과거 이익에 대한 정상화 조정은 하지 않았으며, 필요 여부는 평가자가 판단합니다(별첨 4-②)."))

    section(C, 5, 4)
    D.p(L("감가상각비 · CAPEX · 순운전자본 및 법인세의 추정 가정은 다음과 같습니다."))
    rows = []
    yrs, _ = _ratio_rows(C)
    span = L(f"{min(yrs)} ~ {max(yrs)}년") if yrs else L("최근 3년")
    if C.cap and C.has("LifeM") and C.has("LifeB"):
        rows.append([L("감가상각비"), L("기존 자산 + 유지 CAPEX 상각 + 신규 공장 상각"),
                     C.f("기존 자산은 2025년 수준, 유지 CAPEX는 {a}년, 신규 공장(건물)은 {b}년 정액 상각", a=C.n("LifeM", "int"),
                         b=C.n("LifeB", "int"))])  # fmt: skip
    elif C.has("DnaRatio"):
        rows.append([L("감가상각비"), C.f("매출액의 {r}", r=C.n("DnaRatio", "pct1")),
                     C.f("{s} 평균 감가상각비 ÷ 매출액(재무제표 주석 값). 수렴 구간에서는 CAPEX와 함께 재투자액 하나로 계산합니다",
                         s=span)])  # fmt: skip
    if C.has("CapexRatio") and _Hist(C).row("capex_total"):  # KVI2 R6-2c2b-1 item 10: CAPEX with the ROU acquisitions
        rows.append([L("CAPEX"), C.f("매출액의 {r}", r=C.n("CapexRatio", "pct1")),
                     C.f("{s} 평균 CAPEX(유형 + 무형 + 사용권) ÷ 매출액. CAPEX에는 사용권자산 취득(새 리스 · 갱신)을 포함하며, "
                         "주석에서 취득액을 읽지 못한 해는 그해 사용권자산 상각비로 대신합니다. 수렴 구간은 세후영업이익 × 영구성장률 ÷ "
                         "신규투자수익률({k})을 재투자로 차감", s=span, k=C.n("RONIC", "pct1"))])  # fmt: skip
    elif C.has("CapexRatio"):
        rows.append([L("CAPEX"), C.f("매출액의 {r}", r=C.n("CapexRatio", "pct1")),
                     C.f("{s} 평균 CAPEX(유형 + 무형) ÷ 매출액. 수렴 구간은 세후영업이익 × 영구성장률 ÷ 신규투자수익률({k})을 "
                         "재투자로 차감", s=span, k=C.n("RONIC", "pct1"))])  # fmt: skip
    if C.has("DSO"):
        rows.append([L("순운전자본"), C.f("회전일수: 매출채권 {a} · 재고자산 {b} · 매입채무 {c}", a=C.n("DSO", "day0"),
                     b=C.n("DIO", "day0"), c=C.n("DPO", "day0")),
                     C.f("{s} 평균 회전일수. 기초 순운전자본 {n}백만원({d})", s=span, n=C.n("NWC_Open", "mn_s"),
                         d=C.dk(C.bs, table=True))])  # fmt: skip
    tax = tax_range(C)
    if tax and C.has("T_Corp"):  # KVI2 R6-2c2b-2b1: an automatic draft has one corporate tax rate
        t = C.n("T_Corp", "pct1")
        rows.append([L("법인세"), C.f("법인세율 {t}", t=t),
                     C.f("과세표준 구간의 한계세율(지방소득세 포함) {t}를 세후영업이익 · Levered Beta · 타인자본비용에 동일하게 적용"
                         "(손실 연도의 법인세는 0)", t=t)])  # fmt: skip
    elif tax:
        basis = L("회계연도 과세표준에 법인세 누진세율(지방소득세 포함)을 적용")
        if tax_differs(C, tax):
            basis += C.f(". 세후영업이익에는 {a}, 타인자본비용에는 {b}를 적용하여 두 세율이 다릅니다" + ("(추가 검토 항목)" if C.n_review else ""),
                         a=_tax_words(C, tax), b=C.n("T_Kd", "pct1"))  # fmt: skip
        rows.append([L("법인세"), C.f("실효세율 {t}", t=_tax_words(C, tax)), basis])
    if rows:
        D.tbl([("항목", "t"), ("가정", "t"), ("산정근거", "t")], rows, widths=[2.6, 5.0, 9.0],
              src=C.L(f"(출처: DART 사업보고서 · {C.kind}, KVI 분석)"))  # fmt: skip


def tax_range(C: Ctx):
    """(lowest, highest) effective tax rate cells of the explicit years (Forecast 「실효세율」 row) or None."""
    r = C.fc.row("tax_rate")
    if not r:
        return None
    cells = [C.fc.get(r, c) for c in C.fc.explicit if _num(C.fc.get(r, c)[0])]
    if not cells:
        return None
    return min(cells, key=lambda x: x[0]), max(cells, key=lambda x: x[0])


def _tax_words(C: Ctx, tax) -> str:
    a, b = C.c(tax[0], "pct1"), C.c(tax[1], "pct1")
    return a if a == b else C.f("{a} ~ {b}", a=a, b=b)


def tax_differs(C: Ctx, tax) -> bool:
    """VI_tax: the NOPAT tax rate (effective range, one decimal) does not hold the cost-of-debt tax rate."""
    if C.has("T_Corp"):  # one rate cell for all three uses
        return False
    if not tax or not C.has("T_Kd") or not _num(C.v("T_Kd")):
        return False
    t = round(C.v("T_Kd"), 3)
    return not (round(tax[0][0], 3) <= t <= round(tax[1][0], 3))


def scenario_table(C: Ctx) -> None:
    """The Inputs 「표 3」 scenario table (the shifts as %p; RF: the parent scenario in values)."""
    D, L, m = C.D, C.L, C.m
    sn = m.rng("ScenNames")[0]
    ws = m.wb["Inputs"]
    hr = int(re.sub(r"[A-Z]+", "", sn[0][1].split("!")[1]))
    rows = []
    for r in range(hr + 1, hr + 14):
        lab = m._cell("Inputs", ws.cell(r, 1))
        if not lab or str(lab).startswith("표 "):
            break
        if "지정" in str(lab):
            continue
        fmt = "mn" if "매출" in str(lab) and not C.cap or "FY2026 매출" in str(lab) else ("pp" if "이동" in str(lab) else "pct1")
        cells = []
        for j in range(len(sn)):
            v = ws.cell(r, 2 + j)
            cells.append(C.R.num(v.value, fmt, f"Inputs!{v.coordinate}") if _num(v.value) else L("(파생)"))
        rows.append([L(str(lab).split("(")[0].strip() if "이동(" in str(lab) else lab)] + cells)
    if not rows:
        return
    D.p(L("시나리오별 가정은 다음과 같습니다(Ⅷ ④)."))
    heads = [("항목", "t")] + [(L(v), "n") for v, _ in sn]
    D.tbl(heads, rows, widths=[8.6] + [2.0] * len(sn), src="(출처: KVI 분석)")


def plan_reference(C: Ctx) -> None:
    """Ⅵ-2 (참고): the forecast against the history (PlanCheck) and the achieved rates of SPAC-merger opinions (P5-B)."""
    D, L = C.D, C.L
    pc = C.rows_of("PlanCheck")
    if pc:
        small(C, "(참고) 과거 실적 대비 추정 비교")
        D.tbl([("구분", "t"), ("값", "n")],
              [[L(str(r[0][0]).strip()), C.c(r[2], "pp" if str(r[0][0]).strip().startswith("차이") else "pct1")] for r in pc],
              widths=[12.6, 2.4],
              src="(출처: KVI 분석) 차이는 사실로만 표시하였습니다.")  # fmt: skip
    ach = C.rows_of("P5bAchTable")
    cg = C.rows_of("P5bCagrTable")
    if not ach or not cg or not C.has("PlanBand"):
        return
    small(C, "(참고) 외부평가 추정의 실제 달성률")
    D.p(
        L(
            "스팩 합병 외부평가의견서 추정의 실제 달성률(실적 ÷ 추정)은 다음과 같으며, 표의 값은 중앙값 [1사분위, 3사분위] (건수)입니다."
        )
    )
    rows = []
    for acc in dict.fromkeys(r[0][0] for r in ach):
        cells = [r for r in ach if r[0][0] == acc]
        rows.append([L(acc)] + [C.c(r[3], "pct1") + " [" + C.c(r[4], "pct1") + ", " + C.c(r[5], "pct1") + "] ("
                                + C.c(r[2], "int") + ")" for r in cells])  # fmt: skip
    D.tbl([("계정", "t"), ("1차연도", "n"), ("2차연도", "n"), ("3차연도", "n")], rows, widths=[2.8, 4.6, 4.6, 4.6])
    D.tbl(
        [("추정 매출 CAGR 구간", "t"), ("CAGR 범위", "n"), ("거래 수", "n"), ("1차연도", "n"), ("2차연도", "n"),
         ("3차연도", "n")],
        [[L(r[0][0]), C.c(r[1], "pct1") + " ~ " + C.c(r[2], "pct1"), C.c(r[3], "int"), C.c(r[4], "pct1"), C.c(r[6], "pct1"),
          C.c(r[8], "pct1")] for r in cg],
        widths=[3.8, 3.4, 1.8, 2.4, 2.4, 2.4],
        src="(출처: KVI 외부평가의견서 집계) 달성률은 추정이 분모라 높은 추정일수록 낮게 나오는 기계적 성분이 있어 "
            "추정을 조정하는 데에는 사용하지 않았습니다.",
    )  # fmt: skip
    band = int(C.v("PlanBand"))
    lab = str(cg[band - 1][0][0])
    lab = (lab[:-1] + ", " + str(C.v("PlanBandRange")) + ")") if lab.endswith(")") else f"{lab}({C.v('PlanBandRange')})"
    D.p(C.f("기본 시나리오의 추정 매출 CAGR {a}는 {b}에 속하며, 그 구간의 매출 달성률 중앙값은 1차 {h1}, 2차 {h2}, "
            "3차 {h3}입니다.", a=C.n("PlanFcCAGR5", "pct1"), b=L(lab),
            h1=C.n("PlanBandH1", "pct1"), h2=C.n("PlanBandH2", "pct1"), h3=C.n("PlanBandH3", "pct1")))  # fmt: skip


# ---------------------------------------------------------------- Ⅵ-5 추정손익 및 잉여현금흐름 (item 9)
FC_ROWS = [  # (report label, Forecast row key, role, FS_Hist account key for the actual years or None, ratio-table key)
    # KVI2 W2a item 3: keys (defined names RowFc_* / RowFs_* / ratio names), not the Excel label texts
    ("매출액", "rev", "sub", "revenue", None),
    ("매출액 성장률", "g", "indent", None, None),
    ("영업이익", "ebit", "sub", "operating_income", None),
    ("(−) 법인세", "tax", None, None, None),
    ("세후영업이익", "nopat", "sub", None, "nopat"),
    ("(+) 감가상각비", "dna", None, "dna", None),
    ("(−) CAPEX", "capex", None, "capex_ppe", None),
    ("(−) 순운전자본 증가", "dnwc", None, None, None),
    ("(−) 재투자(수렴 구간)", "reinv", None, None, None),
    ("잉여현금흐름", "fcff", "sub", None, None),
]


def _dcf_row(C: Ctx, key: str) -> int | None:
    """The DCF period row of a key (df · pv), by its defined name RowDcf_<key> (KVI2 W2a item 3)."""
    return _name_row(C.m, f"RowDcf_{key}", range(4, 20))


def dcf_table(C: Ctx) -> None:
    D, L, fc = C.D, C.L, C.fc
    section(C, 5, 5)
    H = _Hist(C)
    acts = H.fy[-2:]
    yrs, labs = _ratio_rows(C)
    fmt_of = {"매출액 성장률": "pct1"}
    D.p(L("추정손익 및 잉여현금흐름은 다음과 같습니다."))
    rows = []
    for name, flab, role, hlab, rlab in FC_ROWS:
        r = fc.row(flab)
        if not r:
            continue
        fmt = fmt_of.get(name, "mn")
        act = []
        if hlab == "capex_ppe" and H.row("capex_total"):  # KVI2 R6-2c2b-1: the actual CAPEX = the engine formula
            hlab = "capex_total"
        for c, y in acts:
            cell = None
            if hlab and H.row(hlab):
                cell = H.get(H.row(hlab), c)
            elif rlab:
                rr = labs.get(rlab)
                if rr and y in yrs:
                    cell = C.cell("Forecast", rr, yrs[y])
            act.append(C.c(cell, fmt) if cell and _num(cell[0]) else "—")
        est = [C.c(fc.get(r, c), fmt) for c in fc.explicit]
        conv = ""
        if fc.fade and name not in ("(+) 감가상각비", "(−) CAPEX", "(−) 순운전자본 증가"):
            a, b = C.c(fc.get(r, fc.fade[0]), fmt), C.c(fc.get(r, fc.fade[-1]), fmt)
            conv = a if a == b else f"{a}\n→ {b}"
        if name == "(−) 재투자(수렴 구간)":
            est = ["—"] * len(fc.explicit)
        rows.append(Row([L(name)] + act + est + ([conv] if fc.fade else []), role=role))
    for word, name, fmt, role in (("df", "현가계수", "f3", None), ("pv", "잉여현금흐름의 현재가치", "mn", "result")):
        r = _dcf_row(C, word)
        if not r:
            continue
        est = [C.c(C.cell("DCF", r, c), fmt) for c in fc.explicit]
        conv = ""
        if fc.fade:
            a, b = C.c(C.cell("DCF", r, fc.fade[0]), fmt), C.c(C.cell("DCF", r, fc.fade[-1]), fmt)
            conv = a if a == b else f"{a}\n→ {b}"
        rows.append(Row([L(name)] + [""] * len(acts) + est + ([conv] if fc.fade else []), role=role))
    r = fc.row("ebitda")
    if r:
        est = [C.c(fc.get(r, c), "mn") for c in fc.explicit]
        conv = "—"  # the convergence span has no D&A line (one reinvestment line), so its EBITDA cell = operating income
        rows.append(Row([L("(참고) EBITDA")] + [""] * len(acts) + est + ([conv] if fc.fade else []), role="muted"))
    heads = [("구분", "t")] + [(L(f"{y}년"), "n") for _, y in acts] + [(_period(C, c), "n") for c in fc.explicit]
    group = [("", 1), ("실적", len(acts)), ("추정", len(fc.explicit))]
    if fc.fade:
        heads.append((C.f("{a} ~ {b}년", a=_fy(C, fc.fade[0]), b=_fy(C, fc.fade[-1])), "n"))
        group.append(("수렴 구간", 1))
    n = len(heads)
    first_w = 2.7
    conv_w = 1.9 if fc.fade else 0
    each = (docfmt.TEXT_W - first_w - conv_w) / (n - 1 - (1 if fc.fade else 0))
    widths = [first_w] + [each] * (n - 1 - (1 if fc.fade else 0)) + ([conv_w] if fc.fade else [])
    # many columns: smaller type and cell margins when a cell is as long as 「(110,751)」 (RP1 page check: no wrap)
    long = any(len(str(v)) >= 9 for r in rows for v in list(r)[1 : 1 + len(acts) + len(fc.explicit)])
    D.tbl(heads, rows, unit="백만원", group=group, actual=tuple(range(1, 1 + len(acts))), size=7 if long else 7.5,
          widths=widths, pad=0.06 if long else 0.12)  # fmt: skip
    neg = _neg_fcf_years(C)
    paid = "같은 법인세율로 계산한 세금을" if C.has("T_Corp") else "누진 세금을"
    notes = [
        L("실적의 CAPEX는 유형 · 무형자산 취득액과 사용권자산 취득(새 리스 · 갱신)의 합이며(취득액을 주석에서 읽지 못한 해는 "
          f"그해 사용권자산 상각비), 실적 열의 세후영업이익은 영업이익에서 {paid} 뺀 값입니다.")
        if H.row("capex_total")
        else L(f"실적의 CAPEX는 유형자산 취득액이며, 실적 열의 세후영업이익은 영업이익에서 {paid} 뺀 값입니다.")
    ]  # fmt: skip
    if neg:
        # RP1F review C11: when working capital falls in every negative year, CAPEX alone is the cause
        rn = fc.row("dnwc")
        cols = [c for c in fc.explicit if fc.head(c) in neg]
        down = bool(rn) and all(_num(fc.get(rn, c)[0]) and fc.get(rn, c)[0] <= 0 for c in cols)
        why = (
            "CAPEX가 세후영업이익 · 감가상각비 · 순운전자본 감소를 합한 것보다"
            if down
            else "CAPEX와 순운전자본 증가가 세후영업이익과 감가상각비를 합한 것보다"
        )
        notes.append(C.f("{y}의 잉여현금흐름이 음수인 것은 " + why + " 크기 때문입니다.", y=L(_periods(C, neg, cell=True))))  # fmt: skip
    if fc.fade:
        notes.append(L("수렴 구간 열은 첫해 → 마지막 해 값이며, 이 구간의 감가상각비 · CAPEX · 순운전자본 증가는 재투자액 하나로 "
                       "계산합니다."))  # fmt: skip
    src_under(C, C.L("(출처: KVI 분석) ") + " ".join(notes))


# ---------------------------------------------------------------- Ⅵ-6 할인율의 산정 (item 10)
def kd_bound_basis(C: Ctx):
    """KVI2 R6-2c4a2 rule B: the basis sentence of the pre-tax cost of debt of a draft without a rating - interest expense ÷
    average debt kept between the AA− and BBB− 3-year corporate bond yields. Which bound applied comes from the model's
    named cell KdBound (「AA- 3년 하한 적용」 · 「BBB- 3년 상한 적용」 · 「하한 · 상한 안」), every number from its own cell."""
    b = str(C.v("KdBound"))
    head = "신용등급을 확인하지 않아 실제 이자율(이자비용 ÷ 평균 차입금) {k}를 기준으로 하였습니다. "
    if "하한 적용" in b:
        return C.f(head + "이 값이 AA- 등급 3년 회사채 수익률 {x}보다 낮아 그 수익률을 적용하였습니다",
                   k=C.n("Kd_Actual", "pct3"), x=C.n("Kd_AA", "pct3"))  # fmt: skip
    if "상한 적용" in b:
        return C.f(head + "이 값이 BBB- 등급 3년 회사채 수익률 {x}보다 높아 그 수익률을 적용하였습니다",
                   k=C.n("Kd_Actual", "pct3"), x=C.n("Kd_BBB", "pct3"))  # fmt: skip
    # three decimals, as the screen's label: a rate just under a bound must not read as equal to it
    return C.f(head + "이 값은 AA- 등급 3년 회사채 수익률 {a}와 BBB- 등급 3년 회사채 수익률 {x} 사이에 있어 그대로 적용하였습니다",
               k=C.n("Kd_Actual", "pct3"), a=C.n("Kd_AA", "pct3"), x=C.n("Kd_BBB", "pct3"))  # fmt: skip


def discount_rate(C: Ctx) -> None:
    D, L = C.D, C.L
    section(C, 5, 6)
    D.p(L("할인율은 가중평균자본비용(WACC)을 적용하였으며, 산정 내역은 다음과 같습니다."))
    inp = C.m.inputs_rows()
    pn = C.peer_n()
    beta_basis = C.f("유사회사 {n}곳의 주간 2년 회귀 베타를 수정 베타로 조정하고 부채 효과를 제거한 값의 중앙값. 회귀 설명력 R² "
                     "중앙값 {r}", n=C.c(pn, "int") if pn else L("—"), r=C.n("BetaR2Median", "f3"))  # fmt: skip
    de = inp.get(C.m.addr("DE_Target")) if C.has("DE_Target") else None
    de_basis = L(de["basis"]) if de and de.get("basis") else L("평가대상회사 D/E 시점 평균")
    kd_basis = L("규칙상 타인자본비용과 무위험수익률 중 큰 값")
    if C.has("KdOverride") and _num(C.v("KdOverride")):  # a value a person confirmed: no rule sentence next to it
        kd_basis = L("평가자가 확정한 값")
        if C.has("Kd_Actual") and _num(C.v("Kd_Actual")):
            kd_basis += C.f("(실제 이자율인 이자비용 ÷ 평균 차입금은 {k})", k=C.n("Kd_Actual", "pct3"))
    elif C.has("KdBound") and C.has("Kd_Actual"):  # KVI2 R6-2c4a2 rule B: no rating found -> the rate inside [AA−, BBB−]
        kd_basis = kd_bound_basis(C)
    elif C.has("Kd_Actual") and C.has("KdActualUse"):
        if str(C.v("KdActualUse")).startswith("사용"):
            kd_basis += C.f(". 신용등급을 확인하지 않아 규칙상 타인자본비용은 실제 이자율(이자비용 ÷ 평균 차입금) {k}입니다",
                            k=C.n("Kd_Actual", "pct2"))  # fmt: skip
        else:
            kd_basis += C.f(". 실제 이자율(이자비용 ÷ 평균 차입금) {k}는 적용하지 않았습니다", k=C.n("Kd_Actual", "pct2"))
    rows = [
        Row([L("무위험수익률(Rf)"), C.n("Rf", "pct2"),
             C.f("국고채 {t}년 평가기준일 수익률(한국은행 ECOS 817Y002)", t=C.n("RfTenor", "int"))]),
        Row([L("Unlevered Beta"), C.n("BetaU", "b2"), beta_basis]),
        Row([L("목표자본구조(D/E)"), C.n("DE_Target", "pct1"), de_basis]),
        Row([L("Levered Beta"), C.n("BetaL", "b2"), C.f("Unlevered Beta × (1 + (1 − {t}) × D/E)", t=C.n("T_Hamada", "pct1"))]),
        Row([L("시장위험프리미엄(Rm − Rf)"), C.n("MRP_Eff", "pct2"), L("한국공인회계사회 가이던스 7 ~ 9%의 중앙값")]),
        Row([L("규모위험프리미엄"), C.n("SRP_Eff", "pct2"),
             C.f("기본 시나리오는 {a}. 구간 표 원문을 확보하지 못해 {a} ~ {b}를 함께 표시(Ⅷ ③ · ④)",
                 a=C.c(C.srp[0], "pct2"), b=C.c(C.srp[-1], "pct2"))]),
        Row([L("자기자본비용(Ke)"), C.n("Ke", "pct2"), L("무위험수익률 + Levered Beta × 시장위험프리미엄 + 규모위험프리미엄")],
            role="sub"),
        Row([L("세전 타인자본비용(Kd)"), C.n("Kd_Pre", "pct2"), kd_basis]),
        Row([L("세후 타인자본비용"), C.n("Kd_AT", "pct2"), C.f("세전 타인자본비용 × (1 − 한계세율 {t})", t=C.n("T_Kd", "pct1"))],
            role="sub"),
        Row([L("부채 비중(D/V)"), C.n("WD", "pct1"), L("D/E ÷ (1 + D/E)")]),
        Row([L("가중평균자본비용"), C.n("WaccCalc", "pct2"), L("자기자본 비중 × 자기자본비용 + 부채 비중 × 세후 타인자본비용")],
            role="result"),
    ]  # fmt: skip
    src = "(출처: 한국은행 ECOS, 한국거래소 통계정보(집계), KVI 분석)"
    if C.psrc is not None:
        src += " 공개판에서는 유사회사별 베타 · 시가총액을 싣지 않고 집계값만 사용하였습니다."
    D.tbl([("구분", "t"), ("적용값", "n"), ("산정근거", "t")], rows, widths=[4.0, 1.8, 10.8], note_cols=(2,), src=src)
    if C.has("BetaWarn") and "경고" in str(C.v("BetaWarn")) and "없음" not in str(C.v("BetaWarn")):
        D.note(
            C.f("유사회사 회귀 베타의 설명력(R² 중앙값 {r})이 낮아 베타 해석에 주의가 필요합니다.", r=C.n("BetaR2Median", "f3"))
        )

    dtg, top, left = C.rows_of("DT_G"), C.rows_of("DT_G_Top"), C.rows_of("DT_G_Left")
    if dtg and top and left and len(dtg) >= 2:
        small(C, "실무 관행과의 비교")
        D.p(L("외부평가의견서에서 주로 사용하는 무위험수익률 만기와 규모위험프리미엄을 적용한 1주당 가치는 다음과 같습니다."))
        rows = [
            Row([L("본 산정(국고채 5년 · 기본 규모위험프리미엄)"), C.c(left[0][0], "pct2"), C.c(top[0][0], "pct2"), C.c(dtg[0][0], "num0")],
                role="result"),
            Row([L("무위험수익률 국고채 10년"), C.c(left[1][0], "pct2"), C.c(top[0][0], "pct2"), C.c(dtg[1][0], "num0")]),
            Row([L("규모위험프리미엄 인용 참고값"), C.c(left[0][0], "pct2"), C.c(top[0][-1], "pct2"), C.c(dtg[0][-1], "num0")]),
        ]  # fmt: skip
        D.tbl([("구분", "t"), ("무위험수익률", "n"), ("규모위험프리미엄", "n"), ("1주당 가치", "n")], rows, unit="원",
              widths=[6.6, 3.2, 3.6, 3.2],
              src=C.L("(출처: KVI 외부평가의견서 집계) 무위험수익률 만기를 표시한 의견서 57건 중 56건이 국고채 10년이며, "
                      "규모위험프리미엄 인용은 " + _srp_cite_summary(C.m) + "입니다."))  # fmt: skip

    small(C, "유사회사의 선정")
    names = C.peer_names()
    rows = []
    rule = peer_rule(C)
    if rule:
        rows.append((L("선정 기준"), rule))
    if names:
        rows.append((L("유사회사"), L(" · ".join(names))))
    if pn:
        rows.append((L("포함 회사 수"), C.c(pn, "int") + L("곳")))
    if rows:
        D.kv(rows)
    comp = []
    if C.has("M0V2") and C.has("PeerMarginV2"):
        comp.append([L(f"영업이익률(평가대상회사: {_m0_word(C)[0]})"), C.n("M0V2", "pct1"), C.n("PeerMarginV2", "pct1")])
    if C.has("PlanHistCAGR") and C.has("PeerGrowthV2"):
        comp.append([L(f"매출액 성장률(평가대상회사: {_cagr_word(C)[1]})"), C.n("PlanHistCAGR", "pct1"), C.n("PeerGrowthV2", "pct1")])
    if comp:
        D.tbl([("구분", "t"), ("평가대상회사", "n"), ("유사회사 중앙값", "n")], comp, widths=[10.0, 3.0, 3.6],
              src="(출처: DART 정기보고서, KVI 분석)")  # fmt: skip
    kd = C.cfg.get("kd") or {}
    if kd.get("rating"):
        D.p(L(rating_sentence(kd["rating"], str(kd.get("rating_source") or ""))))


def peer_rule(C: Ctx) -> str:
    """RP1F item 3: the peer rule of the engine as it is coded (src/pipeline/draft_peers.select_peers, R6-1b) in one plain
    sentence, and the company's own counts from the selection record (config peer_screen: the last KSIC level tried, its
    pass count, the peers kept) - never the PeerWords text of the Excel. A hand-built config (RF · JW, no record): the
    peers were set by hand."""
    from src.report.wording import (
        PEER_CANDIDATES_KO,
        PEER_COUNT_ALL_KO,
        PEER_COUNT_SOME_KO,
        PEER_MANUAL_KO,
        PEER_RULE_KO,
        PEER_SHORT_KO,
        peer_kept,
    )

    ps = C.cfg.get("peer_screen") or {}
    lv = (ps.get("levels") or [None])[-1]
    kept = peer_kept(C.cfg)
    if not lv:
        return C.L(PEER_MANUAL_KO) if kept else ""
    band = lv.get("band") or [None, None]
    R = C.R
    text = C.f(PEER_RULE_KO, lo=C.L(f"{band[0]:g}"), hi=C.L(f"{band[1]:g}"))  # config peer_screen band
    every = lv.get("pass") == len(kept)  # RP1F review: 「8곳 중 8곳」 -> 「8곳을 모두」
    text += C.f(PEER_COUNT_ALL_KO if every else PEER_COUNT_SOME_KO,
                d=R.num(lv.get("ksic_digits"), "int", "config:peer_screen.levels[-1].ksic_digits", "config"),
                p=R.num(lv.get("pass"), "int", "config:peer_screen.levels[-1].pass", "config"),
                k=R.num(len(kept), "int", "config:peers (selected)", "config"))  # fmt: skip
    if ps.get("short"):
        text += C.L(PEER_SHORT_KO)
    have = {p["name"] for p in C.cfg.get("peers") or []}
    cand = [x["name"] for x in C.cfg.get("peer_candidates") or [] if x.get("name") not in have]
    if cand:  # KVI2 R6-2b2 item 11: the review candidates, not included (one sentence)
        text += C.f(PEER_CANDIDATES_KO, n=R.num(len(cand), "int", "config:peer_candidates (not included)", "config"),
                    names=C.L(" · ".join(cand)))  # fmt: skip
    return text


# ---------------------------------------------------------------- Ⅵ-7 · 8 영구현금흐름 및 주식가치의 산정 (item 11)
# KVI2 W2a item 3: the DCF value cells the report reads, by defined name (src/excel/sheets_calc.dcf_sheet), not by label
DCF_CELL = {
    "next_fcf": "DcfNextFcf", "tv": "TV_Gordon", "years_n": "DcfYearsN", "pv_tv": "DcfPvTv", "pv_sum": "DcfPvSum",
    "ev_disc": "EV_630", "ev_val": "EV_930",
}  # fmt: skip


def _dcf_cell(C: Ctx, key: str):
    r = _name_row(C.m, DCF_CELL[key], range(14, 60))
    if not r or C.m.names[DCF_CELL[key]][0] != "DCF":
        return None
    cell = C.cell("DCF", r, 3)
    return cell if _num(cell[0]) else None


RONIC_IS_WACC = "기본 = WACC"  # the model's RonicFlag text under rule A of R6-2c4a2 (src.excel.sheets_layout.RONIC_IS_WACC)


def ronic_rule(C: Ctx) -> str:
    """Which rule the model's RONIC follows: 'wacc' (R6-2c4a2 rule A - an automatic draft, RONIC = WACC), 'person' (such a
    draft with a value a person confirmed) or 'calc' (RF / JW and models made before the rule: the incremental ROIC)."""
    if not C.has("RonicFlag"):
        return "calc"
    return "wacc" if str(C.v("RonicFlag")) == RONIC_IS_WACC else "person"


def ronic_basis(C: Ctx) -> str:
    """The basis text of the 신규투자수익률 row of the terminal-value table, by the rule the model follows."""
    rule = ronic_rule(C)
    if rule == "person":
        return "평가자가 확정한 값(기본 가정은 가중평균자본비용과 같은 값)"
    if rule == "calc":
        return "추정기간의 증분 투하자본수익률(ROIC). 재투자가 0 이하이면 가중평균자본비용"
    # rule A: whether the past 3-year ROIC is a judgement candidate follows src.pipeline.diagnose.ronic_candidate
    # (finite, above 0, not the WACC, inside the screen's range of 100%) - read from the model's own cells
    head = "가중평균자본비용과 같게 둠(기본 가정)"
    x = C.v("RonicCap") if C.has("RonicCap") else None
    w = C.v("WACC") if C.has("WACC") else C.v("WaccCalc")
    if not _num(x) or x <= 0:
        return head + ". 과거 3년 투하자본수익률(ROIC)이 0 이하이거나 산정되지 않아 판단 후보는 없음"
    if _num(w) and abs(x - w) < 1e-12:
        return head
    if x > 1.0:
        return head + ". 과거 3년 투하자본수익률(ROIC)이 100%를 넘어 판단 후보는 없음"
    return head + ". 과거 3년 투하자본수익률(ROIC)은 판단 후보"


def terminal(C: Ctx) -> None:
    D, L = C.D, C.L
    section(C, 5, 7)
    D.p(L("영구현금흐름은 영구성장모형으로 산정하였으며, 내역은 다음과 같습니다."))
    spec = [
        ("next_fcf", "다음 해 잉여현금흐름", "mn", "수렴 구간 마지막 해의 다음 해 세후영업이익 × (1 − 영구성장률 ÷ 신규투자수익률)", None),
        (None, "영구성장률", "pct1", "설정값(Ⅷ ②)", "GEff"),
        # rule A: the same number of decimals as the WACC row it is said to equal (RF / JW keep one decimal)
        (None, "신규투자수익률(RONIC)", "pct2" if ronic_rule(C) == "wacc" else "pct1", ronic_basis(C), "RONIC"),
        (None, "가중평균자본비용", "pct2", "Ⅵ-6", "WaccCalc"),
        ("tv", "영구현금흐름", "mn", "다음 해 잉여현금흐름 ÷ (가중평균자본비용 − 영구성장률), 연중 할인 반영", None),
        ("years_n", "할인 기간", "yr1", "할인 기준일부터 마지막 기간 말까지", None),
        ("pv_tv", "영구현금흐름의 현재가치", "mn", "영구현금흐름을 마지막 기간 말까지 가중평균자본비용으로 할인한 값", None),
    ]  # fmt: skip
    rows = []
    for label, name, fmt, basis, key in spec:
        cell = (C.v(key), C.m.addr(key)) if key and C.has(key) else (_dcf_cell(C, label) if label else None)
        if not cell:
            continue
        role = "result" if name == "영구현금흐름의 현재가치" else None
        rows.append(Row([L(name), C.c(cell, fmt), C.f(basis)], role=role))
    D.tbl([("구분", "t"), ("값", "n"), ("산정근거", "t")], rows, unit="백만원", widths=[4.6, 2.4, 9.6], note_cols=(2,),
          src="(출처: KVI 분석)")  # fmt: skip
    if C.has("ImpliedMultiple") and _num(C.v("ImpliedMultiple")):
        D.p(C.f("영구현금흐름은 마지막 해 EBITDA의 {x}에 해당합니다(내재 EV/EBITDA).", x=C.n("ImpliedMultiple", "x1")))
    tv = C.rows_of("TVCross")
    if tv and not (C.has("ExitMult") and _num(C.v("ExitMult"))):
        small(C, "(참고) 출구 배수에 의한 영구현금흐름")
        D.p(L("유사회사 EV/EBITDA 중앙값을 산정할 수 없어(N/M) 출구 배수 방식은 계산하지 않았습니다."))
        tv = []
    if tv:
        small(C, "(참고) 출구 배수에 의한 영구현금흐름")
        D.tbl([("방식", "t"), ("1주당 가치", "n"), ("EV/EBITDA", "n"), ("영구성장률", "n"), ("영구현금흐름 비중", "n")],
              [Row([L(r[0][0]), C.c(r[2], "num0"), C.c(r[3], "x1"), C.c(r[4], "pct1"), C.c(r[5], "pct1")],
                   role="result" if i == 0 else "muted") for i, r in enumerate(tv)],
              unit="원", widths=[4.6, 3.0, 3.0, 3.0, 3.0],
              src=C.f("(출처: KVI 분석) 출구 배수는 유사회사 EV/EBITDA 중앙값({x})이며, 결론에는 반영하지 않았습니다. 출구 배수 방식의 "
                      "영구성장률은 그 배수가 전제하는 값입니다.", x=C.n("ExitMult", "x1")))  # fmt: skip


BRIDGE_SKIP = (
    "참고",
    "영업가치 밖",
    "지분법 방식",
    "지분 방식",
    "기준일 종가",
    "순차입금 =",
    "주식가치(Exit",
    "1주당 가치(원, Exit",
    "주식가치(출구 배수",  # KVI2 W2a: the Excel labels in the display term table's words (rules.excel)
    "1주당 가치(원, 출구 배수",
)
BRIDGE_NAME = [  # (Excel label start, report label)
    ("총차입금", "(−) 이자부부채(차입금 · 사채)"),
    ("이자부부채", "(−) 이자부부채(차입금 · 사채)"),  # KVI2 W2a: the Excel label in the display term table's words
    ("리스부채", "(−) 리스부채"),
    ("현금성(", "(+) 현금성자산"),
    ("현금성자산(", "(+) 현금성자산"),  # KVI2 W2a item 22: the Excel label in the term table's words
    ("비영업자산(", "(+) 비영업자산"),
    ("비지배지분", "(−) 비지배지분"),
]


def _bridge_rows(C: Ctx):
    """Bridge sheet rows after 영업가치(평가기준일) up to 주식가치: (label, cell, unit)."""
    ws = C.m.wb["Bridge"]
    out, started = [], False
    for r in range(3, ws.max_row + 1):
        a = str(C.m._cell("Bridge", ws.cell(r, 1)) or "")
        if not started:
            started = a.startswith("영업가치(평가기준일)") or a.startswith("모회사 사업 영업가치")
            continue
        if a.strip().startswith("주식가치"):
            break
        if not a.strip() or any(w in a for w in BRIDGE_SKIP):
            continue
        cell = C.cell("Bridge", r, 3)
        if not _num(cell[0]):
            continue
        out.append((a.replace("(API 표준 계정)", "").replace("(DART 재무제표 계정)", ""), cell, str(ws.cell(r, 2).value or "")))
    return out


def equity(C: Ctx) -> None:
    D, L = C.D, C.L
    section(C, 5, 8)
    D.p(L("영업가치에 현금성자산과 비영업자산을 더하고 이자부부채와 비지배지분을 차감하여 주식가치를 산정하였으며, 내역은 다음과 "
          "같습니다."))  # fmt: skip
    rows = []
    for label, name, role in (("pv_sum", "추정기간 및 수렴 구간 현재가치 합", None),
                              ("pv_tv", "영구현금흐름의 현재가치", None),
                              ("ev_disc", None, "sub"), ("ev_val", None, "sub")):  # fmt: skip
        cell = _dcf_cell(C, label)
        if not cell:
            continue
        if name is None:
            when = C.dk(C.bs, table=True) if label == "ev_disc" else C.dk(C.asof, table=True)
            name = C.f("영업가치({d})", d=when)
        rows.append(Row([L(name), C.c(cell, "mn")], role=role))
    for a, cell, unit in _bridge_rows(C):
        name = next((rep for start, rep in BRIDGE_NAME if a.startswith(start)), None)
        if name and a.startswith("비영업자산(") and "SOTP" in a:
            name = "(+) 비영업자산 및 종속회사 지분가치(SOTP)"
        indent = a.startswith("  ")
        fmt = {"백만원": "mn", "주": "int", "원": "num0"}.get(unit, "pct1")
        rows.append(Row([L(name or a.strip()), C.c(cell, fmt)], role="muted" if indent else None))
    rows.append(Row([L("주식가치"), C.n("Equity", "mn")], role="sub"))
    rows.append(Row([L("유통주식수(주)"), C.n("Shares", "int")]))
    rows.append(Row([L("1주당 가치(원)"), C.n("PerShare", "num0")], role="result"))
    D.tbl(
        [("구분", "t"), ("금액", "n")],
        rows,
        unit="백만원",
        widths=[12.6, 4.0],
        src="(출처: DART "
        + C.kind
        + ", KVI 분석) 현금성자산 · 비영업자산 · 이자부부채 · 비지배지분은 재무기준일 장부금액입니다."
        + (" 상장 종속회사 지분은 평가기준일 시가총액 기준입니다." if C.sotp_rf else "")
        + (" 상장 종속회사 지분은 예시 종가 기준입니다." if C.sotp_kg and C.subex else ""),
    )
    if C.has("CommonIssued") and C.has("PrefIssued"):
        # RP1F review: a sentence, not a formula line; with no preferred and no treasury shares just the issued count
        if not any(_num(C.v(k)) and C.v(k) for k in ("PrefIssued", "CommonTreasury", "PrefTreasury") if C.has(k)):
            D.p(
                C.f("우선주와 자기주식이 없어 발행주식수 {a}주를 유통주식수로 하였습니다.", a=C.n("CommonIssued", "int")),
                size=8.5,
            )
        else:
            D.p(C.f("유통주식수는 보통주 {a}주와 우선주 {b}주에서 자기주식(보통주 {c}주 · 우선주 {d}주)을 뺀 {s}주입니다"
                    + ("(우선주를 보통주와 동일한 권리로 가정)." if C.pref else "."), a=C.n("CommonIssued", "int"),
                    b=C.n("PrefIssued", "int"), c=C.n("CommonTreasury", "int"), d=C.n("PrefTreasury", "int"),
                    s=C.n("Shares", "int")), size=8.5)  # fmt: skip
    if C.inp_hold or C.hold:
        D.note(L("평가대상회사는 자동 결과 보류 대상이며, 위 숫자는 참고용 계산값입니다(Ⅰ · 별첨 2)."))
    if C.cap and C.has("CrossPerShare"):
        D.p(C.f("(참고) 연결 현금흐름할인법에서 비지배지분 시가를 뺀 교차 확인 1주당 가치는 {x}입니다.",
                x=C.n("CrossPerShare", "won")), size=8.5)  # fmt: skip
    nonop_detail(C)


def nonop_detail(C: Ctx) -> None:
    """「현금성자산 및 비영업자산의 내역」: the FS_Hist financial-asset lines (BsName · BsClass · BsAmt) and the subtotals of
    the Bridge sheet, the operating-cash alternative, JW's affiliate loans, KG's SOTP table."""
    D, L = C.D, C.L
    if not C.has("BsName"):
        return
    small(C, "현금성자산 및 비영업자산의 내역")
    names, cls, amts = C.rows_of("BsName"), C.rows_of("BsClass"), C.rows_of("BsAmt")
    basis = {"현금성": "장부금액(현금성)", "비영업": "장부금액(공정가치로 가정)", "종속기업 투자": "제외(SOTP 가치로 대신)"}
    bridge = {a.strip(): cell for a, cell, _ in _bridge_rows(C)}
    rows = []
    for kind, sub_start in (("현금성", ("현금성(", "현금성자산(")), ("비영업", ("비영업자산(",)), ("종속기업 투자", None)):
        lines = [(n_[0], a_[0]) for n_, c_, a_ in zip(names, cls, amts) if c_[0][0] == kind]
        if kind == "비영업" and C.sotp_kg:
            lines += [((L(a.replace("SOTP:", "").strip()), cell)) for a, cell in bridge.items()
                      if "SOTP:" in a and any(w in a for w in ("관계기업 몫", "지분 시가", "비상장"))]  # fmt: skip
        if not lines:
            continue
        for nm, cell in lines:
            nm = nm[0] if isinstance(nm, tuple) else nm
            how = basis[kind]
            if "지분 시가" in str(nm):
                how = "보유 주식수 × 종가" + ("(예시 종가)" if C.subex else "")
            elif "장부가" in str(nm) or "관계기업 몫" in str(nm):
                how = "장부금액"
            rows.append([L(kind), L(nm), C.c(cell, "mn"), L(how)])
        sub = next((cell for a, cell in bridge.items() if sub_start and a.startswith(sub_start)), None)
        if sub:
            rows.append(Row([L(kind + " 합계"), "", C.c(sub, "mn"), ""], role="sub"))
    if not rows:
        return
    D.tbl(
        [("구분", "t"), ("항목", "t"), ("장부금액", "n"), ("평가 기준", "t")],
        rows,
        unit="백만원",
        widths=[3.0, 6.8, 2.6, 4.2],
        note_cols=(3,),
        src="(출처: DART " + C.kind + ", KVI 분석) 계정 이름 기준으로 분류하였으며, 우발채무는 반영하지 않았습니다(별첨 4-③).",
    )
    sens = C.rows_of("DiagSensTable")
    op = next((r for r in sens if str(r[0][0]).startswith("영업용 현금")), None)
    if op and _num(op[2][0]) and _num(op[1][0]) and op[1][0] > 0:
        cust = next((r for r in sens if str(r[0][0]).startswith("고객 자금")), None)
        why = L(str(cust[0][0]).split(":", 1)[-1].strip().replace("; ", " · ") + ", ") if cust and ":" in str(cust[0][0]) else ""
        if why and " · " not in why:  # one item: its name and the amount once (「유동예수금 3,096백만원」)
            why = re.sub(r"\s[\d,]+, $", " ", why)
        calc = L("계산값 ") if not (op[2][0] > 0 and round(op[2][0])) else ""
        D.p(C.f("(참고) 고객 자금 성격 부채({w}" + ("합계 " if " · " in why else "") + "{a}백만원)만큼 현금을 영업용으로 보아 빼면 1주당 가치가 {c}({k}{b}).",
                w=why, a=C.c(op[1], "mn"), k=calc, b=C.c(op[2], "won_s"), c=C.c(op[3], "dwon_v")),
            size=8.5)  # fmt: skip
    if C.has("AffLoanTotal"):
        D.p(C.f("'기타금융자산' 중 계열사 대여금 등 {a}백만원을 비영업자산에 포함하였으며, 제외하면 1주당 가치가 {b}.",
                a=C.n("AffLoanTotal", "mn"), b=C.n("AffLoanImpact", "dwon_v")), size=8.5)  # fmt: skip
    if C.sotp_kg:
        small(C, "종속회사 지분가치(SOTP)")
        if C.subex:
            D.note(L("상장 종속회사 지분 시가와 비중은 실제 종가가 아닌 예시 종가로 계산한 값입니다(시세 입력 필요)."))  # fmt: skip
        D.tbl([("항목", "t"), ("값", "n")],
              [[L(r[0][0]), C.c(r[1], "pct1" if "비중" in str(r[0][0]) else ("num0" if "주당" in str(r[0][0]) else "mn"))]
               for r in C.rows_of("DiagSotpTable")],
              unit="백만원", widths=[12.6, 4.0],
              src="(출처: KVI 분석) 모회사(별도 재무) 영업가치에 상장 종속회사 지분 시가(보유 주식수 × 종가)와 비상장 종속회사 "
                  "장부금액을 더하고, 별도 재무상태표의 종속기업투자 장부금액은 차감하였습니다.")  # fmt: skip


# ---------------------------------------------------------------- Ⅶ 상대가치에 의한 검토 (item 12)
METRIC = {"EV/EBITDA": "EBITDA", "EV/Sales": "매출액", "PER": "지배주주 순이익", "PBR": "지배주주 자본"}
REV_NAME = [(("목표 주당", "목표 1주당"), "목표 1주당 가치(EV/EBITDA 중앙값)", "num0", "num0"),  # KVI2 W2a: 「1주당」 (term table)
            ("정상 영업이익률", "정상 영업이익률", "pct1", "pp"), ("출발 성장률", "출발 매출액 성장률", "pct1", "pp"),
            ("WACC", "가중평균자본비용", "pct2", "pp")]  # fmt: skip


def relative(C: Ctx) -> None:
    D, L = C.D, C.L
    heading(C, 6)
    rel = _rel_rows(C)
    D.p(
        L(
            "현금흐름할인법 결과를 교차 검토하기 위하여 유사회사의 배수를 적용한 1주당 가치를 산정하였으며, 결과는 다음과 같습니다."
        )
    )
    rows = [Row([L(k), C.c(r[2], "int"), C.c(r[3], "x1"), C.c(r[4], "x1"), C.c(r[5], "x1"), C.c(r[6], "mn"),
                 C.c(r[7], "num0"), C.c(r[8], "num0"), C.c(r[9], "num0")], role="sub" if k == "EV/EBITDA" else None)
            for k, r in rel]  # fmt: skip
    D.tbl([("배수", "t"), ("유사회사 수", "n"), ("1사분위", "n"), ("중앙값", "n"), ("3사분위", "n"), ("평가대상회사 지표", "n"),
           ("1사분위", "n"), ("중앙값", "n"), ("3사분위", "n")], rows,
          group=[("", 2), ("유사회사 배수", 3), ("", 1), ("1주당 가치(원)", 3)], size=8,
          widths=[2.0, 2.1, 1.5, 1.5, 1.5, 2.2, 1.9, 1.9, 2.0],
          src=C.L("(출처: DART 정기보고서, KVI 분석) 평가대상회사 지표(백만원)는 " + " · ".join(f"{k} {METRIC[k]}" for k, _ in rel)
                  + "입니다. EV 배수의 1주당 가치 = (배수 × 지표 + 영업가치 밖 항목 합계) ÷ 유통주식수, PER · PBR의 1주당 가치 = "
                  "배수 × 지표 ÷ 유통주식수입니다."))  # fmt: skip
    small(C, "검토 의견")
    for head, text in review_lines(C, rel):
        D.b(text, head=head)
    rev = C.rows_of("DiagRevTable")
    if rev and not (isinstance(rev[0][0][0], str) and rev[0][0][0].startswith("RF")):
        small(C, "유사회사 배수 중앙값을 맞추는 가정")
        if not any(_num(x[0]) for x in rev[0][1:4]):  # no EV/EBITDA median (N/M): one sentence instead of an empty table
            D.p(L("EV/EBITDA 중앙값을 산정할 수 없어(N/M) 중앙값을 맞추는 가정은 계산하지 않았습니다."))
            rev = []
        else:
            D.p(L("EV/EBITDA 중앙값 기준 1주당 가치를 맞추려면 필요한 값(다른 가정은 고정)은 다음과 같습니다."))
        rows = []
        for r in rev:
            lab = str(r[0][0])
            spec = next((s for s in REV_NAME if lab.startswith(s[0])), None)
            if not spec:
                continue
            rows.append([L(spec[1]), C.c(r[1], spec[2]), C.c(r[2], spec[2]), C.c(r[3], spec[3])])
        if rows:
            D.tbl([("항목", "t"), ("기본 값", "n"), ("필요 값", "n"), ("차이", "n")], rows, widths=[7.0, 3.2, 3.2, 3.2],
                  src="(출처: KVI 분석, 엑셀 모델 재계산 값)")  # fmt: skip
    if not C.wait:
        market_premise(C)


def review_lines(C: Ctx, rel) -> list[tuple[str, str]]:
    """config/rp1.yaml VII_review (implied PBR: the Excel has no implied PBR -> left out)."""
    L = C.L
    out = [
        ("EV/EBITDA", L("영업가치를 비교하는 배수로, 자본구조와 감가상각 정책의 차이에 덜 민감하여 교차 검토에 사용하였습니다."))
    ]
    for k, r in rel:
        if _wide(r):
            word = "해석에 주의가 필요합니다." if k == "EV/EBITDA" else "참고로만 사용하였습니다."
            s = C.f("유사회사 간 배수의 범위가 넓어({a} ~ {b}) " + word, a=C.c(r[3], "x1"), b=C.c(r[5], "x1"))
            if k == "EV/EBITDA":  # one bullet per multiple: the range note joins the EV/EBITDA bullet
                out[0] = (k, out[0][1] + " " + s)
            else:
                out.append((k, s))
    ns = [r[2] for _, r in rel if _num(r[2][0])]
    if ns and min(x[0] for x in ns) < 10:
        lo, hi = min(ns, key=lambda x: x[0]), max(ns, key=lambda x: x[0])
        span = C.c(lo, "int") if lo[0] == hi[0] else C.f("{a} ~ {b}", a=C.c(lo, "int"), b=C.c(hi, "int"))
        out.append(("표본 크기", C.f("배수별 유사회사가 {s}곳으로 적어 사분위 범위가 넓습니다.", s=span)))
    return out


def market_premise(C: Ctx) -> None:
    """The reverse DCF (old 5.5): only when the price is a KRX value or typed by the user."""
    D, L = C.D, C.L
    rv = C.rows_of("ReverseTable")
    if not rv or not any(_num(c[0]) for r in rv for c in r[1:]):
        return
    small(C, "(참고) 시장 가격이 전제하는 가정")
    if C.cap:
        D.p(L("평가기준일 종가를 같은 모델 구조로 맞추려면 필요한 2027 ~ 2032년 매출액 성장률(정상 이익률별)은 다음과 같습니다."))
        D.tbl(
            [("정상 영업이익률", "n"), ("필요 성장률", "n"), ("2032년 매출액 함의", "n")],
            [[C.c(r[0], "pct1"), C.c(r[1], "pct1"), C.c(r[2], "mn")] for r in rv],
            unit="백만원",
            widths=[5.0, 5.0, 6.6],
        )
    else:
        D.p(L("평가기준일 종가를 같은 모델 구조로 맞추는 값(한 가지만 바꿈)은 다음과 같습니다."))
        D.tbl([("항목", "t"), ("값", "n")], [[L(r[0][0]), C.c(r[1], "pct2")] for r in rv], widths=[13.0, 3.6])


# ---------------------------------------------------------------- Ⅷ 민감도 분석 · Ⅸ 종합의견 (item 13)
def _grid(C: Ctx, title: str, body, left, top, lf: str, tf: str, corner: str, note: str, base_cell=None) -> bool:
    D, L = C.D, C.L
    base = C.base_ps()[0] if base_cell is None else base_cell
    hit = None
    for i, row in enumerate(body):
        for j, cell in enumerate(row):
            if hit is None and _num(cell[0]) and _num(base) and abs(cell[0] - base) < 0.5:
                hit = (i, j)
    rows = []
    for i, row in enumerate(body):
        hi = (hit[1] + 1,) if hit and hit[0] == i else ()
        head = C.c(left[i], lf) if isinstance(left[i], tuple) else L(left[i])
        rows.append(Row([head] + [C.c(cell, "num0") for cell in row], hi=hi))
    small(C, title)
    # row labels that are numbers are right-aligned (F1, RP1 D4); text labels (비관 · 기본 · 낙관) left (RP1F item 9)
    lab_kind = "t" if any(not isinstance(x, tuple) for x in left) else "n"
    heads = [(L(corner), lab_kind)] + [(C.c(t, tf), "n") for t in top]
    w0 = 3.4
    D.tbl(heads, rows, unit="원", widths=[w0] + [min(2.4, (docfmt.TEXT_W - w0) / len(top))] * len(top), src=note)
    return any(_num(c[0]) and c[0] <= 0 for row in body for c in row)


def sensitivity(C: Ctx) -> None:
    D, L = C.D, C.L
    heading(C, 7)
    D.p(L("주요 가정의 변화에 따른 1주당 가치는 다음과 같습니다. 강조한 칸이 기본 시나리오의 값입니다."))
    nonpos = False
    d_fmt = "pct1" if C.cap else "pp"
    nonpos |= _grid(C, "① 영업이익률 × 매출액 성장률", C.rows_of("DT_D"), [r[0] for r in C.rows_of("DT_D_Left")],
                    C.rows_of("DT_D_Top")[0], d_fmt, d_fmt,
                    "성장률 / 이익률",
                    "(출처: KVI 분석) 행은 " + ("2027 ~ 2030년 매출액 성장률" if C.cap else "출발 매출액 성장률의 이동")
                    + ", 열은 " + ("정상 영업이익률" if C.cap else "정상 영업이익률의 이동") + "입니다.")  # fmt: skip
    note = "(출처: KVI 분석) 행은 영구성장률, 열은 가중평균자본비용입니다."
    if ronic_rule(C) == "wacc" and C.has("WaccCalc"):  # KVI2 R6-2c4a2 rule A: the same value, in every cell of the table
        note += C.f(" 신규투자수익률을 가중평균자본비용({w})과 같게 두어 영구성장률의 영향은 작습니다.", w=C.n("WaccCalc", "pct2"))
    elif C.has("RONIC") and C.has("WaccCalc") and abs(C.v("RONIC") - C.v("WaccCalc")) <= 0.005 + 1e-12:
        note += C.f(" 신규투자수익률({r})이 가중평균자본비용({w})과 비슷하여 영구성장률의 영향은 작습니다.", r=C.n("RONIC", "pct1"),
                    w=C.n("WaccCalc", "pct2"))  # fmt: skip
    nonpos |= _grid(C, "② 가중평균자본비용 × 영구성장률", C.rows_of("DT_C"), [r[0] for r in C.rows_of("DT_C_Left")],
                    C.rows_of("DT_C_Top")[0], "pct1", "pct2", "영구성장률 / WACC", C.L(note))  # fmt: skip
    nonpos |= _grid(C, "③ 시장위험프리미엄 × 규모위험프리미엄", C.rows_of("DT_M"), [r[0] for r in C.rows_of("DT_M_Left")],
                    C.rows_of("DT_M_Top")[0], "pct2", "pct2", "시장위험 / 규모위험",
                    "(출처: KVI 분석) 행은 시장위험프리미엄, 열은 규모위험프리미엄입니다.")  # fmt: skip
    wg = C.rows_of("ScenGridWACC")
    nonpos |= any(_num(c[0]) and c[0] <= 0 for row in C.grid for c in row)
    # RP1F item 9 / 10: one source line under the last table (kept on its page), in report words
    last = C.L("(출처: KVI 분석) 민감도 표의 값은 엑셀 모델 민감도 표의 값과 같습니다.") + (
        C.L(" 괄호로 표시한 음(−)의 1주당 가치는 주식가치가 0 이하인 계산값입니다.")
        if nonpos else "")  # fmt: skip
    four = "(출처: KVI 분석) 시나리오별 가정은 Ⅵ-2에 있습니다."
    _grid(C, "④ 시나리오 × 규모위험프리미엄", C.grid, C.names, C.srp, "", "pct2", "시나리오 / 규모위험",
          C.L(four) if wg else C.L(four) + " " + last[len("(출처: KVI 분석) ") :])  # fmt: skip
    if wg:
        D.tbl([(L("(참고) 가중평균자본비용"), "t")] + [(C.c(t, "pct2"), "n") for t in C.srp],
              [Row([L(C.names[i])] + [C.c(cell, "pct2") for cell in wg[i]], role="muted") for i in range(len(C.names))],
              widths=[3.4] + [2.4] * len(C.srp), src=last)  # fmt: skip


def opinion(C: Ctx) -> None:
    D, L = C.D, C.L
    heading(C, 8)
    lo, hi = C.grid_lo_hi()
    if C.inp_hold:
        from src.workbench.display import INPUT_LABEL_LONG

        D.p(C.f("평가대상회사는 재무상태표 항목 확인이 필요하여 현금흐름할인법의 기준값을 표시하지 않습니다({x}). 참고 계산값의 범위는 "
                "{lo} ~ {hi}입니다.", x=L(INPUT_LABEL_LONG), lo=C.c(lo, "won"), hi=C.c(hi, "won")))  # fmt: skip
    elif C.hold or C.nonpos:  # RP1F item 8: the automatic result is not the conclusion
        D.p(C.f("현금흐름할인법에 의한 평가대상회사의 1주당 가치는 기본 시나리오 계산값이 {b}이나, {h} 대상이므로 이 계산값을 결론으로 "
                "사용하지 않았습니다. 시나리오와 규모위험프리미엄에 따른 계산값은 {lo} ~ {hi}이며, 보류 사유와 확인할 항목은 별첨 2에 "
                "있습니다.", b=C.c(C.base_ps(), "won_s"), h=C.hold_words() if C.hold else L("1주당 가치 0 이하"),
                lo=C.c(lo, "won_s"), hi=C.c(hi, "won_s")))  # fmt: skip
    else:
        D.p(C.f("현금흐름할인법에 의한 평가대상회사의 1주당 가치는 기본 시나리오 기준 {b}이며, 시나리오와 규모위험프리미엄에 따라 "
                "{lo} ~ {hi} 범위로 산정되었습니다.", b=C.c(C.base_ps(), "won"), lo=C.c(lo, "won_s"), hi=C.c(hi, "won_s")))  # fmt: skip
    cs = consistency(C)
    wide = [k for k, r in _rel_rows(C) if _wide(r) and k != "EV/EBITDA"]
    text = (
        C.f(
            "EV/EBITDA 유사회사 배수 중앙값 기준 1주당 가치는 {e} 현금흐름할인법 결과와 {g} 차이가 있습니다. ",
            e=J(cs[1], "로"),
            g=cs[2],
        )
        if cs
        else ""
    )
    if wide:
        text += C.f("{w}는 유사회사 간 배수의 범위가 넓어 참고로만 사용하였습니다. ", w=L(" · ".join(wide)))
    text += L("평가방법별 결과를 가중평균하지 않았으며, 채택 여부와 가중치는 평가자가 판단합니다(별첨 4-①).")
    D.p(text)
    cats = _top_categories(C, 3)
    cp = _comp(C)
    text = C.f("결과에 영향이 큰 추가 검토 항목은 {c}입니다(별첨 2).", c=L(" · ".join(cats))) if cats else ""
    if (
        cp
        and "equity" in cp
        and _num(cp["equity"][1][0])
        and cp["equity"][1][0] > 0
        and cp["cash"][1][0] + cp["nonop"][1][0] >= 0.5 * cp["equity"][1][0]
    ):  # fmt: skip (the Ⅰ rule I_nonop)
        text += C.f(" 비영업자산이 주식가치의 {s}를 차지하므로 그 범위와 평가 방법을 함께 검토할 필요가 있습니다(Ⅵ-8 · Ⅹ).",
                    s=C.c(cp["nonop"][2], "pct1"))  # fmt: skip
    if text:
        D.p(text)


# ---------------------------------------------------------------- Ⅹ 평가의 한계 · 별첨 1 (item 14)
def limits(C: Ctx) -> None:
    D, L = C.D, C.L
    heading(C, 9)
    out = [("자동 계산 초안", L("공시 자료와 정해진 규칙으로 계산한 초안이며, 평가자의 검토와 서명을 거치지 않았습니다."))]
    out.append(("시세", C.price_line()))
    half = "검토 · 미감사" if C.kind != "사업보고서" else "감사"
    out.append(("재무 기준일", C.f("재무 정보는 {d} {k}({h})이며, 평가기준일까지의 변동은 영업가치 이월 외에 반영하지 않았습니다.",
                                d=C.dk(C.bs), k=L(C.kind), h=L(half))))  # fmt: skip
    mrp = C.rows_of("DT_M_Left")
    text = C.f("베타는 유사회사 회귀 베타의 설명력(R² 중앙값 {r})에 따라 신뢰도가 달라지고, 무위험수익률은 국고채 {t}년(외부평가의견서는 주로 10년)을 적용하였으며, "
               "규모위험프리미엄 구간 표 원문은 확보하지 못하였습니다.", r=C.n("BetaR2Median", "f3"), t=C.n("RfTenor", "int"))  # fmt: skip
    if mrp:
        text += C.f(" 시장위험프리미엄 {a} ~ {b}의 영향은 Ⅷ ③에 있습니다.", a=C.c(mrp[0][0], "pct2"), b=C.c(mrp[-1][0], "pct2"))
    out.append(("할인율", text))
    text = L(
        "현금성자산 · 비영업자산은 계정 이름으로 분류하였으며(보증금 · 대여금이 섞일 수 있음), 우발채무는 반영하지 않았습니다."
    )
    if C.has("AffLoanTotal"):
        text += C.f(" 계열사 대여금 등 {a}백만원을 포함하였으며, 제외하면 1주당 가치가 {b}.", a=C.n("AffLoanTotal", "mn"),
                    b=C.n("AffLoanImpact", "dwon_v"))  # fmt: skip
    out.append(("비영업자산", text))
    if C.pref:
        out.append(("우선주", C.f("우선주(발행 {n}주, 자기주식 {t}주 제외)를 보통주와 동일한 권리로 보았습니다.",
                                  n=C.n("PrefIssued", "int"), t=C.n("PrefTreasury", "int"))))  # fmt: skip
    tax = tax_range(C)
    if tax_differs(C, tax):
        out.append(("법인세율", C.f("세후영업이익에는 실효세율 {a}, 타인자본비용에는 한계세율 {b}를 적용하여 두 세율이 다릅니다.",
                                   a=_tax_words(C, tax), b=C.n("T_Kd", "pct1"))))  # fmt: skip
    ns = [r[2] for _, r in _rel_rows(C) if _num(r[2][0])]
    if ns:
        lo, hi = min(ns, key=lambda x: x[0]), max(ns, key=lambda x: x[0])
        span = C.c(lo, "int") if lo[0] == hi[0] else C.f("{a} ~ {b}", a=C.c(lo, "int"), b=C.c(hi, "int"))
        out.append(
            ("유사회사 표본", C.f("배수별 유사회사가 {s}곳이며, 업종 · 규모가 평가대상회사와 완전히 같지 않습니다.", s=span))
        )
    out.append(("추정 범위", L("매출원가와 판매비와관리비를 구분하여 추정하지 않았고, 추정 재무상태표를 작성하지 않았습니다.")))
    out.append(
        (
            "경영권 프리미엄",
            L("관찰된 경영권 거래 프리미엄(시너지 · 과다지급 포함)의 집계이며, 지분 전체 가치에 곱하지 않습니다."),
        )
    )
    if C.cap:
        out.append(("모회사 시나리오", L("모회사 시나리오(성장 · 이익률)는 사용자가 확정한 가정이며, 종속회사 지분은 시가총액으로 "
                                        "반영하였습니다.")))  # fmt: skip
    if C.sotp_kg and C.subex:  # RP1F review D1 / D17: the example close inside the SOTP value
        out.append(("종속회사 지분가치", L("상장 종속회사 지분 시가는 실제 종가가 아닌 예시 종가로 계산한 값이며 1주당 가치에 포함되어 "
                                          "있습니다. 지주회사 할인은 적용하지 않았습니다(별첨 2).")))  # fmt: skip
    if C.inp_hold:
        out.append(("입력 데이터", L("입력 데이터 이상으로 현금흐름할인법 숫자는 틀릴 수 있습니다.")))
    if C.hold:
        out.append(
            (
                "자동 결과 보류",
                L(
                    "평가대상회사는 현금흐름할인법 결과를 결론으로 쓰지 않는 대상이며(사유: "
                    + "; ".join(C.hold_reasons)
                    + "), 현금흐름할인법 숫자는 참고용 계산값입니다."
                ),
            )
        )  # fmt: skip (RP1F: a sentence, not 「사유: …」)
    for head, text in out:
        D.b(text, head=head)
    D.p(L("평가자가 아는 그 밖의 한계는 별첨 4-⑥에 작성합니다."))


def annex1(C: Ctx) -> None:
    heading(C, 10)
    for text in ASSUMPTIONS:
        C.D.numbered(C.L(text))


# ---------------------------------------------------------------- 별첨 2 · 3 · 4 (item 15)
def _rank_alt(C: Ctx, text: str) -> str:
    if not C.wait:
        return text
    for pat, rep in PRICE_TXT:
        text = pat.sub(rep, text)
    return text


def _eok(C: Ctx, text: str) -> str:
    """RP1F item 6: an amount in 「n억」 (engine judgement words) is written in 백만원 from the Excel cell of the same item
    (the operating-cash alternative = the Ⅵ-8 customer-funds cell), otherwise left out (listed in the report). KVI2 W2a
    item 16: the Excel judgement tables already say the sentences in report words (src/report/wording.eok_words), so the
    report only adds the operating-cash amount to the same words."""
    text = eok_words(text)  # an older workbook still holding the engine sentence
    if OPCASH_WORDS in text:
        op = C.op_cash()
        if op:
            text = text.replace(OPCASH_WORDS, C.f("고객 자금 성격 부채 {a}백만원만큼 현금을 영업용으로 보아 주식가치 조정에서 제외",
                                                  a=C.c(op[1], "mn")))  # fmt: skip
        else:
            C.L(OPCASH_WORDS)
    if "억" not in text:
        return text
    return EOK_ANY.sub("", text)


def _rank_price(C: Ctx, r) -> bool:
    """A rank row whose value leans on a market price (public mode before the prices are typed)."""
    if not C.wait:
        return False
    cat, item, alt = (str(r[k][0] or "") for k in (1, 2, 3))
    if cat.strip() == "우선주 처리":
        return True
    if C.subex and ("상장" in item + alt and ("종속" in item + alt or "지분" in item + alt)):
        return True
    return bool(PRICE_LEFT.search(_rank_alt(C, alt)))


def annex2(C: Ctx) -> None:
    D, L = C.D, C.L
    heading(C, 11)
    small(C, "평가자가 바꾼 가정")
    jt = [r for r in C.rows_of("JudgeTable") if r[1][0] not in (None, "")]
    if jt:
        D.p(L("자동 초안의 가정 중 평가자가 바꾼 것이며, 확정값이 엑셀 모델에 들어가 이 보고서의 숫자가 되었습니다."))
        cell = lambda c: L("" if c[0] is None else str(c[0]))  # noqa: E731 (formatted text cells of the session record)
        D.tbl([("항목", "t"), ("가정", "t"), ("자동값", "t"), ("확정값", "t"), ("이유", "t"), ("버전", "t")],
              [[L(r[1][0]), L(r[2][0]), cell(r[3]), cell(r[4]), L(r[5][0] or ""), L(r[6][0])] for r in jt],
              widths=[2.6, 3.4, 2.2, 2.2, 4.6, 1.6])  # fmt: skip
    else:
        D.p(L("평가자가 바꾼 가정은 없습니다(자동 초안 상태)."))
    small(C, "추가 검토가 필요한 항목")
    if not C.n_review:
        D.p(L("이 모델 구조(모회사 사업 현금흐름할인법 + 상장 종속회사 지분 시가)에서는 다른 선택별 1주당 차이를 자동으로 계산하지 "
              "않았습니다. 주요 가정의 영향은 Ⅷ 민감도 분석에 있습니다."))  # fmt: skip
        return
    D.p(C.f("다른 선택을 하였을 때 1주당 가치가 달라지는 항목을 영향이 큰 순서로 정리하였습니다(엑셀 모델의 진단 표와 같은 순서). "
            "추가 검토가 필요한 항목은 {n}개입니다.", n=L(str(C.n_review))))  # fmt: skip
    rows = []
    for r in C.rank:
        price = _rank_price(C, r)
        alt = L(_eok(C, _rank_alt(C, str(r[3][0] or ""))))
        rk = L(str(r[0][0]).replace("●", "").strip())
        diff = L(NEED_PRICE) if price else C.c(r[5], "num0")
        ratio = "—" if price else C.c(r[6], "pct1")
        item = L(_eok(C, _rank_alt(C, str(r[2][0] or ""))))
        rows.append([rk, L(r[1][0]), item, alt, diff, ratio])
    for r in C.other:
        rows.append(["—", L(r[0][0]), L(_eok(C, str(r[1][0]))), L(_eok(C, str(r[2][0]))), L("미산정"), "—"])
    if rows:
        D.tbl([("순위", "c"), ("구분", "t"), ("항목", "t"), ("다른 선택", "t"), ("1주당 차이", "n"), ("기본 대비", "n")], rows,
              unit="원", widths=[1.0, 2.5, 3.6, 5.6, 2.3, 1.6], size=7.5, note_cols=(3,),
              src=C.L("(출처: KVI 분석) 1주당 차이는 그 선택 하나만 바꾸어 다시 계산한 값과 기본값의 차이입니다. 재무기준일 이후 주요 "
                      "공시는 Ⅳ-3에 있습니다.")
              + (C.L(" " + START_PATH_NOTE) if any(str(r[1][0]).strip() == "기본 경로" for r in C.rank) else ""))  # fmt: skip
    nci = [r for r in C.rows_of("DiagSensTable") if str(r[0][0]).startswith("(")]
    if nci:
        small(C, "(참고) 비지배지분 차감 방법")
        D.tbl([("방법", "t"), ("값", "n"), ("1주당 가치", "n"), ("기본 대비", "n")],
              [[L(r[0][0]), C.c(r[1], "pct1" if "÷" in str(r[0][0]) else "x2"), C.c(r[2], "num0"), C.c(r[3], "num0")]
               for r in nci], unit="원", widths=[9.0, 2.4, 2.6, 2.6],
              src=C.L("(출처: KVI 분석) 기본 대비는 원 단위 미만을 버리기 전 값의 차이입니다."))  # fmt: skip


GUIDELINE = [  # 별첨 3: the 7 check items of the external valuation guideline -> chapters
    ("정보의 원천", "Ⅲ", "자료 · 원천 · 기준일"),
    ("평가대상의 분석", "Ⅳ", "재무 이력 5개 사업연도와 LTM"),
    ("평가접근법 및 평가방법", "Ⅴ · Ⅵ · Ⅶ", "적용하지 않은 방법과 사유 포함"),
    ("가치의 조정", "Ⅴ-3 · 별첨 4-④", "조정하지 않음(평가자 판단)"),
    ("가치평가의 도출", "Ⅵ-8 · Ⅷ · Ⅸ", "가중평균하지 않음"),
    ("최근 2년 내 주식 거래", "Ⅳ-3", "검토 범위 밖은 확인하지 않음"),
    ("문서화", "별첨 3 · 엑셀 모델", "가정을 바꾸면 1주당 가치까지 다시 계산되는 엑셀 모델, 항목별 점검"),
]
# RP1F item 5: the data-warning checks of the Diagnostics sheet (DiagFlagTable, engine words) in report words, by a word
# of the engine label (the label itself is not written: it carries 「FY」, 「SRP」 and comparison signs)
FLAG_WORDS = [
    ("영업손실 연도", "정상 이익률 계산 연도에 영업손실 연도 포함"),
    ("영업이익률 표준편차", "과거 영업이익률의 변동이 시나리오 폭보다 큼"),
    ("성장률 표준편차", "과거 매출액 성장률의 변동이 시나리오 폭보다 큼"),
    ("ROIC", "과거 3년 투하자본수익률이 가중평균자본비용보다 낮음"),
    ("영구현금흐름 비중", "영구현금흐름 비중이 75%를 넘거나 음수"),
    ("항목 하나의 절댓값", "주식가치 조정 항목 하나가 주식가치의 50%를 넘음"),
    ("주당 < 0", "시나리오 × 규모위험프리미엄 표에 1주당 가치가 음수인 칸이 있음"),
]


def annex3(C: Ctx) -> None:
    """별첨 3 (RP1F item 5, config/rp1.yaml rp1f.annex3): ① the guideline table ② the Excel check result ③ a short
    automatic-diagnosis summary ④ one line to the Excel sheets that hold the config sources and the check records (the
    old config-source, requirement and convergence-test tables and the pre-registration times are no longer written)."""
    D, L, m = C.D, C.L, C.m
    heading(C, 12)
    small(C, "외부평가업무 가이드라인 점검항목 대조")
    D.tbl([("점검항목", "t"), ("보고서 위치", "t"), ("비고", "t")], [[L(a), L(b), L(c)] for a, b, c in GUIDELINE],
          widths=[4.6, 4.6, 7.4])  # fmt: skip
    small(C, "엑셀 모델 점검 결과")
    ck = C.rows_of("CheckTable")
    cnt: dict = {}
    for r in ck:
        cnt[r[1][0]] = cnt.get(r[1][0], 0) + 1
    ko = lambda k: CHECK_KO.get(k, str(k))  # noqa: E731
    D.p(
        L(
            f"전체 점검 결과는 「{ko(m.val('MasterCheck'))}」이며, 점검 항목별로는 "
            + " · ".join(f"{ko(k)} {v}건" for k, v in sorted(cnt.items(), key=lambda x: str(x[0])))
            + "입니다."
        )
    )
    for r in ck:
        if r[1][0] in ("WARN", "ERR", "DIFF"):
            D.b(L(f"{ko(r[1][0])}: {r[0][0]}"))
    small(C, "자동 진단 요약")
    for text in diagnosis_summary(C):
        D.b(text)
    have = [sh for sh in ("Inputs", "Checks", "Convergence", "Diagnostics") if sh in m.wb.sheetnames]
    D.p(C.L("설정값별 출처와 점검 기록은 엑셀 모델(" + C.xlsx.name + ")의 " + " · ".join(f"「{sh}」" for sh in have)
            + " 시트에 있습니다."))  # fmt: skip


def diagnosis_summary(C: Ctx) -> list[str]:
    """RP1F item 5: three to five 「~입니다」 sentences from the Diagnostics cells (every number an Excel cell): the
    validity check of the base value, the DCF against the peer quartiles, the data warnings, the weight of the equity
    adjustments, and one line for a special path (loss path, turnaround, SOTP check, mis-tagged debt, peers not usable)."""
    L, out = C.L, []
    if not C.has("DiagHeadline"):
        return [L("이 모델 구조에서는 자동 진단을 계산하지 않았습니다.")]
    if C.inp_hold:
        from src.workbench.display import INPUT_LABEL_LONG

        out.append(C.f("입력 데이터 확인이 필요하여 현금흐름할인법의 기준값을 표시하지 않았습니다({x}).", x=L(INPUT_LABEL_LONG)))
    elif C.hold:
        out.append(C.f("현금흐름할인법 기준값은 유효성 점검에서 {h}로 판정되었습니다.", h=C.hold_words()))
    else:
        out.append(L("현금흐름할인법 기준값을 결론으로 쓰지 못하게 하는 사유는 유효성 점검에서 없었습니다."))
    if C.has("DiagDcf") and C.has("DiagQ25") and C.has("DiagQ75"):
        d, q1, q3 = C.v("DiagDcf"), C.v("DiagQ25"), C.v("DiagQ75")
        basis = L(str(C.v("DiagPeerBasis") or "EV/EBITDA"))
        if str(C.v("DiagLightPeer")) == "회색" or not all(_num(x) for x in (d, q1, q3)):
            out.append(
                C.f(
                    "유사회사 {b} 배수 기준 1주당 가치의 범위를 해석할 수 없어 현금흐름할인법 결과와 비교하지 않았습니다.",
                    b=basis,
                )
            )
        else:
            where = " 안에 있습니다" if q1 <= d <= q3 else ("보다 낮습니다" if d < q1 else "보다 높습니다")
            out.append(C.f("현금흐름할인법 1주당 가치 {d} 유사회사 {b} 배수 기준 1주당 가치의 1사분위 ~ 3사분위({a} ~ {z})" + where
                           + ".", d=J(C.n("DiagDcf", "ps"), "은"), b=basis, a=C.n("DiagQ25", "won_s"),
                           z=C.n("DiagQ75", "won_s")))  # fmt: skip
    if C.has("DiagFlagTable"):
        rows = C.rows_of("DiagFlagTable")
        on = [r for r in rows if r[1][0] == "해당"]
        names = [next((w for k, w in FLAG_WORDS if k in str(r[0][0])), None) for r in on]
        if not on:
            out.append(C.f("데이터 이상 신호는 점검 {n}개 중 해당하는 것이 없습니다.", n=L(str(len(rows)))))
        else:
            out.append(C.f("데이터 이상 신호는 점검 {n}개 중 {k}개입니다({w}).", n=L(str(len(rows))), k=L(str(len(on))),
                           w=L(" · ".join(x for x in names if x) or "엑셀 모델 「Diagnostics」 시트 참조")))  # fmt: skip
    cp = _comp(C)
    if cp and "equity" in cp and _num(cp["equity"][1][0]):
        if cp["equity"][1][0] > 0:
            out.append(C.f("이자부부채 등을 차감하기 전 기준으로 주식가치에서 영업가치가 {e}, 현금성자산이 {c}, 비영업자산이 {n}를 차지합니다(Ⅵ-8).",
                           e=C.c(cp["ev"][2], "pct1"), c=C.c(cp["cash"][2], "pct1"), n=C.c(cp["nonop"][2], "pct1")))  # fmt: skip
        else:
            out.append(L("주식가치가 0 이하여서 주식가치 조정 항목별 비중은 계산하지 않았습니다(Ⅵ-8)."))
    special = []
    if C.has("DiagLossText"):
        special.append(L("적자 경로로 진단하였으며, 유사회사 EV/Sales 범위와 흑자 전환을 가정한 현금흐름할인법의 결과는 엑셀 모델 "
                         "「Diagnostics」 시트에 있습니다."))  # fmt: skip
    if C.has("DiagTurnLtm"):
        special.append(C.f("최근 12개월 영업이익률({a})이 5년 중앙값({b})과 크게 달라, 정상 영업이익률을 최근 12개월 이익률로 바꾸면 1주당 가치는 "
                           "{c}입니다(후보이며, 기본값은 5년 중앙값입니다).", a=C.n("DiagTurnLtm", "pct1"),
                           b=C.n("DiagTurnM0", "pct1"), c=C.n("DiagTurnPS", "ps")))  # fmt: skip
    if C.has("DiagSotpGuard") and C.v("DiagSotpGuard") not in (None, "해당 없음"):
        special.append(L("SOTP 점검에 해당하여 기준값을 보류하였습니다(" + str(C.v("DiagSotpGuard")) + ")."))
    mt = [r for r in C.rows_of("DiagMistagTable") if r[0][0] not in (None, "", "없음")]
    if mt:
        special.append(C.f("원문 재무상태표의 차입금 줄이 공시 표준 계정에서 다른 계정으로 와서 이자부부채에 더하였습니다({t}).",
                           t=L("; ".join(f"{r[0][0]} {r[2][0]}" for r in mt))))  # fmt: skip
    if C.has("DiagPeerValid") and C.v("DiagPeerValid") == 0 and not any("해석할 수 없어" in x for x in out):
        special.append(L("유사회사 범위를 해석할 수 없는 경우에 해당합니다(엑셀 모델 「Diagnostics」 시트 참조)."))
    return out + special[: max(1, 5 - len(out))]


def annex4(C: Ctx) -> None:
    D, L = C.D, C.L
    heading(C, 13)
    D.p(L("본문에서 「(별첨 4-①)」처럼 참조한 판단 문단을 평가자가 작성하는 곳입니다. 자동 문장은 넣지 않았습니다."))
    for i, title in enumerate(MEMO_KEY):
        docfmt.para(D.d, L(f"별첨 4-{CIRCLED[i]}  {title}"), size=9.5, bold=True, color=docfmt.INK, before=6, after=2)
        D.human(title, GUIDE[title])
