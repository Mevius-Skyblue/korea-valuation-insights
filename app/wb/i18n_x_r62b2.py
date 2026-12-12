"""KVI2 R6-2b2 screen wording by key (config/r6_2.yaml r6_2b2): the review candidates of a target with too few peers -
the picker mark, the candidate lines under the peer table and the public-mode note. Korean (KO) and English (EN) with the
same keys; merged last into app/wb/i18n_ko.py / i18n_en.py."""

KO: dict[str, str] = {
    "peer.cand_tag": "{name} · 후보",
    "rel.cand.head": "검토 후보(미포함) {n}곳",
    "rel.cand.tip": "유사회사가 3곳 미만이라 규칙이 찾은 검토 후보입니다. 기본값에는 들어가지 않고, 가정·판단 탭 "
    "「유사회사 직접 지정」에서 고른 후보만 포함됩니다.",
    "rel.cand.in": "포함됨",
    "rel.cand.nodata": "자료 없음 — 고를 수 없음",
    "rel.cand.public": "공개판에서는 후보를 고를 수 없습니다(후보 회사의 시세 값이 공개판에 없음). PC판에서 고릅니다.",
    "rel.cand.rule.a1": "주력 자회사 업종",
    "rel.cand.rule.a2": "같은 업종 적자",
    "rel.cand.rule.a3": "조건 하나로 빠짐",
}

EN: dict[str, str] = {
    "peer.cand_tag": "{name} · candidate",
    "rel.cand.head": "Review candidates (not included), {n}",
    "rel.cand.tip": "Too few peers, so the rule lists review candidates. They are not in the default value; only those "
    "picked under “Peers picked by hand” on the Assumptions tab are included.",
    "rel.cand.in": "Included",
    "rel.cand.nodata": "No data — cannot be picked",
    "rel.cand.public": "Candidates cannot be picked in the public version (no market data for them). Pick them in the PC version.",
    "rel.cand.rule.a1": "Main subsidiary's industry",
    "rel.cand.rule.a2": "Loss-making, same industry",
    "rel.cand.rule.a3": "Dropped by one condition",
}
