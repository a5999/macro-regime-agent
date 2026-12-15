"""사람 확인 관문(HITL 1). 이번 달에 사람이 봐야 할 항목을 모아 outputs/gate_<YYYY-MM>.json에 쓴다.
- stop: 사람이 원자료를 직접 확인해야 하는 것 → exit 2, 예약 실행이 멈추고 준오에게 계속/보류를 묻는다.
- notice: 알아 두면 되는 것 → 멈추지 않고 PR 본문에만 적는다.
기준(2005~2026년 263개월에 적용 시 stop은 26개월 = 9.9%, 2008~10·2020~21·2026년에 몰림. 평상시 연도는 0):
- 3대 지표 변화 크기 |z| >= 3 → stop, 2 <= |z| < 3 → notice
  (z = 최근 3개월 평균과 직전 3개월 평균의 차이를, 과거 같은 차이들의 표준편차로 나눈 값)
- KOSPI·원/달러·신용스프레드·미국 산업생산의 하루 변화가 과거 분포에서 8표준편차를 넘는 날이 판단 월에 있음 → stop
  (금리(CD·국고채)는 금통위 결정일에 계단식으로 움직여 늘 걸리므로 notice)
- 데이터 구조 문제·두 출처 불일치 → stop
- 국면 전환(42%의 달)·확신도 하(50%의 달)는 모델의 정상 출력이라 notice
사용: python scripts/gate.py --T 2026-11-30"""
import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd

from mra import verify
from mra.factstore import FactStore

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--T", required=True)
    T = pd.Timestamp(ap.parse_args().T)
    tag = f"live.{T:%Y-%m}"
    st = FactStore("data/factstore.sqlite")
    f = st.all_facts()
    rows = list(csv.DictReader(open("ledger/live_calls.csv", encoding="utf-8")))
    cur = next(r for r in rows if r["T"] == str(T.date()))
    prev = [r for r in rows if r["T"] < cur["T"]]
    Z_STOP, Z_NOTE = 3.0, 2.0
    stop, notice = [], []
    if prev and prev[-1]["regime"] != cur["regime"]:
        notice.append(f"국면 전환: {prev[-1]['regime']} → {cur['regime']}")
    if cur["confidence"] == "하":
        notice.append("확신도 하 (신호 엇갈림 또는 금융여건 경보)")
    for k, name in (("k_exp_yoy", "한국 수출"), ("u_ip_yoy", "미국 산업생산"), ("k_cpi_yoy", "한국 물가")):
        z = f.get(f"{tag}.{k}_z")
        if z is None:
            continue
        msg = f"{name} 변화 {z:+.1f} 표준편차"
        if abs(z) >= Z_STOP:
            stop.append(msg + ": 원자료를 공식 발표와 대조 필요")
        elif abs(z) >= Z_NOTE:
            notice.append(msg)
    month = T.to_period("M")
    for sid in ("K_FX", "K_KOSPI", "U_CREDIT", "U_IP", "K_GB3", "K_CD"):
        r = verify.v1_basic(st, sid)
        if r["fail"]:
            stop.append(f"{sid} 데이터 구조 문제: {r['issues']}")
        recent = [d for d in r["review_dates"] if pd.Timestamp(d).to_period("M") == month]
        if recent:
            (notice if sid in ("K_GB3", "K_CD") else stop).append(f"{sid} 급변일 {recent}: 실제 사건인지 확인")
    x = verify.v1_cross_source(st)
    if x["fail"]:
        stop.append(f"원/달러 두 출처 불일치 (중앙 {x['median_rel_diff']:.2%}, 최대 {x['max_rel_diff']:.2%})")
    out = {"T": str(T.date()), "needs_human": bool(stop), "stop": stop, "notice": notice}
    Path(f"outputs/gate_{T:%Y-%m}.json").write_text(json.dumps(out, ensure_ascii=False, indent=2))
    print(json.dumps(out, ensure_ascii=False))
    sys.exit(2 if stop else 0)
