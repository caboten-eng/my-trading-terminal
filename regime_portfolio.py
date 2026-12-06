"""Portfolio comparison of market regime entry filters, no broker orders."""
import json
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
import pandas as pd
import yfinance as yf
from trade_backtest import universe
from strategy_study import signals, regimes, LABELS

KEYS=("vcp_proxy","pivot_volume","high52","momentum","pullback","squeeze")
MODES=("all","bull","avoid_bear","recovery","allocation")
INITIAL=100000
FEE=.001

def exposure(mode, regime, improving):
    if mode=="all": return 1.
    if mode=="bull": return float(regime=="bull")
    if mode=="avoid_bear": return float(regime in ("bull","neutral"))
    if mode=="recovery": return float(regime=="bull" or improving)
    return {"bull":1.,"neutral":.4}.get(regime,0.)

def simulate(op,lo,cl,hits,reg,improving,mode,first):
    cash=float(INITIAL); pos={}; pending=[]; curve=[]; pnl=[]; invested=[]
    for i in range(first,len(op)):
        # Existing positions: opening exits before new opening orders.
        for j,p in list(pos.items()):
            shares,entry,day,cost,last=p
            o=op[i,j]
            if np.isfinite(o) and (o<=entry*.93 or i-day>=40):
                proceeds=shares*o*(1-FEE);cash+=proceeds;pnl.append(proceeds-cost);del pos[j]
        if i>first:
            target=exposure(mode,reg[i-1],improving[i-1])
            # Existing positions are not forcibly sold when target falls.
            # Missing opens use last known close for conservative sizing.
            gross=sum(p[0]*(op[i,j] if np.isfinite(op[i,j]) else p[4]) for j,p in pos.items())
            equity=cash+gross
            for j in pending:
                o=op[i,j]
                if j in pos or len(pos)>=10 or not np.isfinite(o) or o<=0:continue
                budget=min(cash,equity/10,max(0,equity*target-gross))
                shares=int(budget/(o*(1+FEE)))
                if shares<=0:continue
                cost=shares*o*(1+FEE);cash-=cost;gross+=shares*o
                pos[j]=(shares,o,i,cost,o)
        # Intraday stops occur AFTER opening orders; proceeds not available at open.
        for j,p in list(pos.items()):
            shares,entry,day,cost,last=p
            if np.isfinite(lo[i,j]) and lo[i,j]<=entry*.93:
                px=min(entry*.93,op[i,j]) if np.isfinite(op[i,j]) else entry*.93
                proceeds=shares*px*(1-FEE);cash+=proceeds;pnl.append(proceeds-cost);del pos[j]
        gross=0
        for j,p in list(pos.items()):
            shares,entry,day,cost,last=p
            if np.isfinite(cl[i,j]):last=cl[i,j]
            pos[j]=(shares,entry,day,cost,last);gross+=shares*last
        eq=cash+gross;curve.append(eq);invested.append(gross/eq if eq>0 else 0)
        pending=np.flatnonzero(hits[i]) if exposure(mode,reg[i],improving[i])>0 else []
    a=np.array(curve);peak=np.maximum.accumulate(np.r_[INITIAL,a])[1:]
    return dict(equity=round(float(a[-1]),2),return_pct=round(float((a[-1]/INITIAL-1)*100),2),mdd=round(float((a/peak-1).min()*100),2),trades=len(pnl),win=round(100*sum(x>0 for x in pnl)/len(pnl),2) if pnl else None,exposure=round(float(np.mean(invested)*100),2),curve=[round(float(x),2) for x in a])

def main():
    symbols=sorted(set(universe()))
    spy=yf.download("SPY",start="2013-01-01",auto_adjust=True,progress=False)
    if isinstance(spy.columns,pd.MultiIndex):spy.columns=spy.columns.get_level_values(0)
    spy=spy.dropna()
    spy=spy[spy.index.date<pd.Timestamp.now(tz="America/New_York").date()]
    dates=spy.index;first=int(dates.searchsorted(pd.Timestamp("2015-01-01")))
    reg=regimes(spy).to_numpy()
    c=spy.Close;ma50=c.rolling(50).mean()
    improving=((c>ma50)&(c.shift(1)<=ma50.shift(1))&(c>c.shift(20))).rolling(10,min_periods=1).max().fillna(0).astype(bool).to_numpy()
    frames=[];hits={k:[] for k in KEYS}
    for i in range(0,len(symbols),25):
        raw=yf.download(symbols[i:i+25],start="2013-01-01",auto_adjust=True,group_by="ticker",threads=4,progress=False,timeout=40)
        for sym in symbols[i:i+25]:
            try:
                f=raw[sym] if isinstance(raw.columns,pd.MultiIndex) else raw
                f=f[["Open","High","Low","Close","Volume"]].dropna()
                if len(f)<270:continue
                f=f.reindex(dates);sg=signals(f)
                frames.append(f[["Open","Low","Close"]].to_numpy())
                for k in KEYS:hits[k].append(sg[k].fillna(False).to_numpy(dtype=bool))
            except (KeyError,ValueError,TypeError):continue
        print("Coverage",len(frames),flush=True)
    if len(frames)<350:raise RuntimeError("Insufficient coverage")
    op,lo,cl=np.stack(frames,axis=1).transpose(2,0,1)
    rows=[]
    for key in KEYS:
        h=np.stack(hits[key],axis=1)
        for mode in MODES:
            r=simulate(op,lo,cl,h,reg,improving,mode,first)
            r.update(strategy=key,label=LABELS[key],mode=mode)
            rows.append(r)
    p=Path("results/regime_portfolio.json")
    p.write_text(json.dumps(dict(updated_at=datetime.now(timezone.utc).isoformat(),dates=[str(x.date()) for x in dates[first:]],covered=len(frames),rows=rows),ensure_ascii=False,allow_nan=False),encoding="utf-8")

if __name__=="__main__":main()
