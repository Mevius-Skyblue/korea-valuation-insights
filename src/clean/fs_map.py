"""Standard-account mapping, restatement comparison and consistency checks (pure pandas).

Mapping rule (config/account_map.yaml):
1. account_id exact match (ids list), statements in preference order (IS before CIS), lowest ord.
2. Name pattern only for rows whose id is NOT a standard taxonomy id (custom / '-표준계정코드 미사용-')
   or is on never_trust_ids. Reason: a row with a standard id already says what it is; a name rule
   must not override it (e.g. '지배기업소유주지분' appears for both profit and comprehensive income).
Accounts with no match stay unmapped and are reported; nothing is guessed.

Which column holds which period (verified on RF Materials responses, see report):
- FY report (11011): thstrm = year Y, frmtrm = year Y-1 (as shown in the later report = restated)
- Q1/H1/Q3 reports: income statement thstrm = 3 months, thstrm_add = year-to-date,
  frmtrm_q = prior-year same 3 months, frmtrm_add = prior-year YTD;
  cash flow thstrm = YTD, frmtrm_q = prior-year YTD (frmtrm is empty);
  balance sheet thstrm = period end, frmtrm = prior FY end (not used here).
"""

from __future__ import annotations

import os
import re

import pandas as pd

from src import yamlio
from src.collect.core import ROOT

PERIOD = {"11011": "FY", "11013": "Q1", "11012": "H1", "11014": "Q3"}
SECTION_SJ = {"income": ["IS", "CIS"], "balance": ["BS"], "cashflow": ["CF"]}
STD_COLS = [
    "corp_code",
    "fs_div",
    "fiscal_year",
    "period",
    "std_account",
    "amount",
    "version",
    "is_default",
    "rcept_no",
    "reprt_code",
    "value_column",
    "sj_div",
    "account_id",
    "account_nm",
    "map_rule",
    "source",
    "source_key",
    "fetched_at",
    "sign_fixed",
    "sign_rule",
]
STANDARD_ID = re.compile(r"^(ifrs-full|ifrs|dart)_")


def load_account_map(path=None) -> dict:
    p = path or ROOT / "config" / "account_map.yaml"
    with open(p, encoding="utf-8") as f:
        return yamlio.load(f)


def norm(s: str) -> str:
    return re.sub(r"\s+", "", s or "")


def _num(v):
    return None if v is None or (isinstance(v, float) and pd.isna(v)) else int(v)


SUBTOTALS = {  # balance-sheet subtotal rows that open a section (id or normalized name)
    "ifrs-full_CurrentAssets": "CA",
    "ifrs-full_NoncurrentAssets": "NCA",
    "ifrs-full_Assets": "A",
    "ifrs-full_CurrentLiabilities": "CL",
    "ifrs-full_NoncurrentLiabilities": "NCL",
    "ifrs-full_Liabilities": "L",
    "ifrs-full_Equity": "EQ",
    "ifrs-full_EquityAndLiabilities": "EL",
}
SUBTOTAL_NAMES = {
    "유동자산": "CA",
    "비유동자산": "NCA",
    "자산총계": "A",
    "유동부채": "CL",
    "비유동부채": "NCL",
    "부채총계": "L",
    "자본총계": "EQ",
    "부채와자본총계": "EL",
    "자본과부채총계": "EL",
}


def bs_sections(rows: pd.DataFrame) -> pd.Series:
    """Section of each BS row = label of the nearest preceding subtotal row by `ord`.

    DART lists a subtotal first and its items after it (e.g. 유동부채 35, items 36-43, 부채총계 44,
    비유동부채 45, items 46-...). Used to tell current from non-current when names are ambiguous
    (e.g. a current convertible bond labelled just '전환사채').
    """
    sec = pd.Series(None, index=rows.index, dtype=object)
    bs = rows[rows["sj_div"] == "BS"].sort_values("ord")
    cur = None
    for idx, r in bs.iterrows():
        lab = SUBTOTALS.get(r["account_id"]) or SUBTOTAL_NAMES.get(norm(r["account_nm"]))
        if lab:
            cur = lab
            sec[idx] = lab
        else:
            sec[idx] = cur
    return sec


VALUE_COLS = ["thstrm_num", "thstrm_add_num", "frmtrm_num", "frmtrm_q_num", "frmtrm_add_num"]


# ---------------------------------------------------------------- KVI2 R6-2c4a3: the balance sheet read row by row
# Why: match_row takes ONE row per account, and a row with a standard id outside the account map is never looked at by name, so
# borrowings split over several rows (사채 · 장기차입금 under newer ids) were read in part or as 0 without a word. The borrowings
# total therefore adds up EVERY borrowing row of the liabilities part; the single accounts stay as they are (the
# dilutive-securities code reads them). Rules: config/r6_2.yaml r6_2c4a3.rules 가 · 나.

# a leading number 「7.」 「(1)」 「Ⅱ.」 「가.」 and a closing note reference 「(주5,6)」 say nothing about the account
_LEAD_NO = re.compile(r"^(?:\(?\d{1,2}[.)]|\(?[IVX]{1,4}[.)]|[Ⅰ-Ⅻ][.)]?|\(?[가나다라마바사아자차카타파하][.)]|[①-⑳])+")
_NOTE_REF = re.compile(r"\(주석?[\d,.~]+\)$")
DEBT_WORD = re.compile(r"차입|사채|^유동성장기부채$")
DEBT_ID = re.compile(r"Borrowings|LoansReceived|BondsIssued")
# discounts, premiums, conversion adjustments (the derived formula handles those), accrued interest, derivatives, provisions, advances
NOT_DEBT = re.compile(r"할인발행차금|상환할증금|(?:전환권|교환권|신주인수권)(?:대가|조정)|미지급이자|파생|충당|선수금")
DEBT_PARTS = (
    "short_term_borrowings", "current_portion_ltd", "bonds_current", "bonds_noncurrent", "cb_current", "cb_noncurrent",
    "eb_current", "eb_noncurrent", "bw_current", "bw_noncurrent", "long_term_borrowings",
)  # fmt: skip
LEASE_PARTS = ("lease_liab_current", "lease_liab_noncurrent")
# rows printed as positive numbers that the total above them has taken off
OFFSET_ROW = re.compile(
    r"할인발행차금|할인차금|대손충당금|손실충당금|평가충당금|누계액|손상차손|(?:전환권|교환권|신주인수권)조정|보조금|사외적립자산"
)


def whole_rows() -> bool:
    """False with KVI_BS_OFF=1 (audits only): borrowings and financial assets are read as before R6-2c4a3."""
    return os.environ.get("KVI_BS_OFF") != "1"


def clean_name(s: str) -> str:
    """An account name without spaces, a leading number and a closing note reference."""
    return _NOTE_REF.sub("", _LEAD_NO.sub("", norm(s)))


def _fewest_totals(v: list[int], ends: dict, lo: int, goal: int, tol: int, to_end: bool):
    """Read the rows from `lo` on so that they add up to `goal`, each row k either as a line of its own or - when ends[k] knows
    where its parts stop - as a total whose parts are stepped over. The reading with the fewest totals wins.
    -> (where the reading stops, [the total rows used]) or None. to_end: every row must be used."""
    n = len(v)
    seen: dict[int, dict[int, tuple]] = {lo: {0: (0, None, None)}}  # position -> {sum so far: (totals, came from, total row)}
    for k in range(lo, n + 1):
        here = seen.get(k, {})
        if k > lo and (k == n or not to_end):
            hit = [(abs(s - goal) > 0, c, s) for s, (c, _f, _t) in here.items() if abs(s - goal) <= tol]
            if hit:
                used, at = [], (k, min(hit)[2])
                while at is not None:
                    _c, frm, tot = seen[at[0]][at[1]]
                    if tot is not None:
                        used.append(tot)
                    at = frm
                return k, used[::-1]
        if k == n:
            return None
        for s, (c, _f, _t) in here.items():
            for stop, tot in [(k + 1, None)] + ([(ends[k][0], k)] if k in ends else []):
                new = (c + (tot is not None), (k, s), tot)
                box = seen.setdefault(stop, {})
                if s + v[k] not in box or new[0] < box[s + v[k]][0]:
                    box[s + v[k]] = new
    return None


def section_tree(names: list[str], amounts: list, total) -> tuple[dict[int, int], int | None, bool]:
    """Total rows and their parts in one section of a balance sheet, found by making the section add up to its subtotal.
    -> ({row: the total row it is a part of}, row from which the section is over or None, whether the section was understood).
    A section whose rows simply add up has no totals. The second value: some tables print equity rows after the non-current
    assets, before the equity subtotal - they belong to no asset."""
    v = [int(a) if a is not None and not pd.isna(a) else 0 for a in amounts]
    if not v or total is None or pd.isna(total):
        return {}, None, True
    total = int(total)
    million = all(x % 1_000_000 == 0 for x in v)  # tables in 백만원 round every row
    if abs(sum(v) - total) <= (3_000_000 if million else 5_000):
        return {}, None, True
    v = [-x if x > 0 and OFFSET_ROW.search(clean_name(n)) else x for n, x in zip(names, v)]
    for tol in (1_000, 3_000) + ((3_000_000,) if million else ()):
        ends: dict[int, tuple] = {}
        for k in range(len(v) - 2, -1, -1):  # from the bottom, so a total can hold totals
            if v[k] > 0:
                got = _fewest_totals(v, ends, k + 1, v[k], tol, False)
                if got:
                    ends[k] = got
        for to_end in (True, False):
            got = _fewest_totals(v, ends, 0, total, tol, to_end)
            if got is None:
                continue
            parent: dict[int, int] = {}
            todo = list(got[1])
            while todo:
                k = todo.pop(0)
                parent.update({j: k for j in range(k + 1, ends[k][0])})
                todo += ends[k][1]
            return parent, (got[0] if got[0] < len(v) else None), True
    return {}, None, False


def not_counted(names: list[str], amounts: list, total, picked: set[int]) -> dict[int, int | None]:
    """Of the picked rows of one section, those that must not be added: {row: the picked total row that already holds it},
    None for a row after the end of the section. A section that does not add up falls back on the plain rule: the rows right
    after a picked row that sum to it (within 1,000 won) are its parts."""
    parent, over, ok = section_tree(names, amounts, total)
    out: dict[int, int | None] = {}
    for i in sorted(picked):
        if over is not None and i >= over:
            out[i] = None
            continue
        j = parent.get(i)
        while j is not None and j not in picked:
            j = parent.get(j)
        if j is not None:
            out[i] = j
    if ok:
        return out
    v = [int(a) if a is not None and not pd.isna(a) else 0 for a in amounts]
    v = [-x if x > 0 and OFFSET_ROW.search(clean_name(n)) else x for n, x in zip(names, v)]
    for i in sorted(picked):
        run = 0
        for j in range(i + 1, len(v)):
            run += v[j]
            if v[i] <= 0 or run > 1.05 * v[i] + 1_000:
                break
            if abs(run - v[i]) <= 1_000:
                out.update({k: i for k in range(i + 1, j + 1) if k in picked and i not in out})
                break
    return out


def is_borrowing_row(name: str, account_id: str | None) -> bool:
    """Rule 가 on one liability row: the name says 차입 · 사채 (or is 유동성장기부채) or the standard id is a borrowing."""
    nm = clean_name(name)
    return bool(DEBT_WORD.search(nm) or DEBT_ID.search(account_id or "")) and not NOT_DEBT.search(nm)


def debt_rows(rows: pd.DataFrame, today: set, col: str, fin: dict | None = None) -> dict:
    """One balance sheet, one value column -> {'add': [(name, 원)], 'less': [(name, 원)]} against the rows the account map picks,
    and 'seen': the index labels of every row that is in the total (by itself or under a counted total row).
    rows: the report with `_sec` (bs_sections); today: index labels of the picked borrowing rows; fin: the account_map
    `financial_liabilities` entry of the company (rule 나) whose rows count in full."""
    bs = rows[rows["sj_div"] == "BS"].sort_values("ord")
    pats = [re.compile(p) for p in (fin or {}).get("rows", [])] if (fin or {}).get("part") == "all" else []
    parts: dict[str, list] = {"CL": [], "NCL": [], "L": [], "EL": []}  # L · EL: a table without the current / non-current subtotals
    head: dict[str, int | None] = {}
    for ix, sec, i, n, x in zip(bs.index, bs["_sec"], bs["account_id"], bs["account_nm"], bs[col]):
        if sec not in parts:
            continue
        if SUBTOTALS.get(i) or SUBTOTAL_NAMES.get(norm(n)):
            head.setdefault(sec, _num(x))
        else:
            parts[sec].append((ix, i, n, _num(x)))
    add, less, seen = [], [], set()
    for sec, items in parts.items():
        pick = {
            k
            for k, (ix, i, n, _v) in enumerate(items)
            if ix in today or is_borrowing_row(n, i) or any(p.search(clean_name(n)) for p in pats)
        }
        if not pick:
            continue
        gone = not_counted([x[2] for x in items], [x[3] for x in items], head.get(sec), pick)
        for k in sorted(pick):
            ix, _i, n, v = items[k]
            seen.add(ix)
            if v and k in gone and ix in today:
                less.append((clean_name(n), v))
            elif v and k not in gone and ix not in today:
                add.append((clean_name(n), v))
    return {"add": add, "less": less, "seen": seen}


def used_rows(rows: pd.DataFrame, amap: dict, corp: str) -> set:
    """Index labels of the balance-sheet rows of ONE report (with `_sec`) that some standard account uses: the picked row of
    every balance account and every row in the borrowings total. For the reading check (src/valuation/peer_p3.unread_rows)."""
    new = whole_rows() and corp not in (amap.get("keep_earlier_reading") or {})
    never, spec = set(amap.get("never_trust_ids", [])), (with_added(amap) if new else amap)["balance"]
    hit = {a: m[0].name for a, s in spec.items() if (m := match_row(rows, s, SECTION_SJ["balance"], never))}
    used = set(hit.values())
    if new:
        fin = (amap.get("financial_liabilities") or {}).get(corp)
        used |= debt_rows(rows, {ix for a, ix in hit.items() if a in DEBT_PARTS}, "thstrm_num", fin)["seen"]
        if fin and fin.get("part") == "note":  # the borrowings part of these rows is in the total (note_debt)
            pats = [re.compile(p) for p in fin["rows"]]
            used |= {i for i, n in zip(rows.index, rows["account_nm"]) if any(p.search(clean_name(n)) for p in pats)}
    return used


def note_debt(fin: dict | None, fs_div: str, year: int, period: str) -> list[tuple[str, int]]:
    """Rule 나, a company whose note splits the 「금융부채」 rows: the borrowings part of that period, from the config (원)."""
    v = ((fin or {}).get("borrowings") or {}).get(fs_div, {}).get(f"{period}{year}")
    return [(f"금융부채 중 차입금·사채({(fin or {}).get('label', '주석')})", int(sum(v)))] if v else []


# Rule ⓐ (r6_2.yaml fixes R62C4A3-F4): every row of the cash-flow statement that buys tangible or intangible assets. A statement
# may print 「유형자산의취득」 and, beside it, 「건설중인자산의취득」 or 「기타무형자산의취득」; one row per account read a part of the CAPEX.
BUYS = re.compile(r"취득|증가|구입|매입|출원")
TANGIBLE = re.compile(
    r"유형자산|유무형자산|토지|입목|건물|구축물|기계장치|기계의|방송기계|차량|공구|공기구|비품|집기|시설장치|전기시설|건설중인자산(?!\(무형\))|"
    r"수신장치|인터넷\S*장비|연구기자재|금형|선박|항공기|임차\S*개량"
)
INTANGIBLE = re.compile(
    r"무형자산|\(무형\)|개발비|산업재산권|특허권|소프트웨어|회원권|상표권|저작권|디자인권|지적재산권|판권|가입권|방송프로그램|라이[선센]스|콘텐츠|컨텐츠"
)
TANGIBLE_ID = re.compile(r"PurchaseOf(?:Other)?PropertyPlantAndEquipment|PurchaseOf(?:Land|Buildings?|Structures?|Machinery|Vehicles|ConstructionInProgress)\b")
INTANGIBLE_ID = re.compile(r"PurchaseOf(?:Other)?IntangibleAssets")
# capitalised borrowing costs, advances, payables, net rows, business combinations, goodwill (but not 「영업권 이외의 무형자산」),
# assets counted elsewhere (right-of-use, investment property) and grants - none of them is the purchase itself
NOT_CAPEX = re.compile(
    r"차입원가|선급|미지급|매각|처분|감소|순증감|순취득|환입|환급|폐기|사업결합|합병|연결범위|영업양수|사업양수|종속기업|관계기업|공동기업|투자부동산|"
    r"사용권|리스(?!개량)|보증금|금융|대여금|보조금|회수|기타(?:비)?유동자산|영업권(?!이외|을제외)"
)
CF_SUBTOTALS = {  # cash-flow subtotals (they open their part): is it the investing part
    "ifrs-full_CashFlowsFromUsedInOperatingActivities": False,
    "ifrs-full_CashFlowsFromUsedInInvestingActivities": True,
    "ifrs-full_CashFlowsFromUsedInFinancingActivities": False,
}
# Rule ⓒ: the revenue row of a statement that files it as gross profit
REVENUE_NAME = re.compile(r"^영업수익(?:\((?:매출|매출액)\))?$")


def revenue_filed_as_gross_profit(rows: pd.DataFrame) -> tuple[pd.Series, str] | None:
    """「영업수익」 with the id ifrs-full_GrossProfit (대웅 · 카카오 separate · 스카이라이프). Asked only when no revenue row was found."""
    inc = rows[rows["sj_div"].isin(SECTION_SJ["income"]) & (rows["account_id"] == "ifrs-full_GrossProfit")]
    hit = inc[[bool(REVENUE_NAME.search(clean_name(n))) for n in inc["account_nm"]]]
    if hit.empty:
        return None
    r = hit.assign(_sj=hit["sj_div"].map({s: i for i, s in enumerate(SECTION_SJ["income"])})).sort_values(["_sj", "ord"]).iloc[0]
    return r, "nm:영업수익 (filed as ifrs-full_GrossProfit)"


def capex_kind(name: str, account_id: str | None) -> str | None:
    """'capex_ppe' / 'capex_intangibles' for a row that buys tangible / intangible assets, else None. The name decides; a name
    that says neither (「위성수신장치」 under an unknown word, 「배출권」) goes by its standard id."""
    nm = clean_name(name)
    if not BUYS.search(nm) or NOT_CAPEX.search(nm):
        return None
    if re.search(r"유무형", nm):
        return "capex_ppe"
    if INTANGIBLE.search(nm) or re.search(r"건설중인무형", nm):
        return "capex_intangibles"
    if TANGIBLE.search(nm):
        return "capex_ppe"
    i = account_id or ""
    return "capex_intangibles" if INTANGIBLE_ID.search(i) else "capex_ppe" if TANGIBLE_ID.search(i) else None


def capex_rows(rows: pd.DataFrame, std: str, today: tuple[pd.Series, str] | None) -> tuple[pd.Series, str] | None:
    """The purchases of one kind (std = capex_ppe or capex_intangibles) in one cash-flow statement added up, like match_row:
    (row, rule) or None. today: what the account map picks - kept when no other row is found, and counted when it is a row of
    its own that the words do not know (a net row 「유형자산의매각(취득)」 filed as a purchase). A total row directly followed by its
    parts counts once. Outflows are printed + or - even within one statement, so every row counts with its size."""
    cf = rows[rows["sj_div"] == "CF"].sort_values("ord")
    one_row = today is not None and not today[1].startswith("sum:")  # the account map picked one row (not its per-asset fallback)
    kinds, investing = {}, True  # a table whose subtotals have no standard id stays one block
    for ix, i, n in zip(cf.index, cf["account_id"], cf["account_nm"]):
        if i in CF_SUBTOTALS:
            investing = CF_SUBTOTALS[i]
        k = capex_kind(n, i)
        if k and (investing or re.search(r"취득|구입|매입", clean_name(n))):  # 「…의 증가」 also names working-capital changes
            kinds[ix] = k
    if one_row and today[0].name not in kinds:
        kinds[today[0].name] = std
    pick = [ix for ix in cf.index if ix in kinds]
    size = {ix: abs(_num(cf.at[ix, "thstrm_num"]) or 0) for ix in pick}
    parts: set = set()
    for a, ix in enumerate(pick):  # a total row directly followed by its parts (two or more; rounding: 1,000 won from 10 million won up)
        run, tol = 0, min(1_000, size[ix] // 10_000)
        for b in range(a + 1, len(pick) if size[ix] and ix not in parts else 0):
            run += size[pick[b]]
            if run >= size[ix] - tol:
                if run <= size[ix] + tol and b > a + 1:  # one row of the same amount is another purchase, not a part
                    parts |= set(pick[a + 1 : b + 1])
                break
    use = [ix for ix in pick if kinds[ix] == std and ix not in parts]
    if not use:
        return None if pick else today  # every row is of the other kind (or a part): the row must not count in both
    if one_row and use == [today[0].name]:
        return today
    got = cf.loc[use]
    r = got.iloc[0].copy()
    for c in VALUE_COLS:
        if c in got:
            vals = [abs(v) for v in (_num(x) for x in got[c]) if v is not None]
            r[c] = sum(vals) if vals else None
    if len(use) > 1:
        r["account_id"], r["account_nm"] = None, "+".join(norm(x) for x in got["account_nm"])[:200]
    new = (r, f"sum:{len(use)} parts" if len(use) > 1 else f"row:{norm(got.iloc[0]['account_nm'])}")
    if today is not None and all(abs(_num(today[0].get(c)) or 0) == (_num(r.get(c)) or 0) for c in VALUE_COLS if c in got):
        return today  # the same amounts as today: the record stays as it was
    return new


def note_leases(amap: dict, corp: str, fs_div: str, year: int, period: str, read: int) -> dict:
    """Rule ⓑ (R62C4A3-F4): the lease liabilities of a company that prints them inside 「기타금융부채」, from the company table of the
    account map, as {'add': [(name, 원)], 'less': []} for whole_sum. read: what the balance sheet's own lease rows already gave -
    only the missing part is added."""
    t = (amap.get("leases_in_notes") or {}).get(corp) or {}
    v = (t.get("amounts") or {}).get(fs_div, {}).get(f"{period}{year}")
    miss = (int(sum(v)) * int(t.get("unit", 1)) if v else 0) - int(read)
    return {"add": [("기타금융부채 중 리스부채(주석)", miss)] if v and miss > 0 else [], "less": []}


def with_added(amap: dict) -> dict:
    """The account map with the `added` ids / names behind the earlier ones (KVI2 R6-2c4a3: interest paid · lease liabilities)."""
    out = {k: (dict(v) if k in ("income", "balance", "cashflow") else v) for k, v in amap.items()}
    for sec, accts in (amap.get("added") or {}).items():
        for a, more in accts.items():
            sp = dict(out[sec][a])
            for k in ("ids", "names"):
                sp[k] = list(sp.get(k, [])) + list(more.get(k, []))
            out[sec][a] = sp
    return out


def match_row(rows: pd.DataFrame, spec: dict, sj_order: list[str], never_trust: set) -> tuple[pd.Series, str] | None:
    """Pick the row for one std account from one report's rows. Returns (row, rule) or None.

    - ids are tried in the listed order (first id = preferred definition), then lowest ord
    - `section` (BS only) keeps rows under that subtotal (column _sec, from bs_sections)
    - `sum: true` adds up every matching row (e.g. contra accounts split by section)
    - `abs: true` stores absolute values (contra accounts some filers show as negative)
    """
    cand = rows[rows["sj_div"].isin(sj_order)].copy()
    if spec.get("section") and "_sec" in cand:
        cand = cand[cand["_sec"] == spec["section"]]
    if cand.empty:
        return None
    cand["_sj"] = cand["sj_div"].map({s: i for i, s in enumerate(sj_order)})
    cand = cand.sort_values(["_sj", "ord"])
    ids = [i for i in spec.get("ids", []) if i not in never_trust]
    hit, rule = None, None
    for i in ids:
        h = cand[cand["account_id"] == i]
        if len(h):
            hit, rule = h, f"id:{i}"
            break
    if hit is None:
        eligible = cand[~cand["account_id"].fillna("").str.match(STANDARD_ID) | cand["account_id"].isin(never_trust)]
        for pat in spec.get("names", []):
            h = eligible[eligible["account_nm"].map(lambda s: re.search(pat, norm(s)) is not None)]  # noqa: B023 - called within this loop iteration
            if len(h):
                hit, rule = h, f"nm:{pat}"
                break
    if hit is None and spec.get("fallback"):
        fb = spec["fallback"]
        pats = fb.get("names", [])
        elig = ~cand["account_id"].fillna("").str.match(STANDARD_ID) | cand["account_id"].isin(never_trust)
        by_nm = cand["account_nm"].map(lambda s: any(re.search(p, norm(s)) for p in pats))
        h = cand[cand["account_id"].isin(fb.get("ids", [])) | (elig & by_nm)]
        if len(h):
            r = h.iloc[0].copy()
            for c in VALUE_COLS:
                if c in h:
                    vals = [v for v in (_num(x) for x in h[c]) if v is not None]
                    r[c] = sum(vals) if vals else None
            r["account_id"], r["account_nm"] = None, "+".join(norm(x) for x in h["account_nm"])[:200]
            return r, f"sum:{len(h)} parts"
    if hit is None:
        return None
    r = hit.iloc[0].copy()
    if spec.get("sum") and len(hit) > 1:
        for c in VALUE_COLS:
            if c in hit:
                vals = [_num(v) for v in hit[c]]
                vals = [v for v in vals if v is not None]
                r[c] = sum(vals) if vals else None
        rule += f" (sum of {len(hit)})"
    if spec.get("abs"):
        for c in VALUE_COLS:
            if c in r and _num(r[c]) is not None:
                r[c] = abs(_num(r[c]))
    if spec.get("section"):
        rule += f" [{spec['section']}]"
    return r, rule


def _values(section: str, period: str, r: pd.Series, year: int) -> list[tuple]:
    """(fiscal_year, period, amount, version, value_column) read from one matched row."""
    out = []
    if period == "FY":
        out.append((year, "FY", r["thstrm_num"], "asis", "thstrm"))
        out.append((year - 1, "FY", r["frmtrm_num"], "restated", "frmtrm"))
    elif section == "income":
        cur = r["thstrm_add_num"] if _num(r.get("thstrm_add_num")) is not None else r["thstrm_num"]
        col = "thstrm_add" if _num(r.get("thstrm_add_num")) is not None else "thstrm"
        out.append((year, period, cur, "asis", col))
        if _num(r.get("frmtrm_add_num")) is not None:
            out.append((year - 1, period, r["frmtrm_add_num"], "restated", "frmtrm_add"))
        elif period == "Q1":
            out.append((year - 1, period, r.get("frmtrm_q_num"), "restated", "frmtrm_q"))
    elif section == "cashflow":
        out.append((year, period, r["thstrm_num"], "asis", "thstrm"))
        out.append((year - 1, period, r.get("frmtrm_q_num"), "restated", "frmtrm_q"))
    else:  # balance, quarter: period-end only
        out.append((year, period, r["thstrm_num"], "asis", "thstrm"))
    return [(y, p, _num(a), v, c) for y, p, a, v, c in out if _num(a) is not None]


def build_std(raw: pd.DataFrame, amap: dict, extra: pd.DataFrame | None = None) -> pd.DataFrame:
    """fs_raw rows -> fs_std rows (mapped + derived), with is_default = latest report.

    `extra`: rows already in fs_std shape from other sources (D&A from notes) added before deriving.
    """
    never = set(amap.get("never_trust_ids", []))
    recs = []
    wide = with_added(amap) if whole_rows() else amap
    earlier = amap.get("keep_earlier_reading") or {}  # RF / JW: their models keep the reading they were built with
    debts: dict[tuple, dict] = {}  # (company, basis, year, period, version, receipt) -> borrowing rows beside the account map's
    leases: dict[tuple, dict] = {}  # the same for the lease liabilities that a company prints inside 「기타금융부채」
    for (corp, year, reprt, fs_div, rcept), rows in raw.groupby(["corp_code", "bsns_year", "reprt_code", "fs_div", "rcept_no"]):
        period = PERIOD[reprt]
        meta = rows.iloc[0]
        rows = rows.assign(_sec=bs_sections(rows)).reset_index(drop=True)
        new_reading = whole_rows() and corp not in earlier
        today = set()  # the balance-sheet rows the account map picks as borrowings
        first, as_gross = len(recs), None  # as_gross: the revenue row this statement files as gross profit
        for section, accounts in ((s, (wide if new_reading else amap)[s]) for s in ("income", "balance", "cashflow")):
            for std, spec in accounts.items():
                m = match_row(rows if as_gross is None else rows.drop(index=as_gross), spec, SECTION_SJ[section], never)
                if new_reading and std == "revenue" and m is None:
                    m = revenue_filed_as_gross_profit(rows)
                    as_gross = None if m is None else m[0].name
                elif new_reading and std in ("capex_ppe", "capex_intangibles"):
                    m = capex_rows(rows, std, m)
                if m is None:
                    continue
                r, rule = m
                if std in DEBT_PARTS:
                    today.add(r.name)
                for fy, per, amt, ver, col in _values(section, period, r, int(year)):
                    recs.append(
                        {
                            "corp_code": corp,
                            "fs_div": fs_div,
                            "fiscal_year": fy,
                            "period": per,
                            "std_account": std,
                            "amount": amt,
                            "version": ver,
                            "rcept_no": rcept,
                            "reprt_code": reprt,
                            "value_column": col,
                            "sj_div": r["sj_div"],
                            "account_id": r["account_id"],
                            "account_nm": r["account_nm"],
                            "map_rule": rule,
                            "source": "DART fnlttSinglAcntAll",
                            "source_key": rcept,
                            "fetched_at": meta["fetched_at"],
                        }
                    )
        if new_reading:
            fin = (amap.get("financial_liabilities") or {}).get(corp)
            for col, fy, ver in (("thstrm", int(year), "asis"), ("frmtrm", int(year) - 1, "restated")):
                if ver == "restated" and period != "FY":  # an interim balance sheet: period end only (as _values)
                    continue
                d = debt_rows(rows, today, f"{col}_num", fin)
                d["add"] += note_debt(fin, fs_div, fy, period)
                read = sum(x["amount"] for x in recs[first:] if x["std_account"] in LEASE_PARTS and x["version"] == ver)
                for acct, box, f in (("total_debt", debts, d), ("lease_liabilities", leases, note_leases(amap, corp, fs_div, fy, period, read))):
                    if f["add"] or f["less"]:
                        f["base"] = {
                            "corp_code": corp, "fs_div": fs_div, "fiscal_year": fy, "period": period, "version": ver, "rcept_no": rcept,
                            "std_account": acct, "reprt_code": reprt, "value_column": col, "sj_div": None, "account_id": None,
                            "account_nm": None, "source": "DART fnlttSinglAcntAll", "source_key": rcept, "fetched_at": meta["fetched_at"],
                        }  # fmt: skip
                        box[(corp, fs_div, fy, period, ver, rcept)] = f
    std = pd.DataFrame(recs)
    if extra is not None and len(extra):
        std = pd.concat([std, extra], ignore_index=True)
    std = normalize_signs(std, amap.get("sign_rules", {}))
    if std.empty:
        return pd.DataFrame(columns=STD_COLS)
    whole = whole_sum(whole_sum(derive(std, amap.get("derived", {})), debts, "total_debt"), leases, "lease_liabilities")
    std = pd.concat([std, whole], ignore_index=True)
    key = ["corp_code", "fs_div", "fiscal_year", "period", "std_account"]
    latest = std.groupby(key)["rcept_no"].transform("max")
    std["is_default"] = std["rcept_no"] == latest
    return std[STD_COLS]


def normalize_signs(std: pd.DataFrame, rules: dict, tol: int = 1) -> pd.DataFrame:
    """Put sign-convention-dependent accounts on one convention and flag every changed row.

    income_tax  : expense positive. Decided by the identity pretax - tax = net income of the same
                  report/period/version; if instead pretax + tax = net income, the sign is flipped.
                  (RF 2025 H1: the filing's XBRL had the sign reversed against the printed statement.)
    outflow_abs : cash-flow outflow lines (capex, dividends, interest paid) stored as positive magnitudes.
    """
    if std.empty:
        return std
    std = std.copy()
    std["sign_fixed"] = False
    std["sign_rule"] = None
    if rules.get("income_tax_identity", True):
        key = ["corp_code", "fs_div", "fiscal_year", "period", "version", "rcept_no"]
        piv = std[std.std_account.isin(["pretax_income", "income_tax", "net_income"])].pivot_table(
            index=key, columns="std_account", values="amount", aggfunc="first"
        )
        for idx, r in piv.dropna(subset=[c for c in ("pretax_income", "income_tax", "net_income") if c in piv]).iterrows():
            if not all(c in r for c in ("pretax_income", "income_tax", "net_income")):
                continue
            pt, tx, ni = int(r.pretax_income), int(r.income_tax), int(r.net_income)
            if abs(pt - tx - ni) > tol and abs(pt + tx - ni) <= tol and tx != 0:
                m = std.std_account == "income_tax"
                for k, v in zip(key, idx):
                    m &= std[k] == v
                std.loc[m, "amount"] = -std.loc[m, "amount"]
                std.loc[m, "sign_fixed"] = True
                std.loc[m, "sign_rule"] = "income_tax: pretax - tax = net income"
    for acct in rules.get("outflow_abs", []):
        m = (std.std_account == acct) & (std.amount < 0)
        std.loc[m, "amount"] = -std.loc[m, "amount"]
        std.loc[m, "sign_fixed"] = True
        std.loc[m, "sign_rule"] = f"{acct}: outflow stored as positive"
    return std


def whole_sum(derived: pd.DataFrame, debts: dict[tuple, dict], account: str) -> pd.DataFrame:
    """One derived sum (total_debt · lease_liabilities) with the rows the account map did not pick added, and the rows a picked
    total already holds taken off. Every row used is named in map_rule. A report whose rows were all unread gets a row."""
    if not debts:
        return derived
    out = derived.copy()
    at = {}
    if len(out):
        td = out[out["std_account"] == account]
        cols = ["corp_code", "fs_div", "fiscal_year", "period", "version", "rcept_no"]
        at = {tuple(k): i for i, k in zip(td.index, td[cols].itertuples(index=False, name=None))}
    new = []
    for key, d in debts.items():
        diff = sum(a for _, a in d["add"]) - sum(a for _, a in d["less"])
        words = "".join(f" + 줄 {n}" for n, _ in d["add"]) + "".join(f" - 합계 줄에 든 {n}" for n, _ in d["less"])
        if key in at:
            i = at[key]
            out.loc[i, "amount"] = int(out.loc[i, "amount"]) + diff
            out.loc[i, "map_rule"] = out.loc[i, "map_rule"] + words
        else:
            new.append({**d["base"], "amount": diff, "map_rule": "derived:" + words.removeprefix(" + ")})
    return pd.concat([out, pd.DataFrame(new)], ignore_index=True) if new else out


def derive(std: pd.DataFrame, rules: dict) -> pd.DataFrame:
    """Derived accounts (sums) per (report, period, version). Required parts must exist."""
    out = []
    grp = ["corp_code", "fs_div", "fiscal_year", "period", "version", "rcept_no"]
    for keys, g in std.groupby(grp):
        vals = dict(zip(g["std_account"], g["amount"]))
        first = g.iloc[0]
        for name, rule in rules.items():
            req, opt, sub = rule.get("required", []), rule.get("optional", []), rule.get("subtract", [])
            if any(k not in vals for k in req) or not any(k in vals for k in req + opt):
                continue
            parts = [k for k in req + opt if k in vals]
            minus = [k for k in sub if k in vals]
            amount = sum(int(vals[k]) for k in parts) - sum(abs(int(vals[k])) for k in minus)
            out.append(
                {
                    **dict(zip(grp, keys)),
                    "std_account": name,
                    "amount": amount,
                    "reprt_code": first["reprt_code"],
                    "value_column": first["value_column"],
                    "sj_div": None,
                    "account_id": None,
                    "account_nm": None,
                    "map_rule": "derived:" + " + ".join(parts) + "".join(f" - {k}" for k in minus),
                    "source": first["source"],
                    "source_key": first["source_key"],
                    "fetched_at": first["fetched_at"],
                }
            )
    return pd.DataFrame(out)


# ---------------------------------------------------------------- restatement

RS_COLS = [
    "corp_code",
    "fs_div",
    "fiscal_year",
    "period",
    "sj_div",
    "account_id",
    "account_nm",
    "std_account",
    "amount_asis",
    "rcept_no_asis",
    "amount_restated",
    "rcept_no_restated",
    "diff",
    "diff_pct",
    "flag",
]


def restatements(raw: pd.DataFrame, std: pd.DataFrame, threshold: float = 0.005) -> pd.DataFrame:
    """Account-level: report Y current-period value vs report Y+1 prior-period value."""
    base = raw[raw["sj_div"].isin(["IS", "CIS", "BS", "CF"])].copy()
    base["nm"] = base["account_nm"].map(norm)
    base["period"] = base["reprt_code"].map(PERIOD)
    k = ["corp_code", "fs_div", "period", "sj_div", "account_id", "nm", "account_detail"]
    base = base.sort_values("ord").drop_duplicates(k + ["bsns_year"])
    is_q = base["period"].ne("FY")
    is_q_income = is_q & base["sj_div"].isin(["IS", "CIS"])
    base["cur"] = base["thstrm_num"].where(~is_q_income, base["thstrm_add_num"])
    base["prev"] = base["frmtrm_num"].where(~is_q_income, base["frmtrm_add_num"])
    base.loc[is_q & base["sj_div"].eq("CF"), "prev"] = base["frmtrm_q_num"]
    # quarter balance sheets compare to the prior FY end, not the same quarter -> skip
    base = base[~(base["period"].ne("FY") & base["sj_div"].eq("BS"))]
    a = base[k + ["bsns_year", "account_nm", "cur", "rcept_no"]].rename(
        columns={"cur": "amount_asis", "rcept_no": "rcept_no_asis"}
    )
    b = base[k + ["bsns_year", "prev", "rcept_no"]].rename(columns={"prev": "amount_restated", "rcept_no": "rcept_no_restated"})
    b["bsns_year"] = b["bsns_year"] - 1
    m = a.merge(b, on=k + ["bsns_year"], how="inner")
    m = m[m["amount_asis"].notna() & m["amount_restated"].notna()]
    if m.empty:
        return pd.DataFrame(columns=RS_COLS)
    m["amount_asis"] = m["amount_asis"].astype("int64")
    m["amount_restated"] = m["amount_restated"].astype("int64")
    m["diff"] = m["amount_restated"] - m["amount_asis"]
    m["diff_pct"] = [d / abs(x) if x else (0.0 if d == 0 else float("inf")) for d, x in zip(m["diff"], m["amount_asis"])]
    m["flag"] = m["diff_pct"].abs() > threshold
    lab = std[std["version"] == "asis"][
        ["corp_code", "fs_div", "fiscal_year", "period", "sj_div", "account_id", "account_nm", "std_account"]
    ].drop_duplicates()
    lab["nm"] = lab["account_nm"].map(norm)
    m = m.rename(columns={"bsns_year": "fiscal_year"}).merge(
        lab.drop(columns="account_nm"),
        on=["corp_code", "fs_div", "fiscal_year", "period", "sj_div", "account_id", "nm"],
        how="left",
    )
    return m[RS_COLS]


# ---------------------------------------------------------------- unmapped + checks


def unmapped(raw: pd.DataFrame, std: pd.DataFrame, rcept_no: str, fs_div: str) -> pd.DataFrame:
    """Rows of one report (IS/CIS/BS/CF) not used by any std account, largest |amount| first."""
    rows = raw[(raw["rcept_no"] == rcept_no) & (raw["fs_div"] == fs_div) & raw["sj_div"].isin(["IS", "CIS", "BS", "CF"])]
    used = std[(std["rcept_no"] == rcept_no) & (std["fs_div"] == fs_div) & std["account_id"].notna()]
    used_keys = set(zip(used["sj_div"], used["account_id"], used["account_nm"]))
    cur = rows["thstrm_add_num"].where(rows["thstrm_add_num"].notna(), rows["thstrm_num"])
    out = rows.assign(amount=cur)[["sj_div", "account_id", "account_nm", "amount"]]
    out = out[[k not in used_keys for k in zip(out["sj_div"], out["account_id"], out["account_nm"])]]
    out = out.assign(abs_amount=out["amount"].map(lambda v: abs(int(v)) if v is not None and not pd.isna(v) else -1))
    return out.sort_values("abs_amount", ascending=False).drop(columns="abs_amount")


def pivot_default(std: pd.DataFrame) -> pd.DataFrame:
    """Default values as a wide table: index (corp, fs_div, year, period), columns std accounts."""
    d = std[std["is_default"]]
    return d.pivot_table(
        index=["corp_code", "fs_div", "fiscal_year", "period"], columns="std_account", values="amount", aggfunc="first"
    )


def checks(std: pd.DataFrame, tol_won: int = 1) -> pd.DataFrame:
    """Consistency checks on default values. Returns one row per (period, check)."""
    w = pivot_default(std)
    res = []

    def add(idx, name, lhs, rhs, note=""):
        if lhs is None or rhs is None or pd.isna(lhs) or pd.isna(rhs):
            return
        res.append(
            {
                "corp_code": idx[0],
                "fs_div": idx[1],
                "fiscal_year": idx[2],
                "period": idx[3],
                "check": name,
                "lhs": int(lhs),
                "rhs": int(rhs),
                "diff": int(lhs - rhs),
                "ok": abs(lhs - rhs) <= tol_won,
                "note": note,
            }
        )

    g = lambda row, c: row.get(c) if c in row and not pd.isna(row.get(c)) else None  # noqa: E731
    for idx, row in w.iterrows():
        ta, tl, te = g(row, "total_assets"), g(row, "total_liabilities"), g(row, "total_equity")
        if ta is not None and tl is not None and te is not None:
            add(idx, "assets = liabilities + equity", ta, tl + te)
        ep, nci = g(row, "equity_parent"), g(row, "nci")
        if te is not None and ep is not None:
            add(idx, "equity = parent + NCI", te, ep + (nci or 0), "" if nci is not None else "NCI missing -> 0")
        cb, cc, ce = g(row, "cash_begin"), g(row, "cash_change"), g(row, "cash_end")
        if cb is not None and cc is not None and ce is not None:
            add(idx, "cash begin + change = end (CF)", cb + cc, ce)
        cash = g(row, "cash")
        if ce is not None and cash is not None:
            add(idx, "CF cash end = BS cash", ce, cash)
    # cash end of year Y-1 = cash begin of year Y (FY)
    for idx, row in w.iterrows():
        if idx[3] != "FY":
            continue
        prev = (idx[0], idx[1], idx[2] - 1, "FY")
        if prev in w.index:
            add(idx, "cash begin = prior FY cash end", g(row, "cash_begin"), g(w.loc[prev], "cash_end"))
    return pd.DataFrame(res)


def quarter_checks(raw: pd.DataFrame, tol_won: int = 1) -> pd.DataFrame:
    """Income statement: reported 3-month value (thstrm) of H1/Q3 reports = YTD(this) - YTD(previous quarter).

    Validates that thstrm_add is year-to-date, which LTM and Q4 = FY - Q3ytd rely on.
    """
    inc = raw[raw["sj_div"].isin(["IS", "CIS"])].copy()
    inc["period"] = inc["reprt_code"].map(PERIOD)
    # EPS is not additive across quarters (share count changes) -> excluded
    inc = inc[inc["period"].isin(["Q1", "H1", "Q3"]) & ~inc["account_id"].str.contains("EarningsLossPerShare", na=False)]
    inc = inc.sort_values("ord")
    k = ["corp_code", "fs_div", "bsns_year", "sj_div", "account_id", "account_detail"]
    inc = inc.drop_duplicates(k + ["period", "account_nm"])
    inc["nm"] = inc["account_nm"].map(norm)
    ytd = inc.pivot_table(index=k, columns="period", values="thstrm_add_num", aggfunc="first")
    three = inc.pivot_table(index=k, columns="period", values="thstrm_num", aggfunc="first")
    res = []
    for cur, prev in (("H1", "Q1"), ("Q3", "H1")):
        if cur not in ytd or prev not in ytd or cur not in three:
            continue
        df = pd.DataFrame({"ytd_cur": ytd[cur], "ytd_prev": ytd[prev], "three": three[cur]}).dropna()
        df["diff"] = df["three"] - (df["ytd_cur"] - df["ytd_prev"])
        df["ok"] = df["diff"].abs() <= tol_won
        df["check"] = f"{cur} 3m = {cur}ytd - {prev}ytd"
        res.append(df.reset_index())
    return pd.concat(res, ignore_index=True) if res else pd.DataFrame()
