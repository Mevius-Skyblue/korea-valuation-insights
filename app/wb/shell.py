"""The frame of the work screen inside the main area: top row (version, 확정 · 내보내기), sub row (valuation date, example
badge, DART link, snapshot warning), the KPI band, the change notice (st.toast), the scenario row, and the start of a new
session (gate line, [평가 시작], progress).

KVI2 R3-1 (config/r3_1.yaml): the name, the search box, 이력, the ⋯ menu, the unit and mode switches and the tab row moved
to the left menu (app/wb/rail.py); the first screen is the company list (app/wb/pages/home.py). The old tab row is still
drawn but hidden, for the existing 1~7 keys (app/wb/client.py).
"""

from __future__ import annotations

import json
import time

import streamlit as st

from app.wb import components as ui
from app.wb import fmt as F
from app.wb import model as M
from app.wb import nav
from app.wb import text as tx
from app.wb.i18n import t

STAGE = {
    "draft": "자동 초안(수집·유사회사·적재 전체)",
    "draft.gate_a": "자동 평가 가능 여부(업종·적자·매출·구조) 확인",
    "draft.collect_target": "대상 회사 공시 수집",
    "draft.select_peers": "유사회사 고르기",
    "draft.collect_peers": "유사회사 공시 수집",
    "draft.load_db": "DB 적재(재무·D&A)",
    "draft.config": "설정 초안 쓰기",
    "gate_b": "재무 자료·유사회사 3곳 확인",
    "valuation": "유사회사 표",
    "session_tables": "세션 표",
    "engine": "평가 계산(DCF·상대가치·프리미엄)",
    "first_draft": "신호·판단 목록",
}


# ---------------------------------------------------------------- favourites (per workspace)


def _fav_path():
    return M.S.base().parent / "favorites.json"


def favorites() -> list[str]:
    try:
        return list(json.loads(_fav_path().read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError):
        return []


def toggle_favorite(code: str) -> None:
    f = favorites()
    f = [x for x in f if x != code] if code in f else [code, *f]
    p = _fav_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(f[:20]), encoding="utf-8")


def drop_pick() -> None:
    """Forget a company picked earlier (any navigation; KVI2 R3-1: the home table picks, the search box is gone)."""
    st.session_state.pop("picked_code", None)


# ---------------------------------------------------------------- gate line and start


GATE_LABEL = {
    "G1": "금융업 아님",
    "G1b": "금융회사형 재무구조 아님",
    "G2": "최근 3년 중 흑자 연도",
    "G3": "3년 영업이익 합계 > 0",
    "G4": "FY2025 매출 100억원 이상",
    "G5": "12월 결산",
    "G6": "지원하는 지배구조",
    "G7": "필수 재무 자료",
    "G8": "유사회사 3곳 이상",
}
FAIL_LABEL = {
    "G1": "금융업",
    "G1b": "금융회사형 재무구조",
    "G2": "최근 3년 모두 적자(매출 기준 미달)",
    "G3": "3년 영업이익 합계 0 이하",
    "G4": "매출 100억원 미만",
    "G5": "12월 결산 아님",
    "G6": "지원하지 않는 지배구조",
    "G7": "필수 재무 자료 없음",
    "G8": "유사회사 3곳 미만",
}
EXCLUDE_TIP = (
    "자동 평가에서 제외: 금융업·금융회사형 재무구조 / 최근 3년 영업이익 모두 적자이고 매출도 작음 / 매출 100억원 미만 / "
    "12월 결산 아님 / 지원하지 않는 지배구조 / 필수 재무 자료 없음 / 유사회사 3곳 미만 — 제외되면 숫자 없이 사유만"
)


def gate_line(code: str, name: str) -> dict:
    """One line: 통과 / 보류 / 제외 + path or reasons; the full table in the tooltip (labels only)."""
    ds = M.draft_state(code)
    gv = M.gate_view(ds["summary"])
    if not ds["summary"]:
        txt = f"{ui.badge('초안 없음')} 평가 시작 → 공시 수집 후 초안(보통 30~60초)"
        st.markdown(
            f"<div class='wb-subrow' title='{ui.attr(EXCLUDE_TIP)}'>자동 평가 가능 여부 {txt}</div>", unsafe_allow_html=True
        )
        return {"ok": True, "has_draft": False, "status": "초안 없음"}
    rows = "\n".join(
        f"{GATE_LABEL.get(r['id'], r['label'])}: {r['status']} {tx.plain_words(r['value'])}".strip() for r in gv["rows"]
    )
    status = M.company_status(code)  # P7-U5 U5-6: the same table as the search list
    fails = shown_fails(gv["fails"])
    nodraft = status == "제외" and not fails and M.public_no_draft(code)
    if nodraft:
        fails = [{"id": "PUB", "label": "공개 배포 범위 밖", "why": M.PUBLIC_NO_DRAFT}]
    if status == "제외":
        why = " · ".join(FAIL_LABEL.get(f["id"], f["label"]) for f in fails) or "범위 밖"
        b = ui.badge("제외", "warn") + f" · {ui.esc(why)} — 숫자 없이 사유만"
    elif status == "보류":
        b = ui.badge("보류", "yellow") + f" · {ui.esc(tx.plain_words(gv['path']))} · 확인 항목이 있어 대표값 보류"
    else:
        b = ui.badge("통과", "ok") + f" · {ui.esc(tx.plain_words(gv['path']))}"
    st.markdown(
        f"<div class='wb-subrow' title='{ui.attr(rows + chr(10) + chr(10) + EXCLUDE_TIP)}'>자동 평가 가능 여부 · {b}"
        f" <span class='wb-help'>ⓘ</span></div>",
        unsafe_allow_html=True,
    )
    if status == "제외":
        for f in fails:
            st.markdown(
                f"<p class='wb-kpi-note'>{ui.esc(FAIL_LABEL.get(f['id'], f['label']))}: {ui.esc(f['why'])}</p>",
                unsafe_allow_html=True,
            )
    return {"ok": status != "제외", "has_draft": True, "status": status}


def shown_fails(fails: list[dict]) -> list[dict]:
    """P7-U5 U5-6: a financial company (G1 / G1b) is out of scope for that reason; the revenue rule (G4: 영업수익 is not a
    sales figure there) is left off the screen line (the gate data and the ⓘ table keep it)."""
    ids = {f["id"] for f in fails}
    return [f for f in fails if not (f["id"] == "G4" and ids & {"G1", "G1b"})]


def start_block(c: nav.Ctx, code: str) -> None:
    """Gate line + [평가 시작] (+ open buttons of this company's saved sessions)."""
    u = next((x for x in M.universe() if x["code"] == code), {"name": code})
    g = gate_line(code, u["name"])
    can = g["ok"] or (not g["has_draft"] and not c.public)
    same = [r for r in M.sessions() if r["code"] == code][:3]
    cols = st.columns([1.4] + [1] * len(same) + [max(5 - len(same), 1)])
    if cols[0].button("평가 시작", key="start", type="primary", disabled=not can, help="자동 초안으로 새 평가 세션"):
        _start(code, c.mode)
    for i, r in enumerate(same, start=1):
        cols[i].button(
            f"열기 #{r['sid'][-3:]} · v{r['version']}",
            key=f"openc_{r['sid']}",
            on_click=nav.go,
            args=("summary", r["sid"], c.mode),
        )


# ---------------------------------------------------------------- KVI2 R3-9: one way to open a company


def last_session(code: str) -> dict | None:
    """The latest session of this company in this workspace (M.sessions is newest first), or None."""
    return next((r for r in M.sessions() if r["code"] == code), None)


def announce(name: str) -> None:
    """「유니셈을 열었습니다」 once, on the next drawn screen (opened_toast)."""
    st.session_state["_opened"] = name


def opened_toast() -> None:
    from app.wb.i18n import lang
    from src.report.josa import J

    name = st.session_state.pop("_opened", None)
    if name:
        from app.wb import names

        st.toast(t("open.toast", x=J(name, "을") if lang() == "ko" else names.co(name)))  # KVI2 R6-0F: English name


def open_company(code: str, mode: str, new: bool = False) -> None:
    """Open a company from anywhere (the company list, the landing search and its example chips, Enter in the list
    search): its latest session in this browser if there is one - before R3-9 every open made a new session, so 유니셈
    #001 was followed by #003 - else a new session from the automatic draft. new=True (「새 세션으로 시작」 on the
    company screen) always starts a new one. Runs in the page body (the start shows its progress box); ends with a rerun."""
    st.session_state["scen"] = "base"  # KVI2 R3-10 (1-C 85): the last company's Bear / Bull does not carry over
    r = None if new else last_session(code)
    if r is not None:
        drop_pick()
        announce(r["name"])
        nav.go("summary", sid=r["sid"], mode=mode)
        st.rerun()
    _start(code, mode)


def ask_new_session(code: str) -> None:
    """Callback of 「새 세션으로 시작」 (left menu company block): the start runs in the next body (main.run)."""
    st.session_state.pop("drawer_open", None)
    st.session_state["_new_session"] = code


def _start(code: str, mode: str) -> None:
    """New session (first draft with progress if needed) -> summary tab."""
    box = st.status("초안을 만들고 세션을 여는 중", expanded=True)
    lines, t0 = [], time.time()
    ph = box.empty()

    def on_step(name, state_, secs):
        if state_ == "start" and name != "draft":
            lines.append([STAGE.get(name, name), "진행 중", ""])
        elif state_ in ("ok", "fail"):
            lab = STAGE.get(name, name)
            hit = next((x for x in reversed(lines) if x[0] == lab), None)
            if hit is None:
                hit = [lab, "", ""]
                lines.append(hit)
            hit[1], hit[2] = ("완료" if state_ == "ok" else "실패"), f"{secs:.1f}초"
        ph.markdown(
            "".join(
                f"<div class='wb-step'><span>{ui.esc(a)}</span><span>{ui.esc(b)} {ui.esc(c_)}</span></div>" for a, b, c_ in lines
            )
            + f"<p class='wb-kpi-note'>경과 {time.time() - t0:.0f}초</p>",
            unsafe_allow_html=True,
        )

    try:
        with M.LOCK:
            s = M.S.create(code, on_step=on_step)
    except ValueError as e:
        box.update(label="자동 평가 범위 밖", state="error")
        st.error(f"초안을 만들 수 없습니다: {tx.plain_words(str(e))}")
        return
    except Exception as e:  # noqa: BLE001 - shown, the page stays
        ui._log("create", e)
        box.update(label="실패", state="error")
        st.error(f"실패: {type(e).__name__}: {e}")
        st.button("다시 시도", key="retry_create")
        return
    box.update(label=f"세션 준비 완료({time.time() - t0:.0f}초)", state="complete")
    drop_pick()
    announce(s["name"])
    nav.go("summary", sid=s["session_id"], mode=mode)
    st.rerun()


# ---------------------------------------------------------------- top row, sub row


def dirty(s: dict) -> int:
    """P7-U2 save guard: changes after the last confirmation (= versions since it; every change is a saved version)."""
    v = M.version(s)["v"]
    conf = (s.get("confirmed") or {}).get("v")
    return max(v - int(conf), 0) if conf is not None else v


def snapshot_band(c: nav.Ctx) -> None:
    """The warning when the draft's data changed after the session was made (old sub row; KVI2 R3-2 also under the v4
    summary head)."""
    w = c.o.snapshot_warnings()
    if w:
        st.markdown(
            f"<div class='wb-band-top' role='alert'>{ui.esc(t('snap.changed', w='; '.join(w)))}</div>",
            unsafe_allow_html=True,
        )


# ---------------------------------------------------------------- KPI band


SCEN_LABEL = {"pessimistic": "Bear", "base": "Base", "optimistic": "Bull"}
BAR_TABS = ("summary", "assume", "dcf", "rel", "premium")  # config/p7u2.yaml kpi_bar.tabs_with_bar


def mini_empty() -> list[tuple[str, str, str]]:
    """The fixed bar before any number is known (KVI2 R3-4: labels by key, the same Korean words)."""
    return [
        (t("sum.kpi.ps"), "—", ""),
        (t("mini.ev"), "—", ""),  # KVI2 W1: Korean 「영업가치」
        (t("sum.kpi.eq"), "—", ""),
        ("WACC / g", "—", ""),
        (t("sum.kpi.tv"), "—", ""),
    ]


def scenario() -> str:
    """The scenario the KPI band, the bar and the summary show (screen state only; Excel and report stay on Base)."""
    v = st.session_state.get("scen", "base")
    return v if v in SCEN_LABEL else "base"


def _scen_pick(key: str) -> None:
    v = st.session_state.get(key)
    if v in SCEN_LABEL:
        st.session_state["scen"] = v


def scen_switch(key: str) -> None:
    """Bear / Base / Bull. Two copies (tab row and bar) write the same state."""
    st.session_state[key] = scenario()
    st.segmented_control(
        t("scen.label"),
        list(SCEN_LABEL),
        format_func=SCEN_LABEL.get,
        key=key,
        on_change=_scen_pick,
        args=(key,),
        required=True,
        label_visibility="collapsed",
        help=t("scen.help"),  # KVI2 R3-4: by key (EN)
    )


def mini_bar(c: nav.Ctx) -> None:
    """The 44px bar (shown by client.py when the KPI band is out of view): tab menu · scenario · numbers · expand."""
    mini = st.session_state.get("_mini") or mini_empty()
    lab = {tid: t(f"rail.tab.{tid}") for tid in nav.TAB_IDS}  # KVI2 R3-2: by key (EN)
    lab["history"] = t("rail.history")  # KVI2 R3-10 (1-C 70): the same eight pages as the menu and keys 1~8
    with st.container(key="minibar"):
        a, b, m, d = st.columns([2.0, 2.1, 7.1, 1.2], vertical_alignment="center")  # R3-9: the tab name was cut at 768 / 1100
        with a, st.popover(lab.get(c.page, t("bar.tab")), width="stretch"):
            for t_id, t_lab in lab.items():
                st.button(("✓ " if t_id == c.page else "") + t_lab, key=f"mb_tab_{t_id}", on_click=nav.go, args=(t_id,), width="stretch",
                          disabled=t_id == c.page)
        with b:
            scen_switch("scen_bar")
        items = "".join(
            f"<span class='i'><span class='k'>{ui.esc(k)}</span><span class='v'>{ui.esc(v)}</span>"
            + (f"<span class='d'>{ui.esc(dd)}</span>" if dd else "")
            + "</span>"
            for k, v, dd in mini
        )
        # KVI2 R3-9 (item 9): the bar that appears on scrolling says the company too (「유니셈 › 요약」 - name first)
        from app.wb import names

        mco = names.co(c.s["name"], c.s.get("code")) if c.s else ""  # KVI2 R6-0F: English screens - the English name
        co = f"<span class='i kvi-mini-co' title='{ui.attr(mco)}'><span class='v'>{ui.esc(mco)} ›</span></span>" if c.s else ""
        m.markdown(f"<div class='kvi-mini-items'>{co}{items}</div>", unsafe_allow_html=True)
        d.markdown(
            f"<button type='button' class='kvi-exp-btn' title='{ui.attr(t('bar.expand_tip'))}'>"
            f"<span class='o'>▾ {ui.esc(t('bar.expand'))}</span><span class='x'>▴ {ui.esc(t('bar.collapse'))}</span></button>",
            unsafe_allow_html=True,
        )


class _Bad(ValueError):
    """A price box that cannot be saved; the message is the screen's (KVI2 R3-10 1-C 31)."""


def plain_corp(name: str) -> str:
    """A company name as the list shows it: 「KG에코솔루션㈜」 / 「㈜KG이니시스」 -> without the legal mark (1-C 92)."""
    import re as _re

    return _re.sub(r"\s*(?:\(주\)|㈜|주식회사)\s*", "", str(name or "")).strip()


def date_check(d: str) -> tuple[bool, bool]:
    """(valid YYYY-MM-DD, far: after today or more than 31 days from the valuation date)."""
    from datetime import date as _date
    from datetime import datetime, timedelta, timezone

    try:
        x = _date.fromisoformat(d)
    except ValueError:
        return False, False
    today = datetime.now(timezone(timedelta(hours=9))).date()
    try:
        asof = _date.fromisoformat(str(M.AS_OF))
    except ValueError:
        asof = today
    return True, x > today or abs((x - asof).days) > 31


def plain_error(msg: str) -> str:
    """Session-store messages in the screen's words (KVI2 R3-10 1-C 31): field codes -> names, 「~한다」 -> 「~습니다」."""
    import re as _re

    m = _re.match(r"\s*(close|vwap20|mktcap|상장 종속회사 종가|시세 날짜)\s*:\s*(.*)$", msg)
    if m:
        f_ = {"close": t("pub.close"), "vwap20": t("pub.vwap"), "mktcap": "시가총액"}.get(m.group(1), m.group(1))
        if "0보다" in m.group(2):
            return t("pub.err.pos", f=f_)
        if "YYYY" in m.group(2):
            return t("pub.err.date")
    return _re.sub(r"한다$", "합니다", _re.sub(r"없다$", "없습니다", msg))


def public_form(c: nav.Ctx, key: str, target_only: bool = False) -> None:
    """Public mode: target close and 20-day VWAP (KPI cell) or the listed subsidiaries', associates' and preferred closes
    (DCF bridge). Saving recalculates with the user's prices; 'example values' fills round example prices."""
    o, s = c.o, c.s
    u = s.get("public_inputs") or {}
    ex = M.example_prices()
    if u.get("example"):  # KVI2 R3-10 (1-C 8): a state line, not a red warning, while nothing was typed
        st.markdown(f"<p class='wb-kpi-note'>{ui.esc(t('pub.example_state'))}</p>", unsafe_allow_html=True)
    elif st.button(
        t("pub.example_fill"),
        key=f"pub_example_{key}",
        help=t("pub.example_tip", tc=f"{ex['target_close']:,}", tv=f"{ex['target_vwap20']:,}", oc=f"{ex['other_close']:,}"),
    ):
        for k_ in [k_ for k_ in st.session_state if str(k_).startswith("pub_") and str(k_).endswith(f"_{key}")]:
            del st.session_state[k_]
        M.S.set_public_inputs(s, M.example_inputs(o))
        st.rerun()
    import hashlib

    # the input widgets get a key per stored state, so after '예시 값' or a save the boxes show the stored values
    key = f"{key}_{hashlib.sha1(M.ukey(s).encode()).hexdigest()[:6]}"
    with st.form(f"pubform_{key}", border=False):
        close = vw = None
        subs, prefs = dict(u.get("sub_close") or {}), {k_: dict(v_) for k_, v_ in (u.get("pref") or {}).items()}
        pdate = None
        if target_only:
            # KVI2 R3-9 (item 36): while the stored prices are the screen's example values (not typed), the boxes are
            # empty with the example as a faint hint - saving the form unchanged used to store 20,000 / 19,800 as if typed
            exv = bool(u.get("example")) and not u.get("typed")
            close = st.text_input(
                t("pub.close"), value="" if exv else (f"{u['close']:.0f}" if u.get("close") else ""), key=f"pub_close_{key}",
                placeholder=t("pub.ph", x=f"{ex['target_close']:,}"),
            )  # fmt: skip
            vw = st.text_input(
                t("pub.vwap"),
                value="" if exv else (f"{u['vwap20']:.0f}" if u.get("vwap20") else ""),
                key=f"pub_vwap_{key}",
                placeholder=t("pub.ph", x=f"{ex['target_vwap20']:,}"),
                help=t("pub.vwap_tip"),  # = text.GLOSSARY["VWAP"] in Korean
            )
            pdate = st.text_input(
                t("pub.date"), value=str(u.get("date") or ""), key=f"pub_date_{key}", placeholder=t("pub.date_ph"),
                help=t("pub.date_tip"),
            )  # fmt: skip
        else:
            # KVI2 R3-10 (1-C 7 · 92): while the subsidiaries' closes are the screen's example (not typed) the boxes are
            # empty with the example as a faint hint (as the target close since R3-9); names as the company list shows them
            exs = not M.sub_typed(s)
            for kind, rows_ in (("sub", o.subs), ("as", getattr(o, "assocs", []))):
                for x in rows_:
                    cur = (u.get("sub_close") or {}).get(x["stock_code"])
                    subs[x["stock_code"]] = st.text_input(
                        t("pub.sub_close" if kind == "sub" else "pub.assoc_close", name=plain_corp(x.get("name", "")), code=x["stock_code"]),
                        value="" if exs or not cur else f"{cur:,.0f}",
                        key=f"pub_{kind}_{x['stock_code']}_{key}",
                        placeholder=t("pub.ph", x=f"{ex['other_close']:,}"),
                    )
            for p in o.prefs:
                cur = (u.get("pref") or {}).get(p) or {}
                q1, q2 = st.columns(2)
                prefs[p] = {
                    "close": q1.text_input(
                        t("pub.pref_close", p=p),
                        value=f"{cur['close']:.0f}" if cur.get("close") else "",
                        key=f"pub_pc_{p}_{key}",
                    ),
                    "listed": q2.text_input(
                        t("pub.pref_listed", p=p), value=str(cur.get("listed") or ""), key=f"pub_pl_{p}_{key}"
                    ),
                }
        ok = st.form_submit_button(t("pub.save"), type="primary")
    if ok:
        labels = {"close": t("pub.close"), "vwap": t("pub.vwap")}

        def num(x, name: str = ""):
            v_ = str(x if x is not None else "").replace(",", "").strip()
            if not v_:
                return None
            try:
                f_ = float(v_)
            except ValueError:  # KVI2 R3-10 (1-C 31): the field's name, not Python's message
                raise _Bad(t("pub.err.num", f=name or t("pub.err.this"))) from None
            if not f_ > 0:
                raise _Bad(t("pub.err.pos", f=name or t("pub.err.this")))
            return f_

        try:
            if target_only:
                num(close, labels["close"]), num(vw, labels["vwap"])
                for k_, v_ in subs.items():
                    num(v_, k_)
            d_ = str(pdate or "").strip() if target_only else ""
            if d_:
                d_ok, far = date_check(d_)
                if not d_ok:
                    raise _Bad(t("pub.err.date"))
                if far:
                    st.session_state["_pub_date_warn"] = t("pub.warn.date", d=d_, a=M.AS_OF)
            if not target_only:
                for k_, v_ in subs.items():
                    num(v_, k_)
            typed_sub = (not target_only) and any(str(v_ or "").strip() for v_ in subs.values())
            keep_ex = target_only and not num(close) and not num(vw) and bool(u.get("example"))  # empty boxes: still the example
            user = {
                "close": u.get("close") if keep_ex else (num(close) if target_only else u.get("close")),
                "vwap20": u.get("vwap20") if keep_ex else (num(vw) if target_only else u.get("vwap20")),
                # P7-U5 U5-2: saving the target form makes the price the user's (even when it equals the example value)
                "typed": True if target_only and num(close) else bool(u.get("typed")),
                "date": (str(pdate or "").strip() if target_only else u.get("date")) or None,
                "sub_close": {k_: num(v_) for k_, v_ in subs.items() if num(v_)} if (target_only or typed_sub)
                else dict(u.get("sub_close") or {}),
                "sub_typed": True if typed_sub else bool(u.get("sub_typed")),
                "pref": {
                    k_: {"close": num(v_["close"]), "listed": num(v_["listed"])}
                    for k_, v_ in prefs.items()
                    if num(v_.get("close")) and num(v_.get("listed"))
                },
            }
            if M.is_example(o, user):
                user["example"] = True
            M.S.set_public_inputs(s, user)
            st.session_state["_close_pop"] = True
            st.rerun()
        except _Bad as e:
            st.error(str(e))
        except ValueError as e:  # a message from the session store: shown in plain words
            st.error(t("pub.err.store", x=plain_error(str(e))))
    warn = st.session_state.pop("_pub_date_warn", None)
    if warn:
        st.warning(warn)
    miss = M.public_missing(o, s)
    if miss:
        st.markdown(f"<p class='wb-kpi-note wb-warn'>남은 입력: {ui.esc(', '.join(miss))}</p>", unsafe_allow_html=True)


# ---------------------------------------------------------------- change notice and tabs


def note_change(s: dict, label: str) -> None:
    """Remember the version before a change; the next run shows 'per share a -> b (Δ) · item' (st.toast, 5 s)."""
    st.session_state["toast_from"] = {"v": M.version(s)["v"], "label": label, "sid": s["session_id"]}


def toast(c: nav.Ctx) -> None:
    t = st.session_state.pop("toast_from", None)
    if not t or t.get("sid") != c.sid or not c.o:
        return
    v1 = M.version(c.s)["v"]
    if v1 == t["v"]:
        return
    try:
        a = M.result(c.o, c.s, c.mode, t["v"]).get("per_share")
        b = M.result(c.o, c.s, c.mode).get("per_share")
    except M.NeedInput:
        return
    if F.ok(a) and F.ok(b):
        st.toast(f"1주당 가치 {F.won0(a)} → {F.won0(b)}원 ({F.signed(b - a)}) · {t['label']}", duration=5)


def tab_counts(c: nav.Ctx) -> dict:
    """Pending judgements and pending filings of the open session. KVI2 R3-1: the old tab row and both menu copies ask
    for it in the same run - computed once per run and session version."""
    key = (st.session_state.get("_run_no"), c.sid, M.version(c.s)["v"], len(c.s.get("audit") or []))
    hit = st.session_state.get("_tab_counts")
    if hit and hit[0] == key:
        return hit[1]
    out = _tab_counts(c)
    st.session_state["_tab_counts"] = (key, out)
    return out


def _tab_counts(c: nav.Ctx) -> dict:
    from src.workbench import events as E

    n_j = sum(
        1 for j in (c.s.get("judgements") or {}).values() if j.get("status") == "미처리" and j.get("category") != E.MOVED_CATEGORY
    )
    try:
        n_e = E.pending(c.o.cfg, c.s)
    except Exception:  # noqa: BLE001 - the count is left out
        n_e = 0
    return {"assume": n_j, "events": n_e}


def tabs(c: nav.Ctx, scen_row: bool = False) -> None:
    """The hidden old tab row (the 1~7 keys). KVI2 R3-4: every screen draws the scenario switch in its v4 head, so the
    old scenario row under the tabs is gone (scen_row is kept for callers and ignored)."""
    n = tab_counts(c)
    lab = {tid: t(f"rail.tab.{tid}") for tid in nav.TAB_IDS}  # KVI2 R3-2: by key (the same Korean names)

    def fmt(t):
        return f"{lab[t]} {n[t]}" if n.get(t) else lab[t]

    def _pick():
        v = st.session_state.get(f"wbtabs_{c.page}")
        if v and v != c.page:
            nav.go(v)

    with st.container(key="wbtabs"):  # KVI2 R3-1: hidden (the left menu moves between tabs); kept for the 1~7 keys
        st.segmented_control(
            t("tabs.label"),
            nav.TAB_IDS,
            default=c.page if c.page in nav.TAB_IDS else None,
            format_func=fmt,
            key=f"wbtabs_{c.page}",
            on_change=_pick,
            label_visibility="collapsed",
        )
