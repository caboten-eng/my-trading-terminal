"""Pre-registered absorption-v1 exploratory event study; not a funded backtest."""
import argparse,collections,datetime,hashlib,json,pathlib,random,statistics
from paper import bars,valid,tradable
P=pathlib.Path(__file__).resolve().parent
END='2026-12-11'
def bootstrap(y):
 if len(y)<20:return None
 rng=random.Random(20261212);n=len(y);z=[]
 for _ in range(1000):
  v=[]
  while len(v)<n:
   i=rng.randrange(n);v.extend(y[(i+k)%n] for k in range(5))
  z.append(statistics.mean(v[:n]))
 return [sorted(z)[25],sorted(z)[974]]
def stats(obs,k,cost):
 # equal weight across event dates; within each date across eligible signal names
 g=collections.defaultdict(list)
 def net(x):return (1+x)*(1-cost)/(1+cost)-1
 for d,r,b,c in obs:
  cmp=b if k=='benchmark' else c
  if cmp is not None:g[d].append((net(r),net(cmp)))
 n=sum(map(len,g.values()))
 if not n:return dict(signal_count=0,signal_dates=0,excess_date_mean=None,excess_date_block_bootstrap_95ci=None)
 date=[statistics.mean(x-y for x,y in g[d]) for d in sorted(g)]
 return dict(signal_count=n,signal_dates=len(g),excess_date_mean=statistics.mean(date),
  strategy_date_mean=statistics.mean(statistics.mean(x for x,_ in v) for v in g.values()),
  control_date_mean=statistics.mean(statistics.mean(y for _,y in v) for v in g.values()),
  excess_trade_mean=statistics.mean(x-y for v in g.values() for x,y in v),
  excess_date_block_bootstrap_95ci=bootstrap(date))
def bad_step(a,b):
 # Exclude scale discontinuities, not just bad adjacent return pairs. A signal
 # using an ATR contaminated by a scale break is also excluded.
 return not (.55 <= b[1]/a[4] <= 1.8 and .55 <= b[4]/a[4] <= 1.8)
def study(cache,cfg):
 bench={d:r for d,r in bars(cache,cfg['benchmark']).items() if d<=END and valid(r)};days=list(bench)
 picks=collections.defaultdict(list); controls=collections.defaultdict(list)
 coverage={};counts=collections.Counter();shock=set()
 for s in sorted(cfg['symbols']):
  data=bars(cache,s)
  raw=[(d,r) for d,r in data.items() if d<=END]
  if not raw: continue
  coverage[s]=dict(start=raw[0][0],end=raw[-1][0],rows=len(raw),sha256=hashlib.sha256(json.dumps(raw,separators=(',',':')).encode()).hexdigest())
  for i in range(21,len(days)):
   d=days[i];prev=days[i-1]
   if bad_step(bench[prev],bench[d]) or bench[d][4]/bench[prev][4]-1>-.01:continue
   shock.add(d);lb=days[i-21:i];r=data.get(d)
   if not tradable(r) or not all(valid(data.get(k)) for k in lb):continue
   seq=lb+[d]
   if any(bad_step(data[x],data[y]) for x,y in zip(seq,seq[1:])):counts['scale_discontinuity_signal_window']+=1;continue
   pc=data[prev][4];atr=statistics.mean(max(data[y][2]-data[y][3],abs(data[y][2]-data[x][4]),abs(data[y][3]-data[x][4])) for x,y in zip(lb,lb[1:]))
   if atr<=0 or r[1]-pc>-.5*atr or r[4]>pc:continue
   signal=(r[4]-r[3])/(r[2]-r[3])>=.75
   if signal:counts['signals_before_outcome_checks']+=1
   if i+5>=len(days):
    if signal:counts['unmatured_signals']+=1
    continue
   held=days[i+1:i+6];d1,d5=held[0],held[-1]
   if not all(valid(data.get(k)) for k in held) or not tradable(data.get(d1)) or not tradable(data.get(d5)):
    if signal:counts['missing_or_untradable_forward_bars']+=1
    continue
   span=[d]+held
   if any(bad_step(bench[x],bench[y]) or bad_step(data[x],data[y]) for x,y in zip(span,span[1:])):
    if signal:counts['scale_discontinuity_forward_window']+=1
    continue
   (picks if signal else controls)[d].append((data[d5][4]/data[d1][1]-1,bench[d5][4]/bench[d1][1]-1))
 obs=[(d,r,b,statistics.mean(x for x,_ in controls[d]) if controls[d] else None) for d,rr in sorted(picks.items()) for r,b in rr]
 return dict(benchmark=cfg['benchmark'],requested_symbols=len(cfg['symbols']),covered_symbols=len(coverage),per_symbol_availability=coverage,benchmark_start=days[0] if days else None,benchmark_end=days[-1] if days else None,
  shock_dates=len(shock),signals=len(obs),same_date_control_dates=sum(bool(controls[d]) for d in picks),outcome_availability=dict(counts),
  net_returns_fraction={str(bp):{k:stats(obs,k,bp/20000) for k in ('benchmark','same_date_weak_gap')} for bp in (20,40)})
def main():
 p=argparse.ArgumentParser();p.add_argument('--cache',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 u=json.loads((P/'universe.json').read_text())
 out=dict(experiment='absorption_v1',status='exploratory',cutoff=END,generated_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
  rule='Benchmark -1% or worse, negative gap >= half trailing ATR20, finishes in top quarter of range but no higher than prior close; next open to fifth close.',
  control='Same-date weak-gap names failing only the close-location rule, or benchmark on identical holding dates. Modeled round-trip cost on both legs.',
  limitations=['Current curated surviving universe: no point-in-time membership, delisting returns, or untouched historical holdout.', 'Missing/untradable returns and windows crossing a price-scale discontinuity are excluded and counted; may bias results. E.g. 1306.T appears on a mismatched scale on March 30–31, 2026 around its split.', 'Price-only OHLC, does not model market impact or dividends. Not a capital-constrained portfolio test.', 'Five-shock-date block bootstrap is descriptive; no interval below 20 dates.'],
  markets={m:study(a.cache,x) for m,x in u.items()})
 a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
 print(json.dumps({m:{k:v[k] for k in ('covered_symbols','signals','same_date_control_dates','net_returns_fraction')} for m,v in out['markets'].items()}))
if __name__=='__main__':main()
