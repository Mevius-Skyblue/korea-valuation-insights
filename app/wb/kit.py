"""Shared screen parts of the v4 design (KVI2 R2, config/r2.yaml R2-3; spec docs/design/kvi_v4_design_spec.md 3절).

R2 builds the parts; R3 puts them into the screens. Every colour, size and radius comes from app/wb/tokens.py (V4*);
the classes start with 'kv-' (and widget keys with 'kv') so the parts never touch the current screens' stylesheet.
Two kinds of parts:
    HTML parts (return a string, drawn with st.markdown(..., unsafe_allow_html=True)) - testable without Streamlit:
        card, kpi, tip / tip_wrap, chip, dot, button_html, candidate_html, segment_html, verdict, checklist,
        hold_banner, state_card, skeleton
    widget parts (Streamlit buttons with a key prefix the stylesheet styles):
        card_box, button, candidate, candidate_row, segment
Texts that are part of a part (status names, state-screen titles) come from the dictionary (app/wb/i18n.t), so a part
speaks the page's language. css() is the stylesheet of the parts; inject() writes it with a small page base (used by
the sample page ?p=kit and the changelog page; the current screens do not load it in R2).

Design reasons (interview notes):
- the tooltip is CSS only (:hover, :focus, :focus-within on an element with tabindex=0): mouse, keyboard focus and a tap
  (a tap focuses a focusable element) all open it without a script, and the text is in the page for screen readers
  (role=tooltip + aria-describedby)
- status is never colour alone: each chip has an icon and a word (✓ ‖ ⊘ !), each dot an aria-label
"""

from __future__ import annotations

import html
import itertools
import zlib
from contextlib import contextmanager

from app.wb import tokens as K
from app.wb.i18n import t

V = K.V4
R = K.V4_RADIUS
S = K.V4_SIZE
SP = K.V4_SPACE
TY = K.V4_TYPE
_N = itertools.count(1)

STATES = ("pass", "hold", "out", "fail")
ICON = {"pass": "✓", "hold": "‖", "out": "⊘", "fail": "!"}
DOTS = ("green", "yellow", "red", "empty")
CAND = ("base", "current", "selected")
STATE_KINDS = ("waking", "opening", "empty.filter", "empty.judge", "out_of_scope", "not_listed", "session_gone", "calc_error")
STATE_ICON = {
    "waking": "◐",
    "opening": "◔",
    "empty.filter": "∅",
    "empty.judge": "∅",  # KVI2 R3-10 (1-C 25): the judgement search, not the company list
    "out_of_scope": "⊘",
    "not_listed": "⊘",
    "session_gone": "↺",
    "calc_error": "!",
}


def esc(x) -> str:
    """HTML-escaped text for st.markdown(unsafe_allow_html=True). KVI2 R3-10 (1-C 34): Streamlit still reads the markdown,
    and two 「~」 in one line (「25~50%, …, 2015~2026」) became a strikethrough - 「~」 goes out as &#126;."""
    from app.wb.fmt import pp_en  # KVI2 R6-0F: English screens write a ratio difference 「pp」 (one exit for every text)

    return html.escape(pp_en("" if x is None else str(x))).replace("~", "&#126;")


def attr(x) -> str:
    return esc(x).replace("\r", "").replace("\n", "&#10;")


def _f(name: str) -> str:
    """'font-size:..px;font-weight:..' of a type token."""
    s, w = TY[name]
    return f"font-size:{s}px;font-weight:{w}"


# ---------------------------------------------------------------- stylesheet (tokens only)


def css() -> str:
    v, r, s, sp = V, R, S, SP
    seg_on = K.V4_SHADOW["segment_on"]
    return f"""
.kv-root, .kv-root * {{ font-variant-numeric: tabular-nums; font-feature-settings: 'tnum' 1; }}
/* KVI2 R3-6 보정 C1: Korean words wrap between words, never inside one (long English / numbers may still break) */
.stApp, .stApp * {{ word-break: keep-all !important; overflow-wrap: break-word !important; }}
/* KVI2 R3-4 0-9: one link look (theme linkColor = accent, no underline; underline + darker on hover) */
.stApp [data-testid="stMain"] [data-testid="stMarkdownContainer"] a:hover {{ color: {v["accent_hover"]}; text-decoration: underline; }}
/* KVI2 R3-4 0-4 (spec 5.6): a card stretched to its neighbour's height gives the extra room to the block marked .kv-fill
   (chart / waterfall rows spread out, the legend sits at the bottom) instead of leaving it empty under the content */
[class*="st-key-card_"] :is([data-testid="stLayoutWrapper"], [data-testid="stVerticalBlock"]):has(.kv-fill, .kv-fill-rows) {{ flex: 1 1 auto; }}
/* rows drawn as Streamlit containers (먼저 볼 판단): the block holding them grows, each row gets an equal share */
[class*="st-key-card_"] [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .kv-fill-rows) > [data-testid="stLayoutWrapper"] {{ flex: 1 1 auto; }}
[class*="st-key-card_"] [data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"] .kv-fill-rows) > [data-testid="stLayoutWrapper"] > [data-testid="stVerticalBlock"] {{
  height: 100%; justify-content: center; }}
[class*="st-key-card_"] [data-testid="stElementContainer"]:has(.kv-fill),
[class*="st-key-card_"] [data-testid="stElementContainer"]:has(.kv-fill) > [data-testid="stMarkdown"],
[class*="st-key-card_"] [data-testid="stElementContainer"]:has(.kv-fill) > [data-testid="stMarkdown"] > div,
[class*="st-key-card_"] [data-testid="stElementContainer"]:has(.kv-fill) [data-testid="stMarkdownContainer"] {{
  flex: 1 1 auto; display: flex; flex-direction: column; }}
.kv-fill {{ flex: 1 1 auto; justify-content: space-around; }}
/* KVI2 R3-4 0-3: a tab without the KPI band has nothing to expand under the fixed bar */
body.kvi-nokpi .kvi-exp-btn {{ display: none !important; }}
.kv-card {{ background: {v["card"]}; border: 1px solid {v["card_line"]}; border-radius: {r["card"]}px;
  padding: {sp["card_pad_v"]}px {sp["card_pad_h"]}px; display: flex; flex-direction: column; gap: {sp["s"]}px; color: {v["text"]}; }}
.kv-card-h {{ display: flex; justify-content: space-between; align-items: baseline; gap: {sp["m"]}px; }}
.kv-card-h h3 {{ margin: 0; padding: 0; {_f("card_title")}; color: {v["text"]}; line-height: 1.4; }}
.kv-card-h span, .kv-card-h a {{ {_f("sub")}; color: {v["text_2"]}; text-decoration: none; }}
.kv-card-b {{ {_f("body")}; color: {v["text"]}; line-height: 1.55; }}
[class*="st-key-kvcard_"] {{ background: {v["card"]}; border: 1px solid {v["card_line"]}; border-radius: {r["card"]}px;
  padding: {sp["card_pad_v"]}px {sp["card_pad_h"]}px; gap: {sp["s"]}px; }}
.kv-kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 0; background: {v["card"]};
  border: 1px solid {v["card_line"]}; border-radius: {r["card"]}px; }}
.kv-kpi {{ display: flex; flex-direction: column; gap: 2px; padding: {sp["m"]}px {sp["l"]}px; border-left: 1px solid {v["card_line_in"]}; min-width: 0; }}
.kv-kpi:first-child {{ border-left: none; }}
.kv-kpi .k {{ {_f("sub")}; color: {v["text_2"]}; white-space: nowrap; display: flex; align-items: center; gap: {sp["xs"]}px; }}
.kv-kpi .v {{ {_f("kpi")}; color: {v["text"]}; line-height: 1.3; white-space: nowrap; }}
.kv-kpi .v.kv-accent {{ color: {v["accent"]}; }}
.kv-kpi .s {{ {_f("small")}; color: {v["text_3"]}; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
@media (max-width: 640px) {{ .kv-kpi .v {{ {_f("kpi_phone")}; }} .kv-kpis {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }} }}
.kv-tip {{ position: relative; display: inline-flex; align-items: center; cursor: help; outline: none; color: {v["text_2"]}; }}
.kv-tip.kv-tip-i {{ {_f("sub")}; line-height: 1; }}
.kv-tip.kv-tip-w {{ text-decoration: underline dotted {v["text_3"]}; text-underline-offset: 3px; color: inherit; }}
.kv-tip:focus-visible {{ outline: 2px solid {v["text"]}; outline-offset: 2px; border-radius: {r["badge"]}px; }}
.kv-tip-b {{ visibility: hidden; opacity: 0; position: absolute; z-index: 1002; bottom: calc(100% + 6px); left: 50%;
  transform: translateX(-50%); width: max-content; min-width: min({s["tooltip_w_min"]}px, 80vw); max-width: min({s["tooltip_w_max"]}px, 86vw);
  background: {v["tooltip_bg"]}; color: {v["tooltip_text"]}; {_f("tooltip")}; line-height: 1.5; text-align: left;
  padding: {sp["s"]}px {sp["m"]}px; border-radius: {r["tooltip"]}px; white-space: normal; pointer-events: none; }}
.kv-tip-b span {{ display: block; }}
.kv-tip:hover .kv-tip-b, .kv-tip:focus .kv-tip-b, .kv-tip:focus-within .kv-tip-b {{ visibility: visible; opacity: 1; }}
/* KVI2 R3-9 (item 3): a closed box takes no space (a hidden box near the right edge widened the page - 6 px at 390 px); the
   browser script places the open box in the window (client.placeTip) */
.kv-tip:not(:hover):not(:focus):not(:focus-within) .kv-tip-b {{ display: none; }}
.kv-chip {{ display: inline-flex; align-items: center; gap: {sp["xs"]}px; {_f("chip")}; white-space: nowrap; line-height: 1.4; }}
.kv-chip .i {{ display: inline-block; min-width: 12px; text-align: center; }}
.kv-chip.kv-pass {{ color: {v["pass"]}; }}
.kv-chip.kv-hold {{ color: {v["hold"]}; }}
.kv-chip.kv-out {{ color: {v["out"]}; }}
.kv-chip.kv-fail {{ color: {v["fail"]}; }}
.kv-pill {{ display: inline-flex; align-items: center; gap: {sp["xs"]}px; padding: 2px {sp["s"]}px; border-radius: {r["pill"]}px;
  background: {v["hold_chip"]}; color: {v["hold"]}; {_f("chip")}; white-space: nowrap; }}
.kv-dot {{ display: inline-block; width: {s["dot"]}px; height: {s["dot"]}px; border-radius: 50%; flex: 0 0 auto; vertical-align: middle; }}
.kv-dot.kv-green {{ background: {v["pass"]}; }}
.kv-dot.kv-yellow {{ background: {v["hold"]}; }}
.kv-dot.kv-red {{ background: {v["fail"]}; }}
.kv-dot.kv-empty {{ background: {v["card"]}; box-shadow: inset 0 0 0 1.5px {v["text_3"]}; }}
.kv-dotl {{ display: inline-flex; align-items: center; gap: 6px; {_f("sub")}; color: {v["text_2"]}; }}
.kv-btn {{ height: {s["button_h"]}px; padding: 0 {sp["m"]}px; border-radius: {r["control"]}px; {_f("button")}; font-family: inherit;
  display: inline-flex; align-items: center; cursor: pointer; white-space: nowrap; }}
.kv-btn.kv-p {{ background: {v["accent"]}; border: 1px solid {v["accent"]}; color: {v["card"]}; }}
.kv-btn.kv-p:active, .kv-btn.kv-p:hover {{ background: {v["accent_hover"]}; border-color: {v["accent_hover"]}; }}
.kv-btn.kv-s {{ background: {v["card"]}; border: 1px solid {v["input_border"]}; color: {v["text"]}; font-weight: 500; }}
.kv-btn.kv-t {{ background: transparent; border: 1px solid transparent; color: {v["text_2"]}; font-weight: 500; }}
[class*="st-key-kvb_"] button {{ min-height: {s["button_h"]}px !important; height: {s["button_h"]}px; padding: 0 {sp["m"]}px !important;
  border-radius: {r["control"]}px !important; box-shadow: none !important; }}
[class*="st-key-kvb_"] button p {{ {_f("button")} !important; white-space: nowrap; }}
[class*="st-key-kvb_p_"] button {{ background: {v["accent"]} !important; border: 1px solid {v["accent"]} !important; }}
[class*="st-key-kvb_p_"] button p {{ color: {v["card"]} !important; }}
[class*="st-key-kvb_p_"] button:hover, [class*="st-key-kvb_p_"] button:active {{ background: {v["accent_hover"]} !important; border-color: {v["accent_hover"]} !important; }}
[class*="st-key-kvb_s_"] button {{ background: {v["card"]} !important; border: 1px solid {v["input_border"]} !important; }}
[class*="st-key-kvb_s_"] button p {{ color: {v["text"]} !important; font-weight: 500 !important; }}
[class*="st-key-kvb_t_"] button {{ background: transparent !important; border: 1px solid transparent !important; }}
[class*="st-key-kvb_t_"] button p {{ color: {v["text_2"]} !important; font-weight: 500 !important; }}
[class*="st-key-kvb_"] button:focus-visible, [class*="st-key-kvc_"] button:focus-visible {{ outline: 2px solid {v["text"]} !important; outline-offset: 2px; }}
.kv-cand {{ height: {s["candidate_h"]}px; padding: 0 10px; border-radius: {r["chip"]}px; {_f("candidate")}; font-family: inherit;
  display: inline-flex; align-items: center; white-space: nowrap; background: {v["card"]}; border: 1px solid {v["input_border"]}; color: {v["text"]}; }}
.kv-cand.kv-current, .kv-cand.kv-selected {{ background: {v["accent_bg"]}; border-color: {v["accent"]}; color: {v["accent_bg_text"]}; }}
.kv-crow {{ display: flex; flex-wrap: wrap; align-items: center; gap: 6px; padding: 6px 0 6px 10px; border-left: {s["rule"]}px solid transparent; }}
.kv-crow.kv-on {{ border-left-color: {v["accent"]}; }}
[class*="st-key-kvc_"] button {{ min-height: {s["candidate_h"]}px !important; height: {s["candidate_h"]}px; padding: 0 10px !important;
  border-radius: {r["chip"]}px !important; background: {v["card"]} !important; border: 1px solid {v["input_border"]} !important; box-shadow: none !important; }}
[class*="st-key-kvc_"] button p {{ {_f("candidate")} !important; color: {v["text"]} !important; white-space: nowrap; }}
[class*="st-key-kvc_current_"] button, [class*="st-key-kvc_selected_"] button {{ background: {v["accent_bg"]} !important; border-color: {v["accent"]} !important; }}
[class*="st-key-kvc_current_"] button p, [class*="st-key-kvc_selected_"] button p {{ color: {v["accent_bg_text"]} !important; }}
[class*="st-key-kvcrow_"] {{ border-left: {s["rule"]}px solid transparent; padding-left: 10px; }}
[class*="st-key-kvcrow_on_"] {{ border-left-color: {v["accent"]}; }}
.kv-seg {{ display: inline-flex; gap: 2px; padding: 2px; border-radius: {r["control"]}px; background: {v["segment_bg"]}; }}
.kv-seg span {{ padding: 3px 10px; border-radius: {r["chip"]}px; {_f("sub")}; font-weight: 500; color: {v["text_2"]}; white-space: nowrap; }}
.kv-seg span.on {{ background: {v["card"]}; color: {v["text"]}; box-shadow: {seg_on}; }}
[class*="st-key-kvseg_"] [data-testid="stButtonGroup"] > div {{ background: {v["segment_bg"]}; border-radius: {r["control"]}px; padding: 2px; gap: 2px; }}
[class*="st-key-kvseg_"] button {{ min-height: 26px !important; height: 26px; padding: 0 10px !important; border: none !important;
  border-radius: {r["chip"]}px !important; background: transparent !important; box-shadow: none !important; }}
[class*="st-key-kvseg_"] button p {{ {_f("sub")} !important; font-weight: 500 !important; color: {v["text_2"]} !important; }}
[class*="st-key-kvseg_"] button[data-selected="true"], [class*="st-key-kvseg_"] button[aria-checked="true"] {{ background: {v["card"]} !important; box-shadow: {seg_on} !important; }}
[class*="st-key-kvseg_"] button[data-selected="true"] p, [class*="st-key-kvseg_"] button[aria-checked="true"] p {{ color: {v["text"]} !important; }}
.kv-verdict {{ display: flex; flex-wrap: wrap; align-items: center; gap: 6px 18px; background: {v["card"]}; border: 1px solid {v["card_line"]};
  border-left: {s["rule"]}px solid {v["out"]}; border-radius: {r["card"]}px; padding: 10px {sp["l"]}px; {_f("body")}; color: {v["text"]}; }}
.kv-verdict.kv-pass {{ border-left-color: {v["pass"]}; }}
.kv-verdict.kv-hold {{ border-left-color: {v["hold"]}; }}
.kv-verdict.kv-fail {{ border-left-color: {v["fail"]}; }}
.kv-verdict a {{ color: {v["text"]}; text-decoration: none; display: inline-flex; align-items: center; gap: 6px; }}
.kv-verdict a:hover {{ text-decoration: underline; }}
.kv-verdict .l {{ color: {v["text_2"]}; }}
.kv-verdict .r {{ margin-left: auto; color: {v["text_2"]}; {_f("sub")}; }}
.kv-badge {{ display: inline-block; min-width: 18px; padding: 0 5px; border-radius: {r["badge"]}px; {_f("chip")}; line-height: 18px; text-align: center; }}
.kv-badge.kv-warn {{ background: {v["hold_chip"]}; color: {v["hold"]}; }}
.kv-badge.kv-accent {{ background: {v["accent_bg"]}; color: {v["accent_bg_text"]}; }}
.kv-check-h {{ {_f("sub")}; color: {v["text_2"]}; }}
.kv-check {{ display: grid; grid-template-columns: {s["check_icon"]}px minmax(90px, auto) minmax(0, 1fr); gap: {sp["s"]}px; align-items: baseline;
  padding: 7px 0; border-top: 1px solid {v["card_line_in"]}; {_f("body")}; }}
.kv-check .i {{ width: {s["check_icon"]}px; text-align: center; {_f("chip")}; }}
.kv-check.kv-ok .i {{ color: {v["pass"]}; }}
.kv-check.kv-warn .i, .kv-check.kv-warn .b {{ color: {v["hold"]}; }}
.kv-check .b {{ color: {v["text_2"]}; {_f("sub")}; }}
.kv-check-f {{ {_f("sub")}; color: {v["text_2"]}; padding-top: 6px; }}
.kv-check-f a {{ color: {v["text_2"]}; }}
.kv-holdbar {{ background: {v["hold_bg"]}; border: 1px solid {v["hold_line"]}; border-radius: {r["card"]}px; padding: {sp["card_pad_v"]}px {sp["card_pad_h"]}px;
  display: flex; flex-wrap: wrap; align-items: center; gap: {sp["s"]}px {sp["m"]}px; }}
.kv-holdbar h3 {{ margin: 0; padding: 0; {_f("card_title")}; font-size: 14px; color: {v["hold_title"]}; flex: 1 1 100%; }}
.kv-holdbar a {{ margin-left: auto; color: {v["hold_title"]}; {_f("sub")}; font-weight: 500; }}
.kv-state {{ background: {v["card"]}; border: 1px solid {v["card_line"]}; border-radius: {r["card"]}px; padding: {sp["xl"]}px;
  display: flex; flex-direction: column; align-items: center; gap: {sp["s"]}px; text-align: center; }}
.kv-state .ic {{ width: {s["state_icon"]}px; height: {s["state_icon"]}px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
  background: {v["bg"]}; color: {v["text_2"]}; font-size: 20px; }}
.kv-state.kv-info .ic {{ background: {v["info_bg"]}; color: {v["info"]}; }}
.kv-state.kv-fail .ic {{ color: {v["fail"]}; }}
.kv-state h3 {{ margin: 0; padding: 0; font-size: 15px; font-weight: {TY["card_title"][1]}; color: {v["text"]}; }}
.kv-state p {{ margin: 0; {_f("body")}; color: {v["text_2"]}; }}
.kv-state .acts {{ display: flex; gap: {sp["s"]}px; margin-top: {sp["xs"]}px; }}
.kv-state .acts a {{ text-decoration: none; }}
.kv-state .err {{ {_f("sub")}; color: {v["text_2"]}; }}
.kv-skel {{ display: flex; flex-direction: column; gap: {sp["s"]}px; }}
.kv-skel .bar {{ background: {v["skeleton"]}; border-radius: {r["badge"]}px; }}
.kv-skel .row {{ display: flex; gap: {sp["s"]}px; }}
.kv-skel .lab {{ {_f("sub")}; color: {v["text_2"]}; }}
.kv-tok {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 6px; }}
.kv-tok div {{ display: flex; align-items: center; gap: 6px; {_f("small")}; color: {v["text_2"]}; }}
.kv-tok i {{ width: 22px; height: 22px; border-radius: {r["badge"]}px; border: 1px solid {v["card_line"]}; flex: 0 0 auto; }}
.kv-num {{ border-collapse: collapse; {_f("body")}; }}
.kv-num td, .kv-num th {{ padding: 5px 10px; border-bottom: 1px solid {v["card_line_in"]}; text-align: right; white-space: nowrap; }}
.kv-num th {{ color: {v["text_2"]}; {_f("sub")}; font-weight: 500; }}
.kv-num td:first-child, .kv-num th:first-child {{ text-align: left; color: {v["text_2"]}; }}
.kv-brand {{ display: inline-flex; align-items: center; gap: {sp["s"]}px; }}
.kv-brand b {{ {_f("title")}; color: {v["text"]}; }}
.kv-brand span {{ {_f("sub")}; color: {v["text_2"]}; }}
.kv-foot {{ {_f("sub")}; color: {v["text_2"]}; padding-top: {sp["l"]}px; }}
"""


def page_css() -> str:
    """A small base for the pages that use only the v4 parts (kit, changelog): font, page colour, no Streamlit chrome."""
    v = V
    return f"""
html, body, .stApp, [data-testid="stAppViewContainer"], button, input, textarea, select, label,
.stMarkdown, [data-testid="stMarkdownContainer"] {{ font-family: {K.FONT}; }}
.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{ background: {v["bg"]}; color: {v["text"]}; }}
.stApp p, .stApp li {{ font-size: {TY["body"][0]}px; line-height: 1.6; }}
#MainMenu, footer, [data-testid="stDecoration"], [data-testid="stStatusWidget"], [data-testid="stToolbarActions"],
[data-testid="stAppDeployButton"], [data-testid="stSidebarNav"] {{ display: none !important; }}
section[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="stExpandSidebarButton"] {{ display: none !important; }}
header[data-testid="stHeader"] {{ background: transparent; height: 0; }}
.block-container {{ padding: {SP["page"]}px {SP["page"]}px 40px; max-width: 1200px; }}
.stApp h1 {{ font-size: {TY["title"][0]}px; font-weight: {TY["title"][1]}; color: {v["text"]}; margin: 0; padding: 0; }}
.stApp h2 {{ font-size: 15px; font-weight: {TY["card_title"][1]}; color: {v["text"]}; margin: {SP["l"]}px 0 0; padding: 0; }}
.stApp a {{ color: {v["accent_hover"]}; }}
"""


def head_css() -> str:
    """KVI2 R3-9: the company name before a work tab's title and the 「저장 전 N건」 chip (every work screen)."""
    v = V
    return (
        f".kv-crumb {{ font-size: 13px; font-weight: 500; color: {v['text_2']}; white-space: nowrap; margin-right: 6px; }}"
        f".kv-crumb i {{ font-style: normal; color: {v['text_3']}; margin-left: 2px; }}"
        f".kv-unsaved .kv-tip-w {{ display: inline-block; font-size: 12px; font-weight: 700; color: {v['hold']}; background: {v['hold_bg']};"
        f" border: 1px solid {v['hold_line']}; border-radius: 999px; padding: 1px 9px; margin-left: 8px; white-space: nowrap; }}"
    )


def fix_css() -> str:
    """KVI2 R3-9 (items 26 · 47 · 52): Streamlit's own words and marks that do not belong on a Korean screen - every page
    (the menu pages via rail.head, the landing via its render):
    - the 「Press Enter to submit form / to apply」 hint under a text box (Enter still works; the boxes say what they do)
    - the link icon beside headings (a hover mark that copies a page address - not a function of this app)
    - the file uploader's 「Drag and drop file here」, 「Limit 5MB per file • JSON」 and its button, in the page's language"""
    from app.wb.i18n import t

    def q(x):
        return '"' + str(x).replace("\\", "").replace('"', "'") + '"'

    return (
        '[data-testid="InputInstructions"] { display: none !important; }'
        '[data-testid="stHeaderActionElements"], [data-testid="stHeadingWithActionElements"] a[href^="#"] { display: none !important; }'
        '[data-testid="stFileUploaderDropzoneInstructions"] > div > span, [data-testid="stFileUploaderDropzoneInstructions"] > div > small'
        ' { font-size: 0 !important; line-height: 0 !important; }'
        f'[data-testid="stFileUploaderDropzoneInstructions"] > div > span::after {{ content: {q(t("sf.drop"))}; font-size: 14px; line-height: 1.5; }}'
        f'[data-testid="stFileUploaderDropzoneInstructions"] > div > small::after {{ content: {q(t("sf.limit"))}; font-size: 12px; line-height: 1.5; }}'
        '[data-testid="stFileUploaderDropzone"] button[data-testid^="stBaseButton"] { font-size: 0 !important; }'
        '[data-testid="stFileUploaderDropzone"] button[data-testid^="stBaseButton"] * { display: none !important; }'
        f'[data-testid="stFileUploaderDropzone"] button[data-testid^="stBaseButton"]::after {{ content: {q(t("sf.browse"))}; font-size: 14px; }}'
    )


def inject() -> None:
    import streamlit as st

    st.markdown(f"<style>{page_css()}{css()}</style>", unsafe_allow_html=True)


# ---------------------------------------------------------------- HTML parts


def _tid(text: str) -> str:
    return f"kvt{zlib.crc32(text.encode('utf-8')):08x}{next(_N)}"


def _tip_body(tip) -> str:
    """Tooltip text: a string, or (definition, basis, next action) as three lines (spec 3절 order)."""
    parts = [tip] if isinstance(tip, str) else [p for p in tip if p]
    return "".join(f"<span>{esc(p)}</span>" for p in parts)


def tip(text, label: str = "ⓘ", sr: str | None = None) -> str:
    """An ⓘ that opens the text on mouse, keyboard focus and tap."""
    raw = text if isinstance(text, str) else " / ".join(p for p in text if p)
    i = _tid(raw)
    a = attr(sr or raw)
    return (
        f'<span class="kv-tip kv-tip-i" tabindex="0" role="button" aria-label="{a}" aria-describedby="{i}">{esc(label)}'
        f'<span class="kv-tip-b" role="tooltip" id="{i}">{_tip_body(text)}</span></span>'
    )


def tip_wrap(inner_html: str, text) -> str:
    """A value (already HTML) that opens a tooltip itself - e.g. '0 이하' with the computed value and the reason."""
    raw = text if isinstance(text, str) else " / ".join(p for p in text if p)
    i = _tid(raw)
    return (
        f'<span class="kv-tip kv-tip-w" tabindex="0" aria-describedby="{i}">{inner_html}'
        f'<span class="kv-tip-b" role="tooltip" id="{i}">{_tip_body(text)}</span></span>'
    )


def card(title: str, body: str, right: str = "") -> str:
    """A white card: title 13/700 + a grey right-side note (link or count) + body HTML."""
    return (
        f'<section class="kv-card kv-root"><div class="kv-card-h"><h3>{esc(title)}</h3><span>{right}</span></div>'
        f'<div class="kv-card-b">{body}</div></section>'
    )


def kpi(label: str, value: str, tip_text=None, sub: str = "", accent: bool = False) -> str:
    """A key-figure cell: label 12 + ⓘ, value 20/700 (orange only for the headline value), sub line 11."""
    t_ = tip(tip_text) if tip_text else ""
    cls = "v kv-accent" if accent else "v"
    s = f'<span class="s">{esc(sub)}</span>' if sub else ""
    return f'<div class="kv-kpi"><span class="k">{esc(label)}{t_}</span><span class="{cls}">{value}</span>{s}</div>'


def kpis(cells: list[str]) -> str:
    return f'<div class="kv-kpis kv-root">{"".join(cells)}</div>'


def kpi_sub(version: int, base: str, delta: str, lang: str | None = None) -> str:
    """The sub line 'v0 7,361 · +2,248' - shown from v1 on only (spec 5.5)."""
    return t("kpi.sub_delta", lang, base=base, delta=delta) if version >= 1 else ""


def chip(state: str, label: str | None = None, lang: str | None = None) -> str:
    """Status chip: icon + word, colour of the state (pass ✓ · hold ‖ · out ⊘ · fail !)."""
    if state not in STATES:
        raise ValueError(state)
    return f'<span class="kv-chip kv-{state}"><span class="i" aria-hidden="true">{ICON[state]}</span>{esc(label or t("status." + state, lang))}</span>'


def dot(level: str, label: bool = False, lang: str | None = None) -> str:
    """Signal dot: green (in range) · yellow (slightly off) · red (far off) · empty ring (price input needed)."""
    if level not in DOTS:
        raise ValueError(level)
    word = t("signal." + level, lang)
    d = f'<span class="kv-dot kv-{level}" role="img" aria-label="{attr(word)}" title="{attr(word)}"></span>'
    return f'<span class="kv-dotl">{d}{esc(word)}</span>' if label else d


def button_html(kind: str, label: str) -> str:
    """A static picture of a button (kinds p = primary, s = secondary, t = text) for the sample page."""
    return f'<span class="kv-btn kv-{kind}">{esc(label)}</span>'


def candidate_html(label: str, state: str = "base") -> str:
    if state not in CAND:
        raise ValueError(state)
    return f'<span class="kv-cand kv-{state}">{esc(label)}</span>'


def candidate_row_html(cands: list[tuple[str, str]], on: bool = False) -> str:
    """A judgement row of candidate buttons; an adopted row has the 3 px orange rule on the left."""
    return f'<div class="kv-crow{" kv-on" if on else ""}">{"".join(candidate_html(lb, st_) for lb, st_ in cands)}</div>'


def segment_html(options: list[str], on: str) -> str:
    return (
        '<span class="kv-seg">' + "".join(f'<span class="{"on" if o == on else ""}">{esc(o)}</span>' for o in options) + "</span>"
    )


def verdict(items: list[dict], asof: str, state: str = "pass", lang: str | None = None) -> str:
    """The verdict line (spec 5.1). items: {label, value (HTML), href, badge: (n, 'warn' | 'accent')}; the right end is the
    valuation date. state pass | hold | fail | out sets the colour of the left rule."""
    out = []
    for it in items:
        b = ""
        if it.get("badge") is not None:
            n, k_ = it["badge"]
            b = f'<span class="kv-badge kv-{k_}">{esc(n)}</span>'
        inner = f'<span class="l">{esc(it["label"])}</span>{it.get("value", "")}{b}'
        out.append(f'<a href="{attr(it["href"])}" target="_self">{inner}</a>' if it.get("href") else f"<span>{inner}</span>")
    right = f'<span class="r">{esc(t("verdict.asof", lang))} {esc(asof)}</span>'
    return f'<div class="kv-verdict kv-{state} kv-root" role="status">{"".join(out)}{right}</div>'


def checklist(rows: list[tuple[str, str, str]], foot_href: str = "", lang: str | None = None) -> str:
    """Checklist (spec 5.2): rows (state 'ok' | 'warn', item, basis = value + threshold). No red: a 'warn' is a judgement
    to make, not an error. Head 'pass n · check m', foot link to the method document."""
    n = sum(1 for s_, _, _ in rows if s_ == "ok")
    m = len(rows) - n
    body = "".join(
        f'<div class="kv-check kv-{s_}"><span class="i" aria-hidden="true">{"✓" if s_ == "ok" else "!"}</span>'
        f'<span>{esc(item)}</span><span class="b">{esc(basis)}</span></div>'
        for s_, item, basis in rows
    )
    foot = t("check.foot", lang)
    f = (
        f'<div class="kv-check-f"><a href="{attr(foot_href)}" target="_self">{esc(foot)}</a></div>'
        if foot_href
        else f'<div class="kv-check-f">{esc(foot)}</div>'
    )
    return f'<div class="kv-root"><div class="kv-check-h">{esc(t("check.head", lang, n=n, m=m))}</div>{body}{f}</div>'


def hold_banner(reasons: list[tuple[str, object]], href: str = "", lang: str | None = None) -> str:
    """Hold banner: title + reason chips (each with its tooltip) + '1순위 판단 보기 →'."""
    chips = "".join(tip_wrap(f'<span class="kv-pill">‖ {esc(lb)}</span>', tp) for lb, tp in reasons)
    link = f'<a href="{attr(href)}" target="_self">{esc(t("hold.link", lang))}</a>' if href else ""
    return f'<div class="kv-holdbar kv-root" role="status"><h3>{esc(t("hold.title", lang))}</h3>{chips}{link}</div>'


def state_card(kind: str, href: str = "", error_no: str = "", lang: str | None = None, with_action: bool = True) -> str:
    """State screen card (spec 5.4): icon 44 + short title (ends with a full stop) + one line + one action that pairs
    with the title. 'calc_error' also shows the error number (the copy button is drawn next to it by the page).
    with_action=False: no HTML action - the page draws the real button (st.button) right under the card (KVI2 R3-1)."""
    if kind not in STATE_KINDS:
        raise ValueError(kind)
    k = f"state.{kind}"
    tone = " kv-info" if kind in ("session_gone", "waking", "opening") else (" kv-fail" if kind == "calc_error" else "")
    act = t(k + ".action", lang)
    a = f'<a class="kv-btn kv-s" href="{attr(href)}" target="_self">{esc(act)}</a>' if href else button_html("s", act)
    err = f'<span class="err">{esc(t("state.error_no", lang))} {esc(error_no)}</span>' if error_no else ""
    acts = f"<div class='acts'>{a}</div>" if with_action else ""
    return (
        f'<div class="kv-state{tone} kv-root" role="status"><div class="ic" aria-hidden="true">{STATE_ICON[kind]}</div>'
        f"<h3>{esc(t(k + '.title', lang))}</h3><p>{esc(t(k + '.desc', lang))}</p>{err}{acts}</div>"
    )


def skeleton(stage: str, i: int, n: int, rows: list[list[int]] | None = None, lang: str | None = None) -> str:
    """Skeleton: grey bars in the place of the real layout + the stage name ('스냅샷 읽는 중 2/3'). rows = bar widths in %
    per row (default: a KPI band of 6 and two content rows)."""
    rows = rows or [[15, 15, 15, 15, 15, 15], [62, 34], [100]]
    hs = {0: 44, 1: 120, 2: 160}
    body = "".join(
        '<div class="row">'
        + "".join(f'<div class="bar" style="width:{w}%;height:{hs.get(j, 120)}px"></div>' for w in r)
        + "</div>"
        for j, r in enumerate(rows)
    )
    return f'<div class="kv-skel kv-root" aria-busy="true"><span class="lab">{esc(t("skeleton.stage", lang, stage=stage, i=i, n=n))}</span>{body}</div>'


def brand(lang: str | None = None, px: int = 28) -> str:
    """The name with the logo (spec 2절): logo + 'Korea Valuation Insights' + subtitle."""
    return (
        f'<span class="kv-brand">{K.logo(px, t("app.logo_label", lang))}<b>{esc(t("app.name", lang))}</b>'
        f"<span>{esc(t('app.subtitle', lang))}</span></span>"
    )


# ---------------------------------------------------------------- widget parts


@contextmanager
def card_box(key: str, title: str = "", right: str = ""):
    """A white card around widgets (container key 'kvcard_<key>')."""
    import streamlit as st

    with st.container(key=f"kvcard_{key}") as box:
        if title:
            st.markdown(f'<div class="kv-card-h"><h3>{esc(title)}</h3><span>{right}</span></div>', unsafe_allow_html=True)
        yield box


def button(label: str, kind: str, key: str, **kw):
    """A real button in the v4 look: kind 'p' (primary, orange), 's' (secondary, white with a line), 't' (text)."""
    import streamlit as st

    if kind not in ("p", "s", "t"):
        raise ValueError(kind)
    return st.button(label, key=f"kvb_{kind}_{key}", **kw)


def candidate(label: str, state: str, key: str, **kw):
    """A candidate button: 'base' (white), 'current' (orange line, light orange), 'selected' (the same; its row gets the
    rule - draw it inside candidate_row(key, on=True))."""
    import streamlit as st

    if state not in CAND:
        raise ValueError(state)
    return st.button(label, key=f"kvc_{state}_{key}", **kw)


@contextmanager
def candidate_row(key: str, on: bool = False):
    import streamlit as st

    with st.container(key=f"kvcrow_{'on' if on else 'off'}_{key}", horizontal=True) as box:
        yield box


def segment(options: list[str], key: str, default: str | None = None, label: str = "", **kw):
    """Segment (scenario Bear/Base/Bull, unit, language, version): a segmented control in the grey frame."""
    import streamlit as st

    return st.segmented_control(
        label or key,
        options,
        default=default if default is not None else options[0],
        key=f"kvseg_{key}",
        label_visibility="collapsed",
        required=True,
        **kw,
    )
