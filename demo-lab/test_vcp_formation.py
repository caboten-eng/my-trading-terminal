import unittest
from vcp_formation import evaluate, outcome

def setup():
    knots=((0,96),(15,92),(32,94),(44,100),(52,84),(61,99),(67,92),(73,100),(76,97),(79,98))
    c=[0]*80
    for (a,p),(b,q) in zip(knots,knots[1:]):
        for x in range(a,b+1): c[x]=p+(q-p)*(x-a)/(b-a)
    return [(x,x+.4,x-.4,x,500 if i>=75 else 1000) for i,x in enumerate(c)]

class Formation(unittest.TestCase):
    def test_ordered_shallower_pullbacks_ready(self):
        s=evaluate(setup())
        self.assertEqual(s.stage,'READY')
        self.assertAlmostEqual(s.pivot,100.4)
        self.assertGreater(s.depths_pct[0],s.depths_pct[1])
    def test_cannot_see_unconfirmed_peak(self):
        # A peak one bar from the right edge cannot complete an additional leg.
        b=[setup()[0]]*6+setup()[:74]
        self.assertNotIn(evaluate(b).stage,('FORMING','READY'))
    def test_prebreak_excludes_already_broke(self):
        b=setup()
        b[-2]=(102,103,101,102,1300)
        s=evaluate(b)
        self.assertEqual((s.stage,s.reason),('NONE','already_broke'))
    def test_deeper_right_edge_is_invalidated(self):
        b=setup(); b[-1]=(98,99,90,98,500)
        self.assertEqual(evaluate(b).reason,'last_low_failed')
    def test_volume_decay_alone_without_shape_is_not_vcp(self):
        b=[(100,101,99,100,1000 if i<75 else 400) for i in range(80)]
        self.assertEqual(evaluate(b).stage,'NONE')
    def test_missing_and_scale_break(self):
        for bar in (None,(98,99,97,98,0),(9.8,9.9,9.7,9.8,500),(98,97,96,98,500)):
            b=setup(); b[-4]=bar
            self.assertEqual(evaluate(b).stage,'UNAVAILABLE')
    def test_price_rescaling_and_prefix(self):
        b=setup(); s=evaluate(b)
        p=evaluate([tuple(x*10 for x in t[:4])+(t[4],) for t in b])
        self.assertEqual(s.stage,p.stage)
        self.assertAlmostEqual(s.distance_pct,p.distance_pct)
        self.assertEqual(evaluate((b+[(120,121,119,120,2000)])[:80]),s)
    def test_stop_first_and_unknown_hole(self):
        flat=(100,101,99,100,1000); down=(92,93,91,92,1000); up=(110,111,109,110,1800)
        self.assertIs(outcome([flat]*14+[up],105,95,[1000]*20),True)
        self.assertIs(outcome([down,up]+[flat]*13,105,95,[1000]*20),False)
        self.assertIsNone(outcome([None,up]+[flat]*13,105,95,[1000]*20))
    def test_no_lookahead_at_success(self):
        self.assertIs(outcome([(110,111,109,110,1800)]+[None]*14,105,95,[1000]*20),True)

if __name__=='__main__': unittest.main()
