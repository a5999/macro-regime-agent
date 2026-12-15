"""검증 V1(데이터)·V2(계산)·V3(주장). 실패하면 예외 대신 결과 목록을 돌려주고, 발행 단계가 차단한다."""
import re

import numpy as np
import pandas as pd

from .asof import final
from .regime import to_monthly


def v1_cross_source(store, a="K_FX", b="U_KRWUSD", tol=0.01):
    """같은 지표를 두 소스에서 받아 월말 값 대조. 상대오차 tol 초과 달을 돌려준다."""
    x, y = to_monthly(final(store, a)), to_monthly(final(store, b))
    j = pd.concat([x, y], axis=1, join="inner").dropna()
    rel = (j.iloc[:, 0] / j.iloc[:, 1] - 1).abs()
    bad = rel[rel > tol]
    return {"check": f"V1 {a} vs {b}", "months": len(j), "fail": len(bad),
            "max_rel_diff": float(rel.max()) if len(rel) else None, "fail_months": [str(i) for i in bad.index]}


def v1_basic(store, sid):
    s = final(store, sid)
    issues = []
    if s.empty:
        issues.append("자료 없음")
    else:
        if s.index.duplicated().any():
            issues.append("중복 날짜")
        z = (s.diff() - s.diff().mean()) / s.diff().std()
        if (z.abs() > 8).any():
            issues.append(f"이상 변화 {int((z.abs() > 8).sum())}건")
    return {"check": f"V1 {sid}", "fail": len(issues), "issues": issues}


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
    return {"check": "V2 성과 재계산", "fail": sum(d > tol for d in diffs.values()), "diffs": diffs}


NUM = re.compile(r"\{\{\s*([A-Za-z0-9_.:-]+)\s*\}\}")
RAW_NUM = re.compile(r"(?<![\w{.])[-+]?\d+(?:\.\d+)?\s*(?:%|%p|개월|건|배)")


def v3_claims(template: str, facts: dict):
    """템플릿 안 숫자는 모두 {{fact_id}}여야 한다. 손으로 쓴 숫자와 없는 fact_id를 잡는다."""
    missing = [f for f in NUM.findall(template) if f not in facts]
    stripped = NUM.sub("", template)
    raw = RAW_NUM.findall(stripped)
    return {"check": "V3 주장-숫자 대조", "fail": len(missing) + len(raw),
            "missing_fact_ids": missing, "hand_typed_numbers": raw}


REQUIRED = ("국면", "확신도", "행동 시사점", "틀렸다고 볼 조건")


def v3_conclusion_block(text: str):
    head = text[:800]
    missing = [k for k in REQUIRED if k not in head]
    return {"check": "V3 결론 필수 칸", "fail": len(missing), "missing": missing}
