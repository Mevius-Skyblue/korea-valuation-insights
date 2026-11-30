"""P7-U2 Valuation Summary PDF (config/p7u2.yaml summary_pdf): one A4 page from the numbers the work screen shows.

Content: company · valuation date · draft mark, the six KPI values (Base), the football field (same rows as the summary tab),
the top-5 judgement items with their status, the WACC × g sensitivity (3 × 3 around the base), sources and the disclaimer.
Drawn with matplotlib (already a requirement) and the Pretendard TrueType subset in app/static (SIL OFL, Type 42 embedded).
Public mode = the values of the public screen (the user's prices); no other market value goes in.

    build(o, s, mode) -> (pdf bytes, text lines)   the lines are every string on the page (tests and the bundle check)
"""

from __future__ import annotations

import io
from pathlib import Path

import streamlit as st

from app.wb import fmt as F
from app.wb import model as M
from app.wb import text as T_

STATIC = Path(__file__).resolve().parents[1] / "static"
DISCLAIMER = "가정 하의 추정 내재가치(예시) · 투자 권유 아님 · 자동 생성 초안 — 평가방법 선택 근거, 주요 가정의 합리성, 평가상 한계는 평가자가 작성"


def _fonts():
    from matplotlib.font_manager import FontProperties

    return (
        FontProperties(fname=str(STATIC / "Pretendard-Regular.subset.ttf")),
        FontProperties(fname=str(STATIC / "Pretendard-SemiBold.subset.ttf")),
    )


def content(o, s, mode: str) -> dict:
    """Every value on the page (Base scenario), from the screen's own functions."""
    from app.wb import values as V

    k = V.kpi(o, s, mode, "base")
    r, mk = k["r"], k["mk"]
    br = k.get("bridge") or {}
    d = V.dcf_detail(o, s, mode)
    ff = V.football(o, s, mode, "base")
    st_ = M.status(o, s)
    hold = st_["hold"] and st_["label"] != "확정"
    g = d["tv"]["g"] if not d.get("error") else None
    ver = M.version(s)
    rows = sorted((x for x in M.judgement_rows(s) if x.get("rank") is not None), key=lambda x: x["rank"])[:5]
    grid = None
    if not d.get("error"):
        gd = d["grids"]
        gi = next((i for i, x in enumerate(gd["g_values"]) if abs(x - g) < 1e-9), None)
        wj = next((j for j, x in enumerate(gd["wacc_steps"]) if abs(x) < 1e-12), None)
        if gi is not None and wj is not None:
            ii = [i for i in (gi - 1, gi, gi + 1) if 0 <= i < len(gd["g_values"])]
            jj = [j for j in (wj - 1, wj, wj + 1) if 0 <= j < len(gd["wacc_steps"])]
            grid = {
                "cols": [F.p1(gd["wacc0"] + gd["wacc_steps"][j]) for j in jj],
                "rows": [F.p1(gd["g_values"][i]) for i in ii],
                "vals": [[gd["wacc_g"][i][j] for j in jj] for i in ii],
                "center": (ii.index(gi), jj.index(wj)),
            }
    cfg = o.cfg
    price_src = (
        ("사용자 입력 시세" if M.price_entered(s, mode) else "주가 미입력(예시 시세로 계산, 주가·블록 미표시)")
        + (" (예시 입력 — 실제 종가 아님)" if ff.get("example") and M.price_entered(s, mode) else "")
        if mode == "public"
        else "한국거래소 통계정보"
    )
    return {
        "name": cfg["target"]["name"],
        "code": cfg["target"].get("stock_code") or s["code"],
        "market": cfg["target"].get("market", ""),
        "as_of": cfg["meta"]["as_of"],
        "bs_date": cfg["meta"]["bs_date"],
        "version": ver["v"],
        "status": st_["label"],
        "hold": hold,
        "kpi": [
            ("주당가치 (DCF · Base)", "Hold" if hold else F.won0(r.get("per_share")) + "원"),
            ("기업가치 (EV)", "—" if hold else F.amt(r.get("ev")) + "억원"),
            ("주주가치 (Equity)", "—" if hold else F.amt(r.get("equity")) + "억원"),
            (
                "주가 (" + ("입력" if mode == "public" else "기준일") + ")",
                (F.won0(mk.get("close")) + "원" if M.price_entered(s, mode) else "미입력(예시)")
                if F.ok(mk.get("close"))
                else "—",  # P7-U5 U5-2
            ),
            ("WACC / g", f"{F.p1(r.get('wacc'))} / {F.p1(g)}"),
            ("영구가치 비중 (TV / EV)", F.p1(r.get("tv_share"), 0)),
        ],
        "net_cash": (br.get("cash_like") or 0) - (br.get("total_debt") or 0) if br else None,
        "football": ff,
        "judgements": [
            (
                T_.name(x.get("category") or ""),  # KVI2 R3-9: the display dictionary (as the screen)
                T_.name(str(x.get("item") or ""))[:40],
                x.get("status") or "",
                x.get("impact"),
            )
            for x in rows
        ],
        "grid": grid,
        "sources": [
            "재무: DART 정기보고서(접수번호는 엑셀 FS_Hist 출처 칸) · 재무상태표 " + cfg["meta"]["bs_date"],
            "금리: 한국은행 ECOS 국고채·회사채 · MRP 한공회 가이던스",
            "시세: " + price_src,
            f"세션 v{ver['v']} · 엔진 = 작업 화면과 같은 계산",
        ],
    }


def build(o, s, mode: str) -> tuple[bytes, list[str]]:
    """One A4 page in the v4 look (KVI2 R3-5 3-3: v4 colours, Pretendard, card blocks, the data-basis line of 3-2);
    returns the PDF bytes and every text line drawn (in order). The content (values, rows) is content() as before."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch, Rectangle

    from app.wb import basis
    from app.wb.tokens import V4 as V

    matplotlib.rcParams["pdf.fonttype"] = 42
    fr, fb = _fonts()
    c = content(o, s, mode)
    lines: list[str] = []
    fig = plt.figure(figsize=(8.27, 11.69))
    fig.patch.set_facecolor("white")
    L, R = 0.06, 0.94  # page margins (figure fraction)

    def tx(x, y, text, size=9, bold=False, color=V["text"], ha="left"):
        lines.append(str(text))
        fig.text(x, y, str(text), fontproperties=fb if bold else fr, fontsize=size, color=color, ha=ha, va="top")

    def box(x, y, w, h, face=V["card"], edge=V["card_line"], r=0.006):
        fig.add_artist(
            FancyBboxPatch(
                (x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}", transform=fig.transFigure,
                facecolor=face, edgecolor=edge, linewidth=0.8,
            )
        )  # fmt: skip

    def rule(y, x0=L, x1=R, color=V["card_line"]):
        fig.add_artist(Rectangle((x0, y), x1 - x0, 0.0008, transform=fig.transFigure, facecolor=color, edgecolor="none"))

    def section(y, title, right=""):
        tx(L, y, title, 11, True)
        if right:
            tx(R, y + 0.001, right, 8, ha="right", color=V["text_2"])
        rule(y - 0.021)

    # brand row: logo mark + name (left), draft chip (right)
    fig.add_artist(Rectangle((L, 0.962), 0.012, 0.0085, transform=fig.transFigure, facecolor=V["accent"], edgecolor="none"))
    tx(L + 0.018, 0.9725, "Korea Valuation Insights", 8.5, True, V["text_2"])
    box(R - 0.105, 0.9605, 0.105, 0.0135, face=V["accent_bg"], edge=V["accent_bg"], r=0.004)
    tx(R - 0.0525, 0.9715, "자동 생성 초안", 8, True, V["accent_bg_text"], "center")
    # title and the data basis line (3-2)
    tx(L, 0.948, f"{c['name']} ({c['code']}) · Valuation Summary", 16, True)
    tx(
        L,
        0.921,
        f"평가기준일 {c['as_of']} · {basis.label(o.cfg, 'ko')} · 재무상태표 {c['bs_date']} · {c['market']} · "
        f"세션 v{c['version']} · {c['status']}",
        8.5,
        color=V["text_2"],
    )
    # KPI cards (3 x 2)
    cw, ch, gap = 0.284, 0.052, 0.014
    for i, (k, v) in enumerate(c["kpi"]):
        x = L + (i % 3) * (cw + gap)
        y = 0.845 - (i // 3) * (ch + 0.010)
        box(x, y, cw, ch)
        tx(x + 0.012, y + ch - 0.010, k, 8, color=V["text_2"])
        held = c["hold"] and i in (0, 1, 2)
        tx(x + 0.012, y + ch - 0.027, v, 13, True, V["out"] if held else V["text"])
    # football field
    section(0.765, "평가방법별 주당가치 (Football Field)")
    ff = c["football"]
    rows = [x for x in ff["rows"] if F.ok(x.get("lo")) and F.ok(x.get("hi"))]
    ax = fig.add_axes([0.25, 0.575, 0.67, 0.16])
    ax.set_facecolor("white")
    lab = []
    for j, x in enumerate(rows):
        ax.barh(j, x["hi"] - x["lo"], left=x["lo"], height=0.5, color=V["chart_dcf"] if x["kind"] == "dcf" else V["chart_peer"])
        if F.ok(x.get("rep")):
            ax.plot([x["rep"], x["rep"]], [j - 0.3, j + 0.3], color=V["chart_line"], lw=1.4)
        lab.append(f"{x['label']} · {x['sub']}")
        lines.append(f"{x['label']} {F.won0(x['lo'])} ~ {F.won0(x['hi'])}")
    if F.ok(ff.get("price")):
        ax.axvline(ff["price"], color=V["chart_mark"], lw=1, ls="--")
        lines.append(f"주가 {F.won0(ff['price'])}")
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels(lab, fontproperties=fr, fontsize=8, color=V["text"])
    ax.invert_yaxis()
    for t in ax.get_xticklabels():
        t.set_fontproperties(fr)
        t.set_fontsize(7)
        t.set_color(V["text_2"])
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _p: f"{v:,.0f}"))
    ax.grid(axis="x", color=V["card_line_in"], lw=0.6)
    ax.set_axisbelow(True)
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    ax.spines["bottom"].set_color(V["card_line"])
    ax.tick_params(colors=V["text_2"], length=0)
    tx(
        0.25,
        0.553,
        "막대 = 범위(DCF Bear~Bull, Peer 1~3사분위, 경영권 거래 블록), 세로선 = 대표값, 점선 = 주가("
        + ("입력" if mode == "public" else "기준일")
        + ")",
        7,
        color=V["text_2"],
    )
    # judgements (table)
    section(0.525, "주요 판단 (영향 순 상위 5)", "주당 영향(원, 자동 초안 기준)")  # P7-U5 U5-5
    y = 0.494
    for cat, item, status, imp in c["judgements"] or [("", "판단 항목 없음", "", None)]:
        tx(L, y, cat, 8, color=V["text_2"])
        tx(0.22, y, item, 8)
        tx(0.74, y, status, 8, color=V["text_2"])
        tx(R, y, F.signed(imp) + "원" if F.ok(imp) else "—", 8, ha="right")
        rule(y - 0.017, color=V["card_line_in"])
        y -= 0.023
    # sensitivity (3 x 3 around the base, base cell in the accent background)
    section(0.37, "민감도 · WACC × 영구성장률 (주당, 원)")
    gr = c["grid"]
    if gr:
        tx(L, 0.34, "g \\ WACC", 8, color=V["text_2"])
        for j, h in enumerate(gr["cols"]):
            tx(0.32 + j * 0.16, 0.34, h, 8, color=V["text_2"], ha="right")
        for i, (rl, rv) in enumerate(zip(gr["rows"], gr["vals"])):
            yy = 0.317 - i * 0.023
            tx(L, yy, rl, 8)
            for j, v in enumerate(rv):
                center = (i, j) == gr["center"]
                if center:
                    box(0.32 + j * 0.16 - 0.115, yy - 0.017, 0.125, 0.0195, face=V["accent_bg"], edge=V["accent_bg"], r=0.003)
                tx(
                    0.32 + j * 0.16, yy, F.won0(v) if F.ok(v) else "계산 불가", 8, center,
                    V["accent_bg_text"] if center else V["text"], "right",
                )  # fmt: skip
    else:
        tx(L, 0.34, "계산 불가", 8, color=V["text_2"])
    # sources and disclaimer (grey block)
    section(0.235, "출처")
    for i, src in enumerate(c["sources"]):
        tx(L, 0.205 - i * 0.02, src, 8, color=V["text_2"])
    box(L, 0.082, R - L, 0.032, face=V["bg"], edge=V["card_line"], r=0.004)
    tx(L + 0.012, 0.106, DISCLAIMER, 7.5, color=V["text_2"])
    buf = io.BytesIO()
    fig.savefig(
        buf,
        format="pdf",
        metadata={
            "Title": None,
            "Author": None,
            "Subject": None,
            "Keywords": None,
            "Creator": None,
            "Producer": None,
            "CreationDate": None,
        },
    )
    plt.close(fig)
    return buf.getvalue(), lines


def button(c, where: str, labels: tuple[str, str] | None = None, width: str = "stretch") -> None:
    """[Summary PDF 만들기] -> download button for the current version (made on request; ~1 s). labels = (make, download)
    texts in the screen language (KVI2 R3-1: the menu passes its t() keys)."""
    from app.wb.i18n import t

    mk, dl = labels or (t("ex.pdf_make"), t("ex.pdf_dl"))  # KVI2 R3-9: one name 「1쪽 요약」
    if not c.s or not c.o:
        return
    key = ("summary_pdf", c.sid, M.version(c.s)["v"], c.mode, M.ukey(c.s) if c.mode == "public" else "")
    have = st.session_state.get("_pdf") if st.session_state.get("_pdf_key") == key else None
    if have is None:
        if st.button(mk, key=f"pdf_make_{where}", width=width, icon=":material/picture_as_pdf:"):
            try:
                data, _ = build(c.o, c.s, c.mode)
                st.session_state["_pdf"], st.session_state["_pdf_key"] = data, key
                have = data
            except M.NeedInput:
                from app.wb.i18n import t

                st.info(t("pdf.need_input"))  # R3-6 F5: by key (EN screens)
            except Exception as e:  # noqa: BLE001 - shown instead of a stack trace
                from app.wb.i18n import t

                st.error(t("pdf.fail", e=type(e).__name__))
    if have is not None:
        st.download_button(
            dl,
            data=have,
            file_name=f"{c.s['code']}_summary_v{M.version(c.s)['v']}.pdf",
            mime="application/pdf",
            key=f"pdf_dl_{where}",
            width=width,
            icon=":material/download:",
        )
