"""SEC N-PORT industry proxy inputs for isolated research, never the live ledger."""
import argparse
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
from hashlib import sha256
import json
from math import isfinite
from pathlib import Path
import re
from xml.etree import ElementTree as ET


@dataclass(frozen=True)
class Filing:
    series: str
    report_date: date
    fiscal_period_end: date
    accepted_et: datetime
    filed: date
    source: str
    digest: str
    members: tuple
    excluded: dict


def parse_filing(raw, *, accepted_et, filed_date, index_report_date, expected_series, source):
    """Accept timestamp and reported holdings date from the SEC accession index."""
    accepted = datetime.fromisoformat(accepted_et)
    if accepted.tzinfo is not None:
        raise ValueError("Expected the accession index's local Eastern timestamp")
    filed = date.fromisoformat(filed_date)
    root = ET.fromstring(raw)
    ns = {"n": root.tag.split("}")[0].lstrip("{")} if "}" in root.tag else {"n": ""}
    def value(node, name):
        return (node.findtext("n:"+name, namespaces=ns) or "").strip()
    header = root.find(".//n:headerData", ns)
    if (header is None or value(header, "submissionType") not in {"NPORT-P", "NPORT-P/A"}
            or value(header, "isConfidential").lower() != "false"):
        raise ValueError("Not a public N-PORT submission")
    gen = root.find(".//n:genInfo", ns)
    if gen is None:
        raise ValueError("Missing fund metadata")
    series = value(gen, "seriesId")
    report = date.fromisoformat(value(gen, "repPdDate"))
    fiscal = date.fromisoformat(value(gen, "repPdEnd"))
    if series != expected_series or report != date.fromisoformat(index_report_date) or report > min(accepted.date(),filed):
        raise ValueError("SEC index disagrees with XML or filing precedes the report")
    members = {}
    excluded = Counter()
    for row in root.findall(".//n:invstOrSec", ns):
        if (value(row, "assetCat"), value(row, "issuerCat"), value(row, "payoffProfile"),
                value(row, "invCountry"), value(row, "curCd"), value(row, "units"),
                value(row, "isRestrictedSec")) != ("EC","CORP","Long","US","USD","NS","N"):
            excluded["outside_us_common_equity_proxy"] += 1
            continue
        cusip = value(row, "cusip")
        ids = row.find("n:identifiers/n:isin", ns)
        isin = ids.get("value", "") if ids is not None else ""
        if (not re.fullmatch(r"[0-9A-Z*@#]{8}[0-9]", cusip)
                or not re.fullmatch(r"US[0-9A-Z]{9}[0-9]", isin)
                or isin[2:-1] != cusip):
            excluded["missing_or_inconsistent_security_id"] += 1
            continue
        weight = float(value(row, "pctVal"))
        if not isfinite(weight) or weight <= 0:
            excluded["nonpositive_or_invalid_weight"] += 1
            continue
        if cusip in members:
            excluded["duplicate_id_rows_aggregated"] += 1
        members[cusip] = members.get(cusip,0.) + weight
    return Filing(series, report, fiscal, accepted, filed, source, sha256(raw).hexdigest(),
                  tuple(sorted(members.items())), dict(excluded))


def eligible_filing(filings, series, session, max_report_age_days=180):
    """Next-session use; don't trade on the accession date or use stale members."""
    candidates = [f for f in filings if f.series == series and max(f.accepted_et.date(),f.filed) < session
                  and 0 <= (session-f.report_date).days <= max_report_age_days]
    if not candidates:
        return None
    # A later amendment of an old report doesn't supersede a newer report.
    key=lambda f:(f.report_date,f.accepted_et)
    newest=max(candidates,key=key)
    if len({f.digest for f in candidates if key(f)==key(newest)})>1:
        raise ValueError("Conflicting filings with the same time and series")
    return newest


def audit(f):
    return dict(series=f.series, period_of_report=f.report_date.isoformat(),
                fiscal_period_end=f.fiscal_period_end.isoformat(),
                accepted_eastern=f.accepted_et.isoformat(timespec="seconds"),filed=f.filed.isoformat(),index_url=f.source,
                xml_sha256=f.digest,eligible_equity_ids=len(f.members),excluded=f.excluded,
                eligible_pct_of_reported_net_assets=round(sum(w for _,w in f.members),5))


def main():
    p=argparse.ArgumentParser()
    p.add_argument("manifest",type=Path)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    defs=json.loads(a.manifest.read_text())
    result=[]
    for row in defs:
        row=dict(row)
        file=a.manifest.parent/row.pop("file")
        proxy=row.pop("proxy")
        result.append(dict(proxy=proxy,**audit(parse_filing(file.read_bytes(), **row))))
    a.out.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
