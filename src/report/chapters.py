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

from src.report import docfmt
from src.report.build import (
    CHECK_KO,
    FORBIDDEN,
    MEMO_KEY,
    P7B_PREREG,
    PREREG,
    PRICE_WAIT,
    WITHHELD,
    _srp_cite_summary,
    git_record,
)
from src.report.docfmt import Row
from src.report.josa import J
from src.report.wording import basis_word, date_ko, prem_method, prem_reason, structure_words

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
    "공시 자료(DART) · 금리(한국은행 ECOS) · 업종 통계(한국거래소)는 신뢰할 수 있는 원천에서 입수하였으나, 그 정확성과 완전성을 "
    "검증하는 절차는 수행하지 않았습니다.",
    "추정은 정해진 규칙에 따른 것이며, 미래의 실적이 추정과 일치함을 보증하지 않습니다. 추정과 실제 결과 사이에는 중요한 차이가 "
    "발생할 수 있습니다.",
    "재무제표에 대한 감사 · 검토 절차를 수행하지 않았으며, 자산의 실재성 · 소유권 · 담보 제공 여부를 확인하지 않았습니다.",
    "본 보고서는 투자 권유가 아니며, 다른 목적으로 이용하거나 제3자에게 배포할 수 없습니다.",
]
# 별첨 2: a value carrying a market price is not written in the public mode before the person types the prices
PRICE_TXT = [
    (re.compile(r"우선주 시가 [\d,.]+억(?:원)?을 빼고"), "우선주를 시가로 차감하고"),
    (re.compile(r"시가총액의 [\d.]+%"), "시가총액 대비 비중(시세 입력 필요)"),
]
PRICE_LEFT = re.compile(r"(시가|종가|VWAP)\D{0,8}\d")
NEED_PRICE = "시세 입력 필요"
# item 16: the alternative 「3년 평균 기준」 keeps its start margin to the end (no convergence toward the peer margin,
# src/valuation/company_dcf.py forecast: conv = 0 without v2), so a lower start margin and growth can still give a higher
# value (the engine result is right -> a footnote, reports/rp1_report.md)
START_PATH_NOTE = (
    "「기본 경로」 항목의 다른 선택(3년 평균 기준)은 영업이익률을 유사회사 쪽으로 수렴시키지 않고 출발 이익률을 끝까지 "
    "유지하므로, 출발 이익률 · 성장률이 기본 경로보다 낮아도 1주당 가치가 높게 나올 수 있습니다."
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
        self.pref = _num(self.v("PrefIssued")) and self.v("PrefIssued") > 0
        sub = cfg["nci"]["subsidiary"]["name"] if self.cap else ""
        self.struct = (
            f"SOTP: 모회사 사업 현금흐름할인법 + 상장 종속회사({sub}) 지분 시가 + 모회사 순현금 · 비영업자산"
            if self.sotp_rf
            else structure_words(cfg)
        )
        self.kind = {"06": "반기보고서", "12": "사업보고서"}.get(self.bs[5:7], "분기보고서")
        self.fc = _Sheet(m, "Forecast", "추정 (기초")
        self.rank = [r for r in m.rng("DiagRankTable") if r[0][0] not in (None, "")] if "DiagRankTable" in m.names else []
        self.rank = [r for r in self.rank if isinstance(r[5][0], (int, float)) or r[1][0]]
        other = [r for r in m.rng("DiagOtherTable") if r[0][0] not in (None, "")] if "DiagOtherTable" in m.names else []
        self.post = [r for r in other if r[0][0] == "기준일 뒤 주요 공시"]
        self.other = [r for r in other if r[0][0] not in ("보고서 서술 칸", "기준일 뒤 주요 공시")]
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
            if str(ws.cell(r, 1).value or "").startswith("포함 유사회사 수") and _num(ws.cell(r, 3).value):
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

    def price_line(self) -> str:
        """The price kind (cover notice, Ⅰ and Ⅹ)."""
        if self.wait:
            return self.L("시세는 예시 입력값이며 실제 종가가 아닙니다. 시세에 기반한 값은 시세를 입력하면 표시합니다.")
        if self.psrc is None:
            return self.L("시세는 한국거래소 통계정보의 평가기준일 값입니다.")
        return self.L(
            f"시세는 사용자가 입력한 값입니다(시세 날짜 {self.pdate})." if self.pdate else "시세는 사용자가 입력한 값입니다."
        )


class _Sheet:
    """The Forecast block (head row = 「추정 (기초 열 …」): period columns, row numbers by label, explicit / fade flags."""

    def __init__(self, m, sheet: str, head: str):
        self.m, self.sh = m, sheet
        ws = m.wb[sheet]
        self.hr = next(r for r in range(1, ws.max_row + 1) if str(ws.cell(r, 1).value or "").startswith(head))
        self.cols = [c for c in range(4, ws.max_column + 1) if ws.cell(self.hr, c).value]
        self.labels = {str(ws.cell(self.hr, c).value): c for c in self.cols}
        self.rows = {}
        for r in range(self.hr + 1, min(ws.max_row, self.hr + 40) + 1):
            lab = str(m._cell(sheet, ws.cell(r, 1)) or "").strip()
            if lab and lab not in self.rows:
                self.rows[lab] = r
        er = self.rows.get("명시 구간(1/0)")
        self.explicit = [c for c in self.cols if er and ws.cell(er, c).value == 1] or self.cols[:7]
        self.fade = [c for c in self.cols if c not in self.explicit]

    def head(self, c: int) -> str:
        return str(self.m.wb[self.sh].cell(self.hr, c).value)

    def row(self, label: str, prefix: bool = False) -> int | None:
        if label in self.rows:
            return self.rows[label]
        if prefix:
            return next((r for lab, r in self.rows.items() if lab.startswith(label)), None)
        return None

    def get(self, r: int, c: int):
        ws = self.m.wb[self.sh]
        return (ws.cell(r, c).value, f"{self.sh}!{ws.cell(r, c).coordinate}")


def _label_row(m, sheet: str, label: str, prefix: bool = True, rows=range(1, 200)) -> int | None:
    ws = m.wb[sheet]
    for r in rows:
        if r > ws.max_row:
            break
        a = str(m._cell(sheet, ws.cell(r, 1)) or "").strip()  # the whole text of a shortened label
        if a == label or (prefix and a.startswith(label)):
            return r
    return None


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
            ("작성", "Korea Valuation Insights (자동 계산 초안)"),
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
    from src.workbench.display import INPUT_BAND, INPUT_LABEL_LONG

    D, L = C.D, C.L
    heading(C, 0)
    lo, hi = C.grid_lo_hi()
    big = L(INPUT_LABEL_LONG) if C.inp_hold else C.c(C.base_ps(), "won")
    D.paired = set()
    docfmt.headline(
        D.d,
        D.w(C.L("1주당 가치 (현금흐름할인법, 기본 시나리오)")),
        big,
        D.w(C.f("범위 {lo} ~ {hi}", lo=C.c(lo, "won"), hi=C.c(hi, "won"))),
        D.w(C.f("비관 ~ 낙관 시나리오 × 규모위험프리미엄 {a} ~ {b}", a=C.c(C.srp[0], "pct2"), b=C.c(C.srp[-1], "pct2"))),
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
            ("영구현금흐름 비중", C.n("TVShare", "pct1"), "영업가치 대비"),
        ],
    )
    if C.inp_hold:
        D.note(L(INPUT_BAND + ". 아래 장의 현금흐름할인법 숫자는 보류 전 계산값입니다(원문 재무상태표 확인 필요)."))
    if C.hold:
        D.note(L("자동 결과 보류 — 사유: " + "; ".join(C.hold_reasons) + ". 아래 숫자는 참고용 계산값입니다(별첨 3)."))

    small(C, "평가방법별 1주당 가치")
    rows = [
        Row(
            [L("현금흐름할인법"), L("—") if C.inp_hold else C.c(lo, "num0"),
             L(INPUT_LABEL_LONG) if C.inp_hold else C.c(C.base_ps(), "num0"), L("—") if C.inp_hold else C.c(hi, "num0"),
             L("결론에 반영")],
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
                "규모위험프리미엄 {s}, 상대가치의 경우 유사회사 배수의 중앙값이며, 하단 · 상단은 각각 비관 · 낙관 시나리오(현금흐름할인법)와 "
                "1사분위 · 3사분위(상대가치)입니다.", s=C.c(C.srp[0], "pct2")),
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
    return C.c(b, "won"), C.c(ev[8], "won"), C.R.derived(gap, "pct1", [b[1], ev[8][1]])


def _comp(C: Ctx) -> dict:
    """The DiagCompTable rows by their first word (general path only): cash, nonop, debt, nci, equity."""
    out = {}
    for r in C.rows_of("DiagCompTable"):
        lab = str(r[0][0] or "")
        for key, word in (("cash", "+ 현금성"), ("nonop", "+ 비영업"), ("debt", "− 총차입금"), ("nci", "− 비지배"),
                          ("ev", "영업가치"), ("equity", "= 주식가치")):  # fmt: skip
            if lab.startswith(word) and key not in out and _num(r[1][0]):
                out[key] = r
    return out if {"cash", "nonop", "debt", "ev"} <= set(out) else {}


def _neg_fcf_years(C: Ctx) -> list[str]:
    r = C.fc.row("잉여현금흐름", prefix=True)
    if not r:
        return []
    return [C.fc.head(c) for c in C.fc.explicit if _num(C.fc.get(r, c)[0]) and C.fc.get(r, c)[0] < 0]


def _margin_drop(C: Ctx) -> bool:
    rv, re_ = C.fc.row("매출"), C.fc.row("영업이익(EBIT)")
    if not rv or not re_ or len(C.fc.explicit) < 2:
        return False
    a, z = C.fc.explicit[0], C.fc.explicit[-1]
    v = [C.fc.get(rv, a)[0], C.fc.get(re_, a)[0], C.fc.get(rv, z)[0], C.fc.get(re_, z)[0]]
    if not all(_num(x) for x in v) or v[0] <= 0 or v[2] <= 0:
        return False
    return v[3] / v[2] - v[1] / v[0] < -0.03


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
        if C.has("M0V2") and C.has("MarginConvAmt"):
            first = C.f("영업이익률은 출발 정상 이익률 {m0}에서 {end}년까지 {d}만큼 유사회사 수준 쪽으로 낮아지는 것으로 가정하였고",
                        m0=C.n("M0V2", "pct1"), end=C.n("ExplicitEnd", "year"), d=C.n("MarginConvAmt", "pp1"))  # fmt: skip
        else:
            first = C.L("추정 마지막 해의 영업이익률이 첫해보다 낮아지는 것으로 가정하였고")
        cap = (C.f(", CAPEX는 매출액의 {r}(최근 3년 평균)를 적용하였습니다", r=C.n("CapexRatio", "pct1"))
               if C.has("CapexRatio") and not C.cap else "")  # fmt: skip
        tail = (
            C.f(". 이에 따라 {y} 잉여현금흐름이 음수입니다(Ⅵ-3 · 4).", y=C.L(" · ".join(C.D.w(y) for y in neg)))
            if neg
            else C.L("(Ⅵ-3 · 4).")
        )
        if not cap:  # without the CAPEX clause the margin clause ends the sentence
            first = first.replace("가정하였고", "가정하였습니다")
        out.append(("영업이익률 하락 및 CAPEX 가정" if cap else "영업이익률 하락 가정", first + cap + tail))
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
                       t=C.n("RfTenor", "int"), s=C.c(C.srp[0], "pct2"), a=C.c(dtg[1][0], "won"), c=C.n("SRP_Cite", "pct2"),
                       b=C.c(dtg[0][-1], "won")))  # fmt: skip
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
    D.kv([("회사명", L(C.name)), ("시장 · 종목코드", L(f"{C.market} {C.code}")), ("평가 구조", L(C.struct))])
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
            ("가치 기준", L("1주당 가치 추정(가치산정, 가정 하의 예시). K-IFRS 1113 · 자본시장법의 '공정가치(공정가액)'가 아님")),
            ("평가 전제", L(eng["premise"])),
            ("평가 구조", L(C.struct)),
            ("시세 입력", L(price)),
            ("작성 방식", L("엑셀 모델(수식이 살아 있는 모델)의 계산값을 자동으로 옮긴 초안. 판단 문단은 별첨 4 평가자 작성란")),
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
        [L("경영권 프리미엄"), L("KVI 경영권 프리미엄 DB(KIND 서식 71207 · 71209, 주 표본 n=510) 집계값" if C.has("Block_q1")
                                 else WITHHELD), "—"],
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

    def row(self, label: str) -> int | None:
        return _label_row(self.C.m, "FS_Hist", label, rows=range(7, 32))

    def get(self, r: int, c: int):
        return self.C.cell("FS_Hist", r, c)


def _ratio_rows(C: Ctx) -> tuple[dict, dict]:
    """The Forecast 「기초 비율」 table: {year: column} from its head row (2023A ...) and {label: row}."""
    ws = C.m.wb["Forecast"]
    for r in range(3, 40):
        heads = {c: str(ws.cell(r, c).value or "") for c in range(3, 9)}
        yrs = {int(h[:4]): c for c, h in heads.items() if re.fullmatch(r"20\d\dA", h)}
        if len(yrs) >= 2:
            labs = {}
            for rr in range(r + 1, r + 14):
                a = str(C.m._cell("Forecast", ws.cell(rr, 1)) or "").strip()
                if a:
                    labs[a] = rr
            return yrs, labs
    return {}, {}


def _margin_cells(C: Ctx) -> dict:
    """{year: (value, address)} of the Forecast row 「영업이익률 FY2021~2025」 (auto drafts)."""
    r = _label_row(C.m, "Forecast", "영업이익률 FY", rows=range(20, 45))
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


def _peer_ltm(C: Ctx, word: str):
    for r in range(4, 14):
        if str(C.m.wb["Peers"].cell(r, 1).value or "").startswith(word):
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
    struct_src = facts.get("structure_source")
    rows.append(("결산월 · 재무 기준", L((f"{acc}월 · " if acc else "") + f"{C.basis}재무제표"
                                     + (f" ({struct_src})" if struct_src else ""))))  # fmt: skip
    if C.has("CommonIssued"):
        sh = C.f("보통주 {a}주 · 우선주 {b}주 · 자기주식 보통주 {c}주 · 우선주 {d}주", a=C.n("CommonIssued", "int"),
                 b=C.n("PrefIssued", "int"), c=C.n("CommonTreasury", "int"), d=C.n("PrefTreasury", "int"))  # fmt: skip
        rows.append((C.L(f"주식 수 ({date_ko(C.bs, table=True)})"), sh))
    rows.append(("주요 사업", L("사업보고서 「사업의 내용」 참조")))
    D.kv(rows)
    for line in company_facts(C):
        D.b(line)
    D.src(C.L(f"(출처: DART 사업보고서 · {C.kind})"))

    section(C, 3, 2)
    history(C)
    section(C, 3, 3)
    recent_shares(C)


def company_facts(C: Ctx) -> list[str]:
    return [C.L(EMOJI.sub("", x)).strip() for x in _facts(C)]


def _facts(C: Ctx) -> list[str]:
    L = C.L
    if C.cap:
        sub = C.cfg["nci"]["subsidiary"]
        return [
            L(f"{C.market} 상장. 연결 보고부문 2개: 모회사(패키지 사업)와 종속회사 {sub['name']}(KOSDAQ 474610, 상장) — 2026 "
              "반기보고서 주석 1 · 31(20260814001631)"),
            C.f("모회사 지분율 {s}, 위임 포함 의결권 {v} → 사실상 지배(연결)", s=C.n("Stake", "pct1"),
                v=C.R.num(sub["voting_with_proxy"], "pct1", "config:nci.subsidiary.voting_with_proxy", "config")),
            L("2026년 주식 사건: 주주배정 유상증자 납입(2026-06-26), 무상증자 1:1(신주 상장 2026-08-18), 자기주식 소각(2026-09-11) — "
              "무상증자결정 20260710000266, 주식소각결정 20260908900177"),
        ]  # fmt: skip
    if C.auto:
        out = [L(EMOJI.sub("", str(x))) for x in C.cfg["report"]["facts"]]
        if C.has("PeerWords"):
            out.append(L("유사회사: " + str(C.m.val("PeerWords"))))
        return out
    return [
        L(f"{C.market} 상장, 단일 보고부문(제약). 상장 종속회사 없음(타법인 출자현황 확인)"),
        C.f("우선주 3종(상장 2종) — 반기보고서 「주식의 총수」 기준. 1주당 가치의 분모는 보통주와 우선주 유통주식수 합계 {n}주(동일한 "
            "권리 가정)", n=C.n("Shares", "int")),
        L(f"재무상태표일 뒤 사건: {C.cfg['bridge']['post_bs_event']}"),
    ]  # fmt: skip


def history(C: Ctx) -> None:
    D, L = C.D, C.L
    H = _Hist(C)
    yrs, labs = _ratio_rows(C)
    margins = _margin_cells(C)
    ltm_rev, ltm_op = _peer_ltm(C, "매출("), _peer_ltm(C, "영업이익(")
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

    rev = line("매출액", H.row("매출액"), ltm=ltm_rev, role="sub")
    line("영업이익", H.row("영업이익"), ltm=ltm_op, role="sub")
    if margins and all(y in margins for _, y in H.fy):
        rows.append(Row([L("영업이익률")] + [C.c(margins[y], "pct1") for _, y in H.fy] + ["—"], role="indent"))
    for label, key, fmt in (("CAPEX ÷ 매출액", "CAPEX ÷ 매출", "pct1"), ("감가상각비 ÷ 매출액", "D&A ÷ 매출", "pct1"),
                            ("재고자산 회전일수", "재고 회전일수", "day0")):  # fmt: skip
        r = next((rr for lab, rr in labs.items() if lab.startswith(key)), None)
        if r and yrs:
            vals = [C.c(C.cell("Forecast", r, yrs[y]), fmt) if y in yrs else "—" for _, y in H.fy]
            rows.append(Row([L(label)] + vals + ["—"]))
    debt_r = H.row("총차입금")
    debt = line("이자부부채", debt_r, ltm=H.get(debt_r, H.half) if debt_r and H.half else None)
    lease_r = H.row("리스부채")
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
        out.append(("영업이익률", C.f("영업이익률은 {lo} ~ {hi} 범위로, 유사회사 중앙값({p})" + word, lo=C.c(lo, "pct1"),
                                     hi=C.c(hi, "pct1"), p=C.n("PeerMarginV2", "pct1"))))  # fmt: skip
    big = []
    r = next((rr for lab, rr in labs.items() if lab.startswith("CAPEX ÷ 매출")), None)
    if r:
        big = [y for y, c in sorted(yrs.items()) if _num(C.cell("Forecast", r, c)[0]) and C.cell("Forecast", r, c)[0] >= 0.2]
    jump = None
    if debt:
        for i in range(1, len(debt)):
            a, b = debt[i - 1][0], debt[i][0]
            if _num(a) and _num(b) and a > 0 and b > 2 * a:
                jump = (H.fy[i][1], debt[i])
    if big or jump:
        text = C.f("{y}에 CAPEX가 매출액의 20% 이상 집행되었고", y=L(" · ".join(f"{y}년" for y in big))) if big else ""
        if jump:
            text += (", " if text else "") + C.f("{y}년에는 이자부부채가 {d}백만원으로 늘었습니다.", y=L(str(jump[0])),
                                                 d=C.c(jump[1], "mn"))  # fmt: skip
        else:
            text += L(".")
        out.append(("대규모 투자 연도", text))
    return out


def recent_shares(C: Ctx) -> None:
    D, L = C.D, C.L
    rows = []
    issue = [r for r in C.other if "증권" in str(r[1][0]) or "발행" in str(r[0][0])]
    if issue:
        for r in issue:
            rows.append([L("희석증권 · 유상증자 · 사채"), L(f"{r[1][0]} — {r[2][0]}"), L("DART 공시 목록")])
    else:
        rows.append([L("희석증권 · 유상증자 · 사채"), L("미수집(받아 둔 자료에 점검 결과 없음)"), "—"])
    for r in C.post:
        title, text = str(r[1][0]), str(r[2][0])
        if "건(제목만" in title + text:  # the engine's summary line repeats the rows above it
            continue
        text = re.sub(
            r"(?<!\d)(20\d{2})(\d{2})(\d{2}) 접수번호 ", lambda m: date_ko(f"{m[1]}-{m[2]}-{m[3]}") + " 접수, 접수번호 ", text
        )
        text = re.sub(
            r" — 재무상태표\(\d+/\d+\) 뒤 사건, 반영 여부 판단$",
            ". 재무상태표일 뒤 사건으로, 가치 반영 여부는 평가자가 판단합니다",
            text,
        )
        rows.append([L("재무기준일 이후 공시"), L(f"{title} — {text}"), L("DART 공시 목록")])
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
    rows.append([L("재무기준일 이전 2년간 지분 거래"), L("미수집(받아 둔 자료 범위 밖)"), "—"])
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
    D.b(L("배당정책 · 배당성향에 대한 검토가 필요한 방법으로, KVI는 계산하지 않으며 채택 여부는 평가자 판단 항목으로 남겼습니다."),
        head="배당할인법")  # fmt: skip
    D.b(L("자산 재평가 자료가 없어 장부 순자산가치를 참고로만 제시하였습니다."), head="자산 접근법(재평가 순자산)")
    if C.wait:
        D.b(L("주가 미입력: 대상 회사 종가를 넣지 않아 시장가격을 비교 기준으로 사용하지 않았습니다. 계산에 사용한 화면의 예시 시세는 실제 "
              "종가가 아니며, 시장가격 · 블록 거래가 · 시장 가격 전제(역산)는 주가를 넣으면 표시합니다."), head="시장가격")  # fmt: skip
    elif C.psrc is None:
        D.b(C.f("평가기준일 종가 {c} · 20거래일 VWAP {v}(한국거래소 통계정보)는 비교 기준으로만 사용하였습니다.",
                c=C.n("Close", "won"), v=C.n("VWAP20", "won")), head="시장가격")  # fmt: skip
    else:
        D.b(C.f("사용자가 입력한 시세(종가 {c} · 20거래일 VWAP {v}{d})는 비교 기준으로만 사용하였습니다.", c=C.n("Close", "won"),
                v=C.n("VWAP20", "won"), d=L(f", 시세 날짜 {C.pdate}") if C.pdate else ""), head="시장가격")  # fmt: skip
    section(C, 4, 3)
    D.p(L("지배권 프리미엄과 시장성 할인은 적용하지 않았으며, 적용 여부는 평가자 판단 항목입니다(별첨 4-④). 경영권 거래 프리미엄 통계는 "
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
    text = C.f("경영권 프리미엄 DB(주 표본 n=510, 집계값만)의 적용 방식은 {m}입니다({r}). ", m=L(prem_method(C.v("PremMethod"))),
               r=L(prem_reason(C.v("PremReason"))))  # fmt: skip
    text += C.f("평가기준일 시가총액 백분위는 {p}입니다" + ("(고정값이며, 입력한 주가로 바뀌지 않습니다)" if C.has("PremPctFixed") else "")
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
              src="(출처: KVI 경영권 프리미엄 DB 집계) 관찰된 경영권 거래 프리미엄(시너지 · 과다지급 포함)이며, 지분 전체 가치에 "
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
    r = fc.row("매출 성장률")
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
        D.p(L("모회사 매출액은 사용자가 확정한 시나리오(Inputs 표 3)의 FY2026 매출액과 연도별 성장률을 적용하였습니다. 증권사 열은 "
              "증권사 추정치에서 종속회사 단순 가정을 뺀 파생값으로 참고용입니다."))  # fmt: skip
    elif first:
        text = C.f("매출액은 {a} 성장률 {g0}에서 출발하여", a=_period(C, fc.explicit[0]), g0=C.c(first, "pct1"))
        if reach:
            text += C.f(
                " {y}년에 영구성장률({g}) 수준에 도달하도록 직선으로 체감시켰습니다.", y=_fy(C, reach), g=C.n("GEff", "pct1")
            )
        else:
            text += L(" 추정기간 동안 영구성장률 쪽으로 체감시켰습니다.")
        if C.has("PlanHistCAGR"):
            text += C.f(" 과거 5년 매출액 연평균 성장률은 {h}입니다.", h=C.n("PlanHistCAGR", "pct1"))
        D.p(text)
    scenario_table(C)
    plan_reference(C)

    section(C, 5, 3)
    if C.has("M0V2") and C.has("PeerMarginV2") and C.has("ConvShare"):
        D.p(C.f("정상 영업이익률은 최근 5년 영업이익률 중앙값 {m0}에서 출발하여, {end}년까지 유사회사 영업이익률 중앙값({peer}) 쪽으로 "
                "차이의 {s}만큼 이동({d})하도록 가정하였습니다. 수렴 구간과 영구현금흐름에는 이동 후의 이익률을 적용하였습니다.",
                m0=C.n("M0V2", "pct1"), end=C.n("ExplicitEnd", "year"), peer=C.n("PeerMarginV2", "pct1"),
                s=C.n("ConvShare", "pct0"), d=C.n("MarginConvAmt", "pp1")))  # fmt: skip
    elif C.cap:
        D.p(L("모회사 정상 영업이익률은 시나리오(Inputs 표 3)의 값을 적용하였습니다."))
    elif C.has("HistMargin"):
        D.p(C.f("정상 영업이익률은 최근 3년 평균 영업이익률 {m}를 적용하였습니다.", m=C.n("HistMargin", "pct1")))
    cand = C.rows_of("DiagCandTable")
    if cand and not C.cap:
        D.p(L("정상 영업이익률 후보별 1주당 가치는 다음과 같습니다(표시만, 기본값은 바꾸지 않음)."))
        rows = []
        for r in cand:
            base = _num(r[3][0]) and abs(r[3][0]) < 0.5
            rows.append(Row([L(r[0][0]), C.c(r[1], "pct1"), C.c(r[2], "num0"), C.c(r[3], "num0")],
                            role="result" if base else None))  # fmt: skip
        D.tbl([("후보", "t"), ("영업이익률", "n"), ("1주당 가치", "n"), ("기본 대비", "n")], rows, unit="원",
              widths=[9.4, 2.4, 2.4, 2.4], src="(출처: KVI 분석) 굵은 줄이 기본값입니다.")  # fmt: skip
    conv = next((r for r in C.rank if str(r[1][0]).strip() == "이익률 수렴" and "100%" in str(r[3][0])), None)
    if conv:
        D.p(C.f("(참고) 수렴 비율을 100%로 하면 1주당 가치 차이는 {d}입니다(기본 대비 {r}, 별첨 2).", d=C.c(conv[5], "won"),
                r=C.c(conv[6], "pct1")), size=8.5)  # fmt: skip
    D.p(L("과거 이익에 대한 정상화 조정은 하지 않았으며, 필요 여부는 평가자가 판단합니다(별첨 4-②)."))

    section(C, 5, 4)
    D.p(L("감가상각비 · CAPEX · 순운전자본 및 법인세의 추정 가정은 다음과 같습니다."))
    rows = []
    yrs, _ = _ratio_rows(C)
    span = L(f"{min(yrs)} ~ {max(yrs)}년") if yrs else L("최근 3년")
    if C.cap and C.has("LifeM") and C.has("LifeB"):
        rows.append([L("감가상각비"), L("기존 자산 + 유지 CAPEX 상각 + 신규 공장 상각"),
                     C.f("기존 자산은 FY2025 수준, 유지 CAPEX는 {a}년, 신규 공장(건물)은 {b}년 정액 상각", a=C.n("LifeM", "int"),
                         b=C.n("LifeB", "int"))])  # fmt: skip
    elif C.has("DnaRatio"):
        rows.append([L("감가상각비"), C.f("매출액의 {r}", r=C.n("DnaRatio", "pct1")),
                     C.f("{s} 평균 감가상각비 ÷ 매출액(재무제표 주석 값). 수렴 구간은 CAPEX와 함께 재투자로 대신함", s=span)])  # fmt: skip
    if C.has("CapexRatio"):
        rows.append([L("CAPEX"), C.f("매출액의 {r}", r=C.n("CapexRatio", "pct1")),
                     C.f("{s} 평균 CAPEX(유형 + 무형) ÷ 매출액. 수렴 구간은 세후영업이익 × 영구성장률 ÷ 신규투자수익률({k})을 "
                         "재투자로 차감", s=span, k=C.n("RONIC", "pct1"))])  # fmt: skip
    if C.has("DSO"):
        rows.append([L("순운전자본"), C.f("회전일수: 매출채권 {a} · 재고자산 {b} · 매입채무 {c}", a=C.n("DSO", "day0"),
                     b=C.n("DIO", "day0"), c=C.n("DPO", "day0")),
                     C.f("{s} 평균 회전일수. 기초 순운전자본 {n}백만원({d})", s=span, n=C.n("NWC_Open", "mn"),
                         d=C.dk(C.bs, table=True))])  # fmt: skip
    tax = tax_range(C)
    if tax:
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
    r = C.fc.row("실효세율", prefix=True)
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
    D.tbl(heads, rows, widths=[8.6] + [2.0] * len(sn), src="(출처: KVI 분석, 엑셀 Inputs 표 3)")


def plan_reference(C: Ctx) -> None:
    """Ⅵ-2 (참고): the forecast against the history (PlanCheck) and the achieved rates of SPAC-merger opinions (P5-B)."""
    D, L = C.D, C.L
    pc = C.rows_of("PlanCheck")
    if pc:
        small(C, "(참고) 과거 실적 대비 추정 비교")
        D.tbl([("구분", "t"), ("값", "n")],
              [[L(str(r[0][0]).strip()), C.c(r[2], "pp" if str(r[0][0]).strip().startswith("차이") else "pct1")] for r in pc],
              widths=[12.6, 2.4],
              src="(출처: KVI 분석) 차이는 사실로만 표시하며, 괴리 경고 기준은 정하지 않았습니다.")  # fmt: skip
    ach = C.rows_of("P5bAchTable")
    cg = C.rows_of("P5bCagrTable")
    if not ach or not cg or not C.has("PlanBand"):
        return
    small(C, "(참고) 외부평가 추정의 실제 달성률")
    D.p(L("스팩 합병 외부평가의견서 추정의 실제 달성률(실적 ÷ 추정)은 다음과 같습니다. 중앙값 [1사분위, 3사분위] (건수)."))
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
        src="(출처: KVI 외부평가의견서 집계) 달성률은 추정이 분모라 높은 추정일수록 낮게 나오는 기계적 성분이 있으며, 추정을 "
            "자동으로 낮추거나 경고 판정하지 않습니다.",
    )  # fmt: skip
    band = int(C.v("PlanBand"))
    D.p(C.f("이 모델(기본 시나리오)의 추정 매출 CAGR {a}는 {b}({c})에 속하며, 그 구간의 매출 달성률 중앙값은 1차 {h1}, 2차 {h2}, "
            "3차 {h3}입니다.", a=C.n("PlanFcCAGR5", "pct1"), b=L(cg[band - 1][0][0]), c=L(str(C.v("PlanBandRange"))),
            h1=C.n("PlanBandH1", "pct1"), h2=C.n("PlanBandH2", "pct1"), h3=C.n("PlanBandH3", "pct1")))  # fmt: skip


# ---------------------------------------------------------------- Ⅵ-5 추정손익 및 잉여현금흐름 (item 9)
FC_ROWS = [  # (report label, Forecast label, role, FS_Hist label for the actual years or None, ratio-table label or None)
    ("매출액", "매출", "sub", "매출액", None),
    ("매출액 성장률", "매출 성장률", "indent", None, None),
    ("영업이익", "영업이익(EBIT)", "sub", "영업이익", None),
    ("(−) 법인세", "(−) 법인세", None, None, None),
    ("세후영업이익", "세후영업이익", "sub", None, "세후영업이익"),
    ("(+) 감가상각비", "(+) 감가상각비(D&A)", None, "감가상각비·무형자산상각비", None),
    ("(−) CAPEX", "(−) CAPEX", None, "유형자산 취득", None),
    ("(−) 순운전자본 증가", "(−) 순운전자본 증가", None, None, None),
    ("(−) 재투자(수렴 구간)", "체감 구간 재투자", None, None, None),
    ("잉여현금흐름", "잉여현금흐름(FCFF)", "sub", None, None),
]


def _dcf_row(C: Ctx, word: str) -> int | None:
    return _label_row(C.m, "DCF", word, prefix=False, rows=range(4, 20))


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
        for c, y in acts:
            cell = None
            if hlab and H.row(hlab):
                cell = H.get(H.row(hlab), c)
            elif rlab:
                rr = next((x for lab, x in labs.items() if lab.startswith(rlab)), None)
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
    for word, name, fmt, role in (("현가계수", "현가계수", "f3", None), ("현재가치", "잉여현금흐름의 현재가치", "mn", "result")):
        r = _dcf_row(C, word)
        if not r:
            continue
        est = [C.c(C.cell("DCF", r, c), fmt) for c in fc.explicit]
        conv = ""
        if fc.fade:
            a, b = C.c(C.cell("DCF", r, fc.fade[0]), fmt), C.c(C.cell("DCF", r, fc.fade[-1]), fmt)
            conv = a if a == b else f"{a}\n→ {b}"
        rows.append(Row([L(name)] + [""] * len(acts) + est + ([conv] if fc.fade else []), role=role))
    r = fc.row("EBITDA")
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
    notes = [L("실적의 CAPEX는 유형자산 취득액이며, 실적 열의 세후영업이익은 영업이익에서 누진 세금을 뺀 값입니다.")]
    if neg:
        notes.append(C.f("{y}의 잉여현금흐름이 음수인 것은 CAPEX와 순운전자본 증가가 세후영업이익과 감가상각비를 합한 것보다 "
                         "크기 때문입니다.", y=L(" · ".join(D.w(y, cell=True) for y in neg))))  # fmt: skip
    if fc.fade:
        notes.append(L("수렴 구간 열은 첫해 → 마지막 해 값이며, 이 구간의 감가상각비 · CAPEX · 순운전자본 증가는 재투자 한 줄로 "
                       "대신합니다."))  # fmt: skip
    D.src(C.L("(출처: KVI 분석) ") + " ".join(notes))


# ---------------------------------------------------------------- Ⅵ-6 할인율의 산정 (item 10)
def discount_rate(C: Ctx) -> None:
    D, L = C.D, C.L
    section(C, 5, 6)
    D.p(L("할인율은 가중평균자본비용(WACC)을 적용하였으며, 산정 내역은 다음과 같습니다."))
    inp = C.m.inputs_rows()
    pn = C.peer_n()
    beta_basis = C.f("유사회사 {n}곳의 주간 2년 회귀 베타(Blume 조정 후 Hamada로 부채 효과 제거) 중앙값. 회귀 설명력 R² 중앙값 {r}",
                     n=C.c(pn, "int") if pn else L("—"), r=C.n("BetaR2Median", "f3"))  # fmt: skip
    de = inp.get(C.m.addr("DE_Target")) if C.has("DE_Target") else None
    de_basis = L(de["basis"]) if de and de.get("basis") else L("평가대상회사 D/E 시점 평균")
    kd_basis = L("하한 규칙: max(규칙 타인자본비용, 무위험수익률)")
    if C.has("Kd_Actual") and C.has("KdActualUse"):
        kd_basis += C.f(". 실제 이자율 {k}, 적용 여부: {u}", k=C.n("Kd_Actual", "pct2"), u=L(str(C.v("KdActualUse"))))
    rows = [
        Row([L("무위험수익률(Rf)"), C.n("Rf", "pct2"),
             C.f("국고채 {t}년 평가기준일 수익률(한국은행 ECOS 817Y002)", t=C.n("RfTenor", "int"))]),
        Row([L("Unlevered Beta"), C.n("BetaU", "b2"), beta_basis]),
        Row([L("목표자본구조(D/E)"), C.n("DE_Target", "pct1"), de_basis]),
        Row([L("Levered Beta"), C.n("BetaL", "b2"), C.f("Unlevered Beta × (1 + (1 − {t}) × D/E)", t=C.n("T_Hamada", "pct1"))]),
        Row([L("시장위험프리미엄(Rm − Rf)"), C.n("MRP_Eff", "pct2"), L("한국공인회계사회 가이던스 7 ~ 9%의 중앙값")]),
        Row([L("규모위험프리미엄"), C.n("SRP_Eff", "pct2"),
             C.f("기본 시나리오의 첫째 열. 구간 표 원문을 확보하지 못해 {a} ~ {b}를 함께 표시(Ⅷ ③ · ④)",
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
            Row([L("본 산정(국고채 5년 · 첫째 열)"), C.c(left[0][0], "pct2"), C.c(top[0][0], "pct2"), C.c(dtg[0][0], "num0")],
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
    if C.has("PeerWords"):
        rows.append((L("선정 기준"), L(str(C.v("PeerWords")))))
    if names:
        rows.append((L("유사회사"), L(" · ".join(names))))
    if pn:
        rows.append((L("포함 회사 수"), C.c(pn, "int") + L("곳")))
    if rows:
        D.kv(rows)
    comp = []
    if C.has("M0V2") and C.has("PeerMarginV2"):
        comp.append([L("영업이익률(평가대상회사: 최근 5년 중앙값)"), C.n("M0V2", "pct1"), C.n("PeerMarginV2", "pct1")])
    if C.has("PlanHistCAGR") and C.has("PeerGrowthV2"):
        comp.append([L("매출액 성장률(평가대상회사: 최근 5년 연평균)"), C.n("PlanHistCAGR", "pct1"), C.n("PeerGrowthV2", "pct1")])
    if comp:
        D.tbl([("구분", "t"), ("평가대상회사", "n"), ("유사회사 중앙값", "n")], comp, widths=[10.0, 3.0, 3.6],
              src="(출처: DART 정기보고서, KVI 분석)")  # fmt: skip
    kd = C.cfg.get("kd") or {}
    if kd.get("rating"):
        D.p(L(f"신용등급: {kd['rating']}({kd.get('rating_source', '')})."))
    else:
        D.p(L("신용등급은 확인하지 않았으며, 타인자본비용은 위의 하한 규칙으로 산정하였습니다."))


# ---------------------------------------------------------------- Ⅵ-7 · 8 영구현금흐름 및 주식가치의 산정 (item 11)
def _dcf_cell(C: Ctx, label: str, prefix: bool = True):
    r = _label_row(C.m, "DCF", label, prefix=prefix, rows=range(14, 60))
    if not r:
        return None
    cell = C.cell("DCF", r, 3)
    return cell if _num(cell[0]) else None


def terminal(C: Ctx) -> None:
    D, L = C.D, C.L
    section(C, 5, 7)
    D.p(L("영구현금흐름은 영구성장모형으로 산정하였으며, 내역은 다음과 같습니다."))
    spec = [
        ("다음 해 FCF", "다음 해 잉여현금흐름", "mn", "마지막 해 다음 해 세후영업이익 × (1 − 영구성장률 ÷ 신규투자수익률)", None),
        (None, "영구성장률", "pct1", "설정값(Ⅷ ②)", "GEff"),
        (None, "신규투자수익률(RONIC)", "pct1", "추정기간 증분 ROIC(재투자가 0 이하이면 가중평균자본비용)", "RONIC"),
        (None, "가중평균자본비용", "pct2", "Ⅵ-6", "WaccCalc"),
        ("영구현금흐름(영구성장모형)", "영구현금흐름", "mn", "다음 해 잉여현금흐름 ÷ (가중평균자본비용 − 영구성장률), 연중 할인 반영", None),
        ("마지막 기간 말까지 연수", "할인 기간", "yr1", "할인 기준일부터 마지막 기간 말까지", None),
        ("영구현금흐름의 현재가치", "영구현금흐름의 현재가치", "mn", "영구현금흐름 ÷ (1 + 가중평균자본비용)^마지막 기간 말까지 연수", None),
    ]  # fmt: skip
    rows = []
    for label, name, fmt, basis, key in spec:
        cell = (C.v(key), C.m.addr(key)) if key and C.has(key) else (_dcf_cell(C, label, prefix=False) if label else None)
        if label and not cell:
            cell = _dcf_cell(C, label)
        if not cell:
            continue
        role = "result" if name == "영구현금흐름의 현재가치" else None
        rows.append(Row([L(name), C.c(cell, fmt), C.f(basis)], role=role))
    D.tbl([("구분", "t"), ("값", "n"), ("산정근거", "t")], rows, unit="백만원", widths=[4.6, 2.4, 9.6], note_cols=(2,),
          src="(출처: KVI 분석)")  # fmt: skip
    if C.has("ImpliedMultiple") and _num(C.v("ImpliedMultiple")):
        D.p(C.f("영구현금흐름은 마지막 해 EBITDA의 {x}에 해당합니다(내재 EV/EBITDA).", x=C.n("ImpliedMultiple", "x1")))
    tv = C.rows_of("TVCross")
    if tv:
        small(C, "(참고) 출구 배수에 의한 영구현금흐름")
        D.tbl([("방식", "t"), ("1주당 가치", "n"), ("EV/EBITDA", "n"), ("영구성장률", "n"), ("영구현금흐름 비중", "n")],
              [Row([L(r[0][0]), C.c(r[2], "num0"), C.c(r[3], "x1"), C.c(r[4], "pct1"), C.c(r[5], "pct1")],
                   role="result" if i == 0 else "muted") for i, r in enumerate(tv)],
              unit="원", widths=[4.6, 3.0, 3.0, 3.0, 3.0],
              src=C.f("(출처: KVI 분석) 출구 배수는 유사회사 EV/EBITDA 중앙값({x})이며, 결론에는 반영하지 않았습니다. 출구 배수 줄의 "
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
)
BRIDGE_NAME = [  # (Excel label start, report label)
    ("총차입금", "(−) 이자부부채(차입금 · 사채)"),
    ("리스부채", "(−) 리스부채"),
    ("현금성(", "(+) 현금성자산"),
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
        out.append((a.replace("(API 표준 계정)", ""), cell, str(ws.cell(r, 2).value or "")))
    return out


def equity(C: Ctx) -> None:
    D, L = C.D, C.L
    section(C, 5, 8)
    D.p(L("영업가치에 현금성자산과 비영업자산을 더하고 이자부부채와 비지배지분을 차감하여 주식가치를 산정하였으며, 내역은 다음과 "
          "같습니다."))  # fmt: skip
    rows = []
    for label, name, role in (("추정기간 현재가치 합", "추정기간 및 수렴 구간 현재가치 합", None),
                              ("영구현금흐름의 현재가치", "영구현금흐름의 현재가치", None),
                              ("영업가치(할인 기준일", None, "sub"), ("영업가치(평가기준일)", None, "sub")):  # fmt: skip
        cell = _dcf_cell(C, label)
        if not cell:
            continue
        if name is None:
            when = C.dk(C.bs, table=True) if "할인 기준일" in label else C.dk(C.asof, table=True)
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
        + (" 상장 종속회사 지분은 평가기준일 시가총액 기준입니다." if C.sotp_rf else ""),
    )
    if C.has("CommonIssued") and C.has("PrefIssued"):
        D.p(C.f("유통주식수 = 보통주 {a}주 + 우선주 {b}주 − 자기주식(보통주 {c}주 · 우선주 {d}주) = {s}주"
                + ("(우선주를 보통주와 동일한 권리로 가정)" if C.pref else ""), a=C.n("CommonIssued", "int"),
                b=C.n("PrefIssued", "int"), c=C.n("CommonTreasury", "int"), d=C.n("PrefTreasury", "int"),
                s=C.n("Shares", "int")), size=8.5)  # fmt: skip
    if C.inp_hold or C.hold:
        D.note(L("이 회사는 자동 결과 보류 대상이며, 위 숫자는 참고용 계산값입니다(Ⅰ · 별첨 3)."))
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
    for kind, sub_start in (("현금성", "현금성("), ("비영업", "비영업자산("), ("종속기업 투자", None)):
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
        D.p(C.f("(참고) 고객 자금 성격 부채({w}합계 {a}백만원)만큼 현금을 영업용으로 보아 빼면 1주당 가치는 {b}(기본 대비 {c})입니다.",
                w=why, a=C.c(op[1], "mn"), b=C.c(op[2], "won"), c=C.c(op[3], "won")), size=8.5)  # fmt: skip
    if C.has("AffLoanTotal"):
        D.p(C.f("'기타금융자산' 중 계열사 대여금 등 {a}백만원을 비영업자산에 포함하였으며, 제외하면 1주당 가치가 {b} 달라집니다.",
                a=C.n("AffLoanTotal", "mn"), b=C.n("AffLoanImpact", "won")), size=8.5)  # fmt: skip
    if C.sotp_kg:
        small(C, "종속회사 지분가치(SOTP)")
        if C.subex:
            D.note(L("자회사 종가 미입력(예시값): 상장 종속회사 지분 시가와 비중은 화면의 예시 종가로 계산하였습니다(실제 종가 아님). "
                     "자회사 종가를 넣으면 다시 계산됩니다."))  # fmt: skip
        D.tbl([("항목", "t"), ("값", "n")],
              [[L(r[0][0]), C.c(r[1], "pct1" if "비중" in str(r[0][0]) else ("num0" if "주당" in str(r[0][0]) else "mn"))]
               for r in C.rows_of("DiagSotpTable")],
              unit="백만원", widths=[12.6, 4.0],
              src="(출처: KVI 분석) 모회사(별도 재무) 영업가치에 상장 종속회사 지분 시가(보유 주식수 × 종가)와 비상장 종속회사 "
                  "장부가를 더하고, 별도 재무상태표의 종속기업 투자 줄은 빼고 바꿔 넣었습니다.")  # fmt: skip


# ---------------------------------------------------------------- Ⅶ 상대가치에 의한 검토 (item 12)
METRIC = {"EV/EBITDA": "EBITDA", "EV/Sales": "매출액", "PER": "지배주주 순이익", "PBR": "지배주주 자본"}
REV_NAME = [("목표 주당", "목표 1주당 가치(EV/EBITDA 중앙값)", "num0", "num0"), ("정상 영업이익률", "정상 영업이익률", "pct1", "pp"),
            ("출발 성장률", "출발 매출액 성장률", "pct1", "pp"), ("WACC", "가중평균자본비용", "pct2", "pp")]  # fmt: skip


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
        D.p(L("EV/EBITDA 중앙값 기준 1주당 가치를 맞추려면 필요한 값(한 가지만 움직임)은 다음과 같습니다."))
        rows = []
        for r in rev:
            lab = str(r[0][0])
            spec = next((s for s in REV_NAME if lab.startswith(s[0])), None)
            if not spec:
                continue
            rows.append([L(spec[1]), C.c(r[1], spec[2]), C.c(r[2], spec[2]), C.c(r[3], spec[3])])
        D.tbl([("항목", "t"), ("기본 값", "n"), ("필요 값", "n"), ("차이", "n")], rows, widths=[7.0, 3.2, 3.2, 3.2],
              src="(출처: KVI 분석, 엑셀 모델의 다시 계산 값)")  # fmt: skip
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
    heads = [(L(corner), "n")] + [(C.c(t, tf), "n") for t in top]  # row labels are numbers too (right, F1)
    w0 = 3.4
    D.tbl(heads, rows, unit="원", widths=[w0] + [min(2.4, (docfmt.TEXT_W - w0) / len(top))] * len(top), src=note)
    return any(_num(c[0]) and c[0] <= 0 for row in body for c in row)


def sensitivity(C: Ctx) -> None:
    D, L = C.D, C.L
    heading(C, 7)
    D.p(L("주요 가정의 변화에 따른 1주당 가치는 다음과 같습니다. 강조한 칸이 기본 시나리오의 결론 값입니다."))
    nonpos = False
    d_fmt = "pct1" if C.cap else "pp"
    nonpos |= _grid(C, "① 영업이익률 × 매출액 성장률", C.rows_of("DT_D"), [r[0] for r in C.rows_of("DT_D_Left")],
                    C.rows_of("DT_D_Top")[0], d_fmt, d_fmt,
                    "성장률 / 이익률",
                    "(출처: KVI 분석) 행은 " + ("2027 ~ 2030년 매출액 성장률" if C.cap else "출발 매출액 성장률의 이동")
                    + ", 열은 " + ("정상 영업이익률" if C.cap else "정상 영업이익률의 이동") + "입니다.")  # fmt: skip
    note = "(출처: KVI 분석) 행은 영구성장률, 열은 가중평균자본비용입니다."
    if C.has("RONIC") and C.has("WaccCalc") and abs(C.v("RONIC") - C.v("WaccCalc")) <= 0.005 + 1e-12:
        note += C.f(" 신규투자수익률({r})이 가중평균자본비용({w})과 비슷하여 영구성장률의 영향은 작습니다.", r=C.n("RONIC", "pct1"),
                    w=C.n("WaccCalc", "pct2"))  # fmt: skip
    nonpos |= _grid(C, "② 가중평균자본비용 × 영구성장률", C.rows_of("DT_C"), [r[0] for r in C.rows_of("DT_C_Left")],
                    C.rows_of("DT_C_Top")[0], "pct1", "pct2", "영구성장률 / WACC", C.L(note))  # fmt: skip
    nonpos |= _grid(C, "③ 시장위험프리미엄 × 규모위험프리미엄", C.rows_of("DT_M"), [r[0] for r in C.rows_of("DT_M_Left")],
                    C.rows_of("DT_M_Top")[0], "pct2", "pct2", "시장위험 / 규모위험",
                    "(출처: KVI 분석) 행은 시장위험프리미엄, 열은 규모위험프리미엄입니다.")  # fmt: skip
    nonpos |= _grid(C, "④ 시나리오 × 규모위험프리미엄", C.grid, C.names, C.srp, "", "pct2", "시나리오 / 규모위험",
                    "(출처: KVI 분석) 시나리오별 가정은 Ⅵ-2(시나리오별 가정)에 있습니다.")  # fmt: skip
    wg = C.rows_of("ScenGridWACC")
    if wg:
        D.tbl([(L("(참고) 가중평균자본비용"), "t")] + [(C.c(t, "pct2"), "n") for t in C.srp],
              [Row([L(C.names[i])] + [C.c(cell, "pct2") for cell in wg[i]], role="muted") for i in range(len(C.names))],
              widths=[3.4] + [2.4] * len(C.srp))  # fmt: skip
    if nonpos:
        D.note(L("음(−)이거나 0인 1주당 가치는 주식가치가 0 이하인 계산값입니다. 화면과 1쪽 요약은 「0 이하」로 표시합니다."))
    D.src(C.L("(출처: KVI 분석) 민감도 표는 엑셀 데이터 표({=TABLE()})로 살아 있으며, 보고서의 값은 생성할 때 저장된 값으로 실제 "
              "Excel 재계산 값과 1원 안에서 같습니다."))  # fmt: skip


def opinion(C: Ctx) -> None:
    D, L = C.D, C.L
    heading(C, 8)
    lo, hi = C.grid_lo_hi()
    if C.inp_hold:
        from src.workbench.display import INPUT_LABEL_LONG

        D.p(C.f("평가대상회사는 재무상태표 항목 확인이 필요하여 현금흐름할인법의 기준값을 표시하지 않습니다({x}). 참고 계산값의 범위는 "
                "{lo} ~ {hi}입니다.", x=L(INPUT_LABEL_LONG), lo=C.c(lo, "won"), hi=C.c(hi, "won")))  # fmt: skip
    else:
        D.p(C.f("현금흐름할인법에 의한 평가대상회사의 1주당 가치는 기본 시나리오 기준 {b}이며, 시나리오와 규모위험프리미엄에 따라 "
                "{lo} ~ {hi} 범위로 산정되었습니다.", b=C.c(C.base_ps(), "won"), lo=C.c(lo, "won"), hi=C.c(hi, "won")))  # fmt: skip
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
    if cp and "equity" in cp and _num(cp["equity"][1][0]) and cp["equity"][1][0] > 0:
        text += C.f(" 비영업자산이 주식가치의 {s}를 차지하므로 그 범위와 평가 방법을 함께 검토할 필요가 있습니다(Ⅵ-8 · Ⅹ).",
                    s=C.c(cp["nonop"][2], "pct1"))  # fmt: skip
    if text:
        D.p(text)
    if C.hold:
        D.p(L("자동 결과 보류 — 사유: " + "; ".join(C.hold_reasons) + ". 위 숫자는 참고용 계산값입니다(별첨 3)."))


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
    text = C.f("회귀 베타의 설명력(R² 중앙값 {r})이 낮을 수 있고, 무위험수익률은 국고채 {t}년(외부평가의견서는 주로 10년)을 적용하였으며, "
               "규모위험프리미엄 구간 표 원문은 확보하지 못하였습니다.", r=C.n("BetaR2Median", "f3"), t=C.n("RfTenor", "int"))  # fmt: skip
    if mrp:
        text += C.f(" 시장위험프리미엄 {a} ~ {b}의 영향은 Ⅷ ③에 있습니다.", a=C.c(mrp[0][0], "pct2"), b=C.c(mrp[-1][0], "pct2"))
    out.append(("할인율", text))
    text = L(
        "현금성자산 · 비영업자산은 계정 이름으로 분류하였으며(보증금 · 대여금이 섞일 수 있음), 우발채무는 반영하지 않았습니다."
    )
    if C.has("AffLoanTotal"):
        text += C.f(" 계열사 대여금 등 {a}백만원을 포함하였으며, 제외하면 1주당 가치가 {b} 달라집니다.", a=C.n("AffLoanTotal", "mn"),
                    b=C.n("AffLoanImpact", "won"))  # fmt: skip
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
    if C.inp_hold:
        from src.workbench.display import INPUT_BAND

        out.append(("입력 데이터", L(INPUT_BAND + ".")))
    if C.hold:
        out.append(("자동 결과 보류", L("사유: " + "; ".join(C.hold_reasons) + ".")))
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
        D.p(L("없음(자동 초안 그대로 확정)."))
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
        alt = L(_rank_alt(C, str(r[3][0] or "")))
        rk = L(str(r[0][0]).replace("●", "").strip())
        diff = L(NEED_PRICE) if price else C.c(r[5], "num0")
        ratio = "—" if price else C.c(r[6], "pct1")
        item = L(_rank_alt(C, str(r[2][0] or "")))
        rows.append([rk, L(r[1][0]), item, alt, diff, ratio])
    for r in C.other:
        rows.append(["—", L(r[0][0]), L(r[1][0]), L(r[2][0]), L("미산정"), "—"])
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
    ("최근 2년 내 주식 거래", "Ⅳ-3", "받아 둔 자료 범위 밖은 미수집"),
    ("문서화", "별첨 3 · 엑셀 모델", "수식이 살아 있는 모델, 항목별 점검"),
]
REQ_TABLE = [
    ("3-2 시가 · 자산 · 수익 · 상대가치 병행", "Ⅴ-1 · Ⅴ-2(시가 · 장부 순자산 · 현금흐름할인법 · 유사회사 배수 4종)",
     "배당할인법 미적용, 채택 · 가중치는 별첨 4-①"),
    ("3-2 주요 가정의 합리성 · 평가상 한계", "Ⅵ 각 절 산정근거, Ⅹ 자동 목록", "합리성 서술(별첨 4-⑤ · ⑥)"),
    ("3-3 #1 대상 · 기준일 · 기준가치 · 전제 · 목적", "Ⅱ", "—"),
    ("3-3 #2 초안 표시 · 판단 칸", "표지 · 머리글 「자동 생성 초안」, 별첨 4 평가자 작성란 6개", "—"),
    ("3-3 #3 병행 · 가중 근거", "Ⅰ 평가방법별 1주당 가치, Ⅴ-1", "가중치 · 근거(별첨 4-①)"),
    ("3-3 #4 사업계획 검증", "Ⅵ-2 (참고) 과거 실적 대비 추정 비교 · 외부평가 추정의 실제 달성률", "괴리 경고 기준(평가자)"),
    ("3-3 #5 할인율", "Ⅵ-6(실무 관행과의 비교 포함), Ⅷ ③ · ④", "규모위험프리미엄 구간 표 원문"),
    ("3-3 #6 순차입금(리스 포함) · 비영업 · 우발채무", "Ⅵ-8, 현금성자산 및 비영업자산의 내역", "우발채무 명세(별첨 4-③)"),
    ("3-3 #7 정상화 조정 · 회전일수", "Ⅵ-3 · Ⅵ-4", "정상화 조정 안 함(별첨 4-②)"),
    ("3-3 #8 영구성장모형 · 출구 배수 · 내재 배수 · 연중 할인", "Ⅵ-1 · Ⅵ-7", "—"),
    ("3-3 #9 민감도 · 시나리오 · 범위", "Ⅰ, Ⅷ ① ~ ④", "—"),
    ("3-3 #10 시장성 할인 · 경영권 프리미엄 조정 여부", "Ⅴ-3(통계는 참고, 조정 없음)", "조정 여부 · 근거(별첨 4-④)"),
    ("3-3 #11 엑셀 표준", "입력 · 계산 · 출력 분리, 항목별 점검 · 전체 점검(별첨 3)", "—"),
]  # fmt: skip
STATUS = {"✅": "1차 출처", "🔸": "단일 출처 · 직접 계산", "⚠️": "미확인 · 가정"}


def annex3(C: Ctx) -> None:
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
    D.p(L(f"엑셀 파일: {C.xlsx.name}"))
    small(C, "설정 출처")
    rows = []
    for r in m.inputs_rows().values():
        if any(w in r["src"] for w in ("설정", "공통 평가 규칙", "적용 규칙", ".yaml")) and not any(
            w in r["label"] for w in FORBIDDEN
        ):
            src = r["src"].rsplit("/", 1)[-1]
            rows.append([L(r["label"]), L(src), L(STATUS.get(r["status"], r["status"]))])
    if rows:
        D.tbl([("항목", "t"), ("설정 출처", "t"), ("상태", "t")], rows, widths=[7.0, 6.4, 3.2], size=8)
    small(C, "산출물 요건 대조(평가보고서 요건 3-2 · 3-3)")
    D.tbl([("요건", "t"), ("이 초안", "t"), ("남은 것", "t")], [[L(a), L(b), L(c)] for a, b, c in REQ_TABLE],
          widths=[5.2, 6.6, 4.8], size=8)  # fmt: skip
    cv, live = C.rows_of("ConvEngine"), C.rows_of("ConvLive")
    if cv:
        small(C, "수렴 시험(미리 정한 기준)")
        D.tbl([("기록", "t"), ("현금흐름할인법", "n"), ("1사분위", "n"), ("3사분위", "n"), ("유사회사 수", "n"), ("판정", "t")],
              [[L(r[0][0])] + [C.c(r[k], "num0") for k in (1, 2, 3)] + [C.c(r[4], "int"), L(r[5][0])] for r in cv + live],
              unit="원", widths=[5.4, 2.8, 2.0, 2.0, 2.0, 2.4], size=8)  # fmt: skip
    small(C, "자동 진단")
    diagnostics(C)


def diagnostics(C: Ctx) -> None:
    """The rest of the old 「결과 해석 주의」 (P7-B2 · B2b · B3 · B3b): every number an Excel Diagnostics cell."""
    D, L, m = C.D, C.L, C.m
    if C.has("DiagLight"):
        if C.wait:
            D.b(C.f("신호등(미리 정한 기준): 유사회사 {p}(현금흐름할인법 {d} vs 유사회사 {b} 사분위 {q1} ~ {q3}). 시장 신호와 종합은 "
                    "주가를 입력하면 표시합니다.", p=L(C.v("DiagLightPeer")), d=C.n("DiagDcf", "won"), b=L(C.v("DiagPeerBasis")),
                    q1=C.n("DiagQ25", "num0"), q3=C.n("DiagQ75", "won")))  # fmt: skip
        else:
            D.b(C.f("신호등(미리 정한 기준): 종합 {a} — 유사회사 {p}(현금흐름할인법 {d} vs 유사회사 {b} 사분위 {q1} ~ {q3}), 시장 {k}"
                    "(현금흐름할인법 ÷ 종가 {r})", a=L(C.v("DiagLight")), p=L(C.v("DiagLightPeer")), d=C.n("DiagDcf", "won"),
                    b=L(C.v("DiagPeerBasis")), q1=C.n("DiagQ25", "num0"), q3=C.n("DiagQ75", "won"), k=L(C.v("DiagLightMkt")),
                    r=C.n("DiagMktRatio", "x2")))  # fmt: skip
    if C.has("DiagHeadline"):
        reasons = [str(r[0][0]).replace("  사유: ", "").strip() for r in m.rng("DiagGuardTable")[1:] if r[0][0]]
        D.b(L("기준값 판정(유효성 점검): " + str(m.val("DiagHeadline")) + (" — 사유: " + "; ".join(reasons) if reasons else "")))
        if C.has("DiagV1PS"):
            D.b(C.f("기본 경로 1주당 가치 {a}, 대안(3년 평균 이익률 · 5년 CAGR) {b}. 기본 경로의 출발 이익률 {c}, {e}년까지 유사회사 쪽 "
                    "이동 {d}, 출발 성장률 {g}", a=C.n("DiagV2PS", "won"), b=C.n("DiagV1PS", "won"), c=C.n("DiagV2M0", "pct1"),
                    e=C.n("ExplicitEnd", "year"), d=C.n("DiagV2Conv", "pp1"), g=C.n("DiagV2G0", "pct1")))  # fmt: skip
        est = [r for r in C.rows_of("DiagDnaTable") if r[3][0] == "추정"]
        if est:
            D.b(L("감가상각비 추정 기간: " + ", ".join(str(r[0][0]) for r in est) + " — 원문에서 찾지 못해 자산 × 비율로 추정"))
    if C.has("DiagLossText"):
        D.b(C.f("적자 경로: {t}. (a) 유사회사 EV/Sales 사분위 1주당 {a} ~ {b}(범위 해석: {v}), (b) 전환 현금흐름할인법 1주당 {c}(출발 LTM "
                "영업이익률 {m0}에서 {end}년 유사회사 중앙값 {mt}까지 직선), (c) 추정기간 누적 잉여현금흐름 최저 {tr}백만원 vs 현금성자산 "
                "{cash}백만원 — 추가 자금 필요: {need}", t=L(C.v("DiagLossText")), a=C.n("DiagLossQ25", "num0"),
                b=C.n("DiagLossQ75", "won"), v=L(C.v("DiagLossValid")), c=C.n("DiagLossDcf", "won"), m0=C.n("DiagLossM0", "pct1"),
                end=C.n("ExplicitEnd", "year"), mt=C.n("DiagLossMT", "pct1"), tr=C.n("DiagLossTrough", "mn"),
                cash=C.n("DiagLossCash", "mn"), need=L(C.v("DiagLossNeed"))))  # fmt: skip
    if C.has("DiagTurnLtm"):
        D.b(C.f("실적 전환 감지: LTM 영업이익률 {a}이 5년 중앙값 {b}와 크게 다릅니다. LTM 이익률에서 출발하면 1주당 {c}(후보, 기본값은 "
                "5년 중앙값)", a=C.n("DiagTurnLtm", "pct1"), b=C.n("DiagTurnM0", "pct1"), c=C.n("DiagTurnPS", "won")))  # fmt: skip
    if C.has("DiagSotpGuard") and C.v("DiagSotpGuard") not in (None, "해당 없음"):
        D.b(L("SOTP 점검: " + str(C.v("DiagSotpGuard")) + " → 기준값 보류"))
    mt = [r for r in C.rows_of("DiagMistagTable") if r[0][0] not in (None, "", "없음")]
    if mt:
        D.b(C.f("계정 오표기(원문 대조): 원문 재무상태표의 차입금 줄이 API에서 다른 계정으로 와서 이자부부채에 더하였습니다 — {t}({a}백만원 등)",
                t=L("; ".join(f"{r[0][0]} {r[2][0]}" for r in mt)), a=C.c(mt[0][1], "mn")))  # fmt: skip
    if C.has("DiagPeerValid") and C.v("DiagPeerValid") == 0:
        sh, cell = m.ref("DiagPeerValid")
        D.b(L("유사회사 범위 해석 불가: " + str(m.wb[sh][cell].offset(column=1).value or "")))
    on = [r for r in C.rows_of("DiagFlagTable") if r[1][0] == "해당"]
    if C.has("DiagFlagTable"):
        D.b(L(f"데이터 이상 신호 {len(on)}개"))
        for r in on:
            v = r[2]
            tail = (
                (" — " + C.c(v, "int" if isinstance(v[0], int) else "pct1"))
                if _num(v[0])
                else (L(" — " + str(v[0])) if v[0] not in (None, "-") else "")
            )
            D.b(L(str(r[0][0])) + tail)
    recs = [git_record(h) for h in (["1386d1d", "bf5211c", "7e14f06", P7B_PREREG] if C.auto else PREREG)]
    recs = [x.split(" ")[1] for x in recs if x and len(x.split(" ")) > 1]
    if recs:
        D.b(L("미리 정한 기준을 고정한 시각: " + ", ".join(x.replace("T", " ") for x in recs)))
    if C.rows_of("DiagRevTable") and str(C.rows_of("DiagRevTable")[0][0][0]).startswith("RF"):
        D.b(L("RF 전용 경로: 원인 분해 · 후보 · 민감도는 일반 경로(자동 초안) 회사에만 계산합니다."))


def annex4(C: Ctx) -> None:
    D, L = C.D, C.L
    heading(C, 13)
    D.p(L("본문에서 「(별첨 4-①)」처럼 참조한 판단 문단을 평가자가 작성하는 곳입니다. 자동 문장은 넣지 않았습니다."))
    for i, title in enumerate(MEMO_KEY):
        docfmt.para(D.d, L(f"별첨 4-{CIRCLED[i]}  {title}"), size=9.5, bold=True, color=docfmt.INK, before=6, after=2)
        D.human(title, GUIDE[title])
