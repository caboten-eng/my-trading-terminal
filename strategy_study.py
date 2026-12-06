"""Compare daily screening signals on identical forward-return horizons.
Current constituents only: survivorship bias. Not a portfolio backtest.
Signal at close, entry next open, exit at Nth session close.
"""
import json
from pathlib import Path
from datetime import datetime, timezone
import numpy as np
import pandas as pd
import yfinance as yf
from trade_backtest import universe, signal

LABELS={"ma200":"200日線回復","vcp_proxy":"VCP近似セットアップ","high52":"52週高値突破","pivot_volume":"ピボット突破＋出来高","volume":"出来高急増","momentum":"モメンタム","pullback":"50日線反発","golden":"ゴールデンクロス","squeeze":"BBスクイーズ突破","gap":"ギャップアップ","rsi":"RSI反発"}
LABELS.update({"gap3":"GAP 3%以上","gap10":"GAP 10%以上","gap_volume":"GAP 5%＋出来高3倍","gap_green":"GAP 5%＋陽線","gap_high":"GAP 5%＋20日高値突破","gap_weak":"GAP 5%＋直前下降トレンド","gap_trend":"GAP 5%＋直前上昇トレンド"})
HORIZONS=(5,10,20,40)

def signals(f):
    c,h,l,o,v=(f[x] for x in ("Close","High","Low","Open","Volume"))
    m50=c.rolling(50).mean(); m200=c.rolling(200).mean()
    trend=(c>m50)&(m50>m200)&(m200>m200.shift(20))
    vol=v/v.shift(1).rolling(50).mean()
    pivot=h.shift(1).rolling(15).max()
    hi=h.shift(1).rolling(252).max()
    width=4*c.rolling(20).std()/c.rolling(20).mean()
    delta=c.diff()
    gain=delta.clip(lower=0).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    loss=(-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    rsi=100-100/(1+gain/loss.replace(0,np.nan))
    ranges=[(h.shift(i).rolling(20).max()-l.shift(i).rolling(20).min())/h.shift(i).rolling(20).max() for i in (40,20,0)]
    gap=o/c.shift(1)-1
    gap5=gap>=.05-1e-12
    prior_weak=(c.shift(1)<m50.shift(1))&(m50.shift(1)<m200.shift(1))&(m50.shift(1)<m50.shift(21))
    prior_high=h.shift(1).rolling(20).max()
    def first(x): return x & ~x.shift(1,fill_value=False)
    return {
      "ma200":signal(f)[0],
      "vcp_proxy":first(trend&(ranges[0]>ranges[1])&(ranges[1]>ranges[2])&(v.rolling(5).mean()<=.7*v.rolling(50).mean())&(c/pivot).between(.95,1.05)),
      "high52":(c>hi)&(c.shift(1)<=hi.shift(1)),
      "pivot_volume":(c>pivot)&(c.shift(1)<=pivot.shift(1))&(vol>=1.5)&trend,
      "volume":(c>o)&(vol>=3),
      "momentum":first(trend&(c/c.shift(126)>=1.3)),
      "pullback":trend&(l<=m50*1.02)&(c>m50)&(c>o)&(c.shift(1)<=m50.shift(1)*1.02),
      "golden":(m50>m200)&(m50.shift(1)<=m200.shift(1)),
      "squeeze":(width.shift(1)<=width.shift(2).rolling(120).quantile(.2))&(c>c.shift(1).rolling(20).mean()+2*c.shift(1).rolling(20).std()),
      "gap":gap5,
      "gap3":gap>=.03-1e-12,
      "gap10":gap>=.10-1e-12,
      "gap_volume":gap5&(vol>=3),
      "gap_green":gap5&(c>o),
      "gap_high":gap5&(o>prior_high),
      "gap_weak":gap5&prior_weak,
      "gap_trend":gap5&trend.shift(1,fill_value=False),
      "rsi":(rsi>30)&(rsi.shift(1)<=30)
    }

def regimes(benchmark):
    c=benchmark.Close
    ma=c.rolling(200).mean()
    fast=c.rolling(50).mean()
    return pd.Series(np.select([(c>ma)&(fast>ma)&(ma>ma.shift(20)),c<ma],["bull","bear"],default="neutral"),index=c.index).where(ma.shift(20).notna(),"unknown")

def observations(f, benchmark, start):
    f=f.reindex(benchmark.index)
    entry=f.Open.shift(-1)
    regime=regimes(benchmark)
    out={}
    for key,hit in signals(f).items():
        out[key]={}
        for n in HORIZONS:
            # round-trip 0.1% each side
            ret=(f.Close.shift(-n)/entry*(.999/1.001)-1)*100
            spy=(benchmark.Close.shift(-n)/benchmark.Open.shift(-1)-1)*100
            valid=hit.fillna(False)&(f.index>=pd.Timestamp(start))&entry.gt(0)&np.isfinite(ret)&np.isfinite(spy)
            out[key][n]=list(zip(ret[valid].tolist(),(ret-spy)[valid].tolist(),f.index[valid].year.tolist(),regime[valid].tolist()))
    return out

def summarize(values):
    if not values: return dict(count=0)
    a=np.array([v[:2] for v in values],dtype=float)
    return dict(count=len(values),mean=round(float(a[:,0].mean()),3),median=round(float(np.median(a[:,0])),3),win=round(float((a[:,0]>0).mean()*100),2),excess=round(float(a[:,1].mean()),3),p10=round(float(np.quantile(a[:,0],.1)),3),p90=round(float(np.quantile(a[:,0],.9)),3))

def main():
    symbols=universe()
    benchmark=yf.download("SPY",start="2013-01-01",auto_adjust=True,progress=False)
    if isinstance(benchmark.columns,pd.MultiIndex): benchmark.columns=benchmark.columns.get_level_values(0)
    benchmark=benchmark.dropna()
    if benchmark.index[-1].date()>=pd.Timestamp.now(tz="America/New_York").date():
        benchmark=benchmark.iloc[:-1]
    totals={k:{n:[] for n in HORIZONS} for k in LABELS}
    covered=0
    for i in range(0,len(symbols),25):
        raw=yf.download(symbols[i:i+25],start="2013-01-01",auto_adjust=True,group_by="ticker",threads=4,progress=False,timeout=40)
        for sym in symbols[i:i+25]:
            try:
                f=raw[sym] if isinstance(raw.columns,pd.MultiIndex) else raw
                f=f[["Open","High","Low","Close","Volume"]].dropna()
                if len(f)<270: continue
                obs=observations(f,benchmark,"2015-01-01")
                for k in LABELS:
                    for n in HORIZONS: totals[k][n].extend(obs[k][n])
                covered+=1
            except (KeyError,ValueError,TypeError): continue
        print("Coverage",covered,flush=True)
    if covered<350: raise RuntimeError("Insufficient universe coverage")
    rows=[]
    for k,label in LABELS.items():
        stats={}
        by_year={}
        by_regime={}
        for n,values in totals[k].items():
            stats[str(n)]=summarize(values)
            for year in range(2015,benchmark.index[-1].year+1):
                by_year.setdefault(str(year),{})[str(n)]=summarize([v for v in values if v[2]==year])
            for regime in ("bull","neutral","bear"):
                by_regime.setdefault(regime,{})[str(n)]=summarize([v for v in values if v[3]==regime])
        rows.append(dict(id=k,label=label,stats=stats,by_year=by_year,by_regime=by_regime))
    p=Path("results/strategy_study.json")
    p.write_text(json.dumps(dict(updated_at=datetime.now(timezone.utc).isoformat(),start="2015-01-01",end=str(benchmark.index[-1].date()),covered=covered,universe=len(symbols),rows=rows),ensure_ascii=False,allow_nan=False),encoding="utf-8")

if __name__=="__main__": main()
