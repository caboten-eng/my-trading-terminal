"""VCP v3 prospective shadow geometry; both legacy VCP paths remain untouched."""
from dataclasses import dataclass
from math import log, isclose
from vcp_formation_rank import assess, linear

@dataclass(frozen=True)
class V3:
    score: float
    forming: bool
    reason: str
    legs: tuple

def peak_indices(rows):
    """Frozen v2 selector copied without changing v2; order and tie rules matter."""
    _, h, l, _, _ = zip(*rows)
    material=[]
    for i in range(15,77):
        if not (h[i]>max(h[i-3:i]) and h[i]>=max(h[i+1:i+4])):
            continue
        if l[i]<min(l[i-3:i]) and l[i]<=min(l[i+1:i+4]):
            continue
        if not material:
            material.append(i)
            continue
        prev=material[-1]
        if i-prev>=5 and min(l[prev+1:i])<=.975*h[prev]:
            material.append(i)
        elif h[i]>h[prev]:
            material[-1]=i
    return tuple(material[-3:])

def jump_dominated(bars,left,right):
    leg=range(left+1,right+1)
    path=sum(abs(log(bars[j][3]/bars[j-1][3])) for j in leg)
    for j in leg:
        ratio=bars[j][0]/bars[j-1][3]
        simple=abs(ratio-1)
        leg_gap=abs(log(ratio))
        size_ok=simple>=.03 or isclose(simple,.03,rel_tol=1e-12)
        if size_ok and (path==0 or leg_gap>=.5*path or isclose(leg_gap,.5*path,rel_tol=1e-12)):
            return True
    return False

def assess_v3(bars):
    """Validated contiguous chronological regular bars only; use dated API at ingestion."""
    b=bars[-80:]
    v2=assess(b)
    if v2 is None:
        return None
    peaks=peak_indices(b)
    if len(peaks)==3 and min(peaks[1]-peaks[0],peaks[2]-peaks[1])>=5:
        flags=tuple(jump_dominated(b,p,q) for p,q in zip(peaks,peaks[1:]))
    else:
        flags=()
    forming=v2.two_legs and not any(flags)
    # Rebuild with the same feature values, without v2's display rounding.
    prev=b[-15:-5]
    prior_width=100*(1-min(x[2] for x in prev)/max(x[1] for x in prev))
    score=(35*forming+25*linear(v2.width_pct/prior_width,.5,1)
           +20*linear(v2.volume_ratio,.55,1)+20*linear(v2.distance_pct,0,5))
    reason=("forming" if forming else "jump_dominated" if any(flags) else
            "incomplete_pullbacks" if not flags else "other_geometry")
    return V3(score,bool(forming),reason,flags)

def assess_dated(rows, expected, split_dates=()):
    """Enforce expected trailing regular venue dates, and flag unresolved split/discontinuity days."""
    if len(expected)<80 or len(rows)<80:
        return None
    days=tuple(x[0] for x in rows[-80:])
    if days!=tuple(expected[-80:]) or days!=tuple(sorted(set(days))) or set(days)&set(split_dates):
        return None
    return assess_v3([x[1] for x in rows[-80:]])

def rerank_v3(candidates):
    """All existing names remain; unscoreable ones are preserved outside scored slots."""
    return sorted(candidates,key=lambda s:(
        candidates[s][1] is None,
        not (candidates[s][1] and candidates[s][1].forming),
        -(candidates[s][1].score if candidates[s][1] else 0),
        -candidates[s][0],s))
