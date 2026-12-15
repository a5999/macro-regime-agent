"""의사 실시간 백테스트 실행 → outputs/<run_id>/ 와 Fact Store에 기록.
사용: python scripts/backtest.py --period design|holdout"""
import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd

from mra.backtest import asset_returns, hit_rate, perf, run, simulate, static_mix, regime_spread, stress_effect
from mra.config import DESIGN, HOLDOUT, PARAMS
from mra.factstore import FactStore
from mra import verify

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--period", choices=["design", "holdout"], required=True)
    a = ap.parse_args()
    start, end = DESIGN if a.period == "design" else HOLDOUT
    git = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    if subprocess.run(["git", "diff", "--quiet", "HEAD", "--", "mra", "scripts"]).returncode:
        git += "-dirty"   # 커밋되지 않은 코드 변경이 있는 실행
    run_id = f"{a.period}_{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}_{git or 'nogit'}"
    out = Path("outputs") / run_id
    out.mkdir(parents=True)

    st = FactStore("data/factstore.sqlite")
    rets = asset_returns(st)
    checks = [verify.v1_cross_source(st)] + [verify.v1_basic(st, s) for s in
              ("K_CPI", "K_FX", "K_KOSPI", "K_GB3", "K_CD", "U_IP", "U_CREDIT")]

    res = {}
    for mode in ("vintage", "final"):
        calls = run(st, start, end, mode=mode)
        sim = simulate(calls, rets)
        res[mode] = {"calls": calls, "sim": sim, "strat": perf(sim["strat"]),
                     "b6040": perf(sim["b6040"]), "eq": perf(sim["eq"]), "static": perf(static_mix(sim)),
                     "hit": hit_rate(calls, rets),
                     "avg_w": [float(sim[c].mean()) for c in ("w_eq", "w_bd", "w_cs")],
                     "spread": regime_spread(sim), "stress_fx": stress_effect(calls, sim)}
        checks.append(verify.v2_recompute_perf(sim["strat"], res[mode]["strat"]))

    v = res["vintage"]
    facts = {
        f"{a.period}.hit_rate": v["hit"]["hit_rate"], f"{a.period}.base_rate": v["hit"]["base_rate"],
        f"{a.period}.hit_p": v["hit"]["p_value"], f"{a.period}.n_calls": v["hit"]["n"],
        f"{a.period}.strat_sharpe": v["strat"]["sharpe"], f"{a.period}.b6040_sharpe": v["b6040"]["sharpe"],
        f"{a.period}.strat_mdd": v["strat"]["mdd"], f"{a.period}.b6040_mdd": v["b6040"]["mdd"],
        f"{a.period}.strat_ann": v["strat"]["ann_return"], f"{a.period}.b6040_ann": v["b6040"]["ann_return"],
        f"{a.period}.static_sharpe": v["static"]["sharpe"], f"{a.period}.static_mdd": v["static"]["mdd"],
        f"{a.period}.static_ann": v["static"]["ann_return"],
        f"{a.period}.avg_w_eq": v["avg_w"][0], f"{a.period}.avg_w_bd": v["avg_w"][1], f"{a.period}.avg_w_cs": v["avg_w"][2],
        f"{a.period}.eq_ann": v["eq"]["ann_return"], f"{a.period}.eq_mdd": v["eq"]["mdd"],
        f"{a.period}.up_ex": v["spread"]["up_mean"], f"{a.period}.down_ex": v["spread"]["down_mean"],
        f"{a.period}.spread": v["spread"]["diff"], f"{a.period}.spread_t": v["spread"]["t"],
        f"{a.period}.spread_p": v["spread"]["p"],
        f"{a.period}.n_stress": v["stress_fx"]["n_stress"], f"{a.period}.ex_stress": v["stress_fx"]["ex_stress"],
        f"{a.period}.ex_calm": v["stress_fx"]["ex_calm"],
        f"{a.period}.leak_ann": res["final"]["strat"]["ann_return"] - v["strat"]["ann_return"],
    }
    for k, val in facts.items():
        st.put_fact(k, val, "", k, "scripts/backtest.py", {"run_id": run_id, "params": PARAMS}, run_id)

    pd.DataFrame([c.to_dict() for c in v["calls"]]).to_csv(out / "calls.csv", index=False)
    v["sim"].to_csv(out / "monthly_returns.csv")
    (out / "summary.json").write_text(json.dumps(
        {"run_id": run_id, "facts": facts, "checks": checks, "params": PARAMS},
        ensure_ascii=False, indent=2, default=str))
    failed = [c for c in checks if c.get("fail")]
    print(json.dumps(facts, ensure_ascii=False, indent=2))
    print(f"검증 실패 {len(failed)}건" + (": " + ", ".join(c["check"] for c in failed) if failed else ""))
