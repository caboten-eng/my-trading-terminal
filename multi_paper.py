#!/usr/bin/env python3
"""Compare independent *forward* paper portfolios (MA200 / VCP / 52-week breakout).

Not a historical backtest. Each strategy begins when first enabled, with
USD 100,000; orders from a completed daily signal are simulated NEXT open.
The existing MA200 state remains the source of truth for that portfolio.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import yfinance as yf

from paper_trade import apply_day, new_state, today_data, STATE as MA200_STATE

ROOT = Path("results/paper_trading")
SCREEN = Path("results/screening.json")
STRATEGIES = ("vcp", "high52")
MIN_COVERAGE = 400


def choose_candidates(stocks, history, day):
    """Use only completed-bar data; VCP uses existing screener's SETUP_PASS."""
    vcp = set()
    eligible = []
    for item in stocks:
        if item.get("BAR_DATE") != day:
            continue
        ticker = item.get("Ticker")
        if not isinstance(ticker, str) or not ticker:
            continue
        eligible.append(ticker)
        if item.get("SETUP_PASS") is True:
            vcp.add(ticker)
    # A 52-week high must exceed the previous 252 trading days' intraday highs
    # ON THE CURRENT CLOSING PRICE, with a true first-day breakout.
    high52 = set()
    for ticker in eligible:
        frame = history.get(ticker)
        if frame is None or len(frame) < 254 or pd.Timestamp(day) not in frame.index:
            continue
        frame = frame.loc[:pd.Timestamp(day)]
        if len(frame) < 254 or frame[["High", "Close"]].tail(254).isna().any().any():
            continue
        previous_high = float(frame["High"].iloc[-253:-1].max())
        close_today = float(frame["Close"].iloc[-1])
        close_yesterday = float(frame["Close"].iloc[-2])
        yesterday_ref = float(frame["High"].iloc[-254:-2].max())
        if close_today > previous_high and close_yesterday <= yesterday_ref:
            high52.add(ticker)
    return {"vcp": sorted(vcp), "high52": sorted(high52)}


def fetch_history(tickers):
    """Batched adjusted OHLC, including at least 253 prior sessions."""
    prices = {}
    for i in range(0, len(tickers), 25):
        batch = tickers[i:i+25]
        print("Downloading comparison data",i+1,"-",min(i+25,len(tickers)),flush=True)
        try:
            raw = yf.download(batch, period="2y", interval="1d", auto_adjust=True,
                              progress=False, threads=4, timeout=45, group_by="ticker")
        except Exception as exc:
            print("Batch error:",exc,flush=True)
            continue
        for sym in batch:
            try:
                df = raw[sym] if isinstance(raw.columns,pd.MultiIndex) and sym in raw.columns.get_level_values(0) else (
                    raw.xs(sym,axis=1,level=1) if isinstance(raw.columns,pd.MultiIndex) else raw)
                df = df[["Open","High","Low","Close"]].apply(pd.to_numeric,errors="coerce").dropna()
                df.index = pd.to_datetime(df.index).tz_localize(None).normalize()
                if len(df)>=254:
                    prices[sym]=df
            except (KeyError,ValueError):
                pass
    return prices


def completed_day(spy):
    dates=[pd.Timestamp(x).strftime("%Y-%m-%d") for x in spy.index]
    if len(dates)<3:
        raise RuntimeError("Insufficient SPY calendar")
    day,previous=dates[-1],dates[-2]
    ny=datetime.now(ZoneInfo("America/New_York"))
    if ny.strftime("%Y-%m-%d")==day and (ny.hour,ny.minute)<(16,30):
        day,previous=dates[-2],dates[-3]
    return day,previous


def build_comparison(ma200, portfolios, day):
    rows=[]
    for key,label in (("ma200","200日線上抜け"),("vcp","VCPセットアップ"),("high52","52週高値突破")):
        state=ma200 if key=="ma200" else portfolios[key]
        history=state.get("history",[])
        if not history:
            raise RuntimeError("Empty "+key+" portfolio")
        equity=float(history[-1]["equity_usd"])
        initial=float(state["initial_usd"])
        high=max(float(x["equity_usd"]) for x in history)
        mdd=0.0
        peak=initial
        for point in history:
            peak=max(peak,float(point["equity_usd"]))
            mdd=min(mdd,float(point["equity_usd"])/peak-1)
        closed=state.get("trades",[])
        win=sum(float(t.get("pnl_usd",0))>0 for t in closed)
        rows.append(dict(id=key,label=label,start=history[0]["date"],
                         last_bar_date=history[-1]["date"],initial_usd=initial,
                         equity_usd=round(equity,2),return_pct=round((equity/initial-1)*100,3),
                         max_drawdown_pct=round(mdd*100,3),
                         cash_usd=round(float(state["cash_usd"]),2),
                         positions=len(state["positions"]),pending=len(state["pending"]),
                         closed_trades=len(closed),win_rate_pct=round(100*win/len(closed),2) if closed else None,
                         history=[{"date":p["date"],"equity_usd":p["equity_usd"]} for p in history]))
    return dict(as_of=day,updated_at=datetime.now(timezone.utc).isoformat(),
                rows=rows,
                note="Forward-only independent paper portfolios; different starts are not strictly comparable. No broker orders.")


def main():
    if not SCREEN.exists() or not MA200_STATE.exists():
        raise RuntimeError("Existing screener and MA200 portfolio required")
    screen=json.loads(SCREEN.read_text(encoding="utf-8"))
    ma200=json.loads(MA200_STATE.read_text(encoding="utf-8"))
    stocks=screen.get("stocks")
    if not isinstance(stocks,list) or len(stocks)<MIN_COVERAGE:
        raise RuntimeError("Insufficient screening universe")
    spy=today_data(["SPY"]).get("SPY")
    if spy is None:
        raise RuntimeError("SPY calendar failed")
    day,prev=completed_day(spy)
    if ma200.get("last_bar_date")!=day:
        raise RuntimeError("MA200 portfolio has not processed today's bar: "+day)
    stamp=datetime.fromisoformat(screen["updated_at"].replace("Z","+00:00"))
    screen_ny=stamp.astimezone(ZoneInfo("America/New_York"))
    if screen_ny.strftime("%Y-%m-%d")<day or (
        screen_ny.strftime("%Y-%m-%d")==day and (screen_ny.hour,screen_ny.minute)<(16,30)):
        raise RuntimeError("Growth screener is stale for "+day)
    if sum(x.get("BAR_DATE")==day for x in stocks)<MIN_COVERAGE:
        raise RuntimeError("Insufficient same-day growth screener records")
    portfolios={}
    for key in STRATEGIES:
        path=ROOT/(key+"_state.json")
        portfolios[key]=json.loads(path.read_text(encoding="utf-8")) if path.exists() else new_state()
    symbols=set(str(x["Ticker"]) for x in stocks if x.get("BAR_DATE")==day)
    for state in portfolios.values():
        symbols.update(state["positions"])
        symbols.update(p["ticker"] for p in state["pending"])
    history=fetch_history(sorted(symbols))
    if sum(x in history for x in (str(row["Ticker"]) for row in stocks if row.get("BAR_DATE")==day))<MIN_COVERAGE:
        raise RuntimeError("Price downloads too incomplete to make fair 52-week signals")
    candidates=choose_candidates(stocks,history,day)
    for key,state in portfolios.items():
        tickers=set(state["positions"])|{p["ticker"] for p in state["pending"]}
        bars={}
        for ticker in tickers:
            frame=history.get(ticker)
            if frame is None or pd.Timestamp(day) not in frame.index:
                raise RuntimeError("Missing market bar "+ticker+" for "+key)
            row=frame.loc[pd.Timestamp(day)]
            bars[ticker]={"Open":float(row["Open"]),"Low":float(row["Low"]),
                          "Close":float(row["Close"]),
                          "ma200":float(frame.loc[:day,"Close"].tail(200).mean())}
        apply_day(state,day,prev,bars,candidates[key])
        print(key,"equity",state["history"][-1]["equity_usd"],"pending",len(state["pending"]))
    compare=build_comparison(ma200,portfolios,day)
    ROOT.mkdir(parents=True,exist_ok=True)
    for key,state in portfolios.items():
        (ROOT/(key+"_state.json")).write_text(json.dumps(state,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")
    (ROOT/"comparison.json").write_text(json.dumps(compare,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")
    print("Strategies compared:",",".join(x["id"] for x in compare["rows"]))


if __name__=="__main__":
    main()
