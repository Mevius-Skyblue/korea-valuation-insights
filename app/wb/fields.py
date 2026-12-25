"""How assumption values look in the work screen's input boxes (split out of app/wb/model.py in P7-C4): which fields
form a group, which are percentages, value <-> text, and the allowed range text from the range rules (src/workbench/spec).
"""

from __future__ import annotations

from src.workbench import spec

GROUPS = [
    ("할인율", ["rf_tenor", "mrp", "beta_u", "de", "kd", "srp"]),
    ("추정", ["g_start", "normal_margin", "recent_weight", "g_terminal", "scenario_width"]),
    ("Peer", ["peers"]),
    ("경로별", ["sotp_discount", "cash_adjust_mn", "nci_mn", "premium"]),
]
# KVI2 R3-9 (item 21): every field the engine keeps as a ratio of 1 and shows in % (spec.KIND 'pct') is typed in % -
# before, the P7-X2b fields (수렴 비율, D&A ÷ 매출, CAPEX ÷ 매출, RONIC, 관계기업 할인) showed 0.5 next to 7.49 (%).
# The stored value is the same ratio as before (50 typed -> 0.5 stored, tests/test_r3_9.py)
PCT_FIELDS = {f for f, k in spec.KIND.items() if k == "pct"}


def to_text(field: str, v) -> str:
    """Value -> text in the input box (% fields in percent)."""
    if v is None:
        return ""
    if field in PCT_FIELDS:
        return f"{float(v) * 100:.2f}"
    if field in ("beta_u", "de"):
        return f"{float(v):.3f}"
    if field in ("cash_adjust_mn", "nci_mn"):
        return f"{float(v):,.0f}"
    if field == "rf_tenor":
        return str(int(v))
    return str(v)


def parse(field: str, text: str):
    """Text typed by the user -> value for set_assumption. A text that is not a number is passed through unchanged so the
    range check gives its own message (spec.check: '숫자가 아님')."""
    t = str(text).strip().replace(",", "").replace("%", "").replace("배", "")
    try:
        v = float(t)
    except ValueError:
        return text
    if field in PCT_FIELDS:
        return v / 100
    if field == "rf_tenor":
        return int(v) if v.is_integer() else v
    return v


def rng_text(field: str) -> str:
    r = spec.rules().get(field) or {}
    from app.wb.i18n import t

    if field == "rf_tenor":
        return t("at.rng.tenor")
    if "min" in r:
        if field in PCT_FIELDS:
            return f"{r['min'] * 100:g}% ~ {r['max'] * 100:g}%"
        return f"{r['min']:g} ~ {r['max']:g}"
    if field in ("cash_adjust_mn", "nci_mn"):
        return t("at.rng.mn")
    return ""
