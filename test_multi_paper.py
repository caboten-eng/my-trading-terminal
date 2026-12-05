#!/usr/bin/env python3
"""No-network unit tests of independent strategies and 52-week signal timing."""
import unittest
import pandas as pd
from multi_paper import choose_candidates, build_comparison
from paper_trade import new_state, apply_day


class MultiStrategyTests(unittest.TestCase):
    def test_vcp_existing_screen_pass_only(self):
        dates=pd.bdate_range("2025-01-01",periods=260)
        df=pd.DataFrame({"High":[110.0]*260,"Close":[100.0]*260},index=dates)
        day=dates[-1].strftime("%Y-%m-%d")
        data=[{"Ticker":"VCP","BAR_DATE":day,"SETUP_PASS":True},
              {"Ticker":"OTHER","BAR_DATE":day,"SETUP_PASS":False},
              {"Ticker":"OLD","BAR_DATE":"2020-01-02","SETUP_PASS":True}]
        result=choose_candidates(data,{"VCP":df,"OTHER":df},day)
        self.assertEqual(result["vcp"],["VCP"])
        self.assertEqual(result["high52"],[])

    def test_52week_uses_previous_252_days_only(self):
        dates=pd.bdate_range("2025-01-01",periods=260)
        highs=[110.0]*260
        closes=[105.0]*260
        highs[-1]=115.0
        closes[-1]=112.0
        frame=pd.DataFrame({"High":highs,"Close":closes},index=dates)
        day=dates[-1].strftime("%Y-%m-%d")
        stocks=[{"Ticker":"BREAK","BAR_DATE":day,"SETUP_PASS":False}]
        self.assertEqual(choose_candidates(stocks,{"BREAK":frame},day)["high52"],["BREAK"])
        # Today's high must not be included in the reference 52-week high.
        closes[-1]=109.0
        frame["Close"]=closes
        self.assertEqual(choose_candidates(stocks,{"BREAK":frame},day)["high52"],[])

    def test_independent_portfolios_and_comparison(self):
        day="2026-12-04";prev="2026-12-03"
        states={k:new_state() for k in ("ma200","vcp","high52")}
        apply_day(states["ma200"],day,prev,{},["MSFT"])
        apply_day(states["vcp"],day,prev,{},["RCL"])
        apply_day(states["high52"],day,prev,{},[])
        rows=build_comparison(states["ma200"],{"vcp":states["vcp"],"high52":states["high52"]},day)["rows"]
        self.assertEqual([r["id"] for r in rows],["ma200","vcp","high52"])
        self.assertEqual([r["pending"] for r in rows],[1,1,0])
        self.assertEqual([r["initial_usd"] for r in rows],[100000.0]*3)


if __name__=="__main__":
    unittest.main()
