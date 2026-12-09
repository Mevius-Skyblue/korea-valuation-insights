"""The head of the v4 summary and hold screens (KVI2 R3-2, config/r3_2.yaml R3-2-1 / R3-2-2; spec 3, 5.1, 5.5).

    top(c, hold)        title 「요약」 + example-price chip + version (+ 변경 이력 when earlier versions exist) + Bear/Base/Bull
                        + price (PC: the as-of close; public: 「주가 입력」 popover) + 확정 · 내보내기, then the snapshot warning
    verdict(c, d)       the verdict line (spec 5.1): auto result · Peer signal · market signal · anomaly count · pending
                        judgements · valuation date. Tab moves are buttons (a link reloads the page = a new browser session,
                        so the public workspace would be lost); the anomaly item is an in-page anchor to the checklist
    kpis(c, d, hold)    six key figures (hold: five, the DCF per share grey + 「보류」); the old sub lines are tooltips; from
                        v1 on 「v0 값 · 차이」 under the per share (spec 5.5)
    data(c)             the values every part reads once per run (no new calculation: model / values functions of today)

KVI2 R3-4: every other work tab and 변경 이력 use top(c, hold, page) too (shell.top and shell.kpi_band are gone). The KPI figures sit in the container key
'kpiband' so the fixed bar of P7-U2 (client.py) still knows when they scroll out of view, and '_mini' holds the same
numbers for that bar.
"""

from __future__ import annotations

import streamlit as st

from app.wb import fmt as F
from app.wb import kit, nav
from app.wb import model as M
from app.wb import tokens as K
from app.wb.i18n import lang, t

V4 = K.V4
LIGHT_DOT = {"초록": "green", "노랑": "yellow", "빨강": "red"}


# ---------------------------------------------------------------- values of one run


def data(c: nav.Ctx) -> dict:
    """Everything the head reads (once per run): status, the chosen scenario's result, v0, signals, KPI values, counts."""
    from app.wb import shell
    from app.wb import values as V

    o, s = c.o, c.s
    key = (st.session_state.get("_run_no"), c.sid, M.version(s)["v"], shell.scenario(), M.ukey(s), c.mode)
    hit = st.session_state.get("_wh_data")
    if hit and hit[0] == key:
        return hit[1]
    st_ = M.status(o, s)
    scen = shell.scenario()
    d: dict = {"status": st_, "hold": st_["hold"] and st_["label"] != "확정", "scen": scen, "v": M.version(s)["v"]}
    try:
        d["k"] = V.kpi(o, s, c.mode, scen)
    except M.NeedInput as e:
        d["k"], d["need"] = None, str(e)
    try:
        d["sig"] = M.signals(o, s, c.mode)
        d["r_scen"] = V.scen_result(o, s, c.mode, scen)
    except M.NeedInput:
        d["sig"], d["r_scen"] = {}, {}
    diag = o.summ.get("diagnostics") or {}
    d["anomalies"] = list(diag.get("anomalies") or [])
    d["n_anom"] = sum(1 for a in d["anomalies"] if a.get("on"))
    d["n_judge"] = shell.tab_counts(c).get("assume", 0)  # the menu badge's count (spec 5.5)
    d["price_on"] = M.price_entered(s, c.mode)
    st.session_state["_wh_data"] = (key, d)
    return d


def peer_position(d: dict) -> tuple[str, str, float | None]:
    """(position key 'above' | 'in' | 'below' | 'na', dot level, DCF ÷ Peer median) - the light and the range of today's
    signals (src/pipeline/diagnose.signals), the per share of the chosen scenario as in the old summary chip."""
    sig, r = d.get("sig") or {}, d.get("r_scen") or {}
    ps = r.get("per_share")
    q25, q75, med = sig.get("q25"), sig.get("q75"), sig.get("peer_median")
    rp = ps / med if F.ok(ps) and F.ok(med) and med > 0 else None
    light = sig.get("light_peer")
    if light in (None, "회색") or not (F.ok(q25) and F.ok(q75)) or not F.ok(ps):
        return "na", "", rp
    pos = "above" if ps > q75 else ("below" if ps < q25 else "in")
    return pos, LIGHT_DOT.get(light, ""), rp


def market_signal(d: dict) -> tuple[str, str]:
    """(text, dot level) of the market signal: price not typed -> empty ring (spec 3 신호 점)."""
    sig = d.get("sig") or {}
    if not d.get("price_on") or not sig.get("ratio_market"):
        return t("sum.sig.market_wait"), "empty"
    return t("sum.sig.market_x", x=F.mult_l(sig["ratio_market"])), LIGHT_DOT.get(sig.get("light_market"), "")


# ---------------------------------------------------------------- top row


def version_label(c: nav.Ctx) -> tuple[str, str]:
    """shell.version_text by dictionary keys (the same states and the same Korean words): confirmed with its time,
    held, changes since the last confirmation, or the draft."""
    from app.wb import shell

    s = c.s
    v = M.version(s)["v"]
    cf = s.get("confirmed") or {}
    n = shell.dirty(s)
    if cf.get("v") == v:
        return t("sum.ver.confirmed", v=v, at=F.kst(cf.get("at"), clock=True)).rstrip(), ""
    if M.status(c.o, s)["hold"]:
        return t("sum.ver.hold", v=v) + (t("sum.ver.dirty_tail", n=n) if n else ""), "warn"
    return (t("sum.ver.dirty", v=v, n=n) if n else t("sum.ver.draft")), ""


def _hist() -> None:
    nav.go("history")


def crumb(c: nav.Ctx) -> str:
    """KVI2 R3-9 (item 9): the company name before every work tab's title (「유니셈 › 요약」), small - with many tabs open
    the head says which company this is."""
    from app.wb import names

    if not c.s:
        return ""
    nm = names.co(c.s["name"], c.s.get("code"))  # KVI2 R6-0F: English screens - the DART English name (full in the tooltip)
    # KVI2 R6-0G (item 2): the name shrinks with 「…」 (style._r60g_css), 「›」 stays
    return f'<span class="kv-crumb" title="{kit.attr(nm)}"><span class="kv-crumb-n">{kit.esc(nm)}</span> <i aria-hidden="true">›</i></span>'


def unsaved(c: nav.Ctx) -> str:
    """KVI2 R3-9 (item 38): 「저장 전 N건」 when 가정·판단 has staged choices that are not saved yet (they stay while the
    person moves between tabs, so the other tabs say so too)."""
    from app.wb.pages import judge

    n = len(judge.stage(c.sid)) if c.sid else 0
    if not n:
        return ""
    return f'<span class="kv-unsaved">{kit.tip_wrap(kit.esc(t("sum.unsaved", n=n)), t("sum.unsaved_tip"))}</span>'


def market_click(c: nav.Ctx) -> None:
    """KVI2 R3-9 (item 35): 「시장 신호 · 주가 입력 필요 →」 opens the price window when no price is typed (public);
    with a price it goes to 상대가치 as before."""
    if c.mode == "public" and not M.price_entered(c.s, c.mode):
        st.session_state["_price_dlg"] = True
    else:
        nav.go("rel")


def top(c: nav.Ctx, hold: bool = False, page: str = "summary") -> None:
    """Title row of the summary (both the pass and the hold view) and, KVI2 R3-4, of every other work tab and 변경 이력:
    title · example-price chip · version · (변경 이력 →) · Bear/Base/Bull · price · 확정 · 내보내기 (one function)."""
    from app.wb import shell

    s = c.s
    v = M.version(s)["v"]
    txt, cls = version_label(c)
    ex = c.mode == "public" and (s.get("public_inputs") or {}).get("example") and not M.price_entered(s, c.mode)
    chip = kit.tip_wrap(f'<span class="kv-exchip">{kit.esc(t("sum.example"))}</span>', t("sum.example_tip")) if ex else ""
    note = (  # P7-U3 U3-3a: the public workspace is deleted after 6 hours
        f'<span class="kv-vernote">{kit.tip_wrap(kit.esc(t("sum.six_hours")), t("sum.six_hours_tip"))}</span>'
        if c.mode == "public" and shell.dirty(s)
        else ""
    )
    from app.wb import basis

    # R3-5 3-2: valuation date · financial basis under the title (the summary has them in its verdict line below)
    bl = (
        ""
        if page == "summary"
        else f'<div class="kv-wsbasis">{kit.esc(t("basis.line", d=c.o.cfg["meta"]["as_of"]))} · {basis.html(c.o.cfg, c.mode)}</div>'
    )
    with st.container(key="wstop"):
        a, h, sc, p, e = st.columns([4.4, 1.15, 2.0, 1.4, 1.95], vertical_alignment="center")
        a.markdown(
            f'<div class="kv-wstitle kv-root">{crumb(c)}<h1>{kit.esc(page_title(page))}</h1>{chip}'
            f'<span class="wb-ver kv-ver {cls}" data-testid="wb-version" title="{kit.attr(txt)}"><span class="n">{kit.esc(txt)}</span>'
            f'<span class="calc">{kit.esc(t("sum.calc"))}</span></span>{note}{unsaved(c)}</div>{bl}',
            unsafe_allow_html=True,
        )
        if v >= 1 and page != "history":  # spec 5.5: the earlier versions are in 변경 이력
            h.button(t("sum.history"), key="ws_hist", type="tertiary", on_click=_hist, help=t("sum.history_tip", n=v))
        with sc, st.container(key="kvseg_scen"):
            shell.scen_switch("scen_band")
        with p:
            price(c)
        e.button(
            t("sum.export"),
            key="top_export",
            type="primary",
            icon=":material/ios_share:",
            on_click=nav.go,
            args=("export",),
            width="stretch",
        )
    shell.snapshot_band(c)


def page_head(title: str, sub: str = "", key: str = "wphead") -> None:
    """KVI2 R3-4: the head of a page without an open company (세션 관리, 참고 데이터, 문서, 간이 계산기): title 18/700 + one
    grey line (source / basis), in the same place and size as the work tabs' head."""
    sb = f'<span class="kv-psub">{kit.esc(sub)}</span>' if sub else ""
    st.markdown(f'<div class="kv-ptitle kv-root" data-key="{key}"><h1>{kit.esc(title)}</h1>{sb}</div>', unsafe_allow_html=True)


def page_title(page: str) -> str:
    return t("rail.history") if page == "history" else t(f"rail.tab.{page}")


def mini(c: nav.Ctx, d: dict) -> None:
    """KVI2 R3-4: the numbers of the fixed scroll bar on a tab without the key-figure band (the same five as kpis())."""
    k = d.get("k")
    if k is None or k["r"].get("per_share") is None:
        st.session_state["_mini"] = None
        return
    r, r0 = k["r"], k["r0"]
    ps, ps0 = r.get("per_share"), r0.get("per_share")
    g = float(M.version(c.s)["overrides"].get("g_terminal", c.o.ctx.base_cfg["forecast"]["human"]["g_terminal"]))
    hold = d["hold"]
    # KVI2 W2b item 16: the same 「주가 입력 필요」 as the summary's key figure (Korean screens; the number is unchanged)
    need_sub = t("sum.kpi.need_sub") if lang() == "ko" and M.needs_sub_price(c.o, c.s, c.mode) else ""
    st.session_state["_mini"] = [
        (
            t("sum.kpi.ps"),
            t("status.hold") if hold else (need_sub if need_sub else F.won_l(ps)),
            "" if hold or not F.ok(ps0) or not d["v"] else f"v0 {F.signed(ps - ps0)}",
        ),
        (t("mini.ev"), F.amt_l(r["ev"], mn=c.mn), ""),
        (t("sum.kpi.eq"), F.amt_l(r["equity"], mn=c.mn), ""),
        ("WACC / g", f"{F.p1(r.get('wacc'))} / {F.p1(g)}", ""),
        (t("sum.kpi.tv"), F.p1(r.get("tv_share"), 0), ""),
    ]
    if hold and d["status"].get("input"):  # KVI2 R6-0: no calculated value in the sticky bar (as the key figures)
        m = st.session_state["_mini"]
        st.session_state["_mini"] = [(t("sum.kpi.ps"), t("input.label"), ""), (t("mini.ev"), "—", ""), (t("sum.kpi.eq"), "—", ""),
                                     m[3], (t("sum.kpi.tv"), "—", "")]  # fmt: skip


def price(c: nav.Ctx) -> None:
    """PC: the as-of close (한국거래소 통계정보, the old KPI cell 「주가 / 시가총액」). Public: the 「주가 입력」 popover with the
    target close / VWAP form (pub_close_kpi …, the old KPI cell's [입력])."""
    o, s = c.o, c.s
    mk = M.market(o, s, c.mode)
    close = mk.get("close")
    u = F.unit_l(mn=c.mn)
    if c.mode == "pc":
        cap = F.amt_l((mk.get("mktcap_won") or 0) / 1e8, mn=c.mn) if close else ""
        tip = t("sum.price_pc_tip", cap=cap, vwap=F.won_l(mk.get("vwap")))
        st.markdown(
            f'<div class="kv-price kv-root">{kit.tip_wrap(kit.esc(t("sum.price_v", p=F.won_l(close))) if close else "—", tip)}</div>',
            unsafe_allow_html=True,
        )
        return
    on = M.price_entered(s, c.mode)
    label = t("sum.price_v", p=F.won_l(close)) if on and close else t("sum.price_in")
    if st.session_state.pop("_price_dlg", False):  # KVI2 R3-9 (item 35): opened by 「시장 신호 · 주가 입력 필요 →」
        st.dialog(t("sum.price_in"))(_price_body)(c, on, close, u)
    if st.session_state.pop("_close_pop", False):  # KVI2 R3-10 (1-C 8): the window closes after a save (client.py)
        st.markdown("<div data-kv-closepop='1' style='display:none'></div>", unsafe_allow_html=True)
    # (1-C 71): no tooltip on the button - it stayed over the open window; the window says the same in its first line
    with st.popover(label, width="stretch"):
        _price_body(c, on, close, u, key="kpi")


def _price_body(c: nav.Ctx, on: bool, close, u: str, key: str = "dlg") -> None:
    """The target close / VWAP form with its note (the 주가 popover, and the window the market signal opens)."""
    from app.wb import shell

    if on and close:
        shares = c.o.ctx.c.market["common_out"]
        st.markdown(
            f'<p class="wb-kpi-note">{kit.esc(t("sum.price_cap", cap=F.amt_l(close * shares / 1e8, mn=c.mn)))}</p>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(f'<p class="wb-kpi-note">{kit.esc(t("sum.price_help"))} {kit.esc(t("sum.price_wait_tip"))}</p>', unsafe_allow_html=True)
    shell.public_form(c, key, target_only=True)


# ---------------------------------------------------------------- verdict line


def _btn_css(key: str, dot: str = "", badge: str = "", tone: str = "") -> str:
    """Per-run CSS of one verdict button: a signal dot or a count badge before the label (like the menu's counts)."""
    sel = f".st-key-{key} button p::before"
    if dot:
        col = {"green": V4["pass"], "yellow": V4["hold"], "red": V4["fail"]}.get(dot)
        fill = f"background:{col}" if col else f"background:{V4['card']};box-shadow:inset 0 0 0 1.5px {V4['text_3']}"
        return f'{sel}{{content:"";display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:7px;vertical-align:1px;{fill}}}'
    if badge:
        bg, fg = (V4["hold_chip"], V4["hold"]) if tone == "warn" else (V4["accent_bg"], V4["accent_bg_text"])
        return (
            f'{sel}{{content:"{badge}";display:inline-block;min-width:18px;padding:0 5px;margin-right:7px;border-radius:4px;'
            f"background:{bg};color:{fg};font-weight:700;font-size:12px;line-height:18px;text-align:center}}"
        )
    return ""


def verdict(c: nav.Ctx, d: dict) -> None:
    """The verdict line of a passed (or confirmed) company. Each item goes to its place (spec 5.1)."""
    st_ = d["status"]
    pos, dot, rp = peer_position(d)
    sig = d.get("sig") or {}
    css = []
    if st_["label"] == "확정":
        res = kit.chip("pass", t("sum.v.confirmed"))
    else:
        res = kit.chip("pass", t("sum.v.pass"))
    gate_tip = t("sum.v.pass_tip")
    peer_lab = t("sum.v.peer_na") if pos == "na" else t(f"sum.v.peer_{pos}") + (f" · {F.mult_l(rp)}" if rp else "")
    peer_tip = t(
        "sum.v.peer_tip", basis=sig.get("peer_basis") or "EV/EBITDA", lo=F.won_l(sig.get("q25")), hi=F.won_l(sig.get("q75"))
    )
    m_lab, m_dot = market_signal(d)
    if m_dot == "empty":  # KVI2 R3-10F (item 15): the band's short form (EN 「Market · price needed」), the card keeps the long one
        m_lab = t("sum.v.m_wait")
    with st.container(key="kvverdict", horizontal=True, vertical_alignment="center", gap="small"):
        st.markdown(f'<span class="kv-v-res">{kit.tip_wrap(res, gate_tip)}</span>', unsafe_allow_html=True)
        st.button(f"{peer_lab} →", key="kvv_peer", type="tertiary", on_click=nav.go, args=("rel",), help=peer_tip)
        css.append(_btn_css("kvv_peer", dot=dot or "empty"))
        st.button(f"{m_lab} →", key="kvv_mkt", type="tertiary", on_click=market_click, args=(c,), help=t("sum.v.market_tip"))
        css.append(_btn_css("kvv_mkt", dot=m_dot or "empty"))
        n = d["n_anom"]
        st.markdown(
            f'<a class="kv-v-anom" href="#kv-check" target="_self" title="{kit.attr(t("sum.v.anom_tip"))}">'
            f'<span class="kv-badge kv-warn">{n}</span>{kit.esc(t("sum.v.anom"))} →</a>',
            unsafe_allow_html=True,
        )
        st.button(
            t("sum.v.judge") + " →",
            key="kvv_judge",
            type="tertiary",
            on_click=nav.go,
            args=("assume",),
            help=t("sum.v.judge_tip"),
        )
        css.append(_btn_css("kvv_judge", badge=str(d["n_judge"]), tone="accent"))
        st.markdown(f'<span class="kv-v-date">{date_html(c)}</span>', unsafe_allow_html=True)
    st.markdown("<style>" + "".join(css) + "</style>", unsafe_allow_html=True)


def date_html(c: nav.Ctx) -> str:
    """'평가기준일 2026-09-30 · DART ↗' (the old sub row: date and the DART link of the share / structure filings)."""
    from app.wb import text as tx

    o, cfg = c.o, c.o.cfg
    rc = list(
        dict.fromkeys(
            M.rcepts(str((cfg.get("shares") or {}).get("source", "")))
            + M.rcepts(str((o.summ.get("facts") or {}).get("structure_source", "")))
        )
    )
    href = tx.DART_VIEW + rc[0] if rc else "https://dart.fss.or.kr/"
    rtip = " · ".join(rc[:2])
    from app.wb import basis

    return (
        f"{kit.tip_wrap(kit.esc(t('verdict.asof') + ' ' + cfg['meta']['as_of']), t('sum.asof_tip'))}"
        f" · {basis.html(cfg, c.mode)}"  # R3-5 3-2: the financial basis next to the valuation date
        f' · <a href="{href}" target="_blank" rel="noopener" title="{kit.attr(rtip)}">DART ↗</a>'
    )


# ---------------------------------------------------------------- key figures


def _pc(v) -> str:
    """A rate on a tooltip line: whole % when it is whole ('8%'), else 2 decimals ('3.35%')."""
    if not F.ok(v):
        return "—"
    x = float(v) * 100
    return f"{x:.0f}%" if abs(x - round(x)) < 1e-9 else f"{x:.2f}%"


def kpis(c: nav.Ctx, d: dict, hold: bool = False) -> None:
    """Six key figures (hold: five). Values are today's (values.kpi); the old sub lines are the tooltips."""
    from app.wb import shell

    o, s, mn = c.o, c.s, c.mn
    k = d.get("k")
    scen_lab = shell.SCEN_LABEL[d["scen"]]
    ps_lab = t("sum.kpi.ps") + ("" if d["scen"] == "base" else f" · {scen_lab}")
    if hold:
        ps_lab = t("sum.kpi.ps_hold", sc=scen_lab)
    mini = None
    if k is None or k["r"].get("per_share") is None:
        err = (k or {}).get("r", {}).get("error") if k else d.get("need")
        cells = [kit.kpi(ps_lab, "—", (t("sum.kpi.need"),) if not k else str(err or t("num.na")))]
        cells += [
            kit.kpi(t(f"sum.kpi.{x}"), "—") for x in (["ev", "eq", "wacc", "tv"] if hold else ["ev", "eq", "wacc", "g", "tv"])
        ]
    else:
        r, r0 = k["r"], k["r0"]
        sc = r.get("scenarios") or {}
        ps, ps0 = r.get("per_share"), r0.get("per_share")
        d_ps = F.signed(ps - ps0) if F.ok(ps) and F.ok(ps0) else "—"
        br = k.get("bridge") or {}
        eb = k.get("ltm_ebitda")
        evx = F.mult_l(r["ev"] / eb) if F.ok(eb) and eb > 0 else t("num.na")
        nc = (br.get("cash_like") or 0) - (br.get("total_debt") or 0) if br else None
        w = r.get("wacc")
        g = float(M.version(s)["overrides"].get("g_terminal", o.ctx.base_cfg["forecast"]["human"]["g_terminal"]))
        sub = kit.kpi_sub(d["v"], F.won0(ps0), d_ps) if F.ok(ps0) and not hold else ""
        rng = f"{F.won0(sc.get('pessimistic'))} ~ {F.won0(sc.get('optimistic'))}"
        # KVI2 R3-10 (1-C 42): at or below zero the figure reads 「0 이하」 (the computed value in the tooltip, 11/28 rule);
        # (1-C 7): a public SOTP with the example subsidiary closes waits for the user's prices
        ps_txt, ps_np = F.per_share_l(ps)
        need_sub = M.needs_sub_price(o, s, c.mode)
        if need_sub:
            ps_txt, ps_np = t("sum.kpi.need_sub"), t("sum.kpi.need_sub_tip", v=F.won_l(ps))
        if hold:
            ps_val = (
                f'<span class="kv-held">{kit.esc(ps_txt)}</span> <span class="kv-held-b">{kit.esc(t("status.hold"))}</span>'
            )
            ps_tip = (t("sum.kpi.ps_hold_tip"), ps_np, t("sum.kpi.ps_tip2", rng=rng), t("sum.kpi.ps_hold_next"))
        else:
            ps_val = kit.esc(ps_txt)
            ps_tip = (t("sum.kpi.ps_tip1"), ps_np, t("sum.kpi.ps_tip2", rng=rng), t("sum.kpi.ps_tip3", d=d_ps))
        ps_tip = tuple(x for x in ps_tip if x)
        cells = [
            kit.kpi(ps_lab, ps_val, ps_tip, sub=sub, accent=not hold),
            kit.kpi(t("sum.kpi.ev"), kit.esc(F.amt_l(r["ev"], mn=mn)), (t("sum.kpi.ev_tip1"), t("sum.kpi.ev_tip2", x=evx))),
            kit.kpi(
                t("sum.kpi.eq"),
                kit.esc(F.amt_l(r["equity"], mn=mn)),
                (
                    t("sum.kpi.eq_tip1"),
                    t("sum.kpi.eq_tip2", nc=F.amt_l(nc, mn=mn), nop=F.amt_l(br.get("non_operating"), mn=mn)) if br else "",
                ),
            ),
            kit.kpi(
                t("sum.kpi.wacc"),
                kit.esc(F.pct_l(w)),
                (
                    t("sum.kpi.wacc_tip1"),
                    t(
                        "sum.kpi.wacc_tip2",
                        b=F.beta(r.get("beta_u")),
                        mrp=_pc(M.current_value(o, s, "mrp")),
                        srp=_pc(r.get("srp")),
                    ),
                ),
            ),
        ]
        if not hold:
            cells.append(kit.kpi(t("sum.kpi.g"), kit.esc(F.pct_l(g)), (t("sum.kpi.g_tip1"), t("sum.kpi.g_tip2"))))
        cells.append(
            kit.kpi(
                t("sum.kpi.tv"),
                kit.esc(F.pct_l(r.get("tv_share"), d=0) if (r.get("ev") or 0) > 0 else F.NA),
                (t("sum.kpi.tv_tip1"), t("sum.kpi.tv_tip2", x=F.mult_l(r.get("implied_multiple")))),
            )
        )
        mini = [
            (t("sum.kpi.ps"), t("status.hold") if hold else ps_txt, "" if hold or not F.ok(ps0) else f"v0 {d_ps}"),
            (t("mini.ev"), F.amt_l(r["ev"], mn=mn), ""),
            (t("sum.kpi.eq"), F.amt_l(r["equity"], mn=mn), ""),
            ("WACC / g", f"{F.p1(w)} / {F.p1(g)}", ""),
            (t("sum.kpi.tv"), F.p1(r.get("tv_share"), 0) if (r.get("ev") or 0) > 0 else F.NA, ""),
        ]
        if hold and M.status(o, s).get("input"):
            # KVI2 R6-0 (config/r6_0.yaml): an input-data hold shows no calculated value in the key figures and the sticky
            # bar (per share, EV, equity, TV share come from the wrong input); WACC has no balance-sheet input. The DCF
            # tab keeps the detail under a band.
            na = (t("input.na_tip"),)
            lab = f'<span class="kv-inlab">{kit.esc(t("input.label"))}</span>'
            cells = [kit.kpi(ps_lab, lab, (t("input.tip"),)), kit.kpi(t("sum.kpi.ev"), "—", na),
                     kit.kpi(t("sum.kpi.eq"), "—", na), cells[3], kit.kpi(t("sum.kpi.tv"), "—", na)]  # fmt: skip
            mini = [(t("sum.kpi.ps"), t("input.label"), ""), (t("mini.ev"), "—", ""), (t("sum.kpi.eq"), "—", ""), mini[3],
                    (t("sum.kpi.tv"), "—", "")]  # fmt: skip
    with st.container(key="kpiband"):
        st.markdown(kit.kpis(cells), unsafe_allow_html=True)
    st.session_state["_mini"] = mini


def input_band(c: nav.Ctx) -> None:
    """KVI2 R6-0 (config/r6_0.yaml): the band 「입력 데이터 이상 — 아래 숫자는 틀릴 수 있음」 above detail numbers while an
    input-data hold is the headline (hold page breakdown, DCF tab, statements tab). Nothing when there is no such hold."""
    if not M.status(c.o, c.s).get("input"):
        return
    st.markdown(
        f'<div class="kv-inband kv-root">{kit.tip_wrap(kit.esc(t("input.band")), t("input.band_tip"))}</div>',
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------- stylesheet of the v4 summary / hold screens


def css() -> str:
    v, r, sz = V4, K.V4_RADIUS, K.V4_SIZE
    short = t("sum.export_short").replace("'", "")  # the phone-width label (the old stylesheet writes '확정' by CSS)
    return f"""
@media (max-width: 640px) {{ .stApp .st-key-top_export button p::after {{ content: '{short}'; }} }}
.st-key-wsum, .st-key-wsum * {{ font-variant-numeric: tabular-nums; }}
.st-key-wsum {{ gap: 14px; }}
.st-key-wstop [data-testid="stHorizontalBlock"] {{ gap: 10px; align-items: center; }}
@media (max-width: 1100px) {{  /* spec 5.7: the title on its own line, the controls on the next */
  .st-key-wstop > div > div[data-testid="stHorizontalBlock"] {{ flex-wrap: wrap !important; row-gap: 8px; }}
  .st-key-wstop > div > div > div[data-testid="stColumn"]:first-child {{ flex: 1 1 100% !important; min-width: 100% !important; }}
  .st-key-wstop > div > div > div[data-testid="stColumn"]:not(:first-child) {{ flex: 1 1 0 !important; min-width: 140px !important; }}
}}
.kv-wstitle {{ display: flex; align-items: center; flex-wrap: wrap; gap: 8px 12px; min-width: 0; }}
.kv-ptitle {{ display: flex; align-items: baseline; flex-wrap: wrap; gap: 6px 12px; min-height: 40px; margin: 0 0 4px; }}
.kv-ptitle h1 {{ font-size: {K.V4_TYPE["title"][0]}px !important; font-weight: 700 !important; color: {v["text"]} !important;
  margin: 0 !important; padding: 0 !important; line-height: 1.3 !important; }}
.kv-psub {{ font-size: 12px; color: {v["text_2"]}; }}
.kv-wstitle h1 {{ font-size: {K.V4_TYPE["title"][0]}px !important; font-weight: 700 !important; color: {v["text"]} !important;
  margin: 0 !important; padding: 0 !important; line-height: 1.3 !important; }}
.kv-exchip {{ background: {v["hold_chip"]}; color: {v["hold"]}; font-size: 12px; font-weight: 700; padding: 2px 8px; border-radius: {r["chip"]}px; }}
.kv-ver {{ display: inline-flex; align-items: center; gap: 6px; border: 1px solid {v["input_border"]}; background: {v["card"]};
  border-radius: {r["control"]}px; padding: 3px 10px; font-size: 12px; font-weight: 500; color: {v["text"]}; white-space: nowrap; }}
.kv-ver.warn {{ color: {v["hold"]}; border-color: {v["hold_line"]}; background: {v["hold_bg"]}; }}
.kv-vernote {{ font-size: 11px; color: {v["text_2"]}; }}
.kv-wsbasis {{ font-size: 12px; color: {v["text_2"]}; margin-top: 2px; font-variant-numeric: tabular-nums; }}
.kv-basis {{ color: inherit; white-space: nowrap; }}
.st-key-ws_hist button p {{ font-size: 12px !important; color: {v["text_2"]} !important; white-space: nowrap; }}
.kv-price {{ text-align: right; font-size: 13px; font-weight: 500; color: {v["text"]}; white-space: nowrap; }}
.st-key-wstop [data-testid="stPopover"] button {{ min-height: {sz["button_h"]}px; height: {sz["button_h"]}px; border-radius: {r["control"]}px;
  border: 1px solid {v["input_border"]}; background: {v["card"]}; }}
.st-key-wstop [data-testid="stPopover"] button p {{ font-size: 13px; font-weight: 500; white-space: nowrap; }}
.st-key-wstop .st-key-top_export button {{ min-height: {sz["button_h"]}px; height: {sz["button_h"]}px; border-radius: {r["control"]}px;
  background: {v["accent"]}; border-color: {v["accent"]}; }}
.st-key-wstop .st-key-top_export button p {{ white-space: nowrap; }}
.st-key-wstop .st-key-top_export button:hover {{ background: {v["accent_hover"]}; border-color: {v["accent_hover"]}; }}
.st-key-kvverdict {{ background: {v["card"]}; border: 1px solid {v["card_line"]}; border-left: {sz["rule"]}px solid {v["pass"]};
  border-radius: {r["card"]}px; padding: 4px 16px; gap: 4px 16px !important; flex-wrap: wrap; min-height: 46px; }}
.st-key-kvverdict [data-testid="stElementContainer"] {{ width: auto !important; flex: 0 0 auto; }}
.st-key-kvverdict [data-testid="stButton"] button {{ min-height: 30px; height: 30px; padding: 0 4px; color: {v["text"]}; }}
.st-key-kvverdict [data-testid="stButton"] button p {{ font-size: 13px; font-weight: 500; color: {v["text"]}; white-space: nowrap; }}
.st-key-kvverdict [data-testid="stButton"] button:hover p {{ text-decoration: underline; }}
.st-key-kvverdict [data-testid="stElementContainer"]:last-child {{ margin-left: auto; }}
.kv-v-res .kv-chip {{ font-size: 13px; }}
.stApp a.kv-v-anom {{ display: inline-flex; align-items: center; gap: 7px; font-size: 13px; font-weight: 500; color: {v["text"]} !important;
  text-decoration: none !important; white-space: nowrap; }}
.stApp a.kv-v-anom:hover {{ text-decoration: underline !important; }}
.kv-v-date {{ font-size: 12px; color: {v["text_2"]}; white-space: nowrap; }}
.stApp .kv-v-date a {{ color: {v["text_2"]} !important; text-decoration: none !important; }}
.st-key-wsum .st-key-kpiband {{ background: transparent !important; border: none !important; box-shadow: none !important; padding: 0 !important; }}
.st-key-wsum .kv-kpis {{ grid-template-columns: repeat(auto-fit, minmax(168px, 1fr)); }}
.st-key-wsum .kv-kpi .v {{ font-size: clamp(17px, 1.45vw, 20px); }}
.kv-held {{ color: {v["text_3"]}; }}
.kv-held-b {{ font-size: 12px; font-weight: 700; color: {v["hold"]}; }}
.kv-inband {{ background: {v["hold_bg"]}; border: 1px solid {v["hold_line"]}; color: {v["hold_title"]}; font-size: 13px; font-weight: 700;
  padding: 6px 12px; border-radius: {r["control"]}px; }}  /* KVI2 R6-0: input-data band */
.kv-inband .kv-tip-w {{ text-decoration: none; }}
.kv-kpi .v .kv-inlab {{ font-size: 16px; font-weight: 700; color: {v["hold_title"]}; }}  /* KVI2 R6-0: no value, the label */
.kv-hb-chips .kv-tip-w {{ max-width: 100%; }}  /* KVI2 R6-0: a long reason chip wraps inside the banner (390 px) */
.kv-hb-chips .kv-pill {{ display: inline-block; max-width: 100%; white-space: normal; overflow-wrap: anywhere; }}
"""
