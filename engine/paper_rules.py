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
from typing import Callable, NamedTuple

import yaml

from engine.strategies import TSMOM, BuyAndHold, TrendSMA, TrendSMAWeekly, VolTarget


class StrategyType(NamedTuple):
    """One strategy type. `build` and `label` take the rules mapping; `vol_target` is added for all."""
    build: Callable     # rules -> strategy object, before any vol target
    label: Callable     # rules -> the words after the symbol, e.g. "trend 10m"
    keys: tuple = ()    # the keys of its own that it reads, beside symbol and vol_target


# The one place a strategy type is written. Adding a type: docs/specs/strategies.md, "How a type is added".
TABLE = {
    "buyhold": StrategyType(lambda r: BuyAndHold(r["symbol"]), lambda r: "hold"),
    "trend": StrategyType(lambda r: TrendSMA(r["symbol"], r.get("months", 10)),
                          lambda r: f"trend {r.get('months', 10)}m", ("months",)),
    "trend_weekly": StrategyType(lambda r: TrendSMAWeekly(r["symbol"], r.get("weeks", 40)),
                                 lambda r: f"weekly {r.get('weeks', 40)}", ("weeks",)),
    "tsmom": StrategyType(lambda r: TSMOM(r["symbol"], r.get("months", 12)),
                          lambda r: f"momentum {r.get('months', 12)}m", ("months",)),
}
STRATEGIES = TABLE.keys()       # a live view of the table's names; use it as a set
COMMON_KEYS = {"symbol", "strategy", "vol_target", "set_on", "set_by", "reason"}
KEYS = COMMON_KEYS | {k for t in TABLE.values() for k in t.keys}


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
    _type(r)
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


def _type(r):
    """The table entry for the rule's strategy. An unknown name is an error, never another type's rule."""
    n = r["strategy"]
    if not isinstance(n, str) or n not in TABLE:
        raise RulesError(f"strategy must be one of {sorted(TABLE)}")
    return TABLE[n]


def build(r):
    strat = _type(r).build(r)
    if "vol_target" in r:
        strat = VolTarget(strat, target=float(r["vol_target"]))
    return strat


def label(r):
    n = _type(r).label(r)
    return f"{r['symbol']} {n}" + (f" + vol target {r['vol_target']:.0%}" if "vol_target" in r else "")
