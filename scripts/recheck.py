"""독립 재계산(2차 검증). mra.regime·mra.asof·pandas를 쓰지 않고 sqlite 원자료에서 직접
이번 달 국면을 다시 계산해 원장 기록과 대조한다. 사용: python scripts/recheck.py --T 2026-11-30"""
import argparse
import csv
import json
import sqlite3
import sys
from datetime import date


def month_key(d):           # 'YYYY-MM-DD' → (YYYY, MM)
    return int(d[:4]), int(d[5:7])


def shift(ym, k):
    y, m = ym
    t = y * 12 + (m - 1) + k
    return t // 12, t % 12 + 1


def monthly_last(rows):     # [(date, value)] → {(y,m): 마지막 값}
    out = {}
    for d, v in sorted(rows):
        out[month_key(d)] = v
    return out


def load(con, sid, T, vintage=False, lag=None):
    if vintage:
        rows = con.execute("SELECT date, value, realtime_start FROM observations WHERE sid=? AND realtime_start<=? AND realtime_end>=?",
                           (sid, T, T)).fetchall()
        best = {}
        for d, v, rs in rows:
            if d not in best or rs > best[d][1]:
                best[d] = (v, rs)
        rows = [(d, best[d][0]) for d in best]
    else:
        rows = con.execute("SELECT date, value FROM observations WHERE sid=? AND date<=?", (sid, T)).fetchall()
    m = monthly_last(rows)
    if lag is not None:
        cut = shift(month_key(T), -lag)
        m = {k: v for k, v in m.items() if k <= cut}
    return m


def yoy(m):
    return {k: (v / m[shift(k, -12)] - 1) * 100 for k, v in m.items() if shift(k, -12) in m}


def direction(series, w=3):
    ks = sorted(series)
    if len(ks) < 2 * w:
        return 0
    now = sum(series[k] for k in ks[-w:]) / w
    before = sum(series[k] for k in ks[-2 * w:-w]) / w
    if abs(now - before) < 1e-12:
        return 0
    return 1 if now > before else -1


def quantile(xs, q):        # pandas 기본(선형 보간)과 같은 정의
    xs = sorted(xs)
    pos = (len(xs) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def independent(con, T):
    g_k = direction(yoy(load(con, "K_EXP", T, lag=1)))
    g_u = direction(yoy(load(con, "U_IP", T, vintage=True)))
    infl = direction(yoy(load(con, "K_CPI", T, lag=1)))
    G = g_k + g_u
    up = G > 0 if G != 0 else g_k > 0
    regime = {(True, False): "회복", (True, True): "확장", (False, True): "스태그", (False, False): "둔화"}[(up, infl > 0)]
    cr = load(con, "U_CREDIT", T)
    ck = sorted(cr)
    credit_alarm = len(ck) > 36 and cr[ck[-1]] > quantile([cr[k] for k in ck[-37:-1]], 0.8)
    fx = load(con, "K_FX", T)
    fk = sorted(fx)
    fx_alarm = len(fk) > 3 and fx[fk[-1]] / fx[fk[-4]] - 1 > 0.05
    return {"regime": regime, "g_k": g_k, "g_u": g_u, "infl": 1 if infl > 0 else -1,
            "stress": bool(credit_alarm or fx_alarm)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--T", required=True)
    T = ap.parse_args().T
    con = sqlite3.connect("data/factstore.sqlite")
    mine = independent(con, T)

    row = next(r for r in csv.DictReader(open("ledger/live_calls.csv", encoding="utf-8")) if r["T"] == T)
    ledger = {"regime": row["regime"], "g_k": int(row["g_k"]), "g_u": int(row["g_u"]),
              "infl": int(row["infl"]), "stress": row["stress"] == "True"}
    diff = {k: (ledger[k], mine[k]) for k in mine if ledger[k] != mine[k]}
    res = {"T": T, "independent": mine, "ledger": ledger, "match": not diff, "diff": diff}
    print(json.dumps(res, ensure_ascii=False))
    open(f"outputs/recheck_{T[:7]}.json", "w").write(json.dumps(res, ensure_ascii=False, indent=2))
    sys.exit(0 if not diff else 1)
