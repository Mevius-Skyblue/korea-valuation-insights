"""Number formats of the work screen, in one place (config/p7c2.yaml wording.numbers).

    won(v)      per-share and price values: whole 원 with thousands separators ("62,394원")
    eok(v)      amounts in 억원: 100억 or more whole, below that one decimal ("1,234억원", "56.7억원")
    mn_eok(v)   백만원 amounts shown as 억원
    pct(v, d)   ratios as % with d decimals (default 2) ("6.86%")
    pp(v, d)    differences in %p
    beta(v)     3 decimals; times(v) multiples ("1.23배"); shares(n) share counts ("24,157,223주")
Missing values (None, NaN, inf) show as "—" (never 0).
KVI2 R2 adds language-aware forms (won_l, amt_l, unit_l, mult_l, pp_l, pct_l, per_share_l): Korean or English (KRW bn / mn,
1.15x, pp), a DCF value per share at or below zero as '0 이하' + the computed value and the reason for its tooltip.
"""

from __future__ import annotations

import math

NA = "—"


def ok(v) -> bool:
    try:
        return v is not None and math.isfinite(float(v))
    except (TypeError, ValueError):
        return False


def won(v, unit: bool = True, sign: bool = False) -> str:
    if not ok(v):
        return NA
    s = f"{float(v):+,.0f}" if sign else f"{float(v):,.0f}"
    return s + ("원" if unit else "")


def eok(v, unit: bool = True) -> str:
    if not ok(v):
        return NA
    v = float(v)
    if abs(v) < 0.05:
        v = 0.0
    s = f"{v:,.0f}" if abs(v) >= 100 else f"{v:,.1f}"
    return s + ("억원" if unit else "")


def mn_eok(v, unit: bool = True) -> str:
    return eok(float(v) / 100 if ok(v) else None, unit)


def pct(v, d: int = 2, sign: bool = False) -> str:
    if not ok(v):
        return NA
    s = (f"{float(v) * 100:+.{d}f}" if sign else f"{float(v) * 100:.{d}f}") + "%"
    return s.replace("-", "−")  # KVI2 R3-10 (1-C 81): the screen's minus sign (−), never a hyphen


def pp(v, d: int = 1) -> str:
    if not ok(v):
        return NA
    return pp_en(f"{float(v) * 100:+.{d}f}%p")


def pp_en(s, lang: str | None = None):
    """KVI2 R6-0F (prompt section 1): a ratio difference on an English screen is written 「pp」 - 「±1%p」 -> 「±1pp」,
    「+1%p → −579」 -> 「+1pp → −579」. Korean screens keep 「%p」. Non-strings pass through."""
    if not isinstance(s, str) or "%p" not in s:
        return s
    try:
        en = _lg(lang) == "en"
    except Exception:  # noqa: BLE001 - outside Streamlit: Korean
        en = False
    return s.replace("%p", "pp") if en else s


def beta(v) -> str:
    return f"{float(v):.3f}" if ok(v) else NA


def times(v, d: int = 2) -> str:
    return f"{float(v):,.{d}f}배" if ok(v) else NA


def multiple(v, d: int = 1) -> str:
    """A valuation multiple: ≤ 0 (negative EBITDA, earnings or EV) is N/M, as in the engine."""
    if not ok(v):
        return NA
    return f"{float(v):,.{d}f}배" if float(v) > 0 else "N/M"


def shares(n) -> str:
    return f"{int(n):,}주" if ok(n) else NA


def days(v) -> str:
    return f"{float(v):,.1f}일" if ok(v) else NA


# ---------------------------------------------------------------- P7-U1 table formats (config/p7u.yaml number_format)
MINUS = "−"


def amt(v, mn: bool = False, paren: bool = True) -> str:
    """An amount in 억원 (mn=True: 백만원, x 100) as a whole number; negatives in parentheses."""
    if not ok(v):
        return NA
    x = float(v) * (100 if mn else 1)
    s = f"{abs(x):,.0f}"
    if s == "0":
        return "0"
    return (f"({s})" if paren else MINUS + s) if x < 0 else s


def unit(mn: bool = False) -> str:
    return "백만원" if mn else "억원"


def won0(v, paren: bool = False) -> str:
    """Per-share and price values: whole 원 without the unit."""
    if not ok(v):
        return NA
    x = float(v)
    s = f"{abs(x):,.0f}"
    if x < 0 and s != "0":
        return f"({s})" if paren else MINUS + s
    return s


def x_(v) -> str:
    """A multiple: 1 decimal + 'x' (below 1x: 2 decimals); <= 0 or missing -> '계산 불가'."""
    if not ok(v) or float(v) <= 0:
        return "계산 불가"
    return f"{float(v):,.2f}x" if float(v) < 1 else f"{float(v):,.1f}x"


def p1(v, d: int = 1, paren: bool = False) -> str:
    """A ratio as % with d decimals (table default 1); negatives in parentheses when paren."""
    if not ok(v):
        return NA
    x = float(v) * 100
    s = f"{abs(x):.{d}f}%"
    if x < 0 and float(f"{abs(x):.{d}f}") != 0:
        return f"({s})" if paren else MINUS + s
    return s


def signed(d, zero: str = "±0") -> str:
    """A per-share difference with its sign, '±0' when |d| < 0.5."""
    if not ok(d):
        return NA
    if abs(float(d)) < 0.5:
        return zero
    return ("+" if float(d) > 0 else MINUS) + f"{abs(float(d)):,.0f}"


def pct_signed(v, d: int = 1) -> str:
    """A premium with its sign and one decimal."""
    if not ok(v):
        return NA
    x = float(v) * 100
    return ("+" if x >= 0 else MINUS) + f"{abs(x):.{d}f}%"


def kst(at, clock: bool = False) -> str:
    """P7-U3 U3-2c: a time written by the server as Korean time ('YYYY-MM-DD HH:MM', or 'HH:MM' with clock=True).
    KVI2 N2 C3: one function for the screen and the outputs (src/workbench/display.kst)."""
    from src.workbench.display import kst as _kst

    return _kst(at, clock)


# ---------------------------------------------------------------- KVI2 R2 language-aware formats (spec 3절·4절)
# lang 'ko' | 'en' (None = the page's language, app/wb/i18n.lang). Amounts are given in 억원 as everywhere on the screen;
# English writes KRW bn (1억원 = 0.1bn) or KRW mn (1억원 = 100mn). Negative numbers use the minus sign '−'.


def _lg(lang):
    if lang:
        return lang
    from app.wb.i18n import lang as _cur

    return _cur()


def period(label, lang=None) -> str:
    """KVI2 W1 item 18: a period name as a Korean screen writes it (2H26E -> 2026년 하반기, 2027E -> 2027년, FY2025A /
    FY2025 -> 2025년; src/report/wording.period_ko, the report's rule); English screens keep the label as it is. Only the
    drawn text changes - values.py labels and the snapshots stay."""
    import re

    from src.report.wording import period_ko

    s = str(label or "")
    if _lg(lang) == "en" or not s:
        return s
    return period_ko(re.sub(r"(?<![A-Za-z0-9])FY(20\d{2})A?(?![A-Za-z0-9])", r"\1년", s))


def _neg(s: str, x: float) -> str:
    return (MINUS + s) if x < 0 and s.strip("0.,") else s


def won_l(v, lang=None, unit: bool = True) -> str:
    """Per-share and price values in whole 원: '7,361원' / 'KRW 7,361' (unit=False: the number only)."""
    if not ok(v):
        return NA
    x = float(v)
    s = _neg(f"{abs(x):,.0f}", x)
    if not unit:
        return s
    return f"KRW {s}" if _lg(lang) == "en" else f"{s}원"


def amt_l(v, lang=None, mn: bool = False) -> str:
    """An amount given in 억원: '1,505억원' (100억 and more whole, below one decimal) / 'KRW 150.5bn'; mn=True:
    '150,500백만원' / 'KRW 150,500mn'."""
    if not ok(v):
        return NA
    x = float(v)
    en = _lg(lang) == "en"
    if mn:
        s = _neg(f"{abs(x) * 100:,.0f}", x)
        return f"KRW {s}mn" if en else f"{s}백만원"
    if en:
        return f"KRW {_neg(f'{abs(x) / 10:,.1f}', x)}bn"
    return _neg(f"{abs(x):,.0f}" if abs(x) >= 100 else f"{abs(x):,.1f}", x) + "억원"


def unit_l(lang=None, mn: bool = False) -> str:
    """The unit label of the amounts: 억원 / 백만원 / KRW bn / KRW mn."""
    if _lg(lang) == "en":
        return "KRW mn" if mn else "KRW bn"
    return "백만원" if mn else "억원"


def mult_l(v, lang=None, d: int = 2) -> str:
    """A multiple: '1.15배' / '1.15x'; <= 0 is not a multiple ('계산 불가' / 'n/m')."""
    if not ok(v):
        return NA
    if float(v) <= 0:
        return "n/m" if _lg(lang) == "en" else "계산 불가"
    return f"{float(v):,.{d}f}" + ("x" if _lg(lang) == "en" else "배")


def pp_l(v, lang=None, d: int = 1) -> str:
    """A difference of two ratios in percentage points, signed: '+1.2%p' / '+1.2pp'."""
    if not ok(v):
        return NA
    x = float(v) * 100
    s = ("+" if x >= 0 else MINUS) + f"{abs(x):.{d}f}"
    return s + ("pp" if _lg(lang) == "en" else "%p")


def pct_l(v, lang=None, d: int = 1) -> str:
    """A ratio as %: '11.9%' (same in both languages)."""
    if not ok(v):
        return NA
    x = float(v) * 100
    return _neg(f"{abs(x):.{d}f}", x) + "%"


def per_share_l(v, lang=None, reason: str | None = None) -> tuple[str, str]:
    """A DCF value per share for tables and key figures: (text, tooltip). At or below zero the text is '0 이하' / '≤ 0'
    and the tooltip holds the computed value and the reason (spec 5.3, decided 2026-11-28); above zero (formatted, '')."""
    from app.wb.i18n import t

    lg = _lg(lang)
    if not ok(v):
        return NA, ""
    if float(v) <= 0:
        why = reason or t("num.nonpos_reason", lg)
        return t("num.nonpos", lg), t("num.nonpos_tip", lg, value=won_l(v, lg), reason=why)
    return won_l(v, lg), ""
