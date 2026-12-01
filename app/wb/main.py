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
from app.wb import nav, shell, style, tabtitle
from app.wb.i18n import t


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
    """One run of the app; at the end the address mark is written again (KVI2 R3-10F item 1: client.url_mark)."""
    from app.wb import client

    _run(public)
    client.url_mark()


def _run(public: bool = False) -> None:
    if public:
        from app.wb import public_ui

        public_ui.begin()  # workspace of this browser session, cleanup, hidden diagnostics
        if public_ui.diag_requested():
            public_ui.diag()
            return
    st.session_state["_run_no"] = st.session_state.get("_run_no", 0) + 1  # P7-U2F: one-per-run notices
    st.session_state["_copy_n"] = 0  # P7-U3: copy-button keys count from 0 in every run (stable keys)
    c = nav.state(public)
    from app.wb import client

    if c.page == "landing":  # KVI2 R3-6: the landing page - its own top bar, no left menu, no company table (light)
        from app.wb.pages import landing

        landing.render(c)
        client.inject()  # KVI2 R3-9: 「/」 focuses the landing search here too
        return
    if c.page == "kit":  # KVI2 R2: the hidden parts sample page (no session, no menu)
        from app.wb.pages import kit

        kit.render(c)
        return
    if c.page == "changelog":  # KVI2 R2 page of the v4 parts; R3-1: with the left menu (문서)
        from app.wb import rail
        from app.wb.pages import changelog

        if c.sid:  # KVI2 R3-10: the open company's menu block here too (as on the other document pages)
            try:
                nav.open_session(c)
            except Exception:  # noqa: BLE001 - the page needs no session
                c.s, c.o = None, None
        tabtitle.apply(c)
        slot = rail.head(c)
        client.inject()  # KVI2 R3-9: 「/」 and the keys on every screen with the menu
        changelog.render(c)
        rail.fill(c, slot)
        return
    style.inject("work")  # KVI2 R3-4: reference / document pages in the v4 frame too (the old "ref" sheet: white page, 1080 px)
    # P7-U2: fixed KPI bar, shortcuts, close warning (one script in the app document); KVI2 R3-9 also on the reference
    # and document pages (「/」 everywhere, the scroll to the 한계점 section)
    client.inject()
    ph = None
    if c.sid and c.page in ("summary", "result", "assume", "export", *TAB_V4):  # KVI2 R3-2~R3-4: skeleton while opening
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
    tabtitle.apply(c)  # KVI2 R3-7: the browser tab says what this screen shows (after the session is open: company name)
    from app.wb import rail

    new = st.session_state.pop("_new_session", None)
    if new:  # KVI2 R3-9 (item 6): 「새 세션으로 시작」 - the only way to a second session of the same company
        shell.open_company(new, c.mode, new=True)
    shell.opened_toast()  # 「유니셈을 열었습니다」 after an open (KVI2 R3-9 items 8 · 32)
    if (
        c.public and c.s and M.version(c.s)["v"] >= 1 and not st.session_state.get("_life_told")
        and not st.session_state.get(f"_life_seen_{c.sid}") and not c.s.get("loaded_from")
    ):
        # KVI2 R3-9 (item 28): the first saved change in this browser - where the work lives and how long (once)
        st.session_state["_life_told"] = True
        st.toast(t("sum.life_toast"), duration="long")

    # KVI2 R3-1: the menu's CSS and the narrow-screen top bar's place first, the page, then the menu items. Streamlit
    # sends elements in script order, so drawing the ~25 menu widgets first delayed the page itself (first screen
    # +0.26 s in the browser, config/r3_1.yaml fixes F1).
    slot = rail.head(c)
    _body(c, ph)
    rail.fill(c, slot)


def _body(c: nav.Ctx, ph=None) -> None:
    if c.page == "calc":
        from app.wb import public_ui
        from app.wb import workhead as W
        from app.wb.pages import summary

        st.markdown(f"<style>{W.css()}{summary.css()}{tab_css()}</style>", unsafe_allow_html=True)
        with st.container(key="wpage"):
            public_ui.calculator(c.mode)
        return
    if c.page.startswith("ref_") or c.page == "sessions":  # KVI2 R3-4: v4 page head + cards (container 'wpage')
        from app.wb import workhead as W
        from app.wb.pages import summary

        st.markdown(f"<style>{W.css()}{summary.css()}{tab_css()}</style>", unsafe_allow_html=True)
        with st.container(key="wpage"):
            _pages()[c.page](c)
        if c.page == "sessions":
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
    # KVI2 R3-3 / R3-4: every other open-company page in the v4 look - 가정·판단 and 확정 · 내보내기 draw their own head,
    # the other tabs and 변경 이력 the shared v4 head (no old top row / KPI band any more, config/r3_4.yaml item 1)
    shell.toast(c)
    v4_page(c, ph)
    ui.footer(c.mode, M.AS_OF)


V4_PAGES = ("assume", "export")  # pages that draw their own head
TAB_V4 = ("dcf", "rel", "premium", "fin", "events", "history")  # KVI2 R3-4: the shared v4 head (workhead.top)


def v4_page(c: nav.Ctx, ph=None) -> None:
    """A v4 page other than the summary: its head (the page's own, or the shared one for TAB_V4), the hidden old tab row
    (1~7 keys), the hold notice, the fixed scroll bar on the tabs of config/p7u2.yaml, a screen-level error card if the
    page fails (spec 5.4)."""
    from streamlit.runtime.scriptrunner_utils.exceptions import RerunException, StopException

    from app.wb import client
    from app.wb import workhead as W
    from app.wb.i18n import t
    from app.wb.pages import summary

    st.session_state["_price_at"] = "top"
    page = c.page if c.page in _pages() else "summary"
    if ph is None:
        ph = st.empty()
    ph.markdown(summary.skeleton(2, page), unsafe_allow_html=True)
    try:
        if st.session_state.get("wb_inject") == page:  # test hook (as components.card)
            raise RuntimeError("시험용 예외 주입")
        st_ = M.status(c.o, c.s)
        held = st_["hold"] and st_["label"] != "확정"
        if page in TAB_V4:
            st.markdown(f"<style>{W.css()}{summary.css()}{tab_css()}</style>", unsafe_allow_html=True)
            d = W.data(c)
            ph.empty()
            with st.container(key="wtab"):
                W.top(c, hold=held, page=page)
                if held and st_.get("input") and page in ("dcf", "fin"):
                    W.input_band(c)  # KVI2 R6-0: an input-data hold - the detail numbers may be wrong (they stay visible)
                elif held:
                    st.markdown(f"<div class='kv-tabhold kv-root'>{ui.esc(t('tab.hold_band'))}</div>", unsafe_allow_html=True)
                # the old tab wrapper's boundary (components.card): a missing public input (NeedInput, e.g. a listed
                # associate's close) or a public-data gap shows its note instead of the screen error card
                with ui.card(f"tab_{page}", plain=True):
                    _pages()[page](c)
            W.mini(c, d)
            from app.wb import values as V

            V.warm_deltas(c.o, c.s, c.mode)  # P7-U2: the 가정·판단 tab's Δ column, ready before it is opened (off in public)
        else:
            ph.empty()
            if page == "assume":  # KVI2 R3-10 (1-B 7): the shared head + hold notice are drawn by the tab (judge.head)
                st.markdown(f"<style>{W.css()}</style>", unsafe_allow_html=True)
            _pages()[page](c)
        shell.tabs(c, scen_row=False)
        bar = page in shell.BAR_TABS
        if bar:
            if page not in TAB_V4:  # 가정·판단: the same five numbers as the other tabs' bar
                W.mini(c, W.data(c))
            shell.mini_bar(c)  # shown by client.py when the head scrolls out of view
        client.state(page, bar, shell.dirty(c.s), c.mode == "public")
    except (RerunException, StopException):
        raise
    except Exception as e:  # noqa: BLE001 - the screen says why; the menu and the other tabs go on
        ph.empty()
        summary.error_card(e)


def tab_css() -> str:
    """KVI2 R3-4: the v4 look of the shared helpers (components.h2 / cells / lines / tbl / title_copy) inside the converted
    tabs (container key 'wtab') and the pages without a company (key 'wpage': 세션 관리, 참고 데이터, 문서, 간이 계산기): v4 cards (spec 3), card title 13/700, tables with 12 px grey heads, 40 px rows, tabular
    right-aligned numbers, the hold notice. The old stylesheet itself is not touched (R2: byte for byte).
    R3-5 0-3: negative numbers (td.neg) in the body colour here too (was the fail colour), see style._r35_css."""
    from app.wb import tokens as K

    v, r = K.V4, K.V4_RADIUS
    return f"""
:is(.st-key-wtab, .st-key-wpage), :is(.st-key-wtab, .st-key-wpage) * {{ font-variant-numeric: tabular-nums; }}
:is(.st-key-wtab, .st-key-wpage) {{ gap: 14px; }}
:is(.st-key-wtab, .st-key-wpage) [data-testid="stMarkdownContainer"] {{ margin-bottom: 0 !important; }}
:is(.st-key-wtab, .st-key-wpage) [class*="st-key-card_"] {{ background: {v["card"]}; border: 1px solid {v["card_line"]}; border-radius: {r["card"]}px;
  box-shadow: none; padding: 14px 16px; gap: 8px; }}
:is(.st-key-wtab, .st-key-wpage) [class*="st-key-plain_"] {{ background: transparent; border: none; box-shadow: none; padding: 0; }}
:is(.st-key-wtab, .st-key-wpage) .wb-h2 {{ font-size: 13px !important; font-weight: 700 !important; color: {v["text"]} !important; margin: 0 !important; line-height: 1.4; }}
:is(.st-key-wtab, .st-key-wpage) .wb-h2-sub {{ font-size: 12px; font-weight: 400; color: {v["text_2"]}; margin-left: 8px; }}
:is(.st-key-wtab, .st-key-wpage) .wb-kpi-note {{ font-size: 12px !important; color: {v["text_2"]}; }}
:is(.st-key-wtab, .st-key-wpage) .wb-t {{ font-size: 13px; color: {v["text"]}; border-collapse: collapse; width: 100%; }}
:is(.st-key-wtab, .st-key-wpage) .wb-t th {{ font-size: 12px !important; font-weight: 500 !important; color: {v["text_2"]} !important; background: {v["card"]};
  height: 32px; border-bottom: 1px solid {v["card_line"]} !important; text-align: right; padding: 0 8px; white-space: nowrap; }}
:is(.st-key-wtab, .st-key-wpage) .wb-t td {{ height: 36px; border-bottom: 1px solid {v["card_line_in"]}; text-align: right; padding: 0 8px; }}
:is(.st-key-wtab, .st-key-wpage) .wb-t th.l, :is(.st-key-wtab, .st-key-wpage) .wb-t td.l {{ text-align: left; }}
:is(.st-key-wtab, .st-key-wpage) .wb-t .sh {{ background: {v["bg"]}; }}
:is(.st-key-wtab, .st-key-wpage) .wb-t tr.strong td {{ font-weight: 700; }}
:is(.st-key-wtab, .st-key-wpage) .wb-t td.neg {{ color: {v["text"]}; }}
:is(.st-key-wtab, .st-key-wpage) .wb-cells {{ gap: 8px; }}
/* KVI2 R3-6 보정 C1: on a phone the four grey cells become two columns (a Korean word no longer has to break in a 49 px cell) */
@media (max-width: 640px) {{ :is(.st-key-wtab, .st-key-wpage) .wb-cells {{ grid-template-columns: repeat(2, minmax(0, 1fr)) !important; }} }}
:is(.st-key-wtab, .st-key-wpage) .wb-cells > div {{ background: {v["bg"]}; border: 1px solid {v["card_line_in"]}; border-radius: {r["control"]}px; }}
:is(.st-key-wtab, .st-key-wpage) .wb-cells .k {{ font-size: 12px; color: {v["text_2"]}; }}
:is(.st-key-wtab, .st-key-wpage) .wb-cells .v {{ font-size: 13px; font-weight: 700; color: {v["text"]}; }}
:is(.st-key-wtab, .st-key-wpage) .wb-lines > div {{ border-bottom: 1px solid {v["card_line_in"]}; font-size: 13px; }}
:is(.st-key-wtab, .st-key-wpage) .wb-lines > div > span:last-child {{ text-align: right; }}
:is(.st-key-wtab, .st-key-wpage) .wb-t td.hl {{ background: {v["accent_bg"]}; color: {v["accent_bg_text"]}; font-weight: 700; }}
/* section links 「→ 탭」 on a card head (tertiary buttons): small grey text, underline on hover (as the summary's) */
:is(.st-key-wtab, .st-key-wpage) [data-testid="stButton"] button[kind="tertiary"] {{ min-height: 26px; padding: 0 2px; }}
:is(.st-key-wtab, .st-key-wpage) [data-testid="stButton"] button[kind="tertiary"] p {{ font-size: 12px !important; color: {v["text_2"]} !important; white-space: nowrap; }}
:is(.st-key-wtab, .st-key-wpage) [data-testid="stButton"] button[kind="tertiary"]:hover p {{ text-decoration: underline; color: {v["accent_hover"]} !important; }}
.kv-tabhold {{ background: {v["hold_bg"]}; border: 1px solid {v["hold_line"]}; border-radius: {r["card"]}px; color: {v["hold"]};
  font-size: 13px; font-weight: 500; padding: 8px 14px; }}
"""
