"""경영권 프리미엄 tab (P7-U1; KVI2 R3-4 v4 look): three cards - the conditions (stake band, buyer type, sample period as
v4 segments) and the market-cap percentile, the three ways the D6 rule chooses from (neighbours / band table / quantile
regression; the rule and the warnings behind tooltips, the representative median in the accent colour), the block price
table (CP, block per share, implied DLOC; the premium is not applied to the DCF per share - P7-U5 U5-3) with the VWAP
line and stake -> deal amount.
Aggregates only (quartiles and counts); no deal names, dates or per-deal values. Block prices only with a market price
(PC = 한국거래소 통계정보, public = the user's VWAP; before that 「주가 입력 시 표시」). Public cells with n < 10 stay hidden
(the engine's public rule, P7-X2a). Texts by key (app/wb/i18n_x_rel.py)."""

from __future__ import annotations

import streamlit as st

from app.wb import components as ui
from app.wb import fmt as F
from app.wb import kit, nav
from app.wb import model as M
from app.wb.i18n import t, tn

LAB = {
    "lt25": "25% 미만",
    "25to50": "25~50%",
    "gt50": "50% 초과",
    "strategic": "전략적",
    "financial": "재무적",
    "other": "기타",
    "2015-2026": "2015–26",
    "2010-2014": "2010–14",
}
LAB_KEY = {k: "prem.lab." + ("p" + k[:4] if k[0].isdigit() and "-" in k else k) for k in LAB}
METHOD = {"regression": "분위 회귀", "neighbours": "가까운 거래 50건", "band_table": "시가총액 백분위 구간표"}


def lab(x: str) -> str:
    """A condition option in the screen language (LAB holds the Korean texts)."""
    return t(LAB_KEY[x]) if x in LAB_KEY else str(x)


def method_name(m: str) -> str:
    return t(f"prem.m.{m}") if m in METHOD else str(m)


def warn_ko(w: str) -> str:
    """predict.premium_range warnings in plain words of the screen language (Korean = the old texts, same content)."""
    import re

    m = re.match(r"regression q50 (-?[\d.]+%) vs neighbour median (-?[\d.]+%)", w)
    if m:
        return t("prem.w.gap", a=m.group(1), b=m.group(2))
    m = re.match(r"extrapolation: (\w+) sample percentile range ([\d.]+)~([\d.]+)", w)
    if m:
        return t("prem.w.extrap", m=m.group(1), a=m.group(2), b=m.group(3))
    m = re.match(r"cell n<10: (\d+)", w)
    if m:
        return t("prem.w.cell", n=m.group(1))
    m = re.match(r"neighbours filled from the other market: (\d+)", w)
    if m:
        return t("prem.w.other", n=m.group(1))
    m = re.match(r"band table cell n<10: (\d+)", w)
    if m:
        return t("prem.w.band", n=m.group(1))
    if w.startswith("quantile crossing"):
        return t("prem.w.cross")
    return w


def render(c: nav.Ctx) -> None:
    st.markdown(f"<style>{css()}</style>", unsafe_allow_html=True)
    with ui.card("prem_cond"):
        conditions(c)
    with ui.card("prem_methods"):
        methods(c)
    with ui.card("prem_block"):
        block(c)


def _set(sid: str, key_prefix: str) -> None:
    """KVI2 R3-10 (1-C 22): the conditions only change the reference range (the value per share stays ±0), so they are a
    view of this tab - no new version, no 「저장 1회」 session name, no notice over the head buttons."""
    st.session_state[f"prem_view_{sid}"] = {
        "stake_band": st.session_state.get(f"{key_prefix}_sb"),
        "buyer_group": st.session_state.get(f"{key_prefix}_bg"),
        "period": st.session_state.get(f"{key_prefix}_pd"),
    }


def view(c: nav.Ctx) -> dict | None:
    return st.session_state.get(f"prem_view_{c.sid}")


def conditions(c: nav.Ctx) -> None:
    from src.premium.predict import PERIODS

    o, s = c.o, c.s
    pm_cur = view(c) or M.current_value(o, s, "premium") or {}
    v = M.version(s)["v"]
    kp = f"prem_v{v}"
    st.markdown(
        f'<div class="kv-h kv-root"><b class="kv-ht">{kit.esc(t("prem.cond.title"))}</b>{kit.tip(t("prem.cond.tip"))}</div>',
        unsafe_allow_html=True,
    )
    st.markdown(f"<p class='kv-note'>{kit.esc(t('prem.cond.view'))}</p>", unsafe_allow_html=True)
    a, b, d, e = st.columns([1.3, 1.3, 1.1, 1.2], vertical_alignment="bottom")
    with a, st.container(key="kvseg_prem_sb"):
        st.segmented_control(
            t("prem.cond.sb"),
            ["lt25", "25to50", "gt50"],
            default=pm_cur.get("stake_band", "25to50"),
            format_func=lab,
            key=f"{kp}_sb",
            on_change=_set,
            args=(c.sid, kp),
            required=True,
        )
    with b, st.container(key="kvseg_prem_bg"):
        bgs = ["strategic", "financial", "other"]
        st.segmented_control(
            t("prem.cond.bg"),
            bgs,
            default=pm_cur.get("buyer_group") if pm_cur.get("buyer_group") in bgs else "strategic",
            format_func=lab,
            key=f"{kp}_bg",
            on_change=_set,
            args=(c.sid, kp),
            required=True,
        )
    with d, st.container(key="kvseg_prem_pd"):
        per = [x for x in ("2010-2014", "2015-2026") if x in PERIODS]
        st.segmented_control(
            t("prem.cond.pd"),
            per,
            default=pm_cur.get("period") if pm_cur.get("period") in per else per[-1],
            format_func=lab,
            key=f"{kp}_pd",
            on_change=_set,
            args=(c.sid, kp),
            required=True,
        )
    pm = M.premium(o, s, c.mode, view(c))
    with e:
        fixed = f'<span class="s">{kit.esc(t("prem.cond.fixed"))}</span>' if pm.get("pct_fixed") else ""
        st.markdown(
            f'<div class="kv-ppct kv-root"><span class="k">{kit.esc(t("prem.cond.pct", m=o.cfg["target"]["market"]))}</span>'
            f'<span class="v"><b>{pm["pct"]:.1f}</b>{fixed}</span></div>',
            unsafe_allow_html=True,
        )
    msg = st.session_state.pop("prem_msg", None)
    if msg:
        st.error(msg)


def methods(c: nav.Ctx) -> None:
    pm = M.premium(c.o, c.s, c.mode, view(c))
    nb, bd, rg = pm.get("neighbour") or {}, pm.get("band") or {}, pm.get("regression") or {}
    cv = pm.get("cv_improvement")
    pub = c.mode == "public"
    band_cut = pub and (bd.get("n") or 0) < 10
    rep = t("prem.mt.rep")
    na = t("num.na")
    rows = [
        {
            "c": [
                t("prem.m.neighbours"),
                nb.get("n", na),
                F.pct_signed(nb.get("q25")),
                F.pct_signed(nb.get("q50")),
                F.pct_signed(nb.get("q75")),
                rep if pm["method"] == "neighbours" else na,
            ],
            "strong": pm["method"] == "neighbours",
            "hl": {3} if pm["method"] == "neighbours" else set(),
        },
        {
            "c": [
                t("prem.mt.band", b=bd.get("band", "")).strip(),
                bd.get("n", na),
                *(
                    [t("prem.mt.cut")] * 3
                    if band_cut
                    else [F.pct_signed(bd.get("q25")), F.pct_signed(bd.get("q50")), F.pct_signed(bd.get("q75"))]
                ),
                rep if pm["method"] == "band_table" else na,
            ],
            "strong": pm["method"] == "band_table",
            "dim": (bd.get("n") or 0) < 10,
            "hl": {3} if pm["method"] == "band_table" and not band_cut else set(),
        },
        {
            "c": [
                t("prem.m.regression"),
                na,
                F.pct_signed(rg.get("q25")),
                F.pct_signed(rg.get("q50")),
                F.pct_signed(rg.get("q75")),
                (rep if pm["method"] == "regression" else (t("prem.mt.cv", cv=f"{cv:.2%}") if cv is not None else na)),
            ],
            "strong": pm["method"] == "regression",
            "hl": {3} if pm["method"] == "regression" else set(),
        },
    ]
    head = [t("prem.mt.col.method"), "n", t("prem.col.q1"), t("prem.col.med"), t("prem.col.q3"), t("prem.mt.col.adopt")]
    rule = t("prem.mt.rule") + (t("prem.mt.rule_now", cv=f"{cv:.2%}") if cv is not None else "")
    warns = [warn_ko(w) for w in pm.get("warnings") or []]
    tip = rule + (t("prem.mt.caution") + "; ".join(warns) if warns else "")
    note = kit.tip_wrap(kit.esc(t("prem.mt.rep_is", m=method_name(pm["method"]))), tip)
    ui.title_copy(t("prem.mt.title"), t("prem.mt.sub"), note, ui.tsv(head, rows))
    ui.tbl(head, rows, min_width=640)
    if warns:
        st.markdown(
            f'<div class="kv-pwarn kv-root">{kit.tip_wrap(kit.esc(tn("prem.mt.warn", len(warns))), warns)}</div>',
            unsafe_allow_html=True,
        )


def block(c: nav.Ctx) -> None:
    o, s, mn = c.o, c.s, c.mn
    pm = M.premium(o, s, c.mode, view(c))
    blk = pm.get("block")
    wait = not M.price_entered(s, c.mode)  # P7-U5 U5-2: example prices -> block prices wait for the user's price
    pw = t("prem.price_wait")  # = M.PRICE_WAIT in Korean
    head = ["", t("prem.col.q1"), t("prem.col.med"), t("prem.col.q3")]
    qs = ("q25", "q50", "q75")
    rows = [
        {"c": [t("prem.bl.cp")] + [F.pct_signed(pm[q]) for q in qs], "strong": True},
        # KVI2 R3-10 (1-B 13): while the price waits, one note in the row name (it stood in the median cell alone)
        [t("prem.bl.block") + (f" ({pw})" if wait and not blk else "")]
        + ([F.won0(blk[q]) for q in qs] if blk else (["—"] * 3 if wait else [t("num.na")] * 3)),
        [t("prem.bl.dloc")] + [F.p1(pm[q] / (1 + pm[q])) for q in qs],
    ]
    n = pm.get("n_neighbour") if pm["method"] == "neighbours" else (pm.get("band") or {}).get("n")
    m = method_name(pm["method"])
    # KVI2 W2b (review A1): the Korean method name already carries the count (「가까운 거래 50건」) - no second 「50건」
    sub = t("prem.bl.sub", m=m, n=n) if n and f"{n}건" not in m else t("prem.bl.sub0", m=m)
    ui.title_copy(t("prem.bl.title"), sub, "", ui.tsv(head, rows))
    ui.tbl(head, rows)
    a, b, d = st.columns([2.2, 1.4, 2.4], vertical_alignment="center")  # KVI2 R3-10 (1-B 13): one middle line
    vw = F.won_l(pm.get("vwap")) if pm.get("vwap") else (pw if wait else t("prem.bl.vwap_none"))
    src = t("prem.bl.vwap_pub") if c.mode == "public" else t("prem.bl.vwap_pc")
    a.markdown(
        f'<div class="kv-pline kv-root"><span>{kit.esc(t("prem.bl.vwap"))}</span><b>{kit.esc(vw)}</b>'
        f'<span class="s">{kit.esc(src)}</span></div>',
        unsafe_allow_html=True,
    )
    stake = b.text_input(t("prem.bl.stake"), key="prem_stake", placeholder="%")
    try:
        sv = float(str(stake).replace("%", "").strip()) if stake else None
    except ValueError:
        sv = None
    if blk and sv:
        amt = o.ctx.c.market["common_out"] * sv / 100 * blk["q50"] / 1e8
        d.markdown(
            f'<div class="kv-pline kv-root"><b>{kit.esc(t("prem.bl.amt", a=F.amt_l(amt, mn=mn)))}</b>'
            f'<span class="s">{kit.esc(t("prem.bl.amt_med"))}</span></div>',
            unsafe_allow_html=True,
        )
    elif sv and not blk:
        d.markdown(
            f'<div class="kv-pline kv-root"><span class="s">{kit.esc(t("prem.bl.amt_wait", w=pw) if wait else t("prem.bl.amt_vwap"))}</span></div>',
            unsafe_allow_html=True,
        )


def css() -> str:
    """The v4 look of this tab's own parts (scoped to the tab container 'wtab'; tokens only)."""
    from app.wb import tokens as K

    v = K.V4
    return f"""
.st-key-wtab .kv-ppct {{ display: flex; flex-direction: column; gap: 4px; }}
.st-key-wtab .kv-ppct .k {{ font-size: 12px; color: {v["text_2"]}; white-space: nowrap; }}
.st-key-wtab .kv-ppct .v {{ display: flex; align-items: baseline; gap: 8px; min-height: 34px; align-items: center; }}
.st-key-wtab .kv-ppct .v b {{ font-size: 20px; font-weight: 700; color: {v["text"]}; }}
.st-key-wtab .kv-ppct .v .s {{ font-size: 12px; color: {v["text_2"]}; white-space: nowrap; }}
.st-key-wtab [class*="st-key-kvseg_prem_"] [data-testid="stWidgetLabel"] p {{ font-size: 12px; color: {v["text_2"]}; }}
.st-key-wtab .st-key-card_prem_methods .wb-t td.hl {{ background: {v["accent_bg"]}; color: {v["accent_bg_text"]}; font-weight: 700; }}
.st-key-wtab .kv-pwarn {{ font-size: 12px; color: {v["hold"]}; }}
.st-key-wtab .kv-pwarn .kv-tip-w {{ color: {v["hold"]}; }}
/* KVI2 R3-9: the shorter 「주의할 점 N건」 put its hidden box past the right edge at 390 px (6 px sideways scroll) - it opens
   from the mark's left edge (the browser script still keeps the shown box inside the window) */
.st-key-wtab .kv-pwarn .kv-tip-b {{ left: 0; transform: none; }}
.st-key-wtab .kv-pline {{ display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 8px; font-size: 13px; color: {v["text"]};
  min-height: 34px; align-content: center; }}
.st-key-wtab .kv-pline b {{ font-weight: 700; }}
.st-key-wtab .kv-pline .s {{ font-size: 12px; color: {v["text_2"]}; }}
@media (max-width: 1100px) {{
  .st-key-card_prem_cond [data-testid="stHorizontalBlock"], .st-key-card_prem_block [data-testid="stHorizontalBlock"] {{ flex-wrap: wrap !important; row-gap: 8px; }}
  .st-key-card_prem_cond [data-testid="stColumn"], .st-key-card_prem_block [data-testid="stColumn"] {{ flex: 1 1 45% !important; min-width: 220px !important; }}
}}
"""
