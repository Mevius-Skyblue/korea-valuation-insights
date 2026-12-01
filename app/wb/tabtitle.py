"""The browser tab title of each screen (KVI2 R3-7, config/r3_7.yaml item2).

    text(c)     the title of the screen c: 「<what the screen shows> — Korea Valuation Insights」
                  company list            회사 목록 — Korea Valuation Insights
                  an open company's tab   유니셈 · 요약 — Korea Valuation Insights   (company name · menu tab name)
                  reference / documents   방법론 — Korea Valuation Insights
                  landing                 its own title (landing.page_title, unchanged)
    apply(c)    sets it for this run (st.set_page_config) and keeps it in the session state ('_tab_title', for tests)
    apply_text(what)  the same for the old pages of the public entry that do not go through main.run (/calculator ...)

Why set_page_config again: the entry files (app/Home.py, app/Workbench.py) call it once at the top with the app name, and
Streamlit 1.66 lets a later call in the same run change the title (the landing has done this since R3-6). The title
then follows the screen without a script in the page. Names come from the same keys as the left menu, so the tab and
the menu say the same thing in Korean and English.
"""

from __future__ import annotations

import streamlit as st

from app.wb import nav
from app.wb.i18n import t

SEP = " — "  # the dash between what is shown and the app name (same as the landing's title)


def _what(c: nav.Ctx) -> str:
    """The first part of the title: what the screen shows ('' = the app name alone)."""
    from app.wb import rail

    if c.page == "start":
        return t("landing.nav_companies")  # 회사 목록 / Companies (the landing's menu word; the left menu says 회사)
    if c.page == "export":
        label = t("ex.title")
    elif c.page in nav.TAB_IDS or c.page == "history":
        label = rail.page_title(c)
    else:  # reference data, documents, calculator, changelog, sessions: the menu item's name ('' for the hidden kit page)
        return rail.page_title(c)
    name = (c.s or {}).get("name") if c.o is not None else None
    if name:  # KVI2 R6-0F: English screens - the DART English name
        from app.wb import names

        name = names.co(name, (c.s or {}).get("code"))
    return f"{name} · {label}" if name else label


def text(c: nav.Ctx) -> str:
    if c.page == "landing":
        return t("landing.page_title")
    what = _what(c)
    return f"{what}{SEP}{t('app.name')}" if what else t("app.name")


def apply_text(title: str) -> None:
    st.session_state["_tab_title"] = title
    try:
        st.set_page_config(page_title=title)
    except Exception:  # noqa: BLE001 - an older Streamlit: the entry's title stays
        pass


def apply(c: nav.Ctx) -> None:
    apply_text(text(c))


def of(what: str) -> str:
    """「what — Korea Valuation Insights」 for a page outside the work screen's navigation."""
    return f"{what}{SEP}{t('app.name')}"
