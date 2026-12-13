import unittest
import pandas as pd
from jp_shortlist import features

def fixture():
    c=pd.Series([80+i*.09 for i in range(253)])
    return pd.DataFrame(dict(Open=c,High=c+1,Low=c-1,Close=c,Volume=1000.))

class JPShortlist(unittest.TestCase):
    def test_rs_uses_63_session_segments(self):
        f=fixture()
        score,flag=features(f)
        p=[f.Close.iloc[-1-i] for i in (0,63,126,189,252)]
        expected=sum(w*(p[i]/p[i+1]-1) for i,w in enumerate((.4,.2,.2,.2)))
        self.assertAlmostEqual(score.iloc[-1],expected)
        self.assertTrue(score.iloc[:-1].isna().all())

    def test_signal_not_altered_by_forward_bars(self):
        f=fixture(); a,b=features(f)
        f.loc[len(f)]=[110,180,105,175,1_000_000]
        x,y=features(f)
        self.assertEqual(x.iloc[-2],a.iloc[-1])
        self.assertEqual(y.iloc[-2],b.iloc[-1])

    def test_missing_session_excluded(self):
        f=fixture(); f.loc[50]=float('nan')
        a,b=features(f)
        self.assertTrue(a.isna().all())
        self.assertFalse(b.any())

if __name__=='__main__':unittest.main()
