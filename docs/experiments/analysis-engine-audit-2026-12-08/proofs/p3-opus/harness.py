"""Synthetic bars + helpers for forward_sim tests. No real data."""
import json, math, sys, os
from datetime import date, timedelta, datetime, timezone
from pathlib import Path
sys.path.insert(0, "scripts")
import forward_sim as fs
from engine.broker import load_costs
from engine.governor import load_limits

ROOT = Path(".")
LIMITS = load_limits(str(ROOT / "config/limits.yaml"))
COSTS = load_costs(str(ROOT / "config/costs.yaml"))

def weekdays(a, b, skip=()):
    d, out = a, []
    while d <= b:
        if d.weekday() < 5 and d not in skip:
            out.append(d)
        d += timedelta(days=1)
    return out

def write(dirp, sym, days, drift=0.0004, base=100.0, amp=0.01, seed=1, meta=True, adjustment="all", price_fn=None):
    dirp = Path(dirp); dirp.mkdir(parents=True, exist_ok=True)
    rows = ["date,open,high,low,close,volume"]
    p = base
    for i, d in enumerate(days):
        if price_fn:
            o, c = price_fn(i, d)
        else:
            o = p * (1 + amp * math.sin(i * 0.7 + seed) * 0.3)
            c = o * (1 + drift + amp * math.sin(i * 1.3 + seed * 2))
            p = c
        rows.append(f"{d.isoformat()},{o:.4f},{max(o,c)*1.001:.4f},{min(o,c)*0.999:.4f},{c:.4f},1000")
    (dirp / f"{sym.replace('/','_')}.csv").write_text("\n".join(rows) + "\n")
    if meta:
        (dirp / f"{sym.replace('/','_')}.meta.json").write_text(json.dumps(
            {"symbol": sym, "asset_class": "us_equity", "feed": "iex", "adjustment": adjustment}))

def now_after(d):
    return datetime(d.year, d.month, d.day, 23, 0, tzinfo=timezone.utc)
