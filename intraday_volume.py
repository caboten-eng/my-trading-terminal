"""Regular-session cumulative relative volume scanner."""
import json
from pathlib import Path
import pandas as pd
import numpy as np
import yfinance as yf
import pandas_market_calendars as mcal
from extended_hours import universe

STEP=pd.Timedelta(minutes=5)
MIN_HISTORY=30
def measure(frame,schedule,cutoff):
    if frame.empty or frame.index.tz is None:return None
    f=frame[["Close","Volume"]].copy().sort_index()
    f.index=f.index.tz_convert("UTC")
    f=f[~f.index.duplicated(keep="last")]
    today=schedule.iloc[-1]
    n=int((min(cutoff,today.market_close)-today.market_open)//STEP)
    if n<1:return None
    def bars(row,k):
        idx=pd.date_range(row.market_open,periods=k,freq=STEP)
        x=f.reindex(idx)
        if x.isna().any().any() or (x.Volume<0).any() or (x.Close<=0).any():return None
        return x
    cur=bars(today,n)
    if cur is None:return None
    prev=schedule.iloc[-2]
    p=bars(prev,int((prev.market_close-prev.market_open)//STEP))
    if p is None:return None
    hist=[];old=[]
    for _,r in schedule.iloc[:-1].tail(50).iterrows():
        if r.market_close-r.market_open<n*STEP:continue
        x=bars(r,n)
        if x is None:continue
        hist.append(float(x.Volume.sum()))
        if n>3:old.append(float(x.Volume.iloc[:-3].sum()))
    if len(hist)<MIN_HISTORY or np.mean(hist)<=0:return None
    vol=float(cur.Volume.sum());avg=float(np.mean(hist))
    rel=100*(vol/avg-1)
    accel=None
    if n>3 and np.mean(old)>0:
        accel=rel-100*(float(cur.Volume.iloc[:-3].sum())/np.mean(old)-1)
    price=float(cur.Close.iloc[-1]);base=float(p.Close.iloc[-1])
    return dict(price=round(price,4),change_pct=round(100*(price/base-1),2),relative_pct=round(rel,2),accel_pp=round(accel,2) if accel is not None else None,volume=int(vol),average_volume=round(avg),history_days=len(hist),quote_at=(today.market_open+n*STEP).isoformat())

def main():
    now=pd.Timestamp.now(tz="UTC")
    ny=now.tz_convert("America/New_York")
    schedule=mcal.get_calendar("NYSE").schedule(start_date=(ny-pd.Timedelta(days=100)).date(),end_date=ny.date())
    if schedule.empty or schedule.index[-1].date()!=ny.date():return
    day=schedule.iloc[-1]
    # Allow a short publishing grace after close; use only finished bars.
    cutoff=now-pd.Timedelta(minutes=2)
    if cutoff<day.market_open+STEP or now>day.market_close+pd.Timedelta(minutes=35):return
    path=Path("results/intraday_volume.json")
    old=json.loads(path.read_text()) if path.exists() else {}
    ext=Path("results/extended_hours.json")
    seed=old if old.get("iwb_cache") else json.loads(ext.read_text()) if ext.exists() else {}
    tickers,names,caps,cache,source=universe(seed)
    rows=[];covered=0
    # Yahoo 5-minute history is normally limited to 60 calendar days, not 50 trading sessions.
    # Fetch 60d and report actual sample size; never label it as 50 if fewer.
    for i in range(0,len(tickers),25):
        batch=tickers[i:i+25]
        try:raw=yf.download(batch,period="60d",interval="5m",prepost=False,auto_adjust=True,group_by="ticker",threads=4,progress=False,timeout=35)
        except Exception as exc:
            print("batch failed",exc);continue
        for sym in batch:
            try:
                f=raw[sym] if isinstance(raw.columns,pd.MultiIndex) else raw
                r=measure(f,schedule,cutoff)
                if r is None:continue
                covered+=1
                rows.append(dict(ticker=sym,name=names.get(sym,""),**r))
            except (KeyError,ValueError,TypeError,IndexError):continue
        print("covered",covered,"/",len(tickers),flush=True)
    if not covered:raise RuntimeError("No valid regular-session data; preserving previous result")
    # Retain every measured row to permit independent UI thresholds.
    out=dict(updated_at=now.isoformat(),session=str(ny.date()),universe=len(tickers),covered=covered,iwb_source=source,iwb_cache=cache,rows=rows,session_close=day.market_close.isoformat())
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(out,ensure_ascii=False,allow_nan=False))
if __name__=="__main__":main()
