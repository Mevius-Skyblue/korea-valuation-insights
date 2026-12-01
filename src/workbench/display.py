"""Display wording of engine-made texts - one dictionary for the screen, the Excel model, the report and the 1-page summary
(KVI2 R3-9, config/r3_9.yaml item 19 and section0 c1).

The automatic draft (src/pipeline draft · diagnose, src/workbench/judge) writes judgement categories, items, details and
candidate labels as text into the draft config / summary and the public snapshots. Those stored texts are NOT changed
(no snapshot rebuild, values and verdicts byte for byte): this module only rewrites them when they are shown.

    plain_words(s)   internal codes -> plain words (the P7-C3 PLAIN table, moved here from app/wb/text.py so the Excel
                     and report builders use the same words)
    name(s)          a judgement text as shown: plain_words + the R3-9 renames of whole texts (NAMES)
    codes_in(text)   internal code strings left in a rendered text (tests: empty)
    kst(at)          a time written by the server (naive = the server's clock, UTC on the public deployment) in Korean time

Why a whole-text dictionary and not more regexes: a rename here must never touch a longer sentence that happens to contain
the same words (an engine sentence quoted in a reason, a filing title). NAMES keys are the texts after PLAIN.
"""

from __future__ import annotations

import re

# ---------------------------------------------------------------- P7-C3 polish plain_words: no internal codes on screen
PLAIN = [
    # KVI2 R3-10F (item 3): the default path's basis line read 「기본 경로 기본 방식((개발 단계) 사전 고정, (자동 진단 규칙): …」
    # - the same words as the products (src/report/wording): 「기본 경로(사전 고정)」
    (re.compile(r"기본 경로 v2\s*\([^()]*사전 고정[^()]*\)"), "기본 경로(사전 고정)"),
    (re.compile(r"기본 경로 v2"), "기본 경로"),
    # KVI2 R3-9 (item 22): the public mask of the peer size ratio read 「시가총액 대상의 (공개 비표시)배」
    (re.compile(r"시가총액 대상의 \(공개 비표시\)배"), "시가총액 범위 안(배수는 공개판에서 숨김)"),
    # KVI2 R3-9: 「자동 진단(config/… ranking)」 said 「자동 진단(자동 진단 규칙)」 - the same word twice
    (re.compile(r"자동 진단\s*\(config/[\w/.\-]+\.yaml(?:\s+[\w.\-]+)*\)"), "자동 진단"),
    (re.compile(r"\(?config/[\w/.\-]+\.yaml(?:\s+[\w.\-]+)*\)?"), "(자동 진단 규칙)"),
    # KVI2 R3-10 (1-C 13) / R3-10F (item 3): inside sentences the alternative path is 「3년 평균 기준」 (the old
    # 「3년 평균 방식」 was the R3-9 interim word; the item itself is renamed by NAMES)
    (re.compile(r"기본 경로 v1\s*\(대안\)"), "3년 평균 기준"),
    (re.compile(r"기본 경로 v1"), "3년 평균 기준"),
    (re.compile(r"\bv1:\s*"), "3년 평균 기준: "),
    (re.compile(r"\bv1\b"), "3년 평균 기준"),
    (re.compile(r"3년 평균 방식(?!\(이전 기본값\))"), "3년 평균 기준"),
    (re.compile(r"mechanical_v2|\bv2\b"), "기본 방식"),
    (re.compile(r"D6\s*적용\s*규칙|D6\s*규칙|\(D6\)|\bD6\b"), "비슷한 거래 이웃 방식 규칙"),
    (re.compile(r"\bN/M\b"), "계산 불가(대상 지표 ≤ 0)"),
    (re.compile(r"피어"), "Peer"),  # P7-U1 glossary: 'Peer' only on screen
    (re.compile(r"하위 25%"), "1사분위 이하"),
    (re.compile(r"상위 25%"), "3사분위 이상"),
    (re.compile(r"\bq25\b"), "1사분위"),
    (re.compile(r"\bq75\b"), "3사분위"),
    (re.compile(r"\b[A-Z]\d?[a-z]?-F\d+\b"), "(수정 규칙)"),
    (re.compile(r"\bP\d-[A-Z]\d?[a-z]?\b"), "(개발 단계)"),
    (re.compile(r"\bG\d+[a-z]?_[a-z_]+\b"), "(게이트 규칙)"),
    (
        re.compile(r"\b(ranking|review_ranked|peer_relax|short_history|basis_fill|exception_policy|mistag\.text_rule)\b"),
        "자동 진단",
    ),
]
# KVI2 R3-10 (1-C 13 · 17 · 27 · 36): engine sentences in plain Korean - applied after PLAIN, on every screen and product.
# The hold reasons use the same words as the company list (app dictionary home.why.*, tests/test_r3_10.py compares them).
REWRITE = [
    (re.compile(r"(\S+) 빼고 βu"), r"\1 제외 시 βu"),
    (re.compile(r"\bH1\s?(20\d\d) D&A 추정"), r"\1 상반기 D&A 추정"),
    (re.compile(r"\bH2\s?(20\d\d) D&A 추정"), r"\1 하반기 D&A 추정"),
    (re.compile(r"지주회사\(별도 매출 ÷ 연결 매출 ([\d.]+%) < (\d+%)\(지주형\)\)인데 연결 범위 상장 종속회사 0"),
     r"지주회사(별도 매출이 연결 매출의 \1로 \2 미만)인데 연결 범위에 상장 종속회사 없음"),
    (re.compile(r"별도 매출 ÷ 연결 매출 ([\d.]+%) < (\d+%)\(지주형\)"), r"별도 매출이 연결 매출의 \1로 \2 미만(지주회사형)"),
    (re.compile(r"회전일수 5년 평균 DSO (\d+)·DIO (\d+)·DPO (\d+)일"), r"회전일수 5년 평균 매출채권 \1일 · 재고자산 \2일 · 매입채무 \3일"),
    (re.compile(r"기본 DSO (\d+)·DIO (\d+)·DPO (\d+)일"), r"기본 매출채권 \1일 · 재고자산 \2일 · 매입채무 \3일"),
    (re.compile(r"\(DSO·DIO·DPO\)"), "(매출채권·재고자산·매입채무)"),
    (re.compile(r"DSO (\d+)일·DIO (\d+)일·DPO (\d+)일"), r"매출채권 \1일 · 재고자산 \2일 · 매입채무 \3일"),  # spec.fmt days3
    # field labels inside joined change texts (src/workbench/spec.LABEL stored in the audit) -> the table names
    (re.compile(r"Peer 쪽 이익률 수렴 비율"), "이익률의 Peer 수렴 비율"),
    # KVI2 R3-10F (item 3): 「Peer 쪽 수렴 / 이동」 in sentences -> the R3-9 word 「Peer 수렴」
    (re.compile(r"(?:Peer|피어) 쪽 수렴 비율"), "이익률의 Peer 수렴 비율"),
    (re.compile(r"(?:Peer|피어) 쪽 수렴"), "Peer 수렴"),
    (re.compile(r"(?:Peer|피어) 쪽 이동 폭|(?:Peer|피어) 쪽 이동"), "Peer 수렴 폭"),
    (re.compile(r"(?:Peer|피어) 쪽으로"), "Peer 수렴으로"),
    (re.compile(r"정상 영업이익률\(출발\)"), "정상화 영업이익률"),
    (re.compile(r"Rf 만기\(년\)"), "무위험이자율(Rf) 만기"),
    # hold reasons (src/pipeline/diagnose.py guard texts) -> the list's words
    (re.compile(r"지주회사: 연결 범위 상장 종속회사 0"), "지주회사(상장 종속회사 없음)"),
    (re.compile(r"대상 핵심 지표 결측"), "핵심 지표 없음"),
    (re.compile(r"SOTP 모회사 영업가치 ≤ 0"), "SOTP 모회사 영업가치 0 이하"),
    (re.compile(r"SOTP 주당\(상장 지분 할인 최대\) ÷ 종가 > (\d+)배"), r"SOTP 값이 종가의 \1배 초과"),
    (re.compile(r"SOTP 주당\(할인 0%\) ÷ 종가 < 1/(\d+)"), r"SOTP 값이 종가의 1/\1 미만"),
    (re.compile(r"주식가치 ≤ 0"), "주식가치 0 이하"),
    (re.compile(r"영구가치 비중 > (\d+%)"), r"영구가치 비중 \1 초과"),
    (re.compile(r"Peer 중앙값·시장가 양쪽과 (\d+)배 이상 차이"), r"Peer · 시장가와 \1배 이상 차이"),
    (re.compile(r"Peer 범위 해석 불가 \+ 시장가와 (\d+)배 이상 차이"), r"Peer 비교 불가 · 시장가와 \1배 이상 차이"),
]
# the canonical hold reason words by guard key (the company list, the summary chips and the first judgement say the same)
REASON = {
    "sotp_parent_ev": "SOTP 모회사 영업가치 0 이하",
    "sotp_share_mismatch": "SOTP 보유 수량 불일치",
    "sotp_market_low": "SOTP 값이 종가의 1/3 미만",
    "sotp_market_high": "SOTP 값이 종가의 3배 초과",
    "holding_no_listed_sub": "지주회사(상장 종속회사 없음)",
    "key_metric_missing": "핵심 지표 없음",
    "equity_nonpositive": "주식가치 0 이하",
    "terminal_heavy": "영구가치 비중 85% 초과",
    "far_from_both": "Peer · 시장가와 3배 이상 차이",
    "far_from_market": "Peer 비교 불가 · 시장가와 3배 이상 차이",
    # KVI2 R6-0 (config/r6_0.yaml guards): the hold kind 「입력 데이터 이상」
    "bs_item_zero": "재무상태표 항목 확인 필요",
    "bs_off_history": "재무상태표 · 운전자본이 과거와 크게 다름 — 확인 필요",
}
# KVI2 R6-0: a hold of the kind 「입력 데이터 이상」 (an input of the value is wrong, not just weakly supported): the headline
# places show no calculated value, the detail tables keep their numbers under a band. Same keys as src/pipeline/diagnose.
INPUT_KEYS = ("bs_item_zero", "bs_off_history")
INPUT_TEXT_RE = re.compile(r"^재무상태표 (?:항목 확인 필요|· 운전자본이 과거와 크게 다름)")
INPUT_LABEL = "데이터 확인 필요"  # the headline cell
INPUT_LABEL_LONG = "데이터 확인 필요(계산값 표시 안 함)"
INPUT_BAND = "입력 데이터 이상 — 아래 숫자는 틀릴 수 있음"
DROP_RE = re.compile(r"^(?P<n>.+?) 빼기$")  # KVI2 R3-9: a peer-removal candidate 「대덕전자 빼기」 -> 「대덕전자 제외」

CODE_RE = re.compile(
    r"config/[\w/.\-]+\.yaml|\bD6\b|\bN/M\b|(?:경로|방식)\s*v[12]\b|\bv[12]\s*(?:경로|방식)|mechanical"
    r"|\b[A-Z]\d?[a-z]?-F\d+\b|\bP\d-[A-Z]\d?[a-z]?\b"
    r"|\bG\d+[a-z]?_[a-z_]+\b|\bpremium_range\b|\breview_ranked\b"
)

# ---------------------------------------------------------------- KVI2 R3-9 renames of whole texts (after PLAIN)
# before (as the screen showed it in v2.4.2) -> after. The full table is in reports/r3_9_usability.md (Cowork checks it).
NAMES = {
    # categories
    "보고서 사람 작성 칸": "보고서 서술 칸",
    # items
    "SRP 열": "규모위험프리미엄(SRP) 수준",
    "3년 평균 방식(이전 기본값)": "출발 이익률·성장률(3년 평균과 비교)",
    "3년 평균 방식": "출발 이익률·성장률(3년 평균과 비교)",  # KVI2 R3-10: PLAIN no longer adds 「(이전 기본값)」
    "3년 평균 기준": "출발 이익률·성장률(3년 평균과 비교)",  # KVI2 R3-10F: PLAIN's word for v1 now
    # KVI2 R3-10 (1-C 13): field labels stored in the audit / compare texts (src/workbench/spec.LABEL) -> the table names
    "Peer 쪽 이익률 수렴 비율": "이익률의 Peer 수렴 비율",
    "정상 영업이익률(출발)": "정상화 영업이익률",
    "Rf 만기(년)": "무위험이자율(Rf) 만기",
    "Peer 목록": "Peer 목록",
    "운전자본 회전일수(매출채권·재고자산·매입채무)": "운전자본 회전일수(매출채권·재고자산·매입채무)",
    "±2%p(성장·이익률) 기본값, g 2%": "시나리오 폭(기본 ±2%p)",
    "g 2%(사람 값 기본)": "영구성장률(초안 기본값 2%)",
    "신용등급 자동 탐색 안 함": "타인자본비용(Kd) 신용등급(자동으로 찾지 않음)",
    "목표 D/E(자기 평균)": "목표 부채비율 D/E(자기 평균)",
    "Rf 만기": "무위험이자율(Rf) 만기",
    "MRP": "시장위험프리미엄(MRP)",
    "Peer 쪽 수렴 비율": "이익률의 Peer 수렴 비율",
    # candidates of 출발 이익률·성장률
    "3년 평균 방식: 3년 평균 이익률": "3년 평균 이익률",
    "3년 평균 방식: 매출 CAGR 출발 성장률": "매출 CAGR로 출발 성장률",
    "3년 평균 기준: 3년 평균 이익률": "3년 평균 이익률",
    "3년 평균 기준: 매출 CAGR 출발 성장률": "매출 CAGR로 출발 성장률",
}


def plain_words(s):
    """Internal codes in auto-draft texts -> plain words (config/p7c3.yaml polish.plain_words)."""
    if not isinstance(s, str):
        return s
    for pat, rep in PLAIN:
        s = pat.sub(rep, s)
    for pat, rep in REWRITE:
        s = pat.sub(rep, s)
    return s


def name(s):
    """A judgement category / item / candidate label as shown (screen, Excel Judgements and Diagnostics sheets, report,
    1-page summary): plain_words, then the R3-9 rename of the whole text (NAMES; a text that is not a key stays as it
    is), and 「X 빼기」 -> 「X 제외」. Only for judgement texts - a bare 「MRP」 elsewhere (a table cell) is not renamed."""
    s = plain_words(s)
    if not isinstance(s, str):
        return s
    s = NAMES.get(s, s)
    m = DROP_RE.match(s)
    return f"{m.group('n')} 제외" if m else s


def input_hold(summ: dict | None) -> bool:
    """KVI2 R6-0: the draft summary carries an input-data hold (guard reason keys, or the headline reason texts when only
    those are kept: the headline of a loss-path draft, a confirmed session's auto-hold record). The caller decides whether
    the hold is still the headline (not confirmed)."""
    s = summ or {}
    keys = [r.get("key") for r in ((s.get("diagnostics") or {}).get("guard") or {}).get("reasons") or [] if isinstance(r, dict)]
    if any(k in INPUT_KEYS for k in keys):
        return True
    hl = s.get("headline") or {}
    texts = (hl.get("reasons") or []) + (hl.get("dcf_hold_reasons") or []) + (hl.get("auto_hold_reasons") or [])
    return any(isinstance(x, str) and INPUT_TEXT_RE.match(x) for x in texts)


def products_input_hold(guard: dict | None, wb: dict | None) -> bool:
    """KVI2 R6-0: the Excel model / report of this config carries the input-data hold label in its headline places.
    A session config (wb = its 'workbench' record): the automatic draft was held for input data and this file is not a
    person's confirmation (public-mode export = not a confirmation, as the 1-page summary). An automatic draft (no wb):
    the engine guard of this run has an input-data reason. Values and formulas are never changed by the label."""
    if wb:
        return wb.get("mode") != "pc" and any(
            isinstance(x, str) and INPUT_TEXT_RE.match(x) for x in wb.get("auto_hold_reasons") or []
        )
    return any(isinstance(r, dict) and r.get("key") in INPUT_KEYS for r in (guard or {}).get("reasons") or [])


def codes_in(text: str) -> list[str]:
    """Internal code strings left in a rendered screen text (test: empty)."""
    return sorted(set(m.group(0) for m in CODE_RE.finditer(text or "")))


def kst(at, clock: bool = False) -> str:
    """A time written by the server ('YYYY-MM-DDTHH:MM:SS', naive = the server's local clock, UTC on the public
    deployment) as Korean time: 'YYYY-MM-DD HH:MM', or 'HH:MM' with clock=True. The stored value is not changed."""
    from datetime import datetime, timedelta, timezone

    if not at:
        return ""
    try:
        d = datetime.fromisoformat(str(at))
    except ValueError:
        return str(at)
    d = (d if d.tzinfo else d.astimezone()).astimezone(timezone(timedelta(hours=9)))
    return d.strftime("%H:%M" if clock else "%Y-%m-%d %H:%M")
