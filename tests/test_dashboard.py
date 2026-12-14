import importlib.util
import json
import os
import shutil
import tempfile
import threading
import unittest
import urllib.request

from _load import ROOT

spec = importlib.util.spec_from_file_location("dashboard_server", os.path.join(ROOT, "dashboard", "server.py"))
srv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(srv)

pspec = importlib.util.spec_from_file_location("dashboard_paper", os.path.join(ROOT, "dashboard", "paper.py"))
paper = importlib.util.module_from_spec(pspec)
pspec.loader.exec_module(paper)


class Dashboard(unittest.TestCase):
    def test_collect_state_reads_local_config(self):
        st = srv.collect_state()
        self.assertIn("market", st)
        self.assertIn("trial", st)
        self.assertEqual(st["config"]["budget"], 100000)
        self.assertEqual(st["config"]["max_loss_per_trade_usd"], 1000)
        self.assertEqual(st["config"]["flat_by"], "15:15")
        self.assertEqual(st["trial"]["days"], 30)

    def test_http_api_state_and_html(self):
        server = srv.http.server.ThreadingHTTPServer(("127.0.0.1", 0), srv.Handler)
        port = server.server_address[1]
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            with urllib.request.urlopen("http://127.0.0.1:%d/" % port, timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                self.assertIn("NSE Day Trader Desk", resp.read().decode("utf-8"))
            with urllib.request.urlopen("http://127.0.0.1:%d/api/state" % port, timeout=5) as resp:
                self.assertEqual(resp.status, 200)
                data = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(data["config"]["budget"], 100000)
        finally:
            server.shutdown()
            server.server_close()

    def test_paper_enter_and_monitor_exit_lifecycle(self):
        d = tempfile.mkdtemp()
        try:
            os.makedirs(os.path.join(d, "state"), exist_ok=True)
            with open(os.path.join(d, "config.json"), "w") as fh:
                json.dump({"budget": 100000, "flat_by": "15:15", "paper": True}, fh)
            with open(os.path.join(d, "portfolio.json"), "w") as fh:
                json.dump({"cash": 100000, "positions": []}, fh)
            with open(os.path.join(d, "plan.json"), "w") as fh:
                json.dump({"symbol": "RELIANCE.NS", "entry": 1000.0, "stop": 990.0, "target": 1020.0, "flat_by": "15:15"}, fh)
            with open(os.path.join(d, "orders.json"), "w") as fh:
                json.dump({"orders": [{"symbol": "RELIANCE.NS", "side": "buy", "qty": "10",
                                       "plan": {"entry": 1000.0}}]}, fh)
            with open(os.path.join(d, "state", "risk.json"), "w") as fh:
                json.dump({"results": [{"index": 1, "verdict": "PASS", "kind": "entry"}]}, fh)

            entered = paper.enter_mock_trades(trader_dir=d, now_text="2026-12-14 09:45")
            self.assertEqual(len(entered), 1)
            self.assertEqual((entered[0]["symbol"], entered[0]["qty"], entered[0]["price"]), ("RELIANCE.NS", 10.0, 1000.0))

            # Price inside range before 15:15 -> stays open
            self.assertEqual(paper.monitor_mock_exits(trader_dir=d, now_text="2026-12-14 11:00",
                                                      quotes={"RELIANCE.NS": {"price": 1005.0}}), [])

            # Target hit -> mock sell + P&L recorded
            exited = paper.monitor_mock_exits(trader_dir=d, now_text="2026-12-14 11:30",
                                              quotes={"RELIANCE.NS": {"price": 1021.0}})
            self.assertEqual(len(exited), 1)
            self.assertEqual(exited[0]["pnl"], 210.0)
            self.assertIn("target", exited[0]["reason"])
            with open(os.path.join(d, "state", "paper_pnl.json")) as fh:
                pnl = json.load(fh)
            self.assertEqual((pnl["realized_pnl"], pnl["wins"], pnl["losses"]), (210.0, 1, 0))
        finally:
            shutil.rmtree(d)

    def test_paper_refuses_non_paper_config(self):
        d = tempfile.mkdtemp()
        try:
            with open(os.path.join(d, "config.json"), "w") as fh:
                json.dump({"budget": 100000, "paper": False}, fh)
            with self.assertRaises(RuntimeError):
                paper.enter_mock_trades(trader_dir=d)
        finally:
            shutil.rmtree(d)


if __name__ == "__main__":
    unittest.main()
