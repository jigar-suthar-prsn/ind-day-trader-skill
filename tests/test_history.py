import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "dashboard"))
import history


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.trader = self.tmp.name
        os.makedirs(os.path.join(self.trader, "state"), exist_ok=True)
        with open(os.path.join(self.trader, "watchlist.json"), "w") as fh:
            json.dump({"mode": "orb", "hits": [{"symbol": "TCS.NS"}]}, fh)
        with open(os.path.join(self.trader, "plan.json"), "w") as fh:
            json.dump({"symbol": "TCS.NS", "date": "2026-12-15", "entry_time": "10:15 AM"}, fh)
        with open(os.path.join(self.trader, "state", "paper_pnl.json"), "w") as fh:
            json.dump({"trades": [
                {"date": "2026-12-14", "symbol": "INFY.NS", "pnl": 150.0},
                {"date": "2026-12-15", "symbol": "TCS.NS", "pnl": 200.0},
            ]}, fh)
        with open(os.path.join(self.trader, "state", "runs.json"), "w") as fh:
            json.dump({"runs": [
                {"job": "orb", "started_at": "2026-12-15 10:15:00 IST", "status": "ok"},
                {"job": "daily", "started_at": "2026-12-14 08:45:00 IST", "status": "ok"},
            ]}, fh)

    def tearDown(self):
        self.tmp.cleanup()

    def test_snapshot_and_load_day_data(self):
        day_dir = history.snapshot_day(self.trader, "2026-12-15")
        self.assertTrue(os.path.exists(os.path.join(day_dir, "watchlist.json")))
        self.assertTrue(os.path.exists(os.path.join(day_dir, "plans.json")))
        self.assertTrue(os.path.exists(os.path.join(day_dir, "runs.json")))

        days = history.list_days(self.trader)
        self.assertIn("2026-12-15", days)
        self.assertIn("2026-12-14", days)

        d15 = history.load_day_data(self.trader, "2026-12-15")
        self.assertEqual(d15["watchlist"]["hits"][0]["symbol"], "TCS.NS")
        self.assertEqual(d15["paper_pnl_day"]["realized_pnl"], 200.0)
        self.assertEqual(len(d15["runs"]), 1)

        d14 = history.load_day_data(self.trader, "2026-12-14")
        self.assertEqual(d14["paper_pnl_day"]["realized_pnl"], 150.0)
        self.assertEqual(len(d14["runs"]), 1)


if __name__ == "__main__":
    unittest.main()
