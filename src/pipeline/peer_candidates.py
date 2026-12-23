"""KVI2 R6-2b2 (config/r6_2.yaml r6_2b2): 「검토 후보(미포함)」 for a target whose peer selection is short (peer_screen.short).

The selection rule itself (draft_peers.select_peers) is unchanged. For a short target this module proposes companies the
evaluator may pick in 「피어 직접 지정」, each with the rule that found it and the evidence. Candidates live in the draft key
`peer_candidates` and in their own DB tables (beta_<code>_cand, peer_<code>_c3_cand, peer_<code>_cand); the default value
uses the selected peers only, so nothing changes until a person picks one.

    A1  holding-type target (KSIC 64992 / 649, or holding_like): the industry of its main subsidiaries (타법인 출자현황:
        stake >= 20 %, 경영참여, by book value until 50 % of the book or 2 subsidiaries) -> select_peers on that industry
    A2  loss-making target (3-year operating profit not all > 0): same-industry companies dropped by the profit test only
    A3  other short targets: companies dropped by ONE condition - the profit test, or the market-cap band (0.05 ~ 20 ×)

    find(dart, f, univ, rules, screen, calls)   -> (candidates, record)   rule A1 -> A2 -> A3, at most 5, nearest cap first
    attach(code, dart)                          the candidates of an existing draft: data loaded, inserted as text into the
                                                draft config (other bytes unchanged), candidate tables built
    build_tables(cfg_path, cfg)                 the candidate DB tables (same builders as the draft's tables)
    DryDart                                     cache-only DART client: counts the calls a run would need (measurement)

Why candidates and not automatic peers: valuation practice (IVS 105 market approach, multi-business companies valued by
segment, loss-making companies by revenue multiples) asks for a person's judgement of similarity; a rule should show the
evidence and leave the choice to the evaluator.
"""

from __future__ import annotations

import gzip
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from src import yamlio
from src.collect.core import ROOT

RULES = {"A1", "A2", "A3"}  # switches (config/r6_2.yaml r6_2b2.candidate.switches)
MAX_CANDIDATES = 5
HOLDING_KSIC = ("649",)  # 649 covers 64992 (비금융 지주회사)
SUB_STAKE = 20.0  # % 기말 지분율
SUB_PURPOSE = re.compile(r"경영|사업|종속|자회사")  # R62B2-F1: 경영참여 · 경영참가 · 사업영위 · 종속회사 …
NOTE = re.compile(r"\((?:주\s*\d[^)]*|구[.\s][^)]*|[^)]*참조|\*[^)]*)\)")  # R62B2-F2: (주1,2) (구.세하㈜) (주1 참조)
PREF = re.compile(r"\(우\)|우선주")  # a preferred-share row of a subsidiary already listed
SPELL = (("에프앤비", "f&b"),)  # R62B2-F2: Korean spelling of the letters in the DART corp list name (동원에프앤비 = 동원F&B)
SUB_CUM = 0.50  # cumulative share of the book value
SUB_MAX = 2
SUB_MIN = 0.10  # R62B2-F3: a subsidiary under 10 % of the investment book value is not a main subsidiary
SUB_WALK = 6  # R62B2-F2: at most the 6 largest subsidiaries are looked at (bounds the 기업개황 calls of a 60-row filing)
WIDE_BAND = (0.05, 20.0)  # A3 (b): market cap ÷ target outside 0.1 ~ 10 but inside this
CAND_TABLES = ("beta_{}_cand", "peer_{}_c3_cand", "peer_{}_cand")


# ---------------------------------------------------------------- cache-only DART (measurement)


class DryDart:
    """A DART client that answers from the raw cache only. A request that is not cached is recorded in `missed` (op, key)
    and answered as 'no data' without any call - item 2 counts the calls a real run would make."""

    def __init__(self):
        from src.collect.clients import Dart

        self.real = Dart()
        self.missed: list[tuple[str, str]] = []

    def _get(self, kind: str, op: str, key: str, **params):
        from src.collect.core import FetchResult

        if self.real.c.raw_path(op, key, "zip" if kind == "zip" else "json").exists():
            return getattr(self.real, kind)(op, key, **params)
        self.missed.append((op, key))
        return FetchResult("nodata", "DRY", None, None)

    def json(self, op: str, key: str, **params):
        return self._get("json", op, key, **params)

    def zip(self, op: str, key: str, **params):
        return self._get("zip", op, key, **params)


# ---------------------------------------------------------------- helpers


def _pe() -> dict:
    from src.pipeline import asof

    return asof.default()


def _num(x) -> float:
    try:
        return float(str(x or "").replace(",", "").strip() or 0)
    except ValueError:
        return 0.0


def _code_of(label: str) -> str | None:
    """'이름(123456)' -> '123456'."""
    m = re.search(r"\((\d{6})\)\s*(?:\S.*)?$", str(label))
    return m.group(1) if m else None


def subsidiaries(corp: str, year: int | None = None) -> list[dict]:
    """A1: the target's 타법인 출자현황 rows with stake >= 20 % and purpose 경영참여, largest book value first; share = book ÷
    the book of every row (the 「합계」 row excluded)."""
    from src.pipeline import affiliates as AF

    year = year or _pe()["FY"]
    f = AF.SRC / f"{corp}_{year}_11011.json.gz"
    if not f.exists():
        return []
    rows = [x for x in json.loads(gzip.decompress(f.read_bytes())).get("list") or [] if str(x.get("inv_prm")).strip() != "합계"]
    total = sum(_num(x.get("trmend_blce_acntbk_amount")) for x in rows)
    out = []
    for x in rows:
        nm = re.sub(r"\s+", "", str(x.get("inv_prm")))
        purpose = re.sub(r"\s+", "", str(x.get("invstmnt_purps") or ""))
        if AF.stake(x) >= SUB_STAKE and SUB_PURPOSE.search(purpose) and not PREF.search(nm):
            book = _num(x.get("trmend_blce_acntbk_amount"))
            out.append(
                {
                    "name": NOTE.sub("", nm),
                    "purpose": purpose,
                    "stake": AF.stake(x),
                    "book": book,
                    "share": book / total if total > 0 else 0.0,
                }
            )
    return sorted(out, key=lambda r: (-r["book"], r["name"]))


_CORPCODE: dict = {}


def corp_list() -> dict:
    """Name key -> [corp_code, ...] of every company in the cached DART corp list (corpCode.xml; listed and unlisted)."""
    if not _CORPCODE:
        from src.collect.core import RawStore
        from src.collect.corp_master import CORPCODE_KEY, corpcode_rows
        from src.pipeline import affiliates as AF

        f = ROOT / "data" / "raw" / "dart" / "corpCode.xml" / f"{CORPCODE_KEY}.zip.gz"
        for r in corpcode_rows(RawStore.load(f)):
            _CORPCODE.setdefault(AF.key(r["corp_name"]), []).append(r["corp_code"])
    return _CORPCODE


def sub_industry(dart, calls, name: str) -> dict:
    """KSIC of a subsidiary: a listed one from corp_master, an unlisted one from its DART 기업개황 (company.json; cache, one
    call when missing). {'ksic', 'corp_code', 'listed', 'source'}; ksic None = not matched (skipped)."""
    import duckdb

    from src.db.build import DB_PATH
    from src.pipeline import affiliates as AF

    q = AF.investee_corp(name)
    if q:
        con = duckdb.connect(str(DB_PATH), read_only=True)
        try:
            r = con.execute(
                "SELECT induty_code, stock_code FROM corp_master WHERE corp_code=? AND induty_code IS NOT NULL LIMIT 1", [q]
            ).fetchone()
        finally:
            con.close()
        if r:
            return {"ksic": str(r[0]), "corp_code": q, "stock_code": r[1], "listed": True, "source": "corp_master"}
    codes = corp_list().get(AF.key(name)) or []
    for ko, en in SPELL:
        if not codes and ko in AF.key(name):
            codes = corp_list().get(AF.key(name).replace(ko, en)) or []
    if len(codes) != 1:
        return {"ksic": None, "corp_code": None, "listed": False, "source": f"DART 회사 목록 이름 일치 {len(codes)}건"}
    corp = codes[0]
    r = dart.json("company.json", corp, corp_code=corp) if dart is not None else None
    if r is not None and calls is not None:
        calls.add(r, f"company {corp}")
    ks = None
    if r is not None and r.content:
        try:
            ks = json.loads(r.content).get("induty_code") or None
        except ValueError:
            ks = None
    return {"ksic": ks, "corp_code": corp, "listed": False, "source": f"DART 기업개황 {corp}"}


def is_holding_target(f: dict, rows: list[dict]) -> str:
    """'' or why the target is holding-type for A1 (KSIC 64992 / 649, or draft_peers.holding_like)."""
    from src.pipeline.draft_peers import holding_like

    ks = str(f.get("ksic") or "")
    if ks.startswith(HOLDING_KSIC):
        return f"KSIC {ks}(지주회사 업종)"
    return holding_like(rows, f.get("corp_code"), ks)


def profit3(rows: list[dict], corp: str) -> bool | None:
    """select_peers' 3-year operating-profit test (FY-2 ~ FY all > 0) on fnlttMultiAcnt rows; None = no rows."""
    from src.pipeline.draft_peers import OP_NAMES
    from src.pipeline.sample import account, fs_rows

    a = account(fs_rows(rows, corp), OP_NAMES)
    if a is None:
        return None
    return all(a[k] is not None and a[k] > 0 for k in ("cur", "prev", "prev2"))


def _universe(univ: pd.DataFrame, f: dict, rules: dict) -> pd.DataFrame:
    """The select_peers universe before the band: eligible, not the target, non-finance, with an industry code."""
    u = univ[univ.eligible.fillna(False).astype(bool) & univ.corp_code.notna() & (univ.stock_code != f["stock_code"])].copy()
    ind = u.induty_code.fillna("").astype(str)
    u = u[~ind.str[:2].isin(rules["gate"]["stage_a"]["G1_finance"]["ksic_prefix"]) & (ind != "")]
    u["ratio"] = u.mktcap / f["mktcap"]
    return u


def _affiliate(dart, calls, tcorp: str, corp: str) -> list[str]:
    from src.pipeline import affiliates as AF

    AF.ensure(dart, calls, corp)
    return AF.relation(tcorp, corp, AF.index(), AF.investor_names())


# ---------------------------------------------------------------- rules


def a1_dropped(hold: str) -> str:
    """The A1 「빠진 조건」 line: a KSIC holding company finds none in its own industry; a holding-type one (separate /
    consolidated sales) is searched in its subsidiaries' industry instead (R62B2-F4)."""
    if hold.startswith("KSIC"):
        return "대상 업종(지주회사)으로는 금융 · 지주형 제외 뒤 후보 없음"
    return f"대상이 지주형({hold.removesuffix('(지주형)')}) — 대상 업종 대신 주력 자회사 업종"


def rule_a1(dart, calls, f: dict, univ: pd.DataFrame, rules: dict, rec: dict) -> list[dict]:
    """A1: peers of the main subsidiaries' industries (select_peers with the subsidiary's KSIC and the target's own facts)."""
    from src.pipeline import affiliates as AF
    from src.pipeline.draft_peers import select_peers

    AF.ensure(dart, calls, f["corp_code"])
    subs = subsidiaries(f["corp_code"])
    used, skipped, out, cum = [], [], [], 0.0
    for s in subs[:SUB_WALK]:
        if len(used) >= SUB_MAX or cum >= SUB_CUM:
            break
        if s["share"] < SUB_MIN:  # R62B2-F3 (subs are in book-value order: the rest are smaller)
            skipped.append({**s, "why": f"출자 장부의 {s['share']:.0%} < {SUB_MIN:.0%}(주력 아님)"})
            break
        ind = sub_industry(dart, calls, s["name"])
        ks = ind["ksic"]
        if not ks:
            skipped.append({**s, "why": f"업종 못 찾음({ind['source']})"})
            continue
        if str(ks).startswith(HOLDING_KSIC):
            skipped.append({**s, "why": f"업종도 지주회사(KSIC {ks})", "ksic": ks})
            continue
        cum += s["share"]
        used.append({**s, "ksic": str(ks), "listed": ind["listed"], "source": ind["source"], "cum": cum})
        peers, scr = select_peers(dart, {**f, "ksic": str(ks)}, univ, rules, calls)
        used[-1]["selected"] = len(peers)
        used[-1]["levels"] = [
            {k: lv[k] for k in ("step", "ksic_digits", "ksic", "candidates", "pass")} for lv in scr.get("levels") or []
        ]
        ratio = dict(zip(univ.stock_code, univ.mktcap / f["mktcap"], strict=False))
        for p in peers:
            r = float(ratio.get(p["stock_code"]) or np.nan)
            out.append(
                {
                    "name": p["name"],
                    "stock_code": p["stock_code"],
                    "corp_code": p["corp_code"],
                    "rule": "A1",
                    "reason": f"주력 자회사 {s['name']}(지분 {s['stake']:.1f}%, 출자 장부의 {s['share']:.0%}) 업종 KSIC {ks}의 "
                    f"유사회사 규칙 통과, 시가총액 대상의 {r:.2f}배",
                    "dropped": a1_dropped(rec.get("holding") or ""),
                    "_ratio": r,
                }
            )
    rec["A1"] = {"subsidiaries": subs[:6], "used": used, "skipped": skipped}
    return out


def _dropped_profit(screen: dict) -> list[tuple[str, int]]:
    """(stock code, KSIC digits) of the companies dropped by the profit test and not by the holding test, from the levels of
    the last relax step (finest KSIC first)."""
    step = screen.get("relax_step") or 0
    seen, out = set(), []
    for lv in screen.get("levels") or []:
        if lv.get("step") != step:
            continue
        hold = {_code_of(x) for x in lv.get("dropped_holding") or []}
        for x in lv.get("dropped_profit") or []:
            c = _code_of(x)
            if c and c not in hold and c not in seen:
                seen.add(c)
                out.append((c, int(lv.get("ksic_digits") or 0)))
    return out


def rule_profit_only(dart, calls, f, univ, screen, rule: str, rec: dict) -> list[dict]:
    """A2 / A3 (a): dropped by the 3-year profit test only (not holding-type, not an affiliate, checked now)."""
    u = univ.set_index("stock_code")
    out, aff = [], []
    for c, digits in _dropped_profit(screen):
        if c not in u.index:
            continue
        r = u.loc[c]
        rel = _affiliate(dart, calls, f["corp_code"], r.corp_code)
        if rel:
            aff.append(f"{r.isu_nm}({c}) {' · '.join(rel)}")
            continue
        ratio = float(r.mktcap / f["mktcap"])
        reason = (
            "적자 — 매출 배수 · 베타 참고용(같은 업종, 3년 영업이익 흑자 조건으로 빠짐)"
            if rule == "A2"
            else "3년 영업이익 흑자 조건 하나로 빠짐"
        )
        out.append(
            {
                "name": r.isu_nm,
                "stock_code": c,
                "corp_code": r.corp_code,
                "rule": rule,
                "reason": f"{reason}, 업종 앞 {digits}자리 {str(f['ksic'])[:digits]} 같음, 시가총액 대상의 {ratio:.2f}배",
                "dropped": "3년 영업이익 흑자",
                "_ratio": ratio,
            }
        )
    rec.setdefault("affiliate_dropped", []).extend(aff)
    return out


def rule_a3_band(dart, calls, f, univ, rules, rec: dict) -> list[dict]:
    """A3 (b): the market-cap band only - same KSIC prefix (>= 2 digits), market cap ÷ target in 0.05 ~ 0.1 or 10 ~ 20, every
    other select_peers test passed."""
    from src.market.provider import get
    from src.pipeline.draft_peers import holding_like, ksic_levels
    from src.valuation.candidates import multi

    u = _universe(univ, f, rules)
    lo, hi = WIDE_BAND
    u = u[((u.ratio >= lo) & (u.ratio < 0.1)) | ((u.ratio > 10.0) & (u.ratio <= hi))]
    ks = str(f["ksic"])
    levels = [lv for lv in ksic_levels(ks) if lv >= 2]

    def digits(ind: str) -> int:
        return next((lv for lv in levels if str(ind)[:lv] == ks[:lv]), 0)

    u = u.assign(digits=[digits(x) for x in u.induty_code.astype(str)])
    u = u[u.digits >= 2]
    if not len(u):
        rec["A3_band"] = []
        return []
    days = get().price_days(u.stock_code.tolist(), rules["meta"]["as_of"])
    u = u[u.stock_code.map(days).fillna(0).astype(int) >= rules["population"]["price_days_min"]]
    rows = multi(dart, sorted(u.corp_code.unique()), _pe()["FY"]) if len(u) else []
    out, seen = [], []
    for r in u.sort_values(["digits", "stock_code"], ascending=[False, True]).itertuples():
        why = []
        if not profit3(rows, r.corp_code):
            why.append("흑자")
        hl = holding_like(rows, r.corp_code, str(r.induty_code))
        if hl:
            why.append("지주형")
        if not why:
            rel = _affiliate(dart, calls, f["corp_code"], r.corp_code)
            if rel:
                why.append("계열")
        seen.append({"name": r.isu_nm, "stock_code": r.stock_code, "digits": int(r.digits), "other_fail": why})
        if why:
            continue
        out.append(
            {
                "name": r.isu_nm,
                "stock_code": r.stock_code,
                "corp_code": r.corp_code,
                "rule": "A3",
                "reason": f"시가총액 폭 하나로 빠짐(시가총액 대상의 {r.ratio:.2f}배, 기준 0.1~10배), 업종 앞 {r.digits}자리 "
                f"{ks[: r.digits]} 같음, 3년 영업이익 흑자",
                "dropped": "시가총액 폭(0.1~10배)",
                "_ratio": float(r.ratio),
            }
        )
    rec["A3_band"] = seen
    return out


def find(dart, f: dict, univ: pd.DataFrame, rules: dict, screen: dict, calls=None) -> tuple[list[dict], dict]:
    """The candidates of a short target (empty when screen.short is false): A1 -> A2 -> A3, one entry per company (the first
    rule that found it), the target / selected peers / affiliates / finance / holding-type out, at most 5 by market-cap
    distance. Returns (candidates without data fields, record of every rule)."""
    from src.pipeline.collect import Calls
    from src.valuation.candidates import multi

    rec: dict = {"rules_on": sorted(RULES)}
    if not (screen or {}).get("short"):
        return [], rec
    calls = calls or Calls()
    trows = multi(dart, [f["corp_code"]], _pe()["FY"])
    hold = is_holding_target(f, trows)
    p3 = profit3(trows, f["corp_code"])
    if p3 is None:  # no screening row: the gate-A facts of the draft (FY-2 ~ FY operating profit)
        op = f.get("op") or {}
        ys = [_pe()["FY"] - k for k in (2, 1, 0)]
        p3 = all(op.get(y) is not None and op.get(y) > 0 for y in ys) if all(y in op for y in ys) else None
    rec.update({"holding": hold, "profit3": p3})
    found: list[dict] = []
    if "A1" in RULES and hold:
        found += rule_a1(dart, calls, f, univ, rules, rec)
    if "A2" in RULES and p3 is False:
        found += rule_profit_only(dart, calls, f, univ, screen, "A2", rec)
    if "A3" in RULES and not hold:
        found += rule_profit_only(dart, calls, f, univ, screen, "A3", rec)
        found += rule_a3_band(dart, calls, f, univ, rules, rec)
    selected = set(screen.get("_selected") or [])
    out, seen = [], set()
    for x in found:  # first rule wins (A1 -> A2 -> A3 in that order above)
        if x["stock_code"] in seen or x["stock_code"] == f["stock_code"] or x["stock_code"] in selected:
            continue
        seen.add(x["stock_code"])
        out.append(x)
    out.sort(key=lambda x: (abs(np.log(x["_ratio"])) if x["_ratio"] and x["_ratio"] > 0 else 99.0, x["stock_code"]))
    rec["found"] = len(out)
    rec["cut"] = [f"{x['name']}({x['stock_code']})" for x in out[MAX_CANDIDATES:]]
    return out[:MAX_CANDIDATES], rec


# ---------------------------------------------------------------- data, tables, attach


def has_data(con, corp: str, stock_code: str, as_of: str) -> dict:
    """Statements of every peer period in fs_std (default rows) and price rows -> pickable."""
    per = _pe()["peers"]
    got = {
        (int(y), p)
        for y, p in con.execute(
            "SELECT DISTINCT fiscal_year, period FROM fs_std WHERE corp_code=? AND is_default", [corp]
        ).fetchall()
    }
    fs_ok = all((int(y), p) in got for y, p in per)
    px = con.execute("SELECT count(*) FROM price_daily WHERE stock_code=? AND bas_dd<=?", [stock_code, as_of]).fetchone()[0]
    return {"fs": fs_ok, "price_rows": int(px)}


def finish(dart, calls, cands: list[dict], tier: str, load: bool = True, seen: list | None = None) -> list[dict]:
    """Collect the candidates' statements and FY2025 report the R6-1b way (cache first); only a candidate whose statements
    are not in the DB yet is loaded (fsload.load_fs_for) - the rows of a company already loaded (maybe another target's
    selected peer) are never rewritten. Adds the business overview and the data flag. `seen` gets (code, name, fetched) of
    every candidate whose data needed a new call (config/r6_2b2_candidates_seen.csv). No market number outside the reason."""
    import duckdb

    from src.db.build import DB_PATH
    from src.pipeline.draft import collect_company
    from src.pipeline.draft_common import load_rules
    from src.pipeline.draft_peers import PEER_DOC_PERIODS, PEER_PERIODS, business_overview
    from src.pipeline.fsload import load_fs_for

    as_of = load_rules()["meta"]["as_of"]
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        before = {x["stock_code"]: has_data(con, x["corp_code"], x["stock_code"], as_of) for x in cands}
    finally:
        con.close()
    rc25 = {}
    for x in cands:
        n0, l0 = calls.n, len(calls.log)
        pg = collect_company(dart, calls, x["corp_code"], PEER_PERIODS, PEER_DOC_PERIODS, None)
        rc25[x["stock_code"]] = (pg.get("FY2025") or {}).get("rcept")
        if seen is not None and calls.n > n0:
            ops = sorted({ln.split(" ")[0] for ln in calls.log[l0:]})
            seen.append({"code": x["stock_code"], "name": x["name"], "fetched": " · ".join(ops)})
    need = [x["corp_code"] for x in cands if not before[x["stock_code"]]["fs"]]
    if load and need:
        load_fs_for(need)
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        out = []
        for x in cands:
            d = has_data(con, x["corp_code"], x["stock_code"], as_of)
            ov = business_overview(rc25[x["stock_code"]], name=x["name"])
            out.append(
                {
                    "name": x["name"],
                    "stock_code": x["stock_code"],
                    "corp_code": x["corp_code"],
                    "tier": tier,
                    "rule": x["rule"],
                    "reason": x["reason"] + " — 사업 유사성 사람 검토",
                    "dropped": x["dropped"],
                    "overview": f"{ov}(FY2025 사업보고서 {rc25[x['stock_code']]})" if ov else "(사업의 개요 추출 못 함)",
                    "data": bool(d["fs"] and d["price_rows"] > 0),
                }
            )
    finally:
        con.close()
    return out


def cand_config_path(cfg_path: str) -> Path:
    """The candidate config the table builders read (target + candidates as 'peers'): next to the draft's outputs."""
    code = Path(cfg_path).stem.replace("valuation_", "")
    return ROOT / "outputs" / "pipeline" / code / "peer_candidates_cfg.yaml"


def build_tables(cfg_path: str, cfg: dict) -> list[str]:
    """beta_<code>_cand, peer_<code>_c3_cand, peer_<code>_cand over the candidates with data (the same builders and rules as
    the draft's beta_<code>, peer_<code>_c3, peer_<code>). No candidate with data -> the tables are dropped. Returns the
    table names written."""
    import duckdb
    import yaml

    from src.db.build import DB_PATH
    from src.market.provider import get
    from src.valuation.peer_p3 import build as build_peers

    name = Path(cfg_path).stem.replace("valuation_", "")
    cands = [x for x in cfg.get("peer_candidates") or [] if x.get("data")]
    if not cands:
        con = duckdb.connect(str(DB_PATH))
        try:
            for t in CAND_TABLES:
                con.execute(f'DROP TABLE IF EXISTS "{t.format(name)}"')
        finally:
            con.close()
        return []
    p = cand_config_path(cfg_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(
        yaml.safe_dump(
            {
                "target": cfg["target"],
                "peers": [{k: x[k] for k in ("name", "stock_code", "corp_code", "tier")} for x in cands],
                # KVI2 R6-2c2b-2b1: the candidates' betas are unlevered at the draft's one tax rate as well
                **({k: cfg[k] for k in ("corporate_tax_applied",) if cfg.get(k)}),
            },
            allow_unicode=True,
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    rel = p.relative_to(ROOT).as_posix()
    y, per = int(cfg["meta"]["ltm"]["year"]), cfg["meta"]["ltm"]["period"]
    get().beta_table(cfg["meta"]["as_of"], rel, f"beta_{name}_cand")
    rule = {**cfg["params"]["ebitda_rule"], "ltm_year": y, "ltm_period": per, "fill": "draft_meta" in cfg}
    build_peers(rel, f"peer_{name}_c3_cand", cfg["meta"]["as_of"], {**rule, "supplement": True})
    build_peers(rel, f"peer_{name}_cand", cfg["meta"]["as_of"], {**rule, "supplement": False})
    con = duckdb.connect(str(DB_PATH))
    try:  # the target rows stay in the draft's own tables only
        for t in CAND_TABLES:
            con.execute(f"DELETE FROM \"{t.format(name)}\" WHERE tier = 'target'")
    finally:
        con.close()
    return [t.format(name) for t in CAND_TABLES]


def insert_text(text: str, cands: list[dict]) -> str:
    """The draft config text with the `peer_candidates:` block put right before `collect:` (an existing block is
    replaced). Every other line stays byte-identical."""
    import yaml

    text = re.sub(r"(?ms)^peer_candidates:.*?\n(?=^[^\s-])", "", text)
    if not cands:  # no candidates: no block (the config stays as it was)
        return text
    block = yaml.safe_dump({"peer_candidates": cands}, allow_unicode=True, sort_keys=False, width=160)
    m = re.search(r"(?m)^collect:\n", text)
    if not m:
        raise ValueError("draft config without a top-level collect: key")
    return text[: m.start()] + block + text[m.start() :]


def attach(code: str, dart=None, calls=None, write: bool = True, tables: bool = True, seen: list | None = None) -> dict:
    """Candidates for an existing draft (item 7): find -> data -> inserted into config/drafts/valuation_<code>.yaml as text
    -> candidate tables. A draft that is not short gets no block. Returns {'code', 'candidates', 'record', 'calls'}."""
    from src.market.provider import get
    from src.pipeline import collect as C
    from src.pipeline.draft import company_facts
    from src.pipeline.draft_common import load_rules

    rules = load_rules()
    path = ROOT / "config" / "drafts" / f"valuation_{code}.yaml"
    text = path.read_text(encoding="utf-8")
    cfg = yamlio.load(text)
    screen = dict(cfg.get("peer_screen") or {})
    if not screen.get("short"):
        return {"code": code, "candidates": [], "record": {"short": False}, "calls": 0}
    calls = calls or C.Calls()
    univ = get().universe(rules["meta"]["as_of"], ["KOSPI", "KOSDAQ"])
    f = company_facts(code, rules["meta"]["as_of"], univ)
    f["op"] = {int(k): v for k, v in (((cfg.get("draft_meta") or {}).get("facts") or {}).get("op") or {}).items()}
    screen["_selected"] = [p["stock_code"] for p in cfg.get("peers") or []]
    raw, rec = find(dart, f, univ, rules, screen, calls)
    tier = rules["draft"]["peers"]["tier"]
    cands = finish(dart, calls, raw, tier, load=write, seen=seen)
    if write:
        new = insert_text(text, cands)
        a, b = yamlio.load(new), cfg
        a.pop("peer_candidates", None)
        b = {k: v for k, v in b.items() if k != "peer_candidates"}
        if a != b:
            raise AssertionError(f"{code}: config changed outside peer_candidates")
        path.write_text(new, encoding="utf-8")
        if tables:
            cfg2 = yamlio.load(new)
            rec["tables"] = build_tables(f"config/drafts/valuation_{code}.yaml", cfg2)
    return {"code": code, "candidates": cands, "record": rec, "calls": calls.n}
