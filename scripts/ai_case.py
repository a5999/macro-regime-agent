"""AI 활용 사례 1장 생성(V3 검증 포함). 사용: python scripts/ai_case.py"""
import csv
import glob
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mra import verify
from mra.config import SERIES
from mra.factstore import FactStore

FMT = {"pct2": lambda v: f"{v * 100:.2f}%", "pp": lambda v: f"{v * 100:+.2f}%p",
       "f2": lambda v: f"{v:.2f}", "int": lambda v: f"{int(round(v))}"}

if __name__ == "__main__":
    st = FactStore("data/factstore.sqlite")
    logs = sorted(glob.glob("outputs/run_log_*.json"))
    run_sec = sum(s["sec"] for s in json.load(open(logs[-1]))["steps"]) if logs else float("nan")
    n_tests = len([l for l in subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q"],
                   capture_output=True, text=True).stdout.splitlines() if "::" in l])
    n_catches = sum(1 for r in csv.DictReader(open("verification/catches.csv", encoding="utf-8")) if r["kind"] != "확인")
    for k, v in {"case.n_series": len(SERIES), "case.run_sec": run_sec,
                 "case.n_tests": n_tests, "case.n_catches": n_catches}.items():
        st.put_fact(k, v, "", k, "scripts/ai_case.py", {}, "ai_case")
    facts = st.all_facts()
    tpl = Path("templates/ai_case.md").read_text(encoding="utf-8")
    chk = verify.v3_claims(tpl, facts)
    print(chk)
    if chk["fail"]:
        sys.exit("V3 실패: 발행 차단")
    out = re.sub(r"\{\{\s*([A-Za-z0-9_.-]+)(?::([a-z0-9]+))?\s*\}\}",
                 lambda m: FMT[m.group(2) or "f2"](facts[m.group(1)]), tpl)
    Path("outputs/AI활용사례.md").write_text(out, encoding="utf-8")
    print("발행: outputs/AI활용사례.md")
