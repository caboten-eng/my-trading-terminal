import pathlib
import tempfile
import unittest
import json
from paper import seed, buy_order
from daily_input_preflight import check

class InputPreflightTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.cache=pathlib.Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        self.d="2026-12-18"
        self.b=seed("US","trend200")
        self.b["last_session"]="2026-12-17"
        self.state={"books":[self.b]}
        self.u={"US":{"benchmark":"ETF","symbols":dict.fromkeys("ABCDE",1)}}
        for s in "ABCDE": self.write(s,[self.d,100,102,99,101,500])
        self.write("ETF",[self.d,100,102,99,101,500])
        self.write("JPY=X",["2026-12-17",161,162,160,161.5,0])
    def write(self,s,row):
        (self.cache/(s+".json")).write_text(json.dumps([row]))
    def run_check(self):
        return check(self.state,self.cache,self.u,"US",self.d)
    def test_pending_invalid_bar_blocks_even_with_80_percent(self):
        self.b["pending"]=[buy_order("A","2026-12-17",100,1,6000)]
        self.write("A",[self.d,100,104,101,103,500])
        r=self.run_check()
        self.assertEqual(r["current_valid"],4)
        self.assertEqual(r["status"],"blocked")
        self.assertIn("Invalid or missing held/pending bar: A",r["errors"])
    def test_nonheld_invalid_can_be_excluded(self):
        self.write("A",[self.d,100,104,101,103,500])
        self.assertEqual(self.run_check()["status"],"structurally_valid")
    def test_benchmark_inconsistency(self):
        self.write("ETF",[self.d,100,102,101,101,500])
        self.assertEqual(self.run_check()["status"],"blocked")
    def test_missing_pending_and_held(self):
        self.b["positions"]={"B":{"qty":1}}
        self.b["pending"]=[buy_order("A","2026-12-17",100,1,6000)]
        (self.cache/"A.json").unlink()
        (self.cache/"B.json").unlink()
        r=self.run_check()
        self.assertEqual(r["status"],"blocked")
        self.assertIn("Current-bar coverage below 80%",r["errors"])
        self.assertIn("Invalid or missing held/pending bar: B",r["errors"])
    def test_missing_strict_prior_fx(self):
        self.write("JPY=X",[self.d,161,162,160,161.5,0])
        self.assertEqual(self.run_check()["status"],"blocked")
    def test_skip_already_processed(self):
        self.b["last_session"]=self.d
        self.assertEqual(self.run_check()["status"],"already_processed")
    def test_no_skipping_sessions(self):
        self.b["last_session"]="2026-12-16"
        self.assertEqual(self.run_check()["status"],"blocked")

if __name__=="__main__":
    unittest.main()
