#!/usr/bin/env python3
"""Independent, reproducible US MA200 recovery strategy backtest.

Research only. Universe is *today's* S&P 500 plus watchlist; historical
membership and delisted securities are missing (survivorship bias).
Signal uses only completed daily bars. Orders execute on the NEXT open.
Prices are yfinance auto-adjusted OHLC; no margin and no short selling.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from urllib.request import Request, urlopen
from io import StringIO

import numpy as np
import pandas as pd
import yfinance as yf

EXTRAS = """ARM MRVL LITE COHR ALAB CRDO CAMT SNDK NBIS CRWV IREN BE RKLB ASTS
SOFI HOOD COIN SNOW IOT SHOP APP PLTR DDOG NET MDB HUBS CRWD PANW ZS
MSTR SMCI CELH CAVA RDDT HIMS DUOL UBER ABNB IONQ RGTI OKLO""".split()
OUT = Path("results/trade_backtest")
INITIAL_USD = 100_000.0
COST_BPS = 10.0
STOP_LOSS = 0.07
MAX_POSITIONS = 10
MAX_HOLD_DAYS = 40


def universe():
    url = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
    request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(request, timeout=40) as response:
        tables = pd.read_html(StringIO(response.read().decode("utf-8")))
    table = next(t for t in tables if "Symbol" in t.columns)
    members = table["Symbol"].astype(str).str.replace(".", "-", regex=False).tolist()
    return list(dict.fromkeys(members + EXTRAS))


def download_prices(symbols, start):
    prices = {}
    for offset in range(0, len(symbols), 30):
        group = symbols[offset:offset + 30]
        print(f"Downloading {offset + 1}-{min(offset + 30, len(symbols))}/{len(symbols)}", flush=True)
        try:
            raw = yf.download(group, start=start, auto_adjust=True, progress=False,
                              threads=4, group_by="ticker", timeout=40)
        except Exception as exc:
            print(f"Batch failed: {exc}", flush=True)
            continue
        for sym in group:
            try:
                if isinstance(raw.columns, pd.MultiIndex):
                    frame = raw[sym] if sym in raw.columns.get_level_values(0) else raw.xs(sym, axis=1, level=1)
                else:
                    frame = raw
                frame = frame[["Open", "High", "Low", "Close"]].apply(pd.to_numeric, errors="coerce")
                frame = frame.dropna()
                if len(frame) >= 270 and (frame > 0).all().all():
                    prices[sym] = frame
            except (KeyError, ValueError):
                pass
    return prices


def signal(frame):
    """Current MA200 recovery detector, evaluated on each day's completed close."""
    c = frame["Close"]
    ma = c.rolling(200, min_periods=200).mean()
    descending = ma.shift(40) < ma.shift(60)
    crossed = (c.shift(1) <= ma.shift(1)) & (c > ma)
    distance = (c / ma - 1)
    eligible = descending & crossed & distance.between(0, 0.15)
    # Only trade if next open exists. No future values influence the signal.
    return eligible.fillna(False), ma


def backtest(prices, benchmark, initial=INITIAL_USD, stop=STOP_LOSS,
             max_positions=MAX_POSITIONS, hold_days=MAX_HOLD_DAYS,
             cost_bps=COST_BPS):
    dates = benchmark.index
    aligned = {}
    candidates = {}
    ma_values = {}
    for sym, raw in prices.items():
        # Compute 200-day indicators on the ENTIRE available history, before
        # slicing to evaluation dates; otherwise the first year has a second
        # warmup and would miss valid entries.
        full_frame = raw.sort_index()
        ok, ma = signal(full_frame)
        aligned[sym] = full_frame.reindex(dates)
        candidates[sym] = ok.reindex(dates).fillna(False)
        ma_values[sym] = ma.reindex(dates)

    cash = float(initial)
    positions = {}
    trades = []
    equity = []
    fee = cost_bps / 10000.0
    # Entries are scheduled after the previous close: never at signal-day close.
    pending = []
    for idx, day in enumerate(dates):
        # 1) Exit existing positions at today's open or low (gap-aware stop).
        for sym in list(positions):
            p = positions[sym]
            bar = aligned[sym].loc[day]
            if pd.isna(bar["Open"]) or pd.isna(bar["Low"]):
                continue
            open_price, low = float(bar["Open"]), float(bar["Low"])
            reason = None
            exit_price = None
            if open_price <= p["stop"]:
                reason, exit_price = "stop_gap", open_price
            elif low <= p["stop"]:
                reason, exit_price = "stop", p["stop"]
            elif idx - p["entry_index"] >= hold_days:
                reason, exit_price = "time", open_price
            else:
                ma_now = p["last_ma"]
                if np.isfinite(ma_now) and open_price < ma_now:
                    reason, exit_price = "below_ma200", open_price
            if reason is not None:
                proceeds = p["shares"] * exit_price * (1 - fee)
                cash += proceeds
                pnl = proceeds - p["investment"]
                trades.append(dict(symbol=sym, entry_date=p["entry_date"], exit_date=str(day.date()),
                                   entry_price=round(p["entry_price"], 4), exit_price=round(exit_price, 4),
                                   shares=p["shares"], pnl_usd=round(pnl, 2),
                                   return_pct=round(100 * pnl / p["investment"], 3), reason=reason))
                del positions[sym]

        # 2) Buy scheduled candidates at today's open, after exits.
        for sym in pending:
            if sym in positions or len(positions) >= max_positions:
                continue
            bar = aligned[sym].loc[day]
            if pd.isna(bar["Open"]) or float(bar["Open"]) <= 0:
                continue
            px = float(bar["Open"])
            budget = min(initial / max_positions, cash)
            shares = int(budget / (px * (1 + fee)))
            if shares < 1:
                continue
            investment = shares * px * (1 + fee)
            cash -= investment
            positions[sym] = dict(shares=shares, entry_price=px, entry_date=str(day.date()),
                                  entry_index=idx, investment=investment, stop=px * (1 - stop),
                                  last_ma=float("nan"))

        # 3) New positions may hit their stop during the entry session.
        for sym in list(positions):
            p = positions[sym]
            if p["entry_index"] != idx:
                continue
            bar = aligned[sym].loc[day]
            if pd.isna(bar["Low"]) or float(bar["Low"]) > p["stop"]:
                continue
            proceeds = p["shares"] * p["stop"] * (1 - fee)
            cash += proceeds
            pnl = proceeds - p["investment"]
            trades.append(dict(symbol=sym, entry_date=p["entry_date"],
                               exit_date=str(day.date()), entry_price=round(p["entry_price"], 4),
                               exit_price=round(p["stop"], 4), shares=p["shares"],
                               pnl_usd=round(pnl, 2),
                               return_pct=round(100 * pnl / p["investment"], 3),
                               reason="entry_day_stop"))
            del positions[sym]

        # 4) Mark to close; update last known MA for next session's open.
        value = cash
        for sym, p in positions.items():
            bar = aligned[sym].loc[day]
            if pd.notna(bar["Close"]):
                value += p["shares"] * float(bar["Close"])
            else:
                value += p["shares"] * p["entry_price"]
            # Today's completed MA is only used at NEXT session's open.
            if pd.notna(ma_values[sym].loc[day]):
                p["last_ma"] = float(ma_values[sym].loc[day])
        equity.append(dict(date=str(day.date()), equity_usd=round(value, 2),
                           cash_usd=round(cash, 2), positions=len(positions)))

        # 5) Today's close signal schedules tomorrow's open.
        pending = sorted(sym for sym, hit in candidates.items() if bool(hit.loc[day])) if idx + 1 < len(dates) else []

    curve = pd.DataFrame(equity)
    returns = curve["equity_usd"].pct_change().fillna(0)
    duration_years = max((dates[-1] - dates[0]).days / 365.25, 1 / 365.25)
    total_return = curve["equity_usd"].iloc[-1] / initial - 1
    cagr = (1 + total_return) ** (1 / duration_years) - 1
    drawdown = curve["equity_usd"] / curve["equity_usd"].cummax() - 1
    wins = [t for t in trades if t["pnl_usd"] > 0]
    spy_return = benchmark["Close"].iloc[-1] / benchmark["Close"].iloc[0] - 1
    report = dict(start=str(dates[0].date()), end=str(dates[-1].date()),
                  universe_downloaded=len(prices), initial_usd=initial,
                  final_equity_usd=round(float(curve["equity_usd"].iloc[-1]), 2),
                  total_return_pct=round(total_return * 100, 2),
                  cagr_pct=round(cagr * 100, 2),
                  max_drawdown_pct=round(float(drawdown.min()) * 100, 2),
                  closed_trades=len(trades), win_rate_pct=round(len(wins) / len(trades) * 100, 2) if trades else None,
                  open_positions=len(positions), spy_price_return_pct=round(spy_return * 100, 2),
                  caveats=["Current constituent universe: survivorship bias",
                           "No delisted stock history or tax/FX conversion",
                           "No intraday execution beyond daily OHLC stop approximation",
                           "Adjusted OHLC may not represent historical executable quotes",
                           "No full historical membership, and trades are equally allocated"])
    return curve, pd.DataFrame(trades), report


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--start", default="2014-01-01", help="Download warmup start")
    p.add_argument("--eval-start", default="2015-01-01", help="First evaluation day")
    p.add_argument("--initial-usd", type=float, default=INITIAL_USD)
    p.add_argument("--max-positions", type=int, default=MAX_POSITIONS)
    p.add_argument("--stop", type=float, default=STOP_LOSS)
    p.add_argument("--hold-days", type=int, default=MAX_HOLD_DAYS)
    p.add_argument("--symbols", nargs="*", help="Optional smaller test universe, e.g. NVDA MSFT")
    args = p.parse_args()
    if args.initial_usd <= 0 or args.max_positions < 1 or not 0 < args.stop < 1:
        p.error("Invalid capital / max positions / stop")
    symbols = args.symbols if args.symbols else universe()
    prices = download_prices(list(dict.fromkeys(symbols + ["SPY"])), args.start)
    benchmark = prices.pop("SPY", None)
    if benchmark is None:
        raise SystemExit("SPY not available; aborting")
    if len(prices) < (1 if args.symbols else 300):
        raise SystemExit("Too few stocks downloaded; aborting instead of giving biased metrics")
    # Keep the full warmup in indicator calculations; evaluate from target date.
    bench = benchmark.loc[benchmark.index >= pd.Timestamp(args.eval_start)].copy()
    if len(benchmark.loc[benchmark.index < pd.Timestamp(args.eval_start)]) < 260:
        raise SystemExit("Insufficient warmup bars before evaluation start")
    if bench.empty:
        raise SystemExit("Insufficient SPY history")
    curve, trades, report = backtest(prices, bench, args.initial_usd,
                                     args.stop, args.max_positions, args.hold_days)
    OUT.mkdir(parents=True, exist_ok=True)
    curve.to_csv(OUT / "equity.csv", index=False)
    trades.to_csv(OUT / "trades.csv", index=False)
    (OUT / "summary.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
