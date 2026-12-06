"""Independent US extended-hours gain scanner. No chart or earnings filters."""
import ast
import json
from pathlib import Path
from datetime import datetime, timezone
import pandas as pd
import pandas_market_calendars as mcal
import yfinance as yf

NY = "America/New_York"
THRESHOLD = 5.0

def universe():
    # Include the original watchlist even when the daily chart scan rejected it.
    tree = ast.parse(Path("screener.py").read_text())
    tickers = set()
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "TICKERS" for t in node.targets) and isinstance(node.value, ast.List):
            tickers.update(ast.literal_eval(node.value))
    data = json.loads(Path("results/screening.json").read_text())
    names = {str(x["Ticker"]): str(x.get("Name") or x.get("Company") or "") for x in data["stocks"] if x.get("Ticker")}
    return sorted(tickers | set(names)), names

def session(now):
    # Only the current trading day's extended session, never an old session
    # accidentally relabelled as current during a weekend or before 04:00.
    now = pd.Timestamp(now).tz_convert(NY)
    schedule = mcal.get_calendar("NYSE").schedule(
        start_date=(now-pd.Timedelta(days=14)).date(), end_date=now.date())
    if len(schedule)<2 or schedule.index[-1].date()!=now.date():
        return None
    row, prev = schedule.iloc[-1], schedule.iloc[-2]
    op, close = row.market_open.tz_convert(NY), row.market_close.tz_convert(NY)
    pre = pd.Timestamp(str(now.date())+" 04:00", tz=NY)
    end = pd.Timestamp(str(now.date())+" 20:00", tz=NY)
    if pre < now <= op:
        return "pre", pre, now, prev.market_open.tz_convert(NY), prev.market_close.tz_convert(NY)
    if close < now <= end+pd.Timedelta(minutes=30):
        return "after", close, min(now,end), op, close
    return None

def measure(frame, bounds):
    kind, start, end, regular_start, regular_end = bounds
    if frame.empty or frame.index.tz is None:
        return None
    close = frame["Close"].dropna().sort_index()
    close.index = close.index.tz_convert(NY)
    regular = close[(close.index >= regular_start) & (close.index < regular_end)]
    extended = close[(close.index >= start) & (close.index + pd.Timedelta(minutes=5) <= end)]
    if regular.empty or extended.empty or regular_end-regular.index[-1] > pd.Timedelta(minutes=5):
        return None
    base, last = float(regular.iloc[-1]), float(extended.iloc[-1])
    if not (base > 0 and last > 0):
        return None
    return {"reference":round(base,4),"price":round(last,4),"change_pct":round((last/base-1)*100,2),"quote_at":extended.index[-1].isoformat(),"session":kind}

def main():
    now = pd.Timestamp.now(tz=NY)
    bounds = session(now)
    if bounds is None:
        print("Regular session; no extended-hours scan")
        return
    tickers,names = universe()
    rows, covered = [], 0
    for i in range(0,len(tickers),30):
        batch=tickers[i:i+30]
        try:
            raw=yf.download(batch,period="5d",interval="5m",prepost=True,auto_adjust=False,group_by="ticker",threads=4,progress=False,timeout=30)
        except Exception as exc:
            print("Batch failed",exc)
            continue
        for ticker in batch:
            try:
                frame=raw[ticker] if isinstance(raw.columns,pd.MultiIndex) else raw
                result=measure(frame,bounds)
                if result is None:
                    continue
                covered+=1
                if result["change_pct"]>=THRESHOLD:
                    rows.append(dict(ticker=ticker,name=names.get(ticker,""),**result))
            except (KeyError,ValueError,TypeError,IndexError):
                continue
    if covered == 0:
        raise RuntimeError("No usable extended-hours quotes; previous output preserved")
    rows.sort(key=lambda r:r["change_pct"],reverse=True)
    out=dict(updated_at=datetime.now(timezone.utc).isoformat(),session=bounds[0],session_start=bounds[1].isoformat(),session_end=bounds[2].isoformat(),threshold=THRESHOLD,universe=len(tickers),covered=covered,rows=rows)
    path=Path("results/extended_hours.json")
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False))
    print("Coverage",covered,"/",len(tickers),"hits",len(rows))

if __name__=="__main__":
    main()
