"""The landing page - the public app's first screen (KVI2 R3-6, config/r3_6.yaml item1; confirmed mockup
docs/design/mockups/src/landing.dc.html, wording app/wb/i18n_x_landing.py).

When it shows (app/wb/nav.state): an address with neither `p` nor `sid` in public mode, or `?p=landing` (the target of the
logo + name at the top left of every screen, app/wb/rail.py). A bookmark with `sid` skips it; the menu's 회사 goes to the
company list (?p=start).

Order: top bar (logo, 회사 목록 · 이용 안내 · 방법론 · 검증 결과 / 한 | EN, GitHub, [회사 찾아보기]) / hero (welcome line, two-line title,
sub, search + 찾기, examples, meta line, screenshot of the 유니셈 summary) / 얻는 것 3 / 흐름 3 rows (text + screenshot,
alternating) + the 이용 안내 note / 공개 3 cards / 자주 묻는 질문 6 / closing call (dark band) / footer.

Why it is built this way (for a reader of the code):
- every move is a Streamlit button with nav.go as callback, never an <a href> inside the app: a link reloads the page,
  which starts a new browser session, and the public workspace (the open company, the saved judgements) lives in that
  session's state (app/wb/public_ui.begin). Only GitHub and the feedback page (outside the app) are plain links.
- no st.dataframe and no company data are loaded here (search uses the list rows only when 찾기 is pressed), so the first
  screen is lighter than the company list (speed rule in config/r3_6.yaml).
- the screenshots are real captures (scripts/audit/landing_shots.py), one set per language, served by Streamlit's static
  file serving from app/static/landing/ (not inlined: the page stays small).
- the FAQ is native <details>/<summary> (keyboard: Tab, Enter / Space) with aria-expanded kept in sync by a few lines of
  script in the app document (_FAQ_JS), and the first question open as in the mockup.
- colours are tokens only (app/wb/tokens.V4); the mockup's old grey is text_3 now.
"""

from __future__ import annotations

import functools
import json
from pathlib import Path

import streamlit as st

from app.wb import kit, nav
from app.wb import tokens as K
from app.wb.i18n import lang, set_lang, t

EXAMPLE = "036200"  # 유니셈 (the example company of the README and the usability tasks)
FEEDBACK_URL = "/issues/new"  # appended to text.REPO_URL (has_issues = true, checked 2026-11-29)
FEEDBACK_TITLE = {"ko": "[KVI] 의견: ", "en": "[KVI] Feedback: "}  # KVI2 R3-10 (1-C 61): the new issue's title filled in
# KVI2 R3-9 (item 53, user decision): 「의견 보내기」 is a mail - a visitor without a GitHub account can write too; the
# GitHub issue form stays beside it, small. The subject says where the mail comes from (EN: [KVI] Feedback).
FEEDBACK_MAIL = "luxe0703@gmail.com"
FEEDBACK_SUBJECT = {"ko": "[KVI] 의견", "en": "[KVI] Feedback"}


def feedback_mailto(lg: str | None = None) -> str:
    from urllib.parse import quote

    return f"mailto:{FEEDBACK_MAIL}?subject={quote(FEEDBACK_SUBJECT.get(lg or lang(), FEEDBACK_SUBJECT['ko']))}"
SHOTS = ("hero", "r1", "r2", "r3")  # app/static/landing/<shot>_<lang>.webp
SHOT_DEFAULT = (1120, 760)  # px when app/static/landing/shots.json has no entry (sizes written by landing_shots.py)
FAQ_N = 6
# text / background pairs used on this page (tests/test_r3_6.py: each >= 4.5:1)
PAIRS = [
    ("text", "bg"), ("text_2", "bg"), ("text_3", "bg"), ("text", "card"), ("text_2", "card"), ("text_3", "card"),
    ("text", "accent_bg"), ("text_2", "accent_bg"), ("text_3", "accent_bg"), ("accent", "card"), ("accent", "bg"),
    ("accent", "accent_bg"), ("accent_bg_text", "card"), ("accent_bg_text", "accent_bg"), ("card", "accent"),
    ("rail_text", "rail_bg"), ("rail_text_2", "rail_bg"), ("pass", "card"),
]  # fmt: skip


# ---------------------------------------------------------------- actions (button callbacks)


def norm(x: str) -> str:
    return str(x).strip().lower().replace(" ", "")


def search_target(q: str, rows: list[dict]) -> tuple[str, str]:
    """('open', code) when exactly one company matches the query exactly (name without spaces / case, or the stock code)
    and it can be opened (pass / hold); else ('list', q): several or partial matches -> the company list with the query,
    no match -> the same list, which then shows the 「190곳 밖」 card (home.empty_kind)."""
    from app.wb import suggest

    if not suggest.norm(q):
        return ("list", "")
    exact = suggest.exact(q, rows)  # KVI2 R3-10: Korean / English name, alias or code, one normalisation
    if len(exact) == 1 and exact[0]["status"] in ("pass", "hold"):
        return ("open", exact[0]["code"])
    return ("list", q.strip())


def _to(page: str) -> None:
    nav.go(page)  # the sid stays in the address (a return to the work keeps the session)


def _list(q: str = "") -> None:
    st.session_state["home_q"] = q
    st.session_state["home_status"] = "all"
    st.session_state["home_market"] = "all"
    nav.go("start")


def _open(code: str) -> None:
    st.session_state["_lp_start"] = code  # opened in the next run's body (the start shows its progress box there)


def _search() -> None:
    from app.wb.pages import home

    kind, v = search_target(st.session_state.get("lp_q") or "", home.rows())
    if kind == "open":
        _open(v)
    else:
        _list(v)


def to_landing() -> None:
    """The logo's callback (every screen): the landing page, the sid kept in the address."""
    st.session_state.pop("drawer_open", None)
    nav.go("landing")


# ---------------------------------------------------------------- page


@functools.cache
def _tag(file: str) -> str:
    """The first 8 characters of the picture's sha256 (read once per app start), '' when the file is missing."""
    import hashlib

    try:
        return hashlib.sha256((Path(__file__).resolve().parents[2] / "static" / "landing" / file).read_bytes()).hexdigest()[:8]
    except OSError:
        return ""


def shot(name: str, lg: str | None = None) -> str:
    """Address of a picture. KVI2 R6-2c2b-2b2 item 13: `?v=` + its content tag, so a browser that kept the old picture asks for
    the new one exactly when the picture changed (the static server ignores the query)."""
    lg = lg or lang()
    file = f"{name}_{lg}.webp"
    v = _tag(file)
    return f"app/static/landing/{file}" + (f"?v={v}" if v else "")


@functools.lru_cache(maxsize=1)
def sizes() -> dict:
    """{'hero_ko': [w, h], ...} of the captured images (width / height attributes: no layout jump while they load)."""
    f = Path(__file__).resolve().parents[2] / "static" / "landing" / "shots.json"
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _img(name: str, eager: bool = False) -> str:
    w, h = sizes().get(f"{name}_{lang()}", SHOT_DEFAULT)
    return (
        f'<img src="{shot(name)}" alt="{kit.attr(t("landing.alt." + name))}" width="{w}" height="{h}" '
        f'loading="{"eager" if eager else "lazy"}" decoding="async">'
    )


def _faq_html() -> str:
    items = []
    for i in range(1, FAQ_N + 1):
        op = i == 1
        items.append(
            f'<details name="kv-lp-faq"{" open" if op else ""}><summary aria-expanded="{"true" if op else "false"}">'
            f'<span>{kit.esc(t(f"landing.q{i}"))}</span><i aria-hidden="true"></i></summary>'
            f"<p>{kit.esc(t(f'landing.a{i}'))}</p></details>"
        )
    return f'<div class="kv-lp-faq">{"".join(items)}</div>'


_FAQ_JS = r"""
(function () {
  var D = window.document;
  function sync() { D.querySelectorAll('.kv-lp-faq details').forEach(function (d) {
    var s = d.querySelector('summary'); if (s) s.setAttribute('aria-expanded', d.open ? 'true' : 'false'); }); }
  D.addEventListener('toggle', function (e) { if (e.target.closest && e.target.closest('.kv-lp-faq')) sync(); }, true);
  // leaving the landing (a button moved to another page): start that page at the top, not at the landing's scroll position
  var on = !!D.querySelector('.st-key-lp_root');
  new window.MutationObserver(function () {
    sync();
    var now = !!D.querySelector('.st-key-lp_root');
    if (on && !now) { var m = D.querySelector('section.stMain') || D.querySelector('[data-testid="stMain"]'); if (m) m.scrollTop = 0; window.scrollTo(0, 0); }
    on = now;
  }).observe(D.body, { childList: true, subtree: true });
  sync();
})();
"""


def _faq_script() -> None:
    """Puts _FAQ_JS into the app document once (zero-height same-origin iframe, as app/wb/client.inject)."""
    import json

    boot = (
        "(function(){var P=window.parent;if(P.__kvlp)return;P.__kvlp=1;var s=P.document.createElement('script');"
        f"s.textContent={json.dumps(_FAQ_JS)};P.document.head.appendChild(s);}})();"
    )
    with st.container(key="lp_js"):
        st.iframe("<script>" + boot.replace("</", "<\\/") + "</script>", height=1)


def _brand() -> str:
    return f'<div class="kv-lp-brand">{K.logo(28, t("app.logo_label"))}<b>{kit.esc(t("app.name"))}</b></div>'


def top_bar() -> None:
    from app.wb import text as tx

    with st.container(key="lp_top", horizontal=True, vertical_alignment="center", gap="small"):
        st.markdown(_brand(), unsafe_allow_html=True)
        with st.container(key="lp_nav", horizontal=True, vertical_alignment="center", gap="small"):
            for k, page in (("companies", "start"), ("guide", "ref_guide"), ("method", "ref_method"), ("valid", "ref_valid")):
                if page == "start":
                    st.button(t(f"landing.nav_{k}"), key=f"lp_nav_{k}", type="tertiary", on_click=_list)
                else:
                    st.button(t(f"landing.nav_{k}"), key=f"lp_nav_{k}", type="tertiary", on_click=_to, args=(page,))
        with st.container(key="lp_right", horizontal=True, vertical_alignment="center", gap="small"):
            lang_switch()
            st.markdown(
                f'<a class="kv-lp-gh" href="{tx.REPO_URL}" target="_blank" rel="noopener">{kit.esc(t("landing.github"))}</a>',
                unsafe_allow_html=True,
            )
            st.button(t("landing.open_app"), key="lp_open_top", type="primary", on_click=_list)


def lang_switch() -> None:
    """KVI2 R3-8: 「한 | EN」 in the top bar - the same control and value as the app menu's language (i18n.set_lang: the
    session state and ?lang=en), so the company list and the work screens stay in the language picked here. A segmented
    control, not a link: a link would reload the page and lose the browser session (module doc)."""
    key = "lp_lang"
    st.session_state[key] = lang()
    st.segmented_control(
        t("lang.label"), ["ko", "en"], format_func=lambda x: t(f"lang.{x}"), key=key,
        on_change=lambda: set_lang(st.session_state.get(key) or "ko"), label_visibility="collapsed", required=True,
    )  # fmt: skip


def hero() -> None:
    with st.container(key="lp_hero"):
        a, b = st.columns([1.05, 0.95], gap="large", vertical_alignment="center")
        with a:
            st.markdown(
                f'<div class="kv-lp-eyebrow"><span></span>{kit.esc(t("landing.eyebrow"))}</div>'
                f'<h1 class="kv-lp-h1">{kit.esc(t("landing.h1a"))}<br><em>{kit.esc(t("landing.h1b"))}</em></h1>'
                f'<p class="kv-lp-sub">{kit.esc(t("landing.sub"))}</p>',
                unsafe_allow_html=True,
            )
            with st.form("lp_search", border=False, enter_to_submit=True):
                with st.container(key="lp_sbox", horizontal=True, vertical_alignment="center", gap="small"):
                    st.text_input(
                        t("landing.search"), key="lp_q", placeholder=t("landing.search"), label_visibility="collapsed",
                        icon=":material/search:",
                    )  # fmt: skip
                    st.form_submit_button(t("landing.find"), type="primary", on_click=_search)
            with st.container(key="lp_try", horizontal=True, vertical_alignment="center", gap="small"):
                st.markdown(f'<span class="kv-lp-try">{kit.esc(t("landing.try_label"))}</span>', unsafe_allow_html=True)
                st.button(f"{t('landing.ex1')} →", key="lp_ex1", on_click=_open, args=(EXAMPLE,))
                st.button(f"{t('landing.all_list')} →", key="lp_all", type="tertiary", on_click=_list)
            meta = '<span aria-hidden="true">·</span>'.join(f"<span>{kit.esc(t(f'landing.meta{i}'))}</span>" for i in range(1, 5))
            st.markdown(f'<div class="kv-lp-meta">{meta}</div>', unsafe_allow_html=True)
        with b:
            st.markdown(
                f'<div class="kv-lp-shot kv-lp-hero-shot"><div class="kv-lp-back"></div><div class="kv-lp-frame">{_img("hero", True)}</div>'
                f'<div class="kv-lp-badge"><span>✓</span><div><b>{kit.esc(t("landing.badge"))}</b>'
                f"<small>{kit.esc(t('landing.badge2'))}</small></div></div></div>",
                unsafe_allow_html=True,
            )


def features() -> None:
    cards = "".join(
        f'<div><div class="kv-lp-ft"><span aria-hidden="true">{ic}</span><b>{kit.esc(t(f"landing.f{i}t"))}</b></div>'
        f'<p>{kit.esc(t(f"landing.f{i}d"))}</p></div>'
        for i, ic in ((1, "⚙"), (2, "↕"), (3, "▤"))
    )
    with st.container(key="lp_feat"):
        st.markdown(
            f'<h2 class="kv-lp-h2">{kit.esc(t("landing.s2_title"))}</h2><div class="kv-lp-grid3">{cards}</div>',
            unsafe_allow_html=True,
        )


def flow() -> None:
    rows = []
    for i, name in ((1, "r1"), (2, "r2"), (3, "r3")):
        tag = f'<div class="kv-lp-tag">{kit.esc(t("landing.v3tag"))}</div>' if name == "r3" else ""
        rows.append(
            f'<div class="kv-lp-row{" kv-lp-flip" if i == 2 else ""}"><div class="kv-lp-txt"><div class="kv-lp-n">0{i}</div>'
            f'<h3>{kit.esc(t(f"landing.r{i}t"))}</h3><p>{kit.esc(t(f"landing.r{i}d"))}</p></div>'
            f'<div class="kv-lp-shot"><div class="kv-lp-frame">{_img(name)}</div>{tag}</div></div>'
        )
    with st.container(key="lp_flow"):
        st.markdown(f'<h2 class="kv-lp-h2">{kit.esc(t("landing.s5_title"))}</h2>{"".join(rows)}', unsafe_allow_html=True)
        with st.container(key="lp_guide", horizontal=True, vertical_alignment="center", gap="small"):
            st.markdown(
                '<div class="kv-lp-gnote"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
                'stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"></circle>'
                f'<path d="M12 11v5M12 8h.01"></path></svg><span>{kit.esc(t("landing.guide_note"))}</span></div>',
                unsafe_allow_html=True,
            )
            st.button(t("landing.guide_link"), key="lp_guide_go", type="tertiary", on_click=_to, args=("ref_guide",))


def open_cards() -> None:
    from app.wb import text as tx

    with st.container(key="lp_open"):
        st.markdown(
            f'<h2 class="kv-lp-h2">{kit.esc(t("landing.s4_title"))}</h2><p class="kv-lp-lead">{kit.esc(t("landing.s4_sub"))}</p>',
            unsafe_allow_html=True,
        )
        cols = st.columns(3, gap="medium")
        for col, (i, ic, page) in zip(cols, ((1, "≡", "ref_method"), (2, "✓", "ref_valid"), (3, "{ }", None)), strict=True):
            with col, st.container(key=f"lp_card{i}"):
                st.markdown(
                    f'<div class="kv-lp-ct"><span aria-hidden="true">{kit.esc(ic)}</span><b>{kit.esc(t(f"landing.o{i}t"))}</b></div>'
                    f'<p class="kv-lp-cd">{kit.esc(t(f"landing.o{i}d"))}</p>',
                    unsafe_allow_html=True,
                )
                if page:
                    st.button(t(f"landing.o{i}l"), key=f"lp_card{i}_go", type="tertiary", on_click=_to, args=(page,))
                else:
                    st.markdown(
                        f'<a class="kv-lp-clink" href="{tx.REPO_URL}" target="_blank" rel="noopener">{kit.esc(t(f"landing.o{i}l"))}</a>',
                        unsafe_allow_html=True,
                    )


def faq() -> None:
    with st.container(key="lp_faq"):
        st.markdown(f'<h2 class="kv-lp-h2 kv-lp-c">{kit.esc(t("landing.faq_title"))}</h2>{_faq_html()}', unsafe_allow_html=True)


def cta() -> None:
    with st.container(key="lp_cta"):
        st.markdown(
            f'<div class="kv-lp-ctat">{kit.esc(t("landing.cta_title"))}</div><p class="kv-lp-ctas">{kit.esc(t("landing.cta_sub"))}</p>',
            unsafe_allow_html=True,
        )
        with st.container(key="lp_cta_b", horizontal=True, horizontal_alignment="center", gap="small"):
            st.button(t("landing.open_app"), key="lp_open_cta", type="primary", on_click=_list)
            st.button(t("landing.cta_ex"), key="lp_ex_cta", on_click=_open, args=(EXAMPLE,))


def footer() -> None:
    from app.wb import text as tx

    with st.container(key="lp_foot", horizontal=True, vertical_alignment="center", gap="small"):
        st.markdown(
            f'<div class="kv-lp-fl"><b>{kit.esc(t("app.name"))}</b><span>{kit.esc(t("landing.foot1"))}</span>'
            f'<span>{kit.esc(t("landing.foot2"))}</span><span>{kit.esc(t("landing.foot3"))}</span></div>',
            unsafe_allow_html=True,
        )
        with st.container(key="lp_foot_r", horizontal=True, vertical_alignment="center", gap="small"):
            st.button(t("landing.nav_limits"), key="lp_limits", type="tertiary", on_click=_to, args=("ref_limits",))
            from urllib.parse import quote

            # KVI2 R3-10 (1-C 61): the mail link opens the mail program in place (a new tab stayed empty without one)
            # and the address is written out to copy; the GitHub issue opens with its title filled in; English shows
            # one GitHub link (1-B 29)
            gh = f"{tx.REPO_URL}{FEEDBACK_URL}?title={quote(FEEDBACK_TITLE.get(lang(), FEEDBACK_TITLE['ko']))}"
            st.markdown(
                f'<div class="kv-lp-fr"><a href="{kit.attr(feedback_mailto())}" target="_self">{kit.esc(t("landing.fb_link"))}</a>'
                f'<span class="kv-lp-mail">{kit.esc(FEEDBACK_MAIL)}</span>'
                f'<a class="kv-lp-fgh" href="{kit.attr(gh)}" target="_blank" rel="noopener">{kit.esc(t("landing.fb_gh"))}</a>'
                + ("" if lang() == "en" else f'<a href="{tx.REPO_URL}" target="_blank" rel="noopener">{kit.esc(t("landing.github"))}</a>')
                + "</div>",
                unsafe_allow_html=True,
            )


def render(c: nav.Ctx) -> None:
    from app.wb import shell

    try:  # the browser tab title of the landing (Streamlit allows a later set_page_config call to override)
        st.set_page_config(page_title=t("landing.page_title"))
    except Exception:  # noqa: BLE001 - an older Streamlit: the entry's title stays
        pass
    st.markdown(f"<style>{css()}{kit.fix_css()}</style>", unsafe_allow_html=True)
    code = st.session_state.pop("_lp_start", None)
    if code:  # an example or an exact search hit: the same open as a company-list row (KVI2 R3-9: its latest session in
        # this browser, else a new one; ends with a rerun)
        shell.open_company(code, c.mode)
    with st.container(key="lp_root"):
        top_bar()
        hero()
        features()
        flow()
        open_cards()
        faq()
        cta()
        footer()
    _faq_script()
    from app.wb.pages import home

    home.suggest_data(home.rows())  # KVI2 R3-10 (section 3): the suggestion list under the landing search box


def css() -> str:
    """The landing's look (tokens only; the mockup's sizes, Pretendard weights 400/500/700)."""
    v, r = K.V4, K.V4_RADIUS
    x = "max(20px, calc((100% - 1136px) / 2))"  # side padding: content 1136 px wide (mockup max-width 1200 - 2 x 32)
    return f"""
header[data-testid="stHeader"] {{ display: none !important; }}
section[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"] {{ display: none !important; }}
.stApp, .stMain {{ background: {v["bg"]}; }}
[data-testid="stMainBlockContainer"] {{ max-width: none !important; padding: 0 !important; }}
[data-testid="stMainBlockContainer"] > div > [data-testid="stVerticalBlock"] {{ gap: 0 !important; }}
[data-testid="stElementContainer"]:has(> [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"] > style:only-child) {{ display: none; }}
.st-key-lp_root {{ gap: 0 !important; color: {v["text"]}; font-variant-numeric: tabular-nums; }}
/* 보정 C1: Korean words wrap between words (「판단만」 not 「판/단만」); long English words and numbers may still break */
.stApp, .st-key-lp_root, .st-key-lp_root * {{ word-break: keep-all !important; overflow-wrap: break-word !important; }}
.st-key-lp_root [data-testid="stMarkdownContainer"] {{ margin-bottom: 0 !important; }}
.st-key-lp_root [data-testid="stMarkdownContainer"] p {{ margin: 0; }}
.st-key-lp_root h1, .st-key-lp_root h2, .st-key-lp_root h3 {{ padding: 0 !important; }}
.st-key-lp_js {{ position: absolute !important; height: 0 !important; overflow: hidden; }}
/* top bar */
.st-key-lp_top {{ position: sticky; top: 0; z-index: 10; background: {v["bg"]}; border-bottom: 1px solid {v["card_line"]};
  min-height: 64px; padding: 0 {x}; flex-wrap: nowrap; gap: 28px !important; }}
.st-key-lp_top [data-testid="stElementContainer"], .st-key-lp_top [data-testid="stLayoutWrapper"] {{ width: auto !important; flex: 0 0 auto; }}
.kv-lp-brand {{ display: flex; align-items: center; gap: 10px; white-space: nowrap; }}
.kv-lp-brand b {{ font-size: 15px; font-weight: 700; letter-spacing: -0.2px; color: {v["text"]}; }}
.st-key-lp_nav {{ gap: 22px !important; }}
.st-key-lp_nav button p {{ font-size: 14px !important; color: {v["text_2"]} !important; white-space: nowrap; }}
.st-key-lp_nav button:hover p {{ color: {v["accent_hover"]} !important; text-decoration: underline; }}
[data-testid="stLayoutWrapper"]:has(> .st-key-lp_right), .st-key-lp_right {{ margin-left: auto; }}
.st-key-lp_right {{ gap: 14px !important; }}
/* KVI2 R3-8: 한 | EN - the v4 kit's light segment (app/wb/kit.css kvseg rules: segment_bg frame, the chosen side on card);
   the chosen side's edge is the card_line token (this page uses hex tokens only, no rgba: tests/test_r3_6.py 1-4) */
.st-key-lp_lang [data-testid="stButtonGroup"] > div {{ background: {v["segment_bg"]}; border-radius: {r["control"]}px; padding: 2px; gap: 2px; flex-wrap: nowrap; }}
.st-key-lp_lang button {{ min-height: 26px !important; height: 26px; padding: 0 10px !important; border: none !important;
  border-radius: {r["chip"]}px !important; background: transparent !important; box-shadow: none !important; }}
.st-key-lp_lang button p {{ font-size: 12.5px !important; font-weight: 500 !important; color: {v["text_2"]} !important; white-space: nowrap; }}
.st-key-lp_lang button[data-selected="true"], .st-key-lp_lang button[aria-checked="true"] {{ background: {v["card"]} !important; box-shadow: 0 0 0 1px {v["card_line"]} !important; }}
.st-key-lp_lang button[data-selected="true"] p, .st-key-lp_lang button[aria-checked="true"] p {{ color: {v["text"]} !important; font-weight: 700 !important; }}
.kv-lp-gh {{ font-size: 13px; color: {v["text_2"]} !important; text-decoration: none; white-space: nowrap; }}
.kv-lp-gh:hover {{ color: {v["accent_hover"]} !important; text-decoration: underline; }}
.st-key-lp_open_top button {{ min-height: 38px; border-radius: 9px; padding: 0 16px; }}
.st-key-lp_root button[kind="primary"] p, .st-key-lp_root button[kind="primaryFormSubmit"] p {{ font-weight: 700; white-space: nowrap; }}
/* hero */
.st-key-lp_hero {{ padding: 72px {x} 80px; background: linear-gradient(180deg, {v["accent_bg"]} 0%, {v["bg"]} 100%); min-height: 600px; justify-content: center; }}
.st-key-lp_hero [data-testid="stHorizontalBlock"]:has(.kv-lp-hero-shot) {{ gap: 56px; }}
.st-key-lp_sbox {{ flex-wrap: nowrap; }}
.st-key-lp_sbox > [data-testid="stElementContainer"]:first-child {{ flex: 1 1 auto; min-width: 0; width: auto !important; }}
.st-key-lp_sbox > [data-testid="stElementContainer"]:last-child {{ flex: 0 0 auto; width: auto !important; }}
.st-key-lp_sbox [data-testid="stFormSubmitButton"] button {{ padding: 0 22px; }}
.kv-lp-eyebrow {{ display: inline-flex; align-items: center; gap: 8px; height: 30px; padding: 0 12px; border-radius: 999px;
  background: {v["card"]}; border: 1px solid {v["card_line"]}; color: {v["accent_bg_text"]}; font-size: 13px; font-weight: 500; }}
.kv-lp-eyebrow span {{ width: 6px; height: 6px; border-radius: 3px; background: {v["accent"]}; }}
.kv-lp-h1 {{ margin: 22px 0 0 !important; font-size: 44px !important; line-height: 1.25 !important; font-weight: 700 !important;
  letter-spacing: -1.2px; color: {v["text"]} !important; }}
.kv-lp-h1 em {{ font-style: normal; color: {v["accent"]}; }}
.kv-lp-sub {{ margin: 20px 0 0 !important; font-size: 17px; line-height: 1.75; color: {v["text_2"]}; max-width: 560px; }}
.st-key-lp_hero [data-testid="stForm"] {{ margin-top: 30px; max-width: 560px; padding: 0; }}
.st-key-lp_hero [data-testid="stTextInputRootElement"] {{ height: 52px; border-radius: 12px; border-color: {v["input_border"]}; background: {v["card"]}; }}
.st-key-lp_hero [data-testid="stTextInputRootElement"] input {{ font-size: 15px; }}
.st-key-lp_hero [data-testid="stFormSubmitButton"] button {{ height: 52px; border-radius: 12px; }}
.st-key-lp_hero [data-testid="stFormSubmitButton"] button p {{ font-size: 15px; }}
.st-key-lp_try {{ margin-top: 14px; flex-wrap: wrap; }}
.st-key-lp_try [data-testid="stElementContainer"] {{ width: auto !important; }}
.kv-lp-try {{ font-size: 13px; color: {v["text_3"]}; }}
.st-key-lp_ex1 button {{ min-height: 32px; height: 32px; border-radius: 8px; border: 1px solid {v["input_border"]}; background: {v["card"]}; padding: 0 12px; }}
.st-key-lp_ex1 button p {{ font-size: 13px; color: {v["text"]}; }}
.st-key-lp_ex1 button p::before {{ content: ""; display: inline-block; width: 6px; height: 6px; border-radius: 3px; background: {v["pass"]}; margin-right: 6px; vertical-align: middle; }}
.st-key-lp_ex1 button:hover {{ border-color: {v["accent"]}; }}
.st-key-lp_all button p {{ font-size: 13px !important; color: {v["text_2"]} !important; }}
.kv-lp-meta {{ margin-top: 26px; font-size: 12.5px; color: {v["text_3"]}; display: flex; flex-wrap: wrap; gap: 6px 14px; }}
.kv-lp-shot {{ position: relative; }}
.kv-lp-frame {{ position: relative; background: {v["card"]}; border: 1px solid {v["card_line"]}; border-radius: 16px; overflow: hidden; }}
.kv-lp-frame img {{ display: block; width: 100%; height: auto; }}
.kv-lp-back {{ position: absolute; inset: 28px -28px -28px 28px; border-radius: 18px; background: {v["accent_bg"]}; border: 1px solid {v["card_line"]}; }}
.kv-lp-badge {{ position: absolute; left: -30px; bottom: -22px; background: {v["card"]}; border: 1px solid {v["card_line"]}; border-radius: 12px;
  padding: 10px 14px; display: flex; align-items: center; gap: 10px; }}
.kv-lp-badge > span {{ width: 30px; height: 30px; border-radius: 8px; background: {v["bg"]}; color: {v["pass"]}; display: flex;
  align-items: center; justify-content: center; font-weight: 700; }}
.kv-lp-badge b {{ display: block; font-size: 12px; font-weight: 700; color: {v["text"]}; }}
.kv-lp-badge small {{ display: block; font-size: 11px; color: {v["text_3"]}; }}
/* sections */
.kv-lp-h2 {{ margin: 0 !important; font-size: 30px !important; font-weight: 700 !important; letter-spacing: -0.6px; color: {v["text"]} !important; line-height: 1.35 !important; }}
.kv-lp-c {{ text-align: center; }}
.kv-lp-lead {{ margin-top: 8px !important; font-size: 15px; color: {v["text_2"]}; }}
.st-key-lp_feat {{ background: {v["card"]}; border-top: 1px solid {v["card_line"]}; border-bottom: 1px solid {v["card_line"]}; padding: 64px {x}; }}
.kv-lp-grid3 {{ margin-top: 28px; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 32px; }}
.kv-lp-ft {{ display: flex; align-items: center; gap: 10px; }}
.kv-lp-ft span, .kv-lp-ct span {{ flex: 0 0 32px; height: 32px; border-radius: 9px; background: {v["accent_bg"]}; color: {v["accent"]};
  display: flex; align-items: center; justify-content: center; font-size: 15px; font-weight: 700; }}
.kv-lp-ft b {{ font-size: 17px; font-weight: 700; }}
.kv-lp-grid3 p {{ margin: 10px 0 0 !important; font-size: 14.5px; line-height: 1.7; color: {v["text_2"]}; }}
.st-key-lp_flow {{ padding: 72px {x} 64px; }}
.kv-lp-row {{ margin-top: 64px; display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.1fr); gap: 56px; align-items: center; }}
.kv-lp-row:first-of-type {{ margin-top: 40px; }}
.kv-lp-flip {{ grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr); }}
.kv-lp-flip .kv-lp-txt {{ order: 2; }}
.kv-lp-n {{ font-size: 13px; font-weight: 700; color: {v["accent"]}; }}
.kv-lp-txt h3 {{ margin: 6px 0 0 !important; font-size: 22px !important; font-weight: 700 !important; letter-spacing: -0.4px; color: {v["text"]} !important; }}
.kv-lp-txt p {{ margin: 10px 0 0 !important; font-size: 15px; line-height: 1.75; color: {v["text_2"]}; }}
.kv-lp-row .kv-lp-frame {{ border-radius: 14px; }}
.kv-lp-tag {{ position: absolute; right: -14px; top: -16px; background: {v["text"]}; color: {v["card"]}; border-radius: 999px; padding: 7px 13px;
  font-size: 12px; font-weight: 700; }}
.st-key-lp_guide {{ margin-top: 48px; padding: 10px 12px 10px 18px; background: {v["accent_bg"]}; border: 1px solid {v["card_line"]}; border-radius: 12px; }}
.st-key-lp_guide [data-testid="stElementContainer"] {{ width: auto !important; }}
.st-key-lp_guide [data-testid="stElementContainer"]:first-child {{ flex: 1 1 auto; }}
.kv-lp-gnote {{ display: flex; align-items: center; gap: 10px; font-size: 14px; color: {v["text"]}; }}
.kv-lp-gnote svg {{ flex: 0 0 auto; color: {v["accent"]}; }}
.st-key-lp_guide_go button p {{ font-size: 14px !important; font-weight: 700; color: {v["accent"]} !important; white-space: nowrap; }}
.st-key-lp_open {{ background: {v["card"]}; border-top: 1px solid {v["card_line"]}; border-bottom: 1px solid {v["card_line"]}; padding: 60px {x}; }}
.st-key-lp_open [data-testid="stHorizontalBlock"] {{ margin-top: 28px; gap: 20px; }}
[class*="st-key-lp_card"]:not([class*="_go"]) {{ background: {v["bg"]}; border: 1px solid {v["card_line"]}; border-radius: 14px; padding: 22px; height: 100%; gap: 0 !important; }}
[class*="st-key-lp_card"]:not([class*="_go"]):hover {{ border-color: {v["accent"]}; }}
.kv-lp-ct {{ display: flex; align-items: center; gap: 10px; }}
.kv-lp-ct span {{ flex-basis: 30px; height: 30px; font-size: 13px; }}
.kv-lp-ct b {{ font-size: 17px; font-weight: 700; color: {v["text"]}; }}
.kv-lp-cd {{ margin: 10px 0 14px !important; font-size: 14px; line-height: 1.7; color: {v["text_2"]}; }}
[class*="st-key-lp_card"] [data-testid="stButton"] button {{ padding: 0; min-height: 24px; }}
[class*="st-key-lp_card"] [data-testid="stButton"] button p, .kv-lp-clink {{ font-size: 13.5px !important; font-weight: 700; color: {v["accent"]} !important; text-decoration: none; }}
[class*="st-key-lp_card"] [data-testid="stButton"] button:hover p, .kv-lp-clink:hover {{ text-decoration: underline; }}
.st-key-lp_faq {{ padding: 64px max(20px, calc((100% - 796px) / 2)); background: {v["bg"]}; }}
.kv-lp-faq {{ margin-top: 26px; border-top: 1px solid {v["input_border"]}; }}
.kv-lp-faq details {{ border-bottom: 1px solid {v["input_border"]}; }}
.kv-lp-faq summary {{ list-style: none; cursor: pointer; display: flex; align-items: center; justify-content: space-between; gap: 12px;
  padding: 18px 4px; font-size: 16px; font-weight: 700; color: {v["text"]}; }}
.kv-lp-faq summary::-webkit-details-marker {{ display: none; }}
.kv-lp-faq summary:focus-visible {{ outline: 2px solid {v["accent"]}; outline-offset: 2px; border-radius: 6px; }}
.kv-lp-faq summary i {{ font-style: normal; color: {v["accent"]}; font-size: 18px; }}
.kv-lp-faq summary i::before {{ content: "+"; }}
.kv-lp-faq details[open] summary i::before {{ content: "−"; }}
.kv-lp-faq details p {{ margin: 0 !important; padding: 0 4px 18px; font-size: 15px; line-height: 1.75; color: {v["text_2"]}; }}
.st-key-lp_cta {{ background: {v["rail_bg"]}; padding: 72px {x}; text-align: center; align-items: center; }}
.st-key-lp_cta > [data-testid="stElementContainer"], .st-key-lp_cta > [data-testid="stLayoutWrapper"] {{ width: 100% !important; }}
.st-key-lp_cta [data-testid="stMarkdownContainer"], .st-key-lp_cta [data-testid="stMarkdownContainer"] * {{ text-align: center; }}
.kv-lp-ctat {{ font-size: 30px; font-weight: 700; letter-spacing: -0.6px; color: {v["card"]}; }}
.kv-lp-ctas {{ margin-top: 10px !important; font-size: 16px; color: {v["rail_text_2"]}; }}
.st-key-lp_cta_b {{ margin-top: 24px; }}
.st-key-lp_cta_b [data-testid="stElementContainer"] {{ width: auto !important; }}
.st-key-lp_cta_b button {{ min-height: 48px; border-radius: 11px; padding: 0 22px; }}
.st-key-lp_ex_cta button {{ background: transparent; border: 1px solid {v["rail_text_3"]}; }}
.st-key-lp_ex_cta button p {{ color: {v["rail_text"]} !important; font-weight: 500; }}
.st-key-lp_ex_cta button:hover {{ border-color: {v["rail_text"]}; }}
.st-key-lp_foot {{ padding: 28px {x} 36px; flex-wrap: wrap; }}
.st-key-lp_foot [data-testid="stElementContainer"], .st-key-lp_foot [data-testid="stLayoutWrapper"] {{ width: auto !important; }}
.st-key-lp_foot [data-testid="stElementContainer"]:has(.kv-lp-fl) {{ flex: 1 1 360px !important; min-width: 0; }}
.kv-lp-fl {{ display: flex; flex-wrap: wrap; gap: 8px 18px; font-size: 12.5px; color: {v["text_3"]}; }}
.kv-lp-fl b {{ font-weight: 700; color: {v["text"]}; }}
/* 보정 C3: the right links end on the content's right line (the wrapper had flex 1 and its items sat on its left) */
[data-testid="stLayoutWrapper"]:has(> .st-key-lp_foot_r) {{ flex: 0 0 auto !important; margin-left: auto; }}
.st-key-lp_foot_r {{ margin-left: auto; justify-content: flex-end; }}
.st-key-lp_foot_r {{ gap: 18px !important; }}
.st-key-lp_limits button {{ padding: 0; min-height: 22px; }}
.st-key-lp_limits button p, .kv-lp-fr a {{ font-size: 12.5px !important; color: {v["text_3"]} !important; text-decoration: none; white-space: nowrap; }}
.st-key-lp_limits button:hover p, .kv-lp-fr a:hover {{ color: {v["accent_hover"]} !important; text-decoration: underline; }}
/* KVI2 R3-10 (1-B 18): the floating notes beside the photos, never over their legend or corner; one footer line; the trust
   line on one row on a wide screen (「Not investment advice」 dropped alone) */
.kv-lp-hero-shot {{ margin-bottom: 46px; }}
.kv-lp-badge {{ left: 12px !important; bottom: -44px !important; }}
.kv-lp-tag {{ top: -38px !important; right: 0 !important; }}
.kv-lp-meta {{ gap: 6px 10px !important; }}
@media (min-width: 1100px) {{ .kv-lp-meta {{ flex-wrap: nowrap !important; white-space: nowrap; }} }}
.st-key-lp_foot_r, .kv-lp-fr {{ align-items: center !important; }}
.kv-lp-mail {{ font-size: 12.5px; color: {v["text_3"]}; user-select: all; white-space: nowrap; }}  /* KVI2 R3-10 (1-C 61) */
.kv-lp-root p, .st-key-lp_root p {{ text-wrap: pretty; }}  /* (1-B 18) no single word alone on a card's last line */
.kv-lp-fr {{ display: flex; gap: 18px; align-items: baseline; }}
.kv-lp-fr a.kv-lp-fgh {{ font-size: 11.5px !important; }}
/* the top bar's GitHub link goes first when space runs out (the English nav is longer; GitHub stays in the cards and footer) */
@media (max-width: 1180px) {{ .kv-lp-gh {{ display: none; }} }}
/* narrow screens: two columns -> one (1100), no hero image below 768, the flow rows always text -> image */
@media (max-width: 1100px) {{
  .st-key-lp_hero [data-testid="stHorizontalBlock"]:has(.kv-lp-hero-shot) {{ flex-wrap: wrap; gap: 48px; }}
  .st-key-lp_hero [data-testid="stHorizontalBlock"]:has(.kv-lp-hero-shot) > [data-testid="stColumn"] {{ flex: 1 1 100% !important; width: 100% !important; }}
  .st-key-lp_hero {{ padding-top: 56px; min-height: 0; }}
  .kv-lp-hero-shot {{ max-width: 640px; margin: 0 28px 22px 30px; }}
  .kv-lp-row, .kv-lp-flip {{ grid-template-columns: minmax(0, 1fr); gap: 24px; }}
  .kv-lp-flip .kv-lp-txt {{ order: 0; }}
  .kv-lp-row .kv-lp-shot {{ max-width: 720px; }}
  .st-key-lp_nav {{ gap: 12px !important; }}
  .st-key-lp_top {{ gap: 16px !important; }}
}}
@media (max-width: 900px) {{
  .st-key-lp_nav {{ display: none !important; }}
  [data-testid="stLayoutWrapper"]:has(> .st-key-lp_nav) {{ display: none !important; }}
  .kv-lp-grid3 {{ grid-template-columns: minmax(0, 1fr); gap: 24px; }}
  .st-key-lp_open [data-testid="stHorizontalBlock"] {{ flex-wrap: wrap; }}
  .st-key-lp_open [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {{ flex: 1 1 100% !important; width: 100% !important; }}
}}
@media (max-width: 767px) {{
  [data-testid="stColumn"]:has(.kv-lp-hero-shot) {{ display: none !important; }}
  .kv-lp-h1 {{ font-size: 32px !important; letter-spacing: -0.8px; }}
  .kv-lp-sub {{ font-size: 15.5px; }}
  .kv-lp-h2, .kv-lp-ctat {{ font-size: 24px !important; }}
  .st-key-lp_hero {{ padding-top: 40px; padding-bottom: 48px; }}
  .st-key-lp_feat, .st-key-lp_flow, .st-key-lp_open, .st-key-lp_faq, .st-key-lp_cta {{ padding-top: 48px; padding-bottom: 48px; }}
  .kv-lp-row {{ margin-top: 40px; }}
  .kv-lp-tag {{ right: 8px; }}
  .kv-lp-gh {{ display: none; }}
  .st-key-lp_guide {{ flex-wrap: wrap; }}
  .st-key-lp_sbox [data-testid="stFormSubmitButton"] button {{ padding: 0 16px; }}
}}
@media (max-width: 480px) {{
  /* KVI2 R3-8: with 한 | EN in the bar the name no longer fits beside the logo and the button (390 px: the button was cut
     at the right edge) - the logo stays, the name goes (GitHub already left the bar below 1180 px) */
  .kv-lp-brand b {{ display: none; }}
  .st-key-lp_top {{ gap: 8px !important; }}
  .st-key-lp_open_top button {{ padding: 0 12px; }}
  .kv-lp-h1 {{ font-size: 28px !important; }}
  .st-key-lp_foot_r {{ margin-left: 0; }}
}}
"""
