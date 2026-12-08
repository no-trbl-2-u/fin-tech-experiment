"""Clean-room daily-bar simulator, written from the specs only (phase 1, blind).

Specs: docs/specs/sim-broker.md, strategies.md, backtest-metrics.md, governor.md,
data-clock-gate.md, grid.md, loop-log.md (Sharpe), config/costs.yaml, config/limits.yaml.
Choices where the specs are silent are numbered A1.. in ../AMBIGUITIES.md.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date
import os

# Engine-behaviour switches (phase 3). Default: my spec reading. "1" = engine's choice.
FLAG = {k: os.environ.get(k, "0") == "1" for k in ("CLIP", "OPEN_MARK", "SELL_ROUND", "EST_CLOSE")}

# ---------------------------------------------------------------- bars


@dataclass
class Bar:
    date: date
    open: float
    high: float
    low: float
    close: float
    volume: float


# ---------------------------------------------------------------- strategies
# target_weights(bars, ctx) -> {symbol: weight}; bars are the visible bars only
# (closes up to and including today's). ctx has is_month_end / is_week_end for
# the latest visible bar.


@dataclass
class Ctx:
    is_month_end: bool
    is_week_end: bool


def _month_end_closes(bars, ctx):
    """Closes of completed months: last bar of each calendar month. The running
    month (that of the latest bar) counts only when ctx.is_month_end (A6)."""
    out = []  # (year, month, close)
    for b in bars:
        key = (b.date.year, b.date.month)
        if out and out[-1][0] == key:
            out[-1] = (key, b.close)
        else:
            out.append((key, b.close))
    if out and not ctx.is_month_end:
        out = out[:-1]
    return out


def _week_end_closes(bars, ctx):
    out = []
    for b in bars:
        iso = b.date.isocalendar()
        key = (iso[0], iso[1])
        if out and out[-1][0] == key:
            out[-1] = (key, b.close)
        else:
            out.append((key, b.close))
    if out and not ctx.is_week_end:
        out = out[:-1]
    return out


class BuyAndHold:
    def __init__(self, symbol):
        self.symbol = symbol

    def target_weights(self, bars, ctx):
        return {self.symbol: 1.0}


class TrendSMA:
    """Faber: month-end close strictly above the mean of the last `months`
    month-end closes (itself included) -> 1.0, else 0.0."""

    def __init__(self, symbol, months=10):
        self.symbol, self.months = symbol, months

    def target_weights(self, bars, ctx):
        me = _month_end_closes(bars, ctx)
        if len(me) < self.months:
            return {self.symbol: 0.0}
        last = [c for _, c in me[-self.months:]]
        avg = sum(last) / len(last)
        return {self.symbol: 1.0 if last[-1] > avg else 0.0}


class TrendSMAWeekly:
    """Trend rule on completed ISO-week closes (grid.md:17), weeks default 40 (A8)."""

    def __init__(self, symbol, weeks=40):
        self.symbol, self.weeks = symbol, weeks

    def target_weights(self, bars, ctx):
        we = _week_end_closes(bars, ctx)
        if len(we) < self.weeks:
            return {self.symbol: 0.0}
        last = [c for _, c in we[-self.weeks:]]
        avg = sum(last) / len(last)
        return {self.symbol: 1.0 if last[-1] > avg else 0.0}


class TSMOM:
    """Time-series momentum (A9: no spec text): latest completed month-end close
    over the month-end close `months` calendar months earlier, minus 1; hold when
    strictly above 0, else cash; a missing month at either end is cash."""

    def __init__(self, symbol, months=12):
        self.symbol, self.months = symbol, months

    def target_weights(self, bars, ctx):
        me = _month_end_closes(bars, ctx)
        if not me:
            return {self.symbol: 0.0}
        (y, m), c_now = me[-1]
        mm = y * 12 + (m - 1) - self.months
        key = (mm // 12, mm % 12 + 1)
        look = dict(me)
        if key not in look:
            return {self.symbol: 0.0}
        r = c_now / look[key] - 1.0
        return {self.symbol: 1.0 if r > 0 else 0.0}


class TrendSMADaily:
    def __init__(self, symbol, days=200):
        self.symbol, self.days = symbol, days

    def target_weights(self, bars, ctx):
        if len(bars) < self.days:
            return {self.symbol: 0.0}
        last = [b.close for b in bars[-self.days:]]
        avg = sum(last) / len(last)
        return {self.symbol: 1.0 if last[-1] > avg else 0.0}


class VolTarget:
    """Wraps a rule: weight x min(1, floor((target / realised vol) / step) * step).
    Realised vol = sample sd of the last `lookback` daily close-to-close returns
    ending at the last completed ISO week, x sqrt(252). Fewer than lookback+1
    closes in completed weeks -> 0 (A10, A11, A12)."""

    def __init__(self, base, target=0.15, lookback=21, step=0.25):
        self.base, self.target, self.lookback, self.step = base, target, lookback, step

    def _scale(self, bars, ctx):
        if ctx.is_week_end:
            done = bars
        else:
            wk = bars[-1].date.isocalendar()[:2]
            done = [b for b in bars if b.date.isocalendar()[:2] != wk]
        if len(done) < self.lookback + 1:
            return 0.0
        closes = [b.close for b in done[-(self.lookback + 1):]]
        rets = [closes[i + 1] / closes[i] - 1 for i in range(self.lookback)]
        mu = sum(rets) / len(rets)
        var = sum((r - mu) ** 2 for r in rets) / (len(rets) - 1)
        vol = math.sqrt(var) * math.sqrt(252)
        if vol <= 0:
            return 1.0
        raw = self.target / vol
        scaled = math.floor(raw / self.step + 1e-12) * self.step
        return max(0.0, min(1.0, scaled))

    def target_weights(self, bars, ctx):
        w = self.base.target_weights(bars, ctx)
        s = self._scale(bars, ctx)
        return {k: v * s for k, v in w.items()}


# ---------------------------------------------------------------- governor


def governor_check(order, state, limits):
    """Subset of docs/specs/governor.md rules that can fire in a SimBroker run
    with no Safety (A14). Returns list of reasons."""
    reasons = []
    sym, side, qty, px = order["symbol"], order["side"], order["qty"], order["est_price"]
    held = state["positions"].get(sym, 0.0)
    reducing = side == "sell" and qty <= held
    opening = not reducing
    eq = state["equity"]
    if order["asset_class"] not in limits["allowed_asset_classes"]:
        reasons.append("asset class")
    blocked = {s.upper() for s in limits.get("blocked_symbols", [])} | {"ANT"}
    if sym.upper() in blocked:
        reasons.append("blocked")
    if side == "sell" and qty > held and not limits["allow_short"]:
        reasons.append("short")
    if state["cumulative_loss_usd"] >= limits["permanent_stop_usd"] and opening:
        reasons.append("permanent stop")
    if "daily_loss_stop_pct" in limits:
        stop = limits["daily_loss_stop_pct"] / 100.0 * eq
    else:
        stop = limits["daily_loss_stop_usd"]
    if state["today_loss_usd"] >= stop and opening:
        reasons.append("daily loss stop")
    notional = qty * px
    if opening:
        if "max_order_pct" in limits:
            if notional > limits["max_order_pct"] / 100.0 * eq:
                reasons.append("max_order_pct")
        elif notional > limits["max_order_usd"]:
            reasons.append("max_order_usd")
    if side == "buy":
        exempt = (order["asset_class"] == "us_equity" and sym in limits.get("index_etf_symbols", [])) or (
            order["asset_class"] == "crypto" and sym in limits.get("crypto_exempt_symbols", []))
        cap = 100.0 if exempt else limits["max_position_pct"]
        if eq == 0 or (held + qty) * px > cap / 100.0 * eq:
            reasons.append("position cap")
    if state["orders_today"] >= limits["max_orders_per_day"]:
        reasons.append("orders per day")
    return reasons


# ---------------------------------------------------------------- broker


def _round_down(x, nd=6):
    f = 10 ** nd
    return math.floor(x * f + 1e-6) / f  # M1 fix: absorb float noise of 6-decimal differences


class Broker:
    def __init__(self, cash, costs, limits, fractional=True, asset_class="us_equity"):
        self.start_cash = float(cash)
        self.cash = float(cash)
        self.costs, self.limits = costs, limits
        self.fractional, self.asset_class = fractional, asset_class
        self.pos = {}
        self.marks = {}
        self.avg_cost = {}
        self.realised = 0.0
        self.fills, self.refusals = [], []
        self.session = None
        self.session_open = {}
        self.session_start_equity = None
        self.orders_today = 0

    def _c(self):
        if self.asset_class == "crypto":
            return self.costs["crypto"]
        return self.costs

    def sizing_buffer(self):
        c = self._c()
        b = (c["half_spread_bps"] + c["slippage_bps"]) / 1e4
        if self.asset_class == "crypto":
            b += c["fee_taker_bps"] / 1e4
        return b

    def equity(self):
        return self.cash + sum(q * self.marks[s] for s, q in self.pos.items())

    def begin_session(self, d, opens):
        self.session = d
        self.session_open = dict(opens)
        self.orders_today = 0
        self.session_start_equity = self.equity()  # A15: marks are last closes
        if FLAG["OPEN_MARK"]:
            for k in self.pos:
                self.marks[k] = opens[k]

    def mark(self, closes):
        self.marks.update(closes)

    def submit(self, o):
        # broker-side rounding and $1 floor before the governor
        if self.fractional:
            o["qty"] = _round_down(o["qty"], 6)
        if o["qty"] * o["est_price"] < 1.0:
            self.refusals.append((self.session, "broker", "under $1", o))
            return None
        if o["signal_date"] >= self.session:
            self.refusals.append((self.session, "broker", "bad fill bar", o))
            return None
        eq = self.equity()
        state = dict(positions=dict(self.pos), equity=eq, cash=self.cash,
                     cumulative_loss_usd=max(0.0, self.start_cash - eq),
                     today_loss_usd=max(0.0, self.session_start_equity - eq),
                     orders_today=self.orders_today)
        r = governor_check(o, state, self.limits)
        if r:
            self.refusals.append((self.session, "governor", ";".join(r), o))
            return None
        self.orders_today += 1
        c = self._c()
        bps = (c["half_spread_bps"] + c["slippage_bps"]) / 1e4
        op = self.session_open[o["symbol"]]
        sym, q = o["symbol"], o["qty"]
        if o["side"] == "buy":
            price = op * (1 + bps)
            fee = c.get("commission_usd", 0.0) if self.asset_class != "crypto" else q * price * c["fee_taker_bps"] / 1e4
            cost = q * price + fee
            if FLAG["CLIP"] and cost > self.cash and self.cash > fee:
                aff = math.floor((self.cash - fee) / price * 1e6) / 1e6
                if aff > 0:
                    q = aff
                    cost = q * price + fee
            if cost > self.cash + 1e-12:
                self.refusals.append((self.session, "broker", "no cash", o))
                return None
            held = self.pos.get(sym, 0.0)
            self.avg_cost[sym] = (self.avg_cost.get(sym, 0.0) * held + q * price + fee) / (held + q)
            self.cash -= cost
            self.pos[sym] = round(held + q, 9)
        else:
            held = self.pos.get(sym, 0.0)
            if q > held + 1e-12:
                self.refusals.append((self.session, "broker", "no shares", o))
                return None
            price = op * (1 - bps)
            fee = c.get("commission_usd", 0.0) if self.asset_class != "crypto" else q * price * c["fee_taker_bps"] / 1e4
            self.cash += q * price - fee
            self.realised += q * (price - self.avg_cost.get(sym, 0.0)) - fee
            self.pos[sym] = round(held - q, 9)
            if self.pos[sym] == 0:
                del self.pos[sym]
        self.marks.setdefault(sym, op)
        f = dict(date=self.session, symbol=sym, side=o["side"], qty=q, price=price, fee=fee)
        self.fills.append(f)
        return f


# ---------------------------------------------------------------- order runner


def weights_to_orders(weights, broker, last_close, signal_date, buffer=0.005):
    """Sells first; qty = weight x equity / (close x (1 + buffer + costs)) minus held."""
    b = buffer + broker.sizing_buffer()
    eq = broker.equity()
    sells, buys = [], []
    for sym, w in weights.items():
        if not (0.0 <= w <= 1.0):
            raise ValueError("weight")
        px = last_close[sym] * (1 + b)
        est = last_close[sym] if FLAG["EST_CLOSE"] else px
        held = broker.pos.get(sym, 0.0)
        if w == 0.0:
            if held > 0:
                if held * est >= 1.0:
                    sells.append(dict(symbol=sym, side="sell", qty=held, est_price=est))
            continue
        target = w * eq / px
        if FLAG["SELL_ROUND"]:
            target = _round_down(target, 6)
        diff = target - held
        if broker.fractional:
            qty = _round_down(abs(diff), 6)
        else:
            qty = float(math.floor(abs(diff)))
        if qty <= 0 or qty * est < 1.0:
            continue
        (buys if diff > 0 else sells).append(dict(symbol=sym, side="buy" if diff > 0 else "sell", qty=qty, est_price=est))
    out = []
    for o in sells + buys:
        o.update(asset_class=broker.asset_class, order_type="market", signal_date=signal_date)
        out.append(o)
    return out


# ---------------------------------------------------------------- backtest loop


def run(strategy, bars_by_sym, cash=2000.0, costs=None, limits=None, asset_class="us_equity"):
    """bars_by_sym: {symbol: [Bar]} with identical dates. Returns dict."""
    syms = list(bars_by_sym)
    n = len(bars_by_sym[syms[0]])
    broker = Broker(cash, costs, limits, asset_class=asset_class)
    pending = []
    prev_w = None
    daily = []
    for i in range(n):
        d = bars_by_sym[syms[0]][i].date
        broker.begin_session(d, {s: bars_by_sym[s][i].open for s in syms})
        for o in pending:
            broker.submit(dict(o))
        pending = []
        closes = {s: bars_by_sym[s][i].close for s in syms}
        broker.mark(closes)
        daily.append(dict(date=d, cash=broker.cash, pos=dict(broker.pos), equity=broker.equity()))
        if i + 1 < n:
            nd = bars_by_sym[syms[0]][i + 1].date
            me = (nd.year, nd.month) != (d.year, d.month)
            we = nd.isocalendar()[:2] != d.isocalendar()[:2]
        else:
            me = we = False  # A7
        vis = bars_by_sym[syms[0]][: i + 1]
        w = strategy.target_weights(vis, Ctx(me, we))
        if w != prev_w:
            pending = weights_to_orders(w, broker, closes, d)
            prev_w = w
    return dict(daily=daily, fills=broker.fills, refusals=broker.refusals,
                realised=broker.realised, dropped=pending)
