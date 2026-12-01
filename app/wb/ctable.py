"""Company table of the home screen, A안 = st.dataframe with row selection (KVI2 R2, config/r2.yaml R2-3; spec 5.3).

    order(rows, sort)                    rows in one of SORTS: 'name' (default, KVI2 R3-9), 'ps_desc', 'ps_asc'
    frame(rows, lang)                    -> (DataFrame shown, DataFrame of details) in the spec's column order
    render(rows, total, key, lang, ...)  -> the code of the company whose name or 「열기 ›」 cell was clicked (or None):
                                            the sort control, the table, 'N / 190곳 표시' and the clicked row's detail line

KVI2 R3-9 (config/r3_9.yaml items 8 · 32 · 30 · 34 · 51): the table has no row checkbox any more - a click on the company
name or on 「열기 ›」 opens it (cell selection; a click elsewhere only marks the cell), a small 표시 column says ★ and
「작업 중」 (a session exists in this browser), held companies show 「—」 instead of a per-share number (the number and its
breakdown are on the company's own screen) and, like excluded ones, sit at the bottom of the per-share orders.

rows: dicts {name, code, market ('KOSPI'|'KOSDAQ'), path ('general'|'sotp'|'loss'|'nci'), status ('pass'|'hold'|'out'
|'fail'), ps (DCF per share in 원 or None), ps_reason (why <= 0), need_price (SOTP: the value needs the price), check
(the short reason or the first judgement), fav (★), working (a session exists)}.

Rules of the spec kept here (tests/test_r2.py, browser check scripts/audit/r2_table_sort.py):
- values <= 0 show '0 이하' and stay at the bottom whatever the sort direction (decided 2026-11-28). The browser's own
  header sort cannot keep that rule (Streamlit 1.66 compares an empty cell like 0, so it moves to the top when
  ascending), so the table turns it off - selection_mode has a column mode, and Streamlit disables column sorting when
  column selection is on - and the sort control above the table orders the rows in Python. The DCF column is therefore
  right-aligned text ('53,817', '0 이하', '주가 입력 필요', '' for excluded), never Streamlit's 'None'.
- after the positive values come SOTP rows (the value needs the prices), then values <= 0, then excluded rows; the same
  in both DCF directions
- no exact market multiple next to the DCF value (the close price could be worked back): the table has no multiple column
- the company column is pinned (narrow screens scroll the rest sideways), the header stays while the body scrolls
- Streamlit 1.66 st.dataframe has no per-cell tooltip: '0 이하' and a long '확인할 것' explain themselves by the column
  header help and the selected row's detail line (the HTML parts keep the real tooltip)
- only the DCF cell is bold (pass) / grey (hold), the 상태 cell has its state colour (Styler CSS, KVI2 R3-2)
- fill=True: every row is in the grid and CSS caps its height at the viewport's end (the page has no empty space
  below the table, spec 5.6; the grid scrolls inside with the header fixed)
"""

from __future__ import annotations

import html
import math

import pandas as pd

from app.wb import fmt
from app.wb import tokens as K
from app.wb.i18n import t

COLS = ["company", "open", "code", "market", "path", "status", "ps", "check"]
# KVI2 R3-10 (1-B 17, section 3): ★ / 「작업 중」 ride in the name cell (the 표시 column was almost empty); English screens
# get the DART English name right after 「열기 ›」


def cols_for(lang: str | None = None) -> list[str]:
    from app.wb.i18n import lang as _cur

    return COLS[:2] + ["en"] + COLS[2:] if (lang or _cur()) == "en" else list(COLS)
SORTS = ("name", "ps_desc", "ps_asc")  # KVI2 R3-9 (item 30): by name first - per-share values of different share counts
OPEN_COLS = ("company", "open")  # a click on one of these cells opens the company
ROW_H = K.V4_SIZE["row_h"]
HEAD_H = K.V4_SIZE["head_h"]


def _num(v) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _group(r: dict) -> int:
    """0 = a positive DCF value, 1 = SOTP (price needed), 2 = value <= 0 or missing, 3 = held (no number in the list,
    KVI2 R3-9), 4 = excluded (or, PC, no draft yet)."""
    if r.get("status") in ("out", "nodraft"):
        return 4
    if r.get("status") == "hold":
        return 3
    if r.get("need_price"):
        return 1
    x = _num(r.get("ps"))
    return 0 if x is not None and x > 0 else 2


def order(rows: list[dict], sort: str = "ps_desc") -> list[dict]:
    """Rows in the chosen order. DCF orders: positive values high-to-low ('ps_desc') or low-to-high ('ps_asc'), then SOTP,
    then values <= 0 (by value, high to low), then held, then excluded - in both directions. 'name': by company name."""
    if sort not in SORTS:
        raise ValueError(sort)
    if sort == "name":  # KVI2 R6-0F: English screens sort by the English name they show
        from app.wb import names

        return sorted(rows, key=lambda r: names.co(str(r.get("name", "")), r.get("code")).lower())
    sign = -1 if sort == "ps_desc" else 1

    def k(r):
        g = _group(r)
        x = _num(r.get("ps"))
        if g == 0:
            return (0, sign * x)
        if g == 2:
            return (2, -(x if x is not None else -math.inf))
        return (g, str(r.get("name", "")))  # KVI2 R3-10 (1-C 94): rows without a value in name order (was code order)

    return sorted(rows, key=k)


def ps_cell(r: dict, lang: str | None = None) -> tuple[str, str]:
    """(text shown, detail for the selection line) of one DCF per-share cell."""
    g = _group(r)
    if g == 4:
        return "", ""
    if g == 3:  # KVI2 R3-9 (item 51, user decision): a held company shows no number in the list - its reason instead
        return t("num.na", lang), t("home.ps_hold", lang)
    if g == 1:
        return t("num.need_price", lang), t("num.need_price", lang)
    x = _num(r.get("ps"))
    if x is None:
        return t("num.na", lang), ""
    if x <= 0:
        return fmt.per_share_l(x, lang, reason=r.get("ps_reason") or t("num.nonpos_reason", lang))
    return fmt.won_l(x, lang, unit=False), ""


def _cur_lang() -> str:
    from app.wb.i18n import lang as _cur

    return _cur()


def _shown(m) -> str:
    from app.wb import names

    return names.co(m["name"], m["code"])


def frame(rows: list[dict], lang: str | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    from app.wb import suggest

    cols = cols_for(lang)
    lab = {c: t(f"home.col.{c}", lang) for c in cols}
    data, det = [], []
    for r in rows:
        txt, detail = ps_cell(r, lang)
        st_ = r.get("status", "out")
        mk = mark(r, lang)
        data.append(
            {
                # KVI2 R6-0F (prompt section 2): English screens - the DART English name in the company column and the
                # Korean name in the next one (search still finds both)
                lab["company"]: fit_px((  # KVI2 R6-0G: a long English name ends with 「…」 (the canvas cuts it without one)
                    (suggest.english(r.get("code", "")) or str(r.get("name", ""))) if "en" in lab else str(r.get("name", ""))
                ) + (f"  {mk}" if mk else ""), COL_W.get(lang or _cur_lang(), {}).get("company")),
                lab["open"]: t("home.open_out" if st_ == "out" else "home.open", lang),
                **({lab["en"]: str(r.get("name", ""))} if "en" in lab else {}),
                lab["code"]: r.get("code", ""),
                lab["market"]: r.get("market", ""),
                lab["path"]: t(f"path.{r['path']}", lang) if r.get("path") else "",
                lab["status"]: t(f"status.{st_}", lang),
                lab["ps"]: txt,
                lab["check"]: fit_px(r.get("check", "") or "", COL_W.get(lang or _cur_lang(), {}).get("check")),
            }
        )
        det.append(
            {
                "code": r.get("code", ""),
                "name": r.get("name", ""),
                "status": st_,
                "ps_text": txt,
                "ps_detail": detail,
                "check": r.get("check", "") or "",
            }
        )
    return pd.DataFrame(data, columns=[lab[c] for c in cols]), pd.DataFrame(det)


def mark(r: dict, lang: str | None = None) -> str:
    """The small 표시 cell: ★ (favourite) and 「작업 중」 (a session of this company exists in this browser)."""
    return " · ".join(x for x in ("★" if r.get("fav") else "", t("home.working", lang) if r.get("working") else "") if x)


STATUS_COLOUR = {"pass": "pass", "hold": "hold", "out": "out", "fail": "fail"}  # V4 token per status (spec 1.1)


def cell_styles(status: str, ncols: int, ps_col: int, st_col: int) -> list[str]:
    """CSS of one row's cells (KVI2 R3-2 step 0, Cowork preview check): only the DCF cell is bold (pass) or grey (hold) -
    the other cells keep the normal weight and colour - and the 상태 cell has its state colour (pass green, hold dark
    yellow, out grey). The word in the 상태 cell still says the state (never colour alone)."""
    out = [f"color: {K.V4['text']}"] + [""] * (ncols - 1)  # KVI2 R3-10 (1-B 17): the name in the body colour (not grey)
    if status == "pass":
        out[ps_col] = f"font-weight: {K.V4_TYPE['card_title'][1]}"
    elif status == "hold":
        out[ps_col] = f"color: {K.V4['text_3']}"
    tok = STATUS_COLOUR.get(status)
    if tok:
        out[st_col] = f"color: {K.V4[tok]}"
    return out


def styled(df: pd.DataFrame, meta: pd.DataFrame):
    """Styler: the DCF cell bold (pass) / grey (hold), the 상태 cell in its state colour (cell_styles)."""
    status = list(meta["status"])
    pos = {idx: n for n, idx in enumerate(df.index)}
    cols = list(df.columns)
    ps_col, st_col = cols.index(t("home.col.ps")), cols.index(t("home.col.status"))

    def _row(r):
        return cell_styles(status[pos[r.name]], len(r), ps_col, st_col)

    return df.style.apply(_row, axis=1)


# KVI2 R3-9 (item 18): column widths in px per language - measured with the grid's font (scripts/audit/text_fit.py grid):
# 「종목코드」 and 「평가 경로」 headers were cut at Streamlit's 'small' (75 px); English words are longer
COL_W = {
    "ko": {"open": 64, "code": 86, "market": 75, "path": 94, "status": 75, "ps": 130},
    # KVI2 R6-0F: the third English column holds the Korean name now (126 px needed); the pinned company column keeps 226 px
    # for the 390 px screen - 9 of the 190 English names end with the grid's 「…」 (their Korean name stands beside them)
    # KVI2 R6-0G (item 6): every English column at its measured need so 「To check」 keeps 176 px inside the table (1440 minus the menu and margins) of
    # a 1440 px window (it ran off the table's right edge); its text is cut to the width with 「…」 (fit_px) and a click on
    # the cell shows the whole sentence above the table
    "en": {"company": 226, "open": 72, "en": 128, "code": 72, "market": 82, "path": 122, "status": 76, "ps": 164, "check": 176},
}
FONT = None  # the grid font (Pretendard 13 px) for fit_px, loaded once


def fit_px(s: str, px: int | None) -> str:
    """A text cut to `px` pixels of the grid font (13 px, cell padding left out) with 「…」 - the canvas table clips a long
    cell without an ellipsis. No width (a 'large' column) -> the text as it is."""
    global FONT
    if not px or not s:
        return s
    avail = px - 16
    try:
        if FONT is None:
            from pathlib import Path

            from PIL import ImageFont

            FONT = ImageFont.truetype(str(Path(__file__).resolve().parents[1] / "static" / "Pretendard-Regular.subset.ttf"), 13)
        width = FONT.getlength
    except Exception:  # noqa: BLE001 - no font: about 7 px a character
        def width(x):
            return 7.0 * len(x)
    if width(s) <= avail:
        return s
    while s and width(s.rstrip() + "…") > avail:
        s = s[:-1]
    return s.rstrip() + "…"


def column_config(lang: str | None = None) -> dict:
    import streamlit as st

    from app.wb.i18n import lang as _cur

    c = {k: t(f"home.col.{k}", lang) for k in cols_for(lang)}
    w = COL_W.get(lang or _cur(), COL_W["ko"])
    return {
        c["company"]: st.column_config.TextColumn(c["company"], pinned=True, width=w.get("company", "medium"),  # R3-10: EN name + 「★ · In progress」 fits
            help=t("home.col.company_tip", lang)),
        c["open"]: st.column_config.TextColumn(c["open"], pinned=True, width=w["open"], help=t("home.col.open_tip", lang)),
        **({c["en"]: st.column_config.TextColumn(c["en"], width=w["en"], help=t("home.col.en_tip", lang))} if "en" in c else {}),
        c["code"]: st.column_config.TextColumn(c["code"], width=w["code"]),
        c["market"]: st.column_config.TextColumn(c["market"], width=w["market"]),
        c["path"]: st.column_config.TextColumn(c["path"], help=t("home.col.path_tip", lang), width=w["path"]),
        c["status"]: st.column_config.TextColumn(c["status"], help=t("home.col.status_tip", lang), width=w["status"]),
        c["ps"]: st.column_config.TextColumn(c["ps"], help=t("home.col.ps_tip", lang), width=w["ps"], alignment="right"),
        c["check"]: st.column_config.TextColumn(c["check"], help=t("home.col.check_tip", lang), width=w.get("check", "large")),
    }


def render(
    rows: list[dict],
    total: int,
    key: str,
    lang: str | None = None,
    max_rows: int = 12,
    sort: str | None = None,
    detail: bool = True,
    fill: bool = False,
) -> str | None:
    """Draw the sort control (unless the page passes `sort` - the home draws it in its filter row, KVI2 R3-1), the table,
    the count line and (detail=True) the selected row's detail. Returns the selected code."""
    import streamlit as st

    from app.wb import kit

    if sort is None:
        labels = {s: t(f"home.sort.{s}", lang) for s in SORTS}
        pick = kit.segment(list(labels.values()), f"sort_{key}", default=labels["name"], label=t("home.sort.label", lang))
        sort = next((s for s, lb in labels.items() if lb == pick), "name")
    rows = order(rows, sort)
    df, meta = frame(rows, lang)
    h = HEAD_H + ROW_H * max(1, min(len(df), FILL_MAX if fill else max_rows)) + 3
    # KVI2 R6-0H (item 2): the line that answers a cell click (the whole 「확인할 것」 sentence, the selected row) goes
    # ABOVE the table - drawn below a full-height table it was off screen; the slot is made first, filled after the click
    top = st.empty()
    # the slot keeps one line's height before any click, so the first click does not push the table down under the
    # pointer (the independent check saw a 20 px jump: the next click at the same spot hit half a row lower)
    top.markdown('<div class="kv-check-h kv-check-top kv-check-idle" aria-hidden="true">&nbsp;</div>', unsafe_allow_html=True)
    box = st.container(key="kvtablefill") if fill else st.container()
    with box:
        ev = _grid(df, meta, lang, h, key, sort)
    if list(getattr(getattr(ev, "selection", None), "columns", []) or []):  # KVI2 R3-10 (1-C 29): a header click selects
        st.session_state["home_n"] = st.session_state.get("home_n", 0) + 1  # nothing - a new table widget drops it
        st.rerun()
    st.markdown(f'<div class="kv-check-h">{t("home.count", lang, n=len(df), total=total)}</div>', unsafe_allow_html=True)
    row = clicked_row(ev, {t(f"home.col.{k}", lang) for k in OPEN_COLS})
    ck = clicked_row(ev, {t("home.col.check", lang)})
    if row is None and ck is not None and meta.iloc[ck]["check"]:  # KVI2 R6-0G (item 6): the whole 「확인할 것」 sentence
        m = meta.iloc[ck]
        top.markdown(
            f'<div class="kv-check-h kv-check-top" role="status">{html.escape(t("home.check_full", lang, name=_shown(m), x=m["check"]))}</div>',
            unsafe_allow_html=True,
        )
        return None
    if row is None:
        return None
    m = meta.iloc[row]
    if not detail:
        return m["code"]
    detail = " · ".join(x for x in (m["ps_detail"], m["check"]) if x)
    top.markdown(
        f'<div class="kv-check-h kv-check-top" role="status">{html.escape(t("home.selected", lang, name=_shown(m), code=m["code"], detail=detail))}</div>',
        unsafe_allow_html=True,
    )
    return m["code"]


def clicked_row(ev, open_labels: set[str]) -> int | None:
    """The row of a clicked company-name or 「열기 ›」 cell (Streamlit cell selection: [(row position, column name)]); a
    click on any other cell opens nothing."""
    cells = list(getattr(getattr(ev, "selection", None), "cells", []) or [])
    for c in cells:
        try:
            r, col = c[0], c[1]
        except (TypeError, IndexError, KeyError):
            continue
        if col in open_labels:
            return int(r)
    return None


FILL_MAX = 400  # rows drawn into the grid when it fills the screen (the public list has 190)


def _grid(df, meta, lang, h, key, sort):
    import streamlit as st

    return st.dataframe(
        styled(df, meta),
        column_config=column_config(lang),
        hide_index=True,
        height=h,
        row_height=ROW_H,
        on_select="rerun",
        # KVI2 R3-9: a cell click (no row checkbox); a column mode still turns off the browser's header sort
        selection_mode=["single-cell", "single-column"],
        key=f"kvtable_{key}_{sort}",
        width="stretch",
    )
