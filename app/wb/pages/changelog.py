"""In-app changelog page ?p=changelog (KVI2 R2, config/r2.yaml R2-6): CHANGELOG.md as it is, with the current version.

Linked once at the end of the documents list of the left menu (app/wb/rail.py). It needs no session.
KVI2 R3-4 (config/r3_4.yaml item 1): the v4 frame - the page head (title + 「현재 버전 …」 as its grey line) and the text in a
v4 card, inside the page container 'wpage' (this page keeps its own path in main.run, so it injects the head / card CSS
itself). The logo + name that stood above the title is the left menu's brand now. The text itself is unchanged.
"""

from __future__ import annotations

import re

import streamlit as st

from app.wb import components as ui
from app.wb import kit, version
from app.wb import model as M
from app.wb import tokens as K
from app.wb.i18n import lang, t


def render(c=None) -> None:
    from app.wb import main, style
    from app.wb import workhead as W

    # KVI2 R3-10 (1-B 4): the same page frame as the other menu pages (the kit page frame started the body at 325 px)
    style.inject("work")
    st.markdown(f"<style>{kit.css()}{W.css()}{main.tab_css()}{css()}</style>", unsafe_allow_html=True)
    with st.container(key="wpage"):
        v = version.version()
        nxt = version.upcoming()  # R3-5 3-5: '2.3.0 예정' until promote moves VERSION
        sub = (t("changelog.version", v=v) if v else "") + (t("changelog.upcoming", v=nxt) if nxt else "")
        W.page_head(t("changelog.title"), sub)
        from app.wb.pages import ref

        ref.r4_notice()  # KVI2 R3-10 (section 4): the release notes stay Korean until R4
        text = version.changelog()
        with ui.card("changelog"):
            if not text:
                st.info(t("changelog.missing"))
            else:
                body = text.split("\n", 1)[1] if text.startswith("# ") else text  # the page has its own title
                if lang() == "ko":
                    body = ko_lines(body)  # KVI2 R6-S 2: a release's English summary line stays on the English page
                with st.container(key="log_body"):
                    st.markdown(body.replace("~", "\\~"))  # '~' would strike through (P6-B1)
        ui.footer((c.mode if c is not None else "public"), M.AS_OF)  # KVI2 R3-10 (1-B 6): one footer frame


LIST_LINE = re.compile(r"^\s*[-*] ")
HANGUL = re.compile(r"[가-힣]")


def ko_lines(body: str) -> str:
    """KVI2 R6-S 2: the Korean page without the list lines that have no Hangul at all.

    A release in CHANGELOG.md carries one English summary line next to its Korean lines (「- Code clean-up: …」); the
    Korean page shows only the Korean ones. Only whole list lines go - headings, the version rule and any line with one
    Hangul letter stay; the file itself is not changed (the English page shows it as it is)."""
    return "\n".join(ln for ln in body.split("\n") if not (LIST_LINE.match(ln) and not HANGUL.search(ln)))


def css() -> str:
    """The markdown of CHANGELOG.md in the v4 type sizes (version heads 15/700, sections 13/700, lines 13)."""
    v = K.V4
    b = ".st-key-log_body"
    return f"""
{b} h2 {{ font-size: 15px !important; font-weight: 700 !important; color: {v["text"]} !important; margin: 18px 0 6px !important;
  padding: 0 0 6px !important; border-bottom: 1px solid {v["card_line_in"]}; }}
{b} [data-testid="stMarkdownContainer"] > h2:first-child, {b} h2:first-of-type {{ margin-top: 0 !important; }}
{b} h3 {{ font-size: 13px !important; font-weight: 700 !important; color: {v["text"]} !important; margin: 12px 0 4px !important;
  padding: 0 !important; }}
{b} p, {b} li {{ font-size: 13px !important; line-height: 1.65 !important; color: {v["text"]}; }}
{b} ul {{ margin: 0 0 6px !important; padding-left: 18px !important; }}
{b} li {{ margin: 0 0 3px !important; }}
{b} code {{ font-size: 12px; background: {v["bg"]}; border-radius: {K.V4_RADIUS["badge"]}px; padding: 0 4px; }}
"""
