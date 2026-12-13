import unittest
from datetime import datetime, timezone
from market_breadth import summarize

class TestBroadBreadth(unittest.TestCase):
    def fixture(self):
        now = datetime(2026,12,11,14,30,tzinfo=timezone.utc).timestamp()
        old = datetime(2024,12,11,14,30,tzinfo=timezone.utc).timestamp()
        rows = []
        for i in range(2700):
            e = ("NASDAQ","NYSE","AMEX")[i%3]
            rows.append({"s":f"{e}:T{i}","d":[f"T{i}",50,100,30,e,["common"],True,now,old]})
        return {"data":rows,"totalCount":len(rows)}

    def test_counts_and_filters(self):
        p=self.fixture(); r=p["data"]
        r[0]["d"][1]=95
        r[1]["d"][1]=31.5
        r[2]["d"][7]-=86400
        r[3]["d"][8]=r[3]["d"][7]
        r[4]["d"][6]=False
        r[5]["d"][3]=0
        a=summarize(p,"2026-12-11")
        self.assertEqual((a['high'],a['low'],a['eligible']), (1,1,2696))
        self.assertEqual(a['by_exchange']['NYSE']['low'],1)

    def test_partial_stale_and_duplicate_never_replace(self):
        p=self.fixture(); p['totalCount']+=1
        with self.assertRaisesRegex(ValueError,"incomplete"):summarize(p,"2026-12-11")
        p=self.fixture()
        with self.assertRaisesRegex(ValueError,"stale"):summarize(p,"2026-12-14")
        p['data'][1]=p['data'][0]
        with self.assertRaisesRegex(ValueError,"duplicate"):summarize(p,"2026-12-11")

if __name__=="__main__":unittest.main()
