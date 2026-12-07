"""Read the cached values of a generated model (openpyxl, data_only) by defined name or address, plus the Inputs rows.

The report takes every number from here, so a report number is always an Excel cell value (or a config value, tagged).

KVI2 X2 item 7 (X1 F19 tidied up): the report reads what a cell MEANS, not how the Excel shows it, so the Excel side can
follow its own display rules everywhere -
    * Inputs rows are picked by their status word (확인 · 주의 · 경고, X1 item 17) and handed to the report as the marks
      it prints (✅ · 🔸 · ⚠️)
    * a text the Excel shortened in its cell (over 60 characters, X1 item 15) is read whole from the Guide's 「시트별
      설명」 list (sheet!cell -> full text), which the Excel writes for exactly that purpose
    * a column-A text shown with an indent (X1 item 33: leading spaces became an indent format) gets its leading spaces
      back (two per indent step, as the writer made them), so 「  사유: …」 rows read as before
"""

from __future__ import annotations

from pathlib import Path

import openpyxl
from openpyxl.utils.cell import range_boundaries

STATUS_MARK = {"확인": "✅", "주의": "🔸", "경고": "⚠️"}  # the Excel's status words -> the report's marks
MARKS = ("✅", "🔸", "⚠️")
FULL_HEAD = "시트별 설명"  # Guide: shortened cells and their full texts (src/excel/writer.guide_tail)


class Model:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.wb = openpyxl.load_workbook(self.path, data_only=True)
        self.names = {}
        for nm, dn in self.wb.defined_names.items():
            dest = list(dn.destinations)
            if dest:
                sh, ref = dest[0]
                self.names[nm] = (sh, ref.replace("$", ""))
        self.full = self._full_texts()

    def _full_texts(self) -> dict[str, str]:
        """Guide 「시트별 설명」: {"Sheet!A1": full text} for every text the Excel shortened in its cell."""
        out: dict[str, str] = {}
        if "Guide" not in self.wb.sheetnames:
            return out
        on = False
        for b, c in self.wb["Guide"].iter_rows(min_col=2, max_col=3):
            if b.value == FULL_HEAD:
                on = True
                continue
            if on and isinstance(b.value, str) and "!" in b.value and isinstance(c.value, str):
                out[b.value] = c.value
        return out

    def _cell(self, sh: str, cell) -> object:
        """A cell's value as the report reads it: the whole text of a shortened cell, leading spaces of an indented one."""
        v = cell.value
        if isinstance(v, str):
            v = self.full.get(f"{sh}!{cell.coordinate}", v)
            ind = int((cell.alignment.indent or 0) if cell.alignment is not None else 0)
            if ind and not v.startswith(" "):
                v = " " * (2 * ind) + v
        return v

    def ref(self, name_or_ref: str) -> tuple[str, str]:
        if name_or_ref in self.names:
            return self.names[name_or_ref]
        sh, cell = name_or_ref.split("!")
        return sh, cell.replace("$", "")

    def val(self, name_or_ref: str):
        sh, cell = self.ref(name_or_ref)
        return self._cell(sh, self.wb[sh][cell])

    def addr(self, name_or_ref: str) -> str:
        sh, cell = self.ref(name_or_ref)
        return f"{sh}!{cell}"

    def rng(self, name: str) -> list[list]:
        """2-D list of (value, address) for a range name."""
        sh, ref = self.ref(name)
        c0, r0, c1, r1 = range_boundaries(ref)
        ws = self.wb[sh]
        return [
            [(self._cell(sh, ws.cell(r, c)), f"{sh}!{ws.cell(r, c).coordinate}") for c in range(c0, c1 + 1)]
            for r in range(r0, r1 + 1)
        ]

    def inputs_rows(self) -> dict[str, dict]:
        """Inputs scalar rows by address of the value cell: label, value, unit, source, as-of, status (✅ · 🔸 · ⚠️ - the
        Excel shows 확인 · 주의 · 경고), basis."""
        ws = self.wb["Inputs"]
        out = {}
        for r in range(5, ws.max_row + 1):
            lab = self._cell("Inputs", ws.cell(r, 1))
            st = ws.cell(r, 6).value
            st = STATUS_MARK.get(st, st)
            if lab and st in MARKS:
                out[f"Inputs!B{r}"] = {
                    "label": lab,
                    "value": ws.cell(r, 2).value,
                    "unit": ws.cell(r, 3).value or "",
                    "src": self._cell("Inputs", ws.cell(r, 4)) or "",
                    "asof": ws.cell(r, 5).value or "",
                    "status": st,
                    "basis": self._cell("Inputs", ws.cell(r, 7)) or "",
                }
        return out
