"""KVI2 RP1: the format of the report draft (config/rp1.yaml format F1~F7) - one place for colours, styles, tables and the
page frame, so every chapter of src/report/build.py looks the same.

    setup(doc, header)          A4 page, margins, heading styles in dark grey (not Word's blue), header text, footer page
                                number (PAGE field), a cover page without the header
    table(doc, cols, rows, ...) a report table: dark head row (repeats on a new page), horizontal rules only, number cells
                                right-aligned and never wrapped, actual-period columns shaded, result / subtotal rows
    cover_* / box / page_break  the cover parts and the shaded note box

Only python-docx and its OxmlElement are used (the public app builds the report on Linux, without Word). Nothing here
writes a number of its own: the cell texts come in already registered (src/report/build.Reg).
"""

from __future__ import annotations

from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor, Twips
from docx.text.paragraph import Paragraph

# ---------------------------------------------------------------- colours (format F5 / F6)
INK = "2F3640"  # headings, head row, dark rules
GROUP = "4A525C"  # group head row
RULE = "E3DFD8"  # horizontal rules
ACTUAL = "F6F4F0"  # actual-period columns, note box
RESULT = "FBEEE6"  # result row
NOTE = "6B6F76"  # unit / source lines
BADGE = "C0392B"  # 「자동 생성 초안 · 평가자 검토 전」

FONT = "맑은 고딕"
PAGE_W, MARGIN_L, MARGIN_R = 21.0, 2.2, 2.2
TEXT_W = PAGE_W - MARGIN_L - MARGIN_R  # 16.6 cm: no table may be wider


def _rgb(hexs: str) -> RGBColor:
    return RGBColor.from_string(hexs)


def _font(run, size=None, bold=None, color=None, italic=None) -> None:
    run.font.name = FONT
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:eastAsia"), FONT)
    if size:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color:
        run.font.color.rgb = _rgb(color)


# ---------------------------------------------------------------- page frame and styles (F6 / F7)
HEADINGS = {1: (15, 18, 8), 2: (12, 12, 5), 3: (10.5, 9, 4)}  # level: (size pt, space before, space after)


def setup(doc, header: str) -> None:
    """A4, margins, heading styles (dark grey, bold, no italic, keep with next), the header text on every page but the
    cover, a centred PAGE field in the footer (cover included)."""
    st = doc.styles
    for lvl, (size, before, after) in HEADINGS.items():
        s = st[f"Heading {lvl}"]
        s.font.name = FONT
        s.font.size = Pt(size)
        s.font.bold = True
        s.font.italic = False
        s.font.color.rgb = _rgb(INK)
        rf = s.element.get_or_add_rPr().get_or_add_rFonts()
        rf.set(qn("w:eastAsia"), FONT)
        for att in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):  # a theme font wins over the named one
            rf.attrib.pop(qn(f"w:{att}"), None)
        s.paragraph_format.space_before = Pt(before)
        s.paragraph_format.space_after = Pt(after)
        s.paragraph_format.keep_with_next = True
    for name in ("List Bullet", "List Number"):
        s = st[name]
        s.paragraph_format.space_after = Pt(2)
    st["Normal"].paragraph_format.space_after = Pt(4)
    st["Normal"].paragraph_format.line_spacing = 1.0
    for sec in doc.sections:
        sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
        sec.left_margin, sec.right_margin = Cm(MARGIN_L), Cm(MARGIN_R)
        sec.top_margin, sec.bottom_margin = Cm(2.4), Cm(2.2)
        sec.header_distance, sec.footer_distance = Cm(1.2), Cm(1.1)
        sec.different_first_page_header_footer = True  # the cover: no header line, page number only
        p = sec.header.paragraphs[0]
        p.text = header
        _font(p.runs[0], size=8, color=NOTE)
        _border(p, "bottom", RULE, 6)
        for foot in (sec.footer, sec.first_page_footer):
            fp = foot.paragraphs[0]
            fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            page_field(fp)


def page_field(paragraph) -> None:
    """A PAGE field (Word fills in the page number when it lays the document out)."""
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    r = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), "16")
    col = OxmlElement("w:color")
    col.set(qn("w:val"), NOTE)
    rpr.append(col)
    rpr.append(sz)
    r.append(rpr)
    t = OxmlElement("w:t")
    t.text = "1"
    r.append(t)
    fld.append(r)
    paragraph._p.append(fld)


def _border(paragraph, side: str, color: str, size: int) -> None:
    ppr = paragraph._p.get_or_add_pPr()
    bdr = ppr.find(qn("w:pBdr"))
    if bdr is None:
        bdr = OxmlElement("w:pBdr")
        succ = next((ch for ch in ppr if ch.tag in {qn(f"w:{t}") for t in ("shd", "tabs", "suppressAutoHyphens",
                     "kinsoku", "wordWrap", "overflowPunct", "topLinePunct", "autoSpaceDE", "autoSpaceDN", "bidi",
                     "adjustRightInd", "snapToGrid", "spacing", "ind", "contextualSpacing", "mirrorIndents",
                     "suppressOverlap", "jc", "textDirection", "textAlignment", "outlineLvl", "rPr")}), None)  # fmt: skip
        if succ is None:
            ppr.append(bdr)
        else:
            succ.addprevious(bdr)
    el = OxmlElement(f"w:{side}")
    el.set(qn("w:val"), "single")
    el.set(qn("w:sz"), str(size))
    el.set(qn("w:space"), "4")
    el.set(qn("w:color"), color)
    bdr.append(el)


def page_break(doc) -> None:
    """A page break at the end of the last body paragraph (a new empty paragraph only after a table): a break in a
    paragraph of its own becomes a blank page when the chapter before fills its page exactly (RP1 page check, BYC p4)."""
    last = doc.element.body[-1]
    if last.tag == qn("w:sectPr"):
        last = last.getprevious()
    if last is not None and last.tag == qn("w:p"):
        Paragraph(last, doc._body).add_run().add_break(WD_BREAK.PAGE)
    else:
        doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def para(doc, text: str, size=None, bold=None, color=None, align=None, before=None, after=None, style=None):
    p = doc.add_paragraph(style=style)
    if text:
        _font(p.add_run(text), size=size, bold=bold, color=color)
    if align == "right":
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    elif align == "center":
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if before is not None:
        p.paragraph_format.space_before = Pt(before)
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    return p


def bullet(doc, head: str | None, text: str, size=None):
    """A bullet 「명사구 — 문장」: the head in bold, the sentence plain (style rules)."""
    p = doc.add_paragraph(style="List Bullet")
    if head:
        _font(p.add_run(head), bold=True, size=size)
        _font(p.add_run(" — "), size=size)
    _font(p.add_run(text), size=size)
    return p


# ---------------------------------------------------------------- tables (F1 · F2 · F3 · F5)

# schema order of the property elements Word checks (an element out of order makes Word call the file damaged)
TC_ORDER = [
    "cnfStyle",
    "tcW",
    "gridSpan",
    "hMerge",
    "vMerge",
    "tcBorders",
    "shd",
    "noWrap",
    "tcMar",
    "textDirection",
    "tcFitText",
    "vAlign",
    "hideMark",
]
TR_ORDER = [
    "cnfStyle",
    "divId",
    "gridBefore",
    "gridAfter",
    "wBefore",
    "wAfter",
    "cantSplit",
    "trHeight",
    "tblHeader",
    "tblCellSpacing",
    "jc",
    "hidden",
]
TBL_ORDER = [
    "tblStyle",
    "tblpPr",
    "tblOverlap",
    "bidiVisual",
    "tblStyleRowBandSize",
    "tblStyleColBandSize",
    "tblW",
    "jc",
    "tblCellSpacing",
    "tblInd",
    "tblBorders",
    "shd",
    "tblLayout",
    "tblCellMar",
    "tblLook",
]


def _put(parent, el, order: list[str]) -> None:
    """Insert `el` into a property element in schema order, replacing an element of the same tag."""
    tag = el.tag.split("}")[1]
    for old in parent.findall(qn(f"w:{tag}")):
        parent.remove(old)
    later = {qn(f"w:{t}") for t in order[order.index(tag) + 1 :]}
    succ = next((ch for ch in parent if ch.tag in later), None)
    if succ is None:
        parent.append(el)
    else:
        succ.addprevious(el)


def _tc_pr(cell):
    return cell._tc.get_or_add_tcPr()


def shade(cell, fill: str) -> None:
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    _put(_tc_pr(cell), shd, TC_ORDER)


def _cell_borders(cell, **sides) -> None:
    """sides: top / bottom = (color, size) or None for no line."""
    pr = _tc_pr(cell)
    b = pr.find(qn("w:tcBorders"))
    if b is None:
        b = OxmlElement("w:tcBorders")
        _put(pr, b, TC_ORDER)
    for side, spec in sorted(sides.items(), key=lambda kv: ["top", "left", "bottom", "right"].index(kv[0])):
        for old in b.findall(qn(f"w:{side}")):
            b.remove(old)
        el = OxmlElement(f"w:{side}")
        if spec is None:
            el.set(qn("w:val"), "nil")
        else:
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), str(spec[1]))
            el.set(qn("w:color"), spec[0])
        b.append(el)


def _no_wrap(cell) -> None:
    _put(_tc_pr(cell), OxmlElement("w:noWrap"), TC_ORDER)


def _table_borders(tbl, inner: bool = True) -> None:
    """Horizontal rules only (F5): top / bottom / inside-horizontal, no vertical lines."""
    pr = tbl._tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{side}")
        if side in ("left", "right", "insideV") or (side == "insideH" and not inner):
            el.set(qn("w:val"), "nil")
        else:
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), "4")
            el.set(qn("w:color"), RULE)
        b.append(el)
    _put(pr, b, TBL_ORDER)


def _no_borders(tbl) -> None:
    b = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "nil")
        b.append(el)
    _put(tbl._tbl.tblPr, b, TBL_ORDER)


def _cell_margins(tbl, side_cm: float = 0.12) -> None:
    pr = tbl._tbl.tblPr
    m = OxmlElement("w:tblCellMar")
    for side, w in (("top", 0.04), ("left", side_cm), ("bottom", 0.04), ("right", side_cm)):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:w"), str(int(w * 567)))
        el.set(qn("w:type"), "dxa")
        m.append(el)
    _put(pr, m, TBL_ORDER)


def _fixed_widths(tbl, widths: list[float]) -> None:
    """Fixed layout with the given column widths in cm (sum <= TEXT_W, so no table passes the right margin)."""
    tbl.autofit = False
    pr = tbl._tbl.tblPr
    lay = OxmlElement("w:tblLayout")
    lay.set(qn("w:type"), "fixed")
    _put(pr, lay, TBL_ORDER)
    tw = pr.find(qn("w:tblW"))
    if tw is None:
        tw = OxmlElement("w:tblW")
        _put(pr, tw, TBL_ORDER)
    # KVI2 W2a item 18: grid, cell and table widths from the same twips (Cm() rounds through EMU and gave a cell 1 twip off
    # its grid column - 7143 vs 7144 - which Word draws as a white line through the dark head row)
    tws = [int(round(w * 567)) for w in widths]
    # a centred table whose width leaves an odd number of twips in the text width sits half a twip off, and Word draws a
    # white line at a column edge of the dark head row (mid18b: 8505 / 9412) -> at most the text width, even remainder
    text_tw = Cm(PAGE_W).twips - Cm(MARGIN_L).twips - Cm(MARGIN_R).twips
    over = max(sum(tws) - text_tw, 0)
    tws[-1] -= over + (text_tw - sum(tws) + over) % 2
    tw.set(qn("w:w"), str(sum(tws)))
    tw.set(qn("w:type"), "dxa")
    grid = tbl._tbl.tblGrid
    for gc, t in zip(grid.findall(qn("w:gridCol")), tws):
        gc.set(qn("w:w"), str(t))
    for row in tbl.rows:
        for c, t in zip(row.cells, tws):
            c.width = Twips(t)


def repeat_head(row) -> None:
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    _put(row._tr.get_or_add_trPr(), el, TR_ORDER)


def _cant_split(row) -> None:
    _put(row._tr.get_or_add_trPr(), OxmlElement("w:cantSplit"), TR_ORDER)


def _write(cell, text: str, align: str, size: float, bold: bool = False, color: str | None = None) -> None:
    """One cell: the text (line breaks kept), the alignment, vertically centred (F1)."""
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
    lines = str(text).split("\n")
    p = cell.paragraphs[0]
    for k, line in enumerate(lines):
        if k:
            p = cell.add_paragraph()
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        p.alignment = {"r": WD_ALIGN_PARAGRAPH.RIGHT, "c": WD_ALIGN_PARAGRAPH.CENTER}.get(align, WD_ALIGN_PARAGRAPH.LEFT)
        if line:
            _font(p.add_run(line), size=size, bold=bold, color=color)


class Row(list):
    """A table row with a role: None (plain), 'sub' (subtotal: name and numbers bold), 'result' (shaded, dark rules above
    and below, bold), 'indent' (a child row: the name indented), 'muted' (a (참고) row in grey). `hi` = column indexes of
    cells to highlight (the base value of a sensitivity table)."""

    def __init__(self, cells, role: str | None = None, hi=()):
        super().__init__(cells)
        self.role = role
        self.hi = set(hi)


def table(doc, cols, rows, widths=None, group=None, actual=(), size: float = 8.5, note_cols=(), pad: float = 0.12):
    """A report table.
    cols: [(head, kind)] with kind 'n' (number: right, no wrap) or 't' (text: left) or 'c' (centred);
    rows: lists or Row objects (texts already registered);
    widths: column widths in cm (default: text columns share what the number columns leave);
    group: [(label, span)] a group head row above the head row (e.g. 실적 | 추정 | 수렴 구간);
    actual: column indexes shaded as actual periods; note_cols: text columns never bolded (notes)."""
    kinds = [k for _, k in cols]
    n = len(cols)
    if widths is None:
        num_w = 2.0
        nt = sum(1 for k in kinds if k != "n") or 1
        rest = max(TEXT_W - num_w * (n - nt), 3.0)
        widths = [num_w if k == "n" else rest / nt for k in kinds]
    scale = min(1.0, TEXT_W / sum(widths))
    widths = [w * scale for w in widths]
    head_rows = 2 if group else 1
    keep_prev(doc)
    t = doc.add_table(rows=head_rows, cols=n)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    _table_borders(t)
    _cell_margins(t, pad)  # pad: left / right cell margin in cm (the many-column forecast table uses less)
    if group:
        j = 0
        for label, span in group:
            c = t.rows[0].cells[j]
            if span > 1:
                c = c.merge(t.rows[0].cells[j + span - 1])
            _write(c, label, "c", size, bold=True, color="FFFFFF")
            shade(c, GROUP)
            # KVI2 W2a item 18: no side rules on dark head cells - Word stops a cell's shading short of a side rule, which left
            # a 1 px light seam (RP1F item 9's head-colour side rules); without them the shaded cells meet (seams 15 -> 0)
            _cell_borders(c, left=None, right=None)
            j += span
        repeat_head(t.rows[0])
    hr = t.rows[head_rows - 1]
    for j, (h, k) in enumerate(cols):
        _write(hr.cells[j], h, "r" if k == "n" else ("c" if k == "c" else "l"), size, bold=True, color="FFFFFF")
        shade(hr.cells[j], INK)
        _cell_borders(hr.cells[j], left=None, right=None)  # KVI2 W2a item 18: no side rules on head cells (no seam)
    repeat_head(hr)
    for r in rows:
        role = getattr(r, "role", None)
        hi = getattr(r, "hi", set())
        cells = t.add_row().cells
        for j, v in enumerate(r):
            k = kinds[j]
            txt = "" if v is None else str(v)
            if role == "indent" and j == 0:
                txt = "    " + txt
            bold = role in ("sub", "result") and j not in note_cols or j in hi
            color = NOTE if role == "muted" else None
            _write(cells[j], txt, "r" if k == "n" else ("c" if k == "c" else "l"), size, bold=bold, color=color)
            if k == "n":
                _no_wrap(cells[j])
            if role == "result":
                shade(cells[j], RESULT)
            elif j in actual:
                shade(cells[j], ACTUAL)
            if j in hi:
                shade(cells[j], RESULT)
                _cell_borders(cells[j], top=(INK, 6), bottom=(INK, 6), left=(INK, 6), right=(INK, 6))
            if role == "result":
                _cell_borders(cells[j], top=(INK, 8), bottom=(INK, 8))
        _cant_split(t.rows[-1])
    _keep_rows(t, head_rows)
    _fixed_widths(t, widths)
    return t


# a table up to this many rows (head rows included, Word's row count) stays on one page (a longer one breaks, its head row
# repeats). KVI2 W2a item 18: 12 -> 15 (Ⅵ-8 주식가치 table: its last row 「1주당 가치」 went to the next page)
KEEP_ROWS = 15


def keep_prev(doc) -> None:
    """The paragraph right before a new table (its unit line, small heading or lead sentence) stays with the table."""
    kids = [el for el in doc.element.body if el.tag != qn("w:sectPr")]
    if kids and kids[-1].tag == qn("w:p"):
        Paragraph(kids[-1], doc).paragraph_format.keep_with_next = True


def _keep_rows(t, head_rows: int) -> None:
    """Head rows stay with the first body row, a short table stays whole and the last row stays with the source line
    (RP1 page check: no head row alone at the foot of a page, no two-row table or lone source line over a page break)."""
    rows = list(t.rows)
    # the last row too, so the source line under the table stays with it
    keep = rows if len(rows) <= KEEP_ROWS else rows[:head_rows] + rows[-1:]
    for row in keep:
        for c in row.cells:
            for p in c.paragraphs:
                p.paragraph_format.keep_with_next = True


def kv_table(doc, rows, widths=(4.2, 12.4), size: float = 9):
    """A two-column fact table without a head row (cover facts, 일반 사항): label left in grey, value left."""
    keep_prev(doc)
    t = doc.add_table(rows=0, cols=2)
    _table_borders(t)
    _cell_margins(t)
    for lab, val in rows:
        cells = t.add_row().cells
        _write(cells[0], lab, "l", size, color=NOTE)
        _write(cells[1], val, "l", size)
        _cant_split(t.rows[-1])
    _keep_rows(t, 0)
    _fixed_widths(t, list(widths))
    return t


def box(doc, text_runs, fill: str = ACTUAL, size: float = 8.5, width: float = TEXT_W):
    """A shaded one-cell note box; text_runs = [(text, bold)]."""
    t = doc.add_table(rows=1, cols=1)
    _no_borders(t)
    c = t.rows[0].cells[0]
    shade(c, fill)
    p = c.paragraphs[0]
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(4)
    for text, bold in text_runs:
        _font(p.add_run(text), size=size, bold=bold)
    _cell_margins(t, 0.3)
    _fixed_widths(t, [width])
    return t


def badge(doc, text: str):
    """The cover mark 「자동 생성 초안 · 평가자 검토 전」: red text in a thin red frame."""
    t = doc.add_table(rows=1, cols=1)
    c = t.rows[0].cells[0]
    _write(c, text, "l", 8, color=BADGE)
    _cell_borders(c, top=(BADGE, 6), bottom=(BADGE, 6), left=(BADGE, 6), right=(BADGE, 6))
    _cell_margins(t, 0.15)
    _fixed_widths(t, [4.6])
    return t


def bar(doc, width: float = 2.8):
    """The short dark bar under the cover title."""
    t = doc.add_table(rows=1, cols=1)
    c = t.rows[0].cells[0]
    shade(c, INK)
    _write(c, "", "l", 2)
    h = OxmlElement("w:trHeight")
    h.set(qn("w:val"), str(int(0.22 * 567)))
    h.set(qn("w:hRule"), "exact")
    _put(t.rows[0]._tr.get_or_add_trPr(), h, TR_ORDER)
    _fixed_widths(t, [width])
    return t


# ---------------------------------------------------------------- cover, contents and summary blocks (mock-up pages 1~3)
def cover_title(doc, company: str, title_lines: list[str]) -> None:
    """The cover: company line in grey, the title in large bold type (one paragraph per line)."""
    para(doc, company, size=11, color=NOTE, before=10, after=4)
    for k, line in enumerate(title_lines):
        p = para(doc, line, size=26, bold=True, color=INK, after=0 if k < len(title_lines) - 1 else 14)
        p.paragraph_format.line_spacing = 1.0


def spacer(doc, n: int, size: float = 10) -> None:
    """n empty paragraphs (the cover's notice sits low on the page)."""
    for _ in range(n):
        para(doc, "", size=size, after=0)


def toc(doc, entries: list[tuple[str, str, str]]) -> None:
    """The table of contents without page numbers: (number, chapter title, section line) per chapter; the section line
    (「1. … · 2. …」) in small grey type under the title."""
    t = doc.add_table(rows=0, cols=2)
    _no_borders(t)
    _cell_margins(t, 0.05)
    for no, title, sections in entries:
        cells = t.add_row().cells
        _write(cells[0], no, "l", 10.5, bold=True, color=INK)
        _write(cells[1], title, "l", 10.5, color=INK)
        cells[0].vertical_alignment = cells[1].vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
        for c in cells:
            c.paragraphs[0].paragraph_format.space_before = Pt(5)
        if sections:
            p = cells[1].add_paragraph()
            p.paragraph_format.space_after = Pt(2)
            _font(p.add_run(sections), size=8.5, color=NOTE)
        _cant_split(t.rows[-1])
    _fixed_widths(t, [1.8, TEXT_W - 1.8])


def headline(doc, label: str, big: str, right_top: str, right_sub: str, big_sub: str = "") -> None:
    """Ⅰ's large per-share figure (left) and its range (right), no borders. KVI2 RP1F: big_sub = a small line right under
    the large figure (a held company: 「계산값 … · 자동 결과 보류(사유: …)」)."""
    t = doc.add_table(rows=1, cols=2)
    _no_borders(t)
    _cell_margins(t, 0.0)
    left, right = t.rows[0].cells
    _write(left, label, "l", 8, color=NOTE)
    p = left.add_paragraph()
    _font(p.add_run(big), size=24, bold=True, color=INK)
    if big_sub:
        p = left.add_paragraph()
        _font(p.add_run(big_sub), size=8, bold=True, color=INK)
    _write(right, right_top, "l", 10.5, color=INK)
    p = right.add_paragraph()
    _font(p.add_run(right_sub), size=8, color=NOTE)
    left.vertical_alignment = right.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
    _fixed_widths(t, [6.6, TEXT_W - 6.6])


def kpi(doc, items: list[tuple[str, str, str]]) -> None:
    """The row of key figures under Ⅰ's headline: (label, value, sub-label) per cell, dark rules above and below."""
    t = doc.add_table(rows=1, cols=len(items))
    _no_borders(t)
    _cell_margins(t, 0.12)
    for c, (lab, val, sub) in zip(t.rows[0].cells, items):
        _write(c, lab, "l", 7, color=NOTE)
        p = c.add_paragraph()
        p.paragraph_format.space_before = Pt(3)
        _font(p.add_run(val), size=13, bold=True, color=INK)
        p = c.add_paragraph()
        p.paragraph_format.space_before = Pt(3)
        _font(p.add_run(sub), size=7.5, color=NOTE)
        _cell_borders(c, top=(INK, 12), bottom=(INK, 12), right=(RULE, 4))
    _fixed_widths(t, [TEXT_W / len(items)] * len(items))


def human_box(doc, head: str, lines: list[str], size: float = 9) -> None:
    """A person-written box (별첨 4): a light frame, the head line in bold, the guide line, then room to write. The cell
    text stays 「head\nguide\n\n」 (src/report/check.human_boxes reads two non-empty lines)."""
    keep_prev(doc)  # the 「별첨 4-①」 label stays with its box
    t = doc.add_table(rows=1, cols=1)
    _cant_split(t.rows[0])  # a box is never split over two pages
    c = t.rows[0].cells[0]
    shade(c, ACTUAL)
    _cell_borders(c, top=(RULE, 6), bottom=(RULE, 6), left=(RULE, 6), right=(RULE, 6))
    _write(c, head, "l", size, bold=True, color=INK)
    for line in lines:
        p = c.add_paragraph()
        p.paragraph_format.space_before = Pt(2)
        if line:
            _font(p.add_run(line), size=size)
    c.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
    _cell_margins(t, 0.25)
    _fixed_widths(t, [TEXT_W])
