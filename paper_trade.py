#!/usr/bin/env python3
"""Stateful paper portfolio for US MA200 cross signals; no broker orders.

Run once AFTER the US market closes and after ma200_us.json is refreshed.
Signals from bar D enter at the NEXT completed session's open (D+1).
State is committed and replay is refused if sessions were skipped.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yfinance as yf

STATE = Path("results/paper_trading/state.json")
SCREEN = Path("results/ma200_us.json")
INITIAL = 100_000.0  # USD
MAX_POSITIONS = 10
STOP_PCT = 0.07
HOLD_DAYS = 40
FEE = 0.001  # per side


def today_data(symbols):
    raw = yf.download(sorted(set(symbols)), period="1y", interval="1d", auto_adjust=True,
                      group_by="ticker", progress=False, threads=4, timeout=40)
    result = {}
    for ticker in symbols:
        try:
            if isinstance(raw.columns, pd.MultiIndex):
                frame = raw[ticker] if ticker in raw.columns.get_level_values(0) else raw.xs(ticker, axis=1, level=1)
            else:
                frame = raw
            frame = frame[["Open", "High", "Low", "Close"]].apply(pd.to_numeric, errors="coerce").dropna()
            frame.index = pd.to_datetime(frame.index).tz_localize(None).normalize()
            if not frame.empty:
                result[ticker] = frame
        except (KeyError, ValueError):
            pass
    return result


def new_state():
    return dict(version=1, initial_usd=INITIAL, cash_usd=INITIAL,
                last_bar_date=None, positions={}, pending=[],
                trades=[], history=[], events=[])


def check_state(state):
    assert state["version"] == 1
    assert state["initial_usd"] == INITIAL
    assert state["cash_usd"] >= -0.01
    assert isinstance(state["positions"], dict)
    assert isinstance(state["pending"], list)
    assert isinstance(state["history"], list)


def apply_day(state, day, prev_day, bars, candidates):
    """Mutate state for exactly one new completed session.

    bars: dict(symbol -> {Open,Low,Close,ma200(optional)})
    candidates: signals known only after the session's close.
    """
    check_state(state)
    if state["last_bar_date"] == day:
        return False
    if state["last_bar_date"] is not None and state["last_bar_date"] != prev_day:
        raise RuntimeError("Skipped trading session: aborting rather than replaying orders incorrectly")
    positions = state["positions"]
    needed = set(positions) | {p["ticker"] for p in state["pending"]}
    missing = sorted(needed - set(bars))
    if missing:
        raise RuntimeError("Missing daily OHLC for open positions/orders: " + ", ".join(missing))
    cash = float(state["cash_usd"])
    events = []
    trades = state["trades"]
    # Existing positions: stop may execute at open (gap) or within the day.
    for ticker in sorted(list(positions)):
        p = positions[ticker]
        b = bars[ticker]
        op, low = float(b["Open"]), float(b["Low"])
        if min(op, low) <= 0:
            raise RuntimeError("Bad OHLC " + ticker)
        reason, price = None, None
        if op <= p["stop"]:
            reason, price = "stop_gap", op
        elif int(p["days_held"]) >= HOLD_DAYS:
            reason, price = "time", op
        elif p.get("last_ma200") is not None and op < p["last_ma200"]:
            reason, price = "below_ma200", op
        elif low <= p["stop"]:
            reason, price = "stop", p["stop"]
        if reason:
            proceeds = p["shares"] * price * (1-FEE)
            cash += proceeds
            pnl = proceeds - p["investment"]
            item = dict(date=day, ticker=ticker, side="SELL", price=round(price,4),
                        shares=p["shares"], reason=reason, pnl_usd=round(pnl,2),
                        entry_date=p["entry_date"])
            trades.append(item)
            events.append(item)
            del positions[ticker]
        else:
            p["days_held"] += 1
    # Fill only orders scheduled from the immediately prior completed bar.
    for item in state["pending"]:
        ticker = item["ticker"]
        if item["signal_date"] != prev_day:
            raise RuntimeError("Stale pending order: " + ticker)
        if ticker in positions or len(positions) >= MAX_POSITIONS:
            continue
        price = float(bars[ticker]["Open"])
        budget = min(INITIAL / MAX_POSITIONS, cash)
        shares = int(budget / (price * (1+FEE))) if price > 0 else 0
        if not shares:
            continue
        investment = shares * price * (1+FEE)
        cash -= investment
        positions[ticker] = dict(shares=shares, entry_price=price, investment=investment,
                                 stop=price*(1-STOP_PCT), entry_date=day,
                                 days_held=0, last_ma200=None)
        buy = dict(date=day, ticker=ticker, side="BUY", price=round(price,4),
                   shares=shares, reason="ma200_cross")
        events.append(buy)
        # A newly opened stop is considered executable within entry session.
        if float(bars[ticker]["Low"]) <= positions[ticker]["stop"]:
            p = positions.pop(ticker)
            sale = p["stop"]
            proceeds = shares * sale * (1-FEE)
            cash += proceeds
            sell = dict(date=day, ticker=ticker, side="SELL", price=round(sale,4),
                        shares=shares, reason="entry_day_stop", entry_date=day,
                        pnl_usd=round(proceeds-investment,2))
            trades.append(sell)
            events.append(sell)
    # Full bar at today's close: mark-to-market, and schedule signals for tomorrow.
    value = cash
    for ticker, p in positions.items():
        b = bars[ticker]
        close = float(b["Close"])
        if close <= 0:
            raise RuntimeError("Bad closing price " + ticker)
        p["last_close"] = close
        if b.get("ma200") is not None:
            p["last_ma200"] = float(b["ma200"])
        value += p["shares"] * close
    state["cash_usd"] = round(cash, 4)
    state["last_bar_date"] = day
    state["pending"] = [dict(ticker=x, signal_date=day)
                        for x in sorted(set(candidates)) if x not in positions]
    state["history"].append(dict(date=day, equity_usd=round(value,2),
                                  cash_usd=round(cash,2), positions=len(positions)))
    state["events"].extend(events)
    state["events"] = state["events"][-2000:]
    assert cash >= -0.01 and value > 0
    return True


def main():
    if not SCREEN.exists():
        raise RuntimeError("Screener results unavailable")
    screening = json.loads(SCREEN.read_text(encoding="utf-8"))
    if not isinstance(screening.get("stocks"), list):
        raise RuntimeError("Malformed screener JSON")
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else new_state()
    check_state(state)
    # SPY is the trading calendar. Today = latest COMPLETED US daily bar.
    symbols = ["SPY"] + list(state["positions"]) + [p["ticker"] for p in state["pending"]]
    prices = today_data(symbols)
    if "SPY" not in prices or len(prices["SPY"]) < 3:
        raise RuntimeError("Missing trading calendar")
    spy_dates = [x.strftime("%Y-%m-%d") for x in prices["SPY"].index]
    day, prev_day = spy_dates[-1], spy_dates[-2]
    # Never process a partial in-session candle.
    from zoneinfo import ZoneInfo
    ny = datetime.now(ZoneInfo("America/New_York"))
    if ny.strftime("%Y-%m-%d") == day and (ny.hour, ny.minute) < (16,30):
        day, prev_day = spy_dates[-2], spy_dates[-3]
    if state["last_bar_date"] == day:
        print("Already processed", day)
        # Keep dashboard JSON available even after a repeat invocation.
        summary = dict(updated_at=datetime.now(timezone.utc).isoformat(), last_bar_date=day,
                       cash_usd=state["cash_usd"], equity_usd=state["history"][-1]["equity_usd"],
                       positions=[dict(ticker=k, **v) for k,v in sorted(state["positions"].items())],
                       pending=state["pending"], recent_events=state["events"][-50:],
                       equity_history=state["history"], closed_trades=len(state["trades"]),
                       note="Paper simulation only. Daily OHLC execution approximation.")
        STATE.parent.mkdir(parents=True, exist_ok=True)
        (STATE.parent / "dashboard.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
        return
    # Validate source is refreshed after same session. Missing candidate rows are fine.
    stamp = datetime.fromisoformat(screening["updated_at"].replace("Z","+00:00"))
    if (datetime.now(timezone.utc) - stamp).total_seconds() > 36*3600:
        raise RuntimeError("MA200 screener stale; refusing to queue new orders")
    # The screener must have been produced AFTER the session we process,
    # not merely within the last 36 hours (e.g. Thursday results on Friday).
    screen_ny = stamp.astimezone(ZoneInfo("America/New_York"))
    if screen_ny.strftime("%Y-%m-%d") < day or (
        screen_ny.strftime("%Y-%m-%d") == day and (screen_ny.hour, screen_ny.minute) < (16,30)
    ):
        raise RuntimeError("Screener has not refreshed after the selected US session: " + day)
    # Screener is refreshed after US close and must describe the current session.
    stocks = screening["stocks"]
    signals = [str(x["Ticker"]) for x in stocks if x.get("BAR_DATE") == day
               and int(x.get("Cross_Days_Ago",99)) == 0]
    # Require market session dates for pending/positions to be real bars.
    bars = {}
    for sym in list(state["positions"]) + [p["ticker"] for p in state["pending"]]:
        f = prices.get(sym)
        if f is not None and pd.Timestamp(day) in f.index:
            row = f.loc[pd.Timestamp(day)]
            bars[sym] = dict(Open=float(row["Open"]), Low=float(row["Low"]),
                             Close=float(row["Close"]))
    # MA200 is estimated from adjusted price history after close; no lookahead.
    for sym in state["positions"]:
        f = prices.get(sym)
        if f is not None and pd.Timestamp(day) in f.index and len(f.loc[:day]) >= 200:
            bars[sym]["ma200"] = float(f.loc[:day]["Close"].tail(200).mean())
    if apply_day(state, day, prev_day, bars, signals):
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
        summary = dict(updated_at=datetime.now(timezone.utc).isoformat(), last_bar_date=day,
                       cash_usd=state["cash_usd"], equity_usd=state["history"][-1]["equity_usd"],
                       positions=[dict(ticker=k,**v) for k,v in sorted(state["positions"].items())],
                       pending=state["pending"], recent_events=state["events"][-50:],
                       equity_history=state["history"], closed_trades=len(state["trades"]),
                       note="Paper simulation only. Daily close OHLC execution approximation.")
        Path("results/paper_trading/dashboard.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
        print("Paper portfolio advanced",day,"equity",summary["equity_usd"],"pending",len(signals))


if __name__ == "__main__":
    main()
