"""실데이터가 있으면(data/factstore.sqlite) 메인 엔진과 독립 재계산이 전 기간 일치하는지 확인."""
import sqlite3
import sys
from pathlib import Path

import pytest

DB = Path("data/factstore.sqlite")


@pytest.mark.skipif(not DB.exists() or DB.stat().st_size < 1_000_000, reason="실데이터 없음")
def test_engine_matches_independent_recompute_all_months():
    sys.path.insert(0, "scripts")
    from recheck import independent
    from mra.backtest import run
    from mra.factstore import FactStore
    con = sqlite3.connect(DB)
    calls = run(FactStore(str(DB)), "2005-01", "2026-11")
    for c in calls:
        a = {"regime": c.regime, "g_k": c.g_k, "g_u": c.g_u, "infl": 1 if c.infl > 0 else -1, "stress": c.stress}
        assert a == independent(con, c.T), c.T
