"""가정·판단 tab (P7-U1; KVI2 R3-3: the judgement list is app/wb/pages/judge.py): the judgement list on top (progress, [다음 미처리], sort by impact / category, rows that open with
the reason, every candidate as 'now -> after per share', direct input, change reason, '그대로 유지', bulk keep of the
small items, confirm-type list), then the three assumption tables (discount rate, forecast, bridge: item · applied ·
auto · practice · Δ per share for one unit) and the plan check.

Processing recalculates at once (session.set_assumption via judge.resolve); every change is a new version. The judgement
'기준일 뒤 주요 공시' is handled in the 공시·이벤트 tab (not listed here)."""

from __future__ import annotations

import re
import time

import streamlit as st

from app.wb import components as ui
from app.wb import fields as FD
from app.wb import fmt as F
from app.wb import glossary as G
from app.wb import model as M
from app.wb import nav, shell
from app.wb import text as tx
from app.wb import values as V
from app.wb.i18n import t as tr
from app.wb.tokens import COLOR as T  # KVI2 R2: colours from the tokens
from src.workbench import events as E

STATUS_CLS = {"미처리": "", "채택": "ok", "수정": "ok", "그대로 유지": ""}
LABEL = {
    "rf_tenor": "무위험수익률(Rf) 만기",
    "mrp": "시장위험프리미엄 (MRP)",
    "beta_u": "Unlevered Beta",
    "de": "목표 부채비율 (D/E)",
    "kd": "타인자본비용 (Kd, 세전)",
    "srp": "규모위험프리미엄",
    "g_start": "출발 성장률",
    "normal_margin": "정상 영업이익률",
    "recent_weight": "최근 실적 반영 비율",  # KVI2 R6-2c3 (without it the 추정 card failed with KeyError - found by the screen check Z3)
    "g_terminal": "영구성장률 (g)",
    "scenario_width": "시나리오 폭",
    "sotp_discount": "상장 지분 할인 (SOTP)",
    "cash_adjust_mn": "영업용 현금",
    "nci_mn": "비지배지분",
}
WIDTHS = [26, 13, 13, 30, 18]


def _step(s):
    """The step label of a 「+1 step」 preview: 「+1pp」 on English screens (F.pp_en); a multiple step 「+0.1x」 reads
    「+0.1배」 on the Korean screen (KVI2 W2b review B3)."""
    from app.wb.i18n import lang

    if isinstance(s, str) and lang() == "ko":
        return re.sub(r"(?<=\d)x(?![A-Za-z])", "배", s)
    return F.pp_en(s)


def _mx(s: str) -> str:
    """KVI2 W2b (review B3): a multiple keeps 「배」 on the Korean screen (E10); English writes 「x」 as before."""
    from app.wb.i18n import lang

    return s if lang() == "ko" else s.replace("배", "x")


def lab(f: str) -> str:
    """The table label of a field in the page's language (LABEL is the Korean source, KVI2 R3-3 keys at.f.<field>).
    KVI2 R3-10 (1-C 13): every field has a key now (the engine label 「피어 쪽 이익률 수렴 비율」 is never shown)."""
    from app.wb.i18n import DICTS

    return tr(f"at.f.{f}") if f"at.f.{f}" in DICTS["ko"] else tx.name(M.spec.LABEL.get(f, f))


field_label = lab  # the same function under a name no local variable shadows


def visible_rows(s: dict) -> list[dict]:
    """Judgement rows of the list (the moved disclosure item left out), ranked items first."""
    return [r for r in M.judgement_rows(s) if r.get("category") != E.MOVED_CATEGORY]


def render(c: nav.Ctx) -> None:
    """KVI2 R3-3: the v4 judgement list (app/wb/pages/judge.py: head, filters, category tree, table with staged choices,
    preview + current assumptions), then the assumption tables and the plan check as before."""
    from app.wb import sens
    from app.wb import workhead as W
    from app.wb.pages import judge, summary

    st.markdown(f"<style>{W.css()}{summary.css()}{judge.css()}</style>", unsafe_allow_html=True)
    with st.container(key="wjudge"):
        sens.apply_line(c)  # P7-U2: a combination carried from a DCF sensitivity table
        judge.render(c)
        st.text_input(tr("judge.chg_reason"), key="chg_reason", placeholder=tr("judge.chg_reason_ph"))
        for g in ("할인율", "추정", "Bridge"):
            with ui.card(f"grp_{g}"):
                table(c, g)
        with ui.card("plan"):
            plan(c)


# ---------------------------------------------------------------- judgement list


def _clean(c: nav.Ctx, r: dict) -> dict:
    if c.mode == "public":
        r = {**r, **{k: tx.public_mask(r.get(k)) for k in ("item", "detail", "alternative")}}
    # KVI2 R3-9 (item 19): category and item by the display dictionary (src/workbench/display.name), the same words as
    # the Excel model and the report; the stored judgement texts are unchanged
    out = {**r, **{k: tx.jname(r.get(k)) for k in ("category", "item")}, **{k: tx.plain_words(r.get(k)) for k in ("detail", "alternative")}}
    # KVI2 W1 (item 22): the stored category (the same in both languages) - the list filters and remembers by it, the
    # translated name above is only shown (a category chosen in Korean stays chosen after the switch to English)
    out["cat_key"] = str(r.get("category") or "")
    if r.get("candidates"):  # KVI2 W2b item 20: % digits of the candidates (Korean screens; a collision keeps them)
        out["candidates"] = tx.cand_digits(r["candidates"])
    if out.get("alternative"):  # KVI2 R6-S 3: the label in front says 「자동 진단 대안」 already - no second 「후보: 」 head
        out["alternative"] = tx.alt_body(out["alternative"])
    if tx.plain_ko(str(r.get("category") or "")) == "Peer 유사성":  # KVI2 R3-10 (1-C 95): what is judged, not only a name
        from app.wb.i18n import lang

        it = str(out["item"] or "")
        if lang() == "ko" and it.startswith("유사회사 "):  # KVI2 W2b (review A4): no 「유사회사 후보: 유사회사 …」
            rest = it[len("유사회사 ") :]
            out["item"] = "유사회사 후보 없음" if rest == "없음" else tr("judge.peer_item", n=rest)
        else:
            out["item"] = tr("judge.peer_item", n=out["item"])
    return out


def _ps(c: nav.Ctx, v):
    if v is None:
        return None
    try:
        return M.result(c.o, c.s, c.mode, v).get("per_share")
    except M.NeedInput:
        return None


def _impact(r: dict) -> str:
    imp = r.get("impact")
    return F.signed(imp) if F.ok(imp) else "—"


def _keep_rest(sid: str, ids: list[str]) -> None:
    s = M.load(sid)
    n = M.keep_many(s, ids, "영향 작은 항목 일괄 확인(그대로 유지)")  # the audit reason (record text, Korean)
    st.session_state["judge_flash"] = (True, tr("at.kept_small", n=n))


def _short(label: str) -> str:
    """Candidate label without the repeated prefix ('정상 이익률 후보: ', '3년 평균 방식: ')."""
    from app.wb.i18n import lang

    if lang() == "en":  # KVI2 R3-10: translate the candidate itself (the prefix names the item, which is shown already)
        k = tx.name(label)
        k = k.split(": ", 1)[1] if isinstance(k, str) and ": " in k else k
        return tx.jname(k)
    t = tx.jname(label)
    return t.split(": ", 1)[1] if ": " in t else t


def short_name(label: str) -> str:
    """P7-U3 U3-3b: the button name of a candidate - the prefix, explanations in parentheses (4+ characters; markers like
    '(A)' stay) and a rule's left side ('… = 수렴 규칙(A) …' -> '수렴 규칙(A) …') are left to the tooltip."""
    import re

    t = _short(label)
    t = re.sub(r"\s*\([^()]{4,}\)", "", t)
    if " = " in t:
        t = t.split(" = ", 1)[1]
    t = re.sub(r"\s+", " ", t).strip()
    return t[:1].upper() + t[1:] if t[:1].isascii() and t[:1].islower() else t  # R3-10F (item 13): 「Convergence rule (A)…」


def applied(r: dict, cd: dict) -> bool:
    """The candidate this judgement adopted (status 채택/수정 with this field and value) - shown with the orange frame."""
    res = r.get("resolution") or {}
    return r.get("status") in ("채택", "수정") and res.get("field") == cd["field"] and res.get("value") == cd["value"]


def _cand_label(c: nav.Ctx, cd: dict, compact: bool = False) -> tuple[str, bool, str]:
    from app.wb.pages.judge import value_text  # KVI2 R3-4 0-8: amounts by the screen unit (억원 / 백만원)

    val = value_text(cd["field"], cd["value"], c.mn) if cd["field"] != "peers" else tr("judge.peers_n", n=len(cd["value"]))
    pv = M.candidate_preview(c.o, c.s, c.mode, cd["field"], cd["value"])
    ok = pv.get("after") is not None or "시세 입력" in str(pv.get("error"))
    full = f"{_short(cd['label'])} {val} · " + (
        tr("at.cand.now_after", a=F.won0(pv["before"]), b=F.won_l(pv["after"]))
        if pv.get("after") is not None
        else tx.engine_msg(pv.get("error") or "계산 불가")
    )
    import re

    # P7-U3 U3-3b: short name (+ the value when the name has no number of its own) · per share after adopting it; the
    # whole sentence (and 'current -> after') is the tooltip. Same rule on the summary and the 가정·판단 tab
    # A long value text (a named rule such as the CAPEX path) stays in the tooltip. The summary's narrower buttons use a
    # fixed two-line form - name / per share - so a long name never wraps into a third line
    sl = short_name(cd["label"])
    head_ = sl if re.search(r"\d", sl) or len(val) > 12 or (compact and len(sl) > 14) else f"{sl} {val}"
    sc = pv.get("scen") or {}
    if cd["field"] == "scenario_width" and F.ok(sc.get("pessimistic")) and F.ok(sc.get("optimistic")):
        # P7-U5 U5-5: the width does not move Base, so the button shows the Bear ~ Bull range at that width
        rng = tr("at.cand.range", a=F.won0(sc["pessimistic"]), b=F.won_l(sc["optimistic"]))
        full = f"{_short(cd['label'])} {val} · Bear ~ Bull {rng} " + tr("at.cand.base_same", b=F.won_l(pv.get("after")))
        return (f"{head_}  \n{rng}" if compact else f"{head_} · Bear ~ Bull {rng}"), ok, full
    if pv.get("after") is not None:
        ps = F.won_l(pv["after"])
        return (f"{head_}  \n{ps}" if compact else f"{head_} · {ps}"), ok, full
    return (head_ if compact else f"{head_} · {tx.engine_msg(pv.get('error') or '계산 불가')}"), ok, full


def _item(c: nav.Ctx, r: dict) -> None:
    r = _clean(c, r)
    jid = r["id"]
    st_ = r["status"]
    ba = ""
    if r.get("changed_v") is not None:
        b, a = _ps(c, r["changed_v"] - 1), _ps(c, r["changed_v"])
        ba = f" · {F.won0(b)} → {F.won0(a)}원"
    from app.wb.pages.judge import STATUS_KEY

    st_w = tr(f"judge.status.{STATUS_KEY[st_]}") if st_ in STATUS_KEY else st_
    title = f"{r['category']}  ·  {tx.item_cut(r['item'])}  ·  {tr('sum.top.col.impact')} {_impact(r)}  ·  {st_w}{ba}"
    # P7-U2 speed: the candidate previews (a recalculation each) are computed when the row is opened, not for every row
    xkey = f"jx_{jid}"
    if st.session_state.get("judge_open") == jid:
        st.session_state[xkey] = True
    opened = bool(st.session_state.get(xkey))
    with st.expander(title, key=xkey, on_change="rerun"):
        st.markdown(
            f"{ui.badge(st_w, STATUS_CLS.get(st_, ''))} <span class='wb-kpi-note'>{ui.esc(r.get('detail') or '')[:300]}</span>"
            + (
                f"<br><span class='wb-kpi-note'>{ui.esc(tr('at.alt_label'))}: {ui.esc(r['alternative'])}</span>" if r.get("alternative") else ""
            ),
            unsafe_allow_html=True,
        )
        if r.get("resolution"):
            res = r["resolution"]
            st.markdown(
                f"<p class='wb-kpi-note'>처리 v{res.get('v')} · 이유: {ui.esc(res.get('reason') or '(없음)')}</p>",
                unsafe_allow_html=True,
            )
        cands = r.get("candidates") or []
        if cands:
            cols = st.columns(min(len(cands), 3))
            for i, cd in enumerate(cands):
                if opened:
                    lab, ok, full = _cand_label(c, cd)
                else:
                    lab = f"{short_name(cd['label'])} {M.spec.fmt(cd['field'], cd['value']) if cd['field'] != 'peers' else ''}".strip()
                    ok, full = True, tx.plain_words(cd["label"])
                cols[i % len(cols)].button(
                    lab,
                    help=full,
                    key=f"jc_f_{jid}_{i}" + ("_on" if applied(r, cd) else ""),  # P7-U3 U3-3c: the adopted one framed
                    on_click=_do,
                    args=(c.sid, jid, "candidate"),
                    kwargs={"candidate": i, "rkey": f"jr_f_{jid}"},
                    width="stretch",
                    disabled=not ok,
                )
        fields = [f for f in r.get("direct_fields") or [] if M.applicable(c.o, f)]  # KVI2 R6-2c3: only where the field acts
        if fields:
            a, b, d = st.columns([2, 2, 1], vertical_alignment="bottom")
            fld = a.selectbox(
                tr("judge.direct_field"),
                fields,
                format_func=field_label,  # (a local `lab` in this function is a chip label)
                key=f"jf_f_{jid}",
            )
            if fld == "peers":
                from app.wb import names  # KVI2 R6-0F: English screens - the DART English names (values stay Korean)

                # KVI2 R6-2b2: the PC picker offers the review candidates too, marked 「후보」 (the public picker: the peers only)
                b.multiselect(tr("word.peer"), M.peer_options(c.o, c.mode), default=M.current_value(c.o, c.s, "peers"),
                              key=f"jv_f_{jid}", format_func=lambda n: tr("peer.cand_tag", name=names.co(n))
                              if M.is_candidate(c.o, n) else names.co(n))
            elif fld == "premium":
                b.selectbox(tr("judge.stake_band"), ["lt25", "25to50", "gt50"], key=f"jv_f_{jid}")
            elif fld == "fade_reinvest":  # P7-U1F D-2 (C): one of two named rules
                b.selectbox(tr("judge.rule"), list(M.spec.FADE_REINVEST), format_func=M.spec.FADE_REINVEST.get, key=f"jv_f_{jid}")
            else:
                unit = " (%)" if fld in FD.PCT_FIELDS else (tr("judge.unit_mn") if fld.endswith("_mn") else "")
                b.text_input(tr("judge.direct") + unit, value=FD.to_text(fld, M.current_value(c.o, c.s, fld)), key=f"jv_f_{jid}")
            d.button(
                tr("judge.apply"),
                key=f"jd_f_{jid}",
                on_click=_do,
                args=(c.sid, jid, "direct"),
                kwargs={"fkey": f"jf_f_{jid}", "vkey": f"jv_f_{jid}", "rkey": f"jr_f_{jid}"},
                width="stretch",
            )
        if r.get("cat_key", r["category"]) == "희석증권":  # P7-U1F D-3: a check item - two ways of handling, neither changes a value
            a, b, d = st.columns([3, 1.4, 1.6], vertical_alignment="bottom")
            a.text_input(tr("judge.memo_rec"), key=f"jr_f_{jid}", placeholder=tr("judge.memo_dil_ph"))
            b.button(
                tr("judge.dil.keep"),
                key=f"jk_f_{jid}",
                on_click=_do,
                args=(c.sid, jid, "keep"),
                kwargs={"rkey": f"jr_f_{jid}"},
                width="stretch",
                help=tr("judge.dil.keep_tip"),
            )
            d.button(
                tr("judge.dil.note"),
                key=f"jn_f_{jid}",
                on_click=_do,
                args=(c.sid, jid, "note"),
                kwargs={"rkey": f"jr_f_{jid}"},
                width="stretch",
                help=tr("judge.dil.note_tip"),
            )
            return
        a, b = st.columns([4, 1.4], vertical_alignment="bottom")
        a.text_input(tr("judge.reason_rec"), key=f"jr_f_{jid}", placeholder=tr("judge.memo_ph"))
        b.button(
            tr("judge.keep"),
            key=f"jk_f_{jid}",
            on_click=_do,
            args=(c.sid, jid, "keep"),
            kwargs={"rkey": f"jr_f_{jid}"},
            width="stretch",
        )


def _open_in_assume(jid: str) -> None:
    st.session_state["judge_open"] = jid
    nav.go("assume")


def _do(
    sid: str,
    jid: str,
    action: str,
    candidate: int | None = None,
    fkey: str | None = None,
    vkey: str | None = None,
    rkey: str | None = None,
) -> None:
    s = M.load(sid)
    reason = (st.session_state.get(rkey) or "").strip() if rkey else ""
    kw = {"reason": reason or None}
    if action == "candidate":
        kw["candidate"] = candidate
    elif action == "direct":
        fld = st.session_state.get(fkey)
        raw = st.session_state.get(vkey)
        if fld == "premium":
            raw = {"stake_band": raw}
        kw.update({"field": fld, "value": raw if fld in ("peers", "premium", "fade_reinvest") else FD.parse(fld, raw)})
    item = s["judgements"][jid]["item"]
    if action not in ("keep", "note"):
        shell.note_change(s, tx.plain_ko(str(item))[:30])
    r = M.resolve(s, jid, action, **kw)
    st.session_state["judge_open"] = jid
    if r["ok"]:
        nm = tx.plain_words(str(item))[:40]
        msg = tr("at.done", x=nm, st=s["judgements"][jid]["status"])
        if action == "note":
            msg = tr("at.noted", x=nm)
        elif action != "keep":
            msg += f" → v{M.version(s)['v']}"
        st.session_state["judge_flash"] = (True, msg + (tr("at.caution", x=tx.engine_msg(r["reason"])) if r.get("reason") else ""))
    else:
        st.session_state.pop("toast_from", None)
        st.session_state["judge_flash"] = (False, tr("at.rejected", x=tx.engine_msg(r["reason"])))


# ---------------------------------------------------------------- assumption tables


def _apply(sid: str, f: str, key: str) -> None:
    """on_change: range check + new version, or the rejection message under the row (session unchanged)."""
    s = M.load(sid)
    raw = st.session_state.get(key)
    if f in ("rf_tenor",):
        val = raw
    elif isinstance(raw, float) and f in ("srp", "kd"):
        val = raw
    else:
        val = FD.parse(f, raw)
    reason = (st.session_state.get("chg_reason") or "").strip() or None
    shell.note_change(s, LABEL.get(f, f))
    t0 = time.time()
    r = M.set_value(s, f, val, reason)
    st.session_state["recalc_s"] = round(time.time() - t0, 3)
    if r["ok"]:
        st.session_state[f"msg_{f}"] = (True, tx.engine_msg(r.get("reason") or ""))
        st.session_state["chg_reason"] = ""
    else:
        # KVI2 R3-10 (1-C 32): 「영구성장률은 -2%~4% 사이로 넣어 주세요」 in the units of the box, and the box goes back to
        # the applied value (the refused 15 stayed in it)
        st.session_state.pop("toast_from", None)
        st.session_state[f"msg_{f}"] = (False, refusal(f, r["reason"]))
        if f != "rf_tenor":
            try:
                st.session_state[key] = FD.to_text(f, _applied(s, f))
            except Exception:  # noqa: BLE001 - the message still shows
                pass


def _applied(s: dict, f: str):
    """The value the version uses for f (an override, else the stored automatic value of v0)."""
    ov = M.version(s)["overrides"]
    if f in ov:
        return ov[f]
    o = st.session_state.get("_at_opened")
    return M.auto_value(o, s, f) if o is not None else None


def refusal(f: str, reason: str) -> str:
    """The screen's sentence for a refused value: the allowed range in the box's units, or 「숫자를 넣어 주세요」."""
    rng = FD.rng_text(f)
    if "숫자" in reason or "유한" in reason:
        return tr("at.err.num", f=lab(f))
    if rng and ("허용 범위" in reason or "0 이상" in reason):
        return tr("at.err.range", f=lab(f), x=rng)
    return tx.engine_msg(reason)


def _set(sid: str, f: str, value, why: str) -> None:
    s = M.load(sid)
    shell.note_change(s, LABEL.get(f, f))
    r = M.set_value(s, f, value, (st.session_state.get("chg_reason") or "").strip() or why)
    st.session_state[f"msg_{f}"] = (r["ok"], r.get("reason") or "")
    if not r["ok"]:
        st.session_state.pop("toast_from", None)


def _practice(c: nav.Ctx, f: str, cur, r: dict) -> tuple[str, bool]:
    p = M.practice()
    full, late = p["full"], p["late"]
    if f == "rf_tenor":
        return tr("at.pr.rf", a=p["rf10"], b=p["rf_marked"]), int(cur or 5) != 10
    if f == "mrp":
        return tr("at.pr.mrp", m=F.p1(late["mrp"]["median"], 2), a=F.p1(full["mrp"]["q1"], 2), b=F.p1(full["mrp"]["q3"], 2)), abs(
            float(cur) - late["mrp"]["median"]
        ) > 0.0005
    if f == "srp":
        cite = _srp_cite()
        return tr("at.pr.median", m=F.p1(full["srp"]["median"], 2)) + (tr("at.pr.cite", x=F.p1(cite, 2)) if cite else ""), float(
            cur or 0
        ) < full["srp"]["q1"]
    if f == "g_terminal":
        return tr("at.pr.median", m=F.p1(full["g"]["median"], 2)), abs(float(cur) - full["g"]["median"]) > 0.0005
    if f == "beta_u":
        b = M.beta_info(c.o, c.s, c.mode)
        r2 = F.beta(b["r2_median"])[:4] if b["r2_median"] is not None else tr("at.hidden")
        return tr("at.pr.beta", r2=r2), bool(b["warn"])
    if f == "de":
        return tr("at.pr.de"), False
    if f == "kd":
        kd = c.o.cfg.get("kd") or {}
        rates = c.o.ctx.c.rates
        return tr("at.pr.kd", r=kd.get("rating") or tr("at.unknown"), x=F.p1(rates["CB3Y_BBBm"], 2)), False
    if f == "g_start":
        return tr("at.pr.gstart"), False
    if f == "normal_margin":
        pm = (c.o.ctx.base_v2 or {}).get("peer_margin")
        return tr("at.pr.peer_med", x=F.p1(pm, 2) if F.ok(pm) else "—"), False
    if f == "recent_weight":  # KVI2 R6-2c3: what the weight is applied to (the session's own LTM margin, engine value)
        lm = (c.o.ctx.base_v2 or {}).get("ltm_margin")
        return tr("at.pr.recent", x=F.p1(lm, 2) if F.ok(lm) else "—"), False
    if f == "scenario_width":
        return "—", False
    if f == "sotp_discount":
        return tr("at.pr.sotp"), False
    if f == "cash_adjust_mn":
        cf = (M.bridge_info(c.o).get("customer_funds") or {}).get("operating_cash")
        return (tr("at.pr.cash", x=F.amt_l(cf / 100, mn=c.mn)) if F.ok(cf) else tr("at.pr.cash_none")), False
    if f == "nci_mn":
        return tr("at.pr.nci"), False
    return "", False


_SRP_CITE: dict = {}  # process-wide: the cited SRP is one aggregate of the saved opinions (same for every company)


def _srp_cite() -> float | None:
    k = ("srp_cite", M.S.workspace() is None)
    if k in _SRP_CITE:
        return _SRP_CITE[k]
    if M.SRP_CITE.get("v") is not None and not M.public_deploy():  # read when the session was opened (P7-U2)
        _SRP_CITE[k] = M.SRP_CITE["v"]
        return _SRP_CITE[k]
    if k not in M._CACHE:
        try:
            M.need_db("규모위험프리미엄 인용값")
            from src.valuation.company_dcf import _close, _con
            from src.workbench.public_deploy import srp_cite_value

            con = _con()
            try:
                M._CACHE[k] = float(srp_cite_value(con))
            finally:
                _close(con)
        except Exception:  # noqa: BLE001 - the button is just not offered
            M._CACHE[k] = None
    if M._CACHE[k] is not None:
        _SRP_CITE[k] = M._CACHE[k]
    return M._CACHE[k]


def _auto_tip(c: nav.Ctx, f: str) -> str:
    if f in ("g_start", "normal_margin"):
        h = M.history_info(c.o)
        if f == "g_start":
            return tr("at.auto.g", a=F.p1(h["own_cagr"], 2), b=F.p1(h["peer_growth"], 2), c=F.p1(h["cagr"], 2))
        return tr("at.auto.m", a=F.p1(h["m0"], 2), b=F.p1(h["margin"], 2), c=F.p1(h["peer_margin"], 2))
    if f == "recent_weight":
        cfg = c.o.ctx.base_cfg
        return tr("at.auto.w", y0=int(cfg["meta"]["ltm"]["year"]), y1=int(cfg["params"]["fade_to_terminal_by"]))
    return ""


def table(c: nav.Ctx, g: str) -> None:
    o, s = c.o, c.s
    fields = [f for f in V.TABLE_FIELDS[g] if M.applicable(o, f)]
    r = M.result(o, s, c.mode)
    p = M.practice()
    if g == "할인율":
        title, note = (
            tr("at.t.disc"),
            tr(
                "at.t.disc_note", w=F.p1(r.get("wacc"), 2), a=F.p1(p["full"]["wacc"]["q1"], 2), b=F.p1(p["full"]["wacc"]["q3"], 2)
            ),
        )
    elif g == "추정":
        title, note = tr("at.t.fc"), tr("at.t.fc_note", x=F.pp_en(F.p1(M.current_value(o, s, "scenario_width"), 2).replace("%", "%p")))
    else:
        title, note = tr("at.t.bridge"), tr("at.t.bridge_note")
    ui.h2(title, "", ui.esc(note))
    dl = V.deltas(o, s, c.mode, fields)
    hc = st.columns(WIDTHS)
    for col, h in zip(hc, [tr("at.h.item"), tr("at.h.applied"), tr("at.h.auto"), tr("at.h.practice"), tr("at.h.delta")]):
        col.markdown(
            f"<div class='wb-kpi-note' style='font-weight:500;border-bottom:1px solid {T['text']};padding-bottom:6px'>{h}</div>",
            unsafe_allow_html=True,
        )
    for f in fields:
        _row(c, f, dl.get(f) or {})
    if g == "할인율":
        with st.expander(tr("at.beta_x")):
            _beta(c)


def _row(c: nav.Ctx, f: str, d: dict) -> None:
    o, s = c.o, c.s
    st.session_state["_at_opened"] = o
    v = M.version(s)["v"]
    key = f"in_{f}_v{v}"
    cur = M.current_value(o, s, f)
    auto = M.auto_value(o, s, f)
    changed = f in M.version(s)["overrides"]
    cols = st.columns(WIDTHS, vertical_alignment="center")
    tipx = f"{G.tip(re.split(r'\s?\(', LABEL[f])[0]) or G.tip(f)} · {tr('at.allowed', x=FD.rng_text(f))}".strip(" ·")
    cols[0].markdown(
        f"<span class='wb-term' style='font-weight:500' title='{ui.attr(tipx)}'>{ui.esc(lab(f))}</span>", unsafe_allow_html=True
    )
    with cols[1]:
        if f == "rf_tenor":
            st.segmented_control(
                lab(f),
                [5, 10],
                default=int(cur),
                key=key,
                on_change=_apply,
                args=(c.sid, f, key),
                format_func=lambda y: tr("at.years", n=y),
                label_visibility="collapsed",
                required=True,
            )
        else:
            st.text_input(
                lab(f),
                value=FD.to_text(f, cur),
                key=key,
                on_change=_apply,
                args=(c.sid, f, key),
                label_visibility="collapsed",
                placeholder=tr("at.h.auto") if cur is None else None,
                help=tr("at.allowed", x=FD.rng_text(f)) + (tr("at.changed") if changed else ""),
            )
    if f == "rf_tenor":
        rates = o.ctx.c.rates
        at = f"{tr('at.years', n=int(auto))} ({F.p1(rates['KTB5Y' if int(auto) == 5 else 'KTB10Y'], 3)})"
    elif f.endswith("_mn"):
        at = F.amt_l(float(auto) / 100, mn=c.mn) if auto is not None else tr("at.book")
    else:
        at = _mx(M.spec.fmt(f, auto)) if auto is not None else tr("judge.tag.auto")
    atip = _auto_tip(c, f)
    cols[2].markdown(
        f"<div style='text-align:right;color:{T['text_sub']}' title='{ui.attr(atip)}'>{ui.esc(at)}</div>", unsafe_allow_html=True
    )
    ptxt, gap = _practice(c, f, cur if cur is not None else auto, M.result(o, s, c.mode))
    with cols[3]:
        st.markdown(
            f"<span class='{'wb-warn' if gap else 'wb-kpi-note'}' style='font-size:14px'>{ui.esc(ptxt)}</span>",
            unsafe_allow_html=True,
        )
        if f == "kd":
            rates = o.ctx.c.rates
            b1, b2 = st.columns(2)
            b1.button(
                tr("at.apply_x", x="BBB-"),
                key="kd_bbb",
                type="tertiary",
                on_click=_set,
                args=(c.sid, "kd", float(rates["CB3Y_BBBm"]), "BBB- 3년 회사채 금리"),
            )
            b2.button(
                tr("at.apply_x", x="AA-"),
                key="kd_aa",
                type="tertiary",
                on_click=_set,
                args=(c.sid, "kd", float(rates["CB3Y_AAm"]), "AA- 3년 회사채 금리"),
            )
        if f == "srp" and _srp_cite():
            st.button(
                tr("at.apply_cite", x=F.p1(_srp_cite(), 2)),
                key="srp_cite_btn",
                type="tertiary",
                on_click=_set,
                args=(c.sid, "srp", float(_srp_cite()), "한국공인회계사회 인용값(민감도)"),
            )
    if f == "rf_tenor" and d.get("step_label"):  # KVI2 R3-10: 「10년」 -> '10 y' on English screens
        import re as _re2

        m2 = _re2.search(r"(\d+)\s*년", str(d["step_label"]))
        if m2:
            d = {**d, "step_label": tr("at.years", n=int(m2.group(1)))}
    if f.endswith("_mn") and d.get("step_label"):  # KVI2 R3-10 (1-C 16): the step in the chosen unit (was 「+10억」 next to 백만원)
        import re as _re

        m_ = _re.search(r"([\d.]+)\s*억", str(d["step_label"]))
        if m_:
            d = {**d, "step_label": "+" + F.amt_l(float(m_.group(1)), mn=c.mn)}
    if d.get("error"):
        err = {"자동값 없음": "at.d.no_auto", "범위 밖": "at.d.oor"}.get(str(d["error"]))  # KVI2 R6-0F: English words
        dt = f"{_step(d.get('step_label', ''))} → {tr(err) if err else d['error']}"  # 「+1pp」 on English screens
    elif f == "scenario_width":
        dt = f"{_step(d.get('step_label', ''))} → {tr('at.no_base')}"
    else:
        dt = f"{_step(d.get('step_label', ''))} → {F.signed(d.get('delta'))}"
    cols[4].markdown(f"<div style='text-align:right'>{ui.esc(dt)}</div>", unsafe_allow_html=True)
    msg = st.session_state.get(f"msg_{f}")
    if msg and not msg[0]:
        st.markdown(
            f"<p class='wb-kpi-note wb-warn' role='alert'>{ui.esc(tr('at.refused', x=msg[1]))}</p>", unsafe_allow_html=True
        )
    elif msg and msg[1]:
        st.markdown(f"<p class='wb-kpi-note wb-warn'>{ui.esc(tr('at.note', x=msg[1]))}</p>", unsafe_allow_html=True)


def _beta(c: nav.Ctx) -> None:
    o, s = c.o, c.s
    b = M.beta_info(o, s, c.mode)
    src = {
        "peer": tr("at.b.peer"),
        "override": tr("at.b.override"),
        "public_few_peers": tr("at.b.few"),
        "market_1": tr("at.b.market"),
        "target_own": tr("at.b.own"),
    }.get(b["src"], b["src"])
    ui.cells(
        [
            {"k": lab("beta_u"), "v": F.beta(b["beta_u"]), "s": src},
            {
                "k": tr("at.b.reg"),
                "v": tr("at.b.reg_v", x=b["index"]),
                "s": tr("word.peer_n", n=b["n"] if b["n"] is not None else tr("at.hidden")),  # KVI2 W1
            },
            {
                "k": tr("at.b.r2"),
                "v": F.beta(b["r2_median"]) if b["r2_median"] is not None else tr("at.b.r2_cut"),
                "s": tr("at.b.r2_warn") if b["warn"] else tr("at.b.r2_ok"),
            },
            {
                "k": lab("de"),
                "v": _mx(F.times(b["de"], 3)),
                "s": tr("at.b.de_cut") if b.get("de_cut") else tr("at.b.de_own"),
            },
        ]
    )
    if b["warn"]:
        st.markdown(f"<p class='wb-kpi-note wb-warn'>{ui.esc(tr('at.b.warn'))}</p>", unsafe_allow_html=True)
    if c.mode == "pc":
        de = o.ctx.c.market["de_points"]
        if len(de):
            ui.tbl(
                [tr("at.b.c.date"), tr("at.b.c.debt"), tr("at.b.c.cap"), "D/E"],
                [
                    [str(r.date), F.amt(r.debt + r.lease), F.amt(r.mktcap), _mx(F.times(r.de, 3))]
                    for r in de.itertuples()
                ],
                tips=False,
            )
            st.markdown(f"<p class='wb-kpi-note'>{ui.esc(tr('at.b.cap_src'))}</p>", unsafe_allow_html=True)
    else:
        st.markdown(f"<p class='wb-kpi-note'>{ui.esc(tr('at.b.cap_hidden'))}</p>", unsafe_allow_html=True)


def band_label(label: str) -> str:
    """The P5-B band name of the data file ('1구간(1사분위 이하)'); in English 'Band 1' (KVI2 R3-3)."""
    import re

    from app.wb.i18n import lang

    if lang() == "en":
        m = re.match(r"\s*(\d+)", str(label))
        return tr("at.p.band", n=m.group(1)) if m else str(label)
    return tx.plain_words(tx.plain_label(label))


def band_range(label: str, lo: str, hi: str) -> str:
    """「1구간(1사분위 이하, 1.1%~9.5%)」 - the range inside the band's own brackets (KVI2 R3-10 1-C 17: two brackets)."""
    b = band_label(label)
    return f"{b[:-1]}, {lo}~{hi})" if b.endswith(")") else f"{b} ({lo}~{hi})"


def plan(c: nav.Ctx) -> None:
    pc = M.plan_check(c.o, c.s, c.mode)
    b = pc["band"]
    ui.h2(tr("at.p.title"), tr("at.p.sub"))
    if not b:
        st.markdown(f"<p class='wb-kpi-note'>{ui.esc(tr('at.p.na'))}</p>", unsafe_allow_html=True)
        return
    ui.cells(
        [
            {
                "k": tr("at.p.cagr"),
                "v": F.p1(pc["cagr"], 2),
                "s": band_range(b["label"], F.p1(b["cagr_lo"]), F.p1(b["cagr_hi"]))
                + ("" if b["inside"] else tr("at.p.outside")),
            },
            {"k": tr("at.p.h1"), "v": F.p1(b["h1_median"]), "s": tr("at.p.h1_s", n=int(b["h1_n"]))},
            {"k": tr("at.p.h2"), "v": F.p1(b["h2_median"]), "s": f"n {int(b['h2_n'])}"},
            {"k": tr("at.p.h3"), "v": F.p1(b["h3_median"]), "s": f"n {int(b['h3_n'])}"},
        ]
    )
