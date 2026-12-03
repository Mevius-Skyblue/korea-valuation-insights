"""The one shared stylesheet of the work screen (P7-U1 config/p7u.yaml fonts; earlier config/p7c2.yaml).

The colours are named in app/wb/tokens.py (KVI2 R2: COLOR = the current screens' values, unchanged; V4 = the next design).
They follow the design reference data/design_ref/p7u/Main.dc.html (git-ignored): warm grey page, white cards, the orange
accent, Pretendard (served by the theme config from app/static, .streamlit/config.toml). Three weights only:
400 body and table numbers, 500 labels and item names, 600 section titles, KPI numbers and total rows.
`inject(kind)` writes the CSS once per run: kind 'work' (work screen) or 'ref' (reference pages), then the brand rules
(_brand_css, KVI2 R2) after it, so the current rules stay byte for byte as they were (tests/test_r2.py).
"""

from __future__ import annotations

import streamlit as st

from app.wb.tokens import COLOR, SHADOW
from app.wb.tokens import FONT as _FONT

T = COLOR  # the current screens' colours (app/wb/tokens.py; KVI2 R2 moved them there, values unchanged)
FONT_WORK = _FONT

# text / background pairs used on the screen (checked for WCAG AA in tests/test_p7c2.py)
CONTRAST_PAIRS = [
    ("text", "card"),
    ("text", "page"),
    ("text_sub", "card"),
    ("text_sub", "page"),
    ("warn_text", "card"),
    ("warn_text", "accent_bg"),
    ("card", "accent"),
    ("ok_text", "ok_bg"),
    ("text", "accent_bg"),
    ("text_sub", "line_soft"),
    ("text_sub", "shade"),
    ("yellow_text", "yellow_bg"),
    ("red_text", "red_bg"),
    ("red_text", "card"),
    ("tag_text", "tag_bg"),
]


def _css(kind: str) -> str:
    t = T
    base = f"""
html, body, .stApp, [data-testid="stAppViewContainer"], button, input, textarea, select, label,
.stMarkdown, [data-testid="stMarkdownContainer"] {{ font-family: {FONT_WORK}; }}
.stApp {{ color: {t["text"]}; font-variant-numeric: tabular-nums; font-feature-settings: 'tnum' 1; letter-spacing: -0.1px;
  -webkit-font-smoothing: antialiased; }}
.stApp p, .stApp li, [data-testid="stMarkdownContainer"] p {{ font-size: 15px; line-height: 1.6; }}
#MainMenu, footer, [data-testid="stDecoration"], [data-testid="stStatusWidget"], [data-testid="stToolbarActions"],
[data-testid="stAppDeployButton"], [data-testid="stSidebarNav"] {{ display: none !important; }}
section[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="stExpandSidebarButton"] {{ display: none !important; }}
header[data-testid="stHeader"] {{ background: transparent; height: 0; }}
.block-container {{ padding: 16px 28px 40px 28px; max-width: 1280px; }}
h1, h2, h3 {{ color: {t["text"]}; font-weight: 600; letter-spacing: -0.01em; }}
a {{ color: {t["accent_dark"]}; }}
a:hover {{ color: {t["link_hover"]}; }}
[data-testid="stVerticalBlock"] {{ gap: 16px; }}
/* buttons: primary = orange with white text (AA), others white with a grey line */
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button, [data-testid="stPopover"] > div > button {{
  border-radius: 8px; min-height: 40px; font-weight: 500; font-size: 15px; }}
.stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"], .stFormSubmitButton > button[kind="primary"] {{
  background: {t["accent"]}; border-color: {t["accent"]}; color: {t["white"]}; font-weight: 500; }}
.stButton > button[kind="primary"] *, .stDownloadButton > button[kind="primary"] * {{ color: {t["white"]} !important; }}
.stButton > button[kind="primary"]:hover, .stDownloadButton > button[kind="primary"]:hover {{ background: {t["accent_dark"]}; border-color: {t["accent_dark"]}; }}
.stButton > button[kind="secondary"], .stDownloadButton > button[kind="secondary"] {{ background: {t["white"]}; border: 1px solid {t["line"]}; color: {t["text"]}; }}
.stButton > button[kind="tertiary"] {{ color: {t["accent_dark"]}; font-weight: 500; min-height: 32px; padding: 0 4px; }}
.stButton > button:focus-visible, .stDownloadButton > button:focus-visible {{ outline: 3px solid {t["text"]}; outline-offset: 2px; }}
[data-baseweb="input"], [data-baseweb="select"] > div, [data-baseweb="textarea"] {{ border-radius: 8px !important; }}
.stMain [data-testid="stTextInputRootElement"] {{ background: {t["white"]} !important; border: 1px solid {t["line"]} !important; border-radius: 8px !important; }}
.stMain [data-testid="stTextInputRootElement"]:focus-within {{ border-color: {t["accent"]} !important; }}
.stMain [data-testid="stTextInputRootElement"] input {{ font-size: 14px; }}
.stMain [class*="st-key-in_"] input, .stMain .st-key-prem_stake input {{ text-align: right; }}
[class*="st-key-evm_"] button {{ min-height: 30px !important; padding: 0 6px !important; font-size: 13px !important; white-space: nowrap; }}
label[data-testid="stWidgetLabel"] p {{ font-size: 13px !important; color: {t["text_sub"]}; font-weight: 500; }}
/* cards: containers with a key starting with card_ */
[class*="st-key-card_"] {{ background: {t["card"]}; border: 1px solid {t["line"]}; border-radius: 12px; padding: 18px 22px; gap: 10px; }}
[class*="st-key-card_"] [class*="st-key-card_"] {{ border: 0; padding: 0; }}
.wb-h2 {{ margin: 0; font-size: 16px; font-weight: 600; color: {t["text"]}; line-height: 1.4; }}
.wb-h2 .wb-h2-sub {{ font-weight: 400; color: {t["text_sub"]}; margin-left: 4px; }}
.wb-sub, .wb-kpi-note {{ margin: 0; font-size: 13px; color: {t["text_sub"]}; line-height: 1.5; }}
.wb-warn {{ color: {t["warn_text"]}; font-weight: 500; }}
.wb-red {{ color: {t["red_text"]}; }}
.wb-badge {{ display: inline-block; font-size: 13px; font-weight: 500; padding: 2px 10px; border-radius: 999px; white-space: nowrap;
  background: {t["track"]}; color: {t["text_sub"]}; }}
.wb-badge.warn {{ background: {t["accent_bg"]}; color: {t["warn_text"]}; }}
.wb-badge.ok {{ background: {t["ok_bg"]}; color: {t["ok_text"]}; }}
.wb-badge.yellow {{ background: {t["yellow_bg"]}; color: {t["yellow_text"]}; }}
.wb-badge.red {{ background: {t["red_bg"]}; color: {t["red_text"]}; }}
.wb-badge.dark {{ background: {t["text"]}; color: {t["white"]}; }}
.wb-badge.tag {{ background: {t["tag_bg"]}; color: {t["tag_text"]}; }}
abbr.wb-term, .wb-term {{ text-decoration: underline dotted {t["line_strong"]}; text-underline-offset: 3px; cursor: help; }}
.wb-help {{ font-size: 13px; color: {t["accent_dark"]}; font-weight: 500; cursor: help; }}
/* top bar and sub row */
.st-key-topbar {{ background: {t["card"]}; border: 1px solid {t["line"]}; border-radius: 12px; padding: 12px 16px 10px; gap: 8px; }}
.wb-brand {{ display: flex; align-items: baseline; gap: 8px; white-space: nowrap; padding-top: 8px; }}
.wb-brand b {{ font-weight: 500; font-size: 20px; letter-spacing: 0.5px; }}
.wb-brand span {{ font-size: 14px; color: {t["text_sub"]}; }}
.wb-ver {{ font-size: 14px; color: {t["text_sub"]}; white-space: nowrap; padding-top: 10px; text-align: right; overflow: hidden; text-overflow: ellipsis; }}
.wb-ver.warn {{ color: {t["warn_text"]}; }}
.wb-subrow {{ display: flex; flex-wrap: wrap; align-items: center; gap: 4px 14px; font-size: 14px; color: {t["text_sub"]}; min-height: 32px; }}
.wb-subrow b {{ color: {t["text"]}; font-weight: 500; }}
.wb-band-top {{ background: {t["accent_bg"]}; border: 1px solid {t["accent_line"]}; color: {t["warn_text"]}; border-radius: 8px;
  padding: 8px 14px; font-size: 14px; font-weight: 500; }}
[class*="st-key-search"] [data-baseweb="select"] > div, [class*="st-key-search"] .react-aria-ComboBox > div {{ min-height: 46px; border: 1.5px solid {t["line_strong"]} !important;
  border-radius: 10px !important; font-size: 17px; font-weight: 500; background: {t["white"]}; }}
.st-key-units button, .st-key-modeseg button {{ min-height: 28px !important; padding: 0 8px !important; font-size: 13px !important; }}
/* work tabs = segmented control styled as underline tabs */
.st-key-wbtabs [data-testid="stButtonGroup"], .st-key-wbtabs div:has(> button) {{ border-bottom: 1px solid {t["line"]}; overflow-x: auto;
  flex-wrap: nowrap !important; gap: 2px; }}
.st-key-wbtabs button {{ background: none !important; border: none !important; border-radius: 0 !important; min-height: 48px; padding: 0 14px;
  color: {t["text_sub"]} !important; font-weight: 500; font-size: 15px; box-shadow: none !important; white-space: nowrap; flex: 0 0 auto !important;
  max-width: none !important; }}
.st-key-wbtabs button p {{ overflow: visible !important; text-overflow: clip !important; white-space: nowrap; }}
.st-key-wbtabs button[data-selected="true"], .st-key-wbtabs button[aria-checked="true"] {{ color: {t["text"]} !important; font-weight: 500;
  box-shadow: inset 0 -3px 0 {t["accent"]} !important; }}
.st-key-wbtabs button[data-selected="true"] *, .st-key-wbtabs button[aria-checked="true"] * {{ color: {t["text"]} !important; font-weight: 500 !important; }}
/* KPI band */
.st-key-kpiband {{ background: {t["card"]}; border: 1px solid {t["line"]}; border-radius: 10px; box-shadow: {SHADOW["kpiband"]}; padding: 0; gap: 0; }}
.st-key-kpiband [data-testid="stHorizontalBlock"] {{ gap: 0; flex-wrap: wrap; }}
.st-key-kpiband [data-testid="stColumn"] {{ flex: 1 1 0 !important; min-width: 0 !important; padding: 12px 16px; border-left: 1px solid {t["line_soft"]}; }}
.st-key-kpiband [data-testid="stColumn"]:first-child {{ border-left: none; }}
.wb-kpi .k {{ font-size: 12px; color: {t["text_sub"]}; line-height: 1.4; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.wb-kpi .v {{ font-size: 20px; font-weight: 600; line-height: 1.3; white-space: nowrap; }}
.wb-kpi .v.accent {{ color: {t["accent"]}; }}
.wb-kpi .v.muted {{ color: {t["text_sub"]}; }}
.wb-kpi .s {{ font-size: 12px; color: {t["text_sub"]}; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.st-key-kpiband [data-testid="stPopover"] button {{ min-height: 26px !important; padding: 0 8px !important; font-size: 12px !important; margin-top: 2px; }}
@media (max-width: 1180px) {{
  .st-key-kpiband [data-testid="stColumn"] {{ flex: 1 1 33% !important; min-width: 33% !important; border-top: 1px solid {t["line_soft"]}; }}
  .st-key-kpiband [data-testid="stColumn"]:nth-child(4) {{ border-left: none; }}
}}
@media (max-width: 640px) {{
  .st-key-kpiband [data-testid="stColumn"] {{ flex: 1 1 50% !important; min-width: 50% !important; }}
  .st-key-kpiband [data-testid="stColumn"]:nth-child(odd) {{ border-left: none; }}
  .block-container {{ padding: 12px 16px 32px 16px; }}
  .wb-ff .ticks span:nth-child(2), .wb-ff .ticks span:nth-child(4) {{ display: none; }}
  .wb-ff .row {{ grid-template-columns: 84px minmax(0, 1fr) 56px; }}
}}
/* tables */
.wb-tw {{ overflow-x: auto; -webkit-overflow-scrolling: touch; }}
table.wb-t {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
table.wb-t th {{ height: 42px; padding: 0 10px; border-bottom: 1px solid {t["text"]}; font-size: 13px; font-weight: 500; color: {t["text_sub"]};
  white-space: nowrap; text-align: right; }}
table.wb-t th.l, table.wb-t td.l {{ text-align: left; }}
table.wb-t th.grp {{ height: 28px; font-size: 12px; text-align: center; border-bottom: 1px solid {t["line_strong"]}; }}
table.wb-t th.blank {{ border-bottom: none; }}
table.wb-t td {{ height: 42px; padding: 0 10px; border-bottom: 1px solid {t["line_soft"]}; white-space: nowrap; text-align: right; font-weight: 400; }}
table.wb-t td.wrap {{ white-space: normal; }}
table.wb-t.compact th, table.wb-t.compact td {{ padding: 0 6px; font-size: 13px; height: 38px; }}
table.wb-t tr.strong td {{ font-weight: 600; }}
table.wb-t tr.top td {{ border-top: 1px solid {t["line_strong"]}; }}
table.wb-t tr.dim td {{ color: {t["text_faint"]}; }}
table.wb-t .sh {{ background: {t["shade"]}; }}
table.wb-t td.neg {{ color: {t["red_text"]}; }}
table.wb-t td.hl {{ background: {t["accent_bg"]}; color: {t["accent_dark"]}; font-weight: 500; }}
table.wb-t td.gap {{ color: {t["accent_dark"]}; font-weight: 500; }}
/* cells and small blocks */
.wb-cells {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; }}
.wb-cells > div {{ display: flex; flex-direction: column; gap: 1px; padding: 8px 12px; border-radius: 8px; background: {t["shade"]}; min-width: 0; }}
.wb-cells .k {{ font-size: 12px; color: {t["text_sub"]}; }}
.wb-cells .v {{ font-size: 14px; font-weight: 500; }}
.wb-cells .s {{ font-size: 12px; color: {t["text_sub"]}; }}
.wb-lines > div {{ display: flex; justify-content: space-between; gap: 12px; padding: 6px 0; font-size: 14px; border-top: 1px solid {t["line_soft"]}; }}
.wb-lines > div.top {{ border-top: 1px solid {t["line_strong"]}; font-weight: 600; }}
.wb-lines > div span:last-child {{ font-weight: 500; white-space: nowrap; text-align: right; }}
.wb-lines > div.top span:last-child {{ font-weight: 600; }}
.wb-chips {{ display: flex; flex-wrap: wrap; gap: 6px; }}
.wb-chip {{ font-size: 13px; font-weight: 500; padding: 4px 10px; border-radius: 999px; background: {t["track"]}; color: {t["text_sub"]}; }}
.wb-chip.g {{ background: {t["ok_bg"]}; color: {t["ok_text"]}; }}
.wb-chip.y {{ background: {t["yellow_bg"]}; color: {t["yellow_text"]}; }}
.wb-chip.r {{ background: {t["red_bg"]}; color: {t["red_text"]}; }}
.wb-prem {{ display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px; text-align: center; }}
.wb-prem > div {{ display: flex; flex-direction: column; padding: 8px 4px; border-radius: 8px; background: {t["prem_bg"]}; }}
.wb-prem .k {{ font-size: 12px; color: {t["text_sub"]}; }}
.wb-prem .v {{ font-size: 17px; font-weight: 600; }}
.wb-prem .s {{ font-size: 12px; }}
.wb-progress {{ height: 6px; border-radius: 3px; background: {t["line_soft"]}; margin: 2px 0 6px; }}
.wb-progress > div {{ height: 6px; border-radius: 3px; background: {t["ok_text"]}; }}
.wb-ff {{ display: flex; flex-direction: column; gap: 10px; }}
.wb-ff .row {{ display: grid; grid-template-columns: 104px minmax(0, 1fr) 64px; align-items: center; gap: 10px; }}
.wb-ff .lab {{ display: flex; flex-direction: column; }}
.wb-ff .lab b {{ font-size: 14px; font-weight: 500; }}
.wb-ff .lab span {{ font-size: 12px; color: {t["text_sub"]}; }}
.wb-ff .track {{ position: relative; height: 20px; background: {t["track"]}; border-radius: 4px; }}
.wb-ff .val {{ font-size: 14px; font-weight: 500; text-align: right; }}
.wb-ff .ticks {{ display: flex; justify-content: space-between; font-size: 12px; color: {t["text_sub"]}; }}
.wb-legend {{ display: inline-flex; align-items: center; gap: 6px; font-size: 13px; }}
.wb-wait {{ color: {t["text_sub"]}; }}
.wb-evrow {{ display: grid; grid-template-columns: 92px minmax(0, 1fr) 64px 120px; gap: 0 12px; align-items: center; min-height: 40px; font-size: 14px; }}
.wb-evdiv {{ display: flex; align-items: center; gap: 10px; height: 30px; font-size: 13px; color: {t["accent_dark"]}; font-weight: 500; }}
.wb-evdiv span:last-child {{ flex: 1; border-top: 1px dashed {t["accent_line"]}; }}
.wb-foot {{ font-size: 13px; line-height: 1.6; color: {t["text_sub"]}; margin-top: 8px; }}
.wb-quote {{ color: {t["text_sub"]}; font-size: 13px; border-left: 3px solid {t["line"]}; padding-left: 8px; display: block; margin-top: 4px; quotes: none; }}
.wb-step {{ display: flex; justify-content: space-between; font-size: 13px; padding: 3px 0; }}
.wb-hold {{ background: {t["card"]}; border: 1px solid {t["accent_line"]}; border-radius: 12px; padding: 24px 28px; }}
.wb-hold h1 {{ margin: 6px 0; font-size: 22px; font-weight: 600; line-height: 1.4; }}
[data-testid="stExpander"] details {{ border-radius: 8px; border-color: {t["line_soft"]}; }}
[data-testid="stExpander"] summary p {{ font-size: 14px; font-weight: 500; }}
button[data-variant="segmented_control"][data-selected="true"] {{ background: {t["accent_bg"]} !important; border-color: {t["accent"]} !important; }}
button[data-variant="segmented_control"][data-selected="true"], button[data-variant="segmented_control"][data-selected="true"] * {{
  color: {t["accent_dark"]} !important; font-weight: 500; }}
[data-tag] {{ background: {t["accent_bg"]} !important; border: 1px solid {t["accent_line"]} !important; }}
[data-tag], [data-tag] * {{ color: {t["accent_dark"]} !important; }}
/* fixed KPI bar, expand overlay, shortcut window, computing state, phone top row */
.st-key-kviclient {{ height: 0 !important; min-height: 0 !important; overflow: hidden; margin: 0 !important; }}
.st-key-kviclient iframe {{ height: 0 !important; border: 0; }}
.st-key-minibar {{ display: none !important; }}
body.kvi-mini .st-key-minibar {{ display: flex !important; position: fixed; top: 0; left: 0; right: 0; z-index: 1000;
  height: 44px; padding: 0 28px; background: {t["card"]}; border-bottom: 1px solid {t["line"]};
  box-shadow: {SHADOW["minibar"]}; align-items: center; }}
.st-key-minibar [data-testid="stHorizontalBlock"] {{ align-items: center; flex-wrap: nowrap; gap: 12px; }}
.st-key-minibar button {{ min-height: 30px !important; height: 30px; font-size: 13px !important; }}
.kvi-mini-items {{ display: flex; gap: 20px; align-items: baseline; overflow-x: auto; white-space: nowrap; font-size: 14px; }}
.kvi-mini-items .i {{ display: inline-flex; gap: 6px; align-items: baseline; }}
.kvi-mini-items .k {{ font-size: 12px; color: {t["text_sub"]}; }}
.kvi-mini-items .v {{ font-weight: 600; }}
.kvi-mini-items .d {{ font-size: 12px; color: {t["text_sub"]}; }}
body.kvi-exp .kvi-mini-items {{ visibility: hidden; }}
.kvi-exp-btn {{ height: 30px; padding: 0 10px; border: 1px solid {t["line"]}; border-radius: 6px; background: {t["card"]};
  color: {t["text_sub"]}; font-size: 13px; cursor: pointer; white-space: nowrap; font-family: inherit; }}
.kvi-exp-btn .x, body.kvi-exp .kvi-exp-btn .o {{ display: none; }}
body.kvi-exp .kvi-exp-btn .x {{ display: inline; }}
.kvi-overlay {{ position: fixed; top: 44px; z-index: 999; background: {t["card"]}; padding: 10px 14px; border: 1px solid {t["line"]};
  border-top: 0; border-radius: 0 0 10px 10px; box-shadow: {SHADOW["overlay"]}; }}
body.kvi-mini [data-testid="stToastContainer"] {{ top: 52px !important; bottom: auto !important; }}
#kvi-help {{ position: fixed; right: 24px; bottom: 24px; z-index: 1001; width: 280px; padding: 14px 16px; background: {t["card"]};
  border: 1px solid {t["line"]}; border-radius: 10px; box-shadow: {SHADOW["help"]}; font-size: 14px;
  font-family: {FONT_WORK}; color: {t["text"]}; display: flex; flex-direction: column; gap: 6px; }}
#kvi-help .h {{ display: flex; justify-content: space-between; align-items: center; }}
#kvi-help .h b {{ font-weight: 600; }}
#kvi-help .h button {{ border: none; background: none; color: {t["text_sub"]}; cursor: pointer; font-size: 14px; }}
#kvi-help .r {{ display: flex; justify-content: space-between; gap: 12px; color: {t["text_sub"]}; }}
#kvi-help kbd {{ font-family: inherit; font-size: 13px; padding: 0 6px; border: 1px solid {t["line"]}; border-radius: 4px; color: {t["text"]}; white-space: nowrap; }}
.wb-ver .calc {{ display: none; }}
.stApp[data-test-script-state="running"] .wb-ver .n {{ display: none; }}
.stApp[data-test-script-state="running"] .wb-ver .calc {{ display: inline; color: {t["accent_dark"]}; }}
.stApp[data-test-script-state="running"] .wb-kpi .v, .stApp[data-test-script-state="running"] .kvi-mini-items .v {{ opacity: 0.35; }}
[class*="st-key-jc_s_"] button {{ height: auto !important; min-height: 40px; padding: 4px 8px; }}
[class*="st-key-jc_s_"] button p, [class*="st-key-jc_s_"] button div {{ white-space: normal !important; overflow: visible !important;
  text-overflow: clip !important; line-height: 1.3; font-size: 13px !important; }}
[class*="st-key-jc_s_"][class*="_on"] button, [class*="st-key-jc_f_"][class*="_on"] button {{ border: 2px solid {t["accent"]} !important; color: {t["accent_dark"]} !important; background: {t["accent_bg"]} !important; }}
[class*="st-key-jc_f_"] button {{ height: auto !important; min-height: 40px; padding: 4px 10px; }}
[class*="st-key-jc_f_"] button p, [class*="st-key-jc_f_"] button div {{ white-space: normal !important; overflow: visible !important;
  text-overflow: clip !important; line-height: 1.3; }}
[class*="st-key-copyhead_"] [data-testid="stColumn"]:last-child {{ flex: 0 0 60px !important; min-width: 60px !important; }}
[class*="st-key-copyhead_"] [data-testid="stColumn"]:first-child {{ flex: 1 1 auto !important; min-width: 0 !important; }}
.wb-foot a {{ color: {t["text_sub"]}; }}
[class*="st-key-sensgrid_"] {{ gap: 4px !important; }}
[class*="st-key-sensgrid_"] [data-testid="stHorizontalBlock"] {{ gap: 3px !important; }}
[class*="st-key-sensgrid_"] [data-testid="stColumn"] {{ min-width: 0 !important; }}
[class*="st-key-sc_"] button {{ min-height: 30px !important; height: 30px; padding: 0 2px !important; border-radius: 4px;
  border: 1px solid {t["line_soft"]}; background: {t["card"]}; }}
[class*="st-key-sc_"] button p {{ font-size: 13px !important; white-space: nowrap; font-variant-numeric: tabular-nums; }}
[class*="st-key-sc_"][class*="_base"] button {{ background: {t["accent_bg"]} !important; }}
[class*="st-key-sc_"][class*="_base"] button p {{ color: {t["accent_dark"]} !important; }}
[class*="st-key-sc_"][class*="_sel"] button {{ border: 2px solid {t["accent"]} !important; }}
.wb-sg-h {{ font-size: 12px; color: {t["text_sub"]}; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; padding: 2px 0; }}
.wb-sg-h.r {{ text-align: center; }}
[class*="st-key-sensgrid_"] [data-testid="stMarkdownContainer"], [class*="st-key-sensgrid_"] .stMarkdown {{ margin-bottom: 0 !important; }}
[class*="st-key-sensgrid_"] [data-testid="stHorizontalBlock"]:first-of-type {{ min-height: 22px; margin-bottom: 2px; }}
.wb-sg-r {{ font-size: 13px; color: {t["text_sub"]}; white-space: nowrap; padding-top: 5px; }}
.st-key-topbar [data-testid="stPopoverButton"] [data-testid="stMarkdownContainer"],
.st-key-topbar [data-testid="stPopoverButton"] > div > div[aria-hidden="true"] {{ display: none !important; }}
.st-key-topbar [data-testid="stPopoverButton"] {{ min-width: 44px; justify-content: center; }}
.st-key-topbar [data-testid="stPopoverButton"] [data-testid="stIconMaterial"] {{ font-size: 22px; }}
[class*="st-key-plain_tab_"] {{ margin-top: -6px; }}
[data-testid="stElementContainer"]:has(#kvi-state), body:not(.kvi-mini) [data-testid="stLayoutWrapper"]:has(> .st-key-minibar) {{ display: none !important; }}
.wb-sens-pv {{ font-size: 14px; padding: 8px 12px; border-radius: 8px; background: {t["shade"]}; }}
.st-key-sensapply {{ background: {t["accent_bg"]}; border: 1px solid {t["accent_line"]}; border-radius: 10px; padding: 8px 12px; margin-bottom: 8px; }}
.wb-ver-note {{ font-size: 12px; color: {t["warn_text"]}; text-align: right; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; cursor: help; }}
.st-key-scenrow [data-testid="stButtonGroup"], .st-key-scenrow [data-testid="stElementContainer"] {{ display: flex; justify-content: flex-end; }}
@media (max-width: 767px) {{
  .st-key-topbar [data-testid="stHorizontalBlock"] {{ flex-wrap: nowrap !important; gap: 6px; }}
  .st-key-topbar [data-testid="stColumn"] {{ min-width: 0 !important; width: auto !important; flex: 1 1 auto !important; }}
  .st-key-topbar [data-testid="stColumn"]:has(.st-key-top_history) {{ display: none !important; }}
  .wb-brand span, .wb-ver-note {{ display: none; }}
  .st-key-topbar [data-testid="stColumn"]:has(.wb-brand) {{ flex: 0 0 40px !important; min-width: 40px !important; }}
  .wb-brand b {{ font-size: 15px; }}
  .st-key-topbar [data-testid="stColumn"]:has(.st-key-top_export) {{ flex: 0 0 96px !important; min-width: 96px !important; }}
  .st-key-topbar [data-testid="stColumn"]:has([data-testid="stPopover"]) {{ flex: 0 0 44px !important; min-width: 44px !important; }}
  .st-key-topbar [data-testid="stColumn"]:has(.wb-ver) {{ flex: 0 1 84px !important; min-width: 0 !important; overflow: hidden; }}
  .wb-ver {{ font-size: 12px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
  .st-key-top_export button p {{ font-size: 0 !important; }}
  .st-key-top_export button p::after {{ content: '확정'; font-size: 14px; }}
  body.kvi-mini .st-key-minibar {{ padding: 0 12px; }}
  .kvi-mini-items .i:nth-child(n+3) {{ display: none; }}
}}
"""
    if kind == "ref":
        base += f"""
.stApp, [data-testid="stAppViewContainer"] {{ background: {t["white"]}; }}
.block-container {{ max-width: 1080px; }}
.wb-ref-title {{ font-size: 30px; font-weight: 600; margin: 4px 0 10px 0; color: {t["text"]}; line-height: 1.3; }}
.wb-ref-h2 {{ font-size: 20px; font-weight: 600; margin: 24px 0 8px 0; color: {t["text"]}; }}
.wb-ref-lead {{ font-size: 16px; line-height: 1.75; color: {t["ref_text"]}; max-width: 760px; }}
.wb-find {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 20px; margin: 18px 0; }}
.wb-find div {{ border-top: 3px solid {t["text"]}; padding-top: 10px; }}
.wb-find b {{ font-size: 28px; font-weight: 600; display: block; color: {t["text"]}; }}
.wb-find span {{ font-size: 14px; line-height: 1.6; color: {t["ref_text"]}; }}
.wb-refnav {{ border-bottom: 1px solid {t["line"]}; padding-bottom: 10px; margin-bottom: 18px; }}
.wb-refnav b {{ font-weight: 500; letter-spacing: 0.04em; font-size: 18px; margin-right: 8px; }}
.wb-method p, .wb-method li {{ font-size: 15px; line-height: 1.75; color: {t["ref_text"]}; }}
.wb-kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 16px; margin: 4px 0 8px 0; }}
.wb-card {{ background: {t["card"]}; border: 1px solid {t["line"]}; border-radius: 12px; padding: 18px; display: flex; flex-direction: column; gap: 6px; }}
.wb-kpi-label {{ font-size: 13px; color: {t["text_sub"]}; }}
.wb-kpi-value {{ font-size: 24px; font-weight: 600; line-height: 1.2; }}
.wb-kpi-value small {{ font-size: 14px; font-weight: 500; margin-left: 3px; }}
table.wb-table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
table.wb-table th {{ color: {t["text_sub"]}; font-weight: 500; text-align: left; padding: 7px 8px 7px 0; border-bottom: 1px solid {t["line"]}; white-space: nowrap; }}
table.wb-table td {{ padding: 7px 8px 7px 0; border-bottom: 1px solid {t["line_soft"]}; vertical-align: top; }}
table.wb-table td.num, table.wb-table th.num {{ text-align: right; white-space: nowrap; }}
.wb-table-wrap {{ overflow-x: auto; }}
"""
    else:
        base += f"""
.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{ background: {t["page"]}; }}
.wb-table-wrap {{ overflow-x: auto; }}
table.wb-table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
table.wb-table th {{ color: {t["text_sub"]}; font-weight: 500; text-align: left; padding: 7px 8px 7px 0; border-bottom: 1px solid {t["line"]}; white-space: nowrap; }}
table.wb-table td {{ padding: 7px 8px 7px 0; border-bottom: 1px solid {t["line_soft"]}; vertical-align: top; }}
table.wb-table td.num, table.wb-table th.num {{ text-align: right; white-space: nowrap; }}
"""
    return base


def _brand_css() -> str:
    """KVI2 R2 name and logo (spec 2절) in the top bar: logo 22 px + 'Korea Valuation Insights' on up to two lines in the
    same height as the old one-word name (the bar and everything below keep their place); 768~1023 px: three short lines
    (the column is about 100 px there); the phone shows the logo only.
    Appended after _css so the current rules stay byte-identical (tests/test_r2.py)."""
    t = T
    return f"""
.wb-brand {{ align-items: center; gap: 8px; padding-top: 4px; min-width: 0; height: 40px; overflow: hidden; }}
.wb-brand svg {{ flex: 0 0 auto; }}
.wb-brand b {{ font-size: 15px; font-weight: 600; letter-spacing: 0; line-height: 1.2; white-space: normal; color: {t["text"]};
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }}
.wb-refnav .wb-brand {{ display: inline-flex; height: auto; padding-top: 0; margin-right: 8px; vertical-align: middle; }}
@media (min-width: 768px) and (max-width: 1023px) {{ .wb-brand b {{ font-size: 12px; line-height: 1.1; -webkit-line-clamp: 3; }} }}
@media (max-width: 767px) {{ .wb-brand {{ height: 32px; }} .wb-brand b {{ display: none; }} }}
"""


def _r35_css() -> str:
    """KVI2 R3-5 0-3: negative numbers in parentheses in the body colour on every table (「색은 상태에만」 - a negative
    number is not a state). Appended after the old rule `table.wb-t td.neg` (red) with a higher specificity, so the old
    stylesheet stays byte for byte (tests/test_r2.py) and this one wins everywhere."""
    from app.wb.tokens import V4

    return f"""
.stApp table.wb-t td.neg, .stApp .wb-t td.neg {{ color: {V4["text"]}; }}
"""


def _r39_css() -> str:
    """KVI2 R3-9 (config/r3_9.yaml item 18, scripts/audit/text_fit.py): Korean text that was cut by an ellipsis - review
    buttons, the scroll bar's tab name, the sensitivity grid values and its corner. A block of its own after the old
    stylesheet (that one stays byte for byte, R2)."""
    return """
/* KVI2 R3-9 (item 18): 「해당 없음」 was cut at 768 px - the three review buttons get smaller there, never an ellipsis */
[class*="st-key-evm_"] button p { overflow: visible !important; text-overflow: clip !important; }
@media (max-width: 1099px) { [class*="st-key-evm_"] button { padding: 0 3px !important; } [class*="st-key-evm_"] button p { font-size: 11.5px !important; } }
.st-key-minibar [data-testid="stPopoverButton"] p, .st-key-minibar [data-testid="stPopoverButton"] div { overflow: visible !important;
  text-overflow: clip !important; white-space: nowrap; }
@media (max-width: 1099px) { .st-key-minibar [data-testid="stPopoverButton"] p { font-size: 12px !important; letter-spacing: -0.2px; } }
/* KVI2 R3-9 (item 18): six-digit values (DL이앤씨 252,788) were cut in the narrow grid cells - smaller, never an ellipsis */
@media (max-width: 1599px) { [class*="st-key-sc_"] button p { font-size: 10.5px !important; letter-spacing: -0.3px; }
  [class*="st-key-sc_"] button { padding: 0 !important; } }
@media (max-width: 640px) { [class*="st-key-sc_"] button p { font-size: 9.5px !important; letter-spacing: -0.4px; }
  [class*="st-key-sc_"] button { padding: 0 !important; } }
[class*="st-key-sc_"] button p, [class*="st-key-sc_"] button > div { overflow: visible !important; text-overflow: clip !important; }
.wb-sg-h:not(.r) { white-space: normal; line-height: 1.2; overflow: visible; }  /* KVI2 R3-9: the corner of the grid (growth x margin) wraps */
"""


def _r310_css() -> str:
    """KVI2 R3-10 (config/r3_10.yaml): screen-wide rules of the English clean-up stage - the body's left line kept when a
    scroll bar comes and goes (1-B 4 · 34), the one footer frame's page note (1-B 6), Streamlit's tooltips in the light
    look of the app's own (1-C 67), no table toolbar on public tables (1-C 65), toasts that never cover the head
    buttons (1-C 2 · 3 · 86). A block of its own after the old stylesheet (that one stays byte for byte, R2)."""
    from app.wb.tokens import V4 as v

    return f"""
html, section.stMain, [data-testid="stMain"] {{ scrollbar-gutter: stable; }}
.kv-pnote {{ font-size: 12px; line-height: 1.6; color: {v["text_2"]}; margin: 16px 0 0; }}
.kv-pnote a {{ color: {v["text_2"]}; text-decoration: underline; }}
.kv-orig {{ font-size: 11px; color: {v["text_3"]}; font-style: normal; }}
/* 1-C 2 · 3 · 86: toasts at the bottom right (they covered the head buttons and the signal card at the top right) */
[data-testid="stToastContainer"] {{ top: auto !important; bottom: 16px !important; right: 16px !important; }}
/* 1-C 65: no table toolbar on the public tables (eye · CSV download · search · full screen) */
[data-testid="stElementToolbar"] {{ display: none !important; }}
/* 1-C 88: a chosen (unsaved) chip is filled, the current value only framed - they looked the same */
.stApp [class*="st-key-jc_"][class*="_sel"] button {{ background: {v["accent"]} !important; border-color: {v["accent"]} !important; }}
.stApp [class*="st-key-jc_"][class*="_sel"] button p {{ color: {v["card"]} !important; font-weight: 700 !important; }}
.stApp [class*="st-key-jc_"][class*="_cur"] button {{ background: {v["card"]} !important; border-color: {v["accent"]} !important; }}
.stApp [class*="st-key-jc_"][class*="_cur"] button p {{ color: {v["accent_bg_text"]} !important; font-weight: 500 !important; }}
.kv-jprog .stg::before {{ content: ""; display: inline-block; width: 9px; height: 9px; border-radius: 2px; background: {v["accent"]};
  margin-right: 5px; vertical-align: 0; }}
/* 1-B 25: a long right-hand text of a card line wraps inside the card (the dilution line ran 218 px out of it) */
.stApp :is(.st-key-wtab, .st-key-wpage) .wb-lines > div > span {{ white-space: normal !important; overflow-wrap: anywhere; min-width: 0; }}
/* 1-B 11 (+ decision 3, 1-C 65): a table wider than its card scrolls inside it with a visible bar and an edge shadow */
.stApp .wb-tw, .stApp .st-key-wstop5, .stApp .st-key-wjtable {{ overflow-x: auto; scrollbar-width: thin; scrollbar-color: {v["card_line"]} transparent;
  background: linear-gradient(to right, {v["card"]} 30%, #FFFFFF00), linear-gradient(to left, {v["card"]} 30%, #FFFFFF00) 100% 0,
  linear-gradient(to right, #1C1B1A1F, #1C1B1A00), linear-gradient(to left, #1C1B1A1F, #1C1B1A00) 100% 0;
  background-repeat: no-repeat; background-size: 24px 100%, 24px 100%, 10px 100%, 10px 100%; background-attachment: local, local, scroll, scroll; }}
/* R3-9 decision 3: the DCF sensitivity grid scrolls sideways inside its own box on a phone (the page itself never) */
.stApp .st-key-wtab [class*="st-key-card_"], .stApp .st-key-wtab [data-testid="stColumn"] {{ min-width: 0; }}
.stApp .st-key-wtab [class*="st-key-sensgrid_"] {{ max-width: 100%; overflow-x: auto; scrollbar-width: thin; }}
@media (max-width: 640px) {{ .stApp .st-key-wtab [class*="st-key-sensgrid_"] [data-testid="stHorizontalBlock"] {{ min-width: 340px; }} }}
[class*="st-key-home_sort_"] input {{ caret-color: transparent; cursor: pointer; }}  /* 1-C 94: a choice box, not a text box */
/* 1-B 9: a title and its ⓘ never touch */
.kv-tip {{ margin-left: 3px; }}
/* 1-B 12: one vertical centre for every cell of an events row (date, title, tag, review buttons, ↗) */
.st-key-evtable [data-testid="stHorizontalBlock"] {{ align-items: center !important; }}
.st-key-evtable [data-testid="stColumn"] > [data-testid="stVerticalBlock"] {{ justify-content: center; }}
.st-key-evtable [data-testid="stColumn"] [data-testid="stButton"] {{ margin: 0 !important; }}
.st-key-evtable [class*="st-key-evm_"], .st-key-evtable [class*="st-key-evtag_"] {{ margin-top: -10px !important; }}  /* measured: buttons sat 7 + 3 px low */
.st-key-evtable a.kv-evlink {{ position: relative; top: 1px; }}
/* 1-C 10: Korean words do not break inside a window either */
[data-testid="stDialog"] p, [data-testid="stDialog"] span, [data-testid="stDialog"] div {{ word-break: keep-all; overflow-wrap: anywhere; }}
/* 1-C 67: Streamlit's own tooltips in the look of the app's ⓘ boxes, and its round 「?」 mark shown as ⓘ */
[data-testid="stTooltipContent"] {{ background: {v["tooltip_bg"]} !important; color: {v["tooltip_text"]} !important; border-radius: 8px !important; }}
[data-testid="stTooltipContent"] * {{ color: {v["tooltip_text"]} !important; }}
/* text_fit final: a Streamlit tooltip never wider than the phone window (the calculator ⓘ at 390 px opened past the edge) */
[data-testid="stTooltipContent"] {{ max-width: min(320px, calc(100vw - 24px)) !important; }}
[data-testid="stWidgetLabel"] [data-testid="stTooltipIcon"] svg {{ display: none !important; }}
[data-testid="stWidgetLabel"] [data-testid="stTooltipIcon"] [data-testid="stTooltipHoverTarget"]::before {{ content: "ⓘ"; font-size: 13px;
  color: {v["text_3"]}; line-height: 1; }}
/* 1-B 4 · 34, 1-C 74: one head height - the title stays on the same line on every page with or without the basis line */
.st-key-wstop, .st-key-wphead {{ min-height: 58px; }}
.st-key-wstop [data-testid="stHorizontalBlock"] {{ align-items: flex-start !important; }}
.kv-wstitle, .kv-ptitle {{ min-height: 40px; display: flex; align-items: center; flex-wrap: wrap; gap: 4px 8px; }}
/* 1-C 70: the scroll bar's page menu as a list (not stacked framed buttons), the current page marked */
[data-testid="stPopoverBody"]:has([class*="st-key-mb_tab_"]) {{ padding: 4px !important; min-width: 180px; }}
[data-testid="stPopoverBody"] [class*="st-key-mb_tab_"] button {{ border: none !important; background: transparent !important;
  justify-content: flex-start; min-height: 30px; padding: 0 10px !important; }}
[data-testid="stPopoverBody"] [class*="st-key-mb_tab_"] button:hover {{ background: {v["bg"]} !important; }}
[data-testid="stPopoverBody"] [class*="st-key-mb_tab_"] button:disabled p {{ color: {v["accent"]} !important; font-weight: 700; }}
/* 1-C 71: the price window as wide as its boxes (it covered the band, the key figures and the chart) */
[data-testid="stPopoverBody"]:has([class*="st-key-pub_close_"]), [data-testid="stPopoverBody"]:has([class*="st-key-pub_sub_"]) {{
  width: 340px !important; max-width: calc(100vw - 24px) !important; }}
/* 1-C 79 · 91: delete in the danger colour (list row, menu popup, confirm window); every session row in two lines */
[class*="st-key-del_"] button p, .st-key-sdel_do button p {{ color: {v["fail"]} !important; }}
.st-key-sdel_do button {{ background: {v["card"]} !important; border-color: {v["fail"]} !important; }}
.st-key-sdel_do button:hover {{ background: {v["bg"]} !important; }}
[class*="st-key-sact_"] button {{ padding: 0 10px !important; white-space: nowrap; }}
[class*="st-key-sact_"] button p {{ white-space: nowrap; }}
.kv-sstat .kv-smod {{ display: block; flex-basis: 100%; }}
.kv-sstat {{ flex-wrap: wrap; }}
/* the events table on a phone scrolls sideways inside its card (tag and review buttons were cut, 390 px) */
@media (max-width: 640px) {{ .st-key-evtable {{ overflow-x: auto; }} .st-key-evtable [data-testid="stHorizontalBlock"] {{ min-width: 640px; }} }}
/* 1-C 66: the copy button stays on its card's title line (narrow cards wrapped it under the title) */
.stApp [class*="st-key-copyhead_"] [data-testid="stHorizontalBlock"] {{ flex-wrap: nowrap !important; }}
/* 1-C 72: 「되돌리기」 of a staged choice is not a dangerous action - grey, not the accent / red; off when nothing is staged */
.stApp [class*="st-key-ju_f_"] button p, .stApp [class*="st-key-ju_s_"] button p {{ color: {v["text_2"]} !important; }}
.stApp [class*="st-key-ju_f_"] button:disabled p {{ color: {v["text_3"]} !important; opacity: .6; }}
.kv-pr th {{ white-space: nowrap; }}
@media (max-width: 640px) {{ .kv-pr {{ display: block; overflow-x: auto; }} }}
/* phones: head notes and the valuation-date line wrap instead of widening the page (EN text_fit, 390 px) */
@media (max-width: 640px) {{ .kv-v-date, .kv-h-sub, .kv-hr, .kv-wsbasis {{ white-space: normal !important; min-width: 0; overflow-wrap: anywhere; }}
  .kv-h {{ flex-wrap: wrap; }} }}
.stApp :is(.st-key-wtab, .st-key-wpage) .wb-lines .wb-term {{ white-space: normal !important; }}
/* section 1 (「Control block Shown after a price」, KO 「주가 입력 시 표시」 cut too): a chart row's name and its note may take two lines */
.stApp .kv-ff .l {{ flex-wrap: wrap !important; white-space: normal !important; row-gap: 0; overflow: visible !important; }}
.stApp .kv-ff .l > * {{ white-space: nowrap; }}
/* 1-B 34: every page title at the same height as the work tabs' title (57 px at 1440): the reference / document /
   session pages' title 8 px lower, the company list's (centred beside the search box) 7 px higher */
.kv-ptitle {{ padding-top: 8px; }}
/* KVI2 R3-10F (text_fit, opened rows): the 가정·판단 table's minimum (700 px) was wider than its column at 1440 (~670 px),
   so it scrolled even on a desktop and cut 「Apply」; 640 px fits there, narrower screens scroll with the edge shadow */
/* KVI2 R6-S (item 7, fixes F1): above the stacked layout (> 1100 px) the table fits its card instead (judge.TABLE_FIT); the
   640 px floor + scroll stays for the stacked layout and phones */
@media (max-width: 1100px) {{ .stApp .st-key-wjtable > div {{ min-width: 640px !important; }} }}
/* the row's own buttons wrap instead of 「Undo sel…」 · 「Ap…」 */
[class*="st-key-ju_f_"] button, [class*="st-key-jd_f_"] button, [class*="st-key-jk_f_"] button {{ height: auto !important; min-height: 38px; }}
[class*="st-key-ju_f_"] button p, [class*="st-key-jd_f_"] button p, [class*="st-key-jk_f_"] button p {{
  white-space: normal !important; overflow: visible !important; text-overflow: clip !important; }}
/* KVI2 R3-10F: a menu item with a badge (EN 「Assumptions 33」) lost its last letter to a sub-pixel clip - no clip there */
section[data-testid="stSidebar"] [class*="st-key-rail_tab_"] button p, .st-key-drawer_panel [class*="st-key-drawer_tab_"] button p,
section[data-testid="stSidebar"] [class*="st-key-rail_tab_"] button > div, .st-key-drawer_panel [class*="st-key-drawer_tab_"] button > div {{
  overflow: visible !important; text-overflow: clip !important; }}
/* KVI2 R3-10F (item 11): the session list's 「삭제」 in the danger colour (the tertiary button rule painted it grey) */
.stApp [class*="st-key-del_"] [data-testid="stBaseButton-tertiary"], .stApp [class*="st-key-del_"] [data-testid="stBaseButton-tertiary"] p,
.stApp [class*="st-key-del_"] [data-testid="stBaseButton-tertiary"] [data-testid="stMarkdownContainer"] p {{
  color: {v["fail"]} !important; }}
/* KVI2 R3-10F (item 18): a card title and its ⓘ with a visible gap (3 px read as one word) */
.wb-h2 .kv-tip, .kv-ht .kv-tip, .kv-h .kv-tip {{ margin-left: 6px !important; }}
/* KVI2 R3-10F (item 17): an input's ⓘ next to its label (Streamlit's label row spread it to the box's right end) */
label[data-testid="stWidgetLabel"] {{ justify-content: flex-start !important; gap: 4px; }}
label[data-testid="stWidgetLabel"] > div {{ flex: 0 1 auto !important; width: auto !important; }}
/* KVI2 R3-10F (item 15): the signal band's date part stays whole and on the first line at 1440 (English fell to a second
   line by ~40 px): a smaller gap between the signals, the date part never breaks inside */
.kv-verdict {{ column-gap: 12px !important; }}
.kv-verdict .r {{ white-space: nowrap; }}
.stApp .st-key-kvverdict {{ gap: 4px 6px !important; }}  /* the summary band (workhead.verdict): 6 items, 16 -> 6 px */
/* KVI2 R3-10F (item 5): a disabled button looks disabled (「모두 되돌리기」 with nothing chosen looked like 「저장」's live twin) */
[data-testid="stBaseButton-secondary"]:disabled, [data-testid="stBaseButton-tertiary"]:disabled {{
  color: {v["text_3"]} !important; background: {v["bg"]} !important; border-color: {v["card_line"]} !important; cursor: not-allowed !important; }}
[data-testid="stBaseButton-secondary"]:disabled p, [data-testid="stBaseButton-tertiary"]:disabled p {{ color: {v["text_3"]} !important; }}
/* text_fit final KO: the calculator's checkbox label (「기간 중간 할인(mid-year)」) wraps instead of an ellipsis */
.st-key-calc_mid label p, .st-key-calc_mid [data-testid="stWidgetLabel"] p {{ white-space: normal !important; overflow: visible !important; text-overflow: clip !important; }}
/* text_fit EN round c: arrow links in a narrow column and the one-page summary button wrap instead of being cut */
[class*="st-key-dcf_go_"] button, .st-key-ff_to_rel button, .st-key-ex_to_history button, .st-key-fin_to_history button, [class*="st-key-pdf_dl_"] button {{
  height: auto !important; min-height: 32px; }}
[class*="st-key-dcf_go_"] button p, .st-key-ff_to_rel button p, .st-key-ex_to_history button p, .st-key-fin_to_history button p, [class*="st-key-pdf_dl_"] button p {{
  white-space: normal !important; overflow: visible !important; text-overflow: clip !important; overflow-wrap: anywhere; }}
[class*="st-key-dcf_go_"] button p, .st-key-ff_to_rel button p, .st-key-ex_to_history button p, .st-key-fin_to_history button p {{ text-align: right; }}
/* a copy-head row with a link in the middle (summary football card): the middle column may shrink at 390 px */
[class*="st-key-copyhead_"] [data-testid="stColumn"]:not(:last-child) {{ min-width: 0 !important; }}
.kv-home-h {{ position: relative; top: -7px; }}
/* the company list title never breaks inside the word (「Compan/ies」 at 1100 px): its column takes the title's width */
.kv-home-h {{ white-space: nowrap; }}
[data-testid="stColumn"]:has(.kv-home-h) {{ flex: 0 0 auto !important; width: auto !important; min-width: max-content !important; }}
.kvi-copied {{ position: fixed; right: 16px; bottom: 16px; z-index: 1000120; background: {v["tooltip_bg"]}; color: {v["tooltip_text"]};
  font-size: 13px; padding: 8px 14px; border-radius: 8px; }}
.kv-evlg {{ border-bottom: 1px dotted {v["text_3"]}; cursor: help; }}
.kv-r4 {{ background: {v["info_bg"]}; border: 1px solid {v["info_line"]}; color: {v["info"]}; border-radius: 10px; padding: 10px 14px;
  font-size: 13px; margin: 0 0 4px; }}
"""


def _r60f_css() -> str:
    """KVI2 R6-0F (English corrections): a button label never breaks inside the word (「Appl / y」 beside 「Direct input」
    at 1440 px, prompt item 3) - the direct-input row's button column takes the label's width; the scrolled top bar keeps
    every shown item and its expand button inside the window (item 4): the company name shrinks with 「…」 first, the
    browser script (client.fitMini) hides the last numbers when they still do not fit. A block of its own after the old
    stylesheet (that one stays byte for byte, R2)."""
    return """
[class*="st-key-jd_f_"] button p, [class*="st-key-sens_do"] button p, [class*="st-key-kvjkrow_"] button p { white-space: nowrap; }
[class*="st-key-kvjkrow_"] { flex-wrap: wrap !important; }
[class*="st-key-kvjdrow_"] [data-testid="stColumn"]:last-child { flex: 0 0 auto !important; width: auto !important; min-width: max-content !important; }
[class*="st-key-jd_f_"] button { padding-left: 14px; padding-right: 14px; }
.kvi-exp-btn { white-space: nowrap; }
.st-key-minibar [data-testid="stColumn"]:last-child { flex: 0 0 auto !important; width: auto !important; min-width: max-content !important; }
.st-key-minibar [data-testid="stColumn"]:first-child { flex: 0 1 200px !important; width: auto !important; min-width: 120px !important; }
.st-key-minibar [data-testid="stColumn"]:nth-child(2) { flex: 0 0 auto !important; width: auto !important; min-width: max-content !important; }
.st-key-minibar [data-testid="stColumn"]:has(.kvi-mini-items) { flex: 1 1 0 !important; width: auto !important; min-width: 0 !important; }
.kvi-mini-items { overflow-x: hidden !important; }
.kvi-mini-items > .i { flex: 0 0 auto; }
.kvi-mini-items > .kvi-mini-co { flex: 0 1 auto; min-width: 4em; overflow: hidden; }
.kvi-mini-items > .kvi-mini-co .v { display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
@media (max-width: 640px) {  /* the 390 px bar: tab menu · numbers · expand (the scenario switch is in the page head) */
  .st-key-minibar [data-testid="stHorizontalBlock"] { flex-wrap: nowrap !important; }
  .st-key-minibar [data-testid="stColumn"] { min-width: 0 !important; width: auto !important; flex: 0 1 auto !important; }
  .st-key-minibar [data-testid="stColumn"]:nth-child(2) { display: none !important; }
  .st-key-minibar [data-testid="stColumn"]:first-child { flex: 0 1 auto !important; min-width: 0 !important; }
  .st-key-minibar [data-testid="stColumn"]:has(.kvi-mini-items) { flex: 1 1 0 !important; }
  .st-key-minibar [data-testid="stColumn"]:last-child { flex: 0 0 auto !important; }
  .kvi-mini-items .d { display: none; }
}
"""


def _r60g_css() -> str:
    """KVI2 R6-0G (preview corrections): the work head stays on one line with a long English name (the company before 「›」
    gets a maximum width, 「…」 and its full name in the tooltip, item 2); the direct input and its 「Apply」 button share
    one row (item 3). A block of its own after the old stylesheet (that one stays byte for byte, R2)."""
    return """
@media (min-width: 1200px) {  /* 1440 · 1280: 「company › page · example price · version」 on one line (narrow keeps its wrap) */
  .kv-wstitle { flex-wrap: nowrap !important; min-width: 0; }
  .kv-wstitle > * { flex: 0 0 auto; }
  .kv-wstitle h1 { white-space: nowrap; }
  /* the title column takes the room the controls leave (it had a fixed share, so even 「UNISEM」 was cut at 1280) */
  .st-key-wstop > div > div > div[data-testid="stColumn"]:first-child { flex: 1 1 0 !important; min-width: 0 !important; }
  .st-key-wstop > div > div > div[data-testid="stColumn"]:not(:first-child) { flex: 0 0 auto !important; width: auto !important;
    min-width: max-content !important; }
}
.kv-crumb { display: inline-flex; align-items: baseline; flex: 0 1 auto !important; min-width: 3em; max-width: min(24vw, 280px);
  white-space: nowrap; overflow: hidden; }
.kv-crumb .kv-crumb-n { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; min-width: 0; }
.kv-crumb i { flex: 0 0 auto; margin-left: 4px; }
[class*="st-key-kvjdin_"] { flex-wrap: nowrap !important; align-items: flex-end; }
[class*="st-key-kvjdin_"] > div:first-child { flex: 1 1 auto !important; min-width: 0 !important; width: auto !important; }
[class*="st-key-kvjdin_"] > div:last-child { flex: 0 0 auto !important; width: auto !important; }
"""


def inject(kind: str = "work") -> None:
    st.markdown(f"<style>{_css(kind)}{_brand_css()}{_r35_css()}{_r39_css()}{_r310_css()}{_r60f_css()}{_r60g_css()}</style>", unsafe_allow_html=True)


def _lum(hexcol: str) -> float:
    h = hexcol.lstrip("#")
    rgb = [int(h[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(fg: str, bg: str) -> float:
    """WCAG 2.x contrast ratio of two hex colours."""
    a, b = sorted((_lum(fg), _lum(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)
