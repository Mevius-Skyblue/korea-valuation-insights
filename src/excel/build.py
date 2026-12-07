"""Generate the Excel valuation model for a company config (P4-A: RF머트리얼즈, scenario_capex engine).

Run:  python -m src.excel.build config/valuation_rf.yaml      -> outputs/excel/<name>.xlsx (git-ignored)

Steps
    1 load_model_data: every input from the config, the DB and the P3 engine (no API calls)
    2 write the workbook (XlsxWriter): Cover, Summary, Guide, Inputs, FS_Hist, Forecast, WACC, DCF, Bridge, Peers, Premium,
      Scenarios, Football | appendix Scen_Calc, Convergence, Checks, Diagnostics (context.SHEETS) - inputs only on
      Inputs / FS_Hist, live formulas everywhere else
    3 recalculate with the `formulas` package (if installed) and write the file again with the computed values cached
      in each formula cell, so viewers that do not recalculate still show numbers (Excel recalculates on open anyway)
The SOTP blocks follow the structure decision (config decisions.structure, checked against the rule in Bridge).
"""

from __future__ import annotations

import sys
from pathlib import Path

from src.excel import recalc
from src.excel.context import SHEETS, make_ctx
from src.excel.model_data import load_model_data, output_path

NO_PEER = "(Peer 없음)"


def no_peer_rows(d: dict) -> dict:
    """KVI2 R6-1b (after the holdout, 「사용됨」): with KSIC stopping at 2 digits a draft can have no peer at all (S-Oil,
    동원산업). The beta and peer tables then get one placeholder row (included 0, inputs blank) so every range and formula
    stays valid: the peer βu count is 0 -> BetaFallback, every peer multiple N/M - the same as the engine. A copy of d."""
    from collections import defaultdict

    if d.get("public") or (d.get("beta") and d.get("peers")):
        return d
    note = "Peer 부족 — 업종 앞 2자리까지 선정된 회사가 없습니다(가정·판단 「Peer 직접 지정」)"
    beta = d.get("beta") or [
        {"name": NO_PEER, "tier": "-", "include": 0, "raw": None, "se": None, "r2": None, "n": None, "de_avg": None,
         "blume_engine": None, "bu_engine": None}
    ]  # fmt: skip
    peers = d.get("peers") or [
        {"name": NO_PEER, "tier": "-", "include": 0, "fs_div": "", "mktcap": None, "debt": None, "cash_like": None,
         "non_operating": None, "nci": None, "revenue": None, "ebitda": None, "ni": None, "equity": None, "note": note,
         "ebitda_pre": None,
         "engine": defaultdict(lambda: None)}
    ]  # fmt: skip
    return {**d, "beta": beta, "peers": peers, "no_peer": True}


def write(path: Path, d: dict, cached: dict | None = None):
    """Write every sheet of the workbook with XlsxWriter (formulas live; `cached` = values to store with them)."""
    d = no_peer_rows(d)
    from src.excel import sheets_calc as sc
    from src.excel import sheets_forecast as sf
    from src.excel import sheets_input as si
    from src.excel import sheets_output as so
    from src.excel import sheets_scenarios as ss

    c = make_ctx(path, d, cached)
    c.book.footer_left = f"{d['meta']['name']} 가치평가 모델(초안) · 평가기준일 {d['meta']['as_of']}"  # X1 12
    c.reserve("RONIC", "DCF")
    c.reserve("PeerEvEbitdaMed", "Peers")
    for nm in ("WaccOvr", "GOvr", "GrowthOvr", "MarginOvr", "GrowthShiftOvr", "MarginShiftOvr", "MrpOvr", "SrpOvr", "RfOvr"):
        c.reserve(nm, "Scenarios")
    c.reserve("Rf", "WACC")  # P6-A: the Rf the model uses = WACC sheet (Inputs tenor choice)
    si.inputs(c)
    si.fs_hist(c)
    sf.forecast(c)
    sc.wacc_sheet(c)
    sc.dcf_sheet(c)
    sc.bridge(c)
    sc.scen_calc(c)
    so.peers(c)
    so.premium(c)
    ss.scenarios(c)
    so.football(c)
    so.convergence(c)
    so.checks(c)
    from src.excel.sheets_diag import diagnostics  # P7-B2 reliability diagnostics (new sheet, earlier sheets unchanged)

    diagnostics(c)
    if d.get("workbench"):  # P7-C1 confirmed session: people's judgements table
        from src.excel.sheets_diag import judgements

        judgements(c)
    si.guide(c)
    si.cover(c)
    from src.excel.sheets_summary import summary  # KVI2 X2 item 1: reads Cover / Bridge / Football rows written above

    summary(c)
    c.book.wb.set_properties(
        {
            # KVI2 R3-10 (1-C 51): file properties in visitor words (was 'P4 generated model')
            "title": f"{d['meta']['name']} 가치평가 엑셀 모델(초안)",
            "subject": "자동 생성 엑셀 모델(초안) — 가정 하의 추정 1주당 가치(예시)",
            "author": "Korea Valuation Insights",
            "comments": "자동 생성 초안입니다. 투자 권유가 아닙니다.",
        }
    )
    c.S["Cover"].ws.activate()
    c.book.close()
    from src.excel.datatable import merge_ignored_errors  # KVI2 X2 item 11: one <ignoredError> per range

    merge_ignored_errors(path)
    if c.book.reg.datatables:  # Excel What-If tables (XML post-processing, src/excel/datatable.py)
        from src.excel.datatable import add_data_tables

        idx = [n for n, _ in SHEETS].index("Scenarios") + 1  # the sheet's XML file number = its place in SHEETS
        add_data_tables(path, idx, c.book.reg.datatables)
    return c


def writable(path: Path) -> Path:
    """If the file is open in Excel (locked), never force it closed: use <name>_v2.xlsx (then _v3 ...)."""
    p, k = path, 1
    while p.exists():
        try:
            with open(p, "r+b"):
                return p
        except PermissionError:
            k += 1
            p = path.with_name(f"{path.stem}_v{k}{path.suffix}")
    return p


def build(cfg_path: str = "config/valuation_rf.yaml", path: Path | None = None, d: dict | None = None, cache_values: bool = True):
    """Returns (path, ctx, values). values = recalculated cell values (None if `formulas` is not installed)."""
    d = d or load_model_data(cfg_path)
    path = Path(path or output_path(d))
    path.parent.mkdir(parents=True, exist_ok=True)
    path = writable(path)
    c = write(path, d)
    vals = None
    if cache_values and recalc.available():
        m = recalc.load(path, c.book.reg.names, [s for s, _ in SHEETS])
        vals = m.calc()
        c = write(path, d, cached={k: v for k, v in vals.items() if v is not None})
        c.recalc_model = m  # P7-B5: the reconciliation reuses the loaded model and these base values
    return path, c, vals


if __name__ == "__main__":
    cfg = sys.argv[1] if len(sys.argv) > 1 else "config/valuation_rf.yaml"
    p, ctx, v = build(cfg)
    mc = None
    if v is not None:
        sheet, cell = ctx.book.reg.names["MasterCheck"]
        mc = v.get(f"{sheet}!{cell}")
    print(f"written {p} (master check: {mc})")
