"""Audit historical fund security IDs against dated issuer common-share cover pages."""
import argparse
from collections import defaultdict
from datetime import date
from hashlib import sha256
from html import unescape
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET

from industry_inputs import parse_filing

_FACT = re.compile(r'<ix:nonnumeric\b([^>]*)>(.*?)</ix:nonnumeric\s*>', re.I | re.S)
_ATTR = re.compile(r'''([\w:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')''')
_DEI = {"entityregistrantname","tradingsymbol","security12btitle","securityexchangename"}


def norm_name(name):
    # SEC DEI tags sometimes append the EDGAR /DE jurisdiction marker.
    name=re.sub(r"\s*/DE/?\s*$","",name,flags=re.I)
    text=re.sub(r"[^A-Z0-9]+"," ",name.upper().replace("&"," AND ")).strip()
    return re.sub(r"\s+(INCORPORATED|INC|CORPORATION|CORP|COMPANY|CO|LIMITED|LTD)$","",text)


def parse_cover(raw):
    contexts=defaultdict(lambda:defaultdict(set))
    names=set()
    for attrs, body in _FACT.findall(raw.decode("utf-8",errors="replace")):
        fields={k.lower():v or w for k,v,w in _ATTR.findall(attrs)}
        tag=fields.get("name","").lower()
        if not tag.startswith("dei:") or tag[4:] not in _DEI:
            continue
        tag=tag[4:]
        val=" ".join(unescape(re.sub(r"<[^>]+>"," ",body)).split())
        if not val:
            continue
        if tag=="entityregistrantname":
            names.add(norm_name(val))
        elif fields.get("contextref"):
            contexts[fields["contextref"]][tag].add(val)
    classes=set()
    for fields in contexts.values():
        if any(len(fields[k])!=1 for k in ("tradingsymbol","security12btitle","securityexchangename")):
            continue
        sym,title,ex=(next(iter(fields[k])) for k in ("tradingsymbol","security12btitle","securityexchangename"))
        if re.search(r"\b(common stock|common shares)\b",title,re.I) and not re.search(r"warrant|preferred|depositary|representing",title,re.I):
            classes.add((sym,title,ex))
    # Multiple common symbols are unresolved: fund XML does not prove the class.
    return names, classes


def isolate_mapping(raw, issuer, hint, filed, session):
    if not 0 < (session-filed).days <= 365:
        return None,"filing_outside_prior_365_days"
    names,classes=parse_cover(raw)
    if names!={norm_name(issuer)}:
        return None,"issuer_name_not_exact_after_normalization"
    if len(classes)!=1:
        return None,"not_one_confirmed_common_share_class"
    sym,title,x=next(iter(classes))
    if sym!=hint or not re.match(r"^(THE )?(NASDAQ|NYSE|NEW YORK STOCK EXCHANGE)\b",x,re.I):
        return None,"symbol_or_exchange_not_verified"
    return {"ticker":sym,"common_stock_title":title,"exchange_as_filed":x,
            "source_sha256":sha256(raw).hexdigest()},None


def nport_names(raw, eligible):
    root=ET.fromstring(raw)
    ns={"n":root.tag.split("}")[0].lstrip("{")}
    names=defaultdict(set)
    for node in root.findall(".//n:invstOrSec",ns):
        c=node.findtext("n:cusip",namespaces=ns)
        if c in eligible:
            names[c].add(node.findtext("n:name",namespaces=ns))
    return names


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--fund-xml",type=Path,required=True)
    p.add_argument("--fund-manifest",type=Path,required=True)
    p.add_argument("--hints",type=Path,required=True)
    p.add_argument("--covers",type=Path,required=True)
    p.add_argument("--session",type=date.fromisoformat,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    definitions=json.loads(a.fund_manifest.read_text())
    row=next(dict(x) for x in definitions if x["file"]==a.fund_xml.name)
    proxy=row.pop("proxy");row.pop("file")
    data=a.fund_xml.read_bytes()
    filing=parse_filing(data,**row)
    if a.session<=max(filing.accepted_et.date(),filing.filed) or (a.session-filing.report_date).days>180:
        raise ValueError("Fund submission not eligible on this session")
    holdings=dict(filing.members)
    labels=nport_names(data,holdings)
    hints=json.loads(a.hints.read_text())
    manifest=json.loads((a.covers/"manifest.json").read_text())
    out=[]
    for c,w in holdings.items():
        hint=hints.get(c)
        r={"cusip":c,"issuer_in_fund_xml":sorted(labels[c]),"weight_pct":round(w,6),"locator_hint":hint}
        out.append(r)
        m=manifest.get(hint,{})
        if not hint or not m.get("url") or not (a.covers/f"{hint}.htm").exists():
            r["status"]="issuer_filing_not_downloaded"
            continue
        r["filing"]={k:m[k] for k in ("url","filing_date","form","cik")}
        if len(labels[c])!=1:
            r["status"]="fund_issuer_name_conflict"
            continue
        f,reason=isolate_mapping((a.covers/f"{hint}.htm").read_bytes(),next(iter(labels[c])),
                                hint,date.fromisoformat(m["filing_date"]),a.session)
        r["status"]=reason or "matched_issuer_and_single_common_class"
        if f:r.update(f)
    counts=defaultdict(int)
    for r in out:counts[r["status"]]+=1
    result=dict(proxy=proxy,session=a.session.isoformat(),fund_report_date=filing.report_date.isoformat(),
                fund_xml_sha256=filing.digest,eligible=len(out),counts=dict(counts),rows=out)
    a.out.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
