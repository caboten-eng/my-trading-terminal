"""Research-only Japanese Simple VCP stock selection; never writes the forward ledger."""
import argparse
import concurrent.futures
from datetime import datetime
import json
import math
from pathlib import Path
import subprocess
from urllib.parse import quote
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
TOKYO=ZoneInfo('Asia/Tokyo')
CUT='2026-12-11'
OOS='2025-12-12'
FIRST='2022-12-12'
LEVELS=(70,85,90,95)
HORIZONS=(10,20)

def live_snapshot(path):
    obj=json.loads(path.read_text())
    latest=max(s['BAR_DATE'] for s in obj['stocks'])
    same=[s for s in obj['stocks'] if s['BAR_DATE']==latest]
    picks=[s for s in same if s['SIMPLE_VCP_CANDIDATE'] is True and s['RECENT_20D_HIGH_BREAK'] is False]
    return dict(date=latest,priced_symbols=len(same),all_snapshot_rows=len(obj['stocks']),
        counts={str(k):sum(s['RS']>=k for s in picks) for k in LEVELS})

def features(f):
    c,h,l,v=f.Close,f.High,f.Low,f.Volume
    m50,m150,m200=(c.rolling(n).mean() for n in (50,150,200))
    tt=(c>m50)&(m50>m150)&(m150>m200)&(m200>m200.shift(21))&(c>=.75*c.rolling(252).max())&(c>=1.3*c.rolling(252).min())
    adj=[c.shift(n) for n in (0,63,126,189,252)]
    rs=sum(w*(adj[i]/adj[i+1]-1) for i,w in enumerate((.4,.2,.2,.2)))
    width=(h.rolling(5).max()-l.rolling(5).min())/h.rolling(5).max()
    vol=v.rolling(5).mean()
    shape=(width<width.shift(5))|((vol.shift(5)>0)&(vol<vol.shift(5)))
    pivot=h.shift().rolling(20).max()
    proximity=(100*(pivot-c)/pivot).round(2).between(0,5)
    known=(c.rolling(253).count()==253)&(h.rolling(30).count()==30)&(l.rolling(10).count()==10)&(v.rolling(10).count()==10)
    recent=(c>pivot).rolling(10).sum().gt(0)
    return rs.where(known),known&tt&shape&proximity&~recent

def download(s,cache):
    path=cache/(s+'.raw')
    if path.exists():return True
    for host in ('query2','query1'):
        try:
            u=f'https://{host}.finance.yahoo.com/v8/finance/chart/{quote(s,safe="")}?interval=1d&range=5y&includePrePost=false&events=div%2Csplits'
            raw=subprocess.check_output(['curl','-fLsS','--max-time','8','-A','Mozilla/5.0',u],stderr=subprocess.DEVNULL)
            x=json.loads(raw)['chart']['result'][0]
            if len(x.get('timestamp',[]))<253:continue
        except (ValueError,KeyError,TypeError,IndexError,subprocess.SubprocessError):
            continue
        path.write_bytes(raw);return True
    return False

def load(s,cache):
    raw=json.loads((cache/(s+'.raw')).read_text())['chart']['result'][0]
    date=[datetime.fromtimestamp(t,TOKYO).date().isoformat() for t in raw['timestamp']]
    q=raw['indicators']['quote'][0]
    f=pd.DataFrame({k.title():a for k,a in q.items()},index=pd.DatetimeIndex(date))
    adj=pd.Series(raw['indicators']['adjclose'][0]['adjclose'],index=f.index)
    ratio=(adj/f.Close).where(lambda x:(x>0)&np.isfinite(x))
    for k in ['Open','High','Low','Close']:f[k]=f[k]*ratio
    f=f.loc[~f.index.duplicated(keep=False)].sort_index().loc[:CUT]
    ok=(f.Volume>0)&(f.Open>0)&(f.Low>0)&(f.Low<=f[['Open','Close']].min(axis=1))&(f.High>=f[['Open','Close']].max(axis=1))
    return f.where(ok)

def shadow_entries(base,ranks,good,threshold=95):
    """Classify transitions only across two observed, sufficiently covered sessions."""
    visible=base&ranks.ge(threshold)
    known_pair=ranks.notna()&ranks.shift().notna()
    known_pair.loc[~(good&good.shift(fill_value=False)),:]=False
    old_base=base.shift(fill_value=False)
    old_visible=visible.shift(fill_value=False)
    fresh=visible&~old_base&known_pair
    promoted=visible&old_base&~old_visible&known_pair
    persistent=visible&old_visible&known_pair
    return dict(visible=visible,fresh=fresh,promoted=promoted,persistent=persistent,
                unknown=visible&~known_pair,
                base_fresh=base&~old_base&known_pair,base_continuing=base&old_base&known_pair)

def shadow_stats(ex,masks,use):
    flows={k:int(masks[k].loc[use].sum().sum()) for k in ('visible','fresh','promoted','persistent','unknown')}
    flows['covered_days']=int(use.sum())
    flows['mean_visible']=round(flows['visible']/flows['covered_days'],3) if flows['covered_days'] else None
    rows={}
    # Same-date comparisons: both a practical alternative (all visible) and a
    # narrower alternative of the same age (e.g. other continuing base names).
    for k,signals,age in (
        ('fresh',masks['fresh'],masks['base_fresh']),
        ('promoted',masks['promoted'],masks['base_continuing']),
        ('first_rs95',masks['fresh']|masks['promoted'],None)):
        def masked(m):return ex.where(m).loc[use]
        e=masked(signals)
        daily=e.mean(axis=1).dropna()
        def pct(x):return round(100*float(x.mean()),3) if len(x) else None
        def comparison(ctrl):
            paired=daily.sub(masked(ctrl).mean(axis=1)).dropna()
            # Sensitivity to a single favorable signal date; not a CI.
            return dict(days=len(paired),mean_pct=pct(paired),
                        omit_best_date_pct=pct(paired.drop(paired.idxmax())) if len(paired)>1 else None)
        rows[k]=dict(signals=int(e.count().sum()),days=len(daily),unique_symbols=int(e.notna().any().sum()),
                     excess_pct=pct(daily),
                     relative_to_all_other_visible=comparison((masks['base_fresh']|masks['base_continuing'])&~masks['visible']),
                     relative_to_same_age_other=comparison(age&~masks['visible']) if age is not None else None)
    return dict(rows=rows,display_rows=flows)

def study(stocks,cache,shadow=False):
    benchmark=load('1306.T',cache)
    ix=benchmark.index
    # Include only genuine dated bars. A mismatch around a split is not a return.
    split_bad=~benchmark.Close.div(benchmark.Close.shift()).between(.55,1.8)
    pairs={}; bars={}
    for s in stocks:
        try:
            z=load(s,cache).reindex(ix)
            pairs[s]=features(z)
            bars[s]=z
        except (FileNotFoundError,ValueError,KeyError,IndexError,TypeError):continue
    rank_data=pd.DataFrame({s:f[0] for s,f in pairs.items()},index=ix)
    coverage=rank_data.notna().sum(axis=1)
    good=coverage>=math.ceil(.8*len(stocks))
    if not good.loc[FIRST:].any():
        return dict(status='insufficient_coverage',requested=len(stocks),loaded=len(bars),
                    maximum_ranked=int(coverage.max()),minimum_required=math.ceil(.8*len(stocks)))
    ranks=(rank_data.rank(axis=1,pct=True)*99).round().clip(1,99)
    wanted=pd.DataFrame({s:x[1] for s,x in pairs.items()},index=ix)
    base=wanted&ranks.ge(70)
    base.loc[~good,:]=False
    # Compare membership of one baseline signal cohort at first appearance, after a covered session.
    entry=base&~base.shift(fill_value=False)
    entry.loc[~good.shift(fill_value=False),:]=False
    close=pd.DataFrame({s:f.Close for s,f in bars.items()},index=ix)
    op=pd.DataFrame({s:f.Open for s,f in bars.items()},index=ix)
    stock_bad=~close.div(close.shift()).ge(.55)|~close.div(close.shift()).le(1.8)
    index_regime=np.where(benchmark.Close<benchmark.Close.rolling(200).mean(),'below_sma200','above_or_equal_sma200')
    rows=[]; shadow_rows=[]
    masks=shadow_entries(base,ranks,good) if shadow else None
    for n in HORIZONS:
        ok_market=~split_bad.rolling(n).sum().shift(-n).fillna(1).astype(bool)
        ok_stock=~stock_bad.rolling(n).sum().shift(-n).fillna(1).astype(bool)
        bm=benchmark.Close.shift(-n)/benchmark.Open.shift(-1)-1
        # Purge the few dates whose exits cross the frozen holdout boundary.
        exit_same_phase=(ix<OOS)==(pd.Series(ix,index=ix).shift(-n)<OOS)
        for fee in (.001,.002):
            ex=(close.shift(-n)/op.shift(-1)*(1-fee)/(1+fee)-1).sub(bm,axis=0).where(ok_stock)
            for phase in ('development','holdout'):
                sample=(ix>=FIRST)&((ix>=OOS) if phase=='holdout' else (ix<OOS))&good&ok_market&bm.notna()&exit_same_phase
                for regime in ('all','below_sma200','above_or_equal_sma200'):
                    use=sample if regime=='all' else sample&(index_regime==regime)
                    base_daily=ex.where(entry).loc[use].mean(axis=1)
                    for threshold in LEVELS:
                        e=ex.where(entry&ranks.ge(threshold)).loc[use]
                        daily=e.mean(axis=1).dropna()
                        paired=daily.sub(base_daily.reindex(daily.index)).dropna()
                        rows.append(dict(phase=phase,regime=regime,horizon=n,round_trip_bps=int(fee*20_000),rs=threshold,
                            mean_candidates=round(float((base&ranks.ge(threshold)).sum(axis=1).loc[use].mean()),3) if use.any() else None,
                            signals=int(e.count().sum()),signal_days=int(daily.size),
                            paired_vs_all_pct=round(100*float(paired.mean()),3) if len(paired) else None,
                            date_weighted_excess_pct=round(100*float(daily.mean()),3) if len(daily) else None))
                    if masks is not None:
                        shadow_rows.append(dict(phase=phase,regime=regime,horizon=n,round_trip_bps=int(fee*20_000),
                                                **shadow_stats(ex,masks,use)))
    result=dict(status='exploratory_fixed_survivors',requested=len(stocks),loaded=len(bars),minimum_required=math.ceil(.8*len(stocks)),
        eligible_days=int(good.loc[FIRST:].sum()),holdout_start=OOS,first=FIRST,cutoff=CUT,benchmark='1306.T',rows=rows)
    if masks is not None:
        result['rs95_shadow']=dict(rows=shadow_rows,mean_daily_counts_all_eligible_dates={
            phase:{k:round(float(m.loc[good&(ix>=FIRST)&(ix>=OOS if phase=='holdout' else ix<OOS)].sum(axis=1).mean()),3)
                   for k,m in masks.items() if k in ('visible','fresh','promoted','persistent','unknown')}
            for phase in ('development','holdout')
            if (good&(ix>=FIRST)&(ix>=OOS if phase=='holdout' else ix<OOS)).any()})
    return result

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--cache',type=Path,required=True)
    p.add_argument('--snapshot',type=Path,default=ROOT/'results/screening_jp.json')
    p.add_argument('--download',action='store_true')
    p.add_argument('--shadow',action='store_true',help='RS95 first-entry sensitivity, research only')
    p.add_argument('--snapshot-only',action='store_true')
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();a.cache.mkdir(parents=True,exist_ok=True)
    universe=json.loads(a.snapshot.read_text())['stocks']
    syms=sorted({s['YahooSymbol'] for s in universe})
    if a.download:
        with concurrent.futures.ThreadPoolExecutor(max_workers=14) as ex:
            list(ex.map(lambda s:download(s,a.cache),['1306.T']+syms))
    result={'snapshot':live_snapshot(a.snapshot)}
    if not a.snapshot_only:result['study']=study(syms,a.cache,shadow=a.shadow)
    a.out.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')

if __name__=='__main__':main()
