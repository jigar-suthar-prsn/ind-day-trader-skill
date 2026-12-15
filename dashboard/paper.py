#!/usr/bin/env python3
"""Local paper-only mock trade executor for 30-day strategy evaluation.

Never connects to any real broker. Reads trader/orders.json, trader/state/risk.json,
trader/plan.json, and trader/portfolio.json; records mock buys on PASS and mock sells
on stop, target, or flat_by (15:15 IST) into trader/portfolio.json,
trader/state/broker.json, and trader/state/paper_pnl.json.
"""

import argparse
import datetime
import importlib.util
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRADER = os.path.join(ROOT, "trader")


def _load(folder, name):
    spec = importlib.util.spec_from_file_location("paper_" + name, os.path.join(ROOT, folder, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _read(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _write(path, doc):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=2)


def _require_paper(cfg):
    if not isinstance(cfg, dict) or cfg.get("paper") is not True:
        raise RuntimeError("paper.py refuses to run unless trader/config.json has \"paper\": true")


def _pnl_path(trader_dir):
    return os.path.join(trader_dir, "state", "paper_pnl.json")


def _record_pnl(trader_dir, trade):
    path = _pnl_path(trader_dir)
    doc = _read(path, {"trades": [], "realized_pnl": 0.0, "wins": 0, "losses": 0})
    doc["trades"].append(trade)
    doc["realized_pnl"] = round(sum(t["pnl"] for t in doc["trades"]), 2)
    doc["wins"] = sum(1 for t in doc["trades"] if t["pnl"] > 0)
    doc["losses"] = sum(1 for t in doc["trades"] if t["pnl"] <= 0)
    _write(path, doc)
    return doc


def enter_mock_trades(trader_dir=TRADER, now_text=None):
    """Record mock buys for PASS entry orders in trader/orders.json."""
    ticket = _load("trader-broker", "ticket")
    cfg = _read(os.path.join(trader_dir, "config.json"), {})
    _require_paper(cfg)
    orders_doc = _read(os.path.join(trader_dir, "orders.json"), {})
    risk_doc = _read(os.path.join(trader_dir, "state", "risk.json"), {})
    pf_path = os.path.join(trader_dir, "portfolio.json")
    st_path = os.path.join(trader_dir, "state", "broker.json")
    pf = _read(pf_path, {"cash": cfg.get("budget", 100000), "positions": []})
    held = {str(p.get("ticker") or p.get("symbol") or "").upper() for p in pf.get("positions", [])}
    verdicts = {r.get("index"): r for r in (risk_doc or {}).get("results", [])}
    now_utc = ticket.parse_now(now_text)
    today = ticket.to_eastern(now_utc).date().isoformat()
    broker_doc = _read(st_path, {})
    held |= {
        str(x.get("symbol") or "").upper()
        for x in (broker_doc or {}).get("orders", [])
        if x.get("date") == today and x.get("side") == "buy"
    }
    entered = []
    for idx, o in enumerate((orders_doc or {}).get("orders", []), 1):
        v = verdicts.get(idx, {})
        if v.get("verdict") != "PASS" or v.get("kind") != "entry":
            continue
        sym = str(o.get("symbol", "")).upper()
        if not sym or sym in held or o.get("side") != "buy":
            continue
        qty = float(o.get("qty") or 0)
        price = float((o.get("plan") or {}).get("entry") or 0)
        if qty <= 0 or price <= 0:
            continue
        ticket.apply_fill(pf_path, cfg, sym, "buy", qty, price, today)
        ticket.log_fill(st_path, now_utc, today, sym, "buy", qty, price)
        held.add(sym)
        entered.append({"symbol": sym, "qty": qty, "price": price, "date": today})
    return entered


def monitor_mock_exits(trader_dir=TRADER, now_text=None, quotes=None):
    """Check open paper positions against stop, target, or flat_by (15:15 IST) and record mock sells."""
    ticket = _load("trader-broker", "ticket")
    alerts = _load("trader-alerts", "alerts")
    cfg = _read(os.path.join(trader_dir, "config.json"), {})
    _require_paper(cfg)
    pf_path = os.path.join(trader_dir, "portfolio.json")
    st_path = os.path.join(trader_dir, "state", "broker.json")
    pf = _read(pf_path, {"cash": cfg.get("budget", 100000), "positions": []})
    positions = pf.get("positions") or []
    if not positions:
        return []
    now_utc = ticket.parse_now(now_text)
    local = ticket.to_eastern(now_utc)
    today = local.date().isoformat()
    plan = _read(os.path.join(trader_dir, "plan.json"), {}) or {}
    alerts_doc = _read(os.path.join(trader_dir, "alerts.json"), {}) or {}
    stops, targets = {}, {}
    for r in alerts_doc.get("rules") or []:
        if r.get("date") and r.get("date") != today:
            continue
        rsym = str(r.get("symbol") or "").upper()
        if rsym and r.get("price") is not None:
            if r.get("type") == "stop":
                stops[rsym] = float(r["price"])
            elif r.get("type") == "target":
                targets[rsym] = float(r["price"])
    psym = str(plan.get("symbol") or "").upper()
    if psym:
        if plan.get("stop") and psym not in stops:
            stops[psym] = float(plan["stop"])
        if plan.get("target") and psym not in targets:
            targets[psym] = float(plan["target"])
    flat_s = plan.get("flat_by") or cfg.get("flat_by") or "15:15"
    hh, mm = map(int, flat_s.split(":"))
    flat_t = datetime.time(hh, mm)
    if quotes is None:
        if "SSL_CERT_FILE" not in os.environ and os.path.exists("/etc/ssl/cert.pem"):
            os.environ["SSL_CERT_FILE"] = "/etc/ssl/cert.pem"
        syms = [str(p.get("ticker") or p.get("symbol") or "").upper() for p in positions]
        quotes, _ = alerts.get_quotes(syms, source="yahoo", pause=0.3)
    exited = []
    for p in list(positions):
        sym = str(p.get("ticker") or p.get("symbol") or "").upper()
        qty = float(p.get("shares") or 0)
        lots = p.get("lots") or []
        total_cost = sum(float(l.get("cost") or 0) for l in lots)
        entry_price = round(total_cost / qty, 2) if total_cost > 0 and qty > 0 else float(p.get("avg_cost") or 0)
        q = quotes.get(sym)
        if not sym or qty <= 0 or not q or q.get("price") is None:
            continue
        px = float(q["price"])
        stop = stops.get(sym)
        target = targets.get(sym)
        reason = None
        if local.time() >= flat_t:
            reason = "flat_by %s" % flat_s
        elif stop is not None and px <= stop:
            reason = "stop %.2f" % stop
        elif target is not None and px >= target:
            reason = "target %.2f" % target
        if reason:
            ticket.apply_fill(pf_path, cfg, sym, "sell", qty, px, today)
            ticket.log_fill(st_path, now_utc, today, sym, "sell", qty, px)
            pnl = round((px - entry_price) * qty, 2) if entry_price > 0 else 0.0
            rec = {"date": today, "at": local.strftime("%H:%M"), "symbol": sym, "qty": qty,
                   "entry": entry_price, "exit": px, "pnl": pnl, "reason": reason}
            _record_pnl(trader_dir, rec)
            exited.append(rec)
    return exited


def main(argv=None):
    ap = argparse.ArgumentParser(description="Local 30-day paper-trade executor & exit monitor.")
    sub = ap.add_subparsers(dest="cmd")
    for name in ("enter", "monitor"):
        p = sub.add_parser(name)
        p.add_argument("--now", help="pin IST time, e.g. '2026-12-14 15:15'")
    a = ap.parse_args(argv)
    if a.cmd == "enter":
        res = enter_mock_trades(now_text=a.now)
        print(json.dumps({"entered": res}, indent=2))
        return 0
    if a.cmd == "monitor":
        res = monitor_mock_exits(now_text=a.now)
        print(json.dumps({"exited": res}, indent=2))
        return 0
    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
