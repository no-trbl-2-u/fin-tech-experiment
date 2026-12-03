"""Control strategies and the order runner (ROADMAP build order step 5).

A strategy is a small object: target_weights(bars, ctx) -> {symbol: weight}.
`bars` is whatever the ClockGate showed (never the full series); ctx says whether
the latest visible bar is the last session of its month (calendar knowledge from
the runner, not price data). Weights are fractions of equity, 0 <= w, sum <= 1
(long only, no leverage).

- BuyAndHold(symbol): weight 1.0 always.
- TrendSMA(symbol, months=10): Faber rule. At each month-end close, hold if close is
  above the simple average of the last `months` month-end closes (that one included),
  else cash. Stateless: the weight comes from the last COMPLETED month-end, so between
  month-ends it is unchanged and the trade happens at the next session's open. With
  fewer than `months` completed month-ends the answer is cash.
  Limit: a month whose true last session is missing from the data uses its last
  available bar.

weights_to_orders is the small runner step: turns target weights into whole-share
orders against current positions. Sizing uses last close * (1 + buffer) so a gap up
at the open is less likely to overspend cash; any shortfall is a broker rejection.
"""
import math
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from engine.broker import Order


@dataclass(frozen=True)
class Context:
    now: datetime
    is_month_end: bool


class Strategy(Protocol):
    def target_weights(self, bars, ctx: Context) -> dict: ...


class BuyAndHold:
    def __init__(self, symbol):
        self.symbol = symbol

    def target_weights(self, bars, ctx):
        return {self.symbol: 1.0}


class TrendSMA:
    def __init__(self, symbol, months=10):
        if not isinstance(months, int) or isinstance(months, bool) or months < 1:
            raise ValueError("months must be a positive integer")
        self.symbol, self.months = symbol, months

    def month_end_closes(self, bars, ctx):
        """Closes of completed month-ends among the visible bars, oldest first."""
        mine = [b for b in bars if b.symbol == self.symbol]
        last_of = {}
        for b in mine:
            last_of[(b.date.year, b.date.month)] = b
        ends = [last_of[k] for k in sorted(last_of)]
        if ends and not ctx.is_month_end:
            ends = ends[:-1]            # latest month is still running
        return [b.close for b in ends]

    def target_weights(self, bars, ctx):
        closes = self.month_end_closes(bars, ctx)
        if len(closes) < self.months:
            return {self.symbol: 0.0}
        window = closes[-self.months:]
        return {self.symbol: 1.0 if window[-1] > sum(window) / self.months else 0.0}


def weights_to_orders(targets, positions, equity, prices, signal_date, buffer=0.005):
    """Whole-share orders to move from `positions` to `targets`; sells first."""
    if not all(isinstance(w, (int, float)) and math.isfinite(w) and 0 <= w <= 1 for w in targets.values()):
        raise ValueError("weights must be in [0, 1]")
    if sum(targets.values()) > 1 + 1e-9:
        raise ValueError("weights sum above 1 (no leverage)")
    orders = []
    for sym in sorted(set(targets) | set(positions)):
        px = prices.get(sym)
        if px is None or not px > 0:
            raise ValueError(f"no price for {sym}")
        held = positions.get(sym, 0)
        want = math.floor(targets.get(sym, 0.0) * equity / (px * (1 + buffer)))
        delta = want - held
        if delta:
            orders.append(Order(sym, "buy" if delta > 0 else "sell", abs(delta), est_price=px,
                                signal_date=signal_date))
    orders.sort(key=lambda o: o.side != "sell")
    return orders
