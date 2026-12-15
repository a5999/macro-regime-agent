"""사람 확인 관문(HITL 1). 이번 달에 사람이 봐야 할 항목을 모아 outputs/gate_<YYYY-MM>.json에 쓴다.
항목이 하나라도 있으면 exit 2 → 예약 실행은 멈추고 준오에게 확인을 요청한다.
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
    items = []
    if prev and prev[-1]["regime"] != cur["regime"]:
        items.append(f"국면 전환: {prev[-1]['regime']} → {cur['regime']}")
    if cur["confidence"] == "하":
        items.append("확신도 하 (신호 엇갈림 또는 금융여건 경보)")
    for k, name in (("k_exp_yoy", "한국 수출"), ("u_ip_yoy", "미국 산업생산"), ("k_cpi_yoy", "한국 물가")):
        z = f.get(f"{tag}.{k}_z")
        if z is not None and abs(z) >= 2:
            items.append(f"{name} 변화가 이례적으로 큼 ({z:+.1f} 표준편차): 원자료를 공식 발표와 대조 필요")
    month = T.to_period("M")
    for sid in ("K_FX", "K_KOSPI", "K_GB3", "K_CD", "U_CREDIT", "U_IP"):
        r = verify.v1_basic(st, sid)
        if r["fail"]:
            items.append(f"{sid} 데이터 구조 문제: {r['issues']}")
        recent = [d for d in r["review_dates"] if pd.Timestamp(d).to_period("M") == month]
        if recent:
            items.append(f"{sid} 큰 변화일 {recent}: 실제 시장 사건인지 확인")
    x = verify.v1_cross_source(st)
    if x["fail"]:
        items.append(f"원/달러 두 출처 불일치 (중앙 {x['median_rel_diff']:.2%}, 최대 {x['max_rel_diff']:.2%})")
    out = {"T": str(T.date()), "needs_human": bool(items), "items": items}
    Path(f"outputs/gate_{T:%Y-%m}.json").write_text(json.dumps(out, ensure_ascii=False, indent=2))
    print(json.dumps(out, ensure_ascii=False))
    sys.exit(2 if items else 0)
