"""Frozen industry-laggard v1 research primitives; no CLI, ledger, or price fetch."""
from dataclasses import dataclass
from math import ceil, isfinite
from statistics import mean, median

MIN_TURNOVER = {"US": 5_000_000, "JP": 100_000_000}
HORIZONS = (5, 20)
FEES_BPS_EACH_SIDE = (10, 20)


@dataclass(frozen=True)
class Bar:
    adj_open: float
    adj_close: float
    turnover: float  # actual historical monetary turnover, not adjusted prices
    valid: bool = True  # caller marks unresolved splits, suspensions, or stale data invalid


@dataclass(frozen=True)
class Features:
    daily: float
    ret21: float | None
    ret63: float | None
    prior_turnover: float | None


def bar_valid(bar):
    return bar is not None and bar.valid and all(
        isfinite(v) and v>0 for v in (bar.adj_open,bar.adj_close,bar.turnover)
    )


def percentiles(values):
    """Fractional midranks; tie groups are never split by ticker ordering."""
    ordered=sorted(values, key=values.__getitem__)
    ranks={}
    start=0
    while start<len(ordered):
        end=start+1
        while end<len(ordered) and values[ordered[start]]==values[ordered[end]]:
            end+=1
        ranks.update((k,(start+end)/(2*len(ordered))) for k in ordered[start:end])
        start=end
    return ranks


def feature(bars,sessions,i):
    def get(j):return bars.get(sessions[j])
    def ret(n):
        if i<n or not all(bar_valid(get(j)) for j in range(i-n,i+1)):
            return None
        return get(i).adj_close/get(i-n).adj_close-1
    r1=ret(1)
    if r1 is None:return None
    prior=[get(j) for j in range(max(0,i-20),i)]
    liquid=median(x.turnover for x in prior) if len(prior)==20 and all(map(bar_valid,prior)) else None
    return Features(r1,ret(21),ret(63),liquid)


def select(members,features,market_ret,market):
    """Build contemporaneous cohorts; unresolved member IDs remain in denominator."""
    roster=set(members)
    known={k:f for k,f in features.items() if k in roster and f is not None and isfinite(f.daily)}
    min_others=max(10,ceil(.8*(len(roster)-1)))
    if not isfinite(market_ret) or len(known)-1<min_others:
        return {b:None for b in ("strong","neutral")}
    liquidity=MIN_TURNOVER[market]
    daily={k:f.daily for k,f in known.items()}
    med=median(daily.values())
    daily_ranks=percentiles(daily)
    winners=sum(v>market_ret for v in daily.values())
    result={b:{k:[] for k in ("laggards","controls","momentum","equal_weight")}
            for b in ("strong","neutral")}
    for k in sorted(known):
        f=known[k]
        if f.prior_turnover is None or f.prior_turnover<liquidity:
            continue
        strength=(winners-int(f.daily>market_ret))/(len(known)-1)
        bucket="strong" if strength>=.70 else "neutral" if .40<=strength<=.60 else None
        if bucket:
            r=result[bucket]
            group="laggards" if daily_ranks[k]<=.20 and med-f.daily>=.01 else "controls"
            r[group].append(k)
            r["equal_weight"].append(k)
    # Establish a universe of both horizons before ranking, separately from the laggard test.
    mom={k:f for k,f in known.items() if all(v is not None and isfinite(v) for v in (f.ret21,f.ret63))}
    r21=percentiles({k:f.ret21 for k,f in mom.items()})
    r63=percentiles({k:f.ret63 for k,f in mom.items()})
    rank=percentiles({k:(r21[k]+r63[k])/2 for k in mom})
    for r in result.values():
        r["momentum"]=[k for k in r["equal_weight"] if rank.get(k,-1)>=.80]
    return result


def outcome(bars,sessions,signal_index,horizon,fee_bps,holdout_start):
    """No fill-forward; reject missing, invalid, or boundary-crossing holding windows."""
    if horizon not in HORIZONS or fee_bps not in (0,*FEES_BPS_EACH_SIDE):
        raise ValueError("Unknown horizon or fee")
    end=signal_index+horizon
    if end>=len(sessions):
        return None,"not_matured"
    if sessions[signal_index]<holdout_start<=sessions[end]:
        return None,"holdout_boundary"
    held=[bars.get(sessions[j]) for j in range(signal_index+1,end+1)]
    if not all(map(bar_valid,held)):
        return None,"missing_or_invalid_holding_bar"
    fee=fee_bps/10_000
    return held[-1].adj_close*(1-fee)/(held[0].adj_open*(1+fee))-1,None


def compare(cohorts,prices,benchmark,sessions,i,n,fee,holdout_start):
    """One market/industry/day. Keep signal/usable counts, reasons, and paired excess."""
    bmk,bmk_reason=outcome(benchmark,sessions,i,n,0,holdout_start)
    groups={}
    for key,tickers in cohorts.items():
        values=[]
        missing={}
        for k in tickers:
            value,reason=outcome(prices.get(k,{}),sessions,i,n,fee,holdout_start)
            if reason:
                missing[reason]=missing.get(reason,0)+1
            else:
                values.append(value)
        net=mean(values) if values else None
        groups[key]=dict(selected=len(tickers),usable=len(values),missing=missing,net=net,
                         versus_market=net-bmk if net is not None and bmk is not None else None)
    sig=groups["laggards"]["net"]
    return dict(groups=groups,benchmark_missing=bmk_reason,laggard_minus={
        k:sig-r["net"] if sig is not None and r["net"] is not None else None
        for k,r in groups.items() if k!="laggards"})
