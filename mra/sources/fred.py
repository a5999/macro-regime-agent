"""FRED / ALFRED 클라이언트. 키는 환경변수 FRED_API_KEY에서만 읽는다.

vintage=True면 realtime 전체 구간을 받아 관측값마다 유효 기간(realtime_start~end)을 저장한다.
"""
import os

import requests

BASE = "https://api.stlouisfed.org/fred/series/observations"


def fetch_into(store, series, start, end):
    key = os.environ.get("FRED_API_KEY")
    if not key:
        raise RuntimeError("환경변수 FRED_API_KEY가 없습니다.")
    params = {"series_id": series.code, "api_key": key, "file_type": "json",
              "observation_start": start, "observation_end": end, "limit": 100000}
    if series.vintage:
        params.update(realtime_start="1776-07-04", realtime_end="9999-12-31")
    out, raws, offset = [], b"", 0
    while True:
        params["offset"] = offset
        r = requests.get(BASE, params=params, timeout=120)
        r.raise_for_status()
        js = r.json()
        raws += r.content
        obs = js.get("observations", [])
        for o in obs:
            if o["value"] == ".":
                continue
            rs = o["realtime_start"] if series.vintage else None
            re_ = o["realtime_end"] if series.vintage else None
            out.append((o["date"], float(o["value"]), rs, re_))
        offset += len(obs)
        if offset >= int(js.get("count", 0)) or not obs:
            break
    return store.put_observations(series.sid, out, "fred", raws), len(out)
