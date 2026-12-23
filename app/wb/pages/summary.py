"""요약 tab, v4 (KVI2 R3-2, config/r3_2.yaml R3-2-1; spec 5.1 verdict line, 5.2 checklist, 5.5 versions, 5.6 balance;
mockups docs/design/mockups/work_summary_top.jpg / work_summary_bottom.jpg).

    page(c)      the whole summary: skeleton while the values are read, the head (app/wb/workhead.py: top row, verdict
                 line or hold banner, key figures), then the body; a screen-level error card if anything fails
    body(c, d)   per share by method (chart) | signals + control premium / 먼저 볼 판단 (top 5) | checklist
Held companies get app/wb/pages/hold.py in the body's place. Every value is one that today's model / values functions
already give (no new calculation). Each card keeps the error boundary of components.card (one card fails, the page
goes on). Old element -> new place: reports/r3_2_summary_hold.md (tests/test_r3_2.py checks each).
"""

from __future__ import annotations

import zlib

import streamlit as st
from streamlit.runtime.scriptrunner_utils.exceptions import RerunException, StopException

from app.wb import components as ui
from app.wb import fmt as F
from app.wb import kit, nav
from app.wb import model as M
from app.wb import text as tx
from app.wb import tokens as K
from app.wb import workhead as W
from app.wb.i18n import lang, t

V4 = K.V4
METHOD = {"regression": "sum.prem.m_regression", "neighbours": "sum.prem.m_neighbours", "band_table": "sum.prem.m_band"}
STAGES = ("sum.skel.open", "sum.skel.calc", "sum.skel.draw")


# ---------------------------------------------------------------- page


SKELETON_ROWS = {  # bar widths per row in the place of each page's real layout
    "summary": [[100], [100], [15, 15, 15, 15, 15, 15], [70, 28], [70, 28]],
    "assume": [[100], [100], [14, 60, 24], [100]],
    "export": [[100], [60, 38], [60, 38], [100]],
    # KVI2 R3-4: the other tabs (head, cards) and 변경 이력
    **{k: [[100], [100], [49, 49], [100]] for k in ("dcf", "rel", "premium", "fin", "events", "history")},
}


def skeleton(i: int, page: str = "summary") -> str:
    """The loading skeleton in the places of the real layout with the stage name (spec 3 스켈레톤): the summary (top row,
    verdict, six figures, chart | signals, table | checklist), the 가정·판단 tab (head, filters, tree | table | preview) or
    확정 · 내보내기 (head, checks | confirm card, files)."""
    rows = SKELETON_ROWS.get("summary" if page == "result" else page, SKELETON_ROWS["summary"])
    return kit.skeleton(t(STAGES[i - 1]), i, len(STAGES), rows=rows)


def page(c: nav.Ctx, ph=None) -> None:
    """The summary (pass or hold). ph = the skeleton placeholder main.run put up before opening the session."""
    from app.wb import client, shell

    st.markdown(f"<style>{W.css()}{css()}</style>", unsafe_allow_html=True)
    st.session_state["_price_at"] = "top"  # components.card's 'price needed' line points at the top row's 주가 입력
    if ph is None:
        ph = st.empty()
    ph.markdown(skeleton(2), unsafe_allow_html=True)
    try:
        if st.session_state.get("wb_inject") == "summary":  # test hook (as components.card): the screen-level error card
            raise RuntimeError("시험용 예외 주입")
        d = W.data(c)
        if d["hold"]:
            from app.wb.pages import hold

            st.markdown(f"<style>{hold.css()}</style>", unsafe_allow_html=True)
        ph.markdown(skeleton(3), unsafe_allow_html=True)
        with st.container(key="wsum"):
            ph.empty()
            W.top(c, hold=d["hold"])
            with st.container(key="wspdf", horizontal=True, horizontal_alignment="right"):  # KVI2 R3-9 (item 27)
                from app.wb import summary_pdf

                if lang() == "en":  # KVI2 R3-10 (section 2)
                    st.markdown(f"<span class='kv-note'>{kit.esc(t('files.ko_now'))}</span>", unsafe_allow_html=True)
                summary_pdf.button(c, "sum", width="content")
            if d["hold"]:
                from app.wb.pages import hold

                hold.render(c, d)
            else:
                body(c, d)
        shell.tabs(c, scen_row=False)  # the hidden old tab row (1~7 keys)
        shell.mini_bar(c)
        client.state(c.page, True, shell.dirty(c.s), c.mode == "public")
    except (RerunException, StopException):
        raise
    except Exception as e:  # noqa: BLE001 - the screen says why (spec 5.4: errors stay inside the screen)
        ph.empty()
        error_card(e)


def error_no(e: BaseException) -> str:
    return f"S{zlib.crc32(f'{type(e).__name__}:{e}'.encode()) % 100000:05d}"


def error_card(e: BaseException) -> None:
    """Screen-level error card: icon, title, one line, the error number with a copy button, 다시 시도 (spec 5.4)."""
    ui._log("summary", e)  # noqa: SLF001 - the shared error log
    no = error_no(e)
    st.markdown(kit.state_card("calc_error", error_no=no, with_action=False), unsafe_allow_html=True)
    a, b, _ = st.columns([1.2, 0.7, 6], vertical_alignment="center")
    a.button(t("state.calc_error.action"), key="sum_retry", type="primary")
    with b:
        ui.copy_btn(f"{no} {type(e).__name__}: {e}", t("sum.copy"), t("sum.copy_done"), t("sum.copy_err"))


def body(c: nav.Ctx, d: dict) -> None:
    W.verdict(c, d)
    W.kpis(c, d)
    with st.container(key="wsrow1"):
        left, right = st.columns([2.55, 1], gap="medium")
        with left, ui.card("football"):
            chart(c, d)
        with right, ui.card("evalsum"):
            signals(c, d)
            premium_part(c)
    with st.container(key="wsrow2"):
        left, right = st.columns([2.55, 1], gap="medium")
        with left, ui.card("top5"):
            top_judgements(c, 5)
        with right, ui.card("check"):
            checklist(c, d)


def _head(title: str, sub: str = "", tip: str = "") -> str:
    tp = kit.tip(tip) if tip else ""
    sb = f'<span class="kv-h-sub">{kit.esc(sub)}</span>' if sub else ""
    return f'<div class="kv-h kv-root"><b class="kv-ht">{kit.esc(title)}</b>{sb}{tp}</div>'


# ---------------------------------------------------------------- per share by method


def _ff_text(ff: dict) -> str:
    head = [t("sum.ff.col.method"), t("sum.ff.col.kind"), t("sum.ff.col.lo"), t("sum.ff.col.rep"), t("sum.ff.col.hi")]
    rows = [[_ff_label(r), _ff_sub(r), F.won0(r["lo"]), F.won0(r["rep"]), F.won0(r["hi"])] for r in ff["rows"]]
    if ff.get("price"):
        rows.append([t("sum.ff.price"), t("sum.ff.example") if ff["example"] else t("verdict.asof"), "", F.won0(ff["price"]), ""])
    elif ff.get("price_wait"):
        rows.append([t("sum.ff.price"), t("sum.price_wait"), "", "", ""])
    return ui.tsv(head, rows)


def _ff_label(r: dict) -> str:
    return t("sum.ff.block") if r["kind"] == "block" else r["label"]


def _ff_sub(r: dict) -> str:
    if r.get("sub_example"):  # KVI2 R6-2c2b-2b2 item 11: leans on the example closes of the listed subsidiaries
        return t("sum.ff.sub_example")
    if r["kind"] == "dcf":
        return "Bear ~ Bull"
    if r["kind"] == "peer":
        return t("sum.ff.n", n=r["n"]) if r.get("n") else ""
    return (
        t("sum.ff.block_sub")
        if F.ok(r.get("rep"))
        else (t("sum.price_wait") if r["sub"] == M.PRICE_WAIT else t("sum.ff.vwap_in"))
    )


def chart(c: nav.Ctx, d: dict) -> None:
    """DCF Bear ~ Bull with the chosen scenario's mark, Peer quartile bars with the median mark, the control block and the
    price line (values.football, unchanged); v4 colours and the legend under the chart (spec 1.1 차트, 5.6)."""
    from app.wb import shell
    from app.wb import values as V

    o, s = c.o, c.s
    ff = V.football(o, s, c.mode, shell.scenario())
    price = ff.get("price")
    n = st.session_state["_copy_n"] = st.session_state.get("_copy_n", 0) + 1
    with st.container(key=f"copyhead_{n}"):
        a, g, b = st.columns([9, 1.6, 1.1], vertical_alignment="center")
        a.markdown(_head(t("sum.ff.title"), t("unit.won"), t("sum.ff.tip")), unsafe_allow_html=True)
        g.button(t("sum.go.rel"), key="ff_to_rel", type="tertiary", on_click=nav.go, args=("rel",))
        with b:
            ui.copy_btn(_ff_text(ff), t("sum.copy"), t("sum.copy_done"), t("sum.copy_tip"))
    vals = [x for rr in ff["rows"] for x in (rr["lo"], rr["hi"]) if F.ok(x)] + ([price] if price else [])
    if not vals:
        st.markdown(f"<p class='wb-kpi-note'>{kit.esc(t('sum.ff.none'))}</p>", unsafe_allow_html=True)
        return
    top = max(vals) * 1.06
    step = 10 ** max(len(str(int(top))) - 2, 0)
    top = (int(top / (2 * step)) + 1) * 2 * step
    lo_ax = min(0.0, min(vals))

    def pct(v):
        return f"{(max(lo_ax, min(v, top)) - lo_ax) / (top - lo_ax) * 100:.2f}%"

    colours = {
        "dcf": (V4["chart_dcf"], V4["chart_mark"]),
        "peer": (V4["chart_peer"], V4["chart_line"]),
        "block": (V4["chart_peer"], V4["chart_line"]),
    }
    html = ['<div class="kv-ff kv-fill kv-root">']  # KVI2 R3-4 0-4: the rows take the stretched room
    for rr in ff["rows"]:
        bar = mark = ""
        if F.ok(rr["lo"]) and F.ok(rr["hi"]):
            b_, m_ = colours[rr["kind"]]
            bar = f'<div class="b" style="left:{pct(rr["lo"])};width:calc({pct(rr["hi"])} - {pct(rr["lo"])});background:{b_}"></div>'
            if F.ok(rr["rep"]):
                mark = f'<div class="m" style="left:{pct(rr["rep"])};background:{m_}"></div>'
        empty = "" if bar else " e"
        pline = f'<div class="p" style="left:{pct(price)}"></div>' if price else ""
        tip = t(
            "sum.ff.row_tip", lab=_ff_label(rr), sub=_ff_sub(rr), lo=F.won0(rr["lo"]), hi=F.won0(rr["hi"]), rep=F.won0(rr["rep"])
        )
        if rr.get("cut"):
            tip = t("sum.ff.cut", lab=rr["label"])
        cls = " dcf" if rr["kind"] == "dcf" else ""
        val = F.won0(rr["rep"]) if F.ok(rr["rep"]) else "—"
        html.append(
            f'<div class="r{cls}" title="{kit.attr(tip)}"><span class="l"><b>{kit.esc(_ff_label(rr))}</b>'
            f'<span>{kit.esc(_ff_sub(rr))}</span></span><div class="t{empty}">{bar}{mark}{pline}</div><span class="v">{val}</span></div>'
        )
    ticks = "".join(f"<span>{F.won0(lo_ax + (top - lo_ax) * i / 4)}</span>" for i in range(5))
    html.append(f'<div class="r ax"><span></span><div class="ticks">{ticks}</div><span></span></div></div>')
    st.markdown("".join(html), unsafe_allow_html=True)
    st.markdown(_legend(c, ff, d), unsafe_allow_html=True)


def _legend(c: nav.Ctx, ff: dict, d: dict) -> str:
    items = [
        f'<span><i class="sw" style="background:{V4["chart_dcf"]}"></i>{kit.esc(t("sum.lg.dcf"))}</span>',
        f'<span><i class="sw" style="background:{V4["chart_peer"]}"></i>{kit.esc(t("sum.lg.peer"))}</span>',
        f'<span><i class="mk"></i>{kit.esc(t("sum.lg.rep"))}</span>',
    ]
    price = ff.get("price")
    if price:
        ps = (d.get("r_scen") or {}).get("per_share")
        diff = f"{(ps / price - 1) * 100:+.1f}%" if F.ok(ps) else "—"
        src = t("sum.lg.src_user") if c.mode == "public" else t("sum.lg.src_krx")
        tip = t("sum.lg.price_tip", ps=F.won0(ps), diff=diff, src=src)
        lab = t("sum.lg.price_v", p=F.won0(price)) + (f" ({t('sum.ff.example')})" if ff["example"] else "")
        items.append(f'<span title="{kit.attr(tip)}"><i class="pl"></i>{kit.esc(lab)}</span>')
    else:  # P7-U5 U5-2: no price line from the example price
        items.append(f'<span title="{kit.attr(t("sum.lg.wait_tip"))}"><i class="pl"></i>{kit.esc(t("sum.lg.price_wait"))}</span>')
    return f'<div class="kv-lg kv-root">{"".join(items)}</div>'


# ---------------------------------------------------------------- signals, implied multiples, control premium


def _dotted(level: str) -> str:
    return (
        f'<span class="kv-dot kv-{level}" aria-hidden="true"></span>'
        if level
        else '<span class="kv-dot kv-empty" aria-hidden="true"></span>'
    )


def signals(c: nav.Ctx, d: dict) -> None:
    """Peer · market signals (the verdict line's two lights with their basis), the implied multiples next to the Peer
    medians and the exit-multiple value (the old 평가 요약 card)."""
    from app.wb import values as V

    o, s = c.o, c.s
    a, b = st.columns([3, 1.6], vertical_alignment="center")
    a.markdown(_head(t("sum.sig.title"), tip=t("sum.sig.tip")), unsafe_allow_html=True)
    b.button(t("sum.go.peer"), key="sig_to_rel", type="tertiary", on_click=nav.go, args=("rel",))
    sig = d.get("sig") or {}
    r = d.get("r_scen") or {}
    rel = M.relative(o, s, c.mode)
    pos, dot, rp = W.peer_position(d)
    ps = r.get("per_share")
    q25, q75 = sig.get("q25"), sig.get("q75")
    basis = sig.get("peer_basis") or "EV/EBITDA"
    if pos == "na":
        conv = t("sum.sig.conv_na")
    else:
        conv = t("sum.sig.conv_in") if q25 <= ps <= q75 else t("sum.sig.conv_out")
    from app.wb.pages import hold as HD

    inval = "; ".join(HD.peer_invalid_text(str(x)) for x in sig.get("peer_invalid") or [])  # KVI2 R3-10: plain words
    peer_tip = (
        t("sum.sig.peer_tip1", basis=basis, lo=F.won0(q25), hi=F.won0(q75)),
        # KVI2 R6-0G (item 5 sweep): the light's name by key (the engine writes 초록 / 노랑 / 빨강 / 회색)
        t("sum.sig.peer_tip2", conv=conv, light=t(LIGHT_KEY[str(sig.get("light_peer"))]) if str(sig.get("light_peer")) in LIGHT_KEY
          else tx.plain_words(str(sig.get("light_peer", "—")))),
        t("sum.sig.peer_invalid", why=inval) if inval else "",
    )
    peer_v = t("sum.v.peer_na") if pos == "na" else t(f"sum.sig.pos_{pos}")
    peer_s = t("sum.sig.median_x", x=F.mult_l(rp)) if rp else ""
    m_lab, m_dot = W.market_signal(d)
    if m_dot == "empty":
        m_lab = t("sum.sig.market_need")
    m_tip = t("sum.sig.market_tip") + ("" if d.get("price_on") else " · " + t("sum.sig.market_wait_tip"))
    rows = [
        (dot, t("sum.sig.peer"), peer_v, peer_s, peer_tip),
        (m_dot if m_dot != "empty" else "", t("sum.sig.market"), m_lab, "", m_tip),
    ]
    html = ['<div class="kv-sig kv-root">']
    for dl, lab, val, sub, tip in rows:
        html.append(
            f'<div class="sr">{_dotted(dl)}<span class="lab">{kit.esc(lab)}</span>'
            f'<span class="val">{kit.tip_wrap(f"<b>{kit.esc(val)}</b>", tip)}'
            + (f'<span class="sub">{kit.esc(sub)}</span>' if sub else "")
            + "</span></div>"
        )
    m = rel["multiples"]

    def metric(nm):
        v = (m.get(nm) or {}).get("metric")
        return v / 100 if F.ok(v) and v > 0 else None  # 백만원 -> 억원

    ev, eq = r.get("ev"), r.get("equity")
    eb, ni, be = metric("EV/EBITDA"), metric("PER"), metric("PBR")

    def peer_med(nm):
        x = (m.get(nm) or {}).get("median")
        return F.mult_l(x) if F.ok(x) else t("num.na")

    def imp(num, den):
        return F.mult_l(num / den) if den and F.ok(num) else t("num.na")

    html.append(
        f'<table class="kv-imt"><thead><tr><th>{kit.esc(t("sum.sig.implied"))}</th><th>{kit.esc(t("sum.sig.target"))}</th>'
        f"<th>{kit.esc(t('word.peer'))}</th></tr></thead><tbody>"  # KVI2 W1
        f"<tr><td>EV/EBITDA <span>LTM</span></td><td><b>{imp(ev, eb)}</b></td><td>{peer_med('EV/EBITDA')}</td></tr>"
        f"<tr><td>PER <span>LTM</span></td><td><b>{imp(eq, ni)}</b></td><td>{peer_med('PER')}</td></tr>"
        f"<tr><td>PBR</td><td><b>{imp(eq, be)}</b></td><td>{peer_med('PBR')}</td></tr></tbody></table>"
    )
    try:
        tv = (V.dcf_detail(o, s, c.mode).get("tv")) or {}
    except (M.NeedInput, M.PublicDataUnavailable):
        tv = {}
    exit_v = (
        t("sum.sig.exit_v", ps=F.won_l(tv.get("ps_exit")), x=F.mult_l(tv.get("exit_mult"))) if tv.get("ps_exit") else t("num.na")
    )
    html.append(
        f'<div class="kv-exit">{kit.tip_wrap(kit.esc(t("sum.sig.exit")), t("sum.sig.exit_tip"))}<b>{kit.esc(exit_v)}</b></div></div>'
    )
    st.markdown("".join(html), unsafe_allow_html=True)


def premium_part(c: nav.Ctx) -> None:
    """The premium part of the signal card with its own error boundary (the old 'premsum' card): a public deployment that
    withholds the premium aggregates says so here, any other failure is logged and offers 다시 시도."""
    st.markdown('<div class="kv-sep"></div>', unsafe_allow_html=True)
    try:
        premium(c)
    except (RerunException, StopException):
        raise
    except M.PublicDataUnavailable as e:
        st.markdown(f"<p class='kv-note'>{kit.esc(str(e))}</p>", unsafe_allow_html=True)
    except M.NeedInput:
        st.markdown(f"<p class='kv-note'>{kit.esc(t('sum.kpi.need'))}</p>", unsafe_allow_html=True)
    except Exception as e:  # noqa: BLE001 - this part fails, the card goes on
        ui._log("premsum", e)  # noqa: SLF001
        st.markdown(f"<p class='kv-note'>{kit.esc(t('state.calc_error.title'))} ({error_no(e)})</p>", unsafe_allow_html=True)
        st.button(t("state.calc_error.action"), key="retry_premsum")


def premium(c: nav.Ctx) -> None:
    """Control premium Q1 · median · Q3 (predict.premium_range, D6 rule) and the block per-share prices (the old tiles)."""
    a, b = st.columns([3, 1.4], vertical_alignment="center")
    a.markdown(_head(t("sum.prem.title"), tip=t("sum.prem.tip")), unsafe_allow_html=True)
    b.button(t("sum.go.detail"), key="to_premium", type="tertiary", on_click=nav.go, args=("premium",))
    pm = M.premium(c.o, c.s, c.mode)
    blk = pm.get("block")
    wait = not M.price_entered(c.s, c.mode)  # P7-U5 U5-2
    cells = "".join(
        f'<div><span class="k">{kit.esc(lab)}</span><span class="v{" on" if q == "q50" else ""}">{F.pct_signed(pm[q])}</span>'
        + (f'<span class="s">{kit.esc(F.won_l(blk[q]))}</span>' if blk else "")  # KVI2 R3-10 (1-C 93): the wait note once, below
        + "</div>"
        for lab, q in ((t("sum.q1"), "q25"), (t("sum.prem.med"), "q50"), (t("sum.q3"), "q75"))
    )
    note = (
        t("sum.prem.block_med", p=F.won_l(blk["q50"]))
        if blk
        else (t("sum.prem.block_wait") if wait else t("sum.prem.block_vwap"))
    )
    st.markdown(
        f'<div class="kv-prem kv-root">{cells}</div><p class="kv-note">{kit.esc(note)} · {kit.esc(t(METHOD.get(pm["method"], "sum.prem.m_other")))}</p>',
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------- 먼저 볼 판단


STATUS_KEY = {"미처리": "pending", "채택": "adopted", "수정": "edited", "그대로 유지": "kept"}


def _is_current(c: nav.Ctx, cd: dict) -> bool:
    """The candidate whose value is the version's current value of that field (the orange frame '= 현재값')."""
    if cd.get("field") in (None, "peers", "premium"):
        return False
    try:
        cur = M.current_value(c.o, c.s, cd["field"])
    except Exception:  # noqa: BLE001 - not every field has a current value
        return False
    try:
        return cur is not None and abs(float(cur) - float(cd["value"])) < 1e-12
    except (TypeError, ValueError):
        return cur == cd["value"]


def _ask_reset() -> None:
    st.session_state["_reset_ask"] = True


def _reset_body(sid: str) -> None:
    st.markdown(f"<p class='kv-note' style='font-size:14px'>{kit.esc(t('sum.top.reset_ask'))}</p>", unsafe_allow_html=True)
    a, b = st.columns(2)
    if a.button(t("ex.cancel"), key="reset_no", width="stretch"):
        st.rerun()
    if b.button(t("sum.top.reset_do"), key="reset_yes", type="primary", width="stretch"):
        _reset(sid)
        st.rerun()


def _reset(sid: str) -> None:
    from app.wb import shell

    s = M.load(sid)
    if M.version(s)["v"] == 0:
        return
    shell.note_change(s, "초기화")
    M.revert(s, 0, "초기화(자동 초안)")


def top_judgements(c: nav.Ctx, n: int, title_key: str = "sum.top.title", warn_html: str = "") -> None:
    """The ranked judgements (n rows) with the v4 candidate buttons: click adopts (assume_tab._do, unchanged), the frame
    marks the current value, an adopted row gets the 3 px orange rule; 초기화 and 전체 N개 → as before."""
    from app.wb.pages import assume_tab as AT

    rows = AT.visible_rows(c.s)
    ranked = [r for r in rows if r.get("rank") is not None][:n]
    a, w_, b, e = st.columns([3.2, 4.2, 0.9, 1.3], vertical_alignment="center")
    a.markdown(_head(t(title_key), t("sum.top.sub")), unsafe_allow_html=True)
    if warn_html:
        w_.markdown(warn_html, unsafe_allow_html=True)
    if M.version(c.s)["v"] > 0:  # KVI2 R3-10 (1-C 87): what it does is in its name, and it asks once (it makes a new version)
        b.button(t("sum.top.reset"), key="reset_v0", type="tertiary", help=t("sum.top.reset_tip"), on_click=_ask_reset)
    if st.session_state.pop("_reset_ask", False):
        st.dialog(t("sum.top.reset"))(_reset_body)(c.sid)
    e.button(t("sum.top.all", n=len(rows)), key="to_assume", type="tertiary", on_click=nav.go, args=("assume",))
    if not ranked:
        st.markdown(f"<p class='kv-note'>{kit.esc(t('sum.top.none'))}</p>", unsafe_allow_html=True)
        return
    imax = max((abs(r["impact"]) for r in ranked if F.ok(r.get("impact"))), default=0) or 1
    with st.container(key="wstop5"):
        st.markdown(
            '<div class="kv-jh kv-fill-rows kv-root"><span>#</span><span>{}</span><span>{}</span><span>{}</span><span>{}</span></div>'.format(
                kit.esc(t("sum.top.col.item")),
                kit.esc(t("sum.top.col.cand")),
                kit.tip_wrap(kit.esc(t("sum.top.col.impact")), t("sum.top.impact_tip")),
                kit.esc(t("sum.top.col.status")),
            ),
            unsafe_allow_html=True,
        )
        for i, r in enumerate(ranked, start=1):
            _jrow(c, AT, i, r, imax)


def _cut(x: str, n: int) -> str:
    return x if len(x) <= n else x[: n - 1].rstrip() + "…"


def _jrow(c: nav.Ctx, AT, i: int, r: dict, imax: float) -> None:
    r = AT._clean(c, r)  # noqa: SLF001 - the same cleaning (public mask, plain words) as the 가정·판단 tab
    cands = (r.get("candidates") or [])[:3]
    on_row = any(AT.applied(r, cd) for cd in cands)
    with st.container(key=f"kvjrow_{'on' if on_row else 'off'}_{r['id']}"):
        n_, it, cd_, im, stt = st.columns([0.45, 1.9, 5.25, 1.5, 0.8], vertical_alignment="center")  # KVI2 W2b item 13
        n_.markdown(f'<span class="kv-jn">{i}</span>', unsafe_allow_html=True)
        it.markdown(
            # KVI2 R3-10: a long (English) item name ends with 「…」 (it was cut mid-word at 40); the whole name in the tooltip
            f'<span class="kv-ji">{kit.tip_wrap(kit.esc(_cut(str(r["item"]), 48)), str(r["item"]) + " · " + (r.get("detail") or "") + " · " + r["category"])}</span>',
            unsafe_allow_html=True,
        )
        with cd_:
            if cands:
                with st.container(horizontal=True, key=f"kvcands_{r['id']}", gap="small"):
                    for j, cd in enumerate(cands):
                        _lab, ok, full = AT._cand_label(c, cd, compact=True)  # noqa: SLF001 - the preview in the tooltip
                        from app.wb.pages import judge as JG

                        on = AT.applied(r, cd)
                        cur = not on and _is_current(c, cd)
                        stg = JG.stage(c.sid).get(r["id"]) or {}
                        sel = stg.get("action") == "candidate" and stg.get("candidate") == j
                        # KVI2 R3-10 (1-C 1): one behaviour on both screens - a click selects (저장 전), 가정·판단 saves it
                        st.button(  # KVI2 R3-9 (item 29): the same chip as the 가정·판단 tab (name + value), the result in the tooltip
                            JG.md_label(JG.cand_label(cd, c.mn)),
                            help=full,
                            key=f"jc_s_{r['id']}_{j}" + ("_sel" if sel else ("_on" if on else ("_cur" if cur else ""))),
                            on_click=JG._toggle_pick,  # noqa: SLF001
                            args=(c.sid, r["id"], j),
                            disabled=not ok,
                            width="content",
                        )
            else:
                st.button(
                    t("sum.top.go_assume"), key=f"jgo_{r['id']}", type="tertiary", on_click=AT._open_in_assume, args=(r["id"],)
                )  # noqa: SLF001
        imp = r.get("impact")
        if M.status(c.o, c.s).get("input"):  # KVI2 R6-0: the impact is a difference of wrong-input values - not shown here
            r = {**r, "impact": None}
            imp = None
        w = abs(imp) / imax * 100 if F.ok(imp) else 0
        col = V4["chart_mark"] if F.ok(imp) and imp >= 0 else V4["chart_neg"]
        im.markdown(
            f'<div class="kv-imp"><span class="bar"><i style="width:{w:.0f}%;background:{col}"></i></span><b>{AT._impact(r)}</b></div>',  # noqa: SLF001
            unsafe_allow_html=True,
        )
        stt.markdown(
            f'<span class="kv-js">{kit.esc(t("judge.status." + STATUS_KEY.get(r["status"], "pending")))}</span>',
            unsafe_allow_html=True,
        )


# ---------------------------------------------------------------- checklist


LIGHT_KEY = {"초록": "sig.light.green", "노랑": "sig.light.yellow", "빨강": "sig.light.red", "회색": "sig.light.grey"}  # R6-0G
ANOM_LABEL = {
    "loss_year_in_margin": "sum.ck.loss_year",
    "margin_volatility": "sum.ck.margin_vol",
    "growth_volatility": "sum.ck.growth_vol",
    "roic_below_wacc": "sum.ck.roic",
    "terminal_heavy": "sum.ck.tv",
    "bridge_heavy": "sum.ck.bridge",
    "negative_equity_scenario": "sum.ck.neg",
}


def anomaly_basis(a: dict) -> str:
    """Value and threshold of one anomaly flag (the thresholds of src/pipeline/diagnose.py's rule texts)."""
    k, v, on = a.get("key"), a.get("value"), bool(a.get("on"))
    if k in ("margin_volatility", "growth_volatility") and F.ok(v):
        return t("sum.ck.b_sd", v=f"{float(v) * 100:.1f}", op=">" if on else "≤")
    if k == "roic_below_wacc" and F.ok(v):
        return t("sum.ck.b_roic_on") if on else t("sum.ck.b_roic_off", v=F.pp_l(v))
    if k == "terminal_heavy" and F.ok(v):
        return t("sum.ck.b_tv", v=F.pct_l(v, d=0))
    if k == "bridge_heavy" and F.ok(v):
        return t("sum.ck.b_bridge", v=F.pct_l(v, d=0))
    if k == "negative_equity_scenario":
        return t("sum.ck.b_neg", n=int(v or 0))
    if k == "loss_year_in_margin":
        return t("sum.ck.b_loss_on") if on else t("sum.ck.b_loss_off")
    return ""


def checklist_rows(o: M.Opened, anomalies: list[dict]) -> list[tuple[str, str, str]]:
    """(state 'ok' | 'warn', item, basis) of the checklist from the draft summary only: 원문 대사 (checks.S4_recon), 자동 게이트
    (gate), 희석 증권 (diagnostics.dilution), 사람 확인 목록 (checks.S5_human_list), then the 7 anomaly flags. An item the
    summary does not have gets no row (spec 5.2)."""
    summ = o.summ or {}
    ch = summ.get("checks") or {}
    rows = []
    rec = ch.get("S4_recon")
    if rec:
        ex = (rec.get("counts") or {}).get("exact", 0)
        rows.append(
            (
                "ok" if rec.get("pass") else "warn",
                t("sum.ck.recon"),
                t("sum.ck.recon_b", ok=ex, n=rec.get("rows", 0), y=len(rec.get("years") or [])),
            )
        )
    g = summ.get("gate")
    if g:
        from app.wb import rail

        pk = rail.path_key(summ, o.cfg)
        rows.append(
            ("ok" if g.get("passed") else "warn", t("sum.ck.gate"), t("sum.ck.gate_b", path=t(f"path.{pk}") if pk else "—"))
        )
    dil = (summ.get("diagnostics") or {}).get("dilution")
    if dil:
        rows.append(
            (
                "warn" if dil.get("item") else "ok",
                t("sum.ck.dil"),
                t(
                    "sum.ck.dil_b",
                    b=F.amt_l(dil["balance_eok"]) if (dil.get("balance_eok") or 0) > 0 else "0",
                    n=int(dil.get("stock_option_n") or 0),
                ),
            )
        )
    hl = ch.get("S5_human_list")
    if hl:
        rows.append(
            (
                "ok" if hl.get("pass") else "warn",
                t("sum.ck.human"),
                t("sum.ck.human_b", n=hl.get("n", 0), k=len(hl.get("by_category") or {})),
            )
        )
    for a in anomalies:
        if a.get("key") in ANOM_LABEL:
            rows.append(("warn" if a.get("on") else "ok", t(ANOM_LABEL[a["key"]]), anomaly_basis(a)))
    return rows


def checklist(c: nav.Ctx, d: dict) -> None:
    rows = checklist_rows(c.o, d["anomalies"])
    n_ok = sum(1 for s_, _, _ in rows if s_ == "ok")
    st.markdown(
        f'<div id="kv-check" class="kv-h kv-root"><b class="kv-ht">{kit.esc(t("sum.ck.title"))}</b>'
        f'<span class="kv-ckn"><b class="ok">{kit.esc(t("sum.ck.n_ok", n=n_ok))}</b> · <b class="w">{kit.esc(t("sum.ck.n_warn", n=len(rows) - n_ok))}</b></span></div>',
        unsafe_allow_html=True,
    )
    tips = {t(ANOM_LABEL[a["key"]]): tx.plain_words(a.get("text") or "") for a in d["anomalies"] if a.get("key") in ANOM_LABEL}
    body = "".join(
        f'<div class="kv-check kv-{s_}"><span class="i" aria-hidden="true">{"✓" if s_ == "ok" else "!"}</span>'
        f'<span>{kit.tip_wrap(kit.esc(item), tips[item]) if item in tips else kit.esc(item)}</span><span class="b">{kit.esc(basis)}</span></div>'
        for s_, item, basis in rows
    )
    st.markdown(f'<div class="kv-root kv-cklist">{body}</div>', unsafe_allow_html=True)
    st.button(t("check.foot"), key="ck_to_method", type="tertiary", on_click=nav.go, args=("ref_method",))


# ---------------------------------------------------------------- stylesheet


def css() -> str:
    v, r, sz = V4, K.V4_RADIUS, K.V4_SIZE
    card = f"background: {v['card']}; border: 1px solid {v['card_line']}; border-radius: {r['card']}px; box-shadow: none; padding: 14px 16px;"
    return f"""
.st-key-wsum [class*="st-key-card_"] {{ {card} gap: 8px; }}
.st-key-wsum [data-testid="stMarkdownContainer"] {{ margin-bottom: 0 !important; }}
.st-key-wsum [data-testid="stMarkdownContainer"] p {{ margin-bottom: 0; }}
.st-key-wsrow1 > div > div[data-testid="stHorizontalBlock"], .st-key-wsrow2 > div > div[data-testid="stHorizontalBlock"] {{ align-items: stretch; }}
.st-key-wsrow1 > div > div > div[data-testid="stColumn"], .st-key-wsrow2 > div > div > div[data-testid="stColumn"] {{ display: flex; flex-direction: column; }}
.st-key-wsrow1 > div > div > div[data-testid="stColumn"] > div[data-testid="stVerticalBlock"],
.st-key-wsrow2 > div > div > div[data-testid="stColumn"] > div[data-testid="stVerticalBlock"] {{ flex: 1 1 auto; }}
.st-key-wsrow1 > div > div > div[data-testid="stColumn"] > div > div:last-child,
.st-key-wsrow2 > div > div > div[data-testid="stColumn"] > div > div:last-child {{ flex: 1 1 auto; display: flex; flex-direction: column; }}
.st-key-wsrow1 > div > div > div[data-testid="stColumn"] > div > div:last-child > [class*="st-key-card_"],
.st-key-wsrow2 > div > div > div[data-testid="stColumn"] > div > div:last-child > [class*="st-key-card_"] {{ flex: 1 1 auto; }}
@media (max-width: 1100px) {{
  .st-key-wsrow1 > div > div[data-testid="stHorizontalBlock"], .st-key-wsrow2 > div > div[data-testid="stHorizontalBlock"] {{ flex-wrap: wrap !important; }}
  .st-key-wsrow1 > div > div > div[data-testid="stColumn"], .st-key-wsrow2 > div > div > div[data-testid="stColumn"] {{
    flex: 1 1 100% !important; min-width: 100% !important; width: 100% !important; }}
}}
.kv-h {{ display: flex; align-items: baseline; gap: 6px; min-width: 0; }}
.kv-h .kv-ht {{ font-size: 13px; font-weight: 700; color: {v["text"]}; line-height: 1.4; white-space: nowrap; }}
.kv-h .kv-h-sub {{ font-size: 12px; color: {v["text_2"]}; white-space: nowrap; }}
.kv-h .kv-tip {{ margin-left: 2px; }}
.st-key-wsum [data-testid="stButton"] button[kind="tertiary"] p {{ font-size: 12px; color: {v["text_2"]}; white-space: nowrap; }}
.st-key-wsum [data-testid="stButton"] button[kind="tertiary"] {{ min-height: 26px; padding: 0 2px; justify-content: flex-end; }}
.stApp .kv-note {{ font-size: 12px !important; line-height: 1.5; color: {v["text_2"]}; margin: 4px 0 0 !important; }}
.kv-ji .kv-tip-w, .kv-cklist .kv-tip-w, .kv-sig .kv-tip-w, .kv-v-res .kv-tip-w, .kv-v-date .kv-tip-w {{ text-decoration: none; }}
.st-key-wstop5 {{ padding-top: 2px; }}
.kv-ff {{ display: flex; flex-direction: column; gap: 14px; padding-top: 12px; }}
.kv-ff .r {{ display: grid; grid-template-columns: 120px minmax(0, 1fr) 64px; gap: 12px; align-items: center; min-height: 30px; }}
.kv-ff .l {{ display: flex; align-items: baseline; gap: 6px; min-width: 0; white-space: nowrap; overflow: hidden; }}
.kv-ff .l b {{ font-size: 13px; font-weight: 500; color: {v["text"]}; }}
.kv-ff .r.dcf .l b {{ font-weight: 700; }}
.kv-ff .l span {{ font-size: 11px; color: {v["text_3"]}; }}
.kv-ff .t {{ position: relative; height: 12px; background: {v["chart_bg"]}; border-radius: 3px; }}
.kv-ff .t.e {{ background: transparent; border: 1px dashed {v["input_border"]}; }}
.kv-ff .t .b {{ position: absolute; top: 0; height: 12px; border-radius: 3px; }}
.kv-ff .t .m {{ position: absolute; top: -4px; height: 20px; width: 3px; margin-left: -1px; border-radius: 2px; }}
.kv-ff .t .p {{ position: absolute; top: -7px; height: 26px; width: 0; border-left: 2px dashed {v["chart_market"]}; z-index: 1; }}
.kv-ff .v {{ text-align: right; font-size: 13px; color: {v["text"]}; }}
.kv-ff .r.dcf .v {{ color: {v["accent"]}; font-weight: 700; }}
.kv-ff .r.ax {{ min-height: 16px; }}
.kv-ff .ticks {{ display: flex; justify-content: space-between; font-size: 11px; color: {v["text_3"]}; }}
@media (max-width: 640px) {{ .kv-ff .ticks span:nth-child(2), .kv-ff .ticks span:nth-child(4) {{ display: none; }}
  .kv-ff .r {{ grid-template-columns: 92px minmax(0, 1fr) 54px; gap: 8px; }} }}
.kv-lg {{ display: flex; flex-wrap: wrap; gap: 6px 16px; padding-top: 10px; margin-top: 8px; border-top: 1px solid {v["card_line_in"]};
  font-size: 11px; color: {v["text_2"]}; }}
.kv-lg span {{ display: inline-flex; align-items: center; gap: 6px; }}
.kv-lg .sw {{ display: inline-block; width: 14px; height: 8px; border-radius: 2px; }}
.kv-lg .mk {{ display: inline-block; width: 3px; height: 12px; border-radius: 1px; background: {v["chart_line"]}; }}
.kv-lg .pl {{ display: inline-block; width: 0; height: 12px; border-left: 2px dashed {v["chart_market"]}; }}
.kv-sep {{ border-top: 1px solid {v["card_line_in"]}; margin: 4px 0 2px; }}
.kv-sig .sr {{ display: flex; align-items: center; gap: 8px; padding: 8px 0; border-bottom: 1px solid {v["card_line_in"]}; font-size: 13px; }}
.kv-sig .sr .lab {{ flex: 1 1 auto; color: {v["text"]}; }}
.kv-sig .sr .val {{ text-align: right; display: flex; flex-direction: column; align-items: flex-end; }}
.kv-sig .sr .val b {{ font-weight: 700; color: {v["text"]}; }}
.kv-sig .sr .sub {{ font-size: 11px; color: {v["text_3"]}; }}
.kv-imt {{ width: 100%; border-collapse: collapse; margin-top: 8px; font-size: 12px; }}
.kv-imt th {{ font-weight: 400; color: {v["text_2"]}; text-align: right; padding: 3px 0; border: none; }}
.kv-imt th:first-child, .kv-imt td:first-child {{ text-align: left; }}
.kv-imt td {{ text-align: right; padding: 3px 0; border: none; color: {v["text"]}; }}
.kv-imt td:first-child span {{ font-size: 10px; color: {v["text_3"]}; }}
.kv-imt td b {{ font-weight: 700; }}
.kv-exit {{ display: flex; justify-content: space-between; gap: 8px; font-size: 12px; color: {v["text_2"]}; padding-top: 6px; }}
.kv-exit b {{ color: {v["text"]}; font-weight: 500; }}
.kv-prem {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px; text-align: center; padding-top: 4px; }}
.kv-prem > div {{ display: flex; flex-direction: column; gap: 2px; }}
.kv-prem .k {{ font-size: 11px; color: {v["text_2"]}; }}
.kv-prem .v {{ font-size: 15px; font-weight: 700; color: {v["text"]}; }}
.kv-prem .v.on {{ color: {v["accent"]}; }}
.kv-prem .s {{ font-size: 11px; color: {v["text_3"]}; }}
.st-key-wstop5 {{ overflow-x: auto; gap: 0 !important; }}
.st-key-wstop5 > div {{ min-width: 720px; }}
.kv-jh {{ display: grid; grid-template-columns: 0.3fr 2.0fr 5.3fr 1.5fr 0.8fr; gap: 12px; padding: 6px 0; background: {v["bg"]};
  border-top: 1px solid {v["card_line_in"]}; border-bottom: 1px solid {v["card_line_in"]}; font-size: 12px; color: {v["text_2"]}; min-width: 720px; }}
.kv-jh span:first-child {{ padding-left: 8px; }}
.kv-jh span:nth-child(4) {{ text-align: right; }}
[class*="st-key-kvjrow_"] {{ border-bottom: 1px solid {v["card_line_in"]}; border-left: {sz["rule"]}px solid transparent; padding: 6px 0 6px 5px; min-height: 46px; }}
[class*="st-key-kvjrow_on_"] {{ border-left-color: {v["accent"]}; }}
[class*="st-key-kvjrow_"] > div > div[data-testid="stHorizontalBlock"] {{ gap: 12px; flex-wrap: nowrap !important; }}
[class*="st-key-kvjrow_"] > div > div > div[data-testid="stColumn"] {{ min-width: 0 !important; }}
.kv-jn {{ font-size: 12px; color: {v["text_2"]}; white-space: nowrap; }}
.kv-ji {{ font-size: 13px; font-weight: 500; color: {v["text"]}; }}
.kv-js {{ font-size: 12px; color: {v["text_2"]}; white-space: nowrap; }}
div[class*="st-key-kvcands_"] {{ flex-wrap: wrap !important; gap: 6px !important; }}
[class*="st-key-kvcands_"] [data-testid="stElementContainer"] {{ width: auto !important; }}
[class*="st-key-jc_s_"] button {{ min-height: {sz["candidate_h"]}px !important; height: auto; padding: 3px 10px !important; border-radius: {r["chip"]}px !important;
  background: {v["card"]} !important; border: 1px solid {v["input_border"]} !important; box-shadow: none !important; }}
[class*="st-key-jc_s_"] button p {{ font-size: 12px !important; color: {v["text"]} !important; white-space: nowrap; }}
[class*="st-key-jc_s_"][class*="_on"] button, [class*="st-key-jc_s_"][class*="_cur"] button {{ background: {v["accent_bg"]} !important; border-color: {v["accent"]} !important; }}
[class*="st-key-jc_s_"][class*="_on"] button p, [class*="st-key-jc_s_"][class*="_cur"] button p {{ color: {v["accent_bg_text"]} !important; }}
.kv-imp {{ display: flex; align-items: center; justify-content: flex-end; gap: 10px; }}
.kv-imp .bar {{ width: 60px; flex: 0 1 60px; min-width: 16px; height: 5px; background: {v["chart_bg"]}; border-radius: 3px; overflow: hidden; display: inline-block; }}
.kv-imp .bar i {{ display: block; height: 100%; border-radius: 3px; }}
.kv-imp b {{ font-size: 13px; font-weight: 700; color: {v["text"]}; min-width: 56px; text-align: right; white-space: nowrap; }}
.kv-ckn {{ margin-left: auto; font-size: 12px; white-space: nowrap; }}
.kv-ckn .ok {{ color: {v["pass"]}; }}
.kv-ckn .w {{ color: {v["hold"]}; }}
.kv-cklist .kv-check {{ grid-template-columns: 16px minmax(84px, auto) minmax(0, 1fr); }}
.kv-cklist .kv-check:first-child {{ border-top: none; }}
"""
