# ML ranking v1: guarded 1306 derived benchmark, research only

2026-12-20 JST. Follows the independent boundary comparisons in [the split addendum](ml-ranking-v1-input-audit-addendum-20261219.md). No ranking, labels, estimates of alpha, changes to historic reports, ledger, production scanner or quotes. The specification below reproduces a local derived view, not a republishing of the benchmark series.

Source evidence: [Nomura split action](https://nextfunds.jp/news/2026/pd_260330a.html), [independent daily tape](https://minkabu.jp/stock/1306/daily_bar?page=9), [Cabinet Office historical holidays](https://www8.cao.go.jp/chosei/shukujitsu/syukujitsu.csv), [JPX session rules](https://www.jpx.co.jp/equities/trading/domestic/01.html) and [full-session halt](https://www.jpx.co.jp/news/1030/20201001-04.html). Positive result only if the chart still contains one Tokyo trading-date split fingerprint (March 30 2026, 10:1) and matches all 7 boundary bars under the exact volume and 0.0001 price checks. Only March 30–31 prices ×10 and volume ÷10. The guard rejects a second application, changed volume, missing neighbor and wrong split metadata (4/4 rejection cases on each host). It is not a generalized adjustment or dividend method.

On both Yahoo hosts the independently constructed calendar reconciled with all **2,436** expected sessions (9 warmup, 2,427 frozen split sessions). This live raw revision adds a July 17 2017 non-session row vs the prior 21 extra dates; there are now 22 non-session rows before the cutoff. The date is excluded by the independent holiday mask, not a data-derived heuristic. Five later legitimate bars are out of scope. No rows on the masked calendar were fabricated or dropped.

Same serialized date-and-OHLCV digest on both hosts, input `f0cdd6339a1cbf80f3a151fb989a4fa83a8aca45b7d896b9582159ce472a2f85`, derived `014421478711c0ba48bebcd6fa0b9049e7161ee7cdb2ce6b2b845533384ad3f3`. Raw response byte SHA-256 on this check: `4f3c601f879b19bc350c56a228399c6c027fbc9be8156f8873ccb02416644c6f` and `73d4ae9c789107cc96400ea765036ffde8b82b6e62ff843422b63d6894f6790f`, including vendor metadata which may vary.

The **benchmark-only** 64-session gate (including boundary adjacent scale checks) restores 66 dates, March 30–July 3, zero losses: train 1,410→1,410, validation 491→491, pseudo-holdout 406→472. The prior quoted 65 is not the same benchmark-only number; do not silently replace earlier full-panel coverage counts. The full 15-name cohort, execution gates, distribution flags and boundary purge have not been retested and could still exclude dates. Do not treat the date count as an alpha or investment result. Keep the raw input immutable and version subsequent audit outputs if the source digest changes.

## Reproduce the offline audit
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
with f.ThreadPoolExecutor() as x: results=list(x.map(get,[1,2]))
for raw,rows,split in results:
 print('raw',hashlib.sha256(raw).hexdigest(),'split',split,'span',min(rows),max(rows))
 pprint=[(k,v) for k,v in rows.items() if '2026-03-26'<=k<='2026-04-03']
 print(pprint)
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
from collections import Counter
print('calendar',Counter(x[:4] for x in calendar),'missing from feeds',set(calendar)-set(results[0][1]),'feed extras',sorted(set(results[0][1])-set(calendar)))
assert len(calendar)==2436 and len([x for x in calendar if x>='2017'])==2427
def window_gate(s):
 bad=[]; valid=[]
 for i,x in enumerate(calendar):
  o,h,l,c,v=s[x]
  ok=all(k is not None and math.isfinite(k) and k>0 for k in (o,h,l,c,v)) and l<=min(o,c)<=max(o,c)<=h and h>l
  if i:
   p=s[calendar[i-1]][3]
   ok=ok and p>0 and .55<=o/p<=1.8 and .55<=c/p<=1.8
  if not ok: bad.append(x)
  valid.append(ok)
 return bad,{x for i,x in enumerate(calendar) if i>=63 and all(valid[i-63:i+1])}
def digest(s):
 return hashlib.sha256(json.dumps([(x,s[x]) for x in calendar],separators=(',',':'),allow_nan=False).encode()).hexdigest()
for raw,rows,split in results:
 derived=derive(rows,split)
 for mr,me in [(derived,split),(rows,[]),({**rows,'2026-03-31':(37.13,37.93,36.91,37.14,0)},split),({k:v for k,v in rows.items() if k!='2026-03-27'},split)]:
  try: derive(mr,me)
  except ValueError: pass
  else: raise AssertionError('bad fingerprint accepted')
 a,av=window_gate(rows);b,bv=window_gate(derived);new=sorted(bv-av)
 print('window', 'raw bad',a,'derived bad',b,'benchmark-only restored',len(new), (new[0],new[-1]),'lost',len(av-bv))
 print('serial raw',digest(rows),'derived',digest(derived))
 assert len(new)==66 and not av-bv
 print('learnable benchmark split counts',[(lo,hi,sum(lo<=x<=hi for x in v)) for lo,hi in [('2017','2022-12-31'),('2023','2024-12-31'),('2025','2026-12-11')] for v in (av,bv)])
```
