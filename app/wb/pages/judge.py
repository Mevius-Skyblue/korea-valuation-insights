"""가정·판단 tab, v4 judgement list (KVI2 R3-3, config/r3_3.yaml R3-3-1; spec 3, 5.4, 5.6; mockup source
docs/design/mockups/src/judge.dc.html).

    head(c, rows)        title + counts (값 계산 · 확인만) + search
    filters(c, rows)     chips 전체 · 값 계산됨 · 확인만 · 미처리 + sort + 다음 미처리 + progress (채택 · 기본 유지 · 미처리)
    tree(c, rows)        categories of the judgements (count, progress dot); a category select row below 1100 px
    table(c, rows)       # · item · candidates · impact · status, each row with a slim expander (key jx_<id>, the J / K keys)
                         holding 근거 · 자동 진단 대안 · 처리 기록 · 판단 메모 · 기본 유지 / 되돌리기 · direct input
    preview(c, rows)     적용 미리보기 of the staged choices + 저장 / 모두 되돌리기 (config/r3_3.yaml S1)
    assumptions(c)       현재 가정 (value, 자동 / 사람)

Staged choices (S1): a candidate click and 기본 유지 only mark the choice in the screen state; 저장 applies each with the
existing judgement action (model.resolve 'candidate' / 'keep', one version per choice as the old buttons did). Nothing is
summed: one staged candidate shows today's candidate_preview, two or more show each one's own preview. Direct value
input and the dilution check buttons keep their immediate apply (as before).
"""

from __future__ import annotations

import re

import streamlit as st

from app.wb import fmt as F
from app.wb import kit, nav
from app.wb import model as M
from app.wb import text as tx
from app.wb import tokens as K
from app.wb.i18n import t

V4 = K.V4
FILTERS = ("all", "computed", "check", "pending")
STATUS_KEY = {"미처리": "pending", "채택": "adopted", "수정": "edited", "그대로 유지": "kept"}
ASSUMPTIONS = ["rf_tenor", "mrp", "beta_u", "srp", "kd", "de", "normal_margin", "g_start", "scenario_width", "g_terminal"]
HUMAN_DEFAULT = {"g_terminal"}  # the draft's forecast.human block (the person's value by default)


# ---------------------------------------------------------------- data


def rows_of(c: nav.Ctx) -> list[dict]:
    from app.wb.pages import assume_tab as AT

    return [AT._clean(c, r) for r in AT.visible_rows(c.s)]  # noqa: SLF001 - the same cleaning as before


def computed(r: dict) -> bool:
    """A judgement with an engine impact (ranked) - '값 계산됨'; the others are check-only items."""
    return r.get("rank") is not None


def kind(r: dict) -> str:
    """'adopt' (채택 / 수정), 'keep' (그대로 유지) or 'pending'."""
    st_ = r.get("status")
    return "adopt" if st_ in ("채택", "수정") else ("keep" if st_ == "그대로 유지" else "pending")


def stage(sid: str) -> dict:
    """The staged choices of this session: {judgement id: {'action': 'candidate', 'candidate': i} | {'action': 'keep'}}."""
    return st.session_state.setdefault("j_stage", {}).setdefault(sid, {})


def ck(r: dict) -> str:
    """The category key of a row: the stored (untranslated) category (KVI2 W1 item 22), the name for an old row."""
    return str(r.get("cat_key") or r.get("category") or "")


def cat_label(rows: list[dict], key: str) -> str:
    """The shown (page-language) name of a category key."""
    return next((str(r["category"]) for r in rows if ck(r) == key), key)


def ordered(rows: list[dict], sort: str) -> list[dict]:
    comp = sorted((r for r in rows if computed(r)), key=lambda r: r["rank"])
    other = [r for r in rows if not computed(r)]
    out = comp + other
    if sort == "cat":  # KVI2 R3-10 (1-C 24): the categories in the left tree's order (largest effect first)
        cats = list(dict.fromkeys(ck(r) for r in out))
        out = sorted(out, key=lambda r: (cats.index(ck(r)), r.get("rank") or 999))
    return out


def categories(rows: list[dict]) -> list[str]:
    """Category keys in the left tree's order (KVI2 W1: keys, not shown names)."""
    return list(dict.fromkeys(ck(r) for r in ordered(rows, "impact")))


# KVI2 R3-10 (1-C 25): search words people type that the item texts spell differently
SEARCH_ALIASES = {
    "베타": "βu", "beta": "βu", "무부채": "βu", "할인율": "wacc", "자본비용": "wacc", "성장률": "성장", "영구": "영구성장",
    "부채비율": "d/e", "시장위험": "mrp", "규모위험": "srp", "무위험": "rf", "피어": "유사회사", "peer": "유사회사",
    "희석": "희석증권",  # KVI2 W1: the old word 「피어」 / 「peer」 still finds the 「유사회사」 items
}


def search_hit(r: dict, q: str) -> bool:
    keys = ("item", "detail", "category", "alternative")
    hay = " ".join(str(r.get(k) or "") for k in keys).lower()
    terms = [q] + [v for k, v in SEARCH_ALIASES.items() if k in q]
    return any(x and x in hay for x in terms)


def reset_on_company(sid: str | None) -> None:
    """Filters, category and search of the list belong to one company: opening another starts from 전체 (1-C 23)."""
    if st.session_state.get("_j_sid") != sid:
        st.session_state["_j_sid"] = sid
        for k in ("j_filter", "j_cat", "j_q", "j_cat_sel"):
            st.session_state.pop(k, None)


def visible(c: nav.Ctx, rows: list[dict]) -> list[dict]:
    """Rows after the filter chip, the category and the search (item · detail · category · alternative)."""
    f = st.session_state.get("j_filter", "all")
    cat = st.session_state.get("j_cat", "all")
    q = str(st.session_state.get("j_q", "") or "").strip().lower()
    out = []
    for r in ordered(rows, st.session_state.get("j_sort", "impact") or "impact"):
        if cat != "all" and ck(r) != cat:
            continue
        if f == "computed" and not computed(r):
            continue
        if f == "check" and computed(r):
            continue
        if f == "pending" and kind(r) != "pending":  # KVI2 R3-4 0-6: saved basis (a staged row is pending until 저장)
            continue
        if q and not search_hit(r, q):
            continue
        out.append(r)
    return out


def counts(c: nav.Ctx, rows: list[dict]) -> dict:
    stg = stage(c.sid)
    n_adopt = sum(1 for r in rows if kind(r) == "adopt")
    n_keep = sum(1 for r in rows if kind(r) == "keep")
    return {
        "all": len(rows),
        "computed": sum(1 for r in rows if computed(r)),
        "check": sum(1 for r in rows if not computed(r)),
        # KVI2 R3-4 0-6: one basis = the saved state, as the menu badge and the verdict line (spec 5.5); staged choices
        # are counted apart ('staged') until 저장
        "pending": sum(1 for r in rows if kind(r) == "pending"),
        "adopt": n_adopt,
        "keep": n_keep,
        "staged": len(stg),
    }


# ---------------------------------------------------------------- callbacks


def _toggle_pick(sid: str, jid: str, i: int) -> None:
    stg = stage(sid)
    cur = stg.get(jid) or {}
    if cur.get("action") == "candidate" and cur.get("candidate") == i:
        stg.pop(jid, None)
    else:
        stg[jid] = {"action": "candidate", "candidate": i}


def _stage_keep(sid: str, jid: str) -> None:
    stage(sid)[jid] = {"action": "keep"}


def _unstage(sid: str, jid: str) -> None:
    stage(sid).pop(jid, None)


def _unstage_all(sid: str) -> None:
    stage(sid).clear()


def _set_cat(cat: str) -> None:
    st.session_state["j_cat"] = cat


def _cat_from_select() -> None:
    st.session_state["j_cat"] = st.session_state.get("j_cat_sel") or "all"


def _clear_filters() -> None:
    st.session_state["j_filter"] = "all"
    st.session_state["j_cat"] = "all"
    st.session_state["j_q"] = ""


def save(sid: str) -> dict:
    """Apply every staged choice with the existing judgement action (one version each), in the table's order. The
    판단 메모 of a row is the reason of its change. Returns {'ok': n, 'fail': [(item, reason)], 'v': new version}."""
    from app.wb import shell

    stg = dict(stage(sid))
    s = M.load(sid)
    if not stg:
        return {"ok": 0, "fail": [], "v": M.version(s)["v"]}
    first = s["judgements"][next(iter(stg))]["item"]
    shell.note_change(s, str(first)[:30] + (f" 외 {len(stg) - 1}건" if len(stg) > 1 else ""))
    ok, fail = 0, []
    for jid, ch in stg.items():
        memo = (st.session_state.get(f"jr_f_{jid}") or "").strip() or None
        kw = {"reason": memo}
        if ch["action"] == "candidate":
            kw["candidate"] = ch["candidate"]
        r = M.resolve(s, jid, ch["action"], **kw)
        if r.get("ok"):
            ok += 1
        else:
            fail.append((s["judgements"][jid]["item"], r.get("reason")))
    stage(sid).clear()
    v = M.version(s)["v"]
    msg = t("judge.saved", n=ok, v=v) + ("" if not fail else " · " + t("judge.save_fail", n=len(fail), why=fail[0][1]))
    st.session_state["judge_flash"] = (not fail, msg)
    if not ok:
        st.session_state.pop("toast_from", None)
    return {"ok": ok, "fail": fail, "v": v}


def _save(sid: str) -> None:
    save(sid)


def target(ids: list[str], cur: str | None, step: int, pending: set[str] | None = None) -> str | None:
    """KVI2 R3-9 (items 2 · 37): the row a move goes to. ids = the rows in the table's order, cur = the open row (None:
    none open). J / K (pending None): the next / previous row, stopping at the ends; no open row -> the first (J) or the
    last (K). 다음 미처리 (pending = ids still to do): the next one AFTER the open row, wrapping round - before R3-9 it
    always went to the first pending row, so it stayed on row 1 until that row was handled."""
    if not ids:
        return None
    if pending is None:
        if cur not in ids:
            return ids[0] if step > 0 else ids[-1]
        i = min(max(ids.index(cur) + step, 0), len(ids) - 1)
        return ids[i]
    start = ids.index(cur) + 1 if cur in ids else 0
    for k in range(len(ids)):
        x = ids[(start + k) % len(ids)]
        if x in pending and x != cur:
            return x
    return cur if cur in pending else None


def open_row(ids: list[str]) -> str | None:
    """The open row of the table (its expander state), the first one when several are open."""
    return next((x for x in ids if st.session_state.get(f"jx_{x}")), None)


def move(sid: str, ids: list[str], step: int, pending: list[str] | None = None) -> None:
    """Callback of J / K (hidden buttons pressed by app/wb/client.py) and 다음 미처리: open the target row, close the
    others, and draw a scroll marker in it (the browser puts it near the middle of the window, client.scrollMark)."""
    jid = target(ids, open_row(ids), step, None if pending is None else set(pending))
    if not jid:
        return
    for x in ids:
        st.session_state[f"jx_{x}"] = x == jid
    st.session_state["j_scroll"] = (jid, int((st.session_state.get("j_scroll") or ("", 0))[1]) + 1)


# ---------------------------------------------------------------- head, filters, tree


def head(c: nav.Ctx, rows: list[dict]) -> None:

    n = counts(c, rows)
    from app.wb import workhead as W

    # KVI2 R3-10 (1-B 7): the shared head of the work tabs (it had no Bear/Base/Bull, price or 확정 · 내보내기 here), then
    # this tab's count line with the item search; the hold notice follows in the tabs' place and colour
    st_ = M.status(c.o, c.s)
    held = st_["hold"] and st_["label"] != "확정"
    W.top(c, hold=held, page="assume")
    if held:
        from app.wb import components as ui

        st.markdown(f"<div class='kv-tabhold kv-root'>{ui.esc(t('tab.hold_band'))}</div>", unsafe_allow_html=True)
    a, b = st.columns([4.2, 1.6], vertical_alignment="center")
    a.markdown(
        f'<div class="kv-jcount kv-root"><span class="kv-jsub">{kit.esc(t("judge.count", n=n["all"], c=n["computed"], k=n["check"]))}</span></div>',
        unsafe_allow_html=True,
    )
    b.text_input(
        t("judge.search"), key="j_q", placeholder=t("judge.search"), label_visibility="collapsed", icon=":material/search:"
    )


def filters(c: nav.Ctx, rows: list[dict]) -> None:
    n = counts(c, rows)
    if st.session_state.get("j_filter") not in FILTERS:
        st.session_state["j_filter"] = "all"
    a, s_, nx, p = st.columns([3.6, 1.5, 1.45, 2.35], vertical_alignment="center")  # R3-9: 「다음 미처리」 was cut at 768
    with a, st.container(key="jfilters"):
        st.segmented_control(
            t("judge.filter"),
            list(FILTERS),
            format_func=lambda f: f"{t('judge.f.' + f)} {n[f]}",
            key="j_filter",
            required=True,
            label_visibility="collapsed",
        )
    with s_, st.container(key="jsort"):
        st.segmented_control(
            t("judge.sort"),
            ["impact", "cat"],
            default="impact",
            format_func=lambda x: t("judge.sort." + x),
            key="j_sort",
            required=True,
            label_visibility="collapsed",
        )
    ids = [r["id"] for r in visible(c, rows)]  # the table's rows in its order (filter, category, search, sort)
    todo = [r["id"] for r in visible(c, rows) if kind(r) == "pending" and r["id"] not in stage(c.sid)]
    nx.button(
        t("judge.next"), key="j_next", disabled=not todo, on_click=move, args=(c.sid, ids, 1, todo), width="stretch",
        help=t("judge.next_tip"),
    )  # fmt: skip
    with st.container(key="jnav"):  # KVI2 R3-9: J / K press these (hidden), the same move as 다음 미처리
        st.button("J", key="jnav_next", on_click=move, args=(c.sid, ids, 1))
        st.button("K", key="jnav_prev", on_click=move, args=(c.sid, ids, -1))
    tot = n["all"] or 1
    pa, pk = n["adopt"] / tot * 100, n["keep"] / tot * 100
    p.markdown(
        f'<div class="kv-jprog kv-root"><span><i class="a"></i>{kit.esc(t("judge.p.adopt", n=n["adopt"]))}</span>'
        f'<span><i class="k"></i>{kit.esc(t("judge.p.keep", n=n["keep"]))}</span>'
        f'<span><i class="n"></i>{kit.esc(t("judge.p.pending", n=n["pending"]))}</span>'
        + (f'<span class="stg">{kit.esc(t("judge.p.staged", n=n["staged"]))}</span>' if n["staged"] else "")
        + f'<span class="bar"><b style="width:{pa:.1f}%;background:{V4["accent"]}"></b><b style="width:{pk:.1f}%;background:{V4["out"]}"></b></span></div>',
        unsafe_allow_html=True,
    )


def tree(c: nav.Ctx, rows: list[dict]) -> None:
    """The category tree (wide screens) and the same choice as a select row (narrow screens, CSS shows one of the two)."""
    cur = st.session_state.get("j_cat", "all")
    cats = categories(rows)
    st.markdown(f'<div class="kv-tree-h">{kit.esc(t("judge.tree"))}</div>', unsafe_allow_html=True)
    css = []
    for i, cat in enumerate(["all", *cats]):
        part = rows if cat == "all" else [r for r in rows if ck(r) == cat]
        done = sum(1 for r in part if kind(r) != "pending")  # saved basis (0-6)
        tot = len(part)
        lab = t("judge.f.all") if cat == "all" else cat_label(rows, cat)
        cnt = f"{done}/{tot}" if done else str(tot)
        key = f"jt_cat_{i}"
        st.button(f"{lab}", key=key, on_click=_set_cat, args=(cat,), width="stretch", help=lab if cat != "all" else None)
        dot = (
            f"background:{V4['pass']}"
            if tot and done >= tot
            else (
                f"background:{V4['chart_mark']}"
                if done
                else f"background:{V4['card']};box-shadow:inset 0 0 0 1.5px {V4['text_3']}"
            )
        )
        css.append(
            f'.st-key-{key} button::before{{content:"";flex:0 0 auto;width:7px;height:7px;border-radius:50%;margin-right:8px;{dot}}}'
            f'.st-key-{key} button::after{{content:"{cnt}";margin-left:auto;font-size:11px;color:{V4["text_3"]}}}'
        )
        if cat == cur:
            css.append(
                f".st-key-{key} button{{background:{V4['accent_bg']}!important}}.st-key-{key} button p{{color:{V4['accent_bg_text']}!important;font-weight:700!important}}"
            )
    st.markdown(
        f'<div class="kv-tree-l kv-root"><span><i class="g"></i>{kit.esc(t("judge.dot.all"))}</span><span><i class="o"></i>{kit.esc(t("judge.dot.some"))}</span>'
        f'<span><i class="n"></i>{kit.esc(t("judge.dot.none"))}</span></div><style>{"".join(css)}</style>',
        unsafe_allow_html=True,
    )


def cat_select(c: nav.Ctx, rows: list[dict]) -> None:
    opts = ["all", *categories(rows)]
    st.session_state["j_cat_sel"] = (
        st.session_state.get("j_cat", "all") if st.session_state.get("j_cat", "all") in opts else "all"
    )
    with st.container(key="jcatsel"):
        st.selectbox(
            t("judge.tree"),
            opts,
            format_func=lambda x: t("judge.f.all") if x == "all" else cat_label(rows, x),
            key="j_cat_sel",
            on_change=_cat_from_select,
            label_visibility="collapsed",
        )


# ---------------------------------------------------------------- table


def value_text(field: str, v, mn: bool = False) -> str:
    """A candidate value in the page's language: amounts by the screen unit (억원 / 백만원, KVI2 R3-4 0-8) and multiples by
    the R2 number functions, the rest as the engine formats them (spec.fmt: %, years, beta)."""
    kind = M.spec.KIND.get(field)
    if field == "rf_tenor":  # KVI2 R3-9 (item 21): 「만기 5」 -> 「5년」
        try:
            return t("unit.years", n=int(v))
        except (TypeError, ValueError):
            pass
    try:
        if kind == "mn":
            return F.amt_l(float(v) / 100, mn=mn)
        if kind == "ratio":
            return F.mult_l(float(v), d=3)
    except (TypeError, ValueError):
        pass
    return M.spec.fmt(field, v)


def ps_text(v) -> str:
    """A per share in the preview: 「0 이하」 at or below zero (11/28 rule, KVI2 R3-10 1-C 42), else the number."""
    return F.per_share_l(v)[0] if F.ok(v) and float(v) <= 0 else F.won0(v)


def cand_label(cd: dict, mn: bool = False) -> str:
    """The short name of a candidate (+ its value when the name has no number) - no recalculation (fast for every row);
    the per share after adopting it is in 적용 미리보기 once staged."""
    from app.wb.pages import assume_tab as AT

    sl = AT.short_name(cd["label"])
    if cd["field"] == "peers":  # KVI2 R3-9 (item 19): 「대덕전자 빼기 4곳」 -> 「대덕전자 제외(Peer 4곳)」
        return t("judge.peers_drop", x=sl, n=len(cd["value"]))
    val = value_text(cd["field"], cd["value"], mn)
    out = sl if re.search(r"\d", sl) or len(val) > 12 else f"{sl} {val}"
    return out


def md_label(s: str) -> str:
    """A widget label is markdown: 「~」 escaped so two of them never strike the text through (KVI2 R3-10 1-C 34)."""
    from app.wb.fmt import pp_en  # KVI2 R6-0F: 「±1%p」 -> 「±1pp」 on English screens

    return pp_en(str(s)).replace("~", r"\~")


def _is_current(c: nav.Ctx, cd: dict) -> bool:
    from app.wb.pages import summary

    return summary._is_current(c, cd)  # noqa: SLF001 - the same rule as the summary's frame


def impact_text(c: nav.Ctx, r: dict) -> str:
    imp = r.get("impact")
    if F.ok(imp):
        return F.signed(imp)
    if c.mode == "public" and r.get("candidates"):
        return t("judge.not_computed")
    return "—"


def table(c: nav.Ctx, rows: list[dict], shown: list[dict]) -> None:
    from app.wb.pages import assume_tab as AT

    stg = stage(c.sid)
    if not shown:
        st.markdown(kit.state_card("empty.judge", with_action=False), unsafe_allow_html=True)
        st.button(t("state.empty.filter.action"), key="j_clear", on_click=_clear_filters)
        return
    imax = max((abs(r["impact"]) for r in shown if F.ok(r.get("impact"))), default=0) or 1
    with st.container(key="wjtable"):
        st.markdown(
            '<div class="kv-jh kv-jh2 kv-root"><span>#</span><span>{}</span><span>{}</span><span>{}</span><span>{}</span></div>'.format(
                kit.esc(t("sum.top.col.item")),
                kit.tip_wrap(kit.esc(t("judge.col.cand")), t("judge.col.cand_tip")),
                kit.tip_wrap(kit.esc(t("sum.top.col.impact")), t("sum.top.impact_tip")),
                kit.esc(t("sum.top.col.status")),
            ),
            unsafe_allow_html=True,
        )
        by_cat = (st.session_state.get("j_sort") or "impact") == "cat"
        last = None
        for i, r in enumerate(shown, start=1):
            if by_cat and ck(r) != last:  # KVI2 R3-10 (1-C 24): a head per category when sorted by it
                last = ck(r)
                st.markdown(f'<div class="kv-jcat kv-root">{kit.esc(tx.jname(str(r["category"])))}</div>', unsafe_allow_html=True)
            _row(c, AT, i, r, imax, stg)
    small = [r["id"] for r in rows if computed(r) and kind(r) == "pending" and (r.get("rank") or 0) > 10 and r["id"] not in stg]
    a, b = st.columns([4, 2], vertical_alignment="center")
    a.markdown(
        f'<p class="kv-note">{kit.esc(t("judge.shown", n=len(shown), all=len(rows)))} · {kit.esc(t("judge.foot"))}</p>',
        unsafe_allow_html=True,
    )
    if small:
        b.button(
            t("judge.keep_small", n=len(small)),
            key="j_keepall_f",
            on_click=AT._keep_rest,  # noqa: SLF001 - the existing bulk keep (one audit line per item)
            args=(c.sid, small),
            help=t("judge.keep_small_tip"),
            width="stretch",
        )


def _row(c: nav.Ctx, AT, i: int, r: dict, imax: float, stg: dict) -> None:
    jid = r["id"]
    cands = r.get("candidates") or []
    ch = stg.get(jid) or {}
    adopted = any(AT.applied(r, cd) for cd in cands)
    state = "on" if adopted else ("sel" if ch else "off")
    with st.container(key=f"kvjrow_{state}_{jid}"):
        n_, it, cd_, im, stt = st.columns([0.45, 2.0, 4.25, 1.4, 1.3], vertical_alignment="center")  # R3-10 (1-B 24) · W2b 13
        n_.markdown(f'<span class="kv-jn">{r.get("rank") or i}</span>', unsafe_allow_html=True)
        it.markdown(
            f'<span class="kv-ji">{kit.tip_wrap(kit.esc(tx.item_cut(r["item"])), (r.get("detail") or "") + " · " + str(r["category"]))}</span>',
            unsafe_allow_html=True,
        )
        with cd_:
            if cands:
                with st.container(horizontal=True, key=f"kvcands_{jid}", gap="small"):
                    for j, cd in enumerate(cands):
                        on = AT.applied(r, cd)
                        sel = ch.get("action") == "candidate" and ch.get("candidate") == j
                        cur = not on and not sel and _is_current(c, cd)
                        st.button(
                            md_label(cand_label(cd, c.mn)),
                            help=AT._short(cd["label"]),  # noqa: SLF001
                            key=f"jc_f_{jid}_{j}" + ("_on" if on else ("_sel" if sel else ("_cur" if cur else ""))),
                            on_click=_toggle_pick,
                            args=(c.sid, jid, j),
                            width="content",
                        )
            else:
                st.markdown(f'<span class="kv-js">{kit.esc(t("judge.check_only"))}</span>', unsafe_allow_html=True)
        imp = r.get("impact")
        w = abs(imp) / imax * 100 if F.ok(imp) else 0
        col = V4["chart_mark"] if F.ok(imp) and imp >= 0 else V4["chart_neg"]
        itxt = impact_text(c, r)
        cls = "" if F.ok(imp) else " na"
        im.markdown(
            f'<div class="kv-imp{cls}"><span class="bar"><i style="width:{w:.0f}%;background:{col}"></i></span><b>{kit.esc(itxt)}</b></div>',
            unsafe_allow_html=True,
        )
        if ch:
            stx, scls = (t("judge.st.staged") if ch["action"] == "candidate" else t("judge.st.keep_staged")), "sel"
        else:
            stx, scls = t("judge.status." + STATUS_KEY.get(r["status"], "pending")), kind(r)
        stt.markdown(f'<span class="kv-js {scls}">{kit.esc(stx)}</span>', unsafe_allow_html=True)
        xkey = f"jx_{jid}"
        if st.session_state.get("judge_open") == jid:  # a row opened from another screen (요약 · 보류 → 가정·판단)
            st.session_state[xkey] = True
            st.session_state.pop("judge_open", None)
            st.session_state["j_scroll"] = (jid, int((st.session_state.get("j_scroll") or ("", 0))[1]) + 1)
        sc = st.session_state.get("j_scroll")
        if sc and sc[0] == jid:  # KVI2 R3-9: the row a move opened - the browser scrolls it to the middle once
            st.session_state.pop("j_scroll", None)
            st.markdown(f'<span class="kv-jmark" data-kv-scroll="{int(sc[1])}"></span>', unsafe_allow_html=True)
        # R3-5 0-5: the detail is drawn only while the row is open (the server knows the open state with on_change rerun);
        # 33 folded rows no longer send their candidates, inputs and buttons on every run. Same values and widgets.
        box = st.expander(t("judge.more"), key=xkey, on_change="rerun")
        if box.open or st.session_state.get(xkey):
            with box:
                detail(c, AT, r, ch)


def detail(c: nav.Ctx, AT, r: dict, ch: dict) -> None:
    """근거 · 자동 진단 대안 · 처리 기록 (left) and 판단 메모 · 기본 유지 / 되돌리기 · direct input (right)."""
    from app.wb import fields as FD

    jid = r["id"]
    a, b = st.columns([1, 1], gap="medium")
    with a:
        ev = [x for x in (r.get("detail"),) if x]
        body = "".join(f"<li>{kit.esc(x)}</li>" for x in ev) or f"<li>{kit.esc(t('judge.no_detail'))}</li>"
        alt = f'<p class="kv-note">{kit.esc(t("judge.alt", x=r["alternative"]))}</p>' if r.get("alternative") else ""
        res = r.get("resolution") or {}
        rec = (
            f'<p class="kv-note">{kit.esc(t("judge.record", v=res.get("v"), why=res.get("reason") or t("judge.no_reason")))}</p>'
            if res
            else ""
        )
        st.markdown(
            f'<div class="kv-jd kv-root"><b class="kv-ht">{kit.esc(t("judge.evidence"))}</b><ul>{body}</ul>{alt}{rec}</div>',
            unsafe_allow_html=True,
        )
    with b:
        if ck(r) == "희석증권":  # P7-U1F D-3: a check item - two ways of handling (immediate, as before)
            st.text_input(t("judge.memo"), key=f"jr_f_{jid}", placeholder=t("judge.memo_dil_ph"))
            # KVI2 R6-0F (item 3, text_fit): one wrapping row of buttons as wide as their labels (labels never break)
            x = y = st.container(horizontal=True, key=f"kvjkrow_{jid}", gap="small")
            x.button(
                t("judge.dil.keep"), key=f"jk_f_{jid}", on_click=AT._do, args=(c.sid, jid, "keep"),  # noqa: SLF001
                kwargs={"rkey": f"jr_f_{jid}"}, width="content", help=t("judge.dil.keep_tip"),
            )  # fmt: skip
            y.button(
                t("judge.dil.note"), key=f"jn_f_{jid}", on_click=AT._do, args=(c.sid, jid, "note"),  # noqa: SLF001
                kwargs={"rkey": f"jr_f_{jid}"}, width="content", help=t("judge.dil.note_tip"),
            )  # fmt: skip
            return
        st.text_input(t("judge.memo"), key=f"jr_f_{jid}", placeholder=t("judge.memo_ph"), help=t("judge.memo_tip"))
        # KVI2 R6-0F (item 3, text_fit): 「Keep as / is」 · 「Undo / selection」 broke in narrow columns - one wrapping row
        x = y = st.container(horizontal=True, key=f"kvjkrow_{jid}", gap="small")
        x.button(
            t("judge.keep"),
            key=f"jk_f_{jid}",
            on_click=_stage_keep,
            args=(c.sid, jid),
            width="content",
            disabled=ch.get("action") == "keep",
        )
        y.button(t("judge.undo"), key=f"ju_f_{jid}", on_click=_unstage, args=(c.sid, jid), type="tertiary", disabled=not ch)
        # KVI2 R6-2c3: a path-specific field is offered only where it acts (the recent-results weight not on the loss path)
        fields = [f for f in r.get("direct_fields") or [] if M.applicable(c.o, f)]
        if fields:
            # KVI2 R3-10 (1-C 11 · 72): one field -> its name as text (no one-choice select box); the Peer pick gets the
            # whole row (its chips were cut to 「S…」 in a third of it)
            wide = fields == ["peers"]
            if len(fields) > 1:  # KVI2 R3-10F (item 4): the choice gets the whole row (「정상화 영업이…」 was cut in a third)
                fld = st.selectbox(t("judge.direct_field"), fields, format_func=AT.lab, key=f"jf_f_{jid}")
                wide = wide or fld == "peers"
            # KVI2 R6-0G (item 3): the input and its 「Apply」 button in one row of their own (the button sat in a third column
            # that wrapped under the input at 1440 px); the row keeps the input stretching and the button as wide as its label
            p, q = st.container(key=f"kvjdrow_{jid}").columns([1, 5] if wide else [2, 3], vertical_alignment="bottom")
            d = q = q.container(horizontal=True, vertical_alignment="bottom", gap="small", key=f"kvjdin_{jid}")
            if len(fields) == 1:
                fld = fields[0]
                st.session_state[f"jf_f_{jid}"] = fld
                p.markdown(
                    f'<div class="kv-jfield kv-root"><span>{kit.esc(t("judge.direct_field"))}</span><b>{kit.esc(AT.lab(fld))}</b></div>',
                    unsafe_allow_html=True,
                )
            if fld == "peers":
                from app.wb import names  # KVI2 R6-0F: English screens - the DART English names (values stay Korean)

                # KVI2 R6-2b2: the PC picker offers the review candidates too, marked 「후보」 (the public picker: the peers only)
                q.multiselect(t("word.peer"), M.peer_options(c.o, c.mode), default=M.current_value(c.o, c.s, "peers"),
                              key=f"jv_f_{jid}", format_func=lambda n: t("peer.cand_tag", name=names.co(n))
                              if M.is_candidate(c.o, n) else names.co(n))
            elif fld == "premium":
                q.selectbox(t("judge.stake_band"), ["lt25", "25to50", "gt50"], key=f"jv_f_{jid}")
            elif fld == "fade_reinvest":
                q.selectbox(t("judge.rule"), list(M.spec.FADE_REINVEST), format_func=M.spec.FADE_REINVEST.get, key=f"jv_f_{jid}")
            else:
                unit = " (%)" if fld in FD.PCT_FIELDS else (t("judge.unit_mn") if fld.endswith("_mn") else "")
                q.text_input(t("judge.direct") + unit, value=FD.to_text(fld, M.current_value(c.o, c.s, fld)), key=f"jv_f_{jid}")
            d.button(
                t("judge.apply"),
                key=f"jd_f_{jid}",
                on_click=AT._do,  # noqa: SLF001 - immediate, as before
                args=(c.sid, jid, "direct"),
                kwargs={"fkey": f"jf_f_{jid}", "vkey": f"jv_f_{jid}", "rkey": f"jr_f_{jid}"},
                width="content",
                help=t("judge.apply_tip"),
            )


# ---------------------------------------------------------------- right column


def preview(c: nav.Ctx, rows: list[dict]) -> None:
    o, s = c.o, c.s
    stg = stage(c.sid)
    byid = {r["id"]: r for r in rows}
    v = M.version(s)["v"]
    r_now = M.result(o, s, c.mode)
    ps = r_now.get("per_share")
    st.markdown(
        f'<div class="kv-h kv-root"><b class="kv-ht">{kit.esc(t("judge.pv.title"))}</b><span class="kv-h-sub">{kit.esc(t("judge.pv.sub"))}</span></div>',
        unsafe_allow_html=True,
    )
    items, single = [], None
    for jid, ch in stg.items():
        r = byid.get(jid)
        if not r:
            continue
        if ch["action"] == "candidate":
            cd = (r.get("candidates") or [])[ch["candidate"]]
            pv = M.candidate_preview(o, s, c.mode, cd["field"], cd["value"])
            after, before = pv.get("after"), pv.get("before")
            dlt = after - before if F.ok(after) and F.ok(before) else None
            items.append((r["item"], cand_label(cd, c.mn), dlt, after))
            single = (after, dlt)
        else:
            items.append((r["item"], t("judge.keep"), 0.0, ps))
    big = ps_text(ps)
    delta = ""
    if len(items) == 1 and single and F.ok(single[0]):
        big = ps_text(single[0])
        d = single[1]
        colour = V4["pass"] if (d or 0) >= 0 else V4["fail"]
        delta = f'<span class="d" style="color:{colour}">{kit.esc(F.signed(d) if F.ok(d) and abs(d) >= 0.5 else t("judge.pv.nochange"))}</span>'
    arrow = f'<span class="a">→</span><span class="b">{kit.esc(big)}</span>{delta}' if items and len(items) == 1 else ""
    now = f'<span class="b">{kit.esc(F.won0(ps))}</span>' if not arrow else f'<span class="c">v{v} {kit.esc(F.won0(ps))}</span>'
    html = [f'<div class="kv-pv kv-root">{now}{arrow}</div>']
    if v >= 1:
        try:
            ps0 = M.result(o, s, c.mode, 0).get("per_share")
            html.append(f'<p class="kv-note">{kit.esc(t("judge.pv.v0", a=F.won0(ps0), v=v, b=F.won0(ps)))}</p>')
        except M.NeedInput:
            pass
    if len(items) > 1:
        html.append(f'<div class="kv-pvmulti">{kit.esc(t("judge.pv.multi"))}</div>')
    if items:
        html.append(
            '<div class="kv-pvl">'
            + "".join(
                f"<div><span>{kit.esc(str(it)[:28])} → <b>{kit.esc(lab)}</b></span><b>{kit.esc(F.signed(d) if F.ok(d) else t('judge.pv.on_save'))}</b></div>"
                for it, lab, d, _ in items
            )
            + "</div>"
        )
    else:
        html.append(f'<p class="kv-note">{kit.esc(t("judge.pv.none"))}</p>')
    st.markdown("".join(html), unsafe_allow_html=True)
    st.button(
        t("judge.save_n", n=len(stg)) if stg else t("judge.save"),
        key="j_save",
        type="primary",
        disabled=not stg,
        on_click=_save,
        args=(c.sid,),
        width="stretch",
        help=t("judge.save_tip"),
    )
    st.button(t("judge.undo_all"), key="j_unstage_all", disabled=not stg, on_click=_unstage_all, args=(c.sid,), width="stretch")


def _by_candidate(s: dict, f: str) -> str:
    """'cand' when the field's latest change adopted a judgement candidate (audit 'judgement'), else 'person' (typed or a
    revert) - KVI2 R3-10 1-C 4: an adopted candidate read 「직접 입력」."""
    for a in reversed(s.get("audit") or []):
        if a.get("field") == f:
            return "cand" if a.get("judgement") else "person"
    return "person"


def assumption_rows(c: nav.Ctx) -> list[tuple[str, str, str]]:
    """(label, value, tag) of the current assumptions: WACC from the result, then the fields; tag 'auto' | 'person'
    (changed in this session) | 'person_default' (the draft's human block)."""
    o, s = c.o, c.s
    ov = M.version(s)["overrides"]
    r = M.result(o, s, c.mode)
    out = [("WACC", F.pct_l(r.get("wacc")), "auto")]
    for f in ASSUMPTIONS:
        if not M.applicable(o, f):
            continue
        try:
            v = M.current_value(o, s, f)
        except Exception:  # noqa: BLE001 - a field without a value is left out
            continue
        if v is None:
            continue
        tag = (_by_candidate(s, f) if f in ov else ("person_default" if f in HUMAN_DEFAULT else "auto"))
        from app.wb.pages import assume_tab as AT

        out.append((AT.lab(f), value_text(f, v, c.mn), tag))
    return out


def assumptions(c: nav.Ctx) -> None:
    v = M.version(c.s)["v"]
    st.markdown(
        f'<div class="kv-h kv-root"><b class="kv-ht">{kit.esc(t("judge.as.title"))}</b><span class="kv-h-sub">v{v}</span></div>',
        unsafe_allow_html=True,
    )
    body = "".join(
        f'<div><span>{kit.esc(k)}</span><b>{kit.esc(val)}</b><i class="{tag}">{kit.esc(t("judge.tag." + tag))}</i></div>'
        for k, val, tag in assumption_rows(c)
    )
    st.markdown(
        f'<div class="kv-asl kv-root">{body}</div><p class="kv-note">{kit.esc(t("judge.as.foot"))}</p>', unsafe_allow_html=True
    )


# ---------------------------------------------------------------- page part


def render(c: nav.Ctx) -> None:
    from app.wb import components as ui

    reset_on_company(c.sid)
    rows = rows_of(c)
    head(c, rows)
    filters(c, rows)
    flash = st.session_state.pop("judge_flash", None)
    if flash:  # KVI2 R3-10 (1-C 3): a toast for a save (no band that moves the page), an error stays in the page
        st.toast(flash[1]) if flash[0] else st.error(flash[1])
    shown = visible(c, rows)
    cat_select(c, rows)
    with st.container(key="wjrow"):
        tcol, mcol, rcol = st.columns([1.05, 4.7, 1.75], gap="small")
        with tcol, ui.card("jtree"):
            tree(c, rows)
        with mcol, ui.card("judge"):
            table(c, rows, shown)
        with rcol:
            with ui.card("jpreview"):
                preview(c, rows)
            with ui.card("jassum"):
                assumptions(c)


def css() -> str:
    v, r, sz = V4, K.V4_RADIUS, K.V4_SIZE
    card = f"background: {v['card']}; border: 1px solid {v['card_line']}; border-radius: {r['card']}px; box-shadow: none; padding: 12px 14px;"
    return f"""
.st-key-wjudge, .st-key-wjudge * {{ font-variant-numeric: tabular-nums; }}
.st-key-wjudge [data-testid="stMarkdownContainer"] {{ margin-bottom: 0 !important; }}
.st-key-wjudge [class*="st-key-card_"] {{ {card} gap: 6px; }}
.kv-jsub {{ font-size: 12px; color: {v["text_2"]}; }}
.st-key-jfilters [data-testid="stButtonGroup"] button, .st-key-jsort [data-testid="stButtonGroup"] button {{ min-height: 30px; border-radius: 999px !important; padding: 0 12px; }}
.st-key-jfilters [data-testid="stButtonGroup"] {{ gap: 6px; flex-wrap: wrap; }}
.st-key-jfilters [data-testid="stButtonGroup"] button p {{ font-size: 12px; font-weight: 700; white-space: nowrap; }}
.st-key-jfilters [data-testid="stButtonGroup"] button[aria-checked="true"], .st-key-jfilters [data-testid="stButtonGroup"] button[data-selected="true"] {{
  background: {v["accent_bg"]} !important; border-color: {v["accent"]} !important; }}
.st-key-jfilters [data-testid="stButtonGroup"] button[aria-checked="true"] p, .st-key-jfilters [data-testid="stButtonGroup"] button[data-selected="true"] p {{ color: {v["accent_bg_text"]} !important; }}
.st-key-jsort [data-testid="stButtonGroup"] button p {{ font-size: 12px; }}
.kv-jprog {{ display: flex; align-items: center; justify-content: flex-end; flex-wrap: wrap; gap: 6px 12px; font-size: 12px; color: {v["text_2"]}; }}
.kv-jprog span {{ display: inline-flex; align-items: center; gap: 5px; white-space: nowrap; }}
.kv-jprog i {{ display: inline-block; width: 8px; height: 8px; border-radius: 2px; }}
.kv-jprog i.a {{ background: {v["accent"]}; }} .kv-jprog i.k {{ background: {v["out"]}; }}
.kv-jprog i.n {{ border: 1px solid {v["text_3"]}; box-sizing: border-box; }}
.kv-jprog .bar {{ width: 120px; height: 6px; border-radius: 3px; background: {v["segment_bg"]}; overflow: hidden; display: inline-flex; gap: 0; }}
.kv-jprog .bar b {{ display: block; height: 100%; }}
.st-key-wjrow > div > div[data-testid="stHorizontalBlock"] {{ align-items: stretch; }}
.st-key-wjrow > div > div > div[data-testid="stColumn"] {{ display: flex; flex-direction: column; }}
.st-key-wjrow > div > div > div[data-testid="stColumn"] > div[data-testid="stVerticalBlock"] {{ flex: 1 1 auto; }}
.st-key-wjrow > div > div > div[data-testid="stColumn"] > div > div:last-child {{ flex: 1 1 auto; display: flex; flex-direction: column; }}
.st-key-wjrow > div > div > div[data-testid="stColumn"]:nth-child(2) > div > div:last-child > [class*="st-key-card_"] {{ flex: 1 1 auto; }}
/* KVI2 R3-4 0-4 (spec 5.6): the tree and the right column follow the scroll (sticky) beside the long table instead of
   stretching into tall empty cards */
@media (min-width: 1101px) {{
  .st-key-wjrow > div > div > div[data-testid="stColumn"]:not(:nth-child(2)) > div[data-testid="stVerticalBlock"] {{
    position: sticky; top: 16px; flex: 0 0 auto; align-self: flex-start; width: 100%; }}
}}
.kv-tree-h {{ font-size: 12px; font-weight: 700; color: {v["text_2"]}; padding: 0 2px 4px; }}
.st-key-card_jtree [data-testid="stButton"] button {{ justify-content: flex-start; min-height: 30px; height: auto; padding: 4px 8px; border: none; background: transparent;
  border-radius: {r["chip"]}px; box-shadow: none; }}
.st-key-card_jtree [data-testid="stButton"] button > div {{ flex: 1 1 auto; width: auto; justify-content: flex-start; min-width: 0; }}
/* KVI2 R3-4 0-7: a long category name takes two lines (full name in the tooltip), the count stays at the right */
.st-key-card_jtree [data-testid="stButton"] button p {{ font-size: 12px; font-weight: 500; color: {v["text"]}; white-space: normal; overflow: hidden;
  text-overflow: ellipsis; text-align: left; line-height: 1.3; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; word-break: keep-all; }}
.st-key-card_jtree [data-testid="stButton"] button::after {{ flex: 0 0 auto; padding-left: 6px; }}
.st-key-card_jtree [data-testid="stButton"] button:hover {{ background: {v["bg"]}; }}
.st-key-card_jtree [data-testid="stVerticalBlock"] {{ gap: 1px; }}
.kv-tree-l {{ display: flex; flex-direction: column; gap: 3px; border-top: 1px solid {v["card_line_in"]}; padding-top: 8px; margin-top: 6px; font-size: 11px; color: {v["text_3"]}; }}
.kv-tree-l i {{ display: inline-block; width: 7px; height: 7px; border-radius: 50%; margin-right: 5px; }}
.kv-tree-l i.g {{ background: {v["pass"]}; }} .kv-tree-l i.o {{ background: {v["chart_mark"]}; }}
.kv-tree-l i.n {{ box-shadow: inset 0 0 0 1.5px {v["text_3"]}; }}
.st-key-jcatsel {{ display: none; }}
.st-key-jnav {{ display: none !important; }}
.st-key-j_next button {{ padding: 0 6px; }}
.st-key-j_next button p {{ white-space: nowrap; overflow: visible !important; text-overflow: clip !important; font-size: 13px; }}
.st-key-wjtable {{ overflow-x: auto; gap: 0 !important; }}
.st-key-wjtable > div {{ min-width: 700px; }}
.kv-jh2 {{ grid-template-columns: 0.3fr 2.1fr 4.3fr 1.4fr 1.3fr !important; min-width: 700px; }}
.st-key-wjtable [class*="st-key-kvjrow_"] {{ gap: 0 !important; padding-bottom: 2px; }}
[class*="st-key-kvjrow_sel_"] {{ border-left-color: {v["accent_hover"]}; background: {v["accent_bg"]}; }}
.kv-js.adopt {{ color: {v["accent"]}; font-weight: 700; }}
.kv-js.keep {{ color: {v["out"]}; font-weight: 700; }}
.kv-js.sel {{ color: {v["accent_hover"]}; font-weight: 700; }}
.kv-imp.na b {{ font-size: 11px; font-weight: 400; color: {v["text_3"]}; white-space: nowrap; }}
.kv-imp.na .bar {{ display: none; }}  /* KVI2 R3-4 0-7: 「공개판 미계산」 in one line (no empty bar beside it) */
[class*="st-key-jc_f_"] button {{ min-height: {sz["candidate_h"]}px !important; height: auto; padding: 3px 10px !important; border-radius: {r["chip"]}px !important;
  background: {v["card"]} !important; border: 1px solid {v["input_border"]} !important; box-shadow: none !important; }}
[class*="st-key-jc_f_"] button p {{ font-size: 12px !important; color: {v["text"]} !important; white-space: nowrap; }}
[class*="st-key-jc_f_"][class*="_on"] button, [class*="st-key-jc_f_"][class*="_cur"] button, [class*="st-key-jc_f_"][class*="_sel"] button {{
  background: {v["accent_bg"]} !important; border-color: {v["accent"]} !important; }}
[class*="st-key-jc_f_"][class*="_on"] button p, [class*="st-key-jc_f_"][class*="_cur"] button p, [class*="st-key-jc_f_"][class*="_sel"] button p {{ color: {v["accent_bg_text"]} !important; }}
[class*="st-key-jc_f_"][class*="_on"] button p, [class*="st-key-jc_f_"][class*="_sel"] button p {{ font-weight: 700 !important; }}
[class*="st-key-jx_"] details {{ border: none !important; background: transparent; }}
[class*="st-key-jx_"] summary {{ padding: 0 0 0 30px !important; min-height: 22px; }}
[class*="st-key-jx_"] summary p {{ font-size: 11px !important; color: {v["text_3"]} !important; }}
.kv-jd ul {{ margin: 4px 0; padding-left: 16px; font-size: 12px; line-height: 1.6; color: {v["chart_line"]}; }}
.kv-pv {{ display: flex; align-items: baseline; flex-wrap: wrap; gap: 8px; }}
.kv-pv .c {{ font-size: 14px; color: {v["text_3"]}; }}
.kv-pv .a {{ color: {v["text_3"]}; }}
.kv-pv .b {{ font-size: 22px; font-weight: 700; color: {v["text"]}; }}
.kv-pv .d {{ font-size: 13px; font-weight: 700; }}
.kv-pvmulti {{ font-size: 12px; color: {v["hold"]}; background: {v["hold_bg"]}; border: 1px solid {v["hold_line"]}; border-radius: {r["chip"]}px; padding: 6px 8px; line-height: 1.5; margin-top: 6px; }}
.kv-pvl {{ display: flex; flex-direction: column; gap: 5px; border-top: 1px solid {v["card_line_in"]}; padding-top: 8px; margin-top: 8px; }}
.kv-pvl div {{ display: flex; justify-content: space-between; gap: 8px; font-size: 12px; color: {v["chart_line"]}; }}
.kv-asl div {{ display: grid; grid-template-columns: 1fr auto 52px; gap: 6px; align-items: center; min-height: 26px; border-bottom: 1px solid {v["card_line_in"]}; font-size: 12px; }}
.kv-asl span {{ color: {v["text_2"]}; }}
.kv-asl b {{ text-align: right; font-weight: 700; color: {v["text"]}; }}
.kv-asl i {{ justify-self: end; font-style: normal; font-size: 11px; font-weight: 700; border-radius: {r["badge"]}px; padding: 1px 6px; background: {v["chart_bg"]}; color: {v["text_2"]}; white-space: nowrap; }}
.kv-asl i.person, .kv-asl i.person_default, .kv-asl i.cand {{ background: {v["hold_chip"]}; color: {v["hold"]}; }}
.kv-jfield {{ display: flex; flex-direction: column; gap: 4px; padding-bottom: 6px; }} .kv-jfield span {{ font-size: 12px; color: {v["text_2"]}; }} .kv-jfield b {{ font-size: 13px; font-weight: 500; color: {v["text"]}; }}
.kv-jcat {{ font-size: 12px; font-weight: 700; color: {v["text_2"]}; padding: 10px 4px 4px; border-bottom: 1px solid {v["card_line_in"]}; }}
@media (max-width: 1100px) {{
  .st-key-wjrow > div > div[data-testid="stHorizontalBlock"] {{ flex-wrap: wrap !important; }}
  .st-key-wjrow > div > div > div[data-testid="stColumn"] {{ flex: 1 1 100% !important; min-width: 100% !important; width: 100% !important; }}
  .st-key-wjrow > div > div > div[data-testid="stColumn"]:first-child {{ display: none !important; }}
  .st-key-jcatsel {{ display: block; }}
}}
""" + TABLE_FIT


# KVI2 R6-S (item 7, fixes F1 - user decision 2026-12-03: Korean too): wider than the stacked layout (> 1100) the middle card
# can be narrower than the table's 700 px floor (569 px at 1280, 669 px at 1440), so 「Impact (KRW)」 / 「주당 영향」 and
# 「Status」 / 「상태」 sat behind the box's scroll. The head and rows fit the card instead: grid tracks may shrink below their
# words (minmax 0), head words and long candidate chips wrap, the impact bar gets shorter. Phones keep the scroll box.
TABLE_FIT = """
@media (min-width: 1101px) {
  .st-key-wjtable div { min-width: 0 !important; }  /* Streamlit gives the element / layout wrappers a fit-content floor */
  .kv-jh2 { grid-template-columns: minmax(0, 0.3fr) minmax(0, 2.1fr) minmax(0, 4.3fr) minmax(0, 1.4fr) minmax(0, 1.3fr) !important; }
  .kv-jh2 > span { white-space: normal !important; overflow-wrap: break-word; }
  .st-key-wjtable [class*="st-key-jc_f_"] button p { white-space: normal !important; }
  .st-key-wjtable .kv-imp { gap: 6px; }
  .st-key-wjtable .kv-imp .bar { width: 28px; flex: 0 1 28px; }
  .st-key-wjtable .kv-imp b { min-width: 0; }
}
@media (min-width: 1101px) and (max-width: 1365px) {
  /* an opened row at 1280: the field name above, the input and 「적용」 together on the full row below (the R6-0G
     max-content input column was wider than the card); 1440 keeps the R6-0G one-row layout */
  .st-key-wjtable [class*="st-key-kvjdrow_"] [data-testid="stHorizontalBlock"]:not([class*="st-key-kvjdin_"]) { flex-wrap: wrap !important; }
  .st-key-wjtable [class*="st-key-kvjdrow_"] [data-testid="stColumn"] { flex: 1 1 100% !important; width: 100% !important; min-width: 0 !important; }
}
"""
