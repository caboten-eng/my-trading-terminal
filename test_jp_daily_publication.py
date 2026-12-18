"""Exercise the production screener entry point with deterministic feed fixtures."""
import ast
from contextlib import redirect_stdout
from datetime import date
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd
import daily_bar_quality

ROOT = Path(__file__).resolve().parent
DAY = date(2026,12,17)
CODES = ("1111","2222","3333")


def fixture(code):
    idx = pd.date_range("2025-01-01", "2026-12-17", freq="B")
    price = pd.Series(np.linspace(1000, 1200 + int(code)/100, len(idx)), index=idx)
    return pd.DataFrame({"Open":price, "High":price*1.01, "Low":price*.99,
                         "Close":price, "Volume":10000})


class Publication(unittest.TestCase):
    def run_script(self, outage):
        # Replace only the external JPX roster acquisition. All actual screener
        # functions, data filtering, ranking and JSON/CSV writing execute.
        src = ROOT/"screener_jp.py"
        tree = ast.parse(src.read_text())
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name == "get_prime_tickers":
                node.body = ast.parse("return "+repr({x:x for x in CODES})).body
        ast.fix_missing_locations(tree)
        fake = types.ModuleType("yfinance")
        def download(ticker, **kwargs):
            f = fixture(ticker.removesuffix(".T"))
            if outage:
                f.loc[f.index[-1], :] = np.nan
            return f
        fake.download = download
        fake.Ticker = lambda _: types.SimpleNamespace(fast_info={"market_cap":123456789})
        previous = {"sentinel":"old_output"}
        with tempfile.TemporaryDirectory() as temp:
            cwd = os.getcwd()
            try:
                os.chdir(temp)
                Path("results").mkdir()
                Path("results/screening_jp.json").write_text(json.dumps(previous))
                with patch.dict(sys.modules, {"yfinance":fake}), patch.object(
                    daily_bar_quality,"expected_jp_weekday",return_value=DAY
                ), redirect_stdout(io.StringIO()):
                    if outage:
                        with self.assertRaisesRegex(RuntimeError,"分析可能数不足"):
                            exec(compile(tree,str(src),"exec"),{"__name__":"__main__"})
                        self.assertEqual(json.loads(Path("results/screening_jp.json").read_text()),previous)
                        self.assertFalse(Path("results/screening_jp.csv").exists())
                        return
                    exec(compile(tree,str(src),"exec"),{"__name__":"__main__"})
                data=json.loads(Path("results/screening_jp.json").read_text())
                self.assertEqual(data["bar_date"],str(DAY))
                self.assertEqual(data["total"],len(CODES))
                self.assertEqual(data["fresh_ohlcv_count"],len(CODES))
                for item in data["stocks"]:
                    self.assertEqual(item["BAR_DATE"],str(DAY))
                    self.assertEqual(item["Chart"][-1]["date"],str(DAY))
                    self.assertEqual(item["Price"],round(fixture(item["Ticker"]).Close.iloc[-1],2))
                self.assertTrue(Path("results/screening_jp.csv").exists())
            finally:
                os.chdir(cwd)

    def test_fresh_publish(self):
        self.run_script(False)

    def test_outage_preserves_previous_files(self):
        self.run_script(True)

if __name__=="__main__":
    unittest.main()
