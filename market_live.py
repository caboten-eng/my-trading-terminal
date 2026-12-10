"""Intraday dashboard snapshot, independent of completed-day distribution/RS."""
import json
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
import pandas_market_calendars as mcal
from market_dashboard import bars_for, market_lights, SCREEN, SECTORS, perf

OUT=Path("results/market_live.json")
def main():
    now=pd.Timestamp.now(tz="UTC")
    ny=now.tz_convert("America/New_York")
    schedule=mcal.get_calendar("NYSE").schedule(start_date=(ny-pd.Timedelta(days=100)).date(),end_date=ny.date())
    if schedule.empty or schedule.index[-1].date()!=ny.date():return
    session=schedule.iloc[-1]
    if not session.market_open<=now<=session.market_close+pd.Timedelta(minutes=20):
        print("Outside regular session");return
    date=ny.date();prev=schedule.index[-2].date()
    stocks=json.loads(SCREEN.read_text())["stocks"]
    symbols=sorted({str(x["Ticker"]).strip().upper() for x in stocks if x.get("Ticker") and not str(x["Ticker"]).endswith(".T")})
    prices=bars_for(symbols,"18mo")
    valid={};returns=[];up=down=flat=0
    for sym,f in prices.items():
        f=f.sort_index()
        if len(f)<2 or f.index[-1].date()!=date or f.index[-2].date()!=prev:continue
        op,cl,p=map(float,(f.Open.iloc[-1],f.Close.iloc[-1],f.Close.iloc[-2]))
        if not all(np.isfinite(x) and x>0 for x in (op,cl,p)):continue
        valid[sym]=f;returns.append(100*(cl/op-1))
        up+=int(cl>p);down+=int(cl<p);flat+=int(cl==p)
    if len(valid)<max(50,.8*len(symbols)):
        raise RuntimeError(f"Insufficient current-session coverage {len(valid)}/{len(symbols)}; previous snapshot retained")
    lights=market_lights(valid,schedule.index[-60:])
    sectors=[]
    for sym,f in bars_for(list(SECTORS),"6mo").items():
        if f.index[-1].date()==date:
            sectors.append(dict(ticker=sym,name=SECTORS[sym],week_pct=perf(f.Close,5),month_pct=perf(f.Close,21)))
    out=dict(price_date=str(date),started_at=now.isoformat(),updated_at=datetime.now(timezone.utc).isoformat(),
        session_open=session.market_open.isoformat(),session_close=session.market_close.isoformat(),
        priced_count=len(valid),requested_count=len(symbols),market_lights=lights,sectors=sectors,
        breadth=dict(advancing=up,declining=down,unchanged=flat,open_return_mean_pct=round(float(np.mean(returns)),3),open_return_count=len(returns)))
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(out,ensure_ascii=False,allow_nan=False))
    print("Published",len(valid),"of",len(symbols))
if __name__=="__main__":main()
