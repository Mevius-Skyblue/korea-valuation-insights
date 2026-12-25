"""Valuation report draft (Word) for one company, filled only from the generated Excel model (cached values).

Run:  python -m src.report.build config/valuation_rf.yaml     -> outputs/report/<name>_report_draft.docx (git-ignored)
      (run python -m src.excel.build <config> first; the report reads that .xlsx)

KVI2 RP1 (config/rp1.yaml): the table of contents and the format of the disclosed external valuation opinions -
    표지 · 목차 · Ⅰ 평가결과 요약 · Ⅱ 평가의 개요 · Ⅲ 정보의 원천 · Ⅳ 평가대상회사의 개요 · Ⅴ 평가방법 ·
    Ⅵ 수익가치의 산정(현금흐름할인법) · Ⅶ 상대가치에 의한 검토 · Ⅷ 민감도 분석 · Ⅸ 종합의견 · Ⅹ 평가의 한계 · 별첨 1~4
The chapters are written by src/report/chapters.py, the look (tables, headings, page frame) by src/report/docfmt.py.

Every number goes through Reg.num(value, fmt, excel address) or Reg.lit(text) so a test can check that each number
in the document is an Excel cell value (formatted the same way) or a registered literal (dates, codes, headings).
Header on every page; no investment-judgement wording (FORBIDDEN, tested).
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

from src import yamlio
from src.collect.core import ROOT
from src.report import docfmt
from src.report.wording import date_ko, period_kind, period_ko, report_plain, report_terms
from src.report.xlsx import Model

HEADER = "주식가치 평가보고서 (자동 생성 초안) — 투자 권유 아님"
HUMAN = "[평가자 작성란]"  # KVI2 W2a item 22 (77): the term table D20 (was 「[사람 작성 칸]」)
WRITTEN = "[평가자 작성]"  # P7-U1: a box the evaluator filled on the confirm screen
MEMO_KEY = {
    "평가방법 선택 근거·채택·가중치": "method",
    "정상화 조정(비경상 손익)": "norm",
    "우발채무·비영업자산 명세 확인": "contingent",
    "DLOM·경영권 프리미엄 조정 여부와 근거": "dlom",
    "주요 가정의 합리성": "reason",
    "평가상 한계 보완": "limit",
}
FORBIDDEN = ["매수", "매도", "목표주가", "저평가", "고평가", "상승 여력", "상승여력", "투자의견", "추천", "목표 주가"]
TOKEN = re.compile(r"\d[\d,]*(?:\.\d+)?")
CHECK_KO = {"OK": "통과", "WARN": "주의", "ERR": "오류", "INFO": "엔진 대조", "DIFF": "차이"}  # KVI2 R3-10 (1-C 55)
NO_VALUE = "—"  # config/rp1.yaml format F3: a missing value
PAREN_FMTS = {"won", "num0", "mn", "int", "pct0", "pct1", "pct2", "pct3", "x", "x1", "x2", "b2", "beta", "f3", "days",
              "day0"}  # fmt: skip


def _pct_step(v: float) -> str:
    """A sensitivity step in %p: whole numbers without a decimal (2%p), others with one (0.5%p)."""
    a = abs(v) * 100
    return f"{a:.0f}" if abs(a - round(a)) < 1e-6 else f"{a:.1f}"


MINUS = "−"  # U+2212, the minus sign of a negative amount written in a sentence


def _sentence(v, fmt: str) -> str | None:
    """KVI2 RP1F (config/rp1.yaml rp1f.hold_display.sentence_format): number forms for sentences - table brackets
    (1,234) never stand in prose.
        won_s   a signed amount            −17,319원 · 81,452원
        mn_s    a signed million-won amount −48,335 (the sentence adds 백만원)
        ps      a per-share value          81,452원 · 0 이하(계산값 −17,319원)   (11/28 decision: 「0 이하」 + the value)
        dwon    a difference in won        13,616원 감소 · 7,930원 증가 · 0원
        dwon_v  the same as a predicate    13,616원 감소합니다 · 7,930원 증가합니다 · 기본과 같습니다
        dpct    a difference in %          16.7% 낮음 · 4.2% 높음 · 0.0%
        pct_s   a signed rate              −9.1% · 10.3%   (KVI2 R6-2c3: growth and margins named in a sentence)
        pct0_s  the same without a decimal −10% · 25%
    None for every other format (the table forms below)."""
    if fmt == "pct_s":
        return (MINUS if v < 0 and round(abs(v) * 1000) else "") + f"{abs(v) * 100:.1f}%"
    if fmt == "pct0_s":
        return (MINUS if v < 0 and round(abs(v) * 100) else "") + f"{abs(v) * 100:.0f}%"
    if fmt == "won_s":
        return (MINUS if v < 0 and round(abs(v)) else "") + f"{abs(v):,.0f}원"
    if fmt == "mn_s":  # a signed amount in million won (the sentence adds 「백만원」)
        return (MINUS if v < 0 and round(abs(v)) else "") + f"{abs(v):,.0f}"
    if fmt == "ps":
        return f"{v:,.0f}원" if v > 0 and round(v) else "0 이하(계산값 " + _sentence(v, "won_s") + ")"
    if fmt == "dwon":
        a = f"{abs(v):,.0f}원"
        return a if not round(abs(v)) else a + (" 감소" if v < 0 else " 증가")
    if fmt == "dwon_v":  # the same difference as the predicate of a sentence (no 「0원합니다」)
        a = f"{abs(v):,.0f}원"
        return "기본과 같습니다" if not round(abs(v)) else a + (" 감소합니다" if v < 0 else " 증가합니다")
    if fmt == "dpct":
        a = f"{abs(v) * 100:.1f}%"
        return a if a == "0.0%" else a + (" 낮음" if v < 0 else " 높음")
    return None


def fmtv(v, fmt: str) -> str:
    """The one formatting function (report and test). KVI2 RP1 (format F3 / F4): a negative number in brackets
    (1,234), a missing value 「—」, cost-of-capital rates pct2 and other rates pct1 (the caller picks the format),
    multiples with 「배」, sensitivity steps in %p."""
    if v is None or (isinstance(v, float) and v != v):
        return NO_VALUE
    if isinstance(v, str):
        return NO_VALUE if v.strip() in ("", "n/a", "N/A", "-") else v
    if fmt == "pp":  # a signed step: −4%p · 0%p · +2%p
        return ("+" if v > 0 else "−" if v < 0 else "") + _pct_step(v) + "%p"
    if fmt == "pp1":  # a size in %p (no sign)
        return f"{abs(v) * 100:.1f}%p"
    if fmt == "year":
        return f"{v:.0f}"
    s = _sentence(v, fmt)
    if s is not None:
        return s
    a = abs(v)
    body = {
        "won": f"{a:,.0f}",
        "num0": f"{a:,.0f}",
        "mn": f"{a:,.0f}",
        "int": f"{a:,.0f}",
        "pct0": f"{a * 100:.0f}%",
        "pct1": f"{a * 100:.1f}%",
        "pct2": f"{a * 100:.2f}%",
        "pct3": f"{a * 100:.3f}%",
        "x": f"{a:.2f}배",
        "x1": f"{a:.1f}배" if a >= 1 else f"{a:.2f}배",
        "x2": f"{a:.2f}",
        "b2": f"{a:.2f}",
        "beta": f"{a:.3f}",
        "f3": f"{a:.3f}",
        "days": f"{a:.1f}",
        "day0": f"{a:,.0f}일",
        "yr1": f"{a:.1f}년",
    }[fmt]
    if v < 0 and fmt in PAREN_FMTS and body.strip("0.,%배일") != "":
        body = f"({body})"
    return body + ("원" if fmt == "won" else "")


class Reg:
    """Registry of every number written into the document."""

    def __init__(self):
        self.entries: list[dict] = []
        self.literals: set[str] = set()

    def num(self, v, fmt: str, ref: str | None, kind: str = "excel") -> str:
        t = fmtv(v, fmt)
        self.entries.append({"text": t, "value": v, "fmt": fmt, "ref": ref, "kind": kind})
        return t

    def derived(self, v, fmt: str, refs: list[str]) -> str:
        """A number computed from Excel cells in the report (config/rp1.yaml auto_sentences I_consistency: the % gap of
        two cells); kept with the cells it comes from (kind 'derived', not re-read as one cell)."""
        t = fmtv(v, fmt)
        self.entries.append({"text": t, "value": v, "fmt": fmt, "ref": " · ".join(refs), "kind": "derived"})
        return t

    def lit(self, text) -> str:
        text = str(text)
        self.literals |= set(TOKEN.findall(text))
        return text

    def tokens(self) -> set[str]:
        out = set(self.literals)
        for e in self.entries:
            out |= set(TOKEN.findall(e["text"]))
        return out


PPR_AFTER_AUTOSPACE = (
    "bidi",
    "adjustRightInd",
    "snapToGrid",
    "spacing",
    "ind",
    "contextualSpacing",
    "mirrorIndents",
    "suppressOverlap",
    "jc",
    "textDirection",
    "textAlignment",
    "textboxTightWrap",
    "outlineLvl",
    "divId",
    "cnfStyle",
    "rPr",
    "sectPr",
    "pPrChange",
)


def no_autospace(doc) -> int:
    """P6-A: turn off Word's automatic spacing between Korean and Latin text / numbers (paragraph properties
    w:autoSpaceDE / w:autoSpaceDN = 0, Word option "한글과 영어 사이 간격 자동 조절") in the document defaults and in
    every paragraph / table style, so 'RF머트리얼즈' is not shown as 'RF 머트리얼즈'. Elements are inserted in schema
    order (before w:bidi ... ). Returns the number of pPr elements set."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    def put(ppr):
        for tag, after in (("autoSpaceDE", ("autoSpaceDN", *PPR_AFTER_AUTOSPACE)), ("autoSpaceDN", PPR_AFTER_AUTOSPACE)):
            el = ppr.find(qn(f"w:{tag}"))
            if el is None:
                el = OxmlElement(f"w:{tag}")
                succ = next((ch for ch in ppr if ch.tag in {qn(f"w:{a}") for a in after}), None)
                if succ is None:
                    ppr.append(el)
                else:
                    succ.addprevious(el)
            el.set(qn("w:val"), "0")

    st = doc.styles.element
    dd = st.find(qn("w:docDefaults"))
    if dd is None:
        dd = OxmlElement("w:docDefaults")
        st.insert(0, dd)
    pd_ = dd.find(qn("w:pPrDefault"))
    if pd_ is None:
        pd_ = OxmlElement("w:pPrDefault")
        rd = dd.find(qn("w:rPrDefault"))
        if rd is not None:
            rd.addnext(pd_)
        else:
            dd.append(pd_)
    ppr = pd_.find(qn("w:pPr"))
    if ppr is None:
        ppr = OxmlElement("w:pPr")
        pd_.append(ppr)
    put(ppr)
    n = 1
    for s in st.findall(qn("w:style")):
        if s.get(qn("w:type")) in ("paragraph", "table"):
            put(s.get_or_add_pPr())
            n += 1
    return n


class Doc:
    """The document and its writing helpers. Every text passes w() (report words, Korean periods and dates); the look
    comes from docfmt (one place for the format rules F1~F7)."""

    memos: dict = {}  # P7-U1: report boxes the evaluator wrote on the confirm screen (config report.memos)
    cfg: dict = {}  # KVI2 R3-10: the company config
    lit = staticmethod(lambda x: x)

    def __init__(self):
        from docx import Document
        from docx.shared import Pt

        self.d = Document()
        st = self.d.styles["Normal"]
        st.font.name = docfmt.FONT
        st.font.size = Pt(9.5)
        st.element.rPr.rFonts.set("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}eastAsia", docfmt.FONT)
        docfmt.setup(self.d, HEADER)
        no_autospace(self.d)
        self.paired: set[str] = set()  # KVI2 W1: words whose first mention in this chapter is written

    def w(self, text, cell: bool = False):
        """KVI2 R3-10 (1-C 51 · 55) + RP1: the visitor words of src/report/wording and the report-only terms. A swap
        never adds a number of its own; if a fixed phrase does, its digits are registered as literals (the number check
        stays exact)."""
        if not isinstance(text, str):
            return text
        out = date_ko(period_ko(report_terms(report_plain(text))), table=cell)  # KVI2 W1 items 17 · 19
        if not cell:
            out = self._pair(out)
        new = set(TOKEN.findall(out)) - set(TOKEN.findall(text))
        if new:
            self.lit(" ".join(sorted(new)))
        return out

    def _pair(self, out: str) -> str:
        """KVI2 W1: the first mention of a PAIRS word in this chapter as 「한국어(약어)」 (prose: headings, paragraphs,
        bullets; table cells keep the short word)."""
        from src.workbench.display import PAIR_WORDS, pair_first

        for word in PAIR_WORDS:
            if word not in self.paired:
                out, state = pair_first(out, word)
                if state:
                    self.paired.add(word)
        return out

    # ------------------------------------------------------------ paragraphs
    def h(self, text, level=1):
        if level == 1:
            self.paired = set()  # a new chapter: its first mentions again
        self.d.add_heading(self.w(text), level=level)

    def p(self, text, size=None, bold=None, color=None, align=None, before=None, after=None):
        out = docfmt.para(self.d, self.w(text), size=size, bold=bold, color=color, align=align, before=before, after=after)
        if "다음과 같습니다" in out.text:  # RP1F item 9: a lead sentence stays on the page of what it introduces
            out.paragraph_format.keep_with_next = True
        return out

    def b(self, text, head=None, size=None):
        """A bullet; with `head` the style rule 「명사구 — 문장」 (head in bold)."""
        return docfmt.bullet(self.d, self.w(head) if head else None, self.w(text), size=size)

    def numbered(self, text):
        return docfmt.para(self.d, self.w(text), style="List Number")

    def unit(self, text: str = "백만원"):
        """「(단위: 백만원)」 on the right above a table (format F3)."""
        docfmt.keep_prev(self.d)  # the lead sentence 「… 다음과 같습니다」 stays with the unit line and its table
        return docfmt.para(self.d, f"(단위: {text})", size=7.5, color=docfmt.NOTE, align="right", after=1)

    def src(self, text: str):
        """「(출처: …)」 under a table (format F3). RP1F item 9: never split over two pages (with the last row kept with it,
        the source line stays on the page of the table's last row)."""
        out = docfmt.para(self.d, self.w(text), size=7.5, color=docfmt.NOTE, before=2, after=8)
        out.paragraph_format.keep_together = True
        return out

    def note(self, text: str):
        return docfmt.para(self.d, self.w(text), size=8, color=docfmt.NOTE, after=6)

    # ------------------------------------------------------------ tables
    def tbl(self, cols, rows, unit=None, src=None, **kw):
        """A report table (docfmt.table) with every head and cell through w(cell=True)."""
        if unit:
            self.unit(unit)
        cols2 = [(self.w(h, cell=True), k) for h, k in cols]
        rows2 = [docfmt.Row([self.w(v, cell=True) for v in r], getattr(r, "role", None), getattr(r, "hi", ())) for r in rows]
        if kw.get("group"):
            kw["group"] = [(self.w(lab, cell=True), span) for lab, span in kw["group"]]
        t = docfmt.table(self.d, cols2, rows2, **kw)
        if src:
            self.src(src)
        else:
            docfmt.para(self.d, "", size=4, after=4)
        return t

    def kv(self, rows, widths=(4.2, 12.4)):
        t = docfmt.kv_table(self.d, [(self.w(a, cell=True), self.w(b, cell=True)) for a, b in rows], widths=widths)
        docfmt.para(self.d, "", size=4, after=4)
        return t

    def table(self, headers, rows, widths=None):
        """A plain table from head texts: number columns right-aligned; KVI2 W1 item 17: a 「실적 | 추정」 group row
        above mixed actual / forecast period heads."""
        kinds = [period_kind(h) for h in headers]
        group = None
        if "A" in kinds and "E" in kinds:
            group, j = [], 0
            while j < len(kinds):
                end = j
                while end + 1 < len(kinds) and kinds[end + 1] == kinds[j]:
                    end += 1
                group.append(({"A": "실적", "E": "추정"}.get(kinds[j], ""), end - j + 1))
                j = end + 1
        cols = [(h, "t" if j == 0 or not group else "n") for j, h in enumerate(headers)]
        return self.tbl(cols, rows, widths=widths, group=group)

    def human(self, title, guidance):
        """A person-written box (별첨 4). Empty: 「[평가자 작성란] 제목」 + 「작성 안내: …」 + room to write; written on
        the confirm screen: 「[평가자 작성] 제목」 + the text."""
        text = self.memos.get(MEMO_KEY.get(title, ""), "")
        if text:
            docfmt.human_box(self.d, f"{WRITTEN} {title}", [self.lit(text)])
        else:
            docfmt.human_box(self.d, f"{HUMAN} {title}", [f"작성 안내: {self.w(guidance)}", "", ""])
        docfmt.para(self.d, "", size=4, after=6)


WITHHELD = "공개판: 경영권 프리미엄 집계는 한국거래소 서면 확인 뒤 공개(블록 1주당 가격은 PC 모드에서 계산)"
PRICE_WAIT = "주가 입력 시 표시"  # KVI2 R3-10 (1-C 52): same words as the screen (app/wb/model.PRICE_WAIT)


def build_report(
    cfg_path: str, xlsx: Path | None = None, out: Path | None = None, fig_dir: Path | None = None
) -> tuple[Path, Reg, Path]:
    """Write the report draft of one company from its config and its generated Excel model. fig_dir is accepted for
    the callers of earlier versions (the report has no figure since KVI2 RP1 - the football field is a table in Ⅰ)."""
    del fig_dir
    from src.report import chapters

    cfg = yamlio.load((ROOT / cfg_path).read_text(encoding="utf-8"))
    meta_name = Path(cfg_path).stem.replace("valuation_", "")
    if xlsx is None:
        base = ROOT / cfg["excel"]["output"].format(as_of=cfg["meta"]["as_of"])
        cands = sorted(base.parent.glob(base.stem + "*.xlsx"), key=lambda p: p.stat().st_mtime)
        xlsx = cands[-1]
    m = Model(xlsx)
    R = Reg()
    D = Doc()
    D.memos = dict(((cfg.get("report") or {}).get("memos")) or {})  # P7-U1 (empty for RF / JW and plain auto drafts)
    D.lit = R.lit
    D.cfg = cfg
    C = chapters.Ctx(cfg, m, R, D, Path(xlsx))
    chapters.write(C)

    out = out or ROOT / "outputs" / "report" / f"{meta_name}_{C.code}_report_draft.docx"
    out.parent.mkdir(parents=True, exist_ok=True)
    cp = D.d.core_properties  # KVI2 R3-10 (1-C 51): file properties in visitor words (was 'python-docx')
    cp.title = f"{C.name} 주식가치 평가보고서(자동 생성 초안)"
    cp.subject = "자동 생성 초안 — 가정 하의 추정 1주당 가치(예시)"
    cp.author = cp.last_modified_by = "Korea Valuation Insights"
    cp.comments = "자동 생성 초안입니다. 투자 권유가 아닙니다."
    cp.keywords = cp.category = ""
    D.d.save(out)
    return out, R, Path(xlsx)


def _srp_cite_summary(m) -> str:
    """'Micro 3.35%·4.02%, 3분위 3.35%~4.02% ... (총 19건)' from the Inputs SrpCiteTable (band names as quoted)."""
    rows = m.rng("SrpCiteTable")
    by, total = {}, 0
    for r in rows:
        band, v, k = r[1][0], r[2][0], r[3][0]
        total += int(k)
        if band != "(미추출)":
            by.setdefault(band, set()).add(round(v, 6))
    parts = []
    for band in sorted(by, key=lambda b: (b != "Micro", b)):
        vs = sorted(by[band])
        parts.append(
            f"{band} "
            + ("·".join(fmtv(v, "pct2") for v in vs) if len(vs) <= 2 else f"{fmtv(vs[0], 'pct2')}~{fmtv(vs[-1], 'pct2')}")
        )
    return ", ".join(parts) + f"(총 {total}건)"


def to_pdf(docx: Path) -> Path | None:
    """Export with an installed Word (new instance, read-only, original not modified). None if Word is unavailable."""
    import shutil
    import tempfile

    if not shutil.which("powershell"):
        return None
    pdf = docx.with_suffix(".pdf")
    ps = f"""
$ErrorActionPreference = 'Stop'
$w = [Activator]::CreateInstance([type]::GetTypeFromProgID('Word.Application'))
$w.Visible = $false; $w.DisplayAlerts = 0
try {{
  $d = $w.Documents.Open('{docx}', $false, $true)
  $d.ExportAsFixedFormat('{pdf}', 17)
  $d.Close(0)
}} finally {{ if ($w.Documents.Count -eq 0) {{ $w.Quit() }} }}
"""
    with tempfile.TemporaryDirectory(prefix="kvi_pdf_") as d:  # P7-X4 E-F3: removed when done (also on an error)
        s = Path(d) / "pdf.ps1"
        s.write_text(ps, encoding="utf-8-sig")
        r = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(s)],
            capture_output=True,
            text=True,
            timeout=600,
        )
    return pdf if r.returncode == 0 and pdf.exists() else None


if __name__ == "__main__":
    cfg = sys.argv[1] if len(sys.argv) > 1 else "config/valuation_rf.yaml"
    p, reg, x = build_report(cfg)
    pdf = to_pdf(p) if "--pdf" in sys.argv else None
    print(f"written {p} ({len(reg.entries)} numbers from {x.name}){' + ' + str(pdf) if pdf else ''}")
