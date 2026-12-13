#!/usr/bin/env python3
"""US market dashboard data: breadth, 52-week highs/lows, sector ETFs, RS ranking.
No changes to screening criteria. This uses current screener universe, not the entire US market.
"""
import json
import time
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
import yfinance as yf
from market_breadth import fetch as fetch_broad_breadth

ROOT = Path(__file__).resolve().parent
SCREEN = ROOT / 'results' / 'screening.json'
OUT = ROOT / 'results' / 'market_dashboard.json'
SECTORS = {
    'SMH': '半導体', 'XLK': '情報技術', 'XLF': '金融', 'XLV': 'ヘルスケア',
    'XLY': '一般消費財', 'XLP': '生活必需品', 'XLI': '資本財', 'XLE': 'エネルギー',
    'XLU': '公益', 'XLC': '通信サービス', 'XLRE': '不動産', 'XLB': '素材',
}

def bars_for(symbols, period='18mo'):
    # yfinance may return a MultiIndex with either price or symbol first.
    frames = {}
    for start in range(0, len(symbols), 35):
        group = symbols[start:start+35]
        try:
            df = yf.download(group, period=period, interval='1d', group_by='ticker',
                             auto_adjust=True, progress=False, threads=False, timeout=25)
            if df is None or df.empty:
                continue
            for symbol in group:
                try:
                    if isinstance(df.columns, pd.MultiIndex):
                        if symbol in df.columns.get_level_values(0):
                            sub = df[symbol]
                        elif symbol in df.columns.get_level_values(1):
                            sub = df.xs(symbol, axis=1, level=1)
                        else:
                            continue
                    elif len(group) == 1:
                        sub = df
                    else:
                        continue
                    cols = {str(c).lower(): c for c in sub.columns}
                    if not {'open','close','high','low'}.issubset(cols):
                        continue
                    v = sub[[cols['close'], cols['high'], cols['low'], cols['open']]].copy()
                    v.columns = ['Close','High','Low','Open']
                    v = v.apply(pd.to_numeric, errors='coerce').dropna()
                    if len(v) >= 5:
                        frames[symbol] = v
                except (KeyError, ValueError, TypeError):
                    continue
        except Exception as exc:
            print('Download failed:', group[:3], str(exc)[:160])
        time.sleep(.2)
        print('Downloaded', len(frames), '/', len(symbols), flush=True)
    return frames

def perf(series, n):
    if len(series) <= n or series.iloc[-(n+1)] <= 0: return None
    return round(100 * (float(series.iloc[-1])/float(series.iloc[-(n+1)])-1), 2)


def market_lights(prices, dates):
    dates=pd.DatetimeIndex(dates).normalize()
    counts=pd.DataFrame(0,index=dates,columns=["high","low","eligible"])
    for f in prices.values():
        f=f.copy();f.index=pd.DatetimeIndex(f.index).normalize()
        c=f.Close.reindex(dates.union(f.index).sort_values())
        hi=c.rolling(252).max();lo=c.rolling(252).min()
        valid=hi.notna()&lo.notna()&(lo>0)
        for name,mask in [("high",valid&(c>=hi*.95)),("low",valid&(c<=lo*1.05)),("eligible",valid)]:
            counts[name]+=mask.reindex(dates,fill_value=False).astype(int)
    return [dict(date=str(d.date()),**{k:int(v) for k,v in r.items()}) for d,r in counts.iterrows()]

def distribution(f):
    f=f[["Close","Low","Volume"]].dropna().sort_index()
    f=f[(f.Close>0)&(f.Low>0)&(f.Volume>0)]
    if len(f)<60:return None
    active=[];history=[];anchor=None;ftd=None;prior_count=None;invalidated=None
    # Rally attempt begins on first up-close after a new 20-session low;
    # a break of that low invalidates the rally and any previous FTD.
    for i in range(1,len(f)):
        c=float(f.Close.iloc[i]);p=float(f.Close.iloc[i-1]);low=float(f.Low.iloc[i])
        higher=f.Volume.iloc[i]>f.Volume.iloc[i-1]
        ret=c/p-1
        active=[j for j in active if i-j<25 and c<float(f.Close.iloc[j])*1.05]
        if anchor is not None and low<anchor[1]:
            if ftd is not None and invalidated is None:invalidated=i
            anchor=None
        if anchor is None and i>=20:
            recent=f.Low.iloc[i-20:i+1]
            # Most recent lowest low within the lookback; rally starts on up-close.
            j=i-20+int(np.argmin(recent.to_numpy()))
            if ret>0 and i-j<=3:anchor=(i,float(recent.min()))
        is_ftd=anchor is not None and i-anchor[0]>=3 and i-anchor[0]<=20 and ret>=.0125 and higher and (ftd is None or invalidated is not None)
        is_dist=ret<=-.002 and higher
        if is_ftd:
            prior_count=len(active);active=[];ftd=i;invalidated=None
        if is_dist:active.append(i)
        history.append(dict(i=i,date=str(f.index[i].date()),kind="ftd" if is_ftd else "dist" if is_dist else "none",change=round(ret*100,2)))
    for r in history:r["active"]=r["i"] in active;r.pop("i")
    return dict(date=str(f.index[-1].date()),count=len(active),ftd_date=str(f.index[ftd].date()) if ftd is not None else None,
                ftd_age=len(f)-1-ftd if ftd is not None else None,prior_count=prior_count,
                invalidated_date=str(f.index[invalidated].date()) if invalidated is not None else None,
                days=history[-25:])

def completed_etfs():
    result={}
    for symbol in ("QQQ","SPY"):
        f=yf.download(symbol,period="2y",auto_adjust=True,progress=False,threads=False,timeout=30)
        if isinstance(f.columns,pd.MultiIndex):f.columns=f.columns.get_level_values(0)
        now=pd.Timestamp.now(tz="America/New_York")
        if now.hour<16 or (now.hour==16 and now.minute<30):
            f=f[f.index.date<now.date()]
        if not f.empty:result[symbol]=f
    return result

def main():
    if not SCREEN.exists():
        raise SystemExit('Run US Stock Screener first: results/screening.json is missing')
    old = json.loads(SCREEN.read_text(encoding='utf-8'))
    stocks = old.get('stocks') or []
    symbols = list(dict.fromkeys(str(s.get('Ticker') or '').strip().upper() for s in stocks))
    symbols = [s for s in symbols if s and not s.endswith('.T')]
    if not symbols:
        raise SystemExit('US screening JSON has no tickers')
    prices = bars_for(symbols, '18mo')
    if len(prices) < max(50, len(symbols)*.4):
        raise SystemExit('Too few valid US histories; refusing to replace prior market_dashboard.json')
    up=down=flat=high52=low52=above50=eligible52=0
    dates=[]
    for symbol, df in prices.items():
        c=df.Close; prev=float(c.iloc[-2]); now=float(c.iloc[-1]);
        if now>prev: up+=1
        elif now<prev: down+=1
        else: flat+=1
        if len(c)>=50 and now>float(c.tail(50).mean()): above50+=1
        if len(df)>=252:
            eligible52+=1
            window=df.tail(252)
            if now>=float(window.High.max())*.999: high52+=1
            if now<=float(window.Low.min())*1.001: low52+=1
        dates.append(str(df.index[-1].date()))
    sectors = bars_for(list(SECTORS), '6mo')
    sector_rows=[]
    for symbol, label in SECTORS.items():
        if symbol not in sectors: continue
        c=sectors[symbol].Close
        sector_rows.append({'ticker':symbol,'name':label,'week_pct':perf(c,5),'month_pct':perf(c,21)})
    sector_rows.sort(key=lambda x: x['week_pct'] if x['week_pct'] is not None else -999, reverse=True)
    # Leadership rankings show ONLY current Trend Template qualifiers.
    # Keep RS formula and screening criteria unchanged.
    rank=sorted((s for s in stocks
                 if s.get('Trend_PASS') is True
                 and isinstance(s.get('RS'), (int,float))
                 and np.isfinite(float(s['RS']))),
                key=lambda x: float(x['RS']), reverse=True)
    rs_rows=[]
    for s in rank[:20]:
        ticker=str(s.get('Ticker') or '').strip().upper()
        history=prices.get(ticker)
        high_distance=None
        if history is not None and len(history)>=252:
            # Same closing-price 52-week high convention as screener.py TT.
            close=history.Close.tail(252)
            top=float(close.max())
            if top>0:
                high_distance=round(100*(float(close.iloc[-1])/top-1),2)
        rs_rows.append({'ticker':ticker,
                        'name':s.get('Name') or s.get('Company') or s.get('Company_Name') or '',
                        'rs':round(float(s['RS'])), 'price':s.get('Price'),
                        'trend_pass':True,
                        'high_52w_distance_pct':high_distance})
    etfs=completed_etfs()
    reference=etfs.get("SPY")
    lights=market_lights(prices,reference.index[-60:]) if reference is not None else []
    dist={sym:distribution(f) for sym,f in etfs.items()}
    open_returns=[]
    if reference is not None and len(reference):
        target=pd.Timestamp(reference.index[-1]).date()
        for f in prices.values():
            matches=f[pd.DatetimeIndex(f.index).date==target]
            if matches.empty:continue
            op=float(matches.Open.iloc[-1]);cl=float(matches.Close.iloc[-1])
            if np.isfinite(op) and np.isfinite(cl) and op>0 and cl>0:
                open_returns.append(100*(cl/op-1))
    # Independent broad-market snapshot. Never replace good data with a stale or partial response.
    broad = None
    if OUT.exists():
        try:
            broad = json.loads(OUT.read_text(encoding='utf-8')).get('broad_breadth')
        except (ValueError, OSError):
            pass
    if reference is not None and len(reference):
        target = str(pd.Timestamp(reference.index[-1]).date())
        if not broad or broad.get('date', '') < target:
            try:
                broad = fetch_broad_breadth(target)
            except Exception as exc:
                print("Broad-market data retained:", str(exc)[:180])
    output={
        'market_lights':lights,'broad_breadth':broad,'distribution':dist,
        'updated_at':datetime.now(timezone.utc).isoformat(),
        'price_date':max(dates) if dates else None,
        'universe_label':'現在の米国株スクリーナー対象銘柄',
        'requested_count':len(symbols),'priced_count':len(prices),
        'breadth':{'open_return_mean_pct':round(float(np.mean(open_returns)),3) if open_returns else None,'open_return_count':len(open_returns),'advancing':up,'declining':down,'unchanged':flat,
                   'above_sma50':above50,'above_sma50_pct':round(100*above50/len(prices),1)},
        'high_low':{'high_52w':high52,'low_52w':low52,'eligible':eligible52},
        'sectors':sector_rows,
        'rs_rankings':rs_rows,
        'market_regime':old.get('market_regime') or old.get('market') or old.get('market_environment'),
        'methodology': 'Adjusted daily prices; 252-session close high for leadership distance; sector ETF 5 and 21 sessions; RS unchanged; RS leaderboard limited to current TT-passing stocks.'
    }
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(output, ensure_ascii=False, indent=2, default=str), encoding='utf-8')
    print('Wrote',OUT, 'stocks',len(prices), 'sector ETFs',len(sector_rows))

if __name__ == '__main__': main()
