"""Shared setup of the spread past-data test's tests (plan 44, chunk 44.10): made-up bars, a fake config, a temp results folder.

Nothing here reads a real price file. The config files read are the repo's config (limits, the pot's numbers, the options
model), never data."""
import math
import os
from datetime import date

from engine.governor import load_limits
from engine.options import load_options_config
from engine.spreadtest import runner
from helpers import ROOT
from synth import make_bars, weekdays, write_csv

START = date(2023, 1, 3)
DAYS = weekdays(START, 330)
SPREAD = {"leg_half_width_usd": 0.02, "leg_half_width_frac": 0.03}      # made up: the measured numbers are not in the repo


def options_cfg(spread=SPREAD):
    cfg = load_options_config(os.path.join(ROOT, "config", "options.yaml"))
    cfg.pop("spread", None)
    if spread is not None:
        cfg["spread"] = dict(spread)
    return cfg


def base_limits():
    return load_limits(os.path.join(ROOT, "config", "limits.yaml"))


def pot(**kw):
    d = runner.load_pot(os.path.join(ROOT, "config", "options_spread.yaml"))
    d.update(kw)
    return d


def closes(base, drift, amp, n=None, phase=0.0):
    return [base + drift * i + amp * math.sin(i * 0.35 + phase) + 0.4 * math.sin(i * 2.1) for i in range(n or len(DAYS))]


def series():
    return {"SPY": closes(400, 0.2, 8), "QQQ": closes(350, 0.15, 9, phase=0.5), "IWM": closes(190, 0.05, 5, phase=1.0)}


def bars(days=None, ser=None):
    days = days or DAYS
    ser = ser or series()
    return {s: make_bars(days, c[:len(days)], symbol=s) for s, c in ser.items()}


def write_raw(folder, days=None, ser=None, adjustment="raw", last_date=None):
    """The raw folder's shape: `<sym>_daily.csv` and `<sym>_daily.meta.json` for each ETF."""
    import json
    days = days or DAYS
    ser = ser or series()
    os.makedirs(folder, exist_ok=True)
    for s, c in ser.items():
        write_csv(folder / f"{s.lower()}_daily.csv", days, c[:len(days)])
        meta = {"adjustment": adjustment, "last_date": (last_date or days[-1]).isoformat(), "symbol": s}
        (folder / f"{s.lower()}_daily.meta.json").write_text(json.dumps(meta))
