"""리포트 렌더링 + V3 검증. 사용: python scripts/report.py --T 2026-11-30"""
import argparse
import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd

from mra import verify
from mra.asof import final
from mra.factstore import FactStore

FMT = {
    "pct": lambda v: f"{v * 100:.1f}%", "pct2": lambda v: f"{v * 100:.2f}%",
    "pctv": lambda v: f"{v:.1f}%", "pp": lambda v: f"{v * 100:+.2f}%p",
    "f2": lambda v: f"{v:.2f}", "int": lambda v: f"{int(round(v))}", "comma": lambda v: f"{int(round(v)):,}",
}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--T", required=True)
    T = pd.Timestamp(ap.parse_args().T)
    st = FactStore("data/factstore.sqlite")
    # V1 대조 결과도 숫자 저장소에 넣어 리포트에서 참조
    v1 = verify.v1_cross_source(st)
    st.put_fact("v1.fx_median", v1["median_rel_diff"], "", "V1 원/달러 중앙 오차", "verify.v1_cross_source", {}, "report")
    from mra.config import PARAMS
    st.put_fact("rule.window", PARAMS["window"], "개월", "방향 판단 창", "mra/config.py", {}, "report")
    # 외부 대조값(V1): 산업통상자원부 2026년 10월 수출입동향 보도(언론 인용) — 사람이 확인 후 등록
    st.put_fact("ext.exp_2026_10", 1153, "억 달러", "2026년 10월 수출(정부 발표)",
                "https://www.koreancenter.or.kr/news/articleView.html?idxno=1432880", {}, "report")
    facts = st.all_facts()
    row = next(r for r in csv.DictReader(open("ledger/live_calls.csv", encoding="utf-8")) if r["T"] == str(T.date()))
    labels = {"month": f"{T:%Y년 %m월} 말", "regime": row["regime"], "confidence": row["confidence"],
              "run": __import__("subprocess").run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()}
    tpl = Path("templates/monthly_report.md").read_text(encoding="utf-8")
    tpl_resolved = tpl.replace("{{live.", f"{{{{live.{T:%Y-%m}.")

    checks = [verify.v3_claims(tpl_resolved, facts)]

    if checks[0]["fail"]:
        print(checks[0])
        sys.exit("V3 실패: 발행 차단")

    out = re.sub(r"\{\{\s*label:([a-z_]+)\s*\}\}|\{\{\s*([A-Za-z0-9_.-]+)(?::([a-z0-9]+))?\s*\}\}",
                 lambda m: labels[m.group(1)] if m.group(1) else FMT[m.group(3) or "f2"](facts[m.group(2)]), tpl_resolved)
    body = out[out.index("## 결론"):]
    checks.append(verify.v3_conclusion_block(body))
    failed = [c for c in checks if c["fail"]]
    for c in checks:
        print(c)
    if failed:
        sys.exit("V3 실패: 발행 차단")
    dst = Path("outputs") / f"report_{T:%Y-%m}.md"
    dst.write_text(out, encoding="utf-8")
    print("발행:", dst)
