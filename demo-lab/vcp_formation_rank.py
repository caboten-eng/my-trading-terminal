"""Research-only rank for existing pre-break candidates; never filters their list."""
from dataclasses import dataclass
from statistics import median

from vcp_formation import compatible, valid_bar

@dataclass(frozen=True)
class Assessment:
    score: float
    two_legs: bool
    high_quality: bool
    depths_pct: tuple[float,...]
    width_pct: float
    volume_ratio: float
    distance_pct: float
    pivot: float

def linear(x,low,high):return max(0.,min(1.,(high-x)/(high-low)))

def assess(bars):
    if len(bars)<80:return None
    b=bars[-80:]
    if not all(map(valid_bar,b)) or not all(compatible(p,q) for p,q in zip(b,b[1:])):
        return None
    _,h,l,c,v=zip(*b)
    pivot=max(h[-21:-1])
    dist=100*(1-c[-1]/pivot)
    if dist<0 or any(c[i]>max(h[i-20:i]) for i in range(70,80)):
        return None

    material=[]
    for i in range(15,77):
        if not (h[i]>max(h[i-3:i]) and h[i]>=max(h[i+1:i+4])):
            continue
        # Ignore outside bars rather than presume intraday H and L ordering.
        if l[i]<min(l[i-3:i]) and l[i]<=min(l[i+1:i+4]):continue
        if not material:
            material.append(i)
            continue
        prev=material[-1]
        if i-prev>=5 and min(l[prev+1:i])<=.975*h[prev]:
            material.append(i)
        elif h[i]>h[prev]:
            material[-1]=i

    two=False; depths=()
    if len(material)>=3:
        p,q,r=material[-3:]
        if min(q-p,r-q)>=5:
            low1=min(l[p+1:q]);low2=min(l[q+1:r])
            depths=(100*(1-low1/h[p]),100*(1-low2/h[q]))
            top=(h[p],h[q],h[r])
            d1,d2=depths
            two=(5<=d1<=35 and 2.5<=d2<=15 and d2<=.8*d1 and low2>low1
                 and min(top)>=.92*max(top) and 79-r<=25)
    width=lambda sl:100*(1-min(l[sl])/max(h[sl]))
    w=width(slice(-5,None));prior_width=width(slice(-15,-5))
    dry=median(v[-5:])/median(v[-25:-5])
    score=35*two+25*linear(w/prior_width,.5,1)+20*linear(dry,.55,1)+20*linear(dist,0,5)
    flag=bool(two and w<=6 and dry<=.85 and 0<=dist<=5)
    return Assessment(round(score,4),bool(two),flag,depths,w,dry,dist,pivot)

def rerank(candidates):
    """candidates maps symbol to (existing RS, assessment or None). Keep every name."""
    return sorted(candidates,key=lambda s:(candidates[s][1] is None,
        -(candidates[s][1].score if candidates[s][1] is not None else 0),
        -candidates[s][0],s))
