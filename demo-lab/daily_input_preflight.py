"""Read-only guard for the isolated prospective paper lab; never edits a ledger.

Call once per market for the *next* expected regular session, before invoking
paper.py. Recheck after each step in a multi-session catch-up. This checks data
availability/integrity, not actual auction liquidity or signal eligibility.
"""
import argparse
import datetime as dt
import json
import pathlib
from paper import bars, read, valid, official_sessions, price, START

def check(state, cache, universe, market, target):
    books = [b for b in state["books"] if b["market"] == market]
    if not books:
        raise ValueError("No matching market books")
    pending = set()
    errors = []
    for b in books:
        last = b["last_session"]
        if last == target:
            continue
        first = (dt.date.fromisoformat(last) + dt.timedelta(days=1)).isoformat() if last else START
        if list(official_sessions(market, first, target)) != [target]:
            errors.append("Not exactly one next expected session")
        pending |= set(b["positions"]) | {p["symbol"] for p in b["pending"]}
    if all(b["last_session"] == target for b in books):
        return {"status":"already_processed","market":market,"session":target}
    conf = universe[market]
    symbols = set(conf["symbols"])
    if pending - symbols:
        errors.append("Held/pending outside frozen universe")
    bm = bars(cache, conf["benchmark"])
    if not valid(bm.get(target)):
        errors.append("Invalid or missing benchmark OHLCV")
    unusable = sorted(s for s in symbols if not valid(bars(cache,s).get(target)))
    for s in sorted(pending & set(unusable)):
        errors.append("Invalid or missing held/pending bar: " + s)
    available = len(symbols)-len(unusable)
    if 5*available < 4*len(symbols):
        errors.append("Current-bar coverage below 80%")
    fx_date = None
    if market == "US":
        fx = bars(cache,"JPY=X")
        eligible = [d for d,r in fx.items() if d < target and price(r,4)]
        fx_date = eligible[-1] if eligible else None
        if not fx_date or (dt.date.fromisoformat(target)-dt.date.fromisoformat(fx_date)).days > 7:
            errors.append("Strictly prior FX unavailable")
    return {"status":"blocked" if errors else "structurally_valid",
            "market":market,"session":target,"current_valid":available,
            "current_total":len(symbols),"unusable":unusable,
            "held_or_pending":sorted(pending),"fx_date":fx_date,"errors":errors}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--cache",type=pathlib.Path,required=True)
    p.add_argument("--state",type=pathlib.Path,default=pathlib.Path(__file__).with_name("state.json"))
    p.add_argument("--market",choices=["JP","US"],required=True)
    p.add_argument("--target",required=True)
    p.add_argument("--universe",type=pathlib.Path,default=pathlib.Path(__file__).with_name("universe.json"))
    a=p.parse_args()
    result=check(read(a.state),a.cache,read(a.universe),a.market,a.target)
    print(json.dumps(result,ensure_ascii=False))
    return int(result["status"]=="blocked")

if __name__=="__main__":
    raise SystemExit(main())
