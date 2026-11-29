"""세션 관리 (left menu 세션, P7-U1; KVI2 R3-4 v4 look): every saved session (open / clone / delete with two
confirmations) and the session file download / upload (public deployment: the browser workspace is deleted after 6 hours
or on refresh).

R3-4 (config/r3_4.yaml item 1): a page without an open company, drawn inside the 'wpage' container - v4 page head
(title 18/700 + one grey line), then two columns at 1101 px and wider (stacked below): the 모든 세션 card (one row per
session: name 13/700 + code · #no · 기준일, the version, a status chip (확정 ✓ / 확정 뒤 수정 ‖ / 초안), the pending badge,
the last change, 열기 · 복제 · 삭제) and, following the scroll, the 세션 저장 · 불러오기 card (public_ui.session_files, the
shared part unchanged). No sessions yet: the spec 5.4 empty state (short title. + one line + 「회사 목록 →」). The delete
flow (two confirmations) and every key / callback are today's; the words are keys sess.*."""

from __future__ import annotations

import streamlit as st

from app.wb import components as ui
from app.wb import kit, nav
from app.wb import model as M
from app.wb import tokens as K
from app.wb.i18n import t

V4 = K.V4
STATUS = {"확정": ("pass", "sess.st.confirmed"), "확정 뒤 수정": ("hold", "sess.st.changed"), "초안": ("", "sess.st.draft")}


def render(c: nav.Ctx) -> None:
    from app.wb import workhead as W

    rows = M.sessions()
    st.markdown(f"<style>{css()}</style>", unsafe_allow_html=True)
    W.page_head(t("sess.title"), t("sess.sub"))
    with st.container(key="wsrow_sess"):
        a, b = st.columns([1.7, 1], gap="medium")
        with a, ui.card("sessions"):
            session_list(c, rows)
        with b, ui.card("session_files"):
            ui.h2(t("sess.files"), t("sess.files_sub"))
            from app.wb import public_ui

            public_ui.session_files(c)


def _status(r: dict) -> str:
    kind, key = STATUS.get(r["status"], ("", ""))
    word = t(key) if key else r["status"]
    if kind:
        return kit.chip(kind, word)
    return f"<span class='kv-sdraft'>{kit.esc(word)}</span>"


def session_list(c: nav.Ctx, rows: list[dict]) -> None:
    ui.h2(t("sess.all"), t("sess.n", n=len(rows)), kit.esc(t("sess.all_note")))
    if not rows:
        st.markdown(
            f"<div class='kv-sempty kv-root' role='status'><b>{kit.esc(t('sess.empty.title'))}</b>"
            f"<span>{kit.esc(t('sess.empty.desc'))}</span></div>",
            unsafe_allow_html=True,
        )
        st.button(t("sess.empty.action"), key="sess_to_home", type="tertiary", on_click=nav.go, args=("start", None, None, False))
    show = rows if st.session_state.get("sess_all") else rows[:20]
    for r in show:
        sid = r["sid"]
        with st.container(key=f"srow_{sid}"):
            a, b, cc, dd = st.columns([4, 3, 1.1, 1.8], vertical_alignment="center")
            a.markdown(
                f"<div class='kv-sname'><b>{ui.esc(r['name'])}</b><span>{r['code']} · #{sid[-3:]} · "
                f"{kit.esc(t('sess.asof'))} {r['as_of']}</span></div>",
                unsafe_allow_html=True,
            )
            pend = r["pending"]
            badge = f"<span class='kv-badge {'kv-warn' if pend else 'kv-ok'}'>{kit.esc(t('sess.pending', n=pend))}</span>"
            auto = t("sess.auto_hold") if r["auto"] == "자동 결과 보류" else ""
            b.markdown(
                f"<div class='kv-sstat'><span class='kv-ver'>v{r['version']}</span>{_status(r)}{badge}"
                f"<span class='kv-smod'>{r['modified']}{(' · ' + kit.esc(auto)) if auto else ''}</span></div>",
                unsafe_allow_html=True,
            )
            cc.button(t("sess.open"), key=f"open_{sid}", on_click=nav.go, args=("summary", sid, c.mode), width="stretch")
            with dd:
                x1, x2 = st.columns(2)
                x1.button(t("sess.clone"), key=f"clone_{sid}", on_click=_clone, args=(sid,), width="stretch")
                x2.button(t("sess.del"), key=f"del_{sid}", on_click=_del_step, args=(sid, 1), width="stretch")
            step = st.session_state.get(f"delstep_{sid}", 0)
            if step == 1:
                st.warning(t("sess.del.ask1", name=r["name"], n=sid[-3:]))
                st.button(t("sess.del.btn1"), key=f"del1_{sid}", on_click=_del_step, args=(sid, 2))
            elif step == 2:
                st.error(t("sess.del.ask2"))
                y1, y2 = st.columns(2)
                y1.button(t("sess.del.btn2"), key=f"del2_{sid}", on_click=_del_do, args=(sid,), type="primary")
                y2.button(t("sess.del.cancel"), key=f"delx_{sid}", on_click=_del_step, args=(sid, 0))
    if len(rows) > 20:
        st.toggle(t("sess.show_all"), key="sess_all")
    msg = st.session_state.pop("sess_msg", None)
    if msg:
        st.success(msg)


def _clone(sid: str) -> None:
    s2 = M.S.clone(sid)
    st.session_state["sess_msg"] = t("sess.cloned", n=s2["session_id"][-3:])


def _del_step(sid: str, n: int) -> None:
    st.session_state[f"delstep_{sid}"] = n


def _del_do(sid: str) -> None:
    M.S.delete(sid)
    st.session_state[f"delstep_{sid}"] = 0
    st.session_state["sess_msg"] = t("sess.deleted", n=sid[-3:])
    if st.query_params.get("sid") == sid:
        st.query_params.pop("sid", None)


def css() -> str:
    v, r = V4, K.V4_RADIUS
    return f"""
[class*="st-key-srow_"] {{ border-bottom: 1px solid {v["card_line_in"]}; padding: 4px 0 6px; gap: 6px; }}
.kv-sname {{ display: flex; flex-direction: column; gap: 1px; min-width: 0; }}
.kv-sname b {{ font-size: 13px; font-weight: 700; color: {v["text"]}; }}
.kv-sname span {{ font-size: 12px; color: {v["text_2"]}; }}
.kv-sstat {{ display: flex; flex-wrap: wrap; align-items: center; gap: 4px 8px; font-size: 12px; }}
.kv-sstat .kv-ver {{ padding: 1px 8px; }}
.kv-sstat .kv-badge.kv-ok {{ background: {v["bg"]}; color: {v["pass"]}; }}
.kv-sdraft {{ font-size: 12px; font-weight: 700; color: {v["text_2"]}; }}
.kv-smod {{ font-size: 12px; color: {v["text_2"]}; white-space: nowrap; }}
.kv-sempty {{ display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 10px; padding: 8px 10px; border-radius: {r["control"]}px; background: {v["bg"]}; }}
.kv-sempty b {{ font-size: 13px; font-weight: 700; color: {v["text"]}; }}
.kv-sempty span {{ font-size: 12px; color: {v["text_2"]}; }}
[class*="st-key-srow_"] [data-testid="stButton"] button {{ min-height: 32px; }}
[class*="st-key-srow_"] [data-testid="stButton"] button p {{ font-size: 13px; white-space: nowrap; }}
@media (min-width: 1101px) {{
  .st-key-wsrow_sess > div > div[data-testid="stHorizontalBlock"] {{ align-items: flex-start; }}
  .st-key-wsrow_sess > div > div > div[data-testid="stColumn"]:last-child > div[data-testid="stVerticalBlock"] {{ position: sticky; top: 16px; }}
}}
@media (max-width: 1100px) {{
  .st-key-wsrow_sess > div > div[data-testid="stHorizontalBlock"] {{ flex-wrap: wrap !important; }}
  .st-key-wsrow_sess > div > div > div[data-testid="stColumn"] {{ flex: 1 1 100% !important; min-width: 100% !important; width: 100% !important; }}
}}
"""
