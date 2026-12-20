# ML ranking v1: Japanese fixed-panel readiness audit

2026-12-20 JST. Uses the frozen fifteen names and the independently reconciled Tokyo grid in the [original audit](ml-ranking-v1-input-audit.md), the [registered study](ml-ranking-v1-method.md), and the [guarded 1306 price-only view](ml-ranking-v1-1306-derived-input-20261220.md). All 16 same-vendor series were downloaded afresh. These are **eligibility counts only**; no realized returns, model fitting, rankings, performance, ledger or production changes.

| Split | Sessions | Scoreable raw | Scoreable derived | After 5-session purge | Full cohort valid throughout next five sessions | Of full-path dates, any vendor distribution flag | Of full-path dates, any vendor split flag |
|---|---:|---:|---:|---:|---:|---:|---:|
| Train 2017–22 | 1,464 | 1,410 | 1,410 | 1,405 | 1,400 | 192 | 15 |
| Diagnose 2023–24 | 491 | 436 | 436 | 431 | 406 | 56 | 20 |
| Pseudo-holdout 2025–2026-12-11 | 472 | 406 | 472 | 467 | 457 | 65 | 15 |

The date-`t` gate requires 12 names with 64 valid venue sessions (verified OHLCV, positive range and adjacent scale thresholds) plus an eligible benchmark. Corrections recover 66 signal dates in this fresh snapshot; the old 407 count came from a different input audit. Future series availability is deliberately counted **after** date-`t` eligibility; it must not change the ranking cohort. Boundary check excludes five eligible signals per split, including the end of the holdout where labels cannot mature inside the frozen cutoff. The stricter diagnostic checks the entire next-five-session price path, not merely the required open/close endpoints. The 40 remaining path-incomplete dates (5/25/10) have 45 candidate-path flags, 10 OHLCV invalid and 35 single-price; counts are candidate-path scoped, can repeat a bar, and do not estimate unresolved exit rate. No filling missing prices or sliding trade dates.

Distribution and split flags come from vendor event metadata, not a verified corporate-action ledger. Ten stocks carry split/reverse-split events; 5803.T shares the 1306.T vendor event date and **must not** inherit its patch. Before any scoring, check boundary scale on each issuer split and whether any adjustment affected only part of the series, validate shareholder entitlement dates, and define exact open/close label-availability counts without selecting on hindsight. Any reported result remains a fixed-survivor exploratory test.

## Reproduce
Source code prints data-quality counts and hashes; no raw panel is republished. The external holiday CSV is pinned, current vendor prices are not; save new audit digests if returned data change.

```python
import csv, io, datetime as d, urllib.request as u, json, hashlib, math, concurrent.futures as f
from zoneinfo import ZoneInfo
tz=ZoneInfo('Asia/Tokyo')
keys=('open','high','low','close','volume')
def read(uri):
 return u.urlopen(u.Request(uri,headers={'User-Agent':'Mozilla/5.0'}),timeout=12).read()
def get(h):
 raw=read(f'https://query{h}.finance.yahoo.com/v8/finance/chart/1306.T?interval=1d&events=div,splits&range=10y')
 j=json.loads(raw)['chart']['result'][0]; assert j['meta']['exchangeTimezoneName']=='Asia/Tokyo'
 q=j['indicators']['quote'][0]; ds=[d.datetime.fromtimestamp(t,tz).date().isoformat() for t in j['timestamp']]
 assert len(ds)==len(set(ds)); rows={x:tuple(q[k][i] for k in keys) for i,x in enumerate(ds)}
 split=[(d.datetime.fromtimestamp(s['date'],tz).date().isoformat(),s['numerator'],s['denominator']) for s in j['events']['splits'].values()]
 return raw, rows, split

H={
'2026-03-26':(384.3,385.7,379.1,382.6,14377100),
'2026-03-27':(379.9,384.8,377.7,382.7,20778200),
'2026-03-30':(37,37.64,36.74,37.64,79754900),
'2026-03-31':(37.13,37.93,36.91,37.14,251780300),
'2026-04-01':(383.5,389.2,381.3,389.2,19862090),
'2026-04-02':(392.8,394.1,381.8,383,14557440),
'2026-04-03':(386.8,388.6,385,386.6,16726160)}
mut={'2026-03-30','2026-03-31'}
def derive(s,ev):
 if ev!=[('2026-03-30',10,1)]: raise ValueError('unexpected action')
 for day,ref in H.items():
  r=s.get(day)
  if not r or any(abs(a-b)>.0001 for a,b in zip(r[:4],ref[:4])) or r[4]!=ref[4]: raise ValueError(day)
 t=dict(s)
 for day in mut:
  o,h,l,c,v=t[day]; assert v%10==0
  t[day]=(o*10,h*10,l*10,c*10,v//10)
 assert {x for x in s if s[x]!=t[x]}==mut and s.keys()==t.keys()
 return t
hol=read('https://www8.cao.go.jp/chosei/shukujitsu/syukujitsu.csv')
assert hashlib.sha256(hol).hexdigest()=='cec37a743c96995cdb9cb52b685c9003634682a9b0e1a640a6b9b96881fe964a'
holiday={d.date(*(int(p) for p in line[0].split('/'))) for line in list(csv.reader(io.StringIO(hol.decode('cp932'))))[1:] if line and line[0]}
start=d.date(2016,12,19);stop=d.date(2026,12,11)
days=[start+d.timedelta(days=i) for i in range((stop-start).days+1)]
calendar=[x.isoformat() for x in days if x.weekday()<5 and x not in holiday and (x.month,x.day) not in {(12,31),(1,1),(1,2),(1,3)} and x.isoformat()!='2020-10-01']
assert len(calendar)==2436
from collections import Counter
symbols=[s+'.T' for s in '1605 1928 2502 4502 5803 6501 6701 6758 6857 7011 7203 7751 8035 8306 9434'.split()]
def capture(s):
 raw=read(f'https://query1.finance.yahoo.com/v8/finance/chart/{s}?interval=1d&events=div,splits&range=10y')
 j=json.loads(raw)['chart']['result'][0]
 assert j['meta']['exchangeTimezoneName']=='Asia/Tokyo'
 q=j['indicators']['quote'][0]; ds=[d.datetime.fromtimestamp(t,tz).date().isoformat() for t in j['timestamp']]
 assert len(ds)==len(set(ds))
 bars={x:tuple(q[k][i] for k in keys) for i,x in enumerate(ds) if x<=calendar[-1]}
 ev=j.get('events',{})
 def dated(k):return {d.datetime.fromtimestamp(e['date'],tz).date().isoformat() for e in ev.get(k,{}).values()}
 canonical=json.dumps(sorted(bars.items()),separators=(',',':'),allow_nan=False).encode()
 return s,bars,dated('dividends'),dated('splits'),hashlib.sha256(canonical).hexdigest()
_,raw_bench,ev=get(1)
bench=derive(raw_bench,ev)
with f.ThreadPoolExecutor(max_workers=6) as ex:
 R={s:(b,div,sp,sha) for s,b,div,sp,sha in ex.map(capture,symbols+['1306.T'])}
assert R['1306.T'][0]=={x:r for x,r in raw_bench.items() if x<=calendar[-1]}
def bar_status(x):
 if x is None:return 'missing'
 o,h,l,c,v=x
 if not all(a is not None and math.isfinite(a) and a>0 for a in x) or not l<=min(o,c)<=max(o,c)<=h:return 'invalid'
 if h==l:return 'single_price'
 return None
def transitions(rows):
 b=[rows.get(x) for x in calendar]; out=[]
 for i,x in enumerate(b):
  reason=bar_status(x)
  if reason is None and i>0:
   p=b[i-1]
   if p and p[3] and math.isfinite(p[3]) and p[3]>0:
    if not (.55<=x[0]/p[3]<=1.8 and .55<=x[3]/p[3]<=1.8): reason='scale'
  out.append(reason)
 return out
inds={s:transitions(R[s][0]) for s in symbols}
rawflags=transitions(raw_bench); newflags=transitions(bench)
assert len(set(calendar))==len(calendar) and all(x<'2017' for x in calendar[:9])
def good(f,i):return i>=63 and not any(f[i-63:i+1])
limits=['2022-12-31','2024-12-31','2026-12-11']
fold=lambda x:next(k for k,v in enumerate(limits) if x<=v)
counts=[Counter() for _ in limits]
reason=Counter()
for i,t in enumerate(calendar):
 if t<'2017':continue
 k=fold(t); out=counts[k];out['sessions']+=1
 candidates=[s for s,v in inds.items() if good(v,i)]
 out['raw_scoreable']+=good(rawflags,i) and len(candidates)>=12
 if not good(newflags,i) or len(candidates)<12:continue
 out['scoreable']+=1
 if i+5>=len(calendar) or fold(calendar[i+5])!=k:
  out['purged']+=1; continue
 path=calendar[i+1:i+6]
 assert len(path)==5 and all(x>t and fold(x)==k for x in path)
 out['postpurge']+=1
 eligible=True; div=False; split=False
 for s in candidates+['1306.T']:
  fl=newflags if s=='1306.T' else inds[s]
  faults={z for z in fl[i+1:i+6] if z}
  if faults:
   eligible=False;reason.update(faults)
  div|=bool(set(path)&R[s][1])
  split|=bool(set(path)&R[s][2])
 out['price_path_complete']+=eligible
 out['any_div_flag_among_complete']+=eligible and div
 out['any_split_flag_among_complete']+=eligible and split
print('folds',list(map(dict,counts)))
print('reason',dict(reason))
for x in counts:assert x['scoreable']==x['postpurge']+x['purged'] and x['price_path_complete']<=x['postpurge']
print('hashes', {s:sha for s,(_,_,_,sha) in R.items()})
print('split dates', {s:sorted(v[2]) for s,v in R.items() if v[2]})
```
