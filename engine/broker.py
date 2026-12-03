"""Broker interface and the simulated broker (ROADMAP build order step 3).

Broker protocol: submit(order) -> Fill | Rejection (| Pending for live-like brokers),
positions(), cash(), equity().

SimBroker rules:
- Every order goes through engine.governor.check first. Governor refusals, broker
  rejections, accepted orders and fills are all written to the ledger.
- Fills happen at the OPEN of the bar the runner has begun (begin_session), never
  the bar that produced the signal: an order must carry signal_date and the fill bar
  must be strictly later, or it is rejected.
- Cost: buys fill at open * (1 + (half_spread + slippage) bps), sells at
  open * (1 - ...). Optional flat commission per order. Values from config/costs.yaml
  (placeholders, sources TBD).
- Long only, whole or fractional qty, no margin: insufficient cash or shares is a rejection.
- Realised P&L uses average cost, net of commission, recorded on each sell fill.
- Tax: a flat short-term rate (TBD-owner) applied to net positive realised P&L in
  tax_report() ONLY. It never touches cash or equity, so metrics are pre-tax and
  the tax estimate is reported beside them. No loss carry-forward, no wash sales,
  no long-term rate: all simplifications.
- Governor account state: cumulative_loss = max(0, deposits - equity) (realised plus
  unrealised, ADR-0005); today_loss = max(0, equity at session start - equity);
  orders_today counts orders that passed the governor on the current session date.
- Equity is marked at the last known price: the open when a session begins, the close
  after mark_close().
"""
import math
from dataclasses import asdict, dataclass
from datetime import date
from typing import Optional, Protocol, Union

from engine.governor import check


class BrokerError(Exception):
    pass


@dataclass(frozen=True)
class Order:
    symbol: str
    side: str                       # "buy" | "sell"
    qty: float
    est_price: Optional[float] = None   # last known price, used by the governor
    asset_class: str = "us_equity"
    order_type: str = "market"
    signal_date: Optional[date] = None  # date of the bar that produced the signal

    def to_governor(self):
        return {"symbol": self.symbol, "asset_class": self.asset_class, "side": self.side,
                "qty": self.qty, "est_price": self.est_price, "order_type": self.order_type}

    def to_payload(self):
        d = asdict(self)
        d["signal_date"] = self.signal_date.isoformat() if self.signal_date else None
        return d


@dataclass(frozen=True)
class Fill:
    symbol: str
    side: str
    qty: float
    price: float
    fee: float
    date: date
    realised_pnl: float = 0.0
    order_id: Optional[str] = None


@dataclass(frozen=True)
class Rejection:
    source: str                     # "governor" | "broker" | "alpaca"
    reasons: tuple


@dataclass(frozen=True)
class Pending:
    """Order accepted by a live-like broker but not yet filled."""
    order_id: str
    status: str


class Broker(Protocol):
    def submit(self, order: Order) -> Union[Fill, Rejection, Pending]: ...
    def positions(self) -> dict: ...
    def cash(self) -> float: ...
    def equity(self) -> float: ...


def _fnn(x, name):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or x < 0:
        raise BrokerError(f"{name} must be a non-negative number")
    return float(x)


def validate_costs(d):
    if not isinstance(d, dict):
        raise BrokerError("costs must be a mapping")
    for k in ("half_spread_bps", "slippage_bps", "commission_usd", "short_term_tax_rate"):
        if k not in d:
            raise BrokerError(f"missing cost key: {k}")
        _fnn(d[k], k)
    if d["short_term_tax_rate"] > 1:
        raise BrokerError("short_term_tax_rate must be <= 1")
    return d


def load_costs(path):
    """Load and validate config/costs.yaml. Raises BrokerError on any problem."""
    try:
        import yaml
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except Exception as e:
        raise BrokerError(f"cannot load costs: {e}")
    return validate_costs(data)


class SimBroker:
    def __init__(self, starting_cash, limits, costs, ledger):
        self._start = _fnn(starting_cash, "starting_cash")
        if self._start <= 0:
            raise BrokerError("starting_cash must be positive")
        self._limits, self._costs, self._ledger = limits, validate_costs(costs), ledger
        self._cash = self._start
        self._pos = {}          # symbol -> qty
        self._avg = {}          # symbol -> average cost per share (fees included)
        self._marks = {}        # symbol -> last known price
        self._bars = {}         # symbol -> bar of the session in progress
        self._today = None
        self._day_start_equity = self._start
        self._orders_today = 0
        self._realised = 0.0
        self._n_fills = 0
        self._n_refusals = 0

    # -- state --------------------------------------------------------------
    def positions(self):
        return {s: q for s, q in self._pos.items() if q > 0}

    def cash(self):
        return self._cash

    def equity(self):
        total = self._cash
        for s, q in self._pos.items():
            if q > 0:
                if s not in self._marks:
                    raise BrokerError(f"no mark for held symbol {s}")
                total += q * self._marks[s]
        return total

    def _gov_state(self):
        eq = self.equity()
        return {"equity": eq, "cash": self._cash, "positions": self.positions(),
                "cumulative_loss_usd": max(0.0, self._start - eq),
                "today_loss_usd": max(0.0, self._day_start_equity - eq),
                "orders_today": self._orders_today}

    @property
    def starting_cash(self):
        return self._start

    @property
    def n_fills(self):
        return self._n_fills

    @property
    def n_refusals(self):
        return self._n_refusals

    @property
    def realised_pnl(self):
        return self._realised

    def tax_report(self):
        """Reporting only: flat short-term rate on net positive realised P&L (TBD-owner)."""
        rate = self._costs["short_term_tax_rate"]
        tax = rate * max(0.0, self._realised)
        return {"realised_pnl": self._realised, "short_term_tax_rate": rate,
                "estimated_tax": tax, "realised_pnl_after_tax": self._realised - tax}

    # -- time ---------------------------------------------------------------
    def begin_session(self, bar):
        """The runner calls this at the open of `bar`. Orders submitted now fill at bar.open."""
        if self._today is not None and bar.date < self._today:
            raise BrokerError("sessions must move forward")
        if bar.date != self._today:
            self._day_start_equity = self.equity()
            self._orders_today = 0
            self._today = bar.date
        self._bars = {k: v for k, v in self._bars.items() if v.date == bar.date}
        self._bars[bar.symbol] = bar
        self._marks[bar.symbol] = bar.open

    def mark_close(self, bar):
        self._marks[bar.symbol] = bar.close

    # -- orders -------------------------------------------------------------
    def _refuse(self, source, reasons, order):
        self._n_refusals += 1
        self._ledger.append("refusal", {"source": source, "reasons": list(reasons),
                                        "order": order.to_payload(),
                                        "sim_date": self._today.isoformat() if self._today else None})
        return Rejection(source, tuple(reasons))

    def submit(self, order):
        try:
            gov_order = order.to_governor()
            if gov_order["est_price"] is None and order.symbol in self._marks:
                gov_order["est_price"] = self._marks[order.symbol]
            decision = check(gov_order, self._gov_state(), self._limits)
        except Exception as e:  # fail closed
            return self._refuse("governor", [f"error before check: {type(e).__name__}: {e}"], order)
        if not decision.allowed:
            return self._refuse("governor", decision.reasons, order)
        self._orders_today += 1
        self._ledger.append("order", {"order": order.to_payload(), "sim_date": self._today.isoformat()})

        bar = self._bars.get(order.symbol)
        if bar is None or self._today is None:
            return self._refuse("broker", ["no session in progress for this symbol"], order)
        if order.signal_date is None or bar.date <= order.signal_date:
            return self._refuse("broker", ["fill bar must be later than the signal bar"], order)
        c = self._costs
        adj = (c["half_spread_bps"] + c["slippage_bps"]) / 10_000.0
        price = bar.open * (1 + adj if order.side == "buy" else 1 - adj)
        fee = c["commission_usd"]
        held = self._pos.get(order.symbol, 0.0)
        pnl = 0.0
        if order.side == "buy":
            cost = order.qty * price + fee
            if cost > self._cash:
                return self._refuse("broker", ["insufficient cash"], order)
            self._cash -= cost
            self._avg[order.symbol] = (self._avg.get(order.symbol, 0.0) * held + cost) / (held + order.qty)
            self._pos[order.symbol] = held + order.qty
        else:
            if order.qty > held:
                return self._refuse("broker", ["insufficient shares (no shorting)"], order)
            proceeds = order.qty * price - fee
            pnl = proceeds - self._avg[order.symbol] * order.qty
            self._cash += proceeds
            self._pos[order.symbol] = held - order.qty
            if self._pos[order.symbol] == 0:
                self._avg.pop(order.symbol, None)
            self._realised += pnl
        self._n_fills += 1
        fill = Fill(order.symbol, order.side, order.qty, price, fee, bar.date, pnl)
        self._ledger.append("fill", {"symbol": fill.symbol, "side": fill.side, "qty": fill.qty,
                                     "price": fill.price, "fee": fill.fee, "bar_open": bar.open,
                                     "date": fill.date.isoformat(), "realised_pnl": pnl,
                                     "signal_date": order.signal_date.isoformat()})
        return fill
