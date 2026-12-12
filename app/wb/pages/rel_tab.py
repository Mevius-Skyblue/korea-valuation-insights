"""상대가치 tab (P7-U1; KVI2 R3-4 v4 look): three cards - the peer multiples with a two-level header ('Peer 배수'
quartiles | target LTM | '주당가치 (원)' quartiles) and the per-share formula line, the target vs the peer aggregates
(four grey cells), and the Peer Set toggles (a change = a new version) with, folded, the per-peer details (PC only:
market cap, β, R²; both modes: business overview, relax step, change reason).
The shared v4 head (title, version, scenario, price, 확정 · 내보내기) is drawn by main.v4_page; this page draws only its
cards. Texts by key (app/wb/i18n_x_rel.py); peer names, peer reasons and business overviews are engine / DART data and
stay as they are (R4)."""

from __future__ import annotations

import streamlit as st

from app.wb import components as ui
from app.wb import fmt as F
from app.wb import kit, nav, shell
from app.wb import model as M
from app.wb import text as tx
from app.wb import values as V
from app.wb.i18n import t
from src.report.wording import screen_record

ORDER = ["EV/EBITDA", "PER", "EV/Sales", "PBR"]
METRIC_KEY = {"EV/EBITDA": "rel.metric.ebitda", "PER": "rel.metric.ni", "EV/Sales": "rel.metric.sales", "PBR": "rel.metric.eq"}


def render(c: nav.Ctx) -> None:
    st.markdown(f"<style>{css()}</style>", unsafe_allow_html=True)
    with ui.card("mult"):
        multiples(c)
    with ui.card("rel_vs"):
        vs(c)
    with ui.card("rel_peers"):
        peer_set(c)
        candidates(c)
    with ui.card("rel_overview"):
        overview(c)


def _mx(v) -> str:
    """A peer multiple in the screen language with the old precision (1 decimal, below 1x 2 decimals)."""
    if not F.ok(v) or float(v) <= 0:
        return t("rel.na_mult")
    return F.mult_l(v, d=2 if float(v) < 1 else 1)


def _ps(v):
    """A per-share value of a multiple (원, no unit); at or below zero '0 이하' with the computed value in the tooltip."""
    if F.ok(v) and float(v) <= 0:
        txt, tip = F.per_share_l(v)
        return (txt, tip)
    return F.won0(v)


def multiples(c: nav.Ctx) -> None:
    o, s, mn = c.o, c.s, c.mn
    rel = M.relative(o, s, c.mode)
    q1, med, q3 = t("rel.col.q1"), t("rel.col.med"), t("rel.col.q3")
    head = [t("rel.col.mult"), "n", q1, med, q3, t("rel.col.ltm"), q1, med, q3]
    rows = []
    for nm in ORDER:
        m = rel["multiples"].get(nm) or {}
        metric = m.get("metric")
        lab = t(METRIC_KEY[nm])
        mt = t("rel.metric.v", m=lab, v=F.amt_l(metric / 100, mn=mn)) if F.ok(metric) else t("rel.metric.na", m=lab)
        if m.get("public_cut"):
            rows.append({"c": [nm, m.get("n"), t("rel.cut"), "", "", mt, "", "", ""], "strong": nm == "EV/EBITDA"})
            continue
        rows.append(
            {
                "c": [
                    nm,
                    m.get("n"),
                    _mx(m.get("q25")),
                    _mx(m.get("median")),
                    _mx(m.get("q75")),
                    mt,
                    _ps(m.get("ps_q25")),
                    _ps(m.get("ps_median")),
                    _ps(m.get("ps_q75")),
                ],
                "strong": nm == "EV/EBITDA",
            }
        )
    ksic = V.vs_peer(o, s, c.mode)["ksic"]
    ui.title_copy(t("rel.mult.title"), t("rel.mult.sub"), kit.esc(t("rel.mult.note", ksic=ksic)), ui.tsv(head, rows))
    ui.tbl(
        head,
        rows,
        groups=[("", 2, False), (t("rel.grp.peer"), 3, False), ("", 1, False), (t("rel.grp.ps"), 3, True)],
        shade=(6, 7, 8),
        min_width=820,
    )
    pub = f'<span class="kv-rpub">{kit.esc(t("rel.foot_public"))}</span>' if c.mode == "public" else ""
    st.markdown(f'<div class="kv-rfoot kv-root"><span>{kit.esc(t("rel.foot"))}</span>{pub}</div>', unsafe_allow_html=True)


def _pm(c: nav.Ctx, s: str) -> str:
    """Public mode: the market-cap ratio of an engine reason is masked before it is shown (and translated)."""
    return tx.public_mask(s) if c.mode == "public" else s


def _relax_full(c: nav.Ctx, step=None) -> str:
    """The relaxation as it happened (KVI2 R6-1b ④: src/report/wording.relax_words, the same text as the peer card,
    the Excel Peers sheet and the report - 「완화 0단계(업종 자릿수만 넓힘)」)."""
    from app.wb.i18n import lang
    from src.report.wording import relax_words

    summ = c.o.summ or {}
    ps = screen_record(summ, c.o.cfg)
    own = str((summ.get("facts") or {}).get("ksic") or c.o.cfg["target"].get("induty_code", ""))
    if lang() == "ko":  # KVI2 W2b item 4: the report's words (「업종 앞 2자리 · 시가총액 0.1~10배」)
        from src.report.wording import peer_screen_ko

        return peer_screen_ko(c.o.cfg, ps, None)[1]
    return relax_words(ps, own, "en")


def peer_line(c: nav.Ctx) -> str:
    """KVI2 R6-1b ④: 「통과 9 · 선정 8 · 베타와 EV/EBITDA 모두 6 · 완화 0단계(…)」 (src/report/wording.peer_words) for the
    company's draft - the selection record, not the session's Peer Set."""
    from app.wb.i18n import lang
    from src.report.wording import peer_words

    summ = c.o.summ or {}
    ps = screen_record(summ, c.o.cfg)
    own = str((summ.get("facts") or {}).get("ksic") or c.o.cfg["target"].get("induty_code", ""))
    use = (summ.get("gate") or {}).get("usable_peers")
    if lang() == "ko":  # KVI2 W2b item 4: the report's selection sentence (src/report/wording.peer_sentence)
        from src.report.wording import peer_screen_ko

        return peer_screen_ko(c.o.cfg, ps, None if use is None else len(use))[0]
    return peer_words(ps, len(c.o.cfg.get("peers") or []), None if use is None else len(use), own, "en" if lang() == "en" else "ko")


def vs(c: nav.Ctx) -> None:
    v = V.vs_peer(c.o, c.s, c.mode)

    def pair(x):
        a, b, n = x
        return F.p1(a), (F.p1(b) if b is not None else (t("rel.cut") if c.mode == "public" and n else t("num.na")))

    m, g, d = pair(v["margin"]), pair(v["growth"]), pair(v["de"])
    items = [
        (t("rel.vs.margin"), m, True),
        (t("rel.vs.growth"), g, True),
        (t("rel.vs.de"), d, True),
        (t("rel.vs.basis"), (t("rel.vs.ksic", k=v["ksic"]), t("rel.vs.basis_v", relax=_relax_full(c, v["relax"]))), False),
    ]
    cells = "".join(
        f'<div><span class="k">{kit.esc(k)}</span><span class="v">{kit.esc(a)}</span>'
        f'<span class="s">{kit.esc(t("rel.vs.vs", v=b) if peer and b != t("rel.cut") else b)}</span></div>'
        for k, (a, b), peer in items  # KVI2 R6-1b check 2: 「Peer 5곳 미만」 alone, not 「vs Peer Peer 5곳 미만」
    )
    st.markdown(
        f'<div class="kv-h kv-root"><b class="kv-ht">{kit.esc(t("rel.vs.title"))}</b></div><div class="kv-rvs kv-root">{cells}</div>',
        unsafe_allow_html=True,
    )


def _co(name: str) -> str:
    from app.wb import names

    return names.co(name)


def peer_set(c: nav.Ctx) -> None:
    o, s = c.o, c.s
    rows = M.peer_rows(o, s, c.mode)
    names = [r["name"] for r in rows]
    cur = [r["name"] for r in rows if r["include"]]
    v = M.version(s)["v"]
    key = f"peerset_v{v}"
    label = t("rel.peers.label", a=len(cur), b=len(names))
    st.markdown(
        f'<div class="kv-h kv-root"><b class="kv-ht">{kit.esc(label)}</b>{kit.tip(t("rel.peers.help"))}</div>',
        unsafe_allow_html=True,
    )
    st.pills(
        label,
        names,
        selection_mode="multi",
        default=cur,
        key=key,
        on_change=_apply,
        args=(c.sid, key, cur),
        help=t("rel.peers.help"),
        label_visibility="collapsed",
        format_func=_co,  # KVI2 R6-0F: English screens - the DART English name (the value stays the Korean name)
    )
    msg = st.session_state.pop("peer_msg", None)
    if msg:
        (st.success if msg[0] else st.error)(msg[1])
    with st.expander(t("rel.exp") if c.mode == "pc" else t("rel.exp_public")):  # KVI2 R3-10 (1-C 11): what is inside
        st.text_input(t("rel.why"), key="peerwhy")
        from app.wb.pages.hold import screen_lines  # KVI2 R6-1b: affiliates left out · Peer 부족 (one source)

        ps = screen_record(c.o.summ, c.o.cfg)
        st.markdown(
            "".join(f"<p class='kv-note'>{kit.esc(x)}</p>" for x in [t("rel.step", s=peer_line(c)), *screen_lines(ps)]),
            unsafe_allow_html=True,
        )
        if c.mode == "pc":
            ui.tbl(
                [
                    t("word.peer"),  # KVI2 W1
                    t("rel.tbl.code"),
                    t("rel.tbl.include"),
                    t("rel.tbl.mktcap"),
                    "EV/EBITDA",
                    "EV/Sales",
                    "β",
                    "R²",
                ],
                [
                    [
                        _co(r["name"]),
                        r["code"],
                        t("rel.tbl.in") if r["include"] else t("rel.tbl.out"),
                        F.amt(r.get("mktcap_eok")),
                        _mx(r.get("ev_ebitda")),
                        _mx(r.get("ev_sales")),
                        f"{r['beta_raw']:.2f}" if F.ok(r.get("beta_raw")) else t("num.na"),
                        f"{r['r2']:.2f}" if F.ok(r.get("r2")) else t("num.na"),
                    ]
                    for r in rows
                ],
                tips=False,
                min_width=640,
            )
            st.markdown(f"<p class='kv-note'>{kit.esc(t('rel.tbl.src'))}</p>", unsafe_allow_html=True)


def candidates(c: nav.Ctx) -> None:
    """KVI2 R6-2b2 item 11: the review candidates of a short target under the peer table - name · rule · reason (Korean
    screens: the engine reason in the screen's words, the public mode with the market-cap ratio masked; English screens:
    the rule in English), 「포함됨」 when the version includes one, 「자료 없음」 when it cannot be picked. No market value."""
    from app.wb.i18n import lang

    rows = M.candidate_rows(c.o, c.s, c.mode)
    if not rows:
        return
    st.markdown(
        f'<div class="kv-h kv-root"><b class="kv-ht">{kit.esc(t("rel.cand.head", n=len(rows)))}</b>'
        f'{kit.tip(t("rel.cand.tip"))}</div>',
        unsafe_allow_html=True,
    )
    lines = []
    for r in rows:
        why = t(f"rel.cand.rule.{r['rule'].lower()}")
        if lang() == "ko":
            why = tx.plain_words(_pm(c, str(r["reason"]).split(" — ")[0]))
        mark = t("rel.cand.in") if r["include"] else ("" if r["data"] else t("rel.cand.nodata"))
        lines.append(
            f"<p class='kv-note'><b>{kit.esc(_co(r['name']))}</b>({kit.esc(r['code'])}) — {kit.esc(why)}"
            + (f" · {kit.esc(mark)}" if mark else "")
            + "</p>"
        )
    if c.mode == "public":
        lines.append(f"<p class='kv-note'>{kit.esc(t('rel.cand.public'))}</p>")
    st.markdown('<div class="kv-root">' + "".join(lines) + "</div>", unsafe_allow_html=True)


def cut_mark(s: str) -> str:
    """KVI2 R6-0H (item 4): the engine keeps the first 200 characters of the filing's 「사업의 개요」, so a quote can stop in
    the middle of a sentence - mark it with 「…」 (display only; the snapshot text stays as it is). A quote that ends a
    sentence (「.」) or is already marked is left alone."""
    s = (s or "").rstrip()
    return s if not s or s.endswith((".", "…")) else s + "…"


def overview(c: nav.Ctx) -> None:
    """KVI2 R3-6 0-2 (spec 5.6 balance rule): the per-peer reason and business overview, folded inside the Peer Set card
    before, as its own visible card - the space under the Peer Set was empty (audit A); real content, not a spacer."""
    import re

    from app.wb.i18n import lang

    rows = M.peer_rows(c.o, c.s, c.mode)
    ui.h2(t("rel.ov.title"), "", ui.esc(t("rel.ov.sub")))
    reasons = [tx.plain_words(_pm(c, r["reason"].split(" — ")[0])) for r in rows]
    # KVI2 R3-10 (1-C 75): the same selection reason once above the list (it repeated on every row), the receipt number of
    # the source filing as a link (it was text and the ellipsis cut it), the summary marked as filing text in English
    same = len(set(reasons)) == 1 and len(rows) > 1
    # KVI2 R3-10F (item 2): the receipt number goes with its brackets (「(FY2025 사업보고서 2026…)」 left 「()」)
    rcp = re.compile(r"\(?\s*(?:FY\d{4}\s*)?사업보고서\s*(\d{14})\s*\)?")
    orig = f"<span class='kv-orig'>{ui.esc(t('rel.ov.orig'))}</span> " if lang() == "en" else ""

    def body(r: dict) -> str:
        ov = str(r.get("overview") or "")
        m = rcp.search(ov)
        link = tx.dart_link(m.group(1), t("rel.ov.report")) + " " if m else ""
        ov = re.sub(r"\(\s*\)", "", rcp.sub("", ov)).strip(" ·|")
        if ov.startswith("(") and ov.endswith(")"):  # KVI2 R3-10: the engine's own note (「(사업의 개요 추출 못 함)」), not filing text
            return f"<span class='wb-quote-w'>{link}{ui.esc(tx.plain_words(ov))}</span>"
        ko = " data-kv-ko" if lang() == "en" else ""  # KVI2 R6-0F: the quoted filing text (Korean) is marked as such
        return (f"<span class='wb-quote-w'{ko}>{link}{orig}{tx.quote(cut_mark(ov), 220)}</span>" if ov else link)

    head = f"<p class='kv-note'>{ui.esc(t('rel.ov.same', x=reasons[0]))}</p>" if same else ""
    st.markdown(
        head
        + '<div class="kv-rpeers kv-root">'
        + "".join(
            f"<div><b>{ui.esc(_co(r['name']))}</b>" + ("" if same else f" — {ui.esc(reasons[i])}") + " · " + body(r) + "</div>"
            for i, r in enumerate(rows)
        )
        + "</div>",
        unsafe_allow_html=True,
    )


def _apply(sid: str, key: str, cur: list[str]) -> None:
    """Peer edit = an assumption change linked to the matching peer-similarity judgement items (as P7-C2)."""
    s = M.load(sid)
    pick = list(st.session_state.get(key) or [])
    if sorted(pick) == sorted(cur):
        return
    reason = (st.session_state.get("peerwhy") or "").strip()
    removed = [x for x in cur if x not in pick]
    items = [
        j for j in M.judgement_rows(s) if j["category"] in ("피어 유사성", "피어 직접 지정") and j["item"] in (removed or pick)
    ]
    shell.note_change(s, "유사회사 목록")  # KVI2 W1: the change toast is Korean (1주당 가치 … · label)
    if items:
        r = M.resolve(s, items[0]["id"], "direct", field="peers", value=pick, reason=reason or "유사회사 편집")
        if r["ok"]:
            for j in items[1:]:
                s["judgements"][j["id"]].update(
                    {
                        "status": "수정",
                        "resolution": {
                            "action": "direct",
                            "field": "peers",
                            "value": pick,
                            "reason": reason or "유사회사 편집",
                            "at": M.S._now(),
                            "v": M.version(s)["v"],
                        },
                    }
                )
            M.S.save(s)
    else:
        r = M.set_value(s, "peers", pick, reason or "유사회사 편집")
    if r["ok"]:
        st.session_state["peer_msg"] = (True, t("rel.peers.done", n=len(pick), v=M.version(s)["v"]))
    else:
        st.session_state.pop("toast_from", None)
        st.session_state["peer_msg"] = (False, tx.engine_msg(r["reason"]))


def css() -> str:
    """The v4 look of this tab's own parts (scoped to the tab container 'wtab'; tokens only)."""
    from app.wb import tokens as K

    v, r = K.V4, K.V4_RADIUS
    return f"""
.st-key-wtab .kv-rfoot {{ display: flex; flex-wrap: wrap; gap: 4px 12px; font-size: 12px; line-height: 1.5; color: {v["text_2"]}; }}
.st-key-wtab .kv-rpub {{ color: {v["text_2"]}; }}
.st-key-wtab .kv-rvs {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; }}
.st-key-wtab .kv-rvs > div {{ display: flex; flex-direction: column; gap: 2px; min-width: 0; background: {v["bg"]};
  border: 1px solid {v["card_line_in"]}; border-radius: {r["control"]}px; padding: 8px 12px; }}
.st-key-wtab .kv-rvs .k {{ font-size: 12px; color: {v["text_2"]}; }}
.st-key-wtab .kv-rvs .v {{ font-size: 15px; font-weight: 700; color: {v["text"]}; text-align: right; }}
.st-key-wtab .kv-rvs .s {{ font-size: 12px; color: {v["text_2"]}; text-align: right; overflow-wrap: anywhere; }}
.st-key-wtab .kv-rvs > div:last-child .v, .st-key-wtab .kv-rvs > div:last-child .s {{ text-align: left; }}
@media (max-width: 1100px) {{ .st-key-wtab .kv-rvs {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}
@media (max-width: 640px) {{ .st-key-wtab .kv-rvs {{ grid-template-columns: minmax(0, 1fr); }} }}
.st-key-wtab .st-key-card_rel_peers [data-testid="stExpander"] details {{ border: 1px solid {v["card_line_in"]}; border-radius: {r["control"]}px; }}
.st-key-wtab .st-key-card_rel_peers [data-testid="stExpander"] summary p {{ font-size: 13px; font-weight: 500; color: {v["text"]}; }}
.st-key-wtab .kv-rpeers {{ display: flex; flex-direction: column; }}
.st-key-wtab .kv-rpeers > div {{ font-size: 13px; line-height: 1.55; color: {v["text"]}; padding: 6px 0; border-bottom: 1px solid {v["card_line_in"]}; }}
.st-key-wtab .kv-rpeers > div:last-child {{ border-bottom: none; }}
.st-key-wtab .kv-rpeers b {{ font-weight: 500; }}
.st-key-wtab .kv-rpeers .wb-quote {{ display: block; font-size: 12px; color: {v["text_2"]}; margin-top: 2px; }}
"""
