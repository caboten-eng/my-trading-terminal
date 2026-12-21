import datetime as dt
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from vcp_formation_forward import capture, rank_day, window

def utc(s):
    return dt.datetime.fromisoformat(s+"+00:00")

class ForwardTests(TestCase):
    def test_japan_open_boundary(self):
        self.assertEqual(window("JP","2026-12-21",utc("2026-12-21T07:00")),utc("2026-12-22T00:00"))
        for stamp in ("2026-12-21T06:59","2026-12-22T00:00","2026-12-22T01:00"):
            with self.assertRaisesRegex(ValueError,"Outside"):
                window("JP","2026-12-21",utc(stamp))

    def test_early_close_holiday_weekend(self):
        self.assertEqual(window("US","2026-12-24",utc("2026-12-24T18:30")),utc("2026-12-28T14:30"))
        with self.assertRaisesRegex(ValueError,"No current"):
            window("US","2026-12-25",utc("2026-12-25T19:00"))
        with self.assertRaisesRegex(ValueError,"Outside"):
            window("US","2026-12-24",utc("2026-12-24T18:29"))

    def test_prestart_and_missing_timezone_rejected(self):
        for day, now in (("2026-12-18",utc("2026-12-18T07:00")),("2026-12-21",dt.datetime(2026,12,21,7))):
            with self.assertRaises(ValueError):
                window("JP",day,now)

    def test_coverage_and_true_no_candidate_date(self):
        grid = [(dt.date(2025,1,1)+dt.timedelta(days=i)).isoformat() for i in range(253)]
        universe = {str(i):[(100,101,99,100,100)]*253 for i in range(48)}
        self.assertEqual(rank_day(grid,universe,{})["rs_top"],[])
        universe.pop("0")
        with self.assertRaisesRegex(ValueError,"47/60"):
            rank_day(grid,universe,{})

    def test_capture_cannot_overwrite_durable_snapshot(self):
        with TemporaryDirectory() as dirname:
            p = Path(dirname)
            out = p/"frozen.json"
            out.write_text("first")
            grid = ["2026-12-11","2026-12-21"]
            with patch("vcp_formation_forward.exchange_grid",return_value=grid[:1]), \
                 patch("vcp_formation_forward.read_rows",return_value=([(100,101,99,100,100)]*2,"hash",0)), \
                 patch("vcp_formation_forward.rank_day",return_value={}):
                with self.assertRaises(FileExistsError):
                    capture(p,"JP",grid[-1],utc("2026-12-21T07:00"),out)
            self.assertEqual(out.read_text(),"first")
