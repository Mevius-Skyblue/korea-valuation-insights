"""Screen wording by key, Korean and English (KVI2 R2, config/r2.yaml R2-4; spec docs/design/kvi_v4_design_spec.md 4절).

    t(key, **kw)     the text of `key` in the current language, `str.format(**kw)` applied when kw is given
    lang()           'ko' or 'en' for this run (KVI2 R3-8 order, pick()): ① ?lang= in the address ② the value chosen in
                     this session ③ the browser language (st.context.locale = navigator.language, else the first
                     Accept-Language entry): ko* -> 'ko', any other -> 'en' ④ 'ko'
    set_lang(code)   button callback: the session state and the address value (the menu's and the landing's 한 | EN)
Keys are `area.element[.detail]` (home.col.ps, state.empty.filter.title). The two dictionaries (app/wb/i18n_ko.py,
app/wb/i18n_en.py) must have the same keys (tests/test_r2.py). A key missing in English shows the Korean text, a key
missing everywhere shows the key itself; both are logged once per process (never a crash on the screen).
R2 moves only the new parts, the sample page and the name / logo texts to keys; the existing screen texts follow in R3,
the engine sentences (hold reasons, judgement items, peer reasons) in R4.
"""

from __future__ import annotations

import logging

from app.wb.i18n_en import EN
from app.wb.i18n_ko import KO

LANGS = ("ko", "en")
DICTS = {"ko": KO, "en": EN}
LOG = logging.getLogger("kvi.i18n")
MISSING: set[tuple[str, str]] = set()  # (lang, key) already logged


def _state():
    try:
        import streamlit as st
        from streamlit.runtime.scriptrunner_utils.script_run_context import get_script_run_ctx

        if get_script_run_ctx(suppress_warning=True) is None:
            return None
        return st
    except Exception:  # noqa: BLE001 - outside a Streamlit run (tests, scripts): Korean
        return None


def from_browser(locale: str | None, accept: str | None = None) -> str | None:
    """'ko' / 'en' from the browser's language (navigator.language, else the first Accept-Language entry); None when the
    browser sent neither. Why EN for every non-Korean language: a visitor from the English CV should not have to find the
    switch (KVI2 R3-8)."""
    v = (locale or "").strip() or ((accept or "").split(",")[0].split(";")[0].strip())
    if not v:
        return None
    return "ko" if v.lower().startswith("ko") else "en"


def pick(query: str | None, chosen: str | None, browser: str | None) -> str:
    """The language of a run from its three sources, in this order: the address, this session's choice, the browser."""
    for v in (query, chosen, browser):
        if v in LANGS:
            return v
    return "ko"


def _browser(st) -> str | None:
    try:
        loc = st.context.locale
    except Exception:  # noqa: BLE001 - no browser context (AppTest, scripts)
        loc = None
    acc = None
    if not loc:
        try:
            acc = st.context.headers.get("Accept-Language")
        except Exception:  # noqa: BLE001
            acc = None
    return from_browser(loc, acc)


def lang() -> str:
    """The language of this run (module doc). The address value and a choice are remembered in the session state
    ('lang'); the browser language is only a default (kept apart in '_lang_browser', so a choice always wins)."""
    st = _state()
    if st is None:
        return "ko"
    q = st.query_params.get("lang")
    if q in LANGS:
        st.session_state["lang"] = q
        return q
    chosen = st.session_state.get("lang")
    if chosen in LANGS:
        return chosen
    if "_lang_browser" not in st.session_state:
        b = _browser(st)
        if b is None:
            return "ko"  # no value yet (the next run may bring it)
        st.session_state["_lang_browser"] = b
    return pick(None, None, st.session_state.get("_lang_browser"))


def set_lang(code: str) -> None:
    st = _state()
    if st is None or code not in LANGS:
        return
    st.session_state["lang"] = code
    # KVI2 R6-0G (item 4): the chosen language is written in the address either way - without 「lang=ko」 a reload in an
    # English browser came back in English (the browser language is the default when the address says nothing)
    st.query_params["lang"] = code


def _miss(lg: str, key: str) -> None:
    if (lg, key) not in MISSING:
        MISSING.add((lg, key))
        LOG.warning("i18n: key %r missing in %s", key, lg)


def tn(key: str, n, lang_: str | None = None, **kw) -> str:
    """A count text: `key` + '.one' when the count is exactly 1 and that key exists (KVI2 R3-10: 「1 point to note」, not
    「1 points」 or 「point(s)」). Korean has no plural, so its '.one' keys repeat the main text."""
    lg = lang_ or lang()
    one = key + ".one"
    try:
        single = float(n) == 1
    except (TypeError, ValueError):
        single = False
    return t(one if single and one in DICTS.get(lg, KO) else key, lg, n=n, **kw)


def t(key: str, lang_: str | None = None, **kw) -> str:
    lg = lang_ or lang()
    s = DICTS.get(lg, KO).get(key)
    if s is None:
        _miss(lg, key)
        s = KO.get(key)
        if s is None:
            if lg != "ko":
                _miss("ko", key)
            s = key
    return s.format(**kw) if kw else s
