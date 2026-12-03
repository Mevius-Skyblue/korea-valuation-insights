"""The dark left menu of the work screen (KVI2 R3-1, config/r3_1.yaml R3-1-1; spec 1.1 rail tokens, 1.3 width 232,
5.7 narrow screens; mockup docs/design/mockups/work_summary_rail.jpg).

    head(c) -> slot, then fill(c, slot) after the page (main.run): the menu twice with the same items in the same order:
                - st.sidebar (prefix 'rail'), shown from 1100 px up
                - a top bar with a 「메뉴」 button (prefix 'drawer'), shown below 1100 px; the drawer copy is drawn
                  only while it is open (a panel under the top bar), so wide screens carry one copy
                CSS (rail_css) shows one of the two; Streamlit's own sidebar collapse is not used (the collapse button is
                hidden), so the 1100 px rule of the spec holds at every width.

Order: logo + name + subtitle / 회사 (count) / 세션 (count, session-file upload) + recent sessions / (a company open)
company block + 7 tabs + 변경 이력 + Summary PDF / 참고 데이터 3 + 간이 DCF 계산기 / 문서 4 + 업데이트 내역 / bottom: 공개판
badge (public deployment) or the PC · 공개 mode switch (PC), 데이터 기준 ⓘ, unit, language, 이용 안내, project links.
Every item of the old ⋯ menu has a place here (MOVED, tests/test_r3_1.py). Items are real buttons (st.button + nav.go),
not links: a link reloads the page, which starts a new browser session (the public workspace would be lost).
Counts and the selected item are drawn by a small CSS block per run (button::after), so the label stays the plain name.
"""

from __future__ import annotations

import streamlit as st

from app.wb import kit, nav
from app.wb import model as M
from app.wb import tokens as K
from app.wb.i18n import lang, set_lang, t

V = K.V4
W = K.V4_SIZE["rail_w"]
NARROW = 1100  # spec 5.7: below this width the menu is a top bar + drawer

TAB_ICON = {
    "summary": ":material/dashboard:",
    "assume": ":material/tune:",
    "dcf": ":material/show_chart:",
    "rel": ":material/compare_arrows:",
    "premium": ":material/workspace_premium:",
    "fin": ":material/table_chart:",
    "events": ":material/event_note:",
}
REF_ITEMS = [  # 참고 데이터 3 (+ the simple calculator, moved from the ⋯ menu)
    ("ref_rates", "rail.ref.rates", ":material/percent:"),
    ("ref_accuracy", "rail.ref.accuracy", ":material/track_changes:"),
    ("ref_premium", "rail.ref.premium", ":material/emoji_events:"),
    ("calc", "rail.ref.calc", ":material/calculate:"),
]
DOC_ITEMS = [  # 문서 4 + 업데이트 내역
    ("ref_method", "rail.doc.method", ":material/menu_book:"),
    ("ref_valid", "rail.doc.valid", ":material/task_alt:"),
    ("ref_guide", "rail.doc.guide", ":material/help:"),
    ("changelog", "rail.doc.changelog", ":material/update:"),
]
# old ⋯ menu item -> where it is now (tests/test_r3_1.py checks each is drawn; reports/r3_1_shell_home.md table)
MOVED = {
    "프로젝트 링크(소개 PDF · GitHub)": "bottom links",
    "참고: 실무 할인율 관행": "ref_rates",
    "참고: 추정 vs 실적": "ref_accuracy",
    "참고: 경영권 프리미엄 참고": "ref_premium",
    "참고: 방법론": "ref_method",
    "참고: 검증 결과": "ref_valid",
    "참고: 이용 안내": "ref_guide",
    "참고: 업데이트 내역": "changelog",
    "도구: 이력": "history",
    "도구: Summary PDF": "summary pdf",
    "도구: 간이 DCF 계산기": "calc",
    "도구: 모든 세션 · 세션 저장·불러오기": "sessions",
    "도구: 즐겨찾기 추가·해제": "favourite",
    "단축키 목록": "bottom 「? 단축키」 dialog + ref_guide (단축키 section)",
}


RECENT = 3  # KVI2 R3-9 (item 44): the menu lists the 3 latest sessions, the rest behind 「모두 보기」


def _ask_upload() -> None:
    """KVI2 R3-9 (item 45): the ⇪ beside 세션 opens the 「세션 파일 불러오기」 window (it went to the 세션 page before)."""
    st.session_state.pop("drawer_open", None)
    st.session_state["_upload_dlg"] = True


def _upload_body(c) -> None:
    from app.wb import public_ui

    public_ui.upload_part(c, key="sf_up_dlg", rerun=True)


def show_upload_dialog(c) -> None:
    if st.session_state.pop("_upload_dlg", False):
        st.dialog(t("sf.upload"))(_upload_body)(c)


def _open_sid(sid: str, name: str) -> None:
    """A recent session from the menu: the same 「…을 열었습니다」 as every other open (shell.announce)."""
    from app.wb import shell

    st.session_state["scen"] = "base"  # KVI2 R3-10 (1-C 85)
    shell.announce(name)
    _go("summary", sid=sid)


def _go(page: str, sid: str | None = None, keep_sid: bool = True) -> None:
    st.session_state.pop("drawer_open", None)  # a move closes the narrow-screen drawer
    nav.go(page, sid=sid, keep_sid=keep_sid)


def _home() -> None:
    st.session_state.pop("drawer_open", None)
    nav.go("start")  # KVI2 R3-10 (1-C 69): the session stays in the address (p and sid on every page)


REF_PAGES = tuple(pid for pid, _, _ in REF_ITEMS + DOC_ITEMS)


def _refs_key(company_open: bool) -> str:
    return "rail_refs_co" if company_open else "rail_refs_home"


def refs_open(c: nav.Ctx) -> bool:
    """「참고 데이터 · 문서」 folded or open: the person's last choice in this context; before any choice open on a
    reference / document page and on the home, folded while a company is open. KVI2 R3-9 (item 12): a click always
    folds or opens it - before, on a page of the group it stayed open whatever was clicked."""
    v = st.session_state.get(_refs_key(c.o is not None))
    if v is None:  # KVI2 R3-10 (1-C 49 · 64): folded by default outside the group (the items below stay in place)
        return c.page in REF_PAGES
    return bool(v)


def _toggle_refs(company_open: bool, now_open: bool) -> None:
    st.session_state[_refs_key(company_open)] = not now_open


def _toggle_drawer() -> None:
    st.session_state["drawer_open"] = not st.session_state.get("drawer_open", False)


class _Dyn:
    """Per-run CSS of one menu copy: the selected item and the count after each label."""

    def __init__(self) -> None:
        self.rules: list[str] = []

    def add(self, key: str, on: bool, count, tone: str) -> None:
        sel = f".st-key-{key} button"
        if on:
            self.rules.append(f"{sel}{{background:var(--kv-rail-on-bg)!important;color:var(--kv-rail-on)!important}}")
            self.rules.append(f"{sel} *{{color:var(--kv-rail-on)!important}}")
        if count not in (None, ""):
            c = str(count).replace('"', "")
            self.rules.append(f'{sel}::after{{content:"{c}"}}')
            if tone == "accent":
                self.rules.append(
                    f"{sel}::after{{background:var(--kv-rail-badge)!important;color:var(--kv-rail-badge-t)!important;"
                    "padding:0 6px;border-radius:9px}"
                )

    def css(self) -> str:
        return "<style>" + "".join(self.rules) + "</style>"


def _item(d: _Dyn, pre: str, iid: str, label: str, icon: str | None, on: bool = False, count=None, tone: str = "grey", **kw):
    key = f"{pre}_{iid}"
    st.button(label, key=key, icon=icon, width="stretch", **kw)
    d.add(key, on, count, tone)


def _head(text: str) -> None:
    st.markdown(f'<div class="kv-rail-h">{kit.esc(text)}</div>', unsafe_allow_html=True)


def brand_html() -> str:
    """Logo 28 + name + subtitle, the version in the ⓘ (spec 2절)."""
    from app.wb import version

    v = (version.version() or "") + (t("changelog.upcoming", v=version.upcoming()) if version.upcoming() else "")
    l1, _, l2 = t("app.name").rpartition(" ")  # KVI2 R3-2 step 0: two lines as in the mockup (Korea Valuation / Insights)
    name = f"{kit.esc(l1)}<br>{kit.esc(l2)}" if l1 else kit.esc(l2)
    return (
        f'<div class="kv-rail-brand">{K.logo(K.V4_SIZE["logo_rail"], t("app.logo_label"))}'
        f"<div><b>{name}</b><span>{kit.esc(t('app.subtitle'))} {kit.tip(t('rail.version_tip', v=v))}</span></div></div>"
    )


def _brand_button(pre: str) -> None:
    """KVI2 R3-6 (config/r3_6.yaml item1.place): a button laid over the logo + name (CSS: transparent, the whole block) -
    a button, not a link, so the move keeps this browser session (the public workspace with the open company)."""
    from app.wb.pages import landing

    st.button(t("landing.to_landing"), key=f"{pre}_brand", on_click=landing.to_landing, help=t("landing.to_landing"))


def path_key(summ: dict | None, cfg: dict | None) -> str | None:
    """'general' | 'sotp' | 'loss' | 'nci' - the same rule as the public index (scripts/build_public_snapshots.path_label)."""
    if not summ or not cfg:
        return None
    notes = {n.get("rule") for n in ((summ.get("gate") or {}).get("notes") or [])}
    stc = cfg.get("structure") or {}
    if stc.get("method") == "sotp_general":
        return "sotp"
    if "G23_loss_path" in notes:
        return "loss"
    return "nci" if stc.get("nci_path") else "general"


def _company_block(c: nav.Ctx, d: _Dyn, pre: str) -> None:
    from app.wb import shell

    s, o = c.s, c.o
    st_ = M.status(o, s)
    cv = (s.get("confirmed") or {}).get("v")
    if st_["label"] == "확정":
        chip = kit.chip("pass", t("status.confirmed"))
    elif cv is not None:  # KVI2 R3-10 (1-C 43): 「v0 확정 · v1 작업 중」 instead of falling back to 보류 / 통과
        chip = kit.chip("hold" if st_["hold"] else "pass", t("status.conf_then", a=cv, b=M.version(s)["v"]))
    elif st_["hold"]:
        chip = kit.chip("hold")
    else:
        chip = kit.chip("pass")
    pk = path_key(o.summ, o.cfg)
    mk = o.cfg["target"].get("market", "")
    head = " · ".join(x for x in (s["code"], mk) if x)
    path_w = t(f"path.{pk}") if pk else ""
    from app.wb import suggest

    en_name = suggest.english(s["code"]) if lang() == "en" else ""  # KVI2 R3-10 (section 3): English screens only
    # KVI2 R6-0G: an alias title (「UNISEM」) keeps the DART name in the small line: 「UNION SEMICONDUCTOR EQUIPMENT · 유니셈」
    dart_ = suggest.dart_en(s["code"]) if en_name else ""
    dart_ = dart_ if dart_ and dart_ != en_name and not suggest.joined_form(en_name, dart_) else ""  # R6-S 5
    # the DART name gets a line of its own (the R6-0G check saw 「UNION SEMICOND…」 hide 「· 유니셈」 on one line)
    sub_line = s["name"]
    sh = o.ctx.c.market["shares_out"]  # the company facts that were the old search box's tooltip (P7-U1 h1)
    tip = t(
        "rail.co_tip", bs=o.cfg["meta"]["bs_date"], fs=t("rail.fs.cfs" if o.cfg["meta"]["fs_div"] == "CFS" else "rail.fs.ofs"),
        ksic=o.cfg["target"].get("induty_code", ""), sh_man=f"{sh / 1e4:,.0f}", sh_m=f"{sh / 1e6:,.1f}",
    )  # fmt: skip
    with st.container(key=f"{pre}_co"):  # the star sits over the block's top-right corner (CSS)
        st.markdown(
            # KVI2 R6-0F (prompt section 2): English screens - the DART English name is the title (one line, full name in
            # the tooltip) and the Korean name the small line under it; Korean screens as before
            (f'<div class="kv-rail-co"><b class="kv-en1" title="{kit.attr(en_name)}">{kit.esc(en_name)}</b>'
             + (f'<i class="kv-rail-en" title="{kit.attr(dart_)}">{kit.esc(dart_)}</i>' if dart_ else "")
             + f'<i class="kv-rail-en kv-ko-sub" title="{kit.attr(sub_line)}">{kit.esc(sub_line)}</i>'
             if en_name else f'<div class="kv-rail-co"><b>{kit.esc(s["name"])}</b>')
            # KVI2 R3-10 (1-C 20, section 1 extra 3): the path word and its ⓘ never split over two lines
            + f'<span>{kit.esc(head)}{" · " if path_w else ""}<span class="kv-nowrap">{kit.esc(path_w)} {kit.tip(tip)}</span></span>{chip}'
            f'<a class="kv-rail-dart" href="{kit.attr(dart_url(s["name"]))}" target="_blank" rel="noopener" '
            f'title="{kit.attr(t("rail.dart_tip"))}">{kit.esc(t("rail.dart"))}</a></div>',
            unsafe_allow_html=True,
        )
        on = s["code"] in shell.favorites()
        st.button(
            "★" if on else "☆",
            key=f"{pre}_fav" + ("_on" if on else ""),  # KVI2 R3-10 (1-C 40): no tooltip (it stayed over the session count)
            on_click=shell.toggle_favorite,
            args=(s["code"],),
        )
    n = shell.tab_counts(c)
    for tid in nav.TAB_IDS:
        cnt = n.get(tid) or None  # KVI2 R3-10 (1-C 45): a badge 「0」 is not drawn
        tip = t(f"rail.badge.{tid}", n=cnt) if cnt and tid in ("assume", "events") else None
        _item(
            d, pre, f"tab_{tid}", t(f"rail.tab.{tid}"), TAB_ICON[tid], on=c.page == tid or (tid == "summary" and c.page == "export"), count=cnt,
            tone="accent" if tid == "assume" else "grey", on_click=_go, args=(tid,), help=tip,
        )  # fmt: skip
    _item(d, pre, "history", t("rail.history"), ":material/history:", on=c.page == "history", on_click=_go, args=("history",))
    _item(
        d, pre, "newsess", t("rail.new_session"), ":material/add:", on_click=shell.ask_new_session, args=(s["code"],),
        help=t("rail.new_session_tip"),
    )  # fmt: skip
    # KVI2 R3-9 (item 27): the one-page summary is made on the summary head and in 확정 · 내보내기 「만든 파일」 - in the
    # menu its make -> download swap moved the items below


DART_SEARCH = "https://dart.fss.or.kr/dsab007/main.do?option=corp&textCrpNm="  # DART 공시 통합검색 with the name filled in
# (checked 2026-11-30: the page answers 200 with the name in its company box; the visitor presses 검색 there)


def dart_url(name: str) -> str:
    """The company's DART filing search (a link only - nothing is read from DART here)."""
    from urllib.parse import quote

    return DART_SEARCH + quote(str(name))


def _bottom(c: nav.Ctx, d: _Dyn, pre: str) -> None:
    """The bottom group, in a container pushed to the bottom of the menu (KVI2 R3-2 step 0, CSS margin-top: auto)."""
    st.markdown('<div class="kv-rail-gap"></div>', unsafe_allow_html=True)
    with st.container(key=f"{pre}_bottom"):
        _bottom_items(c, d, pre)


def _bottom_items(c: nav.Ctx, d: _Dyn, pre: str) -> None:
    from app.wb import text as tx

    tip = t("rail.data_tip.public" if c.mode == "public" else "rail.data_tip.pc", asof=M.AS_OF)
    if c.public:
        st.markdown(
            f'<div class="kv-rail-row"><span class="kv-rail-pub">{kit.esc(t("rail.public"))}</span>'
            f'<span class="kv-rail-data">{kit.esc(t("rail.data"))} {kit.tip(tip)}</span></div>',
            unsafe_allow_html=True,
        )
    else:
        key = f"{pre}_mode"
        st.session_state[key] = c.mode

        def _mode():
            v = st.session_state.get(key)
            if v and v != c.mode:
                nav.go(c.page, mode=v)

        a, b = st.columns([0.9, 2], vertical_alignment="center")
        a.markdown(f'<span class="kv-rail-lab">{kit.esc(t("rail.mode"))}</span>', unsafe_allow_html=True)
        with b:
            st.segmented_control(
                t("rail.mode"), ["pc", "public"], format_func=lambda x: t(f"rail.mode.{x}"), key=key, on_change=_mode,
                label_visibility="collapsed", required=True, help=t("rail.mode_tip"),
            )  # fmt: skip
        st.markdown(
            f'<div class="kv-rail-row"><span class="kv-rail-data">{kit.esc(t("rail.data"))} {kit.tip(tip)}</span></div>',
            unsafe_allow_html=True,
        )
    ukey = f"{pre}_unit"
    st.session_state[ukey] = bool(st.session_state.get("unit_mn", False))
    with st.container(horizontal=True, vertical_alignment="center", gap="small", key=f"{pre}_unitrow"):
        st.markdown(f'<span class="kv-rail-lab">{kit.esc(t("unit.label"))}</span>', unsafe_allow_html=True)
        st.segmented_control(
            t("unit.label"), [False, True], format_func=lambda x: t("unit.mn") if x else t("unit.eok"), key=ukey,
            on_change=lambda: st.session_state.__setitem__("unit_mn", bool(st.session_state.get(ukey))),
            label_visibility="collapsed", required=True,
        )  # fmt: skip
    lkey = f"{pre}_lang"
    st.session_state[lkey] = lang()
    with st.container(horizontal=True, vertical_alignment="center", gap="small", key=f"{pre}_langrow"):
        st.markdown(f'<span class="kv-rail-lab">{kit.esc(t("lang.label"))}</span>', unsafe_allow_html=True)
        st.segmented_control(
            t("lang.label"), ["ko", "en"], format_func=lambda x: t(f"lang.{x}"), key=lkey,
            on_change=lambda: set_lang(st.session_state.get(lkey) or "ko"), label_visibility="collapsed", required=True,
        )  # fmt: skip
    a, b = st.columns([2.6, 1], vertical_alignment="center")  # KVI2 R3-10: 「? Shortcuts」 uncut
    with a:  # KVI2 R3-2 step 0: 이용 안내 is in 문서; the bottom opens the existing key list (no new key)
        _item(d, pre, "keys", t("rail.keys"), None, on_click=keys_dialog)
    b.markdown(  # the one-page PDF link is in every page's footer (ui.footer) and in this link's tooltip
        f'<div class="kv-rail-links"><a href="{tx.REPO_URL}" target="_blank" rel="noopener" '
        f'title="{kit.attr(t("rail.onepage") + " · " + tx.ONEPAGE_URL)}">{kit.esc(t("rail.github"))}</a></div>',
        unsafe_allow_html=True,
    )


KEY_TEXT = {  # app/wb/client.py KEYS (the keys themselves) -> dictionary keys of their descriptions
    "1 ~ 8": "keys.tabs",
    "J / K": "keys.jk",
    "/": "keys.search",
    "Esc": "keys.esc",
    "?": "keys.help",
}


def key_rows() -> list[tuple[str, str]]:
    """(key, description) of every existing shortcut (app/wb/client.py KEYS), in the page's language."""
    from app.wb import client

    return [(k.replace("또는", t("keys.or")), t(KEY_TEXT[k])) for k, _ in client.KEYS]


def keys_dialog() -> None:
    st.session_state["_keys_dialog"] = True


def _keys_body() -> None:
    rows = "".join(f'<div class="kv-keys-r"><span>{kit.esc(d)}</span><kbd>{kit.esc(k)}</kbd></div>' for k, d in key_rows())
    st.markdown(f'<div class="kv-keys kv-root">{rows}<p>{kit.esc(t("keys.note"))}</p></div>', unsafe_allow_html=True)


def show_keys_dialog() -> None:
    """The 「? 단축키」 dialog (opened once by the bottom item; st.dialog closes with Esc or ✕)."""
    if st.session_state.pop("_keys_dialog", False):
        st.dialog(t("rail.keys_title"))(_keys_body)()


def items(c: nav.Ctx, pre: str) -> None:
    """One copy of the menu (prefix 'rail' in the sidebar, 'drawer' in the narrow-screen drawer)."""
    d = _Dyn()
    with st.container(key=f"{pre}_brandbox"):  # KVI2 R3-6: the logo + name go to the landing page (a button over them)
        st.markdown(brand_html(), unsafe_allow_html=True)
        _brand_button(pre)
    _item(
        d, pre, "home", t("rail.home"), ":material/table_view:", on=c.page == "start", count=len(M.universe()),
        on_click=_home,
    )  # fmt: skip
    rows = M.sessions()
    a, b = st.columns([7, 1], vertical_alignment="center")  # KVI2 R3-10: room for 「Sessions 445」
    with a:
        _item(
            d,
            pre,
            "sessions",
            t("rail.sessions"),
            ":material/folder:",
            on=c.page == "sessions",
            count=len(rows),
            on_click=_go,
            args=("sessions",),
        )
    b.button("", key=f"{pre}_upload", icon=":material/upload:", help=t("rail.sessions_upload"), on_click=_ask_upload)
    if c.o is None:  # the recent sessions (the home's old 「최근 세션」 card); hidden while a company is open (its block)
        from app.wb.pages import sessions as SP

        for i, r in enumerate(rows[:RECENT]):
            x, y = st.columns([6, 1], vertical_alignment="center", gap=None)
            with x:
                # KVI2 R3-10 (1-B 1, 1-C 39 · 64): one line (the full name in the tooltip), never highlighted (the page
                # item is the one highlight)
                _item(
                    d, pre, f"rs{i}", SP.label(r), None, on=False, count=SP.when(r), on_click=_open_sid,
                    args=(r["sid"], r["name"]), help=f"{SP.label(r)} · #{r['sid'][-3:]} · {t('sess.asof')} {r['as_of']}",
                )  # fmt: skip
            # the session menu: no tooltip of its own (it stayed over the row above once the popup was open, 1-B 1);
            # its name is the aria-label (aria map)
            with y, st.popover("⋯", key=f"{pre}_rsm{i}"):
                st.button(t("sess.open"), key=f"{pre}_rso{i}", on_click=_open_sid, args=(r["sid"], r["name"]), width="stretch")
                st.button(t("sess.del"), key=f"{pre}_rsd{i}", on_click=SP.ask_delete, args=(r["sid"],), width="stretch")
        if len(rows) > RECENT:
            _item(d, pre, "rs_all", t("rail.sessions_all", n=len(rows)), None, on_click=_go, args=("sessions",))
        if c.public:  # KVI2 R3-9 (item 28): where the public work lives
            st.markdown(f'<div class="kv-rail-life">{kit.esc(t("rail.life"))}</div>', unsafe_allow_html=True)
    else:
        _company_block(c, d, pre)
    op = refs_open(c)  # KVI2 R3-4 0-2 (user decision abc09d4): 참고 데이터 · 문서 in one row that folds
    _item(
        d, pre, "refs", t("rail.refs"), ":material/expand_more:" if op else ":material/chevron_right:",
        on=not op and c.page in REF_PAGES, on_click=_toggle_refs, args=(c.o is not None, op), help=t("rail.refs_tip"),
    )  # fmt: skip
    if op:
        _head(t("rail.ref"))
        for pid, k, ic in REF_ITEMS:
            _item(d, pre, pid, t(k), ic, on=c.page == pid, on_click=_go, args=(pid,))
        _head(t("rail.docs"))
        for pid, k, ic in DOC_ITEMS:
            _item(d, pre, pid, t(k), ic, on=c.page == pid, on_click=_go, args=(pid,))
    _bottom(c, d, pre)
    st.markdown(d.css(), unsafe_allow_html=True)


def page_title(c: nav.Ctx) -> str:
    if c.page in nav.TAB_IDS:
        return t(f"rail.tab.{c.page}")
    for pid, k, _ in REF_ITEMS + DOC_ITEMS:
        if pid == c.page:
            return t(k)
    return {"start": t("rail.home"), "sessions": t("rail.sessions"), "history": t("rail.history")}.get(c.page, "")


def head(c: nav.Ctx):
    """The menu's CSS and the place of the narrow-screen top bar (filled by fill() after the page is drawn)."""
    st.markdown(f"<style>{rail_css()}{kit.css()}{kit.fix_css()}{kit.head_css()}</style>", unsafe_allow_html=True)
    return st.container(key="railtop")


def fill(c: nav.Ctx, slot) -> None:
    """The menu items: the sidebar copy and, in the top bar's place, the 「메뉴」 button. The drawer copy is drawn only
    while the drawer is open (fix F4: a second copy on every page cost the browser time on wide screens too)."""
    with st.sidebar:
        items(c, "rail")
    show_keys_dialog()
    from app.wb.pages import sessions as SP

    SP.show_delete_dialog()  # KVI2 R3-9: the one delete window (세션 관리 and the menu's ⋯)
    show_upload_dialog(c)
    aria(c)
    with slot:
        a, b = st.columns([5, 1.3], vertical_alignment="center")
        with a, st.container(key="railtop_brandbox"):
            st.markdown(
                f'<div class="kv-railtop-b">{K.logo(22, t("app.logo_label"))}<b>{kit.esc(t("app.name"))}</b>'
                f"<span>{kit.esc(page_title(c))}</span></div>",
                unsafe_allow_html=True,
            )
            _brand_button("railtop")
        op = bool(st.session_state.get("drawer_open"))
        b.button(
            t("rail.menu"),
            key="drawer_toggle",
            icon=":material/close:" if op else ":material/menu:",
            on_click=_toggle_drawer,
            width="stretch",
        )
        if op:
            with st.container(key="drawer_panel"):
                items(c, "drawer")


ARIA = {  # KVI2 R3-9 (item 54): icon-only buttons -> their readable name (set by app/wb/client.py from #kvi-aria)
    "upload": "rail.sessions_upload",
    "fav": "rail.fav",
    "rsm": "rail.session_more",
    "drawer_toggle": "rail.menu",
}


def aria(c) -> None:
    """The names of the menu's icon-only buttons for screen readers: a hidden element the browser script reads (Streamlit
    gives a button no aria-label of its own; the ⇪ has no text, ★ / ⋯ are signs, not names)."""
    import json

    pairs = []
    for pre in ("rail", "drawer"):
        pairs.append([f".st-key-{pre}_upload button", t(ARIA["upload"])])
        pairs.append([f"[class*='st-key-{pre}_fav'] button", t(ARIA["fav"])])
        pairs.append([f"[class*='st-key-{pre}_rsm'] button", t(ARIA["rsm"])])
    pairs.append([".st-key-drawer_toggle button", t(ARIA["drawer_toggle"])])
    if getattr(c, "public", False):  # KVI2 R3-10 (1-C 38): the browser says when a refresh removed the sessions
        st.markdown(
            f"<div id='kvi-sess' style='display:none' data-n='{len(M.sessions())}' data-msg='{kit.attr(t('state.session_gone.title'))}'></div>",
            unsafe_allow_html=True,
        )
    st.markdown(
        f"<div id='kvi-aria' style='display:none' data-map='{kit.attr(json.dumps(pairs, ensure_ascii=False))}'></div>",
        unsafe_allow_html=True,
    )


def render(c: nav.Ctx) -> None:
    """head + fill in one go (pages that draw nothing between)."""
    fill(c, head(c))


BRAND_COPIES = ("rail", "drawer", "railtop")  # the logo button in the left menu, the narrow drawer, the narrow top bar
BRAND_PAD = 6  # px around the left-menu block: the hover plate's margin around the logo and text
# the block's margin: the left menu's block reaches 10 px into the menu's side padding on both sides, because the subtitle
# and its ⓘ on one line next to the logo (about 28 + 8 + 124 px) are wider than the menu column (151 px), and the focus ring (2 px inside) must clear the ⓘ - before R3-7
# the subtitle's end and the ⓘ stood outside the block (and outside the old click area)
BRAND_MARGIN = {"rail": "0 -10px 8px", "drawer": "0 0 8px", "railtop": "0"}
# the block's width: the left menu's 20 px wider than its column (the margin above); the narrow top bar's hugs the logo,
# name and screen name (its column runs to the 「메뉴」 button); the drawer's is the full row like the drawer's items
BRAND_WIDTH = {
    "rail": " width: calc(100% + 20px) !important; max-width: none !important;",
    "railtop": " width: fit-content !important; max-width: 100% !important;",
}


def brand_css() -> str:
    """KVI2 R3-7 (config/r3_7.yaml item1): the logo + name + subtitle block as one button to the landing page.

    Layers: the button lies UNDER the block (z 0) and fills it - every wrapper Streamlit puts around a button (stButton,
    the tooltip spans, the copy without tooltip for touch screens) takes the full size; the block's text lies over it
    (z 1) and lets the pointer through, so a click anywhere on the three lines is the button's and its hover plate sits
    behind the text (a plate on a button above the text would hide the text). The ⓘ takes the pointer back: its own tip,
    no move. The ring is drawn only for the keyboard (:focus-visible), not on a mouse press."""
    v = V
    out = []
    for p in BRAND_COPIES:
        bb, bt = f".st-key-{p}_brandbox", f".st-key-{p}_brand"
        btn = f"{bt} button"
        out.append(f"""
{bb} {{ position: relative; margin: {BRAND_MARGIN[p]};{BRAND_WIDTH.get(p, '')} }}
{bb} > [data-testid="stElementContainer"]:not({bt}) {{ position: relative; z-index: 1; pointer-events: none; }}
{bb} .kv-tip-i {{ pointer-events: auto; }}
{bb} .kv-rail-brand {{ gap: {8 if p == 'rail' else 10}px; }}
{bb} [data-testid="stMarkdownContainer"] {{ margin: 0 !important; }}
{bt} {{ position: absolute !important; inset: 0; width: 100% !important; height: 100%; z-index: 0; }}
{bt} [data-testid="stButton"], {bt} [data-testid="stButton"] > div, {bt} [data-testid="stTooltipIcon"],
{bt} [data-testid="stTooltipHoverTarget"] {{ width: 100% !important; height: 100% !important; }}
{btn} {{ width: 100% !important; height: 100% !important; min-height: 0 !important; background: transparent !important;
  border: none !important; box-shadow: none !important; padding: 0 !important; border-radius: {K.V4_RADIUS["chip"]}px !important;
  cursor: pointer; outline: none; }}
{btn} p {{ opacity: 0; }}
{btn}:hover, {btn}:active, {bb}:has(.kv-tip-i:hover) {btn} {{ background: {v["rail_block_bg"]} !important; }}
{btn}:focus-visible {{ outline: 2px solid {v["rail_text"]} !important; outline-offset: -2px; }}
{btn}:focus:not(:focus-visible) {{ outline: none !important; }}""")
    return "".join(out) + "\n"


def rail_css() -> str:
    """The menu's static rules (v4 rail tokens). Selectors start with .stApp so they win over the old stylesheet's
    'section[data-testid=stSidebar] { display: none !important }' (app/wb/style.py, kept byte for byte)."""
    v = V
    sb = '.stApp section[data-testid="stSidebar"]'
    return f"""
:root {{ --kv-rail-on-bg: {v["rail_active_bg"]}; --kv-rail-on: {v["rail_active_text"]}; --kv-rail-badge: {v["rail_badge"]};
  --kv-rail-badge-t: {v["rail_badge_text"]}; }}
{sb} {{ display: block !important; width: {W}px !important; min-width: {W}px !important; max-width: {W}px !important;
  background: {v["rail_bg"]} !important; transform: none !important; }}
{sb} [data-testid="stSidebarContent"] {{ background: {v["rail_bg"]}; width: {W}px !important; }}
{sb} > div:not([data-testid="stSidebarContent"]) {{ display: none !important; }}
.stApp [data-testid="stSidebarHeader"], .stApp [data-testid="stSidebarCollapseButton"], .stApp [data-testid="stSidebarResizeHandle"] {{ display: none !important; }}
{sb} [data-testid="stSidebarUserContent"] {{ padding: 10px 12px 16px !important; }}  /* R3-7: 16 - the brand plate padding 6 */
{sb} [data-testid="stVerticalBlock"] {{ gap: 2px; }}
{sb} p, {sb} span:not([data-testid="stIconMaterial"]), {sb} div, {sb} b {{ color: {v["rail_text"]}; }}
{sb} [data-testid="stHorizontalBlock"] {{ gap: 4px; flex-wrap: nowrap !important; }}
{sb} [data-testid="stColumn"] {{ min-width: 0 !important; }}
{sb} [data-testid="stButton"] button {{ background: transparent; border: none; color: {v["rail_text"]}; justify-content: flex-start;
  min-height: 32px; height: 32px; padding: 0 10px; border-radius: {K.V4_RADIUS["chip"]}px; box-shadow: none; gap: 8px; }}
{sb} [data-testid="stButton"] button:hover {{ background: {v["rail_block_bg"]}; color: {v["rail_text"]}; }}
{sb} [data-testid="stButton"] button:focus-visible {{ outline: 2px solid {v["rail_active_text"]}; outline-offset: -2px; }}
{sb} [data-testid="stButton"] button > div, .st-key-drawer_panel [data-testid="stButton"] button > div {{
  justify-content: flex-start; flex: 1 1 auto; width: auto; gap: 8px; min-width: 0; overflow: hidden; }}
{sb} [data-testid="stButton"] button p {{ font-size: 13px; font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
{sb} [data-testid="stButton"] button [data-testid="stIconMaterial"] {{ font-size: 17px; color: {v["rail_text_2"]}; }}
/* KVI2 R3-10 (section 1): the icon column is never squeezed (a long English name pushed it under the text) and every
   item's text starts on one line - items without an icon get the icon column as padding */
{sb} [data-testid="stButton"] button [data-testid="stIconMaterial"], .st-key-drawer_panel [data-testid="stButton"] button [data-testid="stIconMaterial"] {{
  flex: 0 0 18px; width: 18px; min-width: 18px; text-align: center; overflow: hidden; }}
{sb} [data-testid="stButton"] button span:has(> [data-testid="stIconMaterial"]),
.st-key-drawer_panel [data-testid="stButton"] button span:has(> [data-testid="stIconMaterial"]) {{
  flex: 0 0 18px; width: 18px; min-width: 18px; }}  /* text_fit EN round d: Streamlit's 15 px icon box let the icon drift 1-3 px */
{sb} [data-testid="stButton"] button span:has([data-testid="stIconMaterial"]),
.st-key-drawer_panel [data-testid="stButton"] button span:has([data-testid="stIconMaterial"]) {{
  justify-content: flex-start !important; }}  /* a long name with a badge overflowed its centred box to the left */
{sb} [data-testid="stButton"] button:not(:has([data-testid="stIconMaterial"])) p,
.st-key-drawer_panel [data-testid="stButton"] button:not(:has([data-testid="stIconMaterial"])) p {{ padding-left: 26px; }}
{sb} [data-testid="stButton"] button::after {{ margin-left: auto; font-size: 11px; font-weight: 700; color: {v["rail_text_2"]};
  font-variant-numeric: tabular-nums; line-height: 18px; }}
{sb} [class*="st-key-rail_rs"] button p {{ font-size: 12px; font-weight: 400; padding-left: 26px; }}
/* KVI2 R3-9 (items 43 · 44): a recent session 「유니셈 · 자동 초안」 + its time - the name may take two lines instead of an
   ellipsis (text_fit found it cut beside the session menu) */
{sb} [class*="st-key-rail_rs"] button {{ height: auto; min-height: 32px; padding-top: 3px; padding-bottom: 3px; }}
/* text_fit EN round e: the row's tooltip wrapper (help=) did not stretch, so the button was 126 px and a name showed
   only 「유니…」 - the wrapper and the button take the whole row */
{sb} [class*="st-key-rail_rs"]:not([class*="rsm"]) [data-testid="stTooltipHoverTarget"],
{sb} [class*="st-key-rail_rs"]:not([class*="rsm"]) [data-testid="stTooltipIcon"],
.st-key-drawer_panel [class*="st-key-drawer_rs"]:not([class*="rsm"]) [data-testid="stTooltipHoverTarget"],
.st-key-drawer_panel [class*="st-key-drawer_rs"]:not([class*="rsm"]) [data-testid="stTooltipIcon"] {{ width: 100% !important; display: flex !important; }}
{sb} [class*="st-key-rail_rs"]:not([class*="rsm"]) button,
.st-key-drawer_panel [class*="st-key-drawer_rs"]:not([class*="rsm"]) button {{ width: 100% !important; flex-wrap: wrap; }}
/* the menu is 151 px wide: the time goes under the name (small, every row two lines - the fixed height of 1-C 39), so
   the name has the whole row instead of 66 px (「유니…」) */
{sb} [class*="st-key-rail_rs"]:not([class*="rsm"]):not([class*="rs_all"]) button::after,
.st-key-drawer_panel [class*="st-key-drawer_rs"]:not([class*="rsm"]):not([class*="rs_all"]) button::after {{
  flex-basis: 100%; margin-left: 0 !important; padding-left: 26px; text-align: left; font-weight: 400 !important; font-size: 11px; }}
{sb} [class*="st-key-rail_rs"]:not([class*="rsm"]) button > div,
.st-key-drawer_panel [class*="st-key-drawer_rs"]:not([class*="rsm"]) button > div {{ flex: 1 1 100% !important; min-width: 0 !important; max-width: 100% !important; }}
{sb} [class*="st-key-rail_rs"]:not([class*="rsm"]) button [data-testid="stMarkdownContainer"],
.st-key-drawer_panel [class*="st-key-drawer_rs"]:not([class*="rsm"]) button [data-testid="stMarkdownContainer"] {{ width: 100% !important; max-width: 100% !important; }}
{sb} [class*="st-key-rail_rs"] button p {{ padding-left: 26px; max-width: 100%; box-sizing: border-box; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; line-height: 1.3; }}
/* KVI2 R3-10 (1-B 1): the session-menu button in the menu's dark look (was a white box cut at the edge), its popup a small
   list with delete in red under a line */
{sb} [class*="st-key-rail_rsm"] button, .st-key-drawer_panel [class*="st-key-drawer_rsm"] button {{ background: transparent !important;
  border: none !important; color: {v["rail_text_2"]} !important; min-height: 28px; height: 28px; width: 28px; padding: 0 !important; }}
{sb} [class*="st-key-rail_rsm"] button:hover {{ background: {v["rail_block_bg"]} !important; color: {v["rail_text"]} !important; }}
{sb} [class*="st-key-rail_rsm"] button [data-testid="stIconMaterial"] {{ display: none; }}
[data-testid="stPopoverBody"]:has([class*="st-key-rail_rso"]), [data-testid="stPopoverBody"]:has([class*="st-key-drawer_rso"]) {{
  min-width: 132px !important; width: 132px !important; padding: 4px !important; }}
[data-testid="stPopoverBody"] [class*="_rso"] button, [data-testid="stPopoverBody"] [class*="_rsd"] button {{ justify-content: flex-start;
  border: none; background: transparent; min-height: 30px; padding: 0 10px; }}
[data-testid="stPopoverBody"] [class*="_rsd"] {{ border-top: 1px solid {v["card_line"]}; padding-top: 2px; }}
[data-testid="stPopoverBody"] [class*="_rsd"] button p {{ color: {v["fail"]} !important; }}
[data-testid="stPopoverBody"] [class*="_rso"] button:hover, [data-testid="stPopoverBody"] [class*="_rsd"] button:hover {{ background: {v["bg"]}; }}
{sb} [class*="st-key-rail_upload"] button, {sb} [class*="st-key-rail_fav"] button {{ justify-content: center; padding: 0; }}
{sb} [class*="st-key-rail_upload"] button > div, {sb} [class*="st-key-rail_fav"] button > div {{ justify-content: center; }}
/* KVI2 R3-10 (1-C 40): the favourite star readable and its on state in the accent (both were the same white star) */
{sb} [class*="st-key-rail_fav"] button p, .st-key-drawer_panel [class*="st-key-drawer_fav"] button p {{ font-size: 16px; overflow: visible;
  text-overflow: clip; padding: 0 !important; color: {v["rail_text_2"]}; }}
{sb} [class*="st-key-rail_fav_on"] button p, .st-key-drawer_panel [class*="st-key-drawer_fav_on"] button p {{ color: {v["rail_badge"]} !important; }}
{sb} [data-testid="stMarkdownContainer"], {sb} [data-testid="stMarkdownContainer"] p,
.st-key-drawer_panel [data-testid="stMarkdownContainer"] {{ margin: 0 !important; }}
{sb} [data-testid="stDownloadButton"] button, {sb} [class*="st-key-pdf_"] button {{ background: transparent; border: 1px solid {v["rail_block_bg"]}; }}
.kv-rail-brand {{ display: flex; align-items: flex-start; gap: 10px; padding: {BRAND_PAD}px; }}
.kv-rail-brand svg {{ flex: 0 0 auto; margin-top: 2px; }}
.kv-rail-brand > div {{ flex: 1 1 auto; min-width: 0; }}
.kv-rail-brand b {{ display: block; font-size: 14px; font-weight: 700; line-height: 1.25; color: {v["rail_text"]}; white-space: nowrap; }}
.kv-rail-brand > div > span {{ display: block; font-size: 11px; line-height: 1.35; color: {v["rail_text_2"]}; margin-top: 3px; white-space: nowrap; }}
.kv-rail-brand .kv-rail-v {{ margin-left: auto; }}
{sb} .kv-tip-i {{ color: {v["rail_text_2"]}; border-color: {v["rail_text_3"]}; }}
.kv-rail-h {{ font-size: 11px; color: {v["rail_text_3"]} !important; padding: 14px 10px 4px; font-weight: 500; line-height: 1.3; }}
.kv-rail-life {{ font-size: 11px; line-height: 1.4; color: {v["rail_text_2"]}; padding: 2px 10px 6px; }}
.kv-rail-dart {{ display: inline-block; margin-top: 6px; font-size: 12px; color: {v["rail_text_2"]} !important; text-decoration: none; }}
.kv-rail-dart:hover {{ color: {v["rail_text"]} !important; text-decoration: underline; }}
.kv-rail-co {{ background: {v["rail_block_bg"]}; border-radius: {K.V4_RADIUS["control"]}px; padding: 10px 10px 8px; margin: 10px 0 6px; }}
.kv-rail-co b {{ display: block; font-size: {K.V4_TYPE["rail_company"][0]}px; font-weight: 700; color: {v["rail_text"]}; }}
.kv-rail-co > span {{ display: block; font-size: 11px; color: {v["rail_text_2"]}; margin: 2px 0 6px; }}
.kv-rail-co .kv-rail-en {{ display: block; font-style: normal; font-size: 11px; line-height: 1.3; color: {v["rail_text_2"]}; margin-top: 1px;
  padding-right: 26px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}  /* R3-10F (14): one line + tooltip */
/* the bottom 「? 단축키」 is not a menu item of the page list: no icon-column padding (it cut 「? Shortcuts」) */
.st-key-rail_keys button p, .st-key-drawer_keys button p {{ padding-left: 0 !important; overflow: visible !important; text-overflow: clip !important; }}
[class*="st-key-rail_rsm"] button p, [class*="st-key-drawer_rsm"] button p {{ overflow: visible !important; text-overflow: clip !important; padding: 0 !important; }}
.kv-rail-co .kv-nowrap {{ white-space: nowrap; }}
{sb} .kv-rail-co .kv-chip {{ font-size: 11px; }}
{sb} .kv-rail-co .kv-chip.kv-pass, {sb} .kv-rail-co .kv-chip.kv-pass * {{ color: #86EFAC; }}
{sb} .kv-rail-co .kv-chip.kv-hold, {sb} .kv-rail-co .kv-chip.kv-hold * {{ color: #FCD34D; }}
[class*="st-key-rail_co"], [class*="st-key-drawer_co"] {{ position: relative; }}
[class*="st-key-rail_fav"], [class*="st-key-drawer_fav"] {{ position: absolute !important; top: 16px; right: 6px; width: 28px !important; }}
.kv-rail-co b {{ padding-right: 26px; }}
.kv-rail-co b.kv-en1 {{ white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}  /* R6-0F: a long English name */
.kv-rail-gap {{ height: 18px; }}
{sb} [data-testid="stSidebarUserContent"] > div > [data-testid="stVerticalBlock"],
{sb} [data-testid="stSidebarUserContent"] > [data-testid="stVerticalBlock"] {{ min-height: calc(100dvh - 32px); }}
.st-key-rail_bottom {{ margin-top: auto; }}
/* KVI2 R3-10 (1-C 21 · 47): the bottom group stays at the bottom of the window when the menu is longer than it */
{sb} [data-testid="stLayoutWrapper"]:has(> .st-key-rail_bottom), .st-key-rail_bottom {{ position: sticky; bottom: 0; z-index: 3;
  background: {v["rail_bg"]}; padding-top: 4px; box-shadow: 0 -8px 8px -8px {v["rail_bg"]}; }}
[class*="st-key-rail_unitrow"], [class*="st-key-rail_langrow"], [class*="st-key-drawer_unitrow"], [class*="st-key-drawer_langrow"] {{
  justify-content: space-between; flex-wrap: nowrap !important; padding-right: 4px; }}
[class*="_unitrow"] [data-testid="stElementContainer"]:first-child, [class*="_langrow"] [data-testid="stElementContainer"]:first-child {{ flex: 0 0 auto; width: auto !important; }}
{sb} [data-testid="stLayoutWrapper"]:has(> .st-key-rail_bottom) {{ margin-top: auto; }}
.kv-keys {{ display: flex; flex-direction: column; gap: 2px; }}
.kv-keys-r {{ display: flex; justify-content: space-between; align-items: center; gap: 16px; padding: 7px 0;
  border-top: 1px solid {v["card_line_in"]}; font-size: 13px; color: {v["text"]}; }}
.kv-keys-r:first-child {{ border-top: none; }}
.kv-keys kbd {{ font-family: inherit; font-size: 12px; font-weight: 700; background: {v["segment_bg"]}; border: 1px solid {v["input_border"]};
  border-radius: {K.V4_RADIUS["badge"]}px; padding: 1px 7px; white-space: nowrap; }}
.kv-keys p {{ font-size: 12px; color: {v["text_2"]}; margin: 10px 0 8px; }}
.kv-rail-row {{ display: flex; align-items: center; justify-content: space-between; padding: 4px 4px 6px; gap: 8px; }}
.kv-rail-pub {{ background: {v["rail_public_badge"]}; color: {v["rail_public_badge_text"]} !important; font-size: 11px; font-weight: 700;
  padding: 1px 7px; border-radius: {K.V4_RADIUS["badge"]}px; }}
.kv-rail-data, .kv-rail-lab {{ font-size: 12px; color: {v["rail_text_2"]} !important; }}
.kv-rail-lab {{ padding-left: 4px; white-space: nowrap; display: inline-block; min-width: 56px; }}
{sb} [data-testid="stButtonGroup"] {{ background: {v["rail_block_bg"]}; border-radius: {K.V4_RADIUS["control"]}px; padding: 2px; }}
{sb} [data-testid="stButtonGroup"] button {{ min-height: 26px; height: 26px; padding: 0 8px; border: none; background: transparent; }}
{sb} [data-testid="stButtonGroup"] button p {{ font-size: 12px; color: {v["rail_text_2"]}; }}
{sb} [data-testid="stButtonGroup"] button[aria-checked="true"], {sb} [data-testid="stButtonGroup"] button[data-selected="true"] {{ background: {v["rail_text"]}; }}
{sb} [data-testid="stButtonGroup"] button[aria-checked="true"] p, {sb} [data-testid="stButtonGroup"] button[data-selected="true"] p {{ color: {v["rail_bg"]}; font-weight: 700; }}
.kv-rail-links {{ display: flex; flex-direction: column; align-items: flex-end; gap: 2px; }}
.kv-rail-links a {{ font-size: 11px; color: {v["rail_text_2"]} !important; text-decoration: none; white-space: nowrap; }}
.kv-rail-links a:hover {{ color: {v["rail_text"]} !important; }}
/* KVI2 R3-6 / R3-7: the logo block button (brand_css) */
{brand_css()}.st-key-railtop {{ display: none !important; }}
/* Streamlit's empty header toolbar lies over the top-right corner (the menu button) and took its clicks */
.stApp header[data-testid="stHeader"], .stApp [data-testid="stToolbar"] {{ pointer-events: none !important; }}
.st-key-wbtabs {{ display: none !important; }}  /* the old tab row: the menu moves between tabs; kept for the 1~7 keys */
[data-testid="stElementContainer"]:has(> [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"] > style:only-child) {{ display: none; }}
.kv-railtop-b {{ display: flex; align-items: center; gap: 8px; min-width: 0; padding: 4px 8px 4px 6px; }}
.kv-railtop-b b {{ font-size: 14px; font-weight: 700; color: {v["rail_text"]}; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.kv-railtop-b span {{ font-size: 12px; color: {v["rail_text_2"]}; white-space: nowrap; }}
/* KVI2 R3-9: below 480 px the top bar keeps the logo and the page name (the app name was cut by an ellipsis there) */
@media (max-width: 480px) {{ .kv-railtop-b b {{ display: none; }} }}
.st-key-drawer_panel {{ background: {v["rail_bg"]}; width: 100%; padding: 8px 4px 12px; border-top: 1px solid {v["rail_block_bg"]}; }}
.st-key-drawer_panel [data-testid="stVerticalBlock"] {{ gap: 2px; }}
.st-key-drawer_panel * {{ color: {v["rail_text"]}; }}
.st-key-drawer_panel [data-testid="stButton"] button {{ background: transparent; border: none;
  justify-content: flex-start; min-height: 32px; padding: 0 10px; gap: 8px; }}
.st-key-drawer_panel [data-testid="stButton"] button::after {{ margin-left: auto; font-size: 11px; font-weight: 700; color: {v["rail_text_2"]}; }}
.st-key-drawer_panel [data-testid="stHorizontalBlock"], .st-key-railtop [data-testid="stHorizontalBlock"] {{
  flex-wrap: nowrap !important; gap: 4px; }}
.st-key-drawer_toggle button {{ background: {v["rail_block_bg"]} !important; border: none !important; }}
.st-key-drawer_toggle button *, .st-key-drawer_toggle button p {{ color: {v["rail_text"]} !important; }}
.st-key-drawer_panel [data-testid="stColumn"], .st-key-railtop [data-testid="stColumn"] {{
  min-width: 0 !important; width: auto !important; flex: 1 1 0 !important; }}
.st-key-railtop [data-testid="stColumn"]:last-child {{ flex: 0 0 104px !important; }}
.st-key-drawer_panel [data-testid="stButtonGroup"] button[aria-checked="true"] p {{ color: {v["rail_bg"]}; }}
.st-key-drawer_panel [data-testid="stButtonGroup"] button[aria-checked="true"] {{ background: {v["rail_text"]}; }}
@media (max-width: {NARROW - 1}px) {{
  {sb} {{ display: none !important; }}
  .st-key-railtop {{ display: flex !important; background: {v["rail_bg"]}; border-radius: {K.V4_RADIUS["card"]}px; padding: 6px 10px 6px 12px; margin-bottom: 8px; }}
}}
"""
