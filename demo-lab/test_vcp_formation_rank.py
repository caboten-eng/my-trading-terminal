import unittest
from test_vcp_formation import setup as v1_setup

def setup():
    b=v1_setup()
    x=99.3
    b[73]=(x,x+.4,x-.4,x,1000)
    return b
from vcp_formation_rank import assess,rerank

class Rank(unittest.TestCase):
    def test_synthetic_structure_has_higher_score_than_same_tightness_alone(self):
        b=setup()
        # This staged pattern must not be treated as already broken at today's close.
        self.assertIsNotNone(assess(b))
        lo=assess([(98,98.4,97.6,98,500 if i>=75 else 1000) for i in range(80)])
        self.assertFalse(lo.two_legs)
        self.assertFalse(lo.high_quality)
        self.assertGreater(assess(b).score,lo.score)
    def test_preserves_all_and_uses_rs_second(self):
        info=assess(setup())
        p={'B':(80,info),'A':(80,info),'C':(85,info),'U':(95,None)}
        self.assertEqual(rerank(p),['C','A','B','U'])
    def test_break_and_missing_fail_closed(self):
        b=setup()
        b[-1]=(102,103,101,102,1000)
        self.assertIsNone(assess(b))
        b=setup();b[-1]=None
        self.assertIsNone(assess(b))
    def test_causal_prefix_and_unit_scaling(self):
        b=setup()
        self.assertEqual(assess((b+[(100,101,99,100,500)])[:80]),assess(b))
        c=[tuple(x*100 for x in row[:4])+(row[4],) for row in b]
        self.assertAlmostEqual(assess(c).score,assess(b).score)

if __name__=='__main__':unittest.main()
