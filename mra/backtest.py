"""의사 실시간 백테스트와 채점 (규칙 문서 4·5장)."""
import math

import numpy as np
import pandas as pd

from .asof import as_of, final, final_as_of
from .config import PARAMS
from .regime import decide, to_monthly


def month_ends(start, end):
    return pd.period_range(start, end, freq="M")


def asset_returns(store, p=PARAMS) -> pd.DataFrame:
    """월간 수익률: 주식(KOSPI 가격), 채권(국고채3년 근사), 현금(CD91). 인덱스=수익이 발생한 달."""
    kospi = to_monthly(final(store, "K_KOSPI"))
    gb3 = to_monthly(final(store, "K_GB3")) / 100.0
    cd = to_monthly(final(store, "K_CD")) / 100.0
    eq = kospi.pct_change()
    bd = gb3.shift(1) / 12.0 - p["bond_duration"] * (gb3 - gb3.shift(1))
    cs = cd.shift(1) / 12.0
    out = pd.DataFrame({"eq": eq, "bd": bd, "cs": cs}).dropna()
    # 아직 끝나지 않은 달(자료 마지막 날이 그 달 마지막 영업일 전)은 수익 계산에서 뺀다
    last_day = final(store, "K_KOSPI").index.max()
    if last_day < (last_day + pd.offsets.BMonthEnd(0)) and last_day.to_period("M") in out.index:
        out = out.drop(last_day.to_period("M"))
    return out


def run(store, start, end, mode="vintage", p=PARAMS):
    """mode='vintage': 시점 재현, mode='final': 최종치(누수 측정용)."""
    calls = []
    for per in month_ends(start, end):
        T = per.to_timestamp(how="end").normalize()
        if mode == "vintage":
            get = lambda sid: as_of(store, sid, T)
        else:
            get = lambda sid: final_as_of(store, sid, T)
        c = decide(T, get("K_EXP"), get("U_IP"), get("K_CPI"), get("U_CREDIT"), get("K_FX"), p)
        calls.append(c)
    return calls


def simulate(calls, rets: pd.DataFrame, p=PARAMS) -> pd.DataFrame:
    """T월 말에 정한 비중으로 T+1월 수익을 받는다."""
    rows, prev_w = [], np.array([0.0, 0.0, 0.0])
    for c in calls:
        nxt = pd.Period(c.T, freq="M") + 1
        if nxt not in rets.index:
            continue
        w = np.array(c.weights)
        r = rets.loc[nxt, ["eq", "bd", "cs"]].to_numpy()
        cost = p["tcost"] * np.abs(w - prev_w).sum()
        rows.append({"month": nxt, "regime": c.regime, "strat": float(w @ r) - cost,
                     "w_eq": w[0], "w_bd": w[1], "w_cs": w[2], "r_cs": r[2],
                     "b6040": 0.6 * r[0] + 0.4 * r[1], "eq": r[0], "bd": r[1]})
        prev_w = w
    return pd.DataFrame(rows).set_index("month")


def perf(r: pd.Series) -> dict:
    r = r.dropna()
    n = len(r)
    if n == 0:
        return {}
    wealth = (1 + r).cumprod()
    ann = wealth.iloc[-1] ** (12 / n) - 1
    vol = r.std(ddof=1) * math.sqrt(12)
    mdd = (wealth / wealth.cummax() - 1).min()
    return {"months": n, "ann_return": ann, "ann_vol": vol,
            "sharpe": (r.mean() * 12) / vol if vol > 0 else float("nan"), "mdd": mdd}


def binom_p_greater(k, n, p0):
    """P(X >= k), X~Bin(n, p0). 단측 검정 (scipy 없이)."""
    return sum(math.comb(n, i) * p0 ** i * (1 - p0) ** (n - i) for i in range(k, n + 1))


def hit_rate(calls, rets: pd.DataFrame, horizon=3) -> dict:
    """회복·확장 → 다음 h개월 주식>채권, 스태그·둔화 → 주식<채권."""
    hits = n = base = 0
    for c in calls:
        start = pd.Period(c.T, freq="M") + 1
        idx = [start + i for i in range(horizon)]
        if not all(i in rets.index for i in idx):
            continue
        sub = rets.loc[idx]
        eq_win = (1 + sub["eq"]).prod() > (1 + sub["bd"]).prod()
        pred = c.regime in ("회복", "확장")
        hits += int(pred == eq_win)
        base += int(eq_win)
        n += 1
    if n == 0:
        return {"n": 0}
    base_rate = max(base / n, 1 - base / n)   # 항상 다수 쪽만 찍었을 때
    return {"n": n, "hits": hits, "hit_rate": hits / n, "base_rate": base_rate,
            "p_value": binom_p_greater(hits, n, base_rate)}


def static_mix(sim: pd.DataFrame) -> pd.Series:
    """전략의 '평균 비중'을 매달 고정해 들고 간 기준선. 전략이 이를 이기지 못하면
    성과는 국면 판단(타이밍)이 아니라 자산 구성 덕분이다."""
    we, wb, wc = sim["w_eq"].mean(), sim["w_bd"].mean(), sim["w_cs"].mean()
    return we * sim["eq"] + wb * sim["bd"] + wc * sim["r_cs"]


def regime_spread(sim: pd.DataFrame) -> dict:
    """성장↑ 국면(회복·확장)과 성장↓ 국면(스태그·둔화)의 다음 달 '주식−채권' 수익 차이.
    Welch t 통계량, p값은 정규근사(양측)."""
    ex = sim["eq"] - sim["bd"]
    up = ex[sim["regime"].isin(["회복", "확장"])]
    dn = ex[sim["regime"].isin(["스태그", "둔화"])]
    diff = up.mean() - dn.mean()
    se = math.sqrt(up.var(ddof=1) / len(up) + dn.var(ddof=1) / len(dn))
    t = diff / se
    p = math.erfc(abs(t) / math.sqrt(2))
    return {"up_mean": up.mean(), "down_mean": dn.mean(), "diff": diff, "t": t, "p": p,
            "n_up": len(up), "n_down": len(dn)}


def stress_effect(calls, sim: pd.DataFrame) -> dict:
    """경보가 켜진 달 다음 달의 '주식−채권' 평균. 양수면 경보가 반등기에 주식을 줄였다는 뜻."""
    flag = pd.Series({pd.Period(c.T, freq="M") + 1: c.stress for c in calls}).reindex(sim.index).fillna(False).astype(bool)
    ex = sim["eq"] - sim["bd"]
    return {"n_stress": int(flag.sum()), "ex_stress": ex[flag].mean(), "ex_calm": ex[~flag].mean()}
