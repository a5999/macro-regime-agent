"""월간 파이프라인: 수집 → 라이브 판단 → 채점 → 리포트(V3). 단계별 소요 시간과 검증 결과를 남긴다.
사용: python scripts/monthly.py [--T YYYY-MM-DD]  (기본: 지난달 말)"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--T")
    a = ap.parse_args()
    T = pd.Timestamp(a.T) if a.T else (pd.Timestamp.today().to_period("M") - 1).to_timestamp(how="end").normalize()
    T = T.strftime("%Y-%m-%d")
    (ROOT / "data").mkdir(exist_ok=True)
    steps = [("백테스트 숫자 복원", ["scripts/restore_facts.py"]), ("수집", ["scripts/fetch.py"]), ("라이브 판단", ["scripts/live.py", "--T", T]),
             ("채점", ["scripts/score.py"]), ("리포트·V3", ["scripts/report.py", "--T", T]),
             ("차트", ["scripts/charts.py", "--T", T]), ("PDF·V3", ["scripts/pdf_report.py", "--T", T])]
    log = {"T": T, "steps": []}
    ok = True
    for name, cmd in steps:
        t0 = time.time()
        p = subprocess.run([sys.executable, *cmd], cwd=ROOT, capture_output=True, text=True)
        log["steps"].append({"step": name, "sec": round(time.time() - t0, 1), "rc": p.returncode,
                             "tail": (p.stdout + p.stderr).strip().splitlines()[-3:]})
        print(f"[{name}] {'OK' if p.returncode == 0 else '실패'} {log['steps'][-1]['sec']}초")
        if p.returncode:
            ok = False
            break
    log["ok"] = ok
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    log["started_utc"] = stamp
    (ROOT / "outputs" / "run_logs").mkdir(exist_ok=True)
    (ROOT / "outputs" / "run_logs" / f"{T[:7]}_{stamp}.json").write_text(json.dumps(log, ensure_ascii=False, indent=2))
    out = ROOT / "outputs" / f"run_log_{T[:7]}.json"   # 최신 시도. 성공·실패 모든 시도는 run_logs/에 남는다
    out.write_text(json.dumps(log, ensure_ascii=False, indent=2))
    sys.exit(0 if ok else 1)
