"""라이브 판단: 판단일 T의 국면을 계산해 ledger/live_calls.csv에 '채점 전에' 기록한다.
같은 T가 이미 있으면 덮어쓰지 않는다(사후 수정 방지). 사용: python scripts/live.py --T 2026-11-30"""
import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd

from mra.asof import as_of
from mra.backtest import run
from mra.factstore import FactStore
from mra.regime import to_monthly, yoy

LEDGER = Path("ledger/live_calls.csv")

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--T", required=True)
    T = pd.Timestamp(ap.parse_args().T)
    st = FactStore("data/factstore.sqlite")
    c = run(st, T.strftime("%Y-%m"), T.strftime("%Y-%m"))[0]
    tag = f"live.{T:%Y-%m}"

    snap = {}
    for sid, key in (("K_EXP", "k_exp_yoy"), ("K_CPI", "k_cpi_yoy"), ("U_IP", "u_ip_yoy")):
        m = yoy(to_monthly(as_of(st, sid, T))).dropna()
        snap[key] = (float(m.iloc[-1]), str(m.index[-1]))
        snap[key + "_3m"] = (float(m.iloc[-3:].mean()), str(m.index[-1]))
        snap[key + "_prev3m"] = (float(m.iloc[-6:-3].mean()), str(m.index[-4]))
        d = m.rolling(3).mean() - m.rolling(3).mean().shift(3)
        snap[key + "_z"] = (float(d.iloc[-1] / d.std()), "변화 크기(표준화)")
    cr = to_monthly(as_of(st, "U_CREDIT", T)).dropna()
    snap["credit"] = (float(cr.iloc[-1]), str(cr.index[-1]))
    snap["credit_p80"] = (float(cr.iloc[-37:-1].quantile(0.8)), "직전 36개월")
    fx = to_monthly(as_of(st, "K_FX", T)).dropna()
    snap["fx_3m"] = (float(fx.iloc[-1] / fx.iloc[-4] - 1) * 100, str(fx.index[-1]))
    snap["fx"] = (float(fx.iloc[-1]), str(fx.index[-1]))
    for i, k in enumerate(("w_eq", "w_bd", "w_cs")):
        snap[k] = (c.weights[i] * 100, "")

    for k, (v, asof) in snap.items():
        st.put_fact(f"{tag}.{k}", v, "", k, "scripts/live.py", {"T": str(T.date()), "data_month": asof}, tag)

    LEDGER.parent.mkdir(exist_ok=True)
    rows = list(csv.DictReader(LEDGER.open(encoding="utf-8"))) if LEDGER.exists() else []
    if any(r["T"] == c.T for r in rows):
        print(f"{c.T} 판단은 이미 기록돼 있어 덮어쓰지 않습니다.")
    else:
        rec = c.to_dict()
        rec["weights"] = json.dumps(rec["weights"])
        rec["scored"] = ""
        with LEDGER.open("a", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rec))
            if not rows:
                w.writeheader()
            w.writerow(rec)
        print("기록:", rec)
    print(json.dumps({k: round(v[0], 3) for k, v in snap.items()}, ensure_ascii=False))
