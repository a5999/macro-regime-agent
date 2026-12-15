"""V5 라이브 채점. 원장의 판단 칸은 절대 고치지 않고, 채점 칸만 채운다."""
import json
from datetime import datetime, timezone

import pandas as pd

HORIZON = 3
SCORE_COLS = ["scored", "eq_3m", "bd_3m", "hit", "strat_1m", "b6040_1m"]


def score_rows(rows: list[dict], rets: pd.DataFrame) -> list[dict]:
    out = []
    for r in rows:
        r = dict(r)
        if r.get("scored"):
            out.append(r)
            continue
        start = pd.Period(r["T"], freq="M") + 1
        idx = [start + i for i in range(HORIZON)]
        if all(i in rets.index for i in idx):
            sub = rets.loc[idx]
            eq3 = float((1 + sub["eq"]).prod() - 1)
            bd3 = float((1 + sub["bd"]).prod() - 1)
            pred_eq = r["regime"] in ("회복", "확장")
            w = json.loads(r["weights"])
            m1 = rets.loc[start]
            r.update(scored=datetime.now(timezone.utc).strftime("%Y-%m-%d"), eq_3m=round(eq3, 6),
                     bd_3m=round(bd3, 6), hit=int(pred_eq == (eq3 > bd3)),
                     strat_1m=round(w[0] * m1["eq"] + w[1] * m1["bd"] + w[2] * m1["cs"], 6),
                     b6040_1m=round(0.6 * m1["eq"] + 0.4 * m1["bd"], 6))
        out.append(r)
    return out
