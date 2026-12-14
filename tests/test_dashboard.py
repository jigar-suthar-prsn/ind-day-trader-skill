import importlib.util
import json
import os
import threading
import unittest
import urllib.request

from _load import ROOT

spec = importlib.util.spec_from_file_location("dashboard_server", os.path.join(ROOT, "dashboard", "server.py"))
srv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(srv)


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


if __name__ == "__main__":
    unittest.main()
