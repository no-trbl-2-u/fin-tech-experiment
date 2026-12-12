"""The shadow book's arithmetic (plan 37.17). Pure: no file, no network, no broker, no key, no ledger.

The shadow book is a hypothetical, record-only book the crypto session may keep by its own judgment alone: long only,
no leverage, any Alpaca USD coin, any size up to the shadow cash, any time. Nothing real is bought or sold because of it.
Its day file (results/cryptotrade/shadow/<UTC DATE>.jsonl) holds one JSON object for each line: a `start` line (the
shadow cash, the real pot's equity at that time), then `buy` and `sell` lines. Every number is a decimal string.

  start  {kind, cash, ...}                      the day's shadow cash: nothing carries over from an earlier day
  buy    {kind, symbol, qty, usd, price, fee_usd, ...}   qty coins for `usd` dollars at `price`; cash falls by usd + fee_usd
  sell   {kind, symbol, qty, price, fee_usd, ...}        cash rises by qty * price - fee_usd

replay(lines) rebuilds the state from the lines alone (it does not trust `cash_after`, which is only a courtesy), and
check_buy / check_sell are the whole of the refusals. The fee is the config's taker fee on the notional, passed in.
"""
from dataclasses import dataclass, field
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal

ZERO = Decimal(0)
QTY_PLACES = Decimal(1).scaleb(-12)
USD_PLACES = Decimal(1).scaleb(-8)
DUST = Decimal("1e-12")


class ShadowError(Exception):
    """A line of the day's file that makes no sense (replay fails closed)."""


def dec(x):
    """A finite Decimal from a string or a number, else None."""
    try:
        d = Decimal(str(x).strip())
    except Exception:
        return None
    return d if d.is_finite() else None


def fee_of(notional, taker_bps):
    """The taker fee on a notional, to the 8th decimal place."""
    return (Decimal(str(notional)) * Decimal(str(taker_bps)) / 10000).quantize(USD_PLACES, rounding=ROUND_HALF_UP)


def qty_for(usd, price):
    """The coins that `usd` dollars buy at `price`, floored to the 12th decimal place."""
    return (Decimal(str(usd)) / Decimal(str(price))).quantize(QTY_PLACES, rounding=ROUND_DOWN)


@dataclass
class State:
    started: bool = False
    start_cash: Decimal = ZERO
    start_at: str = None
    cash: Decimal = ZERO
    holdings: dict = field(default_factory=dict)     # symbol -> {"qty": Decimal, "cost": Decimal} (cost with the buy fee)
    trades: list = field(default_factory=list)       # the buy and sell lines, in order
    last_price: dict = field(default_factory=dict)   # symbol -> the last price a line recorded
    realized: Decimal = ZERO


def replay(lines):
    """The State from the day's lines (dicts), in order. Raises ShadowError on a line that makes no sense."""
    s = State()
    for i, ln in enumerate(lines, 1):
        if not isinstance(ln, dict) or ln.get("shadow") is not True:
            raise ShadowError(f"line {i} is not a shadow line")
        kind = ln.get("kind")
        if kind == "start":
            c = dec(ln.get("cash"))
            if s.started or c is None or c <= 0:
                raise ShadowError(f"line {i}: bad or repeated start")
            s.started, s.start_cash, s.start_at, s.cash = True, c, ln.get("at_utc"), c
        elif kind in ("buy", "sell"):
            if not s.started:
                raise ShadowError(f"line {i}: a trade before the start line")
            sym = ln.get("symbol")
            q, px, fee = dec(ln.get("qty")), dec(ln.get("price")), dec(ln.get("fee_usd"))
            if not isinstance(sym, str) or None in (q, px, fee) or q <= 0 or px <= 0 or fee < 0:
                raise ShadowError(f"line {i}: unusable {kind}")
            h = s.holdings.get(sym, {"qty": ZERO, "cost": ZERO})
            if kind == "buy":
                s.cash -= q * px + fee
                s.holdings[sym] = {"qty": h["qty"] + q, "cost": h["cost"] + q * px + fee}
            else:
                if q > h["qty"] + DUST:
                    raise ShadowError(f"line {i}: sell of more than is held (long only)")
                q = min(q, h["qty"])
                proceeds = q * px - fee
                basis = h["cost"] * q / h["qty"]
                s.cash += proceeds
                s.realized += proceeds - basis
                left = h["qty"] - q
                if left <= DUST:
                    s.holdings.pop(sym, None)
                else:
                    s.holdings[sym] = {"qty": left, "cost": h["cost"] - basis}
            s.last_price[sym] = px
            s.trades.append(ln)
        else:
            raise ShadowError(f"line {i}: unknown kind {kind!r}")
    return s


def check_buy(state, symbol, usd, price, taker_bps):
    """([codes], qty, fee) for a buy of `usd` dollars at `price`; a non-empty codes list means refuse."""
    codes = []
    u = dec(usd)
    if u is None or u <= 0:
        return ["amount_not_positive"], None, None
    qty = qty_for(u, price)
    fee = fee_of(qty * Decimal(str(price)), taker_bps)      # the fee is on the notional actually bought
    if qty <= 0:
        codes.append("amount_too_small")
    if qty * Decimal(str(price)) + fee > state.cash:
        codes.append("exceeds_shadow_cash")
    return codes, qty, fee


def check_sell(state, symbol, qty, price, taker_bps):
    """([codes], qty, fee) for a sale of `qty` coins (None: the whole holding) at `price`."""
    h = state.holdings.get(symbol)
    if h is None:
        return ["not_in_shadow_book"], None, None
    if qty is None:
        q = h["qty"]
    else:
        q = dec(qty)
        if q is None or q <= 0:
            return ["qty_not_positive"], None, None
        if q > h["qty"] + DUST:
            return ["qty_exceeds_holding"], None, None
        q = min(q, h["qty"])
    return [], q, fee_of(q * Decimal(str(price)), taker_bps)


def equity(state, prices):
    """cash + each holding at prices[symbol] (a Decimal), else at its last recorded price: (equity, rows)."""
    total, rows = state.cash, []
    for sym in sorted(state.holdings):
        h = state.holdings[sym]
        px, source = prices.get(sym), "latest"
        if px is None:
            px, source = state.last_price[sym], "last_recorded"
        value = h["qty"] * px
        total += value
        rows.append({"symbol": sym, "qty": h["qty"], "avg_cost": h["cost"] / h["qty"], "price": px,
                     "price_source": source, "value": value})
    return total, rows
