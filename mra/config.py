"""지표 정의. 규칙 문서 rules/사전등록_규칙.md 2장과 1:1로 대응한다."""
from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True)
class Series:
    sid: str                 # 내부 ID (규칙 문서 표의 ID)
    source: str              # "ecos" | "fred"
    code: str                # ECOS 통계표 코드 또는 FRED series id
    freq: str                # "M" 월, "D" 일
    item: Optional[str] = None   # ECOS 항목 코드
    vintage: bool = False        # True면 ALFRED 빈티지로 시점 재현
    pub_lag_months: int = 0      # 빈티지가 없을 때 적용할 발표 시차(개월)
    role: str = "core"           # core | aux | scoring | verify


# ECOS 통계코드: 2026-12-15 ECOS 통계표·항목 검색으로 확정
SERIES = [
    Series("K_CPI", "ecos", "901Y009", "M", item="0", pub_lag_months=1),
    Series("K_EXP", "ecos", "901Y118", "M", item="T002", pub_lag_months=1),
    Series("K_CLI", "ecos", "901Y067", "M", item="I16E", pub_lag_months=2, role="aux"),
    Series("K_GB3", "ecos", "817Y002", "D", item="010200000", role="scoring"),
    Series("K_GB10", "ecos", "817Y002", "D", item="010210000", role="aux"),
    Series("K_CD", "ecos", "817Y002", "D", item="010502000", role="scoring"),
    Series("K_FX", "ecos", "731Y001", "D", item="0000001"),
    Series("K_KOSPI", "ecos", "802Y001", "D", item="0001000", role="scoring"),
    Series("U_IP", "fred", "INDPRO", "M", vintage=True),
    Series("U_CPI", "fred", "CPIAUCSL", "M", vintage=True, role="aux"),
    Series("U_CREDIT", "fred", "BAA10Y", "D"),
    Series("U_CURVE", "fred", "T10Y3M", "D", role="aux"),
    # V1 소스 간 대조용: 원/달러를 FRED에서도 받는다
    Series("U_KRWUSD", "fred", "DEXKOUS", "D", role="verify"),
]

BY_ID = {s.sid: s for s in SERIES}

DESIGN = ("2005-01", "2015-12")
HOLDOUT = ("2016-01", "2026-11")

# 6장 '바꿀 수 있는 값' (설계 구간에서만, 변경 시 rules/변경이력.md에 기록)
PARAMS = {
    "window": 3,            # 방향 판단 창(개월)
    "credit_pct": 0.80,     # Baa 스프레드 경보 분위
    "credit_lookback": 36,  # 분위 계산 창(개월)
    "fx_jump": 0.05,        # 원/달러 3개월 상승률 경보
    "alloc": {              # 주식, 채권, 현금
        "회복": (0.8, 0.2, 0.0),
        "확장": (0.6, 0.2, 0.2),
        "스태그": (0.2, 0.3, 0.5),
        "둔화": (0.3, 0.7, 0.0),
    },
    "stress_cut": 0.20,
    "split_average": True,  # v0.2 추가: 한·미 성장 신호가 엇갈리면 두 국면 배분 평균
    "tcost": 0.001,
    "bond_duration": 2.8,
}
