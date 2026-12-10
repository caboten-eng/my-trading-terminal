"""Compare live simple VCP rules and stricter variants without lookahead."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import yfinance as yf
from trade_backtest import universe
from strategy_study import regimes

def features(f):
    c,h,l,v=f.Close,f.High,f.Low,f.Volume
    m50=c.rolling(50).mean();m150=c.rolling(150).mean();m200=c.rolling(200).mean()
    tt=(c>m50)&(m50>m150)&(m150>m200)&(m200>m200.shift(21))&(c>=.75*c.rolling(252).max())&(c>=1.3*c.rolling(252).min())
    rs=.4*(c/c.shift(63)-1)+.2*(c.shift(63)/c.shift(126)-1)+.2*(c.shift(126)/c.shift(189)-1)+.2*(c.shift(189)/c.shift(252)-1)
    width=100*(h.rolling(5).max()-l.rolling(5).min())/h.rolling(5).max()
    vol=v.rolling(5).mean();pivot=h.shift(1).rolling(20).max()
    dist=(100*(pivot-c)/pivot).round(2)
    recent=(c>pivot).rolling(10).max().eq(1)
    return pd.DataFrame(dict(tt=tt,rs=rs,range_shrink=width<width.shift(5),vol_shrink=vol<vol.shift(5),dry=vol<=.7*v.rolling(50).mean(),dist=dist,recent=recent,open=f.Open,close=c,volume=v,vol_ratio=v/v.shift(1).rolling(50).mean()))

def main():
    syms=universe();spy=yf.download("SPY",start="2013-01-01",auto_adjust=True,progress=False)
    if isinstance(spy.columns,pd.MultiIndex):spy.columns=spy.columns.get_level_values(0)
    spy=spy.dropna();spy=spy[spy.index.date<pd.Timestamp.now(tz="America/New_York").date()]
    frames={}
    for off in range(0,len(syms),25):
        batch=syms[off:off+25]
        try:raw=yf.download(batch,start="2013-01-01",auto_adjust=True,group_by="ticker",threads=4,progress=False,timeout=40)
        except Exception as e:print(e);continue
        for sym in batch:
            try:
                f=raw[sym] if isinstance(raw.columns,pd.MultiIndex) else raw
                f=f[["Open","High","Low","Close","Volume"]].dropna().reindex(spy.index)
                if f.Close.notna().sum()>=253:frames[sym]=features(f)
            except (KeyError,ValueError,TypeError):continue
    if len(frames)<350:raise RuntimeError("Insufficient coverage")
    ranks=(pd.DataFrame({s:f.rs for s,f in frames.items()}).rank(axis=1,pct=True)*99).round().clip(1,99)
    reg=regimes(spy)
    obs={};daily={}
    for sym,f in frames.items():
        base=f.tt&(ranks[sym]>=70)&f.dist.between(0,5)&~f.recent
        r=f.range_shrink;v=f.vol_shrink;dry=f.dry
        masks={"current":base&(r|v),"range_only":base&r&~v,"volume_only":base&v&~r,"both":base&r&v,"dry":base&(r|v)&dry,"both_dry":base&r&v&dry,"rs80":base&(r|v)&(ranks[sym]>=80),"rs90":base&(r|v)&(ranks[sym]>=90),"near3":base&(r|v)&f.dist.between(0,3),"both_near3":base&r&v&f.dist.between(0,3)}
        for key,mask in masks.items():
            mask=mask.fillna(False)
            daily.setdefault(key,[]).append(mask.astype(int))
            first=mask&~mask.shift(1,fill_value=False)&(f.index>=pd.Timestamp("2015-01-01"))
            for n in (10,20,40):
                ret=100*(f.close.shift(-n)/f.open.shift(-1)*.999/1.001-1)
                bm=100*(spy.Close.shift(-n)/spy.Open.shift(-1)-1)
                ok=first&np.isfinite(ret)&np.isfinite(bm)
                for i in np.flatnonzero(ok.to_numpy()):
                    year=f.index[i].year
                    period="2015-2020" if year<=2020 else "2021-2023" if year<=2023 else "2024+"
                    obs.setdefault((key,n),[]).append((float(ret.iloc[i]),float(ret.iloc[i]-bm.iloc[i]),period,str(reg.iloc[i])))
    rows=[]
    for key,series in daily.items():
        cnt=pd.concat(series,axis=1).sum(axis=1).loc["2015":]
        for n in (10,20,40):
            values=obs.get((key,n),[])
            for period in ("all","2015-2020","2021-2023","2024+"):
                for regime in ("all","bull","neutral","bear"):
                    a=[x for x in values if (period=="all" or x[2]==period) and (regime=="all" or x[3]==regime)]
                    if not a:continue
                    z=np.array([x[:2] for x in a])
                    rows.append(dict(rule=key,horizon=n,period=period,regime=regime,n=len(a),mean=round(float(z[:,0].mean()),3),median=round(float(np.median(z[:,0])),3),excess=round(float(z[:,1].mean()),3),win=round(float((z[:,0]>0).mean()*100),2),avg_candidates=round(float(cnt.mean()),2),latest_candidates=int(cnt.iloc[-1])))
    Path("results/vcp_filter_study.json").write_text(json.dumps(dict(covered=len(frames),start="2015-01-01",end=str(spy.index[-1].date()),rows=rows),allow_nan=False))
if __name__=="__main__":main()
