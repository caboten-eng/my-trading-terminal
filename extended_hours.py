"""Independent US extended-hours gain scanner. No chart or earnings filters."""
import ast
import json
from pathlib import Path
from datetime import datetime, timezone
import pandas as pd
import pandas_market_calendars as mcal
import yfinance as yf

NY = "America/New_York"
THRESHOLD = 3.0
HISTORY_DAYS = 30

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
    peak = float(extended.max())
    peak_at = extended.idxmax()
    hits = extended[extended >= base*(1+THRESHOLD/100)]
    return {"reference":round(base,4),"price":round(last,4),"change_pct":round((last/base-1)*100,2),
            "peak_pct":round((peak/base-1)*100,2),"peak_at":peak_at.isoformat(),
            "first_hit_at":hits.index[0].isoformat() if not hits.empty else None,
            "quote_at":extended.index[-1].isoformat(),"session":kind}

def merge_history(previous, rows, start):
    """One record per ticker/session; preserve prior peaks on partial downloads."""
    cutoff = pd.Timestamp(start)-pd.Timedelta(days=HISTORY_DAYS)
    records = {}
    for row in previous:
        if pd.Timestamp(row["session_start"]) >= cutoff:
            records[(row["session_start"],row["ticker"])] = dict(row)
    for row in rows:
        key = (start,row["ticker"])
        old = records.get(key)
        if old is None and row["peak_pct"] < THRESHOLD:
            continue
        current = dict(row,session_start=start)
        if old:
            if old["quote_at"] > current["quote_at"]:
                current = dict(old)
            if old["peak_pct"] > current["peak_pct"]:
                current.update(peak_pct=old["peak_pct"],peak_at=old["peak_at"])
            times = [x for x in (old.get("first_hit_at"),row.get("first_hit_at")) if x]
            current["first_hit_at"] = min(times) if times else None
        records[key] = current
    return sorted(records.values(),key=lambda r:(r["session_start"],r["peak_pct"]),reverse=True)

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
                rows.append(dict(ticker=ticker,name=names.get(ticker,""),**result))
            except (KeyError,ValueError,TypeError,IndexError):
                continue
    if covered == 0:
        raise RuntimeError("No usable extended-hours quotes; previous output preserved")
    path=Path("results/extended_hours.json")
    previous=json.loads(path.read_text()) if path.exists() else {}
    start=bounds[1].isoformat()
    history=merge_history(previous.get("history",[]),rows,start)
    current=[r for r in history if r["session_start"]==start]
    fresh={r["ticker"] for r in rows}
    current=[dict(r,quote_missing=r["ticker"] not in fresh) for r in current]
    out=dict(updated_at=datetime.now(timezone.utc).isoformat(),session=bounds[0],session_start=start,session_end=bounds[2].isoformat(),threshold=THRESHOLD,universe=len(tickers),covered=covered,rows=current,history=history)
    rows=current
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False))
    print("Coverage",covered,"/",len(tickers),"hits",len(rows))

if __name__=="__main__":
    main()
