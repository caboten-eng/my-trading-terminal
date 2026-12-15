"""Read-only screening snapshot audit. Run with Python 3; no dependencies."""
import argparse
import json
import math
from pathlib import Path
from datetime import datetime, timezone

def audit(data, now):
    rows = data["stocks"]
    if not isinstance(rows, list):
        raise ValueError("stocks must be a list")
    def valid_cap(row):
        v = row.get("MarketCap")
        return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0
    stamp = datetime.fromisoformat(data["updated_at"].replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        raise ValueError("updated_at must include timezone")
    tickers = [str(r.get("Ticker") or "").strip() for r in rows]
    return {
        "rows": len(rows),
        "age_hours": round((now - stamp).total_seconds() / 3600, 2),
        "missing_or_invalid_market_cap": sum(not valid_cap(r) for r in rows),
        "missing_chart": sum(not isinstance(r.get("Chart"), list) or not r["Chart"] for r in rows),
        "missing_name": sum(not str(r.get("Name") or "").strip() for r in rows),
        "missing_ticker": tickers.count(""),
        "duplicate_tickers": len([t for t in tickers if t]) - len(set(t for t in tickers if t)),
        "pass_count": sum(r.get("PASS") is True for r in rows),
        "setup_count": sum(r.get("SETUP_PASS") is True for r in rows),
        "reported_total": data.get("total"),
        "reported_passed": data.get("passed"),
    }

def self_test():
    now = datetime(2026, 12, 15, 12, tzinfo=timezone.utc)
    data = {"updated_at": "2026-12-15T00:00:00Z", "total": 3, "passed": 1,
            "stocks": [{"Ticker": "A", "Name": "A", "Chart": [{}], "MarketCap": 100, "PASS": True},
                       {"Ticker": "A", "MarketCap": 0}, {"MarketCap": float("nan"), "Chart": []}]}
    result = audit(data, now)
    expected = {"rows": 3, "age_hours": 12, "missing_or_invalid_market_cap": 2,
                "missing_chart": 2, "missing_name": 2, "missing_ticker": 1,
                "duplicate_tickers": 1, "pass_count": 1, "setup_count": 0}
    for key, value in expected.items():
        assert result[key] == value, (key, result[key], value)
    print("self-test passed")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", type=Path)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
    if not args.paths and not args.self_test:
        parser.error("supply snapshot paths or --self-test")
    for path in args.paths:
        print(json.dumps({"path": str(path), **audit(json.loads(path.read_text(encoding="utf-8")), datetime.now(timezone.utc))}, ensure_ascii=False))
