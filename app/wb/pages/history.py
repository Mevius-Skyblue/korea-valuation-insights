"""변경 이력 (left menu, P7-U1; KVI2 R3-4 v4 look): versions, change log, version compare, revert (with a reason; a new
version, nothing is deleted), the auto-hold record, and the checks: filing reconciliation (with the mismatch list), peer
selection, eligibility, model consistency (Excel <-> engine), automatic corrections and the credit rating / Kd.

R3-4 (config/r3_4.yaml item 1): two columns at 1101 px and wider (stacked below) - left the 버전 · 감사 기록 card (table,
then 버전 비교 | 되돌리기) and the 변경 기록 card; right, following the scroll (sticky, spec 5.6), the 자동 결과 보류 기록 card
(held companies only) and the 검증 card (six expanders, the same labels). On v0 the compare / revert pair is replaced by
one short line + 「가정·판단 →」 (nothing to compare yet, spec 5.4). A held company's per-share values are grey with the
「보류 전 계산값」 chip. Texts typed by people (reasons), audit labels, gate notes, hold reasons and the engine's check
texts are shown as before (tx.plain_words / tx.public_mask); the page's own words are keys hist.*."""

from __future__ import annotations

import streamlit as st

from app.wb import components as ui
from app.wb import fmt as F
from app.wb import kit, nav, shell
from app.wb import model as M
from app.wb import text as tx
from app.wb import tokens as K
from app.wb.i18n import lang, t
from app.wb.pages import assume_tab as AT
from src.report.josa import J
from src.report.wording import screen_record

V4 = K.V4
GATE_KEYS = ("G1", "G1b", "G2", "G3", "G4", "G5", "G6", "G7", "G8")  # shell.GATE_LABEL by key (hist.gate.<id lower case>)
GATE_STATUS = {"✓": "hist.gate.st.pass", "✗": "hist.gate.st.fail", "→": "hist.gate.st.path", "확인 전": "hist.gate.st.todo"}
SESS_ONLY = {"자동 초안": "hist.v.draft", "자동값": "at.h.auto"}  # model texts of the version table / compare


def _held(c: nav.Ctx) -> bool:
    st_ = M.status(c.o, c.s)
    return bool(st_["hold"] and st_["label"] != "확정")


def render(c: nav.Ctx) -> None:
    held = _held(c)
    st.markdown(f"<style>{css(held)}</style>", unsafe_allow_html=True)
    with st.container(key="whrow"):
        a, b = st.columns([1.55, 1], gap="medium")
        with a:
            with ui.card("versions"):
                versions(c, held)
            with ui.card("audit"):
                audit(c)
        with b:
            st_ = M.status(c.o, c.s)
            if st_["hold"]:
                with ui.card("hold_record"):
                    hold_record(c, st_)  # 자동 결과 보류 기록
            with ui.card("checks"):
                checks(c)


def hold_record(c: nav.Ctx, st_: dict) -> None:
    """The auto-hold reasons (engine sentences; public: masked) + whether the confirmed value is the headline."""
    ui.h2(t("hist.hold.title"))
    reasons = "; ".join(
        tx.public_reason(tx.public_mask(tx.plain_words(x))) if c.mode == "public" else tx.plain_words(x)
        for x in st_["headline"].get("reasons") or []
    )
    tail = t("hist.hold.confirmed") if st_["label"] == "확정" else t("hist.hold.pending")
    chip = kit.chip("pass", t("hist.hold.chip_conf")) if st_["label"] == "확정" else kit.chip("hold", t("hist.hold.chip"))
    st.markdown(f"<p class='kv-hnote'>{chip}</p><p class='wb-kpi-note'>{ui.esc(reasons + tail)}</p>", unsafe_allow_html=True)


def _model_text(x: str) -> str:
    return t(SESS_ONLY[x]) if x in SESS_ONLY else x


def _cut(x: str, n: int):
    """A long cell: the first n characters + 「…」, the whole text as the cell's tooltip (ui.tbl (text, title) cells)."""
    x = str(x or "")
    return (x[:n] + "…", x) if len(x) > n else x


def _review_text(c, text: str) -> str:
    """「20260908000092 반영」 of a filing review -> the report's name + the mark (the number alone said nothing, 1-C 15)."""
    import re

    m = re.match(r"^(\d{14})\s*(.*)$", str(text or ""))
    if not m:
        return text
    try:
        from src.workbench import events as E

        ev = E.rows(c.o.cfg, c.s)
        title = next((r["title"] for sec in (ev or {}).get("sections", []) for r in sec["rows"] if r["rcept_no"] == m.group(1)), "")
    except Exception:  # noqa: BLE001
        title = ""
    return f"{title or m.group(1)} {m.group(2)}".strip()


def _cmp_text(c, f: str, raw, text: str) -> str:
    """A compared value as the assumption table shows it (KVI2 R3-10 1-C 14: the automatic value, not the word)."""
    from app.wb.pages import judge as J

    if raw is None:
        return t("at.h.auto") if text == "자동값" else _model_text(text)
    try:
        return J.value_text(f, raw, c.mn)
    except Exception:  # noqa: BLE001
        return _model_text(text)


def versions(c: nav.Ctx, held: bool = False) -> None:
    o, s = c.o, c.s
    vt = M.versions_table(o, s, c.mode)
    reasons = {}
    for a in s["audit"]:
        if a.get("field"):
            reasons.setdefault(a["v"], a.get("reason") or "")
    head = [t("hist.col.v"), t("hist.col.at"), t("hist.col.ps"), t("hist.col.change"), t("hist.col.reason")]
    # KVI2 R3-10 (1-C 77): the confirmation time beside its version (the head said 「확정 17:14」, the table only 17:12)
    conf = {}
    for x in s.get("confirmations") or []:
        if not x.get("failure") and not x.get("aborted") and x.get("at"):
            conf[x.get("v")] = F.kst(str(x["at"]))[11:16]
    rows = [
        {
            "c": [
                f"v{x['v']}"
                + (
                    t("hist.v.reverted", vj=J(f"v{x['reverted_to']}", "로"), v=f"v{x['reverted_to']}")
                    if x.get("reverted_to") is not None
                    else ""
                ),
                F.kst(str(x["created"]).replace(" ", "T"))[5:16]  # KVI2 R3-9 (item 14): Korean time (stored value unchanged)
                + (" · " + t("hist.conf_at", at=conf[x["v"]]) if x["v"] in conf else ""),
                F.won0(x["per_share"]),
                _model_text(tx.plain_words(x["change"])[:80]),
                _cut(reasons.get(x["v"], "—") or "—", 40),
            ],
            "strong": x["v"] == vt[-1]["v"],
        }
        for x in reversed(vt)
    ]
    note = kit.chip("hold", t("hist.held")) if held else ""
    ui.title_copy(t("hist.versions"), t("hist.versions_sub"), note, ui.tsv(head, rows))
    ui.tbl(head, rows, left=(0, 3, 4), tips=False, min_width=600)
    if len(s["versions"]) < 2:  # v0: nothing to compare or revert yet (spec 5.4: one line + one action)
        st.markdown(
            f"<div class='kv-hempty kv-root' role='status'><b>{kit.esc(t('hist.v0.title'))}</b>"
            f"<span>{kit.esc(t('hist.v0.desc'))}</span></div>",
            unsafe_allow_html=True,
        )
        st.button(t("hist.v0.action"), key="hist_to_assume", type="tertiary", on_click=nav.go, args=("assume",))
        return
    a, b = st.columns(2, gap="medium")
    with a, st.expander(t("hist.cmp")):
        vs = [x["v"] for x in s["versions"]]
        x1, x2 = st.columns(2)
        va = x1.selectbox(t("hist.cmp.a"), vs, index=0, key="cmp_a", format_func=lambda v: f"v{v}")
        vb = x2.selectbox(t("hist.cmp.b"), vs, index=len(vs) - 1, key="cmp_b", format_func=lambda v: f"v{v}")
        diff = M.compare(s, va, vb, c.o)
        pa = next(x["per_share"] for x in vt if x["v"] == va)
        pb = next(x["per_share"] for x in vt if x["v"] == vb)
        d = F.signed((pb - pa) if F.ok(pa) and F.ok(pb) else None)
        st.markdown(
            f"<p class='kv-hcmp'>{kit.esc(t('hist.cmp.ps', va=va, pa=F.won0(pa), vb=vb, pb=F.won0(pb), d=d))}</p>",
            unsafe_allow_html=True,
        )
        if diff:
            ui.tbl(
                [t("hist.cmp.col"), f"v{va}", f"v{vb}"],
                [[AT.lab(x["f"]), _cmp_text(c, x["f"], x["ra"], x["a"]), _cmp_text(c, x["f"], x["rb"], x["b"])] for x in diff],
                tips=False,
            )
        else:
            st.markdown(f"<p class='wb-kpi-note'>{kit.esc(t('hist.cmp.same'))}</p>", unsafe_allow_html=True)
    with b, st.expander(t("hist.rev")):
        vs = [x["v"] for x in s["versions"]][:-1]
        if not vs:
            st.markdown(f"<p class='wb-kpi-note'>{kit.esc(t('hist.rev.none'))}</p>", unsafe_allow_html=True)
        else:
            tv = st.selectbox(t("hist.rev.pick"), vs, index=len(vs) - 1, key="rev_v", format_func=lambda v: f"v{v}")
            why = st.text_input(t("hist.rev.why"), key="rev_why", placeholder=t("hist.rev.why_ph"))
            if st.button(t("hist.rev.go", v=f"v{tv}"), key="rev_go"):
                s2 = M.load(c.sid)
                shell.note_change(s2, f"{J(f'v{tv}', '로')} 되돌림")
                rr = M.revert(s2, tv, why or None)
                if rr["ok"]:
                    st.rerun()
                else:
                    st.session_state.pop("toast_from", None)
                    st.error(tx.engine_msg(rr["reason"]))


def audit(c: nav.Ctx) -> None:
    s = c.s
    head = [t("hist.a.at"), t("hist.a.v"), t("hist.a.item"), t("hist.a.change"), t("hist.a.reason"), t("hist.a.judge")]
    rows = []
    for a in reversed(s["audit"]):
        j = (s.get("judgements") or {}).get(a.get("judgement") or "", {})
        rows.append(
            [
                F.kst(a["at"])[5:16],
                f"v{a['v']}",
                tx.jname(a["label"]),
                (tx.plain_words(f"{a.get('before_text', '')} → {a.get('after_text', '')}") if a.get("field")
                 else _review_text(c, a.get("after_text", ""))) if (a.get("field") or a.get("after_text")) else "",
                _cut(a.get("reason") or "", 30),
                tx.plain_words(str(j.get("item") or ""))[:30],
            ]
        )
    ui.title_copy(
        t("hist.audit"), t("hist.audit_sub"), t("hist.audit_n", n=len(rows)) if rows else "", ui.tsv(head, rows) if rows else None
    )
    if rows:
        ui.tbl(head, rows, left=(0, 2, 3, 4, 5), tips=False, min_width=680)
    else:
        st.markdown(
            f"<div class='kv-hempty kv-root' role='status'><b>{kit.esc(t('hist.audit.empty.title'))}</b>"
            f"<span>{kit.esc(t('hist.audit.empty'))}</span></div>",
            unsafe_allow_html=True,
        )


def _gate_label(r: dict) -> str:
    if r["id"] in GATE_KEYS:
        return t(f"hist.gate.{r['id'].lower()}")
    return shell.GATE_LABEL.get(r["id"], r["label"])


def _eok(v) -> str:
    """An amount in 백만원 shown in 억 (the old F.mn_eok); English 'KRW …bn'."""
    return F.mn_eok(v) if lang() == "ko" else F.amt_l(float(v) / 100 if F.ok(v) else None)


def _recon_word(x) -> str:
    from app.wb.pages import export

    return export.recon_word(x) if x else ""


def checks(c: nav.Ctx) -> None:
    o, s = c.o, c.s
    ui.h2(t("hist.checks"), "", t("hist.checks_sub"))
    f = M.data_facts(o)
    rec = f["recon"] or {}
    cnt = rec.get("counts") or {}
    yrs = rec.get("years") or []
    with st.expander(t("hist.recon", a=cnt.get("exact", 0), n=rec.get("rows", 0))):
        st.markdown(
            f"<p class='wb-kpi-note'>{'FY' + str(yrs[0]) + '~' + str(yrs[-1]) if yrs else ''} · {kit.esc(t('hist.recon.note'))}</p>",
            unsafe_allow_html=True,
        )
        bad = rec.get("bad") or []
        if bad:
            ui.tbl([t("hist.recon.bad")], [[str(x)[:120]] for x in bad], tips=False)
    rows = M.peer_rows(o, s, c.mode)
    ps = screen_record(o.summ, o.cfg)
    lv = (ps.get("levels") or [{}])[-1] if ps.get("levels") else {}
    with st.expander(
        t("hist.peers", n=sum(r["include"] for r in rows), ksic=lv.get("ksic") or o.cfg["target"].get("induty_code", ""))
    ):
        st.markdown(
            "<p class='wb-kpi-note'>"
            + kit.esc(
                t(
                    "hist.peers.note",
                    a=lv.get("candidates", "—"),
                    b=lv.get("pass", "—"),
                    step=ps.get("relax_step") if ps.get("relax_step") else t("hist.peers.none"),
                )
            )
            + "</p>",
            unsafe_allow_html=True,
        )
    gv = M.gate_view(o.summ, o.cfg)
    with st.expander(
        t("hist.gate", r=t("hist.gate.pass") if gv["passed"] else t("hist.gate.out"), path=tx.plain_words(gv["path"]))
    ):
        ui.tbl(
            [t("hist.gate.col.item"), t("hist.gate.col.res"), t("hist.gate.col.val")],
            [[_gate_label(r), t(GATE_STATUS[r["status"]]), tx.plain_words(r["value"])] for r in gv["rows"]],
            left=(0, 1, 2),
            tips=False,
        )
    last = next((x for x in reversed(s.get("confirmations") or []) if x.get("mode") == c.mode), None)
    stt = ((last or {}).get("reconcile") or {}).get("status")
    with st.expander(t("hist.model", st=_recon_word(stt) if stt else t("hist.model.before"))):
        st.markdown(
            "<p class='wb-kpi-note'>"
            + kit.esc(t("hist.model.note"))
            + (kit.esc(t("hist.model.last", v=last.get("v"), sec=f"{last.get('excel_seconds') or 0:.1f}")) if last else "")
            + "</p>",
            unsafe_allow_html=True,
        )
    cr = M.corrections(o)
    est = [d for d in cr["dna"] if d.get("estimated")]
    n_cr = len(cr["debt_reclass"]) + len(est) + len(cr["basis_fill"]) + (1 if cr["shares_note"] else 0)
    with st.expander(t("hist.corr.n", n=n_cr) if n_cr else t("hist.corr.dna", n=len(cr["dna"]))):
        rws = []
        for x in cr["debt_reclass"]:
            rws.append(
                [
                    t("hist.corr.debt"),
                    f"{x.get('year', '')} {x.get('period', '')}",
                    str(x.get("label") or x.get("name") or x)[:80],
                ]
            )
        for d in est:
            rws.append([t("hist.corr.est"), f"{d['year']} {d['period']}", f"{tx.plain_words(d.get('source', ''))} {_eok(d.get('total'))}"])
        src = sorted({d.get("source", "") for d in cr["dna"]})
        if cr["dna"] and not est:
            rws.append([t("hist.corr.src"), t("hist.corr.periods", n=len(cr["dna"])), ", ".join(tx.plain_words(x) for x in src) + t("hist.corr.no_est")])
        for y, p, other in cr["basis_fill"]:
            rws.append([t("hist.corr.basis"), f"{y} {p}", t("hist.corr.basis_v", other=other)])
        if cr["shares_note"]:
            n = cr["shares_note"]
            rws.append(
                [
                    t("hist.corr.shares"),
                    t("hist.corr.asof"),
                    t("hist.corr.shares_v", a=f"{n['report_issued']:,}", b=f"{n['asof_listed']:,}"),
                ]
            )
        if rws:
            ui.tbl([t("hist.corr.col.kind"), t("hist.corr.col.period"), t("hist.corr.col.body")], rws, left=(0, 1, 2), tips=False)
        else:
            st.markdown(f"<p class='wb-kpi-note'>{kit.esc(t('hist.corr.none'))}</p>", unsafe_allow_html=True)
    kd = f["kd"]
    with st.expander(t("hist.kd", r=kd.get("rating") or t("hist.kd.none"))):
        basis = kd.get("basis") or kd.get("rating_source") or t("hist.kd.fallback")
        st.markdown(
            f"<p class='wb-kpi-note'>{ui.esc(tx.plain_words(basis))} · {kit.esc(t('hist.kd.note'))}</p>",
            unsafe_allow_html=True,
        )


def css(held: bool = False) -> str:
    v, r = V4, K.V4_RADIUS
    grey = f".st-key-card_versions .wb-t td:nth-child(3) {{ color: {v['text_3']}; }}" if held else ""
    return f"""
.kv-hempty {{ display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 10px; padding: 8px 10px; border-radius: {r["control"]}px; background: {v["bg"]}; }}
.kv-hempty b {{ font-size: 13px; font-weight: 700; color: {v["text"]}; }}
.kv-hempty span {{ font-size: 12px; color: {v["text_2"]}; }}
.kv-hcmp {{ font-size: 13px; color: {v["text"]}; margin: 2px 0 6px !important; }}
.kv-hnote {{ margin: 0 0 2px !important; }}
.st-key-whrow [data-testid="stExpander"] details {{ border: 1px solid {v["card_line_in"]}; border-radius: {r["control"]}px; }}
.st-key-whrow [data-testid="stExpander"] summary p {{ font-size: 13px; }}
{grey}
@media (min-width: 1101px) {{
  .st-key-whrow > div > div[data-testid="stHorizontalBlock"] {{ align-items: flex-start; }}
  .st-key-whrow > div > div > div[data-testid="stColumn"]:last-child > div[data-testid="stVerticalBlock"] {{ position: sticky; top: 16px; }}
}}
@media (max-width: 1100px) {{
  .st-key-whrow > div > div[data-testid="stHorizontalBlock"] {{ flex-wrap: wrap !important; }}
  .st-key-whrow > div > div > div[data-testid="stColumn"] {{ flex: 1 1 100% !important; min-width: 100% !important; width: 100% !important; }}
}}
"""
