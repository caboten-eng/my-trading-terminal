"""Isolated VCP shape detector; does not select orders or change Terminal filters."""
from dataclasses import dataclass
from math import isfinite
from statistics import median

@dataclass(frozen=True)
class Shape:
    stage: str
    reason: str
    pivot: float | None = None
    depths_pct: tuple = ()
    distance_pct: float | None = None
    width_pct: float | None = None
    volume_ratio: float | None = None

def valid_bar(bar):
    if bar is None or len(bar)!=5:
        return False
    o,h,l,c,v=bar
    return all(x is not None and isfinite(x) and x>0 for x in bar) and l<=min(o,c)<=max(o,c)<=h and l<h

def compatible(previous, current):
    return all(.55<=current[i]/previous[3]<=1.8 for i in (0,3))

def evaluate(bars):
    """Consume ordered exchange-aligned (O,H,L,C,V), None for missing sessions."""
    if len(bars)<80:
        return Shape('UNAVAILABLE','history')
    b=bars[-80:]
    if not all(map(valid_bar,b)) or not all(compatible(a,z) for a,z in zip(b,b[1:])):
        return Shape('UNAVAILABLE','bar_quality')
    _,h,l,c,v=zip(*b)
    peaks=[]
    for i in range(2,78):
        top=h[i]>max(h[i-2:i]) and h[i]>=max(h[i+1:i+3])
        outside=l[i]<min(l[i-2:i]) and l[i]<=min(l[i+1:i+3])
        if top and not outside:
            peaks.append(i)
    legs=[]
    for a,z in zip(peaks,peaks[1:]):
        if z-a<4:
            continue
        bottom=min(l[a+1:z])
        depth=100*(1-bottom/h[a])
        if depth>=1.5:
            legs.append((a,z,bottom,depth))
    if len(legs)<2:
        return Shape('NONE','two_legs')
    a,z=legs[-2:]
    d1,d2=a[3],z[3]
    if a[1]!=z[0] or not (12<=z[1]-a[0]<=65 and 79-z[1]<=20):
        return Shape('NONE','sequence')
    if not (5<=d1<=35 and 1.5<=d2<=12 and d2<=.75*d1 and z[2]>a[2]):
        return Shape('NONE','not_contracting')
    all_tops=[h[i] for i in (a[0],a[1],z[1])]
    if min(all_tops)<.93*max(all_tops):
        return Shape('NONE','peaks_misaligned')
    pivot=max(all_tops[-2:])
    dist=100*(1-c[-1]/pivot)
    if any(x>pivot for x in c[z[1]+1:]):
        return Shape('NONE','already_broke',pivot,(d1,d2),dist)
    if min(l[z[1]+1:])<z[2]:
        return Shape('NONE','last_low_failed',pivot,(d1,d2),dist)
    def width(sl):
        return 100*(1-min(l[sl])/max(h[sl]))
    w,prev=width(slice(-5,None)),width(slice(-10,-5))
    vol=median(v[-5:])/median(v[-25:-5])
    range_tight=w<=.85*prev
    dry=vol<=.85
    if not 0<=dist<=15 or not (range_tight or dry):
        return Shape('NONE','not_near_or_quiet',pivot,(d1,d2),dist,w,vol)
    ready=dist<=5 and w<=6 and range_tight and dry
    return Shape('READY' if ready else 'FORMING','shape',pivot,(d1,d2),dist,w,vol)

def outcome(bars, pivot, stop, prior_volumes):
    """Return success/failure/unknown with frozen thresholds and chronological order."""
    if len(bars)!=15 or len(prior_volumes)!=20:
        raise ValueError('exact session inputs required')
    v=list(prior_volumes)
    for bar in bars:
        if not valid_bar(bar):
            return None
        _,_,_,close,vol=bar
        if close<stop:
            return False
        if close>pivot and vol>=1.3*sum(v[-20:])/20:
            return True
        v.append(vol)
    return False
