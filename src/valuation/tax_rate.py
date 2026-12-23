"""KVI2 R6-2c2b-2b1: ONE corporate tax rate per automatic draft (config/r6_2.yaml `r6_2c2b2b1.tax`, user decision 2026-12-16).

Why: until v2.13.0 one company was taxed at three rates - NOPAT at the progressive average, betas at a fixed 22 % and the cost of
debt at the bracket of the last twelve months' pre-tax income (11 % for a loss-making year). An appraisal opinion states one rate.

The rate = the statutory bracket (local income tax included, the ledger's table) that holds the operating income of the LAST explicit
forecast year under the draft's own default assumptions. It is written once into the draft config:

    corporate_tax_applied: {method: single_marginal, rate, base_year, base_ebit_mn, bracket_from, bracket_to, origin: auto}

and stays there: scenarios, sensitivities and a person's assumptions do not set it again. A loss year still pays 0. A config without
the cell (RF · JW, confirmed sessions of earlier versions) is computed exactly as before.

    apply(cfg, led)          load_company: the bracket table becomes one bracket 「0 and above = the rate」 (statutory table kept in
                             led["corporate_tax"]["statutory"]) and cfg.beta.tax the same rate -> NOPAT, ROIC, cost of debt, betas
    decide(cfg_path)         the cell of a draft (loads the company, one default forecast; no beta or peer table needed)
    with_cell(cfg, cell)     a copy of the config with the cell, beta.tax and the three words that describe the rule
    fix_draft(cfg_path, cfg) run.py, right after a new draft is made and before its beta table is built
"""

from __future__ import annotations

from pathlib import Path

CELL = "corporate_tax_applied"
METHOD = "single_marginal"
WORDS = {  # config words that say how the rate is set (draft.py writes them; the 158 drafts of v2.13.0 get them by the batch)
    ("kd", "tax"): "한계세율(명시 마지막 해 영업이익 구간, 회사 세율 하나)",
    ("forecast", "tax"): "2026 세율표에서 명시 마지막 해 영업이익이 속한 구간의 한계세율 하나, 손실 해 0",
    ("excel", "kd_tax_base"): "ebit_explicit_end",
}


def rate_of(cfg: dict) -> float | None:
    """The draft's one corporate tax rate, or None (computed the old way)."""
    x = cfg.get(CELL)
    return None if not x else float(x["rate"])


def apply(cfg: dict, led: dict) -> None:
    """In place, when the config has the cell: one bracket and the same rate for the betas."""
    r = rate_of(cfg)
    if r is None:
        return
    ct = led["corporate_tax"]
    ct.setdefault("statutory", ct["brackets"])
    ct["brackets"] = [{"from": 0, "to": None, "rate": r}]
    cfg["beta"]["tax"] = r


def bracket_of(base: float, brackets: list[dict]) -> dict:
    """The statutory bracket that holds `base` (원); 0 or below -> the first one (same edge rule as assumptions.marginal_rate)."""
    return next(b for b in brackets if b["to"] is None or base <= b["to"])


def decide(cfg_path: str) -> dict:
    """The cell for one draft, from the engine's own default forecast."""
    from src.valuation.company_dcf import EOK, explicit_end, forecast, history, load_company

    c = load_company(cfg_path)
    t = forecast(c, history(c))
    ebit = float(t["ebit"].iloc[-1]) * EOK
    ct = c.led["corporate_tax"]
    b = bracket_of(ebit, ct.get("statutory") or ct["brackets"])
    return {
        "method": METHOD,
        "rate": b["rate"],
        "base_year": int(explicit_end(c)),
        "base_ebit_mn": round(ebit / 1e6),
        "bracket_from": b["from"],
        "bracket_to": b["to"],
        "origin": "auto",
    }


def with_cell(cfg: dict, cell: dict) -> dict:
    """The config with the cell right after `beta` and the values that follow from it; every other key and its order unchanged."""
    out = {}
    for k, v in cfg.items():
        if k == CELL:
            continue
        out[k] = v
        if k == "beta":
            out[k] = {**v, "tax": cell["rate"]}
            out[CELL] = dict(cell)
    for (sec, key), text in WORDS.items():
        if key in (out.get(sec) or {}):
            out[sec] = {**out[sec], key: text}
    return out


def fix_draft(cfg_path: str, cfg: dict) -> dict:
    """A new draft gets its rate (file and returned config). A draft whose statements are missing is left as it is - gate B stops it."""
    from src.collect.core import ROOT
    from src.pipeline.draft import _write

    if not ((cfg.get("draft_meta") or {}).get("stage_b_data") or {}).get("fs_ok", True):
        return cfg
    new = with_cell(cfg, decide(cfg_path))
    _write(Path(ROOT) / cfg_path, new)
    return new
