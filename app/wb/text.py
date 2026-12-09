"""Wording of the work screen (config/p7c2.yaml wording): plain-Korean glossary tooltips, the disclaimer, DART links and the
forbidden-expression check used on rendered screens and export texts.

    term(key)            <abbr> with a one-line explanation (first use of a technical term)
    dart_link(rcept)     DART viewer link of a filing (link only: no filing text is copied)
    quote(text)          DART text shown as a quotation (excluded from the forbidden-expression check, not from the
                         evaluator-name check)
    check(text, names, evaluators)  -> list of hits (empty = clean)
"""

from __future__ import annotations

import html
import re

DISCLAIMER = (
    "투자 권유가 아닙니다. 공개 자료와 정한 규칙으로 계산한 가정 하의 추정 1주당 가치(예시)이며, 특정 종목의 가치·가격에 대한 "
    "의견이 아닙니다. 자동 생성 초안이므로 평가방법 선택 근거·주요 가정의 합리성·평가상 한계는 평가자가 작성합니다."
)
FOOT_LINE_PC = "가정 하의 추정 1주당 가치(예시) · 투자 권유 아님 · 출처 DART · ECOS · 한국거래소 통계정보"
FOOT_LINE_PUBLIC = "가정 하의 추정 1주당 가치(예시) · 투자 권유 아님 · 출처 DART · ECOS · 시세는 사용자 입력"
# P7-U3 U3-4a: the project introduction (one-page PDF) and the public repository, from the app (⋯ menu, footer)
REPO_URL = "https://github.com/Mevius-Skyblue/korea-valuation-insights"
ONEPAGE_URL = REPO_URL + "/blob/main/docs/KVI_onepage.pdf"


def project_links() -> str:
    """'프로젝트 소개(PDF) ↗ · GitHub ↗' as HTML links (new tab)."""
    return (
        f"<a href='{ONEPAGE_URL}' target='_blank' rel='noopener'>프로젝트 소개(PDF) ↗</a> · "
        f"<a href='{REPO_URL}' target='_blank' rel='noopener'>GitHub ↗</a>"
    )


SOURCES_PC = "출처: DART 전자공시(접수번호 링크), 한국거래소 통계정보, 한국은행 ECOS"
SOURCES_PUBLIC = "출처: DART 전자공시(접수번호 링크), 한국은행 ECOS, 시세는 사용자 입력"
PUBLIC_NOTICE = (
    "가정 하의 추정 1주당 가치(예시)입니다. 투자 권유가 아닙니다. 출처: DART 전자공시·한국은행 ECOS·사용자가 입력한 시세. "
    "한국거래소 시세는 이 화면에 없으며, 주가·VWAP은 직접 넣습니다(넣은 값의 정확성은 입력한 사람 책임)."
)
DART_VIEW = "https://dart.fss.or.kr/dsaf001/main.do?rcpNo="

GLOSSARY = {
    "WACC": "가중평균자본비용. 자기자본비용과 세후 타인자본비용을 시가 기준 비중으로 평균한 할인율",
    "βu": "Unlevered Beta. 유사회사의 주가 베타에서 부채 효과를 뺀 값(사업 위험만)",
    "D/E": "부채 ÷ 자기자본 시가. Unlevered Beta를 대상 회사 자본구조로 다시 늘릴 때 씀",
    "Kd": "세전 타인자본비용(차입 금리)",
    "MRP": "시장위험프리미엄. 주식시장 기대수익률 − 무위험수익률",
    "SRP": "규모위험프리미엄. 작은 회사에 더하는 추가 할인율(근거 표가 있을 때만)",
    "Rf": "무위험수익률. 국고채 금리(기본 5년, 선택 10년)",
    "영구성장률": "추정기간 뒤 현금흐름이 매년 자라는 비율(g)",
    "영구현금흐름 비중": "영업가치 중 추정기간 뒤(영구) 부분이 차지하는 비중",
    "SOTP": "부분 합산법. 모회사 사업 가치 + 상장 종속회사 지분 시가 + 비상장 지분 장부를 더함",
    "비지배지분": "연결 자회사 중 다른 주주 몫. 주식가치에서 뺌",
    "VWAP": "거래량 가중 평균 주가(20거래일)",
    "유사회사": "비슷한 업종·규모의 비교 회사",
    "수렴 시험": "DCF 1주당 값이 유사회사 배수 범위(사분위) 안에 있는지 보는 기록용 시험",
    "판단 목록": "평가자가 확인·결정해야 할 항목을 1주당 영향이 큰 순서로 정렬한 목록",
    "LTM": "최근 12개월 합계(직전 사업연도 + 올해 반기 − 작년 반기)",
    "CAGR": "연평균 성장률",
    "순차입금": "이자부부채(리스부채 포함) − 현금성자산. 외부평가의견서의 「이자부부채 − 현금성자산」과 같음",  # KVI2 W1 item 27
    "경영권 프리미엄": "최대주주 지분 거래 가격이 공시 전 시장가보다 높은 비율(과거 거래 집계)",
    "RONIC": "새로 투자한 자본의 수익률. 수렴·영구 구간 재투자율에 씀",
    "게이트": "자동 평가를 할 수 있는 회사인지 거르는 사전 규칙(9개)",
    "대조": "엑셀 수식으로 다시 계산한 값과 계산 엔진 값이 같은지 확인",
}

# forbidden expressions (config/p7c2.yaml wording.forbidden / brands / name_flags)
FORBIDDEN = [
    r"목표\s?주가",
    r"(?<![가-힣])매수(?![가-힣])",
    r"(?<![가-힣])매도(?![가-힣])",
    r"저평가",
    r"고평가",
    r"추천",
    r"투자\s?의견",
    "영국" + "공인회계사",
]  # P7-C3: built so the literal title never appears in the public code
BRANDS = ["Bloomberg", "블룸버그", "FactSet", "팩트셋", "Capital IQ", "Refinitiv", "리피니티브", "Morningstar", "모닝스타"]
QUOTE_RE = re.compile(r'<span class="wb-quote"[^>]*>.*?</span>', re.S)
TAG_RE = re.compile(r"<[^>]+>")


def term(key: str, label: str | None = None) -> str:
    tip = GLOSSARY.get(key, "")
    return (
        f'<abbr class="wb-term" title="{html.escape(tip)}">{html.escape(label or key)}</abbr>'
        if tip
        else html.escape(label or key)
    )


def dart_link(rcept: str, label: str | None = None) -> str:
    return f'<a href="{DART_VIEW}{rcept}" target="_blank" rel="noopener">{html.escape(label or rcept)}</a>'


def quote(text: str, n: int = 160) -> str:
    t = str(text or "")
    if len(t) > n:
        t = t[:n] + "…"
    return f'<span class="wb-quote">{html.escape(t)}</span>'


def plain(markup: str, keep_quotes: bool = True) -> str:
    """Visible text of a markdown/HTML string (quotations removed unless keep_quotes)."""
    s = markup if keep_quotes else QUOTE_RE.sub(" ", markup)
    return html.unescape(TAG_RE.sub(" ", s))


def check(text: str, names: list[str] = (), evaluators: list[str] = (), quotes_removed: bool = False) -> list[dict]:
    """Forbidden expressions, brand names, '누락·위반' next to a company name, evaluator names (all of them, quotations too).
    `text` may contain HTML; quotations (span.wb-quote) are dropped for the wording checks unless already removed."""
    hits = []
    full = plain(text, keep_quotes=True)
    own = full if quotes_removed else plain(text, keep_quotes=False)
    for pat in FORBIDDEN:
        for m in re.finditer(pat, own):
            hits.append({"kind": "forbidden", "term": m.group(0), "context": own[max(0, m.start() - 25) : m.end() + 25]})
    for b in BRANDS:
        if b.lower() in own.lower():
            i = own.lower().index(b.lower())
            hits.append({"kind": "brand", "term": b, "context": own[max(0, i - 25) : i + len(b) + 25]})
    for nm in [n for n in names if n and len(n) >= 2]:
        for m in re.finditer(re.escape(nm) + r".{0,20}?(누락|위반)", own):
            hits.append({"kind": "name_flag", "term": m.group(0), "context": m.group(0)})
    for ev in [e for e in evaluators if e and len(e) >= 2]:
        if ev in full:
            i = full.index(ev)
            hits.append({"kind": "evaluator", "term": ev, "context": full[max(0, i - 25) : i + len(ev) + 25]})
    return hits


MARKET_AMOUNT = re.compile(r"(시가총액|시가|종가|시장가)(\s*(?:합계|기준)?\s*)(-?[\d,]+(?:\.\d+)?)\s*(조원|억원|억|백만원|원)")


def public_mask(s: str) -> str:
    """Public mode: amounts that come from market prices in auto-draft texts ('우선주 시가 12억', '종가 12,345원') are not
    shown (the user's inputs are shown elsewhere); KVI2 R3-4 0-1: nor ratios to the as-of market cap (public_ratio_mask)."""
    return public_ratio_mask(MARKET_AMOUNT.sub(lambda m: f"{m.group(1)}{m.group(2)}(공개 모드 비표시)", str(s or "")))


# KVI2 R3-4 0-1 (config/r3_4.yaml): engine texts with a ratio to the as-of market cap (KRX file of the as-of date, not
# the example price). Next to a value the snapshot shows (cash-like, revenue, NCI book) the ratio gives the market cap
# back, so public texts keep the meaning and the rule's threshold only - never the company's own ratio.
_PCT = r"-?[\d,]+(?:\.\d+)?\s*%"
_CMP = {"<": "미만", "≥": "이상", ">=": "이상", ">": "초과", "≤": "이하", "<=": "이하"}
RATIO_RULES = [
    # human_review 비영업·현금성 분류(추가): src/pipeline/draft.py (cash-like >= 50% of the market cap)
    (
        re.compile(r"현금성\s*자산\s*=\s*시가총액의\s*" + _PCT),
        "현금성 자산 비중이 큼(시가총액의 50% 이상) — 영업용 현금인지 확인",
    ),
    # 'X ÷ 시가총액 33.3% ≥ 10%' / '매출 ÷ 시가총액 2.0% < 5%' (made-up numbers) (draft.py NCI note, gate.loss_eligible): keep the threshold
    (
        re.compile(r"([÷/]\s*시가총액)\s*" + _PCT + r"\s*(<=|>=|<|≥|>|≤)\s*(" + _PCT + ")"),
        lambda m: f"{m.group(1)} {m.group(3).replace(' ', '')} {_CMP[m.group(2)]}",
    ),
    # gate.loss_eligible pass note '매출 1,234억, 시가총액의 44%' (made-up)
    (re.compile(r"(매출\s*[\d,]+(?:\.\d+)?\s*억\s*,\s*)시가총액의\s*" + _PCT), r"\1매출 ÷ 시가총액 기준 이상"),
    # anything else of the same kind: the number goes
    (re.compile(r"시가총액의\s*" + _PCT), "시가총액 대비 비율(공개 비표시)"),
    (re.compile(r"([÷/]\s*시가총액)\s*" + _PCT), r"\1 (공개 비표시)"),
    (re.compile(r"((?:시가총액|시총|주가|종가|시장가)\s*대비)\s*" + r"-?[\d,]+(?:\.\d+)?\s*(%|배)"), r"\1 (공개 비표시)"),
    (re.compile(r"((?:시총|주가|종가|시장가)의)\s*" + r"-?[\d,]+(?:\.\d+)?\s*(%|배)"), r"\1 (공개 비표시)"),
]
# the forms the bundle check looks for (scripts/bundle_check/wording.py): a number right after a market-cap ratio phrase
# Only market-cap forms: a screen line 「주가 대비 −22.4%」 compares with the price the person typed (public mode), which
# gives nothing back; engine texts with a close ratio would still be masked by RATIO_RULES above.
RATIO_HIT = [
    re.compile(r"시가총액의\s*" + _PCT),
    re.compile(r"[÷/]\s*시가총액\s*" + _PCT + r"(?!\s*(?:미만|이상|초과|이하))"),
    re.compile(r"(?:시가총액|시총)\s*대비\s*-?[\d,]+(?:\.\d+)?\s*(?:%|배)"),
    re.compile(r"시총의\s*-?[\d,]+(?:\.\d+)?\s*(?:%|배)"),
]
RATIO_OK = re.compile(
    r"시가총액의\s*50%\s*이상|100억원?,\s*시가총액의 5%|매출 ÷ 시가총액 [\d.]+% (?:미만|이상)|÷ 시가총액 [\d.]+% (?:미만|이상|초과|이하)"
)


def public_ratio_mask(s: str) -> str:
    """One pass: rule-threshold texts and the phrases the first three rules write are kept apart (placeholders) so the
    general rules after them do not mask a threshold again; the same text twice gives the same result (idempotent)."""
    s = str(s or "")
    if "시가총액" not in s and "시총" not in s and "주가" not in s and "종가" not in s and "시장가" not in s:
        return s
    kept: list[str] = []

    def keep(txt: str) -> str:
        kept.append(txt)
        return f"\x00{len(kept) - 1}\x00"

    s = RATIO_OK.sub(lambda m: keep(m.group(0)), s)
    for i, (pat, rep) in enumerate(RATIO_RULES):
        if i < 3:
            s = pat.sub(lambda m, rep=rep: keep(rep(m) if callable(rep) else m.expand(rep)), s)
        else:
            s = pat.sub(rep, s)
    return re.sub(r"\x00(\d+)\x00", lambda m: kept[int(m.group(1))], s)


def ratio_hits(s: str) -> list[str]:
    """Market-cap ratio numbers left in a text (the rule thresholds written by public_ratio_mask are not hits)."""
    s = RATIO_OK.sub(" ", str(s or ""))
    return [m.group(0) for p in RATIO_HIT for m in p.finditer(s)]


PRICE_JUDGED = "(기준일 실제 종가로 작성자 환경에서 판정 · 예시 주가와 무관)"


def public_reason(s: str) -> str:
    """KVI2 R1-5 (U6-3): in public mode a hold reason that uses the market price says that the PC decided it with the
    as-of close (the public screen's example price plays no part); the decision itself is unchanged."""
    s = str(s or "")
    if ("시장가" in s or "종가" in s) and PRICE_JUDGED not in s:
        return f"{s} {PRICE_JUDGED}"
    return s


def mrp_source_label(s: str) -> str:
    """Practice source classes on screen: brand names of data terminals -> a generic label."""
    return {"Bloomberg": "정보 단말 과거 평균"}.get(s, s)


# ---------------------------------------------------------------- P7-C3 polish plain_words: no internal codes on screen
# KVI2 R3-9: the table moved to src/workbench/display.py (one dictionary for the screen, the Excel model, the report and
# the 1-page summary); the names stay importable from here
from src.workbench.display import CODE_RE, PLAIN, codes_in, name  # noqa: E402,F401

# KVI2 W2b item 7: the Korean screens draw engine words through the shared term table's screen rules (W1 terms +
# config/display_terms.yaml rules.screen, cached); the stored engine texts are unchanged
from src.workbench.display import ko_screen as ko_terms  # noqa: E402
from src.workbench.display import plain_words as plain_ko  # noqa: E402

HANGUL = re.compile(r"[가-힣]")

# KVI2 R6-S 3: a stored alternative can start with its own 「후보: 」 head (diagnose.dna_alarm) while the screens put the
# label 「자동 진단 대안: 」 in front - the screen drops that second head (the stored text is unchanged)
ALT_HEAD = re.compile(r"^\s*(?:후보|Candidate|Option)\s*:\s*", re.I)
# KVI2 R6-S 4: 「증권발행결과」 filings count rights issues too, not only CB / BW / EB - the Korean screens say so
# (the English form is in app/wb/engine_en.py); the stored judgement text is unchanged
ISSUE_RESULT = ("증권발행결과", "증권 발행 결과(유상증자 · 사채 포함)")


def alt_body(s) -> str:
    """The alternative after the screen label: without a leading 「후보: 」 / 'Candidate:' head."""
    return ALT_HEAD.sub("", str(s or ""), count=1)


def issue_ko(s):
    """Korean screens: 「증권발행결과」 -> 「증권 발행 결과(유상증자 · 사채 포함)」 (any other value unchanged)."""
    return s.replace(*ISSUE_RESULT) if isinstance(s, str) and ISSUE_RESULT[0] in s else s




ISSUE_EN = "securities issue result"  # the English of 증권발행결과 (engine_en)


def item_cut(s, n: int = 60) -> str:
    """A judgement item cut to n characters for a table cell (R3-10). KVI2 R6-S 4: the ' · ' part that holds the
    issue-result words is shown whole (Korean 「증권 발행 결과(유상증자 · 사채 포함) …」, English '… securities issue result
    filings (share and bond issues)'), so the longer wording never cuts them off or pushes earlier stored words out."""
    s = str(s or "")
    cut = n
    for w in (ISSUE_RESULT[1], ISSUE_EN):
        i = s.find(w)
        if i >= 0:
            j = s.find(" · ", i + len(w))  # the part ends at the next separator (or the end)
            cut = max(cut, len(s) if j < 0 else j)
    return s[:cut]


def _en_page() -> bool:
    from app.wb.i18n import lang

    return lang() == "en"


def plain_words(s, terms: bool = True):
    """An engine text as the page shows it: Korean screens = display.plain_words (as before); English screens = its
    English (app/wb/engine_en.py, KVI2 R3-10 section 2) - the Korean form when no English is known (the English-screen
    check, tests/test_r3_10.py, finds such a line). The public-price note is added in the page's language.
    KVI2 W1: Korean screens also in the term table's words (display.ko, docs/glossary_ko.md section 6) - terms=False for
    a quote of a filing (a peer's business overview), which keeps its own words."""
    k = plain_ko(s)
    if not isinstance(k, str) or not _en_page():
        return issue_ko(ko_terms(k) if terms else k)  # KVI2 R6-S 4 · W1
    from app.wb import engine_en

    if not HANGUL.search(k):  # KVI2 R3-10F (item 13): units in a text without Korean too (「±1%p」 -> 「±1pp」)
        return engine_en.units(k)
    from app.wb.i18n import t

    extra = ""
    if PRICE_JUDGED in k:
        k, extra = k.replace(PRICE_JUDGED, "").strip(), " " + t("hold.tip.price_public")
    e = engine_en.en(k)
    return (e if e is not None else k) + extra


ENGINE_MSG = {
    # src/workbench/session.py set_value warning, revert / resolve refusals (KVI2 R3-10 1-C 31 · 32)
    "세전 Kd가 Rf보다 낮다(정책 금리 등 근거 확인)": "msg.kd_below_rf",
    "계산 불가": "msg.na",
    "확정 기록과 산출물 파일은 세션 파일에 들어가지 않습니다. 필요하면 다시 확정해 주세요.": "msg.sf_conf",
    # src/workbench/recalc.py (Peer change without per-peer prices; bundle check 4: 「피어」 · 「PC 모드」 on the screen)
    "피어 구성을 바꾼 βu는 피어별 시세가 있어야 계산합니다(PC 모드). βu를 직접 입력하면 계산합니다": "msg.peer_beta_pc",
}
ENGINE_MSG_RE = [
    (re.compile(r"^버전 (\d+)이 없다$"), "msg.no_version"),
    (re.compile(r"^지금 가정이 이미 v(\d+)[와과] 같다$"), "msg.same_version"),
    (re.compile(r"WACC must exceed g"), "msg.wacc_g"),
]


def engine_msg(s: str) -> str:
    """A message the engine wrote (Korean 「~다」 notes, an English exception) in the screen's words and language. Unknown
    messages: 「~다」 at the end -> 「~습니다」 on Korean screens (the content is the engine's)."""
    from app.wb.i18n import lang, t

    s = str(s or "").strip()
    if not s:
        return ""
    parts = [p.strip() for p in s.split("; ") if p.strip()]
    out = []
    for p in parts:
        if p in ENGINE_MSG:
            out.append(t(ENGINE_MSG[p]))
            continue
        for pat, key in ENGINE_MSG_RE:
            m = pat.search(p)
            if m:
                out.append(t(key, n=m.group(1) if m.groups() else ""))
                break
        else:
            if lang() == "ko":
                p = re.sub(r"(없|같|낮|높|크|작)다(\)?)$", r"\1습니다\2", re.sub(r"아니다$", "아닙니다", re.sub(r"한다$", "합니다", p)))
            out.append(p)
    return " ".join(out)


def jname(s):
    """A judgement text on the screen: the R3-9 names on Korean screens (display.name); on English screens the English of
    that same name (app/wb/engine_en.en_name, KVI2 R3-10) - never the old Korean name."""
    if not _en_page():
        return issue_ko(ko_terms(name(s)))  # KVI2 R6-S 4 · W1 terms
    if not isinstance(s, str) or not HANGUL.search(name(s) or ""):
        return name(s)
    from app.wb import engine_en

    e = engine_en.en_name(s)  # KVI2 R3-10: the English of the R3-9 name (never the old Korean one)
    return e if e is not None else plain_words(s)


def cand_digits(cands: list) -> list:
    """KVI2 W2b item 20: the candidates of one judgement on Korean screens with the report's digits (src/report/wording.digits:
    % outside the cost-of-capital family with 1 decimal) - unless two candidates would then read the same, when that
    judgement keeps the stored digits. Display only: values, ordering and per-share impacts are unchanged."""
    from src.report.wording import digits

    if _en_page() or not cands:
        return cands
    raw = [str(cd.get("label") or "") for cd in cands]
    new = [digits(x) for x in raw]
    if len(set(new)) < len(set(raw)):  # rounding would make two candidates look the same
        return cands
    return [{**cd, "label": n} for cd, n in zip(cands, new)]


def plain_label(s: str) -> str:
    """A label of the P5-B aggregates without the project's stage code ('이 프로젝트(P5-B)' -> '이 프로젝트')."""
    return re.sub(r"\s*\(P\d-[A-Z]\d?[a-z]?\)", "", str(s))
