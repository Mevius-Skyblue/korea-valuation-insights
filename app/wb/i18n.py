"""Screen wording by key, Korean and English (KVI2 R2, config/r2.yaml R2-4; spec docs/design/kvi_v4_design_spec.md 4절).

    t(key, **kw)     the text of `key` in the current language, `str.format(**kw)` applied when kw is given
    lang()           'ko' (default) or 'en': the address value ?lang=en, kept in the session state for later runs
    set_lang(code)   button callback: the session state and the address value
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


def lang() -> str:
    """The language of this run: ?lang= in the address wins (and is remembered), else the remembered one, else 'ko'."""
    st = _state()
    if st is None:
        return "ko"
    q = st.query_params.get("lang")
    if q in LANGS:
        st.session_state["lang"] = q
        return q
    v = st.session_state.get("lang", "ko")
    return v if v in LANGS else "ko"


def set_lang(code: str) -> None:
    st = _state()
    if st is None or code not in LANGS:
        return
    st.session_state["lang"] = code
    if code == "ko":
        st.query_params.pop("lang", None)
    else:
        st.query_params["lang"] = code


def _miss(lg: str, key: str) -> None:
    if (lg, key) not in MISSING:
        MISSING.add((lg, key))
        LOG.warning("i18n: key %r missing in %s", key, lg)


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
