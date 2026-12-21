"""Freeze signal-only VCP v3 observations. Never read/scout future outcomes."""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
from paper import EARLY_CLOSES, official_sessions
from vcp_formation_rank import assess, rerank
from vcp_formation_study import ROOT, exchange_grid, metrics, read_rows, valid_bar
from vcp_formation_v3 import assess_dated, rerank_v3

VERSION = "212cb7cb6c6d698f37f09afb562c68009830e5c8"
MANIFEST = ROOT / "studies/vcp-formation-shadow-v2-broad-manifest.json"
START = "2026-12-21"
TZ = {"JP": "Asia/Tokyo", "US": "America/New_York"}
OPEN = {"JP": dt.time(9), "US": dt.time(9, 30)}
VERIFIED = {"JP": dt.time(16), "US": dt.time(16, 30)}

def window(market, day, now):
    if now.tzinfo is None or day < START:
        raise ValueError("Need aware capture time and an eligible prospective date")
    end = (dt.date.fromisoformat(day) + dt.timedelta(days=12)).isoformat()
    days = list(official_sessions(market, day, end))
    if not days or days[0] != day or len(days) < 2:
        raise ValueError("No current or next official session")
    zone = ZoneInfo(TZ[market])
    first = dt.datetime.combine(dt.date.fromisoformat(day),
        EARLY_CLOSES.get(market, {}).get(day, VERIFIED[market]), zone)
    last = dt.datetime.combine(dt.date.fromisoformat(days[1]), OPEN[market], zone)
    if not first <= now < last:
        raise ValueError("Outside prospective window; never backfill")
    return last

def rank_day(grid, histories, split_dates):
    if len(grid) < 253 or grid != sorted(set(grid)):
        raise ValueError("Invalid official session grid")
    info = {s:metrics(bars[-253:]) for s,bars in histories.items()
            if len(bars) == len(grid) and all(x is not None for x in bars[-253:])}
    if len(info) < 48:
        raise ValueError(f"Few eligible names: {len(info)}/60")
    rs = (pd.Series({s:m[0] for s,m in info.items()}, dtype=float)
          .rank(pct=True).mul(99).round().clip(1,99))
    old, shadow, records = {}, {}, {}
    for s,(_,trend,pivot,dist,fresh,w,v) in info.items():
        if not (trend and rs[s] >= 70 and fresh and 0 <= dist <= 5 and (w or v)):
            continue
        b = histories[s][-80:]
        v2 = assess(b)
        v3 = assess_dated(list(zip(grid[-80:],b)),grid,split_dates[s])
        if v2 is None or v3 is None:
            raise ValueError(f"Candidate {s} is not safely scoreable; no prospective observation")
        old[s], shadow[s] = (int(rs[s]),v2),(int(rs[s]),v3)
        records[s] = dict(rs=int(rs[s]), v2_score=v2.score, v3_score=v3.score,
                          v3_class=v3.reason, distance_pct=dist)
    baseline = sorted(records,key=lambda s:(-records[s]['rs'],s))[:2]
    v2 = rerank(old)[:2]
    v3 = rerank_v3(shadow)[:2]
    assert len(baseline) == len(v2) == len(v3)
    return dict(eligible=sorted(info), candidates=records, rs_top=baseline,
                v2_top=v2, v3_top=v3, early_slots=sum(not shadow[s][1].forming for s in v3))

def capture(cache, market, day, now, output):
    cutoff = window(market, day, now)
    raw = MANIFEST.read_bytes()
    roster = json.loads(raw)["universe"][market]["symbols"]
    if len(roster) != 60:
        raise ValueError("Frozen roster must have its original size")
    grid = exchange_grid(market) + list(official_sessions(market,"2026-12-12",day))
    if not grid or grid[-1] != day:
        raise ValueError("Wrong market session")
    bm = {"JP":"1306.T","US":"SPY"}[market]
    benchmark, bench_sha, _ = read_rows(cache/f"{bm}.json",grid)
    if not valid_bar(benchmark[-1]):
        raise ValueError("Vendor benchmark did not verify the latest official session")
    histories, splits, hashes = {}, {}, {}
    for s in roster:
        p, e = cache/f"{s}.json", cache/f"{s}.events"
        if not p.is_file() or not e.is_file():
            continue
        events = e.read_bytes()
        bars, digest, _ = read_rows(p,grid)
        # The acquisition tape must be clipped at the completed regular session.
        dates = [row[0] for row in json.loads(p.read_bytes())]
        if not dates or dates[-1] != day or dates != sorted(set(dates)):
            continue
        actions = json.loads(events)
        if any(a['session'] > day for a in actions):
            raise ValueError("Acquisition tape contains future actions")
        histories[s] = bars
        splits[s] = {a['session'] for a in actions if a['kind']=="splits"}
        hashes[s] = dict(bars=digest, actions=hashlib.sha256(events).hexdigest())
    result = rank_day(grid,histories,splits)
    result.update(market=market,session=day,method_commit=VERSION,
                  captured_utc=now.astimezone(dt.timezone.utc).isoformat(),
                  github_publish_deadline_utc=cutoff.astimezone(dt.timezone.utc).isoformat(),
                  manifest_sha256=hashlib.sha256(raw).hexdigest(),
                  benchmark=bm, benchmark_input_sha256=bench_sha,
                  input_hashes=hashes, requested=60, source="Yahoo regular daily chart")
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open("x") as f:
        f.write(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n")
    return result

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cache",type=Path,required=True)
    p.add_argument("--market",choices=TZ,required=True)
    p.add_argument("--day",required=True)
    p.add_argument("--out",type=Path,required=True)
    a = p.parse_args()
    v = capture(a.cache,a.market,a.day,dt.datetime.now(dt.timezone.utc),a.out)
    print(json.dumps({k:v[k] for k in ("market","session","rs_top","v2_top","v3_top","early_slots")}))
    print(f"eligible={len(v['eligible'])}/60; candidates={len(v['candidates'])}")
if __name__ == "__main__":
    main()
