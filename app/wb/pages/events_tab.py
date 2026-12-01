"""공시·이벤트 tab (P7-U1, config/p7u.yaml events; KVI2 R3-4 v4 look): three sections - after the valuation date
(follow-up events), balance-sheet date -> valuation date, before the balance-sheet date (reference). Rows: filing date ·
title (tooltip) · kind · value-impact tag (button to the tab it touches) · review [반영 · 주석 · 해당 없음] (periodic
reports fixed) · DART original ↗. Four counts and three filters on top. Review marks are recorded in the session (no
value is recalculated: a person adjusts the assumptions or the bridge).

R3-4 (config/r3_4.yaml item 1): one v4 card - head (title 13/700 + grey sub + the filter segment at the right), the four
grey count cells (counts in the v4 hold / pass colours), a table head line (12 px grey), each section as a small grey
section title with a rule, rows separated by thin lines, an empty section / filtered-out state in the spec 5.4 form
(short title. + one line + one action). Section labels, kinds, tag names / tips, fixed review texts, lookup statuses and
DART titles are engine / config texts and stay Korean (R4); the page's own words are keys ev.*."""

from __future__ import annotations

import streamlit as st

from app.wb import components as ui
from app.wb import fmt as F
from app.wb import kit, nav
from app.wb import model as M
from app.wb import tokens as K
from app.wb.i18n import lang, t
from src.workbench import events as E

V4 = K.V4
MARK_BTN = [("adj", "반영"), ("note", "주석"), ("na", "해당 없음")]  # labels shown by keys ev.mark.<id>
COLS = [1.1, 3.8, 0.7, 1.3, 3.0, 0.4]
HEADS = ["ev.col.date", "ev.col.title", "ev.col.kind", "ev.col.tag", "ev.col.review", "ev.col.link"]


def render(c: nav.Ctx) -> None:
    st.markdown(f"<style>{css()}</style>", unsafe_allow_html=True)
    with ui.card("events"):
        body(c)


def _review(sid: str, rcept: str, mark: str, cfg_path: str) -> None:
    s = M.load(sid)
    cfg = M._load_yaml(cfg_path)
    cur = ((s.get("events_review") or {}).get(rcept) or {}).get("mark", "")
    with M.LOCK:
        E.review(s, rcept, "" if cur == mark else mark, cfg=cfg)


def _lookup(sid: str, cfg_path: str) -> None:
    s = M.load(sid)
    with M.LOCK:
        E.lookup(s, M._load_yaml(cfg_path))


def _all() -> None:
    """Empty-state action: show every row again (the filter back to 전체)."""
    st.session_state["ev_filter"] = "all"


# KVI2 R3-10: the engine's Korean words of the table (config/p7u.yaml events) by key - Korean unchanged, English added
KIND_KEY = {"정기": "periodic", "지분": "stake", "주요": "major", "발행": "issue", "공정": "fair", "기타": "other"}
TAG_KEY = {"주식수": "shares", "순차입금": "netdebt", "우발": "contingent", "구조": "structure", "추정": "forecast"}


def kind_word(k: str) -> str:
    return t(f"ev.kind.{KIND_KEY[k]}") if k in KIND_KEY else k


def tag_word(tg: str) -> str:
    return t(f"ev.tagn.{TAG_KEY[tg]}") if tg in TAG_KEY else tg


def tag_tip(tg: str) -> str:
    return t(f"ev.tagt.{TAG_KEY[tg]}") if tg in TAG_KEY else E.tag_tip(tg)


def fixed_word(x: str) -> str:
    return {"반영 · 재무 탭": t("ev.fixed.used"), "참고": t("ev.fixed.ref")}.get(x, x)


def _sec_label(c: nav.Ctx, sec: dict) -> str:
    """Section title: the config label (Korean, as before); in English the same sentence by key."""
    if lang() == "ko":
        return sec["label"]
    meta = c.o.cfg.get("meta") or {}
    return t(f"ev.sec.{sec['id']}", as_of=meta.get("as_of", ""), bs_date=meta.get("bs_date", ""))


def _count(n: int) -> str:
    return t("ev.n", n=n)


def body(c: nav.Ctx) -> None:
    o, s = c.o, c.s
    ev = E.rows(o.cfg, s)
    st_ = ev["stats"]
    a, b = st.columns([3, 2], vertical_alignment="center")
    a.markdown(
        f"<p class='wb-h2'>{kit.esc(t('ev.title'))}<span class='wb-h2-sub'>{kit.esc(t('ev.sub'))}</span></p>",
        unsafe_allow_html=True,
    )
    with b:
        names = {"all": t("ev.f.all"), "impact": t("ev.f.impact"), "todo": t("ev.f.todo", n=st_["to_review"])}
        flt = st.segmented_control(
            t("ev.f.label"),
            ["all", "impact", "todo"],
            default="all",
            format_func=names.get,
            key="ev_filter",
            label_visibility="collapsed",
            required=True,
        )
    lk = ev["sections"][0]["lookup"] or {}
    after_txt = (
        t("ev.after.before")
        if not lk.get("at")
        else (
            _count(st_["after"])
            if str(lk.get("status")).startswith("조회됨") or lk.get("status") == "기준일 뒤 기간 없음"
            else t("ev.after.failed")
        )
    )
    if c.mode == "public" or c.public:
        after_txt = t("ev.after.snapshot")

    def tone(n: int) -> str:
        return f"<span class='kv-evn {'w' if n else 'ok'}'>{kit.esc(_count(n))}</span>"

    ui.cells(
        [
            {"k": t("ev.k.bs_to_asof"), "v": _count(st_["bs_to_asof"])},
            {"k": t("ev.k.tagged"), "v": tone(st_["tagged"]), "html": True},
            {"k": t("ev.k.to_review"), "v": tone(st_["to_review"]), "html": True},
            {"k": t("ev.k.after"), "v": after_txt},
        ]
    )
    with st.container(key="evtable"):
        hc = st.columns(COLS)
        for col, h in zip(hc, HEADS):
            lab = kit.esc(t(h))
            if h == "ev.col.review":  # KVI2 R3-9 (item 24): what 반영 / 주석 / 해당 없음 mean
                lab = kit.tip_wrap(lab, t("ev.col.review_tip"))
            col.markdown(f"<div class='kv-evh'>{lab}</div>", unsafe_allow_html=True)
        shown = 0
        for sec in ev["sections"]:
            rows = sec["rows"]
            if flt == "impact":
                rows = [r for r in rows if r["tags"]]
            elif flt == "todo":
                rows = [r for r in rows if r["review"] and not r["mark"]]
            if flt != "all" and not rows and sec["id"] != "after_asof":  # KVI2 R3-10 (1-C 41): no empty head under a filter
                continue
            st.markdown(
                f"<div class='wb-evdiv kv-evsec'><span>{kit.esc(_sec_label(c, sec))}</span><span></span></div>",
                unsafe_allow_html=True,
            )
            if sec["id"] == "after_asof":
                _after_controls(c, sec)
            for r in rows:
                _row(c, r)
                shown += 1
            if not sec["rows"]:
                _sec_empty(c, sec)
    if shown == 0 and flt != "all":
        st.markdown(
            f"<div class='kv-evempty kv-root' role='status'><b>{kit.esc(t('ev.empty.filter.title'))}</b>"
            f"<span>{kit.esc(t('ev.empty.filter.desc'))}</span></div>",
            unsafe_allow_html=True,
        )
        st.button(t("ev.empty.filter.action"), key="ev_filter_all", on_click=_all, type="tertiary")
    # KVI2 R3-10 (1-C 76): a plain text legend (the chips looked pressable), words in the page language
    legend = " · ".join(f"<span class='kv-evlg' title='{ui.attr(tag_tip(x['name']))}'>{ui.esc(tag_word(x['name']))}</span>" for x in E.rules()["tags"])
    st.markdown(
        f"<div class='wb-subrow kv-evlegend'>{kit.esc(t('ev.legend'))} {legend}<span style='margin-left:auto'>{kit.esc(t('ev.legend_note'))}</span></div>",
        unsafe_allow_html=True,
    )


def _sec_empty(c: nav.Ctx, sec: dict) -> None:
    """A section without filings: short title + one line (spec 5.4). The action of the after-date section is the [조회]
    button drawn right above it (PC); the other sections have nothing to do."""
    sid = sec["id"]
    title = t("ev.empty.sec.title")
    if sid == "after_asof":
        pub = c.mode == "public" or c.public
        desc = "ev.empty.after.public" if pub else "ev.empty.after.pc"
        if pub:  # KVI2 R3-9 (item 15): 「이 구간에 공시가 없습니다」 was not true - the public version never loads them
            title = t("ev.empty.after.public_title", d=c.o.cfg["meta"]["as_of"] if c.o else M.AS_OF)
    else:
        desc = f"ev.empty.{sid}"
    st.markdown(
        f"<div class='kv-evempty kv-root'><b>{kit.esc(title)}</b><span>{kit.esc(t(desc))}</span></div>",
        unsafe_allow_html=True,
    )


def _after_controls(c: nav.Ctx, sec: dict) -> None:
    lk = sec.get("lookup") or {}
    if c.mode == "public" or c.public:
        st.markdown(f"<p class='wb-kpi-note'>{kit.esc(t('ev.lookup.public'))}</p>", unsafe_allow_html=True)
        return
    a, b = st.columns([5, 1.2], vertical_alignment="center")
    if lk.get("at"):
        a.markdown(
            f"<p class='wb-kpi-note'>{ui.esc(lk['bgn'])}~{ui.esc(lk['end'])} · {ui.esc(lk['status'])} · "
            f"{kit.esc(t('ev.lookup.at'))} {ui.esc(F.kst(lk['at']) or str(lk['at']).replace('T', ' '))}</p>",  # KVI2 R3-9: KST
            unsafe_allow_html=True,
        )
    else:
        a.markdown(f"<p class='wb-kpi-note'>{kit.esc(t('ev.lookup.hint'))}</p>", unsafe_allow_html=True)
    b.button(
        t("ev.lookup.btn"),
        key="ev_lookup",
        on_click=_lookup,
        args=(c.sid, c.o.cfg_path),
        help=t("ev.lookup.help"),
        width="stretch",
    )


def _row(c: nav.Ctx, r: dict) -> None:
    cols = st.columns(COLS, vertical_alignment="center")
    cols[0].markdown(f"<span class='kv-evc'>{r['date']}</span>", unsafe_allow_html=True)
    orig = t("ev.orig_tip") if lang() == "en" else ""  # filing titles stay as filed (original Korean text)
    cols[1].markdown(
        # KVI2 R6-0F: English screens - the filing title is quoted filing text (Korean, marked in the tooltip)
        f"<span class='kv-evc'{' data-kv-ko' if orig else ''} title='{ui.attr(orig + r['title'])}'>{ui.esc(r['title'][:44])}</span>",
        unsafe_allow_html=True
    )
    cols[2].markdown(f"<span class='kv-evc kv-evk'>{ui.esc(kind_word(r['kind']))}</span>", unsafe_allow_html=True)
    with cols[3]:
        if r["tags"]:
            tg = r["tags"][0]
            tab = E.tag_tab(tg)
            st.button(
                tag_word(tg) + (f" +{len(r['tags']) - 1}" if len(r["tags"]) > 1 else ""),
                key=f"evtag_{r['rcept_no']}",
                type="tertiary",
                help=tag_tip(tg) + (" · " + " · ".join(tag_word(x) for x in r["tags"][1:]) if len(r["tags"]) > 1 else "") + t("ev.tag.to_tab"),
                on_click=nav.go,
                args=(tab or "summary",),
            )
        elif r["periodic"]:
            st.markdown(f"{ui.badge(t('ev.tag.periodic'), 'tag')}", unsafe_allow_html=True)
        else:
            st.markdown("<span class='kv-evk'>—</span>", unsafe_allow_html=True)
    with cols[4]:
        if r["review"]:
            bc = st.columns(3)
            for i, (m, _lab) in enumerate(MARK_BTN):
                bc[i].button(
                    t(f"ev.mark.{m}"),
                    key=f"evm_{r['rcept_no']}_{m}",
                    type="primary" if r["mark"] == m else "secondary",
                    on_click=_review,
                    args=(c.sid, r["rcept_no"], m, c.o.cfg_path),
                    width="stretch",
                )
        else:
            st.markdown(f"<span class='kv-evk'>{ui.esc(fixed_word(r['fixed']))}</span>", unsafe_allow_html=True)
    cols[5].markdown(
        f"<a class='kv-evlink' href='{r['href']}' target='_blank' rel='noopener' title='rcept_no {r['rcept_no']}' "
        f"aria-label='{ui.attr(t('ev.link.sr'))}'>↗</a>",
        unsafe_allow_html=True,
    )


def css() -> str:
    v, r = V4, K.V4_RADIUS
    rowline = f"border-bottom: 1px solid {v['card_line_in']};"
    return f"""
.kv-evn.w {{ color: {v["hold"]}; }}
.kv-evn.ok {{ color: {v["pass"]}; }}
.kv-evh {{ font-size: 12px; font-weight: 500; color: {v["text_2"]}; white-space: nowrap; }}
.st-key-evtable {{ gap: 4px; }}
.st-key-evtable > div > [data-testid="stHorizontalBlock"] {{ {rowline} padding: 2px 0; }}
.st-key-evtable > div:first-child > [data-testid="stHorizontalBlock"] {{ border-bottom: 1px solid {v["card_line"]}; padding-bottom: 4px; }}
.kv-evc {{ font-size: 13px; color: {v["text"]}; }}
.kv-evk {{ font-size: 12px; color: {v["text_2"]}; }}
.kv-evsec {{ display: flex; align-items: center; gap: 10px; margin: 10px 0 2px; }}
.kv-evsec > span:first-child {{ font-size: 12px; font-weight: 700; color: {v["text_2"]}; white-space: nowrap; }}
.kv-evsec > span:last-child {{ flex: 1 1 auto; border-top: 1px dashed {v["card_line"]}; }}
.kv-evempty {{ display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 10px; padding: 8px 10px; border-radius: {r["control"]}px;
  background: {v["bg"]}; }}
.kv-evempty b {{ font-size: 13px; font-weight: 700; color: {v["text"]}; }}
.kv-evempty span {{ font-size: 12px; color: {v["text_2"]}; }}
.stApp a.kv-evlink {{ font-size: 15px; text-decoration: none; }}
.kv-evlegend {{ font-size: 12px; color: {v["text_2"]}; flex-wrap: wrap; gap: 4px 6px; }}
.kv-evlegend .wb-chip {{ font-size: 12px; padding: 2px 8px; border-radius: {r["chip"]}px; background: {v["bg"]}; color: {v["text_2"]};
  border: 1px solid {v["card_line_in"]}; }}
.st-key-evtable [data-testid="stButton"] button {{ min-height: 30px; }}
.st-key-evtable [data-testid="stButton"] button p {{ font-size: 12px; white-space: nowrap; }}
"""
