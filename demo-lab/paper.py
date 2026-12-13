"""Prospective paper lab v1, isolated from legacy Terminal accounts. Standard library only."""
import argparse,copy,datetime as dt,hashlib,json,math,pathlib,statistics as st
P=pathlib.Path(__file__).resolve().parent
START='2026-12-14'
ANCHOR='2026-12-11'
FX0=161.24
BOOK_JPY=5_000_000
COST=.001 # combined model cost per side, not an actual brokerage fee
SLOTS=5
RULES=('trend200','absorption')
# Official JPX/NYSE calendar, verified for the initial paper period. See README.
CALENDAR_THROUGH='2027-12-31'
HOLIDAYS={
 'JP':{'2026-12-31',*('2027-'+x for x in '01-01 01-11 02-11 02-23 03-22 04-29 05-03 05-04 05-05 07-19 08-11 09-20 09-23 10-11 11-03 11-23 12-31'.split())},
 'US':{'2026-12-25',*('2027-'+x for x in '01-01 01-18 02-15 03-26 05-31 06-18 07-05 09-06 11-25 12-24'.split())},
}
EARLY_CLOSES={'US':{'2026-12-24':dt.time(13,30),'2027-11-26':dt.time(13,30)}} # published close + verification buffer
def official_sessions(m,first,last):
 if last>CALENDAR_THROUGH:raise ValueError(f'{last}: refresh official exchange calendar')
 d=dt.date.fromisoformat(first);end=dt.date.fromisoformat(last)
 while d<=end:
  k=d.isoformat()
  if d.weekday()<5 and k not in HOLIDAYS[m]:yield k
  d+=dt.timedelta(days=1)
def verified_todo(m,last,target,bm):
 first=(dt.date.fromisoformat(last)+dt.timedelta(days=1)).isoformat() if last else START
 expected=list(official_sessions(m,first,target))
 extras=sorted(set(d for d in bm if first<=d<=target)-set(expected))
 if extras:raise ValueError(f'{extras[0]} unexpected benchmark session')
 for d in expected:
  if not price(bm.get(d),4):raise ValueError(f'{d} official session missing benchmark close; market paused')
 return expected
def read(path): return json.loads(path.read_text())
def bars(cache,s):
 p=cache/f'{s}.json'
 if not p.exists(): return {}
 rows=read(p)
 if sorted({r[0] for r in rows})!=[r[0] for r in rows]: raise ValueError(f'{s}: duplicate/out-of-order sessions')
 return {r[0]:r for r in rows}
def price(r,col):
 return r is not None and isinstance(r[col],(float,int)) and math.isfinite(r[col]) and r[col]>0
def valid(r):return r is not None and all(price(r,i) for i in range(1,6)) and r[3]<=min(r[1],r[4]) and max(r[1],r[4])<=r[2]
def usable_open(r):
 # Whole-day positive volume is a stale/non-trading bar check, not evidence of auction liquidity.
 return price(r,1) and price(r,5)
def tradable(r):return valid(r) and r[2]>r[3] # conservative proxy for fifth-close exits only
def buy_order(symbol,date,ref,lot,budget):
 q=math.floor(budget/(ref*(1+COST)*lot))*lot
 if q:
  return dict(symbol=symbol,side='BUY',signal_date=date,qty=q,budget=budget,
              max_open=budget/(q*(1+COST)))
def seed(m,rule):
 c=BOOK_JPY if m=='JP' else BOOK_JPY/FX0
 return dict(market=m,strategy=rule,currency='JPY' if m=='JP' else 'USD',initial_cash=c,initial_jpy=BOOK_JPY,
   cash=c,nav=c,nav_jpy=BOOK_JPY,last_session=None,status='awaiting_first_session',positions={},pending=[],trades=[],
   curve=[dict(date=ANCHOR,nav=c,nav_jpy=BOOK_JPY,benchmark=100.0)],weeks=[],skips=[])
def track(b,s,date,reason): b['skips'].append(dict(date=date,symbol=s,reason=reason))
def sell(b,s,date,px,why):
 x=b['positions'].pop(s);fee=x['qty']*px*COST
 b['cash']+=x['qty']*px-fee
 b['trades'].append(dict(date=date,symbol=s,side='SELL',qty=x['qty'],price=px,fee=fee,reason=why))
def buy(b,s,date,r,p):
 if not usable_open(r) or r[1]>p['max_open']:return False
 px=r[1];q=p['qty']
 fee=q*px*COST
 b['positions'][s]=dict(qty=q,price=r[4],entry=px,entry_date=date,days=0)
 b['trades'].append(dict(date=date,symbol=s,side='BUY',qty=q,price=px,fee=fee,reason='daily_open_proxy'))
 spend=q*px+fee;b['cash']-=spend
 return True
def m200(hist):
 if len(hist)<200:return None
 return st.mean(x[4] for x in hist[-200:])
def recovery200(hist):
 # Exact entry subset of Terminal detect(): same-day cross, 200-day MA
 # was declining from t-60 to t-40, current distance <=15%.
 if len(hist)<265:return None
 old60=m200(hist[:-60]);old40=m200(hist[:-40]);now=m200(hist);prior=m200(hist[:-1])
 close=hist[-1][4];distance=close/now-1
 if old40<old60 and hist[-2][4]<=prior and 0<distance<=.15:return round(distance, 8)
def impulse(hist):
 if len(hist)<22:return None
 r=hist[-1];prior=hist[-2];previous=prior[4]
 atr=st.mean(max(hist[i][2]-hist[i][3],abs(hist[i][2]-hist[i-1][4]),abs(hist[i][3]-hist[i-1][4])) for i in range(len(hist)-21,len(hist)-1))
 if not atr or not r[2]>r[3] or r[1]-previous > -.5*atr or r[4]>previous:return None
 clv=(r[4]-r[3])/(r[2]-r[3])
 return (clv,(previous-r[1])/atr) if clv>=.75 else None
def week_summary(b):
 out={}
 def wk(date):
  y,w,_=dt.date.fromisoformat(date).isocalendar()
  return f'{y}-W{w:02d}'
 prior=b['curve'][0]
 for c in b['curve'][1:]:
  k=wk(c['date'])
  d=out.setdefault(k,{'week':k,'base':prior,'rows':[]})
  d['rows'].append(c);prior=c
 ans=[]
 for k,x in out.items():
  a=x['base'];end=x['rows'][-1];peak=a['nav'];dd=0
  for r in x['rows']:peak=max(peak,r['nav']);dd=min(dd,r['nav']/peak-1)
  ans.append(dict(week=k,local_return=end['nav']/a['nav']-1,jpy_return=end['nav_jpy']/a['nav_jpy']-1,
   benchmark_return=end['benchmark']/a['benchmark']-1,trades=sum(wk(t['date'])==k for t in b['trades']),max_drawdown=dd))
 return ans
def step(b,date,dates,bm,allbars,events,lots,fx,anchor):
 i=dates.index(date)
 length=265 if b['strategy']=='trend200' else 22
 expected=dates[max(0,i-length+1):i+1]
 h={}
 for s in lots:
  bs=allbars[s]
  if len(expected)==length and all(valid(bs.get(d)) for d in expected):
   h[s]=[bs[d] for d in expected]
 needed=set(b['positions'])|{p['symbol'] for p in b['pending']}
 if len(h)<math.ceil(len(lots)*.80):raise ValueError(f'{date} coverage {len(h)}/{len(lots)} < 80%')
 if any(not valid(allbars[s].get(date)) for s in b['positions']):raise ValueError(f'{date} held-symbol missing or unusable bar')
 if fx is None:raise ValueError(f'{date} FX reference unavailable')
 for s in needed:
  if any(e['session']==date and e['kind']=='splits' for e in events[s]):raise ValueError(f'{date} split on held/pending {s}; reconcile before advance')
 # Dividends accrued on ex-date to prior-close holders; no reuse on same morning.
 for s,x in b['positions'].items():
  for e in events[s]:
   if e['session']==date and e['kind']=='dividends':
    cash=x['qty']*float(e['raw']['amount']);b['cash']+=cash
    b.setdefault('dividends',[]).append(dict(date=date,symbol=s,amount=cash))
 for p in b['pending']:
  s=p['symbol'];r=allbars[s].get(date)
  if p['side']!='SELL' or s not in b['positions']:continue
  if usable_open(r):sell(b,s,date,r[1],'trend_exit_open_proxy')
  else:track(b,s,date,'sell deferred: no tradable print')
 for p in b['pending']:
  s=p['symbol'];r=allbars[s].get(date)
  if p['side']!='BUY' or s in b['positions']:continue
  if len(b['positions'])>=SLOTS or 'qty' not in p or 'max_open' not in p:
   raise ValueError(f'{date} invalid frozen order for {s}')
  if not buy(b,s,date,r,p):track(b,s,date,'buy expired: opening price absent, no recorded volume, or above pre-set cap')
 for s,x in list(b['positions'].items()):
  r=allbars[s][date];x['price']=r[4];x['days']+=1
  if b['strategy']=='absorption' and x['days']>=5:
   if tradable(r):sell(b,s,date,r[4],'predetermined fifth close')
   else:track(b,s,date,'exit deferred: no tradable print')
 b['nav']=b['cash']+sum(x['qty']*x['price'] for x in b['positions'].values())
 assert b['cash']>=-1e-7 and len(b['positions'])<=SLOTS
 b['nav_jpy']=b['nav']*fx
 b['last_session']=date;b['status']='active'
 b['curve'].append(dict(date=date,nav=b['nav'],nav_jpy=b['nav_jpy'],benchmark=100*bm[date][4]/anchor))
 p=[]; ranked=[]
 def order(s,side):return dict(symbol=s,side=side,signal_date=date)
 if b['strategy']=='trend200':
  for s,x in sorted(b['positions'].items()):
   if s in h and h[s][-1][4]<m200(h[s]):p.append(order(s,'SELL'))
   elif s not in h and not any(o['symbol']==s and o['side']=='SELL' for o in p) and any(o['symbol']==s and o['side']=='SELL' for o in b['pending']):p.append(order(s,'SELL'))
  cand=[]
  for s,z in h.items():
   if s in b['positions']:continue
   dist=recovery200(z)
   if dist is not None:cand.append((dist,s))
  ranked=[s for _,s in sorted(cand)]
 elif i>0 and bm[date][4]/bm[dates[i-1]][4]-1<=-.01:
  cand=[]
  for s,z in h.items():
   a=impulse(z)
   if a and s not in b['positions']:cand.append((-a[0],-a[1],s))
  ranked=[s for _,_,s in sorted(cand)]
 # Reserve prior-close cash and slots; nothing freed by a next-open sale is assumed.
 available=b['cash'];slots=SLOTS-len(b['positions'])
 for s in ranked:
  if slots<=0 or available<=0:break
  o=buy_order(s,date,h[s][-1][4],lots[s],min(available,b['nav']/SLOTS))
  if o:
   p.append(o);available-=o['budget'];slots-=1
 b['pending']=p
 b['weeks']=week_summary(b)
 return len(h)
def run(state,cache,u,targets):
 coverage={}
 cdt=dt.datetime.now(dt.timezone.utc)
 from zoneinfo import ZoneInfo
 for m,info in u.items():
  target=targets[m];bm=bars(cache,info['benchmark']);dates=list(bm)
  subset=[b for b in state['books'] if b['market']==m]
  row=coverage[m]=dict(requested=len(info['symbols']),eligible=sum(valid(bars(cache,s).get(target)) for s in info['symbols']),session=target)
  local=cdt.astimezone(ZoneInfo('Asia/Tokyo' if m=='JP' else 'America/New_York'))
  cutoff=EARLY_CLOSES.get(m,{}).get(target,dt.time(16,0) if m=='JP' else dt.time(16,30))
  if target>local.date().isoformat() or (target==local.date().isoformat() and local.time()<cutoff):
   row['error']='session not known completed';continue
  if not price(bm.get(ANCHOR),4):
   row['error']='benchmark anchor unavailable';continue
  ab={s:bars(cache,s) for s in info['symbols']}
  ev={s:read(cache/f'{s}.events') if (cache/f'{s}.events').exists() else [] for s in ab}
  fxbook=bars(cache,'JPY=X') if m=='US' else {}
  snapshot=copy.deepcopy(subset)
  try:
   for i,b in enumerate(snapshot):
    todo=verified_todo(m,b['last_session'],target,bm)
    for d in todo:
     ix=dates.index(d);pr=bm[dates[ix-1]][4]
     if not .55 <= bm[d][4]/pr <= 1.8:raise ValueError(f'{d} benchmark price scale discontinuity')
     # Use FX dated strictly before equity session to prevent using later same-day marks.
     far=[f for f,r in fxbook.items() if f<d and price(r,4)]
     f=far[-1] if far else None
     rate=1.0 if m=='JP' else (fxbook[f][4] if f and (dt.date.fromisoformat(d)-dt.date.fromisoformat(f)).days<=7 else None)
     row['eligible']=step(b,d,dates,bm,ab,ev,info['symbols'],rate,bm[ANCHOR][4])
     if m=='US':b['fx_as_of']=f;b['fx_rate']=rate
   for old,new in zip(subset,snapshot):old.update(new)
  except (ValueError,AssertionError) as e:
   row['error']=str(e);row['eligible']=None
  archive=[]
  for s,book in sorted({**ab,info['benchmark']:bm,**({'JPY=X':fxbook} if fxbook else {})}.items()):
   archive.append((s,hashlib.sha256(json.dumps([(d,r) for d,r in book.items() if d<=target],separators=(',',':')).encode()).hexdigest()))
  row['data_sha256']=hashlib.sha256(json.dumps(archive,separators=(',',':')).encode()).hexdigest()
 state['coverage']=coverage
 state['updated_at']=cdt.isoformat(timespec='seconds')
 return state
def main():
 p=argparse.ArgumentParser();p.add_argument('--cache',default=str(P/'cache'));p.add_argument('--state',default=str(P/'state.json'));p.add_argument('--jp',required=True);p.add_argument('--us',required=True);a=p.parse_args()
 statepath=pathlib.Path(a.state)
 state=read(statepath) if statepath.exists() else dict(schema=1,books=[seed(m,s) for m in ('JP','US') for s in RULES],research=[])
 if state['schema']!=1:raise ValueError('unknown schema')
 out=run(state,pathlib.Path(a.cache),read(P/'universe.json'),{'JP':a.jp,'US':a.us})
 temp=statepath.with_suffix('.tmp')
 temp.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False)+'\n');temp.replace(statepath)
 print(json.dumps(out['coverage'],ensure_ascii=False))
if __name__=='__main__':main()
