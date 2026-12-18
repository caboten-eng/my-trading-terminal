"""Fail-closed daily bar hygiene for a single-symbol screening input."""
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo
import math
import numpy as np
import pandas as pd

JP_TZ = ZoneInfo("Asia/Tokyo")


def expected_jp_weekday(now: datetime):
    """Latest potentially completed weekday; holidays intentionally skip publication.

    Not a holiday calendar. A missing weekday quote (including a JPX holiday)
    does not authorize relabeling a previous session as fresh.
    """
    local = now.astimezone(JP_TZ)
    day = local.date()
    if local.time() < time(16, 0):
        day -= timedelta(days=1)
    while day.weekday() >= 5:
        day -= timedelta(days=1)
    return day


def completed_jp_ohlcv(raw: pd.DataFrame, expected):
    """Keep one shared valid OHLCV row per session, or return no eligible data."""
    if raw is None or raw.empty:
        return pd.DataFrame(), "empty"
    df = raw.copy()
    try:
        idx = pd.DatetimeIndex(pd.to_datetime(df.index))
        if idx.tz is not None:
            idx = idx.tz_convert(JP_TZ).tz_localize(None)
        df.index = idx.normalize()
    except (TypeError, ValueError):
        return pd.DataFrame(), "invalid_date"
    if df.index.hasnans or df.index.has_duplicates:
        return pd.DataFrame(), "invalid_or_duplicate_date"
    df = df.sort_index()
    df = df.loc[df.index.date <= expected]
    if df.empty:
        return df, "no_completed_session"
    fields = ["Open", "High", "Low", "Close", "Volume"]
    values = {}
    for f in fields:
        try:
            v = df[f]
            if isinstance(v, pd.DataFrame):
                if v.shape[1] != 1:
                    return pd.DataFrame(), "multiple_symbols"
                v = v.iloc[:, 0]
            values[f] = pd.to_numeric(v, errors="coerce")
        except KeyError:
            return pd.DataFrame(), "missing_ohlcv"
    p = pd.DataFrame(values, index=df.index)
    valid = np.isfinite(p).all(axis=1) & (p[fields] > 0).all(axis=1)
    # small tolerance for adjusted quote floating-point roundoff
    valid &= p.High >= p[["Open", "Close", "Low"]].max(axis=1) * (1 - 1e-8)
    valid &= p.Low <= p[["Open", "Close", "High"]].min(axis=1) * (1 + 1e-8)
    if not valid.iloc[-1] or df.index[-1].date() != expected:
        return pd.DataFrame(), "latest_expected_session_missing_or_invalid"
    # Refuse a malformed bar inside the indicator window rather than silently shift it.
    if not valid.all():
        return pd.DataFrame(), "invalid_historical_ohlcv"
    ratios = p.Close / p.Close.shift(1)
    if ((ratios > 10) | (ratios < 0.1)).any():
        return pd.DataFrame(), "extreme_adjusted_close_jump"
    return p, "ok"


def sufficient_fresh_coverage(n_fresh: int, universe: int, minimum=0.90):
    return universe > 0 and n_fresh >= math.ceil(universe * minimum)
