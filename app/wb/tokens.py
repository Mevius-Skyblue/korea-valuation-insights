"""Design tokens of the screens, in one place (KVI2 R2, config/r2.yaml R2-2; spec docs/design/kvi_v4_design_spec.md 1절).

Two sets live side by side until the R3 redesign:
    COLOR, SHADOW       the current screens (P7-U1 values, unchanged). app/wb/style.py and the page modules refer to
                        these names only, so the current look stays byte for byte the same.
    V4, V4_TYPE, V4_SPACE, V4_RADIUS, V4_SIZE, V4_SHADOW
                        the v4 design (spec 1절). Names follow the spec tables; a value that differs from the current
                        one is therefore a new name (V4["text"] #1C1B1A next to COLOR["text"] #15171B). The R2 parts
                        (app/wb/kit.py) use V4 only; R3 moves the screens to V4 and removes COLOR.
Rules kept by tests (tests/test_r2.py): every V4 colour equals the spec table; text tokens on their backgrounds reach
WCAG AA 4.5 (CONTRAST_V4); no colour literal in the stylesheet outside this file.

Usage rules found while checking the spec (recorded in reports/r2_foundation.md):
    text_3 #77726C is 4.76 on card (white) but 4.41 on bg #F7F6F4 -> use text_3 on cards only
    rail_text_3 #8A847E is 4.60 on rail_bg but 4.07 on rail_block_bg -> not inside the company block
"""

from __future__ import annotations

# ---------------------------------------------------------------- current screens (P7-U1, unchanged values)
COLOR = {
    "page": "#F4F4F2",
    "card": "#FFFFFF",
    "line": "#E4E4E0",
    "line_soft": "#F0F0EC",
    "line_strong": "#C9CBCF",
    "text": "#15171B",
    "text_sub": "#5A5E66",
    "text_faint": "#A0A3A8",
    "accent": "#C2410C",
    "accent_dark": "#9A3412",
    "warn_text": "#9A3412",
    "accent_bg": "#FFF1E6",
    "accent_line": "#F7C9A6",
    "shade": "#F7F7F5",
    "ok_text": "#1E6B3A",
    "ok_bg": "#E8F3EC",
    "yellow_text": "#7A5600",
    "yellow_bg": "#FFF4D6",
    "red_text": "#B42318",
    "red_bg": "#FDE8E7",
    "blue_line": "#2F5D8A",
    "prem_bg": "#FBF6EC",
    "bar_dark": "#4A4F59",
    "band": "#D9DAD6",
    "track": "#F4F4F2",
    "block_bar": "#F2E3C4",
    "block_mark": "#8A5A00",
    "dcf_bar": "#F7C9A6",
    "tag_bg": "#EEF2F7",
    "tag_text": "#334155",
    # literals that were written inside the stylesheet and the pages before R2 (same values, now named)
    "white": "#FFFFFF",
    "link_hover": "#7C2D12",
    "ref_text": "#33363C",
    "ref_line": "#D9D9D5",
    "ref_flow": "#F07224",
    "ref_arrow": "#8A8D93",
}
# the shadow strings exactly as they were written (spacing kept: the stylesheet stays byte-identical)
SHADOW = {
    "kpiband": "0 2px 6px rgba(21,23,27,0.06)",
    "minibar": "0 2px 8px rgba(21, 23, 27, 0.06)",
    "overlay": "0 8px 20px rgba(21, 23, 27, 0.12)",
    "help": "0 8px 24px rgba(21, 23, 27, 0.14)",
}

# ---------------------------------------------------------------- v4 design (spec 1절)
V4 = {
    # 1.1 colours on white
    "accent": "#C2410C",
    "accent_hover": "#9A3412",
    "accent_bg": "#FFF3EB",
    "accent_bg_text": "#9A3412",
    "text": "#1C1B1A",
    "text_2": "#5C5853",
    "text_3": "#77726C",
    "pass": "#15803D",
    "hold": "#854D0E",
    "hold_bg": "#FFFBEB",
    "hold_line": "#F3E2A8",
    "hold_chip": "#FEF3C7",
    "hold_title": "#713F12",
    "out": "#6B6762",
    "fail": "#B91C1C",
    "info": "#1E3A8A",
    "info_bg": "#F0F7FF",
    "info_line": "#C7DDF5",
    "bg": "#F7F6F4",
    "card": "#FFFFFF",
    "card_line": "#E7E4E0",
    "card_line_in": "#F0EEEB",
    "input_border": "#DCD8D3",
    # dark rail (left menu)
    "rail_bg": "#1E1C1A",
    "rail_text": "#E8E5E1",
    "rail_text_2": "#A8A29E",
    "rail_text_3": "#8A847E",
    "rail_active_bg": "#3A261C",
    "rail_active_text": "#FDBA8C",
    "rail_block_bg": "#292623",
    "rail_badge": "#FB923C",
    "rail_badge_text": "#1E1C1A",
    "rail_public_badge": "#FDBA8C",
    "rail_public_badge_text": "#1E1C1A",
    # charts
    "chart_dcf": "#F9B88F",
    "chart_mark": "#C2410C",
    "chart_peer": "#D9D5D0",
    "chart_line": "#3D3A37",
    "chart_bg": "#F3F1EE",
    "chart_market": "#9A958F",
    "chart_neg": "#E8875A",
    # parts (spec 3절)
    "segment_bg": "#EFEDEA",
    "skeleton": "#ECE9E5",
    "tooltip_bg": "#1C1B1A",
    "tooltip_text": "#FFFFFF",
    # logo (spec 2절)
    "logo_1": "#FB923C",
    "logo_2": "#EA580C",
    "logo_3": "#C2410C",
}
FONT = "Pretendard, 'Malgun Gothic', 'Apple SD Gothic Neo', system-ui, sans-serif"
V4_WEIGHTS = (400, 500, 700)  # 700 has no font file yet (app/static has 400·500·600): the browser uses 600 (R3 adds Bold)
# 1.2 type: (size px, weight)
V4_TYPE = {
    "title": (18, 700),
    "rail_company": (15, 700),
    "card_title": (13, 700),
    "body": (13, 400),
    "sub": (12, 400),
    "small": (11, 400),
    "kpi": (20, 700),
    "kpi_phone": (17, 700),
    "chip": (12, 700),
    "button": (13, 700),
    "candidate": (12, 500),
    "tooltip": (12, 400),
}
# 1.3 spacing and shape
V4_SPACE = {"xs": 4, "s": 8, "m": 12, "l": 16, "xl": 24, "card_pad_v": 14, "card_pad_h": 16, "card_gap": 14, "page": 24}
V4_RADIUS = {"card": 10, "control": 8, "chip": 6, "badge": 4, "pill": 999, "tooltip": 8}
V4_SIZE = {
    "rail_w": 232,
    "row_h": 40,
    "head_h": 33,
    "judge_row_h": 46,
    "button_h": 34,
    "candidate_h": 28,
    "logo_rail": 28,
    "dot": 8,
    "tooltip_w_min": 240,
    "tooltip_w_max": 300,
    "state_icon": 44,
    "check_icon": 16,
    "rule": 3,
}
V4_SHADOW = {"segment_on": "0 1px 2px rgba(28,27,26,.12)"}

# text / background pairs of the v4 tokens that must reach WCAG AA 4.5 (tests/test_r2.py)
CONTRAST_V4 = [
    ("text", "card"),
    ("text_2", "card"),
    ("text_3", "card"),
    ("text", "bg"),
    ("text_2", "bg"),
    ("accent", "card"),
    ("accent_bg_text", "accent_bg"),
    ("pass", "card"),
    ("hold", "card"),
    ("hold", "hold_chip"),
    ("hold_title", "hold_bg"),
    ("out", "card"),
    ("fail", "card"),
    ("info", "info_bg"),
    ("card", "accent"),
    ("tooltip_text", "tooltip_bg"),
    ("text_2", "segment_bg"),
    ("rail_text", "rail_bg"),
    ("rail_text_2", "rail_bg"),
    ("rail_text_3", "rail_bg"),
    ("rail_text", "rail_block_bg"),
    ("rail_text_2", "rail_block_bg"),
    ("rail_active_text", "rail_active_bg"),
    ("rail_badge_text", "rail_badge"),
    ("rail_public_badge_text", "rail_public_badge"),
]

LOGO_SVG = (
    '<svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">'
    f'<rect x="2" y="4" width="13" height="3.4" rx="1.7" fill="{V4["logo_1"]}"/>'
    f'<rect x="7" y="10.3" width="15" height="3.4" rx="1.7" fill="{V4["logo_2"]}"/>'
    f'<rect x="4" y="16.6" width="10" height="3.4" rx="1.7" fill="{V4["logo_3"]}"/></svg>'
)


def logo(px: int = 20, label: str = "") -> str:
    """The logo as inline SVG of px x px (aria-hidden unless a label is given)."""
    a = f' role="img" aria-label="{label}"' if label else ' aria-hidden="true"'
    return LOGO_SVG.replace("<svg ", f'<svg width="{px}" height="{px}"{a} ', 1)
