import unittest
import pandas as pd
import pandas_market_calendars as mcal
from intraday_volume import measure,STEP
class TestVolume(unittest.TestCase):
    def test_regular_only_and_acceleration(self):
        s=mcal.get_calendar("NYSE").schedule(start_date="2026-09-01",end_date="2026-11-20").tail(51)
        frames=[]
        for i,(_,r) in enumerate(s.iterrows()):
            idx=pd.date_range(r.market_open,r.market_close-STEP,freq=STEP)
            f=pd.DataFrame({"Close":100.,"Volume":100.},index=idx)
            if i==len(s)-1:
                f.iloc[:6,0]=104
                f.iloc[:3,1]=100
                f.iloc[3:6,1]=300
            frames.append(f)
            frames.append(pd.DataFrame({"Close":[999.],"Volume":[999999.]},index=[r.market_open-STEP]))
        f=pd.concat(frames)
        end=s.iloc[-1].market_open+6*STEP
        x=measure(f,s,end)
        self.assertEqual(x["relative_pct"],100)
        self.assertEqual(x["accel_pp"],100)
        self.assertEqual(x["change_pct"],4)
        self.assertEqual(x["history_days"],50)
        self.assertIsNone(measure(f.drop(s.iloc[-1].market_open),s,end))
if __name__=="__main__":unittest.main()
