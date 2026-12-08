"""KVI2 X2 item 1: the Summary sheet (right after Cover) - per-share values, method ranges, key assumptions, EV to equity
and the checks on one page.

Design (practitioner layout Cover -> Summary -> inputs -> calculation -> outputs, PwC / ICAEW / CFI):
    * every value cell is a formula pointing at another sheet (a defined name or an absolute address): no number is typed
      in and no app value is copied, so the Summary moves with every input like the rest of the model (green link font)
    * column B is the unit column, as on every other sheet
    * the Checks sheet gets NO row reading the Summary: the Summary reads MasterCheck and the Checks sentence, so a check
      on the Summary would be a circular reference (the X1 item 9 reason). Its own formula errors are measured by the
      installed Excel recalculation and tests/test_x2.py
Rows are found by the code's keys (Bridge c.layout["bridge_vals"], Football c.layout["football_rows"], Cover
c.layout["cover_rows"]), never by row numbers, so SOTP and 0-peer drafts lay out the same way.
"""

from __future__ import annotations

from src.excel.context import Ctx
from src.excel.writer import a1

# (label, unit, defined name, kind) - the key assumptions block; a name the model does not have is skipped
ASSUMPTIONS = [
    ("WACC", "%", "WACC", "pct2"),
    ("자기자본비용(Ke)", "%", "Ke", "pct2"),
    ("세후 타인자본비용(Kd)", "%", "Kd_AT", "pct2"),
    ("베타(리레버)", "", "BetaL", "beta"),
    ("무위험이자율(Rf)", "%", "Rf", "pct2"),
    ("시장위험프리미엄(MRP)", "%", "MRP_Eff", "pct2"),
    ("규모위험프리미엄(SRP)", "%", "SRP_Eff", "pct2"),
    ("영구성장률(적용)", "%", "GEff", "pct2"),
    ("RONIC", "%", "RONIC", "pct2"),
    ("출발 성장률", "%", "G0_Sel", "pct"),
    ("정상 영업이익률", "%", "Margin_Sel", "pct"),
    ("명시 마지막 연도", "", "ExplicitEnd", "year"),
    ("영구가치 비중", "%", "TVShare", "pct"),
]
# Bridge rows by key (bridge_cons / bridge_sotp keys) -> Summary label; the first that exist are shown in this order
BRIDGE_ROWS = [
    ("ev", "기업가치(EV, 평가기준일)", "백만원"),
    ("stake_v", "(+) 종속회사 지분가치(시가)", "백만원"),
    ("netcash", "(+) 모회사 순현금", "백만원"),
    ("netdebt", "(−) 순차입금(리스 포함, 음수 = 순현금)", "백만원"),
    ("nonop", "(+) 비영업자산", "백만원"),
    ("sot_listed", "그중 SOTP: 상장 종속회사 지분 시가", "백만원"),
    ("sot_unl", "그중 SOTP: 비상장 종속회사 장부가", "백만원"),
    ("sot_rem", "그중 SOTP: 합친 줄의 관계기업 몫", "백만원"),
    ("hq", "(+) 본사 미배분 공통비 현재가치(음수)", "백만원"),
    ("aff_adj", "계열사 대여금 조정", "백만원"),
    ("nci", "(−) 비지배지분", "백만원"),
    ("equity", "주식가치", "백만원"),
    ("shares", "유통주식수", "주"),
    ("ps", "주당 가치(Gordon)", "원"),
]
INDENT = ("sot_listed", "sot_unl", "sot_rem")
NETDEBT_NOTE = "순차입금 = 이자부부채 + 리스부채 − 현금성자산(보고서 Ⅵ-8과 같은 값)"


def _named(c: Ctx, nm: str) -> bool:
    ref = c.book.reg.names.get(nm)
    return bool(ref and ref[1])


def summary(c: Ctx):
    """Write the Summary sheet. Called after every other sheet (it only reads them; Cover / Football / Bridge layouts)."""
    d, s = c.d, c.sheet("Summary")
    s.widths({0: 34, 1: 8, 2: 14, 3: 14, 4: 14, 5: 36})
    s.text(0, 0, "요약 — 주당가치 · 핵심 가정 · 점검", "title")
    s.text(1, 0, "모든 칸은 다른 시트를 가리키는 수식입니다. 값은 Inputs에서 바꿉니다", "note")
    s.ws.freeze_panes(2, 0)
    r = 3

    def sub(title: str):
        nonlocal r
        s.text(r, 0, title, "subtitle")
        r += 1

    def row(label, unit, formula, kind, note="", bold=False, indent=False):
        nonlocal r
        s.text(r, 0, ("  " if indent else "") + label, "bold" if bold else "label")
        if unit:
            s.text(r, 1, unit, "note")
        s.fx(r, 2, formula, kind, bold=bold)
        if note:
            if note.startswith("="):
                s.fx(r, 5, note, "gen")
            else:
                s.text(r, 5, note, "note")
        r += 1
        return r - 1

    # (가) overview - links to Cover / Inputs
    cr = c.layout.get("cover_rows") or {}
    sub("평가 개요(표지 · Inputs)")
    for lab, key in (("평가 대상", "평가대상"), ("재무 기준일", "재무 기준일"), ("평가 구조", "평가 구조")):
        if key in cr:  # no source note: a long text (SOTP structure) spills over the empty columns to its right
            row(lab, "", f"=Cover!{a1(cr[key], 2, True)}", "gen")
        if key == "평가대상" and _named(c, "ValDate"):
            row("평가기준일", "", "=ValDate", "date", "Inputs")
    row("선택 시나리오", "", "=ScenSel", "gen", "Inputs")
    row("SRP 선택", "%", "=SRP_Sel", "pct2", "Inputs")
    r += 1

    # (나) per share
    bv = c.layout.get("bridge_vals") or {}
    sub("주당가치(원)")
    rp = row("주당 가치(DCF, Gordon)", "원", "=PerShare", "won", "Bridge", bold=True)
    s.style_row(rp, "result")
    row("주당 가치(DCF, Exit)", "원", "=PerShareExit", "won", "Bridge")
    ex = "예시 입력 시세(실제 종가 아님, 표지 참고)" if d.get("example_label") else "기준일 단일 값(한국거래소 통계정보)"
    row("기준일 종가", "원", "=Close", "won", ex)
    if "vs" in bv:
        row("종가 대비(Gordon)", "%", f"=Bridge!{a1(bv['vs'], 2, True)}", "pct", "가정 차이 표시(판단 아님)")
    r += 1

    # (다) method ranges - one row per Football row (SOTP / 0-peer drafts have their own rows; N/M stays N/M)
    f0, f1 = c.layout["football_rows"]
    sub("방법별 범위(원)")
    for j, h in enumerate(["항목", "단위", "낮음", "대표", "높음", "그룹"]):
        s.text(r, j, h, "header", **({"align": "left"} if j in (0, 1, 5) else {}))
    r += 1
    for fr in range(f0, f1 + 1):
        s.fx(r, 0, f"=Football!{a1(fr, 1, True)}", "gen")
        s.text(r, 1, "원", "note")
        s.fx(r, 2, f"=Football!{a1(fr, 2, True)}", "won")  # Football: C low, D high, E representative
        s.fx(r, 3, f"=Football!{a1(fr, 4, True)}", "won")
        s.fx(r, 4, f"=Football!{a1(fr, 3, True)}", "won")
        s.fx(r, 5, f"=Football!{a1(fr, 0, True)}", "gen")
        r += 1
    r += 1

    # (라) key assumptions (existing names only)
    sub("핵심 가정")
    for lab, unit, nm, kind in ASSUMPTIONS:
        if _named(c, nm):
            row(lab, unit, f"={nm}", kind, f"{c.book.reg.names[nm][0]} 시트")
    r += 1

    # (마) EV -> equity -> per share (Bridge rows by key; SOTP drafts show their SOTP rows)
    sub("기업가치 → 주식가치(" + ("SOTP" if d["meta"]["structure"] == "sotp" or d.get("sotp") else "브리지") + ")")
    for key, lab, unit in BRIDGE_ROWS:
        if key not in bv:
            continue
        kind = {"원": "won", "주": "int"}.get(unit, "mn")
        note = NETDEBT_NOTE if key == "netdebt" else "Bridge"  # KVI2 W2a item 15: what the net debt holds, as the report
        rr = row(lab, unit, f"=Bridge!{a1(bv[key], 2, True)}", kind, note, bold=key in ("equity", "ps"),
                 indent=key in INDENT)  # fmt: skip
        if key == "equity":
            s.style_row(rr, "total")
        elif key == "ps":
            s.style_row(rr, "result")
    r += 1

    # (바) checks: MasterCheck, the Checks sentence (ERR · WARN counts), the representative-value verdict
    sub("점검")
    rc = row("전체 점검", "", "=MasterCheck", "gen", "Checks", bold=True)
    from src.excel.writer import status_colours

    status_colours(c.book, s.ws, f"{a1(rc, 2)}:{a1(rc, 2)}")
    ck = c.layout.get("checks_rows")
    if ck:
        row("점검 요약", "", "=Checks!$D$3", "gen", "Checks 3행")
    if _named(c, "DiagHeadline"):
        row("대표값 판정", "", "=DiagHeadline", "gen", "Diagnostics")
    if "hold" in cr:
        row("대표값(표지)", "", f"=Cover!{a1(cr['hold'], 2, True)}", "gen", "표지")
    c.layout["summary_end"] = r
