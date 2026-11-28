"""The work screen body shared by the PC entry (app/Workbench.py) and the public deployment (app/Home.py, P7-C3).

KVI2 R3-1 structure (config/r3_1.yaml): the left menu on every page but the hidden kit page (app/wb/rail.py: companies,
sessions, the open company's seven tabs and 변경 이력, reference data, documents, unit / language / mode), the home =
the company list (app/wb/pages/home.py), and for an open company the top row (version, 확정 · 내보내기) + sub row, the KPI
band and the selected tab (only that tab is drawn), the overlays 이력 / 확정 · 내보내기 / 세션 관리.

run(public=False)   PC: PC / public modes, DB market data (P7-C2)
run(public=True)    public deployment: public mode only, the public snapshot (no DB), a workspace per browser session
"""

from __future__ import annotations

import streamlit as st

from app.wb import components as ui
from app.wb import model as M
from app.wb import nav, shell, style


def _pages() -> dict:
    from app.wb.pages import (
        assume_tab,
        dcf_tab,
        events_tab,
        export,
        fin_tab,
        history,
        premium_tab,
        ref,
        rel_tab,
        sessions,
        summary,
    )

    return {
        "summary": summary.page,
        "assume": assume_tab.render,
        "dcf": dcf_tab.render,
        "rel": rel_tab.render,
        "premium": premium_tab.render,
        "fin": fin_tab.render,
        "events": events_tab.render,
        "history": history.render,
        "export": export.render,
        "sessions": sessions.render,
        **{pid: ref.render for pid, _ in nav.REFS},
    }


def run(public: bool = False) -> None:
    if public:
        from app.wb import public_ui

        public_ui.begin()  # workspace of this browser session, cleanup, hidden diagnostics
        if public_ui.diag_requested():
            public_ui.diag()
            return
    st.session_state["_run_no"] = st.session_state.get("_run_no", 0) + 1  # P7-U2F: one-per-run notices
    st.session_state["_copy_n"] = 0  # P7-U3: copy-button keys count from 0 in every run (stable keys)
    c = nav.state(public)
    if c.page == "kit":  # KVI2 R2: the hidden parts sample page (no session, no menu)
        from app.wb.pages import kit

        kit.render(c)
        return
    if c.page == "changelog":  # KVI2 R2 page of the v4 parts; R3-1: with the left menu (문서)
        from app.wb import rail
        from app.wb.pages import changelog

        slot = rail.head(c)
        changelog.render(c)
        rail.fill(c, slot)
        return
    is_ref = c.page.startswith("ref_")
    style.inject("ref" if is_ref else "work")
    if not is_ref:
        from app.wb import client

        client.inject()  # P7-U2: fixed KPI bar, shortcuts, close warning (one script in the app document)
    ph = None
    if c.sid and c.page in ("summary", "result", "assume", "export"):  # KVI2 R3-2 / R3-3: skeleton while the session opens
        from app.wb.pages import summary

        ph = st.empty()
        ph.markdown(summary.skeleton(1, c.page), unsafe_allow_html=True)
    if c.sid:
        try:
            nav.open_session(c)
        except Exception as e:  # noqa: BLE001 - the page says why instead of a stack trace
            from app.wb.model import PublicDataUnavailable

            if isinstance(e, PublicDataUnavailable):
                st.info(f"이 기능은 PC 모드 또는 사용자 입력이 필요합니다. ({e})")
            else:
                ui._log("open_session", e)
                st.error(f"세션을 열지 못했습니다(실패). 사유: {type(e).__name__}: {e}")
            c.s, c.o = None, None
    from app.wb import rail

    # KVI2 R3-1: the menu's CSS and the narrow-screen top bar's place first, the page, then the menu items. Streamlit
    # sends elements in script order, so drawing the ~25 menu widgets first delayed the page itself (first screen
    # +0.26 s in the browser, config/r3_1.yaml fixes F1).
    slot = rail.head(c)
    _body(c, ph)
    rail.fill(c, slot)


def _body(c: nav.Ctx, ph=None) -> None:
    if c.page == "calc":
        from app.wb import public_ui

        public_ui.calculator(c.mode)
        return
    if c.page.startswith("ref_"):
        _pages()[c.page](c)
        return
    if c.page == "sessions":
        _pages()["sessions"](c)
        ui.footer(c.mode, M.AS_OF)
        return
    if c.o is None:
        if ph is not None:
            ph.empty()
        from app.wb.pages import home

        home.render(c)  # KVI2 R3-1: the home is the company list
        ui.footer(c.mode, M.AS_OF)
        return
    if (c.page if c.page in _pages() else "summary") == "summary":  # KVI2 R3-2: the v4 summary / hold screen
        from app.wb.pages import summary

        shell.toast(c)
        summary.page(c, ph)
        ui.footer(c.mode, M.AS_OF)
        return
    if c.page in V4_PAGES:  # KVI2 R3-3: 가정·판단 and 확정 · 내보내기 in the v4 look (no old top row / KPI band)
        shell.toast(c)
        v4_page(c, ph)
        ui.footer(c.mode, M.AS_OF)
        return
    st.session_state["_price_at"] = "kpi"
    shell.top(c)
    shell.toast(c)
    shell.kpi_band(c)
    shell.tabs(c)
    bar = c.page in shell.BAR_TABS
    if bar:
        shell.mini_bar(c)
    from app.wb import client

    client.state(c.page, bar, shell.dirty(c.s), c.mode == "public")
    page = c.page if c.page in _pages() else "summary"
    st_ = M.status(c.o, c.s)
    if st_["hold"] and st_["label"] != "확정" and page in nav.TAB_IDS and page != "summary":
        st.markdown(
            "<div class='wb-band-top'>평가 보류 — 아래 숫자는 보류 전 계산값(대표값 아님). 확인 뒤 확정하면 확정값이 대표값</div>",
            unsafe_allow_html=True,
        )
    with ui.card(f"tab_{page}", plain=True):
        _pages()[page](c)
    if page != "assume":
        from app.wb import values as V

        V.warm_deltas(c.o, c.s, c.mode)  # P7-U2: the 가정·판단 tab's Δ column, ready before it is opened
    ui.footer(c.mode, M.AS_OF)


V4_PAGES = ("assume", "export")


def v4_page(c: nav.Ctx, ph=None) -> None:
    """A v4 page other than the summary: the page draws its own head; the hidden old tab row (1~7 keys), the hold notice
    on the 가정·판단 tab, a screen-level error card if the page fails (spec 5.4)."""
    from streamlit.runtime.scriptrunner_utils.exceptions import RerunException, StopException

    from app.wb import client
    from app.wb.pages import summary

    st.session_state["_price_at"] = "top"
    if ph is None:
        ph = st.empty()
    ph.markdown(summary.skeleton(2, c.page), unsafe_allow_html=True)
    try:
        if st.session_state.get("wb_inject") == c.page:  # test hook (as components.card)
            raise RuntimeError("시험용 예외 주입")
        st_ = M.status(c.o, c.s)
        ph.empty()
        if c.page == "assume" and st_["hold"] and st_["label"] != "확정":
            from app.wb.i18n import t

            st.markdown(f"<div class='wb-band-top'>{ui.esc(t('judge.hold_band'))}</div>", unsafe_allow_html=True)
        _pages()[c.page](c)
        shell.tabs(c, scen_row=False)
        client.state(c.page, False, shell.dirty(c.s), c.mode == "public")
    except (RerunException, StopException):
        raise
    except Exception as e:  # noqa: BLE001 - the screen says why; the menu and the other tabs go on
        ph.empty()
        summary.error_card(e)
