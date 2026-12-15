#!/usr/bin/env python3
"""Zero-token local scheduler for the NSE 30-day mock desk. Standard library only.

    python3 dashboard/runner.py tick      # run any due IST slot (called every 60s by LaunchAgent)
    python3 dashboard/runner.py daily     # pre-market daily scan + news
    python3 dashboard/runner.py orb       # ORB scan -> entry -> exit -> timemachine -> size -> risk -> alerts -> paper buy
    python3 dashboard/runner.py monitor   # check open paper positions for stop / target / 15:15 square-off
"""

import argparse
import datetime
import json
import os
import subprocess
import sys
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRADER = os.path.join(ROOT, "trader")
STATE_PATH = os.path.join(TRADER, "state", "runner.json")
IST = ZoneInfo("Asia/Kolkata")
UNIVERSE = os.path.join(ROOT, "trader-scanner", "nifty50.txt")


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


def _run(rel_script, *args, check=True):
    cmd = [sys.executable, os.path.join(ROOT, rel_script), *args]
    res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if res.stdout:
        sys.stdout.write(res.stdout)
    if res.stderr:
        sys.stderr.write(res.stderr)
    if check and res.returncode != 0:
        raise RuntimeError(f"{rel_script} exited {res.returncode}")
    return res


def _traded_today(today):
    pf = _read_json(os.path.join(TRADER, "portfolio.json"), {})
    syms = {str(p.get("ticker") or p.get("symbol") or "").upper() for p in pf.get("positions", [])}
    broker = _read_json(os.path.join(TRADER, "state", "broker.json"), {})
    for o in broker.get("orders", []):
        if o.get("date") == today and o.get("side") == "buy":
            syms.add(str(o.get("symbol") or "").upper())
    return syms


def run_daily():
    _run("trader-scanner/scan.py", "daily", "--universe", UNIVERSE, "--min-volume", "500000", check=False)
    _run("trader-news/news.py", "--no-sec", check=False)


def run_orb(now_ist=None):
    now_ist = now_ist or datetime.datetime.now(IST)
    today = now_ist.date().isoformat()
    res = _run("trader-scanner/scan.py", "orb", "--universe", UNIVERSE, check=False)
    if res.returncode != 0:
        return
    wl = _read_json(os.path.join(TRADER, "watchlist.json"), {})
    skip = _traded_today(today)
    hits = [h.get("symbol") for h in wl.get("hits", []) if h.get("symbol") and h["symbol"].upper() not in skip]
    if not hits:
        print("runner: all ORB hits already held or bought today.")
        return
    sym = hits[0]
    _run("trader-entry/entry.py", "check", sym, "--write", check=False)
    entry = _read_json(os.path.join(TRADER, "entry.json"), {})
    if entry.get("status") != "triggered":
        print(f"runner: {sym} entry status={entry.get('status')}; skipping pipeline.")
        return
    _run("trader-exit/exit.py", "plan", "--write")
    _run("trader-timemachine/timemachine.py", "run", "--until", "15:15", "--write")
    _run("trader-budget/size.py", "--write")
    risk = _run("trader-risk/check.py", check=False)
    if risk.returncode != 0:
        print(f"runner: risk blocked {sym}; skipping mock buy.")
        return
    _run("trader-alerts/alerts.py", "add", "--from-plan", check=False)
    _run("dashboard/paper.py", "enter")


def run_monitor():
    _run("dashboard/paper.py", "monitor", check=False)


def tick(now_ist=None):
    now_ist = now_ist or datetime.datetime.now(IST)
    if now_ist.weekday() >= 5:
        return
    hm = now_ist.hour * 60 + now_ist.minute
    today = now_ist.date().isoformat()
    state = _read_json(STATE_PATH, {})
    changed = False

    if 8 * 60 + 45 <= hm <= 9 * 60 + 10 and state.get("daily_date") != today:
        print(f"[{now_ist:%Y-%m-%d %H:%M} IST] running daily scan + news")
        run_daily()
        state["daily_date"] = today
        changed = True

    if 9 * 60 + 30 <= hm <= 14 * 60 + 55:
        orb_slot = f"{today} {now_ist.hour:02d}:{(now_ist.minute // 15) * 15:02d}"
        if state.get("orb_slot") != orb_slot:
            print(f"[{now_ist:%Y-%m-%d %H:%M} IST] running ORB pipeline ({orb_slot})")
            run_orb(now_ist)
            state["orb_slot"] = orb_slot
            changed = True

    if 9 * 60 + 15 <= hm <= 15 * 60 + 35:
        mon_slot = f"{today} {now_ist.hour:02d}:{(now_ist.minute // 5) * 5:02d}"
        if state.get("monitor_slot") != mon_slot:
            print(f"[{now_ist:%Y-%m-%d %H:%M} IST] running paper exit monitor ({mon_slot})")
            run_monitor()
            state["monitor_slot"] = mon_slot
            changed = True

    if changed:
        _write_json(STATE_PATH, state)


def main():
    ap = argparse.ArgumentParser(description="Zero-token NSE 30-day mock desk runner")
    ap.add_argument("cmd", choices=["tick", "daily", "orb", "monitor"])
    args = ap.parse_args()
    if args.cmd == "tick":
        tick()
    elif args.cmd == "daily":
        run_daily()
    elif args.cmd == "orb":
        run_orb()
    elif args.cmd == "monitor":
        run_monitor()


if __name__ == "__main__":
    main()
