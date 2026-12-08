"""Shared state while one workbook is generated: the Book, the model data and a dictionary of cell references.

R[key] holds a formula-ready reference: a defined name (e.g. "Rf") or an absolute address ("Inputs!$B$12").
Ranges are stored the same way ("Inputs!$B$40:$B$43"). Sheets are created up front in display order so formulas may
point forward; names used before their cell exists are reserved first (Book.reg.names, sheet only).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from src.excel.writer import Book, Sheet

SHEETS = [
    ("Cover", "#1F4E79"),
    ("Summary", "#1F4E79"),  # KVI2 X2 item 1: the one-page summary right after the cover
    ("Guide", "#1F4E79"),
    ("Inputs", "#FFC000"),
    ("FS_Hist", "#FFC000"),
    ("Forecast", "#808080"),
    ("WACC", "#808080"),
    ("DCF", "#808080"),
    ("Bridge", "#808080"),
    ("Peers", "#808080"),
    ("Premium", "#808080"),
    ("Scenarios", "#2E75B6"),
    ("Football", "#2E75B6"),
    # appendix (KVI2 X2 item 2: the supporting sheets at the back; tab colours writer.APPENDIX)
    ("Scen_Calc", "#808080"),
    ("Convergence", "#2E75B6"),
    ("Checks", "#C00000"),
    ("Diagnostics", "#7030A0"),
]  # the one display order: every place that needs a sheet's position (data-table XML, recalculation) reads it here
CALC_SHEETS = [
    "Forecast",
    "WACC",
    "DCF",
    "Bridge",
    "Peers",
    "Premium",
    "Scenarios",
    "Scen_Calc",
    "Football",
    "Convergence",
    "Checks",
]


@dataclass
class Ctx:
    book: Book
    d: dict
    R: dict = field(default_factory=dict)
    S: dict = field(default_factory=dict)  # sheet name -> Sheet
    layout: dict = field(default_factory=dict)  # forecast columns, row maps

    def sheet(self, name: str) -> Sheet:
        return self.S[name]

    def reserve(self, name: str, sheet: str):
        """A name that formulas may use before its cell is written (for the link colour test)."""
        self.book.reg.names.setdefault(name, (sheet, None))
        self.R[name] = name

    def range_name(self, name: str, sheet: str, first: str, last: str):
        q = f"'{sheet}'" if " " in sheet else sheet
        self.book.wb.define_name(name, f"={q}!{_abs(first)}:{_abs(last)}")
        self.book.reg.names[name] = (sheet, f"{first}:{last}")
        self.R[name] = name


def _abs(cell: str) -> str:
    import re

    m = re.fullmatch(r"\$?([A-Z]+)\$?(\d+)", cell)
    return f"${m.group(1)}${m.group(2)}"


def sheets_for(d: dict) -> list[tuple[str, str]]:
    """Display order; a confirmed workbench session adds the Judgements sheet at the end (P7-C1, appendix)."""
    return SHEETS + ([("Judgements", "#548235")] if d.get("workbench") else [])


def make_ctx(path, d: dict, cached: dict | None = None) -> Ctx:
    bk = Book(path, cached)
    bk.price_mask = bool(d.get("price_wait"))  # KVI2 W2a item 7
    c = Ctx(bk, d)
    for nm, tab in sheets_for(d):
        c.S[nm] = bk.sheet(nm, tab)
    return c
