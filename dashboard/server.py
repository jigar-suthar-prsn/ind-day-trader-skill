#!/usr/bin/env python3
"""Local JSON API & Web UI server for Indian Day Trader skills.

Serves the responsive dashboard at / and mobile-ready JSON endpoints under /api/*.
Reads local state from trader/ (gitignored) without modifying any skill scripts.
"""

import argparse
import datetime
import http.server
import importlib.util
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DASH_DIR = os.path.dirname(os.path.abspath(__file__))
TRADER_DIR = os.path.join(ROOT, "trader")
IST_OFFSET = datetime.timedelta(hours=5, minutes=30)


def _load_alerts_mod():
    spec = importlib.util.spec_from_file_location("trader_alerts", os.path.join(ROOT, "trader-alerts", "alerts.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _read_json(rel_path):
    path = os.path.join(TRADER_DIR, rel_path)
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def _write_json(rel_path, doc):
    path = os.path.join(TRADER_DIR, rel_path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=2)


def _trial_progress(cfg, now_ist):
    trial = (cfg or {}).get("mock_trial") or {}
    start_s = trial.get("start_date") or now_ist.date().isoformat()
    days = int(trial.get("days") or 30)
    try:
        start = datetime.date.fromisoformat(start_s)
    except ValueError:
        start = now_ist.date()
    end = start + datetime.timedelta(days=days)
    elapsed = max(1, min(days, (now_ist.date() - start).days + 1))
    return {"start_date": start.isoformat(), "end_date": end.isoformat(), "days": days,
            "current_day": elapsed, "currency": trial.get("currency") or "INR"}


def _tail_log(rel_path, lines=120):
    path = os.path.join(TRADER_DIR, rel_path)
    if not os.path.exists(path):
        return ""
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return "".join(fh.readlines()[-lines:])
    except OSError:
        return ""


def _launchd_services():
    services = {}
    try:
        out = subprocess.check_output(["launchctl", "list"], text=True, timeout=3)
        for line in out.splitlines():
            parts = line.split("\t")
            if len(parts) == 3 and parts[2].startswith("com.inddaytrader."):
                services[parts[2]] = {"pid": None if parts[0] == "-" else parts[0], "exit_code": parts[1]}
    except (OSError, subprocess.SubprocessError):
        pass
    return [
        {"label": lbl, "active": lbl in services,
         "pid": (services.get(lbl) or {}).get("pid"),
         "exit_code": (services.get(lbl) or {}).get("exit_code")}
        for lbl in ("com.inddaytrader.runner", "com.inddaytrader.dashboard")
    ]


def collect_state():
    """Aggregate all trader/ JSON artifacts and NSE clock into one API payload."""
    alerts_mod = _load_alerts_mod()
    now_utc = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0, tzinfo=None)
    now_ist = now_utc + IST_OFFSET
    cfg = _read_json("config.json")
    runs_doc = _read_json(os.path.join("state", "runs.json")) or {}
    return {
        "generated_at_ist": now_ist.strftime("%Y-%m-%d %H:%M:%S IST"),
        "market": alerts_mod.market_status(now_utc),
        "trial": _trial_progress(cfg, now_ist),
        "config": cfg,
        "portfolio": _read_json("portfolio.json"),
        "watchlist": _read_json("watchlist.json"),
        "entry": _read_json("entry.json"),
        "plan": _read_json("plan.json"),
        "timemachine": _read_json("timemachine.json"),
        "orders": _read_json("orders.json"),
        "alerts": _read_json("alerts.json"),
        "risk": _read_json(os.path.join("state", "risk.json")),
        "broker": _read_json(os.path.join("state", "broker.json")),
        "paper_pnl": _read_json(os.path.join("state", "paper_pnl.json")),
        "alerts_state": _read_json(os.path.join("state", "alerts.json")),
        "news": _read_json(os.path.join("state", "news.json")),
        "automation": {
            "runs": runs_doc.get("runs") or [],
            "runner_state": _read_json(os.path.join("state", "runner.json")) or {},
            "runner_log": _tail_log(os.path.join("state", "runner.log")),
            "dashboard_log": _tail_log(os.path.join("state", "dashboard.log")),
            "services": _launchd_services(),
        },
    }


def seed_mock_data():
    """Populate realistic Nifty 50 mock data in trader/ for UI & 30-day dry-run preview."""
    now_ist = (datetime.datetime.now(datetime.timezone.utc) + IST_OFFSET).replace(microsecond=0)
    day = now_ist.date().isoformat()
    now_iso = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    _write_json("watchlist.json", {
        "created_by": "trader-scanner", "created_at": now_iso, "mode": "orb",
        "as_of": "%s 10:00 IST" % day, "universe": 50, "scanned": 50, "source": "yahoo",
        "hits": [
            {"symbol": "RELIANCE.NS", "setups": ["orb"], "price": 1294.50, "at": "9:45 AM", "bar_start": "09:40",
             "bar_index": 5, "or_high": 1288.00, "or_low": 1276.40, "pct_over": 0.50},
            {"symbol": "TCS.NS", "setups": ["orb"], "price": 4182.20, "at": "9:50 AM", "bar_start": "09:45",
             "bar_index": 6, "or_high": 4169.00, "or_low": 4138.00, "pct_over": 0.32},
            {"symbol": "HDFCBANK.NS", "setups": ["breakout_20d", "orb"], "price": 1768.80, "at": "9:55 AM",
             "bar_start": "09:50", "bar_index": 7, "or_high": 1762.50, "or_low": 1749.00, "pct_over": 0.36},
        ],
    })
    _write_json("entry.json", {
        "created_by": "trader-entry", "symbol": "RELIANCE.NS", "setup": "orb", "side": "buy", "date": day,
        "status": "triggered", "time": "9:45 AM", "bar_start": "09:40", "bar_index": 5,
        "price": 1294.50, "level": 1288.00, "interval": "5m",
        "opening_range": {"high": 1288.00, "low": 1276.40, "minutes": 15},
        "source": "yahoo", "checked_at": now_iso,
    })
    _write_json("plan.json", {
        "created_by": "trader-exit", "symbol": "RELIANCE.NS", "side": "buy", "date": day, "setup": "orb",
        "entry": 1294.50, "entry_time": "9:45 AM", "entry_bar": 5, "interval": "5m",
        "opening_range": {"high": 1288.00, "low": 1276.40, "minutes": 15},
        "stop": 1282.20, "stop_rule": "or_mid", "stop_label": "opening-range midpoint",
        "target": 1319.10, "target_r": 2.0, "target_label": "2R (two times the risk)",
        "risk_per_share": 12.30, "reward_risk": 2.0, "flat_by": "15:15",
    })
    _write_json("timemachine.json", {
        "created_by": "trader-timemachine", "created_at": now_iso, "source": "mock",
        "plan": {"symbol": "RELIANCE.NS", "entry": 1294.50, "stop": 1282.20, "target": 1319.10, "target_r": 2.0},
        "mc": {"replays": 10000, "seed": 19, "until": "15:15", "pool_sessions": 58,
               "p_target": 0.364, "p_stop": 0.312, "p_neither": 0.324, "p_green": 0.541,
               "avg_R": 0.184, "median_close": 1299.40},
        "history": {"sessions": 58, "triggered": 29, "target": 12, "stop": 10, "close": 7, "avg_R": 0.14},
        "verdict": "Leans toward the target: at 2R target came first in 53.8 % of resolved replays.",
    })
    _write_json("orders.json", {
        "created_by": "trader-budget", "created_at": now_iso, "status": "proposed", "paper": True,
        "orders": [{
            "symbol": "RELIANCE.NS", "side": "buy", "qty": "57", "type": "market", "time_in_force": "day",
            "order_class": "bracket", "take_profit_limit_price": "1319.10",
            "stop_loss_stop_price": "1282.20",
            "plan": {"entry": 1294.50, "stop": 1282.20, "target": 1319.10,
                     "risk_per_share": 12.30, "max_loss": 701.10, "reward_risk": 2.0,
                     "setup": "orb", "entry_time": "9:45 AM", "flat_by": "15:15"},
        }],
    })
    _write_json(os.path.join("state", "risk.json"), {
        "date": day, "now_ist": now_ist.strftime("%Y-%m-%d %H:%M"), "paper": True,
        "pass": 1, "block": 0, "cash_after": 26213.50,
        "today": {"orders_placed": 0, "entries_placed": 0, "loss_at_risk": 0.0, "day_trades_5d": None},
        "results": [{"index": 1, "verdict": "PASS", "side": "buy", "symbol": "RELIANCE.NS",
                     "amount": "57 shares", "kind": "entry", "reasons": [], "warnings": []}],
    })
    _write_json("alerts.json", {"rules": [
        {"id": "opening-bell", "type": "opening_bell"},
        {"id": "reliance-stop", "symbol": "RELIANCE.NS", "type": "stop", "price": 1282.20, "date": day},
        {"id": "reliance-target", "symbol": "RELIANCE.NS", "type": "target", "price": 1319.10, "date": day},
        {"id": "reliance-flat-by", "symbol": "RELIANCE.NS", "type": "time", "at": "15:15",
         "label": "flat by close", "before_close": True, "date": day},
    ]})
    return collect_state()


def clear_mock_data():
    """Remove generated mock artifacts while preserving trader/config.json and trader/portfolio.json."""
    for rel in ("watchlist.json", "entry.json", "plan.json", "timemachine.json", "orders.json", "alerts.json",
                os.path.join("state", "risk.json"), os.path.join("state", "broker.json"),
                os.path.join("state", "paper_pnl.json"), os.path.join("state", "alerts.json"),
                os.path.join("state", "news.json")):
        p = os.path.join(TRADER_DIR, rel)
        if os.path.exists(p):
            os.remove(p)
    return collect_state()


def run_skill_action(action):
    cmds = {
        "daily": [sys.executable, os.path.join(ROOT, "trader-scanner", "scan.py"),
                  "daily", "--universe", os.path.join(ROOT, "trader-scanner", "nifty50.txt"),
                  "--min-volume", "500000"],
        "orb": [sys.executable, os.path.join(ROOT, "trader-scanner", "scan.py"),
                "orb", "--universe", os.path.join(ROOT, "trader-scanner", "nifty50.txt")],
        "alerts": [sys.executable, os.path.join(ROOT, "trader-alerts", "alerts.py"), "check"],
        "enter": [sys.executable, os.path.join(DASH_DIR, "paper.py"), "enter"],
        "monitor": [sys.executable, os.path.join(DASH_DIR, "paper.py"), "monitor"],
    }
    if action not in cmds:
        return 400, {"error": "unknown action: %s" % action}
    env = dict(os.environ)
    if "SSL_CERT_FILE" not in env and os.path.exists("/etc/ssl/cert.pem"):
        env["SSL_CERT_FILE"] = "/etc/ssl/cert.pem"
    proc = subprocess.run(cmds[action], cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)
    return 200, {"action": action, "returncode": proc.returncode,
                 "stdout": proc.stdout, "stderr": proc.stderr, "state": collect_state()}


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send_json(self, code, payload):
        body = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self._send_json(200, {"ok": True})

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/" or path == "/index.html":
            with open(os.path.join(DASH_DIR, "index.html"), "rb") as fh:
                body = fh.read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if path == "/api/state":
            self._send_json(200, collect_state())
            return
        self._send_json(404, {"error": "not found"})

    def do_POST(self):
        path = self.path.split("?")[0]
        if path == "/api/seed-mock":
            self._send_json(200, seed_mock_data())
            return
        if path == "/api/clear-mock":
            self._send_json(200, clear_mock_data())
            return
        if path.startswith("/api/run/"):
            code, res = run_skill_action(path[len("/api/run/"):])
            self._send_json(code, res)
            return
        self._send_json(404, {"error": "not found"})


def main():
    ap = argparse.ArgumentParser(description="NSE Day Trader Dashboard & JSON API")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    srv = http.server.ThreadingHTTPServer((a.host, a.port), Handler)
    print("NSE Day Trader UI running at http://%s:%d" % (a.host, a.port))
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        srv.server_close()


if __name__ == "__main__":
    main()
