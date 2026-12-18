import unittest
from datetime import datetime,date,timezone
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
from daily_bar_quality import completed_jp_ohlcv, expected_jp_weekday, sufficient_fresh_coverage

JST=ZoneInfo("Asia/Tokyo")
D=date(2026,12,17)

def frame():
    dates=pd.date_range("2025-07-01","2026-12-17",freq="B")
    n=len(dates)
    c=pd.Series(np.linspace(1000,1200,n),index=dates)
    return pd.DataFrame(dict(Open=c,High=c*1.01,Low=c*.99,Close=c,Volume=10000))

class Quality(unittest.TestCase):
    def test_original_inconsistency_reproduction(self):
        df=frame()
        df.loc[df.index[-1],:] = np.nan
        # Current production extracts the price from dropna() and the label from raw df.
        self.assertEqual(df.index[-1].date(),D)
        self.assertEqual(df.Close.dropna().index[-1].date(),date(2026,12,16))
        clean, why=completed_jp_ohlcv(df,D)
        self.assertTrue(clean.empty)
        self.assertEqual(why,"latest_expected_session_missing_or_invalid")

    def test_good_data_unchanged(self):
        df=frame()
        clean,why=completed_jp_ohlcv(df,D)
        pd.testing.assert_frame_equal(clean,df,check_freq=False)
        self.assertEqual(why,"ok")
        self.assertEqual(clean.Close.tail(200).mean(),df.Close.tail(200).mean())

    def test_trade_in_progress_discarded(self):
        df=frame()
        df.loc[pd.Timestamp("2026-12-18")]=[1000,1100,900,1050,100]
        clean,why=completed_jp_ohlcv(df,D)
        self.assertEqual(clean.index[-1].date(),D)
        self.assertEqual(len(clean),len(frame()))

    def test_multiindex_single_ticker(self):
        df=frame()
        df.columns=pd.MultiIndex.from_tuples([(c,"ABC.T") for c in df.columns])
        clean,why=completed_jp_ohlcv(df,D)
        pd.testing.assert_frame_equal(clean,frame(),check_freq=False)

    def test_bad_historical_close_or_volume(self):
        for f in ("Close","Volume"):
            df=frame()
            df.loc[df.index[-12],f]=np.nan
            self.assertTrue(completed_jp_ohlcv(df,D)[0].empty)

    def test_zero_volume_3676_class(self):
        df=frame()
        df.loc[df.index[-1],:]=[3130020864]*4+[0]
        self.assertTrue(completed_jp_ohlcv(df,D)[0].empty)

    def test_extreme_jump_even_with_volume(self):
        df=frame()
        df.loc[df.index[-1],:]=[3130020864]*4+[100]
        self.assertEqual(completed_jp_ohlcv(df,D)[1],"extreme_adjusted_close_jump")

    def test_stale_no_placeholder(self):
        self.assertTrue(completed_jp_ohlcv(frame().iloc[:-1],D)[0].empty)

    def test_duplicate_dates(self):
        df=frame()
        df=pd.concat([df,df.tail(1)])
        self.assertTrue(completed_jp_ohlcv(df,D)[0].empty)

    def test_cutoff_and_weekend(self):
        for now,expected in [
            (datetime(2026,12,18,9,30,tzinfo=JST),D),
            (datetime(2026,12,18,16,0,tzinfo=JST),date(2026,12,18)),
            (datetime(2026,12,19,9,tzinfo=JST),date(2026,12,18)),
            (datetime(2026,12,21,9,tzinfo=JST),date(2026,12,18)),
            (datetime(2026,12,18,2,16,tzinfo=JST),D)
        ]: self.assertEqual(expected_jp_weekday(now),expected)

    def test_coverage_blocks_empty_broad_outage(self):
        self.assertFalse(sufficient_fresh_coverage(0,1551))
        self.assertFalse(sufficient_fresh_coverage(500,1551))
        self.assertTrue(sufficient_fresh_coverage(1536,1551))

if __name__=="__main__":
    unittest.main()
