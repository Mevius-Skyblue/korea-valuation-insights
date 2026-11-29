"""Hidden sample page ?p=kit (KVI2 R2, config/r2.yaml R2-3): every v4 part by state, in Korean or English.

Not linked from any menu (the address only). It shows sample values (made up, not a company's result) so the parts can
be looked at and tested before R3 puts them into the screens. The language switch at the top (한 · EN) sets ?lang=.
Company names stay as they are in English mode (their English names come in R4).
"""

from __future__ import annotations

import streamlit as st

from app.wb import ctable, fmt, kit
from app.wb import tokens as K
from app.wb.i18n import lang, set_lang, t

# sample rows of the company table: made-up names and values (sorted by the wrapper; values <= 0, one SOTP, one
# excluded). Codes 9xxxxx are not listed codes; 'check' is a dictionary key (a stand-in for the engine's sentence, R4).
SAMPLE_ROWS = [
    {
        "name": "예시소재",
        "code": "990101",
        "market": "KOSDAQ",
        "path": "general",
        "status": "pass",
        "ps": 8432.0,
        "check": "kit.sample.margin",
    },
    {
        "name": "예시전자",
        "code": "990102",
        "market": "KOSPI",
        "path": "general",
        "status": "pass",
        "ps": 53817.0,
        "check": "kit.sample.peer",
    },
    {
        "name": "예시건설",
        "code": "990103",
        "market": "KOSPI",
        "path": "nci",
        "status": "hold",
        "ps": -3127.0,
        "ps_reason": "",
        "check": "kit.sample.far",
    },
    {
        "name": "예시홀딩스",
        "code": "990104",
        "market": "KOSPI",
        "path": "sotp",
        "status": "pass",
        "ps": None,
        "need_price": True,
        "check": "kit.sample.sub_price",
    },
    {
        "name": "예시바이오",
        "code": "990105",
        "market": "KOSDAQ",
        "path": "loss",
        "status": "hold",
        "ps": 961.0,
        "check": "kit.sample.funding",
    },
    {"name": "예시금융", "code": "990106", "market": "KOSPI", "path": "", "status": "out", "ps": None, "check": ""},
    {
        "name": "예시화학",
        "code": "990107",
        "market": "KOSDAQ",
        "path": "general",
        "status": "pass",
        "ps": 21569.0,
        "check": "kit.sample.dna",
    },
    {
        "name": "예시기계",
        "code": "990108",
        "market": "KOSDAQ",
        "path": "general",
        "status": "fail",
        "ps": -418.0,
        "check": "kit.sample.fs",
    },
]


def _h(key: str) -> None:
    st.markdown(f"<h2>{kit.esc(t(key))}</h2>", unsafe_allow_html=True)


def _md(h: str) -> None:
    st.markdown(h, unsafe_allow_html=True)


def _lang_switch(lg: str) -> None:
    opts = [t("lang.ko", "ko"), t("lang.en", "en")]
    code = {opts[0]: "ko", opts[1]: "en"}
    kit.segment(
        opts,
        "lang",
        default=opts[1] if lg == "en" else opts[0],
        label=t("lang.label"),
        on_change=lambda: set_lang(code.get(st.session_state.get("kvseg_lang"), "ko")),
    )


def render(c=None) -> None:
    kit.inject()
    lg = lang()
    a, b = st.columns([5, 1.4], vertical_alignment="center")
    a.markdown(kit.brand(lg), unsafe_allow_html=True)
    with b:
        _lang_switch(lg)
    st.markdown(f"<h1>{kit.esc(t('kit.title'))}</h1><p>{kit.esc(t('kit.lead'))}</p>", unsafe_allow_html=True)

    _h("kit.sec.tokens")
    sw = "".join(f'<div><i style="background:{v}"></i>{kit.esc(k)} {v}</div>' for k, v in K.V4.items())
    _md(f'<div class="kv-tok">{sw}</div>')

    _h("kit.sec.numbers")
    rows = [
        (t("kit.num.won"), fmt.won_l(7361, lg), fmt.won_l(53817, lg)),
        (t("kit.num.amount") + f" ({t('unit.eok')})", fmt.amt_l(1505, lg), fmt.amt_l(56.7, lg)),
        (t("kit.num.amount") + f" ({t('unit.mn')})", fmt.amt_l(1505, lg, mn=True), fmt.amt_l(-48.3, lg, mn=True)),
        (t("kit.num.multiple"), fmt.mult_l(1.15, lg), fmt.mult_l(-2.0, lg)),
        (t("kit.num.pp"), fmt.pp_l(0.012, lg), fmt.pp_l(-0.046, lg)),
    ]
    neg_txt, neg_tip = fmt.per_share_l(-3127, lg)
    body = "".join(f"<tr><td>{kit.esc(k)}</td><td>{kit.esc(x)}</td><td>{kit.esc(y)}</td></tr>" for k, x, y in rows)
    body += f"<tr><td>{kit.esc(t('kit.num.nonpos'))}</td><td>{kit.tip_wrap(kit.esc(neg_txt), neg_tip)}</td><td></td></tr>"
    _md(f'<table class="kv-num kv-root">{body}</table>')

    _h("kit.sec.card")
    cells = [
        kit.kpi(
            t("kpi.per_share"),
            kit.esc(fmt.won_l(7361, lg)),
            (t("kpi.per_share_tip"),),
            sub=kit.kpi_sub(1, fmt.won_l(5113, lg, unit=False), fmt.signed(2248)),
            accent=True,
        ),
        kit.kpi(t("kpi.ev"), kit.esc(fmt.amt_l(1505, lg)), t("kpi.ev_tip")),
        kit.kpi(t("kpi.wacc"), kit.esc(fmt.pct_l(0.119, lg)), t("kpi.wacc_tip")),
        kit.kpi(t("kpi.tv_share"), kit.esc(fmt.pct_l(0.62, lg, d=0)), t("kpi.tv_share_tip"), sub=kit.kpi_sub(0, "", "")),
    ]
    _md(kit.kpis(cells))
    _md(kit.card(t("kit.card.title"), kit.esc(t("kit.card.body")), right=kit.esc(t("kit.card.right"))))

    _h("kit.sec.chips")
    _md(" &nbsp; ".join(kit.chip(s) for s in kit.STATES) + "<br>" + " &nbsp; ".join(kit.dot(d, label=True) for d in kit.DOTS))

    _h("kit.sec.buttons")
    _md(" ".join(kit.button_html(k_, t(f"button.{n}")) for k_, n in (("p", "primary"), ("s", "secondary"), ("t", "text"))))
    with st.container(horizontal=True):
        for k_, n in (("p", "primary"), ("s", "secondary"), ("t", "text")):
            if kit.button(t(f"button.{n}"), k_, f"kit_{n}"):
                st.session_state["kit_pressed"] = t(f"button.{n}")
    if st.session_state.get("kit_pressed"):
        _md(f'<p class="kv-check-h">{kit.esc(t("kit.pressed", label=st.session_state["kit_pressed"]))}</p>')
    _md(
        kit.candidate_row_html(
            [(t("cand.base"), "base"), (t("cand.current"), "current"), (t("cand.selected"), "selected")], on=True
        )
    )
    for state_ in kit.CAND:
        with kit.candidate_row(f"kit_{state_}", on=state_ == "selected"):
            kit.candidate(f"{t('cand.' + state_)} · {fmt.pct_l(0.105, lg)}", state_, f"kit_{state_}")
    with st.container(horizontal=True):
        kit.segment([t("scen.bear"), t("scen.base"), t("scen.bull")], "scen", default=t("scen.base"), label=t("seg.scenario"))
        kit.segment([t("unit.eok"), t("unit.mn")], "unit", label=t("unit.label"))
        kit.segment(["v0", "v1"], "ver", default="v1", label=t("seg.version"))
    _md(kit.segment_html([t("scen.bear"), t("scen.base"), t("scen.bull")], t("scen.base")))

    _h("kit.sec.verdict")
    items = [
        {"label": t("verdict.auto"), "value": kit.chip("pass", t("verdict.auto_ok")), "href": "?p=kit"},
        {"label": t("verdict.peer"), "value": kit.dot("green", label=True), "href": "?p=kit"},
        {"label": t("verdict.market"), "value": kit.dot("empty", label=True), "href": "?p=kit"},
        {"label": t("verdict.anomaly"), "badge": (2, "warn"), "href": "?p=kit"},
        {"label": t("verdict.judge"), "badge": (5, "accent"), "href": "?p=kit"},
    ]
    _md(kit.verdict(items, "2026-09-30", "pass"))
    _md(
        kit.hold_banner(
            [(t("hold.reason.far"), (t("hold.reason.far_tip"),)), (t("hold.reason.tv"), t("hold.reason.tv_tip"))], "?p=kit"
        )
    )
    rows_ = [
        ("ok", t("check.recon"), t("check.recon_basis")),
        ("ok", t("check.gate"), t("check.gate_basis")),
        ("warn", t("check.dilution"), t("check.dilution_basis")),
        ("warn", t("check.margin"), t("check.margin_basis")),
        ("warn", t("check.people"), t("check.people_basis")),
    ]
    _md(kit.card(t("kit.card.checklist"), kit.checklist(rows_, "?p=kit")))  # KVI2 R3-4 0-11: the card's own title

    _h("kit.sec.states")
    cols = st.columns(3)
    for n, kind in enumerate(kit.STATE_KINDS):
        with cols[n % 3]:
            err = "KVI-E-0427" if kind == "calc_error" else ""
            _md(kit.state_card(kind, "?p=kit", error_no=err))
            if err:
                st.code(err, language=None)

    _h("kit.sec.skeleton")
    _md(kit.skeleton(t("skeleton.reading"), 2, 3))

    _h("kit.sec.table")
    rows_t = [{**r, "check": t(r["check"]) if r["check"] else ""} for r in SAMPLE_ROWS]
    picked = ctable.render(rows_t, 190, "kit", lg, max_rows=8)
    if picked:
        st.session_state["kit_picked"] = picked
    _md(f'<div class="kv-foot">{kit.esc(t("app.footer"))}</div>')
