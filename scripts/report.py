"""리포트 렌더링 + V3 검증. 사용: python scripts/report.py --T 2026-11-30"""
import argparse
import json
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

EN = {"회복": "recovery", "확장": "expansion", "스태그": "stagflation", "둔화": "slowdown"}

REGIME_PLAIN = {
    "회복": ("경기가 살아나는데 물가 부담은 줄어드는 시기입니다.",
             "교과서적으로는 주식에 유리한 국면으로 봅니다."),
    "확장": ("경기와 물가가 함께 오르는 시기입니다.",
             "교과서적으로는 주식은 괜찮지만 금리 상승으로 채권이 불리할 수 있는 국면으로 봅니다."),
    "스태그": ("경기는 식는데 물가는 오르는 시기입니다.",
               "교과서적으로는 주식과 채권이 함께 어려워 현금을 늘리는 국면으로 봅니다."),
    "둔화": ("경기와 물가가 함께 식는 시기입니다.",
             "교과서적으로는 금리가 내려가기 쉬워 채권이 유리한 국면으로 봅니다."),
}


def plain_labels(row, facts, tag, mover, up):
    g_k, g_u = row["g_k"], row["g_u"]
    if g_k == g_u == "1":
        growth = "한국 수출과 미국 생산이 모두 좋아지는 중"
    elif g_k == g_u == "-1":
        growth = "한국 수출과 미국 생산이 모두 나빠지는 중"
    else:
        growth = "한국과 미국 신호가 엇갈림 (한국 수출 기준으로 판단, 배분은 두 국면의 중간)"
    growth_up = g_k == "1" if g_k != "0" else g_u == "1"
    infl_up = row["infl"] == "1"
    eq = facts[f"{tag}.w_eq"]
    conf = {"상": "한국·미국 성장 신호가 같은 방향이고 금융시장 경보도 없습니다.",
            "중": "신호 중 일부가 불분명합니다.",
            "하": "한·미 신호가 엇갈리거나 금융시장 경보가 켜져 있습니다."}[row["confidence"]]
    mover_plain = {
        "k_exp_yoy": "성장 판단을 '{}'으로 이끈 가장 큰 이유입니다.",
        "u_ip_yoy": "미국 경기 판단에 가장 크게 반영됐습니다. ({})",
        "k_cpi_yoy": "물가 판단에 가장 크게 반영됐습니다. ({})",
    }[mover].format("개선" if up else "악화")
    return {
        "regime_plain": REGIME_PLAIN[row["regime"]][0],
        "regime_why": REGIME_PLAIN[row["regime"]][1],
        "confidence_plain": conf,
        "growth_plain": growth,
        "growth_word": "좋아지는 쪽" if growth_up else "나빠지는 쪽",
        "infl_plain": "오름세가 " + ("세지는 중" if infl_up else "누그러지는 중"),
        "infl_word": "오름세가 세지는 쪽" if infl_up else "오름세가 누그러지는 쪽",
        "rarity": ("매우 드문 변화입니다." if abs(facts[f"{tag}.{mover}_z"]) >= 3 else
                   "드문 변화입니다." if abs(facts[f"{tag}.{mover}_z"]) >= 2 else "평소 범위 안의 변화입니다."),
        "fx_dir": "원화 강세" if facts[f"{tag}.fx_3m"] < 0 else "원화 약세",
        "tilt": "주식 쪽으로" if eq > 60 else ("채권·현금 쪽으로" if eq < 60 else "어느 쪽으로도 치우치지 않게"),
        "credit_cmp": "낮아 경보가 켜지지 않았습니다" if facts[f"{tag}.credit"] <= facts[f"{tag}.credit_p80"] else "높아 경보가 켜졌습니다",
        "mover_plain": mover_plain,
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
    st.put_fact("rule.credit_top", round((1 - PARAMS["credit_pct"]) * 100), "%", "신용스프레드 경보 상위 구간", "mra/config.py", {}, "report")
    st.put_fact("rule.fx_jump", PARAMS["fx_jump"], "", "원/달러 3개월 상승 경보", "mra/config.py", {}, "report")
    # 외부 대조값(V1, 사람이 확인 후 등록). 해석 단락에서 {{ext.exp_2026_10:comma}}로 참조
    st.put_fact("ext.exp_2026_10", 1152.8, "억 달러", "2026년 10월 수출(산업통상부 2026-11-01 보도자료)",
                "https://m.korea.kr/briefing/pressReleaseView.do?newsId=156787411", {}, "report")
    st.put_fact("ext.exp_2026_10_yoy", 93.7, "%", "같은 보도자료의 전년비",
                "https://m.korea.kr/briefing/pressReleaseView.do?newsId=156787411", {}, "report")
    # 국면별 다음 달 주식−채권: 커밋된 대표 홀드아웃 결과에서 계산(백테스트 재실행 아님)
    canon = json.loads(Path("outputs/canonical_runs.json").read_text())
    mr = pd.read_csv(Path("outputs") / canon["holdout"] / "monthly_returns.csv")
    for reg, g in mr.groupby("regime"):
        st.put_fact(f"holdout.regime_ex.{EN[reg]}", float((g["eq"] - g["bd"]).mean()), "", f"{reg} 국면 다음 달 주식−채권",
                    f"outputs/{canon['holdout']}/monthly_returns.csv", {}, "report")
        st.put_fact(f"holdout.regime_n.{EN[reg]}", len(g), "개월", f"{reg} 국면 달 수",
                    f"outputs/{canon['holdout']}/monthly_returns.csv", {}, "report")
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
              **plain_labels(row, facts, tag, mover, up),
              "run": __import__("subprocess").run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()}
    tpl = Path("templates/monthly_report.md").read_text(encoding="utf-8")
    # 분석 에이전트가 쓴 해석(있으면). 숫자는 {{fact_id}}로만 쓸 수 있고 같은 V3 검증을 받는다.
    com = Path(f"outputs/commentary_{T:%Y-%m}.md")
    if com.exists():
        part = "### 분석 에이전트의 덧붙임\n" + com.read_text(encoding="utf-8").strip() + "\n\n"
        tpl = tpl.replace("## 2. 이 판단을 얼마나 믿을 수 있나", part + "## 2. 이 판단을 얼마나 믿을 수 있나")
    tpl = tpl.replace("{{live.MOVER", "{{live." + mover).replace(".REGIME:", "." + EN[row["regime"]] + ":")
    tpl_resolved = tpl.replace("{{live.", f"{{{{live.{T:%Y-%m}.")

    checks = [verify.v3_claims(tpl_resolved, facts)]

    if checks[0]["fail"]:
        print(checks[0])
        sys.exit("V3 실패: 발행 차단")

    out = re.sub(r"\{\{\s*label:([a-z_]+)\s*\}\}|\{\{\s*([A-Za-z0-9_.-]+)(?::([a-z0-9]+))?\s*\}\}",
                 lambda m: labels[m.group(1)] if m.group(1) else FMT[m.group(3) or "f2"](facts[m.group(2)]), tpl_resolved)
    body = out[out.index("## 개요"):]
    checks.append(verify.v3_conclusion_block(body))
    failed = [c for c in checks if c["fail"]]
    for c in checks:
        print(c)
    if failed:
        sys.exit("V3 실패: 발행 차단")
    dst = Path("outputs") / f"report_{T:%Y-%m}.md"
    dst.write_text(out, encoding="utf-8")
    print("발행:", dst)
