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
    # KVI2 R3-9 (item 22): the public mask of the peer size ratio read 「시가총액 대상의 (공개 비표시)배」
    (re.compile(r"시가총액 대상의 \(공개 비표시\)배"), "시가총액 범위 안(배수는 공개판에서 숨김)"),
    # KVI2 R3-9: 「자동 진단(config/… ranking)」 said 「자동 진단(자동 진단 규칙)」 - the same word twice
    (re.compile(r"자동 진단\s*\(config/[\w/.\-]+\.yaml(?:\s+[\w.\-]+)*\)"), "자동 진단"),
    (re.compile(r"\(?config/[\w/.\-]+\.yaml(?:\s+[\w.\-]+)*\)?"), "(자동 진단 규칙)"),
    (re.compile(r"기본 경로 v1\s*\(대안\)"), "3년 평균 방식(이전 기본값)"),
    (re.compile(r"기본 경로 v1"), "3년 평균 방식(이전 기본값)"),
    (re.compile(r"\bv1:\s*"), "3년 평균 방식: "),
    (re.compile(r"\bv1\b"), "3년 평균 방식"),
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
}


def plain_words(s):
    """Internal codes in auto-draft texts -> plain words (config/p7c3.yaml polish.plain_words)."""
    if not isinstance(s, str):
        return s
    for pat, rep in PLAIN:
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
