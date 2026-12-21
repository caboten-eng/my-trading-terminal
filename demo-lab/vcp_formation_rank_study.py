"""Retrospective equal-capacity VCP rank replay, not point-in-time validation."""
import argparse, json, random
from collections import Counter
from pathlib import Path
from statistics import mean
from math import ceil

import pandas as pd
from vcp_formation import outcome
from vcp_formation_rank import assess,rerank
from vcp_formation_study import ROOT,exchange_grid,metrics,read_rows

def blocks(deltas):
    if sum(d is not None and d!=0 for d in deltas)<20:return None
    rng=random.Random(20261221); n=len(deltas); vals=[]
    for _ in range(2000):
        sampled=[]
        while len(sampled)<n:
            start=rng.randrange(n-19)
            sampled.extend(deltas[start:start+20])
        d=[x for x in sampled[:n] if x is not None]
        if d:vals.append(mean(d)*100)
    vals.sort()
    return [round(vals[int(p*(len(vals)-1))],2) for p in (.025,.975)]

def run(cache,market,universe):
    grid=exchange_grid(market)
    src={s:read_rows(cache/f'{s}.json',grid) for s in universe['symbols'] if (cache/f'{s}.json').exists()}
    n_symbols=len(universe['symbols'])
    min_coverage=ceil(.8*n_symbols) if n_symbols>15 else 1
    years=('2024','2025','2026')
    summaries={y:Counter() for y in years}
    returns={y:[] for y in years}
    deltas={y:[] for y in years}
    for i,day in enumerate(grid):
        y=day[:4]
        if y not in years:continue
        o=summaries[y];o['calendar_dates']+=1
        deltas[y].append(None)
        info={}
        for s,(history,_,_) in src.items():
            bars=history[i-252:i+1]
            if len(bars)==253 and all(x is not None for x in bars):
                info[s]=metrics(bars)
        if len(info)<min_coverage:
            o['below_coverage_dates']+=1
            continue
        ranks=(pd.Series({s:m[0] for s,m in info.items()},dtype=float).rank(pct=True)*99).round().clip(1,99)
        candidates={}
        for s,(_,trend,_,dist,fresh,w,v) in info.items():
            if trend and ranks[s]>=70 and fresh and 0<=dist<=5 and (w or v):
                candidates[s]=(int(ranks[s]),assess(src[s][0][i-79:i+1]))
        o['candidate_legs_full']+=len(candidates)
        if not candidates:continue
        o['candidate_dates']+=1
        o['structural_flags_full']+=sum(a is not None and a.high_quality for _,a in candidates.values())
        if any(a is None for _,a in candidates.values()):
            o['unscoreable_dates']+=1
            continue
        if i+15>=len(grid) or grid[i+15][:4]!=y:
            o['purged_dates']+=1
            continue
        old=sorted(candidates,key=lambda s:(-candidates[s][0],s))[:2]
        new=rerank(candidates)[:2]
        assert len(old)==len(new) and set(new)<=candidates.keys()
        o['changed_selection_dates']+=set(old)!=set(new)
        o['same_leg_count']+=len(set(old)&set(new))
        o['slots_per_rule']+=len(old)
        future={}
        for s in set(old+new):
            bars=src[s][0]
            future[s]=outcome(bars[i+1:i+16],info[s][2],min(b[2] for b in bars[i-9:i+1]),[b[4] for b in bars[i-19:i+1]])
        if any(v is None for v in future.values()):
            o['unknown_label_dates']+=1
            continue
        a=mean(future[s] for s in old); b=mean(future[s] for s in new)
        returns[y].append((a,b))
        deltas[y][-1]=b-a
        o['paired_dates']+=1
    rows={}
    for y,o in summaries.items():
        r=returns[y]
        rows[y]=dict(o,baseline_pct=round(100*mean(a for a,b in r),2) if r else None,
                     shadow_pct=round(100*mean(b for a,b in r),2) if r else None,
                     difference_pp=round(100*mean(b-a for a,b in r),2) if r else None,
                     interval95_pp=blocks(deltas[y]))
    return {'results':rows,'requested':n_symbols,'available_files':len(src),'min_valid_symbols':min_coverage,'input_hashes':{s:src[s][1] for s in src}}

def main():
    p=argparse.ArgumentParser();p.add_argument('--cache',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--manifest',type=Path)
    a=p.parse_args()
    universe=json.loads(a.manifest.read_text())['universe'] if a.manifest else json.loads((ROOT/'universe.json').read_text())
    data={k:run(a.cache,k,v) for k,v in universe.items()}
    a.output.write_text(json.dumps(data,indent=2,sort_keys=True,allow_nan=False)+'\n')
if __name__=='__main__':main()
