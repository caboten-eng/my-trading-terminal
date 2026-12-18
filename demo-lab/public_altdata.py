"""Research-only, credential-free public data collection. No exchange/order API.
Collect dated observations, not retrospectively available signals.
Usage: python public_altdata.py --perps --macro --output /tmp/observations.json
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
from urllib.request import Request, urlopen
from urllib.parse import urlencode

HL = "https://api.hyperliquid.xyz/info"
ESTAT = "https://dashboard.e-stat.go.jp/api/1.0/Json/getData"
CONTRACTS = ("xyz:KIOXIA", "xyz:MU", "xyz:SNDK")
MACRO = {
    "jp_core_cpi_2025_original": ("0703010601010090010", "1"),
    "jp_industrial_production_2020_sa": ("0502070301000090010", "2"),
    "jp_job_opening_ratio_sa": ("0301020001000010010", "2"),
}

def utc_now():
    return datetime.now(timezone.utc)

def request_json(url, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = Request(url, data=data, headers={
        "User-Agent": "Research data quality audit",
        "Content-Type": "application/json",
    })
    with urlopen(req, timeout=15) as r:
        return json.load(r)

def numeric(x, positive=False):
    if x is None or isinstance(x, bool):
        raise ValueError("missing numeric field")
    y = float(x)
    if not math.isfinite(y) or (positive and y <= 0):
        raise ValueError("invalid numeric field")
    return y

def parse_perp(meta_ctx, book, coin, observed):
    meta, contexts = meta_ctx
    u = meta["universe"]
    if len(u) != len(contexts):
        raise ValueError("asset/context count mismatch")
    matches = [(a,c) for a,c in zip(u,contexts) if a["name"] == coin]
    if len(matches) != 1 or book["coin"] != coin:
        raise ValueError("contract identity mismatch")
    asset, ctx = matches[0]
    if asset.get("isDelisted"):
        raise ValueError("delisted")
    t = datetime.fromtimestamp(numeric(book["time"],True)/1000, timezone.utc)
    age = (observed-t).total_seconds()
    if not -5 <= age <= 120:
        raise ValueError("stale or future order-book timestamp")
    bid = numeric(book["levels"][0][0]["px"],True)
    ask = numeric(book["levels"][1][0]["px"],True)
    if ask <= bid:
        raise ValueError("crossed or empty book")
    mid=(bid+ask)/2
    spread_bps=(ask-bid)/mid*10000
    if spread_bps > 100:
        raise ValueError("spread > 100 bps")
    if abs(numeric(ctx["midPx"],True)/mid-1) > 0.01:
        raise ValueError("context mid and book disagree")
    oi=numeric(ctx["openInterest"])
    vol=numeric(ctx["dayNtlVlm"])
    if oi<0 or vol<0:
        raise ValueError("invalid volume/interest")
    return {"contract":coin,"observed_utc":observed.isoformat(),
            "book_time_utc":t.isoformat(),"book_age_seconds":age,
            "bid":bid,"ask":ask,"mid":mid,"spread_bps":spread_bps,
            "oracle":numeric(ctx["oraclePx"],True),"mark":numeric(ctx["markPx"],True),
            "funding_reported":numeric(ctx["funding"]),"open_interest_units":oi,
            "day_notional_volume_as_reported":vol,
            "source":HL,"instrument":"USD-referenced synthetic perpetual, not cash stock",
            "context_timestamp":"retrieval time only, not trade time"}

def parse_macro(payload, indicator, seasonal, observed):
    root=payload["GET_STATS"]
    if root["RESULT"]["status"] != "0":
        raise ValueError("e-Stat API error")
    rows={}
    for rec in root["STATISTICAL_DATA"]["DATA_INF"]["DATA_OBJ"]:
        v=rec["VALUE"]
        if (v["@indicator"],v["@regionCode"],v["@cycle"],v["@isSeasonal"]) != (indicator,"00000","1",seasonal):
            continue
        period=v["@time"]
        if not re.fullmatch(r"\d{4}(0[1-9]|1[0-2])00",period):
            raise ValueError("unexpected monthly period")
        try: value=numeric(v["$"])
        except (TypeError, ValueError): continue
        if period in rows:
            raise ValueError("duplicate monthly value")
        if period[:6] > observed.strftime("%Y%m"):
            raise ValueError("future observation period")
        rows[period]={"period":period[:4]+"-"+period[4:6],"value":value,
                      "provisional":v["@isProvisional"],"unit_code":v["@unit"],
                      "stat_code":v["@stat"]}
    if not rows: raise ValueError("no matching monthly data")
    return {"indicator":indicator,"seasonal_code":seasonal,"observed_utc":observed.isoformat(),
            "latest_observations":[rows[p] for p in sorted(rows)[-13:]],
            "source":ESTAT,"availability":"retrieval timestamp, historical revisions possible; no first-release dates supplied"}

def run(do_perps,do_macro):
    result={"started_utc":utc_now().isoformat(),"perps":[],"macro":{},"errors":{}}
    if do_perps:
        try: ctx=request_json(HL,{"type":"metaAndAssetCtxs","dex":"xyz"})
        except Exception as e: result["errors"]["perp_context"]=str(e)
        else:
            for coin in CONTRACTS:
                try:
                    book=request_json(HL,{"type":"l2Book","coin":coin})
                    result["perps"].append(parse_perp(ctx,book,coin,utc_now()))
                except Exception as e: result["errors"][coin]=str(e)
    if do_macro:
        for name,(code,seasonal) in MACRO.items():
            try:
                url=ESTAT+"?"+urlencode({"Lang":"JP","IndicatorCode":code,"RegionCode":"00000","Cycle":"1"})
                result["macro"][name]=parse_macro(request_json(url),code,seasonal,utc_now())
            except Exception as e: result["errors"][name]=str(e)
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--perps",action="store_true")
    p.add_argument("--macro",action="store_true")
    p.add_argument("--output", required=True, type=Path)
    args=p.parse_args()
    if not (args.perps or args.macro): p.error("choose a source")
    if args.output.exists(): p.error("refusing to overwrite a prior snapshot")
    result=run(args.perps,args.macro)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
    print(json.dumps({"perps":len(result["perps"]),"macro":list(result["macro"]),"errors":result["errors"]}))
