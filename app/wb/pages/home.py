"""Home = the company list (KVI2 R3-1, config/r3_1.yaml R3-1-2; spec 5.3 company table, 5.4 state screens; mockup
docs/design/mockups/home_1440.jpg).

    title 회사 + search (name / stock code) + valuation date
    status tabs (전체 · 통과 · 보류 · 제외, PC also 초안 없음, ★ when there are favourites) · sort · market filter
    the company table (app/wb/ctable.py, A안 = st.dataframe row selection)

Rows come from the list data only (no snapshot or session is opened to draw the table):
    public deployment   the bundle's index.json (status, path, check_ps = the per share with the example inputs - the
                        same number the session shows on opening, P7-C3 verification value)
    PC                  the universe (KOSPI·KOSDAQ common stocks on the as-of date) + outputs/pipeline/<code>/summary.json
Picking a row: a passed or held company opens a new session exactly as 「평가 시작」 did (shell._start; the first open
in public mode fills the example prices - nav.open_session, P7-U2F D2 - which is all 「예시로 시작」 added); a PC company
without a draft shows the gate line + [평가 시작] (it calls the DART API, so never on a mere selection); an excluded company
shows why it is out of scope.

KVI2 R3-9 (config/r3_9.yaml items 8 · 32 · 6 · 33 · 34 · 7 · 31 · 51): a click on the company name or 「열기 ›」 opens it
through ONE open function (shell.open_company, also the landing search, its example chips and the menu's recent sessions):
a company with a session in this browser continues its latest session, a new one is made only by 「새 세션으로 시작」. The
확인할 것 column shows the short real reason - the reason codes the snapshots already hold, copied into the list data as
index field `why` by the bundle builder (why_codes); the first one + 「외 N」.
"""

from __future__ import annotations

import json

import streamlit as st

from app.wb import ctable, kit, nav
from app.wb import model as M
from app.wb.i18n import lang, t

TABS_PUBLIC = ["all", "pass", "hold", "out"]
MARKETS = ["all", "KOSPI", "KOSDAQ"]
STATUS_KEY = {"통과": "pass", "보류": "hold", "제외": "out", "초안 없음": "nodraft"}
_PC_ROWS: dict = {}  # (code, summary mtime) -> row part from summary.json (only new or rewritten files are read)
_BUILT: set = set()  # processes that have built the rows once (the 'server just woke' card shows before that)


# ---------------------------------------------------------------- rows


HOLD_WHY = (  # guard reason keys of a held draft (summary.diagnostics.guard.reasons[].key) with a short list text
    "far_from_market", "far_from_both", "terminal_heavy", "equity_nonpositive", "key_metric_missing", "holding_no_listed_sub",
    "sotp_market_high", "sotp_market_low", "sotp_share_mismatch", "sotp_parent_ev",
    "bs_item_zero", "bs_off_history", "debt_unread",  # KVI2 R6-0 · R6-2c4a3: input-data holds (config/r6_0.yaml, p7x2b.yaml)
)  # fmt: skip


def why_codes(snap: dict | None) -> list[str] | None:
    """The reason codes of one public snapshot for the list: a held draft -> its guard keys, an excluded company -> its
    gate fails (G1 … G8, the revenue rule left off for a financial company as on its card), 'PUB' when the public set has
    no draft. None: nothing to say (passed). Only codes already in the snapshot - nothing is recomputed."""
    from app.wb import shell

    if not snap:
        return None
    s = snap.get("summary") or {}
    if snap.get("kind") == "evaluable":
        if not snap.get("hold"):
            return None
        return [r.get("key") for r in ((s.get("diagnostics") or {}).get("guard") or {}).get("reasons") or [] if r.get("key")]
    fails = [f["id"] for f in shell.shown_fails(M.gate_view(s)["fails"])]
    return fails or ["PUB"]


def why_text(codes: list[str] | None) -> str:
    """「Peer 범위 밖」 / 「금융업 외 1」: the first reason + how many more."""
    words = []
    for c in codes or []:
        k = f"home.why.{c}" if c in HOLD_WHY else f"gate.fail.{c.lower()}"
        w = t(k)
        if w != k and w not in words:
            words.append(w)
    if not words:
        return ""
    return words[0] if len(words) == 1 else t("home.why_more", x=words[0], n=len(words) - 1)


def _check(status: str, path: str | None, why: list[str] | None = None) -> str:
    if status in ("hold", "out"):
        w = why_text(why)
        if w:
            return w
        # no reason code in the list data (an older bundle or the PC list): the company's own screen says why
        return t("home.check.open_for_reason")
    if status == "nodraft":
        return t("home.check.nodraft")
    if path == "sotp":
        return t("home.check.sotp")
    return ""


def _path_from_summary(s: dict) -> str | None:
    if not bool((s.get("gate") or {}).get("passed")):
        return None
    notes = {n.get("rule") for n in ((s.get("gate") or {}).get("notes") or [])}
    if "G6_sotp_path" in notes:
        return "sotp"
    if "G23_loss_path" in notes:
        return "loss"
    return "nci" if (s.get("facts") or {}).get("nci_path") else "general"


def _public_rows() -> list[dict]:
    from src.workbench.public_deploy import index

    out = []
    for x in index().values():
        ev = x.get("kind") == "evaluable"
        status = ("hold" if x.get("hold") else "pass") if ev else "out"
        path = x.get("path") if ev else None
        out.append(
            {
                "name": x["name"],
                "code": x["code"],
                "market": x.get("market", ""),
                "path": path,
                "status": status,
                "ps": x.get("check_ps") if ev else None,
                "need_price": path == "sotp",  # the value needs the subsidiaries' prices (spec 5.3)
                "why": x["why"] if "why" in x else _why_local(x),  # KVI2 R3-9: the reason codes (bundle index field)
            }
        )
    return out


_WHY_LOCAL: dict = {}


def _why_local(x: dict) -> list[str] | None:
    """An index without the `why` field (the PC copy of the public set, data/public_snapshot): the same codes read from
    the snapshot once per process. The published bundle has the field (scripts/build_public_bundle.py)."""
    if x.get("kind") == "evaluable" and not x.get("hold"):
        return None
    if x["code"] not in _WHY_LOCAL:
        from src.workbench.public_deploy import snapshot

        try:
            _WHY_LOCAL[x["code"]] = why_codes(snapshot(x["code"]))
        except Exception:  # noqa: BLE001 - no reason in the list then (the company screen says it)
            _WHY_LOCAL[x["code"]] = None
    return _WHY_LOCAL[x["code"]]


def _pc_rows() -> list[dict]:
    summ = {}
    for f in sorted((M.ROOT / "outputs" / "pipeline").glob("*/summary.json")):
        k = (f.parent.name, f.stat().st_mtime_ns)
        if k not in _PC_ROWS:
            try:
                s = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            stk = STATUS_KEY[M.gate_status(s)]
            _PC_ROWS[k] = {
                "why": why_codes({"kind": "evaluable" if stk in ("pass", "hold") else "out", "hold": stk == "hold", "summary": s}),
                "status": stk,
                "path": _path_from_summary(s),
                "ps": (s.get("headline") or {}).get("per_share"),
            }
        summ[f.parent.name] = _PC_ROWS[k]
    out = []
    for u in M.universe():
        r = summ.get(u["code"], {"status": "nodraft", "path": None, "ps": None, "why": None})
        out.append(
            {
                "name": u["name"],
                "code": u["code"],
                "market": u.get("market", ""),
                "path": r["path"],
                "status": r["status"],
                "ps": r["ps"] if r["status"] in ("pass", "hold") else None,
                "need_price": False,  # PC mode has the prices (DB)
                "why": r.get("why"),
            }
        )
    return out


def rows() -> list[dict]:
    """Every company of the list with the table columns (status 'pass' | 'hold' | 'out' | 'nodraft')."""
    out = _public_rows() if M.public_deploy() else _pc_rows()
    for r in out:
        r["check"] = _check(r["status"], r["path"], r.get("why"))
    return out


def search_hit(r: dict, q: str) -> bool:
    """KVI2 R3-10 (section 3): Korean name, DART English name, alias or stock code, one normalisation (app/wb/suggest)."""
    from app.wb import suggest

    return suggest.hit(r, q)


# ---------------------------------------------------------------- filters


def _clear_filters() -> None:
    st.session_state["home_status"] = "all"
    st.session_state["home_market"] = "all"


def _clear_search() -> None:
    st.session_state["home_q"] = ""


def _entered() -> None:
    """KVI2 R3-9 (item 33): Enter in the search box (the browser script presses the hidden button after the key, so leaving
    the box does not count) - one hit is opened in this run, as the landing search."""
    st.session_state["_home_enter"] = True


def _tabs(c: nav.Ctx) -> list[str]:
    tabs = list(TABS_PUBLIC)
    if not c.public:
        tabs.insert(3, "nodraft")
    from app.wb import shell

    if shell.favorites():
        tabs.append("fav")
    return tabs


def _tab_hit(r: dict, tab: str, favs: set) -> bool:
    if tab == "all":
        return True
    if tab == "fav":
        return r["code"] in favs
    return r["status"] == tab


def _sort_box() -> str:
    """The sort select box. KVI2 R6-0H (item 3): the browser keeps a select box's option texts while its key stays the
    same, so after 「한」 ↔ 「EN」 it showed the other language until a reload - the key carries the language and the
    chosen sort is kept apart (home_sort_v), so the new box opens on the same choice in the new language."""
    from app.wb.i18n import lang

    labels = {k: t(f"home.sort.{k}") for k in ctable.SORTS}
    opts = list(labels)
    cur = st.session_state.get("home_sort_v")
    key = f"home_sort_{lang()}"
    if st.session_state.get(key) not in opts:  # a new box (language just switched): start from the kept choice
        st.session_state[key] = cur if cur in opts else opts[0]
    sort = st.selectbox(t("home.sort.label"), opts, format_func=labels.get, key=key, label_visibility="collapsed")
    st.session_state["home_sort_v"] = sort
    return sort


def _seg(key: str, options: list[str], fmt, default: str) -> str:
    if st.session_state.get(key) not in options:
        st.session_state[key] = default
    st.segmented_control(key, options, format_func=fmt, key=key, required=True, label_visibility="collapsed")
    return st.session_state[key]


# ---------------------------------------------------------------- page


def _header() -> str:
    a, b, d = st.columns([0.7, 4.2, 1.8], vertical_alignment="center")
    a.markdown(f'<h1 class="kv-home-h">{kit.esc(t("home.title"))}</h1>', unsafe_allow_html=True)
    with b, st.container(horizontal=True, vertical_alignment="center", gap="small", key="home_qrow"):
        q = st.text_input(
            t("home.search"), key="home_q", placeholder=t("home.search"), label_visibility="collapsed", icon=":material/search:",
            help=t("home.enter_hint"),
        )
        if q:  # KVI2 R3-10 (1-C 12): a clear button while there is a query
            st.button("✕", key="home_q_clear", on_click=_clear_search, help=t("home.clear"), type="tertiary")
    with st.container(key="home_enter"):  # hidden; the browser script presses it after Enter in the box (client.py)
        st.button("Enter", key="home_enter_go", on_click=_entered)
    from app.wb import basis

    mode = "public" if M.public_deploy() or st.query_params.get("m") == "public" else "pc"
    d.markdown(  # R3-5 3-2: the data basis next to the valuation date
        f'<div class="kv-home-asof">{kit.esc(t("home.asof", d=M.AS_OF))} · {basis.html(None, mode)}</div>',
        unsafe_allow_html=True,
    )
    return q or ""


def _excluded(code: str, name: str, boxed: bool = True) -> None:
    """The out-of-scope card (KVI2 R3-2, spec 5.4 범위 밖 회사): why (gate labels by key; the long Korean reason in Korean
    only), the method that fits instead, and what can still be seen (the reference pages; no session is made)."""
    from app.wb import shell

    ds = M.draft_state(code)
    gv = M.gate_view(ds["summary"])
    fails = shell.shown_fails(gv["fails"])
    if not fails and M.public_no_draft(code):
        fails = [{"id": "PUB", "why": M.PUBLIC_NO_DRAFT}]
    items = (
        "".join(
            f"<li><b>{kit.esc(t('gate.fail.' + f['id'].lower()))}</b>"
            + (f" — {kit.esc(f.get('why', ''))}" if lang() == "ko" and f.get("why") else "")
            + "</li>"
            for f in fails
        )
        or f"<li>{kit.esc(t('home.check.out'))}</li>"
    )
    methods = list(dict.fromkeys(t("out.method." + f["id"].lower()) for f in fails)) or [t("out.method.pub")]
    import contextlib

    with kit.card_box("home_out", t("home.out.title", name=name, code=code)) if boxed else contextlib.nullcontext():
        st.markdown(
            f'<div class="kv-out kv-root"><span class="h">{kit.esc(t("out.reason"))}</span><ul class="kv-home-ul">{items}</ul>'
            f'<span class="h">{kit.esc(t("out.method"))}</span><ul class="kv-home-ul">'
            + "".join(f"<li>{kit.esc(m)}</li>" for m in methods)
            + f'</ul><span class="h">{kit.esc(t("out.see"))}</span></div>',
            unsafe_allow_html=True,
        )
        with st.container(horizontal=True, key="home_out_see", gap="small"):
            for pid, k in (("ref_rates", "out.see.rates"), ("ref_premium", "out.see.premium"), ("ref_method", "out.see.method")):
                if st.button(t(k), key=f"out_{pid}"):  # inside the window a button reruns the window only: move, then rerun
                    nav.go(pid)
                    st.rerun()


def _picked(c: nav.Ctx, code: str, rmap: dict) -> None:
    from app.wb import shell

    r = rmap.get(code)
    if r is None:
        return
    if r["status"] in ("pass", "hold"):
        st.session_state["home_n"] = st.session_state.get("home_n", 0) + 1  # the next table is a new widget: no selection
        shell.open_company(code, c.mode)  # KVI2 R3-9: continues this company's latest session, else a new one
    elif r["status"] == "out":
        # KVI2 R3-10 (1-C 6): the reason in a window - the card below the full-height table was off the screen
        st.session_state["home_n"] = st.session_state.get("home_n", 0) + 1
        from app.wb import names  # KVI2 R6-0F: English screens - the DART English name in the dialog title

        st.dialog(t("home.out.title", name=names.co(r["name"], code), code=code), width="large")(_excluded)(code, r["name"], False)
    else:  # PC, no draft yet: the gate line and the explicit [평가 시작] (calls the DART API)
        with kit.card_box("home_start"):
            shell.start_block(c, code)


def no_match_html(q: str) -> str:
    """The no-result card: 「‘…’와 맞는 회사가 없습니다」 + try the Korean name or the stock code (no scope claim)."""
    return (
        f'<div class="kv-state kv-root" role="status"><div class="ic" aria-hidden="true">∅</div>'
        f'<h3>{kit.esc(t("home.none.title", q=q.strip()))}</h3><p>{kit.esc(t("home.none.body"))}</p></div>'
    )


def suggest_data(rows: list[dict]) -> None:
    """The hidden list the browser's suggestion box reads (landing and company list)."""
    from app.wb import suggest

    st.markdown(suggest.data_html(rows, lang(), t("sg.empty")), unsafe_allow_html=True)


def empty_kind(public: bool, any_hit: bool) -> str:
    """Which empty state (spec 5.4): the filters hide every search match -> 'empty.filter'; nothing in the list matches
    the search -> 'out_of_scope' (public: not among the 190) or 'not_listed' (PC: not a listed common stock)."""
    if any_hit:
        return "empty.filter"
    return "out_of_scope" if public else "not_listed"


def render(c: nav.Ctx) -> None:
    st.markdown(f"<style>{css()}</style>", unsafe_allow_html=True)
    if st.session_state.pop("_session_gone", False):  # R1-4 notice as a v4 state card (once)
        st.markdown(kit.state_card("session_gone", with_action=False), unsafe_allow_html=True)
    q = _header()
    ph = None
    if not _BUILT:
        ph = st.empty()
        ph.markdown(kit.state_card("waking", with_action=False), unsafe_allow_html=True)
    allr = rows()
    _BUILT.add(1)
    suggest_data(allr)
    if ph is not None:
        ph.empty()
    from app.wb import shell

    favs = set(shell.favorites())
    working = {r["code"] for r in M.sessions()}
    for r in allr:
        r["fav"], r["working"] = r["code"] in favs, r["code"] in working
    hit = [r for r in allr if search_hit(r, q)]
    if st.session_state.pop("_home_enter", False) and q.strip():
        one = [r for r in hit if r["status"] in ("pass", "hold")]
        if len(hit) == 1 and one:
            shell.open_company(one[0]["code"], c.mode)
            return
    tabs = _tabs(c)
    mkt = st.session_state.get("home_market", "all")
    in_mkt = [r for r in hit if mkt == "all" or r["market"] == mkt]
    n = {tb: sum(1 for r in in_mkt if _tab_hit(r, tb, favs)) for tb in tabs}

    def tab_lab(tb):
        name = t("home.tab.all") if tb == "all" else (t("home.tab.fav") if tb == "fav" else t(f"status.{tb}"))
        return f"{name} {n.get(tb, 0)}"

    a, s_, m_ = st.columns([4.6, 1.5, 1.6], vertical_alignment="center")
    with a, st.container(key="home_tabs"):
        tab = _seg("home_status", tabs, tab_lab, "all")
    with s_:
        sort = _sort_box()
    with m_, st.container(key="home_mkt"):
        _seg("home_market", MARKETS, lambda x: t("home.market.all") if x == "all" else x, "all")
    shown = [r for r in in_mkt if _tab_hit(r, tab, favs)]
    if not shown:
        kind = empty_kind(c.public, bool(hit))
        if kind != "empty.filter":  # nothing in the list matches the search
            # KVI2 R3-10 (section 3): no 「190곳에 없는 회사」 claim - a name may simply be spelt another way
            st.markdown(no_match_html(q), unsafe_allow_html=True)
            x1, x2 = st.columns([1, 1.3], gap="small")
            x1.button(t("home.clear"), key="home_clear_q", on_click=_clear_search)
            x2.button(t("home.none.scope"), key="home_scope", on_click=nav.go, args=("ref_guide",), type="tertiary")
        else:  # the filters hide every match
            st.markdown(kit.state_card("empty.filter", with_action=False), unsafe_allow_html=True)
            st.button(t("state.empty.filter.action"), key="home_clear", on_click=_clear_filters)
        return
    code = ctable.render(
        shown, total=len(allr), key=f"home{st.session_state.get('home_n', 0)}", sort=sort, max_rows=15, detail=False, fill=True
    )
    if code:
        _picked(c, code, {r["code"]: r for r in allr})


TABLE_GAP = 26  # KVI2 R3-6 0-1: space above the table - its hover toolbar box (about 43 px tall incl. padding, ending 4 px
# into the grid) covered the bottom of 「KOSDAQ」; 26 px keeps the whole box below the filter row (browser check, fix F6)
TABLE_TOP = 214 + TABLE_GAP  # px above the table on a 1440 screen (page padding, title row, filter row) + the count line below


def css() -> str:
    from app.wb import tokens as K

    v = K.V4
    return f"""
.st-key-home_enter {{ display: none !important; }}
.kv-home-h {{ font-size: {K.V4_TYPE["title"][0]}px !important; font-weight: 700 !important; color: {v["text"]} !important;
  margin: 0 !important; padding: 0 !important; }}
.kv-home-asof {{ text-align: right; font-size: 12px; color: {v["text_2"]}; font-variant-numeric: tabular-nums; }}
/* KVI2 R3-6: the data-basis tooltip at the right edge opens to the left (its hidden box widened the page's scroll area) */
.kv-home-asof .kv-tip-b {{ left: auto; right: 0; transform: none; }}
.st-key-home_tabs [data-testid="stButtonGroup"] button p, .st-key-home_mkt [data-testid="stButtonGroup"] button p {{
  font-variant-numeric: tabular-nums; white-space: nowrap; font-size: 13px; }}
.st-key-home_tabs [data-testid="stButtonGroup"] {{ gap: 4px; }}
.st-key-home_tabs [data-testid="stButtonGroup"] button {{ border: none !important; background: transparent; border-radius: {K.V4_RADIUS["control"]}px !important;
  min-height: 32px; padding: 0 12px; }}
.st-key-home_tabs [data-testid="stButtonGroup"] button p {{ color: {v["text_2"]}; font-weight: 500; }}
.st-key-home_tabs [data-testid="stButtonGroup"] button[aria-checked="true"], .st-key-home_tabs [data-testid="stButtonGroup"] button[data-selected="true"] {{
  background: {v["text"]} !important; }}
.st-key-home_tabs [data-testid="stButtonGroup"] button[aria-checked="true"] p, .st-key-home_tabs [data-testid="stButtonGroup"] button[data-selected="true"] p {{
  color: {v["card"]} !important; font-weight: 700; }}
.st-key-home_mkt [data-testid="stButtonGroup"], .st-key-home_tabs [data-testid="stButtonGroup"] {{ flex-wrap: nowrap; }}
.st-key-home_mkt [data-testid="stButtonGroup"] {{ justify-content: flex-end; }}
.st-key-home_mkt [data-testid="stButtonGroup"] button {{ min-height: 30px; padding: 0 12px; border-color: {v["input_border"]} !important; background: {v["card"]}; }}
.st-key-home_mkt [data-testid="stButtonGroup"] button p {{ color: {v["text_2"]}; }}
.st-key-home_mkt [data-testid="stButtonGroup"] button[aria-checked="true"], .st-key-home_mkt [data-testid="stButtonGroup"] button[data-selected="true"] {{
  border-color: {v["text"]} !important; background: {v["card"]} !important; }}
.st-key-home_mkt [data-testid="stButtonGroup"] button[aria-checked="true"] p, .st-key-home_mkt [data-testid="stButtonGroup"] button[data-selected="true"] p {{
  color: {v["text"]} !important; font-weight: 700; }}
.kv-home-ul {{ margin: 0; padding-left: 18px; font-size: 13px; }}
.kv-out {{ display: flex; flex-direction: column; gap: 4px; }}
.kv-out .h {{ font-size: 12px; color: {v["text_2"]}; margin-top: 6px; }}
.st-key-kvcard_home_out [data-testid="stMarkdownContainer"] {{ margin-bottom: 0 !important; }}
.kv-out .kv-home-ul li {{ font-size: 13px; }}
.st-key-home_out_see [data-testid="stElementContainer"] {{ width: auto !important; }}
.st-key-home_out_see button {{ min-height: 30px; border-radius: {K.V4_RADIUS["control"]}px; }}
.st-key-home_out_see button p {{ font-size: 12px; }}
/* KVI2 R3-6 0-1 (fix F6): the market filter stays on one line - at 1100 px its column was narrower than the three buttons,
   「KOSDAQ」 wrapped to a second line right above the table and under its hover toolbar; the status tabs may wrap instead */
.st-key-home_mkt [data-testid="stButtonGroup"] > div {{ flex-wrap: nowrap !important; justify-content: flex-end; }}
[data-testid="stColumn"]:has(.st-key-home_mkt) {{ flex: 0 0 auto !important; width: auto !important; min-width: max-content !important; }}
/* KVI2 R3-6 0-1: the table's hover toolbar (view · download · search · full screen) sits above the grid - room for it */
.st-key-kvtablefill {{ margin-top: {TABLE_GAP}px; }}
/* KVI2 R3-2 step 0: the table ends at the bottom of the screen (spec 5.6); the grid scrolls inside, header fixed */
.st-key-kvtablefill [data-testid="stElementContainer"], .st-key-kvtablefill [data-testid="stFullScreenFrame"],
.st-key-kvtablefill [data-testid="stDataFrame"], .st-key-kvtablefill [data-testid="stDataFrameResizable"] {{
  max-height: calc(100dvh - {TABLE_TOP}px) !important; }}
@media (max-width: 1099px) {{
  .st-key-kvtablefill [data-testid="stElementContainer"], .st-key-kvtablefill [data-testid="stFullScreenFrame"],
  .st-key-kvtablefill [data-testid="stDataFrame"], .st-key-kvtablefill [data-testid="stDataFrameResizable"] {{
    max-height: calc(100dvh - {TABLE_TOP + 56}px) !important; }} }}
"""
