import math

import pandas as pd

from conftest import synth_store
from mra.asof import as_of
from mra.backtest import asset_returns, binom_p_greater, hit_rate, perf, run, simulate
from mra.factstore import FactStore
from mra.regime import decide
from mra.verify import v1_cross_source, v2_recompute_perf, v3_claims, v3_conclusion_block


def test_vintage_never_uses_future_release(store):
    T = pd.Timestamp("2010-06-30")
    s = as_of(store, "U_IP", T)
    rows = store.observations("U_IP")
    # T 이후에 공개된 빈티지 값은 하나도 없어야 한다
    later = {(d, v) for d, v, rs, re in rows if rs > "2010-06-30"}
    assert not any((d.strftime("%Y-%m-%d"), v) in later for d, v in s.items())
    # 2010-05 값은 6/15에 처음 발표 → 6/30엔 첫 발표치만 있어야 함
    assert pd.Timestamp("2010-05-01") in s.index
    assert pd.Timestamp("2010-06-01") not in s.index


def test_publication_lag_for_ecos_monthly(store):
    s = as_of(store, "K_CPI", "2012-03-30")  # 시차 1개월 → 2월까지
    assert s.index.max() == pd.Timestamp("2012-02-01")


def test_decision_unchanged_when_future_data_changes():
    """핵심 누수 테스트: T 이후 자료를 크게 바꿔도 T의 판단은 같아야 한다."""
    a = synth_store(seed=1)
    b = synth_store(seed=1, bump_after="2015-12-31")
    ca = run(a, "2008-01", "2015-11")
    cb = run(b, "2008-01", "2015-11")
    assert [c.to_dict() for c in ca] == [c.to_dict() for c in cb]


def test_regime_table():
    idx = pd.period_range("2000-01", "2003-12", freq="M").to_timestamp()
    t = pd.Series(range(len(idx)), index=idx, dtype=float)
    up = (0.0005 * t ** 2).map(math.exp)      # 성장률이 계속 높아짐 → YoY 상승
    down = (-0.0005 * t ** 2).map(math.exp)   # 성장률이 계속 낮아짐 → YoY 하락
    flat = pd.Series(1.0, index=pd.bdate_range("2000-01-01", "2003-12-31"))
    c = decide("2003-12-31", up, up, down, flat, flat)
    assert (c.g_k, c.g_u, c.regime, c.confidence) == (1, 1, "회복", "상")
    assert abs(sum(c.weights) - 1) < 1e-9


def test_weights_sum_and_stress_cut(store):
    for c in run(store, "2006-01", "2007-12"):
        assert abs(sum(c.weights) - 1) < 1e-9
        assert min(c.weights) >= 0


def test_perf_matches_independent_recompute(store):
    calls = run(store, "2005-01", "2010-12")
    sim = simulate(calls, asset_returns(store))
    p = perf(sim["strat"])
    assert v2_recompute_perf(sim["strat"], p)["fail"] == 0
    h = hit_rate(calls, asset_returns(store))
    assert 0 <= h["hit_rate"] <= 1 and 0 < h["p_value"] <= 1


def test_cross_source_check_flags_mismatch(store):
    r = v1_cross_source(store, med_tol=0.0001)
    assert r["days"] > 1000 and r["fail"] > 0   # 합성 자료는 서로 달라서 걸려야 정상


def test_binomial():
    assert abs(binom_p_greater(0, 10, 0.5) - 1) < 1e-12
    assert abs(binom_p_greater(10, 10, 0.5) - 0.5 ** 10) < 1e-12


def test_v3_catches_hand_typed_numbers():
    facts = {"hit_rate": 0.6}
    assert v3_claims("적중률 {{hit_rate}}", facts)["fail"] == 0
    assert v3_claims("적중률 61.2%", facts)["fail"] == 1
    assert v3_claims("적중률 {{nope}}", facts)["fail"] == 1


def test_v3_conclusion_block():
    ok = "국면: 회복\n확신도: 중\n행동 시사점: ...\n틀렸다고 볼 조건: ..."
    assert v3_conclusion_block(ok)["fail"] == 0
    assert v3_conclusion_block("요약: 지표가 움직였다")["fail"] == 4


def test_split_signal_averages_weights():
    """v0.2: 한국 성장↑, 미국 성장↓면 회복과 둔화 배분의 평균."""
    idx = pd.period_range("2000-01", "2003-12", freq="M").to_timestamp()
    t = pd.Series(range(len(idx)), index=idx, dtype=float)
    up = (0.0005 * t ** 2).map(math.exp)
    down = (-0.0005 * t ** 2).map(math.exp)
    flat = pd.Series(1.0, index=pd.bdate_range("2000-01-01", "2003-12-31"))
    c = decide("2003-12-31", up, down, down, flat, flat)
    assert (c.g_k, c.g_u, c.regime, c.confidence) == (1, -1, "회복", "하")
    assert c.weights == (0.55, 0.45, 0.0)
