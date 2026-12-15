import json

import pandas as pd

from mra.score import score_rows


def _rets():
    idx = pd.period_range("2026-01", "2026-06", freq="M")
    return pd.DataFrame({"eq": [0.02] * 6, "bd": [0.0] * 6, "cs": [0.001] * 6}, index=idx)


def test_scores_only_when_horizon_complete_and_keeps_call():
    rows = [
        {"T": "2026-01-31", "regime": "회복", "weights": json.dumps([0.8, 0.2, 0.0]), "scored": ""},
        {"T": "2026-05-31", "regime": "둔화", "weights": json.dumps([0.3, 0.7, 0.0]), "scored": ""},
    ]
    out = score_rows(rows, _rets())
    assert out[0]["hit"] == 1 and out[0]["scored"]
    assert abs(out[0]["strat_1m"] - 0.016) < 1e-12
    assert not out[1]["scored"]          # 6월까지 자료뿐 → 6~8월 미완
    assert out[1]["regime"] == "둔화"


def test_already_scored_rows_untouched():
    rows = [{"T": "2026-01-31", "regime": "둔화", "weights": "[0,1,0]", "scored": "2026-05-01", "hit": "1"}]
    assert score_rows(rows, _rets()) == rows
