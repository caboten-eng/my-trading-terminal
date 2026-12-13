import unittest
import pandas as pd
from jp_shortlist import features, shadow_entries, shadow_stats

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

    def test_shadow_distinguishes_promotions_and_repeated_rows(self):
        ranks=pd.DataFrame({'A':[60,92,96,97,94,96,98], 'B':[60,96,95,96,96,96,96]})
        base=ranks.ge(70)
        base.loc[2,'B']=False  # valid observation, but base condition no longer met
        good=pd.Series([True]*7)
        masks=shadow_entries(base,ranks,good)
        self.assertEqual(masks['fresh']['A'].tolist(),[False]*7)
        self.assertEqual(masks['promoted']['A'].tolist(),[False,False,True,False,False,True,False])
        self.assertEqual(masks['persistent']['A'].tolist(),[False,False,False,True,False,False,True])
        self.assertEqual(masks['fresh']['B'].tolist(),[False,True,False,True,False,False,False])
        count=sum(masks[k].astype(int) for k in ('fresh','promoted','persistent','unknown'))
        pd.testing.assert_frame_equal(count,masks['visible'].astype(int))

    def test_shadow_does_not_invent_entry_after_gap(self):
        ranks=pd.DataFrame({'A':[90,float('nan'),96,96,96,96]})
        good=pd.Series([True,True,True,False,True,True])
        masks=shadow_entries(ranks.ge(70)&good.to_numpy()[:,None],ranks,good)
        self.assertEqual(masks['unknown']['A'].tolist(),[False,False,True,False,True,False])
        self.assertFalse(masks['promoted']['A'].any())
        self.assertTrue(masks['persistent']['A'].iloc[-1])

    def test_persistent_rows_not_counted_as_new_return_signals(self):
        ranks=pd.DataFrame({'A':[90,96,96,96],'B':[90,90,90,90]})
        use=pd.Series([True]*4)
        ex=pd.DataFrame({'A':[0,.02,.8,1.0],'B':[0,.01,.02,.03]})
        stats=shadow_stats(ex,shadow_entries(ranks.ge(70),ranks,use),use)
        self.assertEqual(stats['display_rows']['persistent'],2)
        self.assertEqual(stats['rows']['first_rs95']['signals'],1)
        self.assertEqual(stats['rows']['first_rs95']['excess_pct'],2)
        self.assertEqual(stats['rows']['promoted']['relative_to_same_age_other']['mean_pct'],1)

if __name__=='__main__':unittest.main()
