"""English of the engine-made Korean texts shown on the English screens (KVI2 R3-10, English clean-up).

The automatic draft writes judgement categories, items, candidate labels, details, alternatives, hold reasons and check
texts in Korean into the public snapshots. Those stored texts are never changed. The Korean screens show them through
src/workbench/display (name / plain_words); this module gives the English of that SAME shown Korean text.

    en(text)        English of one text in its shown Korean form, or None when not covered (the caller decides)
    en_name(text)   en(display.name(text))         categories, items, candidate labels, statuses
    en_words(text)  en(display.plain_words(text))  details, alternatives, reasons, notes, rules, bases
    hangul_left(s)  Hangul runs left in an English text that are not a company name or the quoted filing text

How a text is translated (first hit wins):
    1. no Hangul at all             -> the text itself
    2. EXACT                        -> fixed texts (categories, item names, fixed sentences)
    3. a company / peer name        -> the name itself (names stay in Korean on English screens)
    4. FRAMES                       -> sentence frames with typed slots (numbers, years, amounts, names, sub-texts)
    5. filing titles / filing text  -> kept in Korean after ORIGINAL_MARK (never translated, see below)
    6. composite texts              -> split at " | ", " — ", "; ", ". ", ": ", " · ", "·", ", " (outside brackets and
                                       quotes), each part translated, then joined again (all parts or nothing)
Anything else gives None, so an untranslated Korean line never reaches an English screen by accident.

Amounts (one rule everywhere, lossless):  「1,234억」 / 「1,234억원」 -> "KRW 123.4bn" (the decimal point moves one
place, no rounding: 171.0억 -> KRW 17.1bn, 64억 -> KRW 6.4bn), 「5,200백만원」 -> "KRW 5,200mn", 「27,468원」 -> "KRW 27,468".
Other units: %p -> pp, 배 -> x, ranges 「~」 -> "–", 「N년」 -> "N-year" / "N years". Numbers and minus signs stay as written.

Filing text: filing titles (「반기보고서 (2026.06)」, 「[기재정정]최대주주변경」 ...) and the control basis copied from a
subsidiary table (「기업의결권의과반수소유(회계기준서1110호)」) are quoted from the filing. They are shown as
"Original filing text (Korean): ..." (with a short English gloss in front where one is safe), never machine-rewritten.

Spelling follows the app's English dictionary (British: judgement, normalised).
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

try:  # the app and the check script import this with the project root on sys.path
    from src.workbench import display as _display
except Exception:  # pragma: no cover - only a pure en() is needed then
    _display = None

ORIGINAL_MARK = "Original filing text (Korean)"
HANGUL = re.compile(r"[가-힣ㄱ-ㆎ㈀-㈞]")

# names (company / peer / subsidiary / investee) known to the caller, plus every text a frame took as a name slot
_NAMES: set[str] = set()
NAME_SLOTS: set[str] = set()


def add_names(names) -> None:
    """Register company / peer names (the screen passes the names of the open snapshot)."""
    for n in names or ():
        if isinstance(n, str) and n.strip():
            _NAMES.add(n.strip())


# ---------------------------------------------------------------------------------------------------------- numbers
NUM = r"[-−+]?\d[\d,]*(?:\.\d+)?"


def _bn(num: str) -> str:
    """A number in 억 (100 million) -> the same number in billions, moving the decimal point (no rounding)."""
    sign = ""
    if num[:1] in "-−+":
        sign, num = num[0], num[1:]
    raw = num.replace(",", "")
    try:
        d = Decimal(raw) / Decimal(10)
    except InvalidOperation:
        return sign + num
    places = (len(raw.split(".")[1]) if "." in raw else 0) + 1
    s = f"{d:,.{places}f}".rstrip("0").rstrip(".")
    return sign + s


def krw(num: str, unit: str) -> str:
    """A KRW amount with a Korean unit word -> English ("KRW 123.4bn", "KRW 5,200mn", "KRW 27,468")."""
    if unit in ("억", "억원"):
        return f"KRW {_bn(num)}bn"
    if unit == "백만원":
        return f"KRW {num}mn"
    if unit == "조원":
        return f"KRW {num}tn"
    return f"KRW {num}"


AMT_RE = re.compile(rf"({NUM})\s?(억원|억|백만원|조원|원)")


def units(s: str) -> str:
    """Unit words inside a short phrase: amounts, %p, 배 (multiples), ~ ranges."""
    s = AMT_RE.sub(lambda m: krw(m.group(1), m.group(2)), s)
    s = re.sub(rf"({NUM})%p", r"\1pp", s)
    s = re.sub(rf"({NUM})배", r"\1x", s)
    s = re.sub(rf"({NUM}%?)~({NUM})", r"\1–\2", s)
    return s


def _pl(v: str, word: str) -> str:
    """'1 peer' / '3 peers'; word may be 'company/companies'."""
    sing, plur = word.split("/") if "/" in word else (word, word + "s")
    return f"{v} {sing if v.lstrip('+-−') == '1' else plur}"


# ------------------------------------------------------------------------------------------------ account names
# IFRS / DART account names that the engine copies into its texts (cash lines, customer-fund candidates, debt lines)
ACCOUNTS = {
    "현금및현금성자산": "cash and cash equivalents",
    "단기금융상품": "short-term financial instruments",
    "기타유동금융자산": "other current financial assets",
    "기타금융자산": "other financial assets",
    "단기기타금융자산": "other short-term financial assets",
    "단기금융자산": "short-term financial assets",
    "당기손익-공정가치측정금융자산": "FVTPL financial assets",
    "당기손익-공정가치금융자산": "FVTPL financial assets",
    "유동당기손익-공정가치측정금융자산": "current FVTPL financial assets",
    "유동당기손익공정가치측정금융자산": "current FVTPL financial assets",
    "유동당기손익인식금융자산,의무적으로측정된공정가치": "current financial assets mandatorily at FVTPL",
    "기타포괄손익-공정가치측정금융자산": "FVOCI financial assets",
    "기타포괄손익-공정가치측정지정금융자산": "financial assets designated at FVOCI",
    "유동기타포괄손익공정가치측정금융자산": "current FVOCI financial assets",
    "비유동기타포괄손익공정가치측정금융자산": "non-current FVOCI financial assets",
    "비유동당기손익공정가치측정금융자산": "non-current FVTPL financial assets",
    # KVI2 R6-2c4a3: financial assets and deposits under other names (now cash-like / non-operating)
    "유동금융자산": "current financial assets",
    "유동성금융자산": "current financial assets",
    "비유동성금융자산": "non-current financial assets",
    "기타단기금융자산": "other short-term financial assets",
    "비유동기타금융자산": "other non-current financial assets",
    "기타비유동금융자산": "other non-current financial assets",
    "유동성투자금융자산": "current investment financial assets",
    "비유동성투자금융자산": "non-current investment financial assets",
    "만기보유금융자산": "held-to-maturity financial assets",
    "비유동매도가능금융자산": "non-current available-for-sale financial assets",
    "당기손익인식금융자산": "FVTPL financial assets",
    "유동당기손익인식금융자산": "current FVTPL financial assets",
    "비유동당기손익인식금융자산": "non-current FVTPL financial assets",
    "비유동당기손익인식금융자산합계": "non-current FVTPL financial assets, total",
    "비유동당기손익인식금융자산,의무적으로측정된공정가치": "non-current financial assets mandatorily at FVTPL",
    "비유동기타포괄손익인식금융자산": "non-current FVOCI financial assets",
    "유동당기손익인식지정금융자산": "current financial assets designated at FVTPL",
    "최초인식시점또는그이후에지정된유동당기손익인식금융자산": "current financial assets designated at FVTPL",
    "최초인식시점또는그이후에지정된비유동당기손익인식금융자산": "non-current financial assets designated at FVTPL",
    "유동상각후원가측정금융자산": "current financial assets at amortised cost",
    "비유동상각후원가측정금융자산": "non-current financial assets at amortised cost",
    "금융기관예치금": "deposits with financial institutions",
    "장기금융기관예치금": "long-term deposits with financial institutions",
    "단기예금": "short-term deposits",
    "장기예금": "long-term deposits",
    "장기성예금": "long-term deposits",
    "단기투자자산": "short-term investments",
    "유가증권": "securities",
    "지분증권": "equity securities",
    "채무증권": "debt securities",
    "현금성자산으로분류되지않는단기예금": "short-term deposits not classified as cash equivalents",
    "투자부동산": "investment property",
    "단기차입금": "short-term borrowings",
    "장기차입금": "long-term borrowings",
    "비유동차입금": "non-current borrowings",
    "유동성장기차입금": "current portion of long-term borrowings",
    "사채": "bonds",
    "유동차입금(사채포함)": "current borrowings (incl. bonds)",
    "장기금융기관차입금(사채제외)의비유동성부분": "non-current portion of long-term bank loans (excl. bonds)",
    "장기사채의비유동성부분": "non-current portion of long-term bonds",
    "비유동차입금의유동성대체부분": "current portion of non-current borrowings",
    "유동성장기금융부채": "current portion of long-term financial liabilities",
    "장기매입채무및기타비유동채무": "long-term trade and other non-current payables",
    # customer-fund candidates (contract liabilities, advances, deposits received)
    "상품권": "gift certificates",
    "한시점에이행하는수행의무에대한계약부채를나타내는유동선수금":
        "current advances received (contract liabilities, obligations met at a point in time)",
    "한시점에이행하는수행의무에대한비유동계약부채를나타내는비유동선수금":
        "non-current advances received (contract liabilities, obligations met at a point in time)",
    "한시점에이행하는수행의무에대한계약부채를나타내는선수금":
        "advances received (contract liabilities, obligations met at a point in time)",
    "기간에걸쳐이행하는수행의무에대한유동계약부채": "current contract liabilities (obligations met over time)",
    "기간에걸쳐이행하는수행의무에대한비유동계약부채": "non-current contract liabilities (obligations met over time)",
    "진행률적용으로인하여제외된계약부채": "contract liabilities excluded under percentage of completion",
    "수익의누적효과일괄조정을통한증가(감소),계약부채": "contract liabilities: increase (decrease) from the cumulative catch-up of revenue",
    "제품매출에서발생한계약부채": "contract liabilities from product sales",
    "매출할인에서발생한계약부채": "contract liabilities from sales discounts",
    "수출용역제공에서발생한계약부채": "contract liabilities from export services",
    "고객과의계약에서생기는계약부채": "contract liabilities from contracts with customers",
    "상표권매각계약에따라계상된계약부채": "contract liabilities from a trademark sale contract",
    "제품및상품에대한선수금": "advances received for products and goods",
    "제품및상품인도대한계약부채": "contract liabilities for delivery of products and goods",
    "재화이전-선수금": "advances received (transfer of goods)",
}
ACCT_CORE = {"계약부채": "contract liabilities", "선수금": "advances received", "예수금": "deposits received"}
ACCT_MOD = {
    "유동": "current", "유동성": "current", "비유동": "non-current", "비유동성": "non-current", "단기": "short-term",
    "장기": "long-term", "기초": "opening", "기말": "closing", "기타": "other", "일반": "general", "보증": "guarantee",
    "금융": "financial", "투자": "investment", "공사": "construction", "분양": "pre-sale", "정부보조": "government grant",
    "공사부담금": "construction contribution", "확정": "fixed", "변동대가": "variable consideration",
    "진행중인": "in-progress", "IT용역": "IT services", "운송용역": "transport services", "유동분양": "current pre-sale",
}


def acct(s: str) -> str | None:
    """An account name (spaces ignored) -> English, lower case; None when unknown."""
    lead = ""
    m = re.match(r"^(\d+\.|\(\d+\))\s*(.*)$", s.strip())
    if m:
        lead, s = m.group(1) + " ", m.group(2)
    k = re.sub(r"\(주석?[\d,]+\)$", "", re.sub(r"\s+", "", s))  # a closing note reference 「(주5,6)」 is not part of the name
    if k in ACCOUNTS:
        return lead + ACCOUNTS[k]
    if re.fullmatch(r"(?:별도재무제표에보고되는)?(?:(?:종속|관계|공동)기업[,및과]?){3}에?(?:대한)?투자(?:자산)?", k):
        return lead + "investments in subsidiaries, associates and joint ventures"  # KVI2 R6-2c4a3: one name with commas
    for core, core_en in ACCT_CORE.items():
        if k.endswith(core):
            mod = k[: -len(core)]
            if not mod:
                return lead + core_en
            if mod in ACCT_MOD:
                return lead + f"{ACCT_MOD[mod]} {core_en}"
            if mod[:2] in ("유동", "단기", "장기", "기타") and mod[2:] in ACCT_MOD:
                return lead + f"{ACCT_MOD[mod[:2]]} {ACCT_MOD[mod[2:]]} {core_en}"
    return _nonop(k, lead)


# KVI2 R3-10 (final English scan): src/valuation/peer_p3.NON_OP picks non-current accounts by keyword, so the names vary
# by company - the keyword decides the English (most specific first)
_NONOP_KEYS = [
    (("관계", "공동기업"), "investments in associates and joint ventures"),
    (("관계기업",), "investments in associates"),
    (("공동기업",), "investments in joint ventures"),
    (("지분법적용투자",), "equity-method investments"),  # KVI2 R6-2c4a3 F12
    (("투자부동산",), "investment property"),
    (("장기금융상품",), "long-term financial instruments"),
    (("장기기타금융자산",), "other long-term financial assets"),
    (("장기금융자산",), "long-term financial assets"),
    (("비유동금융자산",), "non-current financial assets"),
    (("당기손익", "공정가치"), "FVTPL financial assets"),
    (("기타포괄손익", "공정가치"), "FVOCI financial assets"),
    (("상각후원가",), "financial assets at amortised cost"),
    (("공정가치",), "financial assets at fair value"),
]


def _nonop(k: str, lead: str = "") -> str | None:
    if re.search(r"[;,·]|\d", k):  # one account name only (a list goes through the composite split)
        return None
    for keys, en_ in _NONOP_KEYS:
        if all(x in k for x in keys):
            return lead + en_
    return None


def _cap(s: str) -> str:
    """Upper-case an ASCII first letter only (βu stays βu)."""
    return s[:1].upper() + s[1:] if s and s[0].isascii() else s


KEEP_CAP = {"Peer", "Peers", "Hamada", "JW", "KICPA", "Base", "Bear", "Bull", "Original"}


def _lc(s: str) -> str:
    """Lower-case the first letter of a part joined after ', ' or '; ' (not acronyms, not Peer)."""
    w = s.split(" ", 1)[0]
    if len(w) > 1 and w[0].isupper() and w[1:].islower() and w.rstrip(":,") not in KEEP_CAP:
        return s[0].lower() + s[1:]
    return s


# ---------------------------------------------------------------------------------------------------- exact texts
EXACT = {
    # judgement categories (after display.name)
    "Peer 유사성": "Peer similarity",
    "보고서 서술 칸": "Writer's sections of the report",
    "비경상 손익": "Non-recurring items",
    "기준일 뒤 주요 공시": "Major filings after the valuation date",
    "시나리오 폭": "Scenario width",
    "우선주 처리": "Preferred shares",
    "Kd 근거": "Cost of debt (Kd) basis",
    "블록 프리미엄 입력": "Block premium input",
    "영구성장률": "Terminal growth",
    "할인율": "Discount rate",
    "재투자 비율": "Reinvestment rate",
    "이익률 수렴": "Margin convergence",
    "적자 경로": "Loss turnaround",
    "기본 경로": "Default path",
    "목표 D/E": "Target D/E",
    "비영업·현금성 분류(추가)": "Non-operating and cash items (added)",
    "비영업·현금성 분류": "Non-operating and cash items",
    "비지배지분": "Non-controlling interest",
    "구조(추가)": "Structure (added)",
    "이력 짧음": "Short history",
    "희석증권": "Dilutive securities",
    # KVI2 R6-1a (config/r6_1.yaml r6_1a.dna_alarm): D&A drop / spike check items
    "D&A 급감": "D&A drop",
    "D&A 급증": "D&A spike",
    "D&A 급감 — 원문 확인": "D&A drop — check the filing",
    "D&A 급증 — 단위 확인": "D&A spike — check the unit",
    "값은 사람이 원문을 확인하고 고르기 전까지 바뀌지 않습니다": "The value stays as it is until a person checks the filing and decides",
    "D&A 추정": "D&A estimate",
    # KVI2 R6-1b (config/r6_1.yaml r6_1b.rules): Peer 부족 · first-period working capital · averages without missing lines
    "첫 기간 운전자본": "First-period working capital",
    "첫 기간 운전자본 변화 큼 — 기준일 회전일수 확인": "Large first-period working-capital change — check the balance-sheet-date days",
    "기준일 회전일수 확인": "Check the balance-sheet-date days",
    "주력 자회사 업종으로 Peer 지정": "Pick peers from the main subsidiary's industry",
    "같은 업종 적자": "loss-making, same industry",  # KVI2 R6-2b2 candidate bases
    "조건 하나로 빠짐": "dropped by one condition",
    "회전일수 — 0인 해를 뺀 평균": "Turnover days — average without the zero years",
    "CAPEX ÷ 매출 — 0인 해를 뺀 평균": "CAPEX ÷ revenue — average without the zero years",
    "업종 코드 앞 2자리까지 넓혀도 선정 Peer가 3곳 미만입니다. Peer 배수는 참고(N/M)로만 보이고 βu는 Peer 중앙값입니다. "
    "비슷한 사업의 회사를 사람이 지정합니다": "Fewer than 3 peers even with the industry code widened to its first 2 digits. "
    "Peer multiples are shown for reference only (N/M) and βu is the peer median. A person picks companies with a similar business",
    "업종 코드 앞 2자리까지 넓혀도 선정 Peer가 3곳 미만입니다. Peer 배수는 참고(N/M)로만 보이고 βu는 대체값(대상 자기 회귀 또는 "
    "1.0)입니다. 비슷한 사업의 회사를 사람이 지정합니다": "Fewer than 3 peers even with the industry code widened to its first 2 "
    "digits. Peer multiples are shown for reference only (N/M) and βu is a fallback (the company's own regression or 1.0). A "
    "person picks companies with a similar business",
    # KVI2 R6-2c2b-2b2 item 14: the shown form writes 「계산 불가(대상 지표 ≤ 0)」 for N/M (display.plain_words)
    "업종 코드 앞 2자리까지 넓혀도 선정 Peer가 3곳 미만입니다. Peer 배수는 참고(계산 불가(대상 지표 ≤ 0))로만 보이고 βu는 Peer 중앙값입니다. "
    "비슷한 사업의 회사를 사람이 지정합니다": "Fewer than 3 peers even with the industry code widened to its first 2 digits. "
    "Peer multiples are shown for reference only (N/M) and βu is the peer median. A person picks companies with a similar business",
    "업종 코드 앞 2자리까지 넓혀도 선정 Peer가 3곳 미만입니다. Peer 배수는 참고(계산 불가(대상 지표 ≤ 0))로만 보이고 βu는 대체값(대상 자기 "
    "회귀 또는 1.0)입니다. 비슷한 사업의 회사를 사람이 지정합니다": "Fewer than 3 peers even with the industry code widened to its "
    "first 2 digits. Peer multiples are shown for reference only (N/M) and βu is a fallback (the company's own regression or "
    "1.0). A person picks companies with a similar business",
    "Peer 없음": "No peers",
    "자동 규칙으로 고른 Peer가 없다": "The automatic rules selected no peers",
    "LTM 영업이익률에서 출발": "Start from the LTM operating margin",  # sessions saved before v2.16.0
    # KVI2 R6-2c3: recent results in the forecast
    # no " = " in a candidate name: assume_tab.short_name keeps only the right side of a rule on the button
    "정상 이익률을 최근 12개월 이익률로": "Last-12-month margin as the normal margin",
    "최근 실적 반영 비율": "Weight of recent results",
    # KVI2 R6-2c2b-2b2 items 3 · 5 · 6 · 7: the new judgement items
    "되풀이되는 투자인지, 감가상각비가 덜 읽혔는지 확인합니다":
        "Check whether this investment recurs and whether D&A was under-read from the filing",
    # KVI2 R6-2c4a2 rule A: one RONIC item (the three older names below stay for old sessions and files)
    "영구 구간 RONIC(기본 WACC)": "Terminal-period RONIC (default: WACC)",
    "기본은 신규투자수익률을 가중평균자본비용과 같게 둡니다(성장이 가치를 더하지도 덜지도 않음). "
    "이 회사의 과거 3년 투하자본수익률(ROIC)은 그보다 높습니다. "
    "그 수익률이 계속 이어진다고 볼 근거(특허 · 인허가 · 진입장벽 등)가 있을 때 고릅니다":
        "By default the return on new investment equals the WACC (growth neither adds nor removes value). This company's "
        "past 3-year ROIC is higher. Choose it only with grounds that such returns will last (patents, licences, entry "
        "barriers and the like)",
    "기본 = WACC": "Default = WACC",
    "영구 구간 RONIC(상한 과거 3년 ROIC)": "Terminal-period RONIC (cap: past 3-year ROIC)",
    "영구 구간 RONIC(재투자 0 이하)": "Terminal-period RONIC (reinvestment ≤ 0)",
    "재투자 규모가 조금만 달라져도 WACC와 과거 3년 투자수익률 사이에서 값이 바뀌는 회사입니다":
        "A small change in reinvestment can switch the terminal RONIC between the WACC and the past 3-year ROIC",
    "영업가치 확인": "Enterprise value check",
    "영업가치 0 이하 — 1주당 가치는 보유 자산에서 나옴": "Enterprise value ≤ 0 — value from assets held",
    "영업가치가 0 이하입니다. 1주당 가치는 영업에서 버는 현금이 아니라 보유한 현금 · 비영업자산에서 나옵니다":
        "Enterprise value is at or below zero. The value per share comes from cash and non-operating assets held, not from "
        "cash earned by operations",
    "현금 · 비영업자산 금액 확인": "Check the cash and non-operating asset amounts",
    "세율": "Tax rate",
    "법인세율 구간 경계": "Corporate tax bracket boundary",
    "추정기간 마지막 연도 영업이익이 법인세율 구간 경계에 가깝습니다. 세후영업이익 · 과거 3년 투자수익률 · 타인자본비용 · Levered Beta에 같은 "
    "세율을 넣어 다시 계산했고, 유사회사의 Unlevered Beta는 그대로 두었습니다":
        "Operating profit in the last forecast year is close to a corporate tax bracket boundary. The other bracket's rate was "
        "used for NOPAT, past 3-year ROIC, cost of debt and levered beta; the peers' unlevered betas were left as they are",
    "실적 전환": "Shift in results",
    "계정 오표기": "Mislabelled account",
    "SOTP 가드": "SOTP checks",
    "적자 경로 자금": "Funding on the loss path",
    "상장 관계기업": "Listed associates",
    "Peer 직접 지정": "Peers picked by hand",
    "주식 수": "Share count",
    "상장 종속회사 확인": "Listed subsidiary check",
    "SOTP 보유 수량 확인": "SOTP holding count check",
    "재무 기준 혼합": "Mixed statement basis",
    # statuses
    "표시": "Shown",
    "자동 결과 보류": "Automatic result on hold",
    "상장": "Listed",
    "비상장": "Unlisted",
    # judgement items (after display.name)
    "정상화 조정 필요 여부": "Normalisation needed?",
    "타인자본비용(Kd) 신용등급(자동으로 찾지 않음)": "Cost of debt (Kd) credit rating (not looked up automatically)",
    "평가방법 선택 근거·채택·가중치": "Valuation methods: basis for the choice, adoption and weights",
    "정상화 조정(비경상 손익)": "Normalisation (non-recurring items)",
    "우발채무·비영업자산 명세 확인": "Check the schedule of contingent liabilities and non-operating assets",
    "DLOM·경영권 프리미엄 조정 여부와 근거": "DLOM and control premium: whether to adjust, and why",
    "주요 가정의 합리성": "Reasonableness of the key assumptions",
    "평가상 한계 보완": "Limitations of the valuation",
    "우선주 없음": "No preferred shares",
    "출발 이익률·성장률(3년 평균과 비교)": "Starting margin and growth (vs the 3-year average)",
    "이익률의 Peer 수렴 비율": "Margin convergence ratio to peers",
    "수렴 도달 연도": "Year the convergence is reached",
    "목표 부채비율 D/E(자기 평균)": "Target D/E (own average)",
    "규모위험프리미엄(SRP) 수준": "Size risk premium (SRP) level",
    "무위험이자율(Rf) 만기": "Risk-free rate (Rf) maturity",
    "시장위험프리미엄(MRP)": "Market risk premium (MRP)",
    "정상화 영업이익률": "Normalised operating margin",
    "Peer 목록": "Peer list",
    "운전자본 회전일수(매출채권·재고자산·매입채무)": "Working capital turnover days (receivables · inventory · payables)",
    "비상장 종속회사 장부가": "Unlisted subsidiaries at book value",
    "고객 자금 성격 현금": "Cash of a customer-fund nature",
    "Peer EV/Sales 범위": "Peer EV/Sales range",
    "자금 소요(희석 위험)": "Funding needs (dilution risk)",
    "추가 자금 필요(희석 위험)": "Additional funding needed (dilution risk)",
    "우선주를 보통주와 같은 청구권으로 둠": "Preferred shares treated as the same claim as common shares",
    "비지배지분 차감 방법": "How non-controlling interest is deducted",
    "상장 종속회사 지분 할인": "Listed subsidiary stake discount",
    "비지배 허용 경로(연결 DCF − 비지배 장부)": "NCI path (consolidated DCF − NCI at book)",
    "영구 구간 RONIC(하한 WACC)": "Terminal-period RONIC (floor: WACC)",
    "기준일 뒤 주식 수 변동(기준일 상장주식수 사용)":
        "Share count changed after the valuation date (listed shares at the valuation date used)",
    "상장 관계기업 시가 반영": "Listed associates at market value",
    "상장 종속회사 보유 수량이 지분율과 맞지 않음": "Listed subsidiary: shares held do not match the stake",
    # candidate labels / alternatives
    "Peer LTM 영업이익률 중앙값(포함 Peer)": "Peer LTM operating margin median (included peers)",
    "수렴 구간 재투자율 선형 수렴(C)": "Fade-period reinvestment rate: linear convergence (C)",
    "적자 경로(EV/Sales 범위 + 전환 DCF)": "Loss turnaround path (EV/Sales range + turnaround DCF)",
    "Peer D/E 중앙값과 자기 평균 D/E 비교(공개 모드: 값은 PC 모드에서)":
        "Compare the Peer median D/E with the own average D/E (public version: values in the PC version)",
    "부채 처리(지금) 또는 원문 확인 후 판단": "Treat as debt (now) or decide after checking the filing",
    "원문 확인": "Check the filing",
    "비례법(연결 주식가치 × 지배 장부 비중)": "Proportional method (consolidated equity value × parent share of book equity)",
    "비례법(연결 주식가치 × 비지배 장부 비중)": "Proportional method (consolidated equity value × NCI share of book equity)",
    "대표값 보류": "Hold the headline value",
    "유상증자·CB 등 희석 반영 여부 판단": "Decide whether to reflect dilution (rights issues, CBs, etc.)",
    "우선주 시가 (공개 모드 비표시)을 빼고 보통주로만 나눔":
        "Deduct the preferred shares at market (hidden in the public version) and divide by common shares only",
    "구조 확인(상장 지분 시가·SOTP)": "Check the structure (listed stakes at market · SOTP)",
    "구조 확인(상장 관계기업 시가·지분 할인)": "Check the structure (listed associates at market · stake discount)",
    "상장 관계기업을 장부가로 둠(시가 반영 안 함)": "Keep listed associates at book value (no market value)",
    "보유 수량 확인": "Check the shares held",
    "기준 재무 확인": "Check the statement basis",
    # details
    "보고서 초안의 [사람 작성 칸]": "[Writer's section] of the report draft",
    "자동 진단": "Automatic diagnosis",
    "(자동 진단 규칙)": "(automatic diagnosis rule)",
    "기본값": "Default",
    "평가 목적에 맞는지 확인": "check that it fits the purpose of the valuation",
    "산업·물가 전망과 비교": "Compare with the industry and inflation outlook",
    "회사 변동성에 맞는 폭인지 판단": "judge whether the width fits the company's volatility",
    "주식의 총수 표에 우선주 없음": "No preferred shares in the total-shares table",
    "확인만": "check only",
    "확인": "check",
    "하한 Rf": "floor Rf",
    "하한 AA- 3년 · 상한 BBB- 3년": "floor AA- 3-year · cap BBB- 3-year",  # KVI2 R6-2c4a2 rule B
    "신용평가 등급·약정이자율(차입금 주석) 확인": "Check the credit rating and the contract interest rates (borrowings note)",
    "평가 목적에 맞는 할인을 사람이 정함": "a person sets the discount that fits the purpose of the valuation",
    "장부가(취득원가 기준일 수 있음)": "Book value (may be at cost)",
    "공정가치와 다를 수 있음(P/B 민감도 참고)": "may differ from fair value (see the P/B sensitivity)",
    "완전 수렴은 낙관적 가정": "Full convergence is an optimistic assumption",
    "회사의 흑자 전환 근거(수주·가격·구조조정) 확인":
        "check the company's grounds for a turnaround (orders · prices · restructuring)",
    "Peer는 흑자 회사": "Peers are profitable companies",
    "대상의 이익률 개선을 전제한 범위": "the range assumes the target's margin improves",
    "적자 Peer·업종 배수와 비교": "Compare with loss-making peers and sector multiples",
    "명시 기간 누적 FCF와 현금성 비교": "Compare the cumulative FCF over the forecast period with cash",
    "유상증자·CB 계획 공시 확인": "check filings on rights issue and CB plans",
    "차입 구조 확인": "Check the debt structure",
    "Peer 적합성 확인": "check that the peers fit",
    "정상 이익률·성장률 판단": "judge the normal margin and growth",
    "보유 경로 확인": "Check the holding chain",
    "최근 실적이 과거 분포를 벗어남": "recent results fall outside the past distribution",
    "어느 쪽이 정상 이익률인지 판단": "Judge which one is the normal margin",
    "영업용이면 브리지에서 빼야 한다": "if so, remove them from the bridge",
    "모회사 영업가치·상장 지분 할인·시장가 차이 원인 확인":
        "check the parent's operating value, the listed stake discount and why it differs from the market price",
    "할인 여부는 사람이 정함": "a person decides on the discount",
    "주석의 기타손익·일회성 항목은 사람이 확인": "A person checks other gains and losses and one-off items in the notes",
    "Peer를 사람이 지정": "A person picks the peers",
    "βu는 Peer 중앙값": "βu = Peer median",
    "출자현황의 상장 피투자회사: 없음": "Listed investees in the investment table: none",
    "관계기업·장부가로 남은 상장 지분이 지주 가치의 본체일 수 있음(SOTP·시가 반영 판단)":
        "Listed stakes left at book value or as associates may be the core of the holding company's value "
        "(judge SOTP and market value)",
    "연결 범위 변동으로 LTM 범위가 섞임": "the LTM period mixes scopes because the consolidation scope changed",
    "주식 수 변동 공시로 설명되지 않음": "Not explained by filings on share count changes",
    "분할·병합·수량 단위를 원문으로 확인": "check splits, mergers and the share unit in the filing",
    "다른 기준 값을 씀": "The other basis is used",
    "LTM 범위가 섞임": "The LTM period mixes bases",
    "원문 확인 후 판단": "decide after checking the filing",
    "사업 유사성 사람 검토": "business similarity to be reviewed by a person",
    "시가총액 범위 안(배수는 공개판에서 숨김)": "within the market-cap range (multiple hidden in the public version)",
    "사업 개요: 2단계 Peer 카드의 공시 인용 참고": "Business overview: see the filing quote on the step-2 Peer card",
    # reasons
    "구조 규칙(자동 진단 규칙)이 SOTP를 켬": "The structure rule (automatic diagnosis rule) turned on SOTP",
    "일반 경로(연결 DCF − 비지배)는 SOTP를 지원하지 않음": "the general path (consolidated DCF − NCI) does not support SOTP",
    "금융업": "Financial sector",
    "영업·재무 활동 구분이 달라 FCFF DCF·EV 배수가 맞지 않음":
        "operating and financing activities are split differently, so FCFF DCF and EV multiples do not fit",
    "상장 종속회사 → 일반 SOTP": "Listed subsidiary → general SOTP",
    "필수 재무 없음": "Required financials missing",
    # check texts / hold reasons (same words as the app's company list, home.why.*)
    "Peer 비교 불가 · 시장가와 3배 이상 차이": "No peer comparison · 3x from the market price",
    "Peer · 시장가와 3배 이상 차이": "3x away from peers and market",
    "주식가치 0 이하": "Equity value at or below zero",
    "핵심 지표 없음": "Key metric missing",
    "지주회사(상장 종속회사 없음)": "Holding company (no listed subsidiary)",
    "SOTP 모회사 영업가치 0 이하": "SOTP parent value at or below zero",
    "SOTP 상장 종속회사 보유 수량 불일치": "SOTP holding count mismatch (listed subsidiary)",
    "SOTP 보유 수량 불일치": "SOTP holding count mismatch",
    # KVI2 R6-0 (config/r6_0.yaml): the input-data guards c · d
    "재무상태표 항목": "Balance-sheet items",
    "재무상태표 항목 확인": "Check balance-sheet items",
    "재무상태표 항목 확인 필요": "Balance-sheet item check needed",
    "차입금 확인 필요": "Borrowings check needed",  # KVI2 R6-2c4a3
    "재무상태표 · 운전자본이 과거와 크게 다름 — 확인 필요": "Balance sheet / working capital far from history — check needed",
    "첫 추정 기간 FCFF가 다음 해 · 과거 FCFF보다 크게 큼": "first forecast period FCFF far above the next year and past FCFF",
    "원문 재무상태표로 확인": "Check against the filed balance sheet",
    "기준 재무상태표": "Reference balance sheet",
    "데이터 확인 필요": "Data check needed",
    "데이터 확인 필요(계산값 표시 안 함)": "Data check needed (value not shown)",
    "과거 3년 ROIC(RONIC 상한) < 기본 WACC": "Past 3-year ROIC (RONIC cap) < base WACC",
    "과거 3년 ROIC < 기본 WACC": "Past 3-year ROIC < base WACC",  # KVI2 R6-2c4a2 rule A: no longer a cap
    "시나리오 × SRP 9칸 중 주당 < 0인 칸이 있음": "A negative value per share in the 9 scenario × SRP cells",
    # rules
    "growth_shift는 출발 성장률에만, margin_shift는 정상 이익률 전체에. g는 세 시나리오 같음":
        "The growth shift moves the starting growth only, the margin shift the whole normal margin. "
        "g is the same in all three scenarios",
    "기본 DCF 주당가치(SRP 0%)가 Peer EV/EBITDA 사분위 주당 범위 안이면 '수렴'(기록만, (개발 단계) 성공 기준 아님)":
        "'Converged' when the base DCF value per share (SRP 0%) is inside the Peer EV/EBITDA interquartile range "
        "per share (recorded only, not a pass criterion)",
    "peer_p3 분류 규칙(현금성·비영업), 총차입금 = 차입금·사채 + 리스부채, 비지배 장부":
        "Standard classification rule (cash · non-operating), total debt = borrowings · bonds + lease liabilities, "
        "NCI at book",
    "모회사(별도, 기본 방식) + 직접 보유 상장 종속회사 보유 주식수 × 종가 + 비상장 종속회사 장부가; "
    "별도 재무상태표 종속기업 투자 줄은 빼고 바꿔 넣음":
        "Parent (separate, default method) + shares held in directly held listed subsidiaries × close + unlisted "
        "subsidiaries at book; replaces the investment-in-subsidiaries line of the separate balance sheet",
    # bases
    "대상 상장 시장 지수 기본": "Default: the index of the target's listing market",
    "같은 정의": "Same definition",
    "자체 과거 평균": "Own historical average",
    "JW와 같은 모델 구성": "Same model set-up as JW",
    "판단 최소화: 과거 데이터 규칙": "Minimal judgement: historical data rules",
    "자동": "Automatic",
    "계열회사 표 법인등록번호 일치": "Matched by corporate registration number in the affiliates table",
    "보유 수량 = 지분율 × 상장주식수": "Shares held = stake × listed shares",
    "타법인출자 표 비상장": "Unlisted per the investments table",
    # notes
    "'기타 금융자산'(보증금·대여금 혼재 가능)도 규칙대로(⚠️)":
        "'Other financial assets' (may mix deposits and loans) also follow the rule (⚠️)",
    "스팩 합병 외부평가 추정 기준 참고값. 대상 회사와 상황이 다름. 달성률은 예측이 분모라 높은 예측일수록 낮게 나오는 "
    "기계적 성분이 있음":
        "Reference value from the forecasts in SPAC-merger external valuations; the target's situation differs. "
        "The achievement rate divides by the forecast, so higher forecasts score lower mechanically",
}

# ----------------------------------------------------------------------------------------------------------- frames
SLOT = {
    "n": NUM,                                   # a number, kept as written
    "amt": rf"{NUM}\s?(?:억원|억|백만원|조원|원)",  # an amount with a Korean unit -> KRW
    "eok": NUM,                                 # a number in 억 (the unit is in the literal) -> KRW bn
    "name": r".+?",                             # a company / peer name, kept (and remembered for the Hangul check)
    "t": r".+?",                                # a sub-text, translated recursively (the frame fails if it fails)
    "r": r".+?",                                # raw text kept as is (codes, lists of numbers)
    "w": r"\S+?",                               # one raw token (BBB-, a KSIC code)
    "y": r"(?:FY)?\d{4}(?: H[12])?|H[12]\s?\d{4}",  # a year (FY2025, 2025 H1, H12025 -> H1 2025)
    "codes": r"[0-9A-Z]+(?:, [0-9A-Z]+)*",     # listed share codes, kept
    "acct": r"[^']+?",                          # an account name -> English
    "names": r".+?",                            # 'name 1.6%, name 2.0%' list, kept
    "peer": r".+?",                             # a peer name: a registered name, or one word (else the frame fails)
}
_SLOT_RE = re.compile(r"\{(\w+):(\w+)\}")
_TPL_RE = re.compile(r"\{(\w+)(?:\|([^}]+))?\}")


def _compile(ko: str):
    out, types, pos = [], {}, 0
    for m in _SLOT_RE.finditer(ko):
        out.append(re.escape(ko[pos:m.start()]))
        out.append(f"(?P<{m.group(1)}>{SLOT[m.group(2)]})")
        types[m.group(1)] = m.group(2)
        pos = m.end()
    out.append(re.escape(ko[pos:]))
    return re.compile("".join(out).replace("\\ ", " "), re.S), types


def _conv(kind: str, v: str):
    if kind == "amt":
        m = AMT_RE.fullmatch(v.replace(" ", ""))
        return krw(m.group(1), m.group(2)) if m else None
    if kind == "eok":
        return f"KRW {_bn(v)}bn"
    if kind == "peer" and not (_is_name(v, None) or _en_co(v) or (" " not in v and len(v) <= 20)):
        return None
    if kind in ("name", "names", "peer"):
        NAME_SLOTS.add(v.strip())
        for part in re.split(r",\s*", v):
            p = re.sub(rf"\s*{NUM}%$", "", part).strip()
            if p:
                NAME_SLOTS.add(p)
        return _en_names(v)  # KVI2 R6-0F: the DART English name of every known company in the slot
    if kind == "t":
        return _tr(v)
    if kind == "acct":
        return acct(v)
    if kind == "y":
        return re.sub(r"^H([12])\s?(\d{4})$", r"H\1 \2", v)
    return v


def _render(tpl, vals: dict):
    if callable(tpl):
        return tpl(vals)

    def rep(m):
        v = vals[m.group(1)]
        return _pl(v, m.group(2)) if m.group(2) else v

    return _TPL_RE.sub(rep, tpl)


FRAMES: list[tuple[re.Pattern, object, dict]] = []


def F(ko: str, en_tpl):
    """Register a frame: Korean pattern with {slot:type}, English template with {slot} or {slot|word} (plural)."""
    pat, types = _compile(ko)
    FRAMES.append((pat, en_tpl, types))


def _cash_list(v):
    """'현금및현금성자산 929.8; 단기금융상품 45.0' (억 at the end) -> 'cash and cash equivalents KRW 93bn; ...'."""
    parts = []
    for p in v["lst"].split("; "):
        m = re.fullmatch(rf"(.+?) ({NUM})", p.strip())
        if not m or acct(m.group(1)) is None:
            return None
        parts.append(f"{acct(m.group(1))} KRW {_bn(m.group(2))}bn")
    return ("Check whether the cash lines (" + "; ".join(parts) + ") are for operations (customer deposits · advance "
            "funds · gift-certificate proceeds, etc.)")


def _h1_days(s: str) -> str:
    """KVI2 R6-1b: 'DPO 45일(기본 30일) · DIO 12일(기본 8일)' -> 'DPO 45 days (default 30 days) · DIO 12 days (default 8 days)'."""
    return re.sub(r"(?P<a>\d+)일\(기본 (?P<b>\d+)일\)", r"\g<a> days (default \g<b> days)", s)


# ---- judgement items, labels and alternatives
F("±{a:n}%p(성장·이익률) 기본값, g {b:n}%", "±{a}pp (growth · margin) default, g {b}%")
F("시나리오 폭(기본 ±{a:n}%p)", "Scenario width (default ±{a}pp)")
F("영구성장률(초안 기본값 {a:n}%)", "Terminal growth (draft default {a}%)")
F("g {a:n}%(사람 값 기본)", "Terminal growth (draft default {a}%)")
F("지분 구간 {a:n}~{b:n}%, 인수자 전략적, {c:n}~{d:n}", "Stake band {a}–{b}%, strategic acquirer, {c}–{d}")
F("{d:r}~기준일 공시 {a:n}건(제목만, 주요 단어 {b:n}건)",
  lambda v: f"{_pl(v['a'], 'filing')} from {v['d']} to the valuation date (titles only; {v['b']} with key words)")
F("{a:n}년 평균 방식", "{a}-year average basis")
F("{a:n}년 평균 기준", "{a}-year average basis")  # KVI2 R3-10F (item 3): the display word for the alternative path
F("CAPEX ÷ 매출({a:n}년 평균)", "CAPEX ÷ revenue ({a}-year average)")
F("D&A ÷ 매출({a:n}년 평균)", "D&A ÷ revenue ({a}-year average)")
F("운전자본 회전일수({a:n}년 평균)", "Working capital turnover days ({a}-year average)")
F("현금성 자산 비중이 큼(시가총액의 {a:n}% 이상)", "Large cash holdings ({a}% of market cap or more)")
F("영업용 현금인지 확인", "check whether it is operating cash")
F("상장 종속회사 지분 할인(기본 {a:n}%)", "Listed subsidiary stake discount (default {a}%)")
F("상장 관계기업 지분 할인(기본 {a:n}%)", "Listed associate stake discount (default {a}%)")
F("전환 이익률 경로(LTM → Peer 중앙값, {a:n}년 도달)",
  # the stored number is a year (2032) on the current engine, a count of years (5) on older drafts
  lambda v: "Turnaround margin path (LTM → Peer median, reached in "
            + (v["a"] if len(v["a"]) == 4 else _pl(v["a"], "year")) + ")")
F("CAGR 시작 연도 {a:y}", "CAGR start year {a}")
F("Peer 완화 {a:n}단계", "Peer search relaxed to step {a}")
# KVI2 R6-1b (config/r6_1.yaml r6_1b.rules 1 · 5 · 6)
F("Peer 부족 — 업종 앞 2자리까지 통과 {a:n}곳", lambda v: f"Too few peers — {v['a']} passed at the first 2 industry digits")
# KVI2 R6-2b2 (config/r6_2.yaml r6_2b2): review candidates of a short target
F("Peer 부족 — 검토 후보 {a:n}곳({b:t})", lambda v: f"Too few peers — {_pl(v['a'], 'review candidate')} ({v['b']})")
F("{a:t} / {b:t}", "{a} / {b}")
F("주력 자회사 {a:r} 업종", lambda v: _main_subs(v["a"]))
F("{a:t}. 검토 후보 {n:n}곳은 기본으로 포함하지 않습니다. 사업이 비슷한 후보만 골라 포함합니다",
  lambda v: f"{v['a']}. The {_pl(v['n'], 'review candidate')} " + ("is" if v["n"] == "1" else "are")
            + " not included by default; include only those with a similar business")
F("첫 추정 기간({a:r}) 운전자본 변화가 기업가치의 {b:n}%입니다(운전자본 감소 → 현금 유입). 예측은 기준일 회전일수에서 3년 평균"
  "(DSO {c:n} · DIO {d:n} · DPO {e:n}일)으로 돌아갑니다 — 기준일 회전일수가 계속될지 확인",
  "The first forecast period ({a}) changes working capital by {b}% of the enterprise value (working capital falls → cash "
  "in). The forecast moves from the balance-sheet-date days to the 3-year averages (DSO {c} · DIO {d} · DPO {e} days) — "
  "check whether the balance-sheet-date days will last")
F("첫 추정 기간({a:r}) 운전자본 변화가 기업가치의 {b:n}%입니다(운전자본 증가 → 현금 유출). 예측은 기준일 회전일수에서 3년 평균"
  "(DSO {c:n} · DIO {d:n} · DPO {e:n}일)으로 돌아갑니다 — 기준일 회전일수가 계속될지 확인",
  "The first forecast period ({a}) changes working capital by {b}% of the enterprise value (working capital rises → cash "
  "out). The forecast moves from the balance-sheet-date days to the 3-year averages (DSO {c} · DIO {d} · DPO {e} days) — "
  "check whether the balance-sheet-date days will last")
F("0인 해({a:r})를 뺀 평균 CAPEX ÷ 매출 {b:n}%(기본 {c:n}%)",
  "Average without the zero years ({a}): CAPEX ÷ revenue {b}% (default {c}%)")
F("0인 해를 뺀 평균 CAPEX ÷ 매출 {b:n}%", "Average without the zero years: CAPEX ÷ revenue {b}%")
F("0인 해({a:r})를 뺀 평균 {b:r}", lambda v: f"Average without the zero years ({v['a']}): " + _h1_days(v["b"]))
F("0인 해를 뺀 평균 {b:r}", lambda v: "Average without the zero years: " + _h1_days(v["b"]))
# KVI2 R6-2c2b-2b2 items 3 · 5 · 7: reason sentences, candidates and alternatives of the new judgement items
F("{n:n}년 평균 CAPEX ÷ 매출 {a:n}%가 감가상각비 ÷ 매출 {b:n}%의 {c:n}배입니다",
  "{n}-year average CAPEX ÷ revenue {a}% is {c}x D&A ÷ revenue {b}%")
F("{n:n}년 CAPEX ÷ 매출 합의 {a:n}%가 {y:y}년 한 해에 있습니다", "{a}% of the {n}-year sum of CAPEX ÷ revenue falls in {y} alone")
F("{n:n}년 사용권자산 취득 ÷ 매출 합의 {a:n}%가 {y:y}년 한 해에 있습니다",
  "{a}% of the {n}-year sum of right-of-use additions ÷ revenue falls in {y} alone")
F("감가상각비의 {a:n}배로 낮춘 값 {b:n}%", "Lowered to {a}x D&A: {b}%")
F("{y:y}년을 뺀 평균 {a:n}%", "Average without {y}: {a}%")
F("{y:y}년 리스 취득을 뺀 평균 {a:n}%", "Average without {y} lease additions: {a}%")
F("Peer D/E 중앙값 {a:n}배(기본 자기 평균 {b:n}배)", "Peer median D/E {a}x (default: own average {b}x)")  # the PC version's text
F("{h:t}(기본 CAPEX ÷ 매출 {n:n}년 평균 {b:n}%)", "{h} (default: CAPEX ÷ revenue, {n}-year average {b}%)")
F("RONIC을 WACC로 {a:n}%", "RONIC at WACC {a}%")
F("RONIC = WACC {a:n}%(기본 = 과거 {n:n}년 ROIC {b:n}%)", "RONIC = WACC {a}% (default = past {n}-year ROIC {b}%)")
F("RONIC = 과거 {n:n}년 ROIC {a:n}%(기본 = WACC {b:n}%)", "RONIC = past {n}-year ROIC {a}% (default = WACC {b}%)")
F("법인세율 {a:n}% → {b:n}%(구간 경계의 {c:n}% 안)", "Corporate tax rate {a}% → {b}% (within {c}% of the bracket boundary)")
F("상장 피투자회사 {a:name} {b:n}%", "Listed investee {a} {b}%")
F("상장 피투자회사 {a:name}  {b:n}%", "Listed investee {a} {b}%")
F("재무 이력 {a:y}~{b:y}({c:n}년)", lambda v: f"Financial history {v['a']}–{v['b']} ({_pl(v['c'], 'year')})")
F("간접 보유 상장 종속회사 {a:name}", "Indirectly held listed subsidiary {a}")
F("LTM 영업이익률 {a:n}% vs {n:n}년 중앙값 {b:n}%", "LTM operating margin {a}% vs {n}-year median {b}%")
F("{y:n} 상반기 D&A 추정", "H1 {y} D&A estimate")
F("{y:n} 하반기 D&A 추정", "H2 {y} D&A estimate")
F("{y:y} D&A 추정", "{y} D&A estimate")
F("SOTP 값이 종가의 {a:n}배 초과", "SOTP over {a}x the close")
F("SOTP 값이 종가의 1/{a:n} 미만", "SOTP under 1/{a} of the close")
# KVI2 R6-0 (config/r6_0.yaml): input-data guard reason and the parts of its first judgement's detail
BS_ITEM_EN = {"매출채권": "receivables", "재고자산": "inventories", "매입채무": "trade payables"}


def _bs_items(v: str) -> str | None:
    parts = [BS_ITEM_EN.get(x.strip()) for x in v.split("·")]
    return " · ".join(parts) if all(parts) else None


F("재무상태표 항목 확인 필요({a:r} 0)",
  lambda v: None if _bs_items(v["a"]) is None else f"Balance-sheet item check needed ({_bs_items(v['a'])} 0)")
F("원문 재무상태표로 확인(접수번호 {r:w})", "Check against the filed balance sheet (receipt no. {r})")
F("{a:w} 0(과거 {n:n}년 평균 {d:n}일)",
  lambda v: None if v["a"] not in BS_ITEM_EN else f"{BS_ITEM_EN[v['a']]} 0 ({v['n']}-year average {v['d']} days)")
F("{a:w} {b:n}일(과거 {c:n}~{d:n}일)",
  lambda v: None if v["a"] not in BS_ITEM_EN else f"{BS_ITEM_EN[v['a']]} {v['b']} days (history {v['c']}–{v['d']} days)")
# KVI2 R6-2c4a3: the hold 「차입금 확인 필요」 and its detail
BOND_EN = {"전환사채": "convertible bonds", "교환사채": "exchangeable bonds", "상환전환우선주부채": "RCPS liabilities"}
F("금융부채 줄 안에 {w:r} {a:amt}이 들어 있음(주석)",
  lambda v: None if any(x not in BOND_EN for x in v["w"].split(" · "))
  else f"{v['a']} of {' and '.join(BOND_EN[x] for x in v['w'].split(' · '))} sits inside the financial-liability rows (notes)")
F("이자의 지급 {a:amt}은 차입금 {b:amt} 이상에 해당하는데 읽은 차입금 · 리스부채는 {c:amt}",
  "interest paid of {a} implies borrowings of at least {b}, but the borrowings and leases read are {c}")
F("{y:y} D&A 합계 {a:amt}", "{y} D&A total {a}")  # KVI2 R6-1a: D&A drop / spike details
F("다른 해 중앙값 {a:amt}의 {b:n}%", "{b}% of the other years' median ({a})")
F("다른 해 중앙값 {a:amt}의 {b:n}배", "{b}x the other years' median ({a})")
F("후보: 다른 해 중앙값 {a:amt}", "Candidate: the other years' median ({a})")
F("CB·BW·EB 잔액 {a:amt}(주식가치의 {b:n}%)", "CB · BW · EB balance {a} ({b}% of equity value)")
F("CB·BW·EB 잔액 {a:amt}", "CB · BW · EB balance {a}")
F("전환·신주인수권·교환 공시 {a:n}건", lambda v: f"{_pl(v['a'], 'conversion · warrant · exchange filing')}")
F("주식매수선택권 공시 {a:n}건", lambda v: f"{_pl(v['a'], 'stock option filing')}")
F("쓸 수 있는 Peer 부족(베타 {a:n}곳, EV/EBITDA {b:n}곳)",
  lambda v: f"Too few usable peers (beta: {_pl(v['a'], 'peer')}, EV/EBITDA: {_pl(v['b'], 'peer')})")
F("지주회사(별도 매출이 연결 매출의 {a:n}%로 {b:n}% 미만)인데 연결 범위에 상장 종속회사 없음",
  "Holding company (separate revenue {a}% of consolidated, under {b}%) but no listed subsidiary in the "
  "consolidation scope")
F("지주회사(별도 매출이 연결 매출의 {a:n}%로 {b:n}% 미만(지주회사형)): 상장 관계기업 {c:n}곳을 시가로 반영",
  lambda v: f"Holding company (separate revenue {v['a']}% of consolidated, under {v['b']}%, holding type): "
            f"{_pl(v['c'], 'listed associate')} at market value")
F("지주회사(KSIC 지주회사): 상장 관계기업 {c:n}곳을 시가로 반영",
  lambda v: f"Holding company (KSIC holding company): {_pl(v['c'], 'listed associate')} at market value")
F("{y:y} {a:acct} {b:n}억", lambda v: f"{v['y']} {v['a']} KRW {_bn(v['b'])}bn")
F("{y:y} = 연결 값", "{y} = consolidated value")
F("{y:y}는 연결 값", "{y} = consolidated value")
F("{a:peer} 제외", "Without {a}")
F("{a:peer} 제외(Peer {b:n}곳)", lambda v: f"Without {v['a']} ({_pl(v['b'], 'peer')})")
F("{a:peer} 제외 시 βu (공개 비표시)(기본 {b:n})", "βu without {a}: hidden in the public version (default {b})")
F("{a:peer} 제외 시 βu {c:n}(기본 {b:n})", "βu without {a}: {c} (default {b})")
F("수렴 비율 {a:n}%", "Convergence ratio {a}%")
F("수렴 비율 {a:n}%(기본 {b:n}%, Peer 이익률 중앙값 {c:n}% 쪽)",
  "Convergence ratio {a}% (default {b}%, towards the Peer median margin {c}%)")
F("도달 연도 {a:n}", "Reached in {a}")
F("도달 연도 {a:n}(기본 {b:n})", "Reached in {a} (default {b})")
# KVI2 R6-2c3 (config/r6_2.yaml r6_2c3.judgement)
F("최근 실적 반영 {a:n}%", "Recent results weight {a}%")
F("최근 실적 반영 {a:n}%(기본 {b:n}%)", "Recent results weight {a}% (default {b}%)")
F("최근 12개월 이익률 {a:n}%와 정상 이익률 {b:n}%의 차이를 {y:n}년까지 줄여 반영합니다. 최근 실적이 일시적인지 확인합니다",
  "The gap between the last-12-month margin {a}% and the normal margin {b}% is carried into the forecast and shrinks to zero "
  "by {y}. Check whether the recent results are temporary")
F("정상 이익률을 최근 12개월 이익률로 → 주당 {a:amt}", "Last-12-month margin as the normal margin → {a} per share")
F("손실 연도 제외 {n:n}년 평균({a:y}~{b:y} 중 영업이익 > {c:n}인 해)",
  "{n}-year average excluding loss years ({a}–{b} years with operating profit > {c})")
F("{n:n}년 중앙값({a:y}~{b:y})", "{n}-year median ({a}–{b})")
F("CAPEX ÷ 매출 {n:n}년 평균 {a:n}%", "CAPEX ÷ revenue, {n}-year average {a}%")
F("D&A ÷ 매출 {n:n}년 평균 {a:n}%", "D&A ÷ revenue, {n}-year average {a}%")
F("회전일수 {n:n}년 평균 매출채권 {a:n}일 · 재고자산 {b:n}일 · 매입채무 {c:n}일",
  "Turnover days, {n}-year average: receivables {a} · inventory {b} · payables {c} days")
F("마지막 명시 연도 재투자 = 수렴 규칙(A) CAPEX ÷ 매출 {a:n}%",
  "Last explicit-year reinvestment = convergence rule (A), CAPEX ÷ revenue {a}%")
F("RONIC 과거 {n:n}년 ROIC {a:n}%", "RONIC = past {n}-year ROIC {a}%")
F("상장 관계기업 지분 할인 {a:n}%", "Listed associate stake discount {a}%")
F("상장 종속회사 지분 할인 {a:n}%", "Listed subsidiary stake discount {a}%")
F("{n:n}년 평균 방식({m:n}년 평균 이익률 {a:n}%, 매출 CAGR {b:n}%)",
  "{n}-year average basis ({m}-year average margin {a}%, revenue CAGR {b}%)")
F("{n:n}년 평균 기준({m:n}년 평균 이익률 {a:n}%, 매출 CAGR {b:n}%)",
  "{n}-year average basis ({m}-year average margin {a}%, revenue CAGR {b}%)")
F("{n:n}년 평균 기준: {a:t}", "{n}-year average basis: {a}")
F("Peer 수렴 폭", "move toward peers")
F("Peer 수렴", "convergence to peers")
F("Rf 국고채 {a:n}년", "Rf: {a}-year KTB")
F("MRP {a:n}%(기본 {b:n}%, 한공회 가이던스 {c:n}~{d:n}%)", "MRP {a}% (default {b}%, KICPA guidance {c}–{d}%)")
F("낙관({a:n}%p)", "Optimistic ({a}pp)")
F("비관({a:n}%p)", "Pessimistic ({a}pp)")
F("정상 이익률 Peer LTM 영업이익률 중앙값(포함 Peer) {a:n}%(기본 {b:n}%)",
  "Normal margin: Peer LTM operating margin median (included peers) {a}% (default {b}%)")
F("정상 이익률 손실 연도 제외 {n:n}년 평균({x:y}~{z:y} 중 영업이익 > {c:n}인 해) {a:n}%(기본 {b:n}%)",
  "Normal margin: {n}-year average excluding loss years ({x}–{z} years with operating profit > {c}) {a}% "
  "(default {b}%)")
F("정상 이익률 {n:n}년 중앙값({x:y}~{z:y}) {a:n}%(기본 {b:n}%)",
  "Normal margin: {n}-year median ({x}–{z}) {a}% (default {b}%)")
F("회전일수 {n:n}년 평균 매출채권 {a:n}일 · 재고자산 {b:n}일 · 매입채무 {c:n}일({x:y}~{z:y} 기본 매출채권 {d:n}일 · "
  "재고자산 {e:n}일 · 매입채무 {f:n}일)",
  "Turnover days, {n}-year average: receivables {a} · inventory {b} · payables {c} days ({x}–{z} default: "
  "receivables {d} · inventory {e} · payables {f} days)")
for _c in (",",):  # the stored form writes a comma before 「기본」
    F("D&A ÷ 매출 {n:n}년 평균 {a:n}%({x:y}~{z:y}" + _c + " 기본 {m:n}년 평균 {b:n}%)",
      "D&A ÷ revenue, {n}-year average {a}% ({x}–{z}; default: {m}-year average {b}%)")
    F("CAPEX ÷ 매출 {n:n}년 평균 {a:n}%({x:y}~{z:y}" + _c + " 기본 {m:n}년 평균 {b:n}%)",
      "CAPEX ÷ revenue, {n}-year average {a}% ({x}–{z}; default: {m}-year average {b}%)")
    F("회전일수 {n:n}년 평균 매출채권 {a:n}일 · 재고자산 {b:n}일 · 매입채무 {c:n}일({x:y}~{z:y}" + _c
      + " 기본 매출채권 {d:n}일 · 재고자산 {e:n}일 · 매입채무 {f:n}일)",
      "Turnover days, {n}-year average: receivables {a} · inventory {b} · payables {c} days ({x}–{z}; default: "
      "receivables {d} · inventory {e} · payables {f} days)")
F("D&A ÷ 매출 {n:n}년 평균 {a:n}%({x:y}~{z:y} 기본 {m:n}년 평균 {b:n}%)",
  "D&A ÷ revenue, {n}-year average {a}% ({x}–{z} default: {m}-year average {b}%)")
F("CAPEX ÷ 매출 {n:n}년 평균 {a:n}%({x:y}~{z:y} 기본 {m:n}년 평균 {b:n}%)",
  "CAPEX ÷ revenue, {n}-year average {a}% ({x}–{z} default: {m}-year average {b}%)")
F("영업용 현금 {a:n}억을 브리지에서 뺌", lambda v: f"Remove operating cash of KRW {_bn(v['a'])}bn from the bridge")
F("세전 Kd {a:n}%({r:w} {n:n}년, 기본 {b:n}%)", "Pre-tax Kd {a}% ({r} {n}-year, default {b}%)")
F("상장 종속회사 지분 할인 {a:n}%(기본 {b:n}%)", "Listed subsidiary stake discount {a}% (default {b}%)")
F("상장 관계기업 지분 할인 {a:n}%(기본 {b:n}%)", "Listed associate stake discount {a}% (default {b}%)")
F("비지배 장부 × Peer P/B 중앙값 {a:n}배", "NCI book × Peer median P/B {a}x")
F("{h:t}(명시 → 수렴 FCFF 부호 바뀜, 기본 CAPEX ÷ 매출 {n:n}년 평균 {b:n}%)",
  "{h} (explicit → fade FCFF changes sign; default CAPEX ÷ revenue, {n}-year average {b}%)")
F("{h:t}(명시 → 수렴 FCFF {a:n}배, 기본 CAPEX ÷ 매출 {n:n}년 평균 {b:n}%)",
  "{h} (explicit → fade FCFF {a}x; default CAPEX ÷ revenue, {n}-year average {b}%)")
F("LTM 이익률 출발 → 주당 {a:amt}", "Start from the LTM margin → {a} per share")
F("RONIC = 과거 {n:n}년 ROIC {a:n}%(규칙 전 값, 기본 = WACC {b:n}%)",
  "RONIC = past {n}-year ROIC {a}% (value before the rule; default = WACC {b}%)")
F("반기보고서 주식 수 {a:n}주(기준일 상장 (공개 비표시)주 대신)",
  "Half-year report share count {a} (instead of the listed shares at the valuation date, hidden in the public "
  "version)")
F("반기보고서 주식 수 {a:n}주(기준일 상장 {b:n}주 대신)",
  "Half-year report share count {a} (instead of {b} listed shares at the valuation date)")
F("후보 없음(범위 밖: {a:t})", "No candidate (out of range: {a})")
F("{a:n}%", "{a}%")
F("{a:amt}", "{a}")
F("매출채권 {a:n}일 · 재고자산 {b:n}일 · 매입채무 {c:n}일", "receivables {a} · inventory {b} · payables {c} days")
F("DSO {a:n}일·DIO {b:n}일·DPO {c:n}일", "receivables {a} · inventory {b} · payables {c} days")

# ---- details
F("{y:y} 세전이익 − 영업이익 = {a:amt}(영업이익 {b:amt}의 {c:n}% 초과): 영업외 손익 확인",
  "{y} pre-tax profit − operating profit = {a} (over {c}% of operating profit {b}): check non-operating items")
F("{d:n} 접수번호 {r:n} — 재무상태표({m:r}) 뒤 사건, 반영 여부 판단",
  "Filed {d}, receipt no. {r} — event after the balance sheet date ({m}): decide whether to reflect it")
F("과거 매출 성장률 표준편차 {a:n}%(n={n:n}), 영업이익률 범위 {b:n}%~{c:n}%",
  "Past revenue growth std. dev. {a}% (n={n}), operating margin range {b}% to {c}%")
F("이자비용 ÷ 평균 차입금 = {a:n}%(이자 {b:amt}, 평균 차입 {c:amt}, 이자의 지급(현금흐름표))",
  "Interest expense ÷ average debt = {a}% (interest {b}, average debt {c}, interest paid (cash flow statement))")
F("이자비용 ÷ 평균 차입금 = {a:n}%(이자 {b:amt}, 평균 차입 {c:amt}, 이자비용(손익계산서))",
  "Interest expense ÷ average debt = {a}% (interest {b}, average debt {c}, interest expense (income statement))")
F("{x:y}~{z:y} 영업이익률 범위 {a:n}%~{b:n}%(폭 {c:n}%p 초과): 일회성 손익 여부 확인",
  "{x}–{z} operating margin range {a}% to {b}% (width over {c}pp): check for one-off items")
F("지주회사 할인 {a:n}%·{b:n}% 민감도", "Holding company discount sensitivity {a}% · {b}%")
F("{y:y} 매출 없음(최근 상장 등) → 규칙상 대체 연도", "No {y} revenue (e.g. a recent listing) → substitute year per the rule")
# KVI2 R6-2c3 rule C (src/pipeline/draft.cagr_item): a year before the business left out of the averages and the growth rate
F("{d:y} 매출은 최근 5개 연도 최대 매출의 {p:n}% 미만(사업이 없던 해) → 평균과 성장률 계산에서 빼고 다음 해 {s:y}부터 계산(규칙상 첫 후보는 {f:y})",
  "{d} revenue is below {p}% of the largest revenue of the latest five fiscal years (a year before the business) → left out of "
  "the averages and the growth rate, which start from {s} (the rule's first candidate is {f})")
F("{d:y}~{e:y} 매출은 최근 5개 연도 최대 매출의 {p:n}% 미만(사업이 없던 해) → 평균과 성장률 계산에서 빼고 다음 해 {s:y}부터 계산(규칙상 첫 후보는 {f:y})",
  "{d}–{e} revenue is below {p}% of the largest revenue of the latest five fiscal years (years before the business) → left out of "
  "the averages and the growth rate, which start from {s} (the rule's first candidate is {f})")
F("이자·차입으로 계산 불가 → 무등급 공통 규칙({r:w} {n:n}년)",
  "Not computable from interest and debt → unrated common rule ({r} {n}-year)")
F("시총 [{a:n}, {b:n}]배, KSIC 앞 {c:n}자리까지 넓힘", lambda v: f"Market cap [{v['a']}, {v['b']}]x, KSIC widened to the first {_pl(v['c'], 'digit')}")
F("사실상 지배(연결) 여부 확인 — 구조 규칙은 지분 > {a:n}%만 상장 종속회사로 봄",
  "Check de facto control (consolidation) — the structure rule treats only stakes > {a}% as listed subsidiaries")
F("평균·중앙값·CAGR을 있는 기간으로 계산(자동 진단 규칙)",
  "Averages, medians and CAGR computed over the years available (automatic diagnosis rule)")
F("직접 보유 없음 → 보유 종속회사 가치 안에 있다고 보고 따로 더하지 않음",
  "Not held directly → treated as part of the holding subsidiary's value and not added separately")
F("지금 모델: CB·BW·EB 장부 금액은 총차입금(부채), 주식 수는 발행 − 자기주식(희석 미반영)",
  "Current model: CB · BW · EB book amounts are in total debt (liabilities); share count = issued − treasury "
  "(no dilution)")
F("공시 건수는 평가기준일 전 {a:n}년 거래소공시(조정·행사·취득 · 증권발행결과 공시 기준, 발행결정은 대부분 빠짐)",
  lambda v: f"Filing count = exchange filings in the {_pl(v['a'], 'year')} before the valuation date (adjustment · "
            "exercise · acquisition · securities issue result filings (share and bond issues); most issue decisions are "
            "not included)")  # R6-1a, R6-S 4
F("증권발행결과 공시 {a:n}건(재무상태표 기준일 뒤 {b:n}건)",
  lambda v: f"{_pl(v['a'], 'securities issue result filing')} (share and bond issues; {v['b']} after the balance-sheet date)")
F("증권발행결과 공시 {a:n}건", lambda v: f"{_pl(v['a'], 'securities issue result filing')} (share and bond issues)")  # R6-S 4
F("공시 건수는 평가기준일 전 {a:n}년 거래소공시(조정·행사·취득 공시 기준, 발행결정은 대부분 빠짐)",
  lambda v: f"Filing count = exchange filings in the {_pl(v['a'], 'year')} before the valuation date (adjustment · "
            "exercise · acquisition filings; most issue decisions are not included)")
F("추정(전기말 유형·무형·사용권 {a:amt} × {b:n}%, 자기 과거 비율)",
  "Estimate (prior year-end PP&E · intangibles · right-of-use {a} × {b}%, own historical ratio)")
F("비지배 장부 ÷ 시가총액 {a:n}% 이상, 상장 종속회사 없음 — 장부가 차감이 맞는지(비례법·P/B 민감도 참고)",
  "NCI book ÷ market cap {a}% or more, no listed subsidiary — is deducting book value right? (see the "
  "proportional method and the P/B sensitivity)")
F("자동 신호 없음(영업외 손익 {a:n}%·이익률 폭 {b:n}%p 기준)",
  "No automatic signal (thresholds: non-operating items {a}% · margin width {b}pp)")
F("우선주 발행 {a:n}주(자기주식 {b:n}), 상장 우선주 없음",
  "Preferred shares issued: {a} (treasury {b}), no listed preferred shares")
F("우선주 발행 {a:n}주(자기주식 {b:n}), 상장 우선주 {c:codes}",
  "Preferred shares issued: {a} (treasury {b}), listed preferred shares {c}")
F("배당 우선·전환 조건 확인", "check the dividend preference and conversion terms")
F("현금성 줄({lst:r}억)이 영업용(고객 예치금·선수 자금·상품권 대금 등)인지 확인", _cash_list)
F("보유 주식수 × 기준일 종가로 더함({a:name} {b:n}%)",
  "Added as shares held × close at the valuation date ({a} {b}%)")
F("지분 할인 {a:n}%·{b:n}% 민감도, 할인 여부는 사람이 정함",
  "stake discount sensitivity {a}% · {b}%; a person decides on the discount")
F("원문 '{a:acct}' = API '{b:acct}'({c:r}) 같은 금액 → 총차입금에 더함(접수번호 {d:n})",
  lambda v: (f"Filing line '{v['a']}' = API line '{v['b']}' "
             f"({'no standard account code' if '표준계정코드' in v['c'] else v['c']}), same amount → added to total "
             f"debt (receipt no. {v['d']})"))
F("명시 기간 누적 FCF 최저 {a:amt} > 현금성 {b:amt}",
  "Lowest cumulative FCF over the forecast period {a} > cash {b}")
F("Peer 배수는 참고(계산 불가(대상 지표 ≤ {a:n}))", "Peer multiples for reference only (not computable: target metric ≤ {a})")
F("연결 범위 표 {a:n}", "consolidation scope table {a}")
F("연결 범위 상장 종속회사 {a:n}", lambda v: f"{_pl(v['a'], 'listed subsidiary/listed subsidiaries')} in the "
                                       "consolidation scope")
F("상장 관계기업 지분은 보유 주식수 × 종가로 더하고 관계기업 줄 장부는 뺌",
  "listed associates are added as shares held × close, and the associates line at book is removed")
F("지분 할인·지배력·이중 계산(영업이익 안 지분법 손익) 확인",
  "Check the stake discount, control and double counting (equity-method income inside operating profit)")
F("{a:name} 수량 ÷ (지분율 × 상장주식수) = {b:n}", "{a} shares held ÷ (stake × listed shares) = {b}")
F("재무 기준에 이 회계연도가 API에 없음(연결 범위 변동) → 다른 기준 값을 씀",
  "This fiscal year is missing from the API for the statement basis (consolidation scope changed) → the other "
  "basis is used")
F("(자동 진단 규칙)·(자동 진단 규칙)", "(automatic diagnosis rules)")
F("자동: KSIC {a:w}(앞 {b:n}자리 {c:w})", lambda v: f"Automatic: KSIC {v['a']} (first {_pl(v['b'], 'digit')} {v['c']})")
F("{x:y}~{z:y} 영업이익 흑자", "operating profit in {x}–{z}")
F("완화 {a:n}단계(시총 {b:n}~{c:n}배)", "relaxed to step {a} (market cap {b}–{c}x)")
F("시가총액 대상의 {a:n}배", "market cap {a}x the target")
F("사업 유사성 사람 검토", "business similarity to be reviewed by a person")
F("(사업의 개요 추출 못 함)", "(business overview not extracted)")
F("{a:t} | 사업 개요: (사업의 개요 추출 못 함)", "{a} | Business overview: (not extracted)")
# KVI2 R6-0G (item 5): the app's pointer to the step-2 peer card is the app's own sentence, not quoted filing text
F("{a:t} | 사업 개요: {n:n}단계 Peer 카드의 공시 인용 참고",
  "{a} | Business overview: see the filing quote on the step-{n} Peer card")
F("{a:t} | 사업 개요: {b:r}", lambda v: f"{v['a']} | Business overview — {ORIGINAL_MARK}: {v['b']}")
F("상장 지분 할인 {a:n}%", "Listed stake discount {a}%")
F("비례법 {a:r}", lambda v: f"Proportional method {units(v['a'])}" if not HANGUL.search(v["a"]) else None)
F("{a:name} 제외", "excluding {a}")
F("계산값 {a:n}% > 상한(과거 ROIC {b:n}%)", "Computed {a}% > cap (past ROIC {b}%)")
F("SOTP 경로", "SOTP path")
F("SOTP 경로(비지배지분/주식가치 {a:n}% ≥ {b:n}%)", "SOTP path (NCI / equity value {a}% ≥ {b}%)")
# KVI2 R6-2c4a2 (decision D11): the public snapshot keeps the rule's threshold only (scripts/build_public_snapshots
# struct_ratio_mask: 「N% 이상 · 미만 · 초과 · 이하」, or 「(공개 비표시)」 when the text carried no threshold)
for _ko, _en in (("이상", "at or above"), ("미만", "below"), ("초과", "above"), ("이하", "at or below")):
    F(f"비지배지분/주식가치 {{a:n}}% {_ko}", f"NCI / equity value {_en} {{a}}%")
    F(f"SOTP 경로(비지배지분/주식가치 {{a:n}}% {_ko})", f"SOTP path (NCI / equity value {_en} {{a}}%)")
F("비지배지분/주식가치 (공개 비표시)", "NCI / equity value: hidden in the public version")
F("SOTP 경로(비지배지분/주식가치 (공개 비표시))", "SOTP path (NCI / equity value: hidden in the public version)")
F("SOTP 경로 ({a:t})", "SOTP path ({a})")
F("SOTP(모회사 사업 가치 + 상장 종속회사 지분 시가 + 비상장 지분 장부)",
  "SOTP (parent business value + listed subsidiaries at market + unlisted stakes at book)")
F("적자 경로(Peer EV/Sales 범위 + 전환 DCF)", "Loss path (peer EV/Sales range + turnaround DCF)")
F("연결 DCF − 비지배지분(장부)", "Consolidated DCF − NCI (book)")
F("범위 밖", "Out of scope")
F("초안 없음", "No draft")
F("사업 개요: {a:n}단계 Peer 카드의 공시 인용 참고", "Business overview: see the filing quote on the step-{a} Peer card")

# ---- reasons
F("{n:n}년 영업이익 합계 ≤ {a:n}: 기계적 경로({m:n}년 평균 이익률)로 양(+)의 영업가치가 성립하지 않음",
  "{n}-year operating profit total ≤ {a}: the mechanical path ({m}-year average margin) gives no positive "
  "operating value")
F("최근 {n:n}개 회계연도 영업이익 모두 ≤ {a:n} (연결 우선, fnlttMultiAcnt)",
  "Operating profit ≤ {a} in each of the last {n} fiscal years (consolidated first)")
F("{y:y} 매출 < {a:amt} 또는 매출 칸 없음(연결 우선)", "{y} revenue < {a} or no revenue line (consolidated first)")
F("쓸 수 있는 Peer < {a:n}곳: 베타(주간 {b:n}년 회귀)와 EV/EBITDA가 모두 계산되는 Peer가 {c:n}곳 미만",
  "Fewer than {a} usable peers: fewer than {c} peers have both a beta (weekly {b}-year regression) and EV/EBITDA")

# ---- check texts
F("정상 이익률 계산 연도({x:y}~{z:y})에 영업손실 연도 포함", "The normal-margin years ({x}–{z}) include an operating-loss year")
F("{x:y}~{z:y} 영업이익률 표준편차 > {a:n} × 시나리오 이익률 폭({b:n}%p) = {c:n}%p",
  "{x}–{z} operating margin std. dev. > {a} × scenario margin width ({b}pp) = {c}pp")
F("{x:y}~{z:y} 매출 성장률 표준편차 > {a:n} × 시나리오 성장률 폭({b:n}%p) = {c:n}%p",
  "{x}–{z} revenue growth std. dev. > {a} × scenario growth width ({b}pp) = {c}pp")
F("영구가치 비중 {a:n}% 초과 또는 < {b:n}%", "Terminal value share above {a}% or below {b}%")
F("영구가치 비중 {a:n}% 초과", "Terminal value share over {a}%")
F("브리지 항목 하나의 절댓값 > 주식가치의 {a:n}%", "A single bridge item above {a}% of equity value (absolute)")
F("SOTP 모회사 영업가치 {a:n} 이하", "SOTP parent value at or below {a}")
F("Peer 비교 불가 · 시장가와 {a:n}배 이상 차이", "No peer comparison · {a}x from the market price")
F("Peer · 시장가와 {a:n}배 이상 차이", "{a}x away from peers and market")

# ---- rules and bases
F("자체 D/E 평균(JW와 같은 {n:n}개 시점: {r:r}), Hamada", "Own average D/E (the same {n} points as JW: {r}), Hamada")
F("implied: 이자비용({y:y}, 재무 기준 fs_div; 없으면 이자의 지급) ÷ 평균(총차입금 + 리스부채, {p:y} 말·{q:y} 말). "
  "공통 규칙 하한 Kd ≥ Rf. 계산 불가(평균 차입 ≤ {z:n} 또는 이자 없음)면 무등급 공통 규칙({g:w} {n:n}년)",
  "Implied: interest expense ({y}, statement basis; interest paid if missing) ÷ average (total debt + lease "
  "liabilities, end {p} · end {q}). Common floor Kd ≥ Rf. If not computable (average debt ≤ {z} or no interest), "
  "the unrated common rule ({g} {n}-year)")
F("상장 관계기업(지분 {a:n}% 이상, 연결 범위 밖, 직접 보유) = 보유 주식수 × 기준일 종가 × (1 − 할인); 관계기업 줄 장부(연결: "
  "지분율 × 관계기업 지배주주지분 추정, 별도: 출자현황 장부가)는 빼고 바꿔 넣음",
  "Listed associates (stake {a}% or more, outside the consolidation scope, held directly) = shares held × close at "
  "the valuation date × (1 − discount); replaces the associates line at book (consolidated: stake × estimated "
  "parent equity of the associate; separate: book value in the investment table)")
F("±{a:n}%p 기본값", "±{a}pp default")
F("등급 미확인 → 이자비용 ÷ 평균 차입금(하한 Rf)", "No rating found → interest expense ÷ average debt (floor Rf)")
# KVI2 R6-2c4a2 rule B: the draft's describing cells and the Kd basis texts with the AA− floor and the BBB− cap
F("등급 미확인 → 이자비용 ÷ 평균 차입금(하한 {g:w} {n:n}년 · 상한 {h:w} {m:n}년)",
  "No rating found → interest expense ÷ average debt (floor {g} {n}-year · cap {h} {m}-year)")
F("implied: 이자비용({y:y}, 재무 기준 fs_div; 없으면 이자의 지급) ÷ 평균(총차입금 + 리스부채, {p:y} 말·{q:y} 말). "
  "하한 {g:w} {n:n}년 · 상한 {h:w} {m:n}년. 계산 불가(평균 차입 ≤ {z:n} 또는 이자 없음)면 무등급 공통 규칙({i:w} {k:n}년)",
  "Implied: interest expense ({y}, statement basis; interest paid if missing) ÷ average (total debt + lease "
  "liabilities, end {p} · end {q}). Floor {g} {n}-year · cap {h} {m}-year. If not computable (average debt ≤ {z} or no "
  "interest), the unrated common rule ({i} {k}-year)")
F("이자비용 ÷ 평균 차입금 {a:n}% → {g:w} {n:n}년 하한 {b:n}%", "Interest expense ÷ average debt {a}% → {g} {n}-year floor {b}%")
F("이자비용 ÷ 평균 차입금 {a:n}% → {g:w} {n:n}년 상한 {b:n}%", "Interest expense ÷ average debt {a}% → {g} {n}-year cap {b}%")
F("재무 기준 연결({y:y} {r:w} CFS 응답 기준)", "Consolidated statements ({y} DART response, CFS)")
F("재무 기준 별도({y:y} {r:w} OFS 응답 기준)", "Separate statements ({y} DART response, OFS)")
F("계산 불가 → 무등급 공통 규칙({g:w} {n:n}년)", "Not computable → unrated common rule ({g} {n}-year)")

# ---- texts made when a session is computed (src/valuation/company_dcf, app model) - not stored in the snapshots
F("재투자 ≤ 0 → WACC", "Reinvestment ≤ 0 → WACC")
F("계산값 {a:n}% < WACC → 하한", "Computed {a}% < WACC → floor")
F("이자비용 ÷ 평균 차입금 {a:n}%", "Interest expense ÷ average debt {a}%")
F("이자비용 ÷ 평균 차입금 {a:n}% → Rf 하한 {b:n}%", "Interest expense ÷ average debt {a}% → Rf floor {b}%")
F("반기보고서 주식의 총수 {r:w}(stockTotqySttus), KRX 기준일 상장 우선주",
  "Total shares in the half-year report {r}, preferred shares listed on the valuation date (KRX)")
F("일반(연결 DCF − 비지배지분)", "General (consolidated DCF − NCI)")
F("일반(별도 DCF)", "General (separate DCF)")
F("원문/XBRL", "filing text / XBRL")
# candidate chips after the R3-9 renames and the chip's short form (parentheses dropped by assume_tab.short_name)
F("3년 평균 이익률", "3-year average margin")
F("매출 CAGR로 출발 성장률", "Start growth from revenue CAGR")
F("매출 CAGR로 출발 성장률 {a:n}%", "Start growth from revenue CAGR {a}%")
F("Peer D/E 중앙값 {a:n}배", "Peer median D/E {a}x")
F("Peer D/E 중앙값", "Peer median D/E")
F("{g:w} 3년 회사채 금리", "{g} 3-year corporate bond yield")
F("고객 자금 성격 현금을 현금성에서 뺌", "Customer-fund cash taken out of cash")
F("비례법", "Proportional method")
F("비지배 장부 × Peer P/B {a:n}배", "NCI book × peer P/B {a}x")
F("비지배 장부 × Peer P/B", "NCI book × peer P/B")
F("주석", "Notes")
F("재무상태표", "Balance sheet")
F("1사분위 이하", "at or below Q1")
F("3사분위 이상", "Q3 or above")
F("{a:n}구간", "Band {a}")
F("{a:n}구간({b:t})", "Band {a} ({b})")
F("{a:acct} {b:n}", lambda v: f"{_cap(v['a'])} {v['b']}" if v["a"] else None)

# ---- notes
F("부문 정보 자동 미수집 → 단일 부문(부문 차이 {a:n}). 상장 피투자회사 없음",
  "Segment data not collected automatically → single segment (segment difference {a}). No listed investees")
F("부문 정보 자동 미수집 → 단일 부문(부문 차이 {a:n}). 상장 피투자회사 {b:names}",
  "Segment data not collected automatically → single segment (segment difference {a}). Listed investees: {b}")


# ------------------------------------------------------------------------------------------- filing text (kept)
_TITLE_TAG = re.compile(r"^\s*(\[[^\]]*\]\s*)+")
_TITLE_WORDS = re.compile(
    r"(보고서|신고서|결정|공시|체결|변경|결과|확정|청구|판결|양도|양수|진행사항|권리락|매매거래정지|주요경영사항|"
    r"제출요구|사항|계획|개최|예고|해명|정지|소각|해지|재개|중단|부과|편입|탈퇴|거래|담보|차입|투자|약정|안내|"
    r"실적|전환|신청|제기|설명회|공고|소집|선임|해임|퇴임|발생|대여|보증|제공|출자|처분|취득|증자|감자|합병|분할|배당|"
    r"정정|철회|서류)"
)


def _strip_parens(s: str) -> str:
    prev = None
    while prev != s:
        prev, s = s, re.sub(r"\([^()]*\)", "", s)
    return s


def _title_shaped(s: str) -> bool:
    """One word of Hangul (no space) once the [정정] tags and the (…) parts are removed."""
    core = _strip_parens(_TITLE_TAG.sub("", s)).strip()
    if not core or not HANGUL.search(core) or " " in core or len(core) < 3:
        return False
    return bool(re.fullmatch(r"[가-힣ㆍ·A-Za-z0-9\[\]()/&\-.,]+", core))


def _title_word(s: str) -> bool:
    return bool(_TITLE_WORDS.search(_strip_parens(_TITLE_TAG.sub("", s)))) or "공시)" in s


def _filing_titles(s: str) -> bool:
    """One filing title, or a '; ' list of them (every part title-shaped, at least one with a title word)."""
    parts = [p for p in _split(s, "; ") if p.strip()]
    return bool(parts) and all(_title_shaped(p) for p in parts) and any(_title_word(p) for p in parts)


# control basis copied from the subsidiary table of a filing -> a short gloss + the original
_BASIS_GLOSS = [
    (re.compile(r"^상동$"), "Same as above"),
    (re.compile(r"과반"), "Majority of voting rights"),
    (re.compile(r"(실질|사실상|실질적)\s*지배|지배력"), "De facto control"),
    (re.compile(r"종속기업"), "Subsidiary of the parent"),
    (re.compile(r"(지분율?\s*[\d.]+%|[\d.]+%\s*지분)"), "Stake held"),
]


def _basis(s: str) -> str | None:
    if " " in s.strip() or not re.search(r"지배|의결권|지분|상동|종속기업", s):
        return None
    for pat, gloss in _BASIS_GLOSS:
        if pat.search(s):
            return f"{gloss} — {ORIGINAL_MARK}: {s}"
    return f"{ORIGINAL_MARK}: {s}"


# ------------------------------------------------------------------------------------------------- composite split
SEPS = [" | ", " — ", "; ", ". ", ": ", " · ", "·", ", "]
_OPEN, _CLOSE = "([", ")]"


def _split(s: str, sep: str) -> list[str]:
    """Split at sep outside brackets and single quotes."""
    out, depth, quote, start, i = [], 0, False, 0, 0
    while i < len(s):
        ch = s[i]
        if ch == "'":
            quote = not quote
        elif ch in _OPEN:
            depth += 1
        elif ch in _CLOSE:
            depth = max(0, depth - 1)
        if depth == 0 and not quote and s.startswith(sep, i):
            out.append(s[start:i])
            i += len(sep)
            start = i
            continue
        i += 1
    out.append(s[start:])
    return out


def _composite(s: str) -> str | None:
    for sep in SEPS:
        parts = _split(s, sep)
        if len(parts) < 2 or any(not p.strip() for p in parts):
            continue
        if sep == "·" and any(not HANGUL.search(p) for p in parts):
            continue  # 「CB·BW·EB」 is a name, not a list
        done = [_tr(p.strip()) for p in parts]
        if any(d is None for d in done):
            continue
        if sep in (", ", "; "):
            done = [done[0]] + [_lc(d) for d in done[1:]]
        joiner = {"·": " · ", ". ": ". "}.get(sep, sep)
        return joiner.join(done)
    return None


# ----------------------------------------------------------------------------------------------------- public API
_CORP = re.compile(r"\(주\)|㈜|주식회사")
_BARE: dict[int, set[str]] = {}  # cache: names without (주) / ㈜, rebuilt when the name set grows


def _en_co(s: str) -> str:
    """KVI2 R6-0F (prompt section 2): the DART English display name of a Korean company name ('' when unknown)."""
    try:
        from app.wb import names as _nm
    except Exception:  # pragma: no cover - a pure en() without the app data
        return ""
    s = s.strip()
    bare = _CORP.sub("", s).strip()
    # KVI2 R6-2c2b-2b2 item 14: the table may hold the name with 「(주)」 only (「알에프시스템즈㈜」 in a filing table)
    return next((e for e in map(_nm.en, (s, bare, f"{bare}(주)", f"(주){bare}")) if e), "") if bare else ""


def _main_subs(v: str) -> str:
    """KVI2 R6-2b2: 「주력 자회사 A · B 업종」 -> 'industry of the main subsidiary A' / 'subsidiaries A · B' with the DART English
    names; a subsidiary without a known English name (unlisted) leaves the names out."""
    parts = [x.strip() for x in v.split(" · ") if x.strip()]
    en_ = [_en_co(x) for x in parts]
    word = "subsidiary" if len(parts) == 1 else "subsidiaries"
    if all(en_):
        return f"industry of the main {word} {' · '.join(en_)}"
    return f"industry of the main {word}"


def _en_names(v: str) -> str:
    """A name slot (one name, or 「name 1.6%, name 2.0%」) with every known company name in English."""
    whole = _en_co(v)
    if whole:
        return whole

    def one(part: str) -> str:
        m = re.fullmatch(rf"(.*?)(\s*{NUM}%)?", part)
        nm, tail = (m.group(1), m.group(2) or "") if m else (part, "")
        return (_en_co(nm) or nm) + tail

    return ", ".join(one(x) for x in re.split(r",\s*", v))


def _is_name(s: str, names) -> bool:
    """A registered company / peer name, also when written with or without (주) / ㈜."""
    if names:
        add_names(names)
    if s in _NAMES:
        return True
    if len(_NAMES) not in _BARE:
        _BARE.clear()
        _BARE[len(_NAMES)] = {_CORP.sub("", n).strip() for n in _NAMES}
    bare = _CORP.sub("", s).strip()
    return bool(bare) and bare in _BARE[len(_NAMES)]


def _tr(text: str, names=None) -> str | None:
    if text is None:
        return None
    s = text.strip()
    if not s:
        return text
    if not HANGUL.search(s):
        return units(s)
    if s in EXACT:
        return EXACT[s]
    if _is_name(s, names) or _en_co(s):
        NAME_SLOTS.add(s)
        return _en_co(s) or s  # KVI2 R6-0F: a company name in English
    for pat, tpl, types in FRAMES:
        m = pat.fullmatch(s)
        if not m:
            continue
        vals, ok = {}, True
        for k, v in m.groupdict().items():
            c = _conv(types[k], v)
            if c is None:
                ok = False
                break
            vals[k] = c
        if ok:
            out = _render(tpl, vals)
            if out is not None:
                return out
    a = acct(s)
    if a:
        return _cap(a)
    if _filing_titles(s):
        return f"{ORIGINAL_MARK}: {s}"
    b = _basis(s)
    if b:
        return b
    return _composite(s)


def en(text: str, names=None) -> str | None:
    """English of one engine text in its shown Korean form; None when not covered."""
    if names:
        add_names(names)
    out = _tr(text)
    return _cap(out) if isinstance(out, str) and out and not out.startswith("(") else out


def en_name(text: str, names=None) -> str | None:
    """Categories, items, candidate labels, statuses: the English of display.name(text)."""
    return en(_display.name(text) if _display else text, names)


def en_words(text: str, names=None) -> str | None:
    """Details, alternatives, reasons, notes, rules, bases: the English of display.plain_words(text)."""
    return en(_display.plain_words(text) if _display else text, names)


def hangul_left(en_text: str, names: set[str] | None = None) -> list[str]:
    """Hangul runs in an English text that are neither a known name (names + every name slot a frame filled) nor the
    quoted filing text after ORIGINAL_MARK. Test target: an empty list."""
    if not en_text:
        return []
    s = en_text.split(ORIGINAL_MARK + ":", 1)[0]
    pool = sorted({n for n in (set(names or ()) | _NAMES | NAME_SLOTS) if HANGUL.search(n)}, key=len, reverse=True)
    for n in pool:
        if n in s:
            s = s.replace(n, " ")
    return re.findall(r"\S*[가-힣ㄱ-ㆎ㈀-㈞]\S*", s)
