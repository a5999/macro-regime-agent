"""시점 재현: 판단일 T에 '실제로 알 수 있었던' 값만 돌려준다.

- vintage=True (ALFRED): realtime_start <= T <= realtime_end 인 줄만 사용
- vintage=False, 월 지표: 관측월 <= (T의 월 - pub_lag_months)
- 일 지표(시장가격): 관측일 <= T
"""
import pandas as pd

from .config import BY_ID


def as_of(store, sid, T) -> pd.Series:
    s = BY_ID[sid]
    T = pd.Timestamp(T)
    rows = store.observations(sid)
    df = pd.DataFrame(rows, columns=["date", "value", "rs", "re"])
    if df.empty:
        return pd.Series(dtype=float)
    df["date"] = pd.to_datetime(df["date"])
    if s.vintage:
        t = T.strftime("%Y-%m-%d")
        df = df[(df["rs"] <= t) & (df["re"] >= t)]
        # 같은 관측일에 겹치는 빈티지가 있으면 가장 늦게 시작한 것(그 시점 최신)
        df = df.sort_values("rs").groupby("date", as_index=False).last()
    if s.freq == "M":
        cutoff = (T.to_period("M") - s.pub_lag_months).to_timestamp()
        if not s.vintage:
            df = df[df["date"] <= cutoff]
        else:
            df = df[df["date"] <= T]
    else:
        df = df[df["date"] <= T]
    out = df.set_index("date")["value"].astype(float).sort_index()
    out.name = sid
    return out


def final(store, sid) -> pd.Series:
    """현재 최종치(가장 최근 빈티지). 미래정보 누수 크기 측정용."""
    rows = store.observations(sid)
    df = pd.DataFrame(rows, columns=["date", "value", "rs", "re"])
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("rs").groupby("date").last()
    return df["value"].astype(float).sort_index().rename(sid)


def final_as_of(store, sid, T) -> pd.Series:
    """최종치를 쓰되 발표 시점은 같게 맞춘다(수정 효과만 분리).
    빈티지 월 지표는 1개월 시차(미국 산업생산·CPI는 다음 달 중순 발표)로 본다."""
    s = BY_ID[sid]
    T = pd.Timestamp(T)
    out = final(store, sid)
    if s.freq == "M":
        lag = s.pub_lag_months if not s.vintage else 1
        cutoff = (T.to_period("M") - lag).to_timestamp()
        return out[out.index <= cutoff]
    return out[out.index <= T]
