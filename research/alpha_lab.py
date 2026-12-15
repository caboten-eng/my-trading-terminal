"""Research-only daily OHLCV signals. Input: adjusted, aligned pandas frames."""
import pandas as pd
import numpy as np

def signals(o,h,l,c,v,benchmark):
    r=c.pct_change(fill_method=None); b=benchmark.pct_change(fill_method=None)
    prev_high=h.shift(1).rolling(20).max(); avgvol=v.shift(1).rolling(20).mean()
    width=(h-l).replace(0,np.nan); clv=(c-l)/width
    down=b.lt(-.01); relative=r.sub(b,axis=0)
    resilience=relative.where(down,axis=0).rolling(60,min_periods=1).sum().div(down.rolling(60).sum().replace(0,np.nan),axis=0)
    return {'breakout':(c>prev_high)&(v>1.5*avgvol), 'absorption':(v>2*avgvol)&(r<0)&(r>-.015)&(clv>.7), 'resilience':(resilience>.005)&(c>c.rolling(50).mean())&down.rolling(60).sum().ge(5).values[:,None], 'reclaim':(c>prev_high)&(l<prev_high)&(c.shift(1)<prev_high.shift(1))}

def forward_returns(o,c,signal,holding=5,cost_bps=20):
    """Signal at close t, entry open t+1, exit close t+holding; overlapping event study, not portfolio P&L."""
    return (c.shift(-holding)/o.shift(-1)-1-cost_bps/10000).where(signal)

if __name__=='__main__':
    idx=pd.date_range('2020-01-01',periods=100); c=pd.DataFrame({'X':np.arange(100)+100.},index=idx); o=c.copy(); h=c+1;l=c-1;v=c*0+100; b=c.X.copy()
    s=signals(o,h,l,c,v,b); assert len(s)==4
    flag=c>0; f=forward_returns(o,c,flag); assert abs(f.iloc[0,0]-(105/101-1-.002))<1e-12; assert f.tail(5).isna().all().all()
    for k,x in s.items():
        y=signals(o.iloc[:80],h.iloc[:80],l.iloc[:80],c.iloc[:80],v.iloc[:80],b.iloc[:80])[k]; pd.testing.assert_frame_equal(x.iloc[:80],y)
    print('synthetic timing and prefix-invariance checks passed')
