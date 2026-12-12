"""Read public Yahoo daily chart data (same vendor as Terminal); no orders or credentials."""
import argparse,concurrent.futures,datetime,json,pathlib,subprocess
from urllib.parse import quote
from zoneinfo import ZoneInfo
P=pathlib.Path(__file__).resolve().parent
p=argparse.ArgumentParser();p.add_argument('--cache',default=str(P/'cache'));p.add_argument('--range',default='2y');p.add_argument('--jp',required=True);p.add_argument('--us',required=True);a=p.parse_args()
cache=pathlib.Path(a.cache);cache.mkdir(parents=True,exist_ok=True)
u=json.loads((P/'universe.json').read_text())
items={symbol:(getattr(a,m.lower()),'Asia/Tokyo' if m=='JP' else 'America/New_York') for m,row in u.items() for symbol in [row['benchmark'],*row['symbols']]}
items['JPY=X']=(a.us,'Europe/London')
def pull(s,cut,tz):
 for dur in dict.fromkeys([a.range,'5y','2y']):
  for host in ['query1','query2']:
   try:
    url=f'https://{host}.finance.yahoo.com/v8/finance/chart/{quote(s,safe="")}?interval=1d&range={dur}&includePrePost=false&events=div%2Csplits'
    b=subprocess.check_output(['curl','-fLsS','--max-time','9','-A','Mozilla/5.0',url],stderr=subprocess.DEVNULL)
    x=json.loads(b)['chart']['result'][0];q=x['indicators']['quote'][0]
    date=lambda t:datetime.datetime.fromtimestamp(t,ZoneInfo(tz)).date().isoformat()
    rows=[[date(t),*[q[k][i] for k in ('open','high','low','close','volume')]] for i,t in enumerate(x['timestamp']) if date(t)<=cut and all(q[k][i] is not None for k in ('open','high','low','close','volume'))]
    if len(rows)<210 or (rows[-1][0]!=cut and s!='JPY=X'): continue
    evt=[dict(kind=kind,session=date(v['date']),raw=v) for kind,vals in x.get('events',{}).items() for v in vals.values() if date(v['date'])<=cut]
    (cache/f'{s}.json').write_text(json.dumps(rows))
    (cache/f'{s}.events').write_text(json.dumps(evt))
    return s,rows[-1][0],len(rows)
   except Exception: pass
 return s,'unavailable_or_stale',0
with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
 rr=list(ex.map(lambda s:pull(s,*items[s]),items))
print(json.dumps(rr))
