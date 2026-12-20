# ML ranking v1: US stock-split inventory and price-basis checks

2026-12-20 JST; research input only. Frozen 15 US stocks plus SPY, from 2017 through 2026-12-11. This is separate from the [exchange calendar audit](ml-ranking-v1-nyse-arca-calendar-20261220.md). No returns, scoring, ledger, strategy or production changes.

All six chart-reported splits reconciled to the official first split-basis trading date and ratio:

| Ticker | First trading date | New for old | Official record |
|---|---|---:|---|
| AAPL | 2020-08-31 | 4:1 | [Apple](https://investor.apple.com/dividend-history/) |
| NVDA | 2021-07-20 | 4:1 | [Issuer filing](https://www.sec.gov/Archives/edgar/data/1045810/000104581021000056/pr-may2021.htm) |
| AMZN | 2022-06-06 | 20:1 | [Issuer filing](https://www.sec.gov/Archives/edgar/data/1018724/000110465922065872/tm2215904d1_8k.htm) |
| GOOGL | 2022-07-18 | 20:1 | [Issuer filing](https://www.sec.gov/Archives/edgar/data/1652044/000119312522167375/d294315d8k.htm) |
| NVDA | 2024-06-10 | 10:1 | [Issuer filing](https://www.sec.gov/Archives/edgar/data/1045810/000104581024000144/nvda-20240607.htm) |
| AVGO | 2024-07-15 | 10:1 | [Issuer notice](https://investors.broadcom.com/news-releases/news-release-details/broadcom-inc-announces-second-quarter-fiscal-year-2024-financial) |

All six five-session windows (two before, event, two after) pass positive/finiteness, OHLCV containment and 0.55–1.80 adjacent price-ratio checks. AVGO and NVDA have identical OHLCV panel digests on both chart hostnames, which belong to the same vendor. Independent close spot checks: 2024 NVDA prior $1,208.88 ÷ 10 = $120.888 and event $121.79 ([prior](https://www.marketwatch.com/data-news/nvidia-corp-stock-outperforms-market-despite-losses-on-the-day-46d6469a-5c087f0d2756), [event](https://www.marketwatch.com/data-news/nvidia-corp-stock-rises-monday-outperforms-market-c1a9e278-cc31543354b6)); AVGO prior $1,700.67 ÷ 10 = $170.067 and event $171.42 ([event](https://finbold.com/analysts-revise-broadcom-stock-price-target/), [prior comparison](https://www.pretickt.com/blog/broadcom-stock-split/)). No patch supported. This is not independent validation of volumes, absence of unreported actions, or complete cash distributions. Earlier 2021 NVDA price scale reflects the later 2024 split too.

Next: keep the exact venue mask for +1 open/+5 close, distinguish distribution-crossing holding paths from ex-open entries, and audit nondividend actions (spinoffs, ticker continuity) before treating every vendor bar as a tradable total return. If keeping v1 price-only, publish the action-path sensitivity separately. JP actions still require their own venue-specific checks.

## Reproduce inventory
```python
import datetime as d,json,urllib.request as u,concurrent.futures as f,hashlib,math
from zoneinfo import ZoneInfo
ny=ZoneInfo('America/New_York'); names='AAPL AMD AMZN AVGO CAT COST GLW GOOGL JPM META MSFT MU NVDA PWR UNH SPY'.split()
def fetch(t):
 h,s=t
 url=f'https://query{h}.finance.yahoo.com/v8/finance/chart/{s}?interval=1d&events=div,splits&range=10y'
 with u.urlopen(u.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=15) as r: raw=r.read()
 j=json.loads(raw)['chart']['result'][0]; assert j['meta']['exchangeTimezoneName']=='America/New_York'
 q=j['indicators']['quote'][0]; days=[d.datetime.fromtimestamp(z,ny).date().isoformat() for z in j['timestamp']]
 assert len(days)==len(set(days))
 rows={x:tuple(q[k][i] for k in ('open','high','low','close','volume')) for i,x in enumerate(days) if x<='2026-12-11'}
 days=list(rows)
 ev=j.get('events',{})
 def day(e):return d.datetime.fromtimestamp(e['date'],ny).date().isoformat()
 splits=sorted((day(e),int(e['numerator']),int(e['denominator'])) for e in ev.get('splits',{}).values() if '2017'<=day(e)<='2026-12-11')
 records=[]
 for x,n,m in splits:
  i=days.index(x); window=days[i-2:i+3]; assert len(window)==5
  b=[rows[k] for k in window]
  valid=all(all(a is not None and math.isfinite(a) and a>0 for a in r) and r[2]<=min(r[0],r[3])<=max(r[0],r[3])<=r[1] and r[1]>r[2] for r in b)
  ratios=[(r[0]/p[3],r[3]/p[3]) for p,r in zip(b,b[1:])] if valid else []
  records.append((x,n,m,window,b[1][3],b[2][0],b[2][3],b[3][3],valid and all(.55<=v<=1.8 for ab in ratios for v in ab)))
 return s,records,hashlib.sha256(json.dumps(rows,separators=(',',':'),allow_nan=False).encode()).hexdigest(),len([e for e in ev.get('dividends',{}).values() if '2017'<=day(e)<='2026-12-11'])
with f.ThreadPoolExecutor(max_workers=6) as ex: batch=list(ex.map(fetch,[(1,s) for s in names]+[(2,'AVGO'),(2,'NVDA')]))
assert [r[1] for r in batch if r[0]=='AVGO'][0]==batch[-2][1]
assert [r[1] for r in batch if r[0]=='NVDA'][0]==batch[-1][1]
for s,events,sha,divs in batch:print(s,'split',events,'digest',sha,'div',divs)
```
