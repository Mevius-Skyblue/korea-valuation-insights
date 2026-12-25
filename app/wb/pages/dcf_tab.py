"""DCF tab (P7-U1, in the order of a valuation model): one line of conventions -> ① forecast drivers -> ② FCFF forecast
(FY actuals + explicit years + fade range) -> ③ terminal value as numbers (+ exit multiple reference) -> ④ EV -> equity
bridge · WACC build-up · working capital -> scenario comparison and the two sensitivity tables. Every number comes from
values.dcf_detail (engine functions on the session's company).

KVI2 R3-4 (config/r3_4.yaml item 1): drawn under the shared v4 head (workhead.top, title 「DCF」) inside the container
'wtab'. The conventions line is a row of grey chips under the head, the cards keep their ①~⑥ order, card heads that point
to another tab have a tertiary button (「가정·판단 탭 →」, 「재무 탭 →」, nav.go), the fade-jump notice is a v4 tooltip, a held
company's per-share values are grey + 「보류」, a per share at or below 0 is 「0 이하」 + tooltip. Texts by key (i18n_x_dcf);
amounts in the screen language (Korean = the old whole-number 억원 / 백만원, English = KRW bn / mn)."""

from __future__ import annotations

import re

import streamlit as st

from app.wb import components as ui
from app.wb import fmt as F
from app.wb import kit, nav
from app.wb import model as M
from app.wb import text as tx
from app.wb import tokens as K
from app.wb import values as V
from app.wb.i18n import lang, t


def render(c: nav.Ctx) -> None:
    st.markdown(f"<style>{css()}</style>", unsafe_allow_html=True)
    d = V.dcf_detail(c.o, c.s, c.mode)
    if d.get("error"):
        with ui.card("dcf_err"):
            st.markdown(f"<p class='wb-kpi-note wb-warn'>{ui.esc(_eng(c, d['error']))}</p>", unsafe_allow_html=True)
        return
    st.markdown(sub_line(d["meta"]), unsafe_allow_html=True)
    with ui.card("drivers"):
        drivers(c, d)
    with ui.card("fcff"):
        fcff(c, d)
    with st.container(key="dcfrow2"):
        a, b = st.columns(2, gap="medium")
        with a:
            with ui.card("tv"):
                tv(c, d)
            with ui.card("wacc"):
                wacc(c, d)
        with b:
            with ui.card("bridge"):
                bridge(c, d)
            with ui.card("nwc"):
                nwc(c, d)
    with st.container(key="dcfrow3"):
        x, y, z = st.columns(3, gap="medium")
        with x:
            with ui.card("scen"):
                scenarios(c, d)
        with y:
            with ui.card("sens_wg"):
                sens_wg(c, d)
        with z:
            with ui.card("sens_gm"):
                sens_gm(c, d)


# ---------------------------------------------------------------- screen-language number helpers (formatting only)


def _en() -> bool:
    return lang() == "en"


def _a(x, mn: bool, paren: bool = True) -> str:
    """An amount (given in 억원) without its unit: Korean = F.amt (the old screen: whole 억원 / 백만원, negatives in
    parentheses); English = the number of F.amt_l (KRW bn one decimal / KRW mn whole)."""
    if not _en() or not F.ok(x):
        return F.amt(x, mn, paren)
    s = re.sub(r"^KRW |bn$|mn$", "", F.amt_l(x, mn=mn))
    return f"({s[1:]})" if paren and s.startswith(F.MINUS) else s


def _p() -> str:
    """The prefix of an amount with its unit ('' / 'KRW ')."""
    return "KRW " if _en() else ""


def _u(mn: bool) -> str:
    """The unit right after an amount: 억 / 백만 (the old screen) or bn / mn."""
    if _en():
        return "mn" if mn else "bn"
    return F.unit(mn)  # KVI2 R3-10 (1-C 16): 「55,259백만원」 (was 「백만」 without 원)


def _au(x, mn: bool, paren: bool = True) -> str:
    """An amount with its unit: '1,234억' / 'KRW 123.4bn'."""
    return f"{_p()}{_a(x, mn, paren)}{_u(mn)}"


def _w(v) -> str:
    """A per-share value with its unit: '7,361원' / 'KRW 7,361'."""
    return t("dcf.won", v=F.won0(v))


def _x(v) -> str:
    """A multiple (F.x_), 'n/m' in English when it cannot be computed; KVI2 W2b item 21: 「6.4배」 on Korean screens."""
    if not (F.ok(v) and float(v) > 0):
        return t("dcf.na")
    return F.x_(v) if lang() == "en" else F.x_(v)[:-1] + "배"


def _md(iso: str, sep: str) -> str:
    """KVI2 W2b item 21: a month-day in a narrow label - Korean screens 「6/30」, English as before (「06-30」 / 「06/30」)."""
    if lang() == "en":
        return iso[5:].replace("-", sep)
    return f"{int(iso[5:7])}/{int(iso[8:10])}"


def _days(v) -> str:
    return t("dcf.days", n=f"{v:.0f}")


def _eng(c: nav.Ctx, x) -> str:
    """An engine sentence as before (tx.plain_words); in public mode first tx.public_mask (market amounts and ratios to the
    as-of market cap, config/r3_4.yaml 0-1), as the 가정·판단 tab does."""
    return tx.plain_words(tx.public_mask(x) if c.mode == "public" else x)


def _held(c: nav.Ctx) -> bool:
    """The company is on hold (as main.v4_page: auto hold and the current version not confirmed)."""
    st_ = M.status(c.o, c.s)
    return bool(st_["hold"]) and st_["label"] != "확정"


def _head_link(title: str, key: str, page: str, label_key: str, sub: str = "", note: str = "") -> None:
    """A card title with a section link on the right (spec 5.5: 「→ 탭」 as a tertiary button, nav.go)."""
    a, b = st.columns([3, 1.3], vertical_alignment="center")
    with a:
        ui.h2(title, sub, note)
    b.button(t(label_key), key=key, type="tertiary", on_click=nav.go, args=(page,))


def _lines(rows: list[tuple]) -> None:
    """components.lines with one addition: a 5th item True means the value is ready HTML (the held / 「0 이하」 per share)."""
    out = []
    for r in rows:
        lab, val = r[0], r[1]
        top = len(r) > 2 and r[2]
        tipx = r[3] if len(r) > 3 else ""
        html = len(r) > 4 and r[4]
        out.append(
            f'<div class="{"top" if top else ""}"><span>{ui.tip_span(lab, tipx)}</span><span>{val if html else ui.esc(val)}</span></div>'
        )
    st.markdown(f'<div class="wb-lines">{"".join(out)}</div>', unsafe_allow_html=True)


def _ps_html(v, held: bool) -> str:
    """The per-share value of the bridge: 「0 이하」 + tooltip at or below 0 (spec 5.3), grey + 「보류」 for a held company."""
    txt, tip = F.per_share_l(v)
    h = kit.tip_wrap(kit.esc(txt), tip) if tip else kit.esc(txt)
    if held:
        h = f'<span class="kv-held">{h}</span> <b class="kv-held-b">{kit.esc(t("status.hold"))}</b>'
    return h


def _need_sub(c: nav.Ctx) -> bool:
    """KVI2 W2b items 10 · 16: the value leans on the example subsidiary / associate prices (Korean screens)."""
    return lang() == "ko" and M.needs_sub_price(c.o, c.s, c.mode)


def _ps_need(c: nav.Ctx, v) -> str:
    """The bridge's last line of such a company: 「주가 입력 필요(예시 시세로 계산하면 9,135원)」 (the number unchanged)."""
    return kit.esc(t("dcf.br.ps_need", v=F.won_l(v))) if _need_sub(c) and F.ok(v) else ""


def _ps_cell(v):
    """A per-share table cell: the old whole-원 number, or (「0 이하」, tooltip) at or below 0."""
    if F.ok(v) and float(v) <= 0:
        return F.per_share_l(v)
    return F.won0(v)


# ---------------------------------------------------------------- the conventions line (under the shared head)


def sub_line(mt: dict) -> str:
    fd = mt["fade"]
    # KVI2 R3-6 0-3: the valuation date and the financial basis are in the shared head line above (once on the screen)
    items = [
        kit.esc(t("dcf.sub.mid") if mt["mid_year"] else t("dcf.sub.end")),
        kit.esc(t("dcf.sub.explicit", a=F.period(mt["explicit"][0]), b=F.period(mt["explicit"][1]))),  # W1 item 18
        kit.esc(t("dcf.sub.fade", a=F.period(fd[0]) if fd else "", b=F.period(fd[1]) if fd else "")),
        kit.esc(t("dcf.sub.tv")),
    ]
    return '<div class="kv-dcfsub kv-root">' + "".join(f"<span>{x}</span>" for x in items) + "</div>"


# ---------------------------------------------------------------- ① drivers


def drivers(c: nav.Ctx, d: dict) -> None:
    v = d["drivers"]
    _head_link(t("dcf.drv.title"), "dcf_go_assume_drv", "assume", "dcf.go.assume")
    # KVI2 R6-2c3: with the recent results in the forecast the first year is no longer on the start-growth path (rule A) and
    # the first margin is not the normal margin (rule B) - the cells say what the table shows, the tooltips say why
    rc = v.get("recent") or {}
    ra, rb = rc.get("revenue"), rc.get("margin")
    growth = {"k": t("dcf.drv.growth"), "v": f"{F.p1(v['g0'])} → {F.p1(v['gT'])} ({v['g_to']})"}
    if ra:
        growth["tip"] = t("dcf.drv.growth_tip", y=v["Y"], y1=v["Y"] + 1, a=F.p1(ra["g_first"]), g=F.p1(v["g0"]), e=v["g_to"])
    margin = {"k": t("dcf.drv.margin"), "v": f"{F.p1(v['m0'])} → {F.p1(v['m_end'])} ({v['m_end_year']})"}
    if rb and F.ok(rc.get("first_margin")):
        margin = {
            "k": t("dcf.drv.margin_fc"),
            "v": f"{F.p1(rc['first_margin'])} → {F.p1(v['m_end'])} ({v['m_end_year']})",
            "tip": t("dcf.drv.margin_tip", a=F.p1(rb["ltm"]), b=F.p1(rb["m0"]), w=F.p1(rb["weight"], 0), e=rb["end"]),
        }
    ui.cells(
        [
            growth,
            margin,
            {
                "k": t("dcf.drv.conv"),
                "v": t("dcf.drv.conv_v", share=F.p1(v["conv_share"], 0), m=F.p1(v["peer_margin"]))
                if F.ok(v["conv_share"])
                else "—",
            },
            {"k": t("dcf.drv.tax"), "v": t("dcf.drv.tax_v", v=F.p1(v["tax_marginal"]))},
            {
                "k": t("dcf.drv.dna"),
                "v": F.p1(v["dna_ratio"])
                + (t("dcf.drv.fixed") if F.ok(v["auto_ratios"].get("dna_ratio")) else t("dcf.drv.avg3")),
            },
            {
                "k": t("dcf.drv.capex"),
                "v": F.p1(v["capex_ratio"])
                + (t("dcf.drv.fixed") if F.ok(v["auto_ratios"].get("capex_ratio")) else t("dcf.drv.avg3")),
            },
            {
                "k": t("dcf.drv.nwc"),
                "v": t("dcf.drv.nwc_v", dio=f"{v['dio']:.0f}", dso=f"{v['dso']:.0f}", dpo=f"{v['dpo']:.0f}"),
                "tip": t("dcf.drv.nwc_tip"),
            },
            {
                "k": t("dcf.drv.fade"),
                "v": t("dcf.drv.fade_v", g=F.p1(v["gT"]), r=F.p1(v["ronic"])),
                "tip": _eng(c, v.get("ronic_why") or ""),
            },
        ]
    )


# ---------------------------------------------------------------- ② FCFF


def _fmt_row(vals, kind: str, mn: bool) -> list:
    out = []
    for x in vals:
        if x is None:
            out.append("")
        elif kind == "pct":
            out.append(F.p1(x, paren=True))
        elif kind == "dec3":
            out.append(f"{x:.3f}" if F.ok(x) else "")
        else:
            out.append(_a(x, mn))
    return out


FCFF_ROWS = [  # (key, engine field, kind, strong, rule above)
    ("revenue", "revenue", "amt", False, False),
    ("growth", "growth", "pct", False, False),
    ("ebitda", "ebitda", "amt", False, False),
    ("ebit", "ebit", "amt", True, True),
    ("margin", "margin", "pct", False, False),
    ("tax", "tax", "amt", False, False),
    ("nopat", "nopat", "amt", True, True),
    ("dna", "dna", "amt", False, False),
    ("capex", "capex", "amt", False, False),
    ("dnwc", "dnwc", "amt", False, False),
    ("reinvest", "reinvest", "amt", False, False),
    ("fcff", "fcff", "amt", True, True),
    ("df", "df", "dec3", False, False),
    ("pv", "pv", "amt", True, False),
]


def fcff(c: nav.Ctx, d: dict) -> None:
    mn = c.mn
    cols = d["hist"] + d["explicit"]
    fd = d["fade"]
    # KVI2 W1 item 18: Korean period names at draw time (F.period; the labels stay), English as before (「…–40E」)
    ko = not _en()
    fb = (F.period(fd[-1]["label"]) if ko else fd[-1]["label"][2:]) if fd else ""
    head = (
        [F.unit_l(mn=mn)]
        + [F.period(x["label"]) for x in cols]
        + [t("dcf.fcff.fade_col", a=F.period(fd[0]["label"]), b=fb) if fd else t("dcf.fcff.fade_col0")]
    )

    def rng(k, kind="amt"):
        if not fd:
            return ""
        a, b = fd[0].get(k), fd[-1].get(k)
        if a is None or b is None:
            return ""
        if kind == "pct":
            return f"{F.p1(a)} → {F.p1(b)}" if abs(a - b) > 1e-9 else F.p1(a)
        if kind == "dec3":
            return f"{a:.3f} → {b:.3f}"
        return f"{_a(a, mn)} → {_a(b, mn)}"

    rows = []
    for key, k, kind, strong, top in FCFF_ROWS:
        vals = [x.get(k) for x in cols]
        if k == "ebitda":
            last = ""
        elif k == "reinvest":
            last = rng("reinvest")
        elif k == "pv":
            last = t("dcf.fcff.sum", v=_a(d["pv_fade"], mn))
        elif k in ("dna", "capex", "dnwc"):
            last = ""
        else:
            last = rng(k, kind)
        if k == "reinvest":
            vals = [None] * len(cols)
        rows.append({"c": [t(f"dcf.fcff.row.{key}")] + _fmt_row(vals, kind, mn) + [last], "strong": strong, "top": top})
    n_hist = len(d["hist"])
    shade = tuple(range(1, n_hist + 1)) + (len(head) - 1,)
    fj = d.get("fade_jump") or {}
    jump_txt = (
        t("dcf.times", r=f"{fj['ratio']:.2f}")
        if fj.get("ratio") is not None
        else (t("dcf.fj.flip") if fj.get("sign_flip") else t("dcf.fj.na"))
    )
    lin = d.get("fade_rule") == "linear"
    tip = (
        t("dcf.fj.tip", j=jump_txt, capex=F.p1(d["drivers"]["capex_ratio"]), dna=F.p1(d["drivers"]["dna_ratio"]))
        + (t("dcf.fj.rule_linear") if lin else t("dcf.fj.rule_default"))
        + (t("dcf.fj.jump_tail") if fj.get("jump") else "")
    )
    mark = t("dcf.fj.mark_jump", j=jump_txt) if fj.get("jump") else t("dcf.fj.mark", j=jump_txt)
    if lang() == "ko" and ")(불연속)" in mark:  # KVI2 W2b (review A12): one bracket - 「(음 → 양, 불연속)」
        mark = mark.replace(")(불연속)", ", 불연속)")
    ui.title_copy(
        f"{kit.esc(t('dcf.fcff.title'))} <span class='kv-fj{' warn' if fj.get('jump') else ''}'>{kit.tip_wrap(kit.esc(mark), tip)}</span>",
        "",
        ui.esc(t("dcf.fcff.note", unit=F.unit_l(mn=mn), a=F.period(fd[0]["label"]), b=F.period(fd[-1]["label"])) if fd else F.unit_l(mn=mn)),
        ui.tsv(head, rows),
    )
    # KVI2 W1 item 18: the table function merges head cells (components.tbl groups) -> a 「실적 | 추정」 row on Korean
    # screens above the period names (the grey columns stay the actual ones)
    groups = [("", 1, False), (t("tbl.actual"), n_hist, True), (t("tbl.forecast"), len(head) - 1 - n_hist, False)] if ko and n_hist else None
    ui.tbl(head, rows, groups=groups, shade=shade, min_width=1020, tips=not _en())


# ---------------------------------------------------------------- ③ terminal value


def tv(c: nav.Ctx, d: dict) -> None:
    tv_, mn = d["tv"], c.mn
    ui.h2(t("dcf.tv.title"))
    rows = [
        (t("dcf.tv.fcf", year=tv_["year"]), _au(tv_["fcf_next"], mn)),
        (t("dcf.tv.g"), f"{F.p1(tv_['g'])} · {F.p1(tv_['ronic'])}", False, _eng(c, tv_.get("ronic_why") or "")),
        (t("dcf.tv.plain"), _au(tv_["tv_plain"], mn)),
    ]
    if tv_["mid_year"]:
        rows.append((t("dcf.tv.mid"), _au(tv_["tv"], mn)))
    rows += [
        (t("dcf.tv.df", n=f"{tv_['t_n']:.1f}"), f"{tv_['dfn']:.3f}"),
        (t("dcf.tv.pv"), _au(tv_["pv_tv"], mn), True),
        (t("dcf.tv.implied"), _x(tv_.get("implied_multiple"))),
    ]
    if tv_.get("ps_exit"):
        rows.append(
            (t("dcf.tv.exit", m=_x(tv_["exit_mult"])), t("dcf.tv.exit_v", tv=_au(tv_["tv_exit"], mn), ps=_w(tv_["ps_exit"])))
        )
    else:
        rows.append((t("dcf.tv.exit0"), t("dcf.tv.exit_na")))
    ui.lines(rows)


# ---------------------------------------------------------------- ④ bridge


def _dilution_row(dl: dict | None, mn: bool, u: str) -> tuple:
    """P7-U1F D-3: the dilutive-securities line (0 in the calculation; balances already in total debt)."""
    base = t("dcf.br.dil_base")
    if dl is None:
        return (t("dcf.br.dil"), t("dcf.br.dil_none"), False, base)
    val = t("dcf.br.dil_bal", v=f"{_p()}{_a(dl['balance_eok'], mn)}{u}") + (
        t("dcf.br.dil_share", p=F.p1(dl["share_of_equity"])) if F.ok(dl.get("share_of_equity")) and dl["balance_eok"] else ""
    )
    val += t("dcf.br.dil_count", y=dl["years"], so=dl["stock_option_n"], cv=dl["convertible_n"], ir=int(dl.get("issue_result_n") or 0))
    tip = base + t("dcf.br.dil_tip_tail") + (t("dcf.br.dil_tip_item") if dl.get("item") else "")
    return (t("dcf.br.dil_off"), val, False, tip)


def _dilution_links(dl: dict | None) -> None:
    if not dl or not dl.get("recent"):
        return
    from src.workbench.events import VIEW

    links = " · ".join(
        f"<a href='{VIEW}{x['rcept_no']}' target='_blank'>{ui.esc(x['date'])} {ui.esc(x['name'][:24])}</a>" for x in dl["recent"]
    )
    st.markdown(f"<p class='wb-kpi-note'>{ui.esc(t('dcf.br.dil_links'))}{links}</p>", unsafe_allow_html=True)


def bridge(c: nav.Ctx, d: dict) -> None:
    o, s, mn = c.o, c.s, c.mn
    br, sh = d["bridge"], d["shares"]
    u = _u(mn)
    ui.h2(t("dcf.br.title"), "", ui.esc(t("dcf.br.note", d=d["meta"]["bs_date"])))
    rows = [
        (
            t("dcf.br.pv", a=_a(d["pv_explicit"], mn), b=_a(d["pv_fade"], mn)),
            f"{_p()}{_a(d['pv_explicit'] + d['pv_fade'], mn)} + {_a(d['tv']['pv_tv'], mn)}{u}",
        ),
        (
            t("dcf.br.ev", a=_md(d["meta"]["bs_date"], "-"), b=_md(d["meta"]["as_of"], "-")),
            f"{_p()}{_a(d['ev_bs'], mn)} → {_a(d['ev'], mn)}{u}",
            True,
        ),
        (
            t("dcf.br.cash") + (t("dcf.br.cash_adj") if M.version(s)["overrides"].get("cash_adjust_mn") else ""),
            _au(br["cash_like"], mn),
            False,
            _eng(c, str(br.get("cash_detail") or ""))[:300],
        ),
        (t("dcf.br.nonop"), _au(br["non_operating"], mn), False, _eng(c, str(br.get("nonop_detail") or ""))[:300]),
    ]
    if br.get("sotp"):
        sp = br["sotp"]
        for k, lab in (("listed", "dcf.br.listed"), ("unlisted", "dcf.br.unlisted")):
            if F.ok(sp.get(k)):
                ex = t("dcf.br.example") if k == "listed" and _need_sub(c) else ""  # KVI2 W2b item 10
                rows.append((t(lab) + ex, _au(sp[k], mn)))
    if br.get("assoc"):
        ex = t("dcf.br.example") if br["assoc"].get("market") and _need_sub(c) else ""
        rows.append((t("dcf.br.assoc") + ex, _au(br["assoc"].get("market") or br["assoc"].get("add"), mn)))
    rows += [
        (
            t("dcf.br.debt"),
            f"{_p()}({_a(br['total_debt'], mn, paren=False)}) · ({_a(br['nci'], mn, paren=False)}){u}",
        ),
        # KVI2 R3-10 (1-C 73): the share count above the line that divides by it
        (
            t("dcf.br.shares") + (t("dcf.br.shares_pref") if sh.get("pref_out") else ""),
            f"{(sh.get('common_issued') or 0):,} − {(sh.get('common_treasury') or 0):,}"
            + (f" + {sh['pref_out']:,}" if sh.get("pref_out") else ""),
            False,
            _eng(c, sh.get("source") or ""),
        ),
        (t("dcf.br.equity", n=f"{sh['out']:,.0f}"), _au(d["equity"], mn), True),
        _dilution_row(d.get("dilution"), mn, u),
        (t("dcf.br.ps"), _ps_need(c, d["per_share"]) or _ps_html(d["per_share"], _held(c)), True, "", True),
    ]
    _lines(rows)
    _dilution_links(d.get("dilution"))
    bi = M.bridge_info(o)
    cf = bi.get("customer_funds") or {}
    if bi.get("affiliate_loans"):
        st.markdown(
            f"<p class='wb-kpi-note wb-warn'>{ui.esc(t('dcf.br.aff', x=_eng(c, str(bi['affiliate_loans']))))}</p>",
            unsafe_allow_html=True,
        )
    if cf.get("items") or bi.get("items"):
        with st.expander(t("dcf.br.funds")):
            if cf.get("items"):
                ui.tbl(
                    [t("dcf.br.funds_item"), t("dcf.br.funds_amt"), t("dcf.br.funds_src")],
                    [[tx.plain_words(str(x["label"]))[:40], _a(x["amount"] / 100, False), tx.plain_words(str(x.get("source", "")))[:40]] for x in cf["items"]],
                    tips=False,
                )
                st.markdown(
                    f"<p class='wb-kpi-note'>{ui.esc(t('dcf.br.funds_diff', d=F.signed(cf.get('diff'))))}</p>",
                    unsafe_allow_html=True,
                )
            for j in bi.get("items") or []:
                line = t(
                    "dcf.br.judge_line",
                    item=_eng(c, j["item"]),
                    impact=F.signed(j.get("impact")),
                    alt=tx.alt_body(_eng(c, j.get("alternative") or "")),  # KVI2 R6-S 3
                )
                st.markdown(f"<p class='wb-kpi-note'>{ui.esc(line)}</p>", unsafe_allow_html=True)
    if c.mode == "public" and (o.subs or getattr(o, "assocs", []) or o.prefs):
        with st.expander(t("dcf.br.pub"), expanded=bool(M.public_missing(o, s))):
            from app.wb import shell

            shell.public_form(c, "bridge", target_only=False)


# ---------------------------------------------------------------- WACC · working capital


def wacc(c: nav.Ctx, d: dict) -> None:
    w = d["wacc"]
    _head_link(t("dcf.wacc.title"), "dcf_go_assume_wacc", "assume", "dcf.go.assume")
    ui.lines(
        [
            (t("dcf.wacc.rf", n=w["tenor"]), F.p1(w["rf"], 2)),
            (t("dcf.wacc.beta", de=F.p1(w["de"])), f"{w['beta_u']:.2f} → {w['beta_l']:.2f}"),
            (t("dcf.wacc.prem"), f"{F.p1(w['mrp'])} · {F.p1(w['srp'], 2)}"),
            (t("dcf.wacc.ke"), F.p1(w["ke"], 2)),
            (
                t("dcf.wacc.kd", kd=F.p1(w["kd"], 2), t=F.p1(w["t_kd"])),
                F.p1(w["kd_after"], 2),
                False,
                _eng(c, w.get("kd_label") or ""),
            ),
            (t("dcf.wacc.wd", wd=F.p1(w["wd"])), ""),
            (t("dcf.wacc.wacc"), F.p1(w["wacc"], 2), True),
        ]
    )


def nwc(c: nav.Ctx, d: dict) -> None:
    n, mn = d["nwc"], c.mn
    _head_link(t("dcf.nwc.title", d=_md(d["meta"]["bs_date"], "/")), "dcf_go_fin_nwc", "fin", "dcf.go.fin")
    zero = n["rec"] == 0 and n["pay"] == 0
    ui.lines(
        [
            (t("dcf.nwc.rec"), f"{_au(n['rec'], mn)} · {_days(n['dso'])}" + (" ⚠" if n["rec"] == 0 else "")),
            (t("dcf.nwc.inv"), f"{_au(n['inv'], mn)} · {_days(n['dio'])}"),
            (t("dcf.nwc.pay"), f"{_au(n['pay'], mn)} · {_days(n['dpo'])}" + (" ⚠" if n["pay"] == 0 else "")),
            (t("dcf.nwc.total"), _au(n["nwc"], mn), True),
        ]
        + ([(t("dcf.nwc.check"), t("dcf.nwc.check_v"))] if zero else [])
    )


# ---------------------------------------------------------------- scenarios · sensitivity


def scenarios(c: nav.Ctx, d: dict) -> None:
    sc, mn = d["scenarios"], c.mn
    held = _held(c)
    names = [k for k in ("pessimistic", "base", "optimistic") if k in sc]
    lab = {"pessimistic": t("dcf.sc.bear"), "base": t("dcf.sc.base"), "optimistic": t("dcf.sc.bull")}
    head = [""] + [lab[k] for k in names]
    rows = [
        [t("dcf.sc.g")] + [F.p1(sc[k]["g_start"]) for k in names],
        [t("dcf.sc.margin")] + [F.p1(sc[k]["margin"]) for k in names],
        [t("dcf.sc.ev", unit=F.unit_l(mn=mn))] + [_a(sc[k]["ev"], mn) for k in names],
        [t("dcf.sc.tv")] + [F.p1(sc[k]["tv_share"]) for k in names],
        [t("dcf.sc.implied")] + [_x(sc[k]["implied_multiple"]) for k in names],
        {"c": [t("dcf.sc.ps")] + [_ps_cell(sc[k]["per_share"]) for k in names], "strong": True, "top": True, "dim": held},
        {
            "c": [t("dcf.sc.ps_exit")]
            + [_ps_cell(sc[k]["per_share_exit"]) if sc[k]["per_share_exit"] else t("dcf.na") for k in names],
            "dim": held,
        },
    ]
    srp = M.result(c.o, c.s, c.mode).get("srp", 0)
    ui.title_copy(
        t("dcf.sc.title"), t("dcf.sc.srp", x=F.p1(srp, 2)), ui.esc(t("dcf.held_note")) if held else "", ui.tsv(head, rows)
    )
    ui.tbl(head, rows, tips=not _en())
    cols = M.srp_columns(c.o, c.s, c.mode)
    st.markdown(
        f"<p class='wb-kpi-note{' kv-held' if held else ''}'>"
        + ui.esc(t("dcf.sc.srp_cols"))
        + " · ".join(
            ui.esc(f"{F.p1(x['srp'], 2)} {_w(x['per_share'])}" + (t("dcf.sc.chosen") if x["chosen"] else "")) for x in cols
        )
        + "</p>",
        unsafe_allow_html=True,
    )


def _grid(
    c: nav.Ctx,
    d: dict,
    kind: str,
    title: str,
    sub: str,
    corner: str,
    cols: list[str],
    rows_lab: list[str],
    vals: list[list],
    center: tuple[int, int],
    note: str,
) -> None:
    from app.wb import sens

    head = [corner] + cols
    rows = []
    for i, (rl, rv) in enumerate(zip(rows_lab, vals)):
        rows.append(
            {"c": [rl] + [F.won0(v) if F.ok(v) else t("dcf.na") for v in rv], "hl": {center[1] + 1} if i == center[0] else set()}
        )
    held = _held(c)
    ui.title_copy(title, "", ui.esc(sub), ui.tsv(head, rows))
    sens.table(c, d, kind, cols, rows_lab, vals, center, corner)  # P7-U2: a cell click previews and can carry the combination
    pre = f"{t('dcf.held_note')} · " if held else ""
    st.markdown(f"<p class='wb-kpi-note'>{ui.esc(pre + note + t('dcf.sens.click'))}</p>", unsafe_allow_html=True)


def sens_wg(c: nav.Ctx, d: dict) -> None:
    g = d["grids"]
    w0 = g["wacc0"]
    cols = [F.p1(w0 + dw) for dw in g["wacc_steps"]]
    rl = [F.p1(x) for x in g["g_values"]]
    gT = d["tv"]["g"]
    ci = next((i for i, x in enumerate(g["g_values"]) if abs(x - gT) < 1e-9), None)
    cj = next((j for j, x in enumerate(g["wacc_steps"]) if abs(x) < 1e-12), None)
    vals = g["wacc_g"]
    mid = vals[ci][cj] if ci is not None and cj is not None else None
    spread = (max(r[cj] for r in vals if F.ok(r[cj])) - min(r[cj] for r in vals if F.ok(r[cj]))) / 2 if cj is not None else None
    note = (
        t("dcf.sens.wg_note", p=f"{abs(spread / mid) * 100 if lang() == 'ko' else abs(spread) / mid * 100:.1f}")  # W2b review A5
        if mid and spread is not None and d["drivers"]["ronic"] == w0
        else t("dcf.sens.per_share_base")
    )
    _grid(
        c,
        d,
        "wg",
        t("dcf.sens.wg_title"),
        t("dcf.sens.per_share_base"),
        t("dcf.sens.wg_corner"),
        cols,
        rl,
        vals,
        (ci if ci is not None else -1, cj if cj is not None else -1),
        note,
    )


def sens_gm(c: nav.Ctx, d: dict) -> None:
    g = d["grids"]

    def pp(x):
        return "0" if abs(x) < 1e-12 else t("dcf.pp", v=f"{x * 100:+.0f}".replace("-", "−"))

    cols = [pp(x) for x in g["margin_shifts"]]
    rl = [pp(x) for x in g["growth_shifts"]]
    ci = next((i for i, x in enumerate(g["growth_shifts"]) if abs(x) < 1e-12), -1)
    cj = next((j for j, x in enumerate(g["margin_shifts"]) if abs(x) < 1e-12), -1)
    vals = g["growth_margin"]
    note = t("dcf.sens.per_share_rel")
    if ci >= 0 and cj >= 0 and cj + 1 < len(vals[ci]) and F.ok(vals[ci][cj + 1]) and F.ok(vals[ci][cj]):
        step = g["margin_shifts"][cj + 1] - g["margin_shifts"][cj]
        note = t("dcf.sens.gm_note", s=f"{step * 100:.0f}", v=f"{abs(vals[ci][cj + 1] - vals[ci][cj]):,.0f}")
    _grid(
        c,
        d,
        "gm",
        t("dcf.sens.gm_title"),
        t("dcf.sens.per_share_rel"),
        t("dcf.sens.gm_corner"),
        cols,
        rl,
        vals,
        (ci, cj),
        note,
    )


# ---------------------------------------------------------------- stylesheet (scoped to the tab, v4 tokens only)


def css() -> str:
    v, r = K.V4, K.V4_RADIUS
    row = ", ".join(f".st-key-dcfrow{n}" for n in (2, 3))  # the two column rows (a joined literal looked like a key)
    return f"""
.kv-dcfsub {{ display: flex; flex-wrap: wrap; gap: 6px; margin-top: -4px; }}
.kv-dcfsub span {{ font-size: 12px; color: {v["text_2"]}; background: {v["card"]}; border: 1px solid {v["card_line"]};
  border-radius: {r["chip"]}px; padding: 2px 8px; white-space: nowrap; }}
.kv-dcfsub b {{ color: {v["text"]}; font-weight: 500; }}
.st-key-wtab .kv-fj {{ font-size: 12px; font-weight: 500; color: {v["text_2"]}; margin-left: 6px; }}
.st-key-wtab .kv-fj.warn {{ color: {v["hold"]}; }}
.st-key-wtab [class*="st-key-dcf_go_"] {{ display: flex; justify-content: flex-end; }}
.st-key-wtab [class*="st-key-dcf_go_"] button {{ min-height: 26px; padding: 0 2px !important; }}
.st-key-wtab [class*="st-key-dcf_go_"] button p {{ font-size: 12px; color: {v["text_2"]}; white-space: nowrap; }}
.st-key-wtab [class*="st-key-dcf_go_"] button:hover p {{ color: {v["accent_hover"]}; }}
.st-key-wtab .wb-t tr.dim td, .st-key-wtab .wb-kpi-note.kv-held {{ color: {v["text_3"]}; }}
.st-key-wtab .wb-lines .kv-held-b {{ margin-left: 4px; }}
.st-key-wtab [class*="st-key-sensgrid_"] {{ overflow-x: auto; }}
.st-key-wtab [class*="st-key-sc_"] button {{ border-radius: {r["chip"]}px !important; border: 1px solid {v["card_line"]} !important;
  background: {v["card"]} !important; }}
.st-key-wtab [class*="st-key-sc_"] button p {{ font-size: 12px !important; color: {v["text"]} !important; }}
.st-key-wtab [class*="st-key-sc_"][class*="_base"] button {{ background: {v["accent_bg"]} !important; border-color: {v["accent"]} !important; }}
.st-key-wtab [class*="st-key-sc_"][class*="_base"] button p {{ color: {v["accent_bg_text"]} !important; font-weight: 700; }}
.st-key-wtab [class*="st-key-sc_"][class*="_sel"] button {{ border: 2px solid {v["accent"]} !important; }}
.st-key-wtab [class*="st-key-sc_"] button:disabled p {{ color: {v["text_3"]} !important; }}
.st-key-wtab .wb-sg-h, .st-key-wtab .wb-sg-r {{ font-size: 12px; color: {v["text_2"]}; }}
.st-key-wtab .wb-sens-pv {{ font-size: 13px; background: {v["bg"]}; border: 1px solid {v["card_line_in"]}; border-radius: {r["control"]}px; }}
/* spec 5.6: the columns of a row end at the same height (the last card of a column fills it) */
:is({row}) > div > div[data-testid="stHorizontalBlock"] {{ align-items: flex-start; }}  /* KVI2 R3-10 (1-C 73): cards as tall as their content */
:is({row}) > div > div > div[data-testid="stColumn"] {{ display: flex; flex-direction: column; }}
:is({row}) > div > div > div[data-testid="stColumn"] > div[data-testid="stVerticalBlock"] {{ flex: 1 1 auto; }}
:is({row}) > div > div > div[data-testid="stColumn"] > div > div:last-child {{ flex: 1 1 auto; display: flex; flex-direction: column; }}
:is({row}) > div > div > div[data-testid="stColumn"] > div > div:last-child > [class*="st-key-card_"] {{ flex: 1 1 auto; }}
@media (max-width: 1100px) {{  /* spec 5.7: two- and three-column rows stack */
  :is({row}) > div > div[data-testid="stHorizontalBlock"] {{ flex-wrap: wrap !important; }}
  :is({row}) > div > div > div[data-testid="stColumn"] {{ flex: 1 1 100% !important; min-width: 100% !important; width: 100% !important; }}
}}
"""
