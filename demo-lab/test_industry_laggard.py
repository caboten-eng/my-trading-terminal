import unittest
from dataclasses import replace
from industry_laggard import Bar, Features, compare, feature, outcome, percentiles, select

def feats(win,los):
    return ({f"W{i}":Features(.02+i*.001,.4+i*.02,.5+i*.03,8e6) for i in range(win)}
          | {f"L{i}":Features(-.04-i*.01,-.1-i*.005,-.2-i*.005,8e6) for i in range(los)})

class Laggard(unittest.TestCase):
    def test_cutoff_uses_leave_one_out_and_controls_never_overlap(self):
        x=feats(8,4)
        r=select(x,x,0,"US")["strong"]
        self.assertEqual(r["laggards"],["L2","L3"])
        self.assertFalse(set(r["laggards"])&set(r["controls"]))
        self.assertNotIn("W0",r["controls"])  # 7/11 would fail the strength floor
        self.assertEqual(select(x,x,0,"US")["neutral"]["laggards"],[])

    def test_missing_names_remain_in_coverage_and_neutral_is_separate(self):
        x=feats(6,6)
        self.assertTrue(select(x,x,0,"US")["neutral"]["laggards"])
        roster=list(x)+[f"missing{i}" for i in range(4)]
        self.assertEqual(select(roster,x,0,"US"),{"strong":None,"neutral":None})

    def test_turnover_filters_trades_not_peer_breadth(self):
        x=feats(8,4);x["L3"]=replace(x["L3"],prior_turnover=1e6)
        self.assertEqual(select(x,x,0,"US")["strong"]["laggards"],["L2"])

    def test_liquidity_uses_prior_twenty_only_and_unknown_gap_blocks_long_features(self):
        days=list(range(71))
        bars={i:Bar(100+i,100+i,8e6) for i in days}
        f=feature(bars,days,70)
        bars[70]=replace(bars[70],turnover=100)
        self.assertEqual(feature(bars,days,70),f)
        bars.pop(31)
        self.assertIsNone(feature(bars,days,70).ret63)
        self.assertIsNotNone(feature(bars,days,70).ret21)

    def test_midrank_does_not_sort_ties_into_signal(self):
        self.assertEqual(percentiles({"a":2,"b":1,"c":1,"d":3}),{"a":.625,"b":.25,"c":.25,"d":.875})

    def test_next_open_through_exact_horizon_cost_and_holdout(self):
        days=list(range(35))
        bars={i:Bar(100,105,8e6) for i in days}
        bars[2]=Bar(102,105,8e6);bars[6]=Bar(110,113,8e6);bars[7]=Bar(1,9000,8e6)
        r,e=outcome(bars,days,1,5,10,30)
        self.assertIsNone(e)
        self.assertAlmostEqual(r,113*.999/(102*1.001)-1)
        self.assertEqual(outcome(bars,days,1,5,10,6),(None,"holdout_boundary"))
        self.assertEqual(outcome(bars,days,30,5,10,33),(None,"not_matured"))
        bars.pop(3)
        self.assertEqual(outcome(bars,days,1,5,10,30),(None,"missing_or_invalid_holding_bar"))

    def test_empty_group_retains_counts_and_never_reports_a_comparison(self):
        days=list(range(21))
        bars={i:Bar(100,105,8e6) for i in days}
        c={"laggards":["X","MISSING"],"controls":["Y"],"momentum":[],"equal_weight":["X","Y"]}
        d=compare(c,{"X":bars,"Y":bars},bars,days,0,5,10,18)
        self.assertEqual(d["groups"]["laggards"]["selected"],2)
        self.assertEqual(d["groups"]["laggards"]["usable"],1)
        self.assertEqual(d["groups"]["laggards"]["missing"],{"missing_or_invalid_holding_bar":1})
        self.assertAlmostEqual(d["laggard_minus"]["controls"],0)
        self.assertIsNone(d["laggard_minus"]["momentum"])

if __name__=="__main__":unittest.main()
