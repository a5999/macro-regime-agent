"""리포트용 정적 차트(PNG). 숫자 데이터는 Fact Store 원자료·커밋된 대표 백테스트 결과에서만 읽는다.
사용: python scripts/charts.py --T 2026-11-30 → outputs/charts/<YYYY-MM>/*.png"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import koreanize_matplotlib  # noqa: F401  (나눔고딕 등록)
import matplotlib

matplotlib.use("Agg")
import matplotlib.dates
import matplotlib.pyplot as plt
import pandas as pd

from mra.asof import as_of, final
from mra.factstore import FactStore
from mra.regime import to_monthly, yoy

# dataviz 기준 팔레트(라이트, 검증된 1~4번 슬롯), 텍스트는 잉크 색
S1, S2, S3, S4 = "#257de0", "#f47230", "#00b894", "#f2a600"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
REGIME_COLOR = {"회복": S1, "확장": S3, "스태그": S2, "둔화": S4}
plt.rcParams.update({"font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "lines.linewidth": 2,
                     "figure.dpi": 200, "axes.unicode_minus": False, "axes.titlesize": 10, "axes.titlecolor": INK, "axes.titleweight": "bold"})


def save(fig, path):
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def regime_history(st, calls, out):
    k = to_monthly(final(st, "K_KOSPI"))
    k.index = k.index.to_timestamp()
    c = calls.copy()
    c["m"] = pd.to_datetime(c["T"]).dt.to_period("M").dt.to_timestamp()
    k = k[k.index >= c["m"].min()]
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(7.2, 2.9), sharex=True, gridspec_kw={"height_ratios": [3, 0.7]})
    a1.plot(k.index, k.values, color=INK2, linewidth=1.4)
    a1.set_title("KOSPI와 월별 국면 판단 (2016~)", loc="left")
    a1.set_ylabel("KOSPI")
    for _, r in c.iterrows():
        a2.axvspan(r["m"], r["m"] + pd.offsets.MonthEnd(1), color=REGIME_COLOR[r["regime"]], linewidth=0)
    a2.set_yticks([])
    a2.grid(False)
    handles = [plt.Rectangle((0, 0), 1, 1, color=v) for v in REGIME_COLOR.values()]
    a2.legend(handles, REGIME_COLOR.keys(), ncol=4, loc="upper center", bbox_to_anchor=(0.5, -0.45),
              frameon=False, fontsize=8)
    save(fig, out)


def indicators(st, T, out):
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.2))
    for ax, (sid, title) in zip(axes, (("K_EXP", "한국 수출 전년비(%)"), ("U_IP", "미국 산업생산 전년비(%)"),
                                         ("K_CPI", "한국 소비자물가 전년비(%)"))):
        m = yoy(to_monthly(as_of(st, sid, T))).dropna().rolling(3).mean().dropna()
        m.index = m.index.to_timestamp()
        m = m[m.index >= pd.Timestamp(T) - pd.DateOffset(years=6)]
        ax.plot(m.index, m.values, color=S1)
        ax.scatter([m.index[-1]], [m.values[-1]], s=22, color=S1, zorder=3, edgecolor="white", linewidth=1.5)
        ax.annotate(f"{m.values[-1]:.1f}", (m.index[-1], m.values[-1]), xytext=(4, 0),
                    textcoords="offset points", fontsize=8, color=INK, va="center")
        ax.axhline(0, color=INK2, linewidth=0.8)
        ax.set_title(title, loc="left", fontsize=9)
        ax.tick_params(axis="x", labelsize=7)
    save(fig, out)


def backtest(mr, out):
    w = pd.DataFrame({"규칙": (1 + mr["strat"]).cumprod(), "60/40": (1 + mr["b6040"]).cumprod(),
                      "평균 비중 고정": (1 + (mr["w_eq"].mean() * mr["eq"] + mr["w_bd"].mean() * mr["bd"]
                                          + mr["w_cs"].mean() * mr["r_cs"])).cumprod()})
    w.index = pd.PeriodIndex(mr["month"], freq="M").to_timestamp()
    fig, ax = plt.subplots(figsize=(4.4, 2.6))
    for (name, s), col in zip(w.items(), (S1, S2, S3)):
        ax.plot(s.index, s.values, color=col, label=name)
        ax.annotate(f"{name} {s.iloc[-1]:.2f}", (s.index[-1], s.iloc[-1]), xytext=(4, 0),
                    textcoords="offset points", fontsize=7, color=INK, va="center")
    ax.set_title("채점 구간 누적 성과 (1 = 2016년 초)", loc="left")
    ax.set_xlim(w.index[0], w.index[-1] + pd.DateOffset(months=34))
    ax.set_xticks([pd.Timestamp(f"{y}-01-01") for y in range(2016, w.index[-1].year + 1, 2)])
    ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%Y"))
    ax.spines["bottom"].set_bounds(matplotlib.dates.date2num(w.index[0]), matplotlib.dates.date2num(w.index[-1]))
    save(fig, out)


def regime_bars(mr, out):
    g = (mr["eq"] - mr["bd"]).groupby(mr["regime"]).agg(["mean", "count"]).reindex(["회복", "확장", "둔화", "스태그"])
    fig, ax = plt.subplots(figsize=(2.8, 2.6))
    bars = ax.bar(g.index, g["mean"] * 100, color=S1, width=0.55)
    for b, (v, n) in zip(bars, g.itertuples(index=False)):
        ax.annotate(f"{v * 100:+.2f}%p\n({n}개월)", (b.get_x() + b.get_width() / 2, v * 100),
                    xytext=(0, 3 if v >= 0 else -3), textcoords="offset points", ha="center",
                    va="bottom" if v >= 0 else "top", fontsize=7, color=INK)
    ax.axhline(0, color=INK2, linewidth=0.8)
    ax.set_title("국면별 다음 달 주식-채권", loc="left")
    ax.grid(axis="x", visible=False)
    lo, hi = ax.get_ylim()
    ax.set_ylim(lo - 0.6, hi + 0.6)
    save(fig, out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--T", required=True)
    T = pd.Timestamp(ap.parse_args().T)
    out = Path("outputs/charts") / f"{T:%Y-%m}"
    out.mkdir(parents=True, exist_ok=True)
    st = FactStore("data/factstore.sqlite")
    canon = json.loads(Path("outputs/canonical_runs.json").read_text())
    calls = pd.read_csv(Path("outputs") / canon["holdout"] / "calls.csv")
    live = pd.read_csv("ledger/live_calls.csv")
    calls = pd.concat([calls[["T", "regime"]], live[["T", "regime"]]]).drop_duplicates("T", keep="last")
    calls = calls[pd.to_datetime(calls["T"]) <= T]
    mr = pd.read_csv(Path("outputs") / canon["holdout"] / "monthly_returns.csv")
    regime_history(st, calls, out / "c1_regime_history.png")
    indicators(st, T, out / "c2_indicators.png")
    backtest(mr, out / "c3_backtest.png")
    regime_bars(mr, out / "c4_regime_bars.png")
    print("차트:", sorted(p.name for p in out.glob("*.png")))
