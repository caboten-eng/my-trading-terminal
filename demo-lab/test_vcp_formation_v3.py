import unittest
from datetime import date,timedelta
from test_vcp_formation_rank import setup
from vcp_formation_rank import assess
from vcp_formation_v3 import assess_v3, assess_dated, jump_dominated, peak_indices, rerank_v3

def bar(o,c): return (o,max(o,c)+1,min(o,c)-1,c,1000)

class V3Tests(unittest.TestCase):
    def test_ordinary_pair_and_no_future(self):
        a=setup()
        out=assess_v3(a)
        self.assertTrue(out.forming)
        self.assertEqual(out.legs,(False,False))
        self.assertAlmostEqual(out.score,assess(a).score,places=4)
        self.assertEqual(assess_v3((a+[bar(100,99)])[:80]),out)

    def test_gap_and_zero_path_on_right_edge(self):
        x=[bar(100,100),bar(101,100),bar(103,100)]
        self.assertTrue(jump_dominated(x,0,2))
        self.assertFalse(jump_dominated(x,0,1))
        self.assertFalse(jump_dominated(x,2,2))
        self.assertFalse(jump_dominated([bar(100,100),bar(102.9,102)],0,1))

    def test_gap_dominance_and_intraday_reversal(self):
        self.assertTrue(jump_dominated([bar(100,100),bar(104,101),bar(101,102)],0,2))
        self.assertFalse(jump_dominated([bar(100,100),bar(104,105),bar(105,115)],0,2))

    def test_gap_downgrades_same_peaks(self):
        x=setup()
        p,q,r=peak_indices(x)
        j=q+6
        _,h,l,c,v=x[j]
        jump_open=x[j-1][3]*1.10
        x[j]=(jump_open,max(h,jump_open),l,c,v)
        self.assertEqual(peak_indices(x),(p,q,r))
        a=assess_v3(x)
        self.assertTrue(assess(x).two_legs)
        self.assertFalse(a.forming)
        self.assertEqual(a.reason,"jump_dominated")
        self.assertAlmostEqual(assess(x).score-a.score,35,places=4)

    def test_early_watch_is_retained(self):
        shelf=[(98,98.4,97.6,98,500 if i>=75 else 1000) for i in range(80)]
        a,b=assess_v3(setup()),assess_v3(shelf)
        self.assertFalse(b.forming)
        self.assertEqual(rerank_v3({"early":(99,b),"formed":(30,a),"missing":(100,None)}),["formed","early","missing"])

    def test_regular_dates_missing_and_unresolved_action(self):
        d=[(date(2026,1,1)+timedelta(days=i)).isoformat() for i in range(80)]
        dated=list(zip(d,setup()))
        self.assertIsNotNone(assess_dated(dated,d))
        self.assertIsNone(assess_dated(dated[:-1],d))
        self.assertIsNone(assess_dated(dated,d,split_dates=[d[-2]]))
        dated[6]=dated[7]
        self.assertIsNone(assess_dated(dated,d))

    def test_price_units(self):
        x=setup()
        y=[tuple(p*10 for p in b[:4])+(b[4],) for b in x]
        self.assertAlmostEqual(assess_v3(x).score,assess_v3(y).score)

if __name__=="__main__": unittest.main()
