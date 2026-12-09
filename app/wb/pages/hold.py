"""평가 보류, v4 (KVI2 R3-2, config/r3_2.yaml R3-2-2; spec 3 보류 배너, 5.1; mockups hold_top.jpg / hold_bottom.jpg).

Shown in the summary's body when the auto draft held its headline value and the current version is not confirmed:

    banner          「자동 결과 보류」 + a chip per reason (today's reason text; in public mode the R1 sentence 「기준일 실제 종가로
                    PC에서 판정」 is the chip's tooltip, not part of the label) + 「1순위 판단 보기 →」 (가정·판단)
    key figures     five; the DCF per share grey + 「보류」 (the pre-hold value, never the headline)
    cause breakdown diagnostics.composition as a waterfall: explicit FCF, terminal value, = EV, + cash-like, − debt,
                    + non-operating, − NCI, = equity (the engine's own numbers; 억원 / 백만원 by the unit switch)
    Peer record     summary.peer_screen: relax steps (KSIC digits, market-cap band, candidates, passed), the chosen peers,
                    the companies dropped by the profit and holding rules. 「Peer 직접 지정」 only when the session has a
                    judgement with the peers field (the existing 가정·판단 function)
    먼저 볼 판단     top 6, with the data warnings the engine already gives (estimated D&A rows, peer-range validity reasons,
                    a missing key metric) - no new warning
    확인할 일        the old hold cards 1 · 2 · value input, and the folded 「참고: 보류 전 계산값」

The hold rule is unchanged: the value becomes the representative value when the person confirms. No exact market
multiple is shown (only the reason's own '3배 이상' range, spec 5.3).
"""

from __future__ import annotations

import streamlit as st

from app.wb import components as ui
from app.wb import fmt as F
from app.wb import kit, nav
from app.wb import model as M
from app.wb import text as tx
from app.wb import tokens as K
from app.wb import workhead as W
from app.wb.i18n import t, tn
from app.wb.pages import assume_tab as AT
from src.report.wording import screen_record

V4 = K.V4
COMP = [  # (key, label key, sign shown, kind) - the waterfall rows (diagnostics.composition keys)
    ("explicit", "hold.c.explicit", "", "add"),
    ("tv", "hold.c.tv", "", "add"),
    ("ev", "hold.c.ev", "=", "total"),
    ("cash_like", "hold.c.cash", "+", "add"),
    ("debt", "hold.c.debt", "−", "sub"),
    ("non_operating", "hold.c.nonop", "+", "add"),
    ("nci", "hold.c.nci", "−", "sub"),
    ("equity", "hold.c.equity", "=", "total"),
]


def chip_parts(reason_texts: list, public: bool) -> list[str]:
    """The Korean form of each hold-reason chip: today's reason sentences read as the screen reads them (text.plain_ko,
    the public price mask) and split at ' + ' / '; '. KVI2 R6-1a: also used by the usage guide's hold example test."""
    out = []
    for x in reason_texts or []:
        x = tx.plain_ko(x)
        if public:
            x = tx.public_mask(x)
        out += [p.strip() for p in x.replace("; ", " + ").split(" + ") if p.strip()]
    return out


def reasons(c: nav.Ctx, st_: dict) -> list[tuple[str, str]]:
    """(chip label, tooltip) per hold reason. Today's reason sentences are split at ' + ' / '; ' into chips; in public mode
    a reason that uses the market price gets the R1 sentence (text.PRICE_JUDGED) as its tooltip."""
    hl = dict(st_["headline"])
    out = []
    # the Korean form of each chip; each chip is shown in the page language (KVI2 R3-10)
    for part in chip_parts(hl.get("reasons") or [], c.mode == "public"):
        uses_price = "시장가" in part or "종가" in part
        if uses_price:
            tip = (t("hold.tip.price_public") if c.mode == "public" else t("hold.tip.price_pc"), t("hold.tip.no_multiple"))
        else:
            tip = (t("hold.tip.other"),)
        out.append((tx.plain_words(part), " ".join(tip)))
    return out or [(t("hold.banner"), t("hold.tip.other"))]


def _top1() -> None:
    from app.wb import shell

    rows = st.session_state.get("_hold_top1")
    if rows:
        st.session_state["judge_open"] = rows
    shell.drop_pick()
    nav.go("assume")


def banner(c: nav.Ctx, d: dict) -> None:
    st_ = d["status"]
    top = {k: tx.plain_words(v) if isinstance(v, str) else v for k, v in (st_["headline"].get("top_judgement") or {}).items()}
    if c.mode == "public":
        top = {k: tx.public_mask(v) if isinstance(v, str) else v for k, v in top.items()}
    row1 = next((r for r in AT.visible_rows(c.s) if r.get("rank") == 1), None)
    st.session_state["_hold_top1"] = row1["id"] if row1 else None
    chips = "".join(kit.tip_wrap(f'<span class="kv-pill">‖ {kit.esc(lb)}</span>', tp) for lb, tp in reasons(c, st_))
    with st.container(key="kvholdbar", horizontal=True, vertical_alignment="center", gap="small"):
        st.markdown(
            f'<div class="kv-hb kv-root"><span class="ic" aria-hidden="true">‖</span><div><b class="kv-ht">{kit.esc(t("hold.banner"))}</b>'
            f"<span>{kit.esc(t('hold.sub_input' if st_.get('input') else 'hold.sub'))}</span></div></div>",
            unsafe_allow_html=True,
        )
        st.markdown(f'<div class="kv-hb-chips kv-root">{chips}</div>', unsafe_allow_html=True)
        tip = t("hold.top1_tip", cat=str(top.get("category") or "—"), item=str(top.get("item") or "—"))
        st.button(t("hold.link"), key="hold_top1", on_click=_top1, help=tip)


def render(c: nav.Ctx, d: dict) -> None:
    banner(c, d)
    W.kpis(c, d, hold=True)
    if M.status(c.o, c.s).get("input"):  # KVI2 R6-0G (item 7): the breakdown card is one line + a link (no empty half card)
        with ui.card("hold_comp_in"):
            composition(c)
        with ui.card("hold_peer"):
            peer_record(c)
    else:
        with st.container(key="wsrow1"):
            left, right = st.columns([1, 1], gap="medium")
            with left, ui.card("hold_comp"):
                composition(c)
            with right, ui.card("hold_peer"):
                peer_record(c)
    with ui.card("hold_top"):
        from app.wb.pages import summary

        summary.top_judgements(c, 6, title_key="hold.top.title", warn_html=data_warnings(c, d))
    todo(c)
    pre_values(c)


# ---------------------------------------------------------------- cause breakdown (waterfall)


def waterfall_rows(comp: dict) -> list[dict]:
    """Floating bars of the composition: each row's [start, end] on the value axis (totals start at 0). Values as given
    (백만원, diagnostics.composition); debt and NCI are negative there."""
    out, run = [], 0.0
    for k, lab, sign, kind in COMP:
        if comp.get(k) is None:
            continue
        x = float(comp[k])
        if kind == "total":
            a, b = 0.0, x
            run = x
        else:
            a, b = run, run + x
            run = b
        out.append({"key": k, "label": lab, "sign": sign, "kind": kind, "value": x, "a": min(a, b), "b": max(a, b)})
    return out


def current_comp(c: nav.Ctx) -> dict | None:
    """The waterfall of the CURRENT version (백만원, the diagnostics' keys): explicit + terminal = EV, + cash-like − debt +
    non-operating − NCI = equity, from values.dcf_detail (the numbers the key figures show). None when the version's
    bridge does not add up to its equity (an SOTP or associate path) - the draft's stored breakdown is shown then."""
    from app.wb import values as V

    try:
        d = V.dcf_detail(c.o, c.s, c.mode)
    except Exception:  # noqa: BLE001
        return None
    if d.get("error") or not F.ok(d.get("ev")):
        return None
    ev, br = float(d["ev"]), d.get("bridge") or {}
    tvp = ev * float(d.get("tv_share") or 0)
    debt = br.get("total_debt") if br.get("total_debt") is not None else br.get("net_debt", 0) + br.get("cash_like", 0)
    comp = {
        "explicit": (ev - tvp) * 100, "tv": tvp * 100, "ev": ev * 100,
        "cash_like": float(br.get("cash_like") or 0) * 100, "debt": -float(debt or 0) * 100,
        "non_operating": float(br.get("non_operating") or 0) * 100, "nci": -float(br.get("nci") or 0) * 100,
        "equity": float(d["equity"]) * 100,
    }
    s_ = comp["ev"] + comp["cash_like"] + comp["debt"] + comp["non_operating"] + comp["nci"]
    return comp if abs(s_ - comp["equity"]) <= max(100.0, abs(comp["equity"]) * 1e-3) else None


def composition(c: nav.Ctx) -> None:
    diag = c.o.summ.get("diagnostics") or {}
    # KVI2 R3-10 (1-C 50): the breakdown of the version on screen (it showed the automatic draft's after a save)
    comp = current_comp(c) or diag.get("composition") or {}
    share = diag.get("composition_share") or {}
    unit = F.unit_l(mn=c.mn)
    st.markdown(
        f'<div class="kv-h kv-root"><b class="kv-ht">{kit.esc(t("hold.c.title"))}</b><span class="kv-h-sub">{kit.esc(unit)}</span>'
        f"{kit.tip(t('hold.c.tip'))}</div>",
        unsafe_allow_html=True,
    )
    rows = waterfall_rows(comp)
    if M.status(c.o, c.s).get("input"):  # KVI2 R6-0: the summary is a headline place - EV / equity would give the per share
        st.markdown(f"<p class='kv-note'>{kit.esc(t('input.comp_none'))}</p>", unsafe_allow_html=True)
        st.button(t("input.go_dcf"), key="hold_comp_dcf", type="tertiary", on_click=nav.go, args=("dcf",))  # R6-0G item 7
        return
    if not rows:
        st.markdown(f"<p class='kv-note'>{kit.esc(t('num.na'))}</p>", unsafe_allow_html=True)
        return
    lo = min(0.0, min(r["a"] for r in rows))
    hi = max(r["b"] for r in rows) or 1.0

    def pc(x):
        return (x - lo) / (hi - lo) * 100

    col = {"add": V4["chart_peer"], "sub": V4["chart_neg"], "total": V4["chart_market"]}
    html = ['<div class="kv-wf kv-fill kv-root">']
    for r in rows:
        v = r["value"] / 100  # 백만원 -> 억원 (amt_l takes 억원)
        sign = (r["sign"] + " ") if r["sign"] else ""
        bold = " t" if r["kind"] == "total" else ""
        html.append(
            f'<div class="r{bold}"><span class="l">{kit.esc(sign + t(r["label"]))}</span>'
            f'<div class="tr"><i style="left:{pc(r["a"]):.2f}%;width:{max(pc(r["b"]) - pc(r["a"]), 0.4):.2f}%;background:{col[r["kind"]]}"></i></div>'
            f'<span class="v">{kit.esc(bare_amount(v, c.mn))}</span></div>'
        )
    html.append("</div>")
    # KVI2 R3-4 0-4: the legend of the three bar colours at the card's bottom (the stretched room holds the rows)
    html.append(
        f'<div class="kv-lg kv-root"><span><i class="sw" style="background:{col["add"]}"></i>{kit.esc(t("hold.c.lg_add"))}</span>'
        f'<span><i class="sw" style="background:{col["sub"]}"></i>{kit.esc(t("hold.c.lg_sub"))}</span>'
        f'<span><i class="sw" style="background:{col["total"]}"></i>{kit.esc(t("hold.c.lg_total"))}</span></div>'
    )
    cash = share.get("cash_like")
    if F.ok(cash):
        html.append(f'<p class="kv-note">{kit.esc(t("hold.c.cash_share", p=F.pct_l(cash, d=0)))}</p>')
    st.markdown("".join(html), unsafe_allow_html=True)


def bare_amount(v: float, mn: bool) -> str:
    """An amount in 억원 without its unit (the unit is in the card head): '34,229' / EN '3,422.9' (bn) / '3,422,900' (mn)."""
    import re

    if F.ok(v) and abs(v * (100 if mn else 1)) < 0.5:  # KVI2 R3-4 0-8: zero as 0 like the other (whole-number) rows
        return "0"
    return re.sub(r"^KRW |억원$|백만원$|bn$|mn$", "", F.amt_l(v, mn=mn))


# ---------------------------------------------------------------- Peer selection record


def _peers_row(c: nav.Ctx) -> dict | None:
    """The judgement that already lets the person choose the peers (direct field 'peers'), or None."""
    for r in AT.visible_rows(c.s):
        if "peers" in (r.get("direct_fields") or []) or any(cd.get("field") == "peers" for cd in r.get("candidates") or []):
            return r
    return None


def _open_peers(jid: str, cat: str | None = None) -> None:
    """「Peer 직접 지정」: the judgement list filtered to the Peer category with its first row open (1-C 95)."""
    st.session_state["judge_open"] = jid
    if cat:
        st.session_state["j_cat"] = cat
        st.session_state["_j_sid"] = st.query_params.get("sid")  # keep the filter on the next draw (judge.reset_on_company)
    nav.go("assume")


PEER_CAP = 8  # config/p7b.yaml draft.peers.cap (closest market caps first)


def screen_lines(ps: dict) -> list[str]:
    """KVI2 R6-1b rules 1 · 2: the peer-screen lines both peer cards show (summary peer record of a held company and the
    relative-valuation tab) - companies left out as affiliates, affiliation not checked, 「Peer 부족」. One source."""
    levels = ps.get("levels") or []
    out = []
    aff = [x for lv_ in levels for x in lv_.get("dropped_affiliate") or []]
    if aff:
        out.append(t("hold.p.drop_affiliate", names=_some(sorted({_name(x) for x in aff}))))
    unc = sorted({_name(x) for lv_ in levels for x in lv_.get("unchecked_affiliate") or []} - {_name(x) for x in aff})
    if unc:
        out.append(t("hold.p.unchecked_affiliate", names=_some(unc)))
    if ps.get("short"):  # fewer than 3 selected with KSIC down to 2 digits
        out.append(t("hold.p.short", n=int(ps.get("pass_2digit") or 0)))
    return out


def _some(names: list[str], n: int = 5) -> str:
    """「A · B · C · D · E 외 12곳」 - a long list cut to five (1-C 46)."""
    return " · ".join(names) if len(names) <= n else t("hold.p.more", x=" · ".join(names[:n]), n=len(names) - n)


def peer_record(c: nav.Ctx) -> None:
    summ = c.o.summ or {}
    ps = screen_record(summ, c.o.cfg)  # KVI2 R6-1b: the draft record too (short)
    levels = ps.get("levels") or []
    ksic = str((summ.get("facts") or {}).get("ksic") or c.o.cfg["target"].get("induty_code", ""))
    st.markdown(
        f'<div class="kv-h kv-root"><b class="kv-ht">{kit.esc(t("hold.p.title"))}</b><span class="kv-h-sub">{kit.esc(t("hold.p.ksic", k=ksic))}</span>'
        f"{kit.tip(t('hold.p.tip'))}</div>",
        unsafe_allow_html=True,
    )
    if not levels:
        st.markdown(f"<p class='kv-note'>{kit.esc(t('hold.p.none'))}</p>", unsafe_allow_html=True)
    else:
        last = len(levels) - 1
        body = "".join(
            f'<tr class="{"on" if i == last else ""}"><td>{lv.get("step", "")}</td><td>{kit.esc(lv.get("ksic", ""))}'
            f" <span>({kit.esc(tn('hold.p.digits', lv.get('ksic_digits', '')))})</span></td>"
            f"<td>{kit.esc(t('hold.p.band', a=_band(lv, 0), b=_band(lv, 1)))}</td><td>{lv.get('candidates', 0)}</td><td>{lv.get('pass', 0)}</td></tr>"
            for i, lv in enumerate(levels)
        )
        head = "".join(
            f"<th>{kit.esc(t(k))}</th>" for k in ("hold.p.step", "hold.p.code", "hold.p.cap", "hold.p.cand", "hold.p.pass")
        )
        st.markdown(
            f'<table class="kv-pr kv-root"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>', unsafe_allow_html=True
        )
        chosen = (summ.get("gate") or {}).get("usable_peers") or [p["name"] for p in c.o.cfg.get("peers", [])]
        from app.wb import names  # KVI2 R6-0F: English screens - the DART English names
        from app.wb.i18n import lang
        from app.wb.pages.rel_tab import peer_line

        lv = levels[-1]
        if not chosen and lang() == "ko":  # KVI2 W2b (review A3): no 「0곳:」 line with nothing after it
            lines = [peer_line(c), t("hold.p.chosen0")]
        else:
            lines = [peer_line(c), t("hold.p.chosen", n=len(chosen), names=" · ".join(names.co(x) for x in chosen))]  # R6-1b ④
            # KVI2 R3-10 (1-C 28 · 19): how the passed companies become the chosen ones (cap, then beta and EV/EBITDA)
            lines.append(t("hold.p.rule", p=lv.get("pass", 0), cap=PEER_CAP, n=len(chosen)))
        if lv.get("dropped_profit"):
            lines.append(t("hold.p.drop_profit", names=_some([_name(x) for x in lv["dropped_profit"]])))
        if lv.get("dropped_holding"):
            lines.append(t("hold.p.drop_holding", names=_some([_name(x) for x in lv["dropped_holding"]])))
        lines += screen_lines(ps)  # KVI2 R6-1b rules 1 · 2 (the same lines on the relative-valuation tab)
        st.markdown("".join(f'<p class="kv-note kv-pl">{kit.esc(x)}</p>' for x in lines), unsafe_allow_html=True)
    pr = _peers_row(c)
    with st.container(horizontal=True, key="hold_peer_btns", gap="small"):
        if pr is not None:
            st.button(
                t("hold.p.direct"), key="hold_peer_direct", on_click=_open_peers, args=(pr["id"], str(pr.get("category") or "")),
                help=t("hold.p.direct_tip")
            )
        st.button(t("hold.p.table"), key="hold_peer_table", on_click=nav.go, args=("rel",))


def _band(lv: dict, i: int) -> str:
    b = lv.get("band") or [None, None]
    x = b[i] if len(b) > i else None
    return f"{x:g}" if isinstance(x, (int, float)) else "—"


def _name(x: str) -> str:
    """'GS건설(006360)' -> 'GS건설' (English screens: the DART English name, KVI2 R6-0F); a holding-rule line keeps its
    reason in the tooltip only (shown name first)."""
    import re

    from app.wb import names

    m = re.search(r"\((\d{6})\)", str(x))
    nm = str(x).split("(")[0].strip() or str(x)
    return names.co(nm, m.group(1) if m else None)


# ---------------------------------------------------------------- data warnings the engine already gives


def _period(p) -> str:
    """FY / H1 / H2 of an estimated D&A period in words (1-C 93: 「2023 FY D&A 추정값」)."""
    return t({"FY": "hold.w.fy", "H1": "hold.w.h1", "H2": "hold.w.h2"}.get(str(p), "hold.w.fy")) if p else ""


def peer_invalid_text(why: str) -> str:
    """The engine's peer-range reason in plain words: 「q75 ÷ q25 = 3.7 > 3」 -> 「Peer 배수 범위가 넓음(3.7배)」."""
    import re

    m = re.search(r"q75 ÷ q25 = ([\d.]+)", why)
    if m:
        return t("hold.w.spread", x=m.group(1))
    if "범위 하단" in why:
        return t("hold.w.low")
    return t("hold.w.peer", why=tx.plain_words(why))


def warnings(c: nav.Ctx, d: dict) -> list[str]:
    """Data warnings already in the draft / signals: estimated D&A periods (diagnostics.dna estimated), peer-range validity
    reasons (signals.peer_invalid), a missing key metric (diagnostics.guard key_metric_missing). Nothing new."""
    diag = c.o.summ.get("diagnostics") or {}
    out = [t("hold.w.dna_est", y=x.get("year"), p=_period(x.get("period"))) for x in diag.get("dna") or [] if x.get("estimated")]
    for why in (d.get("sig") or {}).get("peer_invalid") or []:
        out.append(peer_invalid_text(str(why)))
    for g in (diag.get("guard") or {}).get("reasons") or []:
        if g.get("key") == "key_metric_missing":
            out.append(t("hold.w.metric"))
    return out


def data_warnings(c: nav.Ctx, d: dict) -> str:
    w = warnings(c, d)
    if not w:
        return ""
    return f'<div class="kv-dw kv-root">{kit.tip_wrap(kit.esc(t("hold.w.n", n=len(w))) + " · " + kit.esc(w[0]), " / ".join(w))}</div>'


# ---------------------------------------------------------------- the old hold cards (kept)


def todo(c: nav.Ctx) -> None:
    """확인할 일 1 · 2 · value input -> recalculation (the P7-U1 hold cards, unchanged in behaviour)."""
    o, s = c.o, c.s
    hl = dict(M.status(o, s)["headline"])
    top = {k: tx.plain_words(v) if isinstance(v, str) else v for k, v in (hl.get("top_judgement") or {}).items()}
    if c.mode == "public":
        top = {k: tx.public_mask(v) if isinstance(v, str) else v for k, v in top.items()}
    src_ = str((o.summ.get("facts") or {}).get("structure_source", ""))
    if M.status(o, s).get("input"):  # KVI2 R6-0: the balance-sheet filing of the first judgement (input-data hold)
        first = ((o.summ.get("review_ranked") or {}).get("computed") or [{}])[0]
        src_ = str(first.get("detail") or "") + " " + src_
    rc = (M.rcepts(src_) or [""])[0]
    with st.container(key="wsrow2"):
        a, b, d = st.columns(3, gap="medium")
        with a, ui.card("hold_do1"):
            st.markdown(f'<div class="kv-h kv-root"><b class="kv-ht">{kit.esc(t("hold.do1"))}</b></div>', unsafe_allow_html=True)
            st.markdown(
                f"<p class='kv-do'>{kit.esc(str(top.get('alternative') or top.get('item') or t('hold.do1_default')))}</p>",
                unsafe_allow_html=True,
            )
            if rc:
                st.markdown(tx.dart_link(rc, t("hold.dart")), unsafe_allow_html=True)
        with b, ui.card("hold_do2"):
            st.markdown(f'<div class="kv-h kv-root"><b class="kv-ht">{kit.esc(t("hold.do2"))}</b></div>', unsafe_allow_html=True)
            st.markdown(f"<p class='kv-do'>{kit.esc(t('hold.do2_text'))}</p>", unsafe_allow_html=True)
            st.button(t("hold.go_events"), key="hold_events", type="tertiary", on_click=nav.go, args=("events",))
        with d, ui.card("hold_do3"):
            st.markdown(f'<div class="kv-h kv-root"><b class="kv-ht">{kit.esc(t("hold.do3"))}</b></div>', unsafe_allow_html=True)
            row = next((r for r in AT.visible_rows(s) if r.get("rank") == 1), None)
            if row and (row.get("candidates") or row.get("direct_fields")):
                AT._item(c, row)  # noqa: SLF001 - the same item form as the 가정·판단 tab
            else:
                st.markdown(f"<p class='kv-note'>{kit.esc(t('hold.do3_none'))}</p>", unsafe_allow_html=True)
                st.button(t("hold.go_assume"), key="hold_assume", type="tertiary", on_click=nav.go, args=("assume",))


def pre_values(c: nav.Ctx) -> None:
    """「참고: 보류 전 계산값」 (folded): per share, Bear ~ Bull, WACC · TV share, composition shares, reverse solve."""
    o, s = c.o, c.s
    if M.status(o, s).get("input"):  # KVI2 R6-0: no pre-hold values on the summary (the DCF tab keeps them under a band)
        return
    r = M.result(o, s, c.mode)
    d_ = o.summ.get("diagnostics") or {}
    comp = d_.get("composition_share") or {}
    with ui.card("hold_pre"), st.expander(t("hold.pre")):
        ui.lines(
            [
                (
                    t("hold.pre.ps"),
                    F.won_l(r.get("per_share")) if F.ok(r.get("per_share")) else tx.plain_words(r.get("error") or t("num.na")),
                ),
                (
                    t("hold.pre.scen"),
                    f"{F.won0((r.get('scenarios') or {}).get('pessimistic'))} ~ {F.won0((r.get('scenarios') or {}).get('optimistic'))}",
                ),
                (t("hold.pre.wacc_tv"), f"{F.p1(r.get('wacc'), 2)} · {F.p1(r.get('tv_share'))}"),
            ]
            + [
                (t("hold.pre.comp", lab=t(lab)), F.p1(comp[k]))
                for k, lab in (
                    ("explicit", "hold.c.explicit"),
                    ("tv", "hold.c.tv"),
                    ("cash_like", "hold.c.cash"),
                    ("non_operating", "hold.c.nonop"),
                    ("debt", "hold.c.debt"),
                    ("nci", "hold.c.nci"),
                )
                if comp.get(k) is not None
            ]
        )
        rev = d_.get("reverse") or {}
        if rev.get("target"):

            def rv(x):
                return F.p1(x, 2) if F.ok(x) else t("hold.pre.no_fit")

            st.markdown(
                f"<p class='kv-note'>{kit.esc(t('hold.pre.reverse', basis=tx.plain_words(rev.get('basis')), p=F.won0(rev['target']), m=rv(rev.get('margin')), g=rv(rev.get('start_growth')), w=rv(rev.get('wacc'))))}</p>",
                unsafe_allow_html=True,
            )


# ---------------------------------------------------------------- stylesheet


def css() -> str:
    v, r = V4, K.V4_RADIUS
    return f"""
.st-key-kvholdbar {{ background: {v["hold_bg"]}; border: 1px solid {v["hold_line"]}; border-radius: {r["card"]}px; padding: 10px 14px;
  gap: 8px 12px !important; flex-wrap: wrap; }}
.st-key-kvholdbar [data-testid="stElementContainer"] {{ width: auto !important; flex: 0 1 auto; }}
.st-key-kvholdbar [data-testid="stElementContainer"]:last-child {{ margin-left: auto; }}
.kv-hb {{ display: flex; align-items: center; gap: 10px; }}
.kv-hb .ic {{ width: 30px; height: 30px; border-radius: 8px; background: {v["hold_chip"]}; color: {v["hold"]}; display: flex; align-items: center;
  justify-content: center; font-weight: 700; flex: 0 0 auto; }}
.kv-hb .kv-ht {{ display: block; font-size: 14px; font-weight: 700; color: {v["hold_title"]}; line-height: 1.35; }}
.kv-hb div > span {{ font-size: 11px; color: {v["hold"]}; }}
.kv-hb-chips .kv-tip-w {{ text-decoration: none; }}
.kv-hb-chips {{ display: flex; flex-wrap: wrap; gap: 6px; }}
.kv-hb-chips .kv-pill {{ background: {v["card"]}; border: 1px solid {v["hold_line"]}; color: {v["text"]}; font-size: 12px; padding: 4px 10px; border-radius: {r["control"]}px; }}
.st-key-hold_top1 button {{ background: {v["hold_title"]} !important; border-color: {v["hold_title"]} !important; min-height: 34px; }}
.st-key-hold_top1 button p {{ color: {v["card"]} !important; font-weight: 700 !important; white-space: nowrap; }}
.kv-wf {{ display: flex; flex-direction: column; gap: 5px; padding-top: 4px; }}
.kv-wf .r {{ display: grid; grid-template-columns: 124px minmax(0, 1fr) 92px; gap: 10px; align-items: center; font-size: 13px; }}
.kv-wf .r .l {{ color: {v["text"]}; white-space: nowrap; }}
.kv-wf .r.t .l, .kv-wf .r.t .v {{ font-weight: 700; }}
.kv-wf .tr {{ position: relative; height: 12px; }}
.kv-wf .tr i {{ position: absolute; top: 0; height: 12px; border-radius: 2px; display: block; }}
.kv-wf .v {{ text-align: right; color: {v["text"]}; }}
.kv-pr {{ width: 100%; border-collapse: collapse; font-size: 12px; margin-top: 4px; }}
.kv-pr th {{ font-weight: 400; color: {v["text_2"]}; text-align: left; padding: 4px 6px 4px 0; border: none; border-bottom: 1px solid {v["card_line_in"]}; }}
.kv-pr td {{ padding: 5px 6px 5px 0; border: none; border-bottom: 1px solid {v["card_line_in"]}; color: {v["text"]}; }}
.kv-pr th:nth-child(n+4), .kv-pr td:nth-child(n+4) {{ text-align: right; }}
.kv-pr td span {{ color: {v["text_3"]}; font-size: 11px; }}
.kv-pr tr.on td {{ color: {v["hold"]}; font-weight: 700; }}
.kv-pl {{ margin-top: 6px !important; }}
.st-key-hold_peer_btns [data-testid="stElementContainer"] {{ width: auto !important; }}
.st-key-hold_peer_btns button {{ min-height: 30px; padding: 0 12px; border-radius: {r["control"]}px; }}
.st-key-hold_peer_btns button p {{ font-size: 12px; }}
.st-key-hold_peer_direct button {{ background: {v["accent_bg"]}; border-color: {v["accent"]}; }}
.st-key-hold_peer_direct button p {{ color: {v["accent_bg_text"]}; font-weight: 700; }}
.kv-dw {{ display: inline-block; background: {v["hold_bg"]}; border: 1px solid {v["hold_line"]}; color: {v["hold"]}; font-size: 12px;
  padding: 3px 10px; border-radius: {r["control"]}px; max-width: 100%; white-space: normal; }}  /* KVI2 R3-9: wraps (was cut) */
.kv-do {{ font-size: 13px; font-weight: 500; color: {v["text"]}; margin: 2px 0 4px; }}
"""
