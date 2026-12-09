"""재무 tab (P7-U1; KVI2 R3-4 v4 look): only the metrics the valuation uses (FY 5 years + LTM) and the data checks (zero
receivables / payables, reconciliation, automatic corrections).

R3-4 (config/r3_4.yaml item 1): one v4 card (title 13/700 + grey source note + copy), the table restyled by main.tab_css,
and the data checks as a hold-style notice (yellow, spec 3 보류 배너 colours: a check to make, not an error) with one chip
per finding and 「변경 이력 →」 as a button (the old hand-coloured div). Values are the same function calls as before
(values.fin_table, model.corrections); only labels go through the dictionary (keys fin.*)."""

from __future__ import annotations

import streamlit as st

from app.wb import components as ui
from app.wb import fmt as F
from app.wb import glossary as G
from app.wb import kit, nav
from app.wb import model as M
from app.wb import tokens as K
from app.wb import values as V
from app.wb.i18n import lang, t

V4 = K.V4
FS_KEY = {"연결": "fin.fs.cfs", "별도": "fin.fs.ofs"}  # values.fin_table 'fs' (engine word) -> screen word


def render(c: nav.Ctx) -> None:
    st.markdown(f"<style>{css()}</style>", unsafe_allow_html=True)
    with ui.card("fin"):
        table(c)


def _unit(mn: bool) -> str:
    """The amount unit of the table head: 억원 / 백만원 (the numbers are F.amt in 억 or 백만; EN 'KRW 100mn' / 'KRW mn')."""
    return t("fin.unit.mn" if mn else "fin.unit.eok")


def _amt(v, mn: bool) -> str:
    """KVI2 R3-10 (1-B 27): English screens in KRW bn like the menu's unit (억 / 10, one decimal); Korean as before."""
    from app.wb.i18n import lang

    if lang() == "en" and not mn and F.ok(v):
        x = float(v) / 10
        s_ = f"{abs(x):,.1f}"
        return f"({s_})" if x < 0 else s_
    return F.amt(v, mn)


def _label(key: str, tip: str = ""):
    """A first-column label by key. The glossary tooltip is looked up with the Korean label (the glossary is Korean, R4),
    so an English label keeps its tooltip."""
    txt, ko = t(key), t(key, "ko")
    if tip:
        return (txt, tip)
    if txt == ko:
        return txt  # Korean: components.tbl finds the glossary tooltip itself (as before)
    gt = G.row_tip(ko)
    return (txt, gt) if gt else txt


def table(c: nav.Ctx) -> None:
    o, s, mn = c.o, c.s, c.mn
    f = V.fin_table(o, s, c.mode)
    ys = f["years"]
    col = f["cols"]
    head = [_unit(mn)] + [F.period(f"FY{y}") for y in ys] + ["LTM"]  # KVI2 W1 item 18: Korean 「2025년」, English FY2025

    def amt(k):
        return [_amt(col[y][k], mn) for y in ys]

    def pct(k):
        return [F.p1(col[y][k], paren=True) for y in ys]

    def days(k):
        return [t("fin.days", n=f"{col[y][k]:.0f}") if F.ok(col[y][k]) else "—" for y in ys]

    rc = [
        t("fin.days2", a=f"{col[y]['dso']:.0f}", b=f"{col[y]['dpo']:.0f}")
        + (" ⚠" if col[y]["rec"] == 0 and col[y]["pay"] == 0 else "")
        for y in ys
    ]
    lt = f["ltm"]
    # KVI2 W2b item 21: Korean screens 「6/30」 (English as before)
    bs = f["bs_date"][5:].replace("-", "/") if lang() == "en" else f"{int(f['bs_date'][5:7])}/{int(f['bs_date'][8:10])}"
    rows = [
        {"c": [_label("fin.row.revenue"), *amt("revenue"), _amt(lt["revenue"], mn)], "strong": True},
        [_label("fin.row.growth"), *pct("growth"), ""],
        {"c": [_label("fin.row.op"), *amt("op"), _amt(lt["op"], mn)], "strong": True},
        [_label("fin.row.margin"), *pct("margin"), F.p1(lt["margin"], paren=True)],
        [_label("fin.row.ebitda_margin"), *pct("ebitda_margin"), ""],
        [_label("fin.row.roe"), *pct("roe"), ""],
        {"c": [_label("fin.row.capex"), *pct("capex_ratio"), ""], "top": True},
        [_label("fin.row.dna"), *pct("dna_ratio"), ""],
        [_label("fin.row.dio"), *days("dio"), ""],
        [_label("fin.row.rcpay", t("fin.row.rcpay_tip")), *rc, ""],
        {"c": [t("fin.row.net_cash", d=bs), *[""] * len(ys), _amt(lt["net_cash"], mn)], "top": True},
        [_label("fin.row.debt"), *amt("debt"), _amt(lt["debt"], mn)],
    ]
    fs = t(FS_KEY[f["fs"]]) if f["fs"] in FS_KEY else f["fs"]
    ui.title_copy(t("fin.title"), "", ui.esc(t("fin.note", fs=fs, unit=_unit(mn))), ui.tsv(head, rows))
    ui.tbl(head, rows, shade=(len(head) - 1,), min_width=720)
    checks(c, f)


def findings(c: nav.Ctx, f: dict) -> list[str]:
    """The data-check findings of the old warning box (same conditions, same texts)."""
    o = c.o
    warns = []
    if f["zero_rec"] or f["zero_pay"]:
        what = "·".join(t(x) for x, z in (("fin.check.rec", f["zero_rec"]), ("fin.check.pay", f["zero_pay"])) if z)
        warns.append(t("fin.check.zero", what=what))
    rec = (o.summ.get("checks") or {}).get("S4_recon") or {}
    bad = len(rec.get("bad") or [])
    if bad:
        warns.append(t("fin.check.recon", n=bad))
    cr = M.corrections(o)
    est = [d for d in cr["dna"] if d.get("estimated")]
    if cr["debt_reclass"] or est or cr["basis_fill"]:
        warns.append(t("fin.check.corr", n=len(cr["debt_reclass"]) + len(est) + len(cr["basis_fill"])))
    return warns


def checks(c: nav.Ctx, f: dict) -> None:
    """The findings as a hold-style notice (title + one chip per finding + 「변경 이력 →」). Nothing found: nothing drawn
    (as before)."""
    warns = findings(c, f)
    if not warns:
        return
    chips = "".join(f'<span class="kv-pill">! {kit.esc(w)}</span>' for w in warns)
    with st.container(key="kvfincheck", horizontal=True, vertical_alignment="center", gap="small"):
        st.markdown(
            f'<div class="kv-fc kv-root" role="status"><b class="kv-ht">{kit.esc(t("fin.check.title"))}</b>'
            f'<span class="kv-fc-chips">{chips}</span></div>',
            unsafe_allow_html=True,
        )
        st.button(t("sum.history"), key="fin_to_history", type="tertiary", on_click=nav.go, args=("history",))


def css() -> str:
    v, r = V4, K.V4_RADIUS
    return f"""
.st-key-kvfincheck {{ background: {v["hold_bg"]}; border: 1px solid {v["hold_line"]}; border-radius: {r["card"]}px; padding: 8px 12px;
  gap: 6px 12px !important; flex-wrap: wrap; }}
.st-key-kvfincheck [data-testid="stElementContainer"] {{ width: auto !important; flex: 0 1 auto; min-width: 0; }}
.st-key-kvfincheck [data-testid="stElementContainer"]:last-child {{ margin-left: auto; }}
.st-key-kvfincheck .st-key-fin_to_history button p {{ font-size: 12px !important; font-weight: 500 !important; color: {v["hold_title"]} !important; white-space: nowrap; }}
.kv-fc {{ display: flex; flex-wrap: wrap; align-items: center; gap: 6px 10px; }}
.kv-fc .kv-ht {{ font-size: 13px; font-weight: 700; color: {v["hold_title"]}; white-space: nowrap; }}
.kv-fc-chips {{ display: flex; flex-wrap: wrap; gap: 6px; }}
.kv-fc-chips .kv-pill {{ background: {v["card"]}; border: 1px solid {v["hold_line"]}; color: {v["hold"]}; font-size: 12px; padding: 3px 10px;
  border-radius: {r["control"]}px; white-space: normal; }}
"""
