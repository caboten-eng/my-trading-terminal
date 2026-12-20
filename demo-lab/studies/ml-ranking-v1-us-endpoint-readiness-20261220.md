# ML ranking v1: US exact-session endpoint readiness

2026-12-20 JST. Input-only audit of the [registered trial](ml-ranking-v1-method.md), after the [calendar](ml-ranking-v1-nyse-arca-calendar-20261220.md) and [split](ml-ranking-v1-us-split-audit-20261220.md) checks. No model fit, selection, forward return calculation, or ledger changes.

NYSE Arca's frozen grid includes nine December 2016 warmup sessions (December 19–30, excluding the [December 26 exchange holiday](https://ir.theice.com/press/news-details/2014/NYSE-Group-2016-Holiday-Calendar-and-Early-Closings/default.aspx)), then 2,500 research sessions. All 15 stocks and SPY contain all 2,509 calendar rows on this vendor snapshot. None triggered duplicate/extra/missing date, malformed, flat, or adjacent scale flags. This says nothing about intra-session liquidity or records outside this window.

| Fold | Sessions | Scoreable at close | After purge | All candidate and SPY endpoints valid | All five days valid | Cash ex-date on holding days 2–5 | Cash ex-date on entry day |
|---|---:|---:|---:|---:|---:|---:|---:|
| Train 2017–22 | 1,510 | 1,456 | 1,451 | 1,451 | 1,451 | 783 | 231 |
| Diagnostic 2023–24 | 502 | 502 | 497 | 497 | 497 | 318 | 98 |
| Pseudo-holdout 2025–2026-12-11 | 488 | 488 | 483 | 483 | 483 | 316 | 98 |

A signal uses the trailing 64 verified sessions up to and including its close. The first 54 training dates lack the required lookback; nine warmup rows are supplied and no unregistered earlier history is substituted. The last five calendar signals in each fold are purged (15 total). Potential candidate legs after purge: 21,765 / 7,455 / 7,245 plus one SPY leg per date. Observability is checked on the venue's next regular open and fifth regular close without shifting dates or repairing data. Positive valid daily OHLCV/range is a historical input quality proxy, not proof of actual execution or a rule that may change the prior signal. An injected missing AAPL bar triggered one exact entry failure and one exact exit failure in distinct cohorts without changing the calendar or prior signal's eligible history.

Event counts are across the full same-date cohort **including SPY**, not eventual selections; columns overlap. Vendor dividend/capital-gain metadata only, not verified entitlement. A cash ex-date at the next open is reported separately because a new buyer at that open ordinarily does not receive it; days 2–5 flag an action crossed by an existing holding. There were 20 / 10 / 0 cohort dates with any vendor split flag. With 316 of 483 holdout dates having at least one cash flag, a cohort-wide exclusion would cull most dates and may select unusual market conditions; use the registered price-only comparison as primary and disclose date counts for the distribution-excluded diagnostic. Do not use future action flags to rerank. A dollar or percentage return cannot be inferred from this audit.

Next: implement the frozen split/purge and cost comparison on an immutable audit input; independently validate nondividend actions and flag verified cash and special distribution dates. Retain the fixed-survivor and overlapping-cohort limits. All regular-close coverage conclusions are confined to this selected US panel and do not resolve the separate Japanese input defects.

## Reproduction

Run from demo-lab/. The script downloads Yahoo Chart daily OHLCV and events, prints response hashes and counts, and does not redistribute raw price data. Vendor corrections can change the hashes or observations.

```python
import calendar as utc, datetime as d, urllib.request as u, json, hashlib, math
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zoneinfo import ZoneInfo

# Reuse the previously reviewed calendar, not observed ticker rows.
doc=Path('studies/ml-ranking-v1-nyse-arca-calendar-20261220.md').read_text()
namespace={}
exec('H='+doc.split('\nH=',1)[1].split('\ntz=',1)[0],namespace)
H=namespace['H']; H[2016]='12-26'
start,end=d.date(2016,12,19),d.date(2026,12,11)
ny=ZoneInfo('America/New_York')
closed={f'{y}-{md}' for y,mds in H.items() for md in mds.split()}
days=[x for i in range((end-start).days+1) if (x:=start+d.timedelta(days=i)).weekday()<5 and x.isoformat() not in closed]
assert len(days)==2509 and sum(t.year==2016 for t in days)==9
grid=set(days)
names='AAPL AMD AMZN AVGO CAT COST GLW GOOGL JPM META MSFT MU NVDA PWR UNH'.split()
fields=('open','high','low','close','volume')
bench='SPY'

def download(name):
    p1=utc.timegm(start.timetuple())
    p2=utc.timegm((end+d.timedelta(days=1)).timetuple())
    url=f'https://query1.finance.yahoo.com/v8/finance/chart/{name}?period1={p1}&period2={p2}&interval=1d&events=div,splits,capitalGains'
    with u.urlopen(u.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=20) as f: raw=f.read()
    j=json.loads(raw)['chart']['result'][0]
    assert j['meta']['exchangeTimezoneName']=='America/New_York'
    day=lambda t:d.datetime.fromtimestamp(t,ny).date()
    ids=[day(t) for t in j['timestamp']]
    assert len(ids)==len(set(ids))
    q=j['indicators']['quote'][0]
    rows={x:tuple(q[k][i] for k in fields) for i,x in enumerate(ids)}
    events={k:{day(e['date']) for e in v.values()} for k,v in j.get('events',{}).items()}
    return rows,events,hashlib.sha256(raw).hexdigest()

def basic(r):
    return r is not None and all(x is not None and math.isfinite(x) and x>0 for x in r) and r[2]<=min(r[0],r[3])<=max(r[0],r[3])<=r[1] and r[2]<r[1]

def reasons(series):
    prior=None
    flags=[]
    for t in days:
        row=series.get(t)
        fault=None
        if not basic(row):
            fault='missing' if row is None else 'malformed_or_flat'
        elif basic(prior) and not all(.55<=row[j]/prior[3]<=1.8 for j in (0,3)):
            fault='scale'
        flags.append(fault)
        prior=row
    return flags

def fold(t): return 0 if t.year<=2022 else 1 if t.year<=2024 else 2

def tally(history,actions):
    counts=[Counter() for _ in range(3)]
    anomalies=Counter()
    for i,t in enumerate(days):
        if t.year<2017: continue
        k=fold(t); c=counts[k]; c['sessions']+=1
        def ready(s):return i>=63 and not any(history[s][i-63:i+1])
        cohort=[s for s in names if ready(s)]
        if not ready(bench) or len(cohort)<12: continue
        c['scoreable']+=1
        if i+5>=len(days) or fold(days[i+5])!=k:
            c['purged']+=1
            continue
        path=days[i+1:i+6]
        assert len(path)==5 and all(t<x and fold(x)==k for x in path)
        c['postpurge']+=1
        c['candidate_legs']+=len(cohort)
        all_end=True;all_path=True;any_div=False;any_open_div=False;any_split=False
        for s in cohort+[bench]:
            flag=history[s]
            op,cl=flag[i+1],flag[i+5]
            n='benchmark' if s==bench else 'candidate'
            if op: anomalies[(n,'open',op)]+=1
            if cl: anomalies[(n,'close',cl)]+=1
            all_end &= not (op or cl)
            all_path &= not any(flag[i+1:i+6])
            cash=actions[s].get('dividends',set()) | actions[s].get('capitalGains',set())
            any_open_div |= path[0] in cash
            any_div |= bool(cash.intersection(path[1:]))
            any_split |= bool(actions[s].get('splits',set()).intersection(path))
        c['all_endpoints']+=all_end
        c['all_path']+=all_path
        c['crossed_cash_ex_date']+=all_end and any_div
        c['entry_ex_date']+=all_end and any_open_div
        c['split_flag']+=all_end and any_split
    assert [c['sessions'] for c in counts]==[1510,502,488]
    assert all(c['scoreable']==c['purged']+c['postpurge'] and c['all_path']<=c['all_endpoints']<=c['postpurge'] for c in counts)
    return counts,anomalies

if __name__=='__main__':
    with ThreadPoolExecutor(max_workers=5) as pool:
        data=dict(zip(names+[bench],pool.map(download,names+[bench])))
    assert set(data[bench][0])==grid
    flags={s:reasons(r) for s,(r,_,_) in data.items()}
    assert not any(flags[bench])
    actions={s:e for s,(_,e,_) in data.items()}
    counts,anomalies=tally(flags,actions)
    # Inject a fault into one otherwise valid future endpoint. As-of eligibility,
    # fixed offset and purge remain unchanged for the signal immediately before it.
    i=next(i for i,t in enumerate(days) if t==d.date(2024,12,5))
    inject={s:list(v) for s,v in flags.items()}
    assert not any(flags['AAPL'][i-63:i+6])
    inject['AAPL'][i+1]='missing'
    assert inject['AAPL'][:i+1]==flags['AAPL'][:i+1] and days[i+5]==d.date(2024,12,12)
    changed,other=tally(inject,actions)
    assert other[('candidate','open','missing')]==anomalies[('candidate','open','missing')]+1
    assert changed[1]['all_endpoints']==counts[1]['all_endpoints']-2
    assert changed[1]['scoreable']==counts[1]['scoreable']  # the 12-name floor is still met
    for x in counts:print(dict(x))
    print('endpoint flags',dict(anomalies))
    for s,(r,e,h) in data.items():
        print(s,'raw_sha256',h,'missing',len(grid-set(r)),'extra',len(set(r)-grid),'flags',dict(Counter(v for v in flags[s] if v)),'actions',{k:len(v) for k,v in e.items()})

```

Input capture hashes:

```text
AAPL raw_sha256 9501d6e63e963cd394bba6f6e0cee24c32638b4bd26272789cd67417af30aac5 missing 0 extra 0 flags {} actions {'dividends': 40, 'splits': 1}
AMD raw_sha256 e580d2e3b36a525c4a0ada3fbda95416ed47d772966c47e9de4bac192500d7f8 missing 0 extra 0 flags {} actions {}
AMZN raw_sha256 e3f6622d7f571762df3835081ee52b5c27591345536a19e0f73204a29b5f8b94 missing 0 extra 0 flags {} actions {'splits': 1}
AVGO raw_sha256 0b71d89f7179fde54d41248deb2a62d97e0a4a36e0484f4e79348dc38b26bd6d missing 0 extra 0 flags {} actions {'dividends': 39, 'splits': 1}
CAT raw_sha256 65d84e99ceef4d264834457b22bc95d09516f4b35ed5102ab0a126dc1016e165 missing 0 extra 0 flags {} actions {'dividends': 40}
COST raw_sha256 3026680a3dd98f03e19665c1e4be5ac677c1f33270fa2c1659217faa5f1bff14 missing 0 extra 0 flags {} actions {'dividends': 44}
GLW raw_sha256 d9c01e1c10c75738c60238b07bbb27cc5f1e4e21f202692d8bc9561eb2e1053b missing 0 extra 0 flags {} actions {'dividends': 40}
GOOGL raw_sha256 4b5ef5870bc06e1f59aba9bd55ce44cc81b616d005f3845a314148f51511b1ff missing 0 extra 0 flags {} actions {'dividends': 11, 'splits': 1}
JPM raw_sha256 566a6e81b9b55ec94d4dc5052b3352fe00457e8f848ba2ec45ac84ff49a0e4d9 missing 0 extra 0 flags {} actions {'dividends': 40}
META raw_sha256 f2ee065632cf607f8a01c598700cbae68b06d8aec367d8b4422fea64d0891440 missing 0 extra 0 flags {} actions {'dividends': 11}
MSFT raw_sha256 bc9fd79c044ec8fa03dd63b71e8bda3226497b5e0bc29387eab7adeca4f3e819 missing 0 extra 0 flags {} actions {'dividends': 40}
MU raw_sha256 a7665a76635945036782940fe44495d36fb89b74c88edc686e31e6e265c11a1a missing 0 extra 0 flags {} actions {'dividends': 21}
NVDA raw_sha256 b3b6625ffba79345de5ee393fdc5d31e48c28399ccbed8bf6f44606f44746b2a missing 0 extra 0 flags {} actions {'dividends': 40, 'splits': 2}
PWR raw_sha256 89fb73648ac670153976cc69dbfbc9c4e4bbe0ec0d55df83903f3e51cc1039cd missing 0 extra 0 flags {} actions {'dividends': 32}
UNH raw_sha256 be1c64fb1bbb5d04868d897d190ef2ff91b7ce5766297313bd651f0df934f929 missing 0 extra 0 flags {} actions {'dividends': 40}
SPY raw_sha256 b9ed2ea8101a4b0b7fb8e8cfc0b7ba87ca90143bc3de7eb20a649d835fce9b96 missing 0 extra 0 flags {} actions {'dividends': 39}
```
