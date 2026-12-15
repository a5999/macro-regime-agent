"""단일 숫자 저장소 (Fact Store).

- observations: 원자료. 같은 (series, date)라도 빈티지(realtime_start~end)마다 한 줄.
- facts: 산출물에 나가는 모든 숫자. 리포트·스크립트는 fact_id로만 숫자를 참조한다.
"""
import hashlib
import json
import sqlite3
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS observations (
  sid TEXT, date TEXT, value REAL,
  realtime_start TEXT, realtime_end TEXT,
  source TEXT, retrieved_at TEXT, payload_sha256 TEXT,
  PRIMARY KEY (sid, date, realtime_start)
);
CREATE TABLE IF NOT EXISTS facts (
  fact_id TEXT PRIMARY KEY, value REAL, unit TEXT,
  label TEXT, derivation TEXT, inputs TEXT, run_id TEXT, created_at TEXT
);
"""

OPEN_START = "0000-01-01"
OPEN_END = "9999-12-31"


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


class FactStore:
    def __init__(self, path=":memory:"):
        self.con = sqlite3.connect(path)
        self.con.executescript(SCHEMA)

    # ---- 원자료 ----
    def put_observations(self, sid, rows, source, payload: bytes):
        """rows: (date, value, realtime_start|None, realtime_end|None)"""
        h, t = sha256(payload), now()
        self.con.executemany(
            "INSERT OR REPLACE INTO observations VALUES (?,?,?,?,?,?,?,?)",
            [(sid, d, v, rs or OPEN_START, re or OPEN_END, source, t, h) for d, v, rs, re in rows],
        )
        self.con.commit()
        return h

    def observations(self, sid):
        cur = self.con.execute(
            "SELECT date, value, realtime_start, realtime_end FROM observations WHERE sid=? ORDER BY date, realtime_start",
            (sid,),
        )
        return cur.fetchall()

    # ---- 산출 숫자 ----
    def put_fact(self, fact_id, value, unit, label, derivation, inputs, run_id):
        self.con.execute(
            "INSERT OR REPLACE INTO facts VALUES (?,?,?,?,?,?,?,?)",
            (fact_id, float(value), unit, label, derivation, json.dumps(inputs, ensure_ascii=False), run_id, now()),
        )
        self.con.commit()

    def fact(self, fact_id):
        r = self.con.execute("SELECT value, unit, label FROM facts WHERE fact_id=?", (fact_id,)).fetchone()
        if r is None:
            raise KeyError(f"Fact Store에 없는 숫자: {fact_id}")
        return {"value": r[0], "unit": r[1], "label": r[2]}

    def all_facts(self):
        return {r[0]: r[1] for r in self.con.execute("SELECT fact_id, value FROM facts")}
