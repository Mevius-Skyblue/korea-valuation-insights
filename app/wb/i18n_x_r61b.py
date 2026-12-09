"""KVI2 R6-1b screen wording by key (config/r6_1.yaml r6_1b): the peer record after the peer-rule change - one count
wording (src/report/wording.peer_words), companies left out as affiliates, 「Peer 부족」. Korean (KO) and English (EN)
with the same keys; merged last into app/wb/i18n_ko.py / i18n_en.py, so a key here replaces the older text."""

KO: dict[str, str] = {
    "hold.p.chosen": "베타와 EV/EBITDA를 모두 쓰는 {n}곳: {names}",
    "hold.p.chosen0": "베타와 EV/EBITDA를 모두 쓸 수 있는 유사회사가 없습니다.",  # KVI2 W2b (review A3)
    "hold.p.drop_affiliate": "계열 · 지분 관계로 빠진 회사: {names}",
    "hold.p.unchecked_affiliate": "계열 관계를 확인하지 못한 회사(빼지 않음): {names}",
    "hold.p.short": "유사회사 부족 — 업종 앞 2자리까지 넓혀도 통과 {n}곳입니다. 가정·판단 탭에서 유사회사를 직접 지정합니다.",
    "hold.p.tip": "업종 코드 자릿수(앞 2자리까지)와 시가총액 폭을 단계마다 넓혀 유사회사를 찾은 기록입니다(마지막 줄이 쓴 단계).",
    "rel.step": "선정 기록: {s}",
    # item 9: the latest check card on the validation page (the older scorecard keeps its date)
    "doc.valid.sub_latest": "최신 확인 · {date} · 처음 보는 상장사 {n}곳",
    "doc.valid.latest_title": "최신 확인 — {date} · 유사회사 규칙 바꾼 뒤",
    "doc.valid.old_title": "점수표 — {date} 측정",
    "doc.valid.l5": "최신 확인({date}, 유사회사 규칙 바꾼 뒤): {m}개 지표 중 통과 {a}, 자동 초안 {g}/{d}곳",
    "doc.valid.l2_dated": "외부평가의견서 값 재현({date} 확인): {n}건 중 {a}건(차이 중앙값 {d})",
}

EN: dict[str, str] = {
    "hold.p.chosen": "Used with both beta and EV/EBITDA, {n}: {names}",
    "hold.p.chosen0": "No peer has both beta and EV/EBITDA.",  # KVI2 W2b: the Korean screen only (English unchanged)
    "hold.p.drop_affiliate": "Left out as affiliates (shareholding): {names}",
    "hold.p.unchecked_affiliate": "Affiliation not checked (kept): {names}",
    "hold.p.short": "Too few peers — {n} passed even at the first 2 industry digits. Pick peers on the Assumptions tab.",
    "hold.p.tip": "How peers were found: industry digits (down to 2) and the market-cap band widened step by step (last row = used).",
    "rel.step": "Selection: {s}",
    "doc.valid.sub_latest": "Latest check · {date} · {n} listed companies not seen before",
    "doc.valid.latest_title": "Latest check — {date} · after the peer rule change",
    "doc.valid.old_title": "Scorecard — measured {date}",
    "doc.valid.l5": "Latest check ({date}, after the peer rule change): {a} of {m} metrics passed, drafts for {g} of {d} companies",
    "doc.valid.l2_dated": "Fairness-opinion values reproduced ({date} check): {a} of {n} (median gap {d})",
}
