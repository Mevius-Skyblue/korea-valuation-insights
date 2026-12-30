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
from functools import lru_cache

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
    "debt_unread": "차입금 확인 필요",  # KVI2 R6-2c4a3 (config/p7x2b.yaml params.debt_unread)
}
# KVI2 R6-0: a hold of the kind 「입력 데이터 이상」 (an input of the value is wrong, not just weakly supported): the headline
# places show no calculated value, the detail tables keep their numbers under a band. Same keys as src/pipeline/diagnose.
INPUT_KEYS = ("bs_item_zero", "bs_off_history", "debt_unread")
INPUT_TEXT_RE = re.compile(r"^(?:재무상태표 (?:항목 확인 필요|· 운전자본이 과거와 크게 다름)|차입금 확인 필요)")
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


# ---------------------------------------------------------------- KVI2 W1: valuation terms of the Korean edition
# The words of the external valuation opinions (docs/glossary_ko.md section 6, config/w1.yaml terms T1~T14): the one
# table for every Korean place - the screen dictionaries were rewritten with it line by line (scripts/audit/w1_apply.py),
# engine texts are passed through it when a Korean screen draws them (app/wb/text.plain_words · jname), and the Excel /
# report words when they are written (src/report/wording.plain). The stored engine texts, the English screens
# (app/wb/engine_en reads display.name / plain_words, which stay as they were) and defined names do not change.
# Longest phrases first; every rule is idempotent (a new word never contains an old one: tests/test_w1.py).
TERMS = [
    # T3 · T4 terminal value and its model
    (re.compile(r"영구가치\s?\(TV\)\s?·?\s?항상성장모형\s?\(Gordon Growth\)"), "영구현금흐름 · 영구성장모형"),
    (re.compile(r"항상성장모형\s?\(Gordon Growth\)"), "영구성장모형"),
    (re.compile(r"영구가치 현재가치\s?\(PV of TV\)"), "영구현금흐름의 현재가치"),
    (re.compile(r"영구가치 현재가치"), "영구현금흐름의 현재가치"),
    (re.compile(r"영구가치 비중\s?\((?:TV|TV / EV)\)"), "영구현금흐름 비중"),
    (re.compile(r"내재 영구가치 배수"), "영구현금흐름 내재 배수"),
    (re.compile(r"영구가치\s?\(Gordon\)"), "영구현금흐름(영구성장모형)"),
    (re.compile(r"Gordon 영구가치"), "영구성장모형"),  # KVI2 W1 verification: 「1주당 가치(원, 영구성장모형)」
    (re.compile(r"영구가치"), "영구현금흐름"),
    (re.compile(r"\s?\(TV\)|\s?\(PV of TV\)"), ""),
    (re.compile(r"(?<![A-Za-z_])TV(?![A-Za-z_])"), "영구현금흐름"),
    (re.compile(r"Gordon Growth|Gordon\(가치동인\)|(?<![A-Za-z_])Gordon(?![A-Za-z_])|항상성장모형"), "영구성장모형"),
    # T5
    (re.compile(r"할인계수"), "현가계수"),
    # T13 mid-year -> 연중 할인 (「기말 할인」 stays)
    (re.compile(r"기중 할인\s?\(Mid-year\)"), "연중 할인"),
    (re.compile(r"기간 중간 할인\s?\(mid-year\)"), "연중 할인(기간 중간)"),
    (re.compile(r"[Mm]id-year 할인"), "연중 할인"),
    (re.compile(r"[Mm]id-year면"), "연중 할인이면"),
    (re.compile(r"[Mm]id-year|기중 할인"), "연중 할인"),
    # T9
    (re.compile(r"수렴 구간\s?\(Fade\)"), "수렴 구간"),
    (re.compile(r"(?<![A-Za-z_])[Ff]ade(?![A-Za-z_])"), "수렴 구간"),
    # T11 · T8 per share
    (re.compile(r"주당 내재가치"), "1주당 가치"),
    (re.compile(r"추정 내재가치"), "추정 1주당 가치"),
    (re.compile(r"내재가치"), "평가액"),
    (re.compile(r"(?<![1１])주당\s?가치"), "1주당 가치"),
    # T7
    (re.compile(r"주주가치\s?\(Equity\)"), "주식가치"),
    (re.compile(r"주주가치"), "주식가치"),
    # T2 영업가치 (multiple names EV/EBITDA · EV/Sales, 「EV 배수」, a peer's market EV 「음의 EV」 / 「EV = 시가총액 …」 stay)
    (re.compile(r"기업가치\s?\(EV, ([^)]*)\)"), r"영업가치(\1)"),
    (re.compile(r"기업가치\s?\(EV\)|기업가치 EV"), "영업가치"),
    (re.compile(r"기업가치"), "영업가치"),
    (re.compile(r"(?<![A-Za-z/_가-힣])(?<!음의 )EV(?![A-Za-z/_])(?! 배수)(?! = 시가총액)"), "영업가치"),
    # T10 (the sheet name 「Peers」 stays)
    (re.compile(r"상장사\(Peer\)|비슷한 회사\(Peer\)"), "유사회사"),  # validation.json 「비슷한 회사(피어)」
    (re.compile(r"Peer Set"), "유사회사 목록"),
    (re.compile(r"(?<![A-Za-z_])[Pp]eer(?![A-Za-z_])|피어"), "유사회사"),
    # T6 · T14
    (re.compile(r"FCFF 현재가치\s?\(PV\)"), "잉여현금흐름의 현재가치"),
    (re.compile(r"FCFF_N"), "마지막 해 잉여현금흐름"),
    (re.compile(r"(?<!잉여현금흐름\()(?<![A-Za-z_])FCFF(?![A-Za-z_])"), "잉여현금흐름"),
    (re.compile(r"(정규화|명시 기간|누적) FCF(?![A-Za-z_])"), r"\1 잉여현금흐름"),
    (re.compile(r"세후영업이익\s?\(NOPAT\)"), "세후영업이익"),
    (re.compile(r"(?<![A-Za-z_])NOPL?AT(?![A-Za-z_])"), "세후영업이익"),
    # T1
    (re.compile(r"예측\s?기간"), "추정기간"),
    (re.compile(r"예측"), "추정"),
]
# The particle after a new word that ends in a final consonant where the old one did not (영구가치는 -> 영구현금흐름은,
# FCFF와 -> 잉여현금흐름과, TV가 -> 영구현금흐름이, Fade로 -> 수렴 구간으로, 내재가치를 -> 평가액을): a wrong particle after
# these words is never right Korean, so the fix is safe on any text (and idempotent).
PARTICLE = (
    re.compile(r"(현금흐름|수렴 구간|연중 할인|평가액)(는|를|와|로|라는|라고|가(?![가-힣]))"),  # 「다음 해 현금흐름로」 too
    {"는": "은", "를": "을", "와": "과", "로": "으로", "라는": "이라는", "라고": "이라고", "가": "이"},
)
# Korean-edition renames of whole texts after TERMS (a plain result that reads badly)
KO_NAMES = {
    "유사회사 유사성": "유사회사 적합성",
}


def ko_terms(s):
    """A Korean-edition text in the term table's words (TERMS). Non-text passes."""
    if not isinstance(s, str) or not s:
        return s
    for pat, rep in TERMS:
        s = pat.sub(rep, s)
    rx, fix = PARTICLE
    return rx.sub(lambda m: m.group(1) + fix[m.group(2)], s)


def ko(s):
    """ko_terms + the whole-text renames (KO_NAMES): the W1 words the Excel and the report start from (each then applies
    its own scope of the display term table - src/display_terms.py)."""
    s = ko_terms(s)
    return KO_NAMES.get(s, s) if isinstance(s, str) else s


@lru_cache(maxsize=65536)
def _ko_screen(s: str) -> str:
    from src import display_terms as DT

    return DT.rewrite(ko(s), "screen")


def ko_screen(s):
    """KVI2 W2b item 7: an engine text (judgement category · item · detail · candidate, hold reason, peer record, check
    list, breakdown) as a Korean screen draws it = the W1 words (ko) + the screen rules of the ONE display term table
    (config/display_terms.yaml rules.screen + the shared Excel rules). Display only - the stored text, the keys and the
    session files are unchanged. Cached: the screens draw the same texts many times. Non-text passes."""
    if not isinstance(s, str) or not s:
        return s
    return _ko_screen(s)


# KVI2 W1 (T6 · T12, pairing rule ①): the first mention on a page / sheet / report section is 「한국어(약어)」. The particle
# right after it follows the Korean word (가중평균자본비용 ends in ㅇ: 「WACC는」 -> 「가중평균자본비용(WACC)은」); 잉여현금흐름 is
# already Korean, so its particle is right as written. Used by the Excel writer (per sheet, prose cells), the report (per
# level-1 section, prose) and the Korean screens (written by hand at the first mention of a page).
PAIR_WORDS = {
    "WACC": ("가중평균자본비용(WACC)", re.compile(r"(?<![A-Za-z_(가-힣])WACC(?![A-Za-z_)])(로(?!서)|는|가|를|와)?")),
    "잉여현금흐름": ("잉여현금흐름(FCFF)", re.compile(r"잉여현금흐름(?!\()()")),
}
_CONSONANT = {"로": "으로", "는": "은", "가": "이", "를": "을", "와": "과"}


def pair_first(text, word: str):
    """(text, state) for one PAIR_WORDS word: 'paired' when the pair is written now, 'seen' when the text already has the
    pair, '' when the word is not in the text (callers keep a per-page set of words done)."""
    pair, rx = PAIR_WORDS[word]
    if not isinstance(text, str) or not text:
        return text, ""
    if pair in text:
        return text, "seen"
    m = rx.search(text)
    if not m:
        return text, ""
    j = m.group(1) or ""
    return text[: m.start()] + pair + (_CONSONANT.get(j, j) if word == "WACC" else j) + text[m.end():], "paired"
