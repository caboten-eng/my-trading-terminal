# ML ranking v1: independent US session-calendar audit

Input-only audit, 2026-12-20 JST. No feature fit, scores, return comparison, or paper account changes.

Expected daily sessions are weekdays in America/New_York minus the **full** closures in the NYSE Group calendars for NYSE Arca Equities and the two separately announced mourning closures. Early closes remain sessions; this test does not validate intraday close timestamps. Sources: [2017–19](https://ir.theice.com/press/news-details/2016/NYSE-Group-announces-2018-and-2019-holiday-and-early-closings-calendar/default.aspx), [2019–21](https://ir.theice.com/press/news-details/2018/NYSE-Group-Announces-2019-2020-and-2021-Holiday-and-Early-Closings-Calendar/default.aspx), [2022–24 including 2021-12-31 non-observance](https://ir.theice.com/press/news-details/2021/NYSE-Group-Announces-2022-2023-and-2024-Holiday-and-Early-Closings-Calendar/default.aspx), [2023–25](https://ir.theice.com/press/news-details/2022/NYSE-Group-Announces-2023-2024-and-2025-Holiday-and-Early-Closings-Calendar/default.aspx), [2026](https://ir.theice.com/press/news-details/2025/NYSE-Group-Announces-2026-2027-and-2028-Holiday-and-Early-Closings-Calendar/default.aspx), [Bush closure 2018-12-05](https://ir.theice.com/press/news-details/2018/New-York-Stock-Exchange-to-Honor-President-George-H-W-Bush/default.aspx), [Carter closure 2025-01-09](https://ir.theice.com/press/news-details/2024/The-New-York-Stock-Exchange-Will-Close-Markets-on-January-9-to-Honor-the-Passing-of-Former-President-Jimmy-Carter-on-National-Day-of-Mourning/default.aspx).

SPY chart results, 2017-01-01 through 2026-12-11 inclusive: **2,500/2,500** sessions on both query endpoints, with **zero** missing dates, extra dates, duplicate dates, or invalid OHLCV rows under the checks below. 2021-12-31 was open; the first Juneteenth exchange closure in this window was 2022-06-20. The two Yahoo hostnames are the same vendor, not independent price verification. Exact captured response SHA-256: query1 `bc8f909e944c011f92a9affdb14e5625a67a50f4a7420c6070677aa63c93dd0f`; query2 `4ab1135445e7aa38dcea606314dab1dcfc74b9f09de2b9fd473c1dd78ba87e32`. Response digests can change with provider metadata; the session-set comparison is the invariant.

Annual counts: 251, 251, 252, 253, 252, 251, 250, 252, 250, 238. Fold calendar denominators remain 1,510/502/488 before exclusion or purge. This validates the US benchmark session grid, not any nonbenchmark bars, panel eligibility, label horizon, or financial returns. Next: fingerprint research inputs, build labels on this calendar without bridging missing ticker sessions, enforce the preregistered purge before fitting. Do not treat 2017–26 selected surviving constituents as point-in-time membership.

## Reproduce (Python standard library)
```python
import calendar, datetime as d, urllib.request as u, json, concurrent.futures as f, hashlib, math
from zoneinfo import ZoneInfo
H={
2017:'01-02 01-16 02-20 04-14 05-29 07-04 09-04 11-23 12-25',
2018:'01-01 01-15 02-19 03-30 05-28 07-04 09-03 11-22 12-05 12-25',
2019:'01-01 01-21 02-18 04-19 05-27 07-04 09-02 11-28 12-25',
2020:'01-01 01-20 02-17 04-10 05-25 07-03 09-07 11-26 12-25',
2021:'01-01 01-18 02-15 04-02 05-31 07-05 09-06 11-25 12-24',
2022:'01-17 02-21 04-15 05-30 06-20 07-04 09-05 11-24 12-26',
2023:'01-02 01-16 02-20 04-07 05-29 06-19 07-04 09-04 11-23 12-25',
2024:'01-01 01-15 02-19 03-29 05-27 06-19 07-04 09-02 11-28 12-25',
2025:'01-01 01-09 01-20 02-17 04-18 05-26 06-19 07-04 09-01 11-27 12-25',
2026:'01-01 01-19 02-16 04-03 05-25 06-19 07-03 09-07 11-26 12-25'}
tz=ZoneInfo('America/New_York')
start=d.date(2017,1,1); end=d.date(2026,12,11)
closures={d.date.fromisoformat(f'{y}-{md}') for y,s in H.items() for md in s.split()}
assert len(closures)==96 and all(t.weekday()<5 for t in closures)
dates={start+d.timedelta(days=i) for i in range((end-start).days+1)}
expected={t for t in dates if t.weekday()<5 and t not in closures}
def test(host):
 uri=f'https://query{host}.finance.yahoo.com/v8/finance/chart/SPY?period1={calendar.timegm(start.timetuple())}&period2={calendar.timegm((end+d.timedelta(days=1)).timetuple())}&interval=1d'
 with u.urlopen(u.Request(uri,headers={'User-Agent':'Mozilla/5.0'}),timeout=10) as r: raw=r.read()
 b=json.loads(raw)['chart']['result'][0]; ts=b['timestamp']; q=b['indicators']['quote'][0]
 assert b['meta']['exchangeTimezoneName']=='America/New_York'
 ds=[d.datetime.fromtimestamp(x,tz).date() for x in ts]
 bad=[]
 for i,t in enumerate(ds):
  o,h,l,c,v=(q[k][i] for k in ['open','high','low','close','volume'])
  if any(x is None or not math.isfinite(x) or x<=0 for x in (o,h,l,c,v)) or not (l<=min(o,c)<=max(o,c)<=h):bad.append(t)
 print(host, len(ts), len(ds)-len(set(ds)), 'missing',sorted(expected-set(ds)),'extra',sorted(set(ds)-expected),'bad',bad, 'SHA',hashlib.sha256(raw).hexdigest())
 print('annual', sorted((y,sum(t.year==y for t in expected)) for y in H))
 print('folds',sum(t.year<=2022 for t in expected),sum(2023<=t.year<=2024 for t in expected),sum(2025<=t.year for t in expected))
 assert len(ds)==len(set(ds)) and set(ds)==expected and not bad
with f.ThreadPoolExecutor() as x: list(x.map(test,[1,2]))
```
