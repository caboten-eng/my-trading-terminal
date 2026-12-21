"""Apply only the preregistered, three-source 1306 scale correction, in memory."""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
from zoneinfo import ZoneInfo
from nec_pullback_study import replay

FIELDS=("open","high","low","close","volume")
REF={
"2026-03-26":(384.3,385.7,379.1,382.6,14377100),
"2026-03-27":(379.9,384.8,377.7,382.7,20778200),
"2026-03-30":(37,37.64,36.74,37.64,79754900),
"2026-03-31":(37.13,37.93,36.91,37.14,251780300),
"2026-04-01":(383.5,389.2,381.3,389.2,19862090),
"2026-04-02":(392.8,394.1,381.8,383,14557440),
"2026-04-03":(386.8,388.6,385,386.6,16726160)}
MUT={"2026-03-30","2026-03-31"}
ACTION=[("2026-03-30",10,1)]

def latest_action(raw):
    z=ZoneInfo("Asia/Tokyo")
    x=json.loads(raw)["chart"]["result"][0]
    if x["meta"]["exchangeTimezoneName"]!="Asia/Tokyo" or x["meta"]["symbol"]!="1306.T":
        raise ValueError("unexpected instrument or venue")
    stamp=lambda value: datetime.fromtimestamp(value,z).date().isoformat()
    ds=[stamp(v) for v in x["timestamp"]]
    if ds!=sorted(set(ds)):
        raise ValueError("duplicate or out-of-order source dates")
    q=x["indicators"]["quote"][0]
    rows={d:tuple(q[k][i] for k in FIELDS) for i,d in enumerate(ds) if d in REF}
    events=[(stamp(s["date"]),s["numerator"],s["denominator"]) for s in x["events"].get("splits",{}).values()]
    derive(rows,events)
    return events

def derive(rows,events):
    if events!=ACTION:
        raise ValueError("unexpected action fingerprint")
    for d,ref in REF.items():
        a=rows.get(d)
        if a is None or len(a)!=5 or any(x is None or abs(x-y)>.0001 for x,y in zip(a[:4],ref[:4])) or a[4]!=ref[4]:
            raise ValueError("unexpected raw boundary on "+d)
    derived=dict(rows)
    for d in MUT:
        o,h,l,c,v=rows[d]
        if v % 10: raise ValueError("noninteger volume")
        derived[d]=(o*10,h*10,l*10,c*10,v//10)
    return derived

def check_guards(rows):
    for bad,event in [(derive(rows,ACTION),ACTION),(rows,[]),({**rows,"2026-03-31":(37.13,37.93,36.91,37.14,0)},ACTION),({k:v for k,v in rows.items() if k!="2026-03-27"},ACTION)]:
        try: derive(bad,event)
        except ValueError: continue
        raise AssertionError("failed safeguard")
    return 4

def main():
    p=argparse.ArgumentParser()
    for k in ("cache","universe","host1","host2","output","scratch"):
        p.add_argument("--"+k,required=True,type=Path)
    a=p.parse_args()
    if a.scratch.resolve()==a.cache.resolve():
        raise ValueError("scratch and raw cache must differ")
    h=tuple(f.read_bytes() for f in (a.host1,a.host2))
    events_1,events_2=map(latest_action,h)
    if events_1!=events_2: raise ValueError("different split actions")
    universe=json.loads(a.universe.read_text())["JP"]
    benchmark=a.cache/"1306.T.json"
    r=json.loads(benchmark.read_text())
    rows={x[0]:tuple(x[1:]) for x in r}
    if len(rows)!=len(r): raise ValueError("duplicate cache dates")
    derived=derive(rows,events_1)
    changed={k for k in rows if rows[k]!=derived[k]}
    assert changed==MUT and rows.keys()==derived.keys()
    checks=check_guards(rows)
    a.scratch.mkdir(exist_ok=False,parents=True)
    for symbol in universe["symbols"]:
        (a.scratch/(symbol+".json")).symlink_to((a.cache/(symbol+".json")).resolve())
    (a.scratch/benchmark.name).write_text(json.dumps([[d,*derived[d]] for d in rows]))
    before,after=replay("JP",universe,a.cache),replay("JP",universe,a.scratch)
    assert all(before["folds"][yr]==after["folds"][yr] for yr in ("2024","2025"))
    a.output.write_text(json.dumps({"split_guard_cases_passed":checks,"modified_benchmark_days":sorted(changed),"raw_hosts_sha256":[hashlib.sha256(x).hexdigest() for x in h],"before":before,"after":after},indent=2)+"\n")

if __name__=="__main__": main()
