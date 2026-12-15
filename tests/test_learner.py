import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "dashboard"))
import learner


class LearnerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.trader = self.tmp.name
        os.makedirs(os.path.join(self.trader, "state"), exist_ok=True)
        with open(os.path.join(self.trader, "config.json"), "w") as fh:
            json.dump({"budget": 100000, "max_loss_per_trade_usd": 500}, fh)

    def tearDown(self):
        self.tmp.cleanup()

    def _write_trades(self, trades):
        with open(os.path.join(self.trader, "state", "paper_pnl.json"), "w") as fh:
            json.dump({"trades": trades}, fh)

    def test_cooldown_and_drawdown_throttle(self):
        self._write_trades([
            {"date": "2026-12-14", "symbol": "TCS.NS", "pnl": -300},
            {"date": "2026-12-15", "symbol": "TCS.NS", "pnl": -250},
            {"date": "2026-12-15", "symbol": "INFY.NS", "pnl": 400},
        ])
        doc = learner.evaluate_learning(self.trader, today="2026-12-15")
        self.assertEqual(doc["cooldown_symbols"], ["TCS.NS"])
        self.assertEqual(doc["global_loss_streak"], 0)
        self.assertEqual(doc["risk_multiplier"], 1.0)

        hits = [{"symbol": "TCS.NS"}, {"symbol": "RELIANCE.NS"}, {"symbol": "INFY.NS"}]
        ranked = [h["symbol"] for h in learner.rank_hits(hits, doc, today="2026-12-15")]
        self.assertEqual(ranked, ["INFY.NS", "RELIANCE.NS"])

    def test_two_global_losses_throttle_and_effective_config(self):
        self._write_trades([
            {"date": "2026-12-15", "symbol": "A.NS", "pnl": -200},
            {"date": "2026-12-15", "symbol": "B.NS", "pnl": -200},
        ])
        doc = learner.evaluate_learning(self.trader, today="2026-12-15")
        self.assertEqual(doc["risk_multiplier"], 0.5)
        eff_path = learner.effective_config_path(self.trader, doc)
        with open(eff_path) as fh:
            self.assertEqual(json.load(fh)["max_loss_per_trade_usd"], 250.0)


if __name__ == "__main__":
    unittest.main()
