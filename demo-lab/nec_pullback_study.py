"""Independent NEC-type historical shadow replay. Python stdlib, no live orders."""
from pathlib import Path
from datetime import date, timedelta
from statistics import mean, median
import argparse
import hashlib
import json
import math

HOLIDAYS = {
    "JP": {
        2023: "08-11 09-18 10-09 11-03 11-23",
        2024: "01-01 01-02 01-03 01-08 02-12 02-23 03-20 04-29 05-03 05-06 07-15 08-12 09-16 09-23 10-14 11-04 12-31",
        2025: "01-01 01-02 01-03 01-13 02-11 02-24 03-20 04-29 05-05 05-06 07-21 08-11 09-15 09-23 10-13 11-03 11-24 12-31",
        2026: "01-01 01-02 01-12 02-11 02-23 03-20 04-29 05-04 05-05 05-06 07-20 08-11 09-21 09-22 09-23 10-12 11-03 11-23 12-31",
    },
    "US": {
        2023: "09-04 11-23 12-25",
        2024: "01-01 01-15 02-19 03-29 05-27 06-19 07-04 09-02 11-28 12-25",
        2025: "01-01 01-09 01-20 02-17 04-18 05-26 06-19 07-04 09-01 11-27 12-25",
        2026: "01-01 01-19 02-16 04-03 05-25 06-19 07-03 09-07 11-26 12-25",
    },
}
FOLDS = [("2024-01-01", "2024-12-31"), ("2025-01-01", "2025-12-31"), ("2026-01-01", "2026-12-18")]

def sessions(market):
    d, end = date(2023, 8, 1), date(2026, 12, 18)
    while d <= end:
        key = d.isoformat()
        if d.weekday() < 5 and key[5:] not in HOLIDAYS[market][d.year].split():
            yield key
        d += timedelta(days=1)

def valid(r):
    return r is not None and len(r) == 6 and all(type(x) in (int,float) and math.isfinite(x) and x > 0 for x in r[1:]) and r[3] <= min(r[1],r[4]) <= max(r[1],r[4]) <= r[2]

def clean(rows):
    # Do not repair unexplained discontinuities, including vendor scale changes around splits.
    return bool(rows) and all(map(valid,rows)) and all(.7 <= b[1]/a[4] <= 1.3 for a,b in zip(rows,rows[1:]))

def load_rows(cache, symbol, days):
    path = cache / (symbol + ".json")
    if not path.exists():
        return [None for _ in days], {"missing_file":True}
    raw = path.read_bytes()
    seq = json.loads(raw)
    keys = [r[0] for r in seq]
    if sorted(set(keys)) != keys:
        raise ValueError(symbol + ": invalid dates")
    lo,hi = days[0],days[-1]
    outside = sorted(set(k for k in keys if lo<=k<=hi)-set(days))
    if outside:
        raise ValueError(symbol + ": unexpected venue dates " + repr(outside))
    lookup = dict(zip(keys,seq))
    rows = [lookup.get(d) for d in days]
    unusual = [j for j,(a,b) in enumerate(zip(rows,rows[1:]),1) if valid(a) and valid(b) and not .7<=b[1]/a[4]<=1.3]
    return rows, {"sha256":hashlib.sha256(raw).hexdigest(),"missing_or_invalid":sum(not valid(r) for r in rows),"large_open_discontinuities":[days[j] for j in unusual]}

def flags(a, b):
    """Return core, structure, RS, sortable relative strength. No future bars."""
    if len(a)!=84 or len(b)!=84 or not clean(a) or not clean(b):
        return None
    c = [r[4] for r in a]
    ma20,ma50 = mean(c[-20:]),mean(c[-50:])
    pivot=max(r[2] for r in a[-11:-1])
    core=(ma20 <= c[-1] <= min(1.05*ma20,pivot) and c[-1]>=ma50 and ma50>=.995*mean(c[-55:-5]) and c[-1]<1.07*c[-2] and c[-1]<1.15*c[-6])
    f,s = a[-10:-5],a[-5:]
    h0,h1=max(r[2] for r in f),max(r[2] for r in s)
    l0,l1=min(r[3] for r in f),min(r[3] for r in s)
    shape=(l1>l0 and 0<h1-l1<=.85*(h0-l0) and .90*h0<=l1<=.99*h0 and median(r[5] for r in s)<=.9*median(r[5] for r in f))
    ratio = [x/y[4] for x,y in zip(c,b)]
    rs21=ratio[-1]/ratio[-22]-1
    rs=(rs21>0 and ratio[-1]>ratio[-64] and rs21>ratio[-22]/ratio[-43]-1)
    return core,shape,rs,rs21

def outcome(a,b,i):
    if not clean(a[i-19:i+11]) or not clean(b[i:i+11]):
        return None
    pivot=max(r[2] for r in a[i-10:i])
    stop=min(r[3] for r in a[i-9:i+1])
    hit=False
    for j in range(i+1,i+11):
        c=a[j][4]
        if c<stop:
            break
        if c>pivot and a[j][5]>mean(r[5] for r in a[j-20:j]):
            hit=True
            break
    mult=a[i+10][4]/a[i+1][1]
    bench=b[i+10][4]/b[i+1][1]
    return [int(hit), *((mult*(1-fee)/(1+fee)-bench)*100 for fee in (.001,.002))]

def ranked(rows,n):
    return [x[0] for x in sorted(rows,key=lambda x:(-x[1],x[0]))[:n]]

def entrants(history, i, arm):
    if i<5 or any(x is None for x in history[i-5:i+1]):
        return False
    def qualifies(row):
        c,s,r,_=row
        return (c,c and s,c and s and r)[arm]
    return qualifies(history[i]) and not any(qualifies(x) for x in history[i-5:i])

def replay(market, basket, cache):
    days=list(sessions(market))
    bm=basket["benchmark"]
    names=sorted(set(basket["symbols"])-{"6701.T"})
    if bm != {"US":"IWB","JP":"1306.T"}[market]:
        raise ValueError("research benchmark does not match the registration")
    tape={s:load_rows(cache,s,days) for s in [bm,*names]}
    b=tape[bm][0]
    fs={s:[flags(tape[s][0][max(0,i-83):i+1],b[max(0,i-83):i+1]) for i in range(len(days))] for s in names}
    answer={}
    for start,end in FOLDS:
        idx=[i for i,d in enumerate(days) if start<=d<=end]
        total=len(idx); covered=0; counts=[0,0,0]; segments=[0,0,0,0]
        paired=[]; overlap=0; slots=0; invalid=0
        for i in idx:
            known=[s for s in names if all(x is not None for x in fs[s][i-5:i+1])]
            if len(known)<math.ceil(.8*len(names)):
                continue
            covered+=1
            sets=[[(s,fs[s][i][3]) for s in known if entrants(fs[s],i,arm)] for arm in range(3)]
            counts=[n+len(x) for n,x in zip(counts,sets)]
            segments[2*bool(sets[0])+bool(sets[2])]+=1
            n=min(2,len(sets[0]),len(sets[2]))
            if not n or i+10>idx[-1]: continue
            cs,ns=ranked(sets[0],n),ranked(sets[2],n)
            v={s:outcome(tape[s][0],b,i) for s in set(cs+ns)}
            if any(x is None for x in v.values()):
                invalid+=1
                continue
            paired.append([days[i],*[mean(v[s][k] for s in ss) for ss in (cs,ns) for k in range(3)]])
            overlap+=len(set(cs)&set(ns))
            slots+=n
        unequal_dates=sum(1 for x in paired if x[1:] != x[1:1+3]*2)
        summary=[mean(x[j] for x in paired) for j in range(1,7)] if paired else None
        answer[start[:4]]={"scheduled_dates":total,"covered_dates":covered,"counts_first_appearances_core_shape_nec":counts,"date_counts_neither_nec_only_core_only_both":segments,"complete_paired_dates":len(paired),"paired_slots_per_arm":slots,"shared_slots":overlap,"invalid_matched_endpoint_dates":invalid,"differing_outcome_dates":unequal_dates,"summary_core_then_nec_hit_rate_net_excess_10_20bp":summary}
    return {"benchmark":bm,"n_names":len(names),"input_checks":{s:p[1] for s,p in tape.items()},"folds":answer}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--cache",type=Path,required=True)
    p.add_argument("--universe",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    u=json.loads(a.universe.read_text())
    result={market:replay(market,u[market],a.cache) for market in ("JP","US")}
    a.output.write_text(json.dumps(result,indent=2)+"\n")

if __name__=="__main__": main()
