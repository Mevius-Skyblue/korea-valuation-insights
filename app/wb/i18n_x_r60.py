"""KVI2 R6-0 screen wording by key (config/r6_0.yaml): the hold kind 「입력 데이터 이상」 (input-data guards c · d - a
balance-sheet item read as 0, or the balance sheet / first-period FCFF far from the company's own history). Korean (KO)
and English (EN) with the same keys; merged into app/wb/i18n_ko.py / i18n_en.py like the other i18n_x_* modules.
The reason words equal src/workbench/display.REASON (tests/test_r3_10.py compares them)."""

KO: dict[str, str] = {
    # company list 「확인할 것」 (= display.REASON, the summary chips and the first judgement say the same)
    "home.why.bs_item_zero": "재무상태표 항목 확인 필요",
    "home.why.bs_off_history": "재무상태표 · 운전자본이 과거와 크게 다름 — 확인 필요",
    "home.why.debt_unread": "차입금 확인 필요",  # KVI2 R6-2c4a3
    # the headline places (summary key figure, sticky bar, confirm card): no calculated value
    "input.label": "데이터 확인 필요",
    "input.label_long": "데이터 확인 필요(계산값 표시 안 함)",
    "input.tip": "입력 데이터 이상으로 보류했습니다. 재무상태표 항목이 비었거나, 회사 자기 과거와 크게 다르거나, 차입금이 다 읽히지 "
    "않아 계산값이 틀릴 수 있으므로 기준값 자리에는 숫자를 보이지 않습니다. 다음: 1순위 판단 「재무상태표 항목 확인」에서 원문 재무상태표를 확인합니다.",
    "input.na_tip": "입력 데이터 이상 보류 중에는 이 값을 보이지 않습니다. 상세 값은 DCF 탭에 있습니다(틀릴 수 있음).",
    # the band above detail tables and the folded pre-hold values
    "input.band": "입력 데이터 이상 — 아래 숫자는 틀릴 수 있음",
    "input.band_tip": "재무상태표 항목이 비었거나, 과거와 크게 다르거나, 차입금이 다 읽히지 않아 이 화면의 숫자가 틀릴 수 있습니다. 어디가 이상한지 볼 수 있게 "
    "숫자는 그대로 둡니다.",
    "hold.sub_input": "입력 데이터 이상 — 원문 재무상태표를 확인하기 전에는 계산값을 기준값으로 보이지 않습니다",
    "ex.value_input": "입력 데이터 이상으로 계산값을 기준값으로 보이지 않습니다",
    "input.comp_none": "데이터 확인 필요(계산값 표시 안 함) — 원인 분해와 보류 전 계산값은 DCF 탭에서 볼 수 있습니다(틀릴 수 있음).",
    # KVI2 R6-0F: the assumption table's one-step Δ messages (the Korean words as before)
    "at.d.no_auto": "자동값 없음",
    "at.d.oor": "범위 밖",
    "input.go_dcf": "DCF 탭에서 보기 →",  # KVI2 R6-0G (item 7)
    "home.check_full": "{name} · 확인할 것: {x}",  # KVI2 R6-0G (item 6): a click on the cell shows the whole sentence
    # KVI2 R6-0G: the signal light's name in the peer tooltip (the Korean words as the engine writes them)
    "sig.light.green": "초록",
    "sig.light.yellow": "노랑",
    "sig.light.red": "빨강",
    "sig.light.grey": "회색",
}

EN: dict[str, str] = {
    "home.why.bs_item_zero": "Balance-sheet item check needed",
    "home.why.bs_off_history": "Balance sheet / working capital far from history — check needed",
    "home.why.debt_unread": "Borrowings check needed",
    "input.label": "Data check needed",
    "input.label_long": "Data check needed (value not shown)",
    "input.tip": "Held for an input-data anomaly: a balance-sheet item is empty or far from the company's own history, or "
    "some borrowings were not read, so the computed value may be wrong and no number is shown in headline places. Next: check the filed balance sheet in "
    "the first judgement 'Check balance-sheet items'.",
    "input.na_tip": "Not shown while the input-data hold is on. The detailed values are on the DCF tab (they may be wrong).",
    "input.band": "Input data anomaly — the numbers below may be wrong",
    "input.band_tip": "A balance-sheet item is empty or far from history, or some borrowings were not read, so the numbers on "
    "this screen may be wrong. They "
    "are kept so you can see what looks off.",
    "hold.sub_input": "Input data anomaly — the value is not shown as the headline until the filed balance sheet is checked",
    "ex.value_input": "Input data anomaly: the computed value is not shown as the headline",
    "input.comp_none": "Data check needed (value not shown) — the breakdown and pre-hold values are on the DCF tab (they may be wrong).",
    "at.d.no_auto": "no automatic value",
    "at.d.oor": "out of range",
    "input.go_dcf": "See the DCF tab →",
    "home.check_full": "{name} · To check: {x}",
    "sig.light.green": "green",
    "sig.light.yellow": "yellow",
    "sig.light.red": "red",
    "sig.light.grey": "grey",
}
