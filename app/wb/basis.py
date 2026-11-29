"""Data basis line next to the valuation date (KVI2 R3-5 3-2, config/r3_5.yaml item3.data_basis).

    info(cfg)          {year, period, as_of}: the LTM period of the config meta (meta.ltm) and the as-of date
    label(cfg)         '재무 기준: 2026 반기(LTM)' / 'Financials: 2026 H1 (LTM)'
    tip(cfg, mode)     tooltip: financial basis, price date (PC: KRX as-of / public: the user's input), rate date (ECOS)
    html(cfg, mode)    the label with its tooltip (kit.tip_wrap), for the home, the work head and the confirm card

The values come from the session's config (the draft meta written by the engine); the home page has no company and uses
the as-of date of the app (model.AS_OF) with the LTM period every public snapshot has (DEFAULT_LTM, tests/test_r3_5.py).
There is no automatic update yet (R7 planned): the line says what the numbers are based on, it does not refresh them.
"""

from __future__ import annotations

from app.wb.i18n import t

DEFAULT_LTM = {"year": 2026, "period": "H1"}  # = meta.ltm of every public snapshot (test); the home page has no config


def info(cfg: dict | None = None) -> dict:
    from app.wb import model as M

    meta = (cfg or {}).get("meta") or {}
    ltm = meta.get("ltm") or DEFAULT_LTM
    return {"year": int(ltm["year"]), "period": str(ltm["period"]), "as_of": str(meta.get("as_of") or M.AS_OF)}


def period(cfg: dict | None = None, lang: str | None = None) -> str:
    i = info(cfg)
    return t(f"basis.p.{i['period'].lower()}", lang, y=i["year"])


def label(cfg: dict | None = None, lang: str | None = None) -> str:
    return t("basis.fs", lang, fs=period(cfg, lang))


def tip(cfg: dict | None = None, mode: str = "pc", lang: str | None = None) -> str:
    i = info(cfg)
    key = "basis.tip_public" if mode == "public" else "basis.tip"
    # the rate is the as-of date's ECOS daily value (config risk_free.date_rule: the date, or the business day before)
    return t(key, lang, fs=period(cfg, lang), px=i["as_of"], rate=i["as_of"])


def html(cfg: dict | None = None, mode: str = "pc") -> str:
    from app.wb import kit

    return kit.tip_wrap(f'<span class="kv-basis">{kit.esc(label(cfg))}</span>', tip(cfg, mode))
