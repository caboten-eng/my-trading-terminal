from datetime import date, datetime, timedelta
import unittest
from industry_inputs import Filing
from industry_laggard import Bar
from industry_replay import replay_series


class ReplayTest(unittest.TestCase):
    def setUp(self):
        origin = date(2026, 1, 5)
        self.days = [origin + timedelta(days=i) for i in range(75)
                     if (origin + timedelta(days=i)).weekday() < 5]
        self.bench = {d: Bar(100, 100, 10e6) for d in self.days}
        self.prices = {str(i): {d: Bar(100, 100, 10e6) for d in self.days}
                       for i in range(13)}
        self.d = self.days[25]
        self.m = tuple((str(i), 1) for i in range(13))
        self.filing = Filing("fund", self.days[0], self.days[0],
                             datetime.combine(self.d, datetime.min.time()),
                             self.d, "source", "hash", self.m, {})

    def run_case(self, **overrides):
        args = dict(filings=[self.filing], series="fund", market="US",
                    sessions=self.days, price_by_id=self.prices, benchmark=self.bench,
                    first_signal=self.d, holdout_start=self.days[32])
        return replay_series(**(args | overrides))

    def test_next_session_and_unresolved_kept(self):
        self.prices.pop("1")
        self.prices.pop("2")
        a, b = self.run_case()[:2]
        self.assertEqual(a["status"], "no_eligible_roster")
        self.assertEqual((b["roster"], b["known"], b["status"]), (13, 11, "evaluated"))
        self.prices.pop("3")
        self.assertEqual(self.run_case()[1]["status"], "insufficient_peers")

    def test_missing_prior_benchmark_is_not_zero_return(self):
        self.bench.pop(self.d)
        self.assertEqual(self.run_case()[1]["status"], "missing_benchmark_signal_bar")

    def test_development_windows_do_not_cross_holdout(self):
        d = self.days[30]
        for key, bars in self.prices.items():
            bars[d] = Bar(100, 103 if int(key) > 2 else 98, 10e6)
        day = self.run_case()[5]
        self.assertEqual(day["split"], "development")
        self.assertEqual(day["buckets"]["strong"][0]["groups"]["laggards"]["missing"],
                         {"holdout_boundary": 3})

    def test_reject_unsorted_calendar(self):
        with self.assertRaises(ValueError):
            self.run_case(sessions=self.days[::-1])


if __name__ == "__main__":
    unittest.main()
