import unittest
import pandas as pd
from extended_hours import session, measure, merge_history, parse_holdings

def t(s):
    return pd.Timestamp(s,tz="America/New_York")

class ExtendedHoursTests(unittest.TestCase):
    def test_weekend(self):
        self.assertIsNone(session(t("2026-12-06 10:00")))
    def test_before_pre(self):
        self.assertIsNone(session(t("2026-12-07 03:59")))
    def test_regular(self):
        self.assertIsNone(session(t("2026-12-07 12:00")))
    def test_pre_previous_close(self):
        b=session(t("2026-12-07 08:00"))
        self.assertEqual(b[0],"pre")
        self.assertEqual(b[4],t("2026-12-04 16:00"))
    def test_after(self):
        b=session(t("2026-12-07 18:00"))
        self.assertEqual(b[0],"after")
        self.assertEqual(b[3],t("2026-12-07 09:30"))
    def test_short_day(self):
        b=session(t("2026-11-27 14:00"))
        self.assertEqual(b[1],t("2026-11-27 13:00"))
    def test_summer(self):
        b=session(t("2026-07-06 08:00"))
        self.assertEqual(b[1].tz_convert("UTC").hour,8)
    def test_gain_and_incomplete_bar(self):
        b=session(t("2026-12-07 08:02"))
        frame=pd.DataFrame({"Close":[100,106,120]},index=[t("2026-12-04 15:55"),t("2026-12-07 07:55"),t("2026-12-07 08:00")])
        self.assertEqual(measure(frame,b)["change_pct"],6)
    def test_missing_reference(self):
        b=session(t("2026-12-07 08:00"))
        frame=pd.DataFrame({"Close":[100,106]},index=[t("2026-12-04 15:45"),t("2026-12-07 07:55")])
        self.assertIsNone(measure(frame,b))

    def test_peak_retained_after_reversal(self):
        b=session(t("2026-12-07 08:02"))
        frame=pd.DataFrame({"Close":[100,115,102]},index=[t("2026-12-04 15:55"),t("2026-12-07 07:50"),t("2026-12-07 07:55")])
        r=measure(frame,b)
        self.assertEqual(r["peak_pct"],15)
        self.assertEqual(r["change_pct"],2)
        start=b[1].isoformat()
        rows=merge_history([], [dict(r,ticker="TEST")],start)
        self.assertEqual(len(rows),1)
        self.assertEqual(len(merge_history(rows,[],start)),1)
        self.assertEqual(len(merge_history(rows,[dict(r,ticker="TEST")],start)),1)

    def test_holdings_parser(self):
        sample = 'Fund date,2026-12-04\n\nTicker,Name,Asset Class\nBRK.B,Berkshire,Equity\nUSD,Cash,Cash\n'
        self.assertEqual(parse_holdings(sample),{"BRK-B":"Berkshire"})
    def test_extended_volume(self):
        b=session(t("2026-12-07 08:02"))
        frame=pd.DataFrame({"Close":[100,105,106,120],"Volume":[10000,100,200,300]},index=[t("2026-12-04 15:55"),t("2026-12-07 07:50"),t("2026-12-07 07:55"),t("2026-12-07 08:00")])
        self.assertEqual(measure(frame,b)["extended_volume"],300)

if __name__=="__main__":
    unittest.main()
