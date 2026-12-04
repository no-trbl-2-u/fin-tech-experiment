"""Backtest loop (ROADMAP build order steps 4-5 joined).

run(strategy, bars, broker, ledger, start, end) -> list[EquityPoint]

For each session date D in [start, end], in this order:
 1. broker.begin_session(bar D): the open of D becomes the fill price.
 2. Submit the orders decided at the previous close (signal_date < D).
 3. mark_close(bar D) and record equity at the close.
 4. At D's close, now = bar D's known_at. The strategy sees ONLY gate.visible(now)
    and returns target weights. If they differ from the last weights, orders are
    sized from the close and held for the next session's open.
So a signal never fills on its own bar. Orders still pending after the last session
are dropped (noted in the ledger). A refused or rejected order is not retried.

asset_class="crypto" stamps crypto orders (24/7 bars, see engine.data); fractional=True
(default) sizes in fractional qty, fractional=False in whole shares (us_equity only).
Sizing buffer = 0.5% (gap allowance) plus broker.sizing_buffer(asset_class) when the broker
has it (SimBroker: modelled spread, slippage and crypto fee), so a fully invested buy still
fits in cash once costs are charged.
Orders skipped for being under $1 notional are written to the ledger as notes.

`bars` is the market feed the runner steps through; strategy code never touches it.
Month-end flag: the next session date in `bars` falls in a different month
(calendar knowledge only; the final bar is never flagged).
"""
from dataclasses import dataclass
from datetime import date

from engine.data import ClockGate
from engine.strategies import Context, weights_to_orders


@dataclass(frozen=True)
class EquityPoint:
    date: date
    equity: float


def run(strategy, bars, broker, ledger, start, end, asset_class="us_equity", fractional=True):
    gate = ClockGate(bars)
    all_dates = [b.date for b in bars]
    nxt = {d: all_dates[i + 1] for i, d in enumerate(all_dates[:-1])}
    extra_buffer = getattr(broker, "sizing_buffer", lambda ac: 0.0)(asset_class)
    curve, pending, last_targets = [], [], None
    sessions = [b for b in bars if start <= b.date <= end]
    if not sessions:
        raise ValueError("no sessions between start and end")
    for bar in sessions:
        broker.begin_session(bar)
        for order in pending:
            broker.submit(order)
        pending = []
        broker.mark_close(bar)
        curve.append(EquityPoint(bar.date, broker.equity()))

        visible = gate.visible(bar.known_at)
        n = nxt.get(bar.date)
        ctx = Context(bar.known_at,
                      n is not None and (n.year, n.month) != (bar.date.year, bar.date.month),
                      n is not None and n.isocalendar()[:2] != bar.date.isocalendar()[:2])
        targets = strategy.target_weights(visible, ctx)
        if targets != last_targets:
            ledger.append("decision", {"sim_date": bar.date.isoformat(), "targets": targets,
                                       "strategy": type(strategy).__name__})
            latest = gate.latest(bar.known_at)     # single-symbol feed
            prices = {latest.symbol: latest.close}
            pending = weights_to_orders(
                targets, broker.positions(), broker.equity(), prices, bar.date,
                fractional=fractional, asset_class=asset_class, buffer=0.005 + extra_buffer,
                on_skip=lambda info, d=bar.date: ledger.append(
                    "note", {"msg": "order skipped", "sim_date": d.isoformat(), **info}))
            last_targets = dict(targets)
    if pending:
        ledger.append("note", {"msg": "orders pending after last session were dropped",
                               "count": len(pending), "sim_date": sessions[-1].date.isoformat()})
    return curve
