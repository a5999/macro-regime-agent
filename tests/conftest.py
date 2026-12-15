import numpy as np
import pandas as pd
import pytest

from mra.factstore import FactStore


def synth_store(seed=0, start="2001-01", end="2026-11", bump_after=None):
    """테스트 전용 합성 자료. 실제 결과로 쓰지 않는다.
    bump_after: 이 날짜 이후 값만 크게 바꿔 미래정보 누수 테스트에 쓴다."""
    rng = np.random.default_rng(seed)
    st = FactStore()
    months = pd.period_range(start, end, freq="M")
    days = pd.bdate_range(months[0].start_time, months[-1].end_time)

    def bump(dates, vals):
        if bump_after is None:
            return vals
        m = np.array([pd.Timestamp(d) > pd.Timestamp(bump_after) for d in dates])
        return np.where(m, vals * 3 + 100, vals)

    def monthly(sid, level, vol):
        d = [p.start_time.strftime("%Y-%m-%d") for p in months]
        v = level * np.exp(np.cumsum(rng.normal(0.002, vol, len(d))))
        st.put_observations(sid, list(zip(d, bump(d, v), [None] * len(d), [None] * len(d))), "synth", b"x")

    def daily(sid, level, vol, mult=True):
        d = [x.strftime("%Y-%m-%d") for x in days]
        steps = rng.normal(0, vol, len(d))
        v = level * np.exp(np.cumsum(steps)) if mult else level + np.cumsum(steps)
        st.put_observations(sid, list(zip(d, bump(d, v), [None] * len(d), [None] * len(d))), "synth", b"x")

    monthly("K_EXP", 100, 0.03)
    monthly("K_CPI", 100, 0.003)
    daily("K_FX", 1100, 0.004)
    daily("U_KRWUSD", 1100, 0.004)
    daily("K_KOSPI", 1000, 0.012)
    daily("K_GB3", 3.0, 0.01, mult=False)
    daily("K_CD", 2.5, 0.005, mult=False)
    daily("U_CREDIT", 2.5, 0.02, mult=False)

    # U_IP: 빈티지 2개. 첫 발표치는 다음 달 15일에 공개, 3개월 뒤 수정치로 교체
    rows = []
    v = 100.0
    for p in months:
        v *= np.exp(rng.normal(0.001, 0.01))
        first_pub = (p + 1).start_time + pd.Timedelta(days=14)
        rev_pub = (p + 4).start_time + pd.Timedelta(days=14)
        d = p.start_time.strftime("%Y-%m-%d")
        first_val = v * (1 + rng.normal(0, 0.005))
        if bump_after is not None and first_pub > pd.Timestamp(bump_after):
            first_val, v_rev = first_val * 3, v * 3
        else:
            v_rev = v
        rows.append((d, first_val, first_pub.strftime("%Y-%m-%d"), (rev_pub - pd.Timedelta(days=1)).strftime("%Y-%m-%d")))
        rows.append((d, v_rev, rev_pub.strftime("%Y-%m-%d"), "9999-12-31"))
    st.put_observations("U_IP", rows, "synth", b"x")
    return st


@pytest.fixture
def store():
    return synth_store()
