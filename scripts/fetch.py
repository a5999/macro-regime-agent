"""원자료 수집 → data/factstore.sqlite. 사용: python scripts/fetch.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mra.config import SERIES
from mra.factstore import FactStore
from mra.sources import ecos, fred

START, END = "2001-01-01", "2026-12-31"

if __name__ == "__main__":
    st = FactStore("data/factstore.sqlite")
    for s in SERIES:
        if s.code == "TBD":
            print(f"[건너뜀] {s.sid}: 통계코드 미확정")
            continue
        mod = ecos if s.source == "ecos" else fred
        h, n = mod.fetch_into(st, s, START, END)
        print(f"{s.sid:10s} {n:6d}줄  sha256={h[:12]}")
