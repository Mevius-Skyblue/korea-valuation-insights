"""Navigation of the work screen (P7-U1, config/p7u.yaml screen).

State lives in the address (query params): p = tab / overlay / reference page, sid = session id, m = mode (pc / public).
A browser refresh returns to the same tab, session and latest version (the session file is the source of the values).
Old addresses of the five steps still work (f3 in the moved-location table): data -> fin, assume -> assume,
result -> summary, export -> export, select -> the first screen.
"""

from __future__ import annotations

from dataclasses import dataclass

import streamlit as st

from app.wb import components as ui
from app.wb import jobs as JB
from app.wb import model as M

TABS = [
    ("summary", "요약"),
    ("assume", "가정·판단"),
    ("dcf", "DCF"),
    ("rel", "상대가치"),
    ("premium", "경영권 프리미엄"),
    ("fin", "재무"),
    ("events", "공시·이벤트"),
]
OVERLAYS = [("history", "이력"), ("export", "확정 · 내보내기"), ("sessions", "세션 관리")]
REFS = [
    ("ref_rates", "실무 할인율 관행"),
    ("ref_accuracy", "추정 vs 실적"),
    ("ref_premium", "경영권 프리미엄 참고"),
    ("ref_method", "방법론"),
    ("ref_valid", "검증 결과"),
    ("ref_limits", "알려진 한계"),  # KVI2 R3-1: the 알려진 한계 part of 검증 결과 as its own page (menu 문서)
    ("ref_guide", "이용 안내"),
]
DOCS = [("changelog", "업데이트 내역")]  # KVI2 R2 (R3-1: in the menu's 문서 group)
TOOLS = [("calc", "간이 DCF 계산기")]  # KVI2 R3-1: was missing here, so the ⋯ menu's calculator button opened the first screen
HIDDEN = [("kit", "부품 견본")]  # KVI2 R2: the parts sample page, by address only (no menu)
LANDING = [("landing", "대문")]  # KVI2 R3-6: the landing page (first screen of the public app; the logo's target)
LEGACY = {"data": "fin", "result": "summary", "select": "start"}
TITLES = dict(TABS + OVERLAYS + REFS + DOCS + TOOLS + HIDDEN + LANDING + [("start", "시작")])
TAB_IDS = [t for t, _ in TABS]
SESSION_GONE = "이전 세션은 서버 재시작으로 지워졌습니다. 회사를 다시 고르세요."


@dataclass
class Ctx:
    page: str
    sid: str | None
    mode: str
    s: dict | None = None
    o: M.Opened | None = None
    public: bool = False  # P7-C3 public deployment: public mode only, no mode choice

    @property
    def mn(self) -> bool:
        """Amounts in 백만원 (unit toggle; 억원 by default)."""
        return st.session_state.get("unit_mn", False)


def state(public: bool = False) -> Ctx:
    qp = st.query_params
    page = qp.get("p", "")
    page = LEGACY.get(page, page)
    sid = qp.get("sid") or None
    mode = "public" if public else qp.get("m", "pc")
    if mode not in ("pc", "public"):
        mode = "pc"
    if not page and not sid and mode == "public":
        # KVI2 R3-6 (config/r3_6.yaml item1.place): an address with neither p nor sid = the landing page; a bookmark with
        # sid skips it, the menu's 회사 goes to ?p=start. PC mode keeps the company list as its first screen (the
        # practitioner's tool with the DB; the landing describes the public version)
        page = "landing"
    if page not in TITLES:
        page = "summary" if sid else "start"
    if page in TAB_IDS + ["history", "export"] and not sid:
        page = "start"
    return Ctx(page=page, sid=sid, mode=mode, public=public)


def go(page: str, sid: str | None = None, mode: str | None = None, keep_sid: bool = True) -> None:
    """Callback: change page (and session / mode). Runs before the rerun, so no st.rerun() is needed."""
    qp = st.query_params
    cur_sid = qp.get("sid")
    page = LEGACY.get(page, page)
    new = {"p": page, "m": "public" if M.public_deploy() else (mode or qp.get("m", "pc"))}
    if qp.get("lang") in ("en",):  # KVI2 R2: the language stays (?lang=en)
        new["lang"] = qp["lang"]
    s_ = sid if sid is not None else (cur_sid if keep_sid else None)
    if s_:
        new["sid"] = s_
    qp.clear()
    qp.update(new)
    if st.session_state.get("picked_code"):  # P7-U5 U5-F1: navigating (top buttons, tabs) leaves a pending pick
        from app.wb import shell

        shell.drop_pick()


def link(page: str, label: str, c: Ctx, anchor: str = "") -> str:
    """HTML link to another page of the app (full reload keeps the address state)."""
    q = f"?p={page}&m={c.mode}" + (f"&sid={c.sid}" if c.sid else "") + ("&lang=en" if st.query_params.get("lang") == "en" else "")
    return f'<a href="{q}{anchor}" target="_self">{ui.esc(label)}</a>'


@st.cache_resource(max_entries=12, show_spinner=False)
def _opened(sid: str, key: str, no_db: bool, ws: str) -> M.Opened:
    return M.Opened(sid)


def open_session(c: Ctx) -> None:
    """Load the session file (every run) and the cached heavy part of an open session."""
    if not c.sid:
        return
    try:
        c.s = M.load(c.sid)
    except FileNotFoundError:
        if c.mode == "public":
            # KVI2 R1-4: the public server keeps sessions in a temporary workspace that a restart removes - drop the sid
            # from the address and go to the first screen, so the notice shows once (the next run has no sid)
            st.query_params.pop("sid", None)
            if not c.page.startswith("ref_"):  # reference pages need no session: stay there
                st.query_params["p"] = "start"
                c.page = "start"
            c.sid = None
            st.session_state["_session_gone"] = True  # KVI2 R3-1: the home shows it once as a v4 state card
            if c.page.startswith("ref_"):
                st.info(SESSION_GONE)
            return
        st.warning("세션을 찾을 수 없습니다(삭제됨). 검색창에서 다시 고르세요.")
        c.sid = None
        return
    if c.page in ("start", "sessions", "calc", "changelog", "landing") or c.page.startswith("ref_"):
        return
    c.o = _opened(c.sid, M.open_key(c.s), M.no_db(), str(M.S.workspace() or ""))  # P7-C3: per workspace
    if c.mode == "public" and not c.s.get("public_inputs"):
        # P7-U2F D2: the first open in public mode starts from the example prices (marked example, as the button does);
        # the user's own values replace them
        M.S.set_public_inputs(c.s, M.example_inputs(c.o))
        c.s = M.load(c.sid)
    if (c.mode == "pc" or c.public) and JB.prepare_on():
        JB.standby(c.sid)  # prepared confirmation: the Excel model of the current state (C2-F3)
    JB.ensure_warm()  # a pre-started job process for the next 확정 (fix C4-F1)
