# ML ranking v1: Fujikura split boundary is not the 1306 anomaly

2026-12-20 JST, research input only. The [JP panel](ml-ranking-v1-jp-panel-readiness-20261220.md) has two actions on the same vendor date. [Fujikura](https://www.fujikura.co.jp/ir/basic-information/) confirms 1 old share to 6 new shares legally effective April 1; [Nikkei's index notice](https://indexes.nikkei.co.jp/nkave/archives/news/20260305J_1.pdf#page=2) changes the factor starting March 30. Independent [cash OHLCV tape](https://minkabu.jp/stock/5803/daily_bar?page=9) also switches trading units on March 30.

Both Yahoo chart hostnames, using ten-year and exact short queries, agree on the four prices and volume on all seven sessions March 26–April 3. Compared with the independent tape, normalize only the reference's two pre-ex dates (prices ÷6, volume ×6); compare all dates from March 30 as published. All 28 date/endpoint comparisons passed (≤¥0.001 on each price and exact volume). March 30 closes at ¥4,505 on volume 43,818,400 and March 31 at ¥4,090 on 58,825,600 on both sources directly. **No correction to 5803.T.** The ETF's guarded two-row exception may not be keyed on date or applied to Fujikura. The two Yahoo hostnames are the same vendor.

The chart attaches a cash distribution flag on March 30 and reports ¥21.66666 on split-normalized units. The [issuer decision as disclosed](https://assets.minkabu.jp/news/article_media_content/urn%3Anewsml%3Atdnet.info%3A20260514532598/140120260514532598.pdf#page=23) specifies ¥130 gross per **old** share, March 31 record and June 29 effective payment. ¥130 ÷6 reconciles the units; March 30 open entrants are already ex-rights, while eligible prior holders are not. The eventual confirmed amount is **not** a signal-time input on March 30. Keep price-only labels, flag affected paths for separate sensitivity, and do not count cash twice via adjusted close. None of this verifies any other issuer's event or raises confidence in a strategy.

All four raw SHA-256s, ordered query1 short/long and query2 short/long: `c568fe24cae111a8504faa5d5288621cea7a07d6f90596e3d4c15f9f770acf2a`, `b04124425bfcdaa82cc8df3cbd27a16a4459ef09d7dddde06351ed3d1350b60f`, `6a805b3a660a6f07881500113f4b73a23e29d7b2b3a6be0cf2cac9c79eec7a4a`, `ffd84678c65342f2e6680572ee00d7c531bd9e82de03a2edd2d9912f630d6b3d`. Metadata may drift; comparisons are the invariant. No performance returns, strategy fit or simulated state changes.

## Reproduce the boundary assertions

```python
import datetime as d, json, urllib.request as u, concurrent.futures as f, hashlib
from zoneinfo import ZoneInfo
tz=ZoneInfo('Asia/Tokyo')
ref={
'2026-03-26':(27665,29085,27655,28115,12925700),
'2026-03-27':(27500,28125,26500,27630,11990600),
'2026-03-30':(4445,4526,4230,4505,43818400),
'2026-03-31':(4250,4281,4056,4090,58825600),
'2026-04-01':(4370,4470,4291,4446,48295400),
'2026-04-02':(4535,4662,4238,4293,56992200),
'2026-04-03':(4430,4654,4420,4616,51978000)}
p1,p2=(int(d.datetime.fromisoformat(x).replace(tzinfo=tz).timestamp()) for x in ('2026-03-26','2026-04-04'))
def capture(c):
 host,p=c
 uri=f'https://query{host}.finance.yahoo.com/v8/finance/chart/5803.T?interval=1d&events=div,splits&'+('range=10y' if p=='long' else f'period1={p1}&period2={p2}')
 with u.urlopen(u.Request(uri,headers={'User-Agent':'Mozilla/5.0'}),timeout=15) as r: raw=r.read()
 j=json.loads(raw)['chart']['result'][0];assert j['meta']['exchangeTimezoneName']=='Asia/Tokyo'
 ds=[d.datetime.fromtimestamp(t,tz).date().isoformat() for t in j['timestamp']]
 q=j['indicators']['quote'][0];bars={x:tuple(q[k][ds.index(x)] for k in ('open','high','low','close','volume')) for x in ref}
 ev=j['events']['splits'];div=j['events'].get('dividends',{})
 dart=[(d.datetime.fromtimestamp(e['date'],tz).date().isoformat(),e['numerator'],e['denominator']) for e in ev.values()]
 assert ('2026-03-30',6,1) in dart
 err=[]
 for day,(o,h,l,cl,v) in ref.items():
  scale=6 if day<'2026-03-30' else 1
  want=(o/scale,h/scale,l/scale,cl/scale,v*scale)
  got=bars[day]; px=max(abs(a-b) for a,b in zip(got[:4],want[:4]));v_err=got[4]-want[4]
  if px>0.001 or v_err:err.append((day,got,want,px,v_err))
 print(c,hashlib.sha256(raw).hexdigest(),'mismatches',err,'ex',bars['2026-03-30'],'next',bars['2026-03-31'],'div',[(d.datetime.fromtimestamp(e['date'],tz).date().isoformat(),e['amount']) for e in div.values() if p=='short'])
 return bars,err
with f.ThreadPoolExecutor() as x: a=list(x.map(capture,[(h,p) for h in (1,2) for p in ('short','long')]))
assert all(x[0]==a[0][0] for x in a)
assert not any(x[1] for x in a)
```
