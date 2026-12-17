"""The account as the daily paper run must see it: with the day-trading tracks' orders taken out (35.3, A3; 37.10).

Spec 37 adds a second day-trading pot, crypto, in the same account, its ids starting "cdt-": by default both
prefixes ("dt-", "cdt-") are taken out. Alpaca takes a crypto buy's fee in the coin (and may post it at the end of
the day), so a crypto pot buy's quantity may be up to the taker fee share (config/costs.yaml) above what the account
holds; a remainder inside that slack counts as nothing left. A crypto pot sale's fee is taken in dollars, so its cash
is taken out net of the taker fee share (the reconcile of 2026-12-17 01:17 UTC showed the slice's cash 9.37 low, the
0.25% fee on 3,736.09 of the pot's sales since the starting-cash note). Stock pot cash is taken out at gross amounts.

The fee is taken at more decimals than an order's quantity has (QTY_STEP), and the pot sells its own floored
quantity, so each round trip leaves under one step of the coin in the account and the remainders add up. The slack
therefore also holds one step for each crypto pot order that filled anything, buy or sell (the paper run of
2026-12-15 was refused over 0.000000001335 BTC left by three round trips: docs/experiments/fix-coin-remainder-2026-12-15.md).

Spec 43 adds a third pot, options spreads, its client order ids starting "osp-" (SPREAD_PREFIX): its orders are
multi-leg (mleg), the parent carrying the pot's id and a net price while each leg, with an id of its own, carries its
OCC symbol, side, filled quantity (contracts) and average price. Only the legs are added up (the parent's net fill
would count twice), at 100 shares a contract, so the pot's option positions, cash, equity and open orders leave the
daily run's view. An option position the pot has no filled order for is the account's and is left in the view. An
option the pot holds that the account no longer lists (expired, exercised or assigned) fails closed like any
position the account does not list; the spread guard halts the pot on those (spec 43, A10).

ADR-0048 puts a second track's paper orders in the same Alpaca paper account. Their client order ids start
with "dt-". The daily run reconciles, sizes and limit-checks against the account, so what the other track did
(cash, positions, open orders, equity) would read as the daily ledger's own. `exclude_daytrade(client)` wraps
the trading client so that everything the daily run reads through it is the account less the dt- activity:

- `get_all_positions`: each symbol's quantity less the dt- net quantity (filled quantity of every dt- order and
  of its bracket legs, buys less sells); a symbol left at zero is not listed.
- `get_account`: `cash` less the dt- net cash flow (sells in, buys out, at each order's average fill price);
  `equity` less the dt- profit and loss (that cash flow plus the dt- net quantity valued at the account's
  current price); `last_equity` less the dt- cash flow of fills before today's UTC date, so a day's loss is the
  daily track's alone. A dt- position held across a close is valued at today's price in that last term: the
  overnight move of such a position stays in `last_equity` (the day-trading flatten job keeps the pot flat).
- `get_orders`: the dt- orders and their legs are dropped. The orders are asked for nested, so a bracket's legs,
  which Alpaca gives ids of their own with no dt- prefix, are known by their parent's id; the listing the daily
  run sees is the flat one it always saw.

The source of truth is the account's own order list (every status, read in pages), not the day-trading ledger:
this module reads nothing of the other track. With no dt- order that filled anything, every call returns what the
client returned, the same object. Reads are repeated around the order list and a changed answer fails closed
(an order filled while the account was read); so does an order list that cannot be read, a dt- quantity larger
than the account's, and a dt- position the account has no price for. Read only: it places, cancels and changes
nothing. Everything else on the client is passed through unchanged.
"""
import copy
import re
from datetime import datetime, timezone
from types import SimpleNamespace

from engine.alpaca_adapter import AdapterError, _norm_symbol, _status

PREFIX = "dt-"
CRYPTO_PREFIX = "cdt-"              # spec 37: the crypto day-trading pot's orders, in the same paper account
SPREAD_PREFIX = "osp-"              # spec 43: the options spread pot's orders, in the same paper account
PREFIXES = (PREFIX, CRYPTO_PREFIX, SPREAD_PREFIX)   # what the daily run takes out by default
_OCC = re.compile(r"^[A-Z.]{1,6}\d{6}[CP]\d{8}$")  # an OCC option symbol, whitespace removed
OPTION_MULTIPLIER = 100   # shares a contract: an option's cash and value are its price a share times this
PAGE = 500            # Alpaca's largest page of orders
MAX_PAGES = 40        # 20,000 orders: more than this is not read, so the run stops rather than guess
OPEN_ORDERS_PAGE = 50   # the adapter's open-order page: a list this long is returned whole so that it fails
_EPS = 1e-9
QTY_STEP = 1e-9       # Alpaca's crypto quantity step (9 decimals): the most one crypto pot order's rounding can leave


def _query(real, **kw):
    """An alpaca-py orders request when `real` (the client is alpaca-py's own, so the package is there), else a
    plain namespace of the same fields for a fake client; alpaca-py stays imported lazily and never in tests."""
    if not real:
        return SimpleNamespace(**kw)
    from alpaca.trading.enums import QueryOrderStatus
    from alpaca.trading.requests import GetOrdersRequest
    if kw.get("status") is not None:
        kw["status"] = QueryOrderStatus(kw["status"])
    return GetOrdersRequest(**{k: v for k, v in kw.items() if v is not None})


def _is_dt(order, prefix):
    """Whether `order` is another track's: its client order id starts with `prefix` (a string or a tuple)."""
    return str(getattr(order, "client_order_id", None) or "").startswith(prefix)


def _crypto_fee_share():
    """The crypto taker fee as a share (config/costs.yaml, crypto.fee_taker_bps): Alpaca takes a crypto buy's fee in
    the coin, so the account may hold up to this share less than a crypto pot buy's filled quantity."""
    import yaml
    from pathlib import Path
    c = yaml.safe_load((Path(__file__).resolve().parent.parent / "config" / "costs.yaml").read_text(encoding="utf-8"))
    return float(c["crypto"]["fee_taker_bps"]) / 10000


def _mult(sym):
    """Shares a contract of `sym`: 100 for an OCC option symbol, 1 for anything else."""
    return OPTION_MULTIPLIER if _OCC.match(str(sym)) else 1


def _walk(order):
    yield order
    for leg in (getattr(order, "legs", None) or []):
        yield from _walk(leg)


def _date(when):
    if when is None:
        return None
    if isinstance(when, str):
        when = datetime.fromisoformat(when.replace("Z", "+00:00"))
    return (when.astimezone(timezone.utc) if when.tzinfo else when).date()


class Activity:
    """What the dt- orders did: net quantity by symbol, cash flow, and the cash flow and quantities of the fills
    before today (the part that is already in last_equity)."""

    def __init__(self):
        self.qty, self.cash, self.qty_before, self.cash_before, self.fills = {}, 0.0, {}, 0.0, 0
        self.slack = {}   # crypto pot buys: the coin fee Alpaca may have taken from the account's quantity

    def add(self, order, today, fee_share=0.0):
        filled = float(getattr(order, "filled_qty", None) or 0)
        if filled <= _EPS:
            return
        px = getattr(order, "filled_avg_price", None)
        if px is None:
            raise AdapterError(f"a dt- order filled {filled} {order.symbol} with no average price")
        self.fills += 1
        sign = 1.0 if _status(order.side) == "buy" else -1.0
        sym = _norm_symbol(order)
        flow = -sign * filled * float(px) * _mult(sym)
        if fee_share and sign < 0:   # a crypto pot sale: Alpaca takes its fee in dollars, so the account got the net
            flow *= 1 - fee_share
        self.qty[sym] = self.qty.get(sym, 0.0) + sign * filled
        if fee_share:      # a crypto pot order: the buy's coin fee, and one quantity step of rounding an order
            self.slack[sym] = self.slack.get(sym, 0.0) + (filled * fee_share if sign > 0 else 0.0) + QTY_STEP
        self.cash += flow
        d = _date(getattr(order, "filled_at", None))
        if d is not None and d < today:
            self.qty_before[sym] = self.qty_before.get(sym, 0.0) + sign * filled
            self.cash_before += flow

    def left(self, sym, q):
        """`q` of `sym` once a crypto pot coin fee's remainder (within the slack) counts as nothing."""
        return 0.0 if abs(q) <= self.slack.get(sym, 0.0) + _EPS else q

    def key(self):
        return (self.fills, tuple(sorted((s, round(q, 9)) for s, q in self.qty.items())), round(self.cash, 6))


class ExcludeDayTrading:
    def __init__(self, client, prefix=PREFIXES, today=None):
        self._inner, self._prefix = client, prefix
        self._fee_share = None
        self._real = type(client).__module__.split(".")[0] == "alpaca"
        self._today = today or datetime.now(timezone.utc).date()

    def __getattr__(self, name):          # everything else on the client, unchanged
        return getattr(self._inner, name)

    # -- the dt- activity --------------------------------------------------------------------------------
    def _activity(self):
        """Read every order of the account, newest first, a page at a time, and add up the dt- ones."""
        act, seen, until = Activity(), set(), None
        for _ in range(MAX_PAGES):
            try:
                page = list(self._inner.get_orders(filter=_query(self._real, status="all", limit=PAGE, nested=True,
                                                                 until=until)))
            except Exception as e:
                raise AdapterError(f"orders could not be listed to take the day-trading track out: {type(e).__name__}")
            fresh = []
            for o in page:
                key = getattr(o, "id", None)
                if key is None or key not in seen:
                    fresh.append(o)
                    seen.add(key)
            for o in fresh:
                if _is_dt(o, self._prefix):
                    fee = self._crypto_fee() if _is_dt(o, CRYPTO_PREFIX) else 0.0
                    for part in _walk(o):
                        if part is o and getattr(o, "legs", None) and _is_dt(o, SPREAD_PREFIX):
                            continue    # a spread's parent holds the net fill: its legs are what moved
                        act.add(part, self._today, fee)
            if len(page) < PAGE:
                return act
            stamps = [getattr(o, "submitted_at", None) for o in page]
            if not fresh or any(s is None for s in stamps):
                raise AdapterError("orders could not be paged to take the day-trading track out")
            until = min(stamps)
        raise AdapterError(f"more than {MAX_PAGES * PAGE} orders: not all read, the day-trading track not taken out")

    def _crypto_fee(self):
        if self._fee_share is None:
            self._fee_share = _crypto_fee_share()
        return self._fee_share

    def _read(self, *reads):
        """The results of `reads` and the dt- activity, the activity read before and after and equal: an order
        that filled in between would make the two differ, and the numbers would belong to two moments. A read
        flagged optional is skipped when no dt- order filled anything (None): only an adjustment needs it."""
        before = self._activity()
        values = [r() if (before.fills or not optional) else None for r, optional in reads]
        after = self._activity()
        if before.key() != after.key():
            raise AdapterError("a day-trading order filled while the account was read; not using a mixed view")
        return values, after

    # -- reads the daily run makes -----------------------------------------------------------------------
    def get_all_positions(self):
        (raw,), act = self._read((self._inner.get_all_positions, False))
        if not act.fills:
            return raw
        out, listed = [], set()
        for p in raw:
            sym = _norm_symbol(p)
            listed.add(sym)
            if sym not in act.qty:
                out.append(p)
                continue
            held = float(p.qty) - act.qty[sym]
            slack = act.slack.get(sym, 0.0)
            if slack and abs(held) <= slack + _EPS:   # the crypto pot's coin fee, taken or not yet: nothing left
                held = 0.0
            if held < -(slack + _EPS):
                raise AdapterError(f"day-trading orders hold more {sym} than the account does")
            if abs(held) > _EPS:               # nothing left once the dt- shares are out: not listed
                q = copy.copy(p)
                q.qty = str(round(held, 9))
                out.append(q)
        for sym, q in act.qty.items():
            if sym not in listed and abs(act.left(sym, q)) > _EPS:   # a coin fee's remainder is nothing
                raise AdapterError(f"day-trading orders hold {sym} that the account does not list")
        return out

    def get_account(self):
        (acct, raw), act = self._read((self._inner.get_account, False), (self._inner.get_all_positions, True))
        if not act.fills:
            return acct
        price = {_norm_symbol(p): float(p.current_price) for p in raw if getattr(p, "current_price", None) is not None}

        def value(qty):
            total = 0.0
            for sym, q in qty.items():
                q = act.left(sym, q)
                if abs(q) > _EPS:
                    if sym not in price:
                        raise AdapterError(f"no price for day-trading position {sym}")
                    total += q * price[sym] * _mult(sym)
            return total
        out = copy.copy(acct)
        out.cash = str(float(acct.cash) - act.cash)
        out.equity = str(float(acct.equity) - (act.cash + value(act.qty)))
        out.last_equity = str(float(acct.last_equity) - (act.cash_before + value(act.qty_before)))
        return out

    def get_orders(self, filter=None):
        """The orders the daily run sees: the dt- ones and their legs left out, a bracket of anyone else
        flattened as the client's own listing flattens it. A page as long as the adapter's open-order page is
        returned whole, so the adapter refuses it exactly as it would have (it may hold more than it shows)."""
        rows = list(self._inner.get_orders(filter=_query(self._real, nested=True) if filter is None else filter))
        if len(rows) >= OPEN_ORDERS_PAGE:
            return rows
        return [part for o in rows if not _is_dt(o, self._prefix) for part in _walk(o)]


def exclude_daytrade(client, prefix=PREFIXES, today=None):
    """The trading client as the daily run should read it. `today` is the run's UTC date."""
    return ExcludeDayTrading(client, prefix, today)
