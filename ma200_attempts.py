"""MA200 recovery episode study: count close crossovers until sustained recovery."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import yfinance as yf
from trade_backtest import universe
from strategy_study import regimes

def episodes(close,below_days=30,confirm=20,window=120):
    ma=close.rolling(200,min_periods=200).mean()
    above=(close>ma).to_numpy()
    valid=(close.notna()&ma.notna()).to_numpy()
    below=0; active=None; streak=0; out=[]
    for i in range(len(close)):
        if not valid[i]:
            if active is not None:
                active.update(status="censored",end=i-1);out.append(active)
            below=0;active=None;streak=0;continue
        if active is not None and i-active["start"]>=window:
            active.update(status="timeout",end=i-1);out.append(active);active=None;streak=0
        cross=i>0 and valid[i-1] and not above[i-1] and above[i]
        if active is None and cross and below>=below_days:
            active=dict(start=i,attempts=[],status="open")
        if active is not None:
            if cross:active["attempts"].append(i)
            streak=streak+1 if above[i] else 0
            if streak>=confirm:
                active.update(status="success",end=i);out.append(active);active=None;streak=0
        below=0 if above[i] else below+1
    if active is not None:
        active.update(status="censored",end=len(close)-1);out.append(active)
    return out

def summarize(eps):
    finished=[e for e in eps if e["status"]!="censored"]
    success=[e for e in finished if e["status"]=="success"]
    counts=[len(e["attempts"]) for e in success]
    rows=[]
    for k in range(1,11):
        reached=[e for e in eps if len(e["attempts"])>=k]
        # An attempt is resolved on the next down-cross, sustained success, or timeout.
        resolved=[e for e in reached if len(e["attempts"])>k or e["status"]!="censored"]
        winners=[e for e in resolved if e["status"]=="success" and len(e["attempts"])==k]
        returns=[e["returns"][k-1] for e in reached if e["returns"][k-1] is not None]
        rows.append(dict(attempt=k,reached=len(reached),resolved=len(resolved),success=len(winners),rate=round(100*len(winners)/len(resolved),2) if resolved else None,return20=round(float(np.mean(returns)),3) if returns else None,return_n=len(returns)))
    return dict(episodes=len(eps),success=len(success),timeout=sum(e["status"]=="timeout" for e in eps),censored=len(eps)-len(finished),success_rate=round(100*len(success)/len(finished),2) if finished else None,mean_attempts=round(float(np.mean(counts)),2) if counts else None,median_attempts=float(np.median(counts)) if counts else None,distribution={str(k):counts.count(k) for k in sorted(set(counts))},rows=rows)

def main():
    syms=sorted(set(universe()))
    spy=yf.download("SPY",start="2013-01-01",auto_adjust=True,progress=False)
    if isinstance(spy.columns,pd.MultiIndex):spy.columns=spy.columns.get_level_values(0)
    spy=spy.dropna()
    spy=spy[spy.index.date<pd.Timestamp.now(tz="America/New_York").date()]
    reg=regimes(spy);dates=spy.index
    all_eps=[];covered=0
    for off in range(0,len(syms),25):
        batch=syms[off:off+25]
        try:raw=yf.download(batch,start="2013-01-01",auto_adjust=True,group_by="ticker",threads=4,progress=False,timeout=40)
        except Exception as exc:print(exc);continue
        for sym in batch:
            try:
                f=raw[sym] if isinstance(raw.columns,pd.MultiIndex) else raw
                f=f[["Open","Close","Volume"]].dropna().reindex(dates)
                if f.Close.notna().sum()<270:continue
                covered+=1
                ma=f.Close.rolling(200).mean();vol=f.Volume/f.Volume.shift(1).rolling(50).mean()
                for e in episodes(f.Close):
                    i=e["start"]
                    if dates[i]<pd.Timestamp("2015-01-01"):continue
                    e["regime"]=str(reg.iloc[i]);e["slope"]="rising" if ma.iloc[i]>ma.shift(20).iloc[i] else "falling" if ma.iloc[i]<ma.shift(20).iloc[i] else "unknown"
                    e["volume"]="high" if vol.iloc[i]>=1.5 else "normal" if np.isfinite(vol.iloc[i]) else "unknown"
                    e["returns"]=[]
                    for j in e["attempts"]:
                        r=(f.Close.iloc[j+20]/f.Open.iloc[j+1]*.999/1.001-1)*100 if j+20<len(f) else np.nan
                        e["returns"].append(float(r) if np.isfinite(r) else None)
                    all_eps.append(e)
            except (KeyError,ValueError,TypeError,IndexError):continue
        print("covered",covered,flush=True)
    if covered<350:raise RuntimeError("Insufficient coverage")
    groups={"all":summarize(all_eps)}
    for key,values in {"regime":["bull","neutral","bear"],"slope":["rising","falling"],"volume":["high","normal"]}.items():
        for value in values:groups[key+"_"+value]=summarize([e for e in all_eps if e[key]==value])
    Path("results/ma200_attempts.json").write_text(json.dumps(dict(covered=covered,universe=len(syms),start="2015-01-01",end=str(dates[-1].date()),groups=groups),ensure_ascii=False,allow_nan=False))
if __name__=="__main__":main()
