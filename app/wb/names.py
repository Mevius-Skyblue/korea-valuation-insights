"""KVI2 R6-0F (prompt section 2): company names on English screens = the DART English name in display form.

    en(name, code=None)    the English display name of a Korean company name (or a stock code), '' when unknown
    co(name, code=None)    what a screen shows: English screens -> en() or the Korean name when unknown; Korean -> name
    co_text(text)          a text with 「이름(종목코드)」 / registered names - every known company name in English (English only)
    exceptions()           Korean names without an English name (shown in Korean, listed in the report)

Sources (no API, both made from the stored DART cache): app/data/company_names.json (the 190 public companies - also the
search list, so it stays 190) and app/data/names_en.json (the other companies the screens name: peers, peer search
candidates, listed subsidiaries / associates). Display form: app.wb.suggest.display_en (one rule for every company).
"""

from __future__ import annotations

import functools
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NAMES_EN = ROOT / "app" / "data" / "names_en.json"
NAME_CODE = re.compile(r"([^\s(),·:;][^(),·:;]*?)\((\d{6})\)")


@functools.lru_cache(maxsize=1)
def _maps() -> tuple[dict[str, str], dict[str, str], tuple[str, ...]]:
    """({Korean name: English}, {stock code: English}, Korean names without English)."""
    from app.wb.suggest import _names, english

    by_ko, by_code = {}, {}
    for code, x in _names().items():
        e = english(code)  # KVI2 R6-0G: the R3-10 alias first (「UNISEM」), else the DART display name
        if e:
            by_code[code] = e
            if x.get("name"):
                by_ko.setdefault(x["name"], e)
    try:
        d = json.loads(NAMES_EN.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    for code, x in (d.get("names") or {}).items():
        if x.get("en"):
            by_code.setdefault(code, x["en"])
            for ko in x.get("ko_all") or [x.get("ko") or ""]:  # every spelling the screens use
                by_ko.setdefault(ko, x["en"])
    for code, kos in (d.get("ko_190") or {}).items():  # other spellings of the 190 public companies
        if code in by_code:
            for ko in kos:
                by_ko.setdefault(ko, by_code[code])
    by_ko.pop("", None)
    return by_ko, by_code, tuple(d.get("missing_ko") or ())


def _lang() -> str:
    try:
        from app.wb.i18n import lang

        return lang()
    except Exception:  # noqa: BLE001 - outside Streamlit (scripts, tests): Korean
        return "ko"


def en(name: str | None, code: str | None = None) -> str:
    by_ko, by_code, _ = _maps()
    if code and str(code) in by_code:
        return by_code[str(code)]
    return by_ko.get(str(name or "").strip(), "")


def co(name: str | None, code: str | None = None, lang: str | None = None) -> str:
    """The company name a screen shows (English screens: the DART English name when there is one)."""
    if (lang or _lang()) != "en":
        return str(name or "")
    return en(name, code) or str(name or "")


def co_text(text: str | None, lang: str | None = None) -> str:
    """English screens: 「이름(123456)」 -> 「English(123456)」 and every whole known name in a ' · ' / ', ' list."""
    s = str(text or "")
    if (lang or _lang()) != "en" or not s:
        return s
    s = NAME_CODE.sub(lambda m: f"{en(m.group(1), m.group(2)) or m.group(1)}({m.group(2)})", s)
    by_ko = _maps()[0]
    parts = re.split(r"(\s·\s|,\s|:\s)", s)
    return "".join(by_ko.get(p.strip(), p) if p.strip() in by_ko else p for p in parts)


def exceptions() -> tuple[str, ...]:
    return _maps()[2]
