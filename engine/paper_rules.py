"""Paper-trading rules file (ADR-0030): which strategy the paper bot runs.

Claude may change this file freely, at least daily. The paper bot reads it at each session.
Live trading never reads it (owner arms live by ADR).

    symbol: QQQ                # one symbol, us_equity
    strategy: buyhold          # buyhold | trend | trend_weekly | tsmom
    months: 10                 # trend / tsmom only
    weeks: 26                  # trend_weekly only
    vol_target: 0.15           # optional, 0 < x <= 2 (VolTarget, Moreira & Muir 2017)
    set_on: 2026-12-04
    set_by: claude
    reason: one line
"""
from datetime import date

import yaml

from engine.strategies import TSMOM, BuyAndHold, TrendSMA, TrendSMAWeekly, VolTarget

STRATEGIES = {"buyhold", "trend", "trend_weekly", "tsmom"}
KEYS = {"symbol", "strategy", "months", "weeks", "vol_target", "set_on", "set_by", "reason"}


class RulesError(ValueError):
    pass


def check(r):
    if not isinstance(r, dict):
        raise RulesError("rules must be a mapping")
    extra = set(r) - KEYS
    if extra:
        raise RulesError(f"unknown keys: {sorted(extra)}")
    for k in ("symbol", "strategy", "set_on", "reason"):
        if k not in r:
            raise RulesError(f"missing {k}")
    sym = r["symbol"]
    if not isinstance(sym, str) or not sym.isalpha() or not sym.isupper() or len(sym) > 5:
        raise RulesError("symbol: one US equity ticker, capitals only")
    if r["strategy"] not in STRATEGIES:
        raise RulesError(f"strategy must be one of {sorted(STRATEGIES)}")
    for k, lo, hi in (("months", 1, 24), ("weeks", 1, 104)):
        if k in r and (isinstance(r[k], bool) or not isinstance(r[k], int) or not lo <= r[k] <= hi):
            raise RulesError(f"{k} must be an integer {lo}-{hi}")
    if "vol_target" in r:
        v = r["vol_target"]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 < v <= 2:
            raise RulesError("vol_target must be > 0 and <= 2")
    if not isinstance(r["set_on"], date):
        raise RulesError("set_on must be a date")
    return r


def load(path):
    with open(path) as f:
        return check(yaml.safe_load(f))


def build(r):
    s, n = r["symbol"], r["strategy"]
    if n == "buyhold":
        strat = BuyAndHold(s)
    elif n == "trend":
        strat = TrendSMA(s, r.get("months", 10))
    elif n == "tsmom":
        strat = TSMOM(s, r.get("months", 12))
    else:
        strat = TrendSMAWeekly(s, r.get("weeks", 40))
    if "vol_target" in r:
        strat = VolTarget(strat, target=float(r["vol_target"]))
    return strat


def label(r):
    n = {"buyhold": "hold", "trend": f"trend {r.get('months', 10)}m", "tsmom": f"momentum {r.get('months', 12)}m",
         "trend_weekly": f"weekly {r.get('weeks', 40)}"}[r["strategy"]]
    return f"{r['symbol']} {n}" + (f" + vol target {r['vol_target']:.0%}" if "vol_target" in r else "")
