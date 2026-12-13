"""Small date-gated Yahoo chart input check for the SEC identity pilot; no returns."""
import argparse
from datetime import date, datetime, timedelta
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
from zoneinfo import ZoneInfo

NY=ZoneInfo("America/New_York")
FIRST=date(2025,5,28)
LAST=date(2025,6,30)
CLOSURES={date(2025,6,19)}  # NYSE holiday within this fixed pilot only.


def sessions_in_pilot():
    return [d for i in range((LAST-FIRST).days+1)
            if (d:=FIRST+timedelta(days=i)).weekday()<5 and d not in CLOSURES]


def chart(raw,symbol):
    r=json.loads(raw)["chart"]["result"][0]
    expected_type="ETF" if symbol=="SPY" else "EQUITY"
    if (r["meta"]["symbol"],r["meta"]["currency"],r["meta"]["instrumentType"])!=(symbol,"USD",expected_type):
        raise ValueError("Chart identity mismatch")
    d=lambda t:datetime.fromtimestamp(t,NY).date()
    q=r["indicators"]["quote"][0]
    adjusted=r["indicators"]["adjclose"][0]["adjclose"]
    index={}
    duplicates=set()
    for i,t in enumerate(r["timestamp"]):
        day=d(t)
        if day>LAST:continue
        if day in index:duplicates.add(day)
        values=[q[k][i] for k in ("open","high","low","close","volume")]+[adjusted[i]]
        ok=all(isinstance(a,(int,float)) and isfinite(a) and a>0 for a in values)
        o,h,l,c,_,_=values
        index[day]=bool(ok and l<=min(o,c)<=max(o,c)<=h)
    return (set(day for day,ok in index.items() if ok and day not in duplicates),
            [d(v["date"]).isoformat() for v in r.get("events",{}).get("splits",{}).values() if FIRST<=d(v["date"])<=LAST])


def main():
    p=argparse.ArgumentParser();p.add_argument("--identity",type=Path,required=True);p.add_argument("--bars",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True);a=p.parse_args()
    i=json.loads(a.identity.read_text())
    if i["session"]!=FIRST.isoformat():
        raise ValueError("Wrong fixed pilot")
    sessions=sessions_in_pilot()
    spy=(a.bars/"SPY.json").read_bytes()
    good,_=chart(spy,"SPY")
    warm=sorted(d for d in good if d<FIRST)[-63:]
    if len(warm)!=63 or not set(sessions)<=good:
        raise ValueError("Benchmark dates missing")
    rows=[]
    for r in i["rows"]:
        sym=r.get("ticker")
        b={"cusip":r["cusip"],"ticker":sym}
        rows.append(b)
        if not sym:
            b["status"]="identity_unverified";continue
        try:
            raw=(a.bars/(sym+".json")).read_bytes()
            valid,splits=chart(raw,sym)
            b.update(sha256=sha256(raw).hexdigest(),usable_days=len(set(sessions)&valid),
                     usable_warmup=len(set(warm)&valid),splits_in_pilot=splits,status="read")
        except (OSError,ValueError,TypeError,KeyError,IndexError):
            b["status"]="price_unverified"
    complete=[b for b in rows if b.get("usable_days")==len(sessions) and b.get("usable_warmup")==63]
    result=dict(window=[FIRST.isoformat(),LAST.isoformat()],sessions=len(sessions),
                benchmark_sha256=sha256(spy).hexdigest(),
                warmup_sessions_expected=63,complete_ids=len(complete),eligible_ids=i["eligible"],rows=rows)
    a.out.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")

if __name__=="__main__":main()
