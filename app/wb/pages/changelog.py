"""In-app changelog page ?p=changelog (KVI2 R2, config/r2.yaml R2-6): CHANGELOG.md as it is, with the current version.

Linked once at the end of the documents list of the ⋯ menu (app/wb/shell.py). It needs no session.
"""

from __future__ import annotations

import streamlit as st

from app.wb import kit, version
from app.wb.i18n import t


def render(c=None) -> None:
    kit.inject()
    st.markdown(kit.brand(), unsafe_allow_html=True)
    st.markdown(f"<h1>{kit.esc(t('changelog.title'))}</h1>", unsafe_allow_html=True)
    v = version.version()
    if v:
        st.markdown(f'<p class="kv-check-h">{kit.esc(t("changelog.version", v=v))}</p>', unsafe_allow_html=True)
    text = version.changelog()
    if not text:
        st.info(t("changelog.missing"))
        return
    body = text.split("\n", 1)[1] if text.startswith("# ") else text  # the page has its own title
    st.markdown(body.replace("~", "\\~"))  # '~' would strike through (P6-B1)
    st.markdown(f'<div class="kv-foot">{kit.esc(t("app.footer"))}</div>', unsafe_allow_html=True)
