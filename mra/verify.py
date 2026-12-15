"""검증 V1(데이터)·V2(계산)·V3(주장). 실패하면 예외 대신 결과 목록을 돌려주고, 발행 단계가 차단한다."""
import re

import numpy as np
import pandas as pd

from .asof import final
from .regime import to_monthly


def v1_cross_source(store, a="K_FX", b="U_KRWUSD", lag=1, med_tol=0.005, max_tol=0.05, review_tol=0.03):
    """같은 지표를 두 소스에서 받아 날짜별 대조.
    ECOS 매매기준율은 전 영업일 시장평균환율 기준이라 FRED(뉴욕 정오) 값을 lag=1 영업일 밀어 비교한다
    (lag=0 대비 중앙 오차가 절반으로 줄어드는 것을 2026-12-15 확인).
    실패: 중앙 오차 > 0.5% 또는 최대 오차 > 5%. 3% 초과일은 사람 검토 목록."""
    x, y = final(store, a), final(store, b).shift(lag)
    j = pd.concat([x, y], axis=1, join="inner").dropna()
    rel = (j.iloc[:, 0] / j.iloc[:, 1] - 1).abs()
    fail = int(rel.median() > med_tol) + int(rel.max() > max_tol)
    return {"check": f"V1 {a} vs {b} (lag {lag})", "days": len(j), "fail": fail,
            "median_rel_diff": float(rel.median()), "p99_rel_diff": float(rel.quantile(0.99)),
            "max_rel_diff": float(rel.max()), "review_days": [str(i.date()) for i in rel[rel > review_tol].index]}


def v1_basic(store, sid, max_gap_days=12):
    """구조 문제(자료 없음·중복·긴 공백·음수)는 실패, 큰 변화는 사람 검토 목록으로."""
    s = final(store, sid)
    issues, review = [], []
    if s.empty:
        issues.append("자료 없음")
    else:
        if s.index.duplicated().any():
            issues.append("중복 날짜")
        gaps = s.index.to_series().diff().dt.days
        limit = 40 if (gaps.median() > 20) else max_gap_days
        if (gaps > limit).any():
            issues.append(f"공백 {int((gaps > limit).sum())}곳")
        if sid in ("K_KOSPI", "K_CPI", "K_EXP", "U_IP", "K_FX") and (s <= 0).any():
            issues.append("0 이하 값")
        # 가격·지수는 변화율, 금리·스프레드는 변화폭으로 본다(수준이 커지면 변화폭도 커지므로)
        d = s.pct_change() if sid in ("K_KOSPI", "K_FX", "K_CPI", "K_EXP", "U_IP") else s.diff()
        z = (d - d.mean()) / d.std()
        review = [str(i.date()) for i in z[z.abs() > 8].index]
    return {"check": f"V1 {sid}", "fail": len(issues), "issues": issues, "review_dates": review}


def v2_recompute_perf(r: pd.Series, reported: dict, tol=1e-9):
    """pandas로 낸 성과를 순수 파이썬 반복문으로 다시 계산해 대조."""
    vals = [float(v) for v in r.dropna()]
    w, peak, mdd = 1.0, 1.0, 0.0
    for v in vals:
        w *= 1 + v
        peak = max(peak, w)
        mdd = min(mdd, w / peak - 1)
    ann = w ** (12 / len(vals)) - 1
    diffs = {"ann_return": abs(ann - reported["ann_return"]), "mdd": abs(mdd - reported["mdd"])}
    return {"check": "V2 성과 재계산", "fail": int(sum(d > tol for d in diffs.values())), "diffs": diffs}


NUM = re.compile(r"\{\{\s*([A-Za-z0-9_.-]+)(?::[a-z0-9]+)?\s*\}\}")
LABEL = re.compile(r"\{\{\s*label:([a-z_]+)\s*\}\}")
RAW_NUM = re.compile(r"(?<![\w{.])[-+]?\d+(?:\.\d+)?\s*(?:%|%p|개월|건|배)")


def v3_claims(template: str, facts: dict):
    """템플릿 안 숫자는 모두 {{fact_id}}여야 한다. 손으로 쓴 숫자와 없는 fact_id를 잡는다."""
    template = LABEL.sub("", template)
    missing = [f for f in NUM.findall(template) if f not in facts]
    stripped = NUM.sub("", template)
    raw = RAW_NUM.findall(stripped)
    return {"check": "V3 주장-숫자 대조", "fail": len(missing) + len(raw),
            "missing_fact_ids": missing, "hand_typed_numbers": raw}


REQUIRED = ("국면", "확신도", "행동 시사점", "틀렸다고 볼 조건")


def v3_conclusion_block(text: str):
    head = text[:1500]
    missing = [k for k in REQUIRED if k not in head]
    return {"check": "V3 결론 필수 칸", "fail": len(missing), "missing": missing}
