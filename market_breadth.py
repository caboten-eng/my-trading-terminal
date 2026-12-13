"""Snapshot of US primary-listed common shares using public TradingView screener data."""
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from math import isfinite
from zoneinfo import ZoneInfo
import json
import urllib.request

SOURCE = "https://scanner.tradingview.com/america/scan"
EXCHANGES = ("NASDAQ", "NYSE", "AMEX")
FIELDS = ("name", "close", "price_52_week_high", "price_52_week_low",
          "exchange", "typespecs", "is_primary", "time", "first_bar_time")
NY = ZoneInfo("America/New_York")

def number(x):
    return type(x) in (float, int) and isfinite(x) and x > 0

def session(ts):
    return datetime.fromtimestamp(ts, NY).date() if type(ts) in (int, float) and isfinite(ts) and 0 < ts < 4102444800 else None

def summarize(payload, target):
    target = date.fromisoformat(target)
    rows = payload.get("data", [])
    total = payload.get("totalCount")
    if not isinstance(total, int) or total != len(rows) or total < 2500:
        raise ValueError(f"incomplete market response: {len(rows)}/{total}")
    fresh = Counter()
    counts = {e: dict(eligible=0, high=0, low=0) for e in EXCHANGES}
    seen = set()
    for row in rows:
        key = row["s"]
        if key in seen:
            raise ValueError(f"duplicate market row: {key}")
        seen.add(key)
        name, close, high, low, exch, specs, primary, stamp, first = row["d"]
        if exch not in counts or 'common' not in (specs or ()) or primary is not True:
            continue
        if session(stamp) != target:
            continue
        fresh[exch] += 1
        start = session(first)
        if start is None or start > target - timedelta(days=364):
            continue
        if not all(number(v) for v in (close, high, low)) or not low <= close <= high:
            continue
        x = counts[exch]
        x['eligible'] += 1
        x['high'] += close >= .95 * high
        x['low'] += close <= 1.05 * low
    if sum(fresh.values()) < .90 * total or any(fresh[e] == 0 for e in EXCHANGES):
        raise ValueError(f"stale market response: {sum(fresh.values())}/{total} for {target}")
    values = {k: sum(c[k] for c in counts.values()) for k in ("eligible","high","low")}
    if values['eligible'] < .60 * total:
        raise ValueError(f"insufficient 52-week history: {values['eligible']}/{total}")
    return dict(date=target.isoformat(), requested=total, current=sum(fresh.values()),
                **values, by_exchange=counts,
                source="TradingView", method="TV_US_COMMON_PRIMARY_52W_INTRADAY_EXTREMES_5PCT_V1")

def fetch(target):
    request = dict(filter=[
        dict(left="exchange", operation="in_range", right=list(EXCHANGES)),
        dict(left="type", operation="equal", right="stock"),
        dict(left="typespecs", operation="has", right="common"),
        dict(left="is_primary", operation="equal", right=True)],
        columns=list(FIELDS), sort=dict(sortBy="name", sortOrder="asc"), range=[0,10000])
    req = urllib.request.Request(SOURCE, data=json.dumps(request).encode(),
          headers={"Content-Type":"application/json", "User-Agent":"Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=18) as r:
        return summarize(json.load(r), target)
