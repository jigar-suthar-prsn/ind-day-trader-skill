#!/usr/bin/env python3
"""Day-wise snapshot and query helpers for trader/history/YYYY-MM-DD/. Standard library only."""

import datetime
import json
import os
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRADER = os.path.join(ROOT, "trader")
IST = ZoneInfo("Asia/Kolkata")

DAILY_FILES = (
    ("watchlist.json", "watchlist.json"),
    ("entry.json", "entry.json"),
    ("plan.json", "plan.json"),
    ("timemachine.json", "timemachine.json"),
    ("orders.json", "orders.json"),
    ("alerts.json", "alerts.json"),
    (os.path.join("state", "risk.json"), "risk.json"),
    (os.path.join("state", "news.json"), "news.json"),
)


def _read_json(path, default=None):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError):
        return default


def _write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2)
        fh.write("\n")


def _append_unique(path, item, key_fn):
    if not item:
        return
    items = _read_json(path, []) or []
    k = key_fn(item)
    items = [x for x in items if key_fn(x) != k]
    items.append(item)
    _write_json(path, items)


def sync_consolidated_watchlist(trader_dir=TRADER):
    """Write all universe stocks + latest scan setups into trader/state/watchlist.json."""
    uni_path = os.path.join(ROOT, "trader-scanner", "nifty50.txt")
    entries = []
    if os.path.exists(uni_path):
        with open(uni_path, encoding="utf-8") as fh:
            for ln in fh:
                ln = ln.strip()
                if not ln or ln.startswith("#"):
                    continue
                parts = ln.split("|", 1)
                sym = parts[0].strip()
                if sym.lower() not in ("symbol", "ticker"):
                    entries.append((sym, parts[1].strip() if len(parts) > 1 else ""))
    wl = _read_json(os.path.join(trader_dir, "watchlist.json"), {}) or {}
    hits_map = {h.get("symbol"): h for h in (wl.get("hits") or []) if h.get("symbol")}
    merged = []
    for sym, name in entries:
        h = hits_map.get(sym) or {}
        merged.append({
            "symbol": sym,
            "name": name,
            "setups": h.get("setups") or [],
            "price": h.get("price"),
            "or_high": h.get("or_high"),
            "or_low": h.get("or_low"),
            "at": h.get("at") or h.get("close_date"),
        })
    doc = {
        "as_of": wl.get("as_of") or datetime.datetime.now(IST).strftime("%Y-%m-%d %H:%M IST"),
        "mode": wl.get("mode") or "universe",
        "universe": len(merged),
        "hits_count": len(hits_map),
        "stocks": merged,
    }
    _write_json(os.path.join(trader_dir, "state", "watchlist.json"), doc)
    return doc


def snapshot_day(trader_dir=TRADER, day=None):
    """Save today's working artifacts into trader/history/YYYY-MM-DD/."""
    day = day or datetime.datetime.now(IST).date().isoformat()
    day_dir = os.path.join(trader_dir, "history", day)
    os.makedirs(day_dir, exist_ok=True)

    for src_rel, dst_name in DAILY_FILES:
        doc = _read_json(os.path.join(trader_dir, src_rel))
        if doc is not None:
            _write_json(os.path.join(day_dir, dst_name), doc)

    plan = _read_json(os.path.join(trader_dir, "plan.json"))
    if plan and plan.get("date") == day:
        _append_unique(
            os.path.join(day_dir, "plans.json"),
            plan,
            lambda p: (p.get("symbol"), p.get("entry_time")),
        )

    tm = _read_json(os.path.join(trader_dir, "timemachine.json"))
    if tm and (tm.get("plan") or {}).get("date") == day:
        _append_unique(
            os.path.join(day_dir, "timemachines.json"),
            tm,
            lambda x: ((x.get("plan") or {}).get("symbol"), (x.get("plan") or {}).get("entry_time")),
        )

    runs_doc = _read_json(os.path.join(trader_dir, "state", "runs.json"), {}) or {}
    day_runs = [r for r in (runs_doc.get("runs") or []) if str(r.get("started_at") or "").startswith(day)]
    if day_runs:
        _write_json(os.path.join(day_dir, "runs.json"), {"runs": day_runs})
    sync_consolidated_watchlist(trader_dir)
    return day_dir


def list_days(trader_dir=TRADER):
    """Return all available YYYY-MM-DD dates sorted newest first."""
    days = {datetime.datetime.now(IST).date().isoformat()}
    hist_root = os.path.join(trader_dir, "history")
    if os.path.isdir(hist_root):
        for name in os.listdir(hist_root):
            if len(name) == 10 and os.path.isdir(os.path.join(hist_root, name)):
                days.add(name)
    pnl_doc = _read_json(os.path.join(trader_dir, "state", "paper_pnl.json"), {}) or {}
    for t in pnl_doc.get("trades") or []:
        if t.get("date"):
            days.add(t["date"])
    broker_doc = _read_json(os.path.join(trader_dir, "state", "broker.json"), {}) or {}
    for o in broker_doc.get("orders") or []:
        if o.get("date"):
            days.add(o["date"])
    return sorted(days, reverse=True)


def load_day_data(trader_dir=TRADER, day=None):
    """Load day-specific snapshots + filtered consolidated records for `day`."""
    day = day or datetime.datetime.now(IST).date().isoformat()
    day_dir = os.path.join(trader_dir, "history", day)
    out = {}
    for _, dst_name in DAILY_FILES:
        key = dst_name.replace(".json", "")
        out[key] = _read_json(os.path.join(day_dir, dst_name))

    out["day_plans"] = _read_json(os.path.join(day_dir, "plans.json"), []) or []
    out["day_timemachines"] = _read_json(os.path.join(day_dir, "timemachines.json"), []) or []

    broker_doc = _read_json(os.path.join(trader_dir, "state", "broker.json"), {}) or {}
    out["broker"] = {"orders": [o for o in (broker_doc.get("orders") or []) if o.get("date") == day]}

    pnl_doc = _read_json(os.path.join(trader_dir, "state", "paper_pnl.json"), {}) or {}
    day_trades = [t for t in (pnl_doc.get("trades") or []) if t.get("date") == day]
    out["paper_pnl_day"] = {
        "trades": day_trades,
        "realized_pnl": round(sum(float(t.get("pnl") or 0) for t in day_trades), 2),
        "wins": sum(1 for t in day_trades if float(t.get("pnl") or 0) > 0),
        "losses": sum(1 for t in day_trades if float(t.get("pnl") or 0) < 0),
    }

    day_runs_doc = _read_json(os.path.join(day_dir, "runs.json"))
    if day_runs_doc is None:
        runs_doc = _read_json(os.path.join(trader_dir, "state", "runs.json"), {}) or {}
        day_runs_doc = {"runs": [r for r in (runs_doc.get("runs") or []) if str(r.get("started_at") or "").startswith(day)]}
    out["runs"] = day_runs_doc.get("runs") or []
    return out
