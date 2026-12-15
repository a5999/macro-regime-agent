"""라이브 원장 채점. 사용: python scripts/score.py"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mra.backtest import asset_returns
from mra.factstore import FactStore
from mra.score import SCORE_COLS, score_rows

LEDGER = Path("ledger/live_calls.csv")

if __name__ == "__main__":
    rows = list(csv.DictReader(LEDGER.open(encoding="utf-8")))
    before = [{k: v for k, v in r.items() if k not in SCORE_COLS} for r in rows]
    st = FactStore("data/factstore.sqlite")
    new = score_rows(rows, asset_returns(st))
    after = [{k: v for k, v in r.items() if k not in SCORE_COLS} for r in new]
    assert before == after, "판단 칸이 바뀌었습니다: 채점 중단"
    fields = list(rows[0].keys()) + [c for c in SCORE_COLS if c not in rows[0]]
    with LEDGER.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(new)
    done = [r for r in new if r.get("scored")]
    hits = sum(int(r["hit"]) for r in done)
    st.put_fact("ledger.n_scored", len(done), "건", "채점 끝난 라이브 판단 수", "scripts/score.py", {}, "score")
    st.put_fact("ledger.n_total", len(new), "건", "기록된 라이브 판단 수", "scripts/score.py", {}, "score")
    st.put_fact("ledger.hits", hits, "건", "라이브 적중 수", "scripts/score.py", {}, "score")
    print(f"라이브 판단 {len(new)}건, 채점 {len(done)}건, 적중 {hits}건")
