"""Published simple rules as fixed baselines to beat (plan/15, docs/specs/strategies.md "Baselines").

BASELINES is a tuple of four fixed entries. The forward simulation (scripts/forward_sim.py) scores
them beside the daily loop's candidates and writes them to the forward file's `baselines` list,
apart from `results`. They are never tuned: each parameter is the one its source published, or
is marked in the spec as having no source. The sources, the links opened and every departure
from a source are in docs/specs/strategies.md, and tests/test_baselines.py pins the values here
to the table there.

This module reads nothing: no rules file, no candidates file, no flag, no setting from outside.
So no edit the daily loop can make changes a baseline or drops one. A baseline is not a paper
rule either: engine.paper_rules.check refuses a `baseline` key, and no id here is a strategy
name there.

- build(id) -> the strategy object. NotBuilt for an id whose strategy has not shipped yet
  (`dual-momentum` and `btc-trend`, until chunk 15.3); KeyError for an id not in the list.
- history_gap(id, bars, start) -> None when the bars reach back far enough for the rule to
  have a signal on `start`, else one line saying what is missing.

Paper simulation only. No baseline sends an order to a broker.
"""
from dataclasses import dataclass
from types import MappingProxyType

from engine.strategies import BuyAndHold, TrendSMA, VolTarget


class NotBuilt(LookupError):
    """The id is in the list but its strategy has not shipped yet."""


@dataclass(frozen=True)
class Baseline:
    id: str
    label: str
    symbols: tuple
    asset_class: str
    parameters: MappingProxyType      # read-only
    built: bool


def _entry(id, label, symbols, asset_class, parameters, built):
    return Baseline(id, label, tuple(symbols), asset_class, MappingProxyType(dict(parameters)), built)


BASELINES = (
    # Faber, "A Quantitative Approach to Tactical Asset Allocation": 10-month average, month-end.
    _entry("spy-trend", "SPY 10-month trend", ("SPY",), "us_equity", {"months": 10}, True),
    # Moreira and Muir, "Volatility Managed Portfolios": the no-leverage variant (weight <= 1).
    _entry("spy-vol-target", "SPY volatility target 15%", ("SPY",), "us_equity",
           {"target": 0.15, "lookback": 21, "step": 0.25, "max_weight": 1.0}, True),
    # Not built: chunk 15.3 wires these two and fills their parameters from their sources.
    _entry("dual-momentum", "Dual momentum SPY, QQQ, IWM or IEF", ("SPY", "QQQ", "IWM", "IEF"), "us_equity", {},
           False),
    _entry("btc-trend", "BTC/USD 200-day trend", ("BTC/USD",), "crypto", {}, False),
)


def _get(id):
    for b in BASELINES:
        if isinstance(id, str) and b.id == id:
            return b
    raise KeyError(f"no baseline {id!r}")


def build(id):
    b = _get(id)
    if not b.built:
        raise NotBuilt(f"baseline {b.id} is not built yet")
    p = b.parameters
    if b.id == "spy-trend":
        return TrendSMA(b.symbols[0], p["months"])
    if b.id == "spy-vol-target":
        if p["max_weight"] != 1.0:      # VolTarget never holds above full weight; the entry must say the same
            raise ValueError("spy-vol-target: max_weight must be 1.0 (no leverage)")
        return VolTarget(BuyAndHold(b.symbols[0]), target=p["target"], lookback=p["lookback"], step=p["step"])
    raise NotBuilt(f"baseline {b.id} has no strategy")


def history_gap(id, bars, start):
    """None if `bars` reach back far enough for baseline `id` to have a signal on `start`.

    Otherwise one line saying what is missing. Only bars of the baseline's own symbol and dated
    before `start` count, and only whole periods the rule can read on `start`:
    - spy-trend: `months` calendar months with a bar, each before the month `start` is in
      (TrendSMA reads completed month-ends only).
    - spy-vol-target: `lookback` + 1 closes in ISO weeks before the week `start` is in
      (VolTarget reads up to the last completed week).
    """
    b = _get(id)
    if not b.built:
        raise NotBuilt(f"baseline {b.id} is not built yet")
    sym, p = b.symbols[0], b.parameters
    mine = [x for x in bars if x.symbol == sym and x.date < start]
    if b.id == "spy-trend":
        have = len({(x.date.year, x.date.month) for x in mine if (x.date.year, x.date.month) < (start.year, start.month)})
        need, unit = p["months"], f"completed months before {start.isoformat()[:7]}"
    else:
        week = tuple(start.isocalendar()[:2])
        have = sum(1 for x in mine if tuple(x.date.isocalendar()[:2]) < week)
        need, unit = p["lookback"] + 1, f"closes in completed weeks before {start.isoformat()}"
    return None if have >= need else f"{sym}: bars too short, {have} of {need} {unit}"
