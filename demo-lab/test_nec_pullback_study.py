import unittest
from nec_pullback_study import clean, entrants, flags, outcome, ranked, sessions

def bar(day,c,v=100,h=None,l=None,o=None):
    return [str(day),o if o is not None else c,h if h is not None else c+1,l if l is not None else c-1,c,v]

class NECTest(unittest.TestCase):
    def test_shape_and_rel_strength(self):
        x=[bar(i,95 if i<63 else 97) for i in range(84)]
        x[-10:-5]=[bar(i,97.5,100,102,94) for i in range(74,79)]
        x[-5:]=[bar(i,100,89,101,98.5) for i in range(79,84)]
        b=[bar(i,100) for i in range(84)]
        self.assertEqual(flags(x,b)[:3],(True,True,True))
        louder=[r[:] for r in x]
        louder[-5:]=[bar(i,100,91,101,98.5) for i in range(79,84)]
        self.assertEqual(flags(louder,b)[:3],(True,False,True))
        change=[bar(i,100 if i<70 else 107) for i in range(84)]
        self.assertFalse(flags(x,change)[2])

    def test_bad_input(self):
        x=[bar(i,100) for i in range(84)]
        self.assertIsNone(flags(x[:-1],x))
        self.assertIsNone(flags(x[:4]+[None]+x[5:],x))
        self.assertFalse(clean([bar(1,100),bar(2,10)]))

    def test_entries_and_ties(self):
        absent=(False,False,False,0.)
        core=(True,False,False,.2)
        nec=(True,True,True,.3)
        h=[absent]*4+[core,nec]
        self.assertFalse(entrants(h,5,0))
        self.assertTrue(entrants(h,5,2))
        self.assertFalse(entrants([None]+h[1:],5,2))
        self.assertEqual(ranked([("B",.3),("A",.3)],1),["A"])

    def test_endpoint_close_volume_and_stop(self):
        stock=[bar(i,100) for i in range(31)]
        bench=stock[:]
        self.assertEqual(outcome(stock,bench,20)[0],0)
        stock[22]=bar(22,103,150)
        self.assertEqual(outcome(stock,bench,20)[0],1)
        stock[21]=bar(21,98)
        self.assertEqual(outcome(stock,bench,20)[0],0)
        stock[25]=None
        self.assertIsNone(outcome(stock,bench,20))

    def test_session_holidays(self):
        j,u=set(sessions("JP")),set(sessions("US"))
        self.assertNotIn("2026-09-22",j)
        self.assertNotIn("2025-01-09",u)
        self.assertIn("2025-07-03",u) # early close is a session
        self.assertIn("2026-12-18",j&u)

if __name__=="__main__": unittest.main()
