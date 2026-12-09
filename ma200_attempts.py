"""MA200 recovery episode study: count close crossovers until sustained recovery."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import yfinance as yf
from trade_backtest import universe
from strategy_study import regimes

def episodes(close,below_days=30,confirm=20,window=120):
    ma=close.rolling(200,min_periods=200).mean()
    above=(close>ma).to_numpy()
    valid=(close.notna()&ma.notna()).to_numpy()
    below=0; active=None; streak=0; out=[]
    for i in range(len(close)):
        if not valid[i]:
            if active is not None:
                active.update(status="censored",end=i-1);out.append(active)
            below=0;active=None;streak=0;continue
        if active is not None and i-active["start"]>=window:
            active.update(status="timeout",end=i-1);out.append(active);active=None;streak=0
        cross=i>0 and valid[i-1] and not above[i-1] and above[i]
        if active is None and cross and below>=below_days:
            active=dict(start=i,attempts=[],status="open")
        if active is not None:
            if cross:active["attempts"].append(i)
            streak=streak+1 if above[i] else 0
            if streak>=confirm:
                active.update(status="success",end=i);out.append(active);active=None;streak=0
        below=0 if above[i] else below+1
    if active is not None:
        active.update(status="censored",end=len(close)-1);out.append(active)
    return out

def summarize(eps):
    finished=[e for e in eps if e["status"]!="censored"]
    success=[e for e in finished if e["status"]=="success"]
    counts=[len(e["attempts"]) for e in success]
    rows=[]
    for k in range(1,11):
        reached=[e for e in eps if len(e["attempts"])>=k]
        # An attempt is resolved on the next down-cross, sustained success, or timeout.
        resolved=[e for e in reached if len(e["attempts"])>k or e["status"]!="censored"]
        winners=[e for e in resolved if e["status"]=="success" and len(e["attempts"])==k]
        returns=[e["returns"][k-1] for e in reached if e["returns"][k-1] is not None]
        rows.append(dict(attempt=k,reached=len(reached),resolved=len(resolved),success=len(winners),rate=round(100*len(winners)/len(resolved),2) if resolved else None,return20=round(float(np.mean(returns)),3) if returns else None,return_n=len(returns)))
    return dict(episodes=len(eps),success=len(success),timeout=sum(e["status"]=="timeout" for e in eps),censored=len(eps)-len(finished),success_rate=round(100*len(success)/len(finished),2) if finished else None,mean_attempts=round(float(np.mean(counts)),2) if counts else None,median_attempts=float(np.median(counts)) if counts else None,distribution={str(k):counts.count(k) for k in sorted(set(counts))},rows=rows)


FEATURES={
 "gap_short":"上抜け間隔短縮（前回間隔の80%以下）",
 "higher_low":"押し安値切り上げ（前回の押し安値より高い）",
 "slope_improve":"200日線の20日変化率が20日前より改善",
 "slope_up":"200日線の20日変化率がプラス",
 "volume15":"上抜け出来高1.5倍以上",
 "volume2":"上抜け出来高2倍以上",
 "range_contract":"直前10日値幅がその前10日の70%以下",
 "dry_volume":"直前5日平均出来高がその前50日の70%以下",
 "near_vcp":"値幅収縮＋出来高枯渇",
 "quality3":"基本4条件のうち3条件以上"
}

def feature_series(f):
    c,h,l,v=f.Close,f.High,f.Low,f.Volume
    ma=c.rolling(200).mean()
    slope=ma/ma.shift(20)-1
    vol=v/v.shift(1).rolling(50).mean()
    width=(h.shift(1).rolling(10).max()-l.shift(1).rolling(10).min())/c.shift(1)
    prevwidth=(h.shift(11).rolling(10).max()-l.shift(11).rolling(10).min())/c.shift(11)
    dry=v.shift(1).rolling(5).mean()/v.shift(6).rolling(50).mean()
    def flag(a,b,op):
        return op(a,b).where(a.notna()&b.notna())
    out=pd.DataFrame(index=f.index)
    out["slope_improve"]=flag(slope,slope.shift(20),lambda a,b:a>b)
    out["slope_up"]=(slope>0).where(slope.notna())
    out["volume15"]=(vol>=1.5).where(np.isfinite(vol))
    out["volume2"]=(vol>=2).where(np.isfinite(vol))
    out["range_contract"]=flag(width,prevwidth,lambda a,b:a<=.7*b).where(prevwidth>0)
    out["dry_volume"]=(dry<=.7).where(np.isfinite(dry))
    return out

def flags_at(f,features,attempts,k):
    j=attempts[k]
    flags={name:(None if pd.isna(x) else bool(x)) for name,x in features.iloc[j].items()}
    flags["gap_short"]=None
    flags["higher_low"]=None
    if k>=2:
        a,b=attempts[k-2:k]
        flags["gap_short"]=(j-b)<=.8*(b-a)
        # Completed inter-cross pullbacks, excluding breakout day.
        left=f.Low.iloc[a+1:b];right=f.Low.iloc[b+1:j]
        if len(left) and len(right) and left.notna().all() and right.notna().all():
            flags["higher_low"]=bool(right.min()>left.min())
    a,b=flags["range_contract"],flags["dry_volume"]
    flags["near_vcp"]=a and b if a is not None and b is not None else None
    basic=[flags[x] for x in ("slope_improve","volume15","range_contract","dry_volume")]
    flags["quality3"]=sum(basic)>=3 if all(x is not None for x in basic) else None
    return flags

def quality_summary(observations):
    def stats(rows):
        n=len(rows);wins=sum(r["success"] for r in rows)
        ret=[r["ret"] for r in rows if r["ret"] is not None]
        return dict(n=n,success=wins,rate=round(100*wins/n,2) if n else None,
                    return20=round(float(np.mean(ret)),3) if ret else None,return_n=len(ret))
    groups={}
    for period in ("all","2015-2020","2021-2023","2024+"):
        groups[period]={}
        for bucket in ("all","1","2","3","4+"):
            pool=[r for r in observations if (period=="all" or r["period"]==period) and (bucket=="all" or (r["attempt"]>=4 if bucket=="4+" else r["attempt"]==int(bucket)))]
            result=[]
            for key,label in FEATURES.items():
                yes=stats([r for r in pool if r["flags"][key] is True])
                no=stats([r for r in pool if r["flags"][key] is False])
                result.append(dict(key=key,label=label,yes=yes,no=no,unknown=len(pool)-yes["n"]-no["n"],
                   lift=round(yes["rate"]-no["rate"],2) if yes["n"] and no["n"] else None))
            groups[period][bucket]=dict(baseline=stats(pool),rows=result)
    return groups

def main():
    syms=sorted(set(universe()))
    spy=yf.download("SPY",start="2013-01-01",auto_adjust=True,progress=False)
    if isinstance(spy.columns,pd.MultiIndex):spy.columns=spy.columns.get_level_values(0)
    spy=spy.dropna()
    spy=spy[spy.index.date<pd.Timestamp.now(tz="America/New_York").date()]
    reg=regimes(spy);dates=spy.index
    all_eps=[];quality=[];covered=0
    for off in range(0,len(syms),25):
        batch=syms[off:off+25]
        try:raw=yf.download(batch,start="2013-01-01",auto_adjust=True,group_by="ticker",threads=4,progress=False,timeout=40)
        except Exception as exc:print(exc);continue
        for sym in batch:
            try:
                f=raw[sym] if isinstance(raw.columns,pd.MultiIndex) else raw
                f=f[["Open","High","Low","Close","Volume"]].dropna().reindex(dates)
                if f.Close.notna().sum()<270:continue
                covered+=1
                ma=f.Close.rolling(200).mean();vol=f.Volume/f.Volume.shift(1).rolling(50).mean();features=feature_series(f)
                for e in episodes(f.Close):
                    i=e["start"]
                    if dates[i]<pd.Timestamp("2015-01-01"):continue
                    e["regime"]=str(reg.iloc[i]);e["slope"]="rising" if ma.iloc[i]>ma.shift(20).iloc[i] else "falling" if ma.iloc[i]<ma.shift(20).iloc[i] else "unknown"
                    e["volume"]="high" if vol.iloc[i]>=1.5 else "normal" if np.isfinite(vol.iloc[i]) else "unknown"
                    e["returns"]=[]
                    for j in e["attempts"]:
                        r=(f.Close.iloc[j+20]/f.Open.iloc[j+1]*.999/1.001-1)*100 if j+20<len(f) else np.nan
                        e["returns"].append(float(r) if np.isfinite(r) else None)
                    all_eps.append(e)
                    for k,j in enumerate(e["attempts"]):
                        # Only resolved attempts; a failed cross is known at its next below-MA close.
                        stop=min(e["end"],j+19)
                        known_failure=bool((f.Close.iloc[j+1:stop+1]<=ma.iloc[j+1:stop+1]).any())
                        resolved=k+1<len(e["attempts"]) or e["status"]!="censored" or known_failure
                        if not resolved:continue
                        year=dates[j].year
                        period="2015-2020" if year<=2020 else "2021-2023" if year<=2023 else "2024+"
                        quality.append(dict(attempt=k+1,period=period,flags=flags_at(f,features,e["attempts"],k),
                            success=e["status"]=="success" and k+1==len(e["attempts"]),ret=e["returns"][k]))
            except (KeyError,ValueError,TypeError,IndexError):continue
        print("covered",covered,flush=True)
    if covered<350:raise RuntimeError("Insufficient coverage")
    groups={"all":summarize(all_eps)}
    for key,values in {"regime":["bull","neutral","bear"],"slope":["rising","falling"],"volume":["high","normal"]}.items():
        for value in values:groups[key+"_"+value]=summarize([e for e in all_eps if e[key]==value])
    Path("results/ma200_attempts.json").write_text(json.dumps(dict(covered=covered,universe=len(syms),start="2015-01-01",end=str(dates[-1].date()),groups=groups,quality=quality_summary(quality)),ensure_ascii=False,allow_nan=False))
if __name__=="__main__":main()
