# ML ranking v1: corporate-action spot checks and entry entitlement

2026-12-21 JST. Follow-up to the [US exact-session audit](ml-ranking-v1-us-endpoint-readiness-20261220.md). Research only; not a full corporate-action ledger and no model, forward return fit, trade, or price patch.

| COST special cash ex-date | Gross USD/share | Record date | Payment date | Source for date or terms |
|---|---:|---|---|---|
| 2017-05-08 | 7 | 2017-05-10 | 2017-05-26 | [2017 10-K, p.59](https://www.sec.gov/Archives/edgar/data/909832/000090983217000014/cost10k90317.htm) and [declaration](https://investor.costco.com/news/news-details/2017/Costco-Wholesale-Corporation-Reports-Special-Cash-Dividend-of-7.00-Per-Share-and-Increase-in-Quarterly-Cash-Dividend-04-25-2017/default.aspx) |
| 2020-12-01 | 10 | 2020-12-02 | 2020-12-11 | [OCC memo hosted by MIAX](https://www.miaxglobal.com/sites/default/files/alert-files/COST_Dividend_47876.pdf) |
| 2023-12-27 | 15 | 2023-12-28 | 2024-01-12 | [OCC memo hosted by MIAX](https://www.miaxglobal.com/sites/default/files/alert-files/COST_Distribution_53778.pdf) |
| 2026-11-24 | 30 | 2026-11-24 | 2026-12-04 | [OCC memo](https://infomemo.theocc.com/infomemos?number=60200), [CME clearing notice](https://www.cmegroup.com/notices/clearing/2026/11/chadv26-368.pdf), [issuer SEC filing](https://www.sec.gov/Archives/edgar/data/909832/000090983226000134/costex9918-k111026.htm) |

Both Chart hostnames (same vendor) report all four ex-dates and amounts, separate from ordinary cash entries. The 2017 and 2023 charts match both prior close and ex-date open independently disclosed in the issuer's [2017 10-K](https://www.sec.gov/Archives/edgar/data/909832/000090983217000014/cost10k90317.htm) and [FY2024 Q3 10-Q](https://www.sec.gov/Archives/edgar/data/909832/000090983224000029/cost-20240512.htm). The issuer website's indexed dividend-history table displays Nov 23 for the 2026 ex-date, so use the concordant OCC, CME and Nasdaq timing rule here, not that table alone. [Current Nasdaq Equity 11](https://listingcenter.nasdaq.com/rulebook/nasdaq/rules/nasdaq-equity-11) has same-business-day ex and record dates for normal cash distributions under 25%; do not apply the current rule retroactively.

The 2026 gross cash amount is around 2.73% of the prior close; a scale-break filter would not catch this cash event. For a +1 open/+5 close cohort, flag an ex-date on days 2–5 as crossing the cash action; record an ex-date on day 1 separately and do not credit it to an entry at that open. For COST this creates four potentially affected holding cohorts and one ex-open cohort per special, conditional on the name being selected. An ex-open gap can still be mechanically cash-related in the price-only input features. Leave v1's registered price-only comparison intact and report the separately marked action sensitivity, not a corrected or tax-adjusted total return. No future event information changes selection.

## Two identity transitions

- **META**, June 9, 2022: [issuer](https://investor.atmeta.com/investor-news/press-release-details/2022/Meta-Platforms-Inc.-to-Change-Ticker-Symbol-to-META-on-June-9/default.aspx) confirms same listed Class A and CUSIP, FB to META. Authenticated as a ticker rename, not a cash event or a split; prices appear on both sides of the date.
- **AVGO**, April 5, 2018: [issuer 10-Q](https://www.sec.gov/Archives/edgar/data/1730168/000173016818000019/avgo-05062018x10q.htm) and [SEC successor filing](https://www.sec.gov/Archives/edgar/data/1649345/000119312518107587/d548692d8k.htm) confirm the 1:1 exchange of Singapore ordinary shares for Delaware common stock after April 4 close; same ticker, new legal security identifier. Keep the price history contiguous for this economic-security test; preserve distinct legal identity in any point-in-time fundamentals join. Do not treat this as the 2024 10:1 split or scale the 2018 transition again.

Both rows have adjacent sessions and nonzero volumes on both Chart hosts, with no order-of-magnitude open/close break. This does not assert no other corporate actions occurred. Full cash distributions, spin-off rights and all other identifier changes remain unaudited. No change to virtual books or production.

## Reproduce Chart spot check

```python
import urllib.request as u,json,calendar as c,datetime as d,hashlib
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
ny=ZoneInfo("America/New_York")
cases={"COST":["2017-05-08","2020-12-01","2023-12-27","2026-11-24"],"META":["2022-06-09"],"AVGO":["2018-04-05"]}
def get(args):
 h,s=args
 dates=cases[s]
 p=lambda x:c.timegm(d.date.fromisoformat(x).timetuple())
 url=f"https://query{h}.finance.yahoo.com/v8/finance/chart/{s}?period1={p(dates[0])-10*86400}&period2={p(dates[-1])+10*86400}&interval=1d&events=div,splits,capitalGains"
 with u.urlopen(u.Request(url,headers={"User-Agent":"Mozilla/5.0"}),timeout=12) as resp: raw=resp.read()
 j=json.loads(raw)["chart"]["result"][0]
 assert j["meta"]["exchangeTimezoneName"]=="America/New_York"
 day=lambda x:d.datetime.fromtimestamp(x,ny).date().isoformat()
 ids=list(map(day,j["timestamp"])); q=j["indicators"]["quote"][0]
 assert len(ids)==len(set(ids))
 out={}
 for x in dates:
  i=ids.index(x)
  data=[(ids[k],round(q["open"][k],4),round(q["close"][k],4),q["volume"][k]) for k in (i-1,i,i+1)]
  cash=[(day(e["date"]),e["amount"]) for e in j.get("events",{}).get("dividends",{}).values() if day(e["date"]) in ids[i-2:i+3]]
  out[x]=(data,cash)
 return h,s,hashlib.sha256(raw).hexdigest(),out
with ThreadPoolExecutor(max_workers=6) as ex:
 out=list(ex.map(get,[(h,s) for h in [1,2] for s in cases]))
for r in out:print(r)
for a,b in zip(out[:3],out[3:]):assert a[3]==b[3]
```
