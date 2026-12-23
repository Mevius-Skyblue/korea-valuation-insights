"""KVI2 R3-5 screen wording by key (config/r3_5.yaml item 0-2, 3-2): the chart legends and axis names (charts.py), the
public price form (shell.public_form), the session file box (public_ui.session_files), the term tooltips of the tables'
first column (glossary.tip / row_tip) and the data-basis line. Korean (KO) and English (EN) with the same keys; merged
into app/wb/i18n_ko.py / i18n_en.py. The Korean texts are the old screen literals (old tests search them).

The glossary tooltips: KO is made from the glossary itself (config/p7u.yaml glossary + glossary.ROW_TIPS, one source),
key 'gl.term.<hash>' / 'gl.row.<hash>' (glossary._gk). EN translates each Korean
tooltip text once (TIP_EN, keyed by the Korean text) so the same tooltip has the same English everywhere."""

KO: dict[str, str] = {
    # ---------------------------------------------------------------- charts.py
    "sum.ff.sub_example": "예시 시세로 계산",  # KVI2 R6-2c2b-2b2 item 11 (summary chart; i18n_en.py itself stays byte-identical)
    "chart.ps_axis": "1주당 가치(원)",
    "chart.method": "방법",
    "chart.lo": "하단",
    "chart.rep": "기준값",
    "chart.hi": "상단",
    "chart.market": "시장가",
    "chart.market_label": "{label} {v}원",
    "chart.q1": "실무 1사분위",
    "chart.q3": "실무 3사분위",
    "chart.this": "이 평가",
    "chart.sample": "표본",
    "chart.n_ge10": "n≥10",
    "chart.n_lt10": "n<10",
    "chart.guidance": "가이던스 시기",
    "chart.year": "연도",
    "chart.median": "중앙값",
    # ---------------------------------------------------------------- shell.public_form
    "pub.example_tip": "대상 종가 {tc}원, 20거래일 VWAP {tv}원, 상장 종속회사·관계기업·우선주 종가 {oc}원으로 계산합니다(둥근 예시 값이며 실제 종가가 아닙니다).",
    "pub.vwap_tip": "20거래일의 거래량 가중 평균 주가입니다.",
    "pub.sub_close": "상장 종속회사 종가(원): {name}({code})",
    "pub.assoc_close": "상장 관계기업 종가(원): {name}({code})",
    "pub.pref_close": "상장 우선주 {p} 종가(원)",
    "pub.pref_listed": "상장 우선주 {p} 상장주식수",
    # ---------------------------------------------------------------- public_ui.session_files
    "sf.note": (
        "공개 배포의 세션은 이 브라우저 창에만 있고 새로 고치거나 6시간 지나면 지워집니다. "
        "이어서 작업하려면 세션 파일을 내려받아 두었다가 불러오세요(가정·판단 기록·시세 입력, 서명 포함)."
    ),
    "sf.pick": "내려받을 세션",
    "sf.download": "세션 파일 내려받기(.json)",
    "sf.upload": "세션 파일 불러오기",
    "sf.browse": "파일 고르기",
    "sf.limit": "5MB 이하 · JSON",
    "sf.drop": "세션 파일을 여기에 끌어다 놓으세요",
    "sf.upload_hint": "KVI에서 내려받은 세션 파일(.json, 5MB 이하)을 끌어다 놓거나 「파일 고르기」로 고르세요.",
    "sf.upload_tip": "KVI 세션 파일(.json)",
    "sf.loaded": "불러왔습니다: 새 세션 {sid}(버전 {n}개 다시 계산)",
    "sf.open": "이 세션 열기",
    "sf.fail": "불러오지 못했습니다: {e}",
    "sf.err.code": "파일 안의 회사 코드가 올바르지 않아 불러올 수 없습니다.",
    "sf.err.sig": "파일 내용이 바뀌었거나 손상되어 불러올 수 없습니다. 내려받은 그대로의 파일을 올려 주세요.",
    "sf.err.format": "KVI 세션 파일이 아닙니다. 「세션 파일 내려받기」로 받은 파일을 올려 주세요.",
    "sf.err.read": "파일을 읽을 수 없습니다. KVI에서 내려받은 세션 파일(.json)인지 확인해 주세요.",
    # ---------------------------------------------------------------- shared leftovers (assume / judge / 방법론)
    "changelog.upcoming": " · {v} 예정",
    "judge.unit_mn": " (백만원)",
    "judge.memo_rec": "메모 (기록)",
    "judge.reason_rec": "변경 이유 (기록)",
    "doc.terms": "용어",
    "doc.terms.term": "용어",
    "doc.terms.def": "뜻",
    # ---------------------------------------------------------------- 3-2 data basis
    "basis.fs": "재무 기준: {fs}",
    "basis.p.h1": "{y}년 상반기(LTM)",
    "basis.p.q1": "{y} 1분기(LTM)",
    "basis.p.q3": "{y} 3분기(LTM)",
    "basis.p.fy": "{y} 사업연도",
    "basis.line": "평가기준일 {d}",
    "snap.changed": "자료가 바뀌었습니다 — 다시 확인 후 확정 ({w})",
    "basis.tip": "재무는 DART 정기보고서 {fs} 기준입니다. 시세 기준일은 {px}, 금리 기준일은 {rate}(한국은행 ECOS)입니다. 자동 갱신 기능은 준비 중입니다.",
    "basis.tip_public": "재무는 DART 정기보고서 {fs} 기준입니다. 시세는 사용자가 입력한 값(기준일 {px})이고, 금리 기준일은 {rate}(한국은행 ECOS)입니다. 자동 갱신 기능은 준비 중입니다.",
}

EN: dict[str, str] = {
    "sum.ff.sub_example": "At example prices",
    "chart.ps_axis": "Value per share (KRW)",
    "chart.method": "Method",
    "chart.lo": "Low",
    "chart.rep": "Representative",
    "chart.hi": "High",
    "chart.market": "Market price",
    "chart.market_label": "{label} KRW {v}",
    "chart.q1": "Practice Q1",
    "chart.q3": "Practice Q3",
    "chart.this": "This valuation",
    "chart.sample": "Sample",
    "chart.n_ge10": "n≥10",
    "chart.n_lt10": "n<10",
    "chart.guidance": "Guidance period",
    "chart.year": "Year",
    "chart.median": "Median",
    "pub.example_tip": (
        "Target close KRW {tc}, 20-day VWAP KRW {tv}, listed subsidiary / associate / preferred close KRW {oc} "
        "(round example values, not actual closes)"
    ),
    "pub.vwap_tip": "Volume-weighted average price (20 trading days)",
    "pub.sub_close": "Listed subsidiary close (KRW): {name} ({code})",
    "pub.assoc_close": "Listed associate close (KRW): {name} ({code})",
    "pub.pref_close": "Listed preferred {p} close (KRW)",
    "pub.pref_listed": "Listed preferred {p} listed shares",
    "sf.note": (
        "A session of the public deployment lives in this browser window only and is removed on reload or after 6 hours. "
        "To continue later, download the session file and load it again (assumptions, judgement record, price inputs, signed)."
    ),
    "sf.pick": "Session to download",
    "sf.download": "Download session file (.json)",
    "sf.upload": "Load a session file",
    "sf.browse": "Choose file",
    "sf.limit": "Up to 5 MB · JSON",
    "sf.drop": "Drop the session file here",
    "sf.upload_hint": "Drop a session file downloaded from KVI (.json, up to 5 MB) or choose it with 'Choose file'.",
    "sf.upload_tip": "KVI session file (.json)",
    "sf.loaded": "Loaded: new session {sid} ({n} versions recalculated)",
    "sf.open": "Open this session",
    "sf.fail": "Could not load: {e}",
    "sf.err.code": "The company code in the file is not valid, so it cannot be loaded.",
    "sf.err.sig": "The file was changed or damaged and cannot be loaded. Upload the file as it was downloaded.",
    "sf.err.format": "This is not a KVI session file. Upload a file from 'Download session file'.",
    "sf.err.read": "The file cannot be read. Check that it is a session file (.json) downloaded from KVI.",
    "changelog.upcoming": " · {v} upcoming",
    "judge.unit_mn": " (KRW mn)",
    "judge.memo_rec": "Note (recorded)",
    "judge.reason_rec": "Reason for the change (recorded)",
    "doc.terms": "Terms",
    "doc.terms.term": "Term",
    "doc.terms.def": "Meaning",
    "basis.fs": "Financials: {fs}",
    "basis.p.h1": "{y} H1 (LTM)",
    "basis.p.q1": "{y} Q1 (LTM)",
    "basis.p.q3": "{y} Q3 (LTM)",
    "basis.p.fy": "FY{y}",
    "basis.line": "Valuation date {d}",
    "snap.changed": "The data changed — check again before confirming ({w})",
    "basis.tip": "Financials come from DART periodic reports ({fs}). Prices are as of {px} and rates as of {rate} (Bank of Korea ECOS). Automatic updates are in the works.",
    "basis.tip_public": "Financials come from DART periodic reports ({fs}). Prices are your input (date {px}); rates are as of {rate} (Bank of Korea ECOS). Automatic updates are in the works.",
}

# English of each Korean glossary tooltip text (term tooltips of the tables' first column)
TIP_EN = {
    "가운데 값(n개를 정렬했을 때 가운데)": "The middle value (of n values in order)",
    "합계 ÷ 개수": "Sum ÷ count",
    "아래에서 25% 위치 값": "The value at 25% from the bottom",
    "아래에서 75% 위치 값": "The value at 75% from the bottom",
    "1~3사분위(가운데 50% 범위)": "Q1 to Q3 (the middle 50% range)",
    "표본 수(건수·회사 수)": "Sample size (deals or companies)",
    "세후영업이익 — EBIT × (1 − 법인세율)": "Net operating profit after tax — EBIT × (1 − tax rate)",
    "감가상각비 — 유형자산 감가상각비 + 무형자산상각비": "Depreciation and amortisation — depreciation of PP&E + amortisation of intangibles",
    "자본적지출 — 유형 · 무형 · 사용권자산 취득": "Capital expenditure — additions to PP&E, intangibles and right-of-use assets",
    "무위험이자율 — 국고채 금리(기본 5년, 선택 10년)": "Risk-free rate — Korean treasury yield (5-year default, 10-year option)",
    "시장위험프리미엄 — 주식시장 기대수익률 − 무위험이자율": "Market risk premium — expected equity market return − risk-free rate",
    "규모위험프리미엄 — 작은 회사에 더하는 추가 할인율": "Size risk premium — an extra discount rate for small companies",
    "무부채 베타 — 유사회사 주가 베타에서 부채 효과를 뺀 값(사업 위험)": "Unlevered beta — peer equity betas without the effect of debt (business risk)",
    "부채비율 — 부채 ÷ 자기자본 시가": "Debt to equity — debt ÷ market value of equity",
    "자기자본비용 — Rf + βL × MRP + SRP": "Cost of equity — Rf + βL × MRP + SRP",
    "타인자본비용 — 세전 차입 금리": "Cost of debt — pre-tax borrowing rate",
    "신규투자수익률 — 새로 투자한 자본의 수익률(수렴·영구 구간 재투자율 = g ÷ RONIC)": (
        "Return on new invested capital (reinvestment rate of the fade and terminal periods = g ÷ RONIC)"
    ),
    "영구현금흐름 — 추정기간 뒤 현금흐름의 가치(Terminal Value)": "Terminal value — the value of the cash flows after the forecast period",
    "영구성장률 — 추정기간 뒤 현금흐름이 매년 자라는 비율": "Terminal growth rate — the yearly growth of the cash flows after the forecast period",
    "수렴 구간 — 명시 추정 뒤 성장률이 g로 줄어드는 구간": "Fade period — after the explicit forecast, growth moves down to g",
    "연중 할인 — 현금흐름이 기간 중간에 생긴다고 보고 할인": "Mid-year discounting — cash flows assumed in the middle of each period",
    "현재가치 — 미래 금액 × 현가계수": "Present value — future amount × discount factor",
    "영구성장모형 — 영구현금흐름 = 다음 해 잉여현금흐름 ÷ (WACC − g)": "Gordon growth model — TV = next year's FCFF ÷ (WACC − g)",
    "출구 배수법 — 영구현금흐름 = 마지막 해 EBITDA × 유사회사 EV/EBITDA 중앙값": "Exit multiple — TV = last-year EBITDA × peer median EV/EBITDA",
    "주식가치 — 영업가치 − 순차입금 + 비영업자산 − 비지배지분": "Equity value — EV − net debt + non-operating assets − non-controlling interests",
    "주식가치 조정 — 영업가치에서 주식가치로 가는 조정": "Equity bridge — the steps from EV to equity value",
    "경영권 프리미엄 — 경영권 거래가 ÷ 공시 전 20일 VWAP − 1(과거 거래 집계)": (
        "Control premium — control-deal price ÷ 20-day VWAP before the announcement − 1 (aggregate of past deals)"
    ),
    "내재 소수지분 할인 — CP ÷ (1 + CP)": "Implied discount for lack of control — CP ÷ (1 + CP)",
    "거래량가중평균가 — 거래대금 합 ÷ 거래량 합(20거래일)": "Volume-weighted average price — traded value ÷ traded volume (20 trading days)",
    "연평균 성장률 — (끝 값 ÷ 시작 값)^(1/년수) − 1": "Compound annual growth rate — (end ÷ start)^(1/years) − 1",
    "OPM = 영업이익 ÷ 매출": "OPM = operating profit ÷ revenue",
    "EBITDA ÷ 매출": "EBITDA ÷ revenue",
    "ΔNWC = (매출채권 + 재고자산 − 매입채무)의 증가": "ΔNWC = increase in (receivables + inventories − payables)",
    "DSO = 매출채권 ÷ 매출 × 365": "DSO = receivables ÷ revenue × 365",
    "DIO = 재고자산 ÷ 매출원가 × 365": "DIO = inventories ÷ cost of sales × 365",
    "DPO = 매입채무 ÷ 매출원가 × 365": "DPO = payables ÷ cost of sales × 365",
    "Implied: 결과값에서 거꾸로 계산한 값": "Implied: worked back from a result",
    "Multiple": "Multiple",
    "시가총액 ÷ 지배주주 순이익": "Market cap ÷ net income to owners of the parent",
    "시가총액 ÷ 지배주주지분": "Market cap ÷ equity of owners of the parent",
    "영업가치 ÷ EBITDA": "Enterprise value ÷ EBITDA",
    "영업가치 ÷ 매출": "Enterprise value ÷ revenue",
    "영업이익 + 감가상각비 (D&A)": "Operating profit + depreciation and amortisation (D&A)",
    "영업이익": "Operating profit",
    "세후영업이익 + D&A − CAPEX − 순운전자본 증가(수렴 구간: 세후영업이익 − 재투자)": "NOPAT + D&A − CAPEX − increase in NWC (fade period: NOPAT − reinvestment)",
    "비슷한 업종·규모의 비교 회사": "Comparable companies of a similar industry and size",
    "손익계산서 매출액(영업수익)": "Revenue in the income statement (operating revenue)",
    "전년 대비 매출 증가율": "Revenue growth over the previous year",
    "EBIT에 대한 법인세(그 회사 한계세율 하나, 손실이면 0)": "Corporate tax on EBIT (one marginal rate for the company, 0 for a loss)",
    "유형자산 감가상각비 + 무형자산상각비": "Depreciation of PP&E + amortisation of intangibles",
    "유형 · 무형 · 사용권자산 취득": "Additions to PP&E, intangibles and right-of-use assets",
    "ΔNWC = (매출채권 + 재고자산 − 매입채무)의 증가 = 현금 유출": "ΔNWC = increase in (receivables + inventories − payables) = cash outflow",
    "수렴 구간 성장에 필요한 투자 = 세후영업이익 × g ÷ RONIC": "Investment needed for growth in the fade period = NOPAT × g ÷ RONIC",
    "1 ÷ (1 + WACC)^t (연중 할인: t = 기간 중간)": "1 ÷ (1 + WACC)^t (mid-year: t = middle of the period)",
    "잉여현금흐름 × 현가계수": "FCFF × discount factor",
    "손익계산서 영업이익": "Operating profit in the income statement",
    "지배주주 순이익 ÷ 지배주주지분": "Net income to owners of the parent ÷ their equity",
    "(유형 · 무형 · 사용권자산 취득) ÷ 매출": "Additions to PP&E, intangibles and right-of-use assets ÷ revenue",
    "감가상각비 ÷ 매출": "Depreciation and amortisation ÷ revenue",
    "현금성자산 − 차입금(리스 포함)": "Cash and equivalents − borrowings (incl. leases)",
    "총차입금 + 리스부채": "Total borrowings + lease liabilities",
    "20일 VWAP × (1 + 경영권 프리미엄)": "20-day VWAP × (1 + control premium)",
    "영구현금흐름 ÷ 마지막 해 EBITDA(Implied Terminal Multiple)": "Terminal value ÷ last-year EBITDA (implied terminal multiple)",
    # KVI2 W1: the TV share had its own Korean tooltip but shared the 「TV」 key (English showed the TV text); own key now
    "영구현금흐름 비중 — 영구현금흐름의 현재가치 ÷ 영업가치": "TV share — PV of the terminal value ÷ EV",
}


def _glossary_keys() -> None:
    """The 'gl.*' keys from the glossary (KO = the glossary's own tooltip, EN = TIP_EN of it)."""
    from app.wb import glossary as G

    for key, ko in G.tip_keys().items():
        KO[key] = ko
        EN[key] = TIP_EN.get(ko, ko)


_glossary_keys()
