"""Exploratory historical replay of isolated paper rules, no writes to forward books."""
import argparse
from bisect import bisect_left
from datetime import date,timedelta
import hashlib,json,statistics
from pathlib import Path
import paper
START='2026-04-02'
END='2026-12-11'
CLOSED={
 'JP':set('04-29 05-04 05-05 05-06 07-20 08-11 09-21 09-22 09-23 10-12 11-03 11-23'.split()),
 'US':set('04-03 05-25 06-19 07-03 09-07 11-26'.split()),
}
def days(m):
 d=date.fromisoformat(START)
 while d<=date.fromisoformat(END):
  if d.weekday()<5 and d.isoformat()[5:] not in CLOSED[m]:yield d.isoformat()
  d+=timedelta(days=1)

def simulate(cache,m,u,rate):
 benchmark=u['benchmark'];lots=u['symbols'];market=paper.bars(cache,benchmark)
 targets=list(days(m))
 bars={s:paper.bars(cache,s) for s in lots}
 events={s:paper.read(cache/f'{s}.events') if (cache/f'{s}.events').exists() else [] for s in lots}
 splits={s:[e['session'] for e in ev if e['kind']=='splits' and e['session']>=START] for s,ev in events.items()}
 splits={s:d for s,d in splits.items() if d}
 eligible={s:v for s,v in lots.items() if s not in splits and (cache/f'{s}.events').exists() and bars[s]}
 inputs=[benchmark,*eligible]+(['JPY=X'] if m=='US' else [])
 digest={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for s in inputs for f in (cache/f'{s}.json',cache/f'{s}.events') if f.exists()}
 if len(eligible)<.8*len(lots):raise ValueError(f'{m}: insufficient audited symbol coverage {len(eligible)}/{len(lots)}')
 actual=[d for d in market if START<=d<=END]
 if actual!=targets:raise ValueError(f'{m}: benchmark calendar mismatch: {sorted(set(targets)^set(actual))}')
 if any(not paper.valid(market[d]) for d in targets):raise ValueError(f'{m}: invalid benchmark bar')
 dates=list(market);prior=next((d for d in reversed(dates) if d<START),None)
 if prior is None:raise ValueError(f'{m}: missing benchmark baseline')
 fx=paper.bars(cache,'JPY=X') if m=='US' else {}
 fdates=[d for d,r in fx.items() if paper.price(r,4)]
 def earlier(d):
  i=bisect_left(fdates,d)-1
  if i<0 or (date.fromisoformat(d)-date.fromisoformat(fdates[i])).days>7:raise ValueError(f'{d}: missing prior FX')
  return fx[fdates[i]][4]
 fx0=earlier(START) if m=='US' else 1
 results={}
 original=paper.COST;paper.COST=rate
 try:
  for key in paper.RULES:
   book=paper.seed(m,key);book['curve'][0]['date']=prior
   curve=[];error=None
   for d in targets:
    try:
     ix=dates.index(d)
     if not .55<=market[d][4]/market[dates[ix-1]][4]<=1.8:raise ValueError(f'{d}: benchmark scale discontinuity')
     fxmark=(paper.FX0*earlier(d)/fx0) if m=='US' else 1
     k=paper.step(book,d,dates,market,bars,events,eligible,fxmark,market[prior][4])
    except (AssertionError,ValueError) as e:
     error=str(e);break
    curve.append(dict(**book['curve'][-1],cash=book['cash'],positions=len(book['positions']),covered=k))
   peak=book['initial_cash'];dd=0
   for x in curve:
    peak=max(peak,x['nav']);dd=min(dd,x['nav']/peak-1)
   last=curve[-1] if curve else None
   results[key]=dict(completed=error is None,error=error,last_session=last['date'] if last else None,
       return_local=last['nav']/book['initial_cash']-1 if last else None,
       return_jpy=last['nav_jpy']/book['initial_jpy']-1 if last else None,
       benchmark_price_return=last['benchmark']/100-1 if last else None,max_drawdown=dd if curve else None,
       utilization=statistics.mean(1-x['cash']/x['nav'] for x in curve) if curve else None,
       buys=sum(t['side']=='BUY' for t in book['trades']),sells=sum(t['side']=='SELL' for t in book['trades']),
       curve=curve,trades=book['trades'],skips=book['skips'])
 finally:
  paper.COST=original
 return dict(symbols=len(eligible),requested_symbols=len(lots),splits_excluded=splits,benchmark=benchmark,inputs_sha256=digest,strategies=results)

def main():
 p=argparse.ArgumentParser();p.add_argument('--cache',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
 u=paper.read(paper.P/'universe.json');out=dict(start=START,end=END,status='exploratory_fixed_survivors',results={})
 for rate in (.001,.002):
  results=out['results'][str(int(rate*10000))]={}
  for m,row in u.items():
   try:results[m]=simulate(a.cache,m,row,rate)
   except (ValueError,KeyError) as e:results[m]={'error':str(e)}
 a.out.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
