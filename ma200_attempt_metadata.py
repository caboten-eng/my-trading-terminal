"""Shared live MA200 attempt metadata; same episode definition as research."""
import pandas as pd

def attempt_metadata(close):
    ma=close.rolling(200,min_periods=200).mean()
    above=(close>ma).to_numpy()
    valid=(close.notna()&ma.notna()).to_numpy()
    below=0; start=None; attempts=[]; streak=0
    last_success=None
    for i in range(len(close)):
        if not valid[i]:
            below=0;start=None;attempts=[];streak=0;last_success=None;continue
        if start is not None and i-start>=120:
            start=None;attempts=[];streak=0
        cross=i>0 and valid[i-1] and not above[i-1] and above[i]
        if cross:last_success=None
        if start is None and cross and below>=30:
            start=i;attempts=[];streak=0
        if start is not None:
            if cross:attempts.append(i)
            streak=streak+1 if above[i] else 0
            if streak>=20:
                last_success=(start,attempts.copy());start=None;attempts=[];streak=0
        below=0 if above[i] else below+1
    n=len(close)-1
    run=0
    for i in range(n,-1,-1):
        if not valid[i] or not above[i]:break
        run+=1
    confirmed=last_success is not None and run>=20
    if confirmed:start,attempts=last_success
    return dict(Attempt_Count=len(attempts) if attempts and run else None,
                Attempt_Start=str(pd.Timestamp(close.index[start]).date()) if start is not None and run else None,
                Prior_Cross_Gap=attempts[-1]-attempts[-2] if len(attempts)>=2 and run else None,
                Above_Streak=run,
                Attempt_Confirmed=confirmed)
