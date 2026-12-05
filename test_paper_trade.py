#!/usr/bin/env python3
"""Deterministic paper-trade accounting tests; no remote market requests."""
import unittest

from paper_trade import apply_day, new_state


class PaperTradeTests(unittest.TestCase):
    def test_next_day_fill_and_stop(self):
        s = new_state()
        self.assertTrue(apply_day(s, "2026-12-02", "2026-12-01", {}, ["MSFT"]))
        self.assertEqual(len(s["positions"]), 0)
        self.assertEqual(len(s["pending"]), 1)
        bars = {"MSFT": {"Open": 100, "Low": 98, "Close": 101}}
        self.assertTrue(apply_day(s, "2026-12-03", "2026-12-02", bars, []))
        self.assertEqual(s["positions"]["MSFT"]["shares"], 99)
        self.assertEqual(s["history"][-1]["positions"], 1)
        # On next day, downside gap triggers sale at open, not idealized stop.
        bars2 = {"MSFT": {"Open": 91, "Low": 88, "Close": 90}}
        apply_day(s, "2026-12-04", "2026-12-03", bars2, [])
        self.assertEqual(s["positions"], {})
        self.assertEqual(s["trades"][-1]["reason"], "stop_gap")
        self.assertEqual(s["trades"][-1]["price"], 91)
        self.assertEqual(len(s["events"]), 2)

    def test_entry_day_stop(self):
        s = new_state()
        apply_day(s, "2026-12-02", "2026-12-01", {}, ["AAPL"])
        apply_day(s, "2026-12-03", "2026-12-02",
                  {"AAPL": {"Open": 100, "Low": 92, "Close": 99}}, [])
        self.assertEqual(s["positions"], {})
        self.assertEqual(s["trades"][-1]["reason"], "entry_day_stop")
        self.assertAlmostEqual(s["trades"][-1]["price"], 93)

    def test_repeat_is_idempotent_and_skipped_day_fails(self):
        s = new_state()
        apply_day(s, "2026-12-02", "2026-12-01", {}, [])
        self.assertFalse(apply_day(s, "2026-12-02", "2026-12-01", {}, []))
        with self.assertRaisesRegex(RuntimeError, "Skipped"):
            apply_day(s, "2026-12-04", "2026-12-03", {}, [])

    def test_missing_open_bar_must_fail(self):
        s = new_state()
        apply_day(s, "2026-12-02", "2026-12-01", {}, ["NVDA"])
        with self.assertRaisesRegex(RuntimeError, "Missing daily OHLC"):
            apply_day(s, "2026-12-03", "2026-12-02", {}, [])


if __name__ == "__main__":
    unittest.main()
