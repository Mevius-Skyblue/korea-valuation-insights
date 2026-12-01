"""확정 · 내보내기 (top button, P7-U1): the six report boxes the evaluator writes, purpose / premise / evaluator, the
pre-confirmation check (pending judgements, written boxes, hold, market price), confirm (a second confirmation when
judgements are still pending) -> Excel model as soon as it is written, report and session file; the Excel <-> engine
reconciliation and the report run in the background and the status refreshes by itself. Public mode: the user's market
inputs -> public export -> KRX scan of the outputs (download only with 0 hits; the deployment keeps files 6 hours)."""

from __future__ import annotations

import time

import streamlit as st

from app.wb import components as ui
from app.wb import fmt as F
from app.wb import jobs as JB
from app.wb import kit, nav
from app.wb import model as M
from app.wb import tokens as K
from app.wb.i18n import lang, t, tn

V4 = K.V4

MIME = {
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pdf": "application/pdf",
}
PUBLIC_WAIT = "공개 서버(무료)에서는 엑셀·보고서까지 1~2분 걸릴 수 있습니다."  # P7-U5 U5-8 (ex.public_wait)
DEPLOY_TIP = "엑셀 수식으로 다시 계산한 값과 엔진 값이 같은지 대조한 결과"  # (ex.deploy_tip)
MEMOS = [
    ("method", "평가방법 선택 근거·채택·가중치", "DCF 채택 이유, 상대가치·경영권 거래의 역할"),
    ("norm", "정상화 조정 (비경상 손익)", "과거 이익의 일회성 손익·영업 외 항목 처리"),
    ("contingent", "우발채무·비영업자산 명세", "소송·지급보증·약정, '기타 금융자산' 분류"),
    ("dlom", "DLOM·경영권 프리미엄 조정", "평가 목적상 조정 필요 여부, 블록 띠 사용"),
    ("reason", "주요 가정의 합리성", "실무 관행과 다른 가정의 근거"),
    ("limit", "평가상 한계 보완", "데이터 한계·모델 단순화"),
]


def render(c: nav.Ctx) -> None:
    """KVI2 R3-3 (config/r3_3.yaml R3-3-2, mockup export.dc.html): head / 확정 전 점검 · 평가 정보 · 보고서 작성 칸 (left) |
    the confirm card (state chip, value, confirm -> ask -> 4-step progress -> downloads or failure + retry), what the files
    hold, the version comparison (right) / the made-files table. The confirm flow, the polling and the failure handling
    are today's functions (R1-2, R1-F)."""
    from app.wb import workhead as W
    from app.wb.pages import summary

    st.markdown(f"<style>{W.css()}{summary.css()}{css()}</style>", unsafe_allow_html=True)
    with st.container(key="wexport"):
        head(c)
        with st.container(key="wxrow"):
            a, b = st.columns([1.55, 1], gap="medium")
            with a:
                with ui.card("precheck"):
                    preflight(c)
                with ui.card("engage"):
                    _engagement(c)
                with ui.card("memos"):
                    memos(c)
            with b:
                with ui.card("confirm"):
                    confirm_card(c)
                with ui.card("live", plain=True):
                    if c.mode == "pc":
                        _live(c)
                with ui.card("inside"):
                    inside(c)
                with ui.card("vcompare"):
                    version_compare(c)
        with ui.card("outputs"):
            _outputs(c)


def head(c: nav.Ctx) -> None:
    """Title + 'v1 · 채택 1 · 기본 유지 1 · 평가기준일' (the processed judgement counts of the session)."""
    from app.wb import shell
    from app.wb.pages import judge

    rows = judge.rows_of(c)
    n_a = sum(1 for r in rows if judge.kind(r) == "adopt")
    n_k = sum(1 for r in rows if judge.kind(r) == "keep")
    v = M.version(c.s)["v"]
    from app.wb import workhead as W

    st.markdown(
        f'<div class="kv-wstitle kv-root">{W.crumb(c)}<h1>{kit.esc(t("ex.title"))}</h1>'
        f'<span class="kv-jsub">{kit.esc(t("ex.sub", v=v, a=n_a, k=n_k, d=c.o.cfg["meta"]["as_of"]))}</span>{W.unsaved(c)}</div>',
        unsafe_allow_html=True,
    )
    shell.snapshot_band(c)


def _hd(title: str, right: str = "") -> None:
    r = f'<span class="kv-h-sub kv-hr">{kit.esc(right)}</span>' if right else ""
    st.markdown(f'<div class="kv-h kv-root"><b class="kv-ht">{kit.esc(title)}</b>{r}</div>', unsafe_allow_html=True)


def _to_memos() -> None:
    st.session_state["_scroll_memos"] = True


def memos(c: nav.Ctx) -> None:
    s = c.s
    if st.session_state.pop("_scroll_memos", False):  # the browser script scrolls to this marker once (client.py)
        import time as _t

        st.markdown(f"<div data-kv-scroll='{_t.time()}' data-kv-scroll-at='start'></div>", unsafe_allow_html=True)
    cur = s.get("memos") or {}
    done = sum(1 for k, _, _ in MEMOS if cur.get(k))
    _hd(t("ex.memos"), t("ex.memos_n", n=done))
    d = M.differs_from_practice(s, M.result(c.o, s, c.mode), c.o) if c.o else []
    with st.form("memo_form", border=False):
        vals = {}
        for k, title, ph in MEMOS:
            hint = ph
            if k == "reason" and d:
                hint = f"{t('ex.memo.reason_ph')}: " + ", ".join(f"{x['item']} {x['ours']}" for x in d)
            title, hint = t(f"ex.memo.{k}"), (hint if hint != ph else t(f"ex.memo.{k}_ph"))
            with st.expander(f"{title} · {t('ex.memo.done') if cur.get(k) else t('ex.memo.todo')}", expanded=False):
                vals[k] = st.text_area(
                    title, value=cur.get(k, ""), key=f"memo_{k}", placeholder=hint, label_visibility="collapsed", height=110
                )
        ok = st.form_submit_button(t("ex.memo.save"))
    if ok:
        r = M.S.set_memos(M.load(c.sid), vals)
        if not r.get("noop"):
            st.rerun()


def _engagement(c: nav.Ctx) -> None:
    """P7-X2b: the three engagement fields of the session (saved with an audit entry; no new version)."""
    _hd(t("ex.engage"), t("ex.engage_sub"))
    e = c.s.get("engagement") or {}
    a, b, d = st.columns(3)
    purpose = a.text_input(t("ex.purpose"), value=e.get("purpose", ""), key="eng_purpose", placeholder=t("ex.purpose_ph"))
    premise = b.text_input(t("ex.premise"), value=e.get("premise", ""), key="eng_premise", placeholder=t("ex.premise_ph"))
    who = d.text_input(t("ex.evaluator"), value=e.get("evaluator", ""), key="eng_evaluator", placeholder=t("ex.evaluator_ph"))
    if st.button(t("ex.save"), key="eng_save"):
        r = M.S.set_engagement(M.load(c.sid), {"purpose": purpose, "premise": premise, "evaluator": who})
        if not r.get("noop"):
            st.rerun()


def preflight_rows(c: nav.Ctx) -> list[dict]:
    """The four checks before confirming: {key, name, value, warn, go} (go = the page that fixes it, or None)."""
    s = c.s
    n, ptxt = pending_text(c)
    done = sum(1 for k, _, _ in MEMOS if (s.get("memos") or {}).get(k))
    st_ = M.status(c.o, s)
    mk = M.market(c.o, s, c.mode)
    ex = (s.get("public_inputs") or {}).get("example") and c.mode == "public"
    if not mk.get("close"):
        price, pw = t("ex.pf.price_none"), True
    elif not M.price_entered(s, c.mode):
        price, pw = t("ex.pf.price_example"), True
    else:
        price, pw = t("ex.pf.price_on") + (t("ex.pf.price_ex") if ex else ""), False
    return [
        {"key": "pending", "name": t("ex.pf.pending"), "value": t("ex.pf.pending_v", x=ptxt) if n else t("ex.pf.none"),
         "warn": bool(n), "go": "assume" if n else None},
        {"key": "memos", "name": t("ex.pf.memos"), "value": f"{done}/6", "warn": done < 6, "go": None},
        {"key": "hold", "name": t("ex.pf.hold"), "value": t("ex.pf.hold_on") if st_["hold"] else t("ex.pf.none"),
         "warn": st_["hold"], "go": "summary" if st_["hold"] else None},
        {"key": "price", "name": t("ex.pf.price"), "value": price, "warn": pw, "go": "summary" if pw and c.mode == "public" else None},
    ]  # fmt: skip


def preflight(c: nav.Ctx) -> None:
    rows = preflight_rows(c)
    done = (c.s.get("confirmed") or {}).get("v") == M.version(c.s)["v"]
    _hd(t("ex.pf.title_done") if done else t("ex.pf.title"), t("ex.pf.sub"))  # KVI2 R3-10 (1-C 78)
    for r in rows:
        a, b = st.columns([5, 1.4], vertical_alignment="center")
        col = V4["hold"] if r["warn"] else V4["pass"]
        a.markdown(
            f'<div class="kv-pf kv-root"><i style="background:{col}"></i><span class="n">{kit.esc(r["name"])}</span>'
            f'<span class="v" style="color:{col}">{kit.esc(r["value"])}</span></div>',
            unsafe_allow_html=True,
        )
        if r["go"]:
            b.button(t("ex.pf.go." + r["key"]), key=f"pf_go_{r['key']}", type="tertiary", on_click=nav.go, args=(r["go"],))
        elif r["key"] == "memos" and r["warn"]:  # KVI2 R3-10 (1-B 14): a link like the other rows (it scrolls to the memos)
            b.button(t("ex.pf.memos_below"), key="pf_go_memos", type="tertiary", on_click=_to_memos)


def _confirm(c: nav.Ctx) -> None:

    s = c.s
    v = M.version(s)["v"]
    n_all, ask, btn = confirm_texts(c, v)
    conf = s.get("confirmed") or {}
    job = JB.job(c.sid, "pc")
    busy = bool(job and job["alive"])
    if st.session_state.get("confirm_ask") == v and n_all:
        st.warning(ask)
        a, b = st.columns([2.4, 1])  # P7-U4: room for the whole button label
        go_ = a.button(btn, key="confirm_yes", type="primary", disabled=busy, width="stretch")
        if b.button(t("ex.cancel"), key="confirm_no", width="stretch"):
            st.session_state.pop("confirm_ask", None)
            st.rerun()
    else:
        go_ = False
        ok_ = conf.get("v") == v and not JB.failure(conf)  # KVI2 R1-F: a failed record is not the confirmed version
        label = t("ex.redo", v=v) if ok_ else t("ex.go", v=v)  # P7-U5 U5-9
        if st.button(label, key="confirm_btn", type="primary", disabled=busy, width="stretch"):
            if n_all:
                st.session_state["confirm_ask"] = v
                st.rerun()
            go_ = True
    if go_:
        st.session_state.pop("confirm_ask", None)
        JB.start_confirm(M.load(c.sid), "pc")  # own process: the screen stays responsive (fix C2-F2)
        st.rerun()
    ps = JB.prepared_state(c.sid)
    if ps and ps.get("state") in ("building", "ready") and not busy:
        st.markdown(
            f"<p class='wb-kpi-note' title='{ui.attr(t('ex.prepared_tip'))}'>"
            f"{ui.esc(t('ex.prepared', v=ps.get('v'), st=t('ex.st.ready') if ps['state'] == 'ready' else t('ex.st.making')))}</p>",
            unsafe_allow_html=True,
        )


def _dl(label: str, rel: str | None, key: str, primary: bool = False) -> bool:
    data = JB.file_bytes(rel)
    if data is None:
        return False
    name = JB.safe_name(rel)
    ext = name[name.rfind(".") :]
    st.download_button(
        f"{label} ({ext})",
        data,
        file_name=name,
        mime=MIME.get(ext, "application/octet-stream"),
        key=key,
        type="primary" if primary else "secondary",
        width="stretch",
    )
    return True


def _summary_pdf(c: nav.Ctx) -> None:
    """P7-U2: the one-page Valuation Summary (current version, Base) next to the files."""
    from app.wb import summary_pdf

    a, _b = st.columns([1.3, 1])  # P7-U3 U3-3d: wide enough for the whole label
    with a:
        summary_pdf.button(c, "export", labels=(t("ex.pdf_make"), t("ex.pdf_dl")))  # R3-6 F5: in the screen language


def _session_file(c: nav.Ctx, key: str) -> None:
    from src.workbench import sessionfile as SF

    st.download_button(
        t("ex.dl.session"),
        SF.dump(M.load(c.sid)),
        file_name=f"kvi_session_{c.s['code']}_{c.sid[-3:]}.json",
        mime="application/json",
        key=key,
        width="stretch",
        help=t("ex.dl.session_tip"),
    )


def _queued(j: dict) -> None:
    """Fix C4-F5: more confirmations than the server runs at once -> this one waits its turn."""
    secs = f"{j['elapsed']:.0f}"
    st.markdown(
        f"<p style='font-size:14px'>{ui.badge(t('ex.queued'))} {ui.esc(t('ex.queued_txt', n=j['ahead'], s=secs))}</p>",
        unsafe_allow_html=True,
    )


def _retry(sid: str, mode: str) -> None:
    s = M.load(sid)
    JB.retry(sid, mode, user=s.get("public_inputs") if mode == "public" else None)


def _problem(c: nav.Ctx, mode: str, oc: dict) -> bool:
    """P7-U3 U3-1: a confirmation that failed, ended without a result or does not answer says why and offers a retry."""
    if oc["state"] not in ("stalled", "failed", "empty"):
        return False
    st.error(oc["why"] + t("ex.retry_hint") + (t("ex.log", x=oc["log"]) if oc.get("log") else ""))
    st.button(t("state.calc_error.action"), key=f"retry_{mode}", type="primary", on_click=_retry, args=(c.sid, mode))
    return True


def _failed(rec: dict | None) -> dict:
    """KVI2 R1-F: the latest record as an outcome - 'failed' with its reason when it has no Excel model."""
    why = JB.failure(rec)
    return {"state": "failed", "why": why} if why else {"state": "none"}


def _watch(mode: str, oc: dict) -> None:
    """While a job of this browser runs, remember it; when its record appears, redraw the whole page once so the output
    table and the header version show the confirmation at once (P7-U3 U3-2b, U3-2d)."""
    flag = f"_job_run_{mode}"
    if oc["state"] in ("running", "queued", "stalled"):
        st.session_state[flag] = True
    elif oc["state"] == "done" and st.session_state.pop(flag, None):
        st.rerun(scope="app")


def pending_text(c: nav.Ctx) -> tuple[int, str]:
    """P7-U3 U3-2a: one count of what is left - the 가정·판단 judgements (the tab number) and the post-date filing check
    moved to the 공시·이벤트 tab, shown apart when there is one."""
    from app.wb import shell

    # KVI2 R3-9 (items 16 · 39): the same words as the other screens - 확인할 판단 (menu badge, summary, sessions list) and
    # 공시 판단 (the 「기준일 뒤 주요 공시」 items, closed when every filing of the 공시·이벤트 tab has a review mark;
    # that tab counts the filings themselves, 검토 전 m)
    tc = shell.tab_counts(c)
    n_j = tc["assume"]
    n_all = M.S.pending(c.s)
    n_e = n_all - n_j
    m = tc.get("events") or 0
    return n_all, tn("ex.pending_txt", n_j) + (tn("ex.pending_e", n_e, m=m) if n_e else "")


def confirm_texts(c: nav.Ctx, v: int) -> tuple[int, str, str]:
    """P7-U4 U4-2/U4-3: the question and the button of a confirmation with items left, on the same split as the question
    ('남은 33건(판단 32 + 공시 확인 1) 두고 확정'), particles after the version number by its reading (v1을, v2를)."""
    from app.wb import shell
    from src.report.josa import J

    n_all, ptxt = pending_text(c)
    n_j = shell.tab_counts(c)["assume"]
    n_e = n_all - n_j
    btn = t("ex.btn_left", n=n_all, j=n_j) + (tn("ex.btn_left_e", n_e) if n_e else "") + t("ex.btn_left_end")
    extra = ask_extra(c)
    if not n_all:
        return (1 if extra else 0), " ".join([t("ex.ask0", v=v)] + extra), t("ex.go", v=v)
    if lang() == "en":
        return n_all, " ".join([t("ex.ask", left=ptxt, v=v)] + extra), btn
    ask = f"{J(ptxt, '을')} 남긴 채 {J(f'v{v}', '을')} 확정할까요? (남은 항목은 보고서에 '미처리'로 기록)"
    return n_all, " ".join([ask] + extra), btn


def ask_extra(c: nav.Ctx) -> list[str]:
    """Lines added to the confirm question (KVI2 R3-10 1-C 42 · 90): a held company (the pre-hold value becomes the
    representative one) and a value per share at or below zero."""
    out = []
    try:
        st_ = M.status(c.o, c.s)
        if st_["hold"]:
            out.append(t("ex.ask_hold"))
        ps = M.result(c.o, c.s, c.mode).get("per_share")
        if F.ok(ps) and float(ps) <= 0:
            out.append(t("ex.ask_nonpos"))
    except Exception:  # noqa: BLE001 - the question still shows
        pass
    return out


def _alive(j: dict | None) -> bool:
    """A job of this session that is still queued or running (its process has not ended)."""
    return bool(j and j.get("alive"))


def _refresh(mode: str) -> None:
    """KVI2 R1-2: no timer once the job has ended - the status is drawn once, a button draws it again."""
    st.button(t("ex.refresh"), key=f"live_refresh_{mode}", help=t("ex.refresh_tip"))


def _live(c: nav.Ctx) -> None:
    """KVI2 R1-2: poll every 0.5 s only while the PC job is alive (an open export tab cost about 12% of a core after
    the job had ended, reports/p7u6_check.md 1.2 C); otherwise the same status once with [새로 고침]."""
    j = JB.job(c.sid, "pc")
    if _alive(j):
        _live_poll(c)
    else:
        _live_body(c)
        if j:  # a job of this server run has ended
            _refresh("pc")


@st.fragment(run_every=0.5)
def _live_poll(c: nav.Ctx) -> None:
    if not _alive(JB.job(c.sid, "pc")):
        st.rerun(scope="app")  # the job has ended: redraw the page once, without the timer
    _live_body(c)


def _live_body(c: nav.Ctx) -> None:
    """Live status of the latest PC confirmation: the Excel download as soon as the model exists, then the reconciliation
    status and the report (polled from the job's output folder; afterwards from the session record)."""
    j = JB.job(c.sid, "pc")
    s = M.load(c.sid)
    oc = JB.outcome(j, s)
    _watch("pc", oc)
    if oc["state"] == "queued":
        _queued(j)
        return
    if _problem(c, "pc", oc):
        return
    last = next((x for x in reversed(s.get("confirmations") or []) if x.get("mode") == "pc"), None)
    if not (j and j["alive"]) and _problem(c, "pc", _failed(last)):  # KVI2 R1-F: also after a server restart
        return
    if j and (
        j["alive"]
        or not last
        or last.get("v") != j["v"]
        or (last.get("at") or "") < time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(j["started"]))
    ):
        v, xlsx, docx, recon = j["v"], j["xlsx"], j["docx"], j["reconcile"]
        head = t("ex.head_run", v=v, s=f"{j['elapsed']:.0f}")
        secs, per = j["excel_seconds"], None
    elif last:
        outs = last.get("outputs") or {}
        v, xlsx, docx = last.get("v"), outs.get("xlsx") or last.get("excel"), outs.get("docx")
        recon = (last.get("reconcile") or {}).get("status", "")
        head = t("ex.head_done", v=v, at=F.kst(last.get("at")))
        secs, per = last.get("excel_seconds"), last.get("per_share")
    else:
        st.markdown(f"<p class='wb-kpi-note'>{ui.esc(t('ex.none_yet'))}</p>", unsafe_allow_html=True)
        return
    alive = bool(j and j["alive"])
    per_txt = f" · {ui.esc(t('ex.per_share', p=F.won0(per)))}" if per else ""
    run_txt = f"<p class='kv-note'>{ui.esc(t('ex.run_note'))}</p>" if alive else ""
    st.markdown(  # KVI2 R3-3: the four steps (Excel model · check · report · market-value scan)
        f"<p class='kv-note'><b>{ui.esc(head)}</b>{per_txt}</p>" + steps_html(pc_steps(xlsx, recon, docx, alive, secs)) + run_txt,
        unsafe_allow_html=True,
    )
    a, b = st.columns(2)
    d, e = st.columns(2)
    with a:
        if xlsx:
            _dl(t("ex.dl.excel"), xlsx, f"dl_x_{v}_{bool(docx)}", primary=True)
    with b:
        if docx:
            _dl(t("ex.dl.report"), docx, f"dl_d_{v}")
    with d:
        pdf = docx[:-5] + ".pdf" if docx else None
        if pdf and JB.file_bytes(pdf) is not None:
            _dl("PDF", pdf, f"dl_p_{v}")
    with e:
        _session_file(c, f"dl_s_{v}")


def _public(c: nav.Ctx) -> None:
    from app.wb import shell

    s = c.s
    miss = M.public_missing(c.o, s)
    job = JB.job(c.sid, "public")
    busy = bool(job and job["alive"])
    if miss:
        st.markdown(
            f"<p class='wb-kpi-note wb-warn'>{ui.esc(t('ex.missing', x=', '.join(miss)))}</p>",
            unsafe_allow_html=True,
        )
        if not c.public:
            shell.public_form(c, "export", target_only=True)
    v = M.version(s)["v"]
    busy = busy or _just_started(c.sid)
    n, ask, btn = confirm_texts(c, v)
    go_ = False
    if c.public and st.session_state.get("confirm_ask") == v and n:  # P7-C3: the public export is the confirmation
        st.warning(ask)
        a, b = st.columns([2.4, 1])  # P7-U4: room for the whole button label
        go_ = a.button(btn, key="confirm_yes", type="primary", disabled=busy or bool(miss), width="stretch")
        if b.button(t("ex.cancel"), key="confirm_no", width="stretch"):
            st.session_state.pop("confirm_ask", None)
            st.rerun()
    else:
        done_ = (
            (s.get("confirmed") or {}).get("v") == v
            and any(x.get("mode") == "public" and x.get("v") == v and not JB.failure(x) for x in s.get("confirmations") or [])
        )  # P7-U5 U5-9: this version is already confirmed - say so (still enabled: the workspace files expire); R1-F: not a failed one
        label = (
            (t("ex.redo", v=v) if done_ else t("ex.go", v=v))
            if c.public
            else (t("ex.pub_redo", v=v) if done_ else t("ex.pub_go", v=v))
        )
        # KVI2 R3-10 (1-C 9): after confirming, the downloads are the main buttons (this one grey)
        if st.button(label, key="pub_go", type="secondary" if done_ else "primary", disabled=bool(miss) or busy, width="stretch"):
            if c.public and n:
                st.session_state["confirm_ask"] = v
                st.rerun()
            go_ = True
    if go_:
        st.session_state.pop("confirm_ask", None)
        st.session_state[f"_conf_started_{c.sid}"] = __import__("time").time()
        JB.start_confirm(M.load(c.sid), "public", user=s.get("public_inputs"))
        st.rerun()
    _public_live(c)


def _done_text(v, cur) -> str:
    """「v0 확정본 파일」 and, when the work has moved on, 「(지금 버전 v1과 다름)」 (KVI2 R3-10 1-C 43)."""
    return t("ex.pub_done", v=v) + ("" if v == cur else " " + t("ex.pub_old", cur=cur))


def _just_started(sid: str) -> bool:
    """A confirmation started in the last 8 s whose job may not show as alive yet (the button stays off, 1-C 9)."""
    import time

    t0 = st.session_state.get(f"_conf_started_{sid}")
    return bool(t0) and time.time() - t0 < 8


def _public_live(c: nav.Ctx) -> None:
    """KVI2 R1-2: the public status, polled only while the job is alive (as _live)."""
    j = JB.job(c.sid, "public")
    if _alive(j):
        _public_poll(c)
    else:
        _public_body(c)
        if j:
            _refresh("public")


@st.fragment(run_every=0.5)
def _public_poll(c: nav.Ctx) -> None:
    if not _alive(JB.job(c.sid, "public")):
        st.rerun(scope="app")
    _public_body(c)


def _public_body(c: nav.Ctx) -> None:
    j = JB.job(c.sid, "public")
    s = M.load(c.sid)
    oc = JB.outcome(j, s)
    _watch("public", oc)
    if oc["state"] == "queued":
        _queued(j)
        return
    if _problem(c, "public", oc):
        return
    if oc["state"] == "running":
        if c.public:  # P7-C3: the Excel model can be taken as soon as it exists
            items = pc_steps(j["xlsx"], j["reconcile"], j["docx"], True, j.get("excel_seconds"))
            scan = ("run", t("ex.st.scanning")) if j["docx"] else ("wait", t("ex.st.wait"))
            items[3] = (t("ex.step.scan"), scan[0], scan[1])
            st.markdown(  # KVI2 R3-3: the four steps; P7-U5 U5-8 wait note
                steps_html(items) + f"<p class='kv-note'>{ui.esc(t('ex.run_note'))} · {ui.esc(t('ex.public_wait'))}</p>",
                unsafe_allow_html=True,
            )
            if j["xlsx"]:
                _dl(t("ex.dl.excel"), j["xlsx"], f"dlp_x_live_{j['v']}", primary=True)
            return
        items = pc_steps(j["xlsx"], j["reconcile"], j["docx"], True, j.get("excel_seconds"))  # KVI2 R3-3: four steps
        scan = ("run", t("ex.st.scanning")) if j["reconcile"] == "일치" else ("wait", t("ex.st.wait"))
        items[3] = (t("ex.step.scan"), scan[0], scan[1])
        secs = f"{j['elapsed']:.0f}"
        st.markdown(
            steps_html(items) + f"<p class='kv-note'>{ui.esc(t('ex.pc_public_run', s=secs))}</p>",
            unsafe_allow_html=True,
        )
        return
    rec = next((x for x in reversed(s.get("confirmations") or []) if x.get("mode") == "public"), None)
    if not rec:
        return
    if _problem(c, "public", _failed(rec)):  # KVI2 R1-F: a record without outputs (was '스캔 기록 없음')
        return
    sc = rec.get("scan")
    outs = rec.get("outputs") or {}
    if sc is None:
        st.markdown(f"<p class='wb-kpi-note'>{ui.esc(t('ex.no_scan'))}</p>", unsafe_allow_html=True)
        return
    ok = sc["hits"] == 0
    recon = (rec.get("reconcile") or {}).get("status", "")
    has_x, has_d = bool(outs.get("xlsx")), bool(outs.get("docx"))
    rc_state = "ok" if recon == "일치" else ("bad" if recon else "wait")
    st.markdown(  # KVI2 R3-3: the four steps of the finished public confirmation
        steps_html(
            [
                (t("ex.step.excel"), "ok" if has_x else "wait", t("ex.st.ready") if has_x else "—"),
                (t("ex.step.recon"), rc_state, t("ex.st.match") if recon == "일치" else (recon_word(recon) or "—")),
                (t("ex.step.report"), "ok" if has_d else "wait", t("ex.st.ready") if has_d else "—"),
                (t("ex.step.scan"), "ok" if ok else "bad", t("ex.st.hits", n=sc["hits"])),
            ]
        ),
        unsafe_allow_html=True,
    )
    if sc.get("deploy"):
        st.markdown(  # P7-U5 U5-9: the visitor line short, the scan note in the tooltip
            f"<p style='font-size:14px' title='{ui.attr(t('ex.deploy_tip') + (' · ' + sc['note'] if sc.get('note') else ''))}'>"
            f"{ui.esc(_done_text(rec.get('v'), M.version(s)['v']))} {ui.badge(recon_word(recon), 'ok' if recon == '일치' else '')} "
            "<span class='wb-help'>ⓘ</span></p>",
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f"<p style='font-size:14px'>{ui.esc(t('ex.pub_scan', v=rec.get('v')))} {ui.badge(t('ex.st.hits', n=sc['hits']), 'ok' if ok else 'warn')} "
            f"{ui.esc(t('ex.pub_scan_n', n=sc.get('krx_values'), r=recon_word(recon)))}</p>",
            unsafe_allow_html=True,
        )
    if ok:
        a, b = st.columns(2)  # KVI2 R3-3: two per row (three cut the labels in the narrow card)
        with a:
            _dl(t("ex.dl.excel"), outs.get("xlsx"), f"dlp_x_{rec.get('v')}", primary=True)
        with b:
            _dl(t("ex.dl.report"), outs.get("docx"), f"dlp_d_{rec.get('v')}")
        d, _e = st.columns(2)
        with d:
            _session_file(c, f"dlp_s_{rec.get('v')}")
    else:
        ui.tbl(
            [t("ex.col.file"), t("ex.col.where"), t("ex.col.what")],
            [[h.get("file", ""), h.get("where", ""), h.get("what", "")] for h in sc.get("detail") or []],
            left=(0, 1, 2),
            tips=False,
        )
        st.error(t("ex.blocked"))


def _outputs(c: nav.Ctx) -> None:
    s = M.load(c.sid)
    rows = []
    for x in reversed(JB.confirmations(s)):
        o = x.get("outputs") or {}
        for k in ("xlsx", "docx"):
            if o.get(k):
                scan = x.get("scan")
                rows.append(
                    [
                        JB.safe_name(o[k]),
                        f"v{x.get('v')}",
                        F.kst(x.get("at")),
                        t("rail.mode.pc") if x.get("mode") == "pc" else t("rail.mode.public"),
                        recon_word((x.get("reconcile") or {}).get("status", "")),
                        "" if scan is None else t("ex.st.hits", n=scan["hits"]),
                    ]
                )
    _hd(t("ex.files"), t("ex.files_note_public") if c.public else t("ex.files_note_pc"))
    if lang() == "en":  # KVI2 R3-10 (section 2): the Excel model, the report and the one-page summary are Korean until R8
        st.markdown(f"<p class='kv-note'>{ui.esc(t('files.ko_now'))}</p>", unsafe_allow_html=True)
    if rows:
        ui.tbl(
            [t("ex.col.file"), t("ex.col.v"), t("ex.col.at"), t("ex.col.mode"), t("ex.col.recon"), t("ex.col.scan")],
            rows,
            left=(0, 1, 2, 3, 4, 5),
            tips=False,
            min_width=600,
        )
    else:
        st.markdown(f"<p class='wb-kpi-note'>{ui.esc(t('ex.files_none'))}</p>", unsafe_allow_html=True)
    # KVI2 R3-9 (item 27): the one-page summary is made here (and on the summary head), no longer in the left menu
    st.markdown(f"<p class='wb-kpi-note'>{ui.esc(t('ex.files_pdf'))}</p>", unsafe_allow_html=True)
    _summary_pdf(c)


# ---------------------------------------------------------------- KVI2 R3-3: confirm card, progress steps, info cards


def state_chip(c: nav.Ctx) -> tuple[str, str]:
    """(word, kind) of this version's confirmation: 'running' while a job of this mode runs, 'done' when this version is
    confirmed without a failure record, 'failed' when the latest record of this mode failed, else 'idle'."""
    mode = "pc" if c.mode == "pc" else "public"
    j = JB.job(c.sid, mode)
    if _alive(j):
        return t("ex.chip.running", s=f"{j['elapsed']:.0f}"), "running"
    s = c.s
    v = M.version(s)["v"]
    last = next((x for x in reversed(s.get("confirmations") or []) if x.get("mode") == mode), None)
    if last and JB.failure(last) and last.get("v") == v:
        return t("ex.chip.failed"), "failed"
    if (s.get("confirmed") or {}).get("v") == v and last and last.get("v") == v and not JB.failure(last):
        return t("ex.chip.done", v=v), "done"
    if mode == "public" and not c.public and last and last.get("v") == v and not JB.failure(last):
        return t("ex.chip.exported", v=v), "done"  # PC public mode: an export is not a confirmation (as before)
    return t("ex.chip.idle"), "idle"


def confirm_card(c: nav.Ctx) -> None:
    s = c.s
    v = M.version(s)["v"]
    word, kind = state_chip(c)
    st.markdown(
        f'<div class="kv-h kv-root"><b class="kv-ht">{kit.esc(t("ex.card", v=v))}</b>'
        f'<span class="kv-xchip {kind}">{kit.esc(word)}</span></div>',
        unsafe_allow_html=True,
    )
    try:
        ps = M.result(c.o, s, c.mode).get("per_share")
        ps0 = M.result(c.o, s, c.mode, 0).get("per_share") if v else None
    except M.NeedInput:
        ps = ps0 = None
    d = f" · {kit.esc(t('ex.vs_v0'))} <b>{kit.esc(F.signed(ps - ps0))}</b>" if v and F.ok(ps) and F.ok(ps0) else ""
    st_ = M.status(c.o, s)
    if st_["hold"] and st_["label"] != "확정" and st_.get("input"):  # KVI2 R6-0: an input-data hold - no calculated value
        lab = kit.tip_wrap(f'<span class="b kv-held-b">{kit.esc(t("input.label_long"))}</span>', t("input.tip"))
        st.markdown(
            f'<div class="kv-xval kv-root">{lab}<span class="s">{kit.esc(t("ex.value_input"))}</span></div>',
            unsafe_allow_html=True,
        )
    elif st_["hold"] and st_["label"] != "확정":  # KVI2 R3-4 0-5: as the summary key figure - grey + 보류 (not a headline)
        held = kit.tip_wrap(f'<span class="b kv-held">{kit.esc(F.per_share_l(ps)[0])}</span>', t("sum.kpi.ps_hold_tip"))
        st.markdown(
            f'<div class="kv-xval kv-root">{held}<span class="kv-held-b">{kit.esc(t("status.hold"))}</span>'
            f'<span class="s">{kit.esc(t("ex.value_held"))}{d}</span></div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f'<div class="kv-xval kv-root"><span class="b">{kit.esc(F.per_share_l(ps)[0])}</span>'
            f'<span class="s">{kit.esc(t("ex.value_sub"))}{d}</span></div>',
            unsafe_allow_html=True,
        )
    from app.wb import basis

    st.markdown(  # R3-5 3-2: what the value is based on (valuation date · financial basis, tooltip with the dates)
        f'<p class="kv-note kv-basis-line">{kit.esc(t("basis.line", d=c.o.cfg["meta"]["as_of"]))} · '
        f"{basis.html(c.o.cfg, c.mode)}</p>",
        unsafe_allow_html=True,
    )
    if c.mode == "pc":
        _confirm(c)
    else:
        _public(c)
    note = t("ex.note_pc" if c.mode == "pc" else "ex.note_public")
    st.markdown(f'<p class="kv-note">{kit.esc(note)}</p>', unsafe_allow_html=True)


STEP_ICON = {"ok": "✓", "run": "●", "wait": "○", "bad": "!", "na": "–"}


def steps_html(items: list[tuple[str, str, str]]) -> str:
    """The four progress lines (name, state ok | run | wait | bad | na, value)."""
    body = "".join(
        f'<div class="{st_}"><span class="i">{STEP_ICON[st_]}</span><span>{kit.esc(n)}</span>'
        f'<span class="v">{kit.esc(val)}</span></div>'
        for n, st_, val in items
    )
    return f'<div class="kv-steps kv-root">{body}</div>'


def pc_steps(xlsx, recon: str, docx, alive: bool, secs) -> list[tuple[str, str, str]]:
    """Excel model · Excel <-> engine check · report draft · market-value scan (PC: not applicable, the PC screen is
    internal)."""
    rc = str(recon or "")
    if rc == "일치":
        r = ("ok", t("ex.st.match"))
    elif rc == "불일치" or "실패" in rc:
        r = ("bad", recon_word(rc))
    elif alive:
        r = ("run", t("ex.st.checking"))
    else:
        r = ("wait", recon_word(rc) or t("ex.st.wait"))
    excel_v = (t("ex.st.ready") + (f" · {secs:.0f}s" if secs else "")) if xlsx else t("ex.st.making")
    report_v = t("ex.st.ready") if docx else (t("ex.st.making") if alive else t("ex.st.none"))
    return [
        (t("ex.step.excel"), "ok" if xlsx else ("run" if alive else "wait"), excel_v),
        (t("ex.step.recon"), r[0], r[1]),
        (t("ex.step.report"), "ok" if docx else ("run" if alive else "wait"), report_v),
        (t("ex.step.scan"), "na", t("ex.st.scan_pc")),
    ]


def inside(c: nav.Ctx) -> None:
    _hd(t("ex.in.title"))
    rows = "".join(
        f'<span class="k">{kit.esc(t("ex.in." + k))}</span><span>{kit.esc(t("ex.in." + k + "_v"))}</span>'
        for k in ("excel", "report", "onepage")
    )
    note = t("ex.in.scan" if c.mode == "public" else "ex.in.scan_pc")
    st.markdown(f'<div class="kv-xin kv-root">{rows}</div><p class="kv-note">{kit.esc(note)}</p>', unsafe_allow_html=True)


def compare_base(s: dict) -> int:
    """The version compared with the current one: the last confirmed version when it is an earlier one, else v0."""
    v = M.version(s)["v"]
    cv = (s.get("confirmed") or {}).get("v")
    return cv if cv is not None and cv != v else 0


def version_compare(c: nav.Ctx) -> None:
    """v<base> -> v<now>: per share and the changed assumptions (model.compare, the values of 변경 이력)."""
    s = c.s
    v = M.version(s)["v"]
    base = compare_base(s)
    a, b = st.columns([3, 1.4], vertical_alignment="center")
    a.markdown(
        f'<div class="kv-h kv-root"><b class="kv-ht">{kit.esc(t("ex.cmp.title", a=base, b=v) if v != base else t("ex.cmp.title0"))}</b></div>',
        unsafe_allow_html=True,
    )
    b.button(t("sum.history"), key="ex_to_history", type="tertiary", on_click=nav.go, args=("history",))
    if v == base:
        st.markdown(f'<p class="kv-note">{kit.esc(t("ex.cmp.same"))}</p>', unsafe_allow_html=True)
        return
    try:
        pa, pb = M.result(c.o, s, c.mode, base).get("per_share"), M.result(c.o, s, c.mode).get("per_share")
    except M.NeedInput:
        pa = pb = None
    from app.wb import text as tx

    from app.wb.pages import assume_tab as AT
    from app.wb.pages import judge as J

    def cell(f, raw):
        return t("at.h.auto") if raw is None else J.value_text(f, raw, c.mn)

    rows = [(t("ex.cmp.ps"), F.won0(pa), F.won0(pb))] + [
        (AT.lab(x["f"]), cell(x["f"], x["ra"]), cell(x["f"], x["rb"])) for x in M.compare(s, base, v, c.o)
    ]
    body = "".join(f"<span>{kit.esc(k)}</span><span>{kit.esc(x)}</span><b>{kit.esc(y)}</b>" for k, x, y in rows)
    st.markdown(
        f'<div class="kv-xcmp kv-root"><span></span><span class="h">v{base}</span><span class="h">v{v}</span>{body}</div>'
        f'<p class="kv-note">{kit.esc(t("ex.cmp.foot", v=v))}</p>',
        unsafe_allow_html=True,
    )


def css() -> str:
    v, r = V4, K.V4_RADIUS
    card = f"background: {v['card']}; border: 1px solid {v['card_line']}; border-radius: {r['card']}px; box-shadow: none; padding: 12px 16px;"
    return f"""
.st-key-wexport, .st-key-wexport * {{ font-variant-numeric: tabular-nums; }}
.st-key-wexport [data-testid="stMarkdownContainer"] {{ margin-bottom: 0 !important; }}
.st-key-wexport [class*="st-key-card_"] {{ {card} gap: 8px; }}
.kv-jsub {{ font-size: 12px; color: {v["text_2"]}; }}
.kv-hr {{ margin-left: auto; }}
.kv-pf {{ display: flex; align-items: center; gap: 10px; min-height: 30px; font-size: 13px; border-bottom: 1px solid {v["card_line_in"]}; }}
.kv-pf i {{ width: 8px; height: 8px; border-radius: 50%; flex: 0 0 auto; }}
.kv-pf .n {{ flex: 0 0 auto; min-width: 110px; color: {v["text"]}; white-space: nowrap; }}  /* KVI2 R3-10 (1-B 14) */
.st-key-ex_to_history {{ display: flex; justify-content: flex-end; }}
.kv-pf .v {{ font-size: 12px; }}
.kv-xchip {{ margin-left: auto; font-size: 11px; font-weight: 700; border-radius: 999px; padding: 2px 8px; background: {v["chart_bg"]}; color: {v["text_2"]}; }}
.kv-xchip.done {{ background: {v["card"]}; box-shadow: inset 0 0 0 1px {v["pass"]}; color: {v["pass"]}; }}
.kv-xchip.running {{ background: {v["accent_bg"]}; color: {v["accent_hover"]}; }}
.kv-xchip.failed {{ background: {v["card"]}; box-shadow: inset 0 0 0 1px {v["fail"]}; color: {v["fail"]}; }}
.kv-xval {{ display: flex; align-items: baseline; flex-wrap: wrap; gap: 8px; }}
.kv-xval .b {{ font-size: 24px; font-weight: 700; color: {v["text"]}; }}
.kv-xval .s {{ font-size: 12px; color: {v["text_2"]}; }}
.st-key-confirm_btn button, .st-key-confirm_yes button, .st-key-pub_go button {{ min-height: 38px; border-radius: {r["control"]}px; }}
.kv-steps {{ display: flex; flex-direction: column; gap: 2px; margin: 6px 0; }}
.kv-steps div {{ display: grid; grid-template-columns: 18px 1fr auto; gap: 8px; align-items: center; min-height: 26px; font-size: 13px;
  border-bottom: 1px solid {v["card_line_in"]}; }}
.kv-steps .i {{ font-weight: 700; text-align: center; }}
.kv-steps .v {{ font-size: 12px; font-weight: 700; color: {v["text_3"]}; }}
.kv-steps .ok .i, .kv-steps .ok .v {{ color: {v["pass"]}; }}
.kv-steps .run .i {{ color: {v["accent"]}; }}
.kv-steps .wait .i {{ color: {v["text_3"]}; }}
.kv-steps .bad .i, .kv-steps .bad .v {{ color: {v["fail"]}; }}
.kv-xin {{ display: grid; grid-template-columns: max-content 1fr; gap: 4px 10px; font-size: 12px; color: {v["chart_line"]}; }}
.kv-xin .k {{ color: {v["text_2"]}; font-weight: 700; }}
.kv-xcmp {{ display: grid; grid-template-columns: 1fr auto auto; gap: 4px 14px; font-size: 12px; }}
.kv-xcmp > * {{ text-align: right; }}
.kv-xcmp > :nth-child(3n+1) {{ text-align: left; color: {v["text_2"]}; }}
.kv-xcmp .h {{ color: {v["text_3"]}; }}
.kv-xcmp b {{ color: {v["text"]}; font-weight: 700; }}  /* KVI2 R3-10 (1-C 89): the new value in the body colour */
.kv-xval .b.kv-held {{ color: {v["text_3"]}; }}
/* KVI2 R3-4 0-10: 「변경 이력 →」 at the right end of the card head */
.st-key-ex_to_history {{ display: flex; justify-content: flex-end; }}
.st-key-ex_to_history button {{ padding-right: 0 !important; }}
/* KVI2 R3-4 0-4 (spec 5.6): the right column follows the scroll (sticky) instead of ending half-way down the page */
@media (min-width: 1101px) {{
  .st-key-wxrow > div > div[data-testid="stHorizontalBlock"] {{ align-items: stretch; }}
  .st-key-wxrow > div > div > div[data-testid="stColumn"]:last-child > div[data-testid="stVerticalBlock"] {{ position: sticky; top: 16px; }}
}}
@media (max-width: 1100px) {{
  .st-key-wxrow > div > div[data-testid="stHorizontalBlock"] {{ flex-wrap: wrap !important; }}
  .st-key-wxrow > div > div > div[data-testid="stColumn"] {{ flex: 1 1 100% !important; min-width: 100% !important; width: 100% !important; }}
}}
"""


def recon_word(status: str) -> str:
    """The reconciliation status of a record ('일치' / '불일치' / other text) in the page's language."""
    return {"일치": t("ex.st.match"), "불일치": t("ex.st.mismatch")}.get(str(status or ""), str(status or ""))
