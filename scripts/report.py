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
    # 외부 대조값(V1, 사람이 확인 후 등록). 해석 단락에서 {{ext.exp_2026_10:comma}}로 참조
    st.put_fact("ext.exp_2026_10", 1152.8, "억 달러", "2026년 10월 수출(산업통상부 2026-11-01 보도자료)",
                "https://m.korea.kr/briefing/pressReleaseView.do?newsId=156787411", {}, "report")
    st.put_fact("ext.exp_2026_10_yoy", 93.7, "%", "같은 보도자료의 전년비",
                "https://m.korea.kr/briefing/pressReleaseView.do?newsId=156787411", {}, "report")
    facts = st.all_facts()
    row = next(r for r in csv.DictReader(open("ledger/live_calls.csv", encoding="utf-8")) if r["T"] == str(T.date()))
    tag = f"live.{T:%Y-%m}"
    dir_g = lambda v: {"1": "개선", "-1": "악화"}.get(v, "보합")
    names = {"k_exp_yoy": "한국 수출 전년비", "u_ip_yoy": "미국 산업생산 전년비", "k_cpi_yoy": "한국 소비자물가 전년비"}
    mover = max(names, key=lambda k: abs(facts[f"{tag}.{k}_z"]))
    up = facts[f"{tag}.{mover}_3m"] > facts[f"{tag}.{mover}_prev3m"]
    labels = {"month": f"{T:%Y년 %m월} 말", "regime": row["regime"], "confidence": row["confidence"],
              "g_k": dir_g(row["g_k"]), "g_u": dir_g(row["g_u"]),
              "infl": "상승" if row["infl"] == "1" else "둔화",
              "stress": "경보" if row["stress"] == "True" else "경보 없음",
              "mover_name": names[mover], "mover_dir": "높아졌습니다" if up else "낮아졌습니다",
              "run": __import__("subprocess").run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()}
    tpl = Path("templates/monthly_report.md").read_text(encoding="utf-8")
    # 분석 에이전트가 쓴 해석(있으면). 숫자는 {{fact_id}}로만 쓸 수 있고 같은 V3 검증을 받는다.
    com = Path(f"outputs/commentary_{T:%Y-%m}.md")
    if com.exists():
        part = "## 이번 달 해석 (분석 에이전트 작성)\n" + com.read_text(encoding="utf-8").strip() + "\n\n"
        tpl = tpl.replace("## 이 규칙은 믿을 만한가", part + "## 이 규칙은 믿을 만한가")
    tpl = tpl.replace("{{live.MOVER", "{{live." + mover)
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
