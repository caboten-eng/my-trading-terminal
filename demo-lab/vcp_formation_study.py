"""Historical formation shadow, fixed research universe; output is aggregate only."""
import argparse, ast, csv, datetime as dt, hashlib, io, json, random
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean
from urllib.request import urlopen
import pandas as pd

from vcp_formation import compatible, evaluate, outcome, valid_bar

ROOT=Path(__file__).resolve().parent
END=dt.date(2026,12,11)
RULES=('legacy','legacy_and','shadow','shadow_ready')

def exchange_grid(market):
    start=dt.date(2022,1,1)
    md=(ROOT/'studies/ml-ranking-v1-nyse-arca-calendar-20261220.md').read_text()
    us=ast.literal_eval(md.split('\nH=',1)[1].split('\ntz=',1)[0])
    if market=='JP':
        raw=urlopen('https://www8.cao.go.jp/chosei/shukujitsu/syukujitsu.csv',timeout=15).read()
        closure={dt.date(*map(int,row[0].split('/'))) for row in list(csv.reader(io.StringIO(raw.decode('cp932'))))[1:] if row and row[0]}
        excluded=lambda d:d in closure or (d.month,d.day) in {(12,31),(1,1),(1,2),(1,3)}
    else:
        excluded=lambda d:d.strftime('%m-%d') in us[d.year].split()
    return [d.isoformat() for i in range((END-start).days+1) if (d:=start+dt.timedelta(days=i)).weekday()<5 and not excluded(d)]

def read_rows(path,grid):
    raw=path.read_bytes()
    rows={}
    known=set(grid)
    dropped=0
    for day,*r in json.loads(raw):
        if day in rows:
            raise ValueError(f'duplicate {path.name} {day}')
        rows[day]=tuple(r)
        if grid[0]<=day<=grid[-1] and day not in known:
            dropped+=1
    clean=[]
    for d in grid:
        r=rows.get(d)
        prev=rows.get(grid[len(clean)-1]) if clean else None
        clean.append(r if valid_bar(r) and (not valid_bar(prev) or compatible(prev,r)) else None)
    return clean,hashlib.sha256(raw).hexdigest(),dropped

def metrics(b):
    _,h,l,c,v=zip(*b)
    p=[c[i] for i in (-1,-64,-127,-190,-253)]
    raw=sum(w*(x/y-1) for w,x,y in zip((.4,.2,.2,.2),p,p[1:]))
    m50,m150,m200=(mean(c[-x:]) for x in (50,150,200))
    trend=c[-1]>m50>m150>m200 and m200>mean(c[-221:-21]) and c[-1]>=.75*max(c[-252:]) and c[-1]>=1.3*min(c[-252:])
    pivot=max(h[-21:-1])
    distance=round(100*(pivot-c[-1])/pivot,2)
    no_recent=not any(c[i]>max(h[i-20:i]) for i in range(len(h)-10,len(h)))
    def width(sl):
        return (max(h[sl])-min(l[sl]))/max(h[sl])
    width_down=width(slice(-5,None))<width(slice(-10,-5))
    volume_down=mean(v[-5:])<mean(v[-10:-5])
    return raw,trend,pivot,distance,no_recent,width_down,volume_down

def interval(a,b):
    # Moving 20-session block resampling, keeps overlapping names and outcomes on same date.
    N=len(a)
    if min(sum(x[1] for x in a),sum(x[1] for x in b))<20:
        return None
    seq=list(zip(a,b))
    rng=random.Random(20261221)
    vals=[]
    for _ in range(2000):
        sampled=[]
        while len(sampled)<N:
            i=rng.randrange(N-19)
            sampled.extend(seq[i:i+20])
        aa,bb=zip(*sampled[:N])
        gives=lambda q:(sum(c for c,n in q),sum(n for c,n in q))
        x,y=gives(aa);u,v=gives(bb)
        if y and v: vals.append(100*(x/y-u/v))
    if len(vals)<1900:return None
    vals.sort()
    return [round(vals[int((len(vals)-1)*p)],2) for p in (.025,.975)]

def run(cache, market, universe):
    grid=exchange_grid(market)
    symbols=list(universe['symbols'])
    scan={s:read_rows(cache/f'{s}.json',grid) for s in symbols}
    result={y:{'sessions':0,'panel_sizes':Counter(),'rules':{k:Counter() for k in RULES},'overlap':Counter()} for y in ('2024','2025','2026')}
    samples={y:{k:[] for k in RULES} for y in result}
    prev=set()
    for i,day in enumerate(grid):
        if i<252:continue
        pool={}
        for s,(bars,*_) in scan.items():
            b=bars[i-252:i+1]
            if all(x is not None for x in b):
                pool[s]=metrics(b)
        ranks=(pd.Series({s:m[0] for s,m in pool.items()},dtype=float).rank(pct=True)*99).round().clip(1,99)
        y=day[:4]
        out=result.get(y)
        if out:
            out['sessions']+=1
            out['panel_sizes'][len(pool)]+=1
        current=set()
        for s,(_,trend,pivot,dist,fresh,w,v) in pool.items():
            if not (trend and ranks[s]>=70 and fresh):continue
            bars=scan[s][0]
            shape=evaluate(bars[i-79:i+1])
            base=0<=dist<=5
            masks=(base and (w or v),base and w and v,shape.stage in ('FORMING','READY'),shape.stage=='READY')
            current.update((key,s) for key,passes in zip(RULES,masks) if passes)
        first=current-prev
        prev=current
        if not out:continue
        today={k:[0,0] for k in RULES}
        for rule,s in current:out['rules'][rule]['candidate_days']+=1
        old={s for k,s in first if k=='legacy'}
        new={s for k,s in first if k=='shadow'}
        out['overlap'].update({'both':len(old&new),'legacy_only':len(old-new),'shadow_only':len(new-old)})
        mature=i+15<len(grid) and grid[i+15][:4]==y
        for rule,s in first:
            c=out['rules'][rule];c['first']+=1
            if not mature:
                c['purged']+=1
                continue
            bars=scan[s][0]
            z=outcome(bars[i+1:i+16],pool[s][2],min(b[2] for b in bars[i-9:i+1]),[b[4] for b in bars[i-19:i+1]])
            c['unknown' if z is None else 'success' if z else 'failure']+=1
            if z is not None:
                today[rule][0]+=bool(z)
                today[rule][1]+=1
        for k in RULES:samples[y][k].append(tuple(today[k]))
    for y,out in result.items():
        for key in RULES:
            c=out['rules'][key]
            assert c['first']==sum(c[k] for k in ('purged','unknown','success','failure'))
            n=c['success']+c['failure']
            c['proxy_pct']=round(100*c['success']/n,1) if n else None
        for k in ('shadow','shadow_ready'):
            out[f'{k}_minus_legacy_95pp']=interval(samples[y][k],samples[y]['legacy'])
    return {'results':result,'symbol_count':len(symbols),'calendar_size':len(grid),'hashes':{s:scan[s][1] for s in symbols},'nonvenue_rows_removed':{s:scan[s][2] for s in symbols}}

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--cache',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    data=json.loads((ROOT/'universe.json').read_text())
    result={m:run(a.cache,m,u) for m,u in data.items()}
    a.output.write_text(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+'\n')

if __name__=='__main__':main()
