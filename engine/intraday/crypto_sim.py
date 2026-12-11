"""Costs, fractional sizing and the governor for one crypto order (spec 36, chunk 36.5, A6, A7, D?cdt-costs, D?cdt-sizing).

Pure code over made-up or stored numbers. Each fill pays the crypto section of config/costs.yaml (read, never written): a
taker fee on the notional of the fill, and a spread and slippage that move the fill price against the order. At 1x that is 25
bps fee + 5 bps half spread + 5 bps slippage a side. The gate is also read at 2x, which doubles the spread and the slippage and
leaves the fee alone (`broker.scale_costs` doubles the fee too, which would bracket a number that is known), and a 4x run is
reported beside; `scale_crypto_costs` is that rule.

Quantity is fractional: floor(equity x risk / (entry - stop)) cut to the position cap and to the cash left after the buy's
costs, floored to 8 decimals. An order under the minimum notional buys nothing and is counted. The order carries its stop and
goes through engine.governor.check with the limits the caller loaded, with `crypto_exempt_symbols` emptied in memory (the
exemption is the daily sleeve's, ADR-0029; `pot_limits` copies, the file and the loaded dict are not edited). A refusal is
counted, never retried. Account size and risk have no default anywhere here. Money is compared in Decimal.

`OPS` is what `scripts/intraday_run.Account` takes in place of the stock functions (the quantity of a crypto trade is kept
under the record key `shares`, a Decimal of units).
"""
import copy
from collections import namedtuple
from decimal import ROUND_FLOOR, Decimal
from types import SimpleNamespace

from engine import broker as _broker
from engine import governor as _governor
from engine.intraday import crypto_clock, sim
from engine.intraday.sim import SimError, _decimal

CryptoCosts = namedtuple("CryptoCosts", "fee_bps half_spread_bps slippage_bps multiplier")
CryptoSettings = namedtuple("CryptoSettings", "account_size risk_pct cost_multiplier")
OrderResult = sim.OrderResult

COST_MULTIPLIERS = (1, 2, 4)           # 4x is reported beside the gate, never gated
GATE_MULTIPLIERS = (1, 2)
ATTEMPT_RISK = Decimal("0.5")
QTY_STEP = Decimal("1e-8")
MIN_NOTIONAL_USD = Decimal(10)         # DEFAULT until Alpaca's crypto minimum is read from its docs (spec 36.5; confidence 50)
ZERO_UNITS = "zero_units"
BELOW_MIN_NOTIONAL = "below_min_notional"
GOVERNOR_REFUSED = sim.GOVERNOR_REFUSED
ORDER_SKIPS = (ZERO_UNITS, BELOW_MIN_NOTIONAL, GOVERNOR_REFUSED)
_BPS = Decimal(10_000)


def _multiplier(m):
    if isinstance(m, bool) or not isinstance(m, int) or m not in COST_MULTIPLIERS:
        raise SimError(f"cost multiplier must be one of {COST_MULTIPLIERS}, not {m!r}")
    return m


def scale_crypto_costs(crypto, multiplier):
    """A copy of config/costs.yaml's `crypto` section at 1x, 2x or 4x: half_spread_bps and slippage_bps times the
    multiplier, `fee_taker_bps` and `fee_maker_bps` as they are."""
    m = _multiplier(multiplier)
    if not isinstance(crypto, dict):
        raise SimError("costs.crypto must be a mapping")
    out = copy.deepcopy(crypto)
    for k in ("half_spread_bps", "slippage_bps"):
        out[k] = out[k] * m
    return out


def load_costs(costs_path, multiplier):
    """The crypto fill costs of `costs_path` at `multiplier` (1, 2 or 4). Reads the file; never writes it."""
    m = _multiplier(multiplier)
    try:
        base = _broker.load_costs(costs_path)
    except _broker.BrokerError as e:
        raise SimError(f"cannot load crypto costs: {e}") from None
    if "crypto" not in base:
        raise SimError("cannot load crypto costs: config has no crypto section")
    c = scale_crypto_costs(base["crypto"], m)
    return CryptoCosts(_decimal(c["fee_taker_bps"], "fee_taker_bps"), _decimal(c["half_spread_bps"], "half_spread_bps"),
                       _decimal(c["slippage_bps"], "slippage_bps"), m)


def fill_price(side, price, costs):
    """The price paid or received: a buy pays (half spread + slippage) bps above `price`, a sell that far below."""
    if side not in ("buy", "sell"):
        raise SimError(f"side must be buy or sell, not {side!r}")
    p = _decimal(price, "price")
    if p <= 0:
        raise SimError("price must be positive")
    adj = (costs.half_spread_bps + costs.slippage_bps) / _BPS
    return p * (1 + adj) if side == "buy" else p * (1 - adj)


def fee_usd(qty, fill, costs):
    """The taker fee of one fill: `fee_bps` of the notional filled (quantity x the fill price)."""
    return _decimal(qty, "quantity") * _decimal(fill, "fill") * costs.fee_bps / _BPS


def run_settings(account_size, risk_pct, cost_multiplier):
    """The run's pot, risk and cost multiplier. No default: a run without them does not start."""
    acct = _decimal(account_size, "account size")
    if acct <= 0:
        raise SimError("account size must be positive")
    risk = _decimal(risk_pct, "risk")
    if not 0 < risk <= 100:
        raise SimError(f"risk must be over 0 and at most 100 percent, not {risk_pct!r}")
    return CryptoSettings(acct, risk.normalize(), _multiplier(cost_multiplier))


def _result_header(self):
    """What a result starts with. Only the 0.5% risk run at 1x costs can be an attempt (D?cdt-attempts)."""
    return {"attempt": self.risk_pct == ATTEMPT_RISK and self.cost_multiplier == 1, "risk_pct": float(self.risk_pct),
            "cost_multiplier": self.cost_multiplier}


CryptoSettings.result_header = _result_header


def floor_units(x):
    """`x` (a Decimal) floored to 8 decimals."""
    return x.quantize(QTY_STEP, rounding=ROUND_FLOOR)


def size_units(entry, stop, equity, risk_pct, cash, max_position_pct, unit_cash=None):
    """Fractional quantity: floor(equity x risk / (entry - stop)), cut to the position cap and to the cash, floored to 8
    decimals. `unit_cash` is the cash one unit costs to buy with its costs (default the entry price)."""
    e, s = _decimal(entry, "entry"), _decimal(stop, "stop")
    eq, cs = _decimal(equity, "equity"), _decimal(cash, "cash")
    risk, cap = _decimal(risk_pct, "risk"), _decimal(max_position_pct, "max_position_pct")
    per = e if unit_cash is None else _decimal(unit_cash, "unit_cash")
    if e <= 0 or s <= 0 or eq <= 0 or risk <= 0 or cap <= 0 or s >= e or per <= 0:
        return Decimal(0)
    by_risk = eq * risk / 100 / (e - s)
    by_cap = eq * cap / 100 / e
    by_cash = max(cs, Decimal(0)) / per
    return max(Decimal(0), floor_units(min(by_risk, by_cap, by_cash)))


def pot_limits(limits):
    """A copy of `limits` with `crypto_exempt_symbols` emptied, so BTC/USD and ETH/USD obey the position cap like every
    coin. The argument is not changed and no file is written."""
    out = copy.deepcopy(limits)
    out["crypto_exempt_symbols"] = []
    return out


def load_limits(path):
    """The limits file as the crypto pot reads it: loaded, validated, exemption emptied in memory."""
    return pot_limits(_governor.load_limits(path))


def _float_limbs_ok(qty, entry, stop, equity, limits):
    """The governor's two sized limbs worked in floats exactly as it works them (position cap, risk per trade)."""
    q, px, sp, eq = float(qty), float(entry), float(stop), float(equity)
    if q * px > eq * limits["max_position_pct"] / 100:
        return False
    return not ("risk_per_trade_pct" in limits and q * abs(px - sp) > eq * limits["risk_per_trade_pct"] / 100)


def plan_order(symbol, entry, stop, settings, costs, equity, cash, orders_today, extra_state, limits,
               min_notional=MIN_NOTIONAL_USD):
    """Size one crypto buy from its stop and ask the governor. Returns OrderResult(order, units, skip, decision).

    `skip` is None for an order the governor passed, ZERO_UNITS or BELOW_MIN_NOTIONAL (no order made) or GOVERNOR_REFUSED
    (the order is returned with the decision's reasons). `extra_state` holds the governor's other account fields
    (today_loss_usd, cumulative_loss_usd, peak_equity, derisk, halt_latched), {} when none. Nothing is retried."""
    limits = pot_limits(limits)
    ef = fill_price("buy", entry, costs)
    unit_cash = ef * (1 + costs.fee_bps / _BPS)                   # cash one unit costs, fee included
    qty = size_units(entry, stop, equity, settings.risk_pct, cash, limits["max_position_pct"], unit_cash)
    sized = qty
    for _ in range(10):                                           # a sized quantity the governor's floats would refuse by noise
        if qty <= 0 or _float_limbs_ok(qty, entry, stop, equity, limits):
            break
        qty = max(Decimal(0), floor_units(qty - max(QTY_STEP, qty * Decimal("1e-12"))))
    else:
        qty = sized                                               # not noise: the governor refuses it as sized, and it is counted
    if qty <= 0:
        return OrderResult(None, Decimal(0), ZERO_UNITS, None)
    if qty * _decimal(entry, "entry") < _decimal(min_notional, "min_notional"):
        return OrderResult(None, qty, BELOW_MIN_NOTIONAL, None)
    order = {"symbol": symbol, "asset_class": "crypto", "side": "buy", "qty": float(qty),
             "est_price": float(entry), "order_type": "market", "stop_price": float(stop)}
    state = {"equity": float(equity), "cash": float(cash), "positions": {}, "cumulative_loss_usd": 0,
             "today_loss_usd": 0, "orders_today": orders_today}
    state.update(extra_state)
    decision = _governor.check(order, state, limits)
    return OrderResult(order, qty, None if decision.allowed else GOVERNOR_REFUSED, decision)


def tally_orders(results):
    """Counts of orders that passed and of each order skip, every key present."""
    c = {"orders": 0, **{k: 0 for k in ORDER_SKIPS}}
    for r in results:
        c["orders" if r.skip is None else r.skip] += 1
    return c


# ---- the trade's money ---------------------------------------------------------------------------------------------------

def buy_fee(costs, qty, fill):
    return fee_usd(qty, fill, costs)


def sell_fee(costs, qty, fill):
    return fee_usd(qty, fill, costs)


def trade_pnl(rec, costs):
    """(net P&L, gross P&L, cost, traded dollars, R, fees) of one trade record; fills pay the run's costs. `rec["shares"]` is
    the quantity in units; R is the net P&L per unit over (entry - stop)."""
    t, n = rec["trade"], _decimal(rec["shares"], "quantity")
    ef, xf = fill_price("buy", t.entry, costs), fill_price("sell", t.exit, costs)
    fees = fee_usd(n, ef, costs) + fee_usd(n, xf, costs)
    gross = n * (sim._dec(t.exit) - sim._dec(t.entry))
    net = n * (xf - ef) - fees
    risk = sim._dec(t.entry) - sim._dec(t.stop)
    return net, gross, gross - net, n * (ef + xf), (net / n / risk if n and risk > 0 else None), fees


def trade_net(rec, costs):
    return trade_pnl(rec, costs)[0]


OPS = SimpleNamespace(plan_order=plan_order, fill_price=fill_price, buy_fee=buy_fee, sell_fee=sell_fee, trade_net=trade_net,
                      slots=lambda close=None: crypto_clock.slots(), order_skips=ORDER_SKIPS)
