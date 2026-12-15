#!/usr/bin/env python3
"""Rule-based adaptive learner from closed paper trades. Standard library only.

Reads trader/state/paper_pnl.json and trader/config.json, writes
trader/state/learning.json (plus trader/state/effective_config.json when
throttled) so runner.py can rank ORB hits, cool down repeat losers, and scale
risk during drawdowns.
"""

import datetime
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRADER = os.path.join(ROOT, "trader")
COOLDOWN_DAYS = 3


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


def evaluate_learning(trader_dir=TRADER, today=None):
    """Compute per-symbol stats, cooldowns, and drawdown risk multiplier."""
    today = today or datetime.date.today().isoformat()
    pnl_doc = _read_json(os.path.join(trader_dir, "state", "paper_pnl.json"), {}) or {}
    trades = pnl_doc.get("trades") or []

    symbols = {}
    global_streak = 0
    for t in trades:
        sym = str(t.get("symbol") or "").upper()
        if not sym:
            continue
        pnl = float(t.get("pnl") or 0)
        d = str(t.get("date") or today)
        st = symbols.setdefault(sym, {
            "trades": 0, "wins": 0, "losses": 0, "pnl": 0.0,
            "consecutive_losses": 0, "cooldown_until": None, "score": 0.0,
        })
        st["trades"] += 1
        st["pnl"] = round(st["pnl"] + pnl, 2)
        if pnl > 0:
            st["wins"] += 1
            st["consecutive_losses"] = 0
            st["cooldown_until"] = None
            global_streak = 0
        elif pnl < 0:
            st["losses"] += 1
            st["consecutive_losses"] += 1
            global_streak += 1
            if st["consecutive_losses"] >= 2:
                try:
                    until = (datetime.date.fromisoformat(d) + datetime.timedelta(days=COOLDOWN_DAYS)).isoformat()
                except ValueError:
                    until = today
                st["cooldown_until"] = until

    for st in symbols.values():
        wr = (st["wins"] / st["trades"]) if st["trades"] else 0.5
        st["score"] = round((wr - 0.5) * 100 + (st["pnl"] / 500.0), 2)

    risk_mult = 0.5 if global_streak >= 2 else 1.0
    cooled = [s for s, st in sorted(symbols.items()) if st["cooldown_until"] and st["cooldown_until"] > today]
    learning = {
        "updated_date": today,
        "total_trades": len(trades),
        "global_loss_streak": global_streak,
        "risk_multiplier": risk_mult,
        "reason": f"Drawdown throttle active ({global_streak} consecutive losses)" if risk_mult < 1.0 else "Normal sizing (100%)",
        "cooldown_symbols": cooled,
        "symbols": symbols,
    }
    _write_json(os.path.join(trader_dir, "state", "learning.json"), learning)
    return learning


def rank_hits(hits, learning, today=None):
    """Filter out symbols in cooldown and sort remaining hits by learned score."""
    today = today or datetime.date.today().isoformat()
    syms = (learning or {}).get("symbols") or {}
    eligible = []
    for idx, h in enumerate(hits):
        sym = str(h.get("symbol") or "").upper()
        if not sym:
            continue
        st = syms.get(sym) or {}
        cd = st.get("cooldown_until")
        if cd and cd > today:
            continue
        eligible.append((float(st.get("score") or 0.0), -idx, h))
    eligible.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return [x[2] for x in eligible]


def effective_config_path(trader_dir=TRADER, learning=None):
    """Return trader/config.json, or a throttled copy when risk_multiplier < 1.0."""
    cfg_path = os.path.join(trader_dir, "config.json")
    mult = float((learning or {}).get("risk_multiplier") or 1.0)
    if mult >= 1.0:
        return cfg_path
    cfg = _read_json(cfg_path, {}) or {}
    eff = dict(cfg)
    if eff.get("max_loss_per_trade_usd") is not None:
        eff["max_loss_per_trade_usd"] = round(float(eff["max_loss_per_trade_usd"]) * mult, 2)
    eff_path = os.path.join(trader_dir, "state", "effective_config.json")
    _write_json(eff_path, eff)
    return eff_path
