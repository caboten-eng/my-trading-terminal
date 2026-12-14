"""Connect period-dated industry rosters to research signals; never writes the ledger."""
from datetime import date
from industry_inputs import eligible_filing
from industry_laggard import (
    HORIZONS, FEES_BPS_EACH_SIDE, bar_valid, compare, feature, select,
)


def replay_series(*, filings, series, market, sessions, price_by_id,
                  benchmark, first_signal, holdout_start):
    """Prices already independently linked to security IDs; sessions are official dates.

    Missing security rows stay in the filing denominator. Each output row is one
    signal date across both breadth buckets; it is not a portfolio return.
    """
    sessions = tuple(sessions)
    if (not sessions or any(type(day) is not date for day in sessions)
            or tuple(sorted(set(sessions))) != sessions):
        raise ValueError("Expected sorted unique official session dates")
    if type(first_signal) is not date or type(holdout_start) is not date:
        raise ValueError("Expected date boundaries")
    if holdout_start <= first_signal:
        raise ValueError("Holdout must follow the first signal date")
    rows = []
    for i, day in enumerate(sessions):
        if day < first_signal:
            continue
        filing = eligible_filing(filings, series, day)
        row = dict(date=day.isoformat(), split="holdout" if day >= holdout_start else "development")
        rows.append(row)
        if filing is None:
            row.update(status="no_eligible_roster")
            continue
        members = [sid for sid, _ in filing.members]
        fs = {sid: feature(price_by_id.get(sid, {}), sessions, i) for sid in members}
        row.update(roster=len(members), known=sum(f is not None for f in fs.values()),
                   roster_report=filing.report_date.isoformat(), roster_digest=filing.digest)
        if not i or not all(bar_valid(benchmark.get(sessions[j])) for j in (i-1, i)):
            row.update(status="missing_benchmark_signal_bar")
            continue
        ret = benchmark[day].adj_close / benchmark[sessions[i - 1]].adj_close - 1
        buckets = select(members, fs, ret, market)
        if all(c is None for c in buckets.values()):
            row.update(status="insufficient_peers")
            continue
        row.update(status="evaluated", buckets={bucket: [
            dict(horizon=n, fee_bps_each_side=fee, **compare(
                cohorts, price_by_id, benchmark, sessions, i, n, fee, holdout_start
            )) for n in HORIZONS for fee in FEES_BPS_EACH_SIDE
        ] for bucket, cohorts in buckets.items() if cohorts is not None})
    return rows
