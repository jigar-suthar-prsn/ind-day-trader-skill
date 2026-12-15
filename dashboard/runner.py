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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import learner
import history

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRADER = os.path.join(ROOT, "trader")
STATE_PATH = os.path.join(TRADER, "state", "runner.json")
RUNS_PATH = os.path.join(TRADER, "state", "runs.json")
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


def _run(rel_script, *args, check=True, log_buf=None):
    cmd = [sys.executable, os.path.join(ROOT, rel_script), *args]
    res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if res.stdout:
        sys.stdout.write(res.stdout)
        if log_buf is not None:
            log_buf.append(res.stdout.rstrip())
    if res.stderr:
        sys.stderr.write(res.stderr)
        if log_buf is not None:
            log_buf.append(f"[stderr] {res.stderr.rstrip()}")
    if check and res.returncode != 0:
        raise RuntimeError(f"{rel_script} exited {res.returncode}")
    return res


def _record_run(job, slot, started, status, summary, lines):
    doc = _read_json(RUNS_PATH, {"runs": []})
    runs = doc.get("runs") or []
    now = datetime.datetime.now(IST)
    runs.insert(0, {
        "job": job,
        "slot": slot,
        "started_at": started.strftime("%Y-%m-%d %H:%M:%S IST"),
        "duration_s": round((now - started).total_seconds(), 1),
        "status": status,
        "summary": summary,
        "output": "\n".join(lines)[-4000:],
    })
    _write_json(RUNS_PATH, {"runs": runs[:100]})


def _traded_today(today):
    pf = _read_json(os.path.join(TRADER, "portfolio.json"), {})
    syms = {str(p.get("ticker") or p.get("symbol") or "").upper() for p in pf.get("positions", [])}
    broker = _read_json(os.path.join(TRADER, "state", "broker.json"), {})
    for o in broker.get("orders", []):
        if o.get("date") == today and o.get("side") == "buy":
            syms.add(str(o.get("symbol") or "").upper())
    return syms


def run_daily(now_ist=None, slot=None):
    started = now_ist or datetime.datetime.now(IST)
    buf = []
    status, summary = "ok", "Daily scan + news complete"
    try:
        r1 = _run("trader-scanner/scan.py", "daily", "--universe", UNIVERSE, "--min-volume", "500000", check=False, log_buf=buf)
        _run("trader-news/news.py", "--no-sec", check=False, log_buf=buf)
        wl = _read_json(os.path.join(TRADER, "watchlist.json"), {})
        summary = f"{len(wl.get('hits', []))} setup(s) found (scan rc={r1.returncode})"
    except Exception as exc:
        status, summary = "error", str(exc)
        buf.append(f"[error] {exc}")
    _record_run("daily", slot or started.date().isoformat(), started, status, summary, buf)
    history.snapshot_day(TRADER, started.date().isoformat())


def run_orb(now_ist=None, slot=None):
    now_ist = now_ist or datetime.datetime.now(IST)
    today = now_ist.date().isoformat()
    buf = []
    status, summary = "ok", "No ORB hits"
    try:
        res = _run("trader-scanner/scan.py", "orb", "--universe", UNIVERSE, check=False, log_buf=buf)
        if res.returncode != 0:
            summary = "No ORB breakouts"
            _record_run("orb", slot or f"{today} {now_ist:%H:%M}", now_ist, status, summary, buf)
            history.snapshot_day(TRADER, today)
            return
        wl = _read_json(os.path.join(TRADER, "watchlist.json"), {})
        skip = _traded_today(today)
        learning = learner.evaluate_learning(TRADER, today)
        raw_hits = [h for h in wl.get("hits", []) if h.get("symbol") and h["symbol"].upper() not in skip]
        ranked = learner.rank_hits(raw_hits, learning, today)
        if not ranked:
            msg = "All ORB hits already traded today or in cooldown"
            print(f"runner: {msg}")
            buf.append(msg)
            _record_run("orb", slot or f"{today} {now_ist:%H:%M}", now_ist, status, msg, buf)
            return
        sym = ranked[0]["symbol"]
        _run("trader-entry/entry.py", "check", sym, "--write", check=False, log_buf=buf)
        entry = _read_json(os.path.join(TRADER, "entry.json"), {})
        if entry.get("status") != "triggered":
            msg = f"{sym} entry status={entry.get('status')}"
            print(f"runner: {msg}")
            buf.append(msg)
            _record_run("orb", slot or f"{today} {now_ist:%H:%M}", now_ist, status, msg, buf)
            return
        _run("trader-exit/exit.py", "plan", "--write", log_buf=buf)
        _run("trader-timemachine/timemachine.py", "run", "--until", "15:15", "--write", log_buf=buf)
        tm_doc = _read_json(os.path.join(TRADER, "timemachine.json"), {})
        mc = tm_doc.get("mc") or {}
        tp = tm_doc.get("plan") or {}
        p_t = float(mc.get("p_target") or 0)
        p_s = float(mc.get("p_stop") or 0)
        avg_r = float(mc.get("avg_R") or 0)
        target_r = float(tp.get("target_r") or 2.0)
        resolved = p_t + p_s
        win_share = (p_t / resolved) if resolved > 0 else 0.0
        breakeven = 1.0 / (1.0 + target_r)
        if avg_r <= 0 or win_share < breakeven:
            msg = f"TM blocked {sym} (avg_R={avg_r:+.3f}R, win={win_share*100:.1f}% < {breakeven*100:.1f}%)"
            print(f"runner: {msg}")
            buf.append(msg)
            _record_run("orb", slot or f"{today} {now_ist:%H:%M}", now_ist, status, msg, buf)
            return
        cfg_path = learner.effective_config_path(TRADER, learning)
        _run("trader-budget/size.py", "--config", cfg_path, "--write", log_buf=buf)
        risk = _run("trader-risk/check.py", "--config", cfg_path, check=False, log_buf=buf)
        if risk.returncode != 0:
            msg = f"Risk blocked {sym}"
            print(f"runner: {msg}")
            buf.append(msg)
            _record_run("orb", slot or f"{today} {now_ist:%H:%M}", now_ist, status, msg, buf)
            return
        _run("trader-alerts/alerts.py", "add", "--from-plan", check=False, log_buf=buf)
        _run("dashboard/paper.py", "enter", log_buf=buf)
        summary = f"Entered mock buy: {sym}"
    except Exception as exc:
        status, summary = "error", str(exc)
        buf.append(f"[error] {exc}")
    _record_run("orb", slot or f"{today} {now_ist:%H:%M}", now_ist, status, summary, buf)
    history.snapshot_day(TRADER, today)


def run_monitor(now_ist=None, slot=None):
    started = now_ist or datetime.datetime.now(IST)
    buf = []
    status, summary = "ok", "No exits"
    try:
        res = _run("dashboard/paper.py", "monitor", check=False, log_buf=buf)
        al = _run("trader-alerts/alerts.py", "check", check=False, log_buf=buf)
        if res.returncode != 0:
            status, summary = "error", f"monitor exited {res.returncode}"
        else:
            try:
                data = json.loads(res.stdout or "{}")
                exited = data.get("exited") or []
                summary = f"{len(exited)} exit(s)" if exited else "No exits (0 open or in range)"
            except ValueError:
                summary = "Monitor completed"
            if al.returncode == 0:
                summary += " · alerts rang"
            learner.evaluate_learning(TRADER, started.date().isoformat())
    except Exception as exc:
        status, summary = "error", str(exc)
        buf.append(f"[error] {exc}")
    _record_run("monitor", slot or started.strftime("%Y-%m-%d %H:%M"), started, status, summary, buf)
    history.snapshot_day(TRADER, started.date().isoformat())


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
        run_daily(now_ist, today)
        state["daily_date"] = today
        changed = True

    if 9 * 60 + 30 <= hm <= 14 * 60 + 55:
        orb_slot = f"{today} {now_ist.hour:02d}:{(now_ist.minute // 15) * 15:02d}"
        if state.get("orb_slot") != orb_slot:
            print(f"[{now_ist:%Y-%m-%d %H:%M} IST] running ORB pipeline ({orb_slot})")
            run_orb(now_ist, orb_slot)
            state["orb_slot"] = orb_slot
            changed = True

    if 9 * 60 + 15 <= hm <= 15 * 60 + 35:
        mon_slot = f"{today} {now_ist.hour:02d}:{(now_ist.minute // 5) * 5:02d}"
        if state.get("monitor_slot") != mon_slot:
            print(f"[{now_ist:%Y-%m-%d %H:%M} IST] running paper exit monitor ({mon_slot})")
            run_monitor(now_ist, mon_slot)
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
