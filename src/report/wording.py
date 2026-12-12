"""Visitor words for the products: the Excel model, the report draft and the 1-page summary (KVI2 R3-10, 1-C 51 · 55).

The screens were cleaned of internal names in R3-6 ~ R3-9, but the product files still carried repository paths, stage
codes, commit hashes, decision numbers and engine codes ('config/p7b2b.yaml', 'P5-B', '사전 고정 0dad3cc', '결정 D4',
'neighbours'). This module is the one place that turns them into words a reader understands:

    plain(text)            used by the Excel writer (every text cell and the text inside formulas) and the report
    report_plain(text)     plain() + the report-only words (old judgement names, 'Peer')
    PREM_METHOD / PREM_REASON / conv_label()   engine codes the report reads back from the Excel model

Only words change: no number is added or removed except the codes themselves (a stage code 'P3' or a hash), so the
report's number check (every number = an Excel cell or a registered literal) and every formula keep working. A text that
a formula compares (scenario names, 'consolidated', 'OK') has no code in it and passes through unchanged.
"""

from __future__ import annotations

import re

from src import display_terms  # KVI2 W2a: the ONE display term table (config/display_terms.yaml)
from src.workbench.display import ko  # KVI2 W1: the Korean edition's term table (docs/glossary_ko.md section 6)

# ---------------------------------------------------------------- engine codes read back from the Excel model
# predict.premium_range method / reason (src/premium/predict.choose_method). The Excel cells keep the codes (formulas
# and the engine reconciliation read them); the report sentence says what they mean.
# KVI2 RP1F item 4: the meaning as src/premium/predict.py computes it (report words; the screen's words are W2) -
#   neighbours  the 50 deals nearest by market-cap percentile (same market first): their q25 / q50 / q75
#   regression  quantile regression of the premium on the market-cap percentile
#   band_table  the market's 20-point market-cap percentile band: its q25 / q50 / q75
PREM_METHOD = {
    "regression": "시가총액 백분위에 대한 분위 회귀 추정값",
    "neighbours": "시가총액 백분위가 가까운 거래 50건의 분위수",
    "band_table": "같은 시장 시가총액 백분위 구간(20%p 간격)의 분위수",
}
PREM_REASON = {
    "rule_market": "평가대상회사가 KOSPI 상장 회사인 경우의 규칙",
    "rule_top_band": "KOSDAQ 시가총액 백분위 상위 구간(80 이상)인 경우의 규칙",
    "warning": "분위 회귀 추정값과 가까운 거래 50건의 중앙값 차이가 큰 경우의 규칙",
    "cv_adopted": "분위 회귀가 미리 정한 개선 기준을 넘은 경우의 규칙",
    "cv_not_adopted": "분위 회귀가 미리 정한 개선 기준을 넘지 못한 경우의 규칙",
}


def prem_method(code) -> str:
    return PREM_METHOD.get(str(code), str(code))


def prem_reason(code) -> str:
    return PREM_REASON.get(str(code), str(code))


# ---------------------------------------------------------------- phrase swaps (specific first, applied in order)
# (old, new). Kept as whole phrases so the sentence still reads well after the code is gone.
PHRASES = [
    # convergence test records (Excel Convergence sheet labels, read back by the report)
    ("C2 — 사전 고정 1차 판정", "1차 판정(사전 고정)"),
    ("C3 — 공통 규칙 수정 후", "공통 규칙 수정 후 판정"),
    ("보완 전 표로 본 C3", "보완 전 표로 본 공통 규칙 판정"),
    ("살아 있는 C3 판정", "살아 있는 판정"),
    ("(엔진 기록 C2 · C3)", ""),
    # external valuation opinions (P5-B) and the common rules (P3)
    ("외부평가 의견서 집계(P5-B)", "외부평가 의견서 집계(이 프로젝트)"),
    ("P5-B 외부평가 의견서 재인용", "외부평가 의견서 재인용"),
    ("P5-B 스팩 합병", "스팩 합병"),
    ("P5-B 외부평가 의견서", "외부평가 의견서"),
    ("P5-B 의견서", "외부평가 의견서"),
    ("P5-B 참고값(P6-A)", "외부평가 의견서 참고값"),
    ("P5-B 참고값", "외부평가 의견서 참고값"),
    ("(P5-B, ", "(외부평가 의견서 집계, "),
    ("P3 공통 장부, 사전 고정 결과 그대로", "공통 규칙, 사전 고정 결과 그대로"),
    ("P3 공통 장부", "공통 규칙"),
    ("(P3-B2 규칙, P3-C3 출발점)", "(공통 규칙 출발점)"),
    ("P3-B2·C2 방식", "공통 규칙 방식"),
    ("P3-B2/C1 규칙", "공통 규칙"),
    ("P3-C3 공통 규칙", "공통 규칙"),
    ("rf_dcf2.value, P3-C3 규칙", "공통 규칙"),
    ("P3-C3 규칙", "공통 규칙"),
    ("(P3-C3 보고서 3절 베타 민감도)", ""),
    ("(P3-C3 보고서 2.4, 기준 그대로)", "(기준 그대로)"),
    ("company_dcf.EXPLICIT_END (P3-B2 구조)", "엔진 구조"),
    ("(P4-B·P4-C 검증)", "(엑셀 재계산으로 검증)"),
    ("P4-X: ", ""),
    ("P7-B 성공 기준 아님", "자동 초안의 성공 기준 아님"),
    ("P7-B 자동 초안 규칙", "자동 초안 규칙"),
    # decisions (D1 · D2 · D4 · D6)
    ("결정 D1·D6", "사용자 결정"),
    ("(D1, 판정 불안정 공개)", "(판정 불안정 공개)"),
    ("D6(사용자 2026-10-03)", "사용자 결정(2026-10-03)"),
    ("D6 적용 규칙", "적용 규칙"),
    ("적용 규칙 D6", "적용 규칙"),
    ("D6 method·이유", "적용 방법·이유"),
    ("(D6 method)", "(적용 방법)"),
    ("D6: ", ""),
    ("(1 + 프리미엄, D6)", "(1 + 프리미엄)"),
    ("(method·이유)", "(방법·이유)"),
    ("사용자 결정 D2", "사용자 결정"),
    ("결정 D4", "프로젝트 결정"),
    (" (D4)", ""),
    ("(D4)", ""),
    # engine names and files
    ("엔진(predict.premium_range)", "엔진"),
    ("엔진 경고(predict.premium_range)", "엔진 경고"),
    ("predict.premium_range (주 표본", "경영권 프리미엄 DB(주 표본"),
    ("bu20_doc", "공시 전 20거래일 VWAP 기준"),
    ("(reports/p5b_final.md 8절)", ""),
    ("DB beta_p3 (P3-A, src/valuation/beta_p3.py)", "베타 회귀 DB(이 프로젝트)"),
    ("DB peer_p3(P3-A 정의:", "Peer DB(정의:"),
    ("(config/p7b2.yaml diagnostics · src/pipeline/diagnose.py)", "(자동 진단)"),
    ("(근거 reports/p7b2b_default.md)", ""),
    ("src/valuation/dcf.py DAYS", "계산 규칙(연 일수)"),
    # the forecast paths (v2 = default, v1 = alternative; not the session versions v0 · v1)
    ("기본 경로 v2 vs v1(대안)", "기본 경로 vs 대안 경로"),
    ("기본 경로 v2", "기본 경로"),
    ("대안 v1", "대안 경로"),
    ("Forecast v2 블록", "Forecast 기본 경로 블록"),
    ("아래 CAGR·3년 평균은 v1 값", "아래 CAGR·3년 평균은 대안 경로 값"),
    ("v2 출발", "기본 경로 출발"),
    ("v2 대상", "기본 경로 대상"),
    ("v2 vs v1", "기본 경로 vs 대안 경로"),
    # SRP columns (the three SRP values; 'SRP 열 1' read like a cell address)
    ("SRP 열 1", "SRP 첫째 열"),
    ("SRP 열 2", "SRP 둘째 열"),
    ("SRP 열 3", "SRP 셋째 열"),
    # names fixed in R3-9 (docs/glossary_ko.md)
    ("공개 모드", "공개판"),
    ("공개 배포:", "공개판:"),
]

# rules for what is left after the phrases (regular expressions, applied in order)
RULES = [
    # a session file of the work screen (with or without the public workspace folder) and its key -> '세션 설정'
    (
        re.compile(
            r"(?:공개 배포 작업 공간/)?(?:data/workbench/)?sessions/[^\s()]+?\.yaml(?:\s+[a-z_][\w.\[\]]*(?:\s*\+\s*1일)?)?"
        ),
        "세션 설정",
    ),
    # project configuration files and their keys
    (re.compile(r"(?:config/)?valuation_rules\.yaml(?:\s+[a-z_][\w.\[\]]*)?"), "공통 평가 규칙"),
    (re.compile(r"config/valuation_\w+\.yaml(?:\s+[a-z_][\w.\[\]]*)?"), "평가 설정"),
    (re.compile(r"config/premium_\w+\.yaml(?:\s+[a-z_][\w.\[\]]*)?"), "경영권 프리미엄 적용 규칙"),
    (re.compile(r"config/p7c3b\.yaml(?:\s+[a-z_][\w.\[\]]*)?"), "공개판 설정"),
    (re.compile(r"config/p7x2a\.yaml(?:\s+[a-z_][\w.\[\]]*)?"), "공개판 설정"),
    (re.compile(r"config/[\w/.\-]+\.yaml(?:\s+[a-z_][\w.\[\]]*)?"), "자동 초안 설정"),
    # the external-opinion study: report file, commit, DB tables -> one name
    (
        re.compile(
            r"reports/p5b_final\.md(?:\s*\d+절)?(?:\s*\(커밋 [0-9a-f]{7}\)|, 커밋 [0-9a-f]{7})?(?:,\s*DB p5b_\w+(?:·p5b_\w+)*)?"
        ),
        "외부평가 의견서 집계(이 프로젝트)",
    ),
    (re.compile(r"DB p5b_\w+(?:·p5b_\w+)*"), "외부평가 의견서 집계(이 프로젝트)"),
    (
        re.compile(r"외부평가 의견서 집계\(이 프로젝트\)\s*\(외부평가 의견서 집계\(이 프로젝트\)\)"),
        "외부평가 의견서 집계(이 프로젝트)",
    ),
    (re.compile(r"\(외부평가 의견서 집계\(이 프로젝트\)\)"), "(외부평가 의견서 집계)"),
    (re.compile(r"(?:docs|reports)/[\w/.\-]+\.md(?:\s*[\d\-·]+(?:절)?)?"), "프로젝트 문서"),
    # engine files, DB tables and setting keys of the code
    (re.compile(r"\bsrc/[\w/]+\.py(?:\s+[A-Za-z_]\w*)?"), "계산 엔진"),
    (re.compile(r"\s*\(peer_p3\.classify\)|\s*\(fs_std·fs_raw\)"), ""),
    (re.compile(r"\bpeer_p3 규칙"), "공통 규칙"),
    (re.compile(r"\bDB \w+_p\d\b"), "프로젝트 DB"),
    (re.compile(r"\bp\d[a-z0-9]*\.[a-z_][\w.]*"), "공통 규칙"),
    # commit hashes after '사전 고정' / '커밋'
    (re.compile(r"(사전 고정)\s+(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{7}\b"), r"\1"),
    (re.compile(r",?\s*\(?커밋\s+(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{7}\)?"), ""),
    # stage codes left in brackets or as words: '(P6-A)', '(P3)', ', P7-X2b)', 'P7-B5'
    (re.compile(r"\s*\((?:P\d(?:\.\d|-[A-Z]\d?[a-z]?\d?)?)(?:[·,]\s*P\d(?:-[A-Z]\d?[a-z]?\d?)?)*\)"), ""),
    (re.compile(r",\s*P\d(?:\.\d|-[A-Z]\d?[a-z]?\d?)?(?=\))"), ""),
    (re.compile(r"\bP\d-[A-Z]\d?[a-z]?\d?\.?\s*"), ""),
    # engine codes in brackets inside notes: '이웃(rule_market)'
    (re.compile(r"\((?:rule_market|rule_top_band|warning|cv_adopted|cv_not_adopted)\)"), ""),
    # the forecast paths v2 (default) / v1 (alternative) as words; a version cell 'v1' alone (session versions) stays
    (re.compile(r"\bv2(?= [가-힣A-Za-z0-9=])"), "기본 경로"),
    (re.compile(r"\bv1(?= [가-힣A-Za-z0-9=(])"), "대안 경로"),
]
GAP = re.compile(r"(?<=\S) {2,}(?=\S)")  # a double space left where a code was removed (leading indents stay)

PEER = re.compile(r"피어")


def plain(text):
    """Product words without internal codes (Excel cells, formula texts, report and summary lines). Non-text passes."""
    if not isinstance(text, str) or not text:
        return text
    t = text
    for a, b in PHRASES:
        if a in t:
            t = t.replace(a, b)
    for rx, rep in RULES:
        t = rx.sub(rep, t)
    if t != text:
        t = GAP.sub(" ", t)
    t = PEER.sub("Peer", t)
    for rx, rep in SIDE:  # KVI2 R3-10F (item 3): the R3-9 words after 피어 -> Peer
        t = rx.sub(rep, t)
    t = ko(t)  # KVI2 W1: the term table of the Korean edition last (Peer -> 유사회사 …, docs/glossary_ko.md section 6)
    return t if t.strip() or not text.strip() else text


# KVI2 R3-10F (item 3): 「Peer 쪽 수렴 / 이동」 and 「3년 평균 방식」 were left in the Excel and report texts - the screen's
# words (src/workbench/display.py REWRITE): 「Peer 수렴」, 「Peer 수렴 폭」, 「3년 평균 기준」
SIDE = [
    (re.compile(r"Peer 쪽 이익률 수렴 비율|Peer 쪽 수렴 비율"), "이익률의 Peer 수렴 비율"),
    (re.compile(r"Peer 쪽 수렴"), "Peer 수렴"),
    (re.compile(r"Peer 쪽 이동 폭|Peer 쪽 이동"), "Peer 수렴 폭"),
    (re.compile(r"Peer 쪽으로"), "Peer 수렴으로"),
    (re.compile(r"3년 평균 방식(?:\(이전 기본값\))?"), "3년 평균 기준"),
    # KVI2 R3-10F (item 8): project words a reader does not know -> plain words
    (re.compile(r"수식이 살아 있는 모델"), "수식이 그대로 살아 있는 엑셀"),
    (re.compile(r"살아 있는 모델"), "엑셀 재계산"),
    (re.compile(r"사전 고정 기준"), "미리 정한 기준"),
    (re.compile(r"사전 고정"), "미리 정한 기준"),
    # a receipt number written as a word in a sentence (the sources line lists it with 「접수번호」)
    (re.compile(r"((?:반기|사업|분기)보고서) 주식의 총수 (?:19|20)\d{12}"), r"\1 「주식의 총수」 기준"),
    (re.compile(r"((?:반기|사업|분기)보고서) (?:19|20)\d{12} 주식의 총수"), r"\1 「주식의 총수」 기준"),
]


def plain_formula(formula: str) -> str:
    """plain() on the text literals inside an Excel formula ("..."), so a label a formula compares or returns stays the
    same as the cell it is compared with. Everything outside the quotes (references, functions) is untouched."""
    if '"' not in formula:
        return formula
    return re.sub(r'"((?:[^"]|"")*)"', lambda m: '"' + plain(m.group(1)) + '"', formula)


# ---------------------------------------------------------------- report-only words (1-C 55)
REPORT_PHRASES = [
    ("3년 평균 방식(이전 기본값)", "3년 평균 기준"),
    ("3년 평균 방식", "3년 평균 기준"),  # KVI2 R3-10F (item 3)
    ("(엑셀 Diagnostics A)", "(엑셀 Diagnostics 시트 A)"),
]


def report_plain(text):
    if not isinstance(text, str) or not text:
        return text
    t = plain(text)
    for a, b in REPORT_PHRASES:
        t = t.replace(a, b)
    return t


# KVI2 RP1 (config/rp1.yaml style.terms_report_only): the 12/8 term decisions, plus words the report never writes
# (banned_report_words). Applied after report_plain to every report text, also to the Excel cell texts the report copies.
# Longest first; no new word contains an old one (idempotent). KVI2 W2a item 5: the rules and the banned words live in the
# ONE display term table (config/display_terms.yaml rules.report · banned_words.report, read by src/display_terms.py).
REPORT_TERMS = [(re.compile(r["re"]), r["to"]) for r in display_terms.table()["rules"]["report"]]  # KVI2 W2a item 5
REPORT_BANNED = display_terms.banned_words("report")  # = config/rp1.yaml style.banned_report_words (tests/test_rp1.py)


def report_terms(text):
    """KVI2 RP1: the report-only words (REPORT_TERMS) on one text. Non-text passes."""
    if not isinstance(text, str) or not text:
        return text
    for pat, rep in REPORT_TERMS:
        text = pat.sub(rep, text)
    return text


# ---------------------------------------------------------------- KVI2 W1 notation (report · 1-page summary)
# docs/glossary_ko.md section 6, items 17 · 19: Korean report periods and dates. A period label
# 2H26E · 2027E · 2025A · 1H25A -> 2026년 하반기 · 2027년 · 2025년 · 2025년 상반기 (a bare year 2032 stays); a date
# 2026-09-30 -> 2026년 9월 30일 in sentences, 2026.09.30 in tables; a file name (_2026-09-30.xlsx) stays
PERIOD = re.compile(r"(?<![A-Za-z0-9])(?:([12])H(\d{2}|20\d{2})[AE]?|(20\d{2})[AE])(?![A-Za-z0-9])")
DATE = re.compile(r"(?<![\w/.-])(\d{4})-(\d{2})-(\d{2})(?![\d])")


def period_ko(s: str) -> str:
    """「2H26E」 -> 「2026년 하반기」, 「2027E」 -> 「2027년」, 「1H25A」 -> 「2025년 상반기」 (any other text unchanged)."""

    def one(m: re.Match) -> str:
        if m.group(3):
            return f"{m.group(3)}년"
        y = m.group(2)
        return f"{y if len(y) == 4 else '20' + y}년 {'상반기' if m.group(1) == '1' else '하반기'}"

    return PERIOD.sub(one, s) if isinstance(s, str) else s


def period_kind(h) -> str | None:
    """「A」 (actual) / 「E」 (forecast) for a period head (2025A · 1H25A · 2H26E · 2027E), None for any other head."""
    m = re.fullmatch(r"\s*(?:[12]H)?(?:\d{2}|20\d{2})([AE])\s*", str(h or ""))
    return m.group(1) if m else None


def date_ko(s: str, table: bool = False) -> str:
    """A report date in Korean: 2026년 9월 30일 (sentences) or 2026.09.30 (table cells)."""
    if not isinstance(s, str):
        return s
    if table:
        return DATE.sub(lambda m: f"{m.group(1)}.{m.group(2)}.{m.group(3)}", s)
    return DATE.sub(lambda m: f"{m.group(1)}년 {int(m.group(2))}월 {int(m.group(3))}일", s)


# ---------------------------------------------------------------- valuation structure (1-C 53): one wording
def basis_word(fs_div: str | None) -> str:
    """KVI2 R6-1a ⑦: the one word for the statement basis - 「별도」 for OFS, 「연결」 otherwise (CFS, the engine default
    company_dcf.fs_div). Every screen / Excel / report text that names the basis of the company's own statements reads
    meta.fs_div through this function."""
    return "별도" if fs_div == "OFS" else "연결"


def path_words(sotp: bool, loss: bool, nci: bool, fs_div: str | None) -> str:
    """The valuation structure words from the four facts (shared by structure_words and the screen's gate_view)."""
    if sotp:
        return "SOTP(모회사 사업 가치 + 상장 종속회사 지분 시가 + 비상장 지분 장부)"
    if loss:
        return "적자 경로(Peer EV/Sales 범위 + 전환 DCF)"
    if nci:
        return "연결 DCF − 비지배지분(장부)"
    return "일반(" + ("별도 DCF" if fs_div == "OFS" else "연결 DCF − 비지배지분") + ")"


def structure_words(cfg: dict) -> str:
    """The valuation structure in the screen's words (app/wb/model.gate_view): SOTP, loss path, consolidated DCF − NCI
    (book) path, else 「일반(별도 DCF)」 / 「일반(연결 DCF − 비지배지분)」 by the financial statements the engine uses
    (meta.fs_div). The same text goes on the Excel cover, the Guide, the Bridge title and the report. RF (scenario_capex,
    a hand-built model) keeps its own SOTP wording."""
    cfg = cfg or {}
    st = cfg.get("structure") or {}
    meta = cfg.get("meta") or {}
    return path_words(
        st.get("method") == "sotp_general" or meta.get("structure") == "sotp",
        (cfg.get("forecast") or {}).get("v2_start") == "ltm",
        bool(st.get("nci_path")),
        meta.get("fs_div"),
    )


# ---------------------------------------------------------------- peer counts (KVI2 R6-1b ④): one wording everywhere
PEER_WORDS = {
    "ko": {"counts": "통과 {p} · 선정 {k} · 베타와 EV/EBITDA 모두 {b}", "step": "완화 {s}단계", "ksic": "업종 자릿수만 넓힘",
           "none": "넓히지 않음", "band": "시가총액 0.1~10배", "digits": "업종 {d}자리", "short": "유사회사 부족",
           "manual": "선정 {k} · 베타와 EV/EBITDA 모두 {b} · 직접 지정"},
    "en": {"counts": "passed {p} · selected {k} · both beta and EV/EBITDA {b}", "step": "relaxation step {s}",
           "ksic": "industry digits only", "none": "not widened", "band": "market cap 0.1-10x", "digits": "industry {d} digits",
           "short": "too few peers", "manual": "selected {k} · both beta and EV/EBITDA {b} · set by hand"},
}  # fmt: skip


def peer_both(beta_rows: list[dict], peers: list[dict]) -> int:
    """Included peers that have both a beta (βu) and an EV/EBITDA - the gate's usable peers (src/pipeline/run.gate_b)."""
    b = {r["name"] for r in beta_rows if r.get("include") and r.get("bu_engine") is not None and r["bu_engine"] == r["bu_engine"]}
    e = {p["name"] for p in peers if p.get("include") and (p.get("engine") or {}).get("ev_ebitda") is not None}
    return len(b & e)


# KVI2 W2a item 7: a value carrying a market price is not written in the public mode before the person types the prices -
# the report's 별첨 2 and the Excel (any text cell) use these same swaps (src/report/chapters._rank_alt, writer.Sheet.text)
PRICE_TXT = [
    (re.compile(r"우선주 시가 [\d,.]+억(?:원)?을 빼고"), "우선주를 시가로 차감하고"),
    (re.compile(r"시가총액의 [\d.]+%"), "시가총액 대비 비중(시세 입력 필요)"),
]


def price_mask(text: str) -> str:
    for pat, rep in PRICE_TXT:
        text = pat.sub(rep, text)
    return text


# KVI2 W2a item 17: digits of the numbers inside engine judgement words (Diagnostics G / 별첨 2), display only - % outside the
# cost-of-capital family with 1 decimal, beta with 2 decimals, D/E as % with 1 decimal (the body text's forms)
COST_WORDS = re.compile(r"WACC|가중평균자본비용|Kd|Ke|자본비용|무위험|Rf|위험프리미엄|할인율|SRP|MRP")
PCT2 = re.compile(r"(?<![\d.])(\d+\.\d{2,})%")
BETA3 = re.compile(r"(?<![\d.])(\d\.\d{3,})(?![\d%배])")
DE_X = re.compile(r"(?<![\d.])(\d+\.\d+)배")


def digits(text: str) -> str:
    """「16.24%」 -> 「16.2%」, 「βu 0.332」 -> 「βu 0.33」, 「D/E … 0.250배」 -> 「25.0%」; a text about a cost of capital keeps its
    % digits (2 decimals, as the body)."""
    if not isinstance(text, str):
        return text
    if not COST_WORDS.search(text):
        text = PCT2.sub(lambda m: f"{float(m[1]):.1f}%", text)
    if re.search(r"βu|βL|베타|Beta", text):
        text = BETA3.sub(lambda m: f"{float(m[1]):.2f}", text)
    if "D/E" in text:
        text = DE_X.sub(lambda m: f"{float(m[1]) * 100:.1f}%", text)
    return text


# KVI2 W2a item 16: the engine's 「n억」 judgement sentences in report words - the Excel Diagnostics G / 계산할 수 없는 항목
# tables write them (src/excel/writer.judge_text) and the report copies the cells (its 별첨 2 adds the 백만원 amount of the
# operating-cash item from the Excel cell, src/report/chapters._eok). Patterns on the Excel words (「브리지에서 뺌」 …)
EOK_OPCASH = re.compile(r"영업용 현금 [\d,.]+억을 (?:브리지|주식가치 조정|영업가치 → 주식가치)에서 (?:뺌|제외)")
EOK_NONREC = re.compile(r"FY(20\d\d) 세전이익 − 영업이익 = -?[\d,.]+억[(]영업이익 -?[\d,.]+억의 (\d+)% 초과[)]: 영업외 손익 확인")
EOK_PREF = re.compile(r"우선주 시가 [\d,.]+억(?:원)?을 빼고")
EOK_ANY = re.compile(r"\s?-?\d[\d,.]*억(?!원)")
OPCASH_WORDS = "고객 자금 성격 부채만큼 현금을 영업용으로 보아 주식가치 조정에서 제외"


def eok_words(text: str) -> str:
    """The three 「n억」 sentences in report words, without the 억 amount (the report adds its 백만원 amount)."""
    if not isinstance(text, str) or "억" not in text:
        return text
    text = EOK_OPCASH.sub(OPCASH_WORDS, text)
    text = EOK_NONREC.sub(lambda m: f"{m[1]}년 세전이익과 영업이익의 차이가 영업이익의 {m[2]}%를 넘어 영업외 손익을 확인할 필요가 있습니다", text)
    return EOK_PREF.sub("우선주를 시가로 차감하고", text)


# KVI2 W2a item 16: the valuation structure in report words, once in chapter Ⅱ (RP1F decision 1: no engine name)
def report_structure(cfg: dict) -> str:
    cfg = cfg or {}
    st = cfg.get("structure") or {}
    meta = cfg.get("meta") or {}
    if st.get("method") == "sotp_general" or meta.get("structure") == "sotp":
        return "SOTP(모회사 사업 현금흐름할인법 + 상장 종속회사 지분 시가 + 비상장 지분 장부가)"
    if (cfg.get("forecast") or {}).get("v2_start") == "ltm":
        return "적자 경로(유사회사 EV/Sales 범위 + 실적 전환 현금흐름할인법)"
    if st.get("nci_path"):
        return "연결 현금흐름할인법 − 비지배지분(장부가)"
    return "별도 현금흐름할인법" if meta.get("fs_div") == "OFS" else "연결 현금흐름할인법 − 비지배지분"


# KVI2 W2a item 6 (B5): the peer selection sentence of the report (RP1F item 3, src/report/chapters.peer_rule) - one
# template for the report and the Excel Peers!A3 (the report fills it through its number register, the Excel as text)
PEER_RULE_KO = (
    "금융업을 제외한 상장 보통주 중 최근 3개 사업연도 영업이익이 모두 흑자이고 시가총액이 평가대상회사의 {lo} ~ {hi}배인 "
    "회사를 같은 업종(한국표준산업분류)에서 찾되, 조건을 통과한 회사가 적으면 업종 범위를 한 자리씩 앞 2자리까지 넓혀 시가총액이 가까운 "
    "순으로 선정하였으며, 지주형 회사와 계열회사(지분 20% 이상 관계 포함)는 제외하였습니다."
)  # fmt: skip
PEER_COUNT_ALL_KO = " 평가대상회사는 업종 앞 {d}자리에서 조건을 통과한 {p}곳을 모두 선정하였습니다."
PEER_NONE_KO = "평가대상회사는 업종 앞 {d}자리까지 넓혀도 조건을 통과한 회사가 없습니다."  # KVI2 W2b (review A2): screens
PEER_COUNT_SOME_KO = " 평가대상회사는 업종 앞 {d}자리에서 조건을 통과한 {p}곳 중 {k}곳을 선정하였습니다."
PEER_SHORT_KO = " 선정된 유사회사가 3곳 미만이어서 평가자가 유사회사를 직접 지정할 필요가 있습니다(별첨 2)."
PEER_MANUAL_KO = "평가자가 정한 후보 목록에서 사업 유사성을 검토하여 선정하였습니다."
# KVI2 R6-2b2: review candidates of a short target (src/pipeline/peer_candidates) - report sentence, Excel lines
PEER_CANDIDATES_KO = " 규칙이 찾은 검토 후보 {n}곳({names})은 사업 유사성을 확인하기 전이어서 포함하지 않았습니다(별첨 2)."
CANDIDATE_RULE_KO = {"A1": "주력 자회사 업종", "A2": "같은 업종 적자", "A3": "조건 하나로 빠짐"}
CANDIDATE_HEAD_KO = "검토 후보(미포함) — 기본값에 들어가지 않으며, 평가자가 고른 후보만 유사회사에 포함됩니다"


def peer_kept(cfg: dict) -> list:
    """The peers kept by the selection (a peer with include: false is a listed candidate left out)."""
    return [p for p in cfg.get("peers") or [] if p.get("include", True)]


def peer_sentence(cfg: dict) -> tuple[str, str] | None:
    """(the whole selection sentence, its count part) of a config, as the report says it - the Excel Peers!A3 shows the
    count part in the cell and the whole sentence in Guide 「시트별 설명」. None without peers."""
    ps = cfg.get("peer_screen") or {}
    lv = (ps.get("levels") or [None])[-1]
    kept = peer_kept(cfg)
    if not lv:
        return (PEER_MANUAL_KO, PEER_MANUAL_KO) if kept else None
    band = lv.get("band") or [None, None]
    rule = PEER_RULE_KO.format(lo=f"{band[0]:g}", hi=f"{band[1]:g}")
    every = lv.get("pass") == len(kept)
    count = (PEER_COUNT_ALL_KO if every else PEER_COUNT_SOME_KO).format(
        d=int(lv.get("ksic_digits") or 0), p=int(lv.get("pass") or 0), k=len(kept)
    )
    short = PEER_SHORT_KO.replace("(별첨 2)", "(보고서 별첨 2)") if ps.get("short") else ""
    return rule + count + short, (count + short).strip()


def relax_words(ps: dict | None, own_ksic: str = "", lang: str = "ko") -> str:
    """「완화 0단계(업종 자릿수만 넓힘)」: the relaxation step of the peer record and what it widened (KSIC digits shorter
    than the company's own code, the 0.1~10x band of step 1). R6-1b ④ - one text for the peer card, the relative tab,
    the Excel Peers sheet and the report."""
    w = PEER_WORDS[lang]
    ps = ps or {}
    step = int(ps.get("relax_step") or 0)
    lv = (ps.get("levels") or [{}])[-1]
    d = lv.get("ksic_digits")
    own = str(own_ksic or "")
    widened = bool(d) and own.isdigit() and int(d) < len(own)
    parts = ([w["band"]] if step >= 1 else []) + ([w["ksic"] if step == 0 else w["digits"].format(d=d)] if widened else [])
    open_ = "(" if lang == "ko" else " ("  # Korean writes 「0단계(…)」, English 「step 0 (…)」
    return w["step"].format(s=step) + open_ + (" · ".join(parts) if parts else w["none"]) + ")"


def peer_screen_ko(cfg: dict, ps: dict | None, both: int | None) -> tuple[str, str]:
    """KVI2 W2b item 4: the Korean screens' peer selection words, the report's (no 「완화 n단계」): (the record line = the
    report's count sentence, the short basis = 「업종 앞 2자리 · 시가총액 0.1~10배」). A hand-made config
    (no KSIC levels) says the report's hand sentence."""
    ps = ps or {}
    sent = peer_sentence({**cfg, "peer_screen": ps})
    if not ps.get("levels") or not sent:
        return (PEER_MANUAL_KO, PEER_WORDS["ko"]["manual"].format(k=len(peer_kept(cfg)), b="—" if both is None else int(both)))
    lv = ps["levels"][-1]
    short = f"업종 앞 {int(lv.get('ksic_digits') or 0)}자리" + (" · " + PEER_WORDS["ko"]["band"] if int(ps.get("relax_step") or 0) >= 1 else "")
    if int(lv.get("pass") or 0) == 0:  # KVI2 W2b (review A2): no 「0곳을 모두 선정」
        return PEER_NONE_KO.format(d=int(lv.get("ksic_digits") or 0)), short
    return sent[1].replace("선정하였습니다.", "선정했습니다."), short  # the usable peers have their own line (hold.p.chosen)


def screen_record(summ: dict | None, cfg: dict | None) -> dict:
    """KVI2 R6-1b: the peer-selection record a screen reads - the draft's record (cfg.peer_screen: short, pass_2digit,
    affiliate lists) with the run summary's copy on top (src/pipeline/run keeps only relax_step and levels there, so the
    summary alone never says 「Peer 부족」). One source for every screen."""
    return {
        **((cfg or {}).get("peer_screen") or {}),
        **{k: v for k, v in ((summ or {}).get("peer_screen") or {}).items() if v is not None},
    }


def peer_words(ps: dict | None, kept: int, both: int | None, own_ksic: str = "", lang: str = "ko") -> str:
    """「통과 9 · 선정 8 · 베타와 EV/EBITDA 모두 6 · 완화 0단계(업종 자릿수만 넓힘)」 (R6-1b ④): passed = the last tried
    KSIC level's pass count, selected = the peers kept (cap 8), both = the usable peers. 「Peer 부족」 is added when the
    record says so (R6-1b rule 1)."""
    w = PEER_WORDS[lang]
    ps = ps or {}
    if not ps.get("levels"):  # a hand-made config (RF · JW: a candidate list, no KSIC levels) - no pass count to show
        return w["manual"].format(k=int(kept), b="—" if both is None else int(both))
    lv = ps["levels"][-1]
    head = w["counts"].format(p=int(lv.get("pass") or 0), k=int(kept), b="—" if both is None else int(both))
    return head + " · " + relax_words(ps, own_ksic, lang) + (" · " + w["short"] if ps.get("short") else "")
