"""알려진 한계 - the current limits only, grouped (KVI2 R3-6 2-2, config/r3_6.yaml item2.known_limits; style docs/style_guide.md).

One source for the screen page (app/wb/pages/ref.py _limits) and KNOWN_ISSUES.md of the public bundle
(scripts/public_docs.known_issues_md). Each item: what does not work -> what it does to the result -> what to do about it.
The fixed items of the old list (K1 · K2 · K5 · K6 · K11 · K16 in app/data/validation.json, which is not edited) moved to
CHANGELOG.md (section 「고친 항목」) and stay in the full table on 검증 결과; MOVED_FIXED names them (tests/test_r3_6.py).
`ref` = the id of the old list when the item continues one (K3 · K4 · K7 · K8 · K9 · K10 · K13 · K14 · K15), for the reader
of the code only - the screen does not show ids.

PLAIN is the display wording of developer words in the published validation texts (app/data/validation.json stays byte
for byte; the 검증 결과 page shows these words in plain Korean, meaning and numbers unchanged).
"""

from __future__ import annotations

LEAD = (
    "지금 남아 있는 한계와 그것이 결과에 주는 영향, 대응 방법을 정리했습니다. "
    "회사 이름이 나오는 사례는 이 도구의 판정 문제이며 그 회사에 대한 의견이 아닙니다. "
    "고친 항목은 업데이트 내역과 검증 결과에 있습니다."
)
COLS = ("무엇이 안 되나", "결과에 주는 영향", "대응")
GROUPS: list[tuple[str, list[dict]]] = [
    (
        "데이터",
        [
            {
                "title": "기준일이 고정돼 있습니다",
                "what": "모든 값은 2026-09-30 기준이고, 재무는 2026년 상반기까지의 실적입니다. 자동 갱신 기능은 준비 중입니다.",
                "effect": "기준일 뒤에 나온 공시와 주가 변화는 계산에 들어가지 않습니다.",
                "action": "PC판에서는 공시·이벤트 탭에서 기준일 뒤의 공시를 불러와 확인합니다. 공개판은 아직 불러오지 않으므로, 중요한 변화는 DART에서 확인해 가정·판단에서 직접 반영합니다.",
            },
            {
                "ref": "K8",
                "title": "반기 기준만 지원합니다",
                "what": "계산 엔진과 엑셀 모델은 반기 LTM(직전 사업연도 + 올해 반기 − 작년 반기) 구조만 계산합니다.",
                "effect": "분기·연간 기준일로는 평가할 수 없습니다.",
                "action": "기준일은 설정에서만 읽고, 다른 구조는 실행하지 않습니다. 분기·연간 기준일은 다음 기능으로 준비하고 있습니다.",
            },
            {
                "title": "주가는 직접 입력해야 합니다",
                "what": "한국거래소 시세는 약관상 공개 화면에 보여 줄 수 없습니다. Peer별 시가총액·배수도 숨기고 사분위·중앙값만 보여 줍니다.",
                "effect": "주가를 넣기 전에는 시장가 비교, 주가선, 블록 주당가가 나오지 않습니다. DCF·상대가치 주당가치는 주가와 무관합니다.",
                "action": "확인한 종가와 20일 VWAP을 「주가 입력」에 넣습니다. 넣지 않으면 둥근 예시 값으로 계산하고 그 사실을 화면과 파일에 표시합니다.",
            },
            {
                "ref": "K13",
                "title": "보고서 기준일 직전에 상장한 회사가 '비상장'으로 남을 수 있습니다",
                "what": "사업보고서 출자 표가 기준일보다 먼저 상장한 회사를 '비상장'으로 적으면 그대로 따릅니다(동화약품 → 오가노이드사이언스).",
                "effect": "그 지분이 시가 대신 장부가로 들어갑니다.",
                "action": "판정과 근거(표 표시·상장일)가 초안 기록에 남습니다. 자동으로 고치지는 못하므로 지분 목록을 직접 확인합니다.",
            },
            {
                "ref": "K14",
                "title": "보유 수량과 지분율이 맞지 않으면 보류합니다",
                "what": "상장 종속회사 보유 수량 ÷ (지분율 × 상장주식수)가 1에서 벗어나고 주식 수 변동 공시가 없으면 원인을 자동으로 찾지 못합니다(KT·두산에너빌리티, 0.88·1.10).",
                "effect": "자동 결과가 보류됩니다. 틀린 숫자를 내지는 않습니다.",
                "action": "1순위 판단 「보유 수량 확인」에서 우선주·수량 기준 차이를 확인한 뒤 확정합니다.",
            },
        ],
    ),
    (
        "평가 범위",
        [
            {
                "title": "금융업 등은 자동 평가하지 않습니다",
                "what": "금융업(은행·보험·증권)과 금융회사형 재무구조, 매출 100억원 미만, 12월 결산이 아닌 회사는 범위 밖입니다. DDM은 계산하지 않습니다.",
                "effect": "숫자 대신 범위 밖인 이유와 맞는 평가 방법을 보여 줍니다.",
                "action": "범위 밖 안내에 적힌 방법(예: 배당할인·자산가치)으로 따로 평가합니다.",
            },
            {
                "title": "공개판은 190곳만 담습니다",
                "what": "공개판에는 개발·검증에 이미 쓴 회사 190곳만 있습니다.",
                "effect": "목록에 없는 회사는 공개판에서 열 수 없습니다.",
                "action": "새 회사의 초안은 PC 모드(공시 수집·DB)에서 만듭니다.",
            },
            {
                "title": "「자동 결과 보류」는 평가 불가라는 뜻입니다",
                "what": "주식가치 0 이하, 영구가치 비중 85% 초과, Peer 중앙값·시장가와 3배 이상 차이, 핵심 지표 결측이면 대표값 대신 보류와 사유를 보여 줍니다.",
                "effect": "보류된 회사에는 대표 주당가치가 없습니다. 초안과 원인 분해는 그대로 볼 수 있습니다.",
                "action": "1순위 판단부터 확인하고 고친 뒤 확정하면 그 값이 대표값이 됩니다. 자세한 예는 이용 안내에 있습니다.",
            },
            {
                "ref": "K15",
                "title": "사모펀드·투자조합형 종속회사가 있으면 보수적으로 보류합니다",
                "what": "외부 출자 몫을 부채로 두는 펀드·조합형 종속회사가 있으면 비지배지분이 0에 가까워도 정상일 수 있는데, 비지배지분 구조 점검이 보류합니다(AJ네트웍스·코메론).",
                "effect": "자동 결과가 보류됩니다. 틀린 숫자를 내지는 않습니다.",
                "action": "1순위 판단 「비지배지분 확인」에서 종속회사 구조를 확인한 뒤 확정합니다.",
            },
        ],
    ),
    (
        "평가 방법",
        [
            {
                "ref": "K9",
                "title": "지주회사 할인은 기본 0%입니다",
                "what": "상장 종속회사·관계기업 지분은 시가 × (1 − 할인)으로 더하고, 할인 기본값은 0%입니다.",
                "effect": "지주회사 할인을 반영하는 관행보다 주당가치가 높게 나올 수 있습니다.",
                "action": "판단 후보와 30%·50% 민감도를 보고 사람이 정합니다.",
            },
            {
                "ref": "K3",
                "title": "판단 목록 상위 5개 밖에도 영향이 남습니다",
                "what": "판단 항목이 많아 상위 5개가 전체 주당 영향의 77.0%를 차지합니다(기준 80%).",
                "effect": "상위 5개만 보면 나머지 항목의 영향을 놓칠 수 있습니다.",
                "action": "가정·판단 탭에 전체 목록이 영향 순으로 있습니다. 할인율 구성요소를 한 묶음으로 보면 83.7%입니다.",
            },
            {
                "title": "방법별 가중 평균과 비경상 손익 정상화는 계산하지 않습니다",
                "what": "여러 평가방법을 가중해 하나의 주당가치를 만들지 않고, 일회성 손익을 자동으로 걸러 내지 않습니다.",
                "effect": "평가방법별 주당가치를 나란히 보여 줄 뿐 종합 값은 없습니다.",
                "action": "평가방법 선택 근거와 정상화 판단은 보고서의 사람 작성 칸에 적습니다.",
            },
        ],
    ),
    (
        "운영·보안",
        [
            {
                "ref": "K10",
                "title": "로그인·권한·백업이 없습니다",
                "what": "공개판은 가입 없이 쓰는 예시 배포라 로그인, 권한, 접근 기록, 백업이 없습니다.",
                "effect": "작업은 이 브라우저의 임시 공간에만 있고, 새로 고치거나 6시간 동안 쓰지 않으면 지워집니다.",
                "action": "세션 관리에서 세션 파일을 내려받아 두면 나중에 불러와 이어서 작업할 수 있습니다.",
            },
            {
                "ref": "K7",
                "title": "확정에 시간이 걸릴 수 있습니다",
                "what": "확정하면 엑셀 모델, 대조, 보고서 초안을 차례로 만듭니다. 개발 PC 기준 엑셀까지 중앙값 19.1초이고, 공개 서버에서는 1~2분 걸릴 수 있습니다.",
                "effect": "그동안 내려받기 단추가 늦게 나타납니다.",
                "action": "엑셀 모델은 준비되는 대로 먼저 받을 수 있습니다. 서버의 동시 확정은 3건까지이고 나머지는 차례를 기다립니다.",
            },
            {
                "title": "공유 링크 미리보기를 바꿀 수 없습니다",
                "what": "앱을 올린 Streamlit Community Cloud는 링크 미리보기(제목·설명·그림 메타 태그)를 앱이 정할 수 없습니다.",
                "effect": "메신저나 SNS에 링크를 붙이면 Streamlit 기본 미리보기가 나옵니다.",
                "action": "링크를 공유할 때 한 줄 설명을 함께 적어 주세요.",
            },
            {
                "title": "서버가 잠들어 있으면 깨우는 화면이 먼저 나옵니다",
                "what": "한동안 접속이 없으면 서버가 잠들고, 다음 방문 때 Streamlit의 깨우기 화면이 대문보다 먼저 나옵니다.",
                "effect": "첫 화면까지 몇십 초가 더 걸릴 수 있습니다.",
                "action": "깨우기 단추를 누르고 잠시 기다리면 대문이 열립니다.",
            },
        ],
    ),
]
MOVED_FIXED = ("K1", "K2", "K5", "K6", "K11", "K16")  # fixed items: CHANGELOG.md 「고친 항목」 + the 검증 결과 table

# developer words in the published validation texts -> the words the screen shows (meaning and numbers unchanged)
PLAIN = [
    ("최종 재확인 홀드아웃", "마지막 홀드아웃 시험"),
    ("최종 재확인", "마지막 홀드아웃 시험"),
    ("(가드 a)", "(지주회사 구조 점검)"),
    ("(가드 b)", "(비지배지분 구조 점검)"),
    ("가드 b의", "비지배지분 구조 점검의"),
    ("가드 b에서", "비지배지분 구조 점검에서"),
    ("부동소수 잡음만으로", "계산상 아주 작은 오차만으로"),
    ("FCF_N+1", "다음 해 현금흐름"),
    ("FCF_N", "마지막 해 현금흐름"),
    ("대리 지표", "간접 지표"),
]


def plain(text: str) -> str:
    for a, b in PLAIN:
        text = text.replace(a, b)
    return text


README_PICK = (  # the README's short list (title + what: the facts, e.g. the cited 19.1초 of the confirm time)
    "기준일이 고정돼 있습니다",
    "주가는 직접 입력해야 합니다",
    "금융업 등은 자동 평가하지 않습니다",
    "「자동 결과 보류」는 평가 불가라는 뜻입니다",
    "확정에 시간이 걸릴 수 있습니다",
    "로그인·권한·백업이 없습니다",
)


def readme_items() -> list[dict]:
    by = {x["title"]: x for x in items()}
    return [by[t] for t in README_PICK]


def items() -> list[dict]:
    return [x for _, xs in GROUPS for x in xs]
