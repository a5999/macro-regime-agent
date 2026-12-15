"""한국은행 ECOS Open API 클라이언트. 키는 환경변수 ECOS_API_KEY에서만 읽는다."""
import os
import time

import requests

from . import keys

BASE = "https://ecos.bok.or.kr/api"


def _key():
    return keys.get("ECOS_API_KEY")


def statistic_search(stat_code, cycle, start, end, item="", n=100000):
    """cycle: D(YYYYMMDD) / M(YYYYMM) / Q / A. 반환: (rows, raw_bytes)."""
    url = f"{BASE}/StatisticSearch/{_key()}/json/kr/1/{n}/{stat_code}/{cycle}/{start}/{end}/{item}"
    for attempt in range(4):           # 호출 제한·일시 오류 시 30·60·120초 쉬고 재시도
        try:
            r = requests.get(url, timeout=60)
            r.raise_for_status()
            js = r.json()
            code = js.get("RESULT", {}).get("CODE", "")
            if code and code != "INFO-200" and attempt < 3 and "100" not in code:
                raise RuntimeError(code)
            break
        except (requests.RequestException, RuntimeError, ValueError):
            if attempt == 3:
                raise
            time.sleep(30 * 2 ** attempt)
    if "StatisticSearch" not in js:
        raise RuntimeError(f"ECOS 오류: {js.get('RESULT', js)}")
    rows = js["StatisticSearch"]["row"]
    return rows, r.content


def table_list(keyword=None):
    url = f"{BASE}/StatisticTableList/{_key()}/json/kr/1/10000/"
    js = requests.get(url, timeout=60).json()
    rows = js.get("StatisticTableList", {}).get("row", [])
    if keyword:
        rows = [x for x in rows if keyword in x.get("STAT_NAME", "")]
    return rows


def item_list(stat_code):
    url = f"{BASE}/StatisticItemList/{_key()}/json/kr/1/10000/{stat_code}"
    js = requests.get(url, timeout=60).json()
    return js.get("StatisticItemList", {}).get("row", [])


def to_date(t, cycle):
    if cycle == "D":
        return f"{t[:4]}-{t[4:6]}-{t[6:8]}"
    if cycle == "M":
        return f"{t[:4]}-{t[4:6]}-01"
    raise ValueError(cycle)


def fetch_into(store, series, start, end):
    cycle = series.freq
    s = start.replace("-", "")[: 8 if cycle == "D" else 6]
    e = end.replace("-", "")[: 8 if cycle == "D" else 6]
    rows, raw = statistic_search(series.code, cycle, s, e, series.item or "")
    out = []
    for r in rows:
        v = r.get("DATA_VALUE")
        if v in (None, "", "-"):
            continue
        out.append((to_date(r["TIME"], cycle), float(v), None, None))
    return store.put_observations(series.sid, out, "ecos", raw), len(out)
