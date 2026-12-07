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
MODES=("all","bull","avoid_bear","recovery","allocation","breadth_bull","breadth_recovery","breadth_allocation","spy_trim","breadth_trim","breadth_trim_soft")
TRIM_MODES=("spy_trim","breadth_trim","breadth_trim_soft")
MODES += tuple(f"{m}_{n}d" for m in TRIM_MODES for n in (3,5))
EXIT_RULES=("time40","fixed15","fixed20","fixed25","fixed30","fixed50","trail5","trail8","trail10","trail15","ma10","ma20","ma50","ma20_2","ma20_3","low10","low20","breakeven10","atr2","atr3","atr4","partial20trail10","partial20trail15")
INITIAL=100000
FEE=.001

def exposure(mode, regime, improving, breadth="unknown", breadth_improving=False):
    if mode=="spy_trim": return {"bull":1.,"neutral":.4,"bear":0.}.get(regime,0.)
    if mode=="breadth_trim": return exposure("breadth_allocation",regime,improving,breadth,breadth_improving)
    if mode=="breadth_trim_soft": return 1. if regime=="bull" and breadth=="bull" else .5 if regime!="bear" and breadth in ("bull","neutral") else .1 if breadth!="unknown" and regime!="unknown" else 0.
    if mode=="breadth_bull": return float(regime=="bull" and breadth=="bull")
    if mode=="breadth_recovery": return float((regime=="bull" and breadth=="bull") or (improving and breadth_improving))
    if mode=="breadth_allocation": return 1. if regime=="bull" and breadth=="bull" else .4 if regime!="bear" and breadth in ("bull","neutral") else 0.
    if mode=="all": return 1.
    if mode=="bull": return float(regime=="bull")
    if mode=="avoid_bear": return float(regime in ("bull","neutral"))
    if mode=="recovery": return float(regime=="bull" or improving)
    return {"bull":1.,"neutral":.4}.get(regime,0.)

def confirmed_caps(targets, days):
    """Lower cap only after N consecutive sessions at or below that cap.
    Improvement raises cap immediately. All inputs are completed-close observations."""
    raw=pd.Series(targets,dtype=float)
    delayed=raw.rolling(days,min_periods=days).max().fillna(1.)
    return delayed.to_numpy()

def simulate(op,lo,cl,hits,reg,improving,mode,first,breadth=None,breadth_improving=None,exit_rule="time40",high=None,exit_signals=None,atr=None,initial_rule="7",risk_pct=0,prior_low=None):
    breadth = np.full(len(op),"unknown") if breadth is None else breadth
    breadth_improving = np.zeros(len(op),dtype=bool) if breadth_improving is None else breadth_improving
    delay=int(mode[-2]) if mode.endswith(("3d","5d")) else 1
    base_mode=mode[:-3] if delay>1 else mode
    targets=np.array([exposure(base_mode,r,i,b,bi) for r,i,b,bi in zip(reg,improving,breadth,breadth_improving)])
    sell_caps=confirmed_caps(targets,delay)
    cash=float(INITIAL); pos={}; pending=[]; curve=[]; pnl=[]; invested=[]; regime_exits=0; held=[]; peaks={}; stops={}; partial={}; turnover=0.; partial_count=0
    for i in range(first,len(op)):
        # Existing positions: opening exits before new opening orders.
        for j,p in list(pos.items()):
            shares,entry,day,cost,last=p
            o=op[i,j]
            level=stops[j]
            close_exit=exit_signals is not None and i>day and exit_signals[i-1,j]
            if np.isfinite(o) and (o<=level or (exit_rule=="time40" and i-day>=40) or close_exit or (exit_rule.startswith("fixed") and o>=entry*(1+int(exit_rule[5:])/100))):
                proceeds=shares*o*(1-FEE);cash+=proceeds;pnl.append(proceeds-cost+(partial[j] or 0));held.append(i-day+1);turnover+=shares*o;del pos[j];peaks.pop(j); stops.pop(j); partial.pop(j)
        if i>first:
            target=targets[i-1]
            # Existing positions are not forcibly sold when target falls.
            # Missing opens use last known close for conservative sizing.
            gross=sum(p[0]*(op[i,j] if np.isfinite(op[i,j]) else p[4]) for j,p in pos.items())
            equity=cash+gross
            if base_mode in TRIM_MODES:
                # Sell whole positions, weakest return first, using prior close only for ranking.
                # Opening prices determine execution and current exposure.
                ranked=sorted(pos,key=lambda j:(pos[j][4]/pos[j][1]-1,j))
                for j in ranked:
                    if gross <= sell_caps[i-1]*equity+1e-8: break
                    shares,entry,day,cost,last=pos[j]
                    o=op[i,j]
                    if not np.isfinite(o) or o<=0: continue
                    proceeds=shares*o*(1-FEE)
                    cash+=proceeds; gross-=shares*o; equity-=shares*o*FEE
                    pnl.append(proceeds-cost+(partial[j] or 0)); held.append(i-day+1); turnover+=shares*o; del pos[j]; peaks.pop(j); stops.pop(j); partial.pop(j); regime_exits+=1
            # Partial profit at the opening auction, after full exits and before buys.
            if exit_rule.startswith("partial"):
                for j,p in list(pos.items()):
                    shares,entry,day,cost,last=p
                    o=op[i,j]
                    if partial[j] is None and shares>=2 and np.isfinite(o) and o>=entry*1.20:
                        qty=shares//2; basis=cost*qty/shares
                        proceeds=qty*o*(1-FEE)
                        cash+=proceeds; gross-=qty*o; equity-=qty*o*FEE
                        turnover+=qty*o; partial[j]=proceeds-basis; partial_count+=1
                        pos[j]=(shares-qty,entry,day,cost-basis,last)
            for j in pending:
                o=op[i,j]
                if j in pos or len(pos)>=10 or not np.isfinite(o) or o<=0:continue
                budget=min(cash,equity/10,max(0,equity*target-gross))
                initial=entry_stop(o,initial_rule,atr[i-1,j] if atr is not None else np.nan,prior_low[i,j] if prior_low is not None else np.nan)
                if not np.isfinite(initial) or initial<=0 or initial>=o:continue
                initial=max(initial,stop_level(o,o,exit_rule,initial))
                shares=int(budget/(o*(1+FEE)))
                if risk_pct:
                    loss=o*(1+FEE)-initial*(1-FEE)
                    shares=min(shares,int(equity*risk_pct/100/loss))
                if shares<=0:continue
                cost=shares*o*(1+FEE);cash-=cost;gross+=shares*o
                pos[j]=(shares,o,i,cost,o); peaks[j]=o; stops[j]=initial; partial[j]=None; turnover+=shares*o
        # Intraday stops occur AFTER opening orders; proceeds not available at open.
        for j,p in list(pos.items()):
            shares,entry,day,cost,last=p
            level=stops[j]
            take=entry*(1+int(exit_rule[5:])/100) if exit_rule.startswith("fixed") else np.inf
            px=None
            # If both levels touched on one daily bar, assume stop first.
            if np.isfinite(lo[i,j]) and lo[i,j]<=level:
                px=min(level,op[i,j]) if np.isfinite(op[i,j]) else level
            elif high is not None and np.isfinite(high[i,j]) and high[i,j]>=take:
                px=take
            if px is not None:
                proceeds=shares*px*(1-FEE);cash+=proceeds;pnl.append(proceeds-cost+(partial[j] or 0));held.append(i-day+1);turnover+=shares*px;del pos[j];peaks.pop(j); stops.pop(j); partial.pop(j)
            elif exit_rule.startswith("partial") and partial[j] is None and shares>=2 and high is not None and np.isfinite(high[i,j]) and high[i,j]>=entry*1.20:
                qty=shares//2; basis=cost*qty/shares
                proceeds=qty*entry*1.20*(1-FEE)
                cash+=proceeds; turnover+=qty*entry*1.20
                partial[j]=proceeds-basis; partial_count+=1
                pos[j]=(shares-qty,entry,day,cost-basis,last)
        gross=0
        for j,p in list(pos.items()):
            shares,entry,day,cost,last=p
            if np.isfinite(cl[i,j]):last=cl[i,j]
            if high is not None and np.isfinite(high[i,j]):peaks[j]=max(peaks[j],high[i,j])
            if exit_rule.startswith("atr"):
                if atr is not None and np.isfinite(atr[i,j]):
                    stops[j]=max(stops[j],peaks[j]-int(exit_rule[3:])*atr[i,j])
            elif exit_rule.startswith("partial"):
                if partial[j] is not None:
                    stops[j]=max(stops[j],peaks[j]*(1-int(exit_rule.split("trail")[1])/100))
            else:
                stops[j]=max(stops[j],stop_level(entry,peaks[j],exit_rule,stops[j]))
            pos[j]=(shares,entry,day,cost,last);gross+=shares*last
        eq=cash+gross;curve.append(eq);invested.append(gross/eq if eq>0 else 0)
        pending=np.flatnonzero(hits[i]) if targets[i]>0 else []
    a=np.array(curve);peak=np.maximum.accumulate(np.r_[INITIAL,a])[1:]
    return dict(equity=round(float(a[-1]),2),return_pct=round(float((a[-1]/INITIAL-1)*100),2),mdd=round(float((a/peak-1).min()*100),2),trades=len(pnl),regime_exits=regime_exits,partial_count=partial_count,avg_hold=round(float(np.mean(held)),2) if held else None,turnover=round(turnover/INITIAL,2),win=round(100*sum(x>0 for x in pnl)/len(pnl),2) if pnl else None,exposure=round(float(np.mean(invested)*100),2),curve=[round(float(x),2) for x in a])

def entry_stop(entry,rule,atr,low):
    if rule.startswith("atr"):
        return entry-int(rule[3:])*atr
    if rule=="low10":
        return low
    return entry*(1-int(rule)/100)

def stop_level(entry,peak,rule,initial=None):
    level=entry*.93 if initial is None else initial
    if rule.startswith("trail"):
        level=max(level,peak*(1-int(rule[5:])/100))
    if rule=="breakeven10" and peak>=entry*1.10:
        level=max(level,entry)
    return level

def close_exit_signals(close,low,rule):
    c=pd.DataFrame(close)
    if rule.startswith("ma"):
        parts=rule[2:].split("_")
        n=int(parts[0]); consecutive=int(parts[1]) if len(parts)>1 else 1
        below=c<c.rolling(n,min_periods=n).mean()
        return (below.rolling(consecutive,min_periods=consecutive).sum()==consecutive).to_numpy()
    if rule.startswith("low"):
        n=int(rule[3:])
        return (c<pd.DataFrame(low).shift(1).rolling(n,min_periods=n).min()).to_numpy()
    return None

def breadth_metrics(close, high, low, dates):
    c=pd.DataFrame(close,index=dates)
    h=pd.DataFrame(high,index=dates)
    l=pd.DataFrame(low,index=dates)
    m50=c.rolling(50,min_periods=50).mean()
    m200=c.rolling(200,min_periods=200).mean()
    eligible=c.notna()&m200.notna()
    count=eligible.sum(axis=1)
    b50=((c>m50)&eligible).sum(axis=1)/count.replace(0,np.nan)
    b200=((c>m200)&eligible).sum(axis=1)/count.replace(0,np.nan)
    prevhigh=h.shift(1).rolling(252,min_periods=252).max()
    prevlow=l.shift(1).rolling(252,min_periods=252).min()
    eligible52=c.notna()&prevhigh.notna()&prevlow.notna()
    nh=((h>prevhigh)&eligible52).sum(axis=1)
    nl=((l<prevlow)&eligible52).sum(axis=1)
    balance=(nh-nl).rolling(5,min_periods=5).sum()
    valid=(count>=200)&(eligible52.sum(axis=1)>=200)
    bull=(b50>=.60)&(b200>=.60)&(balance>0)
    bear=(b50<.40)|(b200<.40)|(balance<0)
    state=pd.Series(np.select([bull,bear],["bull","bear"],default="neutral"),index=dates).where(valid,"unknown")
    improving=((b50>=.50)&(b50-b50.shift(10)>=.10)&(b200>=b200.shift(10))&(balance>0)&valid).fillna(False)
    return state,improving,b50,b200,nh,nl,count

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
    frames=[];highs=[];lows=[];hits={k:[] for k in KEYS}
    for i in range(0,len(symbols),25):
        raw=yf.download(symbols[i:i+25],start="2013-01-01",auto_adjust=True,group_by="ticker",threads=4,progress=False,timeout=40)
        for sym in symbols[i:i+25]:
            try:
                f=raw[sym] if isinstance(raw.columns,pd.MultiIndex) else raw
                f=f[["Open","High","Low","Close","Volume"]].dropna()
                if len(f)<270:continue
                f=f.reindex(dates);sg=signals(f)
                frames.append(f[["Open","Low","Close"]].to_numpy())
                highs.append(f.High.to_numpy());lows.append(f.Low.to_numpy())
                for k in KEYS:hits[k].append(sg[k].fillna(False).to_numpy(dtype=bool))
            except (KeyError,ValueError,TypeError):continue
        print("Coverage",len(frames),flush=True)
    if len(frames)<350:raise RuntimeError("Insufficient coverage")
    op,lo,cl=np.stack(frames,axis=1).transpose(2,0,1)
    bs,bi,b50,b200,nh,nl,count=breadth_metrics(cl,np.stack(highs,axis=1),np.stack(lows,axis=1),dates)
    rows=[]
    high=np.stack(highs,axis=1)
    prev=np.vstack([np.full((1,cl.shape[1]),np.nan),cl[:-1]])
    tr=np.maximum(high-lo,np.maximum(np.abs(high-prev),np.abs(lo-prev)))
    atr=pd.DataFrame(tr).ewm(alpha=1/14,adjust=False,min_periods=14).mean().to_numpy()
    prior_low=pd.DataFrame(lo).shift(1).rolling(10,min_periods=10).min().to_numpy()
    # All 17 regime variants retained; exit sweep limited to 3 representative modes.
    exit_cache={rule:close_exit_signals(cl,lo,rule) for rule in EXIT_RULES}
    for key in KEYS:
        h=np.stack(hits[key],axis=1)
        for mode in MODES:
            r=simulate(op,lo,cl,h,reg,improving,mode,first,bs.to_numpy(),bi.to_numpy())
            r.update(strategy=key,label=LABELS[key],mode=mode)
            r.update(exit_rule="time40",initial_rule="7",risk_pct=0)
            rows.append(r)
        for rule in EXIT_RULES[1:]:
            for mode in ("all","bull","breadth_trim_3d"):
                r=simulate(op,lo,cl,h,reg,improving,mode,first,bs.to_numpy(),bi.to_numpy(),rule,high,exit_cache[rule],atr)
                r.update(strategy=key,label=LABELS[key],mode=mode,exit_rule=rule,initial_rule="7",risk_pct=0)
                rows.append(r)
        # Focused risk sweep: keep exit and market rules fixed for fair comparisons.
        for rule in ("trail10","ma20","atr3","partial20trail10"):
            for mode in ("bull","breadth_trim_3d"):
                for initial_rule in ("3","5","7","10","15","atr2","atr3","low10"):
                    for risk_pct in (0,.5,1):
                        if initial_rule=="7" and risk_pct==0:continue
                        r=simulate(op,lo,cl,h,reg,improving,mode,first,bs.to_numpy(),bi.to_numpy(),rule,high,exit_cache[rule],atr,initial_rule,risk_pct,prior_low)
                        r.update(strategy=key,label=LABELS[key],mode=mode,exit_rule=rule,initial_rule=initial_rule,risk_pct=risk_pct)
                        # Keep summary only for expanded grid; daily curves retained for baseline.
                        r.pop("curve")
                        rows.append(r)
    p=Path("results/regime_portfolio.json")
    p.write_text(json.dumps(dict(updated_at=datetime.now(timezone.utc).isoformat(),dates=[str(x.date()) for x in dates[first:]],covered=len(frames),rows=[r for r in rows if "curve" in r],risk_rows=[r for r in rows if "curve" not in r],breadth=dict(above50=[None if not np.isfinite(x) else round(float(x)*100,2) for x in b50.iloc[first:]],above200=[None if not np.isfinite(x) else round(float(x)*100,2) for x in b200.iloc[first:]],newhigh=nh.iloc[first:].astype(int).tolist(),newlow=nl.iloc[first:].astype(int).tolist(),eligible=count.iloc[first:].astype(int).tolist(),state=bs.iloc[first:].tolist())),ensure_ascii=False,allow_nan=False),encoding="utf-8")

if __name__=="__main__":main()
