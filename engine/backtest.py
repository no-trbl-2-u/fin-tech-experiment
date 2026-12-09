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

run_multi(strategy, feeds, ...) is the same loop for several symbols (ADR-0028 "bonds when
out"). feeds = {symbol: bars}; the FIRST symbol's dates are the sessions, and every other
feed must have a bar on each of those dates (else DataError: no silent forward-fill). The
strategy sees the visible bars of all symbols, oldest first; prices for sizing are each
symbol's latest visible close.
On a day with both sells and buys (a switch), sells are submitted first; each buy is then
cut to what the cash after those sells pays for at its sized price (noted in the ledger).
In whole-share mode (fractional=False, us_equity) every buy, in run and run_multi alike, is cut to the
whole shares the cash at hand pays for at that session's open plus modelled costs (noted in the ledger),
so a gap up above the 0.5% allowance still buys that session (D31).
A live runner would do the same: wait for the sell fills, then buy. Without this, a gap
down in the sold asset makes the buy exceed 100% of equity and the governor refuses it.
"""
import math
from dataclasses import dataclass, replace
from datetime import date

from engine.data import ClockGate, DataError
from engine.strategies import Context, floor_qty, weights_to_orders


@dataclass(frozen=True)
class EquityPoint:
    date: date
    equity: float


def _whole_buy_fit(order, broker, bar_open, extra_buffer, ledger, d, asset_class="us_equity"):
    """Whole-share mode (us_equity, fractional=False): cut a buy to the whole shares the cash at hand pays
    for at this session's open plus modelled costs, so a gap up or a short sell fill does not make the broker
    refuse the whole buy (D31). Returns the order to submit, or None when not even one share fits."""
    commission = getattr(broker, "commission", lambda ac: 0.0)(asset_class)
    room = math.floor(max(0.0, broker.cash() - commission) / (bar_open * (1 + extra_buffer)))
    if order.qty <= room:
        return order
    ledger.append("note", {"msg": "whole-share buy cut to cash at the open", "sim_date": d.isoformat(),
                           "symbol": order.symbol, "sized_qty": order.qty, "qty": room})
    return replace(order, qty=room) if room > 0 else None


def run(strategy, bars, broker, ledger, start, end, asset_class="us_equity", fractional=True):
    gate = ClockGate(bars)
    all_dates = [b.date for b in bars]
    nxt = {d: all_dates[i + 1] for i, d in enumerate(all_dates[:-1])}
    extra_buffer = getattr(broker, "sizing_buffer", lambda ac: 0.0)(asset_class)
    whole = (not fractional) and asset_class == "us_equity"
    curve, pending, last_targets = [], [], None
    sessions = [b for b in bars if start <= b.date <= end]
    if not sessions:
        raise ValueError("no sessions between start and end")
    for bar in sessions:
        broker.begin_session(bar)
        for order in pending:
            if whole and order.side == "buy":
                order = _whole_buy_fit(order, broker, bar.open, extra_buffer, ledger, bar.date)
                if order is None:
                    continue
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


def run_multi(strategy, feeds, broker, ledger, start, end, asset_class="us_equity", fractional=True):
    if not feeds:
        raise ValueError("feeds: at least one symbol")
    syms = list(feeds)
    gates = {s: ClockGate(b) for s, b in feeds.items()}
    by_date = {s: {b.date: b for b in feeds[s]} for s in syms}
    primary = feeds[syms[0]]
    all_dates = [b.date for b in primary]
    nxt = {d: all_dates[i + 1] for i, d in enumerate(all_dates[:-1])}
    extra_buffer = getattr(broker, "sizing_buffer", lambda ac: 0.0)(asset_class)
    whole = (not fractional) and asset_class == "us_equity"
    curve, pending, last_targets = [], [], None
    sessions = [b.date for b in primary if start <= b.date <= end]
    if not sessions:
        raise ValueError("no sessions between start and end")
    for d in sessions:                             # 27.12: one clock, checked before any order of the run
        for s in syms[1:]:
            b = by_date[s].get(d)
            if b is not None and d in by_date[syms[0]] and b.known_at != by_date[syms[0]][d].known_at:
                raise DataError(f"{s} bar of {d}: known_at {b.known_at.isoformat()} differs from {syms[0]}'s "
                                f"{by_date[syms[0]][d].known_at.isoformat()}; run_multi sizes on one clock "
                                "(feeds on two clocks are not supported)")
    for d in sessions:
        day = []
        for s in syms:
            if d not in by_date[s]:
                raise DataError(f"{s} has no bar on {d} (session of {syms[0]})")
            day.append(by_date[s][d])
        for bar in day:
            broker.begin_session(bar)
        sold = False
        for order in pending:
            if order.side == "sell":
                sold = True
            elif whole:
                order = _whole_buy_fit(order, broker, by_date[order.symbol][d].open, extra_buffer, ledger, d)
                if order is None:
                    continue
            elif sold:
                room = floor_qty(broker.cash() / (order.est_price * (1 + 0.005 + extra_buffer)))
                if order.qty > room:
                    ledger.append("note", {"msg": "switch buy cut to cash after sells", "sim_date": d.isoformat(),
                                           "symbol": order.symbol, "sized_qty": order.qty, "qty": room})
                    if room <= 0:
                        continue
                    order = replace(order, qty=room)
            broker.submit(order)
        pending = []
        for bar in day:
            broker.mark_close(bar)
        curve.append(EquityPoint(d, broker.equity()))

        now = day[0].known_at
        visible = tuple(sorted((b for s in syms for b in gates[s].visible(now)),
                               key=lambda b: (b.date, b.symbol)))
        n = nxt.get(d)
        ctx = Context(now,
                      n is not None and (n.year, n.month) != (d.year, d.month),
                      n is not None and n.isocalendar()[:2] != d.isocalendar()[:2])
        targets = strategy.target_weights(visible, ctx)
        if targets != last_targets:
            ledger.append("decision", {"sim_date": d.isoformat(), "targets": targets,
                                       "strategy": type(strategy).__name__})
            prices = {s: gates[s].latest(now).close for s in syms if gates[s].latest(now)}
            pending = weights_to_orders(
                targets, broker.positions(), broker.equity(), prices, d,
                fractional=fractional, asset_class=asset_class, buffer=0.005 + extra_buffer,
                on_skip=lambda info, dd=d: ledger.append(
                    "note", {"msg": "order skipped", "sim_date": dd.isoformat(), **info}))
            last_targets = dict(targets)
    if pending:
        ledger.append("note", {"msg": "orders pending after last session were dropped",
                               "count": len(pending), "sim_date": sessions[-1].isoformat()})
    return curve
