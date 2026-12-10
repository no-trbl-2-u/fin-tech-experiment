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
  (each one marked there as a source or an assumption). Costs are per asset class: us_equity uses the top-level
  keys (flat commission); crypto uses the `crypto:` section (half_spread_bps,
  slippage_bps, and a TAKER fee of fee_taker_bps of the notional, because a market
  order is a taker, docs/ACCOUNT-FACTS.md). A crypto order with no crypto section is
  refused (fail closed). fee_maker_bps is loaded and validated but unused: no limit orders.
- Long only, no margin: insufficient shares is a rejection. A fractional buy (us_equity or crypto) that
  the cash cannot fully pay at the open is filled for what the cash buys, fee included (logged as a note);
  if nothing is affordable it is a rejection. Whole-share and option buys are never clipped.
- Fractional (ADR-0023 D12, default fractional=True): qty is rounded DOWN to 6 decimals
  before the governor sees it; an order under $1 notional (at the fill price) is refused
  and logged as a refusal. fractional=False (back-compat) refuses non-whole us_equity
  qty. Crypto is always fractional.
- Realised P&L uses average cost, net of commission, recorded on each sell fill.
- Tax: a flat short-term rate (the costs file's dial default, ADR-0025) applied to net positive realised P&L in
  tax_report() ONLY. It never touches cash or equity, so metrics are pre-tax and
  the tax estimate is reported beside them. No loss carry-forward, no wash sales,
  no long-term rate: all simplifications.
- Governor account state: cumulative_loss = max(0, deposits - equity) (realised plus
  unrealised, ADR-0005); today_loss = max(0, equity at session start - equity);
  orders_today counts orders that passed the governor on the current session date.
- Equity is marked at the last known price: the open when a session begins, the close
  after mark_close().
- scale_costs(costs, multiplier) gives a copy with every cost above scaled (the tax rate is not a
  cost and is left alone). COST_MODEL numbers the way costs are applied here; outputs record it.
- Cash at the risk-free rate (plan/18 chunk 18.11): off by default (cash_rate=None, cash earns nothing, as
  before). With cash_rate = {date: simple daily rate} (engine.data.load_rate_csv), the first begin_session of
  each new date after the first credits the cash held overnight (cash > 0) with that date's rate, before any
  fill. A session date with no rate raises BrokerError (fail closed). The credit is `interest`; tax_report()
  then taxes it with the realised P&L and reports it as `interest`.
- STRESS_MULTIPLIER (2) is the multiplier of the second, doubled-cost run that the grid and the backtest
  script add to each result; stress_mark() gives that result's `stressed` and `fragile` fields.
- Options (plan spec 05, ADR-0040, docs/specs/options-fill.md): with options=<config/options.yaml>, a us_option
  order on an OCC symbol fills at the engine.options model price (Black-Scholes on the underlying's open of the
  session, the underlying's realised volatility from the closes marked before today, the cash_rate's rate or 0)
  moved by the fill point, plus per-contract fees. Whole contracts only, long only, x100 per contract. options=None
  refuses every option order. Equity marks options at the model price. Option fills carry asset_class and
  multiplier in the ledger. COST_MODEL is unchanged: the option rules are numbered by engine.options.OPTION_MODEL.
"""
import copy
import math
import numbers
from dataclasses import asdict, dataclass, replace
from datetime import date
from typing import Optional, Protocol, Union

from engine import options as opt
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


CRYPTO_KEYS = ("fee_taker_bps", "fee_maker_bps", "half_spread_bps", "slippage_bps")
SELL_FEE_KEYS = ("sec_fee_rate", "taf_per_share", "taf_max_per_trade_usd")   # the optional `sell_fees` section (plan 33)
SCALED_KEYS = ("half_spread_bps", "slippage_bps", "commission_usd")     # scale_costs: these, and every CRYPTO_KEYS
# How costs are applied (the price and fee rules in SimBroker.submit). Raise it by one on any change to
# those rules, so that a result names the model its numbers came from. Outputs write it as `cost_model`.
COST_MODEL = 2
# The second run of each result, at this many times its costs (plan/14, acceptance A2). An integer, so that
# scale_costs keeps whole numbers whole. scripts/forward_sim.py holds the same number under the same name.
STRESS_MULTIPLIER = 2
MIN_NOTIONAL_USD = 1.0
OPTION_MIN_TICK = 0.01        # an option buy filled under one tick is refused (24.26)
QTY_SCALE = 10 ** 6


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
    if "crypto" in d:
        c = d["crypto"]
        if not isinstance(c, dict):
            raise BrokerError("costs.crypto must be a mapping")
        for k in CRYPTO_KEYS:
            if k not in c:
                raise BrokerError(f"missing crypto cost key: {k}")
            _fnn(c[k], f"crypto.{k}")
        if c["fee_taker_bps"] > 10_000 or c["fee_maker_bps"] > 10_000:
            raise BrokerError("crypto fees must be <= 10000 bps")
    if "sell_fees" in d:       # optional: absent is valid; present holds exactly SELL_FEE_KEYS, each a non-negative number
        s = d["sell_fees"]
        if not isinstance(s, dict):
            raise BrokerError("costs.sell_fees must be a mapping")
        for k in s:
            if k not in SELL_FEE_KEYS:
                raise BrokerError(f"unknown sell_fees key: {k}")
        for k in SELL_FEE_KEYS:
            if k not in s:
                raise BrokerError(f"missing sell_fees key: {k}")
            _fnn(s[k], f"sell_fees.{k}")
    return d


def scale_costs(costs, multiplier):
    """A copy of `costs` with every cost multiplied by `multiplier`: half_spread_bps, slippage_bps and
    commission_usd, in the `crypto` section half_spread_bps, slippage_bps, fee_taker_bps and
    fee_maker_bps, and in the `sell_fees` section every rate and the per-trade cap. short_term_tax_rate is not scaled, and any other key is carried over as it is.

    `costs` is not altered and shares nothing with the copy. Raises BrokerError when `costs` does not
    pass validate_costs or `multiplier` is not a finite number, 0 or more.
    """
    m = _fnn(multiplier, "cost multiplier")
    if isinstance(multiplier, int):
        m = multiplier                      # a whole multiplier keeps whole numbers whole (25 bps -> 50, not 50.0)
    out = copy.deepcopy(validate_costs(costs))
    for k in SCALED_KEYS:
        out[k] = out[k] * m
    if "crypto" in out:
        for k in CRYPTO_KEYS:
            out["crypto"][k] = out["crypto"][k] * m
    if "sell_fees" in out:
        for k in SELL_FEE_KEYS:
            out["sell_fees"][k] = out["sell_fees"][k] * m
    return out


def stress_mark(total_return, benchmark_return, stressed_total_return, stressed_max_drawdown,
                stressed_benchmark_return, multiplier=STRESS_MULTIPLIER):
    """The `stressed` and `fragile` fields of one result, the forward file's shape (docs/specs/loop-log.md).

    The first two numbers are the rule and its benchmark at the base costs, the next three the same rule's
    second run at `multiplier` times the costs and the benchmark it is compared with there. A rule beats its
    benchmark when its total return is at least the benchmark's: a tie counts. Returns (stressed, fragile):
    fragile is True when the rule beats at the base costs and not at the scaled ones, False when at both,
    None when it does not beat at the base costs.
    """
    beats = total_return >= benchmark_return
    beats2 = stressed_total_return >= stressed_benchmark_return
    return ({"cost_multiplier": multiplier, "total_return": stressed_total_return,
             "max_drawdown": stressed_max_drawdown, "benchmark_return": stressed_benchmark_return,
             "beats_return": beats2}, (not beats2) if beats else None)


def sell_fee(sell_fees, qty, price):
    """The regulatory fee of one us_equity sale (plan 33, chunk 33.3; D160 to D162): the SEC part, `sec_fee_rate` times
    the sale value (qty x price), plus the TAF part, `taf_per_share` times the shares sold, up to `taf_max_per_trade_usd`.
    `sell_fees` is the costs file's section (None or absent: 0.0). Exact quantity, no rounding; the rates are config."""
    if not sell_fees:
        return 0.0
    return sell_fees["sec_fee_rate"] * qty * price + min(sell_fees["taf_per_share"] * qty, sell_fees["taf_max_per_trade_usd"])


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
    def __init__(self, starting_cash, limits, costs, ledger, fractional=True, safety=None, cash_rate=None,
                 options=None):
        self._safety = safety     # engine.safety.Safety or None (off: backtests and grids run without latches)
        self._fractional = bool(fractional)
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
        self._cash_rate = cash_rate     # None: cash earns nothing (default); else {date: simple daily rate}
        self._interest = 0.0
        try:            # None: option orders are refused (default); else the validated options config
            self._opts = None if options is None else opt.validate_options_config(options)
        except opt.OptionsError as e:
            raise BrokerError(str(e))
        self._closes = {}       # symbol -> {date: close}, from mark_close (the option model's volatility input)
        self._options = set()   # symbols ever filled as us_option (marked by the model, x100 per contract)

    # -- options ------------------------------------------------------------
    def _option_mid(self, contract, day):
        """The model price per share of `contract` at the underlying's current mark on `day`."""
        spot = self._marks.get(contract.root)
        if spot is None:
            raise BrokerError(f"no mark for the underlying {contract.root}")
        window = self._opts["vol_window_days"] if self._opts else 20
        hist = [c for d, c in sorted(self._closes.get(contract.root, {}).items()) if d < day]
        rate = 0.0
        if self._cash_rate is not None:
            known = [d for d in self._cash_rate if d <= day]
            rate = opt.annual_rate(self._cash_rate[max(known)]) if known else 0.0
        try:
            premium = self._opts["vol_premium"] if self._opts else 0.0
            kind = self._opts["vol_premium_kind"] if self._opts else "mult"
            return opt.model_price(contract, spot, day, hist, rate, window, premium, kind)
        except opt.OptionsError as e:
            raise BrokerError(f"no model price for {contract.root} option: {e}")

    def _settle_expired(self, day):
        """Close in cash every option position whose expiry date is before `day` (ADR-0040): the intrinsic value
        at the underlying's close on the expiry date (the latest close on or before it), x100 per contract. A
        ledger `fill` with settlement true, no fee; not an order, so it skips the governor."""
        for sym in sorted(s for s in self._options if self._pos.get(s, 0) > 0):
            c = opt.parse_occ(sym)
            if c.expiry >= day:
                continue
            closes = {d: x for d, x in self._closes.get(c.root, {}).items() if d <= c.expiry}
            if not closes:
                raise BrokerError(f"no close of {c.root} on or before {c.expiry} to settle {sym}")
            cd = max(closes)
            px = opt.intrinsic(c.right, closes[cd], c.strike)
            q = self._pos[sym]
            proceeds = q * opt.MULTIPLIER * px
            pnl = proceeds - self._avg[sym] * q
            self._cash += proceeds
            self._realised += pnl
            self._pos[sym] = 0.0
            self._avg.pop(sym, None)
            self._ledger.append("fill", {"symbol": sym, "side": "sell", "qty": q, "price": px, "fee": 0.0,
                                         "date": day.isoformat(), "realised_pnl": pnl, "asset_class": "us_option",
                                         "multiplier": opt.MULTIPLIER, "settlement": True,
                                         "expiry": c.expiry.isoformat(), "underlying_close": closes[cd],
                                         "underlying_close_date": cd.isoformat()})

    # -- state --------------------------------------------------------------
    def positions(self):
        return {s: q for s, q in self._pos.items() if q > 0}

    def cash(self):
        return self._cash

    def equity(self):
        total = self._cash
        for s, q in self._pos.items():
            if q > 0 and s in self._options:        # an option: the model price x 100 per contract
                total += q * opt.MULTIPLIER * self._option_mid(opt.parse_occ(s), self._today)
            elif q > 0:
                if s not in self._marks:
                    raise BrokerError(f"no mark for held symbol {s}")
                total += q * self._marks[s]
        return total

    def _gov_state(self):
        eq = self.equity()
        loss = max(0.0, self._start - eq)
        st = {"equity": eq, "cash": self._cash, "positions": self.positions(),
              "cumulative_loss_usd": loss,
              "today_loss_usd": max(0.0, self._day_start_equity - eq),
              "orders_today": self._orders_today}
        if self._safety is not None:
            st.update(self._safety.observe(eq, loss))
        return st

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

    @property
    def interest(self):
        """Total credited to cash at the risk-free rate (0.0 when cash_rate is off)."""
        return self._interest

    def tax_report(self):
        """Reporting only: flat short-term rate (the costs file's dial default, ADR-0025) on net realised gains."""
        rate = self._costs["short_term_tax_rate"]
        if self._cash_rate is None:
            tax = rate * max(0.0, self._realised)
            return {"realised_pnl": self._realised, "short_term_tax_rate": rate,
                    "estimated_tax": tax, "realised_pnl_after_tax": self._realised - tax}
        tax = rate * max(0.0, self._realised + self._interest)      # interest is taxed as income
        return {"realised_pnl": self._realised, "interest": self._interest, "short_term_tax_rate": rate,
                "estimated_tax": tax, "realised_pnl_after_tax": self._realised + self._interest - tax}

    def sizing_buffer(self, asset_class="us_equity"):
        """Fraction of price the runner should add when sizing an all-in buy so the modelled
        costs (spread, slippage, percentage fee) do not push the buy over the cash held.
        0 for us_equity with flat commission only (the flat fee is not a fraction of price)."""
        c = self._costs.get("crypto") if asset_class == "crypto" else self._costs
        if c is None:
            return 0.0
        fee = c["fee_taker_bps"] if asset_class == "crypto" else 0.0
        return (c["half_spread_bps"] + c["slippage_bps"] + fee) / 10_000.0

    def commission(self, asset_class="us_equity"):
        """Flat commission in dollars charged per order (0 for crypto, which pays a percentage fee instead).
        The runner subtracts it from the cash it sizes an all-in whole-share buy against."""
        if asset_class == "crypto":
            return 0.0
        return float(self._costs.get("commission_usd", 0.0))

    # -- time ---------------------------------------------------------------
    def begin_session(self, bar):
        """The runner calls this at the open of `bar`. Orders submitted now fill at bar.open."""
        if self._today is not None and bar.date < self._today:
            raise BrokerError("sessions must move forward")
        if bar.date != self._today:
            if self._cash_rate is not None:
                if bar.date not in self._cash_rate:
                    raise BrokerError(f"cash_rate has no rate for {bar.date}")
                if self._today is not None and self._cash > 0:
                    credit = self._cash * self._cash_rate[bar.date]
                    self._cash += credit
                    self._interest += credit
            if self._options:
                self._settle_expired(bar.date)      # options past expiry close in cash before anything else
            self._day_start_equity = self.equity()
            self._orders_today = 0
            self._today = bar.date
        self._bars = {k: v for k, v in self._bars.items() if v.date == bar.date}
        self._bars[bar.symbol] = bar
        self._marks[bar.symbol] = bar.open

    def mark_close(self, bar):
        self._marks[bar.symbol] = bar.close
        self._closes.setdefault(bar.symbol, {})[bar.date] = bar.close

    # -- orders -------------------------------------------------------------
    def _refuse(self, source, reasons, order):
        self._n_refusals += 1
        self._ledger.append("refusal", {"source": source, "reasons": list(reasons),
                                        "order": order.to_payload(),
                                        "sim_date": self._today.isoformat() if self._today else None})
        return Rejection(source, tuple(reasons))

    def _normalise(self, order):
        """Apply the qty rules. Returns (order, None) or (order, refusal reason)."""
        if order.asset_class == "us_option":
            if order.qty != int(order.qty):
                return order, "options trade in whole contracts: qty must be a whole number"
            return order, None
        if self._fractional or order.asset_class == "crypto":
            q = math.floor(order.qty * QTY_SCALE + 1e-6) / QTY_SCALE
            if q <= 0:
                return order, "qty rounds down to zero at 6 decimals"
            return replace(order, qty=q), None
        if order.qty != int(order.qty):
            return order, "whole-shares mode: qty must be a whole number"
        return order, None

    def submit(self, order):
        try:
            if order.asset_class == "us_option" and isinstance(order.symbol, str):
                # D108: an option position is keyed by the compact OCC form, so the padded and compact spellings
                # are one contract. A symbol that does not parse is left as written; the governor refuses it.
                try:
                    compact = opt.compact_occ(order.symbol)
                except opt.OptionsError:
                    compact = order.symbol
                if compact != order.symbol:
                    order = replace(order, symbol=compact)
            order, why = self._normalise(order)
            if why:
                return self._refuse("broker", [why], order)
            gov_order = order.to_governor()
            option = order.asset_class == "us_option"
            if option and gov_order["est_price"] is None and self._today is not None:
                try:            # the governor prices the premium x 100; no model price leaves it to refuse
                    gov_order["est_price"] = self._option_mid(opt.parse_occ(order.symbol), self._today)
                except (opt.OptionsError, BrokerError):
                    pass
            if gov_order["est_price"] is None and order.symbol in self._marks:
                gov_order["est_price"] = self._marks[order.symbol]
            decision = check(gov_order, self._gov_state(), self._limits)
        except Exception as e:  # fail closed
            return self._refuse("governor", [f"error before check: {type(e).__name__}: {e}"], order)
        if not decision.allowed:
            return self._refuse("governor", decision.reasons, order)
        self._orders_today += 1     # a refused order still uses a daily slot (conservative; D32)

        contract = None
        if option:
            if self._opts is None:
                return self._refuse("broker", ["no options config"], order)
            try:
                contract = opt.parse_occ(order.symbol)
            except opt.OptionsError as e:
                return self._refuse("broker", [str(e)], order)
        bar = self._bars.get(contract.root if option else order.symbol)
        if bar is None or self._today is None:
            return self._refuse("broker", ["no session in progress for this symbol"], order)
        if order.signal_date is None or bar.date <= order.signal_date:
            return self._refuse("broker", ["fill bar must be later than the signal bar"], order)
        crypto = order.asset_class == "crypto"
        mult = opt.MULTIPLIER if option else 1
        if option:
            if contract.expiry < bar.date:
                return self._refuse("broker", [f"option expired on {contract.expiry}"], order)
            if order.side == "buy" and contract.expiry <= bar.date:     # on its expiry day it prices at intrinsic: nothing to buy (D36)
                return self._refuse("broker", [f"no buy on or after the option's expiry date {contract.expiry}"], order)
            try:
                mid = self._option_mid(contract, bar.date)
            except BrokerError as e:
                return self._refuse("broker", [str(e)], order)
            price = opt.fill_price(mid, order.side, self._opts["fill_point"], self._opts["half_spread"])
            if order.side == "buy" and not price >= OPTION_MIN_TICK:        # never a free option, nor one under a tick (also refuses nan)
                return self._refuse("broker", [f"option fill price is under one tick of {OPTION_MIN_TICK} ({price})"], order)
            fee = opt.fees(order.side, order.qty, price, self._opts["fees"])
        else:
            c = self._costs.get("crypto") if crypto else self._costs
            if c is None:
                return self._refuse("broker", ["no crypto costs configured"], order)
            if not (isinstance(bar.open, numbers.Real) and not isinstance(bar.open, bool) and math.isfinite(bar.open) and bar.open > 0):
                return self._refuse("broker", [f"fill price is not a positive finite number (open {bar.open})"], order)
            adj = (c["half_spread_bps"] + c["slippage_bps"]) / 10_000.0
            price = bar.open * (1 + adj if order.side == "buy" else 1 - adj)
            fee = order.qty * price * c["fee_taker_bps"] / 10_000.0 if crypto else c["commission_usd"]
            if not crypto and order.side == "sell":     # a stock or ETF sell pays the regulators' pass-through fees
                fee += sell_fee(self._costs.get("sell_fees"), order.qty, price)
        held = self._pos.get(order.symbol, 0.0)
        pnl = 0.0
        clip_note = None
        # the $1 minimum is tested on the money moved at the fill price, a clipped buy and an exit included
        min_check = not option and (self._fractional or crypto)
        min_why = f"notional under ${MIN_NOTIONAL_USD:g} at the fill price (fractional minimum)"
        if order.side == "buy":
            cost = order.qty * mult * price + fee
            if cost > self._cash and (self._fractional or crypto) and not option:
                # The order was sized at the signal close; the open (plus costs) can be higher.
                # Fill what the cash buys, like an Alpaca notional market order for the cash
                # (PLAN item G). Rounded down to 6 decimals; logged as a note. A crypto fee is a share of
                # the notional, so the qty solves qty * price * (1 + rate) <= cash (26.11, D84); an equity
                # fee is flat and comes off the cash first.
                afford = 0.0
                if crypto:
                    rate = c["fee_taker_bps"] / 10_000.0
                    afford = math.floor(self._cash / (price * (1 + rate)) * QTY_SCALE) / QTY_SCALE
                    while afford > 0 and afford * price + afford * price * rate > self._cash:
                        afford = round(afford - 1 / QTY_SCALE, 6)       # float noise: one step down, never over the cash
                elif self._cash > fee:
                    afford = math.floor((self._cash - fee) / price * 1e6) / 1e6
                if afford > 0:
                    clip_note = {"source": "broker", "clipped_buy": order.to_payload(),
                                 "filled_qty": afford, "reason": "cash short at the open"}
                    order = replace(order, qty=afford)
                    if crypto:
                        fee = order.qty * price * c["fee_taker_bps"] / 10_000.0
                    cost = order.qty * price + fee
            if cost > self._cash:
                return self._refuse("broker", ["insufficient cash"], order)
            if min_check and order.qty * price < MIN_NOTIONAL_USD:
                return self._refuse("broker", [min_why], order)
            if clip_note:
                self._ledger.append("note", clip_note)
            self._ledger.append("order", {"order": order.to_payload(), "sim_date": self._today.isoformat()})
            self._cash -= cost
            self._avg[order.symbol] = (self._avg.get(order.symbol, 0.0) * held + cost) / (held + order.qty)
            self._pos[order.symbol] = round(held + order.qty, 9)
        else:
            if order.qty > held + 1e-9:
                return self._refuse("broker", ["insufficient shares (no shorting)"], order)
            if min_check and order.qty * price < MIN_NOTIONAL_USD:
                return self._refuse("broker", [min_why], order)
            self._ledger.append("order", {"order": order.to_payload(), "sim_date": self._today.isoformat()})
            proceeds = order.qty * mult * price - fee
            pnl = proceeds - self._avg[order.symbol] * order.qty
            self._cash += proceeds
            self._pos[order.symbol] = round(max(held - order.qty, 0.0), 9)
            if self._pos[order.symbol] == 0:
                self._avg.pop(order.symbol, None)
            self._realised += pnl
        self._n_fills += 1
        if option:
            self._options.add(order.symbol)
        fill = Fill(order.symbol, order.side, order.qty, price, fee, bar.date, pnl)
        payload = {"symbol": fill.symbol, "side": fill.side, "qty": fill.qty,
                   "price": fill.price, "fee": fill.fee, "bar_open": bar.open,
                   "date": fill.date.isoformat(), "realised_pnl": pnl,
                   "signal_date": order.signal_date.isoformat()}
        if option:              # price is per share, qty in contracts; bar_open is the underlying's
            payload.update(asset_class="us_option", multiplier=mult, model_price=mid,
                           fill_point=self._opts["fill_point"])
        self._ledger.append("fill", payload)
        return fill
