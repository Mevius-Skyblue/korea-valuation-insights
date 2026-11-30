"""Engagement fields of the report and the Excel cover (P7-X2b config/p7x2b.yaml display.engagement).

Purpose, premise and evaluator come from the config (report.engagement, written by the workbench at confirmation) or the
pre-registered defaults - the texts used up to P7-X2a, so a config without the fields gives the same outputs. The evaluator
line is shown only when someone typed it.
"""

from __future__ import annotations

EXAMPLE_PRICE_LABEL = "예시 입력 시세(실제 종가 아님) — 결과는 가정 하의 추정 내재가치 예시"  # config/p7d.yaml example_prices


def example_label(cfg: dict) -> str | None:
    """P7-D: the label of the Excel cover and the report's first page when the public-mode prices are the screen's round
    example values (public_mode.user.example), else None."""
    return EXAMPLE_PRICE_LABEL if (((cfg or {}).get("public_mode") or {}).get("user") or {}).get("example") else None


PRICE_WAIT_SRC = "미입력(예시 값 — 실제 종가 아님)"  # config/p7u5.yaml U5-2 export


def price_source(cfg: dict) -> str | None:
    """P7-U5 U5-2: source text of the target close in the Excel and the report. None = PC (한국거래소 통계정보, unchanged);
    public mode = '사용자 입력 시세', or PRICE_WAIT_SRC while the prices are the screen's example values and the user has
    not typed the target price (public_mode.user.typed)."""
    pm = (cfg or {}).get("public_mode")
    if not pm:
        return None
    u = pm.get("user") or {}
    if u.get("example") and not u.get("typed"):
        return PRICE_WAIT_SRC
    d = price_date(cfg)  # KVI2 R3-9: the typed price's date when the person gave one (label text only)
    return f"사용자 입력 시세(시세 날짜 {d})" if d else "사용자 입력 시세"


def price_date(cfg: dict) -> str | None:
    """KVI2 R3-9 (item 36): the date the person gave for the typed price (public_mode.user.date), or None."""
    return (((cfg or {}).get("public_mode") or {}).get("user") or {}).get("date") or None


def engagement(cfg: dict) -> dict:
    from src.valuation.associates import params

    dft = params()["engagement_defaults"]
    e = ((cfg or {}).get("report") or {}).get("engagement") or {}
    purpose = str(e.get("purpose") or "").strip()
    return {
        "report_purpose": purpose or dft["report_purpose"],
        "excel_purpose": purpose or dft["excel_purpose"],
        "premise": str(e.get("premise") or "").strip() or dft["premise"],
        "evaluator": str(e.get("evaluator") or "").strip() or None,
        "typed": bool(purpose or e.get("premise") or e.get("evaluator")),
    }
