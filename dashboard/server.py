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
import mimetypes
import os
import ssl
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DASH_DIR = os.path.dirname(os.path.abspath(__file__))
DIST_DIR = os.path.join(DASH_DIR, "dist")
TRADER_DIR = os.path.join(ROOT, "trader")
IST_OFFSET = datetime.timedelta(hours=5, minutes=30)
sys.path.insert(0, DASH_DIR)
import history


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


def _read_universe(path):
    items = []
    with open(path, encoding="utf-8") as fh:
        for ln in fh:
            ln = ln.strip()
            if not ln or ln.startswith("#"):
                continue
            parts = ln.split("|", 1)
            sym = parts[0].strip()
            if sym.lower() in ("symbol", "ticker"):
                continue
            items.append((sym, parts[1].strip() if len(parts) > 1 else ""))
    return items


def _list_universes():
    scan_dir = os.path.join(ROOT, "trader-scanner")
    out = []
    for name in sorted(os.listdir(scan_dir)):
        if not name.endswith(".txt"):
            continue
        p = os.path.join(scan_dir, name)
        try:
            out.append({"name": name, "count": len(_read_universe(p))})
        except OSError:
            pass
    return out


def fetch_universe_feed(universe="nifty50.txt"):
    """Fetch live/latest quotes for all symbols in trader-scanner/<universe> via Yahoo spark."""
    name = os.path.basename(universe or "nifty50.txt")
    path = os.path.join(ROOT, "trader-scanner", name)
    if not name.endswith(".txt") or not os.path.exists(path):
        return 404, {"error": f"universe not found: {name}"}
    entries = _read_universe(path)
    syms = [s for s, _ in entries]
    names = dict(entries)
    wl = _read_json("watchlist.json") or {}
    setups_map = {h.get("symbol"): (h.get("setups") or []) for h in wl.get("hits", []) if h.get("symbol")}
    ctx = ssl.create_default_context(cafile="/etc/ssl/cert.pem") if os.path.exists("/etc/ssl/cert.pem") else None
    quotes = {}
    for i in range(0, len(syms), 20):
        batch = syms[i:i + 20]
        url = ("https://query2.finance.yahoo.com/v8/finance/spark?symbols="
               + urllib.parse.quote(",".join(batch)) + "&range=5d&interval=1d")
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; ind-day-trader/1.0)"})
        try:
            with urllib.request.urlopen(req, timeout=12, context=ctx) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except (OSError, urllib.error.URLError, ValueError):
            continue
        for sym, node in (data or {}).items():
            meta = ((node.get("response") or [{}])[0].get("meta") or {}) if "response" in node else {}
            closes = [c for c in (node.get("close") or []) if c is not None]
            price = meta.get("regularMarketPrice") or (closes[-1] if closes else None)
            prev = meta.get("chartPreviousClose") or (closes[-2] if len(closes) >= 2 else None)
            if price is not None:
                chg = round(price - prev, 2) if prev else None
                pct = round((chg / prev) * 100, 2) if (chg is not None and prev) else None
                quotes[sym] = {"symbol": sym, "name": names.get(sym, ""), "price": round(float(price), 2),
                               "prev_close": round(float(prev), 2) if prev else None,
                               "change": chg, "pct": pct, "setups": setups_map.get(sym, [])}
    rows = [quotes.get(s, {"symbol": s, "name": names.get(s, ""), "price": None, "prev_close": None, "change": None,
                           "pct": None, "setups": setups_map.get(s, [])}) for s in syms]
    now_ist = (datetime.datetime.now(datetime.timezone.utc) + IST_OFFSET).strftime("%Y-%m-%d %H:%M:%S IST")
    return 200, {"universe": name, "fetched_at_ist": now_ist, "total": len(rows),
                 "live_count": sum(1 for r in rows if r["price"] is not None), "rows": rows}


def fetch_candles(symbol="RELIANCE.NS"):
    """Fetch intraday 5m candles for a symbol via Yahoo v8 chart."""
    sym = os.path.basename(str(symbol or "").strip().upper())
    if not sym:
        return 400, {"error": "missing symbol"}
    ctx = ssl.create_default_context(cafile="/etc/ssl/cert.pem") if os.path.exists("/etc/ssl/cert.pem") else None
    url = f"https://query2.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?range=1d&interval=5m"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; ind-day-trader/1.0)"})
    try:
        with urllib.request.urlopen(req, timeout=12, context=ctx) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except (OSError, urllib.error.URLError, ValueError) as exc:
        return 502, {"error": str(exc)}
    res = ((data.get("chart") or {}).get("result") or [{}])[0]
    meta = res.get("meta") or {}
    ts = res.get("timestamp") or []
    q = ((res.get("indicators") or {}).get("quote") or [{}])[0]
    opens, highs, lows, closes = q.get("open") or [], q.get("high") or [], q.get("low") or [], q.get("close") or []
    bars = []
    for i, t in enumerate(ts):
        if i >= len(closes) or None in (opens[i], highs[i], lows[i], closes[i]):
            continue
        dt = datetime.datetime.fromtimestamp(t, datetime.timezone.utc) + IST_OFFSET
        bars.append({"t": dt.strftime("%H:%M"), "o": round(float(opens[i]), 2),
                     "h": round(float(highs[i]), 2), "l": round(float(lows[i]), 2), "c": round(float(closes[i]), 2)})
    price = meta.get("regularMarketPrice") or (bars[-1]["c"] if bars else None)
    prev = meta.get("chartPreviousClose")
    chg_pct = round(((price - prev) / prev) * 100, 2) if (price and prev) else None
    return 200, {"symbol": sym, "price": round(float(price), 2) if price else None,
                 "prev_close": round(float(prev), 2) if prev else None,
                 "pct": chg_pct, "bars": bars}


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


def _enrich_positions(pf, alerts_mod):
    if not pf or not pf.get("positions"):
        return pf
    out = dict(pf, positions=[])
    syms = [str(p.get("ticker") or p.get("symbol") or "").upper() for p in pf["positions"]]
    quotes = {}
    if syms:
        if "SSL_CERT_FILE" not in os.environ and os.path.exists("/etc/ssl/cert.pem"):
            os.environ["SSL_CERT_FILE"] = "/etc/ssl/cert.pem"
        try:
            quotes, _ = alerts_mod.get_quotes(syms, source="yahoo", pause=0.2)
        except Exception:
            quotes = {}
    for p in pf["positions"]:
        sym = str(p.get("ticker") or p.get("symbol") or "").upper()
        lots = p.get("lots") or []
        qty = float(p.get("shares") or p.get("qty") or sum(l.get("shares", 0) for l in lots) or 0)
        cost = sum(float(l.get("cost") or 0) for l in lots)
        avg = (cost / qty) if (qty > 0 and cost > 0) else p.get("avg_price")
        opened = p.get("opened_at") or (lots[0].get("date") if lots else None)
        cur = (quotes.get(sym) or {}).get("price")
        upnl = round((cur - avg) * qty, 2) if (cur is not None and avg) else None
        upct = round(((cur - avg) / avg) * 100, 2) if (cur is not None and avg) else None
        out["positions"].append(dict(p, avg_price=round(avg, 2) if avg else None,
                                     opened_at=opened, current_price=cur,
                                     unrealized_pnl=upnl, unrealized_pct=upct))
    return out


def collect_state(selected_date=None):
    """Aggregate consolidated + day-wise trader/ JSON artifacts and NSE clock."""
    alerts_mod = _load_alerts_mod()
    now_utc = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0, tzinfo=None)
    now_ist = now_utc + IST_OFFSET
    today = now_ist.date().isoformat()
    day = selected_date or today
    is_hist = bool(selected_date and selected_date != today)
    cfg = _read_json("config.json")
    runs_doc = _read_json(os.path.join("state", "runs.json")) or {}
    pnl_total = _read_json(os.path.join("state", "paper_pnl.json")) or {}
    hist = history.load_day_data(TRADER_DIR, day) if is_hist else {}
    day_dir = os.path.join(TRADER_DIR, "history", day)
    day_plans = _read_json(os.path.join("history", day, "plans.json")) or []
    day_tms = _read_json(os.path.join("history", day, "timemachines.json")) or []
    return {
        "generated_at_ist": now_ist.strftime("%Y-%m-%d %H:%M:%S IST"),
        "selected_date": day,
        "today": today,
        "is_historical": is_hist,
        "available_dates": history.list_days(TRADER_DIR),
        "market": alerts_mod.market_status(now_utc),
        "trial": _trial_progress(cfg, now_ist),
        "config": cfg,
        "portfolio": _enrich_positions(_read_json("portfolio.json"), alerts_mod),
        "watchlist": hist.get("watchlist") if is_hist else _read_json("watchlist.json"),
        "entry": hist.get("entry") if is_hist else _read_json("entry.json"),
        "plan": hist.get("plan") if is_hist else _read_json("plan.json"),
        "day_plans": hist.get("day_plans", day_plans),
        "timemachine": hist.get("timemachine") if is_hist else _read_json("timemachine.json"),
        "day_timemachines": hist.get("day_timemachines", day_tms),
        "orders": hist.get("orders") if is_hist else _read_json("orders.json"),
        "alerts": hist.get("alerts") if is_hist else _read_json("alerts.json"),
        "risk": hist.get("risk") if is_hist else _read_json(os.path.join("state", "risk.json")),
        "broker": hist.get("broker") if is_hist else _read_json(os.path.join("state", "broker.json")),
        "paper_pnl": hist.get("paper_pnl_day") if is_hist else pnl_total,
        "paper_pnl_total": pnl_total,
        "alerts_state": _read_json(os.path.join("state", "alerts.json")),
        "news": hist.get("news") if is_hist else _read_json(os.path.join("state", "news.json")),
        "learning": _read_json(os.path.join("state", "learning.json")),
        "universes": _list_universes(),
        "universe_symbols": [s for s, _ in _read_universe(os.path.join(ROOT, "trader-scanner", "nifty50.txt"))],
        "automation": {
            "runs": hist.get("runs") if is_hist else (runs_doc.get("runs") or []),
            "runner_state": _read_json(os.path.join("state", "runner.json")) or {},
            "runner_log": _tail_log(os.path.join("state", "runner.log")),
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

    def _send_file(self, file_path):
        ctype, _ = mimetypes.guess_type(file_path)
        if not ctype:
            ctype = "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json"):
            ctype = f"{ctype}; charset=utf-8"
        with open(file_path, "rb") as fh:
            body = fh.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/" or path == "/index.html":
            self._send_file(os.path.join(DIST_DIR, "index.html"))
            return
        if path.startswith("/assets/"):
            rel = path.lstrip("/")
            full = os.path.realpath(os.path.join(DIST_DIR, rel))
            if full.startswith(os.path.realpath(DIST_DIR) + os.sep) and os.path.isfile(full):
                self._send_file(full)
                return
            self._send_json(404, {"error": "not found"})
            return
        if path == "/api/state":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            dt = (qs.get("date") or [None])[0]
            self._send_json(200, collect_state(dt))
            return
        if path == "/api/feed":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            uni = (qs.get("universe") or ["nifty50.txt"])[0]
            code, res = fetch_universe_feed(uni)
            self._send_json(code, res)
            return
        if path == "/api/positions/feed":
            now_ist = (datetime.datetime.now(datetime.timezone.utc) + IST_OFFSET).strftime("%Y-%m-%d %H:%M:%S IST")
            pf = _enrich_positions(_read_json("portfolio.json"), _load_alerts_mod())
            self._send_json(200, {"portfolio": pf, "fetched_at_ist": now_ist})
            return
        if path == "/api/candles":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            sym = (qs.get("symbol") or ["RELIANCE.NS"])[0]
            code, res = fetch_candles(sym)
            self._send_json(code, res)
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
        if path == "/api/runs/clear":
            _write_json(os.path.join("state", "runs.json"), {"runs": []})
            self._send_json(200, collect_state())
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
