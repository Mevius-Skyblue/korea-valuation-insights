"""Reference pages: practice discount rates, forecasts vs actuals, control premium (참고 데이터) and the documents 방법론 ·
검증 결과 · 알려진 한계 · 이용 안내 (문서). Aggregates only (no deal, company or evaluator); n < 10 flagged. The same content in
PC and public mode.

KVI2 R3-4 (config/r3_4.yaml item 1): drawn inside the page container 'wpage' (app/wb/main.py) in the v4 look - the page
head (workhead.page_head: title + one grey source line), v4 cards (components.card; the shared helpers restyled by
main.tab_css), tables in the v4 table look, explanation paragraphs as an ⓘ on the card title. The reference pages' words
are keys (app/wb/i18n_x_ref.py); the document bodies stay Korean until R4 (only their page titles and source lines are
keys). Values and data files unchanged.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.wb import charts as ch
from app.wb import components as ui
from app.wb import fmt as F
from app.wb import kit, nav
from app.wb import model as M
from app.wb import text as tx
from app.wb import tokens as K
from app.wb import workhead as W
from app.wb.i18n import lang, t

METRICS = ("mrp", "srp", "wacc", "g", "tv_share", "rf")
REPO_URL = tx.REPO_URL


def render(c: nav.Ctx) -> None:
    # KVI2 R3-1: the reference pages' own button row (and 「워크벤치로 →」) is gone - the left menu (app/wb/rail.py) has
    # every page in the 참고 데이터 and 문서 groups
    st.markdown(f"<style>{css()}</style>", unsafe_allow_html=True)
    {
        "ref_rates": _rates,
        "ref_accuracy": _accuracy,
        "ref_premium": _premium,
        "ref_method": _method,
        "ref_valid": _valid,
        "ref_guide": _guide,
    }[c.page](c)
    # KVI2 R3-10 (1-B 6): one footer frame - the page note, then the work screens' line
    st.markdown(f"<div class='kv-pnote kv-root'>{kit.esc(t('ref.foot', d=M.AS_OF))}</div>", unsafe_allow_html=True)
    from app.wb import components as ui

    ui.footer(c.mode, M.AS_OF)


# ---------------------------------------------------------------- frame pieces


def _title(title: str, tip: str = "") -> str:
    """A card title (HTML for components.card): the text + an optional ⓘ with the explanation that was a paragraph."""
    return kit.esc(title) + (kit.tip(tip) if tip else "")


def _find(items: list[tuple[str, str]]) -> None:
    """The key-figure strip (the old 'wb-find' row): big value + its one-line meaning, in the v4 type sizes."""
    st.markdown(
        '<div class="kv-rfind kv-root">'
        + "".join(f"<div><b>{kit.esc(v)}</b><span>{kit.esc(lab)}</span></div>" for v, lab in items)
        + "</div>",
        unsafe_allow_html=True,
    )


def _table(head: list[str], rows: list[list], num: tuple[int, ...] = (), caption: str = "", min_width: int = 0) -> None:
    """A table in the v4 look (the same markup as components.tbl, restyled by main.tab_css: 12 px grey heads, tabular
    right-aligned numbers) that also takes ('html', markup) cells. Text columns are left-aligned and wrap; wide tables
    scroll inside their card."""

    def cell(v):
        return v[1] if isinstance(v, tuple) and v and v[0] == "html" else kit.esc(v)

    th = "".join(f'<th class="{"" if i in num else "l"}">{kit.esc(h)}</th>' for i, h in enumerate(head))
    body = "".join(
        "<tr>" + "".join(f'<td class="{"" if i in num else "l"}">{cell(v)}</td>' for i, v in enumerate(r)) + "</tr>" for r in rows
    )
    mw = f' style="min-width:{min_width}px"' if min_width else ""
    st.markdown(
        f'<div class="wb-tw"><table class="wb-t kv-rt"{mw}><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>'
        + (f'<p class="wb-kpi-note kv-rnote">{kit.esc(caption)}</p>' if caption else ""),
        unsafe_allow_html=True,
    )


def _doc_list(items: list[str]) -> str:
    return "<ul>" + "".join(f"<li>{kit.esc(x)}</li>" for x in items) + "</ul>"


def _doc_cards(key: str, secs: list[tuple[str, list[str]]]) -> None:
    """A document's sections, one v4 card each (section title = card title, the items as a list). Text unchanged."""
    for i, (title, items) in enumerate(secs):
        with ui.card(f"{key}_{i}", kit.esc(title)):
            st.markdown(f'<div class="kv-doc kv-root">{_doc_list(items)}</div>', unsafe_allow_html=True)


def _doc_lead(key: str, html: str) -> None:
    """A document's opening paragraph (document text, HTML kept) in its own card."""
    with ui.card(key):
        st.markdown(f'<div class="kv-doc kv-root"><p>{html}</p></div>', unsafe_allow_html=True)


# ---------------------------------------------------------------- 참고 데이터


MARKS = {"⚠️": "※", "⚠": "※", "🔸": "◆"}  # KVI2 R3-10 (1-B 16): plain marks, legend in the caption


def mark(s) -> str:
    """Colour emoji of the data files -> the plain marks of the captions (※ original not checked, ◆ single source)."""
    s = str(s or "")
    for a, b in MARKS.items():
        s = s.replace(a, b)
    return s


def dval(s) -> str:
    """A Korean value of the reference data files in the page language and one spelling (1-B 16 · 30): 「(미추출)」 and
    「미추출」 -> one word, 「3분위」 -> 「3분위」 / 'Group 3', the FSS / project labels, the SPAC scope."""
    import re

    s = mark(str(s if s is not None else "")).strip()
    if s in ("미추출", "(미추출)", "nan"):
        return t("ref.v.na")
    m = re.fullmatch(r"(\d+)분위", s)
    if m:
        return t("ref.v.band", n=m.group(1))
    m = re.fullmatch(r"스팩 (\d+)곳", s)
    if m:
        return t("ref.v.spac", n=m.group(1))
    m = re.fullmatch(r"스팩 (\d+)건, 1·2차연도 (\d+)행", s)
    if m:
        return t("ref.v.spac_rows", n=m.group(1), r=m.group(2))
    return {"금감원(언론 보도)": t("ref.v.fss"), "이 프로젝트": t("ref.v.self")}.get(s, s)


def _src_label(k: str) -> str:
    lab = tx.mrp_source_label(k)
    if lab != k:  # a data-terminal brand -> the generic label (same Korean as text.mrp_source_label)
        return t("ref.rates.src.terminal")
    return {"출처 미표시": t("ref.rates.src.none"), "한공회": t("ref.rates.src.kicpa")}.get(k, k)


def _band(label: str) -> str:
    from app.wb.pages import assume_tab as AT

    return AT.band_label(label)  # 「1구간(1사분위 이하)」 / 'Band 1'


def _rates(c: nav.Ctx) -> None:
    p = M.practice()
    full, late = p["full"], p["late"]
    y0, y1 = p["years"]
    W.page_head(t("ref.rates.title"), t("ref.rates.sub", y0=y0, y1=y1, d=M.AS_OF))
    with ui.card("rates_find", _title(t("ref.find"), t("ref.rates.lead"))):
        _find(
            [
                (F.pct(late["mrp"]["median"], 0), t("ref.rates.f.mrp")),
                (f"{p['rf10']} / {p['rf_marked']}", t("ref.rates.f.rf")),
                (F.pct(full["g"]["median"]), t("ref.rates.f.g", q1=F.pct(full["g"]["q1"]), q3=F.pct(full["g"]["q3"]))),
            ]
        )
    with ui.card("rates_tab", _title(t("ref.rates.dist"))):
        rows = [
            [t(f"ref.metric.{m}"), int(full[m]["n"]), F.pct(full[m]["q1"]), F.pct(full[m]["median"]), F.pct(full[m]["q3"])]
            for m in METRICS
            if m in full
        ]
        _table([t("ref.col.item"), t("ref.col.n"), t("ref.col.q1"), t("ref.col.median"), t("ref.col.q3")], rows, num=(1, 2, 3, 4))
    with ui.card("rates_year", _title(t("ref.rates.year"), t("ref.rates.year_tip"))):
        ar = pd.read_csv(M.APP_DATA / "assumptions_range.csv")
        yr = ar[(ar.year_from == ar.year_to) & (ar.group == "전체") & (ar.metric == "mrp") & (ar.n > 0)].copy()
        ycol = t("ref.rates.year_col")
        yr[ycol] = yr.year_from.astype(int).astype(str)
        st.altair_chart(ch.year_bars(yr, ycol, "median", "n", title=t("ref.rates.year_y"), hl_from=2023), width="stretch")
    with ui.card("rates_src", _title(t("ref.rates.src"))):
        so = pd.read_csv(M.APP_DATA / "sources.csv")
        so = so[(so.group == "전체") & (so.item == "MRP") & (so.source_class != "값 미확인")]
        cnt = so.groupby("source_class")["count"].sum().sort_values(ascending=False)
        _table(
            [t("ref.rates.src_col"), t("ref.col.count")],
            [[_src_label(k), int(v)] for k, v in cnt.items()],
            num=(1,),
            caption=t("ref.rates.src_note"),
        )
    with ui.card("rates_srp", _title(t("ref.rates.srp"))):
        sc = pd.read_csv(M.APP_DATA / "srp_cites.csv")
        _table(
            [t("ref.rates.srp_col.year"), t("ref.rates.srp_col.band"), t("ref.rates.srp_col.value"), t("ref.col.count")],
            [[dval(r.cited_year), dval(r.band), F.pct(r.srp), int(r["count"])] for _, r in sc.iterrows()],
            num=(2, 3),
            caption=t("ref.rates.srp_note"),
        )


def _accuracy(c: nav.Ctx) -> None:
    W.page_head(t("ref.acc.title"), t("ref.acc.sub"))
    ac = pd.read_csv(M.APP_DATA / "achievement.csv")
    a = ac[(ac.period == "전체") & (ac.group == "스팩")]
    with ui.card("acc_tab", _title(t("ref.acc.tab"), t("ref.acc.lead"))):
        acct = {
            "revenue": t("ref.acc.revenue"),
            "operating_income": t("ref.acc.oi"),
            "매출": t("ref.acc.revenue"),
            "영업이익": t("ref.acc.oi"),
        }
        rows = [
            [
                acct.get(r.account, r.account),
                t("ref.acc.year", h=int(r.h)),
                int(r.n),
                F.pct(r["median"], 1),
                F.pct(r.q1, 1),
                F.pct(r.q3, 1),
                F.pct(r.shortfall_share, 1),
            ]
            for _, r in a.iterrows()
        ]
        _table(
            [
                t("ref.acc.col.account"),
                t("ref.acc.col.year"),
                t("ref.col.n"),
                t("ref.col.median"),
                t("ref.col.q1"),
                t("ref.col.q3"),
                t("ref.acc.col.short"),
            ],
            rows,
            num=(2, 3, 4, 5, 6),
        )
    with ui.card("acc_band", _title(t("ref.acc.band"), t("ref.acc.band_tip"))):
        cb = pd.read_csv(M.APP_DATA / "cagr_bands.csv")
        _table(
            [
                t("ref.acc.col.band"),
                t("ref.acc.col.range"),
                t("ref.acc.col.deals"),
                t("ref.acc.col.h1"),
                t("ref.acc.col.h2"),
                t("ref.acc.col.h3"),
            ],
            [
                [
                    _band(r.label),
                    f"{F.pct(r.cagr_lo, 1)}~{F.pct(r.cagr_hi, 1)}",
                    int(r.n_deals),
                    f"{F.pct(r.h1_median, 1)} (n={int(r.h1_n)})",
                    f"{F.pct(r.h2_median, 1)} (n={int(r.h2_n)})",
                    f"{F.pct(r.h3_median, 1)} (n={int(r.h3_n)})",
                ]
                for _, r in cb.iterrows()
            ],
            num=(1, 2, 3, 4, 5),
            min_width=560,
        )
    with ui.card("acc_fss", _title(t("ref.acc.fss"))):
        fs = pd.read_csv(M.APP_DATA / "fss_compare.csv")
        _table(
            [
                t("ref.acc.col.src"),
                t("ref.acc.col.scope"),
                t("ref.acc.col.short"),
                t("ref.acc.col.mean"),
                t("ref.acc.col.status"),
            ],
            [
                [dval(tx.plain_label(r.label)), dval(r.scope), F.pct(r.shortfall_share, 1), F.pct(r.mean_shortfall, 1), mark(r.status)]
                for _, r in fs.iterrows()
            ],
            num=(2, 3),
            caption=t("ref.acc.marks"),
        )


PREM_KEYS = ("lt25", "25to50", "gt50", "strategic", "financial", "other")
# the layer names of public_deploy.premium_ref_table (engine data) -> screen labels by key (Korean = the same names)
PREM_LAYERS = {"시장": "market", "지분 구간": "stake", "인수자 유형": "buyer", "시총 백분위 구간": "band", "기간": "period"}


def _premium(c: nav.Ctx) -> None:
    W.page_head(t("ref.prem.title"), t("ref.prem.sub"))
    with ui.card("prem_ref", _title(t("ref.prem.card"), t("ref.prem.lead"))):
        from src.workbench.public_deploy import premium_public, premium_ref_table

        if M.public_deploy() and not premium_public():  # P7-C3 record; P7-C3b publishes the aggregates
            raise M.PublicDataUnavailable(M.PREMIUM_WITHHELD)
        if not M.public_deploy():
            M.need_db("경영권 프리미엄 표본 집계")
        tab = premium_ref_table()
        allr = tab["all"]
        _find(
            [
                (F.pct(allr["median"], 1), t("ref.prem.f.median", n=allr["n"])),
                (f"{F.pct(allr['q25'], 1)}~{F.pct(allr['q75'], 1)}", t("ref.prem.f.range")),
                (F.pct(allr["neg"], 0), t("ref.prem.f.neg")),
            ]
        )
        rows = [
            [
                t(f"ref.prem.layer.{PREM_LAYERS[r['layer']]}") if r["layer"] in PREM_LAYERS else r["layer"],
                t(f"ref.prem.k.{r['key']}") if r["key"] in PREM_KEYS else r["key"],
                ("html", f'{r["n"]} <span class="kv-rwarn">{kit.esc(t("ref.prem.warn"))}</span>') if r["warn_n10"] else r["n"],
                F.pct(r["median"], 1),
                F.pct(r["q25"], 1),
                F.pct(r["q75"], 1),
                F.pct(r["neg"], 0),
            ]
            for r in tab["rows"]
        ]
        _table(
            [
                t("ref.prem.col.layer"),
                t("ref.prem.col.band"),
                t("ref.col.n"),
                t("ref.col.median"),
                t("ref.col.q1"),
                t("ref.col.q3"),
                t("ref.prem.col.neg"),
            ],
            rows,
            num=(2, 3, 4, 5, 6),
            min_width=600,
            caption=t("ref.prem.note"),
        )
        bd = pd.DataFrame(
            [{"구간": r["key"], "중앙값": r["median"], "n": r["n"]} for r in tab["rows"] if r["layer"] == "시총 백분위 구간"]
        )
        if len(bd):  # KVI2 R3-10 (1-C 48): n in the tooltip as in the table
            st.altair_chart(ch.hbars(bd, "구간", "중앙값", title=t("ref.prem.chart"), n="n"), width="stretch")
    with ui.card("prem_rule", _title(t("ref.prem.rule"))):
        st.markdown(
            f'<div class="kv-doc kv-root">{_doc_list([t(f"ref.prem.rule.{i}") for i in (1, 2, 3, 4)])}</div>',
            unsafe_allow_html=True,
        )


# ---------------------------------------------------------------- 문서 (bodies stay Korean until R4)

GUIDE_LEAD = (
    "처음 쓰시는 분을 위한 안내입니다. Korea Valuation Insights는 공개 자료와 정해 둔 규칙으로 상장사 주식가치 초안을 "
    "만들고, 평가자가 판단해야 할 곳을 1주당 영향이 큰 순서로 보여 드리는 작업 도구입니다. 결과는 가정 하의 추정 "
    "1주당 가치(예시)이며 투자 권유가 아닙니다."
)
# KVI2 R3-6 2-3: the 「처음 쓰시는 분」 flow at the top of the page (the landing's 이용 안내 link lands here)
GUIDE_START_TITLE = "처음 쓰시는 분"
GUIDE_START = [
    (
        "회사 찾기",
        "대문이나 회사 목록의 검색창에 회사 이름 또는 종목코드를 넣습니다. 회사를 고르면 자동 초안이 열리고 요약 화면부터 보입니다.",
    ),
    (
        "판단 저장",
        "가정·판단 탭에서 1주당 영향이 큰 항목부터 후보를 고르고, 적용 미리보기로 결과를 확인한 뒤 「저장」을 누릅니다. 저장할 때마다 새 버전이 생깁니다.",
    ),
    (
        "확정·내려받기",
        "확정 · 내보내기에서 확정하면 수식으로 계산되는 엑셀 모델과 보고서 초안, 1쪽 요약을 내려받을 수 있습니다. 주가는 넣지 않아도 됩니다.",
    ),
]
# KVI2 R6-1a: the hold example must be a company the public index holds, and its sentence must quote the company's real
# reason chips (tests/test_r6_1a.py test_7_*) - DL이앤씨 was the example until 2.5.0, where the D&A fix shows its value;
# 세방전지 (004490) until 2.16.1 - KVI2 R6-2c4a2 (return on new investment = WACC) shows its value
HOLD_EXAMPLE = "011760"  # 현대코퍼레이션: 「Peer 비교 불가 · 시장가와 3배 이상 차이」
GUIDE_SECS = [
    (
        "보류 사례: 현대코퍼레이션",
        [
            "현대코퍼레이션은 자동 결과가 「보류」로 나오는 예시입니다. 보류 사유 칩은 「유사회사 비교 불가 · 시장가와 3배 이상 차이」입니다. 유사회사 범위를 해석할 수 없고 DCF 1주당 가치와 시장가의 차이가 3배 이상이라, 기준값 대신 보류와 그 사유를 보여 드립니다. 시장가 판정은 기준일 실제 종가로 작성자 환경에서 한 결과이며 예시 주가와 무관합니다.",
            "보류 화면에는 사유 칩, 원인 분해(가치 구성), 유사회사 선정 기록, 먼저 볼 판단이 나옵니다. 1순위 판단부터 확인하고 고친 뒤 확정하면 그 값이 기준값이 됩니다.",
            "보류는 틀린 숫자를 내는 대신 평가할 수 없다고 알리는 장치입니다. 이 사례는 이 도구의 판정 문제이며 그 회사에 대한 의견이 아닙니다.",
        ],
    ),
    (
        "데이터 출처",
        [
            "재무와 공시는 DART 전자공시(금융감독원)에서 가져오며, 숫자마다 공시 접수번호 링크가 있습니다.",
            "금리는 한국은행 ECOS의 국고채·회사채 금리(기준일 값)를 씁니다.",
            "재무 기준은 2026년 상반기 LTM(직전 사업연도 + 올해 반기 − 작년 반기)입니다. 모든 값은 2026-09-30 기준이며, 자동 갱신 기능은 준비 중입니다.",
            "한국거래소 시세는 이 공개 화면에 없습니다. 대상 회사 종가·20거래일 VWAP(그리고 상장 종속회사·우선주 종가)은 사용하시는 분이 직접 넣습니다.",
            "유사회사 정보는 이름·포함 여부와 집계값(Unlevered Beta 중앙값·배수 사분위 등)만 보여 드립니다.",
        ],
    ),
    (
        "직접 넣은 시세",
        [
            "넣은 값이 정확한지와 출처 확인은 입력하신 분의 책임입니다.",
            "넣은 값은 이 브라우저의 작업 공간과 내려받은 파일에만 남습니다.",
        ],
    ),
    (
        "공개 범위",
        [
            "회사 목록은 개발·검증에 이미 쓴 회사로 한정합니다(평가 가능 회사와 자동 평가 범위 밖 회사). 새 회사의 초안은 작성자 환경(한국거래소 시세를 쓰는 판)에서 만듭니다.",
            "경영권 프리미엄은 집계(건수·분위수·구간 표)만 보여 드리고, 거래별 값과 거래 이름은 보이지 않습니다. 시가총액 백분위는 기준일 값으로 "
            "고정되며(입력한 주가로 바뀌지 않습니다), 블록 1주당 가격은 20거래일 VWAP을 넣었을 때만 계산합니다.",
            "유사회사 구성을 바꾸는 계산(유사회사 빼기)은 유사회사별 시세가 필요해 작성자 환경에서만 합니다. Unlevered Beta·D/E는 직접 넣을 수 있습니다.",
        ],
    ),
    (
        "저장",
        [
            "세션은 이 브라우저 창의 임시 작업 공간에만 있으며, 새로 고치거나 6시간 동안 쓰지 않으면 지워집니다.",
            "메뉴 세션 관리의 세션 파일 내려받기·불러오기로 이어서 작업할 수 있습니다. 파일에 서명이 있어 바뀐 파일은 불러오지 않습니다.",
        ],
    ),
    (
        "면책",
        [
            "투자 권유가 아닙니다. 특정 종목의 가치·가격에 대한 의견이 아니며, 정확성·완전성을 보증하지 않습니다.",
            "자동 생성 초안이므로 평가방법 선택 근거, 주요 가정의 합리성, 평가상 한계는 평가자가 작성합니다.",
            "금융투자업(투자자문·투자일임) 등록·신고를 하지 않은 개인 학습·포트폴리오 프로젝트입니다.",
        ],
    ),
    (
        "의견 보내기",  # KVI2 R3-9 (item 53): the same way as the landing footer and the README
        [
            "대문 맨 아래 「의견 보내기」를 누르면 메일(제목 [KVI] 의견)로 보낼 수 있습니다. GitHub 계정이 없어도 됩니다.",
            "GitHub 계정이 있으면 대문 맨 아래 「GitHub에 남기기」로 저장소의 Issues에 남겨도 됩니다.",
        ],
    ),
]
GUIDE_LEAD_EN = (
    "A guide for first-time users. Korea Valuation Insights drafts the equity value of a listed company from public data "
    "and fixed rules, and lists the places where a person has to judge, the largest effect per share first. Results are "
    "estimated intrinsic values under assumptions (examples), not investment advice."
)
GUIDE_START_TITLE_EN = "First time here"
GUIDE_START_EN = [
    ("Find a company", "Type a company name (Korean or English) or the stock code in the search box of the landing page or "
     "the company list. Pick the company: its automatic draft opens on the summary."),
    ("Save judgements", "On the Assumptions tab, pick candidates from the largest effect down, check the result in the "
     "preview and press “Save”. Every save makes a new version."),
    ("Confirm and download", "Confirm in Confirm · export to download the live-formula Excel model, the report draft and the "
     "one-page summary. You do not have to enter a share price."),
]
GUIDE_SECS_EN = [
    # KVI2 R6-0F: the company's DART English name in display form (app.wb.names), as every English screen
    ("Hold example: HYUNDAI CORPORATION", [
        "HYUNDAI CORPORATION is an example of an automatic result on hold. Its reason chip reads “No peer comparison · 3x "
        "from the market price”: the peer range cannot be read and the DCF value per share is more than 3x away from the "
        "market price, so the screen shows Hold and its reasons instead of a representative value. The market check used "
        "the real close of the valuation date in the author's environment, not the example price.",
        "The hold screen shows the reason chips, the cause breakdown (value build-up), the peer selection record and the "
        "judgements to look at first. Check and fix the first judgement, then confirm: that value becomes the representative one.",
        "Hold says “cannot be valued” instead of giving a wrong number. The example is about this tool's checks, not an "
        "opinion on the company.",
    ]),
    ("Data sources", [
        "Financials and filings come from DART (Financial Supervisory Service), each number with a link to its filing.",
        "Rates are Bank of Korea ECOS treasury and corporate bond yields (valuation-date values).",
        "Financials are 2026 H1 LTM (last fiscal year + this H1 − last H1). Every value is as of 2026-09-30; automatic "
        "updates are in the works.",
        "This public screen has no exchange (KRX) prices. You enter the target's close and 20-day VWAP (and the closes of "
        "listed subsidiaries and preferred shares) yourself.",
        "Peers are shown by name, inclusion and aggregates only (median unlevered beta, multiple quartiles and so on).",
    ]),
    ("Prices you enter", [
        "You are responsible for the accuracy and the source of the values you enter.",
        "Entered values stay only in this browser's workspace and in the files you download.",
    ]),
    ("Public scope", [
        "The company list is limited to the companies already used for development and validation (companies that can be "
        "valued and companies outside the automatic scope). New companies are drafted in the author's environment (with "
        "exchange prices).",
        "Control premiums are shown as aggregates only (counts, quantiles, band tables), never per deal or by deal name. The "
        "market-cap percentile is fixed at the valuation date (it does not change with the price you enter); the block price "
        "per share is computed only after you enter the 20-day VWAP.",
        "Changing the peer set (removing a peer) needs each peer's prices, so it runs only in the author's environment. You "
        "can enter the unlevered beta and D/E directly.",
    ]),
    ("Saving", [
        "Sessions live only in this browser window's temporary workspace and are deleted on refresh or after 6 hours unused.",
        "Download and upload the session file (menu: Sessions) to continue later. The file is signed; a changed file is not loaded.",
    ]),
    ("Disclaimer", [
        "Not investment advice. Not an opinion on the value or price of any stock; accuracy and completeness are not guaranteed.",
        "As an automatic draft, the basis for the valuation method, the reasonableness of key assumptions and the "
        "limitations are written by a person.",
        "A personal learning and portfolio project, not registered or reported as a financial investment business "
        "(investment advice or discretionary management).",
    ]),
    ("Send feedback", [
        "Press “Send feedback” at the bottom of the landing page to send an e-mail (subject [KVI] Feedback). No GitHub account needed.",
        "With a GitHub account you can also use “Open a GitHub issue” at the bottom of the landing page.",
    ]),
]
GUIDE_KEYS_TITLE_EN = "Keyboard shortcuts"
GUIDE_KEYS_NOTE_EN = "Tab keys 1–8 (8 = Change history) work once a company is open; the company search key (/) works on every screen. Keys do nothing while you type."
GUIDE_KEYS_TITLE = "단축키"
GUIDE_KEYS_NOTE = "작업 탭 키 1~8(8은 변경 이력)은 회사를 연 화면에서, 회사 검색 키(/)는 어느 화면에서나 동작합니다. 글자를 입력하는 중에는 동작하지 않습니다."

def _guide(c: nav.Ctx) -> None:
    """이용 안내 (config/p7c3.yaml public_app.notice)."""
    from app.wb import rail  # KVI2 R3-1: the existing shortcut list (the ⋯ menu's line moved here); R3-4: the rows in the
    # screen language (rail.key_rows = client.KEYS, the Korean rows unchanged)

    W.page_head(t("doc.guide.title"), t("app.name"))
    en = lang() == "en"  # KVI2 R3-10 (section 2): the whole guide in English on English screens
    lead, start_t, start, gsecs = (
        (GUIDE_LEAD_EN, GUIDE_START_TITLE_EN, GUIDE_START_EN, GUIDE_SECS_EN) if en else (GUIDE_LEAD, GUIDE_START_TITLE, GUIDE_START, GUIDE_SECS)
    )
    keys_t, keys_n = (GUIDE_KEYS_TITLE_EN, GUIDE_KEYS_NOTE_EN) if en else (GUIDE_KEYS_TITLE, GUIDE_KEYS_NOTE)
    _doc_lead("guide", kit.esc(lead))
    with ui.card("guide_start", kit.esc(start_t)):  # KVI2 R3-6: the first-time flow (회사 찾기 -> 판단 저장 -> 확정)
        st.markdown(
            "<div class='kv-flow kv-root'>"
            + "<span class='a'>→</span>".join(
                f"<div class='b'><b>{i}. {kit.esc(a)}</b><div>{kit.esc(b)}</div></div>" for i, (a, b) in enumerate(start, start=1)
            )
            + "</div>",
            unsafe_allow_html=True,
        )
    secs = list(gsecs)
    secs.insert(1, (keys_t, [f"{k} — {d}" for k, d in rail.key_rows()] + [keys_n]))
    _doc_cards("guide", secs)
    with ui.card("guide_repo"):
        st.markdown(
            f"<p class='wb-kpi-note'>{kit.esc(t('doc.guide.repo'))} <a href='{REPO_URL}' target='_blank' rel='noopener'>"
            f"{REPO_URL}</a></p>",
            unsafe_allow_html=True,
        )


METHOD_LEAD = (
    "이 도구는 정답 주가를 자동으로 내는 기계가 아닙니다. 공개 자료로 초안을 빠르게 만들고, "
    "평가자가 판단할 곳을 1주당 영향이 큰 순서로 보여 드리는 작업 도구입니다."
)
METHOD_SECS = [
    (
        "1. 흐름",
        [
            "회사를 고르면 자동 초안(공시 수집 · 유사회사 선택 · 평가)을 만들고, 판단 목록을 처리한 뒤 확정하면 엑셀 모델과 보고서 초안이 나옵니다.",
            "변경 1건마다 새 버전이 생기고 감사 기록(시각 · 항목 · 전 → 후 · 이유)이 남습니다. 같은 버전은 언제 다시 계산해도 같은 결과입니다.",
        ],
    ),
    (
        "2. 자동 평가 가능 여부(사전 규칙 9개)",
        [
            "금융업과 금융회사형 재무구조는 현금흐름 할인이 맞지 않아 범위 밖입니다. 비금융 지주회사는 재무구조로 판단합니다.",
            "최근 3년 적자인 회사는 매출 기준(100억원, 시가총액의 5%)을 넘으면 적자 경로로, 넘지 못하면 범위 밖으로 둡니다.",
            "매출 100억원 미만이거나 12월 결산이 아닌 회사는 범위 밖입니다.",
            "상장 종속회사가 있으면 SOTP 경로로 갑니다. 필수 재무가 없으면 범위 밖이고, 유사회사가 3곳 미만이면 유사회사 배수를 계산하지 않고 판단 1순위로 올립니다.",
        ],
    ),
    (
        "3. 평가 경로",
        [
            "일반 경로는 연결 DCF에서 비지배지분(장부)을 뺍니다. 정상 영업이익률은 5년 중앙값에서 유사회사 이익률 쪽으로 수렴하고, 출발 성장률은 자기 CAGR과 유사회사 성장률의 평균입니다.",
            "최근 실적도 추정에 반영합니다. 기준 연도의 남은 기간 매출은 전년 같은 기간 매출에 상반기 증가율(−10% ~ +25%로 제한)과 출발 성장률의 평균을 적용하고, 영업이익률에는 최근 12개월 이익률과 정상 영업이익률의 차이를 첫 기간 80%에서 2030년 0까지 줄여 더합니다. 적자 경로에는 매출 쪽만 적용합니다.",
            "SOTP 경로는 모회사 별도 DCF(배당금수익 제외)에 상장 종속회사 지분 × 종가(할인 기본 0%)와 비상장 지분 장부를 더합니다.",
            "적자 경로는 유사회사 EV/Sales 1~3사분위 범위와 전환 DCF(최근 이익률에서 추정기간 끝, 곧 기준일 다음 6년의 유사회사 이익률로)를 함께 보여 주고 자금 소요를 표시합니다.",
            "상장 관계기업(지분 20% 이상, 연결 밖)은 보유 주식 × 종가(할인 기본 0%)로 더하고 관계기업 장부는 뺍니다. 영업이익 안의 지분법 손익도 뺍니다.",
            "수렴 · 영구 구간의 신규투자수익률(RONIC)은 가중평균자본비용(WACC)과 같게 둡니다(성장이 가치를 더하지도 덜지도 않는 기본 가정). 과거 3년 투하자본수익률이 0보다 크고 그와 다르면 판단 후보로 보여 드립니다.",
            "신용등급을 확인하지 못한 회사의 타인자본비용은 이자비용 ÷ 평균 차입금이며, AA- 등급 3년 회사채 금리보다 낮게도 BBB- 등급 3년 회사채 금리보다 높게도 두지 않습니다.",
        ],
    ),
    (
        "4. 유사회사 고르기와 범위 넓히기",
        [
            "KSIC 업종 코드, 시가총액 0.3~3배, 3년 흑자, 지주형 제외 순으로 고릅니다. 모자라면 시가총액 폭을 0.1~10배로 넓히고, 그다음 업종 코드를 한 자리씩 넓힙니다.",
            "유사회사 사업 개요(공시 첫 문단)를 함께 보여 드리며, 비슷한 회사인지는 평가자가 판단합니다.",
        ],
    ),
    (
        "5. 보류(틀린 숫자보다 평가 불가)",
        [
            "주식가치 ≤ 0, 영구현금흐름 비중 > 85%, 유사회사 중앙값·시장가 양쪽과 3배 이상 차이, 핵심 지표 결측이면 「자동 결과 보류」를 표시합니다.",
            "보류여도 초안은 만들고, 원인 분해(가치 구성 · 역산)와 1순위 판단을 결과 위에 보여 드립니다. 평가자가 확정하면 확정값이 기준값이 됩니다.",
        ],
    ),
    (
        "6. 판단 목록",
        [
            "항목마다 1주당 영향을 계산해 큰 순서로 정렬합니다. 상위 5개가 전체 영향의 대부분을 차지하도록 구성했습니다.",
            "CAPEX가 감가상각비보다 훨씬 크거나 한 해에 몰린 회사, 과거 3년 투하자본수익률이 가중평균자본비용(WACC)과 다른 회사(신규투자수익률의 후보), 영업가치가 0 이하인데 1주당 가치가 0보다 큰 회사, 법인세율 구간 경계에 가까운 회사에는 확인할 항목이 더 나옵니다. 이 항목들은 1주당 가치와 판정을 바꾸지 않습니다.",
            "후보 값(이미 계산한 대안)을 고르면 채택, 직접 입력하면 수정, 자동값이 맞으면 그대로 유지로 기록됩니다. 처리 상태와 전 → 후 1주당이 남습니다.",
        ],
    ),
    (
        "7. 모드",
        [
            "작성자 환경은 한국거래소 통계정보(시세)를 포함한 전체 화면이며, 공개하지 않습니다.",
            "공개판(작성자 환경에서는 공개판 방식)은 사용자가 넣은 시세만 쓰고 보여 드립니다. 유사회사별 시가총액·배수·베타 회귀 값은 숨기고 사분위·중앙값만 보여 드리며, 내보낸 파일은 한국거래소 원값 검사가 0건일 때만 내려받을 수 있습니다.",
        ],
    ),
    (
        "8. 숫자의 출처",
        [
            "재무는 DART 공시(접수번호 링크), 금리는 한국은행 ECOS, 시세는 한국거래소 통계정보(작성자 환경) 또는 사용자 입력(공개판)입니다.",
            "엑셀 모델은 수식으로 계산되며, 엑셀 수식으로 다시 계산한 값이 계산 엔진의 값과 같은지 대조합니다.",
        ],
    ),
]

def r4_notice() -> None:
    """KVI2 R3-10 (section 4): the method, validation and changelog bodies are translated in a later stage - say so on
    the English screen (the Korean body follows)."""
    if lang() == "en":
        st.markdown(f"<div class='kv-r4 kv-root'>{kit.esc(t('doc.r4_notice'))}</div>", unsafe_allow_html=True)


def valid_lines(v: dict) -> list[str]:
    """The 4-line English summary of the validation page, every number read from validation.json (never typed here).
    KVI2 R6-1b: with a latest check the lines are its summary, its unsourced-number and first-draft rows, and the opinion
    reproduction of the older scorecard with that check's date (the latest one does not measure it)."""
    import re

    old_rows = {r.get("metric"): str(r.get("result") or "") for r in v.get("rows") or []}
    L = v.get("latest")
    new_rows = {r.get("metric"): str(r.get("result") or "") for r in (L or {}).get("rows") or []}

    def grab(metric: str, pat: str, latest: bool = False) -> tuple:
        m = re.search(pat, (new_rows if latest else old_rows).get(metric, ""))
        return m.groups() if m else ()

    out = []
    if L:  # the latest check first (numbers from its rows, never typed here)
        out.append(t("doc.valid.l5", date=L["date"], m=L["metrics_n"], a=L["summary"]["passed"],
                     g=L["holdout"]["generated"], d=L["holdout"]["denominator"]))  # fmt: skip
    else:
        g = grab("초안 생성률", r"(\d+)/(\d+)\s*=\s*([\d.]+%)")
        if g:
            out.append(t("doc.valid.l1", a=g[0], n=g[1], p=g[2]))
    g = grab("외부평가의견서 재현", r"(\d+)/(\d+)\(중앙값 \|차이\| ([\d.]+%)")
    if g:
        out.append(t("doc.valid.l2_dated", a=g[0], n=g[1], d=g[2], date=v["date"]) if L else t("doc.valid.l2", a=g[0], n=g[1], d=g[2]))
    g = grab("출처 없는 숫자", r"^(\d+)\(전수 (\d+)개", latest=bool(L))
    if g:
        out.append(t("doc.valid.l3", a=g[0], n=g[1]))
    g = grab("첫 초안 시간", r"^([\d.]+)초", latest=bool(L))
    if g:
        out.append(t("doc.valid.l4", s=g[0]))
    return out


def _method(c: nav.Ctx) -> None:
    W.page_head(t("doc.method.title"), t("app.name"))
    r4_notice()
    _doc_lead("method", kit.esc(METHOD_LEAD))
    _doc_cards("method", METHOD_SECS)
    with ui.card("method_terms", kit.esc(t("doc.terms"))):  # R3-5 0-2: frame by key, the glossary body stays (R4)
        _table([t("doc.terms.term"), t("doc.terms.def")], [[k, v] for k, v in tx.GLOSSARY.items()])
    _limits(c)  # KVI2 R3-9 (item 4): the limits are the method's last section 「한계점」 (no separate page)


def _validation() -> dict:
    import json
    import re

    # P7-U1 glossary on screen: the published texts keep their wording. KVI2 W1: the screen shows them in the term
    # table's words (display.ko on every text value - metric names, reasons; numbers and dates as written), not 'Peer'
    from app.wb import limits

    # KVI2 R3-6 2-4: developer words in the published texts in plain Korean on the screen (limits.PLAIN; the file stays)
    txt = re.sub(r"(?<![가-힣A-Za-z0-9])피어", "Peer", (M.APP_DATA / "validation.json").read_text(encoding="utf-8"))
    return _terms(json.loads(limits.plain(txt)))


def _terms(x):
    """Every text value of the validation record in the term table's words (keys unchanged)."""
    if isinstance(x, dict):
        return {k: _terms(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_terms(v) for v in x]
    return tx.ko_terms(x) if isinstance(x, str) else x


def _valid_en(v: dict) -> None:
    if lang() != "en":
        return
    r4_notice()
    lines = valid_lines(v)
    if lines:
        with ui.card("valid_en", kit.esc(t("doc.valid.en_title"))):
            st.markdown("<div class='kv-doc kv-root'><ul>" + "".join(f"<li>{kit.esc(x)}</li>" for x in lines) + "</ul></div>",
                        unsafe_allow_html=True)


def _valid(c: nav.Ctx) -> None:
    """검증 결과 (P7-D, P7-D3): the final re-check holdout scorecard, how it was measured, known issues and why a result
    can be held. Numbers come from app/data/validation.json (made from config/p7d.yaml + config/p7d3.yaml by
    scripts/public_docs.py, the same file the README and VALIDATION.md use) - shown exactly as written there."""
    v = _validation()
    ho, sm, hr = v["holdout"], v["summary"], v["hold_reasons"]
    rows = {r["no"]: r for r in v["rows"]}
    L = v.get("latest")
    if L:  # KVI2 R6-1b: the latest check names the page; the older scorecard below keeps its date
        W.page_head(t("doc.valid.title"), t("doc.valid.sub_latest", date=L["date"], n=L["holdout"]["drawn"]))
    else:
        W.page_head(t("doc.valid.title"), t("doc.valid.sub", date=v["date"], n=ho["drawn"]))
    _valid_en(v)  # KVI2 R3-10 (section 4): the R4 notice and the 4-line English summary on English screens
    _latest(L)
    with ui.card("valid_find"):
        st.markdown(
            "<div class='kv-doc kv-root'><p>이 도구를 얼마나 믿을 수 있는지, 개발에 쓰지 않은 회사로 "
            "미리 정한 규칙대로 <b>한 번만</b> 시험한 결과를 숫자 그대로 보여 드립니다. 금융 "
            f"{ho['financial']}곳·자동 평가 범위 밖 {ho['out_of_scope']}곳을 뺀 {ho['denominator']}곳이 분모입니다. "
            + (f"{v['date']} 측정 13개 지표 중 " if L else "13개 지표 중 ")
            + f"<b>통과 {sm['passed']} · 미달 {sm['failed']} · 미측정 {sm['not_measured']}</b>.</p></div>",
            unsafe_allow_html=True,
        )
        _find(
            [
                (rows[1]["result"].split(" [")[0].split("(")[0], "초안을 만든 회사(분모 전체)"),
                (rows[2]["result"].split("(")[0], "멈춤(처리 안 된 예외)"),
                (rows[4]["result"].split("(")[0], "출처를 거슬러 올라갈 수 없는 숫자"),
            ]
        )
    with ui.card("valid_score", kit.esc(t("doc.valid.old_title", date=v["date"]) if L else "점수표")):
        _table(
            ["#", "지표", "기준", "결과", "판정"],
            [
                [
                    r["no"] or "—",
                    r["metric"],
                    r["target"],
                    (
                        "html",
                        kit.esc(r["result"])
                        + (f"<br><span class='wb-kpi-note'>※ {kit.esc(r['post_fix'])}</span>" if r.get("post_fix") else ""),
                    )
                    if r.get("post_fix")
                    else r["result"],
                    ("html", f"<b>{kit.esc(r['verdict'])}</b>") if r["verdict"].startswith(("미달", "미측정")) else r["verdict"],
                ]
                for r in v["rows"]
            ],
            min_width=720,
            caption=f"숫자는 {v['date']} 홀드아웃 시험 보고서의 칸 그대로입니다(다시 계산하거나 반올림을 바꾸지 않았습니다). 속도는 개발 PC 값입니다.",
        )
    with ui.card("valid_miss", kit.esc("미달·미측정 이유")):
        st.markdown(
            "<div class='kv-doc kv-root'><p>점수표는 측정한 그대로 공개합니다. 남은 미달은 구조적이거나 외부 관행·간접 지표에 관한 것입니다. "
            "3번의 점검 칸 수식 오류만은 내려받는 엑셀에 보이는 제품 결함이라 측정 뒤 고쳤고(값 불변), "
            "점수표는 바꾸지 않았습니다"
            + ("(그 뒤 규칙을 바꾸고 새 표본으로 잰 결과는 맨 위 「최신 확인」입니다)." if L else "(새 표본으로 다시 재지 않았습니다).")
            + "</p><ul>"
            + "".join(
                f"<li><b>{kit.esc(r['metric'])}</b> ({kit.esc(r['verdict'])}): {kit.esc(r['reason'])}</li>"
                for r in v["rows"]
                if r["verdict"].startswith(("미달", "미측정"))
            )
            + "</ul></div>",
            unsafe_allow_html=True,
        )
    with ui.card("valid_flow", kit.esc("검증 방식")):
        st.markdown(
            "<div class='kv-flow kv-root'>"
            + "<span class='a'>→</span>".join(
                f"<div class='b'><b>{i}. {kit.esc(x['step'])}</b><div>{kit.esc(x['detail'])}</div></div>"
                for i, x in enumerate(v["flow"], start=1)
            )
            + "</div>",
            unsafe_allow_html=True,
        )
        _table(
            ["단계", "날짜", "무엇", "핵심 숫자"],
            [[h["stage"], h["date"], h["what"], "; ".join(h["key"])] for h in v["history"]],
            min_width=640,
            caption="한 번 쓴 홀드아웃 표본은 규칙을 고치면 '사용됨'이 되어, 다음 확인은 새로 뽑은 표본으로 합니다.",
        )
    with ui.card("valid_hold", kit.esc("보류가 뜨는 이유 — 틀린 숫자보다 평가 불가")):
        st.markdown(
            "<div class='kv-doc kv-root'><p>자동 결과를 믿기 어려우면 기준값 대신 <b>'자동 결과 보류 + 사유'</b>를 보여 줍니다. 그래도 초안·"
            "가치 구성·역산과 1순위 판단은 만들어, 평가자가 고치고 확정하면 그 값이 기준값이 됩니다. "
            f"{v['date']} 확인 표본에서는 초안 {hr['n_drafts']}곳 중 {hr['n_hold']}곳이 보류였습니다(한 회사에 사유가 여럿일 수 있음).</p></div>",
            unsafe_allow_html=True,
        )
        _table(["보류 사유", "회사 수", "쉬운 말"], [[x["reason"], x["n"], x["plain"]] for x in hr["rows"]], num=(1,))
    _known(v, "점검 기록 — 한계점과 고친 항목")


def _latest(L: dict | None) -> None:
    """KVI2 R6-1b item 9: the new holdout after the peer rules, on top of the page (validation.json 'latest', the report's
    cells as written). Its metrics differ from the older 13-metric scorecard below, so the two are not compared cell by cell."""
    if not L:
        return
    ho, sm = L["holdout"], L["summary"]
    with ui.card("valid_latest", kit.esc(t("doc.valid.latest_title", date=L["date"]))):
        st.markdown(
            f"<div class='kv-doc kv-root'><p>{kit.esc(L['what'])} 개발에 쓰지 않은 상장사 {ho['drawn']}곳을 새로 뽑아 미리 정한 규칙대로 "
            f"<b>한 번만</b> 쟀습니다. 금융 {ho['financial']}곳·자동 평가 범위 밖 {ho['out_of_scope']}곳을 뺀 {ho['denominator']}곳이 "
            f"분모입니다. {L['metrics_n']}개 지표 중 <b>통과 {sm['passed']} · 미달 {sm['failed']} · 미측정 {sm['not_measured']}</b>.</p></div>",
            unsafe_allow_html=True,
        )
        _table(
            ["#", "지표", "기준", "결과", "판정"],
            [
                [r["no"], r["metric"], r["target"], r["result"],
                 ("html", f"<b>{kit.esc(r['verdict'])}</b>") if r["verdict"].startswith(("미달", "미측정")) else r["verdict"]]
                for r in L["rows"]
            ],  # fmt: skip
            min_width=720,
            caption="숫자는 이 시험 보고서의 칸 그대로입니다. 지표 구성이 아래 이전 점수표와 달라 칸끼리 비교하지 않습니다. 속도는 개발 PC 값입니다.",
        )
        miss = [r for r in L["rows"] if r["verdict"].startswith(("미달", "미측정"))]
        if miss:
            st.markdown(
                "<div class='kv-doc kv-root'><ul>"
                + "".join(f"<li><b>{kit.esc(r['metric'])}</b> ({kit.esc(r['verdict'])}): {kit.esc(r['reason'])}</li>" for r in miss)
                + "</ul></div>",
                unsafe_allow_html=True,
            )


def _known(v: dict, title: str = "") -> None:
    with ui.card("valid_known", kit.esc(title) if title else None):
        _table(
            ["무엇", "영향", "지금 막는 장치", "상태"],
            [[x["title"], x["effect"], x["safeguard"], x.get("status") or "열림"] for x in v["known_issues"]],
            min_width=640,
            caption="회사 이름이 나오는 항목은 이 도구의 판정 문제이며 그 회사에 대한 의견이 아닙니다. 지금 남은 한계는 평가 방법의 마지막 절 「한계점」에 있습니다.",
        )
        st.markdown(
            f"<p class='wb-kpi-note'>{kit.esc(t('doc.full_records'))} <a href='{REPO_URL}/blob/main/VALIDATION.md' target='_blank' "
            f"rel='noopener'>{kit.esc(t('doc.repo_valid'))}</a> · <a href='{REPO_URL}/blob/main/KNOWN_ISSUES.md' target='_blank' rel='noopener'>"
            f"{kit.esc(t('doc.repo_limits'))}</a></p>",
            unsafe_allow_html=True,
        )


def _limits(c: nav.Ctx) -> None:
    """The last section 「한계점」 of 평가 방법 (KVI2 R3-9; R3-6 2-2 made it a page of its own): the current limits only, in
    four groups, each item 「무엇이 안 되나 → 영향 → 대응」 (app/wb/limits.py, also KNOWN_ISSUES.md - one source). The full
    table with the fixed items stays on 검증 결과. ?p=ref_limits (the old page) scrolls here once (nav.LIMITS_TO)."""
    from app.wb import limits as LM

    mark = ""
    if st.session_state.pop("_to_limits", False):
        n = st.session_state["_to_limits_n"] = st.session_state.get("_to_limits_n", 0) + 1
        mark = f' data-kv-scroll="{n}" data-kv-scroll-at="start"'
    st.markdown(
        f'<h2 class="kv-sec-h kv-root" id="kv-limits"{mark}>{kit.esc(t("doc.limits.title"))}</h2>', unsafe_allow_html=True
    )
    _doc_lead("limits", kit.esc(LM.LEAD))
    for g, xs in LM.GROUPS:
        with ui.card(f"limits_{LM.GROUPS.index((g, xs))}", kit.esc(g)):
            st.markdown(
                "<div class='kv-limits kv-root'>"
                + "".join(
                    f"<div class='it'><b>{kit.esc(x['title'])}</b><dl>"
                    + "".join(f"<dt>{kit.esc(k)}</dt><dd>{kit.esc(x[f])}</dd>" for k, f in zip(LM.COLS, ("what", "effect", "action"), strict=True))
                    + "</dl></div>"
                    for x in xs
                )
                + "</div>",
                unsafe_allow_html=True,
            )
    st.markdown(
        f"<p class='wb-kpi-note'>{kit.esc(t('doc.limits.files'))} <a href='{REPO_URL}/blob/main/KNOWN_ISSUES.md' target='_blank' "
        f"rel='noopener'>KNOWN_ISSUES.md</a> · <a href='{REPO_URL}/blob/main/VALIDATION.md' target='_blank' rel='noopener'>VALIDATION.md</a></p>",
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------- CSS (scoped under the page container)


def css() -> str:
    v, r = K.V4, K.V4_RADIUS
    p = ".st-key-wpage"
    return f"""
{p} .kv-sec-h {{ font-size: 16px !important; font-weight: 700 !important; color: {v["text"]} !important; margin: 18px 0 0 !important;
  padding: 14px 0 0 !important; border-top: 1px solid {v["card_line"]}; scroll-margin-top: 16px; }}
{p} .kv-rfind {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px 20px; }}
{p} .kv-rfind > div {{ display: flex; flex-direction: column; gap: 2px; min-width: 0; padding-left: 12px;
  border-left: 3px solid {v["card_line"]}; }}
{p} .kv-rfind b {{ font-size: 20px; font-weight: 700; color: {v["text"]}; line-height: 1.3; }}
{p} .kv-rfind span {{ font-size: 12px; line-height: 1.5; color: {v["text_2"]}; }}
{p} .kv-limits {{ display: flex; flex-direction: column; }}
{p} .kv-limits .it {{ padding: 10px 0 12px; border-bottom: 1px solid {v["card_line_in"]}; }}
{p} .kv-limits .it:last-child {{ border-bottom: none; padding-bottom: 0; }}
{p} .kv-limits .it > b {{ display: block; font-size: 14px; font-weight: 700; color: {v["text"]}; margin-bottom: 6px; }}
{p} .kv-limits dl {{ display: grid; grid-template-columns: 116px minmax(0, 1fr); gap: 4px 12px; margin: 0; }}
{p} .kv-limits dt {{ font-size: 12px; color: {v["text_2"]}; line-height: 1.65; }}
{p} .kv-limits dd {{ font-size: 13px; color: {v["text"]}; line-height: 1.65; margin: 0; }}
@media (max-width: 640px) {{ {p} .kv-limits dl {{ grid-template-columns: minmax(0, 1fr); gap: 0; }} {p} .kv-limits dd {{ margin-bottom: 6px; }} }}
{p} .kv-doc p, {p} .kv-doc li {{ font-size: 13px; line-height: 1.65; color: {v["text"]}; }}
{p} .kv-doc p {{ margin: 0 0 6px; }}
{p} .kv-doc ul {{ margin: 0; padding-left: 18px; }}
{p} .kv-doc li {{ margin: 0 0 4px; }}
{p} .kv-doc li:last-child {{ margin-bottom: 0; }}
{p} .wb-t.kv-rt td {{ vertical-align: top; padding-top: 9px; padding-bottom: 9px; height: auto; min-height: 36px; line-height: 1.45; }}
{p} .wb-t.kv-rt td.l {{ white-space: normal; }}
{p} .wb-t.kv-rt td:not(.l) {{ white-space: nowrap; }}
{p} .kv-rnote {{ margin: 6px 0 0 !important; }}
{p} .kv-rwarn {{ font-size: 11px; font-weight: 700; color: {v["hold"]}; background: {v["hold_chip"]}; border-radius: {r["chip"]}px;
  padding: 1px 6px; white-space: nowrap; }}
{p} .kv-flow {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: stretch; margin-bottom: 6px; }}
{p} .kv-flow .b {{ flex: 1 1 150px; border: 1px solid {v["card_line"]}; border-top: 3px solid {v["text_2"]}; border-radius: {r["control"]}px;
  padding: 10px 12px; background: {v["card"]}; }}
{p} .kv-flow .b b {{ font-size: 13px; font-weight: 700; color: {v["text"]}; }}
{p} .kv-flow .b div {{ font-size: 12px; line-height: 1.5; color: {v["text_2"]}; margin-top: 4px; }}
{p} .kv-flow .a {{ align-self: center; color: {v["text_3"]}; }}
{p} .wb-foot {{ font-size: 12px; color: {v["text_2"]}; }}
"""
