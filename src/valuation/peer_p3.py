"""P3-A preliminary peer multiples with the P3 net-debt / non-operating definitions (data check; judgement is P3-C).

Run: python -m src.valuation.peer_p3      -> DB table peer_p3

Flows (LTM 2026 H1, CFS else OFS) come from src/valuation/peer_table.row_for (P1-B). Balance sheet at 2026-06-30 is
re-read line by line from fs_raw because the peers' financial-asset lines are mostly not standard accounts:
    current section     cash line + 단기금융상품/자산, 공정가치 financial assets, 기타 (유동) 금융자산  -> cash-like
    non-current section 공정가치 financial assets, 장기금융상품/자산, 기타 비유동 금융자산, 관계기업 · 공동기업, 투자부동산
                                                                                          -> non-operating
    derivatives (파생상품자산/부채) are neither; shown in a flag column
    EV = market cap (2026-09-30, 한국거래소 통계정보) + total debt incl. lease − cash-like − non-operating + NCI (book)
"기타 금융자산" may hold deposits or loans as well as securities -> treated as cash-like / non-operating here and
flagged (project assumption for a preliminary table).
"""

from __future__ import annotations

import re

import duckdb
import pandas as pd

from src.clean.fs_map import clean_name, not_counted, whole_rows
from src.db.build import DB_PATH
from src.market.beta_table import companies
from src.valuation.peer_table import AS_OF, row_for

CASH_LIKE = re.compile(r"^현금및현금성자산$|단기금융(?:상품|자산)|공정가치|기타\s*(?:유동\s*)?금융자산|단기기타금융자산")
NON_OP = re.compile(r"공정가치|장기금융(?:상품|자산)|비유동\s*금융자산|기타금융자산|장기기타금융자산|관계기업|투자부동산")
DERIV = re.compile(r"파생")
# KVI2 R6-2c4a3 rule 라 (config/r6_2.yaml r6_2c4a3): the same kinds of assets under other names - 「상각후원가 측정 금융자산」 · 「단기예금」 ·
# 「유동금융자산」 · 「매도가능금융자산」 differ from the names above only in the measurement class
FINANCIAL = re.compile(r"금융자산|금융상품|예금|금융기관예치금|단기투자자산|유가증권|채무증권|지분증권")
NOT_FINANCIAL = re.compile(
    r"비금융|파생|매출채권|기타채권|대여금|미수|리스|보증금|종속|관계|공동|매각예정|선물|손실충당금"
)
EQUITY_ROW = re.compile(r"평가손익|평가이익|평가손실|적립금")  # 「기타포괄손익-공정가치측정금융자산평가손익」 is equity
# fixes R62C4A3-F12: 「지분법적용 투자지분」 · 「공동기업투자」 are the 「관계기업」 row under another name (non-current section only)
JOINT = re.compile(r"지분법적용투자|공동(?:지배)?기업")
NOT_JOINT = re.compile(r"종속|대여금|채권|미수|보증금|매각예정|손익|자본변동|평가|충당금")
EQUITY = "자본 항목"
RECEIVABLES = "매출채권이 든 줄"
SOTP_OWN = "SOTP에서 따로 평가"
SECTION_NAMES = {
    "유동자산": "CA",
    "비유동자산": "NCA",
    "유동부채": "L",
    "비유동부채": "L",
    "부채총계": "L",
    "자본총계": "E",
    "부채와자본총계": "E",
    "자본과부채총계": "E",
}
SECTION_IDS = {
    "ifrs-full_CurrentAssets": "CA",
    "ifrs-full_NoncurrentAssets": "NCA",
    "ifrs-full_Liabilities": "L",
    "ifrs-full_CurrentLiabilities": "L",
    "ifrs-full_NoncurrentLiabilities": "L",
    "ifrs-full_Equity": "E",
    "ifrs-full_EquityAndLiabilities": "E",
}


def bs_lines(con, corp: str, fs_div: str, year: int = 2026, reprt: str = "11012") -> pd.DataFrame:
    """2026 H1 balance-sheet lines with the section (CA / NCA / L / E) each line sits under (by `ord`)."""
    d = con.execute(
        """SELECT ord, account_id, account_nm, thstrm_amount FROM fs_raw
                       WHERE corp_code=? AND fs_div=? AND bsns_year=? AND reprt_code=? AND sj_div='BS'
                       ORDER BY ord""",
        [corp, fs_div, year, reprt],
    ).df()
    sec, out, sub, ids = None, [], {}, []
    for r in d.itertuples(index=False):
        # KVI2 R6-2c4a3: a subtotal is known by its standard id or by its name (tables without standard ids had no section)
        lab = SECTION_IDS.get(r.account_id) or (SECTION_NAMES.get(re.sub(r"\s+", "", r.account_nm)) if whole_rows() else None)
        amt = pd.to_numeric(r.thstrm_amount, errors="coerce")
        if lab:
            sec = lab
            sub.setdefault(lab, None if pd.isna(amt) else int(amt))
            continue
        out.append(
            {"section": sec, "account_nm": re.sub(r"\s+", " ", r.account_nm).strip(), "amount": 0 if pd.isna(amt) else int(amt)}
        )
        ids.append(r.account_id or "")
    from src.clean.frames import frame

    f = frame(out, ["section", "account_nm", "amount"])  # P7-B5: no lines -> empty table with the columns
    return _with_part_of(f, ids, sub) if whole_rows() else f


def _with_part_of(f: pd.DataFrame, ids: list[str], sub: dict) -> pd.DataFrame:
    """KVI2 R6-2c4a3: the column `part_of` - why a row that reads like a financial asset must not be added: the name of the
    counted total row it is already in, EQUITY for an equity row printed among the assets, or RECEIVABLES. The column is there
    only when a row needs it, so the lines of every other company look as they did.
    RECEIVABLES (유니셈): a statement by measurement category prints no trade receivables, because they are inside 「유동 상각후원가
    측정 금융자산」 (99.5% of it at 2026-06-30, note 5). nwc_notes already takes them into the working capital from the note, so the
    row is not cash as well."""
    kind = [_kind_by_name(s, n) for s, n in zip(f.section, f.account_nm)]
    why = [""] * len(f)
    for sec in ("CA", "NCA"):
        at = [i for i, s in enumerate(f.section) if s == sec]
        # the total-assets line sits behind the non-current assets in the usual order and is not one of their rows
        cut = next((k for k, i in enumerate(at) if ids[i] == "ifrs-full_Assets" or clean_name(f.account_nm[i]) == "자산총계"), len(at))
        at = at[:cut]
        nm, amt = [f.account_nm[i] for i in at], [int(f.amount[i]) for i in at]
        gone = not_counted(nm, amt, sub.get(sec), {k for k, i in enumerate(at) if kind[i]})
        for k, j in gone.items():
            why[at[k]] = EQUITY if j is None else nm[j]
        if sec == "CA" and not any("매출채권" in clean_name(n) or "TradeReceivable" in ids[i] for n, i in zip(nm, at)):
            why = [RECEIVABLES if i in at and kind[i] and "상각후원가" in clean_name(f.account_nm[i]) else w for i, w in enumerate(why)]
    for i, a in enumerate(ids):
        if "Reserve" in a and kind[i]:
            why[i] = EQUITY
    return f.assign(part_of=why) if any(why) else f


def _kind_by_name(section, name: str) -> str:
    """'cash_like' (current) · 'non_operating' (non-current) · '' of one asset row, by its name (R6-2c4a3 rule 라)."""
    if section not in ("CA", "NCA"):
        return ""
    nm = clean_name(name)
    if DERIV.search(nm) or "매출채권" in nm or EQUITY_ROW.search(nm):
        return ""
    known = (CASH_LIKE if section == "CA" else NON_OP).search(nm) or (FINANCIAL.search(nm) and not NOT_FINANCIAL.search(nm))
    if not known and not (section == "NCA" and _is_joint(nm)):
        return ""
    return "cash_like" if section == "CA" else "non_operating"


def _is_joint(name: str) -> bool:
    """An equity-method or joint-venture investment row whose name does not say 「관계기업」 (R62C4A3-F12)."""
    return "관계기업" not in name and bool(JOINT.search(name)) and not NOT_JOINT.search(name)


def sotp_lines(lines: pd.DataFrame) -> pd.DataFrame:
    """The lines of a SOTP parent: its investments are valued one by one (listed ones at market value, the others at book), so
    the joint-venture rows of R62C4A3-F12 stay out of the bridge as before. Marked in `part_of`, which asset_kind reads."""
    if not whole_rows() or lines.empty:
        return lines
    own = [s == "NCA" and _is_joint(clean_name(n)) for s, n in zip(lines.section, lines.account_nm)]
    if not any(own):
        return lines
    old = lines["part_of"] if "part_of" in lines.columns else [""] * len(lines)
    return lines.assign(part_of=[SOTP_OWN if o else p for o, p in zip(own, old)])


def asset_kind(lines: pd.DataFrame) -> list[str]:
    """The kind of every balance-sheet line - the ONE place that tells cash-like and non-operating lines (the bridge, the SOTP
    parent, the associates, the peers' EV and the Excel rows all ask here)."""
    if whole_rows():
        out = [_kind_by_name(s, n) for s, n in zip(lines.section, lines.account_nm)]
        if "part_of" in lines.columns:
            out = ["" if isinstance(p, str) and p else k for k, p in zip(out, lines.part_of)]
        return out
    out = []
    for s, n in zip(lines.section, lines.account_nm):  # before R6-2c4a3
        nm = str(n).replace(" ", "")
        ok = s in ("CA", "NCA") and (CASH_LIKE if s == "CA" else NON_OP).search(nm) and not DERIV.search(nm)
        out.append(("cash_like" if s == "CA" else "non_operating") if ok and "매출채권" not in nm else "")
    return out


# names of rows that should be borrowings or financial assets (「비금융부채」 · 「비금융자산」 say themselves that they are not)
WATCH = re.compile(r"차입|사채|(?<!비)금융부채|(?<!비)금융자산|예금")


def unread_rows(con, corp: str, fs_div: str, year: int, reprt: str, min_share: float = 0.01) -> list[dict]:
    """KVI2 R6-2c4a3 rule 마, the reading check: balance-sheet rows whose name says borrowings, bonds, financial liabilities,
    financial assets or deposits, that went into no account and no part of the bridge, and are at least 1% of total assets.
    -> [{'section', 'name', 'id', 'amount' (원), 'share'}]. A filer who writes a new name is seen here instead of being read as 0;
    the known rows are in config/bs_reading_allow.yaml, each with its reason (tests/test_r6_2c4a3.py)."""
    from src.clean.fs_map import _num, bs_sections, load_account_map, used_rows

    d = con.execute(
        """SELECT ord, sj_div, account_id, account_nm, thstrm_num FROM fs_raw
           WHERE corp_code=? AND fs_div=? AND bsns_year=? AND reprt_code=? AND sj_div='BS' ORDER BY ord""",
        [corp, fs_div, year, reprt],
    ).df()
    if d.empty:
        return []
    d = d.assign(_sec=bs_sections(d), **{c: None for c in ("thstrm_add_num", "frmtrm_num", "frmtrm_q_num", "frmtrm_add_num")})
    used = used_rows(d, load_account_map(), corp)
    lines = bs_lines(con, corp, fs_div, year, reprt)  # the same rows in the same order, without the subtotals
    kind = asset_kind(lines)
    part = lines["part_of"].tolist() if "part_of" in lines.columns else [""] * len(lines)
    is_sub = [bool(SECTION_IDS.get(i) or SECTION_NAMES.get(re.sub(r"\s+", "", n))) for i, n in zip(d.account_id, d.account_nm)]
    ta = next((_num(v) for i, n, v in zip(d.account_id, d.account_nm, d.thstrm_num) if i == "ifrs-full_Assets" or clean_name(n) == "자산총계"), None)
    out, k = [], -1
    for j, r in enumerate(d.itertuples()):
        if is_sub[j]:
            continue
        k += 1
        nm, amt = clean_name(r.account_nm), _num(r.thstrm_num)
        if not WATCH.search(nm) or not amt or not ta or abs(amt) < min_share * ta:
            continue
        if r.Index in used or kind[k] or part[k] or lines.section[k] == "E":
            continue
        out.append({"section": d["_sec"].iloc[j], "name": nm, "id": r.account_id, "amount": int(amt), "share": abs(amt) / ta})
    return out


def classify(lines: pd.DataFrame) -> dict:
    nm = lines.account_nm.str.replace(" ", "")
    deriv = nm.str.contains(DERIV)
    kind = pd.Series(asset_kind(lines), index=lines.index, dtype=object)
    ca, nca = kind == "cash_like", kind == "non_operating"
    dl = lines.section.isin(["L"]) & deriv
    da = lines.section.isin(["CA", "NCA"]) & deriv

    def detail(m):
        return "; ".join(f"{a} {v / 1e8:,.1f}" for a, v in zip(lines.account_nm[m], lines.amount[m]) if v)

    return {
        "cash_like": int(lines.amount[ca].sum()),
        "non_operating": int(lines.amount[nca].sum()),
        "deriv_assets": int(lines.amount[da].sum()),
        "deriv_liab": int(lines.amount[dl].sum()),
        "cash_like_detail": detail(ca),
        "non_op_detail": detail(nca),
        "other_fin_flag": bool(nm[ca | nca].str.contains("기타").any()),
    }


def build(cfg_path: str | None = None, table: str = "peer_p3", as_of: str = AS_OF, dna_rule: dict | None = None) -> pd.DataFrame:
    """cfg_path: company config (default RF); table: output table (P3-C2: peer_jw); dna_rule: checked LTM D&A."""
    con = duckdb.connect(str(DB_PATH))
    std = con.sql("SELECT * FROM fs_std").df()
    rows = []
    ly, lp = (dna_rule or {}).get("ltm_year", 2026), (dna_rule or {}).get("ltm_period", "H1")  # config meta (P3-C3)
    rep = {"H1": "11012", "FY": "11011", "Q1": "11013", "Q3": "11014"}[lp]
    for c in companies(cfg_path):
        base = row_for(con, std, c, as_of, dna_rule)
        cl = classify(bs_lines(con, c["corp_code"], base["fs_div"], ly, rep))
        debt_inc = base["net_debt_inc_lease"] + _cash_std(con, c, base["fs_div"], ly, lp)  # back out P1 cash
        net_debt = debt_inc - cl["cash_like"]
        mc = base["mktcap"]
        ev = mc + net_debt - cl["non_operating"] + base["nci"] if mc is not None else None
        eq = _bs(con, c["corp_code"], base["fs_div"], "equity_parent" if base["fs_div"] == "CFS" else "total_equity", ly, lp)

        def mult(n, d):
            return None if n is None or d is None or d <= 0 else n / d

        rows.append(
            {
                **{
                    k: base[k]
                    for k in (
                        "name",
                        "tier",
                        "fs_div",
                        "revenue",
                        "ebitda",
                        "op",
                        "ni_parent",
                        "nci",
                        "mktcap",
                        "dna_missing",
                        "notes",
                    )
                },
                "total_debt_inc_lease": debt_inc,
                **cl,
                "net_debt": net_debt,
                "ev": ev,
                "ev_p1": base["ev"],
                "ev_sales": mult(ev, base["revenue"]),
                "ev_ebitda": mult(ev, base["ebitda"]),
                "per": mult(mc, base["ni_parent"]),
                "pbr": mult(mc, eq),
                "as_of": as_of,
            }
        )
    df = pd.DataFrame(rows)
    con.execute(f"DROP TABLE IF EXISTS {table}")
    con.execute(f"CREATE TABLE {table} AS SELECT * FROM df")
    con.close()
    return df


def _bs(con, corp, fs, acct, year: int = 2026, period: str = "H1"):
    r = con.execute(
        """SELECT amount FROM fs_std WHERE corp_code=? AND fs_div=? AND fiscal_year=? AND period=?
                       AND std_account=? AND is_default""",
        [corp, fs, year, period, acct],
    ).fetchone()
    return int(r[0]) if r and r[0] is not None else None


def _cash_std(con, c, fs, year: int = 2026, period: str = "H1") -> int:
    """cash + short_term_fin as P1 used them (to recover total debt incl. lease from P1's net debt)."""
    return (_bs(con, c["corp_code"], fs, "cash", year, period) or 0) + (
        _bs(con, c["corp_code"], fs, "short_term_fin", year, period) or 0
    )


def medians(df: pd.DataFrame) -> pd.DataFrame:
    cols = ["ev_sales", "ev_ebitda", "per", "pbr"]
    out = {}
    for lab, tiers in (("core", ["core"]), ("core+extended", ["core", "extended"])):
        sub = df[df.tier.isin(tiers)]
        for col in cols:
            v = sub[col].dropna()
            out[(lab, col)] = {
                "n": len(v),
                "q25": v.quantile(0.25) if len(v) else None,
                "median": v.median() if len(v) else None,
                "q75": v.quantile(0.75) if len(v) else None,
            }
    return pd.DataFrame(out).T


if __name__ == "__main__":
    d = build()
    print(len(d), "rows written to peer_p3")
