"""국면 규칙 (규칙 문서 3장). LLM이 아니라 이 코드가 국면을 계산한다."""
from dataclasses import dataclass, asdict

import numpy as np
import pandas as pd

from .config import PARAMS


def to_monthly(s: pd.Series) -> pd.Series:
    """일 지표 → 월말 값, 월 지표 → 월 시작 날짜를 월 단위 Period로."""
    if s.empty:
        return s
    return s.groupby(s.index.to_period("M")).last()


def yoy(m: pd.Series) -> pd.Series:
    """전년동월비(%). 12개월 전 값이 없으면 NaN."""
    prev = m.copy()
    prev.index = prev.index + 12          # PeriodIndex(M): 12개월 뒤로 옮겨 정렬
    prev = prev.reindex(m.index)
    return (m / prev - 1.0) * 100.0


def direction(m: pd.Series, w: int) -> int:
    """w개월 평균이 w개월 전 w개월 평균보다 높으면 +1, 낮으면 -1, 같거나 자료 부족이면 0."""
    m = m.dropna()
    if len(m) < 2 * w:
        return 0
    now, before = m.iloc[-w:].mean(), m.iloc[-2 * w:-w].mean()
    if np.isclose(now, before):
        return 0
    return 1 if now > before else -1


@dataclass
class Call:
    T: str
    regime: str
    confidence: str
    g_k: int
    g_u: int
    infl: int
    stress: bool
    credit_alarm: bool
    fx_alarm: bool
    weights: tuple

    def to_dict(self):
        d = asdict(self)
        d["weights"] = list(self.weights)
        return d


def decide(T, k_exp, u_ip, k_cpi, credit_daily, fx_daily, p=PARAMS) -> Call:
    """모든 입력은 as_of(T)로 이미 잘린 시계열이어야 한다."""
    w = p["window"]
    g_k = direction(yoy(to_monthly(k_exp)), w)
    g_u = direction(yoy(to_monthly(u_ip)), w)
    G = g_k + g_u
    growth_up = G > 0 if G != 0 else g_k > 0
    infl = direction(yoy(to_monthly(k_cpi)), w)
    infl_up = infl > 0

    regime = {(True, False): "회복", (True, True): "확장",
              (False, True): "스태그", (False, False): "둔화"}[(growth_up, infl_up)]

    cm = to_monthly(credit_daily).dropna()
    credit_alarm = False
    if len(cm) > p["credit_lookback"]:
        hist = cm.iloc[-p["credit_lookback"] - 1:-1]
        credit_alarm = bool(cm.iloc[-1] > hist.quantile(p["credit_pct"]))
    fm = to_monthly(fx_daily).dropna()
    fx_alarm = bool(len(fm) > w and fm.iloc[-1] / fm.iloc[-1 - w] - 1 > p["fx_jump"])
    stress = credit_alarm or fx_alarm

    if abs(G) == 2 and not stress:
        conf = "상"
    elif G == 0 or stress:
        conf = "하"
    else:
        conf = "중"

    eq, bd, cs = p["alloc"][regime]
    # v0.2: 한·미 성장 신호가 엇갈리면(+1/-1) 두 후보 국면 배분의 평균을 쓴다.
    # v0.1에서는 동률이면 한국을 따르게 해 미국 신호가 배분에 전혀 쓰이지 않았다(설계 구간 점검에서 발견).
    split = g_k * g_u == -1
    if split and p.get("split_average", True):
        other = {(True, False): "회복", (True, True): "확장",
                 (False, True): "스태그", (False, False): "둔화"}[(not growth_up, infl_up)]
        o = p["alloc"][other]
        eq, bd, cs = (eq + o[0]) / 2, (bd + o[1]) / 2, (cs + o[2]) / 2
    if stress:
        cut = min(p["stress_cut"], eq)
        eq, cs = eq - cut, cs + cut
    return Call(str(pd.Timestamp(T).date()), regime, conf, g_k, g_u, infl, stress,
                credit_alarm, fx_alarm, (round(eq, 4), round(bd, 4), round(cs, 4)))
